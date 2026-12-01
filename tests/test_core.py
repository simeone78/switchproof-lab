import json
import sys
import tempfile
import unittest
from pathlib import Path

from switchproof.core import compare, load, record_test, save, snapshot, file_inventory
from switchproof.demo import fixtures
from switchproof.report import render_html


class TestContinuity(unittest.TestCase):
    def test_healthy_demo_passes_but_is_synthetic(self):
        d = fixtures()
        r = compare(d['healthy-before'], d['healthy-after'])
        self.assertEqual(r['summary'], {'pass': 6, 'fail': 0, 'warn': 0})
        self.assertEqual(r['mode'], 'synthetic')

    def test_risk_demo_catches_lost_goal_decision_claim_and_drift(self):
        d = fixtures()
        r = compare(d['risk-before'], d['risk-after'])
        self.assertGreaterEqual(r['summary']['fail'], 3)
        self.assertEqual(next(c for c in r['checks'] if c['id'] == 'code')['status'], 'warn')

    def test_html_is_bilingual_and_escaped(self):
        d = fixtures()
        d['healthy-after']['requested_model'] = '<script>alert(1)</script>'
        s = render_html(compare(d['healthy-before'], d['healthy-after']), 'it')
        self.assertIn('data-it=', s)
        self.assertIn("setLanguage(\"it\")", s)
        self.assertNotIn('<script>alert(1)</script>', s)
        self.assertIn('&lt;script&gt;', s)
        self.assertIn('DEMO SINTETICA', s)

    def test_source_inventory_excludes_private_hidden_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / 'source.py').write_text('a = 1')
            (r / '.env').write_text('secret')
            (r / '.venv').mkdir()
            (r / '.venv' / 'x.py').write_text('sensitive')
            (r / 'alias.py').symlink_to('source.py')
            self.assertEqual(set(file_inventory(r)), {'source.py'})

    def test_schema_rejects_completed_pending_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                snapshot(root=Path(tmp), goal='G', model='A', decisions=[], completed=['x'], pending=['x'])

    def test_no_silent_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'one.json'
            s = snapshot(root=Path(tmp), goal='G', model='A', decisions=[], completed=[], pending=[])
            save(p, s)
            with self.assertRaises(FileExistsError):
                save(p, s)
            self.assertEqual(load(p)['state']['goal'], 'G')

    def test_new_completion_requires_fresh_real_test_linked_to_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / 'module.py'
            file.write_text('x = 1\n')
            before = snapshot(root=root, goal='G', model='A', decisions=['stdlib'], completed=[], pending=['impl'])
            file.write_text('x = 2\n')
            after = snapshot(root=root, goal='G', model='B', decisions=['stdlib'], completed=['impl'], pending=[])
            r = compare(before, after)
            self.assertEqual(next(c for c in r['checks'] if c['id'] == 'claims')['status'], 'fail')
            self.assertEqual(next(c for c in r['checks'] if c['id'] == 'code')['status'], 'warn')
            tested, code = record_test(after, root=root, command=[sys.executable, '-c', 'assert 2+2 == 4'], name='unit', verifies=['impl'])
            self.assertEqual(code, 0)
            verified = compare(before, tested)
            self.assertEqual(verified['summary'], {'pass': 6, 'fail': 0, 'warn': 0})
            file.write_text('x = 3\n')
            new = snapshot(root=root, goal='G', model='B', decisions=['stdlib'], completed=['impl'], pending=[])
            new['tests'] = tested['tests']
            drift = compare(before, new)
            self.assertEqual(next(c for c in drift['checks'] if c['id'] == 'claims')['status'], 'fail')
            self.assertEqual(next(c for c in drift['checks'] if c['id'] == 'code')['status'], 'warn')

    def test_capture_rejects_stale_snapshot_before_running_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / 'a.py'
            f.write_text('x=1')
            s = snapshot(root=root, goal='G', model='A', decisions=[], completed=[], pending=[])
            f.write_text('x=2')
            with self.assertRaises(ValueError):
                record_test(s, root=root, command=[sys.executable, '-c', 'print("should not run")'], name='x', verifies=[])

    def test_timeout_is_non_passing_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s = snapshot(root=root, goal='G', model='A', decisions=[], completed=[], pending=[])
            tested, code = record_test(s, root=root, command=[sys.executable, '-c', 'import time;time.sleep(1)'], name='timeout', verifies=[], timeout=0.01)
            self.assertEqual(code, 124)
            self.assertEqual(tested['tests'][0]['exit_code'], 124)


if __name__ == '__main__':
    unittest.main()
