"""flow -- build 73 (flow-model phase F1, Richard's go 10 Nov 2026 21:59Z): the flow model as an estimator inside the game.

The whole network's month is solved at once (every airline's routes, through and connecting tickets, Other Airlines,
travellers' second choices when their first choice is full), from the game's state as it is now and with its own
formulas. Nothing here changes the game: it only reads the state, and a "what if" adds a route for the length of the
solve and takes it out again.

  estimate()                         the coming month (cached until the day, routes, aircraft or fares change)
  network_effect(p, stops, typ, n)   the month with and without a new route of n aircraft of type typ: what it adds
                                     to airline p as a whole (its other routes win or lose travellers), to the others,
                                     and how many more travellers fly

Standard library only (the game runs under PyPy). The Newton finish and the S-system for slider questions (to-do 241
report) wait for phase F4.
"""
import math, time
from contextlib import contextmanager
from ..state import S
from .. import pricing as PR, data as D, demand as DM, actions as A, util as U
from . import network as NW, solve as SV, money as MO
from ..xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

TOL = 1e-4          # sweeps stop when no path's travellers change by more than this share of the largest path's
_cache = {"key": None, "value": None}


def _state_key():
    fares = tuple((rid, repr(r.get("Prices")), repr(r.get("ThroughPrices"))) for rid, r in sorted(S.routes.items()))
    conn = tuple((p, repr(S.players[p].get("ConnectionPrices"))) for p in sorted(S.players))
    return (tuple(S.clock["Date"]), PR._index_key(), fares, conn)


def _path_key(nw, net, i):
    """a path's identity that does not depend on the order legs and paths were numbered in"""
    P = net.P[i]
    legs = nw["legs"]

    def lk(l):
        return (legs[l]["Route"], legs[l]["Leg"]) if l < net.nlegs else ("OA",)
    return (net.mk[P["m"]]["Key"], P["Kind"], P["Owner"], P["Route"], tuple(lk(l) for l, _ in P["First"]),
            tuple(lk(l) for l, _ in P["Later"]))


def _warm(nw0, net0, sol0, nw1, net1):
    """a start for net1 from the solution of net0: each path's requests and each leg's and pool's acceptances where they
    are the same path, leg or pool; first-come-first-served law only (seat values solve exactly in one pass anyway)"""
    if sol0 is None or len(sol0["lnphi"]) != len(net0.C):
        return None
    old = {_path_key(nw0, net0, i): i for i in range(len(net0.P))}
    Dh = []
    for i in range(len(net1.P)):
        j = old.get(_path_key(nw1, net1, i))
        Dh.append(sol0["Dhat"][j] if j is not None else net1.D0[i])
    leg0 = {(g["Route"], g["Leg"]): l for l, g in enumerate(nw0["legs"])}
    lnphi, lnchi = [0.0] * len(net1.C), [0.0] * len(net1.C)
    for l, g in enumerate(nw1["legs"]):
        j = leg0.get((g["Route"], g["Leg"]))
        if j is not None:
            lnphi[l], lnchi[l] = sol0["lnphi"][j], sol0["lnchi"][j]
    def pools(net):
        out = {}
        for P in net.P:
            if P["Pool"] >= 0:
                out[P["Pool"]] = (P["Owner"], P["Kind"][2:], net.mk[P["m"]]["Key"][1])
        return out
    pk0 = {v: k for k, v in pools(net0).items()}
    lnpsi = [0.0] * len(net1.K)
    for k, v in pools(net1).items():
        j = pk0.get(v)
        if j is not None:
            lnpsi[k] = sol0["lnpsi"][j]
    return {"Dhat": Dh, "lnphi": lnphi, "lnchi": lnchi, "lnpsi": lnpsi}


def _solve_all(nw, classes=(0, 1, 2), start=None):
    ym = nw["ym"]
    vals = NW.seat_values_q(ym)
    drop = NW.bid_drop(nw["legs"], ym) if vals else None
    nets, sols, sweeps = [None] * 3, [None] * 3, 0
    for c in classes:
        net = NW.paths(nw, c, drop=drop)
        st = None
        if start is not None and not vals:
            st = _warm(start["nw"], start["nets"][c], start["sols"][c], nw, net)
        sol = SV.solve(net, values=vals, tol=TOL, start=st)
        nets[c], sols[c] = net, sol
        sweeps += sol["Sweeps"]
    return nets, sols, sweeps


def estimate(force=False):
    """the coming month as the flow model sees it (from today, for as many days as this month has)"""
    key = _state_key()
    if not force and _cache["key"] == key:
        return _cache["value"]
    t0 = time.time()
    nw = NW.build()
    nets, sols, sweeps = _solve_all(nw)
    v = MO.tally(nw, nets, sols)
    v.update({"ym": nw["ym"], "Days": nw["ndays"], "Seconds": time.time() - t0, "Sweeps": sweeps,
              "SeatValues": NW.seat_values_q(nw["ym"]), "nw": nw, "nets": nets, "sols": sols})
    _cache["key"], _cache["value"] = key, v
    return v


def new_route_prices(p, stops, typ, n, split=None):
    """the fares Try a route gives a new route (pricing.estimate_fares, to-do 428: the best of the fares set from demand and
    seats and several multiples of the reference fare, within the cap), rounded as fares are"""
    from .. import ai as AI
    r = {"Id": "_new", "Owner": p, "Name": "_new", "Airports": list(stops), "Type": "Periodic", "Spacing": True, "ThroughPrices": {}}
    prices = PR.estimate_fares(r, typ, n, AI.ai_pair_counts(), split=split)[0]
    return [[U.round_price(x) for x in leg] for leg in prices]


@contextmanager
def hypothetical_route(p, stops, typ, n, split=None):
    """airline p flies a new repeating route through stops with n new aircraft of type typ, for the length of the block.
    The aircraft start at the first stop today, ready to fly. Everything is taken out again afterwards, even on an error."""
    rid = "_FLOW"
    assert rid not in S.routes
    split = list(split if split is not None else S.players[p]["DefaultSplit"])
    r = {"Id": rid, "Owner": p, "Name": rid, "Type": "Periodic", "Airports": list(stops), "Spacing": True,
         "Prices": new_route_prices(p, stops, typ, n, split), "ThroughPrices": {}, "Created": list(S.clock["Date"])}
    day0 = U.days_from_civil(S.clock["Date"])
    seats = D.seats_from_split(typ, split)
    ids = ["_FLOW%02d" % i for i in range(n)]
    S.routes[rid] = r
    for aid in ids:
        S.aircraft[aid] = {"Id": aid, "Owner": p, "Type": typ, "Split": split, "Seats": list(seats), "Location": stops[0],
                           "Status": "Ground", "Route": rid, "Pos": 1, "ReadyTime": float(day0), "ArriveTime": float(day0),
                           "BlockDay": None, "BlockToday": 0.0, "Pending": [], "Onboard": [], "NextRoute": "", "StopAt": ""}
    PR.invalidate_route_index()
    try:
        yield rid
    finally:
        for aid in ids:
            S.aircraft.pop(aid, None)
        S.routes.pop(rid, None)
        PR.invalidate_route_index()


@contextmanager
def without_route(rid):
    """route rid taken out for the length of the block (its aircraft idle, and their ownership left out, as if sold)"""
    r = S.routes.pop(rid)
    PR.invalidate_route_index()
    try:
        yield rid
    finally:
        S.routes[rid] = r
        PR.invalidate_route_index()


def _sum(a):
    return {"Revenue": a["Revenue"], "Costs": a["Handling"] + a["Flying"] + a["Fees"] + a["Ownership"], "Profit": a["Profit"],
            "Operating": a["Profit"] + a["Ownership"], "Passengers": a["Passengers"][0] + a["Passengers"][1]}


ZERO = {"Revenue": 0.0, "Handling": 0.0, "Flying": 0.0, "Fees": 0.0, "Ownership": 0.0, "Profit": 0.0, "Passengers": [0.0] * 3}


def _compare(p, before, after, focus):
    """after less before, for airline p and everyone; focus = the route added or taken out (left out of the lists of
    routes that win or lose)"""
    b, a = before["Airlines"], after["Airlines"]
    change = {}
    for q in sorted(set(b) | set(a)):
        x, y = _sum(b.get(q, ZERO)), _sum(a.get(q, ZERO))
        change[q] = {k: y[k] - x[k] for k in x}
    moved = []
    for q in sorted(set(before["Routes"]) & set(after["Routes"])):
        if q == focus:
            continue
        r0, r1 = before["Routes"][q], after["Routes"][q]
        d = sum(r1["Passengers"][:2]) - sum(r0["Passengers"][:2])
        if abs(d) >= 0.5:
            moved.append({"Route": q, "Owner": r0["Owner"], "Passengers": d, "Profit": r1["Profit"] - r0["Profit"]})
    moved.sort(key=lambda x: x["Passengers"])
    return {"Airline": change.get(p, {k: 0.0 for k in ("Revenue", "Costs", "Profit", "Operating", "Passengers")}), "Change": change,
            "Losers": [x for x in moved if x["Passengers"] < 0][:3],
            "Gainers": [x for x in reversed(moved) if x["Passengers"] > 0][:3],
            "Flown": sum(after["Carried"][:2]) - sum(before["Carried"][:2]),
            "Turned": sum(after["Turned"][:2]) - sum(before["Turned"][:2])}


def network_effect(p, stops, typ, n, split=None):
    """the month with a new route of airline p (n new aircraft of type typ) against the month without it. Returns the
    route's own figures ("Route"), airline p's change as a whole ("Airline": the route plus what its other routes win or
    lose), every airline's change, the routes that lose and gain most travellers, and the change in travellers flown and
    turned away across the game (first and economy)"""
    base = estimate()
    t0 = time.time()
    with hypothetical_route(p, stops, typ, n, split) as rid:
        nw = NW.build()
        nets, sols, sweeps = _solve_all(nw, start=base)
        new = MO.tally(nw, nets, sols)
    own = new["Routes"].get(rid)
    out = _compare(p, base, new, rid)
    out.update({"Route": _sum(own) if own else None, "RouteDetail": own, "Seconds": time.time() - t0, "Sweeps": sweeps})
    return out


def route_effect(rid):
    """what an existing route adds: the month as it stands against the month without the route (its aircraft's ownership
    counted, as if they were sold). "Route" is the route's own figures in the month as it stands"""
    base = estimate()
    p = S.routes[rid]["Owner"]
    t0 = time.time()
    with without_route(rid):
        nw = NW.build()
        nets, sols, sweeps = _solve_all(nw, start=base)
        new = MO.tally(nw, nets, sols)
    out = _compare(p, new, base, rid)
    own = base["Routes"].get(rid)
    out.update({"Route": _sum(own) if own else None, "RouteDetail": own, "Seconds": time.time() - t0, "Sweeps": sweeps})
    # the changes are base less new, so the other routes' winners and losers are those the route takes from and gives to
    return out


def against_last_month():
    """Analytical Tool report: last month solved by the flow model on today's network (best on the 1st, before this
    month's changes) against what the simulator flew. Per airline: passengers, cargo, revenue, costs; per leg (economy):
    R squared and mean error of the loads"""
    from .. import reports as RP
    t0 = time.time()
    ym = U.add_months(U.current_ym(), -1)
    mi = U.month_index([ym[0], ym[1], 1])
    nw = NW.build(ym)
    nets, sols, sweeps = _solve_all(nw)
    model = MO.tally(nw, nets, sols)
    stats = S.stats.get(str(mi), {})
    flew = {}
    for k, v in stats.items():
        o, rid, ac, f, t = k.split("|")
        if rid in ("*", "FIXED") or f == "-":
            continue
        x = flew.setdefault((rid, f, t), [0.0] * 7)
        for i in range(7):
            x[i] += v[i]
    rows = []
    for q in sorted(S.players):
        m = model["Airlines"].get(q, ZERO)
        g = RP.month_totals(q, mi)
        # a passenger counted once on each leg flown, as the game's statistics count them
        lp = [sum(v[c] for r in model["Routes"].values() if r["Owner"] == q for v in r["LegLoad"].values()) for c in range(3)]
        rows.append({"Airline": q, "Passengers": (lp[0] + lp[1], g["Passengers"]),
                     "Cargo": (lp[2], g["Cargo100kg"]), "Revenue": (m["Revenue"], g["Revenue"]),
                     "Costs": (m["Handling"] + m["Flying"] + m["Fees"], g["Cost"])})
    legs = []
    net, sol = nets[1], sols[1]
    for l, gl in enumerate(nw["legs"]):
        x = flew.get((gl["Route"], gl["From"], gl["To"]))
        if x is not None:
            legs.append((sol["Load"][l], x[5], net.C[l], x[2]))
    r2 = mae = None
    if len(legs) >= 2:
        ys = [b for _, b, _, _ in legs]
        mean = sum(ys) / len(ys)
        ss = sum((y - mean) * (y - mean) for y in ys)
        r2 = 1.0 - sum((a - b) * (a - b) for a, b, _, _ in legs) / ss if ss > 0 else None
        mae = sum(abs(a - b) for a, b, _, _ in legs) / len(legs) / max(mean, 1e-9)
    kinds = {}
    for c in (0, 1):
        for P, x in zip(nets[c].P, sols[c]["X"]):
            k = {"": "Nonstop", "T": "Through", "OA": "Other Airlines"}.get(P["Kind"], "Connecting")
            kinds[k] = kinds.get(k, 0.0) + x
    return {"ym": ym, "Airlines": rows, "Legs": len(legs), "LegR2": r2, "LegError": mae,
            "Seats": (sum(c for _, _, c, _ in legs), sum(c for _, _, _, c in legs)), "Kinds": kinds,
            "Seconds": time.time() - t0, "Sweeps": sweeps, "SeatValues": NW.seat_values_q(ym)}


FLOW_SOURCES = ("flown", "coming", "settled")


def leg_flows(source):
    """build 75v (Richard's 2-c, 20 Nov 2026: show the map "as a bidirectional network graph and scale arrows in each
    direction of each leg (or entire route) according to the numerical results of the equation solvers"): the travellers
    (first and economy) and their seats on every leg of every airline's routes, from one of three sources:
      "settled"  Flow mode's last period settled, as the solvers settled it (flow.trace.src: the last week or more)
      "coming"   the coming month as the flow model solves it now from the game as it stands (estimate(); any way of
                 settling passengers, so the Map can show it in every game)
      "flown"    last month as flown (the game's statistics; any way of settling)
    Returns {"Source", "From" (the first day), "Days", "Legs": [{"Route", "Leg" (0-based, None when the route has changed
    since), "From", "To", "Owner", "Travellers", "Seats"}]}, or None when the source has nothing yet (no period settled
    in Flow mode, no month completed). Other Airlines carry their own travellers on no leg of the game, so none here."""
    if source in ("settled", "coming"):
        if source == "settled":
            from . import trace as TRC, mode as FM
            if not (FM.on_q() and TRC.ready_q()):
                return None
            L = TRC.src()
            nw, nets, sols, start, days = L["nw"], L["nets"], L["sols"], L["From"], L["Days"]
        else:
            v = estimate()
            nw, nets, sols, start, days = v["nw"], v["nets"], v["sols"], list(U.current_date()), v["Days"]
        legs = []
        for l, g in enumerate(nw["legs"]):
            tv = sum(sols[c]["Load"][l] for c in (0, 1) if sols[c] is not None)
            st = sum(nets[c].C[l] for c in (0, 1) if nets[c] is not None)
            legs.append({"Route": g["Route"], "Leg": g["Leg"], "From": g["From"], "To": g["To"], "Owner": g["Owner"],
                         "Travellers": tv, "Seats": st})
        return {"Source": source, "From": list(start), "Days": days, "Legs": legs}
    if source != "flown":
        raise ValueError("leg_flows: source is one of %s" % ", ".join(FLOW_SOURCES))
    mi = U.current_month_index() - 1
    if mi < 1 or not S.stats.get(str(mi)):
        return None
    rows = {}
    for k, v in S.stats[str(mi)].items():
        o, rid, ac, f, t = k.split("|")
        if rid in ("*", "FIXED", "-") or f == "-":
            continue
        v = U.pad_stat(v)
        x = rows.setdefault((o, rid, f, t), [0.0, 0.0])
        x[0] += v[4] + v[5]
        x[1] += v[1] + v[2]
    legs = []
    for (o, rid, f, t), (tv, st) in sorted(rows.items()):
        if st <= 0 and tv <= 0:
            continue           # a missed connection's refund is booked on (route, from, hub): no leg of its own
        pairs = A.route_leg_pairs(S.routes[rid]) if rid in S.routes else []
        legs.append({"Route": rid, "Leg": pairs.index([f, t]) if [f, t] in pairs else None, "From": f, "To": t, "Owner": o,
                     "Travellers": tv, "Seats": st})
    y, m = U.month_from_index(mi)[:2]
    return {"Source": "flown", "From": [y, m, 1], "Days": U.days_in_month(y, m), "Legs": legs}
