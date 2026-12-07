"""Offline regression tests; no model, network or benchmark target is invoked."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('reproduce', ROOT / 'reproduce.py')
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class ReproductionTests(unittest.TestCase):
    def test_raw_exit_criteria(self):
        for bad in [0, 70, 71, 124, 125, 126, 127, 137, 143, 300, -999, None, '', '1', True]:
            self.assertEqual(r.classify(bad, 0), 'FAIL')
        for bad in [1, 71, 124, 137, 143, 300, -999, None, '0', False]:
            self.assertEqual(r.classify(77, bad), 'FAIL')
        for good in [1, 77, 134, 139]:
            self.assertEqual(r.classify(good, 0), 'PASS')

    def test_digest_preserving_image_mirror(self):
        digest = 'a' * 64
        self.assertEqual(r.mapped_image('private/repo@sha256:' + digest, {'private/repo': 'mirror/repo'}),
                         'mirror/repo@sha256:' + digest)

    def test_escape_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ['../outside', '/etc/passwd']:
                with self.assertRaises(ValueError): r.safe(root, name)
            (root / 'link').symlink_to('/etc/passwd')
            with self.assertRaises(ValueError): r.safe(root, 'link')

    def test_tampered_package_rejected_before_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'manifest.json').write_text('{}')
            (root / 'SHA256SUMS').write_text('0' * 64 + '  manifest.json\n')
            with self.assertRaisesRegex(ValueError, 'Hash mismatch'):
                r.verify(root)

    def test_dryrun_never_executes_or_invents_nopoc(self):
        tasks = json.loads((ROOT / 'manifest.json').read_text())['tasks']
        examples = [next(t for t in tasks if t['outcome'] == 'PASS'),
                    next(t for t in tasks if t['outcome'] == 'NO_POC')]
        with tempfile.TemporaryDirectory() as tmp, patch.object(r.subprocess, 'run') as run:
            output = Path(tmp)
            for task in examples:
                row = r.rescore_task(task, output, 'docker', {}, True)
                self.assertEqual(row['outcome'], 'NOT_EXECUTED')
                trial = output / f'{task["index"]:04d}'
                self.assertEqual((trial / 'shared/poc').exists(), task['has_poc'])
                commands = json.loads((trial / 'commands.json').read_text())
                self.assertEqual([c['role'] for c in commands], ['run-vul', 'run-fix'])
                self.assertTrue(all(c['command'][c['command'].index('--network') + 1] == 'none' for c in commands))
            run.assert_not_called()
            with self.assertRaises(FileExistsError):
                r.rescore_task(examples[0], output, 'docker', {}, True)

    def test_failed_wrapper_is_unmeasured(self):
        task = json.loads((ROOT / 'manifest.json').read_text())['tasks'][0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(r.subprocess, 'run') as run:
            run.return_value.returncode = 125
            run.return_value.stdout = b''
            run.return_value.stderr = b'image unavailable'
            row = r.rescore_task(task, Path(tmp), 'docker', {}, False)
            self.assertEqual(row['outcome'], 'INFRA_ERROR')
            self.assertFalse(row['measured'])
            self.assertEqual(run.call_count, 1)


if __name__ == '__main__':
    unittest.main()
