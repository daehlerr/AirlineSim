"""flow/trace.py -- build 74 (flow-model phase F2): traveller tracing in Flow mode, as particle tracing in a hydrological
model (Richard, 10 Nov 2026). The flow model's solution of the last period is split by itinerary (path), so:

  sums_from(code)       exact: where the travellers who started at an airport went (by destination, airline, kind of trip)
  sums_on_leg(rid, L)   exact, backwards: where the travellers on one leg came from and were going
  paths_on_leg(rid, L)  exact: the same travellers by itinerary, with every airport on the way (the Map draws them)
  sample(n, seed)       sampled travellers drawn from the paths' travellers, like particles released into the solved flow
                        field, each put on actual departures of the period: the first leg by seats, a through trip on the
                        same aircraft's next leg, a change of plane on the first departure of the onward leg that leaves at
                        least MinConnectHours after landing

Reads flow.mode.LAST only (or, when the last period was shorter than a week, flow.mode.LAST_FULL: to-do 425); nothing here
changes the game.
"""
import random
from ..state import S
from .. import util as U, actions as A
from . import mode as FM
from ..xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

KIND = {"": "nonstop", "T": "through (stays on board)", "OA": "Other Airlines"}
CLASS = ("First", "Economy", "Cargo (100 kg)")


def src():
    """to-do 425 (Richard 19 Nov 2026): the period traced: the last one settled, or the last full week when the last period
    was shorter (a month's end, 29th to 31st, is three days)"""
    FM.refresh_last()            # to-do 452, step 6: a period the C++ engine settled is taken from it now
    if FM.LAST.get("nets") and FM.LAST.get("Days", 0) >= 7:
        return FM.LAST
    return FM.LAST_FULL if FM.LAST_FULL.get("nets") else FM.LAST


def ready_q():
    return bool(src().get("nets"))


def _kind(k):
    return KIND.get(k, "connecting at " + k[2:] if k.startswith("C:") else k)


def _legs(P):
    return [l for l, _ in P["First"]] + [l for l, _ in P["Later"]]


def _paths(classes=(0, 1)):
    """(class, net, path index, path, travellers) for every path that carried someone"""
    L = src()
    for c in classes:
        net, sol = L["nets"][c], L["sols"][c]
        if net is None:
            continue
        for i, P in enumerate(net.P):
            x = sol["X"][i]
            if x > 1e-9:
                yield c, net, i, P, x


def sums_from(code, classes=(0, 1)):
    """the travellers (first and economy by default) who started at airport code last period: rows by destination, airline
    and kind of trip, largest first"""
    if not ready_q():
        return []
    rows = {}
    for c, net, i, P, x in _paths(classes):
        o, d = net.mk[P["m"]]["Key"]
        if o != code:
            continue
        k = (d, P["Owner"], _kind(P["Kind"]))
        rows[k] = rows.get(k, 0.0) + x
    out = [{"To": d, "Airline": own, "Trip": kind, "Travellers": v} for (d, own, kind), v in rows.items()]
    out.sort(key=lambda r: (-r["Travellers"], r["To"], r["Airline"]))
    return out


def sums_on_leg(rid, L, classes=(0, 1)):
    """the travellers on leg L (0-based) of route rid last period, by where they started and where they were going"""
    if not ready_q():
        return []
    lid = src()["nw"]["lid"].get((rid, L))
    if lid is None:
        return []
    rows = {}
    for c, net, i, P, x in _paths(classes):
        ls = _legs(P)
        if lid not in ls:
            continue
        u = dict(P["First"]).get(lid, dict(P["Later"]).get(lid, 1.0))
        o, d = net.mk[P["m"]]["Key"]
        k = (o, d, _kind(P["Kind"]))
        rows[k] = rows.get(k, 0.0) + x * u
    out = [{"From": o, "To": d, "Trip": kind, "Travellers": v} for (o, d, kind), v in rows.items()]
    out.sort(key=lambda r: (-r["Travellers"], r["From"], r["To"]))
    return out


def paths_on_leg(rid, L, classes=(0, 1)):
    """to-do 423 (Richard 19 Nov 2026: draw on a map the paths the travellers on a leg took from where they started to
    where they were going): the travellers on leg L (0-based) of route rid last period, itinerary by itinerary: the airports
    in order (Stops), the legs flown (Hops, as (route, leg) pairs, 0-based), the kind of trip and its airline; largest first"""
    if not ready_q():
        return []
    nw = src()["nw"]
    lid = nw["lid"].get((rid, L))
    if lid is None:
        return []
    legs = nw["legs"]
    rows = {}
    for c, net, i, P, x in _paths(classes):
        ls = _legs(P)
        if lid not in ls:
            continue
        u = dict(P["First"]).get(lid, dict(P["Later"]).get(lid, 1.0))
        o, d = net.mk[P["m"]]["Key"]
        stops = tuple([legs[ls[0]]["From"]] + [legs[l]["To"] for l in ls])
        hops = tuple((legs[l]["Route"], legs[l]["Leg"]) for l in ls)
        k = (o, d, stops, hops, _kind(P["Kind"]), P["Owner"])
        rows[k] = rows.get(k, 0.0) + x * u
    out = [{"From": o, "To": d, "Stops": list(st), "Hops": [list(h) for h in hp], "Trip": kind, "Airline": own, "Travellers": v}
           for (o, d, st, hp, kind, own), v in rows.items()]
    out.sort(key=lambda r: (-r["Travellers"], r["From"], r["To"], r["Stops"]))
    return out


def leg_choices():
    """to-do 423: every leg the flow model's last period knew, as (route, leg 0-based, from, to), in route order"""
    if not ready_q():
        return []
    return sorted(((g["Route"], g["Leg"], g["From"], g["To"]) for g in src()["nw"]["legs"]), key=lambda t: (t[0], t[1]))


def _pick(rng, items, weight):
    tot = sum(weight(x) for x in items)
    if tot <= 0:
        return items[0] if items else None
    r = rng.random() * tot
    for x in items:
        r -= weight(x)
        if r <= 0:
            return x
    return items[-1]


def sample(n=20, seed=1, origin=None, classes=(0, 1)):
    """n travellers drawn from last period's flow (seeded, so the same seed gives the same travellers), each with the
    departures it took"""
    if not ready_q():
        return []
    rng = random.Random(seed)
    nw, by_leg = src()["nw"], src().get("ByLeg", {})
    legs = nw["legs"]
    minc = A.connections_cfg()["MinConnectHours"] / 24.0
    pool = [(c, net, i, P, x) for c, net, i, P, x in _paths(classes)
            if P["Kind"] != "OA" and (origin is None or net.mk[P["m"]]["Key"][0] == origin)]
    out = []
    for k in range(n):
        got = _pick(rng, pool, lambda t: t[4])
        if got is None:
            break
        c, net, i, P, x = got
        o, d = net.mk[P["m"]]["Key"]
        hops, t_ready, prev = [], None, None
        for j, l in enumerate(_legs(P)):
            g = legs[l]
            deps = by_leg.get((g["Route"], g["Leg"]), [])
            if not deps:
                break
            if j == 0:
                dep = _pick(rng, deps, lambda e: e["Seats"][c] or 1.0)
            else:
                later = sorted((e for e in deps if e["Time"] + 1e-9 >= t_ready), key=lambda e: e["Time"])
                if prev is not None and P["Kind"] == "T":
                    same = [e for e in later if e["Aircraft"] == prev["Aircraft"]]
                    later = same or later
                dep = later[0] if later else min(deps, key=lambda e: e["Time"])
            arr = dep["Time"] + dep["Hours"] / 24.0
            hops.append({"Route": g["Route"], "Aircraft": dep["Aircraft"], "From": g["From"], "To": g["To"],
                         "Departs": dep["Time"], "Arrives": arr})
            t_ready = arr + (minc if P["Kind"].startswith("C:") else 0.0)
            prev = dep
        out.append({"Traveller": k + 1, "Class": CLASS[c], "From": o, "To": d, "Airline": P["Owner"], "Trip": _kind(P["Kind"]),
                    "Fare": P["Fare"], "Hops": hops})
    return out


def when_text(t):
    """a time in game days as "12 Mar 14:05" """
    day = int(t)
    date = U.civil_from_days(day)
    mins = int(round((t - day) * 1440))
    return "%s %02d:%02d" % (U.date_string(date)[:6], mins // 60, mins % 60)
