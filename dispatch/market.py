"""A fixed, fictional wave of simultaneous service visits. Times are illustrative."""

from typing import Literal

Skill = Literal["network", "power", "cooling"]

VISITS = [
    dict(id="T1", title="Router outage", site="Indiranagar", skill="network", points=4, limit=20),
    dict(id="T2", title="Power relay", site="Domlur", skill="power", points=8, limit=18),
    dict(id="T3", title="Cooling unit", site="Ulsoor", skill="cooling", points=3, limit=23),
    dict(id="T4", title="Wi-Fi check", site="Koramangala", skill="network", points=2, limit=25),
]

# Skill set and minutes from each engineer's starting location to T1 ... T4.
STAFF = {
    "Maya": (["network", "power"], [6, 9, 27, 19]),
    "Dev": (["network"], [12, 25, 16, 23]),
    "Isha": (["cooling"], [24, 25, 10, 35]),
    "Ravi": (["cooling", "network"], [21, 28, 7, 11]),
    "Zoya": (["network", "power", "cooling"], [18, 17, 20, 19]),
}
RESERVE = "Zoya"


def offers(skill=None, *, reserve=False, staff=None):
    """Reveal only edges meeting both skill and arrival limits."""
    quotes = []
    for name, (skills, times) in (STAFF if staff is None else staff).items():
        if (name == RESERVE) != reserve:
            continue
        for job, minutes in zip(VISITS, times, strict=True):
            if skill and job["skill"] != skill:
                continue
            if job["skill"] in skills and minutes <= job["limit"]:
                quotes.append(dict(job=job["id"], tech=name, minutes=minutes))
    return quotes


def board():
    return {"jobs": VISITS, "regular": [x for x in STAFF if x != RESERVE], "reserve": RESERVE}
