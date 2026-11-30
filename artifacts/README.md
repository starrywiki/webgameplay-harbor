# Recorded evidence

| Directory | Meaning |
|---|---|
| `container-tests` | Production image no-progress baseline, MCP protocol and isolation checks |
| `container-oracle` | Explicit private Oracle, native solved state, reward 1.0 |
| `harbor-zero` | Full Harbor no-op trial, reward 0.0 |
| `self-tests` | Host development checks, corruption rejection and budget behavior |
| `integration-regression` | Earlier unscored integration failure and numerical regression explanation |
| `model-trial` | Canonical fresh multimodal-model Harbor trial after the fix |

Every canonical trial keeps its own video, action log, verifier evidence and
reward together. `oracle_used=true` is only valid in self-test artifacts. The
production verifier rejects it as a model-trial submission. The earlier
integration failure has **no reward** and is never counted as a successful
scored trial.
