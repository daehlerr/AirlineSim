"""pricing.py -- expected capacity of routes and the price optimizer (spec 3-j, 3-k) (Pricing.wl).

For every leg and class the optimizer picks the price that maximises expected
(price - handling cost) * passengers carried, summed over the months until the airline's next scheduled
optimization (HorizonMonths when it has no schedule), with the airline's own capacity on that leg and every
other offer on the same city pair (other airlines and the airline's other routes) held at today's prices.
Flight costs do not depend on the price, so this also maximises the route's profit. Aircraft may fly part full.
"""
import contextlib
import math

from .state import S
from .util import cfg, current_date, current_year, current_ym, add_months, distance, current_month_index, round_price, player_name, INF
from . import data as D
from . import demand as DM
from . import actions as A
from . import otherair as OAM
from .xmath import xexp, xlog, xpow, psum as sum    # to-do 452: the game's own mathematics and adding up

# ---------- route index ----------
# Which aircraft work each route, each route's monthly capacity per leg, and which (route, leg)
# serve each directed city pair. Rebuilt only when routes or aircraft assignments change, so the
# optimizer does not rescan every route and aircraft for every leg.
_index = {"key": None, "value": None, "frozen": 0}
_pair_freq_cache = {}   # cleared whenever the route index is rebuilt


def pair_freq_cache():
    return _pair_freq_cache


@contextlib.contextmanager
def frozen_index():
    """Within this block routes and aircraft assignments do not change (settlement of a day, a price
    optimization), so route_index() skips recomputing its key. Port addition for speed; same results."""
    route_index()
    _index["frozen"] += 1
    try:
        yield
    finally:
        _index["frozen"] -= 1


def empty_seats_memory():
    """to-do 457: how long a route's empty seats (_free_seats) are remembered: "month" (worked out afresh on the first of
    each month), "day" (afresh each day) or "routes" (until routes or aircraft change: every build before; a game whose
    settings lack the entry plays this way, so an old save goes on as it did)"""
    v = (S.config.get("Pricing") or {}).get("EmptySeatsMemory", "routes")
    return v if v in ("month", "day") else "routes"


def forget_empty_seats(when):
    """to-do 457: drops the remembered empty seats at the start of a month or a day, when the game's setting says so"""
    if empty_seats_memory() == when:
        for k in [k for k in _pair_freq_cache if k.startswith("FREE|")]:
            del _pair_freq_cache[k]


def invalidate_route_index():
    _index["key"] = None
    _index["value"] = None
    _pair_freq_cache.clear()


def _index_key():
    # Ground and Flying both count as working, so the index is not rebuilt at every take-off and landing
    return (tuple(S.routes.keys()), tuple(A.weekly_cap(r) for r in S.routes.values()),
            tuple((a["Id"], a["Route"], a["Status"] in ("Ground", "Flying"), tuple(a["Seats"])) for a in S.aircraft.values()),
            tuple(sorted(A.connections_cfg().items())))


def route_index():
    if _index["frozen"] and _index["value"] is not None:
        return _index["value"]
    key = _index_key()
    if key != _index["key"]:
        working = [a for a in S.aircraft.values() if a["Status"] in ("Ground", "Flying")]
        by_route = {}
        for a in working:
            by_route.setdefault(a["Route"], []).append(a)
        caps, pairs, through = {}, {}, {}
        for rid, r in S.routes.items():
            acs = by_route.get(rid, [])
            nl = A.leg_count(r)
            if not acs:
                leg_cap = [0.0, 0.0, 0.0]
            else:
                leg_cap = [0.0, 0.0, 0.0]
                for a in acs:
                    f = leg_frequency(r, a["Type"])
                    for c in range(3):
                        leg_cap[c] += f * float(a["Seats"][c])
                k = timetable_share(r, sum(leg_frequency(r, a["Type"]) for a in acs))
                leg_cap = [x * k for x in leg_cap]
            caps[rid] = [list(leg_cap) for _ in range(nl)]
            for L, pr in enumerate(A.route_leg_pairs(r)):
                pairs.setdefault(pr[0] + "|" + pr[1], []).append([rid, L])
            # through markets: "FROM|TO" -> [[route, [legs ridden], extra hours over a nonstop], ...]
            for t in A.route_through_markets(r):
                through.setdefault(A.through_key(t[0], t[1]), []).append([rid, A.through_legs(t, nl), t[4]])
        _pair_freq_cache.clear()
        _index["value"] = {"ByRoute": by_route, "Capacity": caps, "Pairs": pairs, "Through": through, "Connections": {}}
        _index["key"] = key
        _index["value"]["Connections"] = {p: A.compute_connections(A.routes_of(p)) for p in S.players}
    return _index["value"]


def route_aircraft(rid):
    """aircraft currently working a route (not idle, blocked or in refit)"""
    return route_index()["ByRoute"].get(rid, [])


def cycle_hours(r, typ):
    return sum(D.block_hours(typ, distance(*pr)) + cfg("Aircraft", "TurnaroundHours") for pr in A.route_leg_pairs(r))


def leg_frequency(r, typ):
    """expected departures per month on each leg of route r by one aircraft of the given type"""
    if r["Type"] == "Periodic":
        blks = [D.block_hours(typ, distance(*pr)) for pr in A.route_leg_pairs(r)]
        return 30.4 * D.legs_per_day(sum(blks) / len(blks)) / len(blks)
    return 1.0 / cfg("Pricing", "HorizonMonths")


def horizon_months(p):
    """months the optimizer looks ahead for airline p: its optimization schedule (prices last until the next
    scheduled optimization), or HorizonMonths when it has none"""
    k = S.players.get(p, {}).get("OptimizeEvery", 0)
    return k if isinstance(k, int) and k > 0 else cfg("Pricing", "HorizonMonths")


def route_frequency(rid):
    """departures per month on each leg of route rid (all its aircraft)"""
    if rid not in S.routes:
        return 0.0
    route_index()
    key = "RF|" + rid
    v = _pair_freq_cache.get(key)
    if v is None:
        r = S.routes[rid]
        f = sum(leg_frequency(r, a["Type"]) for a in route_aircraft(rid))
        v = _pair_freq_cache[key] = 0.0 + f * timetable_share(r, f)
    return v


def timetable_share(r, f):
    """build 59: the share of the departures f (a month on each leg, no cap) that the route's timetable cap lets fly"""
    n = A.weekly_cap(r)
    if not n or f <= 0:
        return 1.0
    return min(1.0, n * 30.4 / 7.0 / f)


def route_leg_capacity(rid):
    """monthly seat capacity [F, E, C] offered on each leg of route rid"""
    return route_index()["Capacity"].get(rid, [])


def pair_offers(frm, to, skip_route="", skip_leg=-1, other_airlines=True):
    """every offer on the city pair frm -> to: [[owner, [F,E,C] perceived prices, [F,E,C] monthly seats, monthly departures], ...],
    excluding leg skip_leg (0-based) of route skip_route. Through itineraries of other routes count too, with the
    capacity of their smallest leg. Build 60: Other Airlines' offer comes last (otherair.offer: its seats are what our
    airlines leave of its potential, skip_route's seats on the pair not counted, see give_way)."""
    out = _pair_offers(frm, to, skip_route, skip_leg)
    if other_airlines and OAM.on_q():
        x = OAM.offer(frm, to, out)
        if x is not None:
            own = _own_offer(frm, to, skip_route, skip_leg)
            if own:
                # to-do 504 (goal-test round 249): while the market rule phases in, Other Airlines' fare is the seat-weighted
                # fare of the airlines on the pair, the route being estimated among them, as in the settlement
                x = [x[0], OAM.fare(frm, to, current_ym(), out + own), x[2], x[3]]
            out.append(x)
    return out


def _own_offer(frm, to, skip_route, skip_leg):
    """to-do 504: the offer that pair_offers leaves out (leg skip_leg of route skip_route, or its through trip frm -> to when
    skip_leg is -1), as [[owner, prices, seats, departures]], for Other Airlines' fare only; [] when there is none"""
    r = S.routes.get(skip_route) if skip_route else None
    if r is None:
        return []
    idx = route_index()
    cl = idx["Capacity"].get(skip_route) or []
    if skip_leg >= 0:
        if skip_leg >= len(r["Prices"]):
            return []
        cap = cl[skip_leg] if len(cl) > skip_leg else [0.0] * 3
        prices = r["Prices"][skip_leg]
    else:
        hit = [legs for rid, legs, _x in idx["Through"].get(A.through_key(frm, to), []) if rid == skip_route]
        if not hit:
            return []
        cap = [min(cl[L][c] for L in hit[0]) for c in range(3)] if cl else [0.0] * 3
        prices = A.through_price(r, frm, to)
    # a route not yet flying (no seats yet) counts at its fares with one seat, so the fares still set the market's fare
    return [[r["Owner"], prices, cap if sum(cap) > 0 else [1.0] * 3, route_frequency(skip_route)]]


def _pair_offers(frm, to, skip_route, skip_leg):
    idx = route_index()
    out = []
    for rid, L in idx["Pairs"].get(frm + "|" + to, []):
        if not (rid == skip_route and L == skip_leg) and rid in S.routes:
            cap = idx["Capacity"][rid][L]
            if sum(cap) > 0:
                out.append([S.routes[rid]["Owner"], S.routes[rid]["Prices"][L], cap, route_frequency(rid)])
    for rid, legs, extra in idx["Through"].get(A.through_key(frm, to), []):
        if rid != skip_route and rid in S.routes:
            cl = idx["Capacity"][rid]
            cap = [min(cl[L][c] for L in legs) for c in range(3)]
            if sum(cap) > 0:
                r = S.routes[rid]
                # passengers see the fare plus the cost of the extra hours (see time_cost)
                tp = A.through_price(r, frm, to)
                tc = time_cost(frm, to, extra)
                out.append([r["Owner"], [tp[c] + tc[c] for c in range(3)], cap, route_frequency(rid)])
    return out


def caught(p, f, others):
    """build 59 (travellers wait for the next flight): the share of a month's travellers on a pair that airline p's f
    departures per month carry, with others = pair_offers on the pair (without them). Under the weekly split p's travellers
    wait for p's own flights (its other routes on the pair count too); in one process they take any airline's next flight."""
    from . import weekly as WK
    if WK.on_q():
        f = f + sum(o[3] for o in others if o[0] == p)
    else:
        f = f + sum(o[3] for o in others if o[0] != OAM.OA)     # build 60: Other Airlines' flights carry its own
    return DM.caught_fraction(f)


def time_cost(frm, to, extra, ym=None):
    """[F,E,C] cost passengers put on a trip that takes extra hours longer than a nonstop: TimeCostPerHour of the
    reference fare per hour. Settlement (simulation.settle_round) compares offers by fare plus this cost."""
    k = A.connections_cfg()["TimeCostPerHour"] * float(extra)
    pref = DM.market_params(frm, to, ym if ym is not None else current_ym())["Pref"]
    return [k * x for x in pref]


def maximize_1d(f, lo, hi, n):
    """maximise f on [lo, hi]: geometric grid, then golden-section refinement around the best point"""
    gr = (math.sqrt(5.0) - 1) / 2
    grid = [lo * xpow(hi / lo, i / (n - 1)) for i in range(n)]
    vals = [f(x) for x in grid]
    if max(vals) <= 0:
        return None
    k = max(range(n), key=lambda i: (vals[i], i))     # Ordering[vals, -1]: the last of the largest
    a = grid[max(k - 1, 0)]
    b = grid[min(k + 1, n - 1)]
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(40):
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = f(d)
    best = (a + b) / 2
    return best if f(best) >= vals[k] else grid[k]


def merge_groups(quads, own=None, own_freq=0.0):
    """offers of the same owner at the same price act as one group: [[price, capacity, weight], ...].
    quads = [[owner, price, capacity, departures], ...]; the weight is the group's frequency weight, given
    each owner's departures on the pair in all (plus own_freq for owner own, the offer being priced)."""
    tot = {}
    for q in quads:
        tot[q[0]] = tot.get(q[0], 0.0) + q[3]
    if own is not None:
        tot[own] = tot.get(own, 0.0) + own_freq
    groups = {}
    for q in quads:
        g = groups.setdefault((q[0], q[1]), [0.0, 0.0])
        g[0] += q[2]
        g[1] += q[3]
    return [OAGroup([k[1], v[0], OAM.weight(v[1])], v[1]) if k[0] == OAM.OA else [k[1], v[0], DM.frequency_weight(v[1], tot[k[0]])]
            for k, v in groups.items()]


class OAGroup(list):
    """build 60: Other Airlines' group in an estimate ([price, seats, weight]), with its departures"""
    def __init__(self, row, deps):
        list.__init__(self, row)
        self.deps = deps


def give_way(groups, seats):
    """build 60: the groups an estimate's own offer meets, with Other Airlines giving way to the seats the offer adds on the
    pair (the route being estimated is left out of pair_offers, so its seats are not yet taken from Other Airlines)"""
    if overflow_q():
        # to-do 503 (goal-test round 248): Other Airlines makes room only as far as the game's rule says (GiveWay, 0 by
        # default); the travellers its full flights turn away come to the route instead (own_load)
        seats *= max(0.0, min(1.0, float(OAM.settings().get("GiveWay", 1.0))))
    if seats <= 0 or not any(isinstance(g, OAGroup) for g in groups):
        return groups
    out = []
    for g in groups:
        if isinstance(g, OAGroup) and g[1] > 0:
            left = max(0.0, g[1] - seats)
            deps = g.deps * left / g[1]
            out.append([g[0], left, OAM.weight(deps)])
        else:
            out.append(g)
    return out


def overflow_q():
    """to-do 503: estimates follow Other Airlines' own rule (GiveWay) and count the travellers its full flights turn away
    (Connections "OverflowInEstimates", on by default), once the market rule is complete (DeregulationYear plus PhaseInYears,
    1983 by default) and same-day rebooking is on. Before then estimates count on Other Airlines making room, as it does while
    fares are regulated (round 249: with the overflow the 1979 and 1981 estimates swung from month to month)"""
    if A.connections_cfg().get("OverflowInEstimates", True) is False or not OAM.on_q():
        return False
    if not cfg("Demand").get("SameDayRebooking", True):
        return False
    ym = current_ym()
    return OAM.market_weight(ym[0] + (ym[1] - 0.5) / 12.0) >= 1.0


def own_load(a, pref, sens, groups, overflow):
    """the load of the first of groups (share_travellers). To-do 503: with overflow (overflow_q(), and the offer a nonstop
    flight), plus the travellers turned away (no seat at a fare they would pay, Other Airlines full) who take its seats left,
    as same-day rebooking does in the settlement (simulation.rebook_turned_away: only nonstop departures, against the game
    airlines' seats left)"""
    got = DM.share_travellers(a, pref, sens, groups)
    res = got[0]
    if not overflow or res >= groups[0][1]:
        return res
    live = [g for g in groups if g[1] > 0]
    q0 = a * xexp(-min(g[0] for g in live) / pref) if live and pref > 0 else 0.0
    if q0 > 1e-12 and sum(got) < q0 - 1e-9:
        left = a * (1.0 - sum(got) / q0)
        rg = [[groups[0][0], groups[0][1] - res, 1.0]] + [[g[0], max(0.0, g[1] - x), 1.0] for g, x in zip(groups[1:], got[1:])
                                                         if not isinstance(g, OAGroup)]
        res += DM.share_travellers(left, pref, sens, rg)[0]
    return res


def own_weight(quads, own, f):
    """weight of the offer being priced: f departures per month by airline own, against the other offers"""
    return DM.frequency_weight(f, f + sum(q[3] for q in quads if q[0] == own))


def optimize_route_all(rid):
    """Best prices for every leg and every through market of route rid: {"Prices": [...], "ThroughPrices": {...}}.
    Through markets are priced first, from the highest reference fare down, each with the seats left on the
    legs it rides; their expected passengers then take those seats away from the shorter markets. This is
    the order in which the daily settlement fills the aircraft (simulation.py)."""
    with frozen_index():
        return _optimize_route_all(rid)


def _optimize_route_all(rid):
    r = S.routes[rid]
    pc = cfg("Pricing")
    fr = route_frequency(rid)
    pairs = A.route_leg_pairs(r)
    nl = len(pairs)
    caps = route_leg_capacity(rid)
    if len(caps) != nl:
        caps = [[0.0, 0.0, 0.0] for _ in range(nl)]
    rem_cap = [list(c) for c in caps]
    months = [add_months(current_date(), k) for k in range(horizon_months(r["Owner"]))]
    sens = cfg("Demand", "PriceSensitivity")
    vcs = [D.variable_costs(m[0]) for m in months]
    hi_factor = min(pc["MaxFactor"], D.fare_cap_factor(months[0][0]))
    tcph = A.connections_cfg()["TimeCostPerHour"]
    ov = overflow_q()       # to-do 503

    # price of class c for a market with monthly capacity cap against the other offers; also the expected monthly load
    # extra: hours the trip takes beyond a nonstop; passengers weigh them at TimeCostPerHour of the reference fare
    # bid: value of the seats the ticket takes from passengers flying single legs (pair_bid_price), a cost
    def best_price(mps, c, cap, others, extra=0.0, bid=0.0, seats=0.0, nonstop=True):
        pref0 = mps[0]["Pref"][c]
        quads = [[o[0], o[1][c], o[2][c], o[3]] for o in others]
        other_groups = give_way(merge_groups(quads, r["Owner"], fr), seats)
        w_own = own_weight(quads, r["Owner"], fr)
        tc = tcph * extra
        k = caught(r["Owner"], fr, others)      # build 59: the travellers its departures carry

        spill = ov and nonstop

        def f(q):
            return sum((q - vcs[m][c] - bid) * own_load(k * mps[m]["A"][c], mps[m]["Pref"][c], sens,
                                                        [[q + tc * mps[m]["Pref"][c], cap, w_own]] + other_groups, spill)
                       for m in range(len(months)))
        p = maximize_1d(f, pc["MinFactor"] * pref0, hi_factor * pref0, pc["GridPoints"])
        if p is None and bid > 0:
            # no fare covers the seats' value to single-leg passengers: price at the top (not sold, see settle_round)
            p = hi_factor * pref0
        p = round_price(pref0 if p is None else p)
        return [p, own_load(k * mps[0]["A"][c], mps[0]["Pref"][c], sens, [[p + tc * pref0, cap, w_own]] + other_groups, spill)]

    ym = current_ym()
    thr = sorted(A.route_through_markets(r), key=lambda t: -DM.market_params(t[0], t[1], ym)["Pref"][1])
    thr_prices = {}
    for t in thr:
        o, d = t[0], t[1]
        legs = A.through_legs(t, nl)
        mps = [DM.market_params(o, d, m) for m in months]
        others = pair_offers(o, d, rid, -1) + rival_connections(o, d, r["Owner"])
        row = []
        for c in range(3):
            cap = min(rem_cap[L][c] for L in legs)
            if max(caps[L][c] for L in legs) <= 0 or cap <= 0:
                # nothing flying yet, or no seats left: reference fare
                row.append(round_price(mps[0]["Pref"][c]))
            else:
                res = best_price(mps, c, cap, others, t[4],
                                 path_bid_price(r["Owner"], [pairs[L][0] for L in legs] + [pairs[legs[-1]][1]])[c],
                                 min(caps[L][c] for L in legs), nonstop=False)
                for L in legs:
                    rem_cap[L][c] = max(0.0, rem_cap[L][c] - res[1])
                row.append(res[0])
        thr_prices[A.through_key(o, d)] = row
    leg_prices = []
    for L in range(nl):
        frm, to = pairs[L]
        others = pair_offers(frm, to, rid, L) + rival_connections(frm, to, r["Owner"])
        mps = [DM.market_params(frm, to, m) for m in months]
        row = []
        for c in range(3):
            if caps[L][c] <= 0:
                row.append(round_price(mps[0]["Pref"][c]))                 # nothing flying yet: reference fare
            elif rem_cap[L][c] <= 1e-6:
                row.append(round_price(hi_factor * mps[0]["Pref"][c]))     # seats all taken by through passengers
            else:
                row.append(best_price(mps, c, rem_cap[L][c], others, seats=caps[L][c])[0])
        leg_prices.append(row)
    return {"Prices": leg_prices, "ThroughPrices": thr_prices}


def compute_optimized_prices(rid):
    """optimizeRoutePrices[rid] of the Wolfram version: the optimized leg prices, without applying them"""
    return optimize_route_all(rid)["Prices"]


def apply_optimized_prices(rid):
    res = optimize_route_all(rid)
    A.store_prices(rid, res["Prices"], res["ThroughPrices"])
    clear_bid_prices()


# ---------- seat values ("bid prices") ----------
# A seat that a connecting or through passenger takes on a leg is a seat a passenger flying only that leg
# cannot buy. bid price of airline p's seats from a to b = what p expects one more such seat to earn from
# passengers flying just a -> b: the fare less handling, times the chance the seat would have been sold,
# min(1, expected demand at today's fares / seats). A ticket that rides several legs is sold only when its
# fare less handling is at least the sum of the bid prices of the legs it rides (simulation.settle_round),
# and the optimizer counts that sum as a cost when it prices through and connecting tickets.
_bid_cache = {"date": None, "rows": {}}


def clear_bid_prices():
    _bid_cache["date"] = None
    _bid_cache["rows"] = {}


def pair_bid_price(p, a, b):
    """[F, E, C] value of one of airline p's seats from a to b if sold to a passenger flying just a -> b"""
    today = tuple(current_date())
    if _bid_cache["date"] != today:
        _bid_cache["date"] = today
        _bid_cache["rows"] = {}
    key = p + "|" + a + "|" + b
    v = _bid_cache["rows"].get(key)
    if v is not None:
        return v
    if seat_value_rule() == "local":
        out = _bid_local(p, a, b)
        _bid_cache["rows"][key] = out
        return out
    out = [0.0, 0.0, 0.0]
    offers = [o for o in pair_offers(a, b, "", -1)]
    if any(o[0] == p for o in offers):
        ym = current_ym()
        mp = DM.market_params(a, b, ym)
        cf = D.fare_cap_factor(ym[0])
        vc = D.variable_costs(ym[0])
        sens = cfg("Demand", "PriceSensitivity")
        for c in range(3):
            # one group per airline: its seats, its seat-weighted fare (as charged) and its departures
            by_owner = {}
            for o in offers:
                g = by_owner.setdefault(o[0], [0.0, 0.0, 0.0])
                g[0] += o[2][c]
                g[1] += o[2][c] * min(float(o[1][c]), cf * mp["Pref"][c])
                g[2] += o[3]
            own = by_owner[p]
            if own[0] <= 0:
                continue
            fare = own[1] / own[0]
            owners = list(by_owner)
            # demand for p's seats if it had unlimited seats, everyone else as they are
            groups = [[by_owner[w][1] / by_owner[w][0] if by_owner[w][0] > 0 else fare,
                       1e12 if w == p else by_owner[w][0],
                       DM.frequency_weight(by_owner[w][2], by_owner[w][2])] for w in owners]
            k = caught(p, 0.0, offers)      # build 59: the travellers p's departures carry
            dem = DM.share_travellers(k * mp["A"][c], mp["Pref"][c], sens, groups)[owners.index(p)]
            out[c] = max(0.0, fare - vc[c]) * min(1.0, dem / own[0])
    _bid_cache["rows"][key] = out
    return out


def seat_value_rule():
    """to-do 500 (Richard 30 Nov 2026, goal-test round 246): how a seat's value is worked out. "local" (new games and
    old saves alike): the airline's own legs a -> b at their fares and seats, against the other offers, as a route estimate
    counts the passengers flying just a -> b; "average" (every build before 101): the seat-weighted fare of all its offers
    on the pair, through tickets of other routes included, with unlimited seats. Under "average" seat values on big networks
    came out near nothing (Philadelphia-Chicago economy: $28, against local fares over $300), so cheap connecting trips took
    the seats first (Connections "SeatValueRule")"""
    v = A.connections_cfg().get("SeatValueRule", "local")
    return v if v in ("local", "average") else "local"


def _bid_local(p, a, b):
    """to-do 500: [F, E, C] value of one of airline p's seats a -> b: its legs a -> b (not its through tickets on other
    routes) at their fares and seats, against the other offers with Other Airlines giving way as in a route estimate, and
    the travellers its departures catch: (fare - handling) x the share of its seats those passengers would fill"""
    idx = route_index()
    own = [(rid, L) for rid, L in idx["Pairs"].get(a + "|" + b, []) if rid in S.routes and S.routes[rid]["Owner"] == p]
    out = [0.0, 0.0, 0.0]
    if not own:
        return out
    ym = current_ym()
    mp = DM.market_params(a, b, ym)
    cf = D.fare_cap_factor(ym[0])
    vc = D.variable_costs(ym[0])
    sens = cfg("Demand", "PriceSensitivity")
    ov = overflow_q()       # to-do 503
    others = [o for o in pair_offers(a, b, "", -1) if o[0] != p] + rival_connections(a, b, p)
    f_own = sum(route_frequency(rid) for rid, _L in own)
    k = caught(p, f_own, others)
    for c in range(3):
        seats = sum(idx["Capacity"][rid][L][c] for rid, L in own)
        if seats <= 0:
            continue
        fare = sum(idx["Capacity"][rid][L][c] * min(float(S.routes[rid]["Prices"][L][c]), cf * mp["Pref"][c])
                   for rid, L in own) / seats
        quads = [[o[0], o[1][c], o[2][c], o[3]] for o in others]
        groups = give_way(merge_groups(quads, p, f_own), seats)
        w = own_weight(quads, p, f_own)
        dem = own_load(k * mp["A"][c], mp["Pref"][c], sens, [[fare, seats, w]] + groups, ov)
        out[c] = max(0.0, fare - vc[c]) * min(1.0, dem / seats)
    return out


def path_bid_price(p, path):
    """sum of the bid prices of the legs along path (a list of airports)"""
    tot = [0.0, 0.0, 0.0]
    for i in range(len(path) - 1):
        b = pair_bid_price(p, path[i], path[i + 1])
        tot = [tot[c] + b[c] for c in range(3)]
    return tot


def optimize_all_routes(p):
    for r in A.routes_of(p):
        apply_optimized_prices(r["Id"])
    optimize_connection_prices(p)


def own_pair_frequency(p, a, b):
    """departures per month on which airline p carries passengers from a to b (legs and through itineraries)"""
    idx = route_index()
    key = p + "|" + a + "|" + b
    v = _pair_freq_cache.get(key)
    if v is not None:
        return v
    tot = 0.0
    for e in idx["Pairs"].get(a + "|" + b, []) + idx["Through"].get(A.through_key(a, b), []):
        rid = e[0]
        if rid in S.routes and S.routes[rid]["Owner"] == p:
            tot += route_frequency(rid)
    _pair_freq_cache[key] = tot
    return tot


def conn_frequency(p, o, d):
    """departures per month on which airline p sells connecting tickets from o to d: over its hubs, the
    smaller of its frequencies o-h and h-d"""
    key = "C|" + p + "|" + o + "|" + d
    v = _pair_freq_cache.get(key)
    if v is not None:
        return v
    hubs = []
    for oh, lst in A.airline_connections(p).items():
        o2, h = oh.split("|")
        if o2 == o and any(x[0] == d for x in lst) and h not in hubs:
            hubs.append(h)
    v = 0.0 + sum(min(own_pair_frequency(p, o, h), own_pair_frequency(p, h, d)) for h in hubs)
    _pair_freq_cache[key] = v
    return v


def market_frequency(p, o, d):
    """all departures per month on which airline p carries passengers from o to d (frequency in passenger choice)"""
    return own_pair_frequency(p, o, d) + (conn_frequency(p, o, d) if A.change_planes_q() else 0.0)


def own_pair_capacity(p, a, b):
    """monthly seats [F, E, C] airline p offers from a to b (its legs and through itineraries)"""
    tot = [0.0, 0.0, 0.0]
    for o in pair_offers(a, b, "", -1):
        if o[0] == p:
            for c in range(3):
                tot[c] += o[2][c]
    return tot


def optimize_connection_prices(p, rid=None):
    """Connecting fares of airline p: for each origin-destination pair, the price that maximises expected
    (price - handling) * passengers over the next horizon_months(p) months, with capacity the sum over hubs of
    the smaller of the seats on the first leg and the seats onward from the hub, against every other offer
    on the pair (the airline's own nonstop and through tickets included). The seats are shared with the
    legs' own passengers, so this is an upper bound; it matters only when connections are scarce.
    With rid (a route just optimized by an OptimizeRoute order), only the markets that route touches are
    re-priced: those with a hub h where the route sells o -> h or h -> d (a leg or a through itinerary), or
    where it sells o -> d itself. Without rid (optimize_all_routes), every market is re-priced."""
    with frozen_index():
        _optimize_connection_prices(p, rid)


def markets_using_route(mk, rid):
    """the entries of mk (connection_markets) that route rid touches; see optimize_connection_prices"""
    r = S.routes.get(rid)
    if r is None:
        return []
    pairs = {tuple(x) for x in A.route_leg_pairs(r)} | {(t[0], t[1]) for t in A.route_through_markets(r)}
    return [m for m in mk if (m[0], m[1]) in pairs or any((m[0], h) in pairs or (h, m[1]) in pairs for h in m[2])]


# Results of the connecting-fare search for one market, keyed on every input of that search (date, horizon,
# capacity, frequency, extra hours and all competing offers). An OptimizeRoute re-optimizes the airline's
# connecting fares that use the route, as in the Wolfram version; markets whose inputs did not change since the last
# call of the same day reuse the result, which is identical. Port addition for speed.
_conn_memo = {"date": None, "rows": {}}


def _optimize_connection_prices(p, rid=None):
    if p not in S.players:
        return
    mk = A.connection_markets(p)
    if rid is not None:
        mk = markets_using_route(mk, rid)
    if not mk:
        return
    pc = cfg("Pricing")
    months = [add_months(current_date(), k) for k in range(horizon_months(p))]
    sens = cfg("Demand", "PriceSensitivity")
    vcs = [D.variable_costs(m[0]) for m in months]
    hi_factor = min(pc["MaxFactor"], D.fare_cap_factor(months[0][0]))
    tcph = A.connections_cfg()["TimeCostPerHour"]
    res = {}
    today = (tuple(current_date()), id(S.config))
    if _conn_memo["date"] != today:
        _conn_memo["date"] = today
        _conn_memo["rows"] = {}
    memo = _conn_memo["rows"]
    for m in mk:
        o, d = m[0], m[1]
        fc = conn_frequency(p, o, d)
        cap = [0.0, 0.0, 0.0]
        for h in m[2]:
            c1 = own_pair_capacity(p, o, h)
            c2 = own_pair_capacity(p, h, d)
            for c in range(3):
                cap[c] += min(c1[c], c2[c])
        others = pair_offers(o, d, "", -1)
        bkey = tuple(tuple(path_bid_price(p, [o, h, d])) for h in m[2])
        mkey = (p, o, d, len(months), tuple(cap), fc, m[3], bkey,
                tuple((x[0], tuple(x[1]), tuple(x[2]), x[3]) for x in others))
        if mkey in memo:
            res[A.through_key(o, d)] = list(memo[mkey])
            continue
        mps = [DM.market_params(o, d, x) for x in months]
        kc = caught(p, fc, others)          # build 59: the travellers its connections carry
        # value of the seats the connection takes from single-leg passengers, via the cheapest hub
        bids = [min(path_bid_price(p, [o, h, d])[c] for h in m[2]) for c in range(3)]
        row = []
        for c in range(3):
            pref0 = mps[0]["Pref"][c]
            my_cap = cap[c]
            bid = bids[c]
            tc = tcph * m[3]
            other_groups = merge_groups([[x[0], x[1][c], x[2][c], x[3]] for x in others], p, fc)
            w_own = own_weight([[x[0], 0, 0, x[3]] for x in others], p, fc)
            if my_cap <= 0:
                row.append(round_price(pref0))
                continue

            def f(q, c=c, my_cap=my_cap, tc=tc, other_groups=other_groups, w_own=w_own, bid=bid):
                return sum((q - vcs[mm][c] - bid) * DM.share_travellers(kc * mps[mm]["A"][c], mps[mm]["Pref"][c], sens,
                                                              [[q + tc * mps[mm]["Pref"][c], my_cap, w_own]] + other_groups)[0]
                           for mm in range(len(months)))
            best = maximize_1d(f, pc["MinFactor"] * pref0, hi_factor * pref0, pc["GridPoints"])
            if best is None and bid > 0:
                best = hi_factor * pref0      # not worth selling: top of the range (and refused in settle_round)
            row.append(round_price(pref0 if best is None else best))
        memo[mkey] = list(row)
        res[A.through_key(o, d)] = row
    A.store_connection_prices(p, res)
    clear_bid_prices()


def price_comparison(rid):
    """spec 3-i: compare with every route of any airline that shares a city pair (either direction)"""
    r = S.routes[rid]
    rows = []
    for pair in A.route_leg_pairs(r):
        for rid2, r2 in S.routes.items():
            for L2, p2 in enumerate(A.route_leg_pairs(r2)):
                if sorted(p2) == sorted(pair):
                    rows.append({"Leg": "-".join(pair), "Flight": "-".join(p2), "Airline": player_name(r2["Owner"]),
                                 "Route": rid2, "First": r2["Prices"][L2][0], "Economy": r2["Prices"][L2][1],
                                 "Cargo": r2["Prices"][L2][2]})
        ref = [round_price(x) for x in DM.reference_fares(*pair)]
        rows.append({"Leg": "-".join(pair), "Flight": "-".join(pair), "Airline": "(reference fare)", "Route": "-",
                     "First": ref[0], "Economy": ref[1], "Cargo": ref[2]})
    return rows


# ---------- projected monthly profit of a route (build 34, to-do 33) ----------
# The same demand model as the optimizer, at the route's current fares, this month: through markets first, then the
# legs with the seats left, each class against the other airlines' offers (their fares and flights as they are now).
# Revenue less handling, less flying cost and departure fees at the route's schedule, less ownership of its aircraft.
# Connecting tickets (a change of plane onto another route) are counted from build 56 when the game's switch is on (see
# _add_connecting below). n aircraft of type typ may be asked for,
# to see what more or fewer aircraft would earn; by default the aircraft on the route now.
def _route_seats_type(r):
    acs = [a for a in S.aircraft.values() if a["Route"] == r["Id"]]
    if acs:
        typ = acs[0]["Type"]
        same = [a for a in acs if a["Type"] == typ]
        seats = [sum(a["Seats"][c] for a in same) / len(same) for c in range(3)]
        return typ, seats, len(acs)
    typ = A.nominal_type(r)
    return typ, D.seats_from_split(typ, S.players[r["Owner"]]["DefaultSplit"]), 0


def project_route(rid, n=None, typ=None, split=None):
    """{"Aircraft", "Revenue", "Flying", "Fees", "Ownership", "Profit"}: projected monthly figures of route rid.
    typ (build 36): figures for aircraft of that type (in the owner's default layout) instead of the ones on the route;
    split (build 65b, to-do 212): a cabin layout [first, economy, cargo] in percent of the units, as DefaultSplit, instead
    of the owner's default layout (or, without typ, instead of the seats of the aircraft on the route, keeping their number)"""
    return _project(S.routes[rid], n, typ, split=split)


def project_new_route(p, a, b, typ, n=1, others=0):
    """build 37 (to-do 66): projected monthly figures of a two-airport repeating route a-b that airline p does not fly
    yet, with n aircraft of type typ (default layout), the way the Route outlook projects a route it flies. Its fares are
    the ones the computer airlines' estimate picks for one aircraft when `others` aircraft already serve the pair
    (the reference fare plus handling, or higher where the aircraft would be overfull), as a new route is optimized
    before it flies"""
    return project_new_stops(p, [a, b], typ, n, {pair_key(a, b): others})


def pair_key(a, b):
    return "-".join(sorted([a, b]))


def project_new_stops(p, stops, typ, n=1, others=None, split=None):
    """build 39 (to-do 49): the same for any repeating route through `stops` that airline p does not fly yet (a line
    A-X-B is the route A-X-B-X); `others` = {pair key: aircraft already serving that pair}. Through tickets are priced at
    the reference fare, as a new route's are until it is optimized. split (build 71, to-do 233): a cabin layout
    [first, economy, cargo] in percent of the units instead of the airline's default layout (its fares set for those seats)"""
    r = {"Id": "_new", "Owner": p, "Name": "_new", "Type": "Periodic", "Airports": list(stops), "ThroughPrices": {}, "Spacing": True}
    return estimate_fares(r, typ, n, others or {}, split=split)[1]


# to-do 428 (Richard 19 Nov 2026, "Every estimate should get it"): an estimate tries these fares, as multiples of each
# market's reference fare, beside the fares set from its own seats (demand_fares), and keeps the most profitable. In 1960 a
# single Viscount on New York-Chicago was priced at the cap (1.5x, $69.83) because the market's demand dwarfs one aircraft's
# seats, while Other Airlines flew the pair 568 times per month at $46.55: it carried 28 passengers per month and lost $238,917;
# at 0.9x it was nearly full and made $109,015
FARE_TRIES = (0.8, 0.9, 1.0, 1.15, 1.3)
# build 75u (speed, Richard 20 Nov 2026): Flow mode settling a month at a time (the faster way to play) tries two fares; in
# goal tests from 1946 that made 1946-1952 a third faster with net worth within a few percent
FARE_TRIES_MONTHLY = (0.9, 1.15)


def fare_tries():
    """the multiples of the reference fare an estimate tries (FARE_TRIES; FARE_TRIES_MONTHLY in Flow mode by the month)"""
    from .flow import mode as FM
    return FARE_TRIES_MONTHLY if FM.on_q() and FM.period_kind() == "month" else FARE_TRIES


def estimate_fares(r, typ, n, others, split=None):
    """to-do 428: (prices, projection) for route r (its Id, Owner and stops; prices left as they are on r) with n aircraft of
    type typ: the fares set from its seats (demand_fares) or a multiple of each market's reference fare (fare_tries(), within
    the fare cap), whichever the estimate (_project) values highest. The projection has "Fares" (the prices) and "FareFactor"
    (the multiple, or None for the fares set from seats)"""
    seats = D.seats_from_split(typ, split if split is not None else S.players[r["Owner"]]["DefaultSplit"])
    yr, ym = current_year(), current_ym()
    vc = D.variable_costs(yr)
    cap_f = D.fare_cap_factor(yr)
    mps = [DM.market_params(a, b, ym) for a, b in A.route_leg_pairs(r)]
    cands = [(None, demand_fares(r, typ, seats, n, others))]
    for m in fare_tries():
        if m <= cap_f:
            cands.append((m, [[max(mp["Pref"][c] * m, vc[c]) for c in range(3)] for mp in mps]))
    best = None
    for m, prices in cands:
        pr = _project(dict(r, Prices=prices), n, typ, split=split)
        if best is None or pr["Profit"] > best[2]["Profit"] + 1e-6:
            best = (m, prices, pr)
    m, prices, pr = best
    pr["Fares"], pr["FareFactor"] = prices, m
    return prices, pr


def demand_fares(r, typ, seats, n, others):
    """r: the route (its stops and owner); typ: aircraft type; seats: [first, economy, cargo] seats of one aircraft;
    n: number of aircraft; others: {pair key: aircraft of other routes on that pair}. The fares a new route's estimate sets on each leg of route r for n aircraft of type typ with `seats` [F, E, C]
    each, when `others` = {pair key: aircraft already serving that pair}: the reference fare plus handling, or higher where
    the aircraft would be overfull (pref x log(demand / seats)), at most the fare cap (Try a route, project_new_stops)"""
    yr, ym = current_year(), current_ym()
    vc = D.variable_costs(yr)
    cap_f = D.fare_cap_factor(yr)
    cyc = leg_frequency(r, typ)
    prices = []
    for frm, to in A.route_leg_pairs(r):
        mp = DM.market_params(frm, to, ym)
        oth = others.get(pair_key(frm, to), 0)
        k = DM.caught_fraction(cyc * n)     # build 59: the travellers its departures carry
        leg = []
        for c in range(3):
            dem, pref, cap = k * mp["A"][c] / (1.0 + oth), mp["Pref"][c], cyc * seats[c]
            leg.append(min(max(pref + vc[c], pref * xlog(dem / cap)), cap_f * pref) if cap > 0 and dem > 0 else pref)
        prices.append(leg)
    return prices


def _pairs_but(rid):
    """aircraft of every airline on each city pair (ai.ai_pair_counts), less route rid's own"""
    c = {}
    for ac in S.aircraft.values():
        if ac["Route"] and ac["Route"] in S.routes and ac["Route"] != rid:
            for k in sorted({pair_key(*pr) for pr in A.route_leg_pairs(S.routes[ac["Route"]])}):
                c[k] = c.get(k, 0) + 1
    return c


def project_route_priced(rid, n, typ, others=None):
    """n: number of aircraft; others: {pair key: aircraft of other routes on that pair}, None to count them now. to-do 262 (Richard 13 Nov 2026): route rid with n aircraft of type typ (the owner's default layout), its fares set for
    those seats as Try a route sets a new route's (demand_fares; through tickets at reference fares), the route's own
    aircraft left out of the competition. A route with no aircraft keeps reference fares, since the monthly optimization
    has no seats to price, so its plain projection (project_route) undervalues the aircraft it is tried with"""
    r = dict(S.routes[rid])
    r["ThroughPrices"] = {}
    return estimate_fares(r, typ, n, _pairs_but(rid) if others is None else others)[1]     # to-do 428: the best of several fares


def project_route_optimized(rid):
    """to-do 262: route rid with the aircraft on it now at the fares Optimize prices would set today (optimize_route_all),
    beside project_route at its fares now"""
    o = optimize_route_all(rid)
    r = dict(S.routes[rid])
    r["Prices"], r["ThroughPrices"] = o["Prices"], dict(r.get("ThroughPrices") or {}, **o["ThroughPrices"])
    return _project(r)


def best_count_priced(rid, typ, max_n=40):
    """to-do 262 (Richard 13 Nov 2026): (n, profit) for the number of aircraft of type typ on route rid that gives the
    greatest projected monthly profit, each count priced as Try a route prices it (project_route_priced), or (build 74r)
    on a route flown by aircraft of type typ at its fares now when those do better: aircraft are added one at a time while
    one more adds profit, as Try a route does. The profit may be below zero (no number pays)"""
    oth = _pairs_but(rid)
    # build 74r (naive bot E2, 14 Nov 2026): a route with aircraft has fares the monthly optimization set; where they do
    # better than Try a route's (Frankfurt-London: a full DC-3 at $66 where Try a route set $50), a count is priced at them,
    # so the Route outlook no longer says no number earns a profit beside a route projected at $19.7K per month
    now = typ == _route_seats_type(S.routes[rid])[0] and any(a["Route"] == rid for a in S.aircraft.values())
    best, n = None, 0
    while n < max_n:
        n += 1
        v = project_route_priced(rid, n, typ, oth)["Profit"]
        if now:
            v = max(v, project_route(rid, n)["Profit"])
        if best is not None and v <= best[1]:
            break
        best = (n, v)
    return best


def connecting_in_estimates_q():
    """build 56 (to-do 55c, Richard): route projections count the connecting passengers a route would carry (Game page
    switch Connections.InEstimates: on for new games; a game saved before build 56 has it off and plays as before)"""
    return A.change_planes_q() and A.connections_cfg().get("InEstimates") is True


def set_connecting_in_estimates(on):
    """build 56 (to-do 55c): the Game page switch"""
    c = dict(S.config.get("Connections", {}))
    c["InEstimates"] = bool(on)
    S.config["Connections"] = c
    _pair_freq_cache.clear()
    return ("Connecting passengers in route estimates: %s." % (
        "on: the Route outlook, Try a route, Routes considered and the policy's projections count the passengers who would "
        "change plane to or from the airline's other routes" if on else "off: route estimates count only passengers who stay on board, as up to build 55"))


def _project(r, n=None, typ=None, connecting=True, split=None):
    out, rem, fr, typ = _project_core(r, n, typ, split)
    out["Connecting"] = 0.0
    out["ConnectingRevenue"] = 0.0
    out["ConnectingOwnShare"] = 0.0
    if connecting and fr > 0 and connecting_in_estimates_q() and r.get("Type") == "Periodic":
        _add_connecting(r, typ, fr, rem, out)
    return out


def _route_mix(r):
    """to-do 297 (naive-bot B4-1): {type: (count, average seats [F, E, C])} of the aircraft on route r when they are of more
    than one type, else None"""
    by = {}
    for a in S.aircraft.values():
        if a["Route"] == r["Id"]:
            by.setdefault(a["Type"], []).append(a)
    if len(by) < 2:
        return None
    return {t: (len(v), [sum(a["Seats"][c] for a in v) / len(v) for c in range(3)]) for t, v in by.items()}


def _project_core(r, n=None, typ=None, split=None):
    rid = r["Id"]
    mix = None
    if typ is None:
        typ, seats, n_now = _route_seats_type(r)
        if split is not None:
            seats = D.seats_from_split(typ, split)       # build 65b (to-do 212)
        elif n_now and (n is None or n == n_now):
            mix = _route_mix(r)      # to-do 297: a mixed fleet counts each aircraft's own type, not the first one's
    else:
        seats, n_now = D.seats_from_split(typ, split if split is not None else S.players[r["Owner"]]["DefaultSplit"]), 0
    n = n_now if n is None else n
    out = {"Aircraft": n, "Revenue": 0.0, "Flying": 0.0, "Fees": 0.0, "Ownership": 0.0, "Mail": 0.0, "Profit": 0.0, "Passengers": 0.0}
    if n <= 0:
        return out, [], 0.0, typ
    yr = current_year()
    pairs = A.route_leg_pairs(r)
    nl = len(pairs)
    f1 = leg_frequency(r, typ)
    fr = n * f1
    sh = timetable_share(r, fr)
    fr *= sh     # build 59: the timetable cap (Departures per week)
    if mix:
        fl = {t: leg_frequency(r, t) for t in mix}
        fr0 = sum(k * fl[t] for t, (k, _s) in mix.items())
        sh = timetable_share(r, fr0)
        fr = fr0 * sh
        seats = [sum(k * fl[t] * s_[c] for t, (k, s_) in mix.items()) / fr0 for c in range(3)] if fr0 > 0 else [0.0] * 3
    caps = [[fr * seats[c] for c in range(3)] for _ in range(nl)]
    rem = [list(x) for x in caps]
    ym = current_ym()
    vc = D.variable_costs(yr)
    net = network_load(rid) if rid in S.routes and network_in_estimates_q() else None
    ov = overflow_q()       # to-do 503
    sens = cfg("Demand", "PriceSensitivity")
    tcph = A.connections_cfg()["TimeCostPerHour"]
    rev = 0.0
    pax = 0.0    # build 45 (to-do 99): passengers (first and economy) a month, for Replace's right-sizing
    if net:
        # to-do 496 (round 246): the seats the airline's connecting passengers took on each leg last month are theirs again,
        # with what they paid for that leg; the passengers of this route's own markets have the seats left
        for L in range(nl):
            for c in range(3):
                q = min(rem[L][c], net[0][L][c])
                if q > 0:
                    rem[L][c] -= q
                    rev += net[1][L][c] * q / net[0][L][c] - vc[c] * q
                    pax += q if c < 2 else 0.0

    def sold(mp, c, price, cap, others, extra=0.0, seats=0.0, nonstop=True):
        quads = [[o[0], o[1][c], o[2][c], o[3]] for o in others]
        groups = give_way(merge_groups(quads, r["Owner"], fr), seats)
        w = own_weight(quads, r["Owner"], fr)
        k = caught(r["Owner"], fr, others)     # build 59: the travellers its departures carry (they wait for the next one)
        return own_load(k * mp["A"][c], mp["Pref"][c], sens, [[price + tcph * extra * mp["Pref"][c], cap, w]] + groups,
                        ov and nonstop)

    with frozen_index():
        thr = sorted(A.route_through_markets(r), key=lambda t: -DM.market_params(t[0], t[1], ym)["Pref"][1])
        for t in thr:
            legs = A.through_legs(t, nl)
            mp = DM.market_params(t[0], t[1], ym)
            others = pair_offers(t[0], t[1], rid, -1) + rival_connections(t[0], t[1], r["Owner"])
            tp = A.through_price(r, t[0], t[1])
            for c in range(3):
                cap = min(rem[L][c] for L in legs)
                if cap > 0:
                    q = min(cap, sold(mp, c, tp[c], cap, others, t[4], min(caps[L][c] for L in legs),
                                      nonstop=False))
                    rev += (tp[c] - vc[c]) * q
                    pax += q if c < 2 else 0.0
                    for L in legs:
                        rem[L][c] = max(0.0, rem[L][c] - q)
        for L in range(nl):
            frm, to = pairs[L]
            mp = DM.market_params(frm, to, ym)
            others = pair_offers(frm, to, rid, L) + rival_connections(frm, to, r["Owner"])
            for c in range(3):
                if rem[L][c] > 0:
                    price = r["Prices"][L][c]
                    q = min(rem[L][c], sold(mp, c, price, rem[L][c], others, seats=caps[L][c]))
                    rev += (price - vc[c]) * q
                    pax += q if c < 2 else 0.0
                    rem[L][c] -= q          # build 56: the seats left are what connecting passengers may use
    blk = [D.block_hours(typ, distance(*pr)) for pr in pairs]
    out["Revenue"] = rev
    if mix:
        dist = [distance(*pr) for pr in pairs]
        out["Flying"] = sh * sum(k * fl[t] * sum(D.block_hours(t, d) for d in dist) * D.hourly_cost(t, yr)
                                 for t, (k, _s) in mix.items())
        out["Fees"] = sh * sum(k * fl[t] * nl * D.departure_cost(t, yr) for t, (k, _s) in mix.items())
        out["Ownership"] = cfg("Aircraft", "MonthlyFixedCostFraction") * sum(k * D.aircraft_price(t) for t, (k, _s) in mix.items())
    else:
        out["Flying"] = fr * sum(blk) * D.hourly_cost(typ, yr)
        out["Fees"] = fr * nl * D.departure_cost(typ, yr)
        out["Ownership"] = n * cfg("Aircraft", "MonthlyFixedCostFraction") * D.aircraft_price(typ)
    out["Mail"] = D.mail_pay(fr * sum(distance(*pr) for pr in pairs), yr)     # to-do 469: air mail pay
    out["Profit"] = rev + out["Mail"] - out["Flying"] - out["Fees"] - out["Ownership"]
    out["Passengers"] = pax
    return out, rem, fr, typ


# ---------- build 56 (to-do 55c, Richard): connecting passengers in route projections ----------
# A route's projection also counts the passengers who would change plane between it and the airline's other routes at a
# shared stop (one change of plane, the game's own rules: MaxLegs, MaxCircuity, the wait for the onward flight and
# MaxJourneyHours). They fill only seats left empty after the route's own passengers (through and local), and on the
# other route only seats its own projection leaves empty, so they never push out a passenger who would fly anyway. They
# buy at the airline's connecting fare against every other offer on their trip (time lost changing plane counted as for
# any connecting ticket). The route is credited with the whole fare less handling, since both flights fill seats that
# would otherwise fly empty: that is what the route adds to the airline ("ConnectingOwnShare" is its own share by miles,
# used where routes are added up). Only markets the route opens count: not a market the airline already sells without it
# (a nonstop or through flight of another of its routes, or a connection between two of its other routes), so the figure
# is what the route adds. For each origin-destination pair the quickest way through the route counts.
def _free_seats(rid):
    """seats [F, E, C] a month left empty on each leg of route rid by its own projection (aircraft on it now), cached until
    routes or aircraft change and, by the game's EmptySeatsMemory setting, no longer than the month or the day (to-do 457)"""
    key = "FREE|" + rid
    v = _pair_freq_cache.get(key)
    if v is None:
        r = S.routes.get(rid)
        v = []
        if r is not None and r["Type"] == "Periodic":
            v = _project_core(r)[1]
        _pair_freq_cache[key] = v
    return v


def _conn_tables(p):
    """airline p's periodic routes with aircraft, as pieces of connecting trips: inbound[h] = [(o, rid, leg, miles, type,
    departures per month)], the legs arriving at h; onward[h] = [(d, rid, [legs], [miles], hours, departures per month)], the
    journeys on one aircraft leaving h (cached until routes or aircraft change)"""
    key = "CX|" + p
    v = _pair_freq_cache.get(key)
    if v is not None:
        return v
    inbound, onward = {}, {}
    idx = route_index()
    for r in A.routes_of(p):
        if r["Type"] != "Periodic":
            continue
        acs = idx["ByRoute"].get(r["Id"], [])
        if not acs:
            continue
        t = acs[0]["Type"]
        f = len(acs) * leg_frequency(r, t)
        s = r["Airports"]
        nl = len(A.route_leg_pairs(r))
        for k, (a, b) in enumerate(A.route_leg_pairs(r)):
            inbound.setdefault(b, []).append((a, r["Id"], k, distance(a, b), t, f))
            for m in A.route_markets_from(r, k, t):
                legs = [(k + i) % nl for i in range(m[1])]
                onward.setdefault(s[k], []).append((m[0], r["Id"], legs, list(m[2]), A.journey_hours(t, m[2]), f))
    # the markets the airline sells by connections now, each with the two routes it uses
    pairs = {}
    mxl = A.connections_cfg()["MaxLegs"]
    for h, ins in inbound.items():
        for o, rid1, L1, m1, t1, f1 in ins:
            for d, rid2, legs2, miles2, h2, f2 in onward.get(h, []):
                if rid1 != rid2 and d != o and 1 + len(legs2) <= mxl and A.circuity_ok(o, d, m1 + sum(miles2)):
                    pairs.setdefault((o, d), set()).add((rid1, rid2))
    v = (inbound, onward, pairs)
    _pair_freq_cache[key] = v
    return v


# ---------- to-do 496 (Richard 30 Nov 2026, goal-test round 246): connecting passengers already on a route ----------
# On a big network most seats carry connecting trips (in Computer 3's 1990 network 70% of boardings), each leg paid a mileage
# share of one fare for the whole trip: Chicago-Toronto economy was posted at $669 and took in $36 per passenger. An estimate
# that filled those seats with the route's own passengers at its posted fares put big airlines' profits at 1.5 to 2 times
# what they made. A route that has flown keeps, in its estimates, the seats and revenue its legs had last month from trips
# other than its own markets (its legs and through tickets): connecting passengers boarding here and those changing planes
# onto it. With them, estimates of Richard's 1990 game came to 0.94 to 1.13 of the month as flown.
_net_cache = {"key": None, "rows": {}}


# to-do 499 (Richard 30 Nov 2026, round 246): the other airlines' connecting tickets on a pair are offers an estimate meets
# too. Computer 2's New York routes were estimated at 4 times their profit while the big airlines sold the same pairs through
# their hubs. Each is an offer at its fare (plus the cost of the change of plane's hours) with the seats it sold last month
# over CONN_ROOM (room to sell more), so an airline that sold none there is not counted
CONN_ROOM = 1.25
CONN_EXTRA_HOURS = 3.0


def rival_connections(o, d, p):
    """to-do 499: [[owner, prices, seats per month, departures per month], ...] the connecting tickets o -> d of airlines
    other than p, as pair_offers rows, from last month's sales (Connections "RivalsInEstimates", on by default)"""
    if A.connections_cfg().get("RivalsInEstimates", True) is False or not A.change_planes_q():
        return []
    mi = current_month_index() - 1
    if _net_cache.get("ckey") != (mi, id(S.economy)):
        _net_cache["ckey"], _net_cache["conn"] = (mi, id(S.economy)), _connection_sales(mi)
    out = []
    for q, (sold, rids) in (_net_cache["conn"].get((o, d)) or {}).items():
        # departures taken now, not when the month's table was made: a rival's route changed later in the month is seen,
        # and a game saved and loaded mid-month estimates as the unbroken game does
        deps = max([route_frequency(r) for r in rids if r in S.routes] or [0.0])
        if q == p or q not in S.players or S.players[q].get("Bankrupt") or deps <= 0:
            continue
        tc = time_cost(o, d, CONN_EXTRA_HOURS)
        price = A.connection_price(q, o, d)
        out.append([q, [price[c] + tc[c] for c in range(3)], [x * CONN_ROOM for x in sold], deps])
    return out


def _connection_sales(mi):
    """{(o, d): {airline: ([F, E, C] connecting passengers it carried o -> d in month mi, the routes they boarded)}}"""
    dem = (S.economy.get("Demand") or {}).get(str(mi)) or {}
    out = {}
    for k, row in dem.items():
        s_ = k.split("|")
        if len(s_) < 5 or not s_[4].startswith("C"):
            continue
        x = out.setdefault((s_[2], s_[3]), {}).setdefault(s_[0], [[0.0] * 3, []])
        for c in range(3):
            x[0][c] += row[3 + c]
        if s_[1] not in x[1]:
            x[1].append(s_[1])
    return {k: {q: (v[0], v[1]) for q, v in d.items() if sum(v[0]) > 0} for k, d in out.items()}


def network_in_estimates_q():
    """to-do 496: route estimates keep the seats connecting passengers took on the route last month (Connections
    "NetworkInEstimates", on unless a game's settings turn it off)"""
    return A.connections_cfg().get("NetworkInEstimates", True) is not False


def network_load(rid):
    """to-do 496: ([leg][class] passengers, [leg][class] revenue) that route rid's legs carried last month for trips other
    than its own markets, or None when it has no such month"""
    mi = current_month_index() - 1
    if _net_cache["key"] != (mi, id(S.stats)):
        _net_cache["key"], _net_cache["rows"] = (mi, id(S.stats)), _network_rows(mi)
    r = S.routes.get(rid)
    rows = _net_cache["rows"].get(rid)
    if r is None or rows is None:
        return None
    from .util import month_index
    if mi <= month_index(S.config.get("StartDate") or [1946, 1, 1]):
        # the game's first month: every aircraft started at its route's first stop, so its trips are not a usual month's
        # (round 247: a game started from a position was estimated at 0.28 of its second month)
        return None
    load, own = rows
    if own is None:
        return None
    pairs = A.route_leg_pairs(r)
    nl = len(pairs)
    miles = [distance(*pr) for pr in pairs]
    mine = {}
    for (frm, dest, kind), flew in own.items():
        if kind == "":
            L = next((i for i, pr in enumerate(pairs) if pr[0] == frm and pr[1] == dest), None)
            if L is not None:
                x = mine.setdefault((frm, dest), [0.0] * 6)
                for c in range(3):
                    x[c] += flew[c]
                    x[3 + c] += flew[c] * r["Prices"][L][c]
        else:
            t = next((t for t in A.route_through_markets(r) if t[0] == frm and t[1] == dest), None)
            if t is None:
                continue
            legs = A.through_legs(t, nl)
            tp = A.through_price(r, frm, dest)
            tm = sum(miles[L] for L in legs) or 1.0
            for L in legs:
                x = mine.setdefault(tuple(pairs[L]), [0.0] * 6)
                for c in range(3):
                    x[c] += flew[c]
                    x[3 + c] += flew[c] * tp[c] * miles[L] / tm
    n_by = {}
    for pr in pairs:
        n_by[tuple(pr)] = n_by.get(tuple(pr), 0) + 1
    ld = [[0.0] * 3 for _ in range(nl)]
    rv = [[0.0] * 3 for _ in range(nl)]
    for L, pr in enumerate(pairs):
        tot = load.get(tuple(pr), [0.0] * 6)
        m = mine.get(tuple(pr), [0.0] * 6)
        for c in range(3):
            q = max(0.0, tot[c] - m[c])
            ld[L][c] = q / n_by[tuple(pr)]
            # what they paid: the leg's revenue less its own passengers' (never more than the leg's average fare allows)
            avg = tot[3 + c] / tot[c] if tot[c] > 0 else 0.0
            rv[L][c] = min(max(0.0, tot[3 + c] - m[3 + c]), avg * q) / n_by[tuple(pr)]
    return ld, rv


def _network_rows(mi):
    """{route: ({(from, to): [load F/E/C, revenue F/E/C]}, {(from, dest, kind): flew F/E/C})} for month mi: each route's
    legs as flown (statistics) and the trips of its own markets (the demand table: kind "" its legs, "T" through tickets)"""
    from .util import pad_stat
    st = S.stats.get(str(mi))
    dem = (S.economy.get("Demand") or {}).get(str(mi))
    out = {}
    if not st:
        return out
    for k, v in st.items():
        s_ = k.split("|")
        if s_[1] in ("*", "FIXED", "-"):
            continue
        v = pad_stat(v)
        x = out.setdefault(s_[1], ({}, {}))[0].setdefault((s_[3], s_[4]), [0.0] * 6)
        for c in range(3):
            x[c] += v[4 + c]
            x[3 + c] += v[7 + c]
    if not dem:
        return {k: (v[0], None) for k, v in out.items()}       # no demand table (Flow mode): flown, but no split by trip
    for k, row in (dem or {}).items():
        s_ = k.split("|")
        if len(s_) < 5 or s_[4].startswith("C") or s_[1] not in out:
            continue
        x = out[s_[1]][1].setdefault((s_[2], s_[3], s_[4]), [0.0] * 3)
        for c in range(3):
            x[c] += row[3 + c]
    return out


def _add_connecting(r, typ, fr, rem, out):
    """goal-test round 168 (speed): routes and aircraft do not change while the connections are counted, so the
    route index is frozen for the whole count, not only its second half; same results"""
    with frozen_index():
        _add_connecting_body(r, typ, fr, rem, out)


def _add_connecting_body(r, typ, fr, rem, out):
    p = r["Owner"]
    cc = A.connections_cfg()
    turn = cfg("Aircraft", "TurnaroundHours")
    mxh, mxl = cc["MaxJourneyHours"], cc["MaxLegs"]
    rid = r["Id"]
    s = r["Airports"]
    pairs = A.route_leg_pairs(r)
    nl = len(pairs)
    inbound, onward, sold_now = _conn_tables(p)
    served = {(a, b) for a, b in pairs} | {(t[0], t[1]) for t in A.route_through_markets(r)}

    def wait(f):
        if f * cc["MaxConnectHours"] / (30.4 * 24.0) < 0.999:
            return None
        return max(cc["MinConnectHours"], 0.5 * 30.4 * 24.0 / f)

    # options[(o, d)] = (extra hours, legs of this route, [(other route, its legs)], miles on this route, miles in all)
    options = {}

    def offer(o, d, extra, mine, other, m_mine, m_all):
        # only markets this route opens: not ones it sells itself, nor ones the airline sells without it (a nonstop or
        # through flight of another route, or a connection between two other routes)
        if (o, d) in served or o == d:
            return
        if any(rid not in x for x in sold_now.get((o, d), ())):
            return
        idx = route_index()
        for e in idx["Pairs"].get(o + "|" + d, []) + idx["Through"].get(A.through_key(o, d), []):
            if e[0] != rid and e[0] in S.routes and S.routes[e[0]]["Owner"] == p:
                return
        k = (o, d)
        if k not in options or extra < options[k][0]:
            options[k] = (extra, mine, other, m_mine, m_all)

    # this route's leg first (o -> h), then the airline's other routes on from h
    for L, (o, h) in enumerate(pairs):
        m1 = distance(o, h)
        b1 = D.block_hours(typ, m1)
        for d, rid2, legs2, miles2, h2, f2 in onward.get(h, []):
            if rid2 == rid or 1 + len(legs2) > mxl or not A.circuity_ok(o, d, m1 + sum(miles2)):
                continue
            w = wait(f2)
            if w is None or b1 + turn + h2 + w > mxh:
                continue
            offer(o, d, max(0.0, b1 + turn + h2 + w - A.nonstop_hours(typ, o, d)), [L], [(rid2, legs2)], m1, m1 + sum(miles2))
    # another route's leg first (o -> h), then this route on from h
    w = wait(fr)
    if w is not None:
        for k in range(nl):
            h = s[k]
            for m in A.route_markets_from(r, k, typ):
                d, legs = m[0], [(k + i) % nl for i in range(m[1])]
                h2 = A.journey_hours(typ, m[2])
                for o, rid2, L2, m1, t1, f1 in inbound.get(h, []):
                    if rid2 == rid or 1 + len(legs) > mxl or not A.circuity_ok(o, d, m1 + sum(m[2])):
                        continue
                    b1 = D.block_hours(t1, m1)
                    if b1 + turn + h2 + w > mxh:
                        continue
                    offer(o, d, max(0.0, b1 + turn + h2 + w - A.nonstop_hours(t1, o, d)), legs, [(rid2, [L2])], sum(m[2]),
                          m1 + sum(m[2]))
    if not options:
        return
    ym = current_ym()
    vc = D.variable_costs(current_year())
    sens = cfg("Demand", "PriceSensitivity")
    tcph = cc["TimeCostPerHour"]
    free = {}
    pax = rev = own = 0.0
    with frozen_index():
        # the biggest markets first (they take the free seats first, as the through markets do in _project_core)
        for (o, d), (extra, mine, other, m_mine, m_all) in sorted(
                options.items(), key=lambda kv: (-DM.market_params(kv[0][0], kv[0][1], ym)["Pref"][1], kv[0])):
            mp = DM.market_params(o, d, ym)
            price = A.connection_price(p, o, d)
            offers = pair_offers(o, d, "", -1)
            for rid2, legs2 in other:
                if rid2 not in free:
                    free[rid2] = [list(x) for x in _free_seats(rid2)]
            for c in range(3):
                cap = min(rem[L][c] for L in mine)
                for rid2, legs2 in other:
                    fs = free[rid2]
                    cap = min([cap] + [fs[L][c] for L in legs2 if L < len(fs)])
                if cap <= 0:
                    continue
                quads = [[x[0], x[1][c], x[2][c], x[3]] for x in offers]
                groups = merge_groups(quads, p, fr)
                wt = own_weight(quads, p, fr)
                q = DM.share_travellers(caught(p, fr, offers) * mp["A"][c], mp["Pref"][c], sens,
                                        [[price[c] + tcph * extra * mp["Pref"][c], cap, wt]] + groups)[0]
                q = min(cap, q)
                if q <= 0:
                    continue
                for L in mine:
                    rem[L][c] = max(0.0, rem[L][c] - q)
                for rid2, legs2 in other:
                    for L in legs2:
                        if L < len(free[rid2]):
                            free[rid2][L][c] = max(0.0, free[rid2][L][c] - q)
                gain = (price[c] - vc[c]) * q
                rev += gain
                own += gain * (m_mine / m_all if m_all > 0 else 1.0)
                pax += q if c < 2 else 0.0
    out["Connecting"] = pax
    out["ConnectingRevenue"] = rev
    out["ConnectingOwnShare"] = own
    out["Revenue"] += rev
    out["Profit"] += rev
    out["Passengers"] += pax


def competitor_aircraft(rid):
    """build 36 (to-do 52): other airlines' aircraft flying (or on their way to) a route that shares a city pair with
    route rid, counted once each"""
    r = S.routes[rid]
    mine = {frozenset(pr) for pr in A.route_leg_pairs(r)}
    theirs = {x["Id"] for x in S.routes.values() if x["Owner"] != r["Owner"]
              and any(frozenset(pr) in mine for pr in A.route_leg_pairs(x))}
    return sum(1 for a in S.aircraft.values() if a["Route"] in theirs)


def route_types(r):
    """build 36: the types on sale this year that can fly every leg of route r"""
    longest = max((distance(a, b) for a, b in A.route_leg_pairs(r)), default=0)
    return [t for t in D.available_types(current_year()) if D.aircraft_type(t)["Range"] >= longest]


def can_fly_route(r, t):
    """to-do 437 (Richard 22 Nov 2026, his 1970 save: five B737-100s on NYC-CHI, a type sold only in 1968-1969, showed "B737-100
    cannot fly every leg"): whether type t's range covers every leg of route r, on sale this year or not"""
    longest = max((distance(a, b) for a, b in A.route_leg_pairs(r)), default=0)
    return t in S.data["AircraftTypes"] and D.aircraft_type(t)["Range"] >= longest


def best_type_for_route(rid, priced=False, among=None):
    """build 36 (to-do 53): (type, projected monthly profit of one aircraft of it) for the type on sale that does best on
    route rid, or (None, None) when no type can fly it; priced (to-do 262): each type at fares set for its seats
    (project_route_priced), as for a route with no aircraft; among (build 74h, to-do 322): only these types (the airline's
    own), which need not be on sale"""
    best = (None, None)
    r = S.routes[rid]
    ts = route_types(r) if among is None else [t for t in sorted(set(among)) if t in S.data["AircraftTypes"]
                                                and all(distance(*pr) <= D.aircraft_type(t)["Range"] for pr in A.route_leg_pairs(r))]
    for t in ts:
        v = (project_route_priced(rid, 1, t) if priced else project_route(rid, 1, t))["Profit"]
        if best[1] is None or v > best[1]:
            best = (t, v)
    return best


# to-do 429: the fleet share gives a route up to this many aircraft at once when together they pay though one alone does not
SHARE_BLOCK = 12


def route_aircraft_advice(p, max_n=40, priced=False, only_type=None):
    """{rid: {"Best share": k, "Most aircraft": m}}: (a) the airline's aircraft (all of them, idle ones too) given out one
    at a time, each to the route of its type whose projected profit it raises most, while it raises it; (b) the most aircraft
    each route could have with its projected profit still above zero (fares as they are now; priced, build 74r: or as Try
    a route sets them, whichever does better).
    only_type (to-do 416, Richard 17 Nov 2026: the Route outlook projected with one type should show that type's figures
    only): every route with no aircraft, or flown by that type, counts that type (none where it cannot fly every leg), and
    only the airline's aircraft of that type are given out; a route flown by other types counts nothing ("Other type")"""
    # build 39 (38.8): routes flown once (empty and repositioning flights) are not places to put aircraft
    rs = [r["Id"] for r in A.routes_of(p) if r["Type"] == "Periodic"]
    memo = {}

    # each route takes aircraft of its own type: the type flying it, else (build 37) the type the airline owns that does
    # best on it, else (build 36) the type on sale that does best on it
    owned = sorted({a["Type"] for a in A.aircraft_of(p)})
    rtype, empty, now, other = {}, set(), {}, set()
    for rid in rs:
        typ, _, n_now = _route_seats_type(S.routes[rid])
        now[rid] = n_now
        if only_type:
            here = {a["Type"] for a in S.aircraft.values() if a["Route"] == rid}
            if n_now == 0:
                empty.add(rid)
            if n_now and only_type not in here:
                other.add(rid)
                typ = None
            elif n_now == 0 or len(here) == 1:
                typ = only_type if can_fly_route(S.routes[rid], only_type) else None
        elif n_now == 0:
            empty.add(rid)
            # to-do 437: the airline's own types that can fly it, on sale this year or not (a 1970 start's B737-100s)
            fly = [t for t in owned if can_fly_route(S.routes[rid], t)]
            one = (lambda t: project_route_priced(rid, 1, t)["Profit"]) if priced else (lambda t: project_route(rid, 1, t)["Profit"])
            # build 74za (Richard 14 Nov 2026, his 1947 save: NYC-PDL, 2,563 miles, is beyond every type's range, yet it
            # took the airline's only DC-4 in the share, so every DC-4 route showed a best share of 0): a route no type can
            # fly takes no aircraft (type None: no share, no most)
            typ = max(fly, key=one) if fly else best_type_for_route(rid, priced)[0]
        rtype[rid] = typ

    # to-do 262 (Richard 13 Nov 2026), priced (the Route outlook): a route with no aircraft has reference fares (nothing to
    # optimize), so its counts are priced as Try a route prices a new route. The policy's Rebalance keeps the plain
    # projection (priced False), so games play as before
    def prof(rid, n):
        k = (rid, n)
        if rtype[rid] is None:
            return 0.0
        if k not in memo:
            memo[k] = ((project_route_priced(rid, n, rtype[rid]) if rid in empty and priced else
                        project_route(rid, n, rtype[rid] if rid in empty else None))["Profit"]) if n > 0 else 0.0
            if priced and n > 0 and rid not in empty:
                # build 74r (naive bot F2, 14 Nov 2026): on a new route's first day its fares are still the reference ones
                # (the first optimization comes later), and the outlook said no number earned a profit beside 10 DC-3s at
                # $261,119 per month. Priced, a count is worth the better of its fares now and Try a route's
                memo[k] = max(memo[k], project_route_priced(rid, n, rtype[rid])["Profit"])
        return memo[k]

    pool = {}
    for a in A.aircraft_of(p):
        if not only_type or a["Type"] == only_type:
            pool[a["Type"]] = pool.get(a["Type"], 0) + 1
    share = {rid: 0 for rid in rs}

    def step(rid):
        """to-do 429 (Richard 19 Nov 2026, NYC-CHI: 5 Viscounts made $527,668 per month, 9 the most, yet the best share was 0
        because one alone lost money): the most profit per aircraft that the next j aircraft (j = 1 to SHARE_BLOCK, as many
        as the pool has) add to the route, and that j"""
        s, left = share[rid], pool.get(rtype[rid], 0)
        best = None
        for j in range(1, min(left, SHARE_BLOCK) + 1):
            g = (prof(rid, s + j) - prof(rid, s)) / j
            if best is None or g > best[0] + 1e-9:
                best = (g, j)
        return best

    while True:
        gains = []
        for rid in rs:
            if rtype[rid] is not None and pool.get(rtype[rid], 0) > 0:
                g, j = step(rid)
                gains.append((g, rid, j))
        if not gains:
            break
        g, rid, j = max(gains)
        if g <= 0:
            break
        share[rid] += j
        pool[rtype[rid]] -= j
    most = {}
    for rid in rs:
        m = 0
        for n in range(1, max_n + 1):
            if prof(rid, n) > 0:
                m = n
            elif n > m + 3:
                break
        most[rid] = m
    return {rid: {"Best share": share[rid], "Most aircraft": most[rid], "Type": rtype[rid], "Empty": rid in empty,
                  "Other type": rid in other,
                  "Next gain": prof(rid, share[rid] + 1) - prof(rid, share[rid]),
                  # build 75k (to-do 411, Richard 17 Nov 2026): what one more aircraft of its type adds to the route as it is now
                  "Add gain": prof(rid, now[rid] + 1) - prof(rid, now[rid]),
                  "Owned of type": sum(1 for a in A.aircraft_of(p) if rtype[rid] and a["Type"] == rtype[rid])} for rid in rs}


def effect_on_own_routes(p, stops, typ, n):
    """build 74h (to-do 318, Richard 13 Nov 2026: "I like showing how much existing routes lose to a new route in Try a
    route"): what a new repeating route through `stops` flown by n aircraft of type typ (default layout, Try a route's
    fares) would do to airline p's routes that touch one of its airports: [(route id, change in passengers per month, change
    in projected monthly profit)], each route's projection (project_route, the aircraft on it now) with the new route
    flying against it less without it. The new route and its aircraft are put in the game for the moment of the sum only
    (no id, cash or message is used) and every cache that saw them is cleared afterwards"""
    near = set(stops)
    mine = [r["Id"] for r in A.routes_of(p) if r.get("Type") == "Periodic" and not r.get("Reposition")
            and near & set(r["Airports"]) and any(a["Route"] == r["Id"] for a in S.aircraft.values())]
    if not mine:
        return []
    before = {rid: project_route(rid) for rid in mine}
    rid_new = "_try318"
    seats = D.seats_from_split(typ, S.players[p]["DefaultSplit"])
    r = {"Id": rid_new, "Owner": p, "Name": rid_new, "Type": "Periodic", "Airports": list(stops), "Spacing": True,
         "Created": list(current_date()), "ThroughPrices": {}}
    r["Prices"] = demand_fares(r, typ, seats, n, _pairs_but(rid_new))
    home = stops[0]
    fakes = ["%s_%d" % (rid_new, k) for k in range(n)]
    try:
        A.trial_route_put(r)
        for aid in fakes:
            A.trial_aircraft_put({"Id": aid, "Owner": p, "Type": typ, "Split": list(S.players[p]["DefaultSplit"]), "Seats": list(seats),
                               "Purchased": list(current_date()), "Location": home, "Status": "Ground", "Route": rid_new,
                               "Pos": 0, "From": home, "To": home, "DepartTime": 0.0, "ArriveTime": 0.0, "ReadyTime": 0.0,
                               "RefitUntil": 0, "Pending": [], "Note": "", "BlockDay": -10 ** 9, "BlockToday": 0.0,
                               "NextRoute": "", "StopAt": ""})
        invalidate_route_index()
        clear_bid_prices()
        after = {rid: project_route(rid) for rid in mine}
    finally:
        for aid in fakes:
            A.trial_aircraft_drop(aid)
        A.trial_route_drop(rid_new)
        invalidate_route_index()
        clear_bid_prices()
    out = [(rid, after[rid].get("Passengers", 0.0) - before[rid].get("Passengers", 0.0),
            after[rid]["Profit"] - before[rid]["Profit"]) for rid in mine]
    return sorted(out, key=lambda x: x[2])
