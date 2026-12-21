"""advice.py -- the Route advice switch (to-do 332, Richard 13 Nov 2026).

Richard: route advice "reduces game play to simply pushing buttons ... the player now has no occasion to learn the game
world. One of the pleasures of playing the classic Air Bucks game was getting to work out what the best routes were. One
could see how big each market was, but had to actually construct routes between them to find out what the traffic would
be." He asked for a switch on the Game page, off by default, and "I want the computer airlines to play by the same
rules". Then (23:19Z): Try a route stays, figures and all: "That still requires the player to choose which routes to look
at, which is the fun part."

So with Route advice off what goes is the game searching every pair of airports for the player: the Fleet page's advice
for idle aircraft, Assign all idle aircraft, Best new routes and Routes considered (shown() is False). A player still
tries any route he picks (Try a route, the Route outlook of his routes). The computers, and any player's policy, play by
the same rule: they pick the pairs to try from what every player sees -- the market sizes at both ends (people times
income, the map's circles) and the distance, by a rule of thumb (guess_market) -- and try only the few best of those
(shortlist, Shortlist pairs) with the game's own estimate, the one Try a route gives. The quick estimates that used to
rank every pair (ai.ai_route_profit, ai.ai_pair_value) work on the rule of thumb's markets; fares are public (in the era
they were regulated and published), so the reference fares are the game's.
"""
import math

from .state import S
from .util import distance, year_fraction
from .xmath import xpow, psum as sum    # to-do 452: the game's own mathematics and adding up


def config():
    return S.config.get("RouteAdvice") or {}


def on():
    """Route advice on? A game saved before build 74k has no switch: it plays on as it did, with advice"""
    return bool(config().get("On", True)) if "RouteAdvice" in S.config else True


def shown():
    """the pages and buttons that search the routes for the player are shown"""
    return on()


def shortlist_size():
    return max(1, int(config().get("Shortlist", 8)))


def rule_of_thumb(i, j, t):
    """what a player can guess of the traffic between i and j from what the pages show: the market at each end (people
    times income, data.market_size) and the distance; few people fly less than ShortMiles, and beyond that the distance
    matters little; air travel grows by about Growth a year (from 1946)"""
    from . import data as D
    short = float(config().get("ShortMiles", 200))
    grow = xpow(1.0 + float(config().get("Growth", 0.037)), max(0.0, t - D.MODEL_YEAR))
    return (math.sqrt(max(0.0, D.market_size(i, t)) * max(0.0, D.market_size(j, t)))
            * min(1.0, distance(i, j) / short) * grow)


def guess_market(i, j, ym, real):
    """the market i -> j by the rule of thumb, in demand.market_params' form {"Distance", "A", "Pref"}; real is the game's
    market, of which only the distance and the published reference fares are taken"""
    from . import data as D
    y = ym[0]
    if not (D.airport_open_q(i, y) and D.airport_open_q(j, y) and i != j):
        return {"Distance": real["Distance"], "A": [0.0, 0.0, 0.0], "Pref": real["Pref"]}
    t = year_fraction([ym[0], ym[1]])
    dem = S.config["Demand"]
    aE = float(config().get("RuleOfThumb", 1.0)) * rule_of_thumb(i, j, t)
    sw = math.sqrt(math.sqrt(D.city_income(i, t) * D.city_income(j, t)))
    return {"Distance": real["Distance"], "A": [aE * dem["FirstClassShare"] * sw, aE, aE * dem["CargoShare"] * sw],
            "Pref": real["Pref"]}


PAID = [0]


class paid:
    """inside a route study the airline paid for (market.route_study): the search uses the game's own markets"""
    def __enter__(self):
        PAID[0] += 1

    def __exit__(self, *exc):
        PAID[0] -= 1


def ranking_market(i, j, ym):
    """the market the quick estimates rank pairs by: the game's with Route advice on (or in a route study bought), the
    rule of thumb's with it off"""
    from . import demand as DM
    mp = DM.market_params(i, j, ym)
    return mp if on() or PAID[0] else guess_market(i, j, ym, mp)


def pair_score(a, b):
    """the rule of thumb's traffic between a and b, both ways, today (to put pairs in order without the game's estimate)"""
    from .util import current_ym
    ym = current_ym()
    return sum(ranking_market(a, b, ym)["A"]) + sum(ranking_market(b, a, ym)["A"])


def studied_pairs(p):
    """the pairs airline p's route studies found profitable: every study bought in the last StudyMonths months, the
    rows with a projected profit above zero; each pair as a sorted (a, b)"""
    if p is None:
        return set()
    from . import market as MK
    from .util import current_date
    months = int(config().get("StudyMonths", 24))
    y, m = current_date()[0], current_date()[1]
    out = set()
    for st in MK.route_studies(p):
        if (y - st["Date"][0]) * 12 + (m - st["Date"][1]) >= months:
            continue
        for r in st.get("Rows") or []:
            if (r.get("Profit") or 0) > 0 and "-" in r.get("Pair", ""):
                a, b = r["Pair"].split("-", 1)
                out.add((min(a, b), max(a, b)))
    return out


def shortlist(pairs, n=None, p=None):
    """with Route advice off, the pairs (a, b, ...) a player would try first, Shortlist of them: first the pairs airline
    p's route studies found profitable (studied_pairs), then the best by the rule of thumb; with it on, all of them. A
    study changes which pairs are tried, not how many"""
    if on():
        return list(pairs)
    sc = {}
    for x in pairs:
        k = (x[0], x[1])
        if k not in sc:
            sc[k] = pair_score(x[0], x[1])
    studied = studied_pairs(p)
    return sorted(pairs, key=lambda x: ((min(x[0], x[1]), max(x[0], x[1])) not in studied, -sc[(x[0], x[1])], x[0],
                                        x[1]))[:n or shortlist_size()]


def set_on(value):
    """the Game page's switch: for the game in progress, at once, and (web.UI route_advice) for new games"""
    from . import data as D
    from .util import log_message
    c = S.config.get("RouteAdvice")
    if not isinstance(c, dict):
        c = S.config["RouteAdvice"] = dict(D.default_config().get("RouteAdvice") or {})
    was = on()
    c["On"] = bool(value)
    from . import reports as RPT
    RPT._IDLE_CACHE.clear()
    if was != c["On"]:
        log_message("ALL", "Route advice turned %s (Game page)." % ("on" if c["On"] else "off"))
    return ("Route advice is on: the game searches the routes for you (the Fleet page's advice for idle aircraft, Assign all "
            "idle aircraft, Best new routes, Routes considered), and the computers try every pair." if c["On"] else
            "Route advice is off: you pick the routes to try (Try a route, market studies), and so do the computers: they "
            "pick a few pairs by the market sizes and the distance and try those.")
