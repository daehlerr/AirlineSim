"""tickets.py -- through passengers on multi-stop routes and connecting tickets (one change of plane).

Owns route ThroughPrices and the players' ConnectionPrices. Split out of actions.py in build 38 (to-do 59).
"""
from .state import S
from .util import (cfg, current_year, current_ym, log_message, round_price, active_player_q, distance, is_num)
from . import data as D
from . import demand as DM
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


# ---------- through passengers ----------
# A passenger may stay on board through intermediate stops, so a route also sells tickets between
# non-adjacent stops (New York to Paris on New York-Nuuk-Paris). An itinerary of m legs starting at
# leg k is sold when m <= MaxLegs, no airport repeats on it, and the whole journey (flying time plus
# TurnaroundHours at each intermediate stop) takes at most MaxJourneyHours. Slower journeys sell less:
# each hour more than a nonstop flight would take counts, for the passenger's choice and the size of the
# market, as TimeCostPerHour times the reference fare added to the price (simulation.settle_round).
# Settings: Config "Connections" (defaults below).
_CONN_DEFAULTS = {"Enabled": True, "MaxLegs": 4, "MaxJourneyHours": 48.0, "TimeCostPerHour": 0.02,
                  "ChangePlanes": True, "MinConnectHours": 1.0, "MaxConnectHours": 48.0,
                  # seats shared first come, first served before this year, managed with seat values from it (build 28)
                  "SeatValuesFromYear": 1978,
                  # build 34: a through or connecting ticket is sold only if the miles flown are at most this many
                  # times the nonstop miles (so New York-Philadelphia is not sold by way of Atlanta)
                  "MaxCircuity": 1.5,
                  # build 56 (to-do 55c): route projections count connecting passengers (data/config.json has it on for
                  # new games; a game saved before build 56 has no such key and plays as before)
                  "InEstimates": False,
                  # to-do 506 (Richard, 1 Dec 2026): a connecting ticket holds a seat on a particular onward flight of the same
                  # day (simulation._hold_setup); data/config.json has it on for new games, a game saved before has no such key
                  "HoldOnwardSeat": False}


def connections_cfg():
    c = dict(_CONN_DEFAULTS)
    c.update(S.config.get("Connections", {}))
    return c


def circuity_ok(o, d, flown):
    """build 34: a trip from o to d flying `flown` miles is sold only if that is at most MaxCircuity times the nonstop miles"""
    return flown <= connections_cfg()["MaxCircuity"] * distance(o, d) + 1e-9


def onward_ok(o, d, m1, path, m2):
    """to-do 424 (Richard 19 Nov 2026: "No one-way trip by a passenger should ever visit the same airport more than once"):
    a traveller from o who changes planes may fly on from the hub by an onward journey (its airports `path`, from the hub to d,
    m2 miles) only if it does not pass through o again and the whole trip (m1 miles to the hub) is within MaxCircuity"""
    return o not in path and circuity_ok(o, d, m1 + m2)


def _quickest_onward(lst, o, m1):
    """per destination, the quickest onward journey a traveller from o may take (onward_ok); lst is sorted quickest first"""
    best = {}
    for x in lst:
        if x[0] not in best and x[0] != o and onward_ok(o, x[0], m1, x[-1], x[2]):
            best[x[0]] = x
    return list(best.values())


def change_planes_q():
    cc = connections_cfg()
    return cc["Enabled"] is True and cc["ChangePlanes"] is True


def nominal_type(r):
    """aircraft type used to time a route's journeys: the first aircraft on it, else the fastest type on sale"""
    rid = r.get("Id")
    for a in S.aircraft.values():
        if a["Route"] == rid:
            return a["Type"]
    ts = sorted(D.available_types(current_year()), key=lambda t: (D.aircraft_type(t)["Speed"], t))
    return ts[-1] if ts else D.aircraft_type_names()[0]


def journey_hours(typ, leg_miles):
    """hours from first take-off to last landing on one aircraft"""
    return sum(D.block_hours(typ, m) for m in leg_miles) + (len(leg_miles) - 1) * cfg("Aircraft", "TurnaroundHours")


def nonstop_hours(typ, o, d):
    return D.block_hours(typ, distance(o, d))


def route_markets_from(r, k, type0=None):
    """markets sold to passengers boarding at leg k (0-based): [[destination, legs, [miles of each leg], extra hours], ...];
    the first entry is the leg itself; extra hours = journey time minus nonstop time"""
    s = r["Airports"]
    n = len(s)
    cc = connections_cfg()
    if k < 0 or k >= leg_count(r):
        max_m = 0
    elif cc["Enabled"] is not True:
        max_m = 1
    elif r["Type"] == "Periodic":
        max_m = min(cc["MaxLegs"], n - 1)
    else:
        max_m = min(cc["MaxLegs"], n - 1 - k)
    typ = type0 if isinstance(type0, str) else (nominal_type(r) if max_m > 1 else None)
    out = []
    for m in range(1, max_m + 1):
        seq = [s[(k + i) % n] for i in range(m + 1)]
        if len(set(seq)) != len(seq):
            break
        miles = [distance(seq[i], seq[i + 1]) for i in range(m)]
        if m == 1:
            out.append([seq[-1], 1, miles, 0.0])
        else:
            jh = journey_hours(typ, miles)
            if jh <= cc["MaxJourneyHours"] and circuity_ok(seq[0], seq[-1], sum(miles)):
                out.append([seq[-1], m, miles, max(0.0, jh - nonstop_hours(typ, seq[0], seq[-1]))])
    return out


def route_through_markets(r):
    """through markets of a route: [[origin, destination, legs, first leg (0-based), extra hours], ...],
    one per origin-destination pair"""
    out, seen = [], set()
    for k in range(leg_count(r)):
        for m in route_markets_from(r, k):
            if m[1] > 1:
                key = (r["Airports"][k], m[0])
                if key not in seen:
                    seen.add(key)
                    out.append([r["Airports"][k], m[0], m[1], k, m[3]])
    return out


def through_legs(t, nl):
    """0-based legs ridden by a through market entry t of route_through_markets on a route of nl legs"""
    return [(t[3] + i) % nl for i in range(t[2])]


def through_key(o, d):
    return o + "|" + d


# ---------- connecting tickets: one change of plane on the same airline ----------
# A passenger flies one leg O-H on one aircraft, then continues H-D on another aircraft of the same
# airline (a leg or a through itinerary of any of its routes), with at most MaxLegs legs in all.
# compute_connections lists every candidate: {"O|H": [[D, miles O-H, miles H-D, H, hours flying and at
# stops, nonstop hours], ...]} (cached in the route index). airline_connections(p) keeps those the airline
# flies on from the hub at least once per MaxConnectHours on average and whose journey, with the expected
# wait at the hub, takes at most MaxJourneyHours; it appends the extra hours over a nonstop flight.
def airline_connections(p):
    from . import pricing as PR
    idx = PR.route_index()
    key = "AC|" + p
    cache = PR.pair_freq_cache()
    if key in cache:
        return cache[key]
    mx = connections_cfg()["MaxJourneyHours"]
    out = {}
    for oh, lst in idx["Connections"].get(p, {}).items():
        keep = []
        for x in lst:
            w = expected_connection_wait(p, x[3], x[0])
            if w is not None and x[4] + w <= mx:
                keep.append(x + [max(0.0, x[4] + w - x[5])])
        out[oh] = keep
    cache[key] = out
    return out


def expected_connection_wait(p, h, d):
    """expected hours waiting at hub h for the airline's next flight on to d (half the average gap between
    flights, at least MinConnectHours), or None when the flights are rarer than once per MaxConnectHours"""
    from . import pricing as PR
    cc = connections_cfg()
    f = PR.own_pair_frequency(p, h, d)
    if f * cc["MaxConnectHours"] / (30.4 * 24.0) < 0.999:
        return None
    return max(cc["MinConnectHours"], 0.5 * 30.4 * 24.0 / f)


def compute_connections(rs):
    cc = connections_cfg()
    if not change_planes_q() or not rs:
        return {}
    turn = cfg("Aircraft", "TurnaroundHours")
    # first flights: [o, h, aircraft type]
    first, seen = [], set()
    for r in rs:
        t1 = nominal_type(r)
        for pr in route_leg_pairs(r):
            if (pr[0], pr[1]) not in seen:
                seen.add((pr[0], pr[1]))
                first.append([pr[0], pr[1], t1])
    # onward journeys on one aircraft from each stop: hub -> [[dest, legs, miles, hours, airports], ...], quickest first;
    # to-do 424: for each origin the quickest one that does not pass through the origin again (and keeps within MaxCircuity)
    onward = {}
    for r in rs:
        s = r["Airports"]
        n = len(s)
        t2 = nominal_type(r)
        for k in range(leg_count(r)):
            for m in route_markets_from(r, k, t2):
                onward.setdefault(s[k], []).append([m[0], m[1], sum(m[2]), journey_hours(t2, m[2]),
                                                    [s[(k + i) % n] for i in range(m[1] + 1)]])
    for lst in onward.values():
        lst.sort(key=lambda x: x[3])
    out = {}
    for o, h, t in first:
        m1 = distance(o, h)
        b1 = D.block_hours(t, m1)
        for d, legs, m2, h2, _path in _quickest_onward(onward.get(h, []), o, m1):
            if 1 + legs <= cc["MaxLegs"]:
                out.setdefault(through_key(o, h), []).append([d, m1, m2, h, b1 + turn + h2, nonstop_hours(t, o, d)])
    return out


# ---------- build 54 (to-do 128): interline tickets at a shared port (Regional games) ----------
# A passenger flies O-H on airline p, where H is a shared port, then H-D on another airline q (a leg or a through
# itinerary of one of q's routes). p sells the ticket at its connecting fare; the fare is split by miles, the first leg's
# share to p, the rest to q when its flight carries them on. Day by day the passengers wait at H for q's flight; with the
# weekly split (build 54a, to-do 139) q holds a block of seats each week and they are booked on q's flights at the week's end.
def interline_q():
    """build 54: tickets changing airline at a shared port (Regional games); build 54a (to-do 139): with the weekly split
    too, by seat blocks (weekly.interline_blocks)"""
    from . import regional as RG
    return RG.on_q() and change_planes_q()


def compute_interline(p):
    """{"O|H": [[D, miles O-H, miles H-D, H, hours flying and at stops, nonstop hours, partner q], ...]} for airline p's
    legs that end at a shared port H, with every other airline's onward journeys from H"""
    from . import regional as RG
    from .routes import routes_of
    cc = connections_cfg()
    turn = cfg("Aircraft", "TurnaroundHours")
    first, seen = [], set()
    for r in routes_of(p):
        t1 = nominal_type(r)
        for pr in route_leg_pairs(r):
            if RG.shared_q(pr[1]) and (pr[0], pr[1]) not in seen:
                seen.add((pr[0], pr[1]))
                first.append([pr[0], pr[1], t1])
    if not first:
        return {}
    hubs = {h for _, h, _ in first}
    onward = {}
    for q in S.players:
        if q == p or not active_player_q(q):
            continue
        for r in routes_of(q):
            st = r["Airports"]
            n = len(st)
            t2 = nominal_type(r)
            for k in range(leg_count(r)):
                if st[k] in hubs:
                    for m in route_markets_from(r, k, t2):
                        onward.setdefault(st[k], []).append([m[0], m[1], sum(m[2]), journey_hours(t2, m[2]), q,
                                                             [st[(k + i) % n] for i in range(m[1] + 1)]])
    for lst in onward.values():
        lst.sort(key=lambda x: x[3])
    out = {}
    for o, h, t in first:
        m1 = distance(o, h)
        b1 = D.block_hours(t, m1)
        best = {}
        for x in onward.get(h, []):      # to-do 424: per partner, the quickest onward journey allowed for a traveller from o
            if (x[0], x[4]) not in best and x[0] != o and onward_ok(o, x[0], m1, x[5], x[2]):
                best[(x[0], x[4])] = x
        for d, legs, m2, h2, q, _path in best.values():
            if 1 + legs <= cc["MaxLegs"]:
                out.setdefault(through_key(o, h), []).append([d, m1, m2, h, b1 + turn + h2, nonstop_hours(t, o, d), q])
    return out


def airline_interline(p):
    """as airline_connections, for interline journeys: the partner flies on from the hub at least once per
    MaxConnectHours and the journey with the expected wait takes at most MaxJourneyHours; each entry gets the extra
    hours over a nonstop: [D, m1, m2, H, hours, nonstop, partner, extra]"""
    from . import pricing as PR
    if not interline_q():
        return {}
    cache = PR.pair_freq_cache()
    key = "IL|" + p
    if key in cache:
        return cache[key]
    mx = connections_cfg()["MaxJourneyHours"]
    out = {}
    for oh, lst in compute_interline(p).items():
        keep = []
        for x in lst:
            w = expected_connection_wait(x[6], x[3], x[0])
            if w is not None and x[4] + w <= mx:
                keep.append(x + [max(0.0, x[4] + w - x[5])])
        out[oh] = keep
    cache[key] = out
    return out


def connection_markets(p):
    """[origin, destination] pairs sold as connecting tickets by airline p, with their hubs and the fewest extra
    hours over a nonstop among them: [[o, d, [hubs], extra hours], ...]"""
    g = {}
    for oh, lst in airline_connections(p).items():
        o, h = oh.split("|")
        for x in lst:
            g.setdefault((o, x[0]), []).append((h, x[6]))
    out = []
    for (o, d), hs in g.items():
        hubs = []
        for h, _ in hs:
            if h not in hubs:
                hubs.append(h)
        out.append([o, d, hubs, min(e for _, e in hs)])
    return out


def connection_price(p, o, d):
    """the airline's fare for a connecting ticket from o to d (the same whatever the hub)"""
    v = S.players[p].get("ConnectionPrices", {}).get(through_key(o, d))
    if v is not None:
        return v
    return [round_price(x) for x in DM.market_params(o, d, current_ym())["Pref"]]


def connecting_tickets(p):
    """ConnectingTickets[p]: the connecting tickets airline p sells (one change of plane at a hub between two
    of its routes), with the hubs, the hours the trip takes beyond a nonstop flight and current fares."""
    if p not in S.players:
        return []
    rows = [{"From": m[0], "To": m[1], "Via": ", ".join(m[2]), "Miles": distance(m[0], m[1]),
             "ExtraHours": round(m[3] / 0.1) * 0.1, "Prices": connection_price(p, m[0], m[1]),
             "ReferenceFares": DM.reference_fares(m[0], m[1])} for m in connection_markets(p)]
    return sorted(rows, key=lambda x: (x["From"], x["To"]))


def _price_triple_q(v):
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(is_num(x) and x > 0 for x in v)


def valid_connection_prices_q(tp):
    if not isinstance(tp, dict):
        return False
    for k, v in tp.items():
        parts = k.split("|") if isinstance(k, str) else []
        if len(parts) != 2 or not all(D.airport_exists_q(x) for x in parts):
            return False
        if not _price_triple_q(v):
            return False
    return True


def set_connection_prices(p, tp):
    if not active_player_q(p):
        return reject("player is not active")
    if not valid_connection_prices_q(tp):
        return reject("give {\"FROM|TO\": [first, economy, cargo], ...} with positive prices")
    queue_action(p, "SetConnPrices", {"Prices": {k: [float(x) for x in v] for k, v in tp.items()}})
    return "Queued: new connecting fares"


def route_through_markets_info(rid):
    """RouteThroughMarkets[routeId]: the through tickets a route sells (passengers who stay on board at
    intermediate stops), with origin, destination, legs ridden and the current prices."""
    if rid not in S.routes:
        return []
    r = S.routes[rid]
    return [{"From": t[0], "To": t[1], "Legs": t[2], "Miles": distance(t[0], t[1]),
             "Prices": through_price(r, t[0], t[1]), "ReferenceFares": DM.reference_fares(t[0], t[1])}
            for t in route_through_markets(r)]


def default_through_prices(r):
    return {through_key(t[0], t[1]): [round_price(x) for x in DM.market_params(t[0], t[1], current_ym())["Pref"]]
            for t in route_through_markets(r)}


def through_price(r, o, d):
    """[first, economy, cargo] ticket prices from o to d on route r when they are not a single leg"""
    v = r.get("ThroughPrices", {}).get(through_key(o, d))
    if v is not None:
        return v
    return [round_price(x) for x in DM.market_params(o, d, current_ym())["Pref"]]


def do_set_connection_prices(p, prices):
    """the queued SetConnPrices action, at the end of the day"""
    if valid_connection_prices_q(prices):
        store_connection_prices(p, prices)
        log_message(p, "New connecting fares in effect.")


def store_connection_prices(p, prices):
    """merge new connecting fares into airline p's, at once: the door pricing.py uses"""
    merged = dict(S.players[p].get("ConnectionPrices", {}))
    merged.update(prices)
    S.players[p]["ConnectionPrices"] = merged


# other boxes, imported last so the import cycle between them resolves (build 38)
from .actions import queue_action, reject  # noqa: E402
from .routes import leg_count, route_leg_pairs  # noqa: E402
