"""Plan, execute and merge disjoint, resource-bounded Cosmic Ray CI batches."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from check_mutation_gate import EXPECTED

ROOT = Path(__file__).resolve().parents[3]
MEMORY_MB = 1024
ENGINE = '8.9.0'
RESULT_COLUMNS = 'worker_outcome, output, test_outcome, diff, job_id'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf-8')


def connect(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)


def copy_database(source, target):
    with closing(connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)


def inputs():
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    names = [p for p in tracked if (p.startswith('netbox/') and p.endswith('.py'))
             or p.startswith(('tests/team/unit/', 'tests/team/mutation/'))
             or p in ('requirements.txt', 'base_requirements.txt')]
    names += ['tests/team/ci/' + p for p in ('mutation_ci.py', 'bounded_exec.py', 'check_mutation_gate.py')]
    return {p: digest(ROOT / p) for p in sorted(set(names)) if (ROOT / p).is_file()}


def verify_plan(plan):
    require(plan['counts'] == EXPECTED, 'Plan session counts changed')
    require(plan['engine'] == ENGINE, 'Plan mutation engine changed')
    if os.environ.get('GITHUB_SHA'):
        require(plan['revision'] == os.environ['GITHUB_SHA'], 'Plan revision differs from this workflow')
    for name, expected_hash in plan['inputs'].items():
        require(digest(ROOT / name) == expected_hash, f'Source/test/config changed: {name}')
    for session, expected in EXPECTED.items():
        jobs = [job for entry in plan['shards'].values() if entry['session'] == session for job in entry['jobs']]
        require(len(jobs) == len(set(jobs)) == expected, f'Plan has overlapping/missing jobs: {session}')


def make_plan(destination, batch_size=16):
    require(importlib.metadata.version('cosmic-ray') == ENGINE, 'Install the pinned Cosmic Ray version')
    destination.mkdir(parents=True, exist_ok=True)
    plan = {'counts': EXPECTED, 'engine': ENGINE, 'memory_mb': MEMORY_MB,
            'revision': os.environ['GITHUB_SHA'], 'inputs': inputs(), 'shards': {}}
    matrix = []
    for session, count in EXPECTED.items():
        config = ROOT / f'tests/team/mutation/{session}.toml'
        database = destination / f'{session}.sqlite'
        require(not database.exists(), 'Refuse to overwrite an existing canonical plan')
        subprocess.run(['cosmic-ray', 'init', str(config), str(database)], cwd=ROOT / 'netbox', check=True)
        ranges = ['427-473', '499-505', '573-611'] if session.startswith('racks') else ['843-931']
        environment = dict(os.environ, ROUND='2' if session.endswith('2') else '1')
        subprocess.run([sys.executable, str(ROOT / 'tests/team/mutation/prune.py'), str(database), *ranges],
                       env=environment, check=True)
        with closing(connect(database)) as connection:
            jobs = [r[0] for r in connection.execute(
                'select job_id from mutation_specs order by module_path, start_pos_row, start_pos_col, '
                'operator_name, occurrence, job_id')]
        require(len(jobs) == count, f'{session}: expected {count}, got {len(jobs)}')
        for start in range(0, count, batch_size):
            key = f'{session}-{start // batch_size:02d}'
            plan['shards'][key] = {'session': session, 'jobs': jobs[start:start + batch_size]}
            matrix.append({'key': key, 'session': session})
    verify_plan(plan)
    write(destination / 'plan.json', plan)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('matrix=' + json.dumps({'include': matrix}) + '\n')
    print(f'Canonical plan: {sum(EXPECTED.values())} mutants in {len(matrix)} disjoint batches', flush=True)


def validate_shard(plan_dir, plan, key, database, complete):
    entry = plan['shards'][key]
    expected = set(entry['jobs'])
    with closing(connect(plan_dir / f"{entry['session']}.sqlite")) as canonical, closing(connect(database)) as db:
        require(db.execute('pragma quick_check').fetchall() == [('ok',)], 'Corrupt batch database')
        original = {r[-1]: r for r in canonical.execute('select * from mutation_specs')}
        actual = db.execute('select * from mutation_specs').fetchall()
        require(len(actual) == len(expected) and {r[-1] for r in actual} == expected, 'Batch specs differ from plan')
        require(all(r == original[r[-1]] for r in actual), 'Batch changed a mutation specification')
        items = [r[0] for r in db.execute('select job_id from work_items')]
        require(len(items) == len(expected) and set(items) == expected, 'Batch work items differ from plan')
        results = db.execute('select ' + RESULT_COLUMNS + ' from work_results').fetchall()
    identities = [r[-1] for r in results]
    require(len(identities) == len(set(identities)) and set(identities) <= expected, 'Unexpected/duplicate outcomes')
    if complete:
        require(set(identities) == expected, 'Batch has missing outcomes')
        require(all(r[0] == 'NORMAL' and r[2] in ('KILLED', 'SURVIVED') for r in results),
                'Batch has nonterminal/exception outcomes')
    return results


def matching_metadata(meta, plan_path, key):
    require(meta['key'] == key and meta['plan_sha256'] == digest(plan_path), 'Checkpoint belongs to a different plan')
    require(meta['memory_mb'] == MEMORY_MB, 'Checkpoint memory budget differs')


def execute_shard(plan_dir, key, destination, resume_dir):
    plan_path = plan_dir / 'plan.json'
    plan = read(plan_path)
    verify_plan(plan)
    require(importlib.metadata.version('cosmic-ray') == ENGINE, 'Mutation engine does not match plan')
    require(os.environ['GITHUB_SHA'] == plan['revision'], 'Checkout revision differs from plan')
    entry = plan['shards'][key]
    destination.mkdir(parents=True, exist_ok=True)
    database = destination / 'session.sqlite'
    metadata = {'key': key, 'plan_sha256': digest(plan_path), 'memory_mb': MEMORY_MB,
                'attempt': int(os.environ.get('GITHUB_RUN_ATTEMPT', '1')), 'baseline_passed': False, 'complete': False}
    meta_path = destination / 'result.json'
    write(meta_path, metadata)
    copy_database(plan_dir / f"{entry['session']}.sqlite", database)
    keep = set(entry['jobs'])
    with closing(sqlite3.connect(database)) as connection, connection:
        drop = [(r[0],) for r in connection.execute('select job_id from work_items') if r[0] not in keep]
        for table in ('work_results', 'mutation_specs', 'work_items'):
            connection.executemany(f'delete from {table} where job_id=?', drop)
    previous = []
    for path in resume_dir.rglob('result.json'):
        meta = read(path)
        if meta.get('key') == key and meta.get('baseline_passed'):
            matching_metadata(meta, plan_path, key)
            previous.append((meta['attempt'], path))
    if previous:
        prior_attempt, path = max(previous)
        rows = validate_shard(plan_dir, plan, key, path.parent / 'session.sqlite', complete=False)
        rows = [r for r in rows if r[0] == 'NORMAL' and r[2] in ('KILLED', 'SURVIVED')]
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.executemany('insert into work_results (' + RESULT_COLUMNS + ') values (?,?,?,?,?)', rows)
        metadata.update(restored_from_attempt=prior_attempt, restored_outcomes=len(rows))
        print(f'{key}: restored {len(rows)} actual completed outcomes from previous attempt', flush=True)
    bounded = [sys.executable, str(ROOT / 'tests/team/ci/bounded_exec.py'), str(MEMORY_MB)]
    tests = [sys.executable, 'manage.py', 'test', '../tests/team/unit', '--keepdb', '--noinput', '--failfast']
    config = ROOT / f"tests/team/mutation/{entry['session']}.toml"
    model_paths = [ROOT / 'netbox/dcim/models' / name for name in ('racks.py', 'devices.py')]
    original = {p: p.read_bytes() for p in model_paths}
    try:
        print(f'{key}: preparing test database outside the 180-second test budget (up to 10 minutes)', flush=True)
        subprocess.run([*bounded, *tests], cwd=ROOT / 'netbox', check=True, timeout=600)
        print(f'{key}: verifying unmutated baseline with the same {MEMORY_MB}MiB limit', flush=True)
        subprocess.run([*bounded, 'cosmic-ray', 'baseline', str(config)], cwd=ROOT / 'netbox', check=True, timeout=240)
        metadata['baseline_passed'] = True
        write(meta_path, metadata)
        process = subprocess.Popen([*bounded, 'cosmic-ray', 'exec', str(config), str(database)], cwd=ROOT / 'netbox')
        started = time.monotonic()
        while True:
            try:
                with closing(connect(database)) as connection:
                    done = connection.execute('select count(*) from work_results').fetchone()[0]
                print(f'{key}: completed={done}/{len(keep)} pending={len(keep) - done} '
                      f'elapsed={time.monotonic() - started:.0f}s memory_limit={MEMORY_MB}MiB', flush=True)
            except sqlite3.Error:
                print(f'{key}: checkpoint busy; mutation process still being monitored', flush=True)
            status = process.poll()
            if status is not None:
                require(status == 0, f'Mutation engine exited {status}; retain checkpoint and retry failed job')
                break
            time.sleep(15)
        validate_shard(plan_dir, plan, key, database, complete=True)
        metadata['complete'] = True
    finally:
        for path, contents in original.items():
            path.write_bytes(contents)
        write(meta_path, metadata)
    print(f'{key}: all {len(keep)} outcomes saved', flush=True)


def merge(plan_dir, shards, destination):
    plan_path = plan_dir / 'plan.json'
    plan = read(plan_path)
    verify_plan(plan)
    found = {}
    for path in shards.rglob('result.json'):
        meta = read(path)
        key = meta['key']
        require(key in plan['shards'], 'Unknown batch artifact')
        matching_metadata(meta, plan_path, key)
        attempt = meta['attempt']
        require((key, attempt) not in found, 'Duplicate artifact for the same batch/attempt')
        found[key, attempt] = path
    require({key for key, _ in found} == set(plan['shards']), 'Missing required batch artifacts')
    destination.mkdir(parents=True, exist_ok=True)
    for session in EXPECTED:
        target = destination / f'{session}.sqlite'
        require(not target.exists(), 'Refuse to overwrite merged outcomes')
        copy_database(plan_dir / f'{session}.sqlite', target)
    provenance = {}
    for key, entry in plan['shards'].items():
        attempt = max(a for k, a in found if k == key)
        path = found[key, attempt]
        require(read(path)['complete'] and read(path)['baseline_passed'], f'{key}: latest attempt incomplete')
        rows = validate_shard(plan_dir, plan, key, path.parent / 'session.sqlite', complete=True)
        meta = read(path)
        provenance[key] = {name: meta.get(name) for name in ('attempt', 'restored_from_attempt', 'restored_outcomes')}
        with closing(sqlite3.connect(destination / f"{entry['session']}.sqlite")) as connection, connection:
            connection.executemany('insert into work_results (' + RESULT_COLUMNS + ') values (?,?,?,?,?)', rows)
        print(f'{key}: merged {len(rows)} verified disjoint outcomes from attempt {attempt}', flush=True)
    write(destination / 'provenance.json', {'plan_sha256': digest(plan_path), 'revision': plan['revision'],
                                          'batches': len(plan['shards']), 'memory_mb': MEMORY_MB,
                                          'sources': provenance})


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    plan = commands.add_parser('plan')
    plan.add_argument('--out', type=Path, required=True)
    shard = commands.add_parser('shard')
    shard.add_argument('--plan', type=Path, required=True)
    shard.add_argument('--key', required=True)
    shard.add_argument('--out', type=Path, required=True)
    shard.add_argument('--resume', type=Path, required=True)
    collect = commands.add_parser('merge')
    collect.add_argument('--plan', type=Path, required=True)
    collect.add_argument('--shards', type=Path, required=True)
    collect.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'plan':
        make_plan(args.out.resolve())
    elif args.command == 'shard':
        execute_shard(args.plan.resolve(), args.key, args.out.resolve(), args.resume.resolve())
    else:
        merge(args.plan.resolve(), args.shards.resolve(), args.out.resolve())


if __name__ == '__main__':
    main()
