"""Independent dashboard contract regressions using the actual public exporter."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from switchproof.dashboard import (load_public_json, render_html, validate_public_schema,
                                  write_report, _compute_dashboard_stats)
from switchproof.events import _compute_event_hash
from switchproof.public_export import project_public_events

ROOT = Path(__file__).resolve().parents[1]


def projection(*entries):
    events = []
    for kind, data in entries:
        event = {'kind': kind, 'data': data, 'utc': '2026-01-01T00:00:00Z',
                 'previous_hash': events[-1]['hash'] if events else '0' * 64}
        event['hash'] = _compute_event_hash(event)
        events.append(event)
    return project_public_events(events)


class DashboardContract(unittest.TestCase):
    def setUp(self):
        self.data = projection(
            ('hook_SessionStart', {'session_ref':'private-session', 'requested_model_hint':'private-model-a'}),
            ('hook_PostModelSwitch', {'session_ref':'private-session', 'from_model':'private-model-a',
             'to_model':'private-model-b', 'observed_upstream':'private-upstream'}),
            ('test_run', {'exit_code':0}), ('test_run', {'exit_code':1}), ('test_run', {}))

    def test_real_export_fields_and_alias_namespaces(self):
        self.assertTrue(validate_public_schema(self.data))
        stats = _compute_dashboard_stats(self.data['events'])
        self.assertEqual((stats['requested'],stats['upstreams'],stats['sessions']), (2,1,1))
        page = render_html(self.data)
        self.assertIn('model-1 → model-2', page)
        self.assertIn('upstream-1', page)
        for marker in ('private-session','private-model-a','private-upstream'):
            self.assertNotIn(marker,page)

    def test_no_known_outcomes_not_perfect_rate(self):
        for data in (projection(), projection(('test_run', {}))):
            with self.subTest(data=data):
                self.assertIsNone(_compute_dashboard_stats(data['events'])['pass_rate'])
                self.assertNotIn('<strong>100.0%</strong>',render_html(data))
                self.assertIn('<strong>—</strong>',render_html(data))

    def test_rate_excludes_unknown_but_counts_it(self):
        stats = _compute_dashboard_stats(self.data['events'])
        self.assertEqual((stats['test_pass'],stats['test_fail'],stats['test_unknown'],stats['pass_rate']), (1,1,1,50))

    def test_all_model_alias_fields_recognised(self):
        data = projection(('hook_SessionStart', {'model':'a','requested_model':'b','requested_model_hint':'c'}))
        self.assertEqual(_compute_dashboard_stats(data['events'])['requested'],3)

    def test_invalid_top_level_flags_and_extra_fields(self):
        for changes in ({'source_chain_checked_locally':1}, {'upstream_independently_verified':True}, {'private':'marker'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                render_html({**self.data, **changes})

    def test_unknown_row_keys_rejected_without_leak(self):
        data = copy.deepcopy(self.data)
        data['events'][0]['private-note-934'] = 'secret-budget-612'
        with self.assertRaises(ValueError) as ctx:
            render_html(data)
        self.assertNotIn('private-note-934', str(ctx.exception))
        self.assertNotIn('secret-budget-612', str(ctx.exception))

    def test_reject_bad_alias_and_nested_values(self):
        for field,value in [('session_alias','arbitrary-private-label'),('model_alias',{'note':'x'}),('reported_upstream_alias','model-1'),('kind',[]),('model_hint_source','arbitrary')]:
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                data = copy.deepcopy(self.data)
                data['events'][0][field] = value
                render_html(data)

    def test_indices_must_be_contiguous_exact_integers(self):
        for value in (True, '1', 0, 2, 1.0):
            data = copy.deepcopy(self.data)
            data['events'][0]['index'] = value
            with self.subTest(value=value),self.assertRaises(ValueError):
                render_html(data)

    def test_kind_specific_fields_and_booleans(self):
        for changes in ({'test_process':'exit_zero'}, {'tool_name':'Bash'}, {'code_digest_equal':True}):
            data = copy.deepcopy(self.data)
            data['events'][0].update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                render_html(data)
        data = projection(('code_tool_post', {'matched_pretool':True,'target_in_scope':False,'tool_name':'Read'}))
        self.assertTrue(validate_public_schema(data))
        data['events'][0]['matched_pretool'] = 1
        with self.assertRaises(ValueError): render_html(data)

    def test_unknown_kind_from_exporter_allowed(self):
        data = projection(('future_custom_hook', {'session_ref':'raw'}))
        self.assertEqual(data['events'][0]['kind'],'unknown')
        self.assertTrue(validate_public_schema(data))

    def test_partial_switch_has_no_invented_target(self):
        data = projection(('hook_PreModelSwitch', {'from_model':'a'}))
        page = render_html(data)
        self.assertIn('model-1 → —',page)
        self.assertNotIn('model-2',page)

    def test_projection_claim_not_presented_as_verification(self):
        page = render_html(self.data)
        self.assertIn('Input declares',page)
        self.assertIn('does not reverify',page)
        self.assertIn('Local report',page)
        self.assertNotIn('Synthetic demonstration dashboard',page)

    def test_invalid_input_no_output_and_no_raw_error(self):
        data = copy.deepcopy(self.data)
        data['events'][0]['session_alias'] = 'arbitrary-confidential-123'
        with tempfile.TemporaryDirectory() as d:
            inp,out = Path(d)/'input.json',Path(d)/'output.html'
            inp.write_text(json.dumps(data),encoding='utf-8')
            result = subprocess.run([sys.executable,'-m','switchproof','dashboard','--input',str(inp),'--out',str(out)],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,3)
            self.assertFalse(out.exists())
            self.assertNotIn('arbitrary-confidential-123',result.stdout+result.stderr)

    def test_duplicate_json_keys_and_nan_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            inp = Path(d)/'input.json'
            for raw in ('{"schema":"a","schema":"b"}', '{"schema":NaN}'):
                inp.write_text(raw,encoding='utf-8')
                with self.subTest(raw=raw),self.assertRaises(ValueError): load_public_json(inp)

    def test_demos_are_reproducible_from_synthetic_exporter(self):
        spec = importlib.util.spec_from_file_location('demo_generator', ROOT/'examples/generate_dashboard_demo.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for filename, risk, lang in [('dashboard.html',False,'en'),('dashboard-it.html',False,'it'),('dashboard-risk.html',True,'en')]:
            with self.subTest(filename=filename):
                data = module.demo_projection(risk)
                self.assertEqual((ROOT/'docs'/filename).read_text(encoding='utf-8'), render_html(data,lang,synthetic=True))

    def test_existing_output_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'report.html'
            out.write_text('existing',encoding='utf-8')
            with self.assertRaises(FileExistsError): write_report(out,self.data)
            self.assertEqual(out.read_text(encoding='utf-8'),'existing')
            with self.assertRaises(ValueError): write_report(out,{'events':[]},overwrite=True)
            self.assertEqual(out.read_text(encoding='utf-8'),'existing')

    def test_script_is_static_not_data_bearing(self):
        a = render_html(self.data).split('<script>',1)[1].split('</script>',1)[0]
        b = render_html(projection()).split('<script>',1)[1].split('</script>',1)[0]
        self.assertEqual(a,b)
        self.assertNotIn('&quot;',a)
        self.assertNotIn('innerHTML',a)
        self.assertNotIn('fetch(',a)


if __name__ == '__main__':
    unittest.main()
