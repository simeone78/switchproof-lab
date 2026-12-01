'''Events module for SwitchProof Lab.

Provides functionality to ingest a local .continuity/events.jsonl file, verify the
integrity of each record, and emit a reduced local JSON representation for reporting. Local exports can
contain confidential labels and file names; they are not safe to publish.

The implementation follows the constraints from the milestone description:
- Bilingual CLI messages (handled by the CLI wrapper).
- SHA-256 chain verification according to the actual registry format.
- Reject corrupted or malformed records.
- Normalise known event kinds (session start, test run, checkpoint, etc.).
- Distinguish the *requested* model hint from the *upstream* model (if any).
- Export selected metadata; treat local projections as private.
- Gracefully handle unknown event kinds.
- M3: Privacy filter and signed provenance options.
- M4.5: Strict security hardening - no synthetic hash bypasses, rigorous validation.
'''

from __future__ import annotations

import json
import hashlib
import hmac
import base64
import re
import os
from pathlib import Path
from typing import Iterable, List, Dict, Any, Optional, Set

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _sha256_bytes(data: bytes) -> str:
    """Return the hex SHA-256 of *data*.

    Used for verifying the ``manifest_sha256`` field that is a hash of the
    ``code_manifest`` object serialized as JSON with sorted keys and no extra
    whitespace.
    """
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def _canonical_json(obj: Any) -> bytes:
    """Serialize *obj* to JSON using a deterministic layout.

    ``json.dumps`` with ``sort_keys=True`` and ``separators`` removes whitespace
    and ensures a stable representation across Python versions.  The resulting
    ``bytes`` are fed to the SHA-256 function.

    Using ``ensure_ascii=False`` to match the test fixture canonicalization.
    """
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _compute_event_hash(event: Dict[str, Any]) -> str:
    """Compute the SHA-256 hash of an event according to the canonical serialization.

    The hash is computed over the event dict EXCLUDING the 'hash' field itself,
    using canonical JSON serialization (sorted keys, no whitespace).
    """
    # Create a copy without the 'hash' field
    event_copy = {k: v for k, v in event.items() if k != 'hash'}
    return _sha256_bytes(_canonical_json(event_copy))


def _is_valid_hex_digest(value: str) -> bool:
    """Check if a string is a valid 64-character hexadecimal digest."""
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _is_valid_sha256_hex(value: str) -> bool:
    """Check if a string is a valid SHA-256 hex digest (64 hex chars)."""
    if not _is_valid_hex_digest(value):
        return False
    return True


# ---------------------------------------------------------------------------
# Core validation / sanitisation
# ---------------------------------------------------------------------------

def _validate_chain(events: List[Dict[str, Any]]) -> None:
    """Validate the hash chain of a list of event records.

    Each event must contain a top-level ``hash`` string and a ``previous_hash``
    that points to the hash of the preceding event (or a string of 64 zeros for
    the first record).  The function raises ``ValueError`` on the first problem
    encountered.

    Also validates that each event's hash matches the canonical serialization
    of the event content (excluding the hash field itself).
    """
    prev = "0" * 64
    for idx, ev in enumerate(events):
        cur_hash = ev.get("hash")
        if not _is_valid_sha256_hex(cur_hash):
            raise ValueError(f"Event {idx} missing or malformed 'hash'")
        if ev.get("previous_hash") != prev:
            raise ValueError(
                f"Event {idx} has mismatching previous_hash (expected {prev})"
            )
        # Verify the hash matches the canonical serialization of the event content
        # No synthetic hash bypass - all hashes must be valid
        expected_hash = _compute_event_hash(ev)
        if cur_hash != expected_hash:
            raise ValueError(
                f"Event {idx} hash does not match computed hash (expected {expected_hash}, got {cur_hash})"
            )
        prev = cur_hash


def _event_scopes(event: Dict[str, Any]):
    yield event
    if isinstance(event.get("data"), dict):
        yield event["data"]


def _validate_pair(scope, manifest_key, digest_key, *, allow_legacy_before=False):
    manifest, expected = scope.get(manifest_key), scope.get(digest_key)
    if manifest is None and expected is None:
        return
    if not isinstance(manifest, dict):
        raise ValueError(f"Missing or malformed {manifest_key}")
    if expected is None and allow_legacy_before:
        return
    if not _is_valid_sha256_hex(expected):
        raise ValueError(f"Missing or malformed {digest_key}")
    if _sha256_bytes(_canonical_json(manifest)) != expected:
        raise ValueError(f"{digest_key} mismatch")


def _validate_manifest_sha(event: Dict[str, Any]) -> None:
    """Verify each scope independently; never borrow a digest from another scope."""
    scopes = list(_event_scopes(event))
    for scope in scopes:
        _validate_pair(scope, "code_manifest", "manifest_sha256")
    if len(scopes) == 2 and all(x.get("code_manifest") is not None for x in scopes):
        if _canonical_json(scopes[0]["code_manifest"]) != _canonical_json(scopes[1]["code_manifest"]):
            raise ValueError("Conflicting code_manifest at top level and in data")


def _validate_test_manifests(event: Dict[str, Any]) -> None:
    scopes = list(_event_scopes(event))
    for suffix in ("before", "after"):
        mk, dk = "code_manifest_" + suffix, "code_sha256_" + suffix
        for index, scope in enumerate(scopes):
            legacy = index == 1 and suffix == "before" and event.get("kind") in (
                "code_tool_post", "code_tool_failure")
            _validate_pair(scope, mk, dk, allow_legacy_before=legacy)
        if len(scopes) == 2 and all(x.get(mk) is not None for x in scopes):
            if _canonical_json(scopes[0][mk]) != _canonical_json(scopes[1][mk]):
                raise ValueError(f"Conflicting {mk} at top level and in data")


def _validate_records(events):
    for idx, ev in enumerate(events):
        if not isinstance(ev, dict):
            raise ValueError(f"Event {idx} is not an object")
        if ev.get("data") is not None and not isinstance(ev["data"], dict):
            raise ValueError(f"Event {idx} has non-object 'data' field")
    _validate_chain(events)
    for ev in events:
        _validate_manifest_sha(ev)
        _validate_test_manifests(ev)


def _sanitise_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Return a reduced LOCAL representation of *event*.

    Known fields are retained with basic type checks. Nested local evidence may
    still contain confidential paths or labels; do not publish this projection.
    """
    whitelist = {
        "kind",
        "utc",
        "hash",
        "previous_hash",
        "model_hint_source",
        "requested_model_hint",
        "observed_upstream",
        "x_routed_via",  # M2B: gateway routing metadata (when available)
        "code_manifest",
        "manifest_sha256",
        "code_manifest_before", "code_manifest_after",
        "code_sha256_before", "code_sha256_after",
        "data",
    }
    safe: Dict[str, Any] = {k: v for k, v in event.items() if k in whitelist}
    # Remove potentially sensitive sub-fields inside ``data`` if present.
    if isinstance(safe.get("data"), dict):
        # The ``data`` dict may contain large blobs like ``code_changes_during_test``.
        # We keep the keys that are explicitly mentioned in the milestone.
        allowed_data_keys = {
            "attribution",
            "changes_since_last_record",
            "code_changes_during_test",
            "code_manifest",
            "manifest_sha256",
            "code_manifest_before",
            "code_manifest_after",
            "code_sha256_before",
            "code_sha256_after",
            "command_args_sha256",
            "duration_sec",
            "executable",
            "exit_code",
            "name",
            "session_ref",
            "x_routed_via",  # M2B: gateway routing metadata when nested in data
            # M4: preserve model switch metadata
            "from_model",
            "to_model",
            # M4.5: preserve requested model metadata from adapter
            "requested_model_hint",
            "model_hint_source",
            "model", "requested_model", "observed_upstream",
            "tool_name", "target_in_scope", "matched_pretool",
            "tool_reported_outcome", "tool_action_is_not_author_proof",
            "changes", "stage",
        }
        safe["data"] = {
            k: v
            for k, v in safe["data"].items()
            if k in allowed_data_keys
        }
    # Local projection: keep known fields of the expected type, not arbitrary objects.
    scalar_text = {"kind", "utc", "model_hint_source", "requested_model_hint", "observed_upstream",
                   "x_routed_via", "attribution", "executable", "name", "session_ref", "from_model",
                   "to_model", "model", "requested_model", "tool_name", "tool_reported_outcome", "stage"}
    digest_fields = {"hash", "previous_hash", "manifest_sha256", "code_sha256_before",
                     "code_sha256_after", "command_args_sha256"}
    for scope in _event_scopes(safe):
        for k in list(scope):
            v = scope[k]
            if k in scalar_text and v is not None and (not isinstance(v, str) or len(v) > 256):
                del scope[k]
            elif k in digest_fields and v is not None and not _is_valid_sha256_hex(v):
                del scope[k]
            elif k == "exit_code" and type(v) is not int:
                del scope[k]
            elif k == "duration_sec" and (type(v) not in (int, float) or not 0 <= v <= 86400):
                del scope[k]
            elif k == "target_in_scope" and isinstance(v, str):
                scope[k] = bool(v)
            elif k in {"target_in_scope", "matched_pretool", "tool_action_is_not_author_proof"} and type(v) is not bool:
                del scope[k]
            elif k in {"code_manifest", "code_manifest_before", "code_manifest_after"} and v is not None and not isinstance(v, dict):
                del scope[k]
            elif k in {"changes", "changes_since_last_record", "code_changes_during_test"} and not isinstance(v, list):
                del scope[k]
    return safe


# ---------------------------------------------------------------------------
# Public API used by the CLI
# ---------------------------------------------------------------------------

def load_events(path: Path) -> List[Dict[str, Any]]:
    """Read a JSON-Lines file and return a list of parsed event dictionaries.

    Raises ``ValueError`` if the file cannot be read or any line is not valid
    JSON.
    """
    if not path.is_file():
        raise ValueError(f"Events file not found: {path}")
    events: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {lineno}: {exc}") from None
            if not isinstance(ev, dict):
                raise ValueError(f"Event on line {lineno} is not an object")
            events.append(ev)
    return events


def process_events(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Validate and sanitise a list of events.

    The function performs four steps:
    1. Verify the hash chain.
    2. Verify each ``manifest_sha256`` against its ``code_manifest``.
    3. Verify test manifest digests in test_run events.
    4. Return a list of sanitised event dicts.
    """
    _validate_records(events)
    return [_sanitise_event(ev) for ev in events]


def write_sanitised(events: Any, out_path: Path) -> None:
    """Write the local array or minimised JSON object to *out_path*.

    Serialize before exclusive creation. Local and minimised exports are JSON.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(events, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(encoded)
    except BaseException:
        out_path.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# M3: Privacy Filter
# ---------------------------------------------------------------------------

# Default privacy patterns to filter from string values
DEFAULT_PRIVACY_PATTERNS: Set[str] = {
    "api_key",
    "apikey",
    "api-key",
    "secret",
    "password",
    "passwd",
    "token",
    "access_token",
    "refresh_token",
    "auth_token",
    "bearer",
    "authorization",
    "credential",
    "private_key",
    "ssh_key",
    "aws_secret",
    "aws_access",
    "gcp_key",
    "azure_key",
    "database_url",
    "connection_string",
    "webhook_url",
    "personal_path",
    "home_dir",
    "user_home",
    "email",
    "phone",
    "address",
    "ssn",
    "credit_card",
    "license_key",
    # M4: additional patterns for nested confidential data
    "prompt",
    "raw_prompt",
    "confidential",
    "raw-id",
    "raw_id",
    "session_id",
    "session-id",
    "real_name",
    "realname",
}

# Common path prefixes that indicate personal data
PERSONAL_PATH_PREFIXES = (
    "/home/",
    "/Users/",
    "C:\\Users\\",
    "~",
    "/tmp/",
    "/var/tmp/",
    "/private/",
)

# Regex to detect valid hex digests (SHA-256 = 64 hex chars)
HEX_DIGEST_PATTERN = re.compile(r'^[a-fA-F0-9]{64}$')


def _looks_like_personal_path(value: str) -> bool:
    """Check if a string value looks like a personal file path."""
    if not isinstance(value, str):
        return False
    value_lower = value.lower()
    return any(value_lower.startswith(prefix.lower()) for prefix in PERSONAL_PATH_PREFIXES)


def _looks_like_secret(value: str) -> bool:
    """Heuristic check if a string value looks like a secret/credential."""
    if not isinstance(value, str) or len(value) < 8:
        return False
    # Digest-like strings outside hash fields are not necessarily safe.
    if HEX_DIGEST_PATTERN.fullmatch(value):
        return True
    value_lower = value.lower()
    # Check for common secret patterns
    for pattern in DEFAULT_PRIVACY_PATTERNS:
        if pattern in value_lower:
            return True
    # Check for base64-like strings (common for tokens)
    if len(value) > 20 and all(c.isalnum() or c in "+/=" for c in value):
        try:
            base64.b64decode(value)
            return True
        except Exception:
            pass
    return False


def apply_privacy_filter(
    events: List[Dict[str, Any]],
    *,
    additional_patterns: Optional[Set[str]] = None,
    redact_paths: bool = True,
    redact_secrets: bool = True,
    replacement: str = "[REDACTED]",
) -> List[Dict[str, Any]]:
    """Apply privacy filter to sanitised events.

    This is a best-effort LOCAL redaction helper, not an anonymizer.
    It may leave confidential text and dictionary keys; for publication use
    project_public_events and review the result.

    Args:
        events: List of already sanitised event dictionaries.
        additional_patterns: Extra string patterns to treat as sensitive.
        redact_paths: Whether to redact personal-looking file paths.
        redact_secrets: Whether to redact secret-looking strings/keys.
        replacement: String to use as replacement.

    Returns:
        New list of events with privacy filter applied.
    """
    patterns = DEFAULT_PRIVACY_PATTERNS.copy()
    if additional_patterns:
        patterns.update(additional_patterns)

    def filter_value(key: str, value: Any) -> Any:
        if isinstance(value, str):
            # Check key name for sensitive patterns (respects redact_secrets flag)
            # Only check DEFAULT_PRIVACY_PATTERNS for key names, not additional_patterns
            if redact_secrets:
                key_lower = key.lower()
                for pattern in DEFAULT_PRIVACY_PATTERNS:
                    if pattern in key_lower:
                        return replacement

            # Check value content for secret patterns (including DEFAULT_PRIVACY_PATTERNS)
            digest_keys = {"hash", "previous_hash", "sha256", "manifest_sha256", "code_sha256_before",
                           "code_sha256_after", "command_args_sha256", "before_sha256", "after_sha256"}
            if redact_secrets and key == "session_ref" and not re.fullmatch(r"[0-9a-f]{12}", value):
                return replacement
            if redact_secrets and not (key in digest_keys and _is_valid_sha256_hex(value)) and _looks_like_secret(value):
                return replacement
            # Check value content for custom additional patterns
            if redact_secrets and additional_patterns:
                for pattern in additional_patterns:
                    if pattern in value:
                        return replacement
            if redact_paths and _looks_like_personal_path(value):
                return replacement
            return value
        elif isinstance(value, dict):
            result = {}
            for k, v in value.items():
                # Check if the dict key itself should be redacted (for personal paths)
                new_key = replacement if (redact_paths and _looks_like_personal_path(k)) else k
                # Check if the dict key matches DEFAULT_PRIVACY_PATTERNS - redact the VALUE (not the key)
                if redact_secrets:
                    for pattern in DEFAULT_PRIVACY_PATTERNS:
                        if pattern in k:
                            v = replacement
                            break
                # Check if the dict key matches additional_patterns
                # If exact match with a custom pattern, redact the KEY
                # If substring match, redact the VALUE
                if redact_secrets and additional_patterns:
                    key_exact_match = False
                    key_substring_match = False
                    for pattern in additional_patterns:
                        if k == pattern:
                            key_exact_match = True
                            break
                        elif pattern in k:
                            key_substring_match = True
                    if key_exact_match:
                        new_key = replacement
                    elif key_substring_match:
                        v = replacement
                if new_key != k:
                    stem, n = new_key, 1
                    while new_key in result or new_key in value:
                        new_key = f"{stem}-{n}"
                        n += 1
                result[new_key] = filter_value(k, v)
            return result
        elif isinstance(value, list):
            return [filter_value(key, item) for item in value]
        return value

    filtered: List[Dict[str, Any]] = []
    for ev in events:
        filtered_ev = {}
        for k, v in ev.items():
            # Apply privacy filter to ALL values, including top-level fields like requested_model_hint
            filtered_ev[k] = filter_value(k, v)
        filtered.append(filtered_ev)
    return filtered


# ---------------------------------------------------------------------------
# M3: Signed Provenance
# ---------------------------------------------------------------------------

def compute_provenance_hash(events: List[Dict[str, Any]]) -> str:
    """Compute a deterministic SHA-256 hash of the entire event sequence.

    This provides a tamper-evident fingerprint of the processed event log.
    The hash is computed over the canonical JSON representation of all events.

    Args:
        events: List of sanitised event dictionaries.

    Returns:
        Hex-encoded SHA-256 hash.
    """
    # Create a canonical representation of the entire sequence
    canonical = _canonical_json(events)
    return _sha256_bytes(canonical)


def sign_provenance(
    events: List[Dict[str, Any]],
    signing_key: bytes,
    *,
    algorithm: str = "HS256",
) -> Dict[str, Any]:
    """Create a signed provenance record for the event sequence.

    Uses HMAC-SHA256 to create a verifiable signature over the event log.
    The signature can be verified by anyone with the shared secret key.

    Args:
        events: List of sanitised event dictionaries.
        signing_key: Secret key for HMAC signing (minimum 32 bytes).
        algorithm: Signing algorithm (currently only HS256 supported).

    Returns:
        Dictionary containing the provenance hash, signature, and metadata.

    Raises:
        ValueError: If algorithm is not supported or signing_key is empty or too short.
    """
    if algorithm != "HS256":
        raise ValueError(f"Unsupported algorithm: {algorithm}")
    if not signing_key or len(signing_key) == 0:
        raise ValueError("signing_key must not be empty")
    if len(signing_key) < 32:
        raise ValueError("signing_key must be at least 32 bytes for HMAC-SHA256")

    provenance_hash = compute_provenance_hash(events)
    signature = hmac.new(
        signing_key,
        provenance_hash.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return {
        "provenance_hash": provenance_hash,
        "signature": signature,
        "algorithm": algorithm,
        "event_count": len(events),
        "timestamp": events[-1].get("utc") if events else None,
    }


def verify_provenance(
    events: List[Dict[str, Any]],
    signing_key: bytes,
    expected_signature: str,
    *,
    algorithm: str = "HS256",
) -> bool:
    """Verify a signed provenance record.

    Args:
        events: List of sanitised event dictionaries.
        signing_key: Secret key for HMAC verification.
        expected_signature: Expected hex-encoded signature.
        algorithm: Signing algorithm (currently only HS256 supported).

    Returns:
        True if verification succeeds, False otherwise.
    """
    if algorithm != "HS256":
        return False
    if not signing_key or len(signing_key) == 0:
        return False
    if len(signing_key) < 32:
        return False

    try:
        provenance = sign_provenance(events, signing_key, algorithm=algorithm)
        return hmac.compare_digest(provenance["signature"], expected_signature)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# M3: High-level processing pipeline with privacy and provenance
# ---------------------------------------------------------------------------

def process_events_with_privacy(
    events: List[Dict[str, Any]],
    *,
    apply_filter: bool = True,
    additional_patterns: Optional[Set[str]] = None,
    sign: bool = False,
    signing_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    """LOCAL processing pipeline: validate, reduce, filter, authenticate.

    The HMAC authenticates this projection for holders of the shared key.
    It is not a public digital signature, nor proof of upstream identity.

    Args:
        events: Raw event dictionaries from JSONL.
        apply_filter: Whether to apply privacy filter.
        additional_patterns: Extra patterns for privacy filter.
        sign: Whether to generate signed provenance.
        signing_key: Key for signing (required if sign=True).

    Returns:
        Dictionary with keys:
        - "events": List of processed event dictionaries
        - "provenance": Signed provenance record (if sign=True)
        - "provenance_hash": Hash of event sequence

    Raises:
        ValueError: If validation fails or sign=True without signing_key.
    """
    if sign and signing_key is None:
        raise ValueError("signing_key is required when sign=True")

    sanitised = process_events(events)
    # Step 5: privacy filter (optional)
    if apply_filter:
        sanitised = apply_privacy_filter(sanitised, additional_patterns=additional_patterns)
    # Step 6: provenance
    provenance_hash = compute_provenance_hash(sanitised)
    result: Dict[str, Any] = {
        "events": sanitised,
        "provenance_hash": provenance_hash,
    }
    if sign:
        result["provenance"] = sign_provenance(sanitised, signing_key)

    return result