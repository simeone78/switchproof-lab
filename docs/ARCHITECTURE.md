# Architecture (EN)

## Design

- `core.py`: local `.py` file inventory (SHA-256), conservative snapshot schema and deterministic comparison.
- `cli.py`: explicit actions: `snapshot`, `test`, `compare`, `demo`, `events`, `dashboard`.
- `report.py`: local HTML, inline styles and scripts; EN/IT content toggle, escaped user strings.
- `demo.py`: clearly synthetic fixtures, explicitly not routed-model evidence.

- `events.py`: source event-chain and manifest validation, private projection and shared-key HMAC helpers.
- `public_export.py`: closed `switchproof-public-v1` minimised projection with per-export aliases.
- `dashboard.py`: strict projection-schema validation and static HTML rendering; browser controls use DOM text and attributes, no input-generated scripts. It does not reverify source digests.

See [event export policy](EVENT_EXPORT.md) for disclosure limits. No projection or dashboard is proof of upstream identity.

## Evidence levels

1. **User-provided state:** goal, decisions, task labels, requested model. These are assertions, not independently verified facts.
2. **Observed locally:** SHA-256 file hashes and actual subprocess exit code captured by the CLI. The command is chosen by the user, may be insufficient, and can mutate the workspace.
3. **Not observed:** actual upstream/model identity, automatic gateway failover, who authored a change, hidden tool context, correctness of all product requirements.

A newly completed task receives a PASS only when a real `test` record includes that task, exit code 0, unchanged file hashes during test, and hashes matching the *after* snapshot. This is a mechanical audit rule, not an assertion that the task is truly correct. Files changed after a test invalidate that evidence.

## Data and privacy

Snapshots contain no source code. Their goals, decisions, task labels, relative file paths, command arguments and SHA-256 hashes may still reveal details. No API calls or telemetry. Snapshots are plain JSON, neither tamper-proof nor signed. Never claim upstream attestation from the requested model label.

## Explicit non-goals

Not an automatic Claude Code hook installer, proxy, provider router, public-key signature or independently verifiable attestation system, complete coverage/quality analyzer, live GitHub app, or general guarantee of continuity.
