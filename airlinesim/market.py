"""market.py -- market studies (build 57, to-do R7b, Richard): an airline pays to have a city pair studied, whether it
flies there or not, and learns how many people would travel between the two cities each month (each way, first class,
economy and cargo, at the reference fares), within an error it pays to make smaller.

A quick study is cheap and rough; a detailed study costs more, is closer to the truth, and adds how the market grows
over the next twelve months and how many would travel at other fares. Both list the airlines that fly the pair now,
with their seats and fares (timetables are public). The study's errors come from their own random numbers (the game's
seed, the airline, the pair, the month and the kind of study), so a study never changes the game's own random numbers,
and the same study bought twice in a month says the same thing.

The game's settings (config MarketStudy) give the prices, in 1946 dollars (they grow with prices), and the errors (one
standard deviation, as a share of the true figure). Payments are ledger category MarketStudy, an expense for income tax.
"""
import math
import random
import zlib

from . import data as D
from . import demand as DM
from . import pricing as PR
from .state import S
from .util import (adjust_cash, current_date, current_ym, current_month_index, add_months, player_name, fmt_money,
                   active_player_q, date_string)
from .xmath import xexp, xgauss, psum as sum    # to-do 452: the game's own mathematics and adding up

KINDS = ("quick", "detailed")
DEFAULTS = {"QuickCost": 1000, "DetailedCost": 5000, "QuickError": 0.25, "DetailedError": 0.05, "Kept": 20,
            "LayoutStudies": False}     # to-do 244 (Richard, 10 Nov 2026): off by default
FARE_STEPS = (0.75, 1.0, 1.25, 1.5)


def settings():
    st = dict(DEFAULTS)
    st.update(S.config.get("MarketStudy") or {})
    return st


def cost(kind, yr=None):
    st = settings()
    yr = yr or current_date()[0]
    return float(round(st["QuickCost" if kind == "quick" else "DetailedCost"] * D.price_level(yr)))


def error(kind):
    st = settings()
    return float(st["QuickError" if kind == "quick" else "DetailedError"])


def _noise(p, a, b, kind, n):
    """n factors around 1 with the study's error (log-normal, cut at 2.5 standard deviations); seeded by the game's
    seed, the airline, the pair, the month and the kind, never by the game's own random numbers"""
    key = "%s|%s|%s|%s|%d|%s" % (S.config.get("RandomSeed", 1), p, a, b, current_month_index(), kind)
    rng = random.Random(zlib.crc32(key.encode("utf-8")))
    e = error(kind)
    return [xexp(e * max(-2.5, min(2.5, xgauss(rng)))) for _ in range(n)]


def _pair(text):
    """'ATL-NYC' or 'Atlanta, Boston' -> (a, b); ValueError says how to write it"""
    import re
    parts = [x.strip() for x in re.split(r"\s*[-,]\s*", text or "") if x.strip()]
    if len(parts) != 2:
        raise ValueError("write the two cities of the pair, as ATL-NYC or Atlanta, Boston")
    from .positions import _airport      # says which airport was meant ("did you mean ...?")
    out = [_airport(x) for x in parts]
    if out[0] == out[1]:
        raise ValueError("the two cities are the same")
    return out[0], out[1]


def airlines_on(a, b):
    """the airlines that fly a -> b now: [{"Airline", "Seats": [F, E, C] a month, "Fares": [F, E, C], "Departures"}]"""
    rows = {}
    for owner, prices, cap, freq in PR.pair_offers(a, b):
        r = rows.setdefault(owner, {"Airline": player_name(owner), "Seats": [0.0, 0.0, 0.0], "Fares": list(prices),
                                    "Departures": 0.0})
        for c in range(3):
            r["Seats"][c] += cap[c]
        r["Departures"] += freq
    return [dict(r, Seats=[round(x) for x in r["Seats"]], Fares=[round(x, 2) for x in r["Fares"]],
                 Departures=round(r["Departures"], 1)) for _, r in sorted(rows.items())]


def study(p, text, kind):
    """buys a study of the pair written in text; gives the record kept, or a "Rejected: ..." text"""
    if kind not in KINDS:
        return "Rejected: a market study is quick or detailed"
    if not active_player_q(p):
        return "Rejected: %s does not play" % player_name(p)
    try:
        a, b = _pair(text)
    except ValueError as e:
        return "Rejected: market study: %s." % e
    yr = current_date()[0]
    for c in (a, b):
        if not D.airport_open_q(c, yr):
            return "Rejected: market study: %s opens only in %d." % (D.name_and_code(c), D.airport(c)["Opens"])
    price = cost(kind)
    if S.players[p]["Cash"] < price:
        return "Rejected: a %s study costs %s and %s has %s." % (kind, fmt_money(price), player_name(p), fmt_money(S.players[p]["Cash"]))
    ym = current_ym()
    later = add_months(list(ym[:2]), 12)
    rec = {"Date": list(current_date()), "Pair": [a, b], "Kind": kind, "Cost": price, "Error": error(kind),
           "Miles": round(DM.market_params(a, b, ym)["Distance"]), "Ways": []}
    for k, (i, j) in enumerate(((a, b), (b, a))):
        mp = DM.market_params(i, j, ym)
        f = _noise(p, i, j, kind, 3)
        way = {"From": i, "To": j, "Travellers": [round(mp["A"][c] / math.e * f[c]) for c in range(3)],
               "Fares": [round(x, 2) for x in mp["Pref"]], "Airlines": airlines_on(i, j)}
        if kind == "detailed":
            # the market a year from now, with today's economic cycle (nobody knows the cycle a year ahead)
            mq = DM.compute_market(i, j, later)
            way["In12Months"] = [round(mq["A"][c] / math.e * f[c]) for c in range(3)]
            way["AtFares"] = [[m, [round(mp["A"][c] * xexp(-m) * f[c]) for c in range(3)]] for m in FARE_STEPS]
        rec["Ways"].append(way)
    rec["Layouts"] = layout_study(p)          # build 65b (to-do 212)
    rec["PairLayouts"] = pair_layout_study(p, a, b, rec["Layouts"].get("Route"))     # build 71 (to-do 233)
    rec["PrevStudy"] = last_study_date(p)                                           # to-do 244
    rec["Competitors"] = competitor_layouts(p, rec["PrevStudy"])
    adjust_cash(p, -price, "MarketStudy", "%s market study %s-%s" % (kind.capitalize(), a, b))
    keep(p, rec)
    return rec


def route_study(p, only_type=None, confirmed=False):
    """to-do 332 (Richard 13 Nov 2026: with Route advice off, "the customer should pay for the service -- meaning that the
    detailed route study is part of the more expensive, detailed report"): Best new routes between the airline's airports
    (reports.best_new_routes, on the game's own markets), bought at a detailed study's price and kept (RouteStudy) with its
    date until the next one. Build 75k (to-do 414, Richard): only_type limits it to one type. To-do 438 (Richard 22 Nov
    2026): any type of the game; one the airline can neither order now nor owns only when confirmed (the page asks first).
    Gives the answer"""
    from . import reports as RP
    from . import advice as ADV
    if not active_player_q(p):
        return "Rejected: %s does not play" % player_name(p)
    if only_type and only_type not in RP.study_types(p):
        return "Rejected: a route study for %s: there is no such type in this game" % only_type
    warn = RP.study_type_warning(p, only_type) if only_type else None
    if warn and not confirmed:
        return ("Rejected: not bought yet. %s To buy it all the same, press Buy a route study again and answer OK when "
                "the game asks (through the interface: confirm_type=1)." % warn)
    price = cost("detailed")
    rs = next((x for x in route_studies(p) if list(x["Date"]) == list(current_date()) and x.get("Type") == only_type), None)
    if rs:
        # build 74z (Richard 14 Nov 2026: a second press bought it again): one route study a day; the one bought today stands
        return ("Already bought: %s's route study of today (%s) is on Reports, Routes considered; nothing was charged again."
                % (player_name(p), date_string(current_date())))
    if S.players[p]["Cash"] < price:
        return "Rejected: a route study costs %s and %s has %s." % (fmt_money(price), player_name(p), fmt_money(S.players[p]["Cash"]))
    with ADV.paid():
        rows = RP.best_new_routes(p, only_type=only_type)
    adjust_cash(p, -price, "MarketStudy", "Route study: best new routes between your airports" + (
        " for %ss" % only_type if only_type else ""))
    rec = {"Date": list(current_date()), "Cost": price, "Rows": rows, "Type": only_type}
    # to-do 417 (Richard 18 Nov 2026): every study bought is kept, numbered, for the list on Reports, Routes considered
    olds = route_studies(p)
    rec["No"] = 1 + max([x.get("No", 0) for x in olds] or [0])
    S.players[p]["RouteStudies"] = olds + [rec]
    S.players[p]["RouteStudy"] = rec
    return "Route study bought for %s: %d new route%s between your airports ranked%s (Reports, Routes considered)." % (
        fmt_money(price), len(rows), "" if len(rows) == 1 else "s", " for %ss" % only_type if only_type else "")


def route_studies(p):
    """to-do 417 (Richard 18 Nov 2026: "I need to be able to see all the route studies I've purchased"): airline p's route
    studies, oldest first, each {"No", "Date", "Cost", "Rows", "Type"}. A game saved before to-do 417 kept only the latest
    (RouteStudy): it is the list's only one, number 1"""
    xs = S.players[p].get("RouteStudies")
    if xs:
        return list(xs)
    rs = S.players[p].get("RouteStudy")
    return [dict(rs, No=rs.get("No", 1))] if rs else []


def last_study_date(p):
    """to-do 244: the date of airline p's latest study, a market study or a half-yearly layout study, or None"""
    ds = [tuple(x["Date"]) for x in S.players[p].get("MarketStudies", [])]
    if S.players[p].get("LayoutStudy"):
        ds.append(tuple(S.players[p]["LayoutStudy"]["Date"]))
    return list(max(ds)) if ds else None


def competitor_layouts(p, since):
    """to-do 244 (Richard, 10 Nov 2026): one line per other airline: has it ever put an aircraft into service with a cabin
    layout it was not flying then (fleet.note_layout), the date of the latest such change, and whether that came after
    `since` (airline p's previous study; None: this is its first study). Never the layout itself or its profit"""
    from .util import player_ids
    out = []
    for x in player_ids():
        if x == p or not active_player_q(x):
            continue
        ch = S.players[x].get("LayoutChanges") or []
        last = list(ch[0]["Date"]) if ch else None
        out.append({"Airline": x, "Name": player_name(x), "Changed": bool(ch), "Last": last,
                    "Since": None if since is None else bool(last and tuple(last) > tuple(since))})
    return out


def keep(p, rec):
    lst = S.players[p].setdefault("MarketStudies", [])
    lst.insert(0, rec)
    del lst[int(settings()["Kept"]):]


def studies(p):
    return list(S.players.get(p, {}).get("MarketStudies", []))


# ---------- build 65b (to-do 212, Richard 9 Nov 2026): cabin layouts on the airline's busiest route ----------
# Every market study (quick or detailed) also tells, for the airline's busiest route (the most units carried last month:
# a first-class passenger 2, an economy passenger or 100 kg of cargo 1, all legs and both ways), which cabin layout
# would earn most with each aircraft type the airline flies or can order now or within six months and whose range
# covers every leg of the route. Each type is judged with as many aircraft as the route has now, by the Route outlook's
# own projection (pricing.project_route: the route's fares as they are, its through and connecting passengers, the other
# airlines' offers), for layouts with first class and cargo from 0 to 50% of the units each: every 10%, then every 5%
# around the best. The projection uses the game's true market, not the study's error: the layouts are a calculation, not
# a measurement. Route estimates run high (to-do 205), but alike for every layout, so the order of the layouts is more
# reliable than their dollars.
LAYOUT_MAX = 50          # first class and cargo: at most this share of the units each
LAYOUT_STEP = 10         # the first search; then every LAYOUT_STEP / 2 around the best


def route_units(p):
    """{route id: units carried last month} of airline p's routes with aircraft on them"""
    from . import reports as RP
    from . import actions as A
    flying = {a["Route"] for a in A.aircraft_of(p) if a.get("Route")}
    units = {}
    for pk, v in RP.stat_rows("LastMonth", lambda k: k["Player"] == p and k["Route"] in flying):
        units[pk["Route"]] = units.get(pk["Route"], 0.0) + 2 * v[4] + v[5] + v[6]
    return units


def busiest_route(p):
    """(route id, units carried last month) of airline p's route with aircraft that carried most; (None, 0) if none"""
    units = route_units(p)
    if not units:
        return None, 0
    rid = max(sorted(units), key=lambda x: units[x])
    return rid, units[rid]


def layout_types(p):
    """the types airline p flies, and those it can order now or within six months"""
    from . import actions as A
    y0, m0, _ = current_date()
    y6 = add_months([y0, m0], 6)[0]
    out = sorted({a["Type"] for a in A.aircraft_of(p)})
    out += [t for t in D.aircraft_type_names() if t not in out and (D.aircraft_available_q(t, y0) or D.aircraft_available_q(t, y6))]
    return out


def _split_of(typ, seats):
    """the layout [first, economy, cargo] in percent of the units that the seats [F, E, C] of a type have"""
    u = float(D.aircraft_type(typ)["Capacity"])
    f, c = round(200 * seats[0] / u), round(100 * seats[2] / u)
    return [f, 100 - f - c, c]


def best_layout(rid, typ, n):
    """(profit per month, layout [F, E, C] percent, seats) of the best layout of n aircraft of type typ on route rid"""
    from . import pricing as PR
    return best_split(typ, lambda sp: PR.project_route(rid, n=n, typ=typ, split=sp)["Profit"])


def best_split(typ, profit):
    """(profit per month, layout [F, E, C] percent, seats) of the layout of type typ for which profit(layout) is highest:
    first class and cargo every LAYOUT_STEP percent up to LAYOUT_MAX, then every LAYOUT_STEP / 2 around the best"""
    tried = {}

    def run(f, c):
        if (f, c) not in tried:
            tried[(f, c)] = profit([f, 100 - f - c, c])
        return tried[(f, c)]
    grid = range(0, LAYOUT_MAX + 1, LAYOUT_STEP)
    f0, c0 = max(((f, c) for f in grid for c in grid), key=lambda x: (run(*x), -x[0], -x[1]))
    h = LAYOUT_STEP // 2
    near = [(f, c) for f in (f0 - h, f0, f0 + h) for c in (c0 - h, c0, c0 + h) if 0 <= f <= LAYOUT_MAX and 0 <= c <= LAYOUT_MAX]
    f1, c1 = max(near, key=lambda x: (run(*x), -x[0], -x[1]))
    sp = [f1, 100 - f1 - c1, c1]
    return tried[(f1, c1)], sp, D.seats_from_split(typ, sp)


def layout_study(p):
    """{"Route", "Name", "Airports", "Units", "Aircraft", "Rows": [...], "CannotFly": [types]} or {"Note": why none}"""
    rid, units = busiest_route(p)
    if rid is None or rid not in S.routes:
        return {"Note": "no route of yours carried anything last month"}
    return route_layouts(p, rid, units)


def route_layouts(p, rid, units):
    """the cabin layouts of every type airline p may fly on its route rid, with as many aircraft as fly it now"""
    from . import actions as A
    from . import pricing as PR
    from .util import distance
    r = S.routes[rid]
    acs = [a for a in A.aircraft_of(p) if a.get("Route") == rid]
    n = len(acs)
    longest = max(distance(a, b) for a, b in A.route_leg_pairs(r))
    rows, cannot = [], []
    now = PR.project_route(rid)
    for typ in layout_types(p):
        if D.aircraft_type(typ)["Range"] < longest:
            cannot.append(typ)
            continue
        prof, sp, seats = best_layout(rid, typ, n)
        mine = [a for a in acs if a["Type"] == typ]
        if mine and len(mine) == n:
            cur_seats = [round(sum(a["Seats"][c] for a in mine) / n) for c in range(3)]
            cur, cur_sp = now["Profit"], _split_of(typ, cur_seats)
        else:
            cur_sp = list(S.players[p]["DefaultSplit"])
            cur_seats = D.seats_from_split(typ, cur_sp)
            cur = PR.project_route(rid, n=n, typ=typ, split=cur_sp)["Profit"]
        rows.append({"Type": typ, "OnRoute": bool(mine), "Best": sp, "Seats": seats, "Profit": round(prof),
                     "PerAircraft": round(prof / n), "Now": cur_sp, "NowSeats": cur_seats, "NowProfit": round(cur),
                     "Gain": round(prof - cur)})
    rows.sort(key=lambda x: -x["Profit"])
    return {"Route": rid, "Name": r["Name"], "Airports": list(r["Airports"]), "Units": round(units), "Aircraft": n,
            "Rows": rows, "CannotFly": cannot}


# ---------- build 71 (to-do 233, Richard 9 Nov 2026): cabin layouts on the pair the study names ----------
# A study also gives the layouts for the city pair it measures. When the airline flies that leg (either way, on any of
# its routes with aircraft), they are worked out for its busiest route that flies it, exactly as for the busiest route
# (the whole route, with the aircraft on it now); when that route is the busiest route itself, the study has one table.
# When it does not fly the leg, they are for a new nonstop route between the two cities: for each type whose range
# covers the distance, as many aircraft as Try a route picks (aircraft are added while one more adds profit, in the
# airline's default layout), valued by the estimate for a new route (pricing.project_new_stops: fares set from demand,
# as a new route starts, and the other airlines' aircraft on the pair), each layout with its own fares.
NEW_ROUTE_MAX_AIRCRAFT = 30


def pair_layout_study(p, a, b, busiest=None):
    """{"Pair": [a, b], "Same": True, "Route"} when the pair's route is the busiest route (busiest = its id), else
    route_layouts of the airline's busiest route flying a-b with "Pair" and "Flown": True, else a new route a-b:
    {"Pair", "Flown": False, "Miles", "Rows": [... with "Aircraft"], "CannotFly"}"""
    from . import actions as A
    units = route_units(p)
    want = sorted([a, b])
    flying = {}
    for ac in A.aircraft_of(p):
        rid = ac.get("Route")
        if rid and rid in S.routes and S.routes[rid]["Owner"] == p:
            flying[rid] = flying.get(rid, 0) + 1
    on = [rid for rid in flying if any(sorted(x) == want for x in A.route_leg_pairs(S.routes[rid]))]
    if on:
        rid = max(sorted(on), key=lambda x: (units.get(x, 0.0), flying[x]))
        if rid == busiest:
            return {"Pair": [a, b], "Same": True, "Route": rid}
        out = route_layouts(p, rid, units.get(rid, 0.0))
        out.update(Pair=[a, b], Flown=True)
        return out
    return new_pair_layouts(p, a, b)


def new_pair_layouts(p, a, b):
    """the cabin layouts of each type on a new nonstop route a-b of airline p (pair_layout_study)"""
    from . import ai as AI
    from .util import distance
    miles = distance(a, b)
    others = AI.ai_pair_counts()
    dflt = list(S.players[p]["DefaultSplit"])
    rows, cannot = [], []
    for typ in layout_types(p):
        if D.aircraft_type(typ)["Range"] < miles:
            cannot.append(typ)
            continue
        n, prev = 0, None
        while n < NEW_ROUTE_MAX_AIRCRAFT:
            pr = PR.project_new_stops(p, [a, b], typ, n + 1, others)["Profit"]
            if prev is not None and pr <= prev:
                break
            n, prev = n + 1, pr
        prof, sp, seats = best_split(typ, lambda x: PR.project_new_stops(p, [a, b], typ, n, others, split=x)["Profit"])
        rows.append({"Type": typ, "OnRoute": False, "Aircraft": n, "Best": sp, "Seats": seats, "Profit": round(prof),
                     "PerAircraft": round(prof / n), "Now": dflt, "NowSeats": D.seats_from_split(typ, dflt),
                     "NowProfit": round(prev), "Gain": round(prof - prev)})
    rows.sort(key=lambda x: -x["Profit"])
    return {"Pair": [a, b], "Flown": False, "Miles": round(miles), "Rows": rows, "CannotFly": cannot}


# ---------- build 71b (to-do 243, Richard 10 Nov 2026): automatic cabin layout studies, 1 January and 1 July ----------
# Each airline whose Layout studies switch is on (the default; the switch is beside the market studies on the Routes
# page) pays for a study of its cabin layout twice a year, at the price of a detailed market study. The study takes the
# type of the airline's newest aircraft (the type it is most likely to buy next) and every route that type flies, each
# with the aircraft on it now, and finds the layout that earns most summed over all those routes (Richard: not the
# busiest route only, which in a test set half the cabin to first class for every aircraft bought after). That layout
# becomes the airline's default split, used for the aircraft it buys from then on; aircraft already flying keep their
# cabins, also when they move to another route. An airline whose cash available is below the price skips the study
# that half-year, and an airline with no aircraft of that type on a route has nothing to study; both are told why.
LAYOUT_MONTHS = (1, 7)
STUDY_NOTE = {"text": ""}     # shown in warning colour on the pages while the studies run (web.run_state)


def layout_studies_on(p):
    """the airline's own switch (Routes page, Market study); an airline that never set it follows config
    MarketStudy.LayoutStudies (off by default since to-do 244)"""
    v = S.players.get(p, {}).get("LayoutStudies")
    return bool(settings()["LayoutStudies"]) if v is None else bool(v)


def newest_type_routes(p):
    """(the type of airline p's newest aircraft, {route id: its aircraft of that type}), or (None, {}) without aircraft"""
    from . import actions as A
    acs = A.aircraft_of(p)
    if not acs:
        return None, {}
    newest = max(acs, key=lambda a: (tuple(a.get("Purchased") or [0, 0, 0]), a["Id"]))
    typ = newest["Type"]
    per = {}
    for a in acs:
        rid = a.get("Route")
        if a["Type"] == typ and rid and rid in S.routes:
            per[rid] = per.get(rid, 0) + 1
    return typ, per


INVITE_ROUTES = 5    # to-do 244: the Fleet page invites to the layout studies from this many routes of the newest type


def layout_invite(p):
    """to-do 244 (Richard, 10 Nov 2026): with the layout studies off and the airline's newest type on enough routes for a
    reliable study (INVITE_ROUTES), {"type", "routes", "cost"} for the Fleet page's invitation; else None"""
    if layout_studies_on(p):
        return None
    typ, per = newest_type_routes(p)
    if typ is None or len(per) < INVITE_ROUTES:
        return None
    return {"type": typ, "routes": len(per), "cost": cost("detailed")}


def network_layout(p):
    """the layout study of airline p: {"Type", "Routes": {rid: aircraft}, "Profit", "Best", "Seats", "NowProfit"}, or
    {"Note": why none}"""
    typ, per = newest_type_routes(p)
    if typ is None:
        return {"Note": "it has no aircraft"}
    if not per:
        return {"Note": "no %s of its flies a route" % typ}

    def profit(sp):
        return sum(PR.project_route(rid, n=n, typ=typ, split=sp)["Profit"] for rid, n in sorted(per.items()))
    prof, sp, seats = best_split(typ, profit)
    return {"Type": typ, "Routes": per, "Profit": round(prof), "Best": sp, "Seats": seats,
            "NowProfit": round(profit(list(S.players[p]["DefaultSplit"])))}


def auto_layout_studies():
    """on 1 January and 1 July: every airline with Layout studies on studies its cabin layout and takes the best as its
    default split (see above); returns the number of studies made"""
    from . import actions as A
    from .util import player_ids, log_message, log_line
    ids = [p for p in player_ids() if active_player_q(p) and layout_studies_on(p)]
    if not ids:
        return 0
    done = 0
    STUDY_NOTE["text"] = ("Cabin layout studies (1 January and 1 July) are being worked out for %d airline%s; this can "
                          "take a while." % (len(ids), "" if len(ids) == 1 else "s"))
    try:
        price = cost("detailed")
        for p in ids:
            if A.cash_available(p) < price:
                log_message(p, "No cabin layout study this half-year: it costs %s and %s has %s available." % (
                    fmt_money(price), player_name(p), fmt_money(A.cash_available(p))))
                continue
            r = network_layout(p)
            if "Note" in r:
                log_message(p, "No cabin layout study this half-year (nothing paid): %s." % r["Note"])
                continue
            old = list(S.players[p]["DefaultSplit"])
            if r["Profit"] <= r["NowProfit"]:     # the split in use already earns as much: keep it
                r = dict(r, Best=old, Profit=r["NowProfit"])
            adjust_cash(p, -price, "MarketStudy", "Cabin layout study (%s on %d route%s)" % (
                r["Type"], len(r["Routes"]), "" if len(r["Routes"]) == 1 else "s"))
            S.players[p]["DefaultSplit"] = list(r["Best"])
            S.players[p]["LayoutStudy"] = dict(r, Date=list(current_date()), Cost=price, Was=old,
                                               Routes=sorted(r["Routes"]))
            gain = r["Profit"] - r["NowProfit"]
            if r["Best"] == old:
                what = "your default split %d/%d/%d already earns most; it stays" % tuple(old)
            else:
                what = ("%d/%d/%d earns most (%s per month more than %d/%d/%d); it is now your default split for the aircraft "
                        "you buy. Aircraft already flying keep their cabins" % (
                            r["Best"][0], r["Best"][1], r["Best"][2], fmt_money(gain), old[0], old[1], old[2]))
            log_message(p, "Cabin layout study: for the %s on %d route%s, %s. (Paid %s; turn these studies off on the Routes "
                           "page, under Market study.)" % (r["Type"], len(r["Routes"]), "" if len(r["Routes"]) == 1 else "s",
                                                           what, fmt_money(price)))
            log_line("STUDY", "%s cabin layout study: %s on %d routes, %s -> %s, +%s per month" % (
                player_name(p), r["Type"], len(r["Routes"]), old, r["Best"], fmt_money(gain)))
            done += 1
    finally:
        STUDY_NOTE["text"] = ""
    return done
