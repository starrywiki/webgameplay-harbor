# Reproduction and artifact guide

## Exact commands

```bash
# Setup; uv must be installed and Docker must be running.
./scripts/bootstrap.sh
./scripts/build.sh

# Isolated production image: kernel egress deny, no-op score, MCP protocol,
# image blocks, invalid inputs, browser shortcuts, reconnect and permissions.
./scripts/self-test.sh

# Explicitly private Oracle container; never exposed to the trial agent.
./scripts/oracle-test.sh

# Full Harbor baseline (a real Harbor trial, no model needed).
.venv/bin/harbor run -p tasks/y8-rubiks-cube-3d -a nop \
  --jobs-dir jobs --job-name zero-harbor-check

# Full model trial, using an existing Codex login.
# Pick a fresh JOB_NAME for repeated runs.
JOB_NAME=model-trial ./scripts/run-model.sh
```

`MODEL` can override the model ID, e.g. `MODEL=openai/<your-multimodal-model>`.
Run `codex login` before a model trial if no login is available. Do not put auth
files or API keys in the project. An operator can instead configure Harbor's
API-key authentication directly; the convenience script defaults to login auth.

The game service is **offline during the trial**. Build-time image/package
fetches and the harness-to-model API connection are separate concerns. No GPU
is requested. Docker images contain all game resources and runtime dependencies.

## Expected results

| Command | Expected outcome |
|---|---|
| `self-test.sh` | reward 0.0, protocol/permissions/egress checks pass |
| `oracle-test.sh` | reward 1.0, `oracle_used=true` |
| Harbor `-a nop` | one trial, reward 0.0, zero exceptions |
| `run-model.sh` | authentic GUI trace + video + objective score; solving is not guaranteed |

Artifacts in the repository are one recorded set; rerunning self-tests replaces
the corresponding self-test artifacts. Harbor runs create fresh trial volumes
and browsers and use the job name as their output destination.

## Inspect a run

- `reward.txt`: a single float.
- `result.json`: explanation, actual manual turns and eligible cube epochs.
- `evidence.json`: protected native state observations, seed, turn history,
  errors/warnings, initial/final snapshots and trial identity.
- `actions.jsonl`: exact GUI commands and timestamps.
- `gameplay.webm`: complete browser recording, including model thinking time.
- `initial.png` / `final.png`: boundary screenshots.
- Model-trial trajectory files: actual Codex messages/tool calls from the same run.

Do not compare Oracle videos with a model score. The production verifier rejects
Oracle-tagged evidence. The private mode is only enabled by the development
Compose overlay and is absent from production `environment/docker-compose.yaml`.

## Failures and debugging

A missing socket, browser crash, invalid/missing sticker data or native/replica
mismatch must raise a verifier error. `error.txt` contains the reason; there must
be no stale `reward.txt`. A legitimate inability to solve produces 0.0 normally.
The finalization socket remains alive after the model's time/call budget expires.

For Docker Desktop on macOS, an internal-only service is deliberately not made
public through a host port. MCP smoke tests run inside the isolated service;
Codex reaches it through the Compose network. macOS system HTTP proxies must not
be used for internal `game` hostnames. The MCP test client explicitly bypasses
environment/system proxies for its internal connection.

The HTTP server uses the **application** lifespan for the persistent browser,
not an MCP per-request/session lifespan. A reconnect must preserve the browser
and cumulative call budget. One initial snapshot and a cumulative call count
are explicitly checked after the transport reconnect test.

## Optional host development tests

The required acceptance commands above use Docker and do not require a host
browser. To run the additional host tests, install the matching Playwright
Chromium first (or explicitly set CHROMIUM_EXECUTABLE to your own browser):

```bash
.venv-runtime/bin/python -m playwright install chromium
.venv-runtime/bin/python dev-tests/integration.py baseline
.venv-runtime/bin/python dev-tests/integration.py positive
.venv-runtime/bin/python dev-tests/integration.py interaction
.venv-runtime/bin/python dev-tests/integration.py budget
.venv-runtime/bin/python dev-tests/check_evidence.py
```
