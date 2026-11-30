import json
import os
import socket
import sys
import shutil
from pathlib import Path
from grade import grade


def request(command):
    sock = socket.socket(socket.AF_UNIX)
    sock.settimeout(90)
    sock.connect("/trusted/admin.sock")
    sock.sendall((command + "\n").encode())
    with sock.makefile("rb") as f:
        reply = json.loads(f.readline())
    sock.close()
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error"))
    return reply["result"]


if __name__ == "__main__":
    out = Path("/logs/verifier")
    out.mkdir(parents=True, exist_ok=True)
    reward = out / "reward.txt"
    reward.unlink(missing_ok=True)
    try:
        evidence = request("finalize")
        expected = json.loads(Path("/trusted/evidence.json").read_text())
        if evidence != expected:
            raise RuntimeError("sealed evidence mismatch")
        for name in [
            "evidence.json",
            "actions.jsonl",
            "initial.png",
            "final.png",
            "gameplay.webm",
        ]:
            src = Path("/trusted") / name
            if src.exists():
                shutil.copyfile(src, out / name)
        result = grade(evidence, allow_oracle=os.environ.get("ALLOW_ORACLE") == "1")
        (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        temp = out / "reward.tmp"
        temp.write_text(str(result["reward"]) + "\n")
        temp.replace(reward)
        print(json.dumps(result))
    except Exception as exc:
        (out / "error.txt").write_text(type(exc).__name__ + ": " + str(exc) + "\n")
        print("VERIFIER ERROR:", exc, file=sys.stderr)
        sys.exit(2)
