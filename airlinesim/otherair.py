"""Other Airlines (build 60; Richard's idea of 6 Nov 2026, design note design/2026-11-06_other_airlines_prototype).

Other Airlines stands for every airline that is not in the game. It is not an airline with aircraft and routes: it is one
more offer on every city pair, in the travellers' choice of the settlement and in every estimate.

- Its seats on a pair a month: the historic air traffic of that pair's flow (data/other_airlines.json, in revenue
  passenger-miles per year) spread over the flow's city pairs in proportion to each pair's demand at the reference fare
  times its miles (to-do 259: as a share of the flow's demand in the real world, so a shuffled world's Other Airlines
  carry the same share of its travellers as in the real world), divided by the historic load factor (OtherAirlines "LoadFactor", 0.6), times OtherAirlines "Strength"
  (0 = no Other Airlines, the game as before build 60; 1 = history; new games 0.5).
- It gives way seat for seat: every seat our airlines offer on the pair is one seat fewer for Other Airlines, down to
  none. Estimates count the seats of the route being estimated the same way (pricing.give_way).
- Its departures: those seats over the era's average seats per aircraft.
- Its fare: the reference fare while fares are regulated (FareRegulation "DeregulationYear", 1978); from then on the
  market fare (the seat-weighted mean of the other offers on the pair, or the reference fare if there are none), and it
  keeps the capacity it had then (the traffic stops growing in DeregulationYear).
- Travellers who choose it are lost to our airlines; the game counts them by month and city pair (economy
  "OtherAirlines", Reports page).

To-do 444 (Richard 23 Nov 2026: "YES, OF COURSE we should let Other Airlines respond to market forces, the same as players
try to do"). With OtherAirlines "Response" "market" (the default), from DeregulationYear Other Airlines no longer keeps its
1978 capacity and the market's fare. It acts as the airlines that could enter any market: it sells at a fare that covers the
cost of flying the pair (competitive_fare: the cheapest seat of any type on sale that year that can fly the distance, at
the market load factor, plus a margin), and offers the seats that carry the travellers who would fly at that fare, less the
seats our airlines offer. Where fares are high it adds seats; where its fare drives travellers away it offers fewer. The
change is phased in over PhaseInYears (5) from DeregulationYear. "history" keeps the rule of builds 60-75z.

To-do 447 (Richard 23 Nov 2026): under the market rule its seats on a pair also follow its own sales there: the travellers it
carried the month before over MarketLoadFactor, at least SalesFloor (0.1) of the seats it has room for (follow_sales);
FollowSales false leaves this out.
"""
import copy
import json
import math
import os

from .state import S
from .util import cfg, current_date, current_month_index, month_from_index, month_index, distance
from . import data as D
from . import demand as DM
from .xmath import xexp, xlog, xpow, psum as sum    # to-do 452: the game's own mathematics and adding up

OA = "OA"
NAME = "Other Airlines"
DEFAULTS = {"Strength": 0.0, "LoadFactor": 0.6,
            # to-do 444: after deregulation, the market rule (see the module's notes)
            "Response": "market", "MarketLoadFactor": 0.7, "Margin": 0.05, "PhaseInYears": 5,
            # to-do 447: its seats on a pair follow what it sold there the month before
            "FollowSales": True, "SalesFloor": 0.1,
            # experiment (rounds 203+, Richard 24 Nov 2026: Other Airlines faces realistic costs and charges realistic
            # prices): CostRule "ideal" (build 76: the cheapest seat of any type built, 10 hours a day) or "realistic"
            # (the type of this game an airline would choose for the pair's traffic, BlockHoursPerDay; _real_cost); GiveWay 1 (build 76:
            # its seats are the market's less the game's airlines') to 0 (it offers the market's seats whatever they fly)
            "CostRule": "ideal", "BlockHoursPerDay": 7.0, "MinFlightsPerWeek": 1.0, "GiveWay": 1.0,
            # experiment (rounds 213+): while fares are regulated, RegulatedGiveWay 1 (as before) to 0 (it keeps the
            # historical seats whatever the game's airlines fly); RegulatedRace true: where its own seats on a pair were
            # fuller than RaceLoadFactor the month before, it adds seats and departures to bring them back to it, up to
            # RaceMax times its historical seats (regulated_race)
            "RegulatedGiveWay": 1.0, "RegulatedRace": False, "RaceLoadFactor": 0.6, "RaceMax": 2.0}
MONTHS_KEPT = 13

ASIA = {"EastAsia", "SoutheastAsia", "SouthAsia", "MiddleEast", "Pacific"}
EUROPE = {"WesternEurope", "EasternEurope"}

_HIST = {}
_CACHE = {"sig": None, "years": {}, "pairs": {}, "cost": {}}


def settings():
    out = dict(DEFAULTS)
    out.update((S.config or {}).get("OtherAirlines") or {})
    return out


def strength():
    try:
        return max(0.0, float(settings()["Strength"]))
    except (TypeError, ValueError):
        return 0.0


def on_q():
    return strength() > 0


def regulated_q(y):
    fr = (S.config or {}).get("FareRegulation", {})
    return isinstance(fr, dict) and y < fr.get("DeregulationYear", 0)


def freeze_year():
    fr = (S.config or {}).get("FareRegulation", {})
    return float(fr.get("DeregulationYear", 1978)) if isinstance(fr, dict) else 1978.0


# ---------- historic traffic ----------
def hist():
    if not _HIST:
        with open(os.path.join(D.data_directory(), "other_airlines.json"), encoding="utf-8") as f:
            h = json.load(f)
        num = lambda t: {int(k): float(v) for k, v in t.items()}
        _HIST.update({"US": num(h["US"]), "Flows": {k: tuple(v) for k, v in h["Flows"].items()},
                      "FlowYears": tuple(h["FlowYears"]), "NonUS": num(h["WorldLessNorthAmerica"]),
                      "PaxWorld": num(h["PassengersMillions"]["World"]), "PaxUS": num(h["PassengersMillions"]["US"]),
                      "Seats": num(h["SeatsPerAircraft"])})
        nonus = dict(_HIST["NonUS"])
        nonus[1946] = nonus[1950] * _HIST["US"][1946] / _HIST["US"][1950]    # back to 1946 at the US rate
        _HIST["NonUS"] = nonus
        _HIST["PaxNonUS"] = {y: _HIST["PaxWorld"][y] - _HIST["PaxUS"][y] for y in _HIST["PaxWorld"] if y in _HIST["PaxUS"]}
    return _HIST


def interp(tbl, y, hold=False):
    """log-linear between the table's years; beyond its ends the nearest two years' growth goes on (hold: stays flat)"""
    ks = sorted(tbl)
    if hold:
        y = min(max(y, ks[0]), ks[-1])
    if y <= ks[0]:
        lo, hi = ks[0], ks[1]
    elif y >= ks[-1]:
        lo, hi = ks[-2], ks[-1]
    else:
        lo = max(k for k in ks if k <= y)
        hi = min(k for k in ks if k > y)
    g = xlog(tbl[hi] / tbl[lo]) / (hi - lo)
    return tbl[lo] * xexp(g * (y - lo))


def flow_of(ri, rj):
    """the traffic flow of a city pair from its two regions (the flows of the ICAO table; NA = North American domestic)"""
    s = {ri, rj}
    if s == {"NorthAmerica"}:
        return "NA"
    if "NorthAmerica" in s:
        o = (s - {"NorthAmerica"}).pop()
        return "NA-LA" if o == "LatinAmerica" else "NA-EU" if o in EUROPE else "NA-AS" if (o in ASIA or o == "Oceania") else "OT"
    if s <= EUROPE:
        return "EU-EU"
    if s & EUROPE:
        o = (s - EUROPE).pop()
        return "EU-LA" if o == "LatinAmerica" else "EU-AF" if o == "Africa" else "EU-AS" if (o in ASIA or o == "Oceania") else "OT"
    if s <= ASIA:
        return "AS"
    if s == {"Africa"} or s == {"Africa", "MiddleEast"}:
        return "AF"
    if s <= {"Oceania", "Pacific"} or ("Oceania" in s and s & ASIA):
        return "OC"
    if s == {"LatinAmerica"}:
        return "LA"
    return "OT"


_FLOW = {}


def border_factor(i, j, t):
    """to-do 446 (Richard 23 Nov 2026): the factor the demand between airports i and j is scaled by at time t, from the
    history of their flow (data/border_factors.json, fitted by tools/border_factors_446.py): log-linear between the fitted
    years, held before the first and after the last; 1 for a flow without factors (North American domestic travel, the
    reference) or with Demand "BorderFactors" false"""
    # to-do 467: the factors fitted with the income threshold when it is on (data/border_factors_income.json)
    tbl = (S.data or {}).get("BorderFactorsIncome" if D.income_threshold_on() else "BorderFactors")
    if not tbl or not cfg("Demand").get("BorderFactors", True):
        return 1.0
    k = (i, j)
    f = _FLOW.get(k)
    if f is None:
        f = flow_of(D.airport(i)["Region"], D.airport(j)["Region"])
        if len(_FLOW) > 100000:
            _FLOW.clear()
        _FLOW[k] = f
    pts = tbl.get(f)
    if not pts:
        return 1.0
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (y0, v0), (y1, v1) in zip(pts, pts[1:]):
        if y0 <= t <= y1:
            return v0 * xpow(v1 / v0, (t - y0) / (y1 - y0))
    return 1.0


def hist_rpm(flow, y):
    """historic revenue passenger-miles per year (billions) on a flow in year y (fractional); from DeregulationYear on, that
    year's"""
    h = hist()
    y = min(y, freeze_year())
    if flow == "NA":
        if y <= 1973:
            return interp(h["US"], y)
        return h["US"][1973] * interp(h["PaxUS"], y, True) / h["PaxUS"][1973]
    v0, v1 = h["Flows"][flow]
    y0, y1 = h["FlowYears"]
    if y >= y1:
        return v1 * interp(h["PaxNonUS"], y, True) / h["PaxNonUS"][y1]
    if y >= y0:
        return interp({y0: v0, y1: v1}, y)
    return v0 * interp(h["NonUS"], y) / h["NonUS"][y0]


def seats_per_aircraft(y):
    return interp(hist()["Seats"], y, True)


# ---------- the game's demand by flow ----------
def _sig():
    c = S.config or {}
    return (id(S.data), c.get("WorldShuffle"), c.get("WorldSeed"), c.get("Demand"), c.get("OtherAirlines"), c.get("FareRegulation"))


def _check_cache():
    """build 88 (Richard 27 Nov 2026, his 1958 save: a minute to change pages): the settings the cache was made with are
    kept as a copy and compared with the settings now (==), where until build 88 they were written out as text at every
    call (42,000 times for one Route outlook, a fifth of its time). The same settings give the same cache, as before"""
    sig = _sig()
    if _CACHE["sig"] != sig:
        _CACHE.update({"sig": copy.deepcopy(sig), "years": {}, "pairs": {}, "cost": {}})


def _ref_rpm(i, j, ym, real=False):
    """a pair's first and economy passenger-miles per month at the reference fare (the game's demand, without activity and
    cycle), and its market; real (to-do 259): with the real world's numbers, not those a shuffled world dealt"""
    mp = DM.compute_market(i, j, ym, plain=True, real=real)
    return (mp["A"][0] + mp["A"][1]) / math.e * mp["Distance"], mp


def flow_totals(y, real=False):
    """{flow: the game's passenger-miles per month at the reference fare in July of year y}; real (to-do 259): in the real
    world, whatever world the game deals"""
    _check_cache()
    key = (y, bool(real) and D.world_mode() != "off")
    t = _CACHE["years"].get(key)
    if t is None:
        t = {}
        codes = [c for c in D.airport_codes() if D.airport_open_q(c, y)]
        for i in codes:
            ri = D.airport(i)["Region"]
            for j in codes:
                if i != j:
                    f = flow_of(ri, D.airport(j)["Region"])
                    t[f] = t.get(f, 0.0) + _ref_rpm(i, j, [y, 7], real=key[1])[0]
        _CACHE["years"][key] = t
    return t


def potential(i, j, ym):
    """Other Airlines' seats [F, E, C] a month on i -> j before it gives way to our airlines"""
    _check_cache()
    k = (i, j, ym[0], ym[1])
    v = _CACHE["pairs"].get(k)
    if v is None:
        v = [0.0, 0.0, 0.0]
        if i != j and D.airport_open_q(i, ym[0]) and D.airport_open_q(j, ym[0]):
            f = flow_of(D.airport(i)["Region"], D.airport(j)["Region"])
            # to-do 259 (Richard 12 Nov 2026): a flow's history is spread over its pairs as a share of the real world's
            # demand on the flow, so Other Airlines carry the same share of a shuffled world's travellers as of the real
            # world's (before, a worldwide shuffle that left North America with 29% of its demand left Other Airlines all of
            # the US history there: 1.11 seats per traveller at the reference fare instead of 0.32). The real world is unchanged
            tot = flow_totals(ym[0], real=True).get(f, 0.0)
            rpm, mp = _ref_rpm(i, j, [ym[0], 7])
            fe = mp["A"][0] + mp["A"][1]
            if tot > 0 and fe > 0 and mp["Distance"] > 0:
                y = ym[0] + (ym[1] - 0.5) / 12.0
                pax = hist_rpm(f, y) * 1e9 / 12.0 * (rpm / tot) / mp["Distance"]     # first + economy travellers per month
                st = settings()
                k_seats = strength() * pax / max(0.05, float(st["LoadFactor"]))
                v = [k_seats * mp["A"][c] / fe for c in range(3)]                    # cargo units in the same proportion
        if len(_CACHE["pairs"]) > 400000:
            _CACHE["pairs"].clear()
        _CACHE["pairs"][k] = v
    return v


# ---------- to-do 444: the market after deregulation ----------
def market_weight(y):
    """0 before DeregulationYear (or with Response "history"), rising to 1 over PhaseInYears: how far Other Airlines follows
    the market rule rather than its 1978 capacity and the market fare"""
    st = settings()
    if str(st.get("Response", "market")) != "market":
        return 0.0
    y0 = freeze_year()
    if y < y0:
        return 0.0
    span = max(0.0, float(st.get("PhaseInYears", 5) or 0))
    return 1.0 if span <= 0 else min(1.0, (y - y0) / span)


def _num(k, default):
    try:
        return float(settings().get(k, default))
    except (TypeError, ValueError):
        return default


def pair_traffic(i, j, ym):
    """(economy-seat units per month that would fly i -> j at the reference fares, first class counting two; the economy
    reference fare), for the realistic cost rule"""
    mp = _plain(i, j, ym)
    return (strength() * (2.0 * mp["A"][0] + mp["A"][1]) * xexp(-1.0), mp["Pref"][1])


def seat_cost(miles, y, traffic=None):
    """(dollars, type): the cost of one economy seat flown `miles` in year y, at the market load factor, on the cheapest type
    of every type built (data/aircraft.json, whether this game offers it or not) that is on sale in year y and can fly the
    distance nonstop (the longest-ranged on sale when none can): flying hours, the departure fee, the monthly fixed cost and
    the loss of value over the type's useful life, with the aircraft flying as many hours per month as the rules allow"""
    _check_cache()
    key = (int(round(miles / 25.0)), int(y))
    real = settings().get("CostRule") == "realistic" and traffic is not None
    if real:
        tr, pf = traffic
        key = key + (int(round(20.0 * xlog(max(1.0, tr)))), int(round(pf)))
        tr, pf = xexp(key[2] / 20.0), float(key[3])
    hit = _CACHE["cost"].get(key)
    if hit is not None:
        return hit
    # to-do 454: the cost is remembered for each band of 25 miles, so it is worked out at the middle of the band, not at
    # the distance of whichever city pair asked first. A game loaded from a save now plays as the game played on.
    miles = key[0] * 25.0
    yr = int(y)
    if real:
        hit = _real_cost(miles, yr, tr, pf)
        _CACHE["cost"][key] = hit
        return hit
    cat = D.catalogue()
    types = [x for x in (cat.values() if isinstance(cat, dict) else cat)
             if x["Release"] <= yr <= (x.get("LastSale") or 9999)]
    if not types:
        types = [max((cat.values() if isinstance(cat, dict) else cat), key=lambda x: x["Release"])]
    able = [x for x in types if x["Range"] >= miles] or [max(types, key=lambda x: x["Range"])]
    from .util import cfg
    lf = max(0.05, min(1.0, _num("MarketLoadFactor", 0.7)))
    ops = D.ops_cfg()
    day = max(1.0, min(float(ops["MaxBlockHoursPerDay"]),
                       24.0 - (ops["CurfewEndHour"] - ops["CurfewStartHour"]) % 24))
    taxi, turnaround = cfg("Aircraft", "TaxiHours"), cfg("Aircraft", "TurnaroundHours")
    best = None
    for x in able:
        scale = D.cpi_value(max(yr, x["PriceYear"])) / D.cpi_value(x["PriceYear"])
        block = miles / float(x["Speed"]) + taxi                 # as data.block_hours
        flights = 30.4 * day / (block + turnaround)
        price = x["Price"] * scale
        life = float(x.get("UsefulLife") or cfg("Aircraft", "UsefulLifeYears"))
        month = price * (cfg("Aircraft", "MonthlyFixedCostFraction") + 1.0 / (12.0 * life))
        flight = block * D.hourly_cost_of(x, yr) + x["DepartureCost"] * scale * (1 + cfg("Aircraft", "IndirectCostFactor")) \
            + month / flights - D.mail_pay(miles, yr)    # to-do 469: air mail pay
        c = flight / (x["Capacity"] * lf)
        if best is None or c < best[0]:
            best = (c, x["Type"])
    best = (best[0] + D.variable_costs(yr)[1], best[1])
    if len(_CACHE["cost"]) > 200000:
        _CACHE["cost"].clear()
    _CACHE["cost"][key] = best
    return best


def _game_types(yr, miles):
    """this game's types on sale in yr that can fly `miles` nonstop (the longest-ranged on sale when none can)"""
    types = [D.aircraft_type(t) for t in D.available_types(yr)] or \
        [max((D.catalogue().values() if isinstance(D.catalogue(), dict) else D.catalogue()), key=lambda x: x["Release"])]
    return [x for x in types if x["Range"] >= miles] or [max(types, key=lambda x: x["Range"])]


def _real_cost(miles, yr, traffic, pref):
    """(dollars, type) under the realistic rule: each type of this game on sale that can fly the distance, flying
    BlockHoursPerDay, carries the pair's traffic (economy units per month at the reference fare) at MarketLoadFactor, or,
    when that would mean fewer than MinFlightsPerWeek flights, at that many with its seats less full; the type chosen
    is the one whose cost per traveller plus the travellers' cost of waiting for a flight (Demand WaitCostPerHour of the
    reference fare per hour, half the operating day over the flights per day) is least, as an airline in a market would
    choose; the cost is that type's cost per traveller"""
    from .util import cfg
    lf = max(0.05, min(1.0, _num("MarketLoadFactor", 0.7)))
    minf = max(0.01, _num("MinFlightsPerWeek", 1.0)) / 7.0       # flights per day, at the least
    ops = D.ops_cfg()
    opday = max(1.0, 24.0 - (ops["CurfewEndHour"] - ops["CurfewStartHour"]) % 24)
    day = max(1.0, min(_num("BlockHoursPerDay", 7.0), float(ops["MaxBlockHoursPerDay"]), opday))
    taxi, turnaround = cfg("Aircraft", "TaxiHours"), cfg("Aircraft", "TurnaroundHours")
    wait_cost = cfg("Demand", "WaitCostPerHour") * pref
    best = None
    for x in _game_types(yr, miles):
        scale = D.cpi_value(max(yr, x["PriceYear"])) / D.cpi_value(x["PriceYear"])
        block = miles / float(x["Speed"]) + taxi
        flights = 30.4 * day / (block + turnaround)
        price = x["Price"] * scale
        life = float(x.get("UsefulLife") or cfg("Aircraft", "UsefulLifeYears"))
        month = price * (cfg("Aircraft", "MonthlyFixedCostFraction") + 1.0 / (12.0 * life))
        flight = block * D.hourly_cost_of(x, yr) + x["DepartureCost"] * scale * (1 + cfg("Aircraft", "IndirectCostFactor")) \
            + month / flights - D.mail_pay(miles, yr)    # to-do 469: air mail pay
        per_day = traffic / 30.4 / (x["Capacity"] * lf)            # flights per day at the market load factor
        load = lf if per_day >= minf else max(0.01, lf * per_day / minf)
        c = flight / (x["Capacity"] * load)
        g = c + wait_cost * opday / (2.0 * max(per_day, minf))
        if best is None or (g, c) < (best[2], best[0]):
            best = (c, x["Type"], g)
    return (best[0] + D.variable_costs(yr)[1], best[1])


def _plain(i, j, ym):
    """the pair's market this month without activity and cycle (demand.compute_market plain), kept for the month"""
    _check_cache()
    k = ("m", i, j, ym[0], ym[1])
    v = _CACHE["pairs"].get(k)
    if v is None:
        v = DM.compute_market(i, j, list(ym[:2]), plain=True)
        _CACHE["pairs"][k] = v
    return v


def competitive_fare(i, j, ym):
    """Other Airlines' fares [F, E, C] under the market rule: the economy seat's cost plus Margin, first class and cargo in
    the same proportion to their reference fares as economy"""
    mp = _plain(i, j, ym)
    pref = mp["Pref"]
    c, _t = seat_cost(mp["Distance"], ym[0] + (ym[1] - 0.5) / 12.0, pair_traffic(i, j, ym))
    k = c * (1.0 + _num("Margin", 0.05)) / max(1e-9, pref[1])
    return [pref[0] * k, pref[1] * k, pref[2] * k]


def market_seats(i, j, ym, fares):
    """[F, E, C] seats per month that carry the travellers who would fly i -> j at `fares`, at the market load factor"""
    mp = _plain(i, j, ym)
    lf = max(0.05, min(1.0, _num("MarketLoadFactor", 0.7)))
    return [strength() * mp["A"][c] * xexp(-fares[c] / max(1e-9, mp["Pref"][c])) / lf for c in range(3)]


# ---------- the offer ----------
def fare(i, j, ym, others):
    """Other Airlines' fares [F, E, C]: the reference fare while fares are regulated, then the market fare"""
    pref = DM.market_params(i, j, ym)["Pref"]
    if regulated_q(ym[0]):
        return list(pref)
    out = []
    for c in range(3):
        seats = sum(o[2][c] for o in others)
        out.append(sum(o[1][c] * o[2][c] for o in others) / seats if seats > 0 else pref[c])
    # to-do 444: under the market rule the fare that covers its costs, phased in from DeregulationYear
    w = market_weight(ym[0] + (ym[1] - 0.5) / 12.0)
    if w > 0:
        comp = competitive_fare(i, j, ym)
        out = [(1 - w) * out[c] + w * comp[c] for c in range(3)]
    return out


def offer(i, j, others, ym=None):
    """the Other Airlines offer on i -> j given the other offers (pricing.pair_offers rows): [OA, fares, seats per month,
    departures per month], or None"""
    if not on_q():
        return None
    ym = ym or list(current_date())[:2]
    pot = potential(i, j, ym)
    fares = fare(i, j, ym, others)
    w = market_weight(ym[0] + (ym[1] - 0.5) / 12.0)
    if w > 0 and i != j and D.airport_open_q(i, ym[0]) and D.airport_open_q(j, ym[0]):
        # to-do 444: the seats that carry the travellers at its fare, phased in from DeregulationYear
        ms = market_seats(i, j, ym, fares)
        pot = [(1 - w) * pot[c] + w * ms[c] for c in range(3)]
    if sum(pot) <= 0:
        return None
    seats = [max(0.0, pot[c] - sum(o[2][c] for o in others)) for c in range(3)]
    if w <= 0:
        rg = max(0.0, min(1.0, _num("RegulatedGiveWay", 1.0)))
        if rg < 1.0:
            seats = [max(0.0, pot[c] - rg * sum(o[2][c] for o in others)) for c in range(3)]
        if settings().get("RegulatedRace", False):
            seats = regulated_race(i, j, ym, seats, pot)
    deps = (seats[0] + seats[1]) / seats_per_aircraft(ym[0] + (ym[1] - 0.5) / 12.0)
    gw = max(0.0, min(1.0, _num("GiveWay", 1.0)))
    if w > 0 and gw < 1.0:
        # experiment: after deregulation it gives way only for GiveWay of the game's seats (0: not at all)
        seats = [(1 - w) * seats[c] + w * max(0.0, pot[c] - gw * sum(o[2][c] for o in others)) for c in range(3)]
        deps = (seats[0] + seats[1]) / seats_per_aircraft(ym[0] + (ym[1] - 0.5) / 12.0)
    if w > 0:
        # to-do 447: the seats follow its sales; its departures (how often it flies, which draws travellers) stay those of
        # the seats it has room for, as if it flew the same timetable with smaller aircraft, so a cut does not feed on itself
        seats = follow_sales(i, j, ym, seats, w)
    if deps <= 1e-9:
        return None
    return [OA, fares, seats, deps]


def regulated_race(i, j, ym, seats, pot):
    """experiment (rounds 213+): while fares are regulated, airlines competed with departures. Where Other Airlines' seats on
    i -> j were fuller than RaceLoadFactor (0.6) the month before, it offers the seats that bring them back to it: the
    travellers it carried over RaceLoadFactor, never fewer than the seats it has now, never more than RaceMax (2) times its
    historical seats (pot); a pair where it carried no one last month keeps its seats"""
    lf = max(0.05, min(1.0, _num("RaceLoadFactor", 0.6)))
    top = max(0.0, _num("RaceMax", 2.0))
    sold = month_rows(month_index([ym[0], ym[1], 1]) - 1).get(i + "|" + j)
    if sold is None:
        return seats
    return [max(seats[c], min(sold[c] / lf, top * pot[c])) for c in range(3)]


def follow_sales(i, j, ym, seats, w):
    """to-do 447 (Richard 23 Nov 2026: Other Airlines may have whatever seats it needs, the results to be watched): under the
    market rule its seats on i -> j are the travellers it carried there the month before over MarketLoadFactor, so it grows
    where it sells and shrinks where its seats fly empty; never more than the seats it has room for (seats), never less than
    SalesFloor (0.1) of them, so it stays on the pair and can grow again; a pair where it carried no one last month (or that
    no airline of the game flew) keeps the seats it has room for; phased in with w"""
    st = settings()
    if not st.get("FollowSales", True):
        return seats
    lf = max(0.05, min(1.0, _num("MarketLoadFactor", 0.7)))
    floor = max(0.0, min(1.0, _num("SalesFloor", 0.1)))
    sold = month_rows(month_index([ym[0], ym[1], 1]) - 1).get(i + "|" + j)
    if sold is None:
        # not seen on the pair last month (a pair the game's airlines did not fly, or the game's first month): the airlines
        # that already serve it are there, so it keeps the seats it has room for
        return seats
    return [(1 - w) * seats[c] + w * min(seats[c], max(sold[c] / lf, floor * seats[c])) for c in range(3)]


def weight(deps):
    return DM.frequency_weight(deps, deps)


def record(mi, i, j, c, x):
    """travellers who chose Other Airlines (economy "OtherAirlines": month -> "from|dest" -> [F, E, C])"""
    if x <= 0:
        return
    rows = S.economy.setdefault("OtherAirlines", {})
    if str(mi) not in rows:
        for m in [m for m in rows if int(m) < mi - MONTHS_KEPT + 1]:
            del rows[m]
    v = rows.setdefault(str(mi), {}).setdefault(i + "|" + j, [0.0, 0.0, 0.0])
    v[c] += x


def month_rows(mi=None):
    """{"from|dest": [F, E, C]} travellers who chose Other Airlines in month mi (default: last month)"""
    mi = current_month_index() - 1 if mi is None else mi
    return (S.economy.get("OtherAirlines") or {}).get(str(mi), {})


# ---------- to-do 445: Other Airlines in the reports, as estimates ----------
HISTORY = "OtherAirlinesHistory"


def close_month(mi):
    """to-do 445 (Richard 23 Nov 2026: "Please include what you can about Other Airlines in reports, and label them as
    estimates"): month mi's totals for Other Airlines, kept for the whole game (economy "OtherAirlinesHistory"): its
    first and economy travellers and passenger-miles (as counted, record), and, estimated, its seats and seat-miles (its
    offer on each pair it carried travellers on, at the start of the next month, never fewer than the travellers it
    carried), its revenue (the travellers at its fares), and its cost (each seat flown at the cost of the cheapest type on
    sale that can fly the distance, seat_cost, plus the cost per passenger). Cargo and pairs it carried nobody on are left
    out."""
    if not on_q():
        return None
    from . import pricing as PR
    rows = (S.economy.get("OtherAirlines") or {}).get(str(mi), {})
    ym = list(month_from_index(mi))[:2]
    y = ym[0] + (ym[1] - 0.5) / 12.0
    var = D.variable_costs(ym[0])[1]
    lf = max(0.05, min(1.0, _num("MarketLoadFactor", 0.7)))
    t = {"Passengers": 0.0, "PassengerMiles": 0.0, "Seats": 0.0, "SeatMiles": 0.0, "Revenue": 0.0, "Cost": 0.0, "Pairs": 0}
    for key in sorted(rows):
        x = rows[key]
        pax = x[0] + x[1]
        if pax <= 0:
            continue
        i, j = key.split("|")
        miles = distance(i, j)
        others = PR.pair_offers(i, j, other_airlines=False)
        o = offer(i, j, others, ym)
        fares = o[1] if o else fare(i, j, ym, others)
        seats = max(pax, (o[2][0] + o[2][1]) if o else 0.0)
        flown = max(0.0, seat_cost(miles, y, pair_traffic(i, j, ym))[0] - var) * lf
        t["Passengers"] += pax
        t["PassengerMiles"] += pax * miles
        t["Seats"] += seats
        t["SeatMiles"] += seats * miles
        t["Revenue"] += x[0] * fares[0] + x[1] * fares[1]
        t["Cost"] += seats * flown + pax * var
        t["Pairs"] += 1
    out = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in t.items()}
    S.economy.setdefault(HISTORY, {})[str(mi)] = out
    return out


def history_rows():
    """[(month index, totals)] of close_month, oldest first"""
    h = S.economy.get(HISTORY) or {}
    return [(int(k), h[k]) for k in sorted(h, key=int)]
