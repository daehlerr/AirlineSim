"""build 62 (to-do 200, Richard 8 Nov 2026): how many people an airline serves.

People served = the population of every airport where at least one of the airline's aircraft has a scheduled departure
(an airport on one of its repeating routes that has at least one aircraft), each airport counted once, however many
routes call there. The share is of the population of the airline's territory in a Regional game (its territory's open
airports), else of the world's open airports. Read only: nothing here changes the game."""
from .state import S
from . import data as D
from . import actions as A
from . import regional as RG
from .util import current_year
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


def served_airports(p):
    """the airports where airline p has at least one scheduled departure: on a repeating route (not a repositioning
    flight) that has at least one aircraft on it"""
    flown = {a["Route"] for a in A.aircraft_of(p) if a.get("Route")}
    out = set()
    for r in A.routes_of(p):
        if r["Id"] in flown and r["Type"] == "Periodic" and not r.get("Reposition"):
            out.update(r["Airports"])
    return out


def base_airports(p):
    """the airports the share is counted against: the territory's in a Regional game, else every open airport"""
    if RG.territory_of(p):
        return set(RG.territory_airports(p))
    yr = current_year()
    return {c for c in D.airport_codes() if D.airport_open_q(c, yr)}


def people_served(p, t=None):
    """{"People": thousands of people served, "Airports": airports served, "Share": share of the base population,
    "Base": thousands in the base, "Of": "territory" or "world"}"""
    t = float(current_year()) if t is None else t
    served = served_airports(p)
    base = base_airports(p)
    # to-do 452: added up in a fixed order (a set's order differs between Pythons and from run to run)
    pop = sum(D.city_population(c, t) for c in sorted(served))
    bpop = sum(D.city_population(c, t) for c in sorted(base))
    inside = sum(D.city_population(c, t) for c in sorted(served) if c in base)
    return {"People": pop, "Airports": len(served), "Share": inside / bpop if bpop > 0 else 0.0, "Base": bpop,
            "Of": "territory" if RG.territory_of(p) else "world"}


def people_text(x):
    """a number of people from thousands, as 12.3 million or 450 thousand"""
    if x >= 1000:
        return "%.1f million" % (x / 1000.0)
    return "%d thousand" % round(x)
