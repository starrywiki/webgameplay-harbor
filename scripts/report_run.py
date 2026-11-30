"""Generate objective metrics and an auditable timeline for a completed run."""

import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "artifacts/model-trial"
e = json.loads((out / "evidence.json").read_text())
r = json.loads((out / "result.json").read_text())
a = [json.loads(line) for line in (out / "actions.jsonl").read_text().splitlines()]
first = None
for snap in e["snapshots"]:
    turns = [t for t in snap["state"]["events"] if t["kind"] == "turn" and t["manual"]]
    if turns:
        first = snap
        break
metrics = {
    "trial_id": e["trial_id"],
    "reward": r["reward"],
    "runtime_seconds": round(e["ended_at"] - e["started_at"], 2),
    "valid_gui_calls": e["calls"],
    "tool_histogram": dict(collections.Counter(x["tool"] for x in a)),
    "actual_manual_turns": r["manual_turns"],
    "first_manual_turn_call": first["call"] if first else None,
    "first_manual_turn_seconds": round(first["time"] - e["started_at"], 2)
    if first
    else None,
    "native_final_state": e["snapshots"][-1]["state"].get("state"),
    "native_solved": r["native_solved"],
    "runtime_errors": e["errors"],
    "runtime_warnings": e.get("warnings", []),
    "blocked_external_requests": e["blocked_requests"],
}
(out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
lines = [
    "# GUI action timeline",
    "",
    "Times are seconds since trusted runtime startup. Actual native turns are",
    "cumulative and count game moves, not pointer calls.",
    "",
    "| Call | Seconds | Tool | Native turns |",
    "|---:|---:|---|---:|",
]
for action in a:
    snaps = [
        s
        for s in e["snapshots"]
        if s["call"] == action["call"] and s["reason"] == action["tool"]
    ]
    snap = snaps[-1] if snaps else None
    count = (
        len([t for t in snap["state"]["events"] if t["kind"] == "turn" and t["manual"]])
        if snap
        else "?"
    )
    lines.append(
        f"| {action['call']} | {action['time'] - e['started_at']:.1f} | {action['tool']} | {count} |"
    )
(out / "timeline.md").write_text("\n".join(lines) + "\n")
print(json.dumps(metrics))
