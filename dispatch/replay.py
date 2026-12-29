"""Generate static demo states by running the live graph with its real MCP server."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .service import service


async def record():
    captures = {}
    with TemporaryDirectory() as tmp:
        async with service(tmp) as engine:
            for cap in (35, 48, 60):
                for goal in ("priority", "coverage"):
                    first = await engine.start(cap, goal)
                    run = first["id"]
                    assert first["status"] == "review"
                    await engine.absence(run)
                    revised = await engine.decide(run, 0, "approve")
                    assert revised["status"] == "review" and not revised["bookings"]
                    assert revised["revision"] == 1
                    for item in (first, revised):
                        item.pop("id")
                    captures[f"{cap}-{goal}"] = [first, revised]
    return "window.DISPATCH_REPLAY = " + json.dumps(captures, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    path = Path(__file__).resolve().parents[1] / "docs" / "assets" / "replay.js"
    payload = asyncio.run(record())
    if args.check:
        if path.read_text(encoding="utf-8") != payload:
            raise SystemExit("Recorded runs changed. Inspect and regenerate the replay.")
        print("All 12 proposals match the saved replay.")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload, encoding="utf-8")
