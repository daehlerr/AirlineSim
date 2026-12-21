"""Interchangeable methods for the game's important tasks (to-do 433, Richard 21 Nov 2026: "Please be sure our overall
architecture supports trying out different ways of doing important tasks like route optimization. It would be most
worthwhile if we could compare different techniques simply by swapping out one function call").

Each task is a slot with named methods that take the same arguments and give the same kind of answer. The game calls a
slot through `call(slot, ...)`, never a method directly, so a new technique is one decorated function, and a comparison is
one name: on the order that has a setting for it (Expand by range's rank), or in the game's config,
`config["Methods"] = {slot: name}`, which a test harness sets and a save keeps.

Slots:
  airport_rank  how Expand by range scores an airport it could buy landing rights at: (p, code, best, price, ctx) -> score,
                the larger the better (ctx: the year t and the airline's reach in miles). Chosen by the order's rank=.
  line_search   how a policy grows a line of stops from a seed line to the best it can find within a budget of route
                projections: (line, nodes, rng, circ, value, budget, max_stops) -> (line, value). Default "local".
  path          the fewest-stop line between two airports too far apart for one leg: (a, b, nodes, rng, max_stops) ->
                line or None. Default "fewest_stops".
"""
from .state import S
from .xmath import xpow, psum as sum    # to-do 452: the game's own mathematics and adding up

SLOTS = {}        # slot -> {"Default": name, "Doc": text, "Methods": {name: (function, doc)}}


def slot(name, default, doc):
    SLOTS.setdefault(name, {"Default": default, "Doc": doc, "Methods": {}})


def method(slot_name, name, doc=""):
    """decorator: register a function as method `name` of slot `slot_name`"""
    def reg(fn):
        SLOTS[slot_name]["Methods"][name] = (fn, doc or (fn.__doc__ or "").strip().split("\n")[0])
        return fn
    return reg


def chosen(slot_name, name=None):
    """the method's name in use: `name` when given and known, else the config's choice, else the slot's default"""
    s = SLOTS[slot_name]
    if name in s["Methods"]:
        return name
    pick = ((S.config or {}).get("Methods") or {}).get(slot_name)
    return pick if pick in s["Methods"] else s["Default"]


def get(slot_name, name=None):
    return SLOTS[slot_name]["Methods"][chosen(slot_name, name)][0]


def call(slot_name, *args, name=None, **kw):
    return get(slot_name, name)(*args, **kw)


def names(slot_name):
    return sorted(SLOTS[slot_name]["Methods"])


def catalogue():
    """[{slot, default, doc, methods: [{name, doc}]}], for the docs and the tests"""
    return [{"slot": k, "default": v["Default"], "doc": v["Doc"],
             "methods": [{"name": n, "doc": d} for n, (_, d) in sorted(v["Methods"].items())]} for k, v in sorted(SLOTS.items())]


# ---------- airport_rank: Expand by range ----------
PAYS_FIRST = {"profit", "hub_profit"}     # ranks that buy only where the best new route pays (the others buy the top score)
slot("airport_rank", "profit", "how Expand by range scores an airport it could buy landing rights at (its rank= setting)")


@method("airport_rank", "profit", "the best new route's monthly profit less a twelfth of the rights price")
def _rank_profit(p, c, best, price, ctx):
    return best[0] - price / 12.0


@method("airport_rank", "coverage", "most people newly served per dollar (rights plus 24 months of the best route's loss)")
def _rank_coverage(p, c, best, price, ctx):
    # build 62 (to-do 200, Richard): the rights price plus about COVERAGE_LOSS_MONTHS months of the loss of the best route
    # to it (nothing when that route pays). When the route pays back the rights within those months the cost is nothing:
    # those airports come first, the largest first
    from . import data as D, policyrights as PRR
    pop = D.city_population(c, ctx["t"])
    cost = price - PRR.COVERAGE_LOSS_MONTHS * (best[0] if best else 0.0)
    return PRR.COVERAGE_PAYS + pop if cost <= 0 else pop * 1e6 / cost


@method("airport_rank", "population", "the largest city")
def _rank_population(p, c, best, price, ctx):
    from . import data as D
    return D.city_population(c, ctx["t"])


@method("airport_rank", "market", "the biggest market (people times income to the power 1.5)")
def _rank_market(p, c, best, price, ctx):
    from . import data as D
    return D.market_size(c, ctx["t"])


_HUB = {}


def hub_scores(rng, year):
    """to-do 432 (Richard 21 Nov 2026, the connectivity matrix C(R): C[i][j] = 1 when airports i and j are within R miles):
    each open airport's hub value at range R, the leading eigenvector of C(R) weighted by the markets it joins
    (W[i][j] = C[i][j] x sqrt(market i x market j), the demand between them leaving out distance), scaled so the largest is
    1. An airport scores high when it is within one leg of big markets that are themselves within one leg of big markets.
    Found by power iteration of W + I; kept for each range and year, since airports and markets are fixed for the year"""
    key = (int(rng), int(year))
    if key in _HUB:
        return _HUB[key]
    from . import data as D
    from .util import distance
    codes = [c for c in D.airport_codes() if D.airport_open_q(c, year)]
    m = {c: xpow(max(0.0, D.market_size(c, float(year))), 0.5) for c in codes}
    nb = {c: [(o, m[c] * m[o]) for o in codes if o != c and distance(c, o) <= rng] for c in codes}
    x = {c: 1.0 for c in codes}
    for _ in range(100):
        y = {c: x[c] + sum(w * x[o] for o, w in nb[c]) for c in codes}
        top = max(y.values()) or 1.0
        y = {c: v / top for c, v in y.items()}
        done = max(abs(y[c] - x[c]) for c in codes) < 1e-9
        x = y
        if done:
            break
    if len(_HUB) > 64:
        _HUB.clear()
    _HUB[key] = x
    return x


def hub_factor(rng, year, code):
    """build 75z: 0.5 for the least connected airport within the airline's reach, 1 for the best connected"""
    return 0.5 + 0.5 * hub_scores(rng, year).get(code, 0.0)


@method("airport_rank", "hub_profit", "the profit ranking (best new route less a twelfth of the price) times 0.5 to 1 "
                                      "for how well connected the airport is: connected and paying")
def _rank_hub_profit(p, c, best, price, ctx):
    return (best[0] - price / 12.0) * hub_factor(ctx["reach"], ctx["t"], c)


@method("airport_rank", "hub", "the best-connected airport at the airline's reach: the leading eigenvector of the "
                               "market-weighted connectivity matrix C(R)")
def _rank_hub(p, c, best, price, ctx):
    return hub_scores(ctx["reach"], ctx["t"]).get(c, 0.0)


# ---------- line_search and path: lines of stops for routes ----------
slot("line_search", "local", "how a policy grows a line of stops from a seed to the best it finds within its budget")
slot("path", "fewest_stops", "the fewest-stop line between two airports too far apart for one leg")


@method("line_search", "local", "local search: add, drop or swap one stop while the line's projection improves (build 39)")
def _line_local(line, nodes, rng, circ, value, budget, max_stops):
    from . import routeplan as RP
    return RP.improve_line(line, nodes, rng, circ, value, budget, max_stops)


@method("path", "fewest_stops", "breadth-first search over the airports within one leg of each other (build 39)")
def _path_fewest(a, b, nodes, rng, max_stops):
    from . import routeplan as RP
    return RP.shortest_line(a, b, nodes, rng, max_stops)
