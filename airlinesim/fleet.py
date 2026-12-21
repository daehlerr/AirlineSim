"""fleet.py -- aircraft and aircraft orders: buying, delivery, cancelling, selling, refitting, putting an aircraft
on a route or taking it off, and the cash checks behind orders.

Owns S.aircraft (except the flying fields simulation.py moves) and S.orders. Split out of actions.py in build 38 (to-do 59).
"""
import math

from .state import S
from .util import (cfg, current_day, current_date, current_year, current_month_index, month_from_index, month_index,
                   days_from_civil, civil_from_days, add_months, days_in_month, date_string, time_string, next_id,
                   log_message, adjust_cash, fmt_money, player_name, active_player_q, home_base, distance, human_q, route_tag)
from . import data as D
from . import seams as SEAMS
from . import taxes as TX
from . import usedmarket as UM
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


# =====================================================================
#  Aircraft (spec 3-a, 3-b, 3-l)
# =====================================================================


def SPLIT_TEXT(s):
    """a split as the player typed it, for the message that refuses it (build 71a): first 15, economy 80, cargo 0 = 95%"""
    try:
        f, e, c = s
        return "first %s, economy %s, cargo %s%s" % (
            "?" if f is None else f, "?" if e is None else e, "?" if c is None else c,
            "" if None in (f, e, c) else " = %d%%" % sum(s))
    except (TypeError, ValueError):
        return str(s)

def aircraft_of(p):
    return [a for a in S.aircraft.values() if a["Owner"] == p]


def owns_aircraft_q(p, aid):
    return aid in S.aircraft and S.aircraft[aid]["Owner"] == p


def create_aircraft(p, typ, split, date, location, tag=""):
    aid = next_id("Aircraft", "AC")
    S.aircraft[aid] = {"Id": aid, "Owner": p, "Type": typ, "Split": list(split),
                       "Seats": D.seats_from_split(typ, split), "Purchased": list(date), "Location": location,
                       "Status": "Idle", "Route": "", "Pos": 0, "From": location, "To": location,
                       "DepartTime": 0.0, "ArriveTime": 0.0, "ReadyTime": float(days_from_civil(date)), "RefitUntil": 0,
                       "Pending": [], "Note": "", "BlockDay": -10 ** 9, "BlockToday": 0.0,
                       "NextRoute": "", "StopAt": ""}
    if tag:
        S.aircraft[aid]["Tag"] = tag
    return aid


def replace_starting_fleet(p, typ):
    """to-do 488: an airline that joins with the starting position of the year: the aircraft it was given when the game
    started (never flown) leave the game, and one new aircraft of type typ waits where they stood (its home base). Gives
    that airport"""
    old = sorted(aid for aid, a in S.aircraft.items() if a["Owner"] == p)
    at = (S.aircraft[old[0]].get("Location") if old else None) or S.players[p].get("HomeBase") or S.config.get("HomeBase")
    for aid in old:
        S.players[p].setdefault("GoneAircraft", {})[aid] = {"Type": S.aircraft[aid]["Type"], "How": "replaced at the start",
                                                            "Date": list(current_date())}
        del S.aircraft[aid]
    create_aircraft(p, typ, S.players[p].get("DefaultSplit") or S.config["DefaultSplit"], current_date(), at)
    return at


def max_fleet(p=None):
    """the most aircraft (and orders) an airline may have; build 54 (to-do 128): MaxFleetSize 0 is no limit (a Regional
    game's default until build 64a). Build 72 (Richard 6 Nov 2026, the Analytical Tool): a Regional game with fleet limits
    per territory (Regional "TerritoryFleetLimits", {territory: limit}) gives airline p the sum of its territories' limits;
    a territory with none (or 0) makes it unlimited, and its aircraft fly anywhere in its territories"""
    if p is not None:
        tl = (S.config.get("Regional") or {}).get("TerritoryFleetLimits")
        if isinstance(tl, dict) and S.config.get("GameType") == "Regional":
            from . import regional as RG
            ts = RG.parts(S.players.get(p, {}).get("Territory") or "") or []
            lims = [int(tl.get(t) or 0) for t in ts]
            return sum(lims) if lims and all(x > 0 for x in lims) else 10 ** 9
    n = S.config.get("MaxFleetSize", 100)
    return n if n else 10 ** 9


IDLE_CASH_MONTHS = 3     # build 74r (to-do 371): months of idle cash before the cash box says so


def note_idle_cash():
    """build 74r (to-do 371, naive bot E2, 14 Nov 2026: with Route advice off it stopped ordering in May 1947 and ended
    with 80% of its net worth in idle cash, never having found the route study): on the 1st of each month, an airline with
    nothing on order, room in its fleet and cash available for the cheapest aircraft on sale counts one more month of idle
    cash (IdleCashMonths); an order, or cash short of that, sets it back to 0. Only the cash box reads it (web.cash_banner)"""
    yr = current_year()
    prices = [D.aircraft_price(t) for t in D.available_types(yr)]
    for p, pl in S.players.items():
        if not active_player_q(p):
            continue
        idle = (bool(prices) and not orders_of(p) and fleet_count(p) < max_fleet(p) and cash_available(p) >= min(prices))
        pl["IdleCashMonths"] = pl.get("IdleCashMonths", 0) + 1 if idle else 0


def idle_cash_months(p):
    """build 74r (to-do 371): months in a row the airline's cash has been idle (note_idle_cash); 0 once it orders"""
    if orders_of(p) or queued_actions(p, "BuyAircraft"):
        return 0
    if not time_to_use_order_q():
        return 0
    return S.players[p].get("IdleCashMonths", 0)


def time_to_use_order_q():
    """build 74t (to-do 378, naive bots: the idle-cash line came up on 1 Dec 1948, the game's last month, and after the game
    was over): an aircraft ordered today, of some type on sale, would arrive with at least 3 months of the game left"""
    from .simulation import game_over_q
    if game_over_q():
        return False
    end = month_index(S.config["EndDate"]) if S.config.get("EndDate") else current_month_index() + 1200
    return any(estimated_delivery_month(t) <= end - 2 for t in D.available_types(current_year()))


def idle_cash_alert_q(p):
    """build 74s (to-do 372, naive bot H2: the cash box's note said idle 6 months and it never bought the study, while its
    cash grew from $3.5M to $12.6M): the red line on every page is shown after IDLE_CASH_MONTHS idle months, until the
    player presses Not now (then again the next month it is still idle)"""
    return (idle_cash_months(p) >= IDLE_CASH_MONTHS and S.players[p].get("IdleCashSeen") != current_month_index())


def dismiss_idle_cash(p):
    """build 74s (to-do 372): Not now on the idle-cash line: gone until next month"""
    S.players[p]["IdleCashSeen"] = current_month_index()
    return "OK: the idle-cash line is gone until next month (the cash box still says so)."


def rivals_by_pair(p):
    """build 74s (to-do 374): {(a, b) sorted: the other airlines with an aircraft on a route flying that city pair}"""
    out = {}
    pairs = {}
    for a in S.aircraft.values():
        if a["Owner"] == p or not a["Route"] or a["Route"] not in S.routes or a["Status"] == "Blocked":
            continue
        rid = a["Route"]
        if rid not in pairs:
            pairs[rid] = {tuple(sorted(pr)) for pr in route_leg_pairs(S.routes[rid])}
        for k in pairs[rid]:
            out.setdefault(k, set()).add(a["Owner"])
    return out


def note_order_rivals(p):
    """build 74t (to-do 377, naive bots J2 and K2: the estimate of an order's route on delivery fell from $53,800 to $3,500
    a month without a word when a computer opened Frankfurt-Helsinki): when another airline begins flying a city pair of
    the route an order of a person's airline joins on delivery, the day's messages say so, and the On order row keeps the
    note (RivalNote) until delivery. The rivals seen are kept on the order (Rivals); the first look only records them"""
    if not human_q(p):
        return
    mine = [o for o in orders_of(p) if o.get("Route") and o["Route"] in S.routes]
    if not mine:
        return
    rivals = rivals_by_pair(p)
    for o in mine:
        r = S.routes[o["Route"]]
        pairs = {tuple(sorted(pr)) for pr in route_leg_pairs(r)}
        now = sorted({x for k in pairs for x in rivals.get(k, ())})
        was = o.get("Rivals")
        o["Rivals"] = now
        new = [x for x in now if was is not None and x not in was]
        if new:
            on = sorted("-".join(k) for k in pairs if any(x in rivals.get(k, ()) for x in new))
            note = "%s began flying %s on %s" % (" and ".join(player_name(x) for x in new), ", ".join(on),
                                                date_string(list(current_date())))
            o["RivalNote"] = note
            log_message(p, "Order %s (%s) joins route %s on delivery: %s; the route's estimate may have fallen (Routes page, "
                        "Route outlook)." % (o["Id"], o["Type"], route_text(p, o["Route"]), note))


def sales_to_come(p):
    """build 74s (to-do 373, naive bot H2 sold an aircraft in the air and could not order that day): the airline's sales
    not made yet: queued today, or waiting for the aircraft to land. [{Aircraft, Value, Lands (fractional day or None), At}]"""
    out = []
    ids = [q["Args"]["Aircraft"] for q in queued_actions(p, "SellAircraft")]
    ids += [a["Id"] for a in aircraft_of(p) if any(x["Action"] == "SellAircraft" for x in a["Pending"])]
    for aid in ids:
        if aid in S.aircraft and aid not in [x["Aircraft"] for x in out]:
            a = S.aircraft[aid]
            fly = a["Status"] == "Flying"
            out.append({"Aircraft": aid, "Value": D.aircraft_sale_value(aid), "Lands": a["ArriveTime"] if fly else None,
                        "At": a["To"] if fly else a["Location"]})
    return out


def sale_when_text(aid):
    """build 74s (to-do 373): when a sale asked for now is made: the end of today, or, for an aircraft in the air then,
    when it lands (an aircraft on a route is often in the air at midnight)"""
    a = S.aircraft[aid]
    if a["Status"] == "Flying":
        return "it is in the air: sold when it lands at %s, about %s" % (a["To"], time_string(a["ArriveTime"]))
    if a["Route"]:
        return ("sold at the end of today if it is on the ground then; if it is flying, when it lands. The money comes "
                "then, so it cannot pay for an order today")
    return "sold at the end of today"


def orders_of(p):
    return [o for o in list(S.orders.values()) if o["Player"] == p]


def _trade_ins(p):
    """build 40: aircraft of p that an order (placed or queued today) will replace: each such pair counts once against
    the fleet limit, so a replacement may take the fleet over the limit until the old aircraft is sold"""
    olds = {o.get("TradeIn") for o in orders_of(p)} | {q["Args"].get("TradeIn") for q in queued_actions(p, "BuyAircraft")}
    return {a for a in _handed(p, olds) if a and owns_aircraft_q(p, a)}


def _handed(p, olds):
    """to-do 486: an aircraft handed down stays when its replacement arrives, and the aircraft it was handed down for goes"""
    hd = S.players[p].get("PolicyHandDown") if p in S.players else None
    if not hd:
        return olds
    return (set(olds) - {e["Donor"] for e in hd}) | {e["Sell"] for e in hd if e.get("Sell")}


def fleet_count(p):
    """aircraft, orders and today's queued orders, an aircraft and the order that will replace it counted once"""
    return (len(aircraft_of(p)) + len(orders_of(p)) + len(queued_actions(p, "BuyAircraft")) + len(queued_actions(p, "BuyUsed"))
            - len(_trade_ins(p)))


def fleet_full_q(p):
    return fleet_count(p) >= max_fleet(p)


def _trade_in_ok(p, trade_in):
    return bool(trade_in) and owns_aircraft_q(p, trade_in) and trade_in not in _trade_ins(p)


POLICY_ORDERING = {"on": False}   # build 75e (to-do 395): True while the day's policy orders run (policy.daily_tick, turn_tick)


def after_game_end_q(typ):
    """build 75e (to-do 395, naive bot G5: Autopilot ordered 10 DC-6s, $7.3M, in the last three months of a game that ended
    before they could be delivered): an order of type typ placed today would be delivered after the game's last month"""
    if not S.config.get("EndDate"):
        return False
    return estimated_delivery_month(typ) > month_index(S.config["EndDate"])


def buy_aircraft(p, typ, split=None, tag="", trade_in="", route=""):
    """build 40: tag is a label the order and the aircraft carry, so the policy knows which delivery is which; trade_in is
    an aircraft of p the new one will replace (it is sold on delivery), so the order may go over the fleet limit. Build 74h
    (to-do 327): route is a route of p the aircraft is put on when it is delivered (order_route_problem)"""
    s = S.players[p]["DefaultSplit"] if (split is None and p in S.players) else split
    known = typ in S.data["AircraftTypes"]
    price = D.aircraft_price(typ) if known else 0
    if not active_player_q(p):
        return reject("player is not active")
    if not known:
        if typ in D.catalogue():
            # build 55 (to-do 56): a type of the catalogue that this game does not offer
            return reject("%s is not offered in this game (the types are chosen for a new game on the Game page, Aircraft "
                          "types offered)" % typ)
        return reject("unknown aircraft type " + str(typ))
    if not D.aircraft_available_q(typ, current_year()):
        if D.last_sale_year(typ) and current_year() > D.last_sale_year(typ):
            # build 58 (to-do 173)
            return reject("the %s is no longer built: the last new ones were delivered in %d. Choose a type on sale "
                          "(Fleet page); the %s you own go on flying" % (typ, D.last_sale_year(typ), typ))
        return reject(typ + " is not available until " + str(D.aircraft_type(typ)["Release"]))
    if not D.valid_split_q(s):
        return reject("split must be three whole percentages adding to 100%%, such as first 15, economy 85, cargo 0 (you gave %s)" % SPLIT_TEXT(s))
    if fleet_full_q(p) and not _trade_in_ok(p, trade_in):
        return reject("fleet limit of %d aircraft reached (aircraft on order count): choose an aircraft in To replace (the new "
                      "one takes its place on delivery), or sell an aircraft or cancel an order first (MaxFleetSize in "
                      "data/config.json sets the limit)" % max_fleet(p))
    if "RedDeadline" in S.players[p]:
        return reject("no aircraft orders while cash is below zero: bring cash back above zero first (sell an aircraft, or wait "
                      "for revenue)")
    if short_of_cash(p, price):
        return short_of_cash(p, price)
    # to-do 495 (Richard 30 Nov 2026): a policy may order an aircraft delivered after the game's last day, as the game may be
    # carried on from its last save (build 75e, to-do 395, refused it)
    if route:
        prob = order_route_problem(p, typ, route)
        if prob:
            return reject(prob)
    warn = "" if S.players[p]["Type"] == "Computer" else order_warning(p, typ)
    k = estimated_delivery_month(typ)
    queue_action(p, "BuyAircraft", dict({"Type": typ, "Split": list(s)}, **({"Tag": tag} if tag else {}),
                                        **({"TradeIn": trade_in} if trade_in else {}), **({"Route": route} if route else {})))
    late = ("; note: that is after this game ends on %s, so it will never fly (cancel it on the Fleet page's queue if you "
            "did not mean to)" % date_string(S.config["EndDate"])) if (
        S.config.get("EndDate") and k > month_index(S.config["EndDate"])) else ""   # build 75e (to-do 395)
    return "Queued: order a %s for about %s; delivery about %s%s%s%s" % (
        typ, fmt_money(price), date_string(month_from_index(k)),
        ", then it joins route %s" % route_text(p, route) if route else "", late, (". " + warn) if warn else "")


def _route_or_pending(p, rid):
    """route rid of airline p: made, or queued to be made at the end of today (its queued arguments); else None"""
    if rid in S.routes:
        return S.routes[rid] if S.routes[rid]["Owner"] == p else None
    for q in queued_actions(p, "CreateRoute"):
        if q["Args"]["Route"] == rid:
            return q["Args"]
    return None


def route_text(p, rid):
    r = _route_or_pending(p, rid)
    return route_tag(rid) if r else rid       # to-do 420: "R0117 (BOS-LAX)"


def order_route_problem(p, typ, rid):
    """build 74h (to-do 327, Richard 13 Nov 2026: "I like both assign-on-order (which can be modified in the list of aircraft
    on order) and assign-all-idle-aircraft"): why an aircraft of type typ on order cannot be given route rid of airline p to
    join on delivery, or None when it can: the route must be the airline's (made, or queued today), not a repositioning
    flight, and every leg within the type's range"""
    r = _route_or_pending(p, rid)
    if r is None:
        return "no route %s of %s" % (rid, player_name(p))
    if r.get("Reposition"):
        return "route %s is a repositioning flight" % rid
    rng = D.aircraft_type(typ)["Range"]
    far = [pr for pr in route_leg_pairs(r) if distance(*pr) > rng]
    if far:
        return "the %s cannot fly route %s: %s is %d mi, over its range of %d mi" % (
            typ, rid, "-".join(far[0]), round(distance(*far[0])), rng)
    return None


def set_order_route(p, oid, rid):
    """build 74h (to-do 327): the route an order's aircraft joins when it is delivered, changed in the On order list (empty:
    none, it waits at home as before). A note on the order, not an action: it takes effect at once"""
    if not active_player_q(p):
        return reject("player is not active")
    o = S.orders.get(oid)
    if o is None or o["Player"] != p:
        return reject("no order %s of %s" % (oid, player_name(p)))
    if not rid:
        o.pop("Route", None)
        return "Order %s (%s): no route on delivery; it waits at %s" % (oid, o["Type"], home_base(p))
    prob = order_route_problem(p, o["Type"], rid)
    if prob:
        return reject(prob)
    o["Route"] = rid
    return "Order %s (%s): joins route %s when it is delivered (%s)" % (
        oid, o["Type"], route_text(p, rid), date_string(month_from_index(o["Delivery"])))


def estimated_delivery_month(typ):
    """build 39 (38.11): a good-faith month index of delivery for an order of type typ placed now: the first month with a
    free production slot after the lead time, counting the orders already placed and those every airline queued today
    (they are placed at the end of the day, in queue order, before this one)"""
    ahead = sum(1 for q in S.queue if q["Action"] == "BuyAircraft" and q["Args"].get("Type") == typ)
    k = current_month_index() + max(1, D.lead_months(typ))
    cap = D.monthly_production(typ)
    while True:
        free = cap - sum(1 for o in S.orders.values() if o["Type"] == typ and o["Delivery"] == k)
        if free > ahead:
            return k
        ahead -= max(0, free)
        k += 1


def committed_cash(p):
    """build 35: what the airline's actions queued for the end of today will cost: aircraft orders, landing rights and
    refits (bids are paid only if they win, and are left out). The policy and the computer airlines count it as spent."""
    tot = 0.0
    for q in S.queue:
        if q["Player"] != p:
            continue
        if q["Action"] == "BuyAircraft":
            tot += D.aircraft_price(q["Args"]["Type"])
        elif q["Action"] == "BuyRights" and q["Args"].get("Backup"):
            # build 74r (to-do 370): a second choice is bought only instead of the pick: what it costs above the pick
            first = [x["Args"]["Airport"] for x in S.queue if x["Player"] == p and x["Action"] == "BuyRights"
                     and not x["Args"].get("Backup")]
            tot += max(0.0, D.landing_rights_price(q["Args"]["Airport"])
                       - (D.landing_rights_price(first[0]) if first else 0.0))
        elif q["Action"] == "BuyRights":
            tot += D.landing_rights_price(q["Args"]["Airport"])
        elif q["Action"] == "Refit" and q["Args"]["Aircraft"] in S.aircraft:
            tot += cfg("Aircraft", "RefitCostFraction") * D.aircraft_price(S.aircraft[q["Args"]["Aircraft"]]["Type"])
    return tot


def cash_free(p):
    """build 36 (to-do 51): cash less what today's queued actions will cost (committed_cash)"""
    return S.players[p]["Cash"] - committed_cash(p)


def tax_held(p):
    """build 62 (to-do 193, Richard): the income tax kept back from purchases: the tax owed and, unless the Reserve's
    hold_tax is off, the tax building up this month (the same as the policy keeps back, policyrights.tax_held)"""
    from . import policyrights as PRR
    return PRR.tax_held(p)


def cash_available(p):
    """build 62 (to-dos 193, 198, Richard): what an airline may really spend now: cash, less today's queued purchases,
    less the income tax kept back. The banner's "Cash available"; every purchase (by hand or by the policy) is checked
    against it."""
    return cash_free(p) - tax_held(p)


def tax_held_text(p):
    """the tax part of a refusal or of the banner's breakdown, or "" when no tax is kept back"""
    held = tax_held(p)
    if held < 0.005:
        return ""
    owed = TX.owed(p)
    acc = held - owed
    parts = []
    if owed >= 0.005:
        parts.append("%s owed, paid on %s" % (fmt_money(owed), date_string(TX.next_payment_date())))
    if acc >= 0.005:
        parts.append("%s building up on this month's income" % fmt_money(acc))
    return "income tax kept back %s (%s)" % (fmt_money(held), "; ".join(parts))


def short_of_cash(p, price):
    """build 36 (to-do 51): the refusal when `price` is more than the cash left after today's queued actions, else "".
    Each purchase used to be checked against the whole cash, so several queued the same day could pass and then be
    refused one by one at the end of the day. Build 62 (to-do 193, Richard): the income tax kept back counts too, for
    purchases by hand as for the policy's, so a purchase never spends money owed in tax."""
    free = cash_available(p)
    if free >= price:
        return ""
    queued = committed_cash(p)
    tax = tax_held_text(p)
    if queued > 0 or tax:
        return reject("not enough cash: %s needed, %s available after %s. Wait for revenue, sell an aircraft, or choose "
                      "something cheaper" % (fmt_money(price), fmt_money(max(0.0, free)), " and ".join(
                          (["today's queued purchases (%s)" % fmt_money(queued)] if queued > 0 else []) + ([tax] if tax else []))))
    return reject("not enough cash (" + fmt_money(price) + " needed): sell an aircraft, wait for revenue, or choose a cheaper type")


def projected_airline_month(p):
    """build 34a: the airline's projected monthly profit as it stands: each route's projected profit (pricing.project_route:
    this month's demand at today's fares, flying, fees and ownership of the aircraft on it), less the ownership of aircraft
    with no route. Aircraft on order cost nothing until delivered and are left out."""
    from . import pricing as PR
    own = cfg("Aircraft", "MonthlyFixedCostFraction")
    # build 56 (to-do 55c): a connecting passenger is counted once, each route with its own share of the fare
    tot = sum(x["Profit"] - x.get("ConnectingRevenue", 0.0) + x.get("ConnectingOwnShare", 0.0)
              for x in (PR.project_route(r["Id"]) for r in routes_of(p)))
    tot -= sum(own * D.aircraft_price(a["Type"]) for a in aircraft_of(p) if a["Route"] == "" or a["Route"] not in S.routes)
    return tot


def best_new_aircraft_profit(p, typ):
    """build 34a: (monthly profit, "A-B") of one more aircraft of `typ` flying back and forth on the best city pair between two
    airports where the airline has usable landing rights, sharing the pair with the aircraft (any airline's) already on it:
    the computer airlines' estimate (ai.ai_route_profit). With no pair in range: (minus its ownership, "")."""
    from . import ai as AI
    aps = effective_airports(p)
    counts = AI.ai_pair_counts()
    seats = D.seats_from_split(typ, S.players[p]["DefaultSplit"])
    best = (-cfg("Aircraft", "MonthlyFixedCostFraction") * D.aircraft_price(typ), "")
    for i, x in enumerate(aps):
        for y in aps[i + 1:]:
            v = AI.ai_route_profit(x, y, typ, seats, counts.get(AI.pair_key(x, y), 0))
            if v > best[0]:
                best = (v, x + "-" + y)
    return best


def order_cost_check(p, typ, est_profit=None, base=None):
    """build 34 (to-do 30b), looking ahead since build 34a: the airline's projected monthly profit with one more aircraft of
    `typ` = its routes' projected profit as they stand (`base`, projected_airline_month) + the new aircraft's projected profit
    on the best city pair between its airports (best_new_aircraft_profit), or `est_profit`, a computer's estimate for the
    route it plans. "Warn" is True when that total is a loss and the cash left after paying for the aircraft (and, since
    build 36, for today's other queued purchases) would not
    cover GraceMonths of it. (Build 34 compared last month's costs plus the new aircraft flying all day with last month's
    revenue, so it warned against almost any order in a game's first months.)"""
    base = projected_airline_month(p) if base is None else base
    pair = ""
    if est_profit is None:
        est_profit, pair = best_new_aircraft_profit(p, typ)
    total = base + est_profit
    left = cash_free(p) - D.aircraft_price(typ)
    months = SEAMS.bank().grace_months()
    return {"Base": base, "New": est_profit, "Pair": pair, "Total": total, "Shortfall": max(0.0, -total), "CashAfter": left,
            "Warn": total < 0 and left < months * -total, "Months": months}


def order_warning(p, typ, base=None):
    """the warning shown before an order (empty when there is nothing to warn about)"""
    c = order_cost_check(p, typ, base=base)
    if not c["Warn"]:
        return ""
    where = ("on %s, your best city pair for it" % c["Pair"]) if c["Pair"] else "with no city pair in its range between your airports"
    return ("Warning: projected monthly result with one more %s: your routes as they are now %s, the new %s %s %s, "
            "together a loss of %s per month. The %s left after the order (and today's other queued purchases) covers less than %d months of that."
            % (typ, fmt_money(c["Base"]), typ, fmt_money(c["New"]), where, fmt_money(-c["Total"]), fmt_money(c["CashAfter"]), c["Months"]))


def do_buy_aircraft(p, typ, split, tag="", trade_in="", route="", seq=None):
    """An order is paid when placed; the aircraft arrives at the home base at the start of its delivery month. Build 74v
    (to-do 380): seq is the queued action's Seq, kept on the order so fit_deliveries settles a same-day tie by who ordered
    first"""
    price = D.aircraft_price(typ)
    olds = {o.get("TradeIn") for o in orders_of(p)}
    traded = {a for a in _handed(p, olds) if a and owns_aircraft_q(p, a)}
    if len(aircraft_of(p)) + len(orders_of(p)) - len(traded) >= max_fleet(p) and not (
            trade_in and owns_aircraft_q(p, trade_in) and trade_in not in traded):
        log_message(p, "%s not ordered: fleet limit of %d aircraft reached (orders count)." % (typ, max_fleet(p)))
    elif S.players[p]["Cash"] < price:
        log_message(p, typ + " not ordered: not enough cash.")
    else:
        k = D.delivery_month(typ)
        oid = next_id("Order", "OR")
        S.orders[oid] = {"Id": oid, "Player": p, "Type": typ, "Split": list(split), "Price": price,
                         "Ordered": list(current_date()), "Delivery": k}
        if tag:
            S.orders[oid]["Tag"] = tag
        if trade_in:
            S.orders[oid]["TradeIn"] = trade_in
        if route:
            S.orders[oid]["Route"] = route      # build 74h (to-do 327): joined on delivery
        if seq is not None:
            S.orders[oid]["Seq"] = seq          # build 74v (to-do 380)
        adjust_cash(p, -price, "AircraftPurchase", "Ordered " + typ + " " + oid)
        log_message(p, "%s ordered a %s (%s) for %s; delivery at %s in %s." % (
            player_name(p), typ, oid, fmt_money(price), D.airport_label(home_base(p)), date_string(month_from_index(k))))


def fit_deliveries():
    """build 50, the weekly split: airlines that order in their own processes in the same week may together pass a
    type's monthly production (data.delivery_month). The orders placed first keep their month (same day: the order queued
    first, build 74v, to-do 380: before, airline order, so Player 1 always won a same-day tie);
    the others move to the first later month with room, and their airline is told."""
    by = {}
    for o in S.orders.values():
        by.setdefault((o["Type"], o["Delivery"]), []).append(o)
    for typ, k in sorted(by):
        lst = sorted(by[(typ, k)], key=lambda o: (days_from_civil(o["Ordered"]), o.get("Seq", 1e18), o["Player"], o["Id"]))
        cap = D.monthly_production(typ)
        for o in lst[cap:]:
            m = k + 1
            while sum(1 for x in S.orders.values() if x["Type"] == typ and x["Delivery"] == m) >= cap:
                m += 1
            o["Delivery"] = m
            by.setdefault((typ, m), []).append(o)
            log_message(o["Player"], "Delivery of %s (%s) moved to %s: other airlines' orders the same week took the "
                        "factory's production for %s." % (o["Id"], typ, date_string(month_from_index(m)),
                                                          date_string(month_from_index(k))))


def order_cancel_value(oid):
    """build 34: an order not yet delivered can be cancelled for what the aircraft would sell for just after
    delivery: today's new price x (UsefulLifeYears - 1) / UsefulLifeYears (the sale rule with no years owned); since to-do
    302 the lower of today's price and the price paid. Build 91: oid can be the order itself, for a page that lists the
    orders while the airlines play a week (an order delivered meanwhile is no longer in S.orders)"""
    o = oid if isinstance(oid, dict) else S.orders[oid]
    life = D.useful_life(o["Type"])
    # to-do 279 (13 Nov 2026, naive-bot tests): never more than was paid. After a New Year price rise the rule refunded more
    # than the price paid (a DC-4 paid $457,436 refunded $469,641), so ordering and cancelling made money. To-do 302
    # (Richard 13 Nov 2026: "Refunds should never exceed the price originally paid, regardless of inflation."): the lower of
    # today's price and the price paid, times (life - 1) / life, as an aircraft's sale value
    base = D.aircraft_price(o["Type"])
    if o.get("Price") is not None:
        base = min(base, float(o["Price"]))
    return float(round(base * max(0, life - 1) / life))


def cancel_order(p, oid):
    if not active_player_q(p):
        return reject("player is not active")
    if oid not in S.orders or S.orders[oid]["Player"] != p:
        return reject("no order " + str(oid) + " of " + player_name(p))
    if any(q["Args"].get("Order") == oid for q in queued_actions(p, "CancelOrder")):
        return reject("order " + oid + " is already being cancelled")
    queue_action(p, "CancelOrder", {"Order": oid})
    return "Queued: cancel order %s (%s) for a refund of about %s" % (oid, S.orders[oid]["Type"], fmt_money(order_cancel_value(oid)))


def do_cancel_order(p, oid):
    if oid not in S.orders or S.orders[oid]["Player"] != p:
        log_message(p, "Order %s not cancelled: it is no longer on order." % oid)
        return
    v = order_cancel_value(oid)
    typ = S.orders[oid]["Type"]
    del S.orders[oid]
    adjust_cash(p, v, "OrderCancelled", "Cancelled order " + oid + " " + typ)
    log_message(p, "%s cancelled the order for a %s (%s); refund %s." % (player_name(p), typ, oid, fmt_money(v)))


def deliver_orders(mi):
    due = sorted([o for o in S.orders.values() if o["Delivery"] <= mi], key=lambda o: o["Id"])
    for o in due:
        del S.orders[o["Id"]]
        if active_player_q(o["Player"]) or S.players[o["Player"]]["Type"] == "Inactive":
            aid = create_aircraft(o["Player"], o["Type"], o["Split"], current_date(), home_base(o["Player"]), o.get("Tag", ""))
            S.aircraft[aid]["Paid"] = o.get("Price", 0.0)       # build 53 (to-do 4): depreciated over its life
            if o.get("Ordered"):
                S.aircraft[aid]["Ordered"] = list(o["Ordered"])  # to-do 421 (Richard 19 Nov 2026): shown in its window
            log_message(o["Player"], "%s took delivery of %s %s at %s. Seats F/E/Cargo = %s." % (
                player_name(o["Player"]), o["Type"], aid, D.airport_label(home_base(o["Player"])), _wl_list(S.aircraft[aid]["Seats"])))
            note_layout(o["Player"], aid)
            if o.get("TradeIn") and str(o.get("Tag", "")).startswith("Hand|"):
                # build 75s (Richard 20 Nov 2026): a replacement ordered on the Fleet page takes the old one's place at once
                from . import policyfleet as POLF
                POLF.hand_replacement_delivered(o["Player"], aid, o["Tag"], o.get("Route", ""))
            elif o.get("Route"):
                _join_on_delivery(o["Player"], aid, o["Route"])


def trial_aircraft_put(a):
    """build 74h (to-do 318): an aircraft record put in the game for the moment of an estimate only
    (pricing.effect_on_own_routes); it must be taken out again with trial_aircraft_drop"""
    S.aircraft[a["Id"]] = a


def trial_aircraft_drop(aid):
    S.aircraft.pop(aid, None)


def _join_on_delivery(p, aid, rid):
    """build 74h (to-do 327): an aircraft delivered for route rid is put on it, as Assign on the Fleet page would (with a
    repositioning flight when the route does not touch the home base), made at the end of the day; when the route is gone,
    or the type cannot fly it, it waits at home and the airline is told"""
    from . import policy as POL
    typ = S.aircraft[aid]["Type"]
    prob = order_route_problem(p, typ, rid) if rid in S.routes else "route %s no longer exists" % rid
    if prob:
        log_message(p, "%s %s waits at %s without a route: it was ordered for route %s, but %s. Put it on a route on the Fleet "
                    "page." % (typ, aid, D.airport_label(home_base(p)), rid, prob))
        return
    res = POL.assign_by_hand(p, aid, rid)
    log_message(p, "%s %s was ordered for route %s: %s" % (typ, aid, rid, res))


def note_layout(p, aid):
    """to-do 244 (Richard, 10 Nov 2026): an aircraft entering service (delivered, or back from a refit) with a cabin layout
    the airline flies on no other aircraft at the time is a layout change; market studies tell the other airlines whether
    and when it happened (market.competitor_layouts), never its profit. The starting fleet is the airline's original
    layout. S.players[p]["LayoutChanges"]: the latest 20, newest first"""
    a = S.aircraft.get(aid)
    if a is None:
        return
    sp = list(a["Split"])
    if any(list(b["Split"]) == sp for b in S.aircraft.values()
           if b["Owner"] == p and b["Id"] != aid and b.get("Status") != "Refit"):
        return
    lst = S.players[p].setdefault("LayoutChanges", [])
    lst.insert(0, {"Date": list(current_date()), "Split": sp, "Type": a["Type"], "Aircraft": aid})
    del lst[20:]


def _wl_list(v):
    return "{" + ", ".join(str(x) for x in v) + "}"


def set_default_split(p, split):
    if D.valid_split_q(split):
        S.players[p]["DefaultSplit"] = list(split)
        return "Default split set to " + _wl_list(split)
    return reject("split must be three whole percentages adding to 100%%, such as first 15, economy 85, cargo 0 (you gave %s)" % SPLIT_TEXT(split))


# the Fleet page's defaults: the aircraft type last ordered ("LastType") and the route last assigned ("LastRoute"),
# kept per airline in its player record, so they are saved with the game; older saves simply lack them
def remember_choice(p, key, value):
    if p in S.players:
        S.players[p][key] = value


def remembered_choice(p, key, default=None):
    return S.players.get(p, {}).get(key, default)


def aircraft_action_check(p, aid):
    if not active_player_q(p):
        return reject("player is not active")
    if not owns_aircraft_q(p, aid):
        return reject(str(aid) + " is not your aircraft")
    return None


def sell_aircraft(p, aid):
    chk = aircraft_action_check(p, aid)
    if chk:
        return chk
    queue_action(p, "SellAircraft", {"Aircraft": aid})
    # build 74s (to-do 373): when
    return "Queued: sell %s for about %s; %s" % (aid, fmt_money(D.aircraft_sale_value(aid)), sale_when_text(aid))


def refit_aircraft(p, aid, split):
    chk = aircraft_action_check(p, aid)
    if chk:
        return chk
    if not D.valid_split_q(split):
        return reject("split must be three whole percentages adding to 100%%, such as first 15, economy 85, cargo 0 (you gave %s)" % SPLIT_TEXT(split))
    if short_of_cash(p, cfg("Aircraft", "RefitCostFraction") * D.aircraft_price(S.aircraft[aid]["Type"])):
        return short_of_cash(p, cfg("Aircraft", "RefitCostFraction") * D.aircraft_price(S.aircraft[aid]["Type"]))
    queue_action(p, "Refit", {"Aircraft": aid, "Split": list(split)})
    return "Queued: refit %s to %s (one month out of service, cost about %s)" % (
        aid, _wl_list(split), fmt_money(cfg("Aircraft", "RefitCostFraction") * D.aircraft_price(S.aircraft[aid]["Type"])))


def assign_route(p, aid, rid, via=None):
    """via (build 39, 38.7): the route the aircraft first flies to reach rid (an empty or repositioning flight assigned just
    before); rid then takes effect once it is on that route, whatever its old route"""
    chk = aircraft_action_check(p, aid)
    if chk:
        return chk
    if not (route_owned_q(p, rid) or rid in [q["Args"]["Route"] for q in queued_actions(p, "CreateRoute")]):
        return reject("no route " + str(rid) + " belonging to " + player_name(p))
    queue_action(p, "AssignRoute", dict({"Aircraft": aid, "Route": rid}, **({"Via": via} if via else {})))
    return "Queued: assign " + aid + " to route " + rid


def unassign_route(p, aid):
    chk = aircraft_action_check(p, aid)
    if chk:
        return chk
    queue_action(p, "UnassignRoute", {"Aircraft": aid})
    return "Queued: take " + aid + " off its route"


# Executed at end of day, or on landing if the aircraft is in the air (spec 3-f-1).
AIRCRAFT_ACTIONS = ("SellAircraft", "Refit", "AssignRoute", "UnassignRoute")


def execute_aircraft_action(act, t):
    p = act["Player"]
    aid = act["Args"]["Aircraft"]
    if aid in S.aircraft and S.aircraft[aid]["Owner"] == p and active_player_q(p):
        a = act["Action"]
        if a == "SellAircraft":
            do_sell_aircraft(p, aid)
        elif a == "Refit":
            do_refit(p, aid, act["Args"]["Split"], t)
        elif a == "AssignRoute":
            do_assign_route(p, aid, act["Args"]["Route"], t, act["Args"].get("Via"))
        elif a == "UnassignRoute":
            set_idle(aid, "Taken off route by owner.")


def set_idle(aid, note):
    a = S.aircraft[aid]
    # passengers still on board leave here with a full refund (build 28)
    bump_passengers(aid, [], "its route was ended")
    # an aircraft in refit stays in refit; it becomes Idle when the refit ends
    if a["Status"] != "Refit":
        a["Status"] = "Idle"
    a["Route"] = ""
    a["Pos"] = 0
    a["NextRoute"] = ""
    a["StopAt"] = ""
    a.pop("ThenRoute", None)
    a.pop("AfterStop", None)
    a["Note"] = note
    if note != "":
        log_message(a["Owner"], aid + " at " + a["Location"] + ": " + note)


def end_routes_through(p, code, why, only=None):
    """federation stage F1 (a trade of landing rights): airline p's routes through airport `code` end (only: just these
    routes). Every aircraft on them is taken off: one on the ground at another airport at once; one flying to another
    airport when it lands there; one at `code` or flying to it flies on along its route, selling no new tickets, to the
    next airport that is not `code`, and stops there. Gives the ids of the routes; cases.wind_down deletes each once no
    aircraft is on it"""
    rids = [r["Id"] for r in routes_of(p) if code in r["Airports"] and (only is None or r["Id"] in only)]
    for aid in sorted(S.aircraft):
        a = S.aircraft[aid]
        if a["Owner"] != p or a["Route"] not in rids:
            continue
        r = S.routes[a["Route"]]
        flying = a["Status"] == "Flying"
        if not flying and a["Location"] != code:
            if why:
                set_idle(aid, "taken off route %s: %s." % (a["Route"], why))
            else:
                set_idle(aid, "taken off route %s, which has ended." % a["Route"])
            continue
        stop = a["To"] if flying and a["To"] != code else ""
        if not stop and 1 <= a["Pos"] <= len(r["Airports"]):
            stop = next((x for x in route_ahead(r, a["Pos"]) if x != code), "")
        if not stop:
            set_idle(aid, "taken off route %s: %s." % (a["Route"], why or "it has ended"))
            continue
        if a.get("StopAt") == stop and not a.get("NextRoute"):
            continue
        a["NextRoute"] = ""
        a.pop("ThenRoute", None)
        a.pop("AfterStop", None)
        a["StopAt"] = stop
        a["Note"] = "Flies on to %s and stops there; no new tickets: route %s has ended." % (stop, a["Route"])
        if why:
            log_message(p, "%s flies on to %s and stops there, selling no new tickets: %s." % (aid, stop, why))
    return rids


def do_sell_aircraft(p, aid):
    v = D.aircraft_sale_value(aid)
    typ = S.aircraft[aid]["Type"]
    TX.note_sale(S.aircraft[aid], v)        # build 53 (to-do 4): gain over book value, taxed
    adjust_cash(p, v, "AircraftSale", "Sold " + typ + " " + aid)
    S.players[p].setdefault("GoneAircraft", {})[aid] = {"Type": typ, "How": "sold", "Date": list(current_date())}
    # build 89 (to-do 472): with Used aircraft on, the bank offers it for sale
    listed = UM.list_sold(S.aircraft[aid], v)
    del S.aircraft[aid]
    log_message(p, "%s sold %s %s to the bank for %s%s." % (player_name(p), typ, aid, fmt_money(v),
                                                           "; the bank offers it for sale until %s" % UM.until_text(UM.offer(aid))
                                                           if listed else ""))


# ---------- build 89 (to-do 472): used aircraft from the bank (usedmarket.py) ----------
def buy_used(p, uid):
    """airline p buys the used aircraft the bank offers as uid: queued, paid at the end of the day"""
    if not active_player_q(p):
        return reject("player is not active")
    if not UM.on_q():
        return reject("used aircraft are off in this game (Game page, Used aircraft)")
    x = UM.offer(uid)
    if x is None:
        return reject("the bank offers no used aircraft %s (it was bought, or its offer ended)" % uid)
    if any(q["Args"].get("Used") == uid for q in queued_actions(p, "BuyUsed")):
        return reject("you are already buying %s" % uid)
    if fleet_full_q(p):
        return reject("fleet limit of %d aircraft reached (aircraft on order count): sell an aircraft or cancel an order "
                      "first" % max_fleet(p))
    if "RedDeadline" in S.players[p]:
        return reject("no aircraft bought while cash is below zero: bring cash back above zero first")
    if short_of_cash(p, x["Price"]):
        return short_of_cash(p, x["Price"])
    queue_action(p, "BuyUsed", {"Used": uid, "Type": x["Type"], "Price": x["Price"]})
    return "Queued: buy the used %s for %s; it waits at %s from tomorrow" % (UM.offer_text(x), fmt_money(x["Price"]),
                                                                          D.airport_label(home_base(p)))


def do_buy_used(p, uid):
    """end of day: the first airline to ask gets it, if its cash and fleet limit allow; it waits idle at the home base"""
    x = UM.offer(uid)
    if x is None:
        log_message(p, "Used aircraft %s not bought: another airline bought it first, or its offer ended." % uid)
        return None
    traded = {o.get("TradeIn") for o in orders_of(p) if o.get("TradeIn") and owns_aircraft_q(p, o.get("TradeIn"))}
    if len(aircraft_of(p)) + len(orders_of(p)) - len(traded) >= max_fleet(p):
        log_message(p, "Used %s not bought: fleet limit of %d aircraft reached (orders count)." % (x["Type"], max_fleet(p)))
        return None
    if S.players[p]["Cash"] < x["Price"]:
        log_message(p, "Used %s not bought: not enough cash." % x["Type"])
        return None
    UM.take(uid)
    aid = create_aircraft(p, x["Type"], x["Split"], x["Purchased"], home_base(p))
    a = S.aircraft[aid]
    a["Paid"] = x["Paid"]                   # its price when new: its sale value goes by its age, as any aircraft's
    a["UsedPrice"] = x["Price"]             # what this airline paid, and when (taxes: depreciated over the life left)
    a["UsedSince"] = list(current_date())
    a["ReadyTime"] = float(current_day() + 1)
    adjust_cash(p, -x["Price"], "UsedPurchase", "Bought used " + x["Type"] + " " + aid + " (was " + uid + ")")
    UM.note_bought(p, x, aid)
    note_layout(p, aid)
    return aid


def do_refit(p, aid, split, t):
    a = S.aircraft[aid]
    cost = cfg("Aircraft", "RefitCostFraction") * D.aircraft_price(a["Type"])
    if S.players[p]["Cash"] < cost:
        log_message(p, "Refit of " + aid + " cancelled: not enough cash.")
        return
    days = 0
    for k in range(cfg("Aircraft", "RefitMonths")):
        ym = add_months(civil_from_days(math.floor(t)), k)
        days += days_in_month(ym[0], ym[1])
    adjust_cash(p, -cost, "Refit", "Refit " + aid + " to " + _wl_list(split))
    a["Split"] = list(split)
    a["Seats"] = D.seats_from_split(a["Type"], split)
    a["Status"] = "Refit"
    a["RefitUntil"] = float(t + days)
    log_message(p, "%s is being refitted at %s until %s; new seats F/E/Cargo = %s." % (
        aid, a["Location"], time_string(t + days), _wl_list(D.seats_from_split(a["Type"], split))))


def finish_refit(aid):
    a = S.aircraft[aid]
    a["Status"] = "Idle" if a["Route"] == "" else "Ground"
    a["ReadyTime"] = a["RefitUntil"]
    log_message(a["Owner"], aid + " refit complete at " + a["Location"] + ".")
    note_layout(a["Owner"], aid)        # to-do 244


def route_ahead(r, k):
    """the airports an aircraft at stop k (1-based) of route r reaches next, in order"""
    stops = r["Airports"]
    n = len(stops)
    return [stops[(k + i - 1) % n] for i in range(1, (n - 1 if r["Type"] == "Periodic" else n - k) + 1)]


def aircraft_at(a):
    """where the aircraft is, or for an aircraft in the air the airport it is flying to"""
    return a["To"] if a["Status"] == "Flying" else a["Location"]


def joinable_airports(a):
    """the airports where the aircraft can join a new route: where it is (or is flying to) and, when it flies a
    route, the airports that route still reaches (it switches at the first of them it reaches)"""
    at = aircraft_at(a)
    r = S.routes.get(a["Route"]) if a["Route"] else None
    if r is None or not 1 <= a["Pos"] <= len(r["Airports"]) or r["Airports"][a["Pos"] - 1] != at:
        return [at]
    return [at] + [x for x in route_ahead(r, a["Pos"]) if x != at]


def bump_passengers(aid, keep, why):
    """Passengers on board bound anywhere but the airports in keep leave the aircraft where it is, and the
    airline refunds every dollar of their fare (build 28: they are bumped for the airline's convenience).
    The refund is booked as negative revenue on the leg the aircraft flew last."""
    a = S.aircraft[aid]
    onb = a.get("Onboard") or []
    out = [x for x in onb if x["Dest"] not in keep and x["Dest"] != a["Location"]]
    if not out:
        return 0.0
    a["Onboard"] = [x for x in onb if not (x["Dest"] not in keep and x["Dest"] != a["Location"])]
    refund = [0.0, 0.0, 0.0]
    for x in out:
        b = x.get("Booked") or [0.0, 0.0, 0.0]
        refund = [refund[c] + b[c] for c in range(3)]
    refund = [round(v, 2) for v in refund]
    from .util import add_cash, add_stat
    from . import tracking as T
    if sum(refund) > 0:
        add_cash(a["Owner"], -sum(refund))
        add_stat(current_month_index(), a["Owner"], a["Route"] or "-", aid, a.get("From", a["Location"]), a.get("To", a["Location"]),
                 [0.0] * 7 + [-v for v in refund] + [0.0] * 6)
    n = sum(sum(x["Load"]) for x in out)
    log_message(a["Owner"], "%s at %s: %.1f passengers and cargo units had to leave because %s; their fares (%s) were refunded." % (
        aid, a["Location"], n, why, fmt_money(sum(refund))))
    if T.active():
        for x in out:
            if x.get("Tags"):
                T._event(x["Tags"], current_day() + 0.0, "had to leave %s at %s: %s; fare refunded" % (aid, a["Location"], why),
                         "Had to leave %s at %s because %s. The fare was refunded." % (aid, a["Location"], why),
                         x["Load"], "%s-%s group" % (x.get("Orig", "?"), x["Dest"]))
                T._set_status(x["Tags"], "Stranded")
    return sum(refund)


def switch_route(aid, rid, t):
    """the aircraft, at an airport of route rid, starts flying it; passengers it can no longer take home leave"""
    a = S.aircraft[aid]
    r = S.routes[rid]
    a["Route"] = rid
    a["Pos"] = r["Airports"].index(a["Location"]) + 1
    a["NextRoute"] = ""
    a["StopAt"] = ""
    a.pop("AfterStop", None)
    a["Note"] = ""
    # build 39 (to-do 70): when it joined, so that the policy moves an aircraft only after a minimum stay
    a["RouteSince"] = current_day()
    bump_passengers(aid, route_ahead(r, a["Pos"]), "the aircraft changed to route " + rid)
    if a["Status"] != "Refit":
        a["Status"] = "Ground"
        a["ReadyTime"] = float(max(t, a.get("ReadyTime", t)))
    log_message(a["Owner"], "%s assigned to route %s, starting at %s." % (aid, route_label(rid), a["Location"]))
    then = a.pop("ThenRoute", None)
    if then:
        # build 39 (38.7): the route it was sent to by way of this one
        do_assign_route(a["Owner"], aid, then, t)


def on_landing(aid, t):
    """a pending route change (build 28) takes effect at the first airport of the new route the aircraft reaches;
    an aircraft sent to the start (or end) of its route stops there"""
    a = S.aircraft[aid]
    nr = a.get("NextRoute", "")
    if nr:
        if nr not in S.routes or S.routes[nr]["Owner"] != a["Owner"]:
            a["NextRoute"] = ""
            a["Note"] = ""
            log_message(a["Owner"], "%s: route %s no longer exists; it stays on route %s." % (aid, nr, a["Route"]))
        elif a["Location"] in S.routes[nr]["Airports"]:
            switch_route(aid, nr, t)
    elif a.get("StopAt", "") and a["Location"] == a["StopAt"]:
        then = a.pop("AfterStop", None)
        p = a["Owner"]
        where = "end" if S.routes.get(a["Route"], {}).get("Type") == "Finite" else "start"
        if then and route_owned_q(p, then):
            # build 75e (to-do 393): on to the route the owner chose
            from . import policy as POL
            set_idle(aid, "stopped at %s, the %s of its old route, on its way to route %s." % (a["Location"], where, then))
            log_message(p, "%s: %s" % (aid, POL.assign_by_hand(p, aid, then)))
        else:
            set_idle(aid, "stopped at %s, the %s of its old route; it needs a new route through %s." % (
                a["Location"], where, a["Location"]))


def do_assign_route(p, aid, rid, t, via=None):
    """spec 3-h-2 and 3-h-3; route changes as decided 10 Oct 2026 (build 28)"""
    a = S.aircraft[aid]
    if not route_owned_q(p, rid):
        log_message(p, "Route " + rid + " does not exist; " + aid + " not assigned.")
        return
    if via and via != a["Route"] and a.get("NextRoute") == via:
        # build 39 (38.7): it is still on its old route, flying on to where the empty or repositioning flight `via` starts.
        # It joins rid once it is on that flight (before, this order replaced the first one, and the aircraft stopped)
        a["ThenRoute"] = rid
        a["Note"] = "Flies on to join route %s, then changes to route %s." % (via, rid)
        log_message(p, "%s will join route %s by way of route %s." % (aid, rid, via))
        return
    a.pop("ThenRoute", None)      # a new order replaces one waiting for an empty or repositioning flight
    a.pop("AfterStop", None)
    r = S.routes[rid]
    rng = D.aircraft_type(a["Type"])["Range"]
    bad = [pr for pr in route_leg_pairs(r) if distance(*pr) > rng]
    old = S.routes.get(a["Route"]) if a["Route"] else None
    if bad:
        log_message(p, "%s cannot fly route %s: leg(s) %s exceed the %s range of %d miles. %s" % (
            aid, rid, ", ".join("%s (%s miles)" % ("-".join(b), "{:,.0f}".format(distance(*b))) for b in bad), a["Type"], rng,
            "It stays on route " + a["Route"] + "." if old else "It stays at " + a["Location"] + " until given another route."))
        if not old:
            set_idle(aid, "cannot fly route %s (range); waits at %s for another route." % (rid, a["Location"]))
    elif a["Location"] in r["Airports"]:
        switch_route(aid, rid, t)
    elif old is None or a["Status"] == "Blocked":
        # no route to fly there on: it waits where it is
        a["Route"] = rid
        a["Pos"] = 0
        a["Status"] = "Blocked"
        a["Note"] = "Not at an airport of route " + rid
        log_message(p, "%s is at %s, which is not on route %s. It will sit idle until the problem is corrected (assign another route, e.g. a finite route from %s)." % (
            aid, a["Location"], rid, a["Location"]))
    elif rid == a["Route"]:
        a["NextRoute"] = ""
        a["StopAt"] = ""
        a["Note"] = ""
    else:
        ahead = route_ahead(old, a["Pos"]) if 1 <= a["Pos"] <= len(old["Airports"]) else []
        meet = [x for x in ahead if x in r["Airports"]]
        if meet:
            # it flies on along its old route, selling no new tickets, and switches at the first airport of the new one
            a["NextRoute"] = rid
            a["StopAt"] = ""
            a["Note"] = "Changes to route %s at %s; no new tickets until then." % (rid, meet[0])
            log_message(p, "%s will fly on along route %s to %s and change to route %s there; it sells no new tickets on the way." % (
                aid, a["Route"], meet[0], rid))
        else:
            # the routes do not meet: it goes to the start (end) of its route, stops there and the owner is told
            stop = old["Airports"][-1] if old["Type"] == "Finite" else old["Airports"][0]
            # build 75e (to-do 393, naive bot A4: the change was accepted, then the aircraft stopped and stood idle 29 days):
            # the owner chose route rid, so at the stop it takes a repositioning flight to it, as Assign does from the ground
            a["NextRoute"] = ""
            a["StopAt"] = stop
            a["AfterStop"] = rid
            a["Note"] = "Route %s does not meet route %s; flying on to %s, then a repositioning flight to route %s." % (
                rid, a["Route"], stop, rid)
            log_message(p, "%s cannot reach route %s along route %s. It flies on to %s, selling no new tickets, and there "
                           "takes a repositioning flight to route %s." % (aid, rid, a["Route"], stop, rid))
            if a["Location"] == stop and a["Status"] != "Flying":
                on_landing(aid, t)


def hold_until_landing(act):
    """an aircraft action for an aircraft in the air waits in its "Pending" list until it lands"""
    aid = act["Args"]["Aircraft"]
    a = S.aircraft[aid]
    a["Pending"].append(act)
    log_message(act["Player"], "%s is in the air; \"%s\" will take effect when it lands at %s (%s)." % (
        aid, act["Action"], a["To"], time_string(a["ArriveTime"])))


def apply_pending_actions(aid, t):
    """Aircraft actions waiting for a landing; t = landing time"""
    pend = S.aircraft[aid]["Pending"]
    S.aircraft[aid]["Pending"] = []
    for act in pend:
        if aid in S.aircraft:
            execute_aircraft_action(act, t)


def drop_fleet_of(p, how):
    """a bankrupt airline loses its aircraft (each noted in its GoneAircraft as `how`) and its orders"""
    gone = S.players[p].setdefault("GoneAircraft", {})
    for a in S.aircraft.values():
        if a["Owner"] == p:
            gone[a["Id"]] = {"Type": a["Type"], "How": how, "Date": list(current_date())}
            UM.list_sold(a, D.aircraft_sale_value(a["Id"]), "seized")     # build 89 (to-do 472): the bank offers it
    S.aircraft = {k: v for k, v in S.aircraft.items() if v["Owner"] != p}
    S.orders = {k: v for k, v in S.orders.items() if v["Player"] != p}


# other boxes, imported last so the import cycle between them resolves (build 38)
from .actions import queue_action, queued_actions, reject  # noqa: E402
from .rights import effective_airports  # noqa: E402
from .routes import route_label, route_leg_pairs, route_owned_q, routes_of  # noqa: E402
