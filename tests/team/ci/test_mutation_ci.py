"""Offline proof that bounded mutation batches cannot omit, duplicate or substitute outcomes."""
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import check_mutation_gate as gate
import mutation_ci as ci


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.plan_dir = self.root / 'plan'
        self.plan_dir.mkdir()
        self.shards = self.root / 'shards'
        self.shards.mkdir()
        self.output = self.root / 'merged'
        (self.root / 'source.py').write_text('original source')
        for name in ('racks.py', 'devices.py'):
            path = self.root / 'netbox/dcim/models' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('original ' + name)
        self.plan = {'counts': gate.EXPECTED, 'engine': ci.ENGINE, 'revision': 'fixture',
                     'memory_mb': ci.MEMORY_MB, 'inputs': {'source.py': ci.digest(self.root / 'source.py')},
                     'shards': {}}
        for session, count in gate.EXPECTED.items():
            with closing(sqlite3.connect(self.plan_dir / f'{session}.sqlite')) as db, db:
                db.executescript('''
                    create table work_items (job_id text primary key);
                    create table mutation_specs (module_path text, operator_name text, operator_args text,
                        occurrence int, start_pos_row int, start_pos_col int, end_pos_row int, end_pos_col int,
                        definition_name text, job_id text primary key);
                    create table work_results (worker_outcome text, output text, test_outcome text,
                        diff text, job_id text primary key);
                ''')
                for n in range(count):
                    job = f'{session}-{n}'
                    db.execute('insert into work_items values (?)', (job,))
                    db.execute('insert into mutation_specs values (?,?,?,?,?,?,?,?,?,?)',
                               ('model.py', 'core/NumberReplacer', '{}', n, n, 0, n, 1, 'rule', job))
            for start in range(0, count, 16):
                key = f'{session}-{start // 16:02d}'
                self.plan['shards'][key] = {'session': session,
                                            'jobs': [f'{session}-{n}' for n in range(start, min(start + 16, count))]}
        ci.write(self.plan_dir / 'plan.json', self.plan)
        self.patch_root = patch.object(ci, 'ROOT', self.root)
        self.patch_root.start()
        self.addCleanup(self.patch_root.stop)
        self.patch_env = patch.dict(os.environ, GITHUB_SHA='fixture', GITHUB_RUN_ATTEMPT='1')
        self.patch_env.start()
        self.addCleanup(self.patch_env.stop)
        for key, entry in self.plan['shards'].items():
            target = self.shards / key
            target.mkdir()
            ci.copy_database(self.plan_dir / (entry['session'] + '.sqlite'), target / 'session.sqlite')
            with closing(sqlite3.connect(target / 'session.sqlite')) as db, db:
                all_jobs = [r[0] for r in db.execute('select job_id from work_items')]
                for job in all_jobs:
                    if job not in entry['jobs']:
                        for table in ('work_items', 'mutation_specs'):
                            db.execute(f'delete from {table} where job_id=?', (job,))
                    else:
                        db.execute('insert into work_results values (?,?,?,?,?)', ('NORMAL', '', 'KILLED', '', job))
            ci.write(target / 'result.json', {'key': key, 'attempt': 1, 'memory_mb': ci.MEMORY_MB,
                     'plan_sha256': ci.digest(self.plan_dir / 'plan.json'), 'baseline_passed': True, 'complete': True})

    def collect(self):
        with redirect_stdout(io.StringIO()):
            ci.merge(self.plan_dir, self.shards, self.output)
            return gate.evaluate(self.output)

    def change_metadata(self, field, value):
        path = self.shards / 'racks-00/result.json'
        data = ci.read(path)
        data[field] = value
        ci.write(path, data)

    def test_all_19_batches_merge_to_exact_296_outcomes(self):
        self.assertEqual(len(self.plan['shards']), 19)
        self.assertTrue(self.collect())

    def test_missing_batch_rejected(self):
        (self.shards / 'racks-00/result.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            self.collect()

    def test_wrong_plan_hash_rejected(self):
        self.change_metadata('plan_sha256', 'different')
        with self.assertRaisesRegex(ValueError, 'different plan'):
            self.collect()

    def test_changed_source_rejected(self):
        (self.root / 'source.py').write_text('modified source')
        with self.assertRaisesRegex(ValueError, 'Source/test/config'):
            self.collect()

    def test_duplicate_artifact_rejected(self):
        shutil.copytree(self.shards / 'racks-00', self.shards / 'duplicate')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.collect()

    def test_mutation_spec_substitution_rejected(self):
        with closing(sqlite3.connect(self.shards / 'racks-00/session.sqlite')) as db, db:
            db.execute('update mutation_specs set operator_name="different"')
        with self.assertRaisesRegex(ValueError, 'specification'):
            self.collect()

    def test_missing_outcome_rejected(self):
        with closing(sqlite3.connect(self.shards / 'racks-00/session.sqlite')) as db, db:
            db.execute('delete from work_results where job_id="racks-0"')
        with self.assertRaisesRegex(ValueError, 'missing outcomes'):
            self.collect()

    def test_no_baseline_rejected(self):
        self.change_metadata('baseline_passed', False)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.collect()

    def test_newest_incomplete_attempt_cannot_use_old_pass(self):
        shutil.copytree(self.shards / 'racks-00', self.shards / 'retry')
        path = self.shards / 'retry/result.json'
        meta = ci.read(path)
        meta.update(attempt=2, complete=False)
        ci.write(path, meta)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.collect()

    def test_earlier_incomplete_attempt_preserved_but_not_counted_twice(self):
        self.change_metadata('complete', False)
        shutil.copytree(self.shards / 'racks-00', self.shards / 'retry')
        path = self.shards / 'retry/result.json'
        meta = ci.read(path)
        meta.update(attempt=2, complete=True)
        ci.write(path, meta)
        self.assertTrue(self.collect())

    def test_engine_failure_retains_checkpoint_and_restores_source(self):
        process = Mock()

        def fail():
            (self.root / 'netbox/dcim/models/racks.py').write_text('mutated')
            return 23
        process.poll.side_effect = fail
        target = self.root / 'execution'
        with patch('importlib.metadata.version', return_value=ci.ENGINE), patch('subprocess.run'), \
                patch('subprocess.Popen', return_value=process), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'engine exited'):
                ci.execute_shard(self.plan_dir, 'racks-00', target, self.root / 'no-checkpoint')
        self.assertEqual((self.root / 'netbox/dcim/models/racks.py').read_text(), 'original racks.py')
        self.assertFalse(ci.read(target / 'result.json')['complete'])
        self.assertTrue(ci.read(target / 'result.json')['baseline_passed'])

    def test_wrong_workflow_revision_rejected(self):
        with patch.dict(os.environ, GITHUB_SHA='other'):
            with self.assertRaisesRegex(ValueError, 'revision'):
                ci.verify_plan(self.plan)

    def test_resume_preserves_completed_outcomes_and_executes_only_pending_jobs(self):
        checkpoint = self.root / 'resume/first-attempt'
        shutil.copytree(self.shards / 'racks-00', checkpoint)
        meta = ci.read(checkpoint / 'result.json')
        meta['complete'] = False
        ci.write(checkpoint / 'result.json', meta)
        with closing(sqlite3.connect(checkpoint / 'session.sqlite')) as db, db:
            db.execute('delete from work_results where job_id not in ("racks-0", "racks-1")')
            db.execute('update work_results set output="previous execution"')
        before = ci.digest(checkpoint / 'session.sqlite')
        target = self.root / 'execution'
        process = Mock()

        def finish_pending():
            with closing(sqlite3.connect(target / 'session.sqlite')) as db, db:
                self.assertEqual(db.execute('select count(*) from work_results').fetchone()[0], 2)
                missing = [r[0] for r in db.execute(
                    'select job_id from work_items where job_id not in (select job_id from work_results)')]
                for job in missing:
                    db.execute('insert into work_results values (?,?,?,?,?)',
                               ('NORMAL', 'new execution', 'KILLED', '', job))
            return 0

        process.poll.side_effect = finish_pending
        with patch.dict(os.environ, GITHUB_RUN_ATTEMPT='2'), \
                patch('importlib.metadata.version', return_value=ci.ENGINE), patch('subprocess.run') as baseline, \
                patch('subprocess.Popen', return_value=process), redirect_stdout(io.StringIO()):
            ci.execute_shard(self.plan_dir, 'racks-00', target, self.root / 'resume')
        self.assertEqual(baseline.call_count, 2)
        self.assertTrue(ci.read(target / 'result.json')['complete'])
        self.assertEqual(ci.read(target / 'result.json')['restored_outcomes'], 2)
        self.assertEqual(ci.digest(checkpoint / 'session.sqlite'), before)


@unittest.skipUnless(os.name == 'posix', 'POSIX resource limits')
class ResourceTests(unittest.TestCase):
    def test_baseline_can_run_but_memory_exhaustion_cannot_kill_controller(self):
        helper = str(Path(__file__).with_name('bounded_exec.py'))
        healthy = subprocess.run([sys.executable, helper, '256', sys.executable, '-c', 'print("OK")'],
                                 capture_output=True, timeout=10)
        self.assertEqual(healthy.returncode, 0)
        hungry = subprocess.run([sys.executable, helper, '256', sys.executable,
                                 '-c', 'data=bytearray(512*1024*1024)'], capture_output=True, timeout=10)
        self.assertNotEqual(hungry.returncode, 0)
        self.assertIn(b'MemoryError', hungry.stderr)


if __name__ == '__main__':
    unittest.main()
