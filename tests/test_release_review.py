"""Independent release-review regression tests for SwitchProof Lab v0.3.0.
Run from repository root: PYTHONPATH=src python3 /path/to/this_file.py -v
Synthetic input only. Writes only to temporary directories; does not read local logs.
Tests express release acceptance requirements, not the current implementation.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from switchproof.events import (
    apply_privacy_filter, process_events, sign_provenance, verify_provenance,
)


def digest(obj):
    # Exact canonicalization of the local continuity adapter.
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def event(kind, data, previous_hash='0' * 64):
    e = {'utc': '2026-11-26T10:00:00+00:00', 'kind': kind,
         'docs_sha256': {}, 'git': {}, 'data': data, 'previous_hash': previous_hash}
    e['hash'] = digest(e)
    return e


def manifest():
    return {'files': {'src/cafè.py': {'sha256': 'a' * 64, 'bytes': 10}},
            'excluded': [], 'complete': True}


class ReleaseReview(unittest.TestCase):
    def test_01_valid_adapter_chain(self):
        e = event('hook_SessionStart', {'session_ref': 'abcdef123456'})
        m = manifest()
        f = event('code_checkpoint', {'code_manifest': m, 'manifest_sha256': digest(m)}, e['hash'])
        self.assertEqual(len(process_events([e, f])), 2)

    def test_02_reject_tampered_payload_without_rehash(self):
        e = event('test_run', {'exit_code': 1})
        e['data']['exit_code'] = 0
        with self.assertRaises(ValueError):
            process_events([e])

    def test_03_reject_non_hex_digest(self):
        e = event('hook_SessionStart', {})
        e['hash'] = 'z' * 64
        with self.assertRaises(ValueError):
            process_events([e])

    def test_04_reject_bad_nested_manifest(self):
        e = event('code_checkpoint', {'code_manifest': manifest(), 'manifest_sha256': '0' * 64})
        with self.assertRaises(ValueError):
            process_events([e])

    def test_05_reject_bad_test_manifest_digest(self):
        m = manifest()
        e = event('test_run', {'exit_code': 0, 'code_manifest_before': m,
                               'code_manifest_after': m, 'code_sha256_before': digest(m),
                               'code_sha256_after': '0' * 64})
        with self.assertRaises(ValueError):
            process_events([e])

    def test_06_cli_does_not_leak_nested_private_data(self):
        marker = 'SYNTHETIC_CONFIDENTIAL_PAYLOAD'
        path = '/home/' + 'example/private.py'
        e = event('test_run', {'exit_code': 0, 'name': {'prompt': marker},
                              'session_ref': 'RAW-ID-123',
                              'code_manifest_before': {'files': {path: {'sha256': 'a' * 64}}}})
        with tempfile.TemporaryDirectory() as d:
            p, out = Path(d)/'input.jsonl', Path(d)/'out.json'
            p.write_text(json.dumps(e)+'\n', encoding='utf-8')
            r = subprocess.run([sys.executable, '-m', 'switchproof', 'events', '--input', str(p),
                                '--out', str(out), '--lang', 'it'], capture_output=True, text=True)
            text = out.read_text(encoding='utf-8') if out.exists() else ''
            # A malformed unsafe event may be rejected entirely; either path must not expose secrets.
            for value in (marker, path, 'RAW-ID-123'):
                self.assertNotIn(value, text)
                self.assertNotIn(value, r.stdout + r.stderr)
            if r.returncode != 0:
                self.assertFalse(out.exists(), 'No partial report on rejection')
            else:
                json.loads(text)

    def test_07_preserve_requested_switch_metadata(self):
        e = event('hook_PostModelSwitch', {'from_model': 'model-A', 'to_model': 'model-B',
                                            'session_ref': 'abcdef123456'})
        safe = json.dumps(process_events([e]))
        self.assertIn('model-A', safe)
        self.assertIn('model-B', safe)

    def test_08_privacy_preserves_valid_hash(self):
        # A SHA-256 digest is not a base64 credential merely because it is long.
        h = 'a' * 64
        self.assertEqual(apply_privacy_filter([{'hash': h}])[0]['hash'], h)

    def test_09_custom_pattern_applies_to_values(self):
        marker = 'custom-sensitive-marker'
        out = apply_privacy_filter([{'name': marker}], additional_patterns={marker})
        self.assertNotIn(marker, json.dumps(out))

    def test_10_hmac_rejects_empty_key(self):
        e = event('test_run', {'exit_code': 0})
        with self.assertRaises(ValueError):
            sign_provenance([e], b'')

    def test_11_hmac_valid_and_tampered(self):
        e = event('test_run', {'exit_code': 0})
        key = b'x' * 32  # test-only deterministic key
        record = sign_provenance([e], key)
        self.assertTrue(verify_provenance([e], key, record['signature']))
        e['data']['exit_code'] = 1
        self.assertFalse(verify_provenance([e], key, record['signature']))


if __name__ == '__main__':
    unittest.main()
