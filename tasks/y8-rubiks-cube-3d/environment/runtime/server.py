"""General GUI MCP. Only this protected process owns the game/browser/state."""

import asyncio
import functools
import http.server
import json
import math
import os
import time
import threading
import uuid
import shutil
from pathlib import Path
from contextlib import asynccontextmanager
from mcp.server.fastmcp import FastMCP, Image
from playwright.async_api import async_playwright

ROOT = Path(os.environ.get("TRUSTED_DIR", "/trusted"))
GAME = Path(os.environ.get("GAME_DIR", "/opt/game"))
WIDTH, HEIGHT = 1024, 768
MAX_CALLS = int(os.environ.get("MAX_CALLS", "120"))
SETTLE_MS = 400


class Runtime:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.calls = 0
        self.closed = False
        self.errors = []
        self.warnings = []
        self.blocked = []
        self.snapshots = []
        self.started = time.time()
        self.trial_id = uuid.uuid4().hex
        self.keys = set()
        self.oracle_used = False

    async def start(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        ROOT.chmod(0o700)

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        self.http = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 8765), functools.partial(Quiet, directory=str(GAME))
        )
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.pw = await async_playwright().start()
        self.browser = await self.pw.chromium.launch(
            headless=True,
            executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None,
            args=[
                "--no-sandbox",
                "--enable-unsafe-swiftshader",
                "--autoplay-policy=no-user-gesture-required",
                "--disable-dev-shm-usage",
            ],
        )
        self.context = await self.browser.new_context(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1,
            service_workers="block",
            record_video_dir=str(ROOT / "video"),
            record_video_size={"width": WIDTH, "height": HEIGHT},
        )

        async def route(r):
            if r.request.url.startswith("http://127.0.0.1:8765/"):
                await r.continue_()
            else:
                self.blocked.append(r.request.url)
                await r.abort()

        await self.context.route("**/*", route)
        self.page = await self.context.new_page()
        self.page.on(
            "pageerror",
            lambda err: (
                self.warnings
                if str(err) == "Unable to decode audio data"
                else self.errors
            ).append(str(err)),
        )
        self.page.on("crash", lambda: self.errors.append("browser page crashed"))
        self.context.on(
            "page",
            lambda p: asyncio.create_task(p.close())
            if p != getattr(self, "page", p)
            else None,
        )
        await self.page.goto("http://127.0.0.1:8765/", wait_until="load")
        await self.page.wait_for_function(
            'typeof gameInstance?.Module?.__harborSnapshot === "function" && gameInstance.Module.calledRun',
            timeout=90000,
        )
        await self.page.wait_for_timeout(1500)
        await self.snapshot("initial")
        await self.page.screenshot(path=str(ROOT / "initial.png"))
        self.admin_path = ROOT / "admin.sock"
        self.admin_path.unlink(missing_ok=True)
        self.admin = await asyncio.start_unix_server(
            self.admin_request, path=str(self.admin_path)
        )
        self.admin_path.chmod(0o600)
        self.beat = asyncio.create_task(self.heartbeat())

    async def snapshot(self, reason):
        state = await self.page.evaluate("gameInstance.Module.__harborSnapshot()")
        value = {
            "time": time.time(),
            "reason": reason,
            "call": self.calls,
            "state": state,
        }
        self.snapshots.append(value)
        return value

    async def heartbeat(self):
        try:
            while not self.closed:
                await asyncio.sleep(1)
                async with self.lock:
                    if not self.closed:
                        await self.snapshot("heartbeat")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self.errors.append("heartbeat: " + str(e))

    def coord(self, x, y):
        if (
            not isinstance(x, (int, float))
            or not isinstance(y, (int, float))
            or not math.isfinite(x)
            or not math.isfinite(y)
            or not 0 <= x < WIDTH
            or not 0 <= y < HEIGHT
        ):
            raise ValueError("coordinates must be finite and inside 1024x768 viewport")

    def duration(self, ms, maximum=5000):
        if (
            not isinstance(ms, (int, float))
            or not math.isfinite(ms)
            or not 0 <= ms <= maximum
        ):
            raise ValueError(f"duration must be within 0..{maximum} ms")

    async def act(self, name, args, operation):
        async with self.lock:
            if self.closed:
                raise ValueError("trial finalized; browser session is closed")
            if self.calls >= MAX_CALLS:
                raise ValueError(
                    "call budget exhausted; progress is retained for verifier"
                )
            self.calls += 1
            event = {
                "time": time.time(),
                "call": self.calls,
                "tool": name,
                "arguments": args,
            }
            try:
                await operation()
                if name not in ["screenshot", "wait"]:
                    await self.page.wait_for_timeout(SETTLE_MS)
                await self.snapshot(name)
                frame = await self.page.screenshot(type="png")
                event["ok"] = True
            except Exception as e:
                event["ok"] = False
                event["error"] = str(e)
                raise
            finally:
                with (ROOT / "actions.jsonl").open("a") as f:
                    f.write(json.dumps(event) + "\n")
            return [Image(data=frame, format="png").to_image_content()]

    async def finalize(self):
        async with self.lock:
            if self.closed:
                return json.loads((ROOT / "evidence.json").read_text())
            for key in list(self.keys):
                await self.page.keyboard.up(key)
            await self.page.mouse.up()
            for _ in range(50):
                current = await self.page.evaluate(
                    "gameInstance.Module.__harborSnapshot()"
                )
                if not current.get("busy"):
                    break
                await self.page.wait_for_timeout(100)
            await self.snapshot("final")
            await self.page.screenshot(path=str(ROOT / "final.png"))
            self.closed = True
            self.beat.cancel()
            video = self.page.video
            await self.context.close()
            if video:
                await video.save_as(str(ROOT / "gameplay.webm"))
            await self.browser.close()
            await self.pw.stop()
            shutil.rmtree(ROOT / "video", ignore_errors=True)
            evidence = {
                "schema": 1,
                "trial_id": self.trial_id,
                "started_at": self.started,
                "ended_at": time.time(),
                "calls": self.calls,
                "budget": MAX_CALLS,
                "viewport": [WIDTH, HEIGHT],
                "errors": self.errors,
                "warnings": self.warnings,
                "blocked_requests": self.blocked,
                "oracle_used": self.oracle_used,
                "snapshots": self.snapshots,
            }
            temporary = ROOT / "evidence.tmp"
            temporary.write_text(json.dumps(evidence))
            temporary.replace(ROOT / "evidence.json")
            return evidence

    async def admin_request(self, reader, writer):
        try:
            command = (await asyncio.wait_for(reader.readline(), 10)).decode().strip()
            if command == "finalize":
                value = await self.finalize()
            elif command == "oracle" and os.environ.get("ORACLE_MODE") == "1":
                async with self.lock:
                    self.oracle_used = True
                    await self.page.mouse.click(815, 670)
                    await self.page.wait_for_timeout(1000)
                    for _ in range(120):
                        snap = await self.snapshot("oracle-wait")
                        state = snap["state"]
                        if (
                            state.get("controller")
                            and state.get("state") == 1
                            and not state.get("busy")
                        ):
                            break
                        await self.page.wait_for_timeout(500)
                    else:
                        raise RuntimeError("shuffle never finished")
                    turns = [
                        e
                        for e in state["events"]
                        if e["kind"] == "turn"
                        and e["epoch"] == state["epoch"]
                        and not e["manual"]
                    ]
                    if not turns:
                        raise RuntimeError("no scramble sequence")
                    for t in reversed(turns):
                        await self.page.evaluate(
                            "t=>gameInstance.Module.__harborTurn(t.axis,t.layer,t.mul)",
                            {
                                "axis": "xyz".index(t["axis"]),
                                "layer": t["layer"],
                                "mul": -t["mul"],
                            },
                        )
                        await self.page.wait_for_timeout(500)
                        for _ in range(30):
                            if not (
                                await self.page.evaluate(
                                    "gameInstance.Module.__harborSnapshot()"
                                )
                            ).get("busy"):
                                break
                            await self.page.wait_for_timeout(100)
                        await self.snapshot("oracle-turn")
                    value = {"ok": True, "turns": len(turns)}
            else:
                raise ValueError("unknown private command")
            writer.write((json.dumps({"ok": True, "result": value}) + "\n").encode())
        except Exception as e:
            writer.write((json.dumps({"ok": False, "error": str(e)}) + "\n").encode())
        finally:
            await writer.drain()
            writer.close()
            await writer.wait_closed()


runtime = Runtime()


@asynccontextmanager
async def lifespan(server):
    await runtime.start()
    try:
        async with mcp.session_manager.run():
            yield {}
    finally:
        if not runtime.closed:
            await runtime.finalize()
        runtime.admin.close()
        runtime.http.shutdown()


mcp = FastMCP(
    "General GUI Game",
    host="0.0.0.0",
    port=8000,
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
async def screenshot():
    """Observe the current game screen. Viewport is 1024x768. Returns an image."""

    async def op():
        pass

    return await runtime.act("screenshot", {}, op)


@mcp.tool()
async def click(x: float, y: float, button: str = "left", duration_ms: int = 80):
    """Click a screen coordinate with left, right, or middle button; hold for duration_ms."""
    runtime.coord(x, y)
    runtime.duration(duration_ms, 2000)
    if button not in ["left", "right", "middle"]:
        raise ValueError("invalid mouse button")

    async def op():
        await runtime.page.mouse.move(x, y)
        await runtime.page.mouse.down(button=button)
        try:
            await runtime.page.wait_for_timeout(duration_ms)
        finally:
            await runtime.page.mouse.up(button=button)

    return await runtime.act(
        "click", locals_args(x=x, y=y, button=button, duration_ms=duration_ms), op
    )


@mcp.tool()
async def move(x: float, y: float):
    """Move the pointer to a screen coordinate."""
    runtime.coord(x, y)
    return await runtime.act(
        "move", dict(x=x, y=y), lambda: runtime.page.mouse.move(x, y)
    )


@mcp.tool()
async def drag(points: list[list[float]], duration_ms: int = 600, button: str = "left"):
    """Drag continuously through 2..64 [x,y] screen points, with a held mouse button."""
    if not 2 <= len(points) <= 64:
        raise ValueError("supply 2..64 points")
    for point in points:
        if len(point) != 2:
            raise ValueError("each point must contain x,y")
        runtime.coord(*point)
    runtime.duration(duration_ms)
    if button not in ["left", "right", "middle"]:
        raise ValueError("invalid mouse button")

    async def op():
        await runtime.page.mouse.move(*points[0])
        await runtime.page.mouse.down(button=button)
        try:
            step = duration_ms / (len(points) - 1)
            for start, end in zip(points, points[1:]):
                n = max(1, math.ceil(step / 25))
                for i in range(1, n + 1):
                    await runtime.page.mouse.move(
                        start[0] + (end[0] - start[0]) * i / n,
                        start[1] + (end[1] - start[1]) * i / n,
                    )
                    await runtime.page.wait_for_timeout(step / n)
        finally:
            await runtime.page.mouse.up(button=button)

    return await runtime.act(
        "drag", dict(points=points, duration_ms=duration_ms, button=button), op
    )


@mcp.tool()
async def scroll(dx: float = 0, dy: float = 0):
    """Scroll the mouse wheel in CSS pixels."""
    if not all(math.isfinite(v) and abs(v) <= 2000 for v in [dx, dy]):
        raise ValueError("scroll values must be finite, within -2000..2000")
    return await runtime.act(
        "scroll", dict(dx=dx, dy=dy), lambda: runtime.page.mouse.wheel(dx, dy)
    )


@mcp.tool()
async def key_press(keys: str):
    """Press a key or chord such as ArrowLeft or Control+a."""
    validate_key(keys)
    return await runtime.act(
        "key_press", dict(keys=keys), lambda: runtime.page.keyboard.press(keys)
    )


@mcp.tool()
async def key_down(key: str):
    """Hold one key until key_up. Keys are released when the trial ends."""
    validate_key(key)

    async def op():
        await runtime.page.keyboard.down(key)
        runtime.keys.add(key)

    return await runtime.act("key_down", dict(key=key), op)


@mcp.tool()
async def key_up(key: str):
    """Release a held key."""
    validate_key(key, releasing=True)

    async def op():
        await runtime.page.keyboard.up(key)
        runtime.keys.discard(key)

    return await runtime.act("key_up", dict(key=key), op)


@mcp.tool()
async def wait(duration_ms: int = 1000):
    """Advance real time by 0..5000 ms and observe the resulting screen."""
    runtime.duration(duration_ms)
    return await runtime.act(
        "wait",
        dict(duration_ms=duration_ms),
        lambda: runtime.page.wait_for_timeout(duration_ms),
    )


def validate_key(key, releasing=False):
    if not key or len(key) > 80:
        raise ValueError("invalid key")
    parts = key.split("+")
    base = parts[-1]
    mods = parts[:-1]
    allowed = {
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "ArrowDown",
        "Space",
        "Enter",
        "Tab",
        "Backspace",
        "Delete",
        "Escape",
        "Shift",
        "Control",
    }
    allowed.update(chr(i) for i in range(32, 127) if chr(i) != "+")
    if base not in allowed or any(m not in ["Shift", "Control"] for m in mods):
        raise ValueError("unsupported game key or modifier")
    if (
        "Control" in mods or ("Control" in runtime.keys and not releasing)
    ) and base not in [
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "ArrowDown",
        "Space",
        "Control",
        "Shift",
    ]:
        raise ValueError(
            "browser shortcuts are disabled; Control supports game direction keys only"
        )


def locals_args(**kw):
    return kw


if __name__ == "__main__":
    import uvicorn

    app = mcp.streamable_http_app()
    app.router.lifespan_context = lifespan
    uvicorn.run(app, host="0.0.0.0", port=8000)
