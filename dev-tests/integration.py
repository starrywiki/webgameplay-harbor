"""Exercise the real native game, not a fabricated winning-state JSON."""

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
case = sys.argv[1]
out = ROOT / "artifacts/self-tests" / case
out.mkdir(parents=True, exist_ok=True)
os.environ["TRUSTED_DIR"] = str(out)
os.environ["GAME_DIR"] = str(ROOT / "tasks/y8-rubiks-cube-3d/environment/game")
os.environ["ORACLE_MODE"] = "1"
if case == "budget":
    os.environ["MAX_CALLS"] = "6"

sys.path.insert(0, str(ROOT / "tasks/y8-rubiks-cube-3d/environment/runtime"))
sys.path.insert(0, str(ROOT / "tasks/y8-rubiks-cube-3d/tests"))
import server
from grade import grade, EvidenceError


async def command(text):
    reader, writer = await asyncio.open_unix_connection(str(out / "admin.sock"))
    writer.write((text + "\n").encode())
    await writer.drain()
    reply = json.loads(await reader.readline()) if text != "finalize" else None
    writer.close()
    await writer.wait_closed()
    return reply


async def main():
    r = server.runtime
    await r.start()
    if case == "positive":
        reply = await command("oracle")
        if not reply["ok"]:
            raise AssertionError(reply)
    elif case == "budget":
        await server.click(815, 670)
        for _ in range(100):
            state = await r.page.evaluate("gameInstance.Module.__harborSnapshot()")
            if (
                state.get("state") == 1
                and state.get("controller")
                and not state.get("busy")
            ):
                break
            await asyncio.sleep(0.3)
        await server.drag([[450, 300], [600, 300]], 1000)
        await server.drag([[450, 450], [450, 280]], 1000)
        await server.drag([[600, 400], [450, 400]], 1000)
        await server.screenshot()
        await server.move(10, 10)
        before = await r.page.evaluate("gameInstance.Module.__harborSnapshot()")
        assert any(t["kind"] == "turn" and t["manual"] for t in before["events"])
        try:
            await server.screenshot()
        except ValueError:
            pass
        else:
            raise AssertionError("budget was not enforced")
        after = await r.page.evaluate("gameInstance.Module.__harborSnapshot()")
        assert before["events"] == after["events"] and before["epoch"] == after["epoch"]
    elif case == "interaction":
        await server.click(815, 670)
        for _ in range(100):
            state = await r.page.evaluate("gameInstance.Module.__harborSnapshot()")
            if (
                state.get("state") == 1
                and state.get("controller")
                and not state.get("busy")
            ):
                break
            await asyncio.sleep(0.3)
        await r.page.screenshot(path=str(out / "before-drag.png"))
        await server.drag([[450, 300], [600, 300]], 1000)
        await server.drag([[450, 450], [450, 280]], 1000)
        await server.drag([[600, 400], [450, 400]], 1000)
        try:
            await server.click(-1, 20)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid coordinate accepted")
    evidence = await r.finalize()
    result = grade(evidence, allow_oracle=case == "positive")
    expected = 1.0 if case == "positive" else 0.0
    assert result["reward"] == expected, (case, result)
    if case == "positive":
        try:
            grade(evidence)
        except EvidenceError:
            pass
        else:
            raise AssertionError("oracle evidence accepted as model run")
    if case in ["interaction", "budget"]:
        assert result["manual_turns"] > 0, result
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "reward.txt").write_text(str(result["reward"]) + "\n")
    # Corruption is an error, never a zero score.
    import copy

    bad = copy.deepcopy(evidence)
    bad["snapshots"].pop()
    try:
        grade(bad, allow_oracle=True)
    except EvidenceError:
        pass
    else:
        raise AssertionError("missing final evidence accepted")
    print(json.dumps({"case": case, **result}), flush=True)
    r.admin.close()
    r.http.shutdown()
    r.http.server_close()


asyncio.run(main())
