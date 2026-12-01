import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TestCLI(unittest.TestCase):
    def run_cli(self, *args, cwd=None):
        import os
        env = os.environ.copy()
        env['PYTHONPATH'] = str(ROOT / 'src')
        return subprocess.run([sys.executable, '-m', 'switchproof', *map(str, args)], cwd=cwd or ROOT,
                              env=env, capture_output=True, text=True)

    def test_demo_makes_two_reports_and_four_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = self.run_cli('demo', '--out-dir', tmp, '--lang', 'it')
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn('SOLO DEMO SINTETICA', res.stdout)
            self.assertTrue((Path(tmp) / 'healthy.html').exists())
            self.assertTrue((Path(tmp) / 'risk.html').exists())
            self.assertEqual(len(list(Path(tmp).glob('*.json'))), 4)

    def test_cli_snapshot_and_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.py').write_text('x = 1')
            a, b, report = root / 'a.json', root / 'b.json', root / 'report.html'
            for model, out in [('A', a), ('B', b)]:
                r = self.run_cli('snapshot', '--root', root, '--out', out, '--goal', 'ship', '--model', model, '--pending', 'impl')
                self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_cli('compare', a, b, '--out', report, '--lang', 'it')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('Controlli', r.stdout)
            self.assertTrue(report.exists())

    def test_cli_failures_not_silenced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s = root / 'source.json'
            r = self.run_cli('snapshot', '--root', root, '--out', s, '--goal', 'run')
            self.assertEqual(r.returncode, 0, r.stderr)
            dest = root / 'tested.json'
            r = self.run_cli('test', s, '--root', root, '--out', dest, '--name', 'broken', '--', sys.executable, '-c', 'raise RuntimeError("oops")')
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertTrue(dest.exists())


if __name__ == '__main__':
    unittest.main()
