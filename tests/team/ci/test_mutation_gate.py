"""Offline regression checks for session completeness and fail-fast mutation runners."""
import importlib.util
import io
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing, contextmanager, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('mutation_gate', HERE / 'check_mutation_gate.py')
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class MutationGateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / 'results'
        self.directory.mkdir()
        for name, count in GATE.EXPECTED.items():
            with self.database(name) as connection:
                connection.executescript('''
                    create table work_items (job_id text primary key);
                    create table mutation_specs (
                        job_id text primary key, operator_name text, start_pos_row int, start_pos_col int
                    );
                    create table work_results (job_id text primary key, test_outcome text, worker_outcome text);
                ''')
                for number in range(count):
                    job = str(number)
                    connection.execute('insert into work_items values (?)', (job,))
                    connection.execute('insert into mutation_specs values (?, ?, ?, 0)',
                                       (job, 'core/NumberReplacer', number))
                    connection.execute('insert into work_results values (?, ?, ?)', (job, 'KILLED', 'NORMAL'))

    @contextmanager
    def database(self, name='racks'):
        with closing(sqlite3.connect(self.directory / f'{name}.sqlite')) as connection, connection:
            yield connection

    def verdict(self, minimum=95):
        with redirect_stdout(io.StringIO()) as output:
            passed = GATE.evaluate(self.directory, minimum)
        return passed, output.getvalue()

    def test_complete_killed_sessions_pass(self):
        passed, output = self.verdict()
        self.assertTrue(passed)
        self.assertIn('total=296/296', output)

    def test_each_missing_session_fails_without_creating_it(self):
        for name in GATE.EXPECTED:
            with self.subTest(name=name):
                path = self.directory / f'{name}.sqlite'
                saved = path.read_bytes()
                path.unlink()
                self.assertFalse(self.verdict()[0])
                self.assertFalse(path.exists())
                path.write_bytes(saved)

    def test_wrong_session_count_fails(self):
        with self.database() as connection:
            for table in ('work_items', 'mutation_specs', 'work_results'):
                connection.execute(f'delete from {table} where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_pending_result_fails(self):
        with self.database() as connection:
            connection.execute('delete from work_results where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_equal_counts_with_mismatched_job_identity_fail(self):
        with self.database() as connection:
            connection.execute('update work_results set job_id="orphan" where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_extra_session_fails(self):
        shutil.copy2(self.directory / 'racks.sqlite', self.directory / 'shard.sqlite')
        self.assertFalse(self.verdict()[0])

    def test_nonterminal_outcome_fails(self):
        with self.database() as connection:
            connection.execute('update work_results set test_outcome="INCOMPETENT" where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_exception_worker_cannot_count_as_killed(self):
        with self.database() as connection:
            connection.execute('update work_results set worker_outcome="EXCEPTION" where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_corrupt_session_fails(self):
        (self.directory / 'racks.sqlite').write_bytes(b'not a database')
        self.assertFalse(self.verdict()[0])

    def test_four_documented_equivalents_preserve_score(self):
        with self.database() as connection:
            connection.execute('update work_results set test_outcome="SURVIVED" where cast(job_id as int)<4')
            connection.execute('update mutation_specs set operator_name="netbox_rules/Example" where job_id="0"')
        register = ['racks:0:0:netbox_rules/Example']
        register += [f'racks:{n}:0:core/NumberReplacer' for n in (1, 2, 3)]
        (self.directory.parent / 'equivalent_mutants.txt').write_text('\n'.join(register))
        passed, output = self.verdict()
        self.assertTrue(passed)
        self.assertIn('killed=292 equivalent_survivors=4', output)
        self.assertIn('raw_score=98.65% score=100.0%', output)

    def test_low_score_fails(self):
        with self.database() as connection:
            connection.execute('update work_results set test_outcome="SURVIVED" where cast(job_id as int)<16')
        self.assertFalse(self.verdict()[0])

    def test_non_equivalent_custom_survivor_fails_above_score_threshold(self):
        with self.database() as connection:
            connection.execute('update work_results set test_outcome="SURVIVED" where job_id="0"')
            connection.execute('update mutation_specs set operator_name="netbox_rules/Example" where job_id="0"')
        self.assertFalse(self.verdict()[0])

    def test_nonfinite_threshold_rejected(self):
        with self.assertRaises(ValueError):
            self.verdict(float('nan'))


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'Shell execution checks require POSIX bash')
class MutationRunnerTests(unittest.TestCase):
    def test_both_scripts_stop_on_command_failures_and_restore_models(self):
        for script in ('run_mutation.sh', 'run_mutation_round2.sh'):
            for failure in ('prepare', 'baseline', 'init', 'prune', 'exec', 'report', 'rate'):
                with self.subTest(script=script, failure=failure), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    scripts = root / 'tests/team/scripts'
                    scripts.mkdir(parents=True)
                    (root / 'netbox').mkdir()
                    (root / 'tests/team/mutation').mkdir()
                    shutil.copy2(HERE.parent / 'scripts' / script, scripts / script)
                    binaries = root / 'bin'
                    binaries.mkdir()
                    trace = root / 'calls'
                    stub = '''#!/usr/bin/env bash
name="${0##*/}"
printf '%s %s\\n' "$name" "$*" >> "$TRACE"
if [[ "$name" == cosmic-ray && "$1" == "$FAILURE" ]]; then exit 23; fi
if [[ "$name" == python && "$1" == manage.py && "$FAILURE" == prepare ]]; then exit 23; fi
if [[ "$name" == python && "$1" == */prune.py && "$FAILURE" == prune ]]; then exit 23; fi
if [[ "$name" == cr-report && "$FAILURE" == report ]]; then exit 23; fi
if [[ "$name" == cr-rate && "$FAILURE" == rate ]]; then exit 23; fi
exit 0
'''
                    for name in ('cosmic-ray', 'python', 'cr-report', 'cr-rate', 'git', 'service', 'pg_isready'):
                        path = binaries / name
                        path.write_text(stub)
                        path.chmod(0o755)
                    environment = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ['PATH'],
                                       TRACE=str(trace), FAILURE=failure)
                    result = subprocess.run(['bash', str(scripts / script)], env=environment,
                                            capture_output=True, text=True, timeout=15)
                    calls = trace.read_text()
                    self.assertNotEqual(result.returncode, 0, calls)
                    self.assertIn('git checkout -q -- dcim/models/racks.py dcim/models/devices.py', calls)
                    self.assertNotIn('devices.toml', calls)
                    self.assertNotIn('devices2.toml', calls)
                    self.assertNotIn('summarize.py', calls)
                    self.assertIn('python manage.py test ../tests/team/unit --keepdb --noinput --failfast', calls)
                    if failure == 'prepare':
                        self.assertNotIn('cosmic-ray baseline', calls)
                    else:
                        self.assertLess(calls.index('python manage.py'), calls.index('cosmic-ray baseline'))
                    if failure in ('prepare', 'baseline', 'init', 'prune'):
                        self.assertNotIn('cosmic-ray exec', calls)
                    if failure in ('prepare', 'baseline', 'init', 'prune', 'exec'):
                        self.assertNotIn('cr-report ', calls)


if __name__ == '__main__':
    unittest.main()
