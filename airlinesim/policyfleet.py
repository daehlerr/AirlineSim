"""policyfleet.py -- the policy's aircraft orders. Build 46 (to-do 107): one order and one setting for each buying decision.

  Reserve         cash kept back from the aircraft purchases the policy makes: Amount plus Months of last month's
                  operating costs (policyrights.cash_floor). Landing rights are never held back by it.
  Spend           on its Days: orders aircraft while cash above the reserve allows, up to Share of that spare cash (taken
                  when the day's first order is placed); MaxOnOrder (+ PerAircraft for each aircraft owned) caps the
                  aircraft on order. The fleet limit counts orders.
  Mix             the share of Spend's purchases short haul and long haul (each type's role is in data/aircraft.json),
                  counted from when the shares took effect (PolicyBuyMix): each purchase goes to the kind furthest behind.
                  When that kind cannot be paid for, Wait saves up for it (nothing else is bought); wait=off buys the other
                  kind and the kind due is owed the next turn (an owed kind then waits). At the fleet limit the fleet,
                  orders counted, is brought to the shares of the limit: the weakest aircraft of the other kind (idle ones
                  first, then the least worth a month over three months, connecting revenue counted; owned three months or
                  more; never the last on its route) is traded in for the type Choose picks, at most MaxTradedPerMonth a
                  month (0: no limit), each sold when its replacement arrives (mix_deliveries).
  Choose          among the types on sale of the kind due (Types: all, or a list): the best profit per month one more
                  aircraft adds where it adds most, on a route it can reach from the home base (to-do 106), earned over
                  the months of PaybackMonths left after delivery (to-do 111, build 47: the wait earns nothing), less its
                  price, divided by PaybackMonths; MinProfit (or any) is the least it must add.
  Trim losers     on the 1st: each aircraft is judged only on its current route, from SettleMonths after it joined it,
                  its share of the route's connecting revenue counted. After MoveAfter losing months it is taken off and
                  kept off that route's city pairs for a month; after SellAfter losing months in a row on its next route it
                  is sold. SellWhenShort sells the worst loser, else an idle aircraft, when cash is below the reserve.
  Replace         on the 1st of each month: for each route, the newer type on sale (that can fly every leg) whose extra
                  projected profit pays its price, less the sale value of the aircraft it replaces, within
                  PaybackMonths, judged with all the route's aircraft (those already being replaced included). It
                  orders one (at most MaxAircraftReplacedPerMonth a month; 0, the default since build 46, is no limit),
                  tagged with the aircraft it replaces; on delivery that new aircraft goes to the route (flying there
                  first if it must) and the old one is sold. A replacement may take the fleet over its limit until the old
                  aircraft is sold (build 40). SameRole replaces only with a newer type of the same kind. Mix applies: no
                  type of a kind with share 0, and a type of the other kind only while that kind stays within its share.

Suggest mode proposes the order in Waiting for you; OK places it as an ordinary order.
"""
import re

from .state import S
from .util import (current_day, current_date, current_year, distance, home_base, fmt_money, days_from_civil, date_string,
                   civil_from_days, month_from_index, whole_years_between)
from . import data as D
from . import actions as A
from . import policy as POL
from . import policyrights as POLR
from . import usedmarket as UM
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


def _days(text):
    return {int(x) for x in re.findall(r"\d+", text or "")}


# ---------- build 46 (to-do 107): Mix ----------
ROLES = ("short", "long")
ROLE_WORDS = {"short": "short haul", "long": "long haul"}
_SHARE = {"short": "Short", "long": "Long"}


def mix_on(p):
    return POL.mode(p, "Mix") != "off"


def mix_text(c, st):
    tot = max(1, c["short"] + c["long"])
    return ", ".join("%s %d = %.0f%% (share %g%%)" % (ROLE_WORDS[r], c[r], 100.0 * c[r] / tot, st[_SHARE[r]]) for r in ROLES)


def banned_roles(p):
    """kinds Mix never buys (share 0)"""
    if not mix_on(p):
        return set()
    st = POL.settings(p, "Mix")
    return {r for r in ROLES if st[_SHARE[r]] <= 0}


def swap_ok(p, new):
    """a replacement by a type of the other kind (kind new) keeps to the Mix shares: the new kind is not above its share
    of the fleet (orders counted) once it is counted, and its share is not 0"""
    if not mix_on(p):
        return True
    st = POL.settings(p, "Mix")
    if st[_SHARE[new]] <= 0:
        return False
    c = POL.role_counts(p)
    return c[new] + 1 <= st[_SHARE[new]] / 100.0 * (c["short"] + c["long"]) + 1e-9


def _mix_key(p):
    st = POL.settings(p, "Mix")
    return "%g/%g" % (st["Short"], st["Long"])


def mix_tick(p):
    """the purchases Mix counts start when it is turned on or its shares change (a branch that holds, or a new policy);
    kept in PolicyBuyMix: {"Key": "30/70", "Since": day, "short": n, "long": n, "Owed": kind (wait=off only)}"""
    if not mix_on(p):
        S.players[p].pop("PolicyBuyMix", None)
        return
    k = _mix_key(p)
    bm = S.players[p].get("PolicyBuyMix")
    if not bm or bm.get("Key") != k:
        S.players[p]["PolicyBuyMix"] = {"Key": k, "Since": current_day(), "short": 0, "long": 0}


def mix_roles(p):
    """kinds in the order Mix wants them: the kind furthest behind its share of the purchases since the shares took
    effect once one more is counted, then the other (a tie: the kind the fleet has fewer of first); a kind with share 0
    is left out. Mix off: both kinds, ranked together by Choose"""
    if not mix_on(p):
        return list(ROLES)
    mix_tick(p)
    st = POL.settings(p, "Mix")
    bm = S.players[p]["PolicyBuyMix"]
    n = bm["short"] + bm["long"]
    gap = {r: st[_SHARE[r]] / 100.0 * (n + 1) - bm[r] for r in ROLES}
    c = POL.role_counts(p)
    return sorted([r for r in ROLES if st[_SHARE[r]] > 0], key=lambda r: (-round(gap[r], 9), c[r], r))


def note_purchase(p, typ):
    """a purchase by Spend, counted by Mix"""
    if mix_on(p):
        mix_tick(p)
        S.players[p]["PolicyBuyMix"][D.aircraft_role(typ)] += 1


def _earnings(p):
    """each aircraft's average monthly profit over the last three months (fixed costs included)"""
    from . import reports as RP
    g = {}
    for pk, v in RP.stat_rows("Last3Months", lambda k: k["Player"] == p):
        g.setdefault(pk["Aircraft"], []).append((pk, v))
    return {aid: RP.vector_summary(RP.sum_vectors(rs))["Profit"] / 3.0 for aid, rs in g.items()}


def _values(p):
    """each aircraft's worth to the airline a month over the last three months: its own profit plus its share of the
    connecting revenue its route brings to the airline's other flights"""
    earn = _earnings(p)
    feed = feed_values(p)
    on = {}
    for a in A.aircraft_of(p):
        if a["Route"]:
            on[a["Route"]] = on.get(a["Route"], 0) + 1
    out = {}
    for a in A.aircraft_of(p):
        out[a["Id"]] = earn.get(a["Id"], 0.0) + (feed.get(a["Route"], 0.0) / on[a["Route"]] if a["Route"] else 0.0)
    return out


def _mixing(p):
    return S.players[p].setdefault("PolicyMix", [])


def _sell_down_candidates(p, role, value, skip=()):
    """aircraft of the kind that Mix may trade in, weakest first (idle ones first, then by value): owned three months or
    more, not being replaced, traded in or sold already, and never the last aircraft on its route"""
    from .util import current_month_index, month_index
    gone = A._trade_ins(p) | {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")} | \
        {e["Old"] for e in _replacing_now(p)} | {e["Old"] for e in _mixing(p)} | set(skip) | handed(p)[0]
    mine = [a for a in A.aircraft_of(p) if a["Id"] not in gone]
    on = {}
    for a in mine:
        if a["Route"]:
            on[a["Route"]] = on.get(a["Route"], 0) + 1
    mi = current_month_index()
    out = [a for a in mine if D.aircraft_role(a["Type"]) == role and month_index(a["Purchased"]) <= mi - 3
           and (not a["Route"] or on[a["Route"]] > 1)]
    return sorted(out, key=lambda a: (bool(a["Route"]), value.get(a["Id"], 0.0), a["Id"]))


def _replacing_now(p):
    return S.players[p].get("PolicyReplace", [])


def order_mix(p, old, t):
    tag = "Mix|" + old
    hd = hand_down(p, "Mix", t, sell=old)
    if hd:
        return hd
    res = A.buy_aircraft(p, t, tag=tag, trade_in=old)
    if res.startswith("Queued"):
        _mixing(p).append({"Old": old, "Type": t, "Day": current_day(), "Tag": tag})
    return res


def mix_deliveries(p):
    """a new aircraft ordered by a Mix trade-in has arrived: the aircraft it replaces is sold (Route every idle aircraft
    routes the new one). Should the old one have become the last aircraft on its route, the next weakest of its kind
    goes in its place; when none can, it waits a day"""
    lst = _mixing(p)
    if not lst:
        return
    keep = []
    for e in lst:
        old = S.aircraft.get(e["Old"])
        if old is None or old["Owner"] != p:
            continue
        new = next((a for a in A.aircraft_of(p) if a.get("Tag") == e["Tag"]), None)
        if new is None:
            if any(o.get("Tag") == e["Tag"] for o in A.orders_of(p)) or \
                    any(q["Args"].get("Tag") == e["Tag"] for q in A.queued_actions(p, "BuyAircraft")):
                keep.append(e)
            continue
        role = D.aircraft_role(old["Type"])
        others = [a for a in A.aircraft_of(p) if a["Route"] == old["Route"] and a["Id"] != old["Id"]] if old["Route"] else [1]
        go = old
        placed = ""
        if not others:
            alt = _sell_down_candidates(p, role, _values(p), [x["Old"] for x in lst])
            if not alt:
                # build 62 (to-do 187, Richard's 2011 save): the old aircraft is the only one on its route and no other
                # of its kind can go in its place. Until build 61 this waited silently for ever (an airline went over
                # the fleet limit for years); now it waits at most MIX_WAIT_DAYS, then the old one is sold anyway,
                # and the new one takes its route if it is still free to and a repositioning flight reaches it
                from .util import current_day
                e.setdefault("WaitSince", current_day())
                if current_day() - e["WaitSince"] < MIX_WAIT_DAYS:
                    keep.append(e)
                    continue
                placed = _mix_take_route(p, new, old)
            else:
                go = alt[0]
        hd = hand_down_at_delivery(p, go["Id"]) if go is old else None
        res = "Queued" if hd else A.sell_aircraft(p, go["Id"])
        text = "%s %s has arrived; %s %s is %s" % (new["Type"], new["Id"], go["Type"], go["Id"],
                                                  hd or ("sold" if res.startswith("Queued") else "not sold: " + res))
        why = "the Mix trade-in ordered on %s" % date_string(civil_from_days(e["Day"]))
        if e.get("WaitSince") is not None and go is old:
            why += ("; %s was the only aircraft on route %s and no other %s aircraft could take its place, so after "
                    "waiting a month it is sold anyway; %s") % (old["Id"], old["Route"], ROLE_WORDS[role], placed)
            text += " (waited a month: it was the only aircraft on its route)"
        if go is not old:
            why += "; %s is now the last aircraft on route %s, so the weakest other %s aircraft goes" % (old["Id"], old["Route"], ROLE_WORDS[role])
        did = POL.log_decision(p, "Mix", "act", new["Id"], text, "queued" if res.startswith("Queued") else "not done", why)
        POL.tell(p, "Policy: " + text + ".", did)
    S.players[p]["PolicyMix"] = keep


MIX_WAIT_DAYS = 30     # build 62 (to-do 187): the longest a Mix trade-in waits for its old aircraft to be free to go


def _mix_take_route(p, new, old):
    """build 62 (to-do 187): the new aircraft of a Mix trade-in takes the route of the old one, which is sold, when the new
    one has no route yet and a repositioning flight reaches the route; gives what happened, in words"""
    rid = old["Route"]
    if not rid or not A.route_owned_q(p, rid):
        return "the old one flew no route"
    if new["Route"]:
        return "%s already flies route %s, so route %s is left without aircraft" % (new["Id"], new["Route"], rid)
    from . import routeplan as RPL
    stops = S.routes[rid]["Airports"]
    j = RPL.Tree(p, new["Type"], new["Location"]).join(stops)
    if j is None:
        return "no repositioning flight takes %s %s to route %s, so the route is left without aircraft" % (new["Type"], new["Id"], rid)
    res = POL.carry_out(p, new["Id"], {"Stops": stops, "Route": rid, "At": j[0], "Path": j[1], "FerryCost": j[2], "Gain": 0.0})
    if res:
        return "%s could not be sent to route %s (%s)" % (new["Id"], rid, res)
    return "%s takes route %s" % (new["Id"], rid)


def _counted(p):
    """types of the fleet with orders counted: owned, on order and queued today"""
    return ([a["Type"] for a in A.aircraft_of(p)] + [o["Type"] for o in A.orders_of(p)]
            + [q["Args"]["Type"] for q in A.queued_actions(p, "BuyAircraft")])


def airports_by_delivery(p, typ):
    """build 43 (to-do 80): airports an aircraft of type typ ordered today can use when it arrives: landing rights held
    whose delay has passed by the first day of its estimated delivery month (rights already bought count before they
    are usable; airports not yet bought do not)"""
    first = days_from_civil(month_from_index(A.estimated_delivery_month(typ)) + [1])
    out = []
    for c in D.airport_codes():
        if c == home_base(p):
            out.append(c)
            continue
        r = A.rights_record(p, c)
        if r is not None and days_from_civil(r["Effective"]) <= first:
            out.append(c)
    return out


def reach_legs(aps, rng, start=None):
    """{airport: legs}: the airports of aps a new aircraft of range rng can reach from where it is delivered (the home
    base), flying legs within its range between airports of aps, at most as many legs as a repositioning flight has
    (routeplan.MAX_AIRPORTS - 1), with the fewest legs to each"""
    from . import routeplan as RPL
    start = start or home_base()
    seen = {start: 0}
    todo = [start]
    while todo:
        x = todo.pop(0)
        if seen[x] >= RPL.MAX_AIRPORTS - 1:
            continue
        for y in aps:
            if y not in seen and distance(x, y) <= rng:
                seen[y] = seen[x] + 1
                todo.append(y)
    return seen


def reachable(aps, rng, start=None):
    """build 46 (to-do 106): the airports of aps a new aircraft of range rng can reach from the home base"""
    return set(reach_legs(aps, rng, start))


def reaches_q(legs, rng, c):
    """build 47 (to-do 109): with reach_legs' answer legs for range rng, can an aircraft get on to airport c (one more
    leg within range from an airport it reaches with a leg to spare)?"""
    from . import routeplan as RPL
    return c in legs or any(n < RPL.MAX_AIRPORTS - 1 and distance(x, c) <= rng for x, n in legs.items())


def gain_somewhere(p, typ, day, age=0):
    """(monthly profit one more aircraft of type typ adds where it adds most, where, spot): on a route the airline flies
    whose legs it can fly, or on a new two-airport route between airports the airline can use (the eight most promising
    by the computers' quick estimate are projected). spot is ("route", id) or ("pair", a, b), for commit().
    Build 46 (to-do 106): only routes and pairs the aircraft can reach from the home base, where it is delivered.
    To-do 544: with Aircraft Aging on, the profit counts the crew and maintenance of an aircraft `age` years old (0: a new
    one) against the type's hourly cost, which stands for an aircraft of the type's reference age (D.age_saving)"""
    from . import ai as AI
    k = ("somewhere", typ) if not age else ("somewhere", typ, age)
    weigh = D.policies_weigh_age()
    yr = current_year()
    if k in day.memo:
        return day.memo[k]
    rng = D.aircraft_type(typ)["Range"]
    aps = airports_by_delivery(p, typ)
    reach = reachable(aps, rng, home_base(p))
    best = (-1e18, "", None)
    for r in A.routes_of(p):
        if r["Type"] != "Periodic" or r["Id"] in S.players[p].get("PolicyFerries", []) or r["Id"] in S.players[p].get("PolicyRetire", []):
            continue
        if any(distance(x, y) > rng for x, y in A.route_leg_pairs(r)) or not set(r["Airports"]) & reach:
            continue
        if POL.dropped_leg(p, A.route_leg_pairs(r)):
            continue        # build 64 (to-do 204)
        g = day.gain(r["Id"], typ)
        if weigh:
            g = g + D.age_saving(typ, yr, age, day.gain_fly(r["Id"], typ))
        if g > best[0]:
            best = (g, "route %s (%s)" % (r["Id"], "-".join(r["Airports"])), ("route", r["Id"]))
    seats = D.seats_from_split(typ, S.players[p]["DefaultSplit"])
    quick = []
    flown = POL._shuttle_routes(p)
    near = [a for a in aps if a in reach]
    for i, a in enumerate(near):
        for b in near[i + 1:]:
            if distance(a, b) <= rng and AI.pair_key(a, b) not in flown and not POL.dropped_leg(p, [[a, b]]):
                quick.append((AI.ai_route_profit(a, b, typ, seats, day.pairs.get(AI.pair_key(a, b), 0)), a, b))
    tried = sorted(quick, key=lambda x: -x[0])[:8]
    # to-do 493 (Richard 30 Nov 2026, from round 243): the pairs the airline's route studies found profitable are projected
    # too, whatever the quick estimate makes of them. With Route advice off the quick estimate uses the rule of thumb's
    # guess at the market, so Computer 2's study pairs (SCL-SJU about $2.5M per month with A320s) never reached the
    # eight projected, and Spend found "no type on sale has a route ... adding more than $0 per month"
    from . import advice as ADV
    studied = ADV.studied_pairs(p)
    if studied:
        have = {(min(a, b), max(a, b)) for _, a, b in tried}
        tried += [x for x in quick if (min(x[1], x[2]), max(x[1], x[2])) in studied
                  and (min(x[1], x[2]), max(x[1], x[2])) not in have]
    for _, a, b in tried:
        n = day.memo.get(("planned", AI.pair_key(a, b)), 0)
        g = day.project_new(a, b, typ, n + 1) - day.project_new(a, b, typ, n)
        if weigh:
            g = g + D.age_saving(typ, yr, age, day.flying(("new", a, b, typ, n + 1)) - day.flying(("new", a, b, typ, n)))
        if g > best[0]:
            best = (g, "a new route %s-%s" % (a, b), ("pair", a, b))
    day.memo[k] = best
    return best


def commit(day, spot):
    """count one more aircraft at spot in today's reckoning (an order placed, or one already on order)"""
    from . import ai as AI
    if spot is None:
        return
    if spot[0] == "route":
        day.routes[spot[1]] = day.route_n(spot[1]) + 1
    else:
        k = ("planned", AI.pair_key(spot[1], spot[2]))
        day.memo[k] = day.memo.get(k, 0) + 1
    for x in [x for x in day.memo if x[0] == "somewhere"]:
        del day.memo[x]


def reserve_orders(p, day):
    """aircraft already on order (or queued today) are counted where they would fly, once a day, so that an order is
    judged by what is left for it. Build 43 (to-do 80): idle aircraft too (they take the best route as soon as there is
    one)"""
    if day.memo.get(("reserved",)):
        return
    day.memo[("reserved",)] = True
    for t in [a["Type"] for a in POL.idle_aircraft(p)] + \
            [o["Type"] for o in sorted(A.orders_of(p), key=lambda o: (o["Delivery"], o["Id"]))] + \
            [q["Args"]["Type"] for q in A.queued_actions(p, "BuyAircraft")]:
        commit(day, gain_somewhere(p, t, day)[2])


# ---------- build 46 (to-do 107): Choose ----------
def min_profit_ok(g, st):
    """min_profit=any buys even where the estimate is a loss (the aircraft waits for a route that pays)"""
    return g > st["MinProfit"] if st["MinProfit"] != "any" else g > -1e17


def type_allowed(t, st):
    return st["Types"] == "all" or t in [x.strip() for x in st["Types"].split(",")]


def wait_months(t):
    """build 47 (to-do 111): months from now until an aircraft of type t ordered today would be delivered (lead time and
    the factory queue)"""
    from .util import current_month_index
    return max(0, A.estimated_delivery_month(t) - current_month_index())


def pays_in_life(g, price, t):
    """to-do 495: one more aircraft of type t adding g per month pays its price over its useful life (D.useful_life
    years), the months it waits for delivery earning nothing"""
    return g * max(0.0, 12.0 * D.useful_life(t) - wait_months(t)) > price


def choose_score(g, price, wait, pb):
    """build 47 (to-do 111): what one more aircraft earns over PaybackMonths counted from the order, less its price, per
    month: the months it waits for delivery earn nothing, so g (PaybackMonths - wait) - price, over PaybackMonths. Until
    build 46 the wait was not counted (g - price / PaybackMonths; count_wait=off)"""
    return (g * max(0.0, pb - wait) - price) / pb


def _score(st, g, price, t, pb):
    return choose_score(g, price, wait_months(t), pb) if st.get("CountWait", True) else g - price / pb


def _quick_plans(p, st, pb, role, room):
    """build 47 (to-do 105): estimate=quick, the computers' way until build 46 (ai.ai_maybe_buy): every pair of the
    airline's usable airports a type can fly, by the quick estimate (ai.ai_route_profit, one aircraft out and back with
    the default cabin), less a repositioning flight from the home base when the pair does not include it (only with Route
    every idle aircraft's ferry on, and only when the nearer end is within range of the home base). Each pair is a choice
    of its own, in the order types are on sale and airports are listed"""
    from . import ai as AI
    home = home_base(p)
    aps = A.effective_airports(p)
    ferry = POL.settings(p, "RouteIdle").get("Ferry") and POL.mode(p, "RouteIdle") != "off"
    counts = AI.ai_pair_counts()
    out = []
    for t in D.available_types(current_year()):
        price = D.aircraft_price(t)
        if (role and D.aircraft_role(t) != role) or not type_allowed(t, st) or (st.get("AffordableOnly") and room is not None and price > room):
            continue
        rng = D.aircraft_type(t)["Range"]
        seats = D.seats_from_split(t, S.players[p]["DefaultSplit"])
        for i, a in enumerate(aps):
            for b in aps[i + 1:]:
                if distance(a, b) > rng:
                    continue
                if home in (a, b):
                    fc, via = 0.0, ""
                elif ferry and min(distance(home, a), distance(home, b)) <= rng:
                    near = a if distance(home, a) <= distance(home, b) else b
                    fc, via = POL.ferry_cost(t, home, near), " (after a %s flight from %s)" % (fmt_money(POL.ferry_cost(t, home, near)), home)
                else:
                    continue
                prof = AI.ai_route_profit(a, b, t, seats, counts.get(AI.pair_key(a, b), 0))
                g = prof - fc
                if not min_profit_ok(g, st):
                    continue
                out.append((_score(st, g, price, t, pb), t, g, "%s-%s%s" % (a, b, via), price, ("pair", a, b), prof))
    return out


def choose(p, day, role=None, room=None):
    """Choose's ranking of the types on sale of the kind role (None: both kinds): [(score, type, profit per month, where,
    price, spot, estimate for the order warning)], best first. The score is the profit per month one more aircraft adds
    where it adds most (on a route it can reach from the home base, to-do 106), times the months of PaybackMonths left
    after it is delivered (to-do 111), less its price, divided by PaybackMonths; a tie goes to the cheaper type.
    Build 47 (to-do 105): estimate=quick ranks every type and pair (_quick_plans) instead; affordable_only leaves out
    types dearer than room (the cash Spend may use); must_pay_back keeps only scores above 0; heed_warning starts the
    list at the first choice the order warning does not flag"""
    st = POL.settings(p, "Choose")
    pb = max(1e-9, float(st["PaybackMonths"]))
    if st.get("Estimate") == "quick":
        out = _quick_plans(p, st, pb, role, room)
        if st.get("MustPayBack"):
            out = [x for x in out if x[0] > 0]
        out.sort(key=lambda x: -x[0])
    else:
        out = []
        for t in D.available_types(current_year()):
            if (role and D.aircraft_role(t) != role) or not type_allowed(t, st):
                continue
            price = D.aircraft_price(t)
            if st.get("AffordableOnly") and room is not None and price > room:
                continue
            g, where, spot = gain_somewhere(p, t, day)
            if spot is None or not min_profit_ok(g, st):
                continue
            out.append((_score(st, g, price, t, pb), t, g, where, price, spot, g))
        if st.get("MustPayBack"):
            out = [x for x in out if x[0] > 0]
        out.sort(key=lambda x: (-x[0], x[4], x[1]))
    # to-do 495 (Richard 30 Nov 2026: "Spend may require that an aircraft pays for itself within the useful life of the
    # aircraft, but I don't want the artificial end-date of the game to matter ... I may want to continue the game later
    # from its last save"): only a type whose profit per month, over its useful life less the wait for delivery, pays its
    # price. Build 75f (to-do 398) left out types delivered after the game's last day; the end no longer counts
    out = [x for x in out if pays_in_life(x[2], x[4], x[1])]
    if st.get("HeedWarning") and out:
        base = A.projected_airline_month(p)
        for i, x in enumerate(out):
            if not A.order_cost_check(p, x[1], est_profit=x[6], base=base)["Warn"]:
                return out[i:]
        return []
    return out


def choose_text(p, c):
    st = POL.settings(p, "Choose")
    pb = float(st["PaybackMonths"])
    quick = st.get("Estimate") == "quick"
    flags = "".join(" %s=on" % k for k, n in (("affordable_only", "AffordableOnly"), ("must_pay_back", "MustPayBack"),
                                              ("heed_warning", "HeedWarning")) if st.get(n))
    if not st.get("CountWait", True):
        rows = ["%s on %s %s per month%s, less %s / %g = %s" % (
            x[1], x[3], fmt_money(x[2]), " (quick estimate)" if quick else "", fmt_money(x[4]), pb, fmt_money(x[0])) for x in c[:3]]
    else:
        rows = ["%s %s per month%s for the %g months left after a %d-month wait for delivery, less %s, / %g = %s" % (
            x[1], fmt_money(x[2]), (" on " + x[3]) if quick else "", max(0.0, pb - wait_months(x[1])), wait_months(x[1]),
            fmt_money(x[4]), pb, fmt_money(x[0])) for x in c[:3]]
    return "Choose payback_months=%g%s%s: %s" % (pb, " estimate=quick" if quick else "", flags, "; ".join(rows))


# ---------- build 46 (to-do 107): Reserve and Spend ----------
def reserve(p):
    return POLR.cash_floor(p)


def _on_order_limit(p, st):
    if not st["MaxOnOrder"]:
        return None
    return int(st["MaxOnOrder"] + st["PerAircraft"] * len(A.aircraft_of(p)))


def _on_order(p):
    """aircraft on order that will grow the fleet: trade-ins (Replace, Mix, closed routes) have their own limits and are
    not counted, so a long factory queue of replacements does not stop Spend (build 46 test game)"""
    return len([o for o in A.orders_of(p) if not o.get("TradeIn")]) + \
        len([q for q in A.queued_actions(p, "BuyAircraft") if not q["Args"].get("TradeIn")])


def spend(p, day=None, turn=False):
    """on Spend's days: orders aircraft while cash above the reserve allows, up to Share of that spare cash; Mix picks the
    kind due and Choose the type. At the fleet limit, Mix trades in aircraft of the other kind to reach its shares.
    Build 47 (to-do 105): with Every above 0 it orders at the airline's turn instead (POL.turn_tick, turn=True), Days
    not used; PerDay caps the aircraft ordered in a day (orders already placed today counted); SkipAfterLoss orders
    nothing while the airline lost money last month"""
    md = POL.mode(p, "Spend")
    if md == "off":
        return day
    st = POL.settings(p, "Spend")
    every = int(st.get("Every", 0))
    if turn != (every > 0):
        return day
    if turn:
        if not POL.turn_due(p, "Spend", every):
            return day
    elif st["Days"].strip() and current_date()[2] not in _days(st["Days"]):
        return day
    if "RedDeadline" in S.players[p]:
        return day
    if md == "suggest" and ([s for s in POL.suggestions(p) if s["Key"] == "Spend|buy"] or POL._skipped_q(p, "Spend|buy")):
        return day
    if st.get("SkipAfterLoss"):
        from . import reports as RP
        from .util import current_month_index
        last = RP.month_totals(p, current_month_index() - 1)
        if last["Departures"] > 0 and last["Profit"] <= 0:
            _once(p, "loss", "Spend", md, "fleet", "the airline lost %s last month (skip_after_loss=on)" % fmt_money(-last["Profit"]))
            return day
    quick = POL.settings(p, "Choose").get("Estimate") == "quick"
    budget = None
    while True:
        if st.get("PerDay") and len(A.queued_actions(p, "BuyAircraft")) >= st["PerDay"]:
            return day
        if A.fleet_full_q(p):
            before = len(A._trade_ins(p))
            if mix_on(p):
                day = day or POL._Day(p)
                trade_to_mix(p, day)
            # build 52 (to-do 118, Richard): Choose at_limit=trade_in keeps buying at the fleet limit by trading in the
            # weakest aircraft whenever the type Choose picks would earn more than it
            if POL.settings(p, "Choose").get("AtLimit") == "trade_in" and len(A._trade_ins(p)) == before and \
                    not [x for x in POL.suggestions(p) if x["Order"] == "Mix"]:
                day = day or POL._Day(p)
                trade_weakest(p, day, md)
            elif not mix_on(p):
                _once(p, "full", "Spend", md, "fleet", "fleet limit of %d aircraft reached (orders count)" % A.max_fleet(p))
            return day
        lim = _on_order_limit(p, st)
        if lim is not None and _on_order(p) >= lim:
            _once(p, "onorder", "Spend", md, "fleet", "%d aircraft on order already, the most Spend allows (max_on_order=%d%s)" % (
                _on_order(p), st["MaxOnOrder"], " per_aircraft=%g" % st["PerAircraft"] if st["PerAircraft"] else ""))
            return day
        free = POLR.spendable(p)
        if budget is None:
            budget = float(st["Share"]) * free
        room = min(free, budget)
        if not quick:
            day = day or POL._Day(p)
            reserve_orders(p, day)
        pick = _pick(p, day, md, room)
        if pick is None:
            # build 89 (to-do 472, Richard 27 Nov 2026): an airline with no aircraft and none on order that buys no new type
            # (it cannot pay for one, or Mix is saving up for a type out of reach) buys a used aircraft when one pays
            if md == "act" and UM.on_q():
                day = day or POL._Day(p)
                u = _pick_used(p, day, room)
                if u is not None:
                    x, g, where, spot = u
                    text = "buy a used %s for %s (about %s per month on %s)" % (UM.offer_text(x), fmt_money(x["Price"]),
                                                                                fmt_money(g), where)
                    res = A.buy_used(p, x["Id"])
                    if not res.startswith("Queued"):
                        POL.log_decision(p, "Spend", md, "fleet", text, "not done: " + res, u_why(p, room))
                        return day
                    did = POL.log_decision(p, "Spend", md, "fleet", text, "queued", u_why(p, room))
                    POL.tell(p, "Policy: " + text + ".", did)
                    note_purchase(p, x["Type"])
                    budget -= x["Price"]
                    if not quick:
                        commit(day, spot)
                    continue
            return day
        _, t, g, where, price, spot = pick["Choice"][:6]
        text = "order a %s for %s (about %s per month on %s)" % (t, fmt_money(price), fmt_money(g), where)
        reason = pick["Why"]
        if md == "suggest":
            did = POL.log_decision(p, "Spend", md, "fleet", text, "proposed", reason)
            POL._suggest(p, "Spend|buy", "Spend", text[0].upper() + text[1:], {"Type": t}, did)
            return day
        res = hand_down(p, "Spend", t) or A.buy_aircraft(p, t)
        if not res.startswith("Queued"):
            POL.log_decision(p, "Spend", md, "fleet", text, "not done: " + res, reason)
            return day
        if res.startswith("Queued: no new"):
            text, reason = text + "; " + res[len("Queued: "):], reason + "; hand down: " + HAND_DOWN_WHY
        did = POL.log_decision(p, "Spend", md, "fleet", text, "queued", reason)
        POL.tell(p, "Policy: " + text + ".", did)
        note_purchase(p, t)
        if pick.get("Owe"):
            S.players[p]["PolicyBuyMix"]["Owed"] = pick["Owe"]
        elif mix_on(p) and pick.get("Due") == D.aircraft_role(t):
            S.players[p]["PolicyBuyMix"].pop("Owed", None)
        if not res.startswith("Queued: no new"):
            budget -= price     # to-do 486: a hand-down spends nothing
        # the next order today counts this one where it would fly
        if not quick:
            commit(day, spot)


def study_kinds(p):
    """to-do 493: {kind: True for each kind (short, long) of the types the airline's latest route study (bought within
    StudyMonths) found routes that pay for their aircraft for, None: that study's date}, or None when there is no such
    study"""
    from . import market as MK
    from . import advice as ADV
    sts = MK.route_studies(p)
    if not sts:
        return None
    st = sts[-1]
    y, m = current_date()[0], current_date()[1]
    if (y - st["Date"][0]) * 12 + (m - st["Date"][1]) >= int(ADV.config().get("StudyMonths", 24)):
        return None
    # a route counts when its profit pays for its aircraft within Choose's PaybackMonths (NYC-SCL with two 747s, $82,526
    # per month for $150M of aircraft, does not)
    pb = float(POL.settings(p, "Choose").get("PaybackMonths") or 24)
    out = {None: st["Date"]}
    for r in st.get("Rows") or []:
        t = r.get("Type")
        if t in S.data["AircraftTypes"] and (r.get("Profit") or 0) * pb > D.aircraft_price(t) * max(1, r.get("Aircraft") or 1):
            out[D.aircraft_role(t)] = True
    return out


def _pick(p, day, md, room):
    """{"Choice": Choose's row, "Why": reason, "Due": kind, "Owe": kind owed or None} for the next purchase, or None
    (the reason is logged once a month)"""
    floor = reserve(p)
    cash_why = "cash above the reserve of %s" % fmt_money(floor) if POL.mode(p, "Reserve") != "off" else "cash"
    if not mix_on(p):
        c = choose(p, day, room=room)
        if not c:
            _once(p, "nothing", "Spend", md, "fleet", _no_type_text(p, day, room, cash_why))
            return None
        x = c[0]
        if x[4] > room:
            _once(p, "cash", "Spend", md, "fleet", "a %s (%s) costs more than %s allows (%s)" % (x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room))))
            return None
        return {"Choice": x, "Why": choose_text(p, c), "Due": None}
    mst = POL.settings(p, "Mix")
    order = mix_roles(p)
    if not order:
        _once(p, "nothing", "Spend", md, "fleet", "Mix buys neither kind (both shares are 0)")
        return None
    bm = S.players[p]["PolicyBuyMix"]
    best = {r: choose(p, day, r, room) for r in order}
    due = order[0]
    head = "Mix %s: %s due (bought since %s: %d short haul, %d long haul)" % (
        bm["Key"], ROLE_WORDS[due], date_string(civil_from_days(bm["Since"])), bm["short"], bm["long"])
    # to-do 493 (Richard 30 Nov 2026, from round 243): a turn of the kind due goes by when the airline's latest route study
    # found no profitable route for that kind but did for the other (Computer 2 saved up for 747s it had no use for);
    # nothing is owed
    sk = study_kinds(p)
    if sk is not None and due not in sk and best[due] and any(r in sk for r in order[1:]):
        other = next((r for r in order[1:] if r in sk and best[r]), None)
        st_why = "the route study of %s found no %s route that pays for its aircraft" % (date_string(sk[None]), ROLE_WORDS[due])
        if other is None:
            # round 243: Computer 2 then ordered a 747 that Choose put at -$3.2M per month; now the turn goes by
            _once(p, "nothing", "Spend", md, "fleet", "%s, but %s, and no type of the other kind adds enough; nothing is "
                  "bought this turn" % (head, st_why))
            return None
        if other is not None:
            x = best[other][0]
            if x[4] > room:
                _once(p, "cash", "Spend", md, "fleet", "%s, but %s; a %s (%s) costs more than %s allows (%s)" % (
                    head, st_why, x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room))))
                return None
            return {"Choice": x, "Due": due, "Why": "%s, but %s, so %s; %s" % (head, st_why, ROLE_WORDS[other],
                                                                            choose_text(p, best[other]))}
    if not best[due]:
        # no type of the kind due adds enough: the other kind, if any (nothing is owed: the kind due has nothing to buy)
        other = next((r for r in order[1:] if best[r]), None)
        if other is None:
            _once(p, "nothing", "Spend", md, "fleet", _no_type_text(p, day, room, cash_why))
            return None
        x = best[other][0]
        if x[4] > room:
            _once(p, "cash", "Spend", md, "fleet", "%s, but no %s type adds enough; a %s (%s) costs more than %s allows (%s)" % (
                head, ROLE_WORDS[due], x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room))))
            return None
        return {"Choice": x, "Why": "%s, but no %s type adds enough, so %s; %s" % (head, ROLE_WORDS[due], ROLE_WORDS[other],
                                                                                 choose_text(p, best[other])), "Due": due}
    x = best[due][0]
    if x[4] <= room:
        return {"Choice": x, "Why": "%s; %s" % (head, choose_text(p, best[due])), "Due": due}
    if mst["Wait"] or bm.get("Owed") == due:
        # to-do 408 (Richard 16 Nov 2026, from 407: his airline saved a year for an L-049 it never reached, so Coverage
        # waited on unserved airports): save up only for a type cash should reach within SAVE_MONTHS; otherwise the best
        # type of the kind due that cash allows now, else the best one cash should reach within SAVE_MONTHS (saved for).
        # Build 75h (goal-test round 132): build 75g then bought the other kind now, owing the kind due; in worlds shuffled
        # worldwide that left the airlines worth about 40% less by 1951, so it saves up as before instead
        reach = save_reach(p, x[4] - room, room)
        if not reach["Soon"]:
            y = next((z for z in best[due] if z[4] <= room), None)
            if y is not None:
                return {"Choice": y, "Due": due, "Why": "%s; a %s (%s) is more than %s allows (%s), and %s, so the best %s "
                        "type affordable now; %s" % (head, x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room)),
                                                     reach["Text"], ROLE_WORDS[due], choose_text(p, best[due]))}
            y = next((z for z in best[due] if save_reach(p, z[4] - room, room)["Soon"]), None)
            if y is not None:
                _once(p, "wait", "Spend", md, "fleet", "%s: saving up for a %s (%s): %s; a %s (%s) is passed over, as %s; "
                      "nothing else is bought until %s allows it (%s now)" % (
                          head, y[1], fmt_money(y[4]), save_reach(p, y[4] - room, room)["Text"], x[1], fmt_money(x[4]),
                          reach["Text"], cash_why, fmt_money(max(0.0, room))))
                return None
        _once(p, "wait", "Spend", md, "fleet", "%s: saving up for a %s (%s); nothing else is bought until %s allows it (%s now)%s" % (
            head, x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room)),
            "" if mst["Wait"] else "; it was owed a turn already"))
        return None
    other = next((r for r in order[1:] if best[r] and best[r][0][4] <= room), None)
    if other is None:
        # build 57c (goal test, 5 Nov 2026): with one share 0 there is no other kind, so do not say it costs too much
        tail = ("and so does the other kind" if any(best[r] for r in order[1:]) else
                "and the Mix buys no %s" % ROLE_WORDS[[r for r in ("short", "long") if r != due][0]] if len(order) == 1 else
                "and no %s type adds enough" % ROLE_WORDS[order[1]])
        _once(p, "cash", "Spend", md, "fleet", "%s: a %s (%s) costs more than %s allows (%s), %s" % (
            head, x[1], fmt_money(x[4]), cash_why, fmt_money(max(0.0, room)), tail))
        return None
    y = best[other][0]
    return {"Choice": y, "Due": due, "Owe": due if md == "act" else None,
            "Why": "%s, but a %s (%s) costs more than %s allows: wait=off, so %s now, and %s is owed the next turn; %s" % (
                head, x[1], fmt_money(x[4]), cash_why, ROLE_WORDS[other], ROLE_WORDS[due], choose_text(p, best[other]))}


def _pick_used(p, day, room):
    """build 89 (to-do 472): (offer, profit per month it adds, where, spot) for the used aircraft the airline should buy, or
    None. Only for an airline with no aircraft and none on order (Spend calls it when no new type was chosen): of the
    offers room pays for, leaving out those the airline sold itself, the one whose type adds most where it adds most (as
    Choose counts a type, with no wait for delivery), if it adds anything. An airline that has aircraft does not buy used
    ones, so airlines do not sell old aircraft to the bank and buy each other's back"""
    if A.aircraft_of(p) or A.orders_of(p):
        return None
    st = POL.settings(p, "Choose")
    pb = max(1e-9, float(st["PaybackMonths"]))
    best = None
    for x in UM.buyable(room):
        if x.get("Seller") == p:
            continue
        if not type_allowed(x["Type"], st) or any(q["Args"].get("Used") == x["Id"] for q in A.queued_for("BuyUsed")):
            continue
        # to-do 544: the used aircraft's own age
        g, where, spot = gain_somewhere(p, x["Type"], day, max(0, UM.age_years(x)))
        if spot is None or g <= 0 or not min_profit_ok(g, st):
            continue
        sc = choose_score(g, x["Price"], 0, pb)
        if best is None or sc > best[0]:
            best = (sc, x, g, where, spot)
    return None if best is None else best[1:]


def u_why(p, room):
    """the reason a used aircraft is bought (_pick_used)"""
    c = UM.cheapest_new()
    dear = "no new type costs %s or less (the cheapest costs %s)" % (fmt_money(max(0.0, room)), fmt_money(c)) if c else \
        "no new type is on sale"
    return "the airline has no aircraft and none on order" + ("; " + dear if c is None or c > room else "")


SAVE_MONTHS = 3     # to-do 408: Spend saves up for a type only when cash should reach it within this many months


def save_reach(p, need, room=None):
    """to-do 408: whether cash above the reserve should grow by need within SAVE_MONTHS. The pace is the airline's average
    profit over its last three months with flights or, when lower, how fast cash above the reserve really grew over the
    last months (landing rights, tax and other buying take their share): {"Soon": bool, "Rate": a month or None, "Text"}.
    room (cash above the reserve now) is noted once a month for that"""
    from .util import current_month_index
    from . import reports as RP
    mi = current_month_index()
    hist = S.players[p].setdefault("PolicySpendRoom", {})
    if room is not None and str(mi) not in hist:
        hist[str(mi)] = round(room)
        for k in [k for k in hist if int(k) < mi - SAVE_MONTHS]:
            del hist[k]
    if need <= 0:
        return {"Soon": True, "Rate": None, "Text": "cash is enough"}
    months = [m for m in (RP.month_totals(p, mi - k) for k in (1, 2, 3)) if m["Departures"] > 0]
    if not months:
        return {"Soon": False, "Rate": None, "Text": "with no month of flights yet there is no recent profit to save from"}
    rate = sum(m["Profit"] for m in months) / len(months)
    how = "the recent profit of %s per month" % fmt_money(rate)
    back = next((k for k in range(SAVE_MONTHS, 0, -1) if str(mi - k) in hist), None)
    if back is not None and room is not None:
        grew = (room - hist[str(mi - back)]) / float(back)
        if grew < rate:
            rate = grew
            how = "the pace cash above the reserve grew over the last %s (%s per month, after landing rights, tax and other " \
                  "buying)" % ("month" if back == 1 else "%d months" % back, fmt_money(rate))
    if rate <= 0:
        return {"Soon": False, "Rate": rate, "Text": "at %s saving would not reach it" % how}
    n = need / rate
    return {"Soon": n <= SAVE_MONTHS, "Rate": rate,
            "Text": "saving the %s more at %s would take about %.0f months (more than %d)" % (fmt_money(need), how, n, SAVE_MONTHS)
            if n > SAVE_MONTHS else "saving the %s more takes about %.1f months at %s" % (fmt_money(need), n, how)}


def _no_type_text(p, day=None, room=None, cash_why="cash", role=None):
    """why Choose gives Spend nothing. Build 75l (goal-test round 152: two airlines were told for 34 months that no type
    had a route adding more than $0 per month, while a DC-4 had one worth $228,000 per month by the quick estimate but cost
    more than their cash allowed): with affordable_only on, a type left out for its price is named"""
    st = POL.settings(p, "Choose")
    text = "no type on sale%s has a route it can reach from %s%s" % (
        "" if st["Types"] == "all" else " of types=" + st["Types"], home_base(p),
        "" if st["MinProfit"] == "any" else " adding more than %s per month" % fmt_money(st["MinProfit"]))
    if room is not None and st.get("AffordableOnly"):
        dear = choose(p, day, role)
        if dear:
            x = dear[0]
            return ("no type that %s allows (%s) has a route it can reach from %s%s; the best type, a %s (%s), would add about "
                    "%s per month on %s%s, but affordable_only=on leaves out types that cost more than that" % (
                        cash_why, fmt_money(max(0.0, room)), home_base(p),
                        "" if st["MinProfit"] == "any" else " adding more than %s per month" % fmt_money(st["MinProfit"]),
                        x[1], fmt_money(x[4]), fmt_money(x[2]), x[3], " (quick estimate)" if st.get("Estimate") == "quick" else ""))
    return text


def trade_to_mix(p, day):
    """at the fleet limit: while a kind is below its Mix share of the fleet limit (orders counted, aircraft being traded
    in left out), the weakest aircraft of the other kind is traded in for the type Choose picks of the kind below, at most
    MaxTradedPerMonth a month (0: no limit), within cash above the reserve; the old one is sold when the new one arrives"""
    from .util import current_month_index
    md = POL.mode(p, "Mix")
    st = POL.settings(p, "Mix")
    lim = A.max_fleet(p)
    mi = current_month_index()
    tr = S.players[p].setdefault("PolicyMixTraded", {})
    if tr.get("Month") != mi:
        tr.clear()
        tr.update({"Month": mi, "n": 0})
    cap = int(st["MaxTradedPerMonth"]) or 10 ** 9
    reserve_orders(p, day)
    value = None
    tried = []
    proposed = {"short": 0, "long": 0}
    if md == "suggest":
        for x in POL.suggestions(p):
            if x["Order"] == "Mix":
                proposed[D.aircraft_role(x["Plan"]["Type"])] += 1
    while tr["n"] < cap:
        c = POL.role_counts(p)
        for r in ROLES:
            # a trade-in proposed and waiting for OK counts as made
            c[r] += proposed[r] - proposed["long" if r == "short" else "short"]
        target = {r: round(st[_SHARE[r]] / 100.0 * lim) for r in ROLES}
        due = [r for r in ROLES if c[r] < target[r]]
        if not due:
            _once(p, "full", "Mix", md, "fleet", "fleet limit of %d aircraft reached (orders count); the fleet is at its shares (%s)" % (
                lim, mix_text(c, st)))
            return
        r = due[0]
        u = "long" if r == "short" else "short"
        room = "fleet limit of %d reached with %s (orders counted)" % (lim, mix_text(c, st))
        if value is None:
            value = _values(p)
        olds = _sell_down_candidates(p, u, value, tried)
        if not olds:
            _once(p, "none", "Mix", md, "fleet", room + "; no %s aircraft can be traded in (each is under three months old, being "
                  "replaced, or the last on its route)" % ROLE_WORDS[u])
            return
        old = olds[0]
        tried.append(old["Id"])
        best = choose(p, day, r)
        if not best:
            _once(p, "notype", "Mix", md, "fleet", room + "; " + _no_type_text(p).replace("no type", "no %s type" % ROLE_WORDS[r]))
            return
        _, t, g, where, price, spot = best[0][:6]
        if POLR.spendable(p) < price:
            _once(p, "cash", "Mix", md, "fleet", room + "; a new %s (%s) would take cash below the reserve of %s" % (
                t, fmt_money(price), fmt_money(reserve(p))))
            return
        mine = value.get(old["Id"], 0.0)
        text = "trade in %s %s (%s; worth %s per month over the last three months, connecting passengers counted) for a new %s for %s " \
               "(about %s per month on %s)" % (old["Type"], old["Id"], "route " + old["Route"] if old["Route"] else "idle",
                                            fmt_money(mine), t, fmt_money(price), fmt_money(g), where)
        reason = "%s; %s is below its share, so the weakest %s aircraft goes, sold when the new one arrives" % (room, ROLE_WORDS[r], ROLE_WORDS[u])
        if md == "suggest":
            key = "Mix|" + old["Id"]
            if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
                continue
            did = POL.log_decision(p, "Mix", md, old["Id"], text, "proposed", reason)
            POL._suggest(p, key, "Mix", text[0].upper() + text[1:], {"Old": old["Id"], "Type": t}, did)
            proposed[r] += 1
            tr["n"] += 1
            continue
        res = order_mix(p, old["Id"], t)
        text, reason = hand_down_words(text, reason, res)
        did = POL.log_decision(p, "Mix", md, old["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, reason)
        if not res.startswith("Queued"):
            return
        POL.tell(p, "Policy: " + text + ".", did)
        commit(day, spot)
        tr["n"] += 1


def trade_weakest(p, day, md):
    """build 52 (to-do 118): Choose at_limit=trade_in. At the fleet limit, one per day: the weakest aircraft (idle ones
    first, then the least worth a month over the last three months, connecting passengers counted; owned three months
    or more, not being replaced, never the last on its route) is traded in for the type Choose picks, when what the new
    one adds per month beyond the old one's worth pays its price, less what the old one sells for, within Choose's
    PaybackMonths, and the cash above the reserve pays for it. The old one is sold when the new one arrives (as a Mix
    trade-in)"""
    if S.players[p].get("PolicyAtLimitDay") == current_day():
        return
    S.players[p]["PolicyAtLimitDay"] = current_day()
    room = "fleet limit of %d aircraft reached (orders count)" % A.max_fleet(p)
    value = _values(p)
    olds = _sell_down_candidates(p, "short", value) + _sell_down_candidates(p, "long", value)
    olds.sort(key=lambda a: (bool(a["Route"]), value.get(a["Id"], 0.0), a["Id"]))
    if not olds:
        _once(p, "full", "Choose", md, "fleet", room + "; no aircraft can be traded in (each is under three months old, being "
              "replaced, or the last on its route)")
        return
    old = olds[0]
    best = choose(p, day)
    if not best:
        _once(p, "full", "Choose", md, "fleet", room + "; " + _no_type_text(p))
        return
    _, t, g, where, price, spot = best[0][:6]
    mine = value.get(old["Id"], 0.0)
    pb = float(POL.settings(p, "Choose")["PaybackMonths"])
    net = price - D.aircraft_sale_value(old["Id"])
    if (g - mine) * pb <= net:
        _once(p, "full", "Choose", md, "fleet", room + "; the best new aircraft, a %s at about %s per month, would not earn enough more "
              "than the weakest one, %s %s at %s per month, to pay %s (its price less the old one's sale value) within %g months "
              "(at_limit=trade_in)" % (t, fmt_money(g), old["Type"], old["Id"], fmt_money(mine), fmt_money(net), pb))
        return
    if POLR.spendable(p) < price:
        _once(p, "cash", "Choose", md, "fleet", room + "; a new %s (%s) would take cash below the reserve of %s" % (
            t, fmt_money(price), fmt_money(reserve(p))))
        return
    text = "trade in %s %s (%s; worth %s per month over the last three months, connecting passengers counted) for a new %s for %s " \
           "(about %s per month on %s)" % (old["Type"], old["Id"], "route " + old["Route"] if old["Route"] else "idle",
                                        fmt_money(mine), t, fmt_money(price), fmt_money(g), where)
    reason = "%s; at_limit=trade_in: what the new one earns beyond the weakest aircraft pays %s (its price less the old one's " \
             "sale value) within %g months; the old one is sold when the new one arrives" % (room, fmt_money(net), pb)
    if md == "suggest":
        key = "Mix|" + old["Id"]
        if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
            return
        did = POL.log_decision(p, "Choose", md, old["Id"], text, "proposed", reason)
        POL._suggest(p, key, "Mix", text[0].upper() + text[1:], {"Old": old["Id"], "Type": t}, did)
        return
    res = order_mix(p, old["Id"], t)
    text, reason = hand_down_words(text, reason, res)
    did = POL.log_decision(p, "Choose", md, old["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, reason)
    if res.startswith("Queued"):
        POL.tell(p, "Policy: " + text + ".", did)
        commit(day, spot)


# ---------- build 46 (to-do 107): Trim losers ----------
def _month_rows(p, mi):
    """{(aircraft, route): (departures, profit)} of the airline's flights in month mi"""
    from . import reports as RP
    from .util import pad_stat
    acc = {}
    for k, v in S.stats.get(str(mi), {}).items():
        pk = RP.parse_stat_key(mi, k)
        if pk["Player"] != p or pk["Route"] == "*":
            continue
        t = acc.setdefault((pk["Aircraft"], pk["Route"]), [0.0] * len(pad_stat(v)))
        for i, x in enumerate(pad_stat(v)):
            t[i] += x
    out = {}
    for key, v in acc.items():
        s = RP.vector_summary(v)
        out[key] = (s["Departures"], POL.worth(p, s))
    return out


def _month_feed(p, mi):
    """each route's connecting revenue in month mi: what the passengers it carried to a change of plane paid for their
    onward flights on the airline's other routes, the onward flight's share of the fare (its distance over the trip's).
    Build 47 (to-do 112): only for seats the onward flights would otherwise not have sold. Where the airline's flights from
    the hub to the destination turned local passengers away for want of a seat that month (the demand table's No seat),
    the connecting passengers took seats that would have been sold anyway: that many of them (at most all) earn their
    feeder nothing, class by class, the cut shared among the feeders by the passengers each brought. Until build 46 every
    connecting passenger counted"""
    rows = S.economy.get("Demand", {}).get(str(mi), {})
    conn, turned = [], {}
    for k, row in rows.items():
        owner, rid, frm, dest, kind = k.split("|")
        if owner != p:
            continue
        if kind == "":
            t = turned.setdefault((frm, dest), [0.0, 0.0, 0.0])
            for c in range(3):
                t[c] += row[6 + c]
        elif kind.startswith("C:"):
            conn.append((rid, frm, kind[2:], dest, row))
    flown = {}
    for rid, frm, hub, dest, row in conn:
        f = flown.setdefault((hub, dest), [0.0, 0.0, 0.0])
        for c in range(3):
            f[c] += row[3 + c]
    out = {}
    for rid, frm, hub, dest, row in conn:
        d1, d2 = distance(frm, hub), distance(hub, dest)
        if d1 + d2 <= 0:
            continue
        price = A.connection_price(p, frm, dest)
        cut, f = turned.get((hub, dest), [0.0, 0.0, 0.0]), flown[(hub, dest)]
        v = 0.0
        for c in range(3):
            unsold = 1.0 - min(f[c], cut[c]) / f[c] if f[c] > 0 else 0.0
            v += row[3 + c] * unsold * price[c]
        out[rid] = out.get(rid, 0.0) + v * d2 / (d1 + d2)
    return out


def _month_aircraft(p, mi, connecting):
    """build 47 (to-do 105): {aircraft: [departures, profit]} of the airline's aircraft in month mi, all the routes each
    flew added up (as ai.aircraft_month_profit, in the same order, so the sums are the same to the last bit); with
    connecting, each route's connecting revenue that month is shared among the aircraft that flew it"""
    from . import reports as RP
    out, flew = {}, {}
    for k, v in S.stats.get(str(mi), {}).items():
        pk = RP.parse_stat_key(mi, k)
        if pk["Player"] != p or pk["Route"] == "*":
            continue
        sm = RP.vector_summary(RP.pad_stat(v))
        t = out.setdefault(pk["Aircraft"], [0.0, 0.0])
        t[0] += sm["Departures"]
        t[1] += POL.worth(p, sm)
        if connecting and sm["Departures"] > 0:
            flew.setdefault(pk["Route"], set()).add(pk["Aircraft"])
    if connecting:
        for rid, v in _month_feed(p, mi).items():
            for aid in flew.get(rid, ()):
                out[aid][1] += v / len(flew[rid])
    return out


def losing_streak(p, a, st, feeds=None):
    """(losing months in a row on its current route, ending last month, last month's result): only months from
    SettleMonths after the month the aircraft joined the route are judged (joined in January, 2: from March)"""
    from .util import current_month_index, month_index
    rid = a["Route"]
    if not rid or a.get("RouteSince") is None:
        return 0, None
    first = month_index(civil_from_days(a["RouteSince"])) + int(st["SettleMonths"])
    mi = current_month_index()
    n_on = max(1, sum(1 for b in A.aircraft_of(p) if b["Route"] == rid))
    feeds = feeds if feeds is not None else {}
    k, last = 0, None
    for m in range(mi - 1, first - 1, -1):
        if m not in feeds:
            feeds[m] = (_month_feed(p, m), _month_rows(p, m))
        dep, prof = feeds[m][1].get((a["Id"], rid), (0, 0.0))
        if st.get("Connecting", True):
            prof += feeds[m][0].get(rid, 0.0) / n_on
        if last is None:
            last = prof if dep > 0 else None
        if dep <= 0 or prof >= 0:
            break
        k += 1
    return k, last


def _trimmed(p):
    """aircraft Trim losers has moved off a losing route: {aircraft: {"Route": the route it left, "Day": day}}"""
    return S.players[p].setdefault("PolicyTrimMoved", {})


def trim_busy(p):
    """aircraft Trim losers leaves alone because another order already deals with them: traded in, being sold, being
    replaced (Replace), sold down to the fleet mix, or leaving a route being closed"""
    return A._trade_ins(p) | {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")} | \
        {e["Old"] for e in _replacing_now(p)} | {e["Old"] for e in _mixing(p)} | \
        {e["Old"] for e in S.players[p].get("PolicyClose", [])}


def trim_losers(p, turn=False):
    """on the 1st: each settled aircraft is judged only on its current route (from SettleMonths after it joined, its
    route's connecting revenue counted). After MoveAfter losing months it is taken off the route and kept off that route's
    city pairs for a month (Route every idle aircraft places it); after SellAfter losing months in a row on its next route,
    or on its first when MoveAfter is 0, it is sold. With SellWhenShort, when cash is below the reserve and nothing else is
    sold, the worst loser, else an idle aircraft, is sold. Build 47 (to-do 105): with Every above 0, at the first of the
    airline's turns each month instead (POL.turn_tick, turn=True); judge=aircraft judges each aircraft's whole month
    (trim_aircraft, the computers' review until build 46); connecting=off leaves out the connecting revenue"""
    from .util import current_month_index
    md = POL.mode(p, "TrimLosers")
    if md == "off":
        return
    st = POL.settings(p, "TrimLosers")
    every = int(st.get("Every", 0))
    if turn != (every > 0):
        return
    if turn:
        if not POL.turn_due(p, "TrimLosers", every) or S.players[p].get("PolicyTrimMonth") == current_month_index():
            return
        S.players[p]["PolicyTrimMonth"] = current_month_index()
    elif current_date()[2] != 1:
        return
    if st.get("Judge") == "aircraft":
        return trim_aircraft(p, st, md)
    moved = _trimmed(p)
    avoid = S.players[p]["AIAvoid"] = {}
    busy = trim_busy(p)
    for aid in [x for x in moved if x not in S.aircraft or S.aircraft[x]["Owner"] != p]:
        del moved[aid]
    feeds = {}
    sold = 0
    losers = []
    for a in sorted(A.aircraft_of(p), key=lambda a: a["Id"]):
        if a["Id"] in busy or not a["Route"] or a["Route"] in S.players[p].get("PolicyFerries", []) or \
                S.routes.get(a["Route"], {}).get("Type") != "Periodic" or not POL._settled(a):
            continue
        k, last = losing_streak(p, a, st, feeds)
        m = moved.get(a["Id"])
        if m and m["Route"] != a["Route"] and k == 0 and last is not None:
            del moved[a["Id"]]      # it made money on its new route: judged afresh from now on
            m = None
        if k == 0:
            continue
        if _left_alone(p, a, md, k, last):
            continue
        losers.append((last, a))
        rid = a["Route"]
        sell_after = int(st["SellAfter"])
        move_after = int(st["MoveAfter"])
        if sell_after and k >= sell_after and (m or not move_after):
            what = "sell"
        elif move_after and k >= move_after and not m:
            what = "move"
        else:
            continue
        where = "route %s (%s)" % (rid, "-".join(S.routes[rid]["Airports"]))
        why = "%d losing month%s in a row on %s (last month %s, connecting passengers counted), judged from %d months after it " \
              "joined" % (k, "s" if k != 1 else "", where, fmt_money(last or 0.0), int(st["SettleMonths"]))
        if what == "sell":
            text = "sell %s %s (about %s)" % (a["Type"], a["Id"], fmt_money(D.aircraft_sale_value(a["Id"])))
            why += "; it was moved here from route %s after losing money there" % m["Route"] if m else "; move_after=0"
        else:
            text = "take %s %s off %s; it is kept off that route for a month" % (a["Type"], a["Id"], where)
        if md == "suggest":
            key = "Trim|" + a["Id"]
            if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
                continue
            did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "proposed", why)
            POL._suggest(p, key, "TrimLosers", text[0].upper() + text[1:], {"Do": what, "Route": rid}, did)
            continue
        res = _trim(p, a, what, rid)
        did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
        if res.startswith("Queued"):
            POL.tell(p, "Policy: " + text + ".", did)
            sold += what == "sell"
    if st["SellWhenShort"] and not sold and S.players[p]["Cash"] - A.committed_cash(p) < reserve(p):
        _sell_when_short(p, md, losers, busy)
    _unflag(p)
    _delete_empty(p, st, md)


def trim_aircraft(p, st, md):
    """build 47 (to-do 105): judge=aircraft, the computers' monthly review until build 46 (ai.ai_review). An aircraft on a
    route whose whole result (all the routes it flew) lost money in each of the last SellAfter months it flew, counted
    from SettleMonths after the month it was bought, is sold, the worst first; one that lost in the last MoveAfter months
    is taken off its route and kept off that route's city pairs for the month. With SellWhenShort, when nothing is to be
    sold and cash is below the reserve, the aircraft that lost most last month is sold; with DeleteEmptyRoutes, routes no
    aircraft flies or is going to are deleted; then, with SellWhenShort, when still nothing was to be sold and cash is
    below the reserve, the first idle aircraft is sold"""
    from .util import current_month_index, month_index
    from . import ai as AI
    mi = current_month_index()
    conn = st.get("Connecting", True)
    months = {}

    def month(m):
        if m not in months:
            months[m] = _month_aircraft(p, m, conn)
        return months[m]

    avoid = S.players[p]["AIAvoid"] = {}
    sell_after, move_after = int(st["SellAfter"]), int(st["MoveAfter"])
    look = max(sell_after, move_after, 1)
    sell = []
    for a in A.aircraft_of(p):
        if not isinstance(a["Route"], str) or a["Route"] == "":
            continue
        first = month_index(a["Purchased"]) + int(st["SettleMonths"]) if a.get("Purchased") else -10 ** 9
        k, lost = 0, []
        for m in range(mi - 1, max(first, mi - look) - 1, -1):
            dep, prof = month(m).get(a["Id"], (0.0, 0.0))
            if dep <= 0 or prof >= 0:
                break
            k += 1
            lost.append(prof)
        if k == 0:
            continue
        if _left_alone(p, a, md, k, lost[0]):
            continue
        rid = a["Route"]
        r = S.routes.get(rid)
        where = "route %s (%s)" % (rid, "-".join(r["Airports"])) if r else "route " + rid
        why = "the aircraft lost money in each of the last %d month%s it flew (last month %s%s)" % (
            k, "s" if k != 1 else "", fmt_money(lost[0]), ", connecting passengers counted" if conn else "")
        if sell_after and k >= sell_after:
            total = lost[0]
            for x in lost[1:sell_after]:
                total += x
            sell.append([total, a["Id"], why])
        elif move_after and k >= move_after:
            text = "take %s %s off %s; it is kept off that route's city pairs for the month" % (a["Type"], a["Id"], where)
            if md == "suggest":
                _propose_trim(p, a, "move", rid, text, why)
                continue
            if r:
                avoid[a["Id"]] = [AI.pair_key(*pr) for pr in A.route_leg_pairs(r)]
            res = A.unassign_route(p, a["Id"])
            did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
            POL.tell(p, "Policy: " + text + ".", did)
    short = st["SellWhenShort"] and S.players[p]["Cash"] < reserve(p)
    if not sell and short:
        losers = [[month(mi - 1).get(a["Id"], (0.0, 0.0))[1], a["Id"]] for a in A.aircraft_of(p) if not POL.kept_in_place(p, a)]
        losers = [x for x in losers if x[0] < 0]
        if losers:
            w = min(losers)
            sell.append([w[0], w[1], "cash %s is below the reserve of %s (sell_when_short=on): the aircraft that lost most "
                                     "last month (%s)" % (fmt_money(S.players[p]["Cash"]), fmt_money(reserve(p)), fmt_money(w[0]))])
    busy = POL._queued_aircraft(p)
    for _, aid, why in sorted(sell):
        if aid in S.aircraft and aid not in busy:
            a = S.aircraft[aid]
            text = "sell %s %s (about %s)" % (a["Type"], aid, fmt_money(D.aircraft_sale_value(aid)))
            if md == "suggest":
                _propose_trim(p, a, "sell", a["Route"], text, why)
                continue
            res = A.sell_aircraft(p, aid)
            did = POL.log_decision(p, "TrimLosers", md, aid, text, "queued" if res.startswith("Queued") else "not done: " + res, why)
            POL.tell(p, "Policy: " + text + ".", did)
    _unflag(p)
    _delete_empty(p, st, md)
    busy = POL._queued_aircraft(p)
    idle = [a for a in A.aircraft_of(p) if a["Status"] == "Idle" and a["Id"] not in busy]
    if not sell and short and S.players[p]["Cash"] < reserve(p) and idle:
        a = idle[0]
        text = "sell %s %s (about %s)" % (a["Type"], a["Id"], fmt_money(D.aircraft_sale_value(a["Id"])))
        why = "cash %s is below the reserve of %s (sell_when_short=on), no aircraft lost money last month: an idle aircraft" % (
            fmt_money(S.players[p]["Cash"]), fmt_money(reserve(p)))
        if md == "suggest":
            _propose_trim(p, a, "sell", a["Route"], text, why)
            return
        res = A.sell_aircraft(p, a["Id"])
        did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
        POL.tell(p, "Policy: " + text + ".", did)


def _left_alone(p, a, md, k, last):
    """build 58 (Richard 5 Nov): an aircraft the policy must leave where it is (POL.kept_in_place: on a route made by hand,
    or the last serving a city of the Serve order) is neither moved nor sold. A losing route made by hand is flagged
    instead (Routes page, and a message each month), so that the player decides. Gives True when the aircraft is left."""
    why = POL.kept_in_place(p, a)
    if not why:
        return False
    rid = a["Route"]
    r = S.routes[rid]
    text = "leave %s %s on route %s (%s), %d losing month%s in a row (last month %s)" % (
        a["Type"], a["Id"], rid, "-".join(r["Airports"]), k, "s" if k != 1 else "", fmt_money(last or 0.0))
    if r.get("KeepLast"):
        # to-do 533: a losing route whose last aircraft the Keep last switch keeps is flagged (was: any route made by hand)
        flag = r.get("PolicyLosing") or {}
        if flag.get("Day") != current_day():
            r["PolicyLosing"] = {"Months": k, "Last": round(last or 0.0, 2), "Day": current_day()}
            did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "nothing done", why)
            POL.tell(p, "Policy: route %s (%s), whose Keep last switch is on, has lost money %d month%s in a row (last month %s). "
                        "The policy keeps its last aircraft: change the route, untick Keep last, or delete it on the Routes "
                        "page." % (rid, "-".join(r["Airports"]), k, "s" if k != 1 else "", fmt_money(last or 0.0)), did)
    else:
        POL.log_decision(p, "TrimLosers", md, a["Id"], text, "nothing done", why)
    return True


def _unflag(p):
    """a route made by hand flagged as losing (_left_alone) on an earlier judging day, none of whose aircraft lost today,
    is no longer flagged"""
    for r in A.routes_of(p):
        if r.get("PolicyLosing") and r["PolicyLosing"]["Day"] != current_day():
            r.pop("PolicyLosing")


def _delete_empty(p, st, md):
    """build 58 (Richard 5 Nov): routes no aircraft flies or is on its way to are deleted, with either judge (build 47-57
    did it only with judge=aircraft): those the policy made with DeleteEmptyAutoCreatedRoutes, those made by hand with
    DeleteEmptyHandCreatedRoutes (both on by default since to-do 533; the second was off). A computer airline's routes are
    all the policy's. A route with Keep last on is never deleted (to-do 533)."""
    auto, hand = st.get("DeleteEmptyAutoCreatedRoutes"), st.get("DeleteEmptyHandCreatedRoutes")
    if md != "act" or not (auto or hand):
        return
    used = set([a["Route"] for a in A.aircraft_of(p)] + [a.get("NextRoute", "") for a in A.aircraft_of(p)] +
               [q["Args"]["Route"] for q in A.queued_actions(p, "AssignRoute")])
    for r in A.routes_of(p):
        if r["Id"] in used or r.get("KeepLast"):
            continue
        by_hand = POL.hand_made_q(p, r["Id"])
        if not (hand if by_hand else auto):
            continue
        res = A.delete_route(p, r["Id"])
        POL.log_decision(p, "TrimLosers", md, r["Id"], "delete route %s (%s)" % (r["Id"], "-".join(r["Airports"])),
                         "queued" if res.startswith("Queued") else "not done: " + res,
                         "no aircraft flies it or is on its way to it (%s=on)" % (
                             "delete_empty_hand_created_routes" if by_hand else "delete_empty_auto_created_routes"))


def _propose_trim(p, a, what, rid, text, why):
    key = "Trim|" + a["Id"]
    if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
        return
    did = POL.log_decision(p, "TrimLosers", "suggest", a["Id"], text, "proposed", why)
    POL._suggest(p, key, "TrimLosers", text[0].upper() + text[1:], {"Do": what, "Route": rid}, did)


def _trim(p, a, what, rid):
    if what == "sell":
        res = A.sell_aircraft(p, a["Id"])
        if res.startswith("Queued"):
            _trimmed(p).pop(a["Id"], None)
        return res
    res = A.unassign_route(p, a["Id"])
    if res.startswith("Queued"):
        r = S.routes.get(rid)
        if r:
            from . import ai as AI
            S.players[p].setdefault("AIAvoid", {})[a["Id"]] = [AI.pair_key(*pr) for pr in A.route_leg_pairs(r)]
        _trimmed(p)[a["Id"]] = {"Route": rid, "Day": current_day()}
    return res


def _sell_when_short(p, md, losers, busy):
    from .util import current_month_index, month_index
    sold_q = {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")}
    pick = None
    if losers:
        last, a = min([x for x in losers if x[1]["Id"] not in sold_q], key=lambda x: (x[0] or 0.0, x[1]["Id"]), default=(None, None))
        if a is not None:
            pick = (a, "the worst loser: %s last month on route %s" % (fmt_money(last or 0.0), a["Route"]))
    if pick is None:
        mi = current_month_index()
        idle = [a for a in POL.idle_aircraft(p) if a["Id"] not in busy and a["Id"] not in sold_q and month_index(a["Purchased"]) < mi]
        if idle:
            pick = (sorted(idle, key=lambda a: a["Id"])[0], "an idle aircraft")
    if pick is None:
        return
    a, which = pick
    text = "sell %s %s (about %s)" % (a["Type"], a["Id"], fmt_money(D.aircraft_sale_value(a["Id"])))
    why = "cash %s is below the reserve of %s (sell_when_short=on): %s" % (
        fmt_money(S.players[p]["Cash"] - A.committed_cash(p)), fmt_money(reserve(p)), which)
    if md == "suggest":
        key = "Trim|" + a["Id"]
        if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
            return
        did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "proposed", why)
        POL._suggest(p, key, "TrimLosers", text[0].upper() + text[1:], {"Do": "sell", "Route": a["Route"]}, did)
        return
    res = A.sell_aircraft(p, a["Id"])
    did = POL.log_decision(p, "TrimLosers", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
    if res.startswith("Queued"):
        POL.tell(p, "Policy: " + text + ".", did)


def _once(p, what, order, md, subject, text):
    """a 'nothing done' entry in the decision log, at most once a month per rule and reason"""
    k = "%s|%s" % (order, what)
    seen = S.players[p].setdefault("PolicyOnce", {})
    from .util import current_month_index
    if seen.get(k) == current_month_index():
        return
    seen[k] = current_month_index()
    POL.log_decision(p, order, md, subject, "order nothing", "nothing done", text)


# ---------- Replace with a newer type ----------
def _replacing(p):
    return S.players[p].setdefault("PolicyReplace", [])


def _failed(p):
    """build 60a (Richard 6 Nov 2026): aircraft whose replacement could not reach their route when it was delivered:
    {old aircraft: {"Route", "Type", "Day"}}. Replace orders no new one for them while they fly that route"""
    return S.players[p].setdefault("PolicyReplaceFailed", {})


def _failed_q(p, a):
    f = _failed(p).get(a["Id"])
    return bool(f) and f["Route"] == (a["Route"] or "")


class _Reach:
    """build 60a: can a new aircraft of type t, delivered at the home base, fly out to route rid (repositioning flights
    over the airline's usable airports, as on delivery)? One search per type"""
    def __init__(self, p):
        self.p = p
        self.trees = {}

    def __call__(self, t, rid):
        r = S.routes.get(rid)
        if not r:
            return True
        tree = self.trees.get(t)
        if tree is None:
            from . import routeplan as RPL
            tree = self.trees[t] = RPL.Tree(self.p, t, home_base(self.p))
        return tree.join(r["Airports"]) is not None


def _plans(p):
    """build 45 (to-do 99): routes being right-sized: {route: {"Type", "Keep", "Months"}}"""
    return S.players[p].setdefault("PolicyRightSize", {})


def _closing(p):
    """build 45 (to-do 99): aircraft traded in because their route is being closed: [{"Old", "Type", "Route", "Day", "Tag"}]"""
    return S.players[p].setdefault("PolicyClose", [])


def _route_kind(p, rid):
    """build 45: a route is short haul or long haul by the role of the aircraft flying it (most of them; a tie: long)"""
    roles = [D.aircraft_role(a["Type"]) for a in A.aircraft_of(p) if a["Route"] == rid]
    if not roles:
        return None
    return "short" if roles.count("short") > roles.count("long") else "long"


def _right_size(p, day, rid, n, t):
    """build 45 (to-do 99): how many aircraft of the bigger type t carry as many passengers on route rid as its n aircraft
    do now (never more than n)"""
    want = day.passengers(rid, n) - 0.5
    for k in range(1, n):
        if day.passengers(rid, k, t) >= want:
            return k
    return n


def _replace_candidates(p, st, day, claimed, sold):
    """(payback months, route, old aircraft, new type, extra profit per month, cost) for every aircraft Replace could
    replace now: per route the type that pays back soonest; with RightSize a route moving to a bigger type gets only
    the number of it that carries its passengers (the plan is kept until the route is done)"""
    yr = current_year()
    plans = _plans(p)
    pending = {}
    for e in _replacing(p):
        pending.setdefault(e["Route"], []).append(e)
    cands = []
    reach = _Reach(p)
    for r in A.routes_of(p):
        rid = r["Id"]
        if r["Type"] != "Periodic" or rid in S.players[p].get("PolicyFerries", []) or rid in S.players[p].get("PolicyRetire", []):
            continue
        # build 40: the route is judged with all its aircraft, those already being replaced included (build 39 left
        # them out, so each later replacement on a route was judged as if the earlier ones had not been ordered)
        flying = [a for a in A.aircraft_of(p) if a["Route"] == rid and a["Id"] not in sold]
        # build 60a: an aircraft whose replacement could not reach this route is not replaced again
        acs = [a for a in flying if a["Id"] not in claimed and not _failed_q(p, a)]
        if not acs:
            continue
        n = len(flying)
        legs = A.route_leg_pairs(r)
        plan = plans.get(rid)
        if plan:
            # build 45: a route being right-sized goes on to the number of the new type its plan keeps
            t = plan["Type"]
            if not reach(t, rid):
                continue
            olds = sorted([a for a in acs if D.aircraft_type(a["Type"])["Release"] < D.aircraft_type(t)["Release"]],
                          key=lambda a: (days_from_civil(a["Purchased"]), a["Id"]))
            have = sum(1 for a in flying if a["Type"] == t) + sum(1 for e in pending.get(rid, []) if e["Type"] == t)
            for old in olds[:max(0, plan["Keep"] - have)]:
                cands.append((plan["Months"], rid, old, t, plan.get("Extra", 0.0), D.aircraft_price(t) - D.aircraft_sale_value(old["Id"])))
            continue
        best = None
        weigh = D.policies_weigh_age()
        renew = D.renew_same_type()
        for t in D.available_types(yr):
            if any(distance(x, y) > D.aircraft_type(t)["Range"] for x, y in legs):
                continue
            if not reach(t, rid):
                # build 60a (Richard 6 Nov 2026): a new aircraft that cannot fly out from the home base to the route
                # would be delivered with no way there, and its old aircraft never sold
                continue
            # to-do 544: with Aircraft Aging weighed, an aircraft a year old or more may also be replaced by a new one of
            # its own type, for what the new one saves in crew and maintenance
            olds = [a for a in acs if (D.aircraft_type(a["Type"])["Release"] < D.aircraft_type(t)["Release"]
                                       or (renew and a["Type"] == t and (D.aircraft_age_years(a["Id"], current_date()) or 0) >= 1))
                    and not (st["SameRole"] and D.aircraft_role(a["Type"]) != D.aircraft_role(t))]
            if not olds:
                continue
            olds.sort(key=lambda a: (days_from_civil(a["Purchased"]), a["Id"]))
            k = n
            if st.get("RightSize", True) and len(olds) == n and not pending.get(rid) and \
                    D.seats_from_split(t, S.players[p]["DefaultSplit"])[1] > D.seats_from_split(olds[0]["Type"], S.players[p]["DefaultSplit"])[1]:
                k = _right_size(p, day, rid, n, t)
            if k < n:
                # the route with k of the new type against today's n; the price of k new ones less what all n old ones sell for
                gain = day.project(rid, k, t) - day.project(rid, n, olds[0]["Type"])
                cost = k * D.aircraft_price(t) - sum(D.aircraft_sale_value(a["Id"]) for a in olds)
                if weigh:
                    # to-do 544: k new aircraft's crew and maintenance against those of the n old ones, each of its age
                    fo = day.flying((rid, n, olds[0]["Type"])) / n
                    gain = gain + k * D.age_saving(t, yr, 0, day.flying((rid, k, t)) / k) - sum(_age_sav(a, yr, fo) for a in olds)
                extra = gain / k
            else:
                # the route's figures with every aircraft of the new type against every aircraft of the old one, shared out
                # per aircraft
                gain = day.project(rid, n, t) - day.project(rid, n, olds[0]["Type"])
                extra = gain / n
                cost = D.aircraft_price(t) - D.aircraft_sale_value(olds[0]["Id"])
                if weigh:
                    # to-do 544: per aircraft, plus what a new one saves in crew and maintenance against the oldest one
                    each = (gain / n, D.age_saving(t, yr, 0, day.flying((rid, n, t)) / n), day.flying((rid, n, olds[0]["Type"])) / n)
                    extra = each[0] + each[1] - _age_sav(olds[0], yr, each[2])
                    if extra <= 0:
                        continue
                    gain = extra
            if gain <= 0:
                continue
            months = max(0.0, cost / (gain if k < n else extra))
            if months <= st["PaybackMonths"] and (best is None or months < best[0]):
                best = (months, t, k, olds, extra, each if weigh and k >= n else None)
        if best is None:
            continue
        months, t, k, olds, extra, each = best
        if each:
            # to-do 544: each old aircraft by its own age: replaced when its own extra profit pays back its own cost
            for old in olds:
                ex = each[0] + each[1] - _age_sav(old, yr, each[2])
                c = D.aircraft_price(t) - D.aircraft_sale_value(old["Id"])
                if ex > 0 and max(0.0, c / ex) <= st["PaybackMonths"]:
                    cands.append((max(0.0, c / ex), rid, old, t, ex, c))
            continue
        # a right-sized route's plan is kept from its first order on
        pl = {"Type": t, "Keep": k, "From": n, "Months": months, "Extra": extra} if k < n else None
        for old in olds[:k] if pl else olds:
            c = (months, rid, old, t, extra, D.aircraft_price(t) - D.aircraft_sale_value(old["Id"]))
            cands.append(c + (pl,) if pl else c)
    return cands


def _age_sav(a, yr, fly):
    """to-do 544: D.age_saving for aircraft a, of its own type and age, whose flights cost fly per month at its type's
    hourly cost"""
    return D.age_saving(a["Type"], yr, D.aircraft_age_years(a["Id"], current_date()), fly)


def replace(p, day=None):
    md = POL.mode(p, "Replace")
    if current_date()[2] != 1:
        return day
    # build 52 (to-do 119): retiring at MaxAge works whatever Replace's mode (off acts too)
    day = replace_aged(p, day, "act" if md == "off" else md)
    if md == "off":
        return day
    st = POL.settings(p, "Replace")
    day = day or POL._Day(p)
    claimed = {e["Old"] for e in _replacing(p)} | {e["Old"] for e in _closing(p)} | handed(p)[1]
    sold = {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")}
    cands = _replace_candidates(p, st, day, claimed, sold)
    done = 0
    cands.sort(key=lambda x: (x[0], x[1], days_from_civil(x[2]["Purchased"]), x[2]["Id"]))
    short_cash = set()
    for c in cands:
        months, rid, old, t, extra, cost = c[:6]
        plan = c[6] if len(c) > 6 else None
        # build 46: max_aircraft_replaced_per_month=0 is no limit (the default: trade up as fast as possible)
        if st["MaxAircraftReplacedPerMonth"] and done >= st["MaxAircraftReplacedPerMonth"]:
            break
        if rid in short_cash:
            continue
        sub = old["Id"]
        # build 41/46: Mix: no type of a kind with share 0; a type of the other kind only while it stays within its share
        rn, ro = D.aircraft_role(t), D.aircraft_role(old["Type"])
        if rn in banned_roles(p) or (rn != ro and not swap_ok(p, rn)):
            # build 59 (item 19): logged once a month for each pair of types, not for each aircraft
            _once(p, "mix|%s|%s" % (old["Type"], t), "Replace", md, "%s by %s" % (old["Type"], t), "Mix: a %s %s cannot replace %s %s now (%s)" % (
                ROLE_WORDS[rn], t, ROLE_WORDS[ro], old["Type"], "Mix buys no %s (share 0)" % ROLE_WORDS[rn] if rn in banned_roles(p) else
                "%s would be above its share: %s" % (ROLE_WORDS[rn], mix_text(POL.role_counts(p), POL.settings(p, "Mix")))))
            continue
        if plan or rid in _plans(p):
            pl = plan or _plans(p)[rid]
            text = "replace %s %s on route %s with a new %s (%s): the route needs %d %s%s where it flies %d %s%s now, for as many " \
                   "passengers; about %s per month more a new aircraft, paid back in %.0f months" % (
                       old["Type"], old["Id"], rid, t, fmt_money(D.aircraft_price(t)), pl["Keep"], t, "s" if pl["Keep"] != 1 else "",
                       pl["From"], old["Type"], "s" if pl["From"] != 1 else "", fmt_money(pl["Extra"]), pl["Months"])
            reason = "RightSize: the prices of %d new aircraft less what all %d old ones sell for, paid back by the route's extra " \
                     "profit within %d months; the other %d old aircraft are sold once the new ones have arrived" % (
                         pl["Keep"], pl["From"], st["PaybackMonths"], pl["From"] - pl["Keep"])
        else:
            text = "replace %s %s on route %s with a new %s (%s; it earns about %s per month more and pays back in %.0f months)" % (
                old["Type"], old["Id"], rid, t, fmt_money(D.aircraft_price(t)), fmt_money(extra), months)
            reason = "price less the old aircraft's sale value, %s, paid back by the extra profit within %d months" % (fmt_money(cost), st["PaybackMonths"])
            if D.policies_weigh_age():
                reason += "; the extra profit counts the old aircraft's crew and maintenance at its age and a new one's"
        if POLR.spendable(p) < D.aircraft_price(t):
            _once(p, "cash|" + rid, "Replace", md, sub, "a new %s (%s) would take cash below the reserve of %s" % (t, fmt_money(D.aircraft_price(t)), fmt_money(reserve(p))))
            short_cash.add(rid)
            continue
        if md == "suggest":
            key = "Replace|" + old["Id"]
            if POL._skipped_q(p, key):
                continue
            did = POL.log_decision(p, "Replace", md, sub, text, "proposed", reason)
            POL._suggest(p, key, "Replace", text[0].upper() + text[1:], {"Old": old["Id"], "Type": t, "Route": rid}, did)
            done += 1
            continue
        res = order_replacement(p, old["Id"], t, rid)
        text, reason = hand_down_words(text, reason, res)
        did = POL.log_decision(p, "Replace", md, sub, text, "queued" if res.startswith("Queued") else "not done: " + res, reason)
        if res.startswith("Queued"):
            if plan and rid not in _plans(p):
                _plans(p)[rid] = {k: plan[k] for k in ("Type", "Keep", "From", "Months", "Extra")}
            POL.tell(p, "Policy: " + text + ".", did)
            done += 1
    if st.get("CloseRoutes") and md == "act":
        close_routes(p, st, day, (st["MaxAircraftReplacedPerMonth"] - done) if st["MaxAircraftReplacedPerMonth"] else 10 ** 9)
    return day


# ---------- build 45 (to-do 99): closing the weakest routes at the fleet limit ----------
def feed_values(p):
    """each route's connecting revenue per month, over the last three months (_month_feed: build 47, to-do 112, only seats
    the onward flights would otherwise not have sold)"""
    from .util import current_month_index
    mi = current_month_index()
    out = {}
    for m in range(mi - 3, mi):
        for rid, v in _month_feed(p, m).items():
            out[rid] = out.get(rid, 0.0) + v / 3.0
    return out


def _best_elsewhere(p, day, role=None):
    """(type, profit per month, where, spot) for one more aircraft of the type on sale that adds most, of the role when given"""
    best = None
    for t in D.available_types(current_year()):
        if (role and D.aircraft_role(t) != role) or D.aircraft_role(t) in banned_roles(p):
            continue
        g, where, spot = gain_somewhere(p, t, day)
        if g > -1e17 and (best is None or g > best[1]):
            best = (t, g, where, spot)
    return best


def close_routes(p, st, day, room):
    """at the fleet limit: routes being closed have their aircraft traded in for the newer type that adds most elsewhere
    (the new aircraft are routed by Route every idle aircraft, the old ones sold when they arrive), or, where no newer
    type does better any more, taken off the route to fly elsewhere; then, while the month's replacements allow, the
    weakest route whose aircraft a newer type would all replace is closed when a new aircraft elsewhere would pay back
    the change within PaybackMonths and enough routes of its kind stay"""
    md = "act"
    if room <= 0:
        return
    if not A.fleet_full_q(p):
        return
    retire = S.players[p].setdefault("PolicyRetire", [])
    gone = A._trade_ins(p) | {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")}
    closing = {e["Old"] for e in _closing(p)}

    def trade(rid, why):
        nonlocal room
        for a in sorted([a for a in A.aircraft_of(p) if a["Route"] == rid and a["Id"] not in gone and a["Id"] not in closing],
                        key=lambda a: a["Id"]):
            if room <= 0:
                return
            best = _best_elsewhere(p, day, D.aircraft_role(a["Type"]) if st["SameRole"] else None)
            if best is None:
                _once(p, "closenone|" + rid, "Replace", md, a["Id"], "no type on sale has a route it could fly")
                return
            t, g, where, spot = best
            if D.aircraft_type(t)["Release"] <= D.aircraft_type(a["Type"])["Release"]:
                # no newer type does better: the aircraft itself leaves the route, and Route every idle aircraft flies it
                # where it adds most
                res = A.unassign_route(p, a["Id"])
                text = "take %s %s off route %s (being closed): it is free for a better route (about %s per month on %s)" % (
                    a["Type"], a["Id"], rid, fmt_money(g), where)
                did = POL.log_decision(p, "Replace", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
                if res.startswith("Queued"):
                    closing.add(a["Id"])
                    POL.tell(p, "Policy: " + text + ".", did)
                    room -= 1
                    commit(day, spot)
                continue
            if POLR.spendable(p) < D.aircraft_price(t):
                _once(p, "closecash|" + rid, "Replace", md, a["Id"], "a new %s (%s) would take cash below the reserve of %s" % (t, fmt_money(D.aircraft_price(t)), fmt_money(reserve(p))))
                return
            tag = "Close|" + a["Id"]
            res = A.buy_aircraft(p, t, tag=tag, trade_in=a["Id"])
            text = "trade in %s %s of route %s (being closed) for a new %s (%s; about %s per month on %s)" % (
                a["Type"], a["Id"], rid, t, fmt_money(D.aircraft_price(t)), fmt_money(g), where)
            did = POL.log_decision(p, "Replace", md, a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
            if not res.startswith("Queued"):
                return
            _closing(p).append({"Old": a["Id"], "Type": t, "Route": rid, "Day": current_day(), "Tag": tag})
            closing.add(a["Id"])
            POL.tell(p, "Policy: " + text + ".", did)
            room -= 1
            commit(day, spot)

    # routes already being closed come first
    closed = S.players[p].setdefault("PolicyClosedRoutes", [])
    closed[:] = [rid for rid in closed if A.route_owned_q(p, rid)]
    for rid in list(closed):
        trade(rid, "the route is being closed")
    if room <= 0:
        return
    from .util import current_month_index, month_index
    mi = current_month_index()
    earn = _earnings(p)
    feed = feed_values(p)
    mins = {"short": st.get("MinShortRoutes", 0), "long": st.get("MinLongRoutes", 0)}
    claimed = {e["Old"] for e in _replacing(p)} | closing | gone
    counts = {"short": 0, "long": 0}
    routes = []
    for r in A.routes_of(p):
        rid = r["Id"]
        if r["Type"] != "Periodic" or rid in retire or rid in S.players[p].get("PolicyFerries", []):
            continue
        acs = [a for a in A.aircraft_of(p) if a["Route"] == rid]
        if not acs:
            continue
        kind = _route_kind(p, rid)
        counts[kind] += 1
        # a route is judged on three whole months: one opened since is not closed yet
        if any(a["Id"] in claimed for a in acs) or rid in _plans(p) or month_index(r.get("Created", [1900, 1, 1])) > mi - 4:
            continue
        value = (sum(earn.get(a["Id"], 0.0) for a in acs) + feed.get(rid, 0.0)) / len(acs)
        routes.append((value, rid, kind, acs))
    routes.sort(key=lambda x: (x[0], x[1]))
    for value, rid, kind, acs in routes:
        if room <= 0:
            break
        if counts[kind] - 1 < mins[kind]:
            _once(p, "closemin|" + kind, "Replace", md, rid, "no %s route is closed: %d left, the least you set is %d (min_%s_routes)" % (
                ROLE_WORDS[kind], counts[kind], mins[kind], kind))
            continue
        best = _best_elsewhere(p, day, kind if st["SameRole"] else None)
        if best is None:
            continue
        t, g, where, _ = best
        # only a route whose aircraft can all be traded in for a newer type is closed: moving aircraft of the newest
        # type from route to route frees no place in the fleet (the test game of build 45 moved DC-6s every month)
        if D.aircraft_type(t)["Release"] <= max(D.aircraft_type(a["Type"])["Release"] for a in acs):
            continue
        extra = g - value
        if extra <= 0:
            continue
        cost = D.aircraft_price(t) - sum(D.aircraft_sale_value(a["Id"]) for a in acs) / len(acs)
        months = max(0.0, cost / extra)
        if months > st["PaybackMonths"]:
            continue
        counts[kind] -= 1
        retire.append(rid)
        closed.append(rid)
        why = ("route %s earns about %s per month per aircraft (last 3 months, connecting passengers counted: %s per month); a new %s "
               "would earn about %s on %s, paying back its price less the old aircraft's sale value in %.0f months; %d %s "
               "routes stay (min_%s_routes=%d)" % (rid, fmt_money(value), fmt_money(feed.get(rid, 0.0)), t, fmt_money(g), where,
                                                    months, counts[kind], ROLE_WORDS[kind], kind, mins[kind]))
        did = POL.log_decision(p, "Replace", md, rid, "close route %s (%s): its %d aircraft are traded in" % (
            rid, "-".join(S.routes[rid]["Airports"]), len(acs)), "in force", why)
        POL.tell(p, "Policy: closing route %s; its aircraft are traded in for better routes." % rid, did)
        trade(rid, why)


def close_deliveries(p):
    """build 45 (to-do 99): a new aircraft ordered for a closing route has arrived: the old aircraft is sold (Route every
    idle aircraft routes the new one); the route is deleted once nothing flies it (tidy_retired)"""
    lst = _closing(p)
    if not lst:
        return
    keep = []
    for e in lst:
        old = S.aircraft.get(e["Old"])
        if old is None or old["Owner"] != p:
            continue
        new = next((a for a in A.aircraft_of(p) if a.get("Tag") == e["Tag"]), None)
        if new is None:
            if any(o.get("Tag") == e["Tag"] for o in A.orders_of(p)) or \
                    any(q["Args"].get("Tag") == e["Tag"] for q in A.queued_actions(p, "BuyAircraft")):
                keep.append(e)
            continue
        hd = hand_down_at_delivery(p, old["Id"])
        res = "Queued" if hd else A.sell_aircraft(p, old["Id"])
        text = "%s %s has arrived; %s %s of closing route %s is %s" % (new["Type"], new["Id"], old["Type"], old["Id"], e["Route"],
                                                                       hd or ("sold" if res.startswith("Queued") else "not sold: " + res))
        did = POL.log_decision(p, "Replace", "act", new["Id"], text, "queued" if res.startswith("Queued") else "not done",
                               "the trade-in ordered on %s" % date_string(civil_from_days(e["Day"])))
        POL.tell(p, "Policy: " + text + ".", did)
    S.players[p]["PolicyClose"] = keep


def right_size_tick(p):
    """build 45 (to-do 99): a right-sized route whose new aircraft have all arrived sells its other aircraft"""
    plans = _plans(p)
    if not plans:
        return
    for rid in list(plans):
        pl = plans[rid]
        if not A.route_owned_q(p, rid):
            del plans[rid]
            continue
        if any(e["Route"] == rid for e in _replacing(p)):
            continue
        acs = [a for a in A.aircraft_of(p) if a["Route"] == rid]
        new = [a for a in acs if a["Type"] == pl["Type"]]
        if len(new) < pl["Keep"]:
            if not any(D.aircraft_type(a["Type"])["Release"] < D.aircraft_type(pl["Type"])["Release"] for a in acs):
                del plans[rid]
            continue
        sold = {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")}
        olds = [a for a in acs if a["Type"] != pl["Type"] and a["Id"] not in sold]
        for a in olds:
            res = A.sell_aircraft(p, a["Id"])
            text = "route %s now flies %d %s%s, which carry its passengers: %s %s is %s" % (
                rid, len(new), pl["Type"], "s" if len(new) != 1 else "", a["Type"], a["Id"], "sold" if res.startswith("Queued") else "not sold: " + res)
            did = POL.log_decision(p, "Replace", "act", a["Id"], text, "queued" if res.startswith("Queued") else "not done",
                                   "RightSize: %d %s%s planned for the route's %d aircraft" % (pl["Keep"], pl["Type"], "s" if pl["Keep"] != 1 else "", pl["From"]))
            POL.tell(p, "Policy: " + text + ".", did)
        del plans[rid]


def order_replacement(p, old, t, rid, age=False):
    tag = "Replace|" + old
    hd = hand_down(p, "Replace", t, sell=old, route=rid)
    if hd:
        return hd
    res = A.buy_aircraft(p, t, tag=tag, trade_in=old)
    if res.startswith("Queued"):
        _replacing(p).append(dict({"Old": old, "Type": t, "Route": rid, "Day": current_day(), "Tag": tag}, **({"Age": True} if age else {})))
    return res


def aircraft_age(a):
    return whole_years_between(a["Purchased"], current_date())


def age_limit(typ, st):
    """build 54 (to-do 130, Richard): the age at which Replace orders a replacement: max_age=life is one year before the
    type's useful life ends (data.useful_life: the type's own, taxes on or off since build 54a, to-do 140)"""
    v = st.get("MaxAge", "life")
    return D.useful_life(typ) - 1 if v == "life" else int(v or 0)


def replace_aged(p, day, md):
    """build 52 (to-do 119, Richard): on the 1st, an aircraft MaxAge years old or more (29 by default; 0: never) gets a
    replacement on order, a trade-in allowed over the fleet limit: the type Replace would choose for its route, else the
    newest type of the same role that can fly the route, else the newest type that can. The old one keeps flying until
    the new one is delivered, then the new one takes its place and the old one is sold (replacements). When it is a
    year older and still waiting, the decision log notes it once; no message"""
    st = POL.settings(p, "Replace")
    life = st.get("MaxAge", "life") == "life"
    top = 0 if life else int(st.get("MaxAge") or 0)
    if not life and top <= 0:
        return day
    lst = _replacing(p)
    for e in lst:
        old = S.aircraft.get(e["Old"])
        if e.get("Age") and not e.get("Late") and old is not None and old["Owner"] == p and aircraft_age(old) > age_limit(old["Type"], st):
            e["Late"] = True
            POL.log_decision(p, "Replace", md, old["Id"], "%s %s keeps flying at %d years until its replacement arrives" % (
                old["Type"], old["Id"], aircraft_age(old)), "noted", "the new %s ordered on %s is not delivered yet" % (
                e["Type"], date_string(civil_from_days(e["Day"]))))
    claimed = {e["Old"] for e in lst} | {e["Old"] for e in _closing(p)} | {e["Old"] for e in _mixing(p)} | A._trade_ins(p)
    sold = {q["Args"]["Aircraft"] for q in A.queued_actions(p, "SellAircraft")}
    aged = sorted([a for a in A.aircraft_of(p) if aircraft_age(a) >= age_limit(a["Type"], st) and a["Id"] not in claimed and a["Id"] not in sold
                   and not _failed_q(p, a)],
                  key=lambda a: (days_from_civil(a["Purchased"]), a["Id"]))
    if not aged:
        return day
    day = day or POL._Day(p)
    picks = {}
    for c in _replace_candidates(p, st, day, claimed, sold):
        picks.setdefault(c[1], c[3])
    on_sale = sorted(D.available_types(current_year()), key=lambda t: (-D.aircraft_type(t)["Release"], t))
    reach = _Reach(p)
    for old in aged:
        rid = old["Route"] if old["Route"] and A.route_owned_q(p, old["Route"]) else ""
        legs = A.route_leg_pairs(S.routes[rid]) if rid else []
        fits = [t for t in on_sale if all(distance(x, y) <= D.aircraft_type(t)["Range"] for x, y in legs) and (not rid or reach(t, rid))]
        same = [t for t in fits if D.aircraft_role(t) == D.aircraft_role(old["Type"])]
        t = (picks.get(rid) if picks.get(rid) in fits else None) or (same or fits or [None])[0]
        where = "on route %s" % rid if rid else "(flies no route)"
        if t is None:
            _once(p, "age|" + old["Id"], "Replace", md, old["Id"], "%s %s is %d years old, but no type on sale can fly route %s, "
                  "or fly out to it from %s; it keeps flying" % (old["Type"], old["Id"], aircraft_age(old), rid, home_base(p)))
            continue
        how = "the type Replace would choose for the route" if picks.get(rid) == t else (
            "the newest %s type that can fly the route" % ROLE_WORDS[D.aircraft_role(t)] if t in same else "the newest type that can fly the route")
        text = "replace %s %s %s, %d years old, with a new %s (%s)" % (old["Type"], old["Id"], where, aircraft_age(old), t,
                                                                    fmt_money(D.aircraft_price(t)))
        lim = age_limit(old["Type"], st)
        reason = "max_age=%s: %ss are replaced at %d years; %s; the old one keeps flying until the new one arrives, then " \
                 "it is sold" % ("life" if life else top, old["Type"], lim, how)
        if POLR.spendable(p) < D.aircraft_price(t):
            _once(p, "agecash|" + old["Id"], "Replace", md, old["Id"], text + ": a new %s (%s) would take cash below the reserve "
                  "of %s" % (t, fmt_money(D.aircraft_price(t)), fmt_money(reserve(p))))
            continue
        if md == "suggest":
            key = "Replace|" + old["Id"]
            if POL._skipped_q(p, key) or [x for x in POL.suggestions(p) if x["Key"] == key]:
                continue
            did = POL.log_decision(p, "Replace", md, old["Id"], text, "proposed", reason)
            POL._suggest(p, key, "Replace", text[0].upper() + text[1:], {"Old": old["Id"], "Type": t, "Route": old["Route"], "Age": True}, did)
            continue
        res = order_replacement(p, old["Id"], t, rid, age=True)
        text, reason = hand_down_words(text, reason, res)
        did = POL.log_decision(p, "Replace", md, old["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, reason)
        if res.startswith("Queued"):
            POL.tell(p, "Policy: " + text + ".", did)
    return day


def order_hand_replacement(p, old, t, split=None, route=""):
    """build 52 (to-do 118, Richard): an order from the Fleet page that replaces one of the airline's aircraft. It may go
    over the fleet limit; on delivery the new aircraft takes the old one's route and the old one is sold (replacements).
    Build 75s (Richard 20 Nov 2026): route, when given, is the route the new aircraft joins instead (the old one's route
    or another); it is kept on the order, so the On order list shows it and can change it"""
    a = S.aircraft.get(old)
    if not a or a["Owner"] != p:
        return A.reject("choose one of your aircraft to replace")
    if old in A._trade_ins(p):
        return A.reject("%s is already being replaced by an aircraft on order" % old)
    if route:
        prob = A.order_route_problem(p, t, route)
        if prob:
            return A.reject(prob)
    tag = "Hand|" + old
    res = A.buy_aircraft(p, t, split, tag=tag, trade_in=old, route=route)
    if res.startswith("Queued"):
        _replacing(p).append({"Old": old, "Type": t, "Route": a["Route"], "Day": current_day(), "Tag": tag, "Hand": True})
        # buy_aircraft's own words for the route ("then it joins route ...") are replaced by the replacement's
        res = res.split(", then it joins route")[0]
        if route and route != a["Route"]:
            res += "; on delivery it joins route %s and takes the place of %s %s%s, which is then sold" % (
                A.route_text(p, route), a["Type"], old, " (on route " + a["Route"] + " now)" if a["Route"] else "")
        else:
            res += "; on delivery it takes the place of %s %s%s, which is then sold" % (
                a["Type"], old, " on route " + A.route_text(p, a["Route"]) if a["Route"] else "")
    return res


def hand_replacement_delivered(p, aid, tag, route=""):
    """build 75s (Richard 20 Nov 2026: replacements he ordered were delivered with no route, the clock stopped, and the
    route he then gave one by hand was not the old one's, so the old one was never sold): an aircraft delivered for a
    replacement ordered on the Fleet page takes the old one's place at once, on the route its order names (else the old
    one's route), and the old one is sold"""
    e = next((x for x in _replacing(p) if x.get("Tag") == tag), None)
    if e is None:
        # the old one was sold or lost meanwhile: an ordinary new aircraft
        if route:
            A._join_on_delivery(p, aid, route)
        return
    if route:
        e["Route"], e["Chosen"] = route, True
    replacements(p, only=tag)


def accept(p, s):
    plan = s["Plan"]
    if s["Order"] == "Spend":
        res = A.buy_aircraft(p, plan["Type"])
        if res.startswith("Queued"):
            note_purchase(p, plan["Type"])
        return res
    if s["Order"] == "Mix":
        a = S.aircraft.get(plan["Old"])
        if not a or a["Owner"] != p or plan["Old"] in A._trade_ins(p):
            return A.reject("the proposal is out of date: %s is no longer yours to trade in" % plan["Old"])
        return order_mix(p, plan["Old"], plan["Type"])
    if s["Order"] == "TrimLosers":
        a = S.aircraft.get(s["Key"].split("|", 1)[1])
        if not a or a["Owner"] != p or (plan["Route"] and a["Route"] != plan["Route"]):
            return A.reject("the proposal is out of date: the aircraft is no longer on route %s" % plan["Route"])
        return _trim(p, a, plan["Do"], plan["Route"])
    a = S.aircraft.get(plan["Old"])
    if not a or a["Owner"] != p or a["Route"] != plan["Route"]:
        return A.reject("the proposal is out of date: %s is no longer on route %s" % (plan["Old"], plan["Route"]))
    return order_replacement(p, plan["Old"], plan["Type"], plan["Route"], age=plan.get("Age", False))


def _not_placed(p, e, old, new, action, result, why, who):
    """build 60a (Richard 6 Nov 2026): a replacement delivered that cannot take its old aircraft's place. Until build 60
    the old one was kept and the new one went to other routes, one aircraft more each time (a fleet over the limit, since
    the order was allowed as a trade-in), and Replace ordered the same replacement again a year later. Now the old one
    is not replaced again while it flies that route, and if the fleet is over the limit it is sold anyway; the new one is
    free for other routes"""
    _failed(p)[e["Old"]] = {"Route": old["Route"] or "", "Type": e["Type"], "Day": current_day()}
    if A.fleet_count(p) > A.max_fleet(p):
        sold = A.sell_aircraft(p, e["Old"])
        why = (why + "; " if why else "") + "the fleet is over the limit of %d, so %s is sold anyway (%s); %s is free for " \
            "other routes" % (A.max_fleet(p), e["Old"], "queued" if sold.startswith("Queued") else "not sold: " + sold, new["Id"])
        did = POL.log_decision(p, who, "act", new["Id"], action, result, why)
        POL.tell(p, "Policy: %s %s could not take the place of %s %s (%s); %s %s." % (
            new["Type"], new["Id"], old["Type"], e["Old"], result if result != "not done" else "no way to its route",
            old["Type"] + " " + e["Old"], "is sold, as the fleet is over its limit" if sold.startswith("Queued") else "could not be sold: " + sold), did)
    else:
        POL.log_decision(p, who, "act", new["Id"], action, result,
                         (why + "; " if why else "") + "%s is kept and not replaced again while it flies this route; %s is free "
                         "for other routes" % (e["Old"], new["Id"]))


def replacements(p, only=None):
    """a new aircraft delivered for a replacement goes to the old one's route, and the old one is sold. Runs before
    Route every idle aircraft, so that order does not route it elsewhere. Works whatever the Replace order's mode now.
    Build 75s: only (a tag) settles that one replacement alone (at its delivery, hand_replacement_delivered); a route
    chosen on the order goes before the old one's; a new aircraft the player already put on a route keeps it"""
    f = S.players[p].get("PolicyReplaceFailed")
    if f:
        for k in [k for k in f if k not in S.aircraft or S.aircraft[k]["Owner"] != p]:
            del f[k]
    lst = _replacing(p)
    if not lst:
        return
    keep = []
    taken = set()
    for e in lst:
        if only is not None and e.get("Tag") != only:
            keep.append(e)
            continue
        old = S.aircraft.get(e["Old"])
        if old is None or old["Owner"] != p:
            # sold or lost in the meantime: the new aircraft is an ordinary new aircraft
            continue
        new = None
        tag = e.get("Tag")
        if e.get("Hand") and tag:
            # build 75s: the aircraft delivered for this order, put on a route by the player already (or its Assign
            # queued): it keeps that route, and the old one is sold
            placed = next((a for a in A.aircraft_of(p) if a.get("Tag") == tag and a["Id"] not in taken
                           and days_from_civil(a["Purchased"]) >= e["Day"] and (
                a["Route"] or any(q["Args"].get("Aircraft") == a["Id"] for q in A.queued_actions(p, "AssignRoute")))), None)
            if placed is not None:
                taken.add(placed["Id"])
                sold = A.sell_aircraft(p, e["Old"])
                text = "%s %s replaces %s %s on the route you gave it; %s" % (
                    placed["Type"], placed["Id"], old["Type"], e["Old"],
                    "the old one is sold" if sold.startswith("Queued") else "not sold: " + sold)
                POL.tell(p, text[0].upper() + text[1:] + ".", POL.log_decision(
                    p, "Fleet page", "act", placed["Id"], text, "queued", "your order on %s" % date_string(civil_from_days(e["Day"]))))
                continue
        for a in POL.idle_aircraft(p):
            # build 40: the aircraft delivered for this replacement carries its tag (saves from build 39 have none:
            # then any new aircraft of the type will do, as before)
            mine = a.get("Tag") == tag if tag else days_from_civil(a["Purchased"]) >= e["Day"]
            if a["Type"] == e["Type"] and a["Id"] not in taken and not a["Route"] and a["Location"] == home_base(p) and mine:
                new = a
                break
        if new is None:
            ordered = any(o["Type"] == e["Type"] and (not tag or o.get("Tag") == tag) for o in A.orders_of(p)) or \
                any(q["Args"]["Type"] == e["Type"] and (not tag or q["Args"].get("Tag") == tag) for q in A.queued_actions(p, "BuyAircraft"))
            if ordered:
                keep.append(e)
            continue
        taken.add(new["Id"])
        # build 40: the new aircraft goes where the old one flies now (Rebalance or Improve routes may have moved or
        # changed its route since the order); only if it flies no route does the route of the order count
        rid = old["Route"] if old["Route"] and A.route_owned_q(p, old["Route"]) else e["Route"]
        if e.get("Chosen") and A.route_owned_q(p, e["Route"]):
            rid = e["Route"]        # build 75s: the route chosen on the order
        who, why = ("Fleet page", "your order on %s" % date_string(civil_from_days(e["Day"]))) if e.get("Hand") else (
            "Replace", "the replacement ordered on %s" % date_string(civil_from_days(e["Day"])))
        if (e.get("Hand") or e.get("Age")) and not A.route_owned_q(p, rid):
            # build 52 (to-do 118): a hand trade-in of an aircraft that flies no route: the old one is sold, the new one waits
            taken.add(new["Id"])
            hd = hand_down_at_delivery(p, e["Old"])
            sold = "Queued" if hd else A.sell_aircraft(p, e["Old"])
            text = "%s %s replaces %s %s, which flies no route; %s" % (new["Type"], new["Id"], old["Type"], e["Old"],
                                                                     ("the old one is " + hd) if hd else
                                                                     "the old one is sold" if sold.startswith("Queued") else "not sold: " + sold)
            POL.tell(p, text[0].upper() + text[1:] + ".", POL.log_decision(p, who, "act", new["Id"], text, "queued", why))
            continue
        if not A.route_owned_q(p, rid):
            _not_placed(p, e, old, new, "send %s to %s's route" % (new["Id"], e["Old"]), "not done",
                        "%s flies no route now" % e["Old"], who)
            continue
        from . import routeplan as RP
        stops = S.routes[rid]["Airports"]
        j = RP.Tree(p, new["Type"], new["Location"]).join(stops)
        if j is None:
            _not_placed(p, e, old, new, "send %s to route %s" % (new["Id"], rid), "not done",
                        "no repositioning flight reaches the route", who)
            continue
        plan = {"Stops": stops, "Route": rid, "At": j[0], "Path": j[1], "FerryCost": j[2], "Gain": 0.0}
        res = POL.carry_out(p, new["Id"], plan)
        if res:
            _not_placed(p, e, old, new, "send %s to route %s" % (new["Id"], rid), "not done: " + res, "", who)
            continue
        hd = hand_down_at_delivery(p, e["Old"])
        sold = "Queued" if hd else A.sell_aircraft(p, e["Old"])
        text = "%s %s takes the place of %s %s on route %s; %s" % (new["Type"], new["Id"], old["Type"], e["Old"], rid,
                                                                  ("the old one is " + hd) if hd else
                                                                  "the old one is sold" if sold.startswith("Queued") else "not sold: " + sold)
        did = POL.log_decision(p, who, "act", new["Id"], text, "queued", why)
        POL.tell(p, ("" if e.get("Hand") else "Policy: ") + text + ".", did)
    S.players[p]["PolicyReplace"] = keep


# ---------- to-do 486 (Richard 28 Nov 2026): hand down ----------
HAND_DOWN_WHY = ("an aircraft of the type wanted is being traded in by another order, so it is kept and flies here instead, "
                 "and no new one is bought")


def hand_down_words(text, reason, res):
    """the decision log's words for an order answered by a hand-down (res starts "Queued: no new")"""
    if not res.startswith("Queued: no new"):
        return text, reason
    return text + "; instead, " + res[len("Queued: "):], reason + "; hand down: " + HAND_DOWN_WHY


def _hand_downs(p):
    return S.players[p].setdefault("PolicyHandDown", [])


def handed(p):
    """(aircraft handed down, which are kept when their replacements arrive; aircraft sold when they do)"""
    lst = S.players[p].get("PolicyHandDown") or []
    return {e["Donor"] for e in lst}, {e["Sell"] for e in lst if e.get("Sell")}


def _pending_tag(p, tag):
    return any(o.get("Tag") == tag for o in A.orders_of(p)) or \
        any(q["Args"].get("Tag") == tag for q in A.queued_actions(p, "BuyAircraft"))


def hand_down_donor(p, t, skip=()):
    """an aircraft of type t that a Replace (not by hand, not for its age), Mix or route-closing order is trading in, its
    new aircraft still on order, not handed down already, with HandDown.MinYearsLeft (5) or more years of its useful life
    left: the oldest such (it saves most: a new one's price less its sale value), as the entry of the order trading it
    in; else None"""
    c = S.config.get("HandDown") or {}
    if not c.get("On", True):
        return None
    left = float(c.get("MinYearsLeft", 5))
    donors, sells = handed(p)
    pend = [e for e in _replacing(p) if not e.get("Hand") and not e.get("Age")] + list(_mixing(p)) + list(_closing(p))
    best = None
    for e in pend:
        a = S.aircraft.get(e["Old"])
        if a is None or a["Owner"] != p or a["Type"] != t or a["Id"] in donors or a["Id"] in sells or a["Id"] in skip:
            continue
        if D.useful_life(t) - aircraft_age(a) < left or not e.get("Tag") or not _pending_tag(p, e["Tag"]):
            continue
        k = (days_from_civil(a["Purchased"]), a["Id"])
        if best is None or k < best[0]:
            best = (k, e)
    return best[1] if best else None


def hand_down(p, order, t, sell=None, route=""):
    """instead of buying a new t: an aircraft of type t another order is trading in (hand_down_donor) is kept, and when
    its new aircraft arrives it takes the place of sell (sold then), or is free for a route of its own (Spend). Gives the
    answer, starting "Queued: no new", or None when there is no such aircraft"""
    e = hand_down_donor(p, t, skip=(sell,) if sell else ())
    if e is None:
        return None
    d = S.aircraft[e["Old"]]
    _hand_downs(p).append({"Donor": d["Id"], "DonorTag": e["Tag"], "Sell": sell or "", "Route": route or "", "Order": order,
                           "Day": current_day(), "Type": t})
    saved = D.aircraft_price(t) - D.aircraft_sale_value(d["Id"])
    what = ("takes the place of %s %s, which is sold then" % (S.aircraft[sell]["Type"], sell) if order == "Replace" else
            "flies where it adds most, and %s %s is sold then" % (S.aircraft[sell]["Type"], sell) if sell else
            "flies where it adds most")
    return ("Queued: no new %s: %s %s, which a new %s replaces, is kept and, when that one arrives, %s (hand down; it "
            "saves about %s, a new %s's price less what %s would sell for)" % (
                t, t, d["Id"], e["Type"], what, fmt_money(saved), t, d["Id"]))


def hand_down_at_delivery(p, aid):
    """the new aircraft that replaces aid has arrived: when aid is handed down, it is kept and does what the new aircraft
    it stands for would have done: for Replace it goes to the route of the aircraft replaced (its route now, else the
    route of the order), which is sold; for Mix the aircraft traded in is sold and aid leaves its route, as for Spend,
    for Route every idle aircraft to place. Gives what happened in words ("is handed down: ..."),
    or None when aid is not handed down (or the aircraft it was for is gone): then it is sold as before"""
    lst = S.players[p].get("PolicyHandDown") or []
    e = next((x for x in lst if x["Donor"] == aid), None)
    if e is None:
        return None
    lst.remove(e)
    sell = S.aircraft.get(e["Sell"]) if e.get("Sell") else None
    if e.get("Sell") and (sell is None or sell["Owner"] != p):
        return None
    d = S.aircraft[aid]
    if sell is not None:
        # Replace: the route of the aircraft replaced, as a new one would go; Mix: none, as a Mix purchase goes where Route
        # every idle aircraft places it (mix_deliveries)
        rid = "" if e["Order"] == "Mix" else sell["Route"] if sell["Route"] and A.route_owned_q(p, sell["Route"]) else (
            e["Route"] if e.get("Route") and A.route_owned_q(p, e["Route"]) else "")
        res = A.sell_aircraft(p, sell["Id"])
        gone = "%s %s is sold" % (sell["Type"], sell["Id"]) if res.startswith("Queued") else "%s %s is not sold: %s" % (
            sell["Type"], sell["Id"], res)
    else:
        rid, gone = "", ""
    if rid and rid != d["Route"]:
        res = POL.assign_by_hand(p, aid, rid)
        where = "it joins route %s" % rid if res.startswith("Queued") else "it cannot join route %s (%s)" % (rid, res)
        if not res.startswith("Queued"):
            A.unassign_route(p, aid)
    elif rid:
        where = "it stays on route %s" % rid
    else:
        A.unassign_route(p, aid)
        where = "it leaves its route, free for another"
    text = "handed down (%s order of %s): %s%s" % (e["Order"], date_string(civil_from_days(e["Day"])), where,
                                                    ("; " + gone) if gone else "")
    return text


def tidy_hand_downs(p):
    """a hand-down whose aircraft is gone, or whose replacement is no longer coming (cancelled), is forgotten: the order
    that wanted the type decides afresh"""
    lst = S.players[p].get("PolicyHandDown")
    if not lst:
        return
    tags = {e.get("Tag") for e in _replacing(p) + _mixing(p) + _closing(p)}
    lst[:] = [e for e in lst if e["Donor"] in S.aircraft and S.aircraft[e["Donor"]]["Owner"] == p and e["DonorTag"] in tags]


# ---------- build 60 (Richard, 6 Nov 2026, answer to Q4): Rescue when cash is below zero ----------
def rescue(p):
    """Each day cash is below zero: cancel orders newest first (CancelOrders=newest_first), then sell the aircraft that lost
    most last month (Sell=most_losing; an idle aircraft that flew nothing counts as losing), queued for the end of the day,
    until the refunds and sale values cover the shortfall. Cancellations and sales already queued count as covering it.
    Suggest only logs the plan."""
    from .util import current_month_index
    md = POL.mode(p, "Rescue")
    cash = S.players[p]["Cash"]
    if md == "off" or cash >= 0:
        return
    st = POL.policy_of(p)["Orders"]["Rescue"]["Settings"]
    queued_orders = {q["Args"].get("Order") for q in A.queued_actions(p, "CancelOrder")}
    queued_sales = {q["Args"].get("Aircraft") for q in A.queued_actions(p, "SellAircraft")}
    covered = (sum(A.order_cancel_value(o) for o in queued_orders if o in S.orders) +
               sum(D.aircraft_sale_value(a) for a in queued_sales if a in S.aircraft))
    need = -cash
    if covered >= need:
        return
    steps = []
    if str(st.get("CancelOrders", "newest_first")).lower() == "newest_first":
        mine = [o for o in A.orders_of(p) if o["Id"] not in queued_orders]
        for o in sorted(mine, key=lambda o: (days_from_civil(o["Ordered"]) if o.get("Ordered") else 0, o["Id"]), reverse=True):
            if covered >= need:
                break
            v = A.order_cancel_value(o["Id"])
            steps.append(("cancel", o["Id"], "cancel order %s (%s, ordered %s) for a refund of about %s" % (
                o["Id"], o["Type"], date_string(o["Ordered"]) if o.get("Ordered") else "?", fmt_money(v))))
            covered += v
    if covered < need and str(st.get("Sell", "most_losing")).lower() == "most_losing":
        last = _month_aircraft(p, current_month_index() - 1, False)
        busy = POL._queued_aircraft(p) | queued_sales
        cand = []
        for a in A.aircraft_of(p):
            if a["Id"] in busy:
                continue
            dep, prof = last.get(a["Id"], (0.0, 0.0))
            cand.append((prof, a["Id"]))
        for prof, aid in sorted(cand):
            if covered >= need:
                break
            v = D.aircraft_sale_value(aid)
            a = S.aircraft[aid]
            steps.append(("sell", aid, "sell %s %s (about %s; last month %s)" % (a["Type"], aid, fmt_money(v), fmt_money(prof))))
            covered += v
    if not steps:
        _once(p, "rescue-nothing", "Rescue", md, "cash",
              "cash %s is below zero and nothing is left to cancel or sell" % fmt_money(cash))
        return
    why = "cash %s is below zero (three months below zero is bankruptcy)" % fmt_money(cash)
    for kind, x, text in steps:
        if md == "suggest":
            POL.log_decision(p, "Rescue", md, x, text, "proposed (suggest: not done)", why)
            continue
        res = A.cancel_order(p, x) if kind == "cancel" else A.sell_aircraft(p, x)
        did = POL.log_decision(p, "Rescue", md, x, text, "queued" if res.startswith("Queued") else "not done: " + res, why)
        if res.startswith("Queued"):
            POL.tell(p, "Policy: " + text + " (cash is below zero).", did)
