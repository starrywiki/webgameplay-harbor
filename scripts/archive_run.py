"""Archive one completed Harbor trial without credentials or unrelated job files."""

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("job", type=Path)
parser.add_argument("--output", type=Path, default=ROOT / "artifacts/model-trial")
args = parser.parse_args()
trials = [p.parent for p in args.job.glob("*/result.json")]
if len(trials) != 1:
    raise SystemExit("Expected exactly one completed trial")
trial = trials[0]
result = json.loads((trial / "result.json").read_text())
out = args.output
out.mkdir(parents=True, exist_ok=True)
verifier = trial / "verifier"
if result.get("exception_info"):
    print(
        "Trial recorded exception:",
        result["exception_info"].get("exception_type", "see trial result"),
    )
if not (verifier / "reward.txt").is_file():
    raise SystemExit("Verifier reward missing")
for p in verifier.iterdir():
    if p.is_file():
        shutil.copyfile(p, out / p.name)
for source, target in [
    (args.job / "result.json", "harbor-job-result.json"),
    (trial / "result.json", "harbor-trial-result.json"),
    (trial / "config.json", "harbor-trial-config.json"),
]:
    if source.exists():
        shutil.copyfile(source, out / target)
# ATIF is the portable full trajectory. Preserve native tool/image events as well.
for name in ["trajectory.json", "trajectory.jsonl"]:
    if (trial / name).is_file():
        shutil.copyfile(trial / name, out / name)
agent = trial / "agent"
if agent.exists():
    for p in agent.rglob("*"):
        if p.is_file() and (
            p.name in ["codex.txt", "trajectory.json", "trajectory.jsonl"]
            or p.name.startswith("rollout-")
            or (p.suffix == ".png" and "images" in p.relative_to(agent).parts)
        ):
            dest = out / "agent" / p.relative_to(agent)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dest)
print(out)
