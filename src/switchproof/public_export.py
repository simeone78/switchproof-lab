"""Minimised publication projection. No input-controlled text is copied verbatim.

This reduces disclosure, not a guarantee of anonymity. Event sequences and
outcomes may still disclose activity. Review before sharing.
"""
from __future__ import annotations

from typing import Any
from .events import _validate_records

KINDS = frozenset({
    'hook_SessionStart', 'hook_SessionEnd', 'hook_UserPromptSubmit',
    'hook_PreCompact', 'hook_PreModelSwitch', 'hook_PostModelSwitch',
    'hook_Stop', 'code_checkpoint', 'code_tool_pre', 'code_tool_post',
    'code_tool_failure', 'test_run',
})
TOOLS = frozenset({'Write', 'Edit', 'MultiEdit', 'Bash', 'Read', 'Glob', 'Grep'})
SOURCES = frozenset({'hook_payload_requested_model', 'inferred_last_session_switch',
                     'inferred_session_start', 'unknown'})


def project_public_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate the source chain, then construct a new, closed-schema export.

    Aliases are assigned per export. Actual upstream is not independently
    verified. Original digests and raw labels stay in private evidence.
    """
    _validate_records(events)
    sessions: dict[str, str] = {}
    models: dict[str, str] = {}
    upstreams: dict[str, str] = {}

    def alias(value, mapping, prefix):
        if not isinstance(value, str) or not value or len(value) > 256:
            return None
        if value not in mapping:
            mapping[value] = f'{prefix}-{len(mapping) + 1}'
        return mapping[value]

    rows = []
    for idx, ev in enumerate(events, 1):
        data = ev.get('data') or {}
        def get(key):
            return data[key] if key in data else ev.get(key)

        kind = ev.get('kind')
        kind = kind if isinstance(kind, str) and kind in KINDS else 'unknown'
        row: dict[str, Any] = {'index': idx, 'kind': kind}
        sid = alias(data.get('session_ref'), sessions, 'session')
        if sid:
            row['session_alias'] = sid
        for key in ('requested_model_hint', 'requested_model', 'model', 'from_model', 'to_model'):
            value = alias(get(key), models, 'model')
            if value:
                row[key + '_alias'] = value
        value = alias(get('observed_upstream'), upstreams, 'upstream')
        if value:
            row['reported_upstream_alias'] = value
        source = get('model_hint_source')
        if isinstance(source, str) and source in SOURCES:
            row['model_hint_source'] = source
        if kind in {'code_tool_pre', 'code_tool_post', 'code_tool_failure'}:
            tool = data.get('tool_name')
            if isinstance(tool, str):
                row['tool_name'] = tool if tool in TOOLS else 'other'
            for key in ('target_in_scope', 'matched_pretool'):
                if type(data.get(key)) is bool:
                    row[key] = data[key]
                elif key == 'target_in_scope' and isinstance(data.get(key), str):
                    row[key] = bool(data[key])
        if kind == 'test_run':
            code = data.get('exit_code')
            row['test_process'] = ('exit_zero' if code == 0 else 'exit_nonzero') if type(code) is int else 'unknown'
            # Paired digest/manifest fields were verified by _validate_records.
            before, after = get('code_sha256_before'), get('code_sha256_after')
            if before is not None and after is not None:
                row['code_digest_equal'] = before == after
        rows.append(row)
    return {
        'schema': 'switchproof-public-v1',
        'source_chain_checked_locally': True,
        'upstream_independently_verified': False,
        'events': rows,
    }
