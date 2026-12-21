"""regional.py -- build 54 (to-do 128, Richard): the Regional game type.

Classic (the default) is the game as it was. Regional: since build 54b (to-do 141) a game is Regional when any active airline
has a territory in the Players table (Game page; Global for every active airline gives Classic; resolve below):
- each airline has a territory (a set of the game's regions; Players table, Territory column) and its own home base, the
  territory's hub; it buys landing rights only inside its territory, plus at the shared ports;
- a shared port (NYC, MIA, LON, CAI, HNL, TYO by default) is open to every airline and has more slots (SharedSlots);
- passengers may change airline at a shared port (interline tickets: tickets.interline_connections); the first airline
  sells the ticket and the fare is split by miles, as for its own connecting tickets. With the weekly split on (build 54a,
  to-do 139) each week the partner holds a block of seats for the first airline's passengers (weekly.interline_blocks);
- a fleet limit of 100 aircraft per airline by default (MaxFleetSize; 0 is none; build 64a, to-do 210: until then none);
- each airline's service score: percent of its territory's would-be travellers it carried x percent of its territory's
  airports it serves / its annual cost in millions (operating costs plus depreciation), shown beside profit.
Settings: config "GameType" ("Classic" | "Regional") and "Regional" (below; data/config.json holds the defaults).
"""
from .state import S
from .util import cfg, current_year, current_ym, current_month_index, month_index, month_from_index
from . import data as D
from . import seams as SEAMS
from .xmath import xexp, psum as sum    # to-do 452: the game's own mathematics and adding up

DEFAULTS = {
    "Territories": {"North America": ["NorthAmerica"],
                    "Latin America": ["LatinAmerica"],
                    "Europe, Africa and Middle East": ["WesternEurope", "EasternEurope", "Africa", "MiddleEast"],
                    "Asia and Pacific": ["EastAsia", "SouthAsia", "SoutheastAsia", "Oceania", "Pacific"]},
    # build 55 (to-do 150, Richard's choice from the 1 Nov 2026 test games): Asia and Pacific starts at Sydney (Japan had no
    # airline of its own until 1951), New Orleans and Los Angeles are shared ports too, and Latin America and Asia and
    # Pacific start with a DC-4 (their DC-3 reached no route that paid: "American foreign aid")
    "Hubs": {"North America": "", "Latin America": "MEX", "Europe, Africa and Middle East": "LON", "Asia and Pacific": "SYD"},
    "SharedPorts": ["NYC", "MIA", "MSY", "LAX", "LON", "CAI", "HNL", "TYO"],
    "SharedSlots": 4,
    "FuelStopsShared": True,
    # build 57 (to-do 165, Richard): the ocean stepping stones are shared ports too, so every airline can finish a crossing
    # (data/config.json lists them: Guam, Nadi, Pago Pago, Anchorage, Bermuda, Ponta Delgada, Reykjavik, Shannon, Dakar);
    # none here, so a game saved before build 57 keeps its shared ports
    "SteppingStones": [],
    # build 64a (to-do 210, Richard 9 Nov 2026): a Regional game has the fleet limit of 100 per airline too (build 54 had
    # none: his North America airline reached 269 aircraft by 1953); a game saved with its own value keeps it
    "MaxFleetSize": 100,
    "StartingAircraft": {"Latin America": "DC-4", "Asia and Pacific": "DC-4"},
}


def settings():
    # build 54c: before the first game exists (the program starting with the Players table, web.start_default_game) the
    # settings come from data/config.json; build 54b crashed there (Richard, 1 Nov 2026)
    c = S.config if isinstance(S.config, dict) else D.default_config()
    out = dict(DEFAULTS)
    out.update(c.get("Regional") or {})
    return out


def on_q():
    return isinstance(S.config, dict) and S.config.get("GameType") == "Regional"


def territories():
    return list(settings()["Territories"].keys())


# build 57 (to-do 164, Richard): an airline may have several territories, written "North America + Latin America" with
# its home territory (whose hub is its home base) first
JOIN = " + "


def parts(t):
    """the territories a choice names, home first ("A + B" -> [A, B]); None unless every part is a territory"""
    if not isinstance(t, str) or not t:
        return None
    ps = [x.strip() for x in t.split(JOIN.strip())]
    ts = settings()["Territories"]
    out = []
    for x in ps:
        if x not in ts:
            return None
        if x not in out:
            out.append(x)
    return out or None


def territory_q(t):
    """a territory or a combination of territories (not Global or Inactive)"""
    return parts(t) is not None


def home_territory(t):
    ps = parts(t)
    return ps[0] if ps else None


def territory_of(p):
    """the airline's territory (Regional games), else None; build 57 (to-do 164): several are "A + B", home first"""
    if not on_q():
        return None
    t = S.players.get(p, {}).get("Territory")
    return JOIN.join(parts(t)) if territory_q(t) else None


def default_territory(k):
    """the territory of the k-th airline (1, 2, ...) in the order North America, Latin America, Europe..., Asia..."""
    ts = territories()
    return ts[(k - 1) % len(ts)]


# build 54b (to-do 141, Richard 31 Oct): no Game type switch; the Players table's Territory column decides. Each airline's
# choice is Global, one of the territories, or Inactive.
GLOBAL, INACTIVE = "Global", "Inactive"


def choices():
    return [GLOBAL] + territories() + [INACTIVE]


def valid_choice(t):
    """build 57 (to-do 164): a Territory column value: Global, Inactive, a territory or several joined by " + " """
    return t in (GLOBAL, INACTIVE) or territory_q(t)


def _fill(rows, regional):
    """in a Regional game, each active airline left on Global gets the first territory (in the order of territories())
    that no airline has yet, or if all are taken its own by player order; the territories chosen stay as they are (two
    airlines may share one). Gives the territory of each row (None for an inactive airline left without one)."""
    ts = territories()
    out = [JOIN.join(parts(r.get("Territory"))) if territory_q(r.get("Territory")) else None for r in rows]
    if not regional:
        return out
    taken = {x for t in out if t for x in parts(t)}
    for k, r in enumerate(rows):
        if out[k] is None and r.get("Type") != "Inactive":
            free = [t for t in ts if t not in taken]
            out[k] = free[0] if free else default_territory(k + 1)
            taken.add(out[k])
    return out


def resolve(rows):
    """the Players table's rows [{"Type", "Territory", ...}] -> (game type, rows as they stand, each row's territory in
    the new game or None). A row on Inactive is an inactive airline and an inactive airline's territory is Inactive; a row
    with a territory is an active airline (the first Human, the others Computer, if it was inactive). The game is
    Regional if any active airline has a territory, otherwise Classic."""
    out = []
    for k, r in enumerate(rows, start=1):
        r = dict(r)
        t = r.get("Territory") or GLOBAL
        if not valid_choice(t):
            t = GLOBAL
        elif territory_q(t):
            t = JOIN.join(parts(t))
        if t == INACTIVE:
            r["Type"] = "Inactive"
        elif t != GLOBAL:
            if r.get("Type") == "Inactive":
                r["Type"] = "Human" if k == 1 else "Computer"
        elif r.get("Type") == "Inactive":
            t = INACTIVE
        r["Territory"] = t
        out.append(r)
    regional = any(territory_q(r["Territory"]) and r.get("Type") != "Inactive" for r in out)
    return ("Regional" if regional else "Classic"), out, _fill(out, regional)


def hub(territory):
    """the territory's home base: its hub, or the game's own home base for the first territory (North America); build 57
    (to-do 164): of several territories, the first one's (the home territory)"""
    territory = home_territory(territory) or territory
    h = settings()["Hubs"].get(territory) or ""
    return h if D.airport_exists_q(h) else S.config["HomeBase"]


def regions_of(p):
    t = territory_of(p)
    return {r for x in parts(t) for r in settings()["Territories"][x]} if t else None


def shared_ports():
    """the shared ports, and (FuelStopsShared, on by default) the fuel stops every ocean crossing needs (config
    WorldFixed: Canton Island, Wake, Shemya, Gander, Nuuk), and (build 57, to-do 165) the ocean stepping stones
    (SteppingStones), so no airline is shut out of a crossing"""
    st = settings()
    out = list(st["SharedPorts"])
    if st.get("FuelStopsShared", True):
        out += [c for c in S.config.get("WorldFixed", []) if c not in out]
    out += [c for c in st.get("SteppingStones") or [] if c not in out and D.airport_exists_q(c)]
    return out


def shared_q(code):
    return on_q() and code in shared_ports()


def allowed_q(p, code):
    """may airline p hold landing rights at code? (Classic: anywhere)"""
    regs = regions_of(p)
    return regs is None or shared_q(code) or D.airport(code)["Region"] in regs


def cabotage_problem(p, stops):
    """build 59 (Richard's answer H): an airline with strict cabotage (a tick box on its row of the Players table) flies only
    routes that touch its own territory: at least one stop in one of its territories' regions. "" when allowed"""
    if not on_q() or not S.players.get(p, {}).get("StrictCabotage"):
        return ""
    regs = regions_of(p)
    if regs is None or any(D.airport(c)["Region"] in regs for c in stops):
        return ""
    return ("strict cabotage: a route must touch your own territory (%s), and none of %s is in it" % (
        territory_of(p), ", ".join(dict.fromkeys(stops))))


def slots(code):
    """landing slots at an airport, as the airport seam answers (seams.py)"""
    return SEAMS.airports().slots(code)


def _classic_slots(code):
    """the classic airports' slots: SlotsPerAirport, more at a shared port in a Regional game"""
    n = cfg("LandingRights", "SlotsPerAirport")
    return max(n, int(settings()["SharedSlots"])) if shared_q(code) else n


def territory_airports(p):
    regs = regions_of(p)
    yr = current_year()
    return [c for c in D.airport_codes() if D.airport_open_q(c, yr) and (regs is None or D.airport(c)["Region"] in regs)]


def setup_new_game(c, players):
    """in new_game, before the airlines' aircraft are made: each airline's territory and home base"""
    if c.get("GameType") != "Regional":
        return
    c.setdefault("Regional", {})
    c["MaxFleetSize"] = int((c.get("Regional") or {}).get("MaxFleetSize", DEFAULTS["MaxFleetSize"]))
    # build 54b (to-do 141): the territories chosen; an active airline without one gets the first one free
    for k, t in enumerate(_fill(c["Players"], True), start=1):
        p = "P%d" % k
        S.players[p]["Territory"] = t
        S.players[p]["HomeBase"] = hub(t) if t else c["HomeBase"]
        if t and (c["Players"][k - 1].get("StrictCabotage")):
            S.players[p]["StrictCabotage"] = True          # build 59 (answer H)


def starting_type(p, c):
    """build 55 (to-do 150): the type each airline starts with: in a Regional game its territory's own (Regional
    StartingAircraft), else the game's StartingAircraft"""
    t = home_territory(S.players[p].get("Territory"))
    if c.get("GameType") == "Regional" and t:
        typ = ((c.get("Regional") or {}).get("StartingAircraft", DEFAULTS["StartingAircraft"]) or {}).get(t)
        if typ and typ in S.data["AircraftTypes"]:
            return typ
    return c["StartingAircraft"]


# ---------- service score ----------
_cache = {}


def would_be_travellers(p, ym=None):
    """travellers per month who would fly between the territory's airports, both ways, at the reference fares (every
    class): the potential the game builds for each city pair (demand.market_params "A") times exp(-1), the share of it
    that flies at the reference fare"""
    import math
    from . import demand as DM
    ym = list(ym or current_ym())
    key = (territory_of(p), tuple(ym), S.config.get("WorldSeed"), S.config.get("WorldShuffle"))
    if key in _cache:
        return _cache[key]
    aps = territory_airports(p)
    tot = 0.0
    for i, o in enumerate(aps):
        for d in aps[i + 1:]:
            tot += sum(DM.market_params(o, d, ym)["A"]) + sum(DM.market_params(d, o, ym)["A"])
    _cache[key] = tot * xexp(-1.0)
    return _cache[key]


def passengers_from_regions(p, mi, regs):
    """passengers airline p flew in month mi on trips that start in one of the regions (the demand table: figure 1,
    "flew", of each row of p's)"""
    rows = S.economy.get("Demand", {}).get(str(mi), {})
    tot = 0.0
    for k, v in rows.items():
        owner, _, frm = k.split("|")[:3]
        if owner == p and D.airport(frm)["Region"] in regs:
            tot += v[3] + v[4] + v[5]
    return tot


def score(p, months=12):
    """{"Passengers", "WouldBe", "PassengerShare", "Airports", "Served", "AirportShare", "AnnualCost", "Score"}: over the
    last `months` finished months (fewer early in a game): passengers the airline carried on trips starting in its
    territory as a percent of the would-be travellers between its territory's airports, times the percent of its territory's
    airports its routes call at, divided by its operating costs plus depreciation over those months, in millions a year"""
    from . import reports as RP
    from . import actions as A
    from . import taxes as TX
    if not on_q() or not territory_of(p):
        return None
    m1 = current_month_index() - 1
    ms = [m for m in range(m1 - months + 1, m1 + 1) if m >= month_index(S.config["StartDate"])]
    if not ms:
        return None
    regs = regions_of(p)
    pax = 0.0
    for m in ms:
        pax += passengers_from_regions(p, m, regs)
    wb = sum(would_be_travellers(p, month_from_index(m)) for m in ms)
    aps = set(territory_airports(p))
    served = {c for r in A.routes_of(p) for c in r["Airports"] if c in aps}
    cost = sum(RP.month_totals(p, m)["Cost"] + TX.month_depreciation_total(p, m) for m in ms) * 12.0 / len(ms)
    ps = pax / wb if wb > 0 else 0.0
    ap = len(served) / float(len(aps)) if aps else 0.0
    sc = (100.0 * ps) * (100.0 * ap) / (cost / 1e6) if cost > 0 else 0.0
    return {"Passengers": round(pax), "WouldBe": round(wb), "PassengerShare": ps, "Airports": len(aps), "Served": len(served),
            "AirportShare": ap, "AnnualCost": round(cost, 2), "Score": round(sc, 2), "Months": len(ms)}
