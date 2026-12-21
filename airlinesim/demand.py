"""demand.py -- market size, reference fares and the competitive allocation of demand (Demand.wl).

For a directed city pair i -> j, class c (0 first, 1 economy, 2 cargo) and a month:
  demand at price p = A_c * exp(-p / Pref_c)          (units per month)
A_c   : potential market (gravity model: populations, incomes, distance, trend, activity, business cycle)
Pref_c: reference fare; also the revenue-maximising price when capacity is unlimited.
When several airlines fly the pair, total demand is set by the lowest price and is split by
price and flight frequency (logit shares); passengers who cannot get a seat spill to the other offers
if they will pay the higher price. See docs/DESIGN.md.
"""
import math

from .state import S
from .util import cfg, distance, year_fraction, current_ym
from . import data as D
from .xmath import xexp, xlog, xpow, psum as sum    # to-do 452: the game's own mathematics and adding up


def market_key(i, j, ym):
    return "%s|%s|%d|%d" % (i, j, ym[0], ym[1])


def market_params(i, j, ym):
    """{"Distance": miles, "A": [F, E, C] potential per month, "Pref": [F, E, C] reference fares}"""
    key = market_key(i, j, ym)
    v = S.market_cache.get(key)
    if v is None:
        v = S.market_cache[key] = compute_market(i, j, ym)
    return v


def activity_factor(code):
    return 1.0 + cfg("Demand", "ActivityEffect") * xlog(1.0 + S.economy["Activity"].get(code, 0) / 100.0)


def _border(i, j, t):
    """to-do 446: otherair.border_factor (imported here, as otherair imports this module)"""
    from .otherair import border_factor
    return border_factor(i, j, t)


# to-do 468: travel by month, January first, for the northern hemisphere (US domestic travel, approximate); an airport
# south of 10 degrees South has the same pattern six months on; the mean over a year is 1
SEASON_DEFAULT = [0.88, 0.82, 0.98, 0.97, 0.98, 1.08, 1.15, 1.18, 1.00, 0.99, 0.93, 1.04]


def _season_month(code, m):
    """month m's entry in Demand "SeasonFactors" for airport code (shifted six months south of 10 degrees South)"""
    tbl = cfg("Demand").get("SeasonFactors") or SEASON_DEFAULT
    if float(D.airport(code).get("Lat", 0.0)) < -10.0:
        m = (m + 5) % 12 + 1
    return float(tbl[(m - 1) % 12])


def season_factor(i, m, j):
    """how busy month m (1-12) is for travel between airports i and j: the square root of the two airports' month
    factors with Demand "Seasons" on, 1 with it off"""
    if not cfg("Demand").get("Seasons", False):
        return 1.0
    return math.sqrt(_season_month(i, m) * _season_month(j, m))


def compute_market(i, j, ym, plain=False, real=False):
    """plain (build 60, Other Airlines): without the airlines' activity and the economic cycle, so the same for every game
    with the same world; real (to-do 259): with the real world's people and incomes, whatever a shuffled world dealt"""
    dem = cfg("Demand")
    y, m = ym[0], ym[1]
    d = distance(i, j)
    t = year_fraction([y, m])
    sy = D.MODEL_YEAR          # build 57 (to-do 162): travel grows from 1946 whatever year the game starts in
    is_open = D.airport_open_q(i, y) and D.airport_open_q(j, y) and i != j
    w = math.sqrt(D.city_income(i, t, real) * D.city_income(j, t, real))
    # build 104 (Richard 4 Dec 2026, manual 10-a: MIA-PBI, 66 miles, should have very little air traffic): below
    # ShortHaulMiles the share left to the air falls as (d / ShortHaulMiles)^ShortHaulPower; 2 in new games (66 miles: 7%
    # of the 250-mile level), 1 (a straight line, 26%) in a game saved without the setting
    sh, shp = min(1.0, d / dem["ShortHaulMiles"]), dem.get("ShortHaulPower", 1)
    g = (sh if shp == 1 else sh * sh if shp == 2 else xpow(sh, shp)) * xexp(-d / dem["DistanceDecayMiles"])
    trend = xpow(1 + dem["TravelTrend"], t - sy)
    act = 1.0 if plain else activity_factor(i) * activity_factor(j)
    cyc = 1.0 if plain else math.sqrt(D.cycle_factor(i) * D.cycle_factor(j))
    if is_open and D.income_threshold_on():
        # to-do 467 (Richard 26 Nov 2026): the people of each city who can afford to fly (data.income_term: the share above
        # Demand "FlyerIncome"), in place of income^IncomeElasticity and TravelTrend; how often they fly is left to the fare
        fi = D.income_term(D.city_income(i, t, real), t, D.airport(i)["Region"])
        fj = D.income_term(D.city_income(j, t, real), t, D.airport(j)["Region"])
        aE = (dem.get("FlyerGravity", 3.66) * math.sqrt(D.city_population(i, t, real) * D.city_population(j, t, real))
              * math.sqrt(fi * fj) * g * act * cyc * _border(i, j, t) * season_factor(i, m, j))
    elif is_open:
        aE = (dem["GravityConstant"] * math.sqrt(D.city_population(i, t, real) * D.city_population(j, t, real))
              * xpow(w, dem["IncomeElasticity"]) * g * trend * act * cyc * _border(i, j, t) * season_factor(i, m, j))
    else:
        aE = 0.0
    pE = (D.price_level(y) * (dem["FareBase"] + dem["FarePerMile"] * d) * xpow(w, dem["FareIncomeElasticity"])
          * xpow(1 + dem["FareRealTrend"], t - sy))
    sw = math.sqrt(w)
    return {"Distance": d,
            "A": [aE * dem["FirstClassShare"] * sw, aE, aE * dem["CargoShare"] * sw],
            "Pref": [pE * dem["FirstClassFareMultiple"], pE, pE * dem["CargoFareMultiple"]]}


# Public helpers
def reference_fares(i, j):
    return market_params(i, j, current_ym())["Pref"]


def market_demand(i, j):
    mp = market_params(i, j, current_ym())
    return {"Potential": mp["A"], "AtReferenceFare": [a / math.e for a in mp["A"]],
            "ReferenceFares": mp["Pref"], "Miles": mp["Distance"]}


def wait_weights(days):
    """build 59: travellers wait for the next flight (simulation.wait_factor). Sum over w = 0 .. days - 1 of
    exp(-24 w WaitCostPerHour), at most Demand "WaitingDays" terms: how many days' travellers a departure carries when the
    last one on the pair left `days` days earlier (days may be fractional, for the average gap in the estimates)"""
    dem = cfg("Demand")
    n = min(float(days), float(dem.get("WaitingDays", 7)))
    if n <= 1.0:
        return max(0.0, n)
    r = xexp(-24.0 * dem.get("WaitCostPerHour", 0.02))
    return n if r >= 1.0 else (1.0 - xpow(r, n)) / (1.0 - r)


def caught_fraction(f):
    """build 59: the share of a month's travellers on a pair that f departures per month, spread evenly over the month,
    carry: each day with a departure carries its own travellers and those who waited for it. 1 for a daily service."""
    if f <= 0:
        return 1.0
    days = min(30.4, float(f))
    gap = 30.4 / days
    return wait_weights(gap) / gap


def share_travellers(a, pref, sens, groups):
    """a = demand scale for the period, pref = reference fare, sens = price sensitivity,
    groups = [[price, capacity], ...] or [[price, capacity, weight], ...] (one group per airline and price).
    The weight (default 1) multiplies a group's logit share; it carries flight frequency (frequency_weight).
    Returns the load of each group. (Written with local variables only: it is the innermost loop of the
    optimizer.)"""
    n = len(groups)
    if n == 0 or a <= 0 or pref <= 0:
        return [0.0] * n
    if any(float(g[1]) <= 0.0 for g in groups):
        # to-do 269 (Richard 13 Nov 2026): an offer with no seats to sell is not shown to travellers, as in the daily settlement
        # (build 27), so it neither sets the market's lowest fare nor takes a share. An estimate used to keep Other
        # Airlines' offer at its fare after it gave way completely (give_way), pricing the whole market at that fare.
        live = [k for k in range(n) if float(groups[k][1]) > 0.0]
        out = [0.0] * n
        for k, x in zip(live, share_travellers(a, pref, sens, [groups[k] for k in live])):
            out[k] = x
        return out
    exp = xexp
    if n == 1:
        # one offer: it gets the whole demand at its price, up to its capacity (what the general case gives)
        q0 = a * exp(-float(groups[0][0]) / pref)
        cap = float(groups[0][1])
        return [q0 if q0 < cap else cap]
    prices = [float(g[0]) for g in groups]
    caps = [float(g[1]) for g in groups]
    pmin = min(prices)
    q0 = a * exp(-pmin / pref)
    sp = sens * pref
    e = []
    for p in prices:
        x = (p - pmin) / sp
        e.append(exp(-(0.0 if x < 0.0 else 50.0 if x > 50.0 else x)))
    w = [(float(g[2]) if len(g) >= 3 else 1.0) * ei for g, ei in zip(groups, e)]
    tw = sum(w)
    if tw <= 0:
        w = e
        tw = sum(w)
    load = []
    excess = 0.0
    for k in range(n):
        qk = q0 * w[k] / tw
        lk = qk if qk < caps[k] else caps[k]
        load.append(lk)
        excess += qk - lk
    for _ in range(3):
        if excess <= 1e-9:
            break
        opn = [k for k in range(n) if caps[k] - load[k] > 1e-9]
        if not opn:
            break
        wo = sum(w[k] for k in opn)
        new_excess = 0.0
        for k in opn:
            x = (prices[k] - pmin) / pref
            offer = excess * (w[k] / wo) * exp(-(0.0 if x < 0.0 else 50.0 if x > 50.0 else x))
            room = caps[k] - load[k]
            take = offer if offer < room else room
            load[k] += take
            new_excess += offer - take
        excess = new_excess
    return load


# Demand report (Routes report, "Demand by trip"): what happened to the travellers of one market and class
# in one round of the settlement, per group of offers (one airline at one perceived price). Uses the same steps
# as share_travellers, so it says exactly what the settlement did:
#   wanted     first choice of this group at its price: q0 * w / total weight (q0 = everyone who travels at the
#              cheapest perceived price on offer)
#   flew       what the group carried (the settlement's load)
#   no seat    wanted it but found it full: wanted - min(wanted, seats)   (aircraft full, onward flight full,
#              or seats kept for passengers paying more per leg, see pricing.pair_bid_price)
#   from full  carried here after finding their first choice full (another group's "no seat")
#   other      chose another airline: q0 * (other airlines' weight / total), shared among this airline's
#              groups by weight
#   home       stayed home because of the fare and travel time: a - q0, shared the same way
# For one airline, wanted + other + home over its groups is the market's whole demand scale a.
def demand_split(a, pref, sens, groups, loads, owners, market=None):
    """groups = [[price, capacity, weight], ...] as for share_travellers, loads = its result, owners = the
    airline of each group. Returns [[wanted, flew, no seat, from full, other, home], ...] per group.
    market (build 50, the weekly split, where the groups are one airline's and a its share): [the whole market's a,
    the whole market's travellers who fly, the airline's share of them], for the other airline and stayed home figures."""
    n = len(groups)
    if n == 0 or a <= 0 or pref <= 0:
        return [[0.0, float(loads[g]) if g < len(loads) else 0.0, 0.0, 0.0, 0.0, 0.0] for g in range(n)]
    prices = [float(g[0]) for g in groups]
    caps = [float(g[1]) for g in groups]
    pmin = min(prices)
    q0 = a * xexp(-pmin / pref)
    sp = sens * pref
    e = []
    for p in prices:
        x = (p - pmin) / sp
        e.append(xexp(-(0.0 if x < 0.0 else 50.0 if x > 50.0 else x)))
    w = [(float(g[2]) if len(g) >= 3 else 1.0) * ei for g, ei in zip(groups, e)]
    if sum(w) <= 0:
        w = e
    tw = sum(w)
    own = {}
    for g in range(n):
        own[owners[g]] = own.get(owners[g], 0.0) + w[g]
    out = []
    for g in range(n):
        wanted = q0 * w[g] / tw
        first = min(wanted, caps[g])
        wo = own[owners[g]]
        part = w[g] / wo if wo > 0 else 0.0
        if market is not None:
            other, home = market[1] * (1.0 - market[2]) * part, (market[0] - market[1]) * part
        else:
            other, home = q0 * (tw - wo) / tw * part, (a - q0) * part
        out.append([wanted, float(loads[g]), wanted - first, max(0.0, loads[g] - first), other, home])
    return out


# Flight frequency. Passengers prefer the airline that flies a city pair more often (more choice of
# departure times, shorter waits). An airline with F departures per month on a pair gets logit weight
# proportional to F^FrequencyExponent: with the exponent above 1, the airline with more flights wins
# more than its share of seats (the "S-curve" seen in real airline markets). A group of offers carrying
# f of the airline's F departures gets weight f * F^(FrequencyExponent - 1), so the airline's groups
# add up to F^FrequencyExponent. Total demand still depends on price only.
def frequency_exponent():
    return cfg("Demand").get("FrequencyExponent", 1.3)


def frequency_weight(f, big_f):
    if f <= 0:
        return 0.0
    return float(f * xpow(max(big_f, f), frequency_exponent() - 1))
