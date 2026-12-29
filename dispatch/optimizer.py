"""Exact search for a small simultaneous dispatch, plus the comparison policy."""

from .market import RESERVE


def score(jobs, picks):
    assigned = {p["job"] for p in picks}
    return {
        "picks": picks,
        "unfilled": [j["id"] for j in jobs if j["id"] not in assigned],
        "points": sum(j["points"] for j in jobs if j["id"] in assigned),
        "minutes": sum(p["minutes"] for p in picks),
        "reserve": any(p["tech"] == RESERVE for p in picks),
    }


def rank(plan, goal):
    points, count = plan["points"], len(plan["picks"])
    primary = (points, count) if goal == "priority" else (count, points)
    return (*primary, -int(plan["reserve"]), -plan["minutes"])


def solve(jobs, quotes, cap, goal="priority", *, greedy=False):
    """Try one edge per job or leave it open. Skip infeasible branches early."""
    if goal not in {"priority", "coverage"} or cap < 0:
        raise ValueError("Invalid planning parameters")
    by_job = {j["id"]: [] for j in jobs}
    for q in quotes:
        if q["minutes"] <= 0:
            raise ValueError("Travel time must be positive")
        by_job[q["job"]].append(q)
    for options in by_job.values():
        options.sort(key=lambda q: (q["minutes"], q["tech"]))
    best = score(jobs, [])

    def visit(index, taken, remaining, picks):
        nonlocal best
        if index == len(jobs):
            candidate = score(jobs, picks)
            if rank(candidate, goal) > rank(best, goal):
                best = candidate
            return
        for q in by_job[jobs[index]["id"]]:
            if q["tech"] in taken or q["minutes"] > remaining:
                continue
            visit(index + 1, taken | {q["tech"]}, remaining - q["minutes"], picks + [q])
            if greedy:
                return
        # A cheap assignment now can take the only engineer for a later job.
        visit(index + 1, taken, remaining, picks)

    visit(0, set(), cap, [])
    return best


def validate(picks, jobs, available, cap):
    """Independent checks before a proposal can become a simulated assignment."""
    if not picks or len(picks) > len(jobs):
        raise ValueError("Cannot release an empty or oversized plan")
    if len({p["tech"] for p in picks}) != len(picks):
        raise ValueError("An engineer cannot take two simultaneous visits")
    if len({p["job"] for p in picks}) != len(picks):
        raise ValueError("A ticket cannot be served twice")
    if any(p not in available for p in picks):
        raise ValueError("A route is no longer available")
    if sum(p["minutes"] for p in picks) > cap:
        raise ValueError("Travel limit exceeded")
