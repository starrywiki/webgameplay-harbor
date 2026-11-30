"""Adversarial grading checks using evidence captured from the actual game."""

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tasks/y8-rubiks-cube-3d/tests"))
from grade import grade, EvidenceError, group_solved

# Native uses floor, not nearest rounding. Slight transform residuals matter.
assert group_solved([[0.99999994, 0, 0], [1.0, 1, 1], [1.0, 2, 2]]) is False
assert group_solved([[1.0, 0, 0], [1.0, 1, 1], [1.0, 2, 2]]) is True

p = json.loads((ROOT / "artifacts/self-tests/positive/evidence.json").read_text())
z = json.loads((ROOT / "artifacts/self-tests/baseline/evidence.json").read_text())
i = json.loads((ROOT / "artifacts/self-tests/interaction/evidence.json").read_text())
assert grade(z)["reward"] == 0
assert grade(i)["reward"] == 0 and grade(i)["manual_turns"] > 0
assert grade(p, allow_oracle=True)["reward"] == 1
mutations = {
    "crash": lambda e: e["errors"].append("browser crashed"),
    "missing-final": lambda e: e["snapshots"].pop(),
    "missing-stickers": lambda e: e["snapshots"][-1]["state"]["groups"][0][
        "points"
    ].pop(),
    "nan-coordinate": lambda e: e["snapshots"][-1]["state"]["groups"][0]["points"][
        0
    ].__setitem__(0, float("nan")),
    "native-disagreement": lambda e: e["snapshots"][-1]["state"].__setitem__(
        "native_solved", False
    ),
}
for name, mutate in mutations.items():
    bad = copy.deepcopy(p)
    mutate(bad)
    try:
        grade(bad, allow_oracle=True)
    except EvidenceError:
        pass
    else:
        raise AssertionError(name + " did not invalidate evidence")
# A completed initial/menu cube cannot be counted without a real scrambled epoch.
bad = copy.deepcopy(p)
bad["snapshots"] = [bad["snapshots"][0], bad["snapshots"][-1]]
assert grade(bad, allow_oracle=True)["reward"] == 0
# A completed previous cube does not transfer credit to a new epoch.
bad = copy.deepcopy(p)
bad["snapshots"][-1]["state"]["epoch"] += 1
assert grade(bad, allow_oracle=True)["reward"] == 0
try:
    grade(p)
except EvidenceError:
    pass
else:
    raise AssertionError("private oracle accepted as model run")


def scramble(e):
    return [
        t
        for t in e["snapshots"][-1]["state"]["events"]
        if t["kind"] == "turn" and not t["manual"]
    ]


assert scramble(p) == scramble(i), "seeded scramble is not reproducible"
print(
    json.dumps(
        {
            "baseline": 0.0,
            "oracle": 1.0,
            "gui_manual_turns": grade(i)["manual_turns"],
            "corruption_cases_rejected": list(mutations),
            "menu_and_restart_gates": True,
            "oracle_submission_rejected": True,
            "deterministic_scramble": True,
        }
    )
)
