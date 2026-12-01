"""Independent second-round release acceptance checks; synthetic inputs only.
Run from repo root: PYTHONPATH=src python3 -m unittest discover -s tests -p test_release_review_round2.py -v
These checks express desired behavior, not a description of the current code.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from switchproof.events import process_events, apply_privacy_filter, sign_provenance


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def event(kind, data, **extra):
    e = {'utc': '2026-11-30T10:00:00+00:00', 'kind': kind,
         'docs_sha256': {}, 'git': {}, 'data': data, 'previous_hash': '0' * 64}
    e.update(extra)
    e['hash'] = digest(e)
    return e


def manifest():
    return {'files': {'src/cafè.py': {'sha256': digest('demo'), 'bytes': 10}},
            'excluded': [], 'complete': True}


class ReleaseReviewRound2(unittest.TestCase):
    def cli(self, e):
        with tempfile.TemporaryDirectory() as d:
            p, out = Path(d)/'input.jsonl', Path(d)/'out.json'
            p.write_text(json.dumps(e) + '\n', encoding='utf-8')
            r = subprocess.run([sys.executable, '-m', 'switchproof', 'events',
                                '--input', str(p), '--out', str(out)],
                               capture_output=True, text=True, timeout=20)
            result = out.read_text(encoding='utf-8') if out.exists() else ''
            if r.returncode != 0:
                self.assertFalse(out.exists(), 'No partial report on rejection')
            else:
                json.loads(result)
            return r, result

    def assert_private(self, e, *markers):
        r, result = self.cli(e)
        for marker in markers:
            self.assertNotIn(marker, result + r.stdout + r.stderr)

    def test_01_reject_uniform_fake_event_hash(self):
        for char in '0af':
            with self.subTest(char=char):
                e = event('test_run', {'exit_code': 0})
                e['hash'] = char * 64
                with self.assertRaises(ValueError):
                    process_events([e])

    def test_02_reject_missing_checkpoint_digest(self):
        with self.assertRaises(ValueError):
            process_events([event('code_checkpoint', {'code_manifest': manifest()})])

    def test_03_reject_missing_test_digest(self):
        m = manifest()
        with self.assertRaises(ValueError):
            process_events([event('test_run', {'exit_code': 0, 'code_manifest_before': m,
                                               'code_manifest_after': m,
                                               'code_sha256_after': digest(m)})])

    def test_04_reject_nested_digest_shadowed_by_top_level(self):
        m = manifest()
        e = event('code_checkpoint', {'code_manifest': m, 'manifest_sha256': '0' * 64},
                  code_manifest=m, manifest_sha256=digest(m))
        with self.assertRaises(ValueError):
            process_events([e])

    def test_05_cli_rejects_or_removes_non_object_data(self):
        marker = 'fictional meeting detail 732'
        self.assert_private(event('test_run', [marker]), marker)

    def test_06_cli_rejects_or_removes_invalid_nested_types(self):
        marker = 'fictional project budget 123'
        self.assert_private(event('test_run', {'name': {'note': marker}},
                                  requested_model_hint={'note': marker}), marker)

    def test_07_cli_does_not_export_unpseudonymised_session(self):
        marker = 'person-fictitious-1234'
        self.assert_private(event('hook_SessionStart', {'session_ref': marker}), marker)

    def test_08_custom_sensitive_mapping_key_not_exported(self):
        marker = 'marker-fictitious'
        out = apply_privacy_filter([{'name': {marker: 'hello'}}], additional_patterns={marker})
        self.assertNotIn(marker, json.dumps(out))

    def test_09_hmac_rejects_short_key(self):
        with self.assertRaises(ValueError):
            sign_provenance([event('test_run', {'exit_code': 0})], b'x')

    def test_10_adapter_tool_post_legacy_before_manifest_is_valid(self):
        # The actual adapter includes a before manifest without its own digest
        # for tool-post events, unlike test_run. Its whole event is hashed.
        m = manifest()
        e = event('code_tool_post', {'code_manifest': m, 'manifest_sha256': digest(m),
                                     'code_manifest_before': m, 'matched_pretool': True,
                                     'session_ref': 'abcdef123456', 'tool_name': 'Write'})
        self.assertEqual(len(process_events([e])), 1)

    def test_11_adapter_requested_model_metadata_survives(self):
        # Real adapter puts these fields under data, not only at the top level.
        e = event('code_tool_post', {'requested_model_hint': 'model-A',
                                     'model_hint_source': 'hook_payload_requested_model'})
        r, result = self.cli(e)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('model-A', result)
        self.assertIn('hook_payload_requested_model', result)


if __name__ == '__main__':
    unittest.main()
