"""flow/network.py -- build 73 (flow-model phase F1, Richard's go 10 Nov 2026): one month's network for the flow model, built
from the game's state as it is now (not from a save), with the game's own demand, price and frequency formulas.

Ported from the prototypes in the project folder (flowmodel/flowmodel.py build_network and market_paths, rounds.py,
routesim.py; report design/2026-11-07_flow_model_prototype, sections 2, 3, 11 and 12), using the standard library only.

  legs     every leg of every repeating route that has aircraft (and Other Airlines' seats on each market)
  seats    from the month's schedule: the aircraft on each route stepped through the month by the game's day rules
           (curfew, MaxBlockHoursPerDay, turnaround, even spacing, timetable cap), from their states now
  offers   per market (from, to): nonstop legs, through tickets, connecting tickets, Other Airlines
  paths    per class: one per (offer, first flight, onward flight), each with its first-choice demand D0, its weight W in
           the market's choice and its spill factor (travellers whose first choice is full try the others)
  demand   the weekly split (Other Airlines first, up to its seats; the rest to the airlines by frequency^1.3 and price)
           and the departure rounds (each day's travellers choose only among the offers leaving in the same round)
"""
import math
from collections import Counter, defaultdict
from ..state import S
from .. import pricing as PR, actions as A, demand as DM, data as D, otherair as OAM, util as U, routes as RT
from ..util import cfg
from ..xmath import xexp, xpow, psum as sum    # to-do 452: the game's own mathematics and adding up

CLASSES = ("first", "economy", "cargo")
ACTUAL_WAIT = False   # to-do 507 measurement: True puts the actual same-day wait into the choice (moved Flow further from day by day)


class Net(object):
    """one class's flow problem; lists indexed by path p, leg l, pool k, market m"""
    pass


# ---------------------------------------------------------------- the month's schedule
def route_schedule(r, acs, day0, ndays):
    """[(day, aircraft id, type, leg 0-based, time), ...]: the departures of route r's aircraft over ndays days from their
    states now, by the game's day rules (simulation.aircraft_step without passengers)"""
    pairs = A.route_leg_pairs(r)
    nl = len(pairs)
    turn = cfg("Aircraft", "TurnaroundHours") / 24.0
    mx = D.ops_cfg()["MaxBlockHoursPerDay"]
    n = len(acs)
    spacing = bool(r.get("Spacing")) and n >= 2
    cap = RT.weekly_cap(r)
    blk = {ty: [D.block_hours(ty, PR.distance(*pr)) for pr in pairs] for ty in {a["Type"] for a in acs}}
    cyc = {ty: RT.route_cycle_days(r, ty) for ty in blk}
    st = []
    for a in acs:
        fl = a.get("Status") == "Flying"
        pos = int(a.get("Pos", 1))
        st.append({"Id": a["Id"], "T": a["Type"], "Pos": pos if 1 <= pos <= nl else 1, "St": "F" if fl else "G",
                   "Ready": float(a.get("ReadyTime", day0)), "Arr": float(a.get("ArriveTime", day0)) if fl else 0.0,
                   "BD": a.get("BlockDay"), "BT": float(a.get("BlockToday", 0.0))})
    ids = [a["Id"] for a in acs]
    last = {}
    for k, v in (r.get("LastDepartures") or {}).items():
        if v and v[1] in ids:
            last[int(k)] = (float(v[0]), ids.index(v[1]))
    last_trip = r.get("LastTripStart")
    out = []
    for day in range(day0, day0 + ndays):
        def when(a):
            return a["Arr"] if a["St"] == "F" else D.curfew_adjust(max(a["Ready"], day))
        active = list(range(n))
        guard = 0
        while active and guard < 200 * n:
            guard += 1
            i = min(active, key=lambda j: (when(st[j]), j))
            a = st[i]
            if a["St"] == "F":
                if a["Arr"] < day + 1:
                    a["St"] = "G"
                    a["Ready"] = a["Arr"] + turn
                    continue
                active.remove(i)
                continue
            if a["Ready"] >= day + 1:
                active.remove(i)
                continue
            t = D.curfew_adjust(max(a["Ready"], day))
            if t >= day + 1:
                a["Ready"] = t
                active.remove(i)
                continue
            w = t
            if spacing:
                ls = last.get(a["Pos"])
                if ls and ls[1] != i:
                    w = max(w, ls[0] + cyc[a["T"]] / n)
            if cap and a["Pos"] == 1 and last_trip is not None:
                w = max(w, last_trip + 7.0 / cap)
            if w > t + 1e-9:
                a["Ready"] = w
                continue
            leg = a["Pos"] - 1
            h = blk[a["T"]][leg]
            used = a["BT"] if a["BD"] == math.floor(t) else 0.0
            if used > 0 and used + h > mx:
                a["Ready"] = D.curfew_adjust(float(math.floor(t) + 1))
                continue
            if spacing:
                last[a["Pos"]] = (t, i)
            if cap and a["Pos"] == 1:
                last_trip = t
            a["BD"] = math.floor(t)
            a["BT"] = used + h
            a["St"] = "F"
            a["Arr"] = t + h / 24.0
            a["Pos"] = a["Pos"] % nl + 1
            out.append((day, a["Id"], a["T"], leg, t))
    return out


def schedule(ndays):
    """the month's departures of every repeating route with aircraft: {route id: [(day, aircraft, type, leg, time), ...]}"""
    idx = PR.route_index()
    day0 = U.days_from_civil(S.clock["Date"])
    out = {}
    for rid, acs in idx["ByRoute"].items():
        if rid in S.routes and acs and S.routes[rid].get("Type") == "Periodic":
            out[rid] = route_schedule(S.routes[rid], acs, day0, ndays)
    return out


# ---------------------------------------------------------------- legs, seats and offers
def build(ym=None, rec=None):
    """the month's legs, seats, offers and schedule. Returns a dict used by paths() and by flow.money.
    rec (build 74, Flow mode): a period that has just been flown, {"Schedule": {route: [(day, aircraft, type, leg, time)]},
    "Seats": {(route, leg): [F, E, C]}, "Days": n}: seats and departure rounds are then what flew, and the demand (and Other
    Airlines' seats) are the period's part of the month's, n / days in the month"""
    ym = tuple(ym or U.current_ym())
    dim = U.days_in_month(ym[0], ym[1])
    ndays = rec["Days"] if rec else dim
    scale = ndays / float(dim)
    idx = PR.route_index()
    sched = rec["Schedule"] if rec else schedule(ndays)
    seats_of = {a["Id"]: [float(x) for x in a["Seats"]] for acs in idx["ByRoute"].values() for a in acs}
    legs, lid, cap = [], {}, []
    if rec:
        caps = {}
        for (rid, L), c3 in rec["Seats"].items():
            caps.setdefault(rid, {})[L] = c3
        for rid in sorted(caps):
            r = S.routes[rid]
            pairs = A.route_leg_pairs(r)
            for L in sorted(caps[rid]):
                c3 = caps[rid][L]
                if L >= len(pairs) or sum(c3) <= 0:
                    continue
                lid[(rid, L)] = len(legs)
                legs.append({"Route": rid, "Leg": L, "From": pairs[L][0], "To": pairs[L][1], "Owner": r["Owner"],
                             "Miles": PR.distance(pairs[L][0], pairs[L][1])})
                cap.append([float(x) for x in c3])
    for rid, cl in ([] if rec else idx["Capacity"].items()):
        r = S.routes[rid]
        pairs = A.route_leg_pairs(r)
        if rid in sched:
            c3s = [[0.0, 0.0, 0.0] for _ in pairs]
            for day, aid, typ, leg, t in sched[rid]:
                s = seats_of.get(aid, [0.0, 0.0, 0.0])
                for c in range(3):
                    c3s[leg][c] += s[c]
        else:
            k = ndays / 30.4          # route_index gives seats per 30.4 days
            c3s = [[x * k for x in c3] for c3 in cl]
        for L, c3 in enumerate(c3s):
            if sum(c3) <= 0:
                continue
            lid[(rid, L)] = len(legs)
            legs.append({"Route": rid, "Leg": L, "From": pairs[L][0], "To": pairs[L][1], "Owner": r["Owner"],
                         "Miles": PR.distance(pairs[L][0], pairs[L][1])})
            cap.append(c3)
    markets = {}
    for key, lst in idx["Pairs"].items():
        o, d = key.split("|")
        for rid, L in lst:
            if (rid, L) in lid:
                r = S.routes[rid]
                markets.setdefault((o, d), []).append(
                    {"Owner": r["Owner"], "Kind": "", "Route": rid, "First": {lid[(rid, L)]: 1.0}, "Later": {},
                     "Price": [float(x) for x in r["Prices"][L]], "Extra": 0.0, "Freq": PR.route_frequency(rid)})
    for key, lst in idx["Through"].items():
        o, d = key.split("|")
        for rid, Ls, extra in lst:
            if all((rid, L) in lid for L in Ls):
                r = S.routes[rid]
                markets.setdefault((o, d), []).append(
                    {"Owner": r["Owner"], "Kind": "T", "Route": rid, "First": {lid[(rid, Ls[0])]: 1.0},
                     "Later": {lid[(rid, L)]: 1.0 for L in Ls[1:]},
                     "Price": [float(x) for x in A.through_price(r, o, d)], "Extra": float(extra),
                     "Freq": PR.route_frequency(rid)})
    pairs = {}      # (airline, hub, dest) -> the legs of each of its offers hub-dest (onward seat pools)
    if A.change_planes_q():
        direct = {k: list(v) for k, v in markets.items()}
        for p in S.players:
            for oh, lst in A.airline_connections(p).items():
                o, h = oh.split("|")
                first_all = [(lid[(rid, L)], {m[0] for m in A.route_markets_from(S.routes[rid], L)})
                             for rid, L in idx["Pairs"].get(oh, []) if (rid, L) in lid and S.routes[rid]["Owner"] == p]
                if not first_all:
                    continue
                for x in lst:
                    d = x[0]
                    # sold on a departure o-h only if that aircraft does not itself go on to d
                    first = [l for l, reach in first_all if d not in reach]
                    if d == o or not first:
                        continue
                    every = [q for q in direct.get((h, d), []) if q["Owner"] == p]
                    # to-do 424 (Richard 19 Nov 2026): no onward journey that passes through o again or makes the trip
                    # longer than MaxCircuity allows (the same rule as the day-by-day game's)
                    m1 = PR.distance(o, h)
                    onward = [q for q in every if A.onward_ok(o, d, m1, _offer_airports(q, legs), _offer_miles(q, legs))]
                    if not onward:
                        continue
                    c1 = sum(cap[l][1] for l in first)
                    first_use = {l: (cap[l][1] / c1 if c1 > 0 else 1.0 / len(first)) for l in first}
                    pk = (p, h, d) if len(onward) == len(every) else (p, h, d, o)
                    pairs.setdefault(pk, [list(q["First"]) + list(q["Later"]) for q in onward])
                    markets.setdefault((o, d), []).append(
                        {"Owner": p, "Kind": "C:" + h, "Route": None, "First": first_use, "Later": {}, "Pair": pk,
                         "Price": [float(v) for v in A.connection_price(p, o, d)], "Extra": float(x[6]),
                         "Hours": float(x[4]), "Nonstop": float(x[5]),
                         "Freq": min(PR.own_pair_frequency(p, o, h), PR.own_pair_frequency(p, h, d))})
    if OAM.on_q():
        for (o, d), lst in markets.items():
            x = OAM.offer(o, d, PR.pair_offers(o, d, other_airlines=False), ym)
            if x is not None:
                lst.append({"Owner": OAM.OA, "Kind": "OA", "Route": None, "First": {}, "Later": {},
                            "OASeats": [float(v) * scale for v in x[2]], "Price": [float(v) for v in x[1]], "Extra": 0.0,
                            "Freq": float(x[3]), "OAWeight": OAM.weight(x[3])})
    # to-do 452: every offer gets a number, in the order the offers were made, to tell the offers of a departure round
    # apart (until then by where each happened to be in memory, which gave the rounds' offers in an order that differed
    # from run to run, and with three or more offers in a round a sum that differed in its last digit)
    n = 0
    for lst in markets.values():
        for q in lst:
            q["Id"] = n
            n += 1
    cells = month_cells(markets, legs, sched, lid, ndays, pairs)
    if A.change_planes_q() and A.connections_cfg().get("HoldOnwardSeat"):
        # to-do 507: a connecting offer with no same-day onward flight in the period is not sold at all (not even to
        # travellers turned away from a full flight)
        sold = set()
        for cn, _n in cells.values():
            for fs in cn:
                sold.update(oid for oid, _k in fs)
        for lst in markets.values():
            for q in lst:
                if q.get("Pair") and q["Id"] not in sold:
                    q["NoSameDay"] = True
    return {"ym": ym, "ndays": ndays, "legs": legs, "cap": cap, "markets": markets, "pairs": pairs, "lid": lid,
            "schedule": sched, "cells": cells, "Scale": scale, "StartShares": rec.get("StartShares") if rec else None}


def _offer_legs(q):
    """the legs of an offer in flying order: its first leg (any of them: they fly the same airports) and the later ones"""
    return [next(iter(q["First"]))] + list(q["Later"]) if q["First"] else list(q["Later"])


def _offer_airports(q, legs):
    """to-do 424: the airports an offer flies through, in order"""
    ls = _offer_legs(q)
    return [legs[ls[0]]["From"]] + [legs[l]["To"] for l in ls] if ls else []


def _offer_miles(q, legs):
    return sum(legs[l]["Miles"] for l in _offer_legs(q))


def month_cells(markets, legs, sched, lid, ndays=None, pairs=None):
    """the departure rounds: per market (and per market and airline) {frozenset((offer id, instances)): share of a day's
    travellers}, summed over the month, and the number of days (prototype step 2, section 12.2).
    build 74: travellers wait for the next flight as in the game (simulation.wait_factor, demand.wait_weights): a day with a
    departure carries its own travellers and those of the days since the last departure on the pair, fewer of them the longer
    they waited; days beyond Demand "WaitingDays" are lost. The first departure day of the period counts its gap from the last
    one, as if the period repeated. Under the weekly split each airline's travellers wait for its own flights (the cells per
    market and airline), in one process for anyone's (the cells per market). Until build 73 every traveller of the month was
    carried by the days with a departure, none lost to waiting.
    to-do 507 (Richard 2 Dec 2026, as 506 day by day): with Connections HoldOnwardSeat a connecting offer is offered on a
    flight to the hub only when one of its onward flights leaves the hub the same day, at least MinConnectHours after it
    lands (pairs: the onward offers' legs of each connecting offer)"""
    same_day = bool(pairs) and A.change_planes_q() and bool(A.connections_cfg().get("HoldOnwardSeat"))
    onward_times = {}
    if same_day:
        import bisect
        minc = A.connections_cfg()["MinConnectHours"] / 24.0
        times = defaultdict(list)
        for rid, lst in sched.items():
            for day, aid, typ, leg, t in lst:
                l = lid.get((rid, leg))
                if l is not None:
                    times[l].append(t)
        for v in times.values():
            v.sort()
        for lst in markets.values():
            for q in lst:
                if q.get("Pair"):
                    onward_times[q["Id"]] = [times[off[0]] for off in pairs[q["Pair"]] if off and times.get(off[0])]
        blk_cache = {}

        waits = defaultdict(lambda: [0.0, 0])

        def connects(qid, l, typ, day, t):
            """True when an onward flight of offer qid leaves the hub the same day; notes the wait for the first one"""
            bk = (typ, l)
            if bk not in blk_cache:
                blk_cache[bk] = D.block_hours(typ, legs[l]["Miles"]) / 24.0
            arr = t + blk_cache[bk]
            ready = arr + minc - 1e-9
            best = None
            for v in onward_times.get(qid, ()):
                i = bisect.bisect_left(v, ready)
                if i < len(v) and v[i] < day + 1 and (best is None or v[i] < best):
                    best = v[i]
            if best is None:
                return False
            w = waits[qid]
            w[0] += (best - arr) * 24.0
            w[1] += 1
            return True
    look = {}
    for (o, d), lst in markets.items():
        for q in lst:
            if q["Kind"] in ("", "T"):
                for l in q["First"]:
                    look[("R", q["Route"], l, d)] = q["Id"]
            elif q["Kind"].startswith("C:"):
                for l in q["First"]:
                    look[("C", q["Owner"], l, d)] = q["Id"]
    deps = [(rid,) + x for rid, lst in sched.items() for x in lst]
    deps.sort(key=lambda x: (x[1], x[5]))
    seen = Counter()
    inst = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    conn_cache = {}
    reach_cache = {}
    for rid, day, aid, typ, leg, t in deps:
        seen[(day, aid)] += 1
        rnd = seen[(day, aid)]
        r = S.routes[rid]
        stops = r["Airports"]
        o, h = stops[leg], stops[(leg + 1) % len(stops)]
        l = lid.get((rid, leg))
        if l is None:
            continue
        rk = (rid, leg, typ)
        if rk not in reach_cache:
            reach_cache[rk] = [m[0] for m in A.route_markets_from(r, leg, typ)]
        dests = set()
        for dd in reach_cache[rk]:
            dests.add(dd)
            q = look.get(("R", rid, l, dd))
            if q is not None:
                inst[(o, dd)][day][rnd][q] += 1
        if A.change_planes_q():
            key = (r["Owner"], o, h)
            if key not in conn_cache:
                conn_cache[key] = [x[0] for x in A.airline_connections(r["Owner"]).get(A.through_key(o, h), [])]
            for dd in conn_cache[key]:
                if dd in dests:
                    continue
                q = look.get(("C", r["Owner"], l, dd))
                if q is not None and (not same_day or connects(q, l, typ, day, t)):
                    inst[(o, dd)][day][rnd][q] += 1
    if same_day and ACTUAL_WAIT:
        # the traveller's choice counts the actual wait at the hub (as day by day, simulation.hold_extra): the average over
        # the period's first flights of the wait for the first onward flight
        turn = cfg("Aircraft", "TurnaroundHours")
        for lst in markets.values():
            for q in lst:
                w = waits.get(q["Id"]) if q.get("Pair") else None
                if w and w[1] > 0 and "Hours" in q:
                    q["Extra"] = max(0.0, q["Hours"] - turn + w[0] / w[1] - q["Nonstop"])
    owner_of = {q["Id"]: q["Owner"] for lst in markets.values() for q in lst}
    own = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    for key, bydays in inst.items():
        for day, byr in bydays.items():
            for rnd, cn in byr.items():
                for oid, n in cn.items():
                    own[key + (owner_of[oid],)][day][rnd][oid] += n
    inst.update(own)
    cells = {}
    for key, bydays in inst.items():
        c = Counter()
        days = sorted(bydays)
        for i, day in enumerate(days):
            byr = bydays[day]
            if ndays:
                gap = day - days[i - 1] if i > 0 else day + ndays - days[-1]
                wt = DM.wait_weights(gap)
            else:
                wt = 1.0
            nday = sum(sum(cn.values()) for cn in byr.values())
            for rnd, cn in byr.items():
                c[frozenset(cn.items())] += wt * sum(cn.values()) / float(nday)
        cells[key] = (c, ndays if ndays else len(bydays))
    return cells


# ---------------------------------------------------------------- one class's paths and first-choice demand
def paths(nw, c, drop=None):
    """flattens the markets into one class's paths (prototype sections 2.2, 3 and 11.1), then sets each path's first-choice
    demand from the weekly split and the departure rounds (section 12.2)"""
    ym = nw["ym"]
    cap, legs, pairs = nw["cap"], nw["legs"], nw["pairs"]
    sens = cfg("Demand", "PriceSensitivity")
    tcost = A.connections_cfg()["TimeCostPerHour"]
    capf = D.fare_cap_factor(ym[0])
    expo = DM.frequency_exponent()
    net = Net()
    net.mk, P = [], []
    pool_id, pool_cap, extra_cap = {}, [], []
    nl = len(cap)
    for (o, d), lst in nw["markets"].items():
        mp = DM.compute_market(o, d, ym)
        a, pref = mp["A"][c] * nw.get("Scale", 1.0), mp["Pref"][c]
        if a <= 0 or pref <= 0:
            continue
        if drop is not None:
            lst = [q for q in lst if not drop(q, o, d, c)]
            if not lst:
                continue
        # build 75: an offer with no seats in this class is not shown in it, as in the game (a flight with nothing to sell
        # is left out of the passengers' choice: simulation.settle_round, build 27); until build 75 it drew first choices
        # that were all turned away
        lst = [q for q in lst if q["Kind"] == "OA" or (_seats_q(q, cap, pairs, c) and not q.get("NoSameDay"))]
        if not lst:
            continue
        perc = []
        for q in lst:
            price = q["Price"][c] if q["Kind"] == "OA" else min(q["Price"][c], capf * pref)
            perc.append(price + tcost * pref * q["Extra"])
        pmin = min(perc)
        ftot = {}
        for q in lst:
            if q["Kind"] != "OA":
                ftot[q["Owner"]] = ftot.get(q["Owner"], 0.0) + q["Freq"]
        kappa = DM.caught_fraction(sum(ftot.values()))
        q0 = kappa * a * xexp(-pmin / pref)
        W = []
        for q, pi in zip(lst, perc):
            e = xexp(-min(50.0, (pi - pmin) / (sens * pref)))
            if q["Kind"] == "OA":
                w = q["OAWeight"]
            else:
                F = max(1.0, ftot[q["Owner"]])
                w = max(q["Freq"], 1e-9) * xpow(max(F, q["Freq"]), expo - 1.0)
            W.append(w * e)
        tw = sum(W)
        m = len(net.mk)
        net.mk.append({"Key": (o, d), "a": a, "Pref": pref, "kappa": kappa, "PrefE": mp["Pref"][1], "Sens": sens,
                       "Offers": [(q["Id"], q["Owner"], q["Kind"], pi,
                                   (q["OAWeight"] if q["Kind"] == "OA" else xpow(max(1.0, ftot[q["Owner"]]), expo)),
                                   (q["OASeats"][c] if q["Kind"] == "OA" else max(1.0, ftot[q["Owner"]])))
                                  for q, pi in zip(lst, perc)]})
        for qi, (q, pi, wk) in enumerate(zip(lst, perc, W)):
            first, later, pool = dict(q["First"]), dict(q["Later"]), -1
            if q["Kind"] == "OA":
                if q["OASeats"][c] <= 0:
                    continue
                first = {nl + len(extra_cap): 1.0}
                extra_cap.append(q["OASeats"][c])
            if q.get("Pair"):
                k = q["Pair"]
                if k not in pool_id:
                    pool_id[k] = len(pool_cap)
                    pool_cap.append(sum(min(cap[l][c] for l in offer) for offer in pairs[k]))
                pool = pool_id[k]
                offs = pairs[k]
                wo = [min(cap[l][1] for l in off) for off in offs]
                to = sum(wo)
                onward = [({l: 1.0 for l in off}, (w / to if to > 0 else 1.0 / len(offs))) for off, w in zip(offs, wo)]
            else:
                onward = [(later, 1.0)]
            for l, u in (first.items() if len(first) > 1 else [(None, 1.0)]):
                for lat, v in onward:
                    if u * v <= 0:
                        continue
                    P.append({"m": m, "qi": qi, "UV": u * v, "Owner": q["Owner"], "Kind": q["Kind"], "Route": q["Route"],
                              "First": list((first if l is None else {l: 1.0}).items()), "Later": list(lat.items()),
                              "Pool": pool, "D": q0 * wk * u * v / tw, "W": wk * u * v,
                              "Spill": xexp(-min(50.0, (pi - pmin) / pref)), "Price": q["Price"][c],
                              "Fare": q["Price"][c] if q["Kind"] == "OA" else min(q["Price"][c], capf * pref)})
    net.P = P
    net.C = [x[c] for x in cap] + extra_cap
    net.K = pool_cap
    net.nlegs = nl
    net.D0 = [p["D"] for p in P]
    net.W = [p["W"] for p in P]
    net.sp = [p["Spill"] for p in P]
    net.m_of = [p["m"] for p in P]
    net.pool = [p["Pool"] for p in P]
    net.F = [p["First"] for p in P]
    net.L = [p["Later"] for p in P]
    net.c = c
    net.start = nw.get("StartShares")
    if (S.config or {}).get("WeeklySplit", True):
        _split_demand(net, nw["cells"])
    else:
        _round_demand(net, nw["cells"])
    return net


def _seats_q(q, cap, pairs, c):
    """the offer has seats in class c on its first flight and on every later one (a connection: on some onward flight)"""
    if q["First"] and all(cap[l][c] <= 0 for l in q["First"]):
        return False
    if any(cap[l][c] <= 0 for l in q["Later"]):
        return False
    if q.get("Pair"):
        return any(all(cap[l][c] > 0 for l in off) for off in pairs[q["Pair"]])
    return True


def _note_cell(mkt, entries):
    """build 75: one departure round's choice (a cell): per offer its first choices, its weight in the choice and its share
    of second choices exp(-(price - cheapest of the round) / pref), as simulation.settle_round and demand.share_travellers
    use them (a traveller whose offer is full tries the others of the same round)"""
    if entries:
        mkt.setdefault("Cells", []).append(entries)


def _set_demand(net, Dq):
    for i, p in enumerate(net.P):
        if p["m"] in Dq:
            net.D0[i] = Dq[p["m"]][p["qi"]] * p["UV"]
    # build 75: the cells per path: [(path, first choices from this round, weight, second-choice share), ...] per round
    of = {}
    for i, p in enumerate(net.P):
        of.setdefault((p["m"], p["qi"]), []).append(i)
    net.cells = []
    for m, mkt in enumerate(net.mk):
        for cell in mkt.pop("Cells", ()):
            row = []
            for j, d, w, sp in cell:
                for i in of.get((m, j), ()):
                    u = net.P[i]["UV"]
                    row.append((i, d * u, w * u, sp))
            if len(row) > 0:
                net.cells.append(row)


def _round_demand(net, cells):
    """weekly split off: every airline's offers and Other Airlines share each round's travellers (one process)"""
    Dq = {}
    for m, mkt in enumerate(net.mk):
        x = cells.get(mkt["Key"])
        if not x:
            continue
        cnt, ndays = x
        offers = mkt["Offers"]
        byid = {o[0]: j for j, o in enumerate(offers)}
        oa = [j for j, o in enumerate(offers) if o[2] == "OA"]
        pref, sens = mkt["Pref"], mkt["Sens"]
        tot = [0.0] * len(offers)
        for cell, share in cnt.items():
            js = [(byid[oid], n) for oid, n in sorted(cell) if oid in byid]     # to-do 452: in a fixed order
            if not js:
                continue
            nown = Counter()
            for j, n in js:
                nown[offers[j][1]] += n
            members = [(j, n / float(nown[offers[j][1]]) * offers[j][4]) for j, n in js] + [(j, offers[j][4]) for j in oa]
            pmin = min(offers[j][3] for j, _ in members)
            ws = [(j, w * xexp(-min(50.0, (offers[j][3] - pmin) / (sens * pref)))) for j, w in members]
            tw = sum(w for _, w in ws)
            q0 = mkt["kappa"] * mkt["a"] * share / ndays * xexp(-pmin / pref)
            for j, w in ws:
                tot[j] += q0 * w / tw
            _note_cell(mkt, [(j, q0 * w / tw, w, xexp(-min(50.0, (offers[j][3] - pmin) / pref))) for j, w in ws])
        Dq[m] = tot
    _set_demand(net, Dq)


def _split_demand(net, cells):
    """the weekly split (on by default since build 50, weekly.share_table), then the departure rounds within each airline"""
    Dq = {}
    for m, mkt in enumerate(net.mk):
        offers = mkt["Offers"]
        pref, sens, a = mkt["Pref"], mkt["Sens"], mkt["a"]
        pmin = min(o[3] for o in offers)
        owners = sorted({o[1] for o in offers if o[2] != "OA"})
        P = {q: min(o[3] for o in offers if o[1] == q) for q in owners}
        F = {q: max(o[5] for o in offers if o[1] == q) for q in owners}
        wbase = {q: max(o[4] for o in offers if o[1] == q) for q in owners}
        w = {q: wbase[q] * xexp(-min(50.0, (P[q] - pmin) / (sens * pref))) for q in owners}
        mkt["OwnerW"] = w           # build 74: for the weekly split's hand-over of travellers turned away (solve, "others")
        tw = sum(w.values())
        tot = [0.0] * len(offers)
        keep = 1.0
        q0 = a * xexp(-pmin / pref)
        for j, o in enumerate(offers):
            if o[2] == "OA":
                w_oa = o[4] * xexp(-min(50.0, (o[3] - pmin) / (sens * pref)))
                s_oa = w_oa / (tw + w_oa)
                if q0 > 0 and s_oa * q0 > o[5]:
                    s_oa = o[5] / q0
                keep = 1.0 - s_oa
                tot[j] = s_oa * q0 * mkt["kappa"]
        pk = mkt["Key"][0] + "|" + mkt["Key"][1]
        # build 75u: a month settled at once under the split takes the shares of each of its weeks, weighted by their days
        # (net.start is then a list of (weight, table)), so an airline new to a pair waits a week for its share, not a month
        starts = None if net.start is None else (
            [(wt, tb.get(pk, False)) for wt, tb in net.start] if isinstance(net.start, list) else [(1.0, net.start.get(pk, False))])
        for q in owners:
            if starts is None:
                T = keep * w[q] / tw * q0 * DM.caught_fraction(F[q]) if tw > 0 else 0.0
            else:
                T = 0.0
                for wt, start in starts:
                    if start is False:
                        # build 75: a pair nobody sold as the period began: each airline sells it as if alone, as in the split
                        T += wt * keep * a * xexp(-P[q] / pref) * DM.caught_fraction(F[q])
                    elif q in start:
                        # build 75: the airline's factor as the period began (weekly.share_table: its share and the
                        # travellers handed over to it), at its own fare; an airline new to the pair against others: none
                        T += wt * start[q][net.c] * a * xexp(-P[q] / pref) * DM.caught_fraction(F[q])
            mine = [j for j, o in enumerate(offers) if o[1] == q]
            x = cells.get(mkt["Key"] + (q,))
            if not x:
                ws = [(j, xexp(-min(50.0, (offers[j][3] - P[q]) / (sens * pref)))) for j in mine]
                tws = sum(v for _, v in ws)
                for j, v in ws:
                    tot[j] += T * v / tws
                _note_cell(mkt, [(j, T * v / tws, v, xexp(-min(50.0, (offers[j][3] - P[q]) / pref))) for j, v in ws])
                continue
            cnt, ndays = x
            byid = {offers[j][0]: j for j in mine}
            for cell, share in cnt.items():
                js = [(byid[oid], n) for oid, n in sorted(cell) if oid in byid]     # to-do 452: in a fixed order
                if not js:
                    continue
                pm = min(offers[j][3] for j, _ in js)
                ws = [(j, n * xexp(-min(50.0, (offers[j][3] - pm) / (sens * pref)))) for j, n in js]
                tws = sum(v for _, v in ws)
                qc = T * share / ndays * xexp(-(pm - P[q]) / pref)
                for j, v in ws:
                    tot[j] += qc * v / tws
                _note_cell(mkt, [(j, qc * v / tws, v, xexp(-min(50.0, (offers[j][3] - pm) / pref))) for j, v in ws])
        Dq[m] = tot
    _set_demand(net, Dq)


def seat_values_q(ym):
    """from SeatValuesFromYear (1978) a leg's seats go to markets by reference fare, highest first"""
    return ym[0] >= ((S.config or {}).get("Connections") or {}).get("SeatValuesFromYear", 1978)


def bid_drop(legs, ym):
    """the game's rule from SeatValuesFromYear: a through or connecting ticket is not sold when its fare less the handling
    cost is below the seat values (bid prices) of the legs it rides (pricing.path_bid_price)"""
    vc = D.variable_costs(ym[0])

    def drop(q, o, d, c):
        if q["Kind"] not in ("T",) and not q["Kind"].startswith("C"):
            return False
        if q["Kind"] == "T":
            path = [o] + [legs[l]["To"] for l in list(q["First"]) + list(q["Later"])]
        else:
            path = [o, q["Kind"][2:], d]
        return q["Price"][c] - vc[c] < PR.path_bid_price(q["Owner"], path)[c] - 1e-9
    return drop
