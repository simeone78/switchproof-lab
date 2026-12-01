"""Regenerate the public dashboard examples from synthetic, validated chains.

From repository root: PYTHONPATH=src python examples/generate_dashboard_demo.py
No local log files are read. Only the three named demo HTML files are replaced.
"""
from pathlib import Path
from switchproof.events import _compute_event_hash
from switchproof.public_export import project_public_events
from switchproof.dashboard import write_report


def demo_projection(risk=False):
    records = []
    session = 'synthetic-session-a'
    model = 'synthetic-model-a'

    def add(kind, **data):
        record = {'kind': kind, 'utc': '2026-01-01T00:00:00Z',
                  'previous_hash': records[-1]['hash'] if records else '0' * 64,
                  'data': {'session_ref': session, 'requested_model_hint': model,
                           'model_hint_source': 'hook_payload_requested_model', **data}}
        record['hash'] = _compute_event_hash(record)
        records.append(record)

    add('hook_SessionStart')
    for i in range(7):
        add('hook_UserPromptSubmit')
        add('code_tool_pre', tool_name='Write', target_in_scope=True)
        add('code_tool_post', tool_name='Write', matched_pretool=not (risk and i == 2), target_in_scope=True)
        if i == 2:
            add('hook_PreModelSwitch', from_model=model, to_model='synthetic-model-b')
            old = model
            model = 'synthetic-model-b'
            add('hook_PostModelSwitch', from_model=old, to_model=model, observed_upstream='synthetic-upstream-b')
        if i in (1, 4, 6):
            add('test_run', exit_code=1 if risk and i == 4 else 0)
        if i == 4:
            add('hook_SessionEnd')
            session = 'synthetic-session-b'
            add('hook_SessionStart')
    if risk:
        add('test_run')
        add('code_tool_failure', tool_name='Bash', matched_pretool=False)
        add('hook_PreModelSwitch', from_model=model)
    add('hook_SessionEnd')
    return project_public_events(records)


def main():
    docs = Path(__file__).resolve().parents[1] / 'docs'
    good = demo_projection()
    for filename, data, lang in [('dashboard.html', good, 'en'),
                                 ('dashboard-it.html', good, 'it'),
                                 ('dashboard-risk.html', demo_projection(True), 'en')]:
        write_report(docs / filename, data, lang, overwrite=True, synthetic=True)


if __name__ == '__main__':
    main()
