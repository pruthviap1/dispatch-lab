"""Reproducible optimizer benchmark. No model, network or measured travel data."""

import json
from itertools import product
from random import Random

from .market import STAFF, VISITS, offers
from .optimizer import rank, solve, validate


def oracle(jobs, quotes, cap, goal):
    """Independent exhaustive Cartesian product. Verify objective values, not tie order."""
    grouped = [[None] + [q for q in quotes if q["job"] == j["id"]] for j in jobs]
    best = (0, 0, 0, 0)
    for combination in product(*grouped):
        techs = [c["tech"] for c in combination if c]
        time = sum(c["minutes"] for c in combination if c)
        if len(techs) != len(set(techs)) or time > cap:
            continue
        points = sum(j["points"] for j, c in zip(jobs, combination, strict=True) if c)
        first = (points, len(techs)) if goal == "priority" else (len(techs), points)
        best = max(best, (*first, -int("Zoya" in techs), -time))
    return best


def scenarios(count=120, seed=27):
    rng = Random(seed)
    for i in range(count):
        staff = {
            name: (skills, [max(2, t + rng.randint(-5, 6)) for t in times])
            for name, (skills, times) in STAFF.items()
        }
        if i % 3 == 0:
            del staff[rng.choice(["Maya", "Ravi", "Isha", "Dev"])]
        jobs = rng.sample(VISITS, k=len(VISITS))
        regular = offers(staff=staff)
        backup = offers(reserve=True, staff=staff)
        yield jobs, regular, backup, rng.randint(22, 63)


def evaluate():
    report = {}
    for goal in ("priority", "coverage"):
        stats = dict(
            cases=0,
            oracle_matches=0,
            reserve_lookups=0,
            more_points=0,
            more_visits=0,
            same_rank=0,
            planned_points=0,
            nearest_points=0,
            planned_visits=0,
            nearest_visits=0,
        )
        for jobs, regular, backup, cap in scenarios():
            stats["cases"] += 1
            regular_only = solve(jobs, regular, cap, goal)
            checked = bool(regular_only["unfilled"])
            stats["reserve_lookups"] += int(checked)
            quotes = regular + backup if checked else regular
            planned = solve(jobs, quotes, cap, goal)
            nearest = solve(jobs, quotes, cap, goal, greedy=True)
            target = oracle(jobs, regular + backup, cap, goal)
            for label, result in (("planned", planned), ("nearest", nearest)):
                if result["picks"]:
                    validate(result["picks"], jobs, quotes, cap)
                stats[label + "_visits"] += len(result["picks"])
                stats[label + "_points"] += result["points"]
            stats["oracle_matches"] += int(rank(planned, goal) == target)
            stats["more_points"] += int(planned["points"] > nearest["points"])
            stats["more_visits"] += int(len(planned["picks"]) > len(nearest["picks"]))
            stats["same_rank"] += int(rank(planned, goal) == rank(nearest, goal))
        report[goal] = stats
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
