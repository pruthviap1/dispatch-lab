"""A bounded observation loop with a durable, revision-specific approval interrupt."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .gateway import ToolFailure
from .optimizer import solve
from .planner import choose


class State(TypedDict, total=False):
    run: str
    cap: int
    goal: str
    brief: str
    revision: int
    absent: list
    jobs: list
    seen: list
    quotes: list
    regular_plan: dict
    reserve_checked: bool
    fallback: bool
    selected: str
    args: dict
    controller: str
    proposal: dict
    comparison: dict
    decision: dict
    status: str
    trace: list


def log(state, event, detail):
    return state.get("trace", []) + [{"event": event, "detail": detail}]


def build(gateway, ledger, saver, model=None):
    async def observe(state):
        rev = ledger.read(state["run"])["revision"]
        try:
            board = await gateway.call("read_shift")
        except ToolFailure:
            return {"status": "escalated", "trace": log(state, "Stopped", "Shift unavailable")}
        return {
            "revision": rev,
            "absent": ["Maya"] if rev else [],
            "jobs": board["jobs"],
            "seen": [],
            "quotes": [],
            "reserve_checked": False,
            "regular_plan": {},
            "fallback": False,
            "status": "planning",
            "decision": {},
            "proposal": {},
            "comparison": {},
            "trace": log(
                state,
                "read_shift",
                f"Roster v{rev + 1} · " + ("Maya unavailable" if rev else "Four regular engineers"),
            ),
        }

    async def plan(state):
        action, source = await choose(state, model)
        trace = state["trace"]
        if source == "fallback":
            trace = log(state, "Model fallback", "Invalid or unavailable tool call. Using policy.")
        return {
            "selected": action.name,
            "args": action.arguments(),
            "controller": source,
            "fallback": state["fallback"] or source == "fallback",
            "trace": trace,
        }

    async def inspect(state):
        name, args = state["selected"], state["args"]
        try:
            result = await gateway.call(name, **args)
        except ToolFailure:
            return {"status": "escalated", "trace": log(state, "Stopped", "Route data unavailable")}
        new = [q for q in result["routes"] if q["tech"] not in state["absent"]]
        quotes = state["quotes"] + new
        seen = state["seen"] + ([args["skill"]] if "skill" in args else [])
        regular = (
            state["regular_plan"]
            if name == "reserve_routes"
            else solve(state["jobs"], quotes, state["cap"])
        )
        # All job points are positive. A complete regular plan cannot lose on
        # either goal, and the regular team wins the tie before travel time.
        detail = f"{args.get('skill', 'backup')} · {len(new)} eligible route{'s' if len(new) != 1 else ''} · {state['controller']}"
        return {
            "seen": seen,
            "quotes": quotes,
            "regular_plan": regular,
            "reserve_checked": name == "reserve_routes",
            "trace": log(state, name, detail),
        }

    def recommend(state):
        goal = state["args"]["goal"]
        params = state["jobs"], state["quotes"], state["cap"], goal
        proposal = solve(*params)
        baseline = solve(*params, greedy=True)
        status = "review" if proposal["picks"] else "escalated"
        msg = (
            f"{goal} · {proposal['points']} points · {proposal['minutes']} min"
            f" · {state['controller']}"
        )
        return {
            "proposal": proposal,
            "comparison": baseline,
            "status": status,
            "trace": log(state, "recommend", msg),
        }

    def review(state):
        # No writes here. LangGraph restarts an interrupted node when resumed.
        decision = interrupt({"revision": state["revision"], "proposal": state["proposal"]})
        if decision["revision"] != state["revision"]:
            raise ValueError("Wrong proposal version")
        return {"decision": decision}

    def record(state):
        action = state["decision"]["action"]
        status = ledger.decide(state["run"], state["revision"], action, state["proposal"]["picks"])
        message = {
            "stale": "Roster changed. Approval discarded. Replanning.",
            "approved": "Simulated bookings saved once.",
            "rejected": "No bookings saved.",
        }
        return {"status": status, "trace": log(state, status, message[status])}

    graph = StateGraph(State)
    for name, fn in [
        ("observe", observe),
        ("plan", plan),
        ("inspect", inspect),
        ("recommend", recommend),
        ("review", review),
        ("record", record),
    ]:
        graph.add_node(name, fn)
    graph.add_edge(START, "observe")
    for source in ("observe", "inspect"):
        graph.add_conditional_edges(source, lambda s: END if s["status"] == "escalated" else "plan")
    graph.add_conditional_edges(
        "plan", lambda s: "recommend" if s["selected"] == "recommend" else "inspect"
    )
    graph.add_conditional_edges("recommend", lambda s: "review" if s["status"] == "review" else END)
    graph.add_edge("review", "record")
    graph.add_conditional_edges("record", lambda s: "observe" if s["status"] == "stale" else END)
    return graph.compile(checkpointer=saver)
