"""routes.py -- routes: creating, renaming, deleting, prices, price optimization schedule, even spacing.

Owns S.routes. Split out of actions.py in build 38 (to-do 59).
"""
import math

from .state import S
from .util import (cfg, current_date, current_year, current_ym, current_month_index, next_id, log_message,
                   round_price, player_name, active_player_q, distance, is_num, fmt_money, route_tag)
from . import data as D
from . import demand as DM
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


# =====================================================================
#  Routes (spec 3-h, 3-i, 3-j, 3-k)
# =====================================================================

def routes_of(p):
    return [r for r in S.routes.values() if r["Owner"] == p]


def route_owned_q(p, rid):
    return rid in S.routes and S.routes[rid]["Owner"] == p


def leg_count(r):
    return len(r["Airports"]) if r["Type"] == "Periodic" else len(r["Airports"]) - 1


def route_leg_pairs(r):
    """list of [from, to], one per leg; a periodic route includes the closing leg back to the start"""
    s = r["Airports"]
    n = len(s)
    return [[s[k], s[(k + 1) % n]] for k in range(leg_count(r))]


def route_label(rid):
    """a route as lists name it; build 75l (to-do 420): its id, name and airports (route_tag) and whether it repeats
    ("R0003 Windy (ATL-CHI), repeats")"""
    if rid in S.routes:
        return route_tag(rid) + (", repeats" if S.routes[rid]["Type"] == "Periodic" else ", flown once")
    return rid


def route_choice_label(rid):
    """build 37 (to-do 68): the route id first, for route lists ("R0003 Windy (ATL-CHI), repeats")"""
    lab = route_label(rid)
    return lab if lab.startswith(rid) else rid + " " + lab


def route_problems(p, stops, typ, check_rights=True):
    n = len(stops)
    if typ not in ("Periodic", "Finite"):
        return "route type must be \"Periodic\" or \"Finite\""
    if n < 2 or n > 8:
        return "a route needs 2 to 8 airports"
    if not all(isinstance(s, str) and D.airport_exists_q(s) for s in stops):
        return "unknown airport in route"
    pairs = ([[stops[k], stops[(k + 1) % n]] for k in range(n)] if typ == "Periodic"
             else [[stops[k], stops[k + 1]] for k in range(n - 1)])
    if typ == "Periodic":
        from . import regional as RG
        cab = RG.cabotage_problem(p, stops)      # build 59 (answer H): strict cabotage
        if cab:
            return cab
    if check_rights and not all(rights_effective_q(p, s) for s in stops):
        bad = []
        for s in stops:
            if not rights_effective_q(p, s) and s not in bad:
                bad.append(s)
        return "no usable landing rights yet at " + ", ".join(bad)
    if any(a == b for a, b in pairs):
        return "the same airport cannot appear twice in a row (including last-to-first on a periodic route)"
    return None


def route_name_taken_q(p, name, except_route):
    """route names must be unique within an airline (routes already created and routes waiting to be created)"""
    return (any(r["Id"] != except_route and r["Name"] == name for r in routes_of(p))
            or any(q["Args"]["Route"] != except_route and q["Args"]["Name"] == name for q in queued_actions(p, "CreateRoute")))


def _name_taken_text(p, nm, except_route=""):
    """to-do 419 (Richard 18 Nov 2026, his 1948 save: Create on the route study had queued BOS-LAX, and creating it again
    by hand said the name was taken by a route he could not find): why a route name is taken, naming the route, and
    where to find one still waiting to be created"""
    q = next((q for q in queued_actions(p, "CreateRoute") if q["Args"]["Route"] != except_route and q["Args"]["Name"] == nm), None)
    if q is not None:
        a = q["Args"]
        return ("%s already has a route called \"%s\": %s, asked for today and made at the end of today. It is in Your "
                "routes on the Routes page, marked \u23f3 waiting, where Cancel takes it back; or choose another name"
                % (player_name(p), nm, route_tag(a["Route"])))
    r = next((r for r in routes_of(p) if r["Id"] != except_route and r["Name"] == nm), None)
    return "%s already has a route called \"%s\"%s: choose another name" % (
        player_name(p), nm, (" (%s)" % route_tag(r["Id"])) if r else "")


def unique_route_name(p, base):
    k, n = 2, base
    while route_name_taken_q(p, n, ""):
        n = "%s (%d)" % (base, k)
        k += 1
    return n


# ---------- even spacing (to-do item 1, build 28) ----------
# With "Space aircraft evenly" on, an aircraft ready to leave an airport of its route waits until the last other
# aircraft of the route to leave that airport left at least (one full trip around the route / aircraft on the
# route) ago. Each aircraft waits once to get into position and then keeps its place (curfews and the daily
# block-hour limit make it drift a little). The route remembers the last departure from each of its stops (since build 33b;
# before, from each airport, which grounded aircraft on routes calling at an airport more than once per trip).
# Since build 29 the aircraft this concerns move through each day together, in time order
# (simulation.process_in_time_order), so the last departure is the last one in time. Before, each aircraft flew
# its whole day before the next one moved, and the record could already hold a later departure of the same day.
def set_route_spacing(p, rid, on):
    """takes effect at once: it only changes when aircraft leave from now on"""
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    r = S.routes[rid]
    r["Spacing"] = bool(on)
    if not on:
        r.pop("LastDepartures", None)
    log_message(p, "Route %s: aircraft %s." % (rid, "spaced evenly" if on else "leave as soon as they are ready"))
    return "Route %s: %s" % (rid, "aircraft are spaced evenly around the route" if on else "aircraft leave as soon as they are ready")


def set_route_keep_last(p, rid, on):
    """to-do 533 (Richard 8 Dec 2026): the route's Keep last switch, off unless set, for any airline's route: while it is
    on, no policy order takes the route's last aircraft off it (move, sale, trade-in), deletes the route or changes its
    stops (Improve routes, Serve's milk runs), so a skeleton network keeps its structure. Takes effect at once"""
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    r = S.routes[rid]
    if on:
        r["KeepLast"] = True
    else:
        r.pop("KeepLast", None)
    log_message(p, "Route %s: Keep last %s." % (rid, "on" if on else "off"))
    return "Route %s: %s" % (rid, "Keep last on: the policy keeps its last aircraft and its stops, and never deletes it" if on else
                             "Keep last off: the policy may change its stops, take every aircraft off it, and delete it once empty")


def route_cycle_days(r, typ):
    """days for one full trip around route r (a finite route: from end to end) by aircraft type typ, with the
    turnaround at each stop, ignoring curfews"""
    turn = cfg("Aircraft", "TurnaroundHours")
    return sum(D.block_hours(typ, distance(*pr)) + turn for pr in route_leg_pairs(r)) / 24.0


def spacing_cycle_days(r, typ, laps=6):
    """to-do 273 (Richard 13 Nov 2026): the days one aircraft of type typ really takes to go once around route r, with the
    curfew and the daily block-hour limit (Operations: CurfewStartHour, CurfewEndHour, MaxBlockHoursPerDay), as the game
    flies it: the average over `laps` trips of one aircraft that leaves whenever it may. route_cycle_days leaves out the
    night: with a curfew 0-6 and 10 block hours per day, a DC-4 on New York to San Juan (7.5 hours a leg) flies one leg a
    day, so a round trip takes 2 days, not 0.7, and spacing by 0.7 days put 3 of 4 aircraft on the same day. Never less
    than route_cycle_days"""
    base = route_cycle_days(r, typ)
    pairs = route_leg_pairs(r)
    if not pairs:
        return base
    key = (tuple(r["Airports"]), r.get("Type"), typ, tuple(sorted(D.ops_cfg().items())), cfg("Aircraft", "TurnaroundHours"))
    hit = _CYCLE_CACHE.get(key)
    if hit is not None:
        return hit
    o = D.ops_cfg()
    turn = cfg("Aircraft", "TurnaroundHours") / 24.0
    blks = [D.block_hours(typ, distance(*pr)) for pr in pairs]
    t = D.curfew_adjust(0.0)
    bday, used = math.floor(t), 0.0
    starts = []
    for _ in range(laps + 1):
        for k, h in enumerate(blks):
            for _guard in range(4):
                t = D.curfew_adjust(t)
                if math.floor(t) != bday:
                    bday, used = math.floor(t), 0.0
                if used > 0 and used + h > o["MaxBlockHoursPerDay"]:
                    t = float(math.floor(t) + 1)
                    continue
                break
            if k == 0:
                starts.append(t)
            used += h
            t += h / 24.0 + turn
    v = max(base, (starts[-1] - starts[0]) / laps)
    _CYCLE_CACHE[key] = v
    return v


_CYCLE_CACHE = {}


def spacing_wait_until(a, t):
    """the earliest time aircraft a may leave its airport under even spacing, or t when it need not wait"""
    r = S.routes.get(a["Route"])
    if not r or not r.get("Spacing"):
        return t
    if a.get("NextRoute") or a.get("StopAt"):
        # to-do 296 (13 Nov 2026, naive-bot audit): an aircraft leaving its route (it sells no tickets) is not held back
        # by the route's spacing; in build 74b one queued to change routes waited behind the spacing a whole month
        return t
    last = (r.get("LastDepartures") or {}).get(spacing_key(a))
    if not last or last[1] == a["Id"]:
        return t
    types = [x["Type"] for x in S.aircraft.values() if x["Route"] == r["Id"]]
    if len(set(types)) > 1:
        # to-do 305 (13 Nov 2026, naive-bot D2): on a route flown by more than one type each type is spaced among its own
        # aircraft, by its own cycle. Spaced all together, by each aircraft's own cycle, a DC-3 on CHS-DFW (one leg per day)
        # beside a DC-4 (two legs per day) waited a whole operating day after the DC-4's 06:00 departure, met the DC-4 leaving
        # at 06:00 again the next day, and never flew
        last = (r.get("LastDepartures") or {}).get(spacing_key(a) + "|" + a["Type"])
        if not last or last[1] == a["Id"]:
            return t
    n = sum(1 for x in types if x == a["Type"])
    if n < 2:
        return t
    # to-do 273: the real cycle, nights included; to-do 275: its operating time shared out among the aircraft and counted
    # in operating time, so that the n departures of a cycle all fall outside the curfew; never less than the bare trip / n
    cyc = max(spacing_cycle_days(r, a["Type"]) * operating_fraction(), route_cycle_days(r, a["Type"]))
    return max(t, operating_add(last[0], cyc / n))


def operating_fraction():
    """the part of each day outside the curfew (Operations CurfewStartHour, CurfewEndHour): 0.75 for a curfew 0-6"""
    o = D.ops_cfg()
    return (24.0 - (o["CurfewEndHour"] - o["CurfewStartHour"]) % 24) / 24.0


def operating_add(t, days):
    """to-do 275 (13 Nov 2026, found by the naive-bot tests): the time `days` of operating time (time outside the curfew)
    after t. Even spacing counted the gap in clock time, so with a curfew 0-6 four DC-3s a day on New York to Chicago were
    spaced 6 hours apart from 06:00 and the fourth slot fell at midnight, in the curfew: that aircraft waited for a slot that
    every departure pushed on and never flew. A gap that ends exactly as the curfew starts ends when it ends."""
    o = D.ops_cfg()
    s, e = o["CurfewStartHour"], o["CurfewEndHour"]
    if s == e:
        return t + days
    t = D.curfew_adjust(t)
    left = days
    for _guard in range(10000):
        d = math.floor(t)
        cs = d + s / 24.0
        if cs <= t + 1e-12:
            cs += 1.0
        if left < cs - t - 1e-9:
            return t + left
        left -= cs - t
        t = D.curfew_adjust(cs)
        if left <= 1e-9:
            return t
    return t


def spacing_key(a):
    """the stop of its route the aircraft is leaving (its position, 1 = first stop): since build 33b departures are spaced
    per stop, not per airport, so a route that calls at an airport twice in one trip (ATL-NYC-BOS-NYC) lets out twice
    as many departures there; spaced per airport, aircraft queued at such an airport and the last in line never left"""
    return "%d" % a["Pos"]


def note_departure(a, t):
    r = S.routes.get(a["Route"])
    if r and r.get("Spacing"):
        ld = r.setdefault("LastDepartures", {})
        ld[spacing_key(a)] = [float(t), a["Id"]]
        if any(x["Route"] == r["Id"] and x["Type"] != a["Type"] for x in S.aircraft.values()):
            ld[spacing_key(a) + "|" + a["Type"]] = [float(t), a["Id"]]      # to-do 305: each type spaced among its own


def spacing_applies_q(a):
    """the aircraft flies a route with spacing on, or may join one today (a route change waiting for it to land)"""
    rids = [a["Route"], a.get("NextRoute", "")] + [x["Args"]["Route"] for x in a.get("Pending", []) if x["Action"] == "AssignRoute"]
    # build 59: a route with a timetable cap too, since its aircraft share the route's last trip start
    return any(S.routes.get(rid, {}).get("Spacing") or (rid in S.routes and weekly_cap(S.routes[rid])) for rid in rids)


# ---------- build 59 (item 3, Richard's choice (a), 5 Nov): the timetable cap, "Departures per week" ----------
# A repeating route may fly fewer trips than its aircraft could: "all" (the default) as before; a number N: at most N
# trips per week, each one around the whole route (on a route A-B, N departures per week each way); "auto": the number with
# the best projected profit, chosen again on the 1st of each month (auto_timetables). An aircraft about to start a trip
# from the route's first stop waits until 7 / N days after the route's last trip began. If every number loses, an auto
# route flies once a week and is flagged ("TimetableLoss"); a route Serve keeps to a city is then left to Serve's money
# guard, any other to Trim losers, as for any losing route.
TIMETABLE_STEPS = list(range(1, 15)) + [21, 28, 35, 42, 49, 56]


def timetable_setting(r):
    """"all", "auto" or a whole number of trips per week"""
    v = r.get("Timetable", "all")
    return v if v in ("all", "auto") else int(v)


def weekly_cap(r):
    """trips per week the route may fly now, or None for no cap"""
    if r.get("Type") != "Periodic":
        return None
    v = r.get("Timetable", "all")
    if v == "all":
        return None
    if v == "auto":
        n = r.get("TimetableN")
        return int(n) if n else None
    return int(v)


def timetable_text(r):
    v = timetable_setting(r)
    if v == "all":
        return "all"
    if v == "auto":
        n = weekly_cap(r)
        return "auto (%s)" % ("all" if n is None else "%d per week" % n)
    return "%d per week" % v


def set_route_timetable(p, rid, value):
    """value: "all", "auto" or a whole number of trips per week (1 or more). Takes effect at once."""
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    r = S.routes[rid]
    v = str(value).strip().lower()
    if r["Type"] != "Periodic":
        return reject("Departures per week applies to repeating routes only; route %s is flown once" % rid)
    if v in ("", "all"):
        r.pop("Timetable", None)
        r.pop("TimetableN", None)
        r.pop("TimetableLoss", None)
        r.pop("LastTripStart", None)
    elif v == "auto":
        r["Timetable"] = "auto"
        choose_timetable(r)
    else:
        try:
            n = int(float(v))
        except ValueError:
            return reject('Departures per week must be "all", "auto" or a whole number such as 7, not "%s"' % value)
        if n < 1 or n != float(v):
            return reject("Departures per week must be a whole number of 1 or more (or all, or auto), not %s" % value)
        r["Timetable"] = n
        r.pop("TimetableN", None)
        r.pop("TimetableLoss", None)
    log_message(p, "Route %s: departures per week %s." % (rid, timetable_text(r)))
    return "Route %s: departures per week %s" % (rid, timetable_text(r))


def timetable_wait_until(a, t):
    """the earliest time aircraft a may start a trip from its route's first stop under the route's timetable cap"""
    r = S.routes.get(a["Route"])
    if not r or a.get("Pos") != 1:
        return t
    n = weekly_cap(r)
    last = r.get("LastTripStart")
    if not n or last is None:
        return t
    return max(t, float(last) + 7.0 / n)


def note_trip_start(a, t):
    r = S.routes.get(a["Route"])
    if r and a.get("Pos") == 1 and weekly_cap(r):
        r["LastTripStart"] = float(t)


def natural_trips_a_week(r):
    """trips per week the route's aircraft fly with no cap"""
    from . import pricing as PR
    return sum(PR.leg_frequency(r, a["Type"]) for a in PR.route_aircraft(r["Id"])) * 7.0 / 30.4


def choose_timetable(r):
    """auto: the number of trips per week with the best projected profit (ties: the most trips); once a week, flagged,
    when every number loses. Returns the projected profit of the choice."""
    from . import pricing as PR
    nat = natural_trips_a_week(r)
    if nat <= 0:
        r.pop("TimetableN", None)
        r.pop("TimetableLoss", None)
        return 0.0
    best_n, best = None, PR._project(dict(r, Timetable="all"))["Profit"]
    for n in TIMETABLE_STEPS:
        if n >= nat:
            break
        v = PR._project(dict(r, Timetable=n))["Profit"]
        if v > best + 1e-6:
            best_n, best = n, v
    was = bool(r.get("TimetableLoss"))
    if best < 0:
        best_n = 1
        best = PR._project(dict(r, Timetable=1))["Profit"]
        r["TimetableLoss"] = True
        if not was:
            log_message(r["Owner"], "Route %s %s loses money at every number of departures per week (best: %s per month at once a week); "
                        "it flies once a week." % (r["Id"], "-".join(r["Airports"]), fmt_money(best)))
    else:
        r.pop("TimetableLoss", None)
    if best_n is None:
        r["TimetableN"] = 0          # all
    else:
        r["TimetableN"] = best_n
    PR.invalidate_route_index()
    return best


def auto_timetables():
    """on the 1st of each month: the auto timetables of every airline's routes"""
    for r in list(S.routes.values()):
        if r.get("Timetable") == "auto" and active_player_q(r["Owner"]):
            choose_timetable(r)


def set_route_express(p, rid, on):
    """build 39 (to-do 50): an express route gives its seats first to passengers riding to the end of the line (the trips
    of the most legs a departure sells, such as BOS-LAX on BOS-CHI-DFW-DEN-LAX); everyone else shares the seats left, first
    come, first served. Takes effect at once. From deregulation on, seat values fill the longest trips first anyway."""
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    S.routes[rid]["Express"] = bool(on)
    return "Route %s is %s." % (rid, "an express route: end-to-end passengers get seats first" if on else "no longer an express route")


def rename_route(p, rid, name):
    """Renaming changes nothing in the simulation, so it takes effect at once rather than at the end of the day."""
    nm = (name or "").strip()
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    if nm == "":
        return reject("type a new name first")
    if route_name_taken_q(p, nm, rid):
        return reject(_name_taken_text(p, nm, rid))
    old = S.routes[rid]["Name"]
    S.routes[rid]["Name"] = nm
    log_message(p, "Route %s renamed from \"%s\" to \"%s\"." % (rid, old, nm))
    return "Route %s is now called \"%s\"" % (rid, nm)


def queue_create_route(p, stops, typ, name, reposition=False, express=False, prices=None, why="", keep_last=False):
    """returns [routeId] when queued, or a "Rejected: ..." string. prices (to-do 270): the route's fares on each leg
    instead of the reference fares, with `why` saying where they come from in its message"""
    nm = name.strip() if isinstance(name, str) else ""
    if not active_player_q(p):
        prob = "player is not active"
    elif nm != "" and route_name_taken_q(p, nm, ""):
        prob = _name_taken_text(p, nm)
    else:
        prob = route_problems(p, stops, typ)
    if isinstance(prob, str):
        return reject(prob)
    rid = next_id("Route", "R")
    queue_action(p, "CreateRoute", dict({"Route": rid, "Airports": list(stops), "Type": typ, "Name": nm if nm != "" else rid},
                                        **dict({"Reposition": True} if reposition else {}, **({"Express": True} if express else {}),
                                               **({"Prices": prices, "PricesWhy": why} if prices else {}),
                                               **({"KeepLast": True} if keep_last else {}))))
    return [rid]


def trial_route_put(r):
    """build 74h (to-do 318): a route record put in the game for the moment of an estimate only
    (pricing.effect_on_own_routes); it must be taken out again with trial_route_drop"""
    S.routes[r["Id"]] = r


def trial_route_drop(rid):
    S.routes.pop(rid, None)


def create_route(p, stops, typ="Periodic", name=None, keep_last=False):
    # build 75g (Richard 15 Nov 2026): a route made by hand without a name is named by its stops (LON-MUC, NYC-GOH-LON-GOH),
    # as the policies' routes are, not by its number
    if not (name.strip() if isinstance(name, str) else "") and stops:
        name = unique_route_name(p, "-".join(stops))
    same = [r for r in routes_of(p) if not r.get("Reposition") and set(r["Airports"]) == set(stops)]
    res = queue_create_route(p, stops, typ, name, keep_last=keep_last)
    if isinstance(res, str):
        return res
    # build 75g (Richard 15 Nov 2026): a route with the same airports as one the airline has is made (it may be wanted, with
    # another order of stops or type), but the answer says so
    return "Queued: create route " + route_tag(res[0]) + ("" if not same else (
        "; note: your route %s already flies these airports" % route_tag(same[0]["Id"])))


def default_route_prices(r):
    return [[round_price(x) for x in DM.market_params(a, b, current_ym())["Pref"]] for a, b in route_leg_pairs(r)]


def do_create_route(p, args):
    prob = route_problems(p, args["Airports"], args["Type"])
    if isinstance(prob, str):
        log_message(p, "Route " + args["Route"] + " not created: " + prob)
        return
    r = {"Id": args["Route"], "Owner": p, "Name": args["Name"], "Type": args["Type"],
         "Airports": list(args["Airports"]), "Prices": [], "Created": list(current_date()),
         # build 34: new routes space their aircraft evenly unless the box is unticked (routes of older saves keep theirs)
         "Spacing": bool(args.get("Spacing", True)),
         # build 35: a route is re-priced when its aircraft change (build 72: policy.reprice_on_change); a new route has none yet
         "PolicyAircraft": args.get("PolicyAircraft", 0)}
    if args.get("Express"):
        r["Express"] = True         # build 39 (to-do 50): see set_route_express
    if args.get("KeepLast"):
        r["KeepLast"] = True        # to-do 533: see set_route_keep_last
    if args.get("MadeBy"):
        r["MadeBy"] = args["MadeBy"]  # build 39: "policy" for a route the policy made (Improve routes may change it)
    if args.get("Reposition"):
        # build 39 (to-do 71): a repositioning flight, flown once to take an aircraft to another route; it sells tickets to
        # its own stops (all at or before the airport where the aircraft joins that route)
        r["Reposition"] = True
    r["Prices"] = default_route_prices(r)
    r["ThroughPrices"] = default_through_prices(r)
    how = "Prices set to reference fares."
    if args.get("Prices") and valid_prices_q(r, args["Prices"]):
        # to-do 270: a route made from the Best new routes table keeps the fares of its estimate
        r["Prices"] = [[round_price(x) for x in leg] for leg in args["Prices"]]
        how = "Prices set to %s." % (args.get("PricesWhy") or "the fares given")
    S.routes[args["Route"]] = r
    log_message(p, "Route " + route_label(args["Route"]) + ", created. " + how)


def delete_route(p, rid):
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    queue_action(p, "DeleteRoute", {"Route": rid})
    return "Queued: delete route " + rid + _orders_for_text(p, rid)


def _orders_for_text(p, rid):
    """build 75d (UI check and Richard's Route 19, 15 Nov 2026): a route deleted while aircraft on order name it as their
    route on delivery says so; those aircraft wait at home when delivered unless their route is changed in On order"""
    os_ = sorted(o["Id"] for o in S.orders.values() if o.get("Player") == p and o.get("Route") == rid)
    if not os_:
        return ""
    return ("; %s on order %s it as %s route on delivery: once it is deleted, %s at home when delivered unless you choose "
            "another route in the Fleet page's On order list" % (
                ", ".join(os_), "names" if len(os_) == 1 else "name", "its" if len(os_) == 1 else "their",
                "it waits" if len(os_) == 1 else "they wait"))


def do_delete_route(p, rid):
    users = [a for a in S.aircraft.values() if a["Route"] == rid]
    if not route_owned_q(p, rid):
        return
    if users:
        log_message(p, "Route " + rid + " not deleted: aircraft " + ", ".join(a["Id"] for a in users) + " still assigned.")
    else:
        from . import analysis as AN
        AN.note_closed(rid)
        tail = _orders_for_text(p, rid)
        tag = route_tag(rid)       # to-do 420: named with its airports while it still exists
        del S.routes[rid]
        log_message(p, "Route " + tag + " deleted" + tail + ".")


def valid_prices_q(r, prices):
    return (isinstance(prices, (list, tuple)) and len(prices) == leg_count(r)
            and all(isinstance(x, (list, tuple)) and len(x) == 3 and all(is_num(v) for v in x) for x in prices)
            and all(v > 0 for x in prices for v in x))


def valid_through_prices_q(r, tp):
    """through prices: {"NYC|PAR": [first, economy, cargo], ...} for through markets of the route"""
    if not isinstance(tp, dict):
        return False
    keys = {through_key(t[0], t[1]) for t in route_through_markets(r)}
    return all(k in keys for k in tp) and all(_price_triple_q(v) for v in tp.values())


def set_route_prices(p, rid, prices, through=None):
    through = {} if through is None else through
    if not route_owned_q(p, rid):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    if not valid_prices_q(S.routes[rid], prices):
        return reject("give one [first, economy, cargo] list of positive prices per leg")
    if not valid_through_prices_q(S.routes[rid], through):
        return reject("through prices must be {\"FROM|TO\": [first, economy, cargo], ...} for through markets of the route")
    queue_action(p, "SetPrices", {"Route": rid, "Prices": [[float(v) for v in x] for x in prices],
                                  "Through": {k: [float(x) for x in v] for k, v in through.items()}})
    return "Queued: new prices for " + rid


def optimize_route_prices(p, rid):
    """OptimizeRoutePrices[p, rid]: queue an optimization of the route's prices (see pricing.optimize_route_all)."""
    if route_owned_q(p, rid) or rid in [q["Args"]["Route"] for q in queued_actions(p, "CreateRoute")]:
        queue_action(p, "OptimizeRoute", {"Route": rid})
        return "Queued: optimize prices of " + rid
    return reject("no route " + str(rid) + " belonging to " + player_name(p))


def optimize_all_now(p):
    """build 34 (to-do 32): optimize the prices of all the airline's routes and its connecting fares at the end of today"""
    if not active_player_q(p):
        return reject("player is not active")
    if not routes_of(p):
        return reject("no routes to optimize: create a route first (Routes page)")
    if queued_actions(p, "OptimizeAll"):
        return reject("already queued for the end of today")
    queue_action(p, "OptimizeAll", {})
    return "Queued: optimize the prices of all your routes at the end of today"


def set_optimization_schedule(p, months):
    """spec 3-k / 3-n: months between automatic optimizations; 0 switches the schedule off"""
    if p not in S.players:
        return reject("unknown player")
    if not isinstance(months, int) or months < 0:
        return reject("give a whole number of months, 0 or more")
    queue_action(p, "Schedule", {"Months": months})
    return "Queued: automatic optimization off" if months == 0 else "Queued: optimize now and every %d month(s)" % months


def do_schedule(p, k):
    from . import pricing as PR
    S.players[p]["OptimizeEvery"] = k
    if k > 0:
        PR.optimize_all_routes(p)
        S.players[p]["NextOptimize"] = current_month_index() + k
        log_message(p, "%s: prices optimized; next automatic optimization in %d month(s)." % (player_name(p), k))
    else:
        log_message(p, player_name(p) + ": automatic price optimization switched off.")


def do_set_prices(p, args):
    """the queued SetPrices action, at the end of the day"""
    rid = args["Route"]
    if route_owned_q(p, rid) and valid_prices_q(S.routes[rid], args["Prices"]):
        S.routes[rid]["Prices"] = args["Prices"]
        th = args.get("Through")
        if isinstance(th, dict) and valid_through_prices_q(S.routes[rid], th):
            merged = dict(S.routes[rid].get("ThroughPrices", {}))
            merged.update(th)
            S.routes[rid]["ThroughPrices"] = merged
        cap = D.fare_cap_factor(current_year())
        log_message(p, "New prices in effect on route " + rid + "." + (
            (" (Fares are regulated: nothing above %s times the reference fare is charged.)" % _num_str(cap))
            if cap < math.inf else ""))


def _num_str(x):
    return ("%g" % x) if isinstance(x, float) else str(x)


def store_prices(rid, prices, through=None):
    """new leg prices (and, when given, through prices) for route rid, at once: the door pricing.py uses"""
    S.routes[rid]["Prices"] = prices
    if through is not None:
        S.routes[rid]["ThroughPrices"] = through


def drop_routes_of(p):
    """a bankrupt airline loses its routes"""
    S.routes = {k: v for k, v in S.routes.items() if v["Owner"] != p}


def run_scheduled_optimization(mi):
    """spec 3-k: on the 1st of month mi, optimize the prices of the airlines whose schedule says so"""
    from . import pricing as PR
    for p in S.players:
        pl = S.players[p]
        if active_player_q(p) and pl["OptimizeEvery"] > 0 and mi >= pl["NextOptimize"]:
            PR.optimize_all_routes(p)
            pl["NextOptimize"] = mi + pl["OptimizeEvery"]
            log_message(p, player_name(p) + ": scheduled price optimization done.")


# other boxes, imported last so the import cycle between them resolves (build 38)
from .actions import queue_action, queued_actions, reject  # noqa: E402
from .rights import rights_effective_q  # noqa: E402
from .tickets import _price_triple_q, default_through_prices, route_through_markets, through_key  # noqa: E402
