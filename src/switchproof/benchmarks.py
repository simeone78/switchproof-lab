"""Benchmark fixtures for SwitchProof Lab - M2C/M3.

This module provides realistic conversation fixtures for benchmarking
continuity reporting. Fixtures are SYNTHETIC and clearly labelled as such.

M2C: Multi-turn conversation fixtures (fibonacci, bug fix, refactor)
M3: Streaming/tool-use benchmarks, expanded task packs
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional
import json
import hashlib


def _canonical_json(obj: Any) -> bytes:
    """Serialize *obj* to JSON using a deterministic layout (matches events module)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _sha256_bytes(data: bytes) -> str:
    """Return the hex SHA-256 of *data*."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def _compute_event_hash(event: Dict[str, Any]) -> str:
    """Compute the SHA-256 hash of an event according to the canonical serialization.

    The hash is computed over the event dict EXCLUDING the 'hash' field itself,
    using canonical JSON serialization (sorted keys, no whitespace, ensure_ascii=False).
    """
    # Create a copy without the 'hash' field
    event_copy = {k: v for k, v in event.items() if k != 'hash'}
    return _sha256_bytes(_canonical_json(event_copy))


def build_event_chain(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build a proper hash chain for a list of events.

    Each event should have all fields except 'hash' and 'previous_hash'.
    This function computes the correct hashes and previous_hash values.
    """
    result = []
    prev_hash = "0" * 64
    for ev in events:
        # Create a copy without hash/previous_hash
        clean = {k: v for k, v in ev.items() if k not in ('hash', 'previous_hash')}
        clean['previous_hash'] = prev_hash
        clean['hash'] = _compute_event_hash(clean)
        result.append(clean)
        prev_hash = clean['hash']
    return result


# ---------------------------------------------------------------------------
# Helper to generate valid SHA-256 digests for test fields
# ---------------------------------------------------------------------------

def _sha256_of_string(s: str) -> str:
    """Generate a valid SHA-256 hex digest from a string."""
    return _sha256_bytes(s.encode('utf-8'))


# ---------------------------------------------------------------------------
# M2C: Multi-turn Benchmark Fixtures
# ---------------------------------------------------------------------------

def multiturn_fibonacci_session() -> List[Dict[str, Any]]:
    """Return a complete multi-turn session for fibonacci implementation.

    This is a SYNTHETIC fixture representing a complete development session:
    1. Session start
    2. User asks for fibonacci with memoization
    3. Tool writes the function
    4. User asks for type hints and docstring
    5. Tool edits the file
    6. User asks for unit tests
    7. Tool writes test file
    8. Test run executes
    9. Session end

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T10:00:00+00:00",
            "data": {"session_ref": "synthetic-multiturn-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T10:00:05+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "prompt": "Create a Python function to calculate fibonacci numbers with memoization",
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T10:00:06+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T10:00:07+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.15,
                "target_in_scope": True,
            },
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T10:01:00+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "prompt": "Now add type hints and a docstring to the function",
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T10:01:05+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Edit",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T10:01:06+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Edit",
                "exit_code": 0,
                "duration_sec": 0.12,
                "target_in_scope": True,
            },
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T10:02:00+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "prompt": "Write unit tests for the fibonacci function",
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T10:02:05+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T10:02:06+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.18,
                "target_in_scope": True,
            },
        },
        {
            "kind": "test_run",
            "utc": "2026-11-26T10:02:10+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
                "name": "test_fibonacci",
                "exit_code": 0,
                "duration_sec": 0.45,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_fibonacci.py"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T10:03:00+00:00",
            "data": {
                "session_ref": "synthetic-multiturn-001",
            },
        },
    ]
    return build_event_chain(events)


def multiturn_bug_fix_session() -> List[Dict[str, Any]]:
    """Return a multi-turn session for bug fixing scenario.

    SYNTHETIC fixture: User reports a bug, assistant investigates,
    reproduces, fixes, and verifies the fix.

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T11:00:00+00:00",
            "data": {"session_ref": "synthetic-bugfix-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T11:00:10+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "prompt": "The calculate_discount function returns wrong values for negative prices",
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T11:00:15+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Read",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T11:00:16+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Read",
                "exit_code": 0,
                "duration_sec": 0.05,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T11:00:20+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T11:00:21+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.10,
                "target_in_scope": True,
            },
        },
        {
            "kind": "test_run",
            "utc": "2026-11-26T11:00:25+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "name": "test_calculate_discount_negative",
                "exit_code": 1,  # Fails - bug reproduced
                "duration_sec": 0.30,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_calculate_discount_negative.py"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T11:01:00+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Edit",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T11:01:01+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "tool_name": "Edit",
                "exit_code": 0,
                "duration_sec": 0.15,
                "target_in_scope": True,
            },
        },
        {
            "kind": "test_run",
            "utc": "2026-11-26T11:01:05+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
                "name": "test_calculate_discount_negative",
                "exit_code": 0,  # Passes - fix verified
                "duration_sec": 0.25,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_calculate_discount_negative.py --tb=short"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T11:02:00+00:00",
            "data": {
                "session_ref": "synthetic-bugfix-001",
            },
        },
    ]
    return build_event_chain(events)


def multiturn_refactor_session() -> List[Dict[str, Any]]:
    """Return a multi-turn session for refactoring scenario.

    SYNTHETIC fixture: User asks to refactor a large function into
    smaller, more maintainable pieces.

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T12:00:00+00:00",
            "data": {"session_ref": "synthetic-refactor-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T12:00:10+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "prompt": "Refactor the process_order function into smaller functions: validate_order, calculate_totals, and apply_discounts",
            },
        },
        # Three file operations (write + edit + edit)
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T12:01:00+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T12:01:05+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.12,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T12:02:00+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Edit",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T12:02:05+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Edit",
                "exit_code": 0,
                "duration_sec": 0.12,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T12:03:00+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Edit",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T12:03:05+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "tool_name": "Edit",
                "exit_code": 0,
                "duration_sec": 0.12,
                "target_in_scope": True,
            },
        },
        {
            "kind": "test_run",
            "utc": "2026-11-26T12:05:00+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
                "name": "test_refactored_order_processing",
                "exit_code": 0,
                "duration_sec": 0.60,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_refactored_order_processing.py"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T12:06:00+00:00",
            "data": {
                "session_ref": "synthetic-refactor-001",
            },
        },
    ]
    return build_event_chain(events)


def multiturn_sessions() -> Dict[str, List[Dict[str, Any]]]:
    """Return all available multi-turn benchmark fixtures (M2C).

    Returns:
        Dictionary mapping fixture name to list of events.
    """
    return {
        "multiturn_fibonacci": multiturn_fibonacci_session(),
        "multiturn_bug_fix": multiturn_bug_fix_session(),
        "multiturn_refactor": multiturn_refactor_session(),
    }


# ---------------------------------------------------------------------------
# M3: Streaming/Tool-use Benchmark Fixtures
# ---------------------------------------------------------------------------

def streaming_chat_session() -> List[Dict[str, Any]]:
    """Return a streaming chat session with incremental tool outputs.

    SYNTHETIC fixture: Simulates a long-running assistant response with
    streaming chunks and multiple tool invocations interleaved.

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T13:00:00+00:00",
            "data": {"session_ref": "synthetic-streaming-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T13:00:05+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "prompt": "Create a REST API with FastAPI: models, routes, database, and tests",
            },
        },
        # 3 planning Task calls
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:00:10+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "target_in_scope": True,
                "subtask": "Planning step 1",
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:00:13+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "exit_code": 0,
                "duration_sec": 0.5,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:00:11+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "target_in_scope": True,
                "subtask": "Planning step 2",
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:00:14+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "exit_code": 0,
                "duration_sec": 0.5,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:00:12+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "target_in_scope": True,
                "subtask": "Planning step 3",
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:00:15+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Task",
                "exit_code": 0,
                "duration_sec": 0.5,
                "target_in_scope": True,
            },
        },
        # Write models
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:01:00+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:01:05+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.2,
                "target_in_scope": True,
            },
        },
        # Write routes (2 files)
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:01:10+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:01:12+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.15,
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:01:11+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:01:13+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.15,
                "target_in_scope": True,
            },
        },
        # Write database config
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:01:30+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:01:31+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.1,
                "target_in_scope": True,
            },
        },
        # Write tests
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T13:02:00+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T13:02:02+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "tool_name": "Write",
                "exit_code": 0,
                "duration_sec": 0.18,
                "target_in_scope": True,
            },
        },
        {
            "kind": "test_run",
            "utc": "2026-11-26T13:02:10+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
                "name": "test_fastapi_rest_api",
                "exit_code": 0,
                "duration_sec": 1.2,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_fastapi_rest_api.py"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T13:03:00+00:00",
            "data": {
                "session_ref": "synthetic-streaming-001",
            },
        },
    ]
    return build_event_chain(events)


def tool_heavy_session() -> List[Dict[str, Any]]:
    """Return a tool-heavy session with many tool invocations.

    SYNTHETIC fixture: Simulates a session with extensive tool usage -
    multiple reads, writes, edits, bash commands, and glob/grep operations.

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T14:00:00+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T14:00:05+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "prompt": "Analyze this codebase: find all TODO comments, update deprecated APIs, and run tests",
            },
        },
        # Glob
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:10+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "tool_name": "Glob",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:11+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "tool_name": "Glob",
                "exit_code": 0,
                "duration_sec": 0.05,
                "target_in_scope": True,
            },
        },
        # Grep
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:15+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "tool_name": "Grep",
                "target_in_scope": True,
            },
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:16+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "tool_name": "Grep",
                "exit_code": 0,
                "duration_sec": 0.08,
                "target_in_scope": True,
            },
        },
        # 4 Reads
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:20+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:21+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "exit_code": 0, "duration_sec": 0.03, "target_in_scope": True},
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:22+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:23+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "exit_code": 0, "duration_sec": 0.03, "target_in_scope": True},
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:24+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:25+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "exit_code": 0, "duration_sec": 0.03, "target_in_scope": True},
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:00:26+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:00:27+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Read", "exit_code": 0, "duration_sec": 0.03, "target_in_scope": True},
        },
        # 3 Edits
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:01:10+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:01:11+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "exit_code": 0, "duration_sec": 0.1, "target_in_scope": True},
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:01:12+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:01:13+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "exit_code": 0, "duration_sec": 0.1, "target_in_scope": True},
        },
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:01:14+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:01:15+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Edit", "exit_code": 0, "duration_sec": 0.1, "target_in_scope": True},
        },
        # Bash
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T14:02:00+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Bash", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T14:02:05+00:00",
            "data": {"session_ref": "synthetic-toolheavy-001", "tool_name": "Bash", "exit_code": 0, "duration_sec": 2.5, "target_in_scope": True},
        },
        # Test run
        {
            "kind": "test_run",
            "utc": "2026-11-26T14:02:10+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
                "name": "test_full_suite",
                "exit_code": 0,
                "duration_sec": 3.2,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T14:03:00+00:00",
            "data": {
                "session_ref": "synthetic-toolheavy-001",
            },
        },
    ]
    return build_event_chain(events)


def multi_language_session() -> List[Dict[str, Any]]:
    """Return a session with multi-language task pack.

    SYNTHETIC fixture: Simulates a language-independent task pack benchmark
    with Python, JavaScript, and shell components.

    Returns:
        List of event dictionaries with valid hash chain.
    """
    events = [
        {
            "kind": "hook_SessionStart",
            "utc": "2026-11-26T15:00:00+00:00",
            "data": {"session_ref": "synthetic-multilang-001"},
            "model_hint_source": "hook_payload_requested_model",
            "requested_model_hint": "claude-sonnet-4",
            "observed_upstream": None,
        },
        {
            "kind": "hook_UserPromptSubmit",
            "utc": "2026-11-26T15:00:05+00:00",
            "data": {
                "session_ref": "synthetic-multilang-001",
                "prompt": "Implement a data pipeline: Python ETL, JS frontend, shell deployment script",
            },
        },
        # Python ETL
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T15:00:10+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T15:00:12+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "exit_code": 0, "duration_sec": 0.2, "target_in_scope": True},
        },
        # Python tests
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T15:00:20+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T15:00:21+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "exit_code": 0, "duration_sec": 0.15, "target_in_scope": True},
        },
        # JavaScript frontend
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T15:01:00+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T15:01:02+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "exit_code": 0, "duration_sec": 0.18, "target_in_scope": True},
        },
        # Shell deployment script
        {
            "kind": "code_tool_pre",
            "utc": "2026-11-26T15:01:30+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "target_in_scope": True},
        },
        {
            "kind": "code_tool_post",
            "utc": "2026-11-26T15:01:31+00:00",
            "data": {"session_ref": "synthetic-multilang-001", "tool_name": "Write", "exit_code": 0, "duration_sec": 0.12, "target_in_scope": True},
        },
        # Python test run
        {
            "kind": "test_run",
            "utc": "2026-11-26T15:02:00+00:00",
            "data": {
                "session_ref": "synthetic-multilang-001",
                "name": "test_python_etl",
                "exit_code": 0,
                "duration_sec": 0.8,
                "executable": "python3",
                "command_args_sha256": _sha256_of_string("python3 -m pytest test_python_etl.py"),
                "attribution": "synthetic",
            },
        },
        # JS test run (npm test)
        {
            "kind": "test_run",
            "utc": "2026-11-26T15:02:10+00:00",
            "data": {
                "session_ref": "synthetic-multilang-001",
                "name": "test_js_frontend",
                "exit_code": 0,
                "duration_sec": 1.5,
                "executable": "npm",
                "command_args_sha256": _sha256_of_string("npm test"),
                "attribution": "synthetic",
            },
        },
        # Shell script validation
        {
            "kind": "test_run",
            "utc": "2026-11-26T15:02:20+00:00",
            "data": {
                "session_ref": "synthetic-multilang-001",
                "name": "test_shell_deploy",
                "exit_code": 0,
                "duration_sec": 0.5,
                "executable": "bash",
                "command_args_sha256": _sha256_of_string("bash deploy.sh"),
                "attribution": "synthetic",
            },
        },
        {
            "kind": "hook_SessionEnd",
            "utc": "2026-11-26T15:03:00+00:00",
            "data": {
                "session_ref": "synthetic-multilang-001",
            },
        },
    ]
    return build_event_chain(events)


def m3_benchmark_sessions() -> Dict[str, List[Dict[str, Any]]]:
    """Return all M3 benchmark fixtures (streaming/tool-use, task packs).

    Returns:
        Dictionary mapping fixture name to list of events.
    """
    return {
        "streaming_chat": streaming_chat_session(),
        "tool_heavy": tool_heavy_session(),
        "multi_language": multi_language_session(),
    }


def all_benchmark_sessions() -> Dict[str, List[Dict[str, Any]]]:
    """Return all benchmark fixtures (M2C + M3).

    Returns:
        Dictionary mapping fixture name to list of events.
    """
    result = {}
    result.update(multiturn_sessions())  # M2C
    result.update(m3_benchmark_sessions())  # M3
    return result


if __name__ == "__main__":
    import json
    # Print all fixtures for inspection
    for name, events in multiturn_sessions().items():
        print(f"\n=== {name} ({len(events)} events) ===")
        for e in events:
            print(f"  {e['kind']} - hash: {e['hash'][:16]}... prev: {e['previous_hash'][:16]}...")