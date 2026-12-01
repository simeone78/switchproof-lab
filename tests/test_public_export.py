"""Regression tests for structural separation of local and publication data."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from switchproof.events import process_events, process_events_with_privacy, apply_privacy_filter
from switchproof.public_export import project_public_events


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


def event(kind, data, previous='0' * 64, **extra):
    obj = {'kind': kind, 'utc': '2026-11-30T10:00:00+00:00', 'data': data,
           'previous_hash': previous, **extra}
    obj['hash'] = digest(obj)
    return obj


class PublicExportTests(unittest.TestCase):
    def test_public_does_not_copy_free_text_or_hex_labels(self):
        markers = ['Budget Q4 8700 EUR', 'ACME-73926', '0123456789abcdef' * 4,
                   'run /' + 'home/demo/work.py', 'team-Delta']
        raw = event('test_run', {'name': markers[0], 'session_ref': markers[1],
                                 'executable': markers[2], 'attribution': markers[3],
                                 'requested_model_hint': markers[4], 'exit_code': 0})
        result = project_public_events([raw])
        out = json.dumps(result)
        for marker in markers + [raw['utc'], raw['hash']]:
            self.assertNotIn(marker, out)
        self.assertEqual(result['events'][0]['test_process'], 'exit_zero')
        self.assertFalse(result['upstream_independently_verified'])

    def test_aliases_preserve_relationships_without_cross_namespace(self):
        a = event('hook_SessionStart', {'session_ref': 'alpha', 'model': 'model-A'})
        b = event('hook_PostModelSwitch', {'session_ref': 'alpha', 'from_model': 'model-A',
                  'to_model': 'model-B', 'observed_upstream': 'model-B'}, a['hash'])
        c = event('hook_Stop', {'session_ref': 'beta'}, b['hash'])
        x, y, z = project_public_events([a,b,c])['events']
        self.assertEqual(x['session_alias'], y['session_alias'])
        self.assertNotEqual(x['session_alias'], z['session_alias'])
        self.assertEqual(x['model_alias'], y['from_model_alias'])
        self.assertNotEqual(y['from_model_alias'], y['to_model_alias'])
        self.assertNotEqual(y['to_model_alias'], y['reported_upstream_alias'])

    def test_nested_scalar_objects_are_removed_locally(self):
        raw = event('test_run', {'name': {'note': 'Budget Q4 8700 EUR'}}, requested_model_hint={'note': 'Budget Q4 8700 EUR'})
        self.assertNotIn('Budget Q4', json.dumps(process_events([raw])))

    def test_local_filter_redacts_unrecognised_session_and_hex_label(self):
        result = apply_privacy_filter([{'data': {'session_ref': 'ACME-73926', 'name': 'a' * 64}, 'hash': 'a' * 64}])[0]
        self.assertEqual(result['data']['session_ref'], '[REDACTED]')
        self.assertEqual(result['data']['name'], '[REDACTED]')
        self.assertEqual(result['hash'], 'a' * 64)

    def test_validation_shared_with_hmac_pipeline(self):
        with self.assertRaises(ValueError):
            process_events_with_privacy([event('test_run', ['Budget Q4 8700 EUR'])])

    def test_top_level_test_manifest_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            process_events([event('test_run', {}, code_manifest_before={'files': {}}, code_sha256_before='a'*64)])

    def test_digest_cannot_be_borrowed_from_other_scope(self):
        m = {'files': {}}
        with self.assertRaises(ValueError):
            process_events([event('code_checkpoint', {'code_manifest': m}, manifest_sha256=digest(m))])

    def test_redacted_mapping_keys_do_not_collide(self):
        prefix = '/' + 'home/demo/'
        raw = {'name': {prefix+'a': 1, prefix+'b': 2, '[REDACTED]': 3}}
        out = apply_privacy_filter([raw])[0]['name']
        self.assertEqual(sorted(out.values()), [1,2,3])
        self.assertNotIn(prefix, json.dumps(out))

    def test_local_adapter_fields_retained(self):
        m = {'files': {}, 'complete': True, 'excluded': []}
        raw = event('code_checkpoint', {'model': 'model-A', 'code_manifest': m, 'manifest_sha256': digest(m)})
        result = process_events([raw])[0]['data']
        self.assertEqual(result['model'], 'model-A')
        self.assertEqual(result['code_manifest'], m)

    def test_cli_public_and_no_overwrite(self):
        raw = event('test_run', {'name': 'Budget Q4 8700 EUR', 'exit_code': 1})
        with tempfile.TemporaryDirectory() as d:
            inp, out = Path(d)/'in.jsonl', Path(d)/'out.json'
            inp.write_text(json.dumps(raw)+'\n', encoding='utf-8')
            cmd = [sys.executable, '-m', 'switchproof', 'events', '--input', str(inp), '--out', str(out), '--public']
            first = subprocess.run(cmd, capture_output=True, timeout=20)
            self.assertEqual(first.returncode, 0, first.stderr)
            orig = out.read_bytes()
            self.assertNotIn(b'Budget Q4', orig)
            self.assertEqual(json.loads(orig)['events'][0]['test_process'], 'exit_nonzero')
            second = subprocess.run(cmd, capture_output=True, timeout=20)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(out.read_bytes(), orig)
