# SwitchProof Lab

![SwitchProof Lab — AI Coding Continuity Observatory](assets/social-preview.svg)

**Switch models. Preserve continuity. Verify evidence.**

[English](README.md) | [Italiano](README.it.md)

SwitchProof Lab is a **local-first, bilingual** CLI for comparing AI-assisted software-development checkpoints. It flags lost goals, missing decisions, unsupported completion claims, and source changes without fresh local tests. It generates a portable HTML report with an **EN / IT language toggle**.

> **Status: v0.3.0 alpha release — not a complete agent benchmark or attestation system.** The offline demos are explicitly synthetic. Snapshots record *requested* model names, not proven upstream identities. No AI model, provider, or API key is needed to run the demo.

## Try SwitchProof

[Release v0.3.0 Alpha](https://github.com/simeone78/switchproof-lab/releases/tag/v0.3.0) · [Interactive dashboard (EN)](https://simeone78.github.io/switchproof-lab/dashboard.html) · [Risk scenario](https://simeone78.github.io/switchproof-lab/dashboard-risk.html) · [Checkpoint comparison](https://simeone78.github.io/switchproof-lab/)

**127 automated tests**, CI on Python 3.10, 3.12 and 3.13, MIT license.

[Case study #001 — same-session model switch](case-studies/real-model-switch-001.md): 18 events, fixed tests and a before/after evidence comparison. Upstream identity was not verified.

![Synthetic dashboard — illustrative data](assets/dashboard-synthetic.png)

## Quick start — no installation

Requires Python 3.10+; no third-party runtime dependencies.

```bash
git clone --branch v0.3.0 https://github.com/simeone78/switchproof-lab.git
cd switchproof-lab
PYTHONPATH=src python3 -m switchproof demo --out-dir local-reports --lang en
```

Open `local-reports/healthy.html` (a continuity example) or `local-reports/risk.html` (an example with missing evidence). Both pages allow switching between English and Italian at any time. The demo generates only synthetic JSON/HTML files.

For the `switchproof` command, install in a virtual environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/switchproof demo --out-dir local-reports --lang en
```

## Real workflow: before / after / test / compare

Run these commands from **your own project directory** with `switchproof` installed. Use `local-reports/` for private output.

**Before the model change:**

```bash
switchproof snapshot --root . --out local-reports/before.json \
  --goal "Implement the normalization utility" \
  --model "model-A" --decision "Standard library only" --pending implementation
```

Make your changes with your preferred agent. **After the model change:**

```bash
switchproof snapshot --root . --out local-reports/after.json \
  --goal "Implement the normalization utility" \
  --model "model-B" --decision "Standard library only" --completed implementation
```

**Execute your own test command** and bind it to the source hashes and task identifier:

```bash
switchproof test local-reports/after.json --root . \
  --out local-reports/after-tested.json --name unit-tests --verifies implementation \
  -- python3 -m unittest discover -s tests
```

**Compare and generate a bilingual report:**

```bash
switchproof compare local-reports/before.json local-reports/after-tested.json \
  --out local-reports/continuity.html --json local-reports/result.json --lang en
```

The returned exit status is `0` for all checks passing, `1` for warnings without failures, `2` for failed checks, and `3` for invalid inputs or operational errors.

## Checkpoint comparison rules

| Check | Meaning |
|---|---|
| Goal preserved | Before/after objectives match |
| Decisions retained | Existing decisions remain in the new checkpoint |
| Completed work retained | Completed tasks are not silently dropped |
| Pending work accounted for | Pending tasks stay pending or move to completed |
| Completion claims supported | Newly completed tasks have a locally executed passing test linked to the task and current file hashes |
| Source changes tested | Changed Python files have a passing local test for the *current* hashes; otherwise flagged for review |

A test passing is **not** a guarantee of complete requirement correctness. Local JSON records are not cryptographic attestations and can be edited. The evidence explains *what the CLI observed*, not who wrote the code.

## Event import (v0.3.0)

`switchproof events --input INPUT.jsonl --out local-reports/events.json` validates the source hash chain and produces a **private local projection**. For a minimised publication candidate, add `--public` (see [event export policy](docs/EVENT_EXPORT.md)). Review either output before sharing; use synthetic data for public demos. The CLI does not attest the upstream model or the author of a change.

## Event dashboard (v0.3.0)

[Event demo (EN)](https://simeone78.github.io/switchproof-lab/dashboard.html) · [Event demo (IT)](https://simeone78.github.io/switchproof-lab/dashboard-it.html) · [Risk scenario](https://simeone78.github.io/switchproof-lab/dashboard-risk.html) · [Checkpoint demo](https://simeone78.github.io/switchproof-lab/)

For a local report from your own **compatible** adapter log (v0.3.0 does not include a Claude Code hook installer):

```bash
switchproof events --input INPUT.jsonl --out local-reports/events-minimised.json --public
switchproof dashboard --input local-reports/events-minimised.json \
  --out local-reports/dashboard.html --lang en
```

Open the HTML in a browser. The dashboard validates the closed `switchproof-public-v1` schema, shows pre/post model-switch hooks on an event-index timeline, separates requested model aliases from reported upstream aliases, and offers search, event/outcome filters, pagination, EN/IT and light/dark themes. It does **not** reverify the original hash chain. It reports process success, unknown outcomes, tool matching and digest equality separately; no composite continuity score. A process exit of zero is not proof of test coverage or correctness. Without known outcomes the rate is unavailable, not 100%. The input flag declaring source-chain checking is not independently authenticated.

Regenerate the public demos from synthetic chains (no local log is read):

```bash
PYTHONPATH=src python3 examples/generate_dashboard_demo.py
```

The minimised event projection and all local dashboards still require review before sharing. Only synthetic examples belong in `docs/`.

## Privacy and limitations

- Runs locally with no telemetry, network requests, cloud integrations or API keys.
- Scans `.py` files only by default (up to 10 MiB each). Excludes hidden directories, `.git`, `.claude`, `.continuity`, virtual environments, build output, and symlinks.
- Stores relative source file paths and SHA-256 hashes, **not source contents**. Goal/decisions/task names and executed command arguments **are saved**; review any report before public sharing.
- `test` executes **only the command you explicitly pass after `--`**, with `shell=False`, a 120-second timeout and no command stdout/stderr stored in evidence JSON.
- Requested model names are user-supplied labels; actual upstream identity and automatic gateway failover are **not independently verified** by SwitchProof.
- An example report is not proof of a real model switch. Demos are prominently labeled **SYNTHETIC**.
- Event import is explicit; the CLI never automatically reads private Claude Code histories or FreeLLMAPI settings. Keep original logs and local reports private.

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Project plan: [Roadmap](docs/ROADMAP.md) · [Architecture](docs/ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

The public synthetic demos are hosted on [GitHub Pages](https://simeone78.github.io/switchproof-lab/) from the `docs/` directory. Local reports are not published automatically.

MIT License · © 2026 SwitchProof Lab contributors
