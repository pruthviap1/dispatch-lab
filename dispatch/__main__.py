"""Try the stale approval case or start the local console."""

import argparse
import asyncio
import json
import os
from tempfile import TemporaryDirectory

from .planner import Ollama
from .service import service


async def demo():
    model = os.getenv("DISPATCH_MODEL")
    with TemporaryDirectory() as tmp:
        async with service(tmp, model=Ollama(model) if model else None) as engine:
            initial = await engine.start()
            run = initial["id"]
            await engine.absence(run)
            revised = await engine.decide(run, 0, "approve")
            print(json.dumps({"original": initial["plan"], "after_absence": revised}, indent=2))
            print("Simulation paused again. No bookings were committed.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--demo", action="store_true", help="Simulate a stale approval and exit")
    args = cli.parse_args()
    if args.demo:
        asyncio.run(demo())
    else:
        import uvicorn

        uvicorn.run("dispatch.api:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
