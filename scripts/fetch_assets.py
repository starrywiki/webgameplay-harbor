"""Fetch the exact original build, verifying pinned SHA-256 before installation."""

from pathlib import Path
import concurrent.futures
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "tasks/y8-rubiks-cube-3d/environment/vendor/original"
BASE = "https://game317361.konggames.com/gamez/0031/7361/live/"


def fetch(pair):
    name, digest = pair
    target = DEST / name
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
        return name + " cached"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".download")
    subprocess.run(
        [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--retry",
            "2",
            BASE + name,
            "-o",
            str(tmp),
        ],
        check=True,
    )
    if hashlib.sha256(tmp.read_bytes()).hexdigest() != digest:
        tmp.unlink()
        raise RuntimeError("Upstream asset changed: " + name)
    tmp.replace(target)
    return name + " verified"


if __name__ == "__main__":
    pairs = json.loads((ROOT / "scripts/original-hashes.json").read_text()).items()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(fetch, pairs):
            print(result)
