"""analysis.py -- the analysis record behind the Compare page (build 47, to-do 110).

At the start of each month, while the record is on, the month just ended is written down for every airline that plays:
  money     cash, net worth, revenue, cost, profit, passengers, load factor
  fleet     aircraft by type at the month's end, aircraft on order by type, airports held
  buying    aircraft ordered, delivered and sold in the month, by type; landing rights bought (airports and cost)
  types     for each type: aircraft that flew, departures, passengers, revenue, cost (its fixed costs counted), profit
  routes    for each route flown: name, airports, miles (one way along its stops), aircraft on it at the month's end by
            type, departures, passengers, revenue, cost, profit, and the connecting revenue it brings to the airline's
            other flights (policyfleet._month_feed: only seats the onward flights would otherwise not have sold)
  policy    the policy as written (Policy page text), kept only when it differs from the one kept before, with its month
The record is S.analysis, a part of the saved game ("analysis" file): {"On", "Since" (first month recorded), "Months":
{month index: {airline: record}}, "Policies": {airline: [[month index, text], ...]}, "Seconds" (time spent recording), "Closed" (names of routes
deleted since the last month recorded, so a route flown and closed in a month keeps its name, marked "(closed)")}.
It only reads the game: switching it on or off changes nothing in play (the cash baselines prove it).

The switch is on the Game page beside Start a new game: on by default, and it can be turned on mid-game (the record then
starts with the month that ends next). A game saved by build 46 or earlier has no record; it starts on when loaded.
Cause and effect are not worked out automatically (to-do 60); the Compare page sets the airlines' results side by side.
"""
import json
import time

from .state import S
from .util import player_ids, active_player_q, distance
from . import actions as A
from . import reports as RP


def blank(on=True):
    return {"On": bool(on), "Since": None, "Months": {}, "Policies": {}, "Seconds": 0.0}


def ensure():
    """the record of this game; a game saved before build 47 starts one, on"""
    if not isinstance(S.analysis, dict) or "On" not in S.analysis:
        S.analysis = blank(True)
    return S.analysis


def on_q():
    return bool(ensure()["On"])


def set_on(flag):
    rec = ensure()
    rec["On"] = bool(flag)
    return "The analysis record is %s%s." % (
        "on" if flag else "off", ": it records each month from the end of this one" if flag else
        "; the months recorded so far are kept for the Compare page")


def months():
    return sorted(int(m) for m in ensure()["Months"])


def size_bytes():
    return len(json.dumps(ensure(), separators=(",", ":")))


def _type_of(p, aid):
    if aid in S.aircraft:
        return S.aircraft[aid]["Type"]
    g = S.players[p].get("GoneAircraft", {}).get(aid)
    return g["Type"] if g else "?"


def _miles(r):
    seen, out = set(), 0.0
    for a, b in A.route_leg_pairs(r):
        k = tuple(sorted((a, b)))
        if k not in seen:
            seen.add(k)
            out += distance(a, b)
    return out


def note_closed(rid):
    """a route about to be deleted: its name, airports and miles kept for the record of the month it was flown in"""
    rec = ensure()
    r = S.routes.get(rid)
    if rec["On"] and r:
        rec.setdefault("Closed", {})[rid] = {"Name": r["Name"], "Airports": list(r["Airports"]), "Miles": round(_miles(r))}


def _ledger_month(mi):
    """the ledger's entries of month mi (the ledger only grows, in date order)"""
    from .util import month_index
    out = []
    for e in reversed(S.ledger):
        m = month_index(e["Date"])
        if m < mi:
            break
        if m == mi:
            out.append(e)
    out.reverse()
    return out


def record(mi):
    """writes month mi down for every airline that plays (nothing when the record is off)"""
    rec = ensure()
    if not rec["On"]:
        return
    t0 = time.time()
    from .simulation import net_worth
    from . import policy as POL
    from . import policyfleet as POLF
    from .util import month_index
    if rec["Since"] is None:
        rec["Since"] = mi
    ledger = _ledger_month(mi)
    month = {}
    for p in player_ids():
        if not active_player_q(p):
            continue
        tot = RP.month_totals(p, mi)
        out = {"Cash": round(S.players[p]["Cash"]), "NetWorth": round(net_worth(p)), "Revenue": round(tot["Revenue"]),
               "Cost": round(tot["Cost"]), "Profit": round(tot["Profit"]), "Passengers": tot["Passengers"],
               "LoadFactor": round(tot["LoadFactor"], 4), "Airports": len(A.held_airports(p))}
        # build 62 (to-do 200): people served at the month's end, in thousands, and their share of the territory or world
        from . import coverage as CV
        ps = CV.people_served(p)
        out["People"], out["PeopleShare"] = round(ps["People"]), round(ps["Share"], 4)
        fleet, orders = {}, {}
        for a in A.aircraft_of(p):
            fleet[a["Type"]] = fleet.get(a["Type"], 0) + 1
        for o in A.orders_of(p):
            orders[o["Type"]] = orders.get(o["Type"], 0) + 1
        out["Fleet"], out["OnOrder"] = fleet, orders
        ordered, sold, rights, rcost = {}, {}, [], 0.0
        for e in ledger:
            if e["Player"] != p:
                continue
            w = e["Detail"].split()
            if e["Category"] == "AircraftPurchase" and len(w) > 1:
                ordered[w[1]] = ordered.get(w[1], 0) + 1
            elif e["Category"] == "AircraftSale" and len(w) > 1:
                sold[w[1]] = sold.get(w[1], 0) + 1
            elif e["Category"] in ("LandingRights", "SlotPurchase"):
                rights.append(w[-1])
                rcost += -e["Amount"]
        delivered = {}
        for a in A.aircraft_of(p):
            if a.get("Purchased") and month_index(a["Purchased"]) == mi:
                delivered[a["Type"]] = delivered.get(a["Type"], 0) + 1
        out.update({"Ordered": ordered, "Sold": sold, "Delivered": delivered, "Rights": rights, "RightsCost": round(rcost)})
        # each type's and each route's month, from the stats (fixed costs are the "FIXED" rows: types only)
        types, routes, flew = {}, {}, {}
        for k, v in S.stats.get(str(mi), {}).items():
            pk = RP.parse_stat_key(mi, k)
            if pk["Player"] != p or pk["Route"] == "*":
                continue
            sm = RP.vector_summary(RP.pad_stat(v))
            t = _type_of(p, pk["Aircraft"])
            x = types.setdefault(t, [0, 0, 0, 0.0, 0.0, 0.0])
            x[1] += sm["Departures"]
            x[2] += sm["Passengers"]
            x[3] += sm["Revenue"]
            x[4] += sm["Cost"]
            x[5] += sm["Profit"]
            if sm["Departures"] > 0:
                flew.setdefault(t, set()).add(pk["Aircraft"])
            if pk["Route"] == "FIXED":
                continue
            y = routes.setdefault(pk["Route"], [0, 0, 0.0, 0.0, 0.0])
            y[0] += sm["Departures"]
            y[1] += sm["Passengers"]
            y[2] += sm["Revenue"]
            y[3] += sm["Cost"]
            y[4] += sm["Profit"]
        for t, x in types.items():
            x[0] = len(flew.get(t, ()))
        out["Types"] = {t: [x[0], x[1], x[2], round(x[3]), round(x[4]), round(x[5])] for t, x in types.items()}
        feed = POLF._month_feed(p, mi)
        on = {}
        for a in A.aircraft_of(p):
            if a["Route"]:
                d = on.setdefault(a["Route"], {})
                d[a["Type"]] = d.get(a["Type"], 0) + 1
        rr = {}
        for rid in sorted(set(routes) | set(on)):    # to-do 452: in a fixed order (a set's order differs between Pythons and runs)
            r = S.routes.get(rid)
            y = routes.get(rid, [0, 0, 0.0, 0.0, 0.0])
            if r:
                nm = {"Name": r["Name"], "Airports": list(r["Airports"]), "Miles": round(_miles(r))}
            else:
                nm = dict(rec.get("Closed", {}).get(rid, {"Name": rid, "Airports": [], "Miles": 0}))
                nm["Name"] += " (closed)"
            rr[rid] = {"Name": nm["Name"], "Airports": nm["Airports"],
                       "Miles": nm["Miles"], "Aircraft": on.get(rid, {}), "Departures": y[0],
                       "Passengers": y[1], "Revenue": round(y[2]), "Cost": round(y[3]), "Profit": round(y[4]),
                       "Feed": round(feed.get(rid, 0.0))}
        out["Routes"] = rr
        month[p] = out
        # the policy as written, kept when it changed
        text = POL.policy_to_text(POL.policy_base(p))
        lst = rec["Policies"].setdefault(p, [])
        if not lst or lst[-1][1] != text:
            lst.append([mi, text])
    rec["Months"][str(mi)] = month
    rec["Closed"] = {}
    rec["Seconds"] = rec.get("Seconds", 0.0) + (time.time() - t0)


def policy_at(rec, p, mi):
    """the policy airline p had written at the end of month mi (the last kept at or before it), or None"""
    out = None
    for m, text in rec.get("Policies", {}).get(p, []):
        if m <= mi:
            out = text
    return out


def load_other(base):
    """the analysis record of another saved game (its "analysis" file) and its players' names, or an error text"""
    import os
    from .saveload import save_file_name
    fa, fp, fc = (save_file_name(None, base, "analysis"), save_file_name(None, base, "players"),
                  save_file_name(None, base, "config"))
    if not os.path.exists(fa):
        return "the saved game %s has no analysis record (saved before build 47, or with the record off)" % base
    try:
        with open(fa, encoding="utf-8") as f:
            rec = json.load(f)
        with open(fp, encoding="utf-8") as f:
            pls = json.load(f)
        with open(fc, encoding="utf-8") as f:
            start = json.load(f).get("StartDate", S.config["StartDate"])
    except (OSError, ValueError):
        return "the saved game %s could not be read" % base
    if not isinstance(rec, dict) or not rec.get("Months"):
        return "the saved game %s has no months recorded" % base
    # its months numbered as this game's (a game that started in another month is lined up by date)
    shift = 12 * (start[0] - S.config["StartDate"][0]) + (start[1] - S.config["StartDate"][1])
    if shift:
        rec = dict(rec, Months={str(int(m) + shift): v for m, v in rec["Months"].items()},
                   Policies={p: [[m + shift, t] for m, t in lst] for p, lst in rec.get("Policies", {}).items()})
    return rec, {p: {"Name": pl.get("Name", p), "Color": pl.get("Color", 1)} for p, pl in pls.items()}


def other_games():
    """saved games with an analysis record"""
    import os
    from .saveload import saved_games, save_file_name
    return [b for b in saved_games() if os.path.exists(save_file_name(None, b, "analysis"))]


