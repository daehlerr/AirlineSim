"""data.py -- static data (airports, aircraft types, CPI) and economic formulas (Data.wl)."""
import json
import math
import os

from .state import S, ROOT
from .util import cfg, current_year, current_date, current_month_index, month_index, whole_years_between, rng_normal, INF, fmt_money
from . import seams as SEAMS    # the airport seam and the bank seam (federation stage F0)
from .xmath import xexp, xlog, xpow, xerf, xerfc, psum as sum    # to-do 452: the game's own mathematics and adding up


def data_directory():
    return os.path.join(ROOT, "data")


def _read_json(name):
    with open(os.path.join(data_directory(), name), encoding="utf-8") as f:
        return json.load(f)


def load_static_data():
    airports = _read_json("airports.json")
    types = _read_json("aircraft.json")
    cpi_table = {int(k): float(v) for k, v in _read_json("cpi.json").items()}
    cat = {t["Type"]: t for t in types}
    # build 55 (to-do 56): data/aircraft.json is the whole catalogue; a game offers the types its config names
    # (apply_catalogue), the classic twelve until then
    S.data = {"Airports": {a["Code"]: a for a in airports},
              "Catalogue": cat,
              "AircraftTypes": {t: v for t, v in cat.items() if t in DEFAULT_TYPES},
              "CPI": cpi_table,
              # to-do 458 (build 79): the airlines' price of fuel by year, US cents per gallon (data/fuel_price.json)
              "Fuel": {int(k): float(v) for k, v in (_read_json("fuel_price.json").get("Prices") or {}).items()}
              if os.path.exists(os.path.join(data_directory(), "fuel_price.json")) else {},
              # to-do 460 (build 80): the US airlines' compensation per full-time employee by year (data/labor_cost.json)
              "Labor": {int(k): float(v) for k, v in (_read_json("labor_cost.json").get("PerEmployee") or {}).items()}
              if os.path.exists(os.path.join(data_directory(), "labor_cost.json")) else {},
              # to-do 442 (build 76): the USA's real income per head by year, 1946 = 1 (Maddison 2023)
              "USIncome": {int(k): float(v) for k, v in _read_json("us_income.json")["Index"].items()},
              # to-do 446 (build 76): demand between regions scaled to history, by flow (tools/border_factors_446.py)
              "BorderFactors": {f: sorted((int(y), float(v)) for y, v in pts.items())
                                for f, pts in (_read_json("border_factors.json").get("Flows") or {}).items()}
              if os.path.exists(os.path.join(data_directory(), "border_factors.json")) else {},
              # to-do 467: the same, fitted with Demand "IncomeThreshold" (data/border_factors_income.json)
              "BorderFactorsIncome": {f: sorted((int(y), float(v)) for y, v in pts.items())
                                      for f, pts in (_read_json("border_factors_income.json").get("Flows") or {}).items()}
              if os.path.exists(os.path.join(data_directory(), "border_factors_income.json")) else {}}
    S.distance_cache = {}
    S.market_cache = {}
    _regions_cache.clear()
    _name_index.clear()
    return len(airports)


# build 48 (to-do 115): a shuffled world for testing airport-buying policies. Each airport keeps its place, region and
# opening year; the population and income series that make its demand (and its landing-rights price) are dealt out at
# random, within each region (WorldShuffle "region") or across the world ("world"), from the game's own WorldSeed.
# Fuel stops (WorldFixed) and airports that open after the start keep their own numbers. "off" is the real world.
WORLD_MODES = ("off", "region", "world")
WORLD_LABELS = {"off": "real world", "region": "shuffled within regions", "world": "shuffled worldwide"}


def world_mode():
    m = S.config.get("WorldShuffle", "off") if isinstance(S.config, dict) else "off"
    return m if m in WORLD_MODES else "off"


def apply_world():
    """deal the airports' (Pop, Income) pairs out by S.config's WorldShuffle and WorldSeed; called after the static
    data is loaded (new game and load). Each shuffled airport records where its numbers came from (DemandOf)"""
    import random
    aps = S.data["Airports"]
    for a in aps.values():
        a.pop("DemandOf", None)
    S.data.pop("RealSeries", None)
    nyc = S.config.get("LandingRights", {}).get("BaselineCity", "NYC") if isinstance(S.config, dict) else "NYC"
    S.data["BaselinePop"] = list(aps[nyc]["Pop"]) if nyc in aps else None
    S.data["BaselineIncome"] = list(aps[nyc]["Income"]) if nyc in aps else None     # to-do 257: prices by market
    mode = world_mode()
    if mode == "off":
        return {}
    dealt = deal_world(mode, S.config.get("WorldSeed", 1), start_year(), S.config.get("WorldFixed", []))
    vals = {c: (aps[c]["Pop"], aps[c]["Income"]) for c in dealt}
    moved = {}
    for c in sorted(dealt):
        f = dealt[c]
        S.data.setdefault("RealSeries", {})[c] = vals[c]      # to-do 259: Other Airlines measure against the real world
        aps[c]["Pop"], aps[c]["Income"] = vals[f]
        if f != c:
            aps[c]["DemandOf"] = f
            moved[c] = f
    S.market_cache = {}
    return moved


def deal_world(mode, seed, start, fixed, series=None):
    """{airport: the airport whose (Pop, Income) it is dealt} for a shuffled world (mode "region" or "world") from world seed
    `seed`, for a game starting in year `start`; fixed: the airports that keep their own (WorldFixed). series(code) gives an
    airport's real (Pop, Income) (default: as loaded). Build 74h split it out of apply_world (same deal), so the Game page
    can show each home choice's market before a game starts (to-do 317)"""
    import random
    aps = S.data["Airports"]
    series = series or (lambda c: (aps[c]["Pop"], aps[c]["Income"]))
    fixed = set(fixed or [])
    movable = sorted(c for c, a in aps.items() if c not in fixed and a["Opens"] <= start
                     and series(c)[0][0][0] <= start + 10 and series(c)[1][0][0] <= start + 10)
    groups = {}
    for c in movable:
        groups.setdefault(aps[c]["Region"] if mode == "region" else "World", []).append(c)
    rng = random.Random(int(seed))
    out = {}
    for g in sorted(groups):
        codes = groups[g]
        src = list(codes)
        rng.shuffle(src)
        for c, f in zip(codes, src):
            out[c] = f
    return out


def preview_markets(mode, seed, start, fixed):
    """build 74h (to-do 317, Richard 13 Nov 2026: "I like showing market size beside every home choice in a shuffled
    world"): {airport: market (market_size's measure)} at the start of a game beginning in year `start`, in the world that
    mode and world seed `seed` would deal (whatever the game in progress was dealt)"""
    return {c: v["Market"] for c, v in preview_world(mode, seed, start, fixed).items()}


def preview_world(mode, seed, start, fixed):
    """build 74z (to-do 384, Richard 14 Nov 2026: "I want to see whether the game will be of interest before I start it"):
    {airport: {"Pop" (thousands), "Income", "Market", "From" (the airport whose numbers it is dealt, None when its own)}} at
    the start of a game beginning in year `start`, in the world that mode and world seed `seed` would deal"""
    t = float(start)
    src = deal_world(mode, seed, start, fixed, series=real_series) if mode in ("region", "world") else {}
    g = us_growth(t)
    out = {}
    for c in airport_codes():
        f = src.get(c, c)
        pop, inc = real_series(f)
        pk, ic = pop_at(pop, t), ratio_at(inc, t) * g
        out[c] = {"Pop": pk, "Income": ic, "Market": pk * xpow(ic, income_power()), "From": f if f != c else None}
    return out


def world_label():
    m = world_mode()
    return WORLD_LABELS[m] + ("" if m == "off" else ", world seed %d" % int(S.config.get("WorldSeed", 1)))


def default_config():
    return _read_json("config.json")


def airport(code):
    return S.data["Airports"][code]


def airport_exists_q(code):
    return isinstance(code, str) and code in S.data["Airports"]


def airport_codes():
    return list(S.data["Airports"].keys())


def airport_label(code):
    return code + " " + airport(code)["Name"] if airport_exists_q(code) else code


# ---------- build 44 (to-do 91): airports by name as well as by code ----------
_name_index = {}


def norm_name(s):
    """a name as compared: capitals, periods and extra spaces do not matter ("St. Petersburg" = "st petersburg")"""
    return " ".join(str(s).replace(".", " ").replace("_", " ").split()).lower()


def airport_name_index():
    """{normalized name: code}: each airport's full name and, for a name with a second name in parentheses such as
    "Ponta Delgada (Azores)", each of its two parts ("Ponta Delgada", "Azores")"""
    if not _name_index and S.data:
        for code, a in S.data["Airports"].items():
            name = a["Name"]
            keys = [name]
            if "(" in name and name.endswith(")"):
                keys += [name.split("(", 1)[0], name.split("(", 1)[1][:-1]]
            for k in keys:
                _name_index.setdefault(norm_name(k), code)
    return _name_index


def airport_code_of(text):
    """the airport a code or a name stands for, or None"""
    t = str(text).strip()
    if airport_exists_q(t.upper()):
        return t.upper()
    return airport_name_index().get(norm_name(t))


def name_and_code(code):
    """New Orleans (MSY); Ponta Delgada, Azores (PDL)"""
    if not airport_exists_q(code):
        return code
    name = airport(code)["Name"]
    if "(" in name and name.endswith(")"):
        name = name.split("(", 1)[0].strip() + ", " + name.split("(", 1)[1][:-1]
    return "%s (%s)" % (name, code)


def airport_suggestions(text, n=3):
    """the airports whose names (or codes) come closest to a mistyped one, as "Helsinki (HEL)" """
    import difflib
    idx = airport_name_index()
    words = list(idx) + [c.lower() for c in airport_codes()]
    out = []
    for m in difflib.get_close_matches(norm_name(text), words, n=n + 2, cutoff=0.6):
        c = idx.get(m) or m.upper()
        if c not in out:
            out.append(c)
    return [name_and_code(c) for c in out[:n]]


# build 55 (to-do 56): the twelve types every game had up to build 54 (the test games and the computers' baselines use
# them); a game made with another choice saves it as Aircraft.Offered
CLASSIC_TYPES = ("DC-3", "DC-4", "DC-6", "Viscount", "B707", "Electra", "B720", "B737", "B747", "B757", "A320", "A330")
# build 58a (Richard 5 Nov): a new game offers the classic twelve and the DC-9-10, so a short-haul type is on sale from
# 1965 to 1968 (the Viscount's sales end in 1964, the B737's begin in 1969); it plays no part before 1965
DEFAULT_TYPES = CLASSIC_TYPES + ("DC-9-10",)


def catalogue():
    """every type in data/aircraft.json, offered in this game or not"""
    if not S.data:
        load_static_data()
    return S.data.get("Catalogue") or S.data["AircraftTypes"]


def offered_setting(c=None):
    """the type names a game's config offers (a config without Aircraft.Offered: the classic twelve and, from build 58a,
    the DC-9-10)"""
    c = S.config if c is None else c
    off = (c.get("Aircraft") or {}).get("Offered") if isinstance(c, dict) else None
    return [t for t in off if t in catalogue()] if isinstance(off, list) else list(DEFAULT_TYPES)


def required_types(c=None):
    """types a game cannot leave out: the aircraft each airline starts with (DC-3; DC-4 for some Regional territories)"""
    from . import regional as RG
    c = S.config if c is None else c
    out = ["DC-3"]
    reg = (c.get("Regional") or {}).get("StartingAircraft") if isinstance(c, dict) else None
    out += [t for t in (reg or RG.DEFAULTS.get("StartingAircraft", {})).values() if t not in out]
    return [t for t in out if t in catalogue()]


def apply_catalogue():
    """the game's own aircraft types: those its config offers, the starting types, and any type an airline owns or has
    on order (a save made with more types still loads). Catalogue order, so the classic twelve play as before."""
    want = set(offered_setting()) | set(required_types())
    want |= {a["Type"] for a in (S.aircraft or {}).values()} if isinstance(S.aircraft, dict) else set()
    ords = S.orders.values() if isinstance(S.orders, dict) else (S.orders or [])
    want |= {o["Type"] for o in ords if isinstance(o, dict) and "Type" in o}
    S.data["AircraftTypes"] = {t: v for t, v in catalogue().items() if t in want}
    return list(S.data["AircraftTypes"])


def aircraft_type(t):
    return S.data["AircraftTypes"][t]


def aircraft_type_names():
    return list(S.data["AircraftTypes"].keys())


def aircraft_role(t):
    """build 41 (to-do 72): "short" or "long" haul, from the type's Role in data/aircraft.json (a type without one: long
    haul beyond 2,400 miles of range)"""
    ty = aircraft_type(t)
    r = str(ty.get("Role", "")).lower()
    return r if r in ("short", "long") else ("long" if ty["Range"] > 2400 else "short")


def start_year():
    return S.config["StartDate"][0]


# build 57 (to-do 162): the year the model's dollars and growth are measured from. data/config.json's money is in 1946
# dollars, and travel and incomes grow from 1946, whatever year a game starts in; until build 57 every game started in
# 1946 and these were measured from the game's start, which made a game started in 1965 charge 1946 fares and pay 1946
# prices for landing rights while its aircraft cost 1965 dollars
MODEL_YEAR = 1946


# ---------- inflation ----------
def cpi_value(y):
    tbl = S.data["CPI"]
    if y in tbl:
        return tbl[y]
    lo, hi = min(tbl), max(tbl)
    if y < lo:
        return tbl[lo]
    return tbl[hi] * xpow(1 + cfg("Economy", "InflationAfterData"), y - hi)


def price_level(y):
    """price level of year y relative to 1946, the year of data/config.json's dollars (build 57: was the start year)"""
    return cpi_value(y) / cpi_value(MODEL_YEAR)


# ---------- population and income ----------
def interp_log(pts, t):
    """log-linear interpolation through [[t1, v1], [t2, v2], ...]; outside the range the nearest
    segment's growth rate is extended"""
    n = len(pts)
    if n == 1:
        return float(pts[0][1])
    if t <= pts[0][0]:
        k = 0
    elif t >= pts[-1][0]:
        k = n - 2
    else:
        k = max(i for i in range(n - 1) if pts[i][0] <= t)
    t1, v1 = pts[k]
    t2, v2 = pts[k + 1]
    return float(v1 * xexp(xlog(v2 / v1) * (t - t1) / (t2 - t1)))


def pop_at(pts, t):
    """to-do 442 (Richard 23 Nov 2026): people at time t from a population series: log-linear between its points; before
    the first, its first segment's growth carried back; after the last, its last segment's growth fading away, halving every
    Economy "GrowthHalfLifeYears" (15) years, so no city grows at its post-war rate for ever (until build 75z the last
    segment's growth went on unchanged: Tokyo had 76 million people in 2047)"""
    if len(pts) < 2 or t <= pts[-1][0]:
        return interp_log(pts, t)
    (t1, v1), (t2, v2) = pts[-2], pts[-1]
    g = xlog(v2 / v1) / (t2 - t1)
    h = float((S.config.get("Economy") or {}).get("GrowthHalfLifeYears", 15) if isinstance(S.config, dict) else 15)
    if h <= 0:
        return float(v2)
    k = xlog(2.0) / h
    return float(v2 * xexp(g * (1.0 - xexp(-k * (t - t2))) / k))


def ratio_at(pts, t):
    """to-do 442: a city's income relative to the USA of the same year: log-linear between the series' points, held at the
    first or last point beyond them (until build 75z the end segments' trends went on, so Seoul and Hong Kong became twice as
    rich per head as New York)"""
    if t <= pts[0][0]:
        return float(pts[0][1])
    if t >= pts[-1][0]:
        return float(pts[-1][1])
    return interp_log(pts, t)


def us_growth(t):
    """to-do 442: the USA's real income per head at time t, 1946 = 1: Maddison 2023 to its last year (2022), then Economy
    "USRealGrowth" per year (until build 75z: USRealGrowth from 1946 on)"""
    tbl = S.data.get("USIncome") or {}
    g = 1 + cfg("Economy", "USRealGrowth")
    if not tbl:
        return xpow(g, t - MODEL_YEAR)
    lo, hi = min(tbl), max(tbl)
    if t <= lo:
        return tbl[lo]
    if t >= hi:
        return tbl[hi] * xpow(g, t - hi)
    y = int(math.floor(t))
    return tbl[y] * xpow(tbl[y + 1] / tbl[y], t - y)


def real_series(code):
    """to-do 259: the airport's own (Pop, Income) series, whatever a shuffled world dealt it"""
    r = (S.data.get("RealSeries") or {}).get(code)
    return r if r else (airport(code)["Pop"], airport(code)["Income"])


def city_population(code, t, real=False):
    """people (thousands) at time t; real (to-do 259): the airport's own, not those a shuffled world dealt it"""
    return pop_at(real_series(code)[0] if real else airport(code)["Pop"], t)


def city_income(code, t, real=False):
    """real income per head, relative to the USA in 1946 (build 57: growth counted from 1946, not the start year); real
    (to-do 259): the airport's own, not that a shuffled world dealt it"""
    return ratio_at(real_series(code)[1] if real else airport(code)["Income"], t) * us_growth(t)


def airport_open_q(code, y):
    return y >= airport(code)["Opens"]


# expected population growth over a fixed span (Config "GrowthSpan", default 1950-2000), from the same
# population table that drives demand; airports that open later are measured from their opening year
def growth_span():
    return S.config.get("GrowthSpan", [1950, 2000])


def growth_start_year(code):
    return max(growth_span()[0], airport(code)["Opens"])


def airport_growth(code):
    return city_population(code, float(growth_span()[1])) / city_population(code, float(growth_start_year(code)))


def growth_label(code):
    s = "x%.1f" % airport_growth(code)
    if growth_start_year(code) > growth_span()[0]:
        s += " (from %d)" % growth_start_year(code)
    return s


_regions_cache = []


def regions():
    if not _regions_cache:
        _regions_cache.extend(sorted({a["Region"] for a in S.data["Airports"].values()}))
    return _regions_cache


def cycle_factor(code):
    return xexp(S.economy["Cycle"].get(airport(code)["Region"], 0.0))


def step_business_cycle():
    rho = cfg("Economy", "CyclePersistence")
    s = cfg("Economy", "CycleShock")
    new = {}
    for r in regions():
        new[r] = rho * S.economy["Cycle"].get(r, 0.0) + s * rng_normal()
    S.economy["Cycle"] = new


# ---------- landing rights (spec 3-e, 3-g) ----------
def landing_rights_price(code, yr=None):
    """dollars for landing rights at code in year yr: asked of whoever answers for airports (seams.py; the classic rule is
    _classic_landing_rights_price)"""
    return SEAMS.airports().access_price(code, yr)


def _classic_landing_rights_price(code, yr=None):
    """dollars for landing rights at code in year yr (default this year): BaselinePrice times the airport's size against
    the baseline city's (real New York's numbers, wherever a shuffled world dealt them), at that year's prices, at least
    MinimumPrice. To-do 257 (Richard, 12 Nov 2026): the size is the market, people times income^1.5 (config LandingRights
    PriceBy "market", the default; build 74y, to-do 383), so a big but poor city is cheap and a rich one dear; PriceBy "population" is the
    rule before to-do 257, people only"""
    if yr is None:
        yr = current_year()
    lr = cfg("LandingRights")
    t = yr if lr.get("UpdatePopulationRatioYearly") is True else MODEL_YEAR
    # build 48 (to-do 115): prices are measured against the real baseline city's numbers, wherever they were dealt
    base = S.data.get("BaselinePop") or airport(lr["BaselineCity"])["Pop"]
    ratio = city_population(code, float(t)) / pop_at(base, float(t))
    if price_by() == "market":
        # the US real growth of city_income is the same for both cities, so the raw income series are compared
        # build 74y (to-do 383, Richard 14 Nov 2026): income counts to the power the demand formula gives it
        # (Demand.IncomeElasticity, 1.5), as in market_size
        inc = S.data.get("BaselineIncome") or airport(lr["BaselineCity"])["Income"]
        ratio *= xpow(ratio_at(airport(code)["Income"], float(t)) / ratio_at(inc, float(t)), income_power())
    return float(round(max(lr["MinimumPrice"], lr["BaselinePrice"] * ratio) * price_level(yr)))


PRICE_BY = ("market", "population")


def price_by():
    """to-do 257: what landing-rights prices follow: "market" (people times income^1.5, data.market_size; the default) or "population" (people only)"""
    v = (S.config.get("LandingRights") or {}).get("PriceBy", "market") if isinstance(S.config, dict) else "market"
    return v if v in PRICE_BY else "market"


def income_power():
    """build 74y (to-do 383): the power of income in an airport's market, the demand formula's (Demand.IncomeElasticity)"""
    return float((S.config.get("Demand") or {}).get("IncomeElasticity", 1.5)) if isinstance(S.config, dict) else 1.5


def income_threshold_on():
    """to-do 467 (Richard 26 Nov 2026: "Please DO insert the new demand formula with a switch to allow testing, but please
    default it to ON"): Demand "IncomeThreshold" (true): people fly once their income is above Demand "FlyerIncome", so an
    airport's travellers are its people times the share of them above that income (flyer_share), in place of income to the
    power Demand "IncomeElasticity" and the yearly Demand "TravelTrend"; false is the formula before to-do 467"""
    return bool((S.config.get("Demand") or {}).get("IncomeThreshold", False)) if isinstance(S.config, dict) else False


_SIGMA = {}


def gini_sigma(g):
    """the spread (standard deviation of log income) of a lognormal income distribution with Gini index g: the s with
    xerf(s / 2) = g, by halving (60 steps, so the same in every version)"""
    g = min(0.95, max(0.01, float(g)))
    s = _SIGMA.get(g)
    if s is None:
        lo, hi = 0.0, 8.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if xerf(0.5 * mid) < g:
                lo = mid
            else:
                hi = mid
        s = _SIGMA[g] = 0.5 * (lo + hi)
    return s


def _table_at(v, t):
    """a number, or [[year, value], ...] read straight between the years and held before the first and after the last"""
    if not isinstance(v, list):
        return float(v)
    if t <= v[0][0]:
        return float(v[0][1])
    if t >= v[-1][0]:
        return float(v[-1][1])
    for (y0, g0), (y1, g1) in zip(v, v[1:]):
        if y0 <= t <= y1:
            return float(g0) + (float(g1) - float(g0)) * (t - y0) / (y1 - y0)
    return float(v[-1][1])


def region_gini(region, t):
    """to-do 467: the Gini index of income in a region at time t, from Demand "Gini" (a number, or [[year, Gini], ...]
    read straight between the years and held before the first and after the last; North America follows the US Census
    Bureau's family incomes, table F-4; the others are the World Bank's earliest figures). 0.40 for a region not listed"""
    v = ((S.config.get("Demand") or {}).get("Gini") or {}).get(region, 0.40) if isinstance(S.config, dict) else 0.40
    return _table_at(v, t)


def _lognormal_share(income, t, region):
    s = gini_sigma(region_gini(region, t))
    thr = float((S.config.get("Demand") or {}).get("FlyerIncome", 2.37))
    z = (xlog(thr) - xlog(income) + 0.5 * s * s) / s
    return 0.5 * xerfc(z / math.sqrt(2.0))


def flyer_share(income, t, region):
    """to-do 467: the share of a city's people whose income is above Demand "FlyerIncome" (relative to the US income per
    head of 1946, like city_income), when incomes spread lognormally around the city's income per head `income` with its
    region's Gini (Demand "FlyerShare" overrides that for a region whose incomes were measured). 2.37 is the income above
    which 25% of Americans were in 1977, the year the Gallup survey for the Air Transport Association found 25% of adults
    had flown in the past year"""
    if income <= 0:
        return 0.0
    meas = ((S.config.get("Demand") or {}).get("FlyerShare") or {}).get(region) if isinstance(S.config, dict) else None
    if meas:
        # a region with a measured income distribution (North America: the US Census Bureau's family incomes, tables F-1,
        # the share of families above $108,000 a year in 2025 dollars): that share at the US income of the year, and a
        # city at another income by the lognormal shares' ratio
        us = us_growth(t)
        return _table_at(meas, t) * _lognormal_share(income, t, region) / _lognormal_share(us, t, region)
    return _lognormal_share(income, t, region)


def income_term(income, t, region):
    """to-do 467: what an airport's income adds to its travellers: income to the power Demand "IncomeElasticity" (the
    formula before to-do 467), or with Demand "IncomeThreshold" its share of people above the flyers' income against that
    of the USA in 1946 (so a city at the 1946 US income counts 1, as before)"""
    if not income_threshold_on():
        return xpow(income, income_power())
    return flyer_share(income, t, region) / flyer_share(1.0, float(MODEL_YEAR), "NorthAmerica")


def market_size(code, t):
    """to-do 257 (Richard, 12 Nov 2026): an airport's market: what the map's circles show and, by default, what landing
    rights cost. Build 74y (to-do 383, Richard 14 Nov 2026): its people (thousands) times their income (relative to the
    USA in 1946) to the power 1.5 (Demand.IncomeElasticity), so it is in proportion to the travellers the airport makes:
    the demand between two airports is the square root of the product of their markets, times the distance's terms. A
    city of a million people at the 1946 US income is 1,000; a city of the same people at 0.3 of it is 164"""
    return city_population(code, t) * xpow(city_income(code, t), income_power())


def circle_reference(sizeby="market"):
    """to-do 436 (Richard 22 Nov 2026: "I would like to use 1946 as the size basis for all starting years, so that if I
    start a game in a later year I'll see larger starting circles"): the market (or people) the Map draws at its standard
    circle size: the largest of the real world's airports in 1946, whatever year the game starts in and whatever a
    shuffled world dealt. Until then it was the largest at the game's start, so every game's first map looked alike"""
    t = float(MODEL_YEAR)
    best = 0.0
    for k in airport_codes():
        if airport(k)["Opens"] > MODEL_YEAR:
            continue
        pop, inc = real_series(k)
        v = pop_at(pop, t)
        if sizeby == "market":
            v *= xpow(ratio_at(inc, t), income_power())
        best = max(best, v)
    return best or 1.0


def circle_size():
    """to-do 436 (Richard 22 Nov 2026: "Make the market-size baseline circle larger or smaller"): Map.CircleSize, how many
    times its standard width the Map draws every airport's circle (1; from 0.25 to 4)"""
    try:
        v = float(((S.config or {}).get("Map") or {}).get("CircleSize", 1.0))
    except (TypeError, ValueError):
        v = 1.0
    return min(4.0, max(0.25, v))


def rights_delay_months(date):
    """months until landing rights bought on `date` can be used: asked of whoever answers for airports (seams.py)"""
    return SEAMS.airports().access_delay_months(date)


def _classic_rights_delay_months(date):
    rd = cfg("RightsDelay")
    k = month_index(date)
    if k <= rd["InitialMonths"]:
        return rd["InitialDelay"]
    return min(rd["MaxDelay"], rd["InitialDelay"] + k - rd["InitialMonths"])


# ---------- aircraft money ----------
def aircraft_price(typ, yr=None):
    if yr is None:
        yr = current_year()
    t = aircraft_type(typ)
    return float(round(t["Price"] * cpi_value(max(yr, t["PriceYear"])) / cpi_value(t["PriceYear"])))


def aircraft_available_q(typ, yr):
    """on sale in year yr: from its Release year to its LastSale year (build 58, to-do 173, Richard: the historical last
    year of new deliveries, data/aircraft.json; none: still built). Aircraft already owned go on flying."""
    t = aircraft_type(typ)
    return t["Release"] <= yr <= (t.get("LastSale") or 9999)


def last_sale_year(typ):
    return aircraft_type(typ).get("LastSale")


def available_types(yr):
    return [t for t in aircraft_type_names() if aircraft_available_q(t, yr)]


def type_announcements(yr, mo):
    """new aircraft types announced in month (yr, mo) (build 32, to-do 24): ("soon", type) six months before the type
    can be ordered (July of the year before its Release year) and ("now", type) in the month it can (January)"""
    out = []
    for t in aircraft_type_names():
        rel = aircraft_type(t)["Release"]
        if (yr, mo) == (rel - 1, 7):
            out.append(("soon", t))
        elif (yr, mo) == (rel, 1):
            out.append(("now", t))
        elif last_sale_year(t) and (yr, mo) == (last_sale_year(t), 1):
            out.append(("last", t))      # build 58 (to-do 173): the last year it can be ordered
    return out


def type_announcement_text(kind, t):
    a = aircraft_type(t)
    spec = "%d mph, range %s miles, capacity %d units (%d economy seats)" % (a["Speed"], format(a["Range"], ","), a["Capacity"], a["Capacity"])
    # build 74q (to-do 367, naive bots): the price and the wait for delivery, so a player can plan for it
    money = "about %s each at %d prices, delivered about %d months after ordering, %s per month built for all airlines" % (
        fmt_money(aircraft_price(t, max(current_year(), a["Release"]))), max(current_year(), a["Release"]), lead_months(t),
        "{:,}".format(monthly_production(t)) if monthly_production(t) < INF else "any number")
    if kind == "soon":
        return "New aircraft coming: the %s can be ordered from January %d (%s; %s)." % (t, a["Release"], spec, money)
    if kind == "last":
        return ("Last year for the %s: it can be ordered until the end of %d, when the last new ones were delivered; "
                "those already flying go on flying." % (t, a["LastSale"]))
    return "New aircraft available: the %s can be ordered from this month (%s; %s)." % (t, spec, money)


def cost_scale(typ, yr):
    t = aircraft_type(typ)
    return cpi_value(max(yr, t["PriceYear"])) / cpi_value(t["PriceYear"]) * (1 + cfg("Aircraft", "IndirectCostFactor"))


# ---------- fuel (to-do 458, build 79) ----------
def fuel_history_q():
    """True when fuel follows its historical price (Economy FuelPrices "history", the default); "cpi" keeps the rule of
    builds up to 78: the whole hourly cost follows the consumer price index, as a game saved before build 79 does"""
    return str((S.config.get("Economy") or {}).get("FuelPrices") or "cpi").lower() == "history" and bool(S.data.get("Fuel"))


def fuel_price(y):
    """the airlines' price of jet fuel in year y, dollars per gallon (data/fuel_price.json); before the table its first
    year, after it the last year carried on with the consumer price index"""
    tbl = S.data.get("Fuel") or {}
    if not tbl:
        return None
    y = int(y)
    if y in tbl:
        return tbl[y] / 100.0
    lo, hi = min(tbl), max(tbl)
    if y < lo:
        return tbl[lo] / 100.0
    return tbl[hi] / 100.0 * cpi_value(y) / cpi_value(hi)


def fuel_cost_hour(t, yr):
    """dollars of fuel a type t (its data) burns in a block hour in year yr: FuelGPH gallons, at the year's price; piston
    types burn aviation gasoline (Fuel "avgas"), dearer by Economy AvgasFactor"""
    p = fuel_price(yr)
    if p is None or not t.get("FuelGPH"):
        return 0.0
    k = float((S.config.get("Economy") or {}).get("AvgasFactor") or 1.3) if str(t.get("Fuel", "jet")).lower() == "avgas" else 1.0
    return float(t["FuelGPH"]) * p * k


def labor_history_q():
    """True when the rest of the hourly cost (crew and maintenance) follows airline pay in history (Economy LaborCosts
    "history", new games since build 80); "cpi", or a game saved before build 80, keeps the consumer price index"""
    return str((S.config.get("Economy") or {}).get("LaborCosts") or "cpi").lower() == "history" and bool(S.data.get("Labor"))


def labor_level(y):
    """the airlines' pay per full-time employee in year y (data/labor_cost.json); before the table its first year moved
    with the consumer price index, after it the last year moved with the index"""
    tbl = S.data.get("Labor") or {}
    y = int(y)
    if y in tbl:
        return tbl[y]
    lo, hi = min(tbl), max(tbl)
    k = lo if y < lo else hi
    return tbl[k] * cpi_value(y) / cpi_value(k)


def rest_scale(py, y):
    """how much the non-fuel part of an hourly cost priced in year py has grown by year y: the consumer price index, or,
    with airline pay followed (build 80, to-do 460), Economy LaborShare (0.7) of it with airline pay and the rest
    (parts and materials) with the index"""
    ratio = cpi_value(y) / cpi_value(py)
    if not labor_history_q():
        return ratio
    share = float((S.config.get("Economy") or {}).get("LaborShare", 0.7))
    return share * labor_level(y) / labor_level(py) + (1.0 - share) * ratio


def hourly_cost_of(t, yr):
    """flying cost of a block hour of type t (its data) in year yr, with overheads. HourlyCost is crew, fuel and
    maintenance in the type's PriceYear dollars. Since build 79 (to-do 458) its fuel part follows the historical price
    of fuel and the rest the consumer price index; with FuelPrices "cpi" the whole of it follows the index. Since build
    80 (to-do 460) the rest follows airline pay in part (rest_scale)."""
    py = t["PriceYear"]
    y = max(int(yr), py)
    ratio = cpi_value(y) / cpi_value(py)
    ind = 1 + cfg("Aircraft", "IndirectCostFactor")
    if not fuel_history_q() or not t.get("FuelGPH"):
        return t["HourlyCost"] * (rest_scale(py, y) if labor_history_q() else ratio) * ind
    fuel0 = fuel_cost_hour(t, py)
    rest = max(0.0, t["HourlyCost"] - fuel0)
    return (rest * rest_scale(py, y) + fuel_cost_hour(t, y)) * ind


def fuel_share(t, yr):
    """the share of fuel in type t's hourly cost in year yr (0 when fuel is not followed)"""
    if not fuel_history_q() or not t.get("FuelGPH"):
        return 0.0
    h = hourly_cost_of(t, yr)
    return fuel_cost_hour(t, max(int(yr), t["PriceYear"])) * (1 + cfg("Aircraft", "IndirectCostFactor")) / h if h > 0 else 0.0


def mail_pay(miles, yr):
    """air mail pay (Economy MailPay): dollars a scheduled flight of `miles` aircraft-miles earns in year yr, from
    "CentsPerAircraftMile" ([[year, cents in the dollars of the year], ...], straight between its years, held at the ends);
    0 with MailPay off. The table is the CAB's mail revenue (subsidy included) per revenue aircraft-mile of the US
    scheduled domestic airlines, 1946-1960"""
    mp = cfg("Economy").get("MailPay") or {}
    tbl = mp.get("CentsPerAircraftMile") or []
    if not mp.get("Enabled") or not tbl or miles <= 0:
        return 0.0
    y = float(yr)
    c = tbl[-1][1]
    if y <= tbl[0][0]:
        c = tbl[0][1]
    else:
        for (y0, c0), (y1, c1) in zip(tbl, tbl[1:]):
            if y0 <= y <= y1:
                c = c0 + (c1 - c0) * (y - y0) / (y1 - y0)
                break
    return miles * c / 100.0


def aging_settings():
    """to-do 179 (Richard 10 Dec 2026): Aircraft Aging: maintenance rising with an aircraft's age; {} when off or in a game
    saved before it existed"""
    a = (S.config.get("Aircraft") or {}).get("Aging") or {}
    return a if a.get("Enabled") else {}


def maintenance_curve(n, growth):
    """maintenance per flight hour of an aircraft n whole years old, as a multiple of a new one's: each year of age
    multiplies it by 1 + the growth rate of that year (growth: [[from age, rate], ...], the last row whose age is reached
    applies). Whole years and plain products, so that Python and the C++ engine agree to the last digit"""
    r = 1.0
    for k in range(max(0, int(n))):
        g = 0.0
        for a0, rate in growth:
            if k >= a0:
                g = float(rate)
        r *= 1.0 + g
    return r


def reference_age(typ):
    """to-do 179 (Richard 10 Dec 2026, option 2): the age in whole years of the aircraft whose costs type typ's hourly
    cost stands for. With ReferenceAge "by_type" (new games): its fleet's age in ReferenceYear (1965), the year the types'
    costs were matched to history: ReferenceYear less the middle of its deliveries up to then (Release to LastSale, at most
    ReferenceYear), rounded down; a type first delivered after ReferenceYear takes LaterTypeAge (3). A number: every type
    the same"""
    a = aging_settings()
    r = a.get("ReferenceAge", 6)
    if r != "by_type":
        return int(r)
    y = int(a.get("ReferenceYear", 1965))
    t = aircraft_type(typ) if typ is not None else {}
    rel = t.get("Release")
    if rel is None or int(rel) > y:
        return int(a.get("LaterTypeAge", 3))
    last = t.get("LastSale")
    last = y if last is None else min(int(last), y)
    return (2 * y - int(rel) - last) // 2


def age_cost_factor(age, typ=None):
    """to-do 179: how much the crew-and-maintenance part of an hourly cost is multiplied by for an aircraft of type typ
    `age` whole years old: 1 + MaintenanceShare x (its maintenance against an aircraft of the type's reference age, less
    1); 1 when Aging is off or age is None. Rates by age: RAND (M. Dixon, The Maintenance Costs of Aging Aircraft,
    MG-486, 2006, research brief RB-206): 17.6% per year for the first 6 years (coming off the maker's warranty), 3.5% per
    year to 12, 0.7% per year after"""
    a = aging_settings()
    if not a or age is None:
        return 1.0
    growth = a.get("GrowthByAge") or [[0, 0.176], [6, 0.035], [12, 0.007]]
    ref = maintenance_curve(reference_age(typ), growth)
    return 1.0 + float(a.get("MaintenanceShare", 0.45)) * (maintenance_curve(age, growth) / ref - 1.0)


def aircraft_age_years(aid, date):
    """whole years since aircraft aid was first delivered (a used aircraft keeps its age), on date; None when unknown"""
    a = S.aircraft.get(aid)
    if not a or not a.get("Purchased"):
        return None
    y1, m1, d1 = a["Purchased"][:3]
    y2, m2, d2 = date[:3]
    return max(0, y2 - y1 - (1 if (m2 < m1 or (m2 == m1 and d2 < d1)) else 0))


def hourly_cost(typ, yr, age=None):
    """flying cost of a block hour of type typ in year yr; with age (whole years, to-do 179) and Aircraft Aging on, the
    crew-and-maintenance part is that of an aircraft of that age (age_cost_factor); fuel does not change with age"""
    t = aircraft_type(typ)
    h = hourly_cost_of(t, yr)
    f = age_cost_factor(age, typ)
    if f == 1.0:
        return h
    fuel = 0.0
    if fuel_history_q() and t.get("FuelGPH"):
        fuel = fuel_cost_hour(t, max(int(yr), t["PriceYear"])) * (1 + cfg("Aircraft", "IndirectCostFactor"))
    return fuel + (h - fuel) * f


def policies_weigh_age():
    """to-do 544 (Richard 13 Dec 2026): with Aircraft Aging on, Replace and Choose count the higher crew and maintenance
    of older aircraft (and the lower of new ones); Aging.PoliciesWeighAge false leaves them as before"""
    a = aging_settings()
    return bool(a) and a.get("PoliciesWeighAge", True) is not False


def renew_same_type():
    """to-do 544: Replace may renew an aircraft with a new one of its own type for the crew and maintenance saved
    (Aging.RenewSameType, off unless set true), when policies weigh age. Off by default: in round 280 renewing kept
    propeller fleets young into the jet age, so jets replaced them later, and net worth in 1975 was about 13% lower"""
    return policies_weigh_age() and aging_settings().get("RenewSameType", False) is True


def age_saving(typ, yr, age, fly):
    """to-do 544: what an aircraft of type typ `age` years old saves per month against the type's hourly cost (that of an
    aircraft of its reference age) when its flights cost fly per month at that hourly cost: fly x (1 - its own hourly cost
    over the type's). Negative for an aircraft older than the reference age. 0 when policies do not weigh age"""
    if not fly or not policies_weigh_age():
        return 0.0
    h = hourly_cost(typ, yr)
    return fly * (h - hourly_cost(typ, yr, age)) / h


def departure_cost(typ, yr, code=None):
    """what a departure of type typ costs in year yr (at airport code, where the caller knows it): asked of whoever
    answers for airports (seams.py)"""
    return SEAMS.airports().departure_fee(typ, yr, code)


def _classic_departure_cost(typ, yr):
    return aircraft_type(typ)["DepartureCost"] * cost_scale(typ, yr)


def variable_costs(yr):
    """handling cost per first/economy/cargo sale (a first-class seat is 2 units)"""
    v = cfg("Demand", "VariableCostPerUnit") * price_level(yr)
    return [2.0 * v, 1.0 * v, 1.0 * v]


def useful_life(typ):
    """years: each type's own (UsefulLife in aircraft.json; build 53, to-do 4), else UsefulLifeYears. Build 54a (to-do 140,
    Richard: the life is a matter of safety, not of taxes): taxes on or off; build 53-54 used UsefulLifeYears for every type
    with taxes off. It sets the sale value, depreciation and Replace max_age=life."""
    return aircraft_type(typ).get("UsefulLife") or cfg("Aircraft", "UsefulLifeYears")


def aircraft_sale_value(aid):
    """what the bank pays for aircraft aid today: asked of whoever answers for the bank (seams.py)"""
    return SEAMS.bank().buy_back_price(aid)


def _classic_aircraft_sale_value(aid):
    """spec 3-l: value = current new price * (life - max(1, 1 + whole years owned)) / life; since to-do 302 the lower of the
    current new price and the price paid"""
    a = S.aircraft[aid]
    life = useful_life(a["Type"])
    yrs = whole_years_between(a["Purchased"], current_date())
    remain = life - max(1, 1 + yrs)
    # to-do 302 (Richard 13 Nov 2026: "Refunds should never exceed the price originally paid, regardless of inflation.
    # That's the way the world works."): the lower of today's new price and the price paid, so inflation never lifts a used
    # aircraft's value above what it cost; an aircraft from the start of the game counts the new price in its year
    paid = a.get("Paid") or aircraft_price(a["Type"], a["Purchased"][0])
    return float(round(min(aircraft_price(a["Type"]), float(paid)) * max(0, remain) / life))


def valid_split_q(s):
    """spec 3-b: split in 10% steps; since build 71a (to-do 236, Richard 9 Nov 2026) any whole percent, the three adding to 100"""
    return (isinstance(s, (list, tuple)) and len(s) == 3
            and all(isinstance(x, int) and not isinstance(x, bool) for x in s)
            and sum(s) == 100 and all(0 <= x <= 100 for x in s))


def seats_from_split(typ, split):
    """first-class seats take 2 units"""
    f, e, c = split
    u = aircraft_type(typ)["Capacity"]
    nf = (u * f) // 200
    nc = (u * c) // 100
    return [nf, u - 2 * nf - nc, nc]


def capacity_units(seats):
    return 2 * seats[0] + seats[1] + seats[2]


def block_hours(typ, miles):
    return float(miles / aircraft_type(typ)["Speed"] + cfg("Aircraft", "TaxiHours"))


# ---------- operating hours and fare regulation ----------
def ops_cfg():
    o = {"CurfewStartHour": 0, "CurfewEndHour": 0, "MaxBlockHoursPerDay": 24}
    o.update(S.config.get("Operations", {}))
    return o


def curfew_adjust(t):
    """earliest time >= t at which a departure is allowed"""
    o = ops_cfg()
    s, e = o["CurfewStartHour"], o["CurfewEndHour"]
    d = math.floor(t)
    h = 24.0 * (t - d)
    if s == e:
        return float(t)
    if s < e and s <= h < e:
        return float(d + e / 24.0)
    if s > e and h >= s:
        return float(d + 1 + e / 24.0)
    if s > e and h < e:
        return float(d + e / 24.0)
    return float(t)


def legs_per_day(blk):
    """average departures per day an aircraft can make on legs of `blk` block hours"""
    o = ops_cfg()
    turn = cfg("Aircraft", "TurnaroundHours")
    window = 24.0 - ((o["CurfewEndHour"] - o["CurfewStartHour"]) % 24)
    if blk + turn >= 24.0:
        return 24.0 / (blk + turn)
    return min(math.floor((window - 1e-9) / (blk + turn)) + 1,
               max(1, math.floor(o["MaxBlockHoursPerDay"] / blk)),
               24.0 / (blk + turn))


def fare_cap_factor(y):
    """maximum fare as a multiple of the reference fare in year y (infinity after deregulation)"""
    fr = S.config.get("FareRegulation", {})
    if isinstance(fr, dict) and "MaxFareFactor" in fr and y < fr.get("DeregulationYear", 0):
        return fr["MaxFareFactor"]
    return INF


# ---------- aircraft orders (delivery lead time and production limits) ----------
def lead_months(typ):
    return aircraft_type(typ).get("LeadMonths", 0)


def monthly_production(typ):
    return aircraft_type(typ).get("MonthlyProduction", INF)


def delivery_month(typ):
    """month index of the first delivery slot for a new order placed now"""
    k = current_month_index() + max(1, lead_months(typ))
    cap = monthly_production(typ)
    while sum(1 for o in S.orders.values() if o["Type"] == typ and o["Delivery"] == k) >= cap:
        k += 1
    return k
