"""One async worker. LangGraph owns checkpoints and the ledger owns bookings."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command

from .gateway import connected
from .ledger import Conflict, Ledger
from .workflow import build


def config(run):
    return {"configurable": {"thread_id": run}, "recursion_limit": 30}


class Dispatch:
    def __init__(self, gateway, ledger, saver, model=None):
        self.ledger = ledger
        self.graph = build(gateway, ledger, saver, model)
        self.has_model = model is not None
        self.lock = asyncio.Lock()

    async def _view(self, run):
        row = self.ledger.read(run)
        snap = await self.graph.aget_state(config(run))
        state = snap.values
        status = row["status"] if row["status"] != "open" else state.get("status", "incomplete")
        return {
            "id": run,
            "status": status,
            "current": row["revision"],
            "bookings": row["bookings"],
            "revision": state.get("revision", 0),
            "cap": row["cap"],
            "goal": state.get("goal"),
            "objective": state.get("args", {}).get("goal"),
            "jobs": state.get("jobs", []),
            "plan": state.get("proposal") if status != "escalated" else None,
            "baseline": state.get("comparison") if status != "escalated" else None,
            "trace": state.get("trace", []),
            "model_fallback": state.get("fallback", False),
        }

    async def start(self, cap=48, goal="priority", brief=""):
        if goal not in ("priority", "coverage", "interpret") or not 1 <= cap <= 120:
            raise ValueError("Invalid goal or travel budget")
        if goal == "interpret" and (not self.has_model or not brief.strip()):
            raise ValueError("Interpretation needs a local model and a short request")
        async with self.lock:
            run = uuid4().hex
            self.ledger.start(run, cap)
            await self.graph.ainvoke(
                {"run": run, "cap": cap, "goal": goal, "brief": brief, "trace": []}, config(run)
            )
            return await self._view(run)

    async def view(self, run):
        async with self.lock:
            return await self._view(run)

    async def absence(self, run):
        async with self.lock:
            current = await self._view(run)
            if current["status"] != "review":
                raise Conflict("Only a waiting plan can change")
            self.ledger.absence(run)
            return await self._view(run)

    async def decide(self, run, revision, action):
        if action not in ("approve", "reject"):
            raise ValueError("Unknown decision")
        async with self.lock:
            current = await self._view(run)
            if revision != current["revision"]:
                raise Conflict("Review the newest proposal")
            if current["status"] == {"approve": "approved", "reject": "rejected"}[action]:
                return current
            if current["status"] != "review":
                raise Conflict("No pending decision")
            await self.graph.ainvoke(
                Command(resume={"action": action, "revision": revision}), config(run)
            )
            return await self._view(run)


@asynccontextmanager
async def service(root="runtime", model=None, gateway=None):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(root / "dispatch.db")
    async with AsyncSqliteSaver.from_conn_string(str(root / "checkpoints.db")) as saver:
        if gateway is not None:
            yield Dispatch(gateway, ledger, saver, model)
        else:
            async with connected() as tools:
                yield Dispatch(tools, ledger, saver, model)
