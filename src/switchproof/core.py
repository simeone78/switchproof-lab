"""Local, dependency-free continuity snapshots and conservative checks."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
EXCLUDED = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.claude', '.continuity', '.pytest_cache', '.mypy_cache', 'build', 'dist'}
HASH_RE = re.compile(r'^[0-9a-f]{64}$')


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def file_inventory(root: Path, max_files: int = 5000) -> dict[str, str]:
    """Hash small .py source files only; never store their contents."""
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Root must be a directory')
    found: dict[str, str] = {}
    for parent, dirs, filenames in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not d.startswith('.') and not (Path(parent) / d).is_symlink())
        for name in sorted(filenames):
            if not name.endswith('.py') or name.startswith('.'):
                continue
            path = Path(parent) / name
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
                continue
            rel = path.relative_to(root).as_posix()
            if len(found) >= max_files:
                raise ValueError(f'Too many source files (max {max_files})')
            found[rel] = sha256(path)
    return found


def _items(items: list[str]) -> list[str]:
    return list(dict.fromkeys(x.strip() for x in items if x.strip()))


def snapshot(*, root: Path, goal: str, model: str, decisions: list[str], completed: list[str], pending: list[str]) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError('Goal cannot be empty')
    complete, todo = _items(completed), _items(pending)
    if set(complete) & set(todo):
        raise ValueError('A task cannot be both complete and pending')
    return {
        'schema_version': SCHEMA_VERSION,
        'capture_kind': 'local_snapshot',
        'created_at': now(),
        'requested_model': model or 'not-specified',
        'observed_upstream': None,
        'state': {'goal': goal.strip(), 'decisions': _items(decisions), 'completed': complete, 'pending': todo},
        'files': file_inventory(root),
        'tests': [],
    }


def validate_snapshot(s: dict[str, Any]) -> None:
    if not isinstance(s, dict) or s.get('schema_version') != SCHEMA_VERSION:
        raise ValueError('Unsupported snapshot schema')
    if s.get('capture_kind') not in ('local_snapshot', 'synthetic'):
        raise ValueError('capture_kind must be local_snapshot or synthetic')
    if not isinstance(s.get('requested_model'), str):
        raise ValueError('Missing requested_model')
    state = s.get('state')
    if not isinstance(state, dict) or not isinstance(state.get('goal'), str):
        raise ValueError('Invalid goal')
    for name in ('decisions', 'completed', 'pending'):
        if not isinstance(state.get(name), list) or not all(isinstance(x, str) for x in state[name]):
            raise ValueError(f'Invalid state.{name}')
    if set(state['completed']) & set(state['pending']):
        raise ValueError('Completed and pending tasks overlap')
    files = s.get('files')
    if not isinstance(files, dict) or not all(isinstance(k, str) and isinstance(v, str) and HASH_RE.fullmatch(v) for k, v in files.items()):
        raise ValueError('Invalid files hashes')
    if not isinstance(s.get('tests'), list):
        raise ValueError('Invalid tests list')
    for test in s['tests']:
        if not isinstance(test, dict) or not isinstance(test.get('exit_code'), int) or not isinstance(test.get('file_hashes'), dict):
            raise ValueError('Invalid test record')


def load(path: Path) -> dict[str, Any]:
    if path.stat().st_size > 5_000_000:
        raise ValueError('Snapshot exceeds 5 MB')
    data = json.loads(path.read_text(encoding='utf-8'))
    validate_snapshot(data)
    return data


def save(path: Path, value: dict[str, Any], *, overwrite: bool = False) -> None:
    validate_snapshot(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f'Output exists: {path}')
    encoded = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
    if overwrite:
        tmp = path.with_name(path.name + '.tmp')
        try:
            tmp.write_text(encoded, encoding='utf-8')
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    else:
        with path.open('x', encoding='utf-8') as f:
            f.write(encoded)


def record_test(s: dict[str, Any], *, root: Path, command: list[str], name: str, verifies: list[str], timeout: int = 120) -> tuple[dict[str, Any], int]:
    """Explicit command, shell=False. No command output is stored in evidence JSON."""
    if not command or not command[0]:
        raise ValueError('Missing test command')
    before = file_inventory(root)
    if before != s['files']:
        raise ValueError('Source files have drifted since this snapshot. Capture a new snapshot before running a test.')
    try:
        completed = subprocess.run(command, cwd=root, timeout=timeout, check=False)
        rc = completed.returncode
    except subprocess.TimeoutExpired:
        rc = 124
    after = file_inventory(root)
    copied = json.loads(json.dumps(s))
    copied['tests'].append({
        'name': name,
        'recorded_at': now(),
        'source': 'local_execution',
        'command': command,
        'exit_code': rc,
        'verified_tasks': _items(verifies),
        'file_hashes': after,
        'files_unchanged_during_test': before == after,
    })
    return copied, rc


def _test_supports(test: dict[str, Any], files: dict[str, str], task: str | None = None) -> bool:
    return (test.get('source') == 'local_execution' and test.get('exit_code') == 0
            and test.get('files_unchanged_during_test') is True
            and test.get('file_hashes') == files
            and (task is None or task in test.get('verified_tasks', [])))


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    validate_snapshot(before)
    validate_snapshot(after)
    a, b = before['state'], after['state']
    pre_done, post_done = set(a['completed']), set(b['completed'])
    newly_done = sorted(post_done - pre_done)
    files_pre, files_post = before['files'], after['files']
    changed = sorted(k for k in (files_pre.keys() | files_post.keys()) if files_pre.get(k) != files_post.get(k))
    decisions_lost = sorted(set(a['decisions']) - set(b['decisions']))
    completed_lost = sorted(pre_done - post_done)
    pending_unaccounted = sorted(set(a['pending']) - set(b['pending']) - post_done)
    unsupported = sorted(task for task in newly_done if not any(_test_supports(t, files_post, task) for t in after['tests']))
    has_fresh_test = any(_test_supports(t, files_post) for t in after['tests'])
    checks = [
        {'id': 'goal', 'status': 'pass' if a['goal'] == b['goal'] else 'fail', 'items': []},
        {'id': 'decisions', 'status': 'pass' if not decisions_lost else 'fail', 'items': decisions_lost},
        {'id': 'completed', 'status': 'pass' if not completed_lost else 'fail', 'items': completed_lost},
        {'id': 'pending', 'status': 'pass' if not pending_unaccounted else 'fail', 'items': pending_unaccounted},
        {'id': 'claims', 'status': 'pass' if not unsupported else 'fail', 'items': unsupported},
        {'id': 'code', 'status': 'pass' if not changed or has_fresh_test else 'warn', 'items': changed},
    ]
    summary = {status: sum(c['status'] == status for c in checks) for status in ('pass', 'fail', 'warn')}
    return {
        'schema_version': SCHEMA_VERSION,
        'mode': 'synthetic' if 'synthetic' in (before['capture_kind'], after['capture_kind']) else 'local_snapshots',
        'created_at': now(),
        'requested_before': before['requested_model'],
        'requested_after': after['requested_model'],
        'observed_before': before.get('observed_upstream'),
        'observed_after': after.get('observed_upstream'),
        'goal': b['goal'],
        'checks': checks,
        'summary': summary,
        'changed_files': changed,
        'newly_completed': newly_done,
        'fresh_test_recorded': has_fresh_test,
        'requested_model_changed': before['requested_model'] != after['requested_model'],
    }
