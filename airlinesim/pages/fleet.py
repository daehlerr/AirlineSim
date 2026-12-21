"""to-do 239: the Fleet page's facts: types on sale (with each order's warnings), the fleet, orders, today's queue"""
from ..state import S
from .. import util as U
from .. import data as D
from .. import actions as A
from .. import market as MK
from ..api import ref, iso, iso_month, money, airport_ref, route_ref, aircraft_facts, W

BUTTONS = ("buy_aircraft", "default_split", "cancel_order", "assign_route", "unassign", "refit", "sell_aircraft", "cancel",
           "keepwin", "order_route", "assign_all_idle", "buy_used")


def used_facts(p, free):
    """build 89 (to-do 472): the used aircraft the bank offers (None when the rule is off)"""
    from .. import usedmarket as UM
    if not UM.on_q():
        return None
    asked = {q["Args"].get("Used") for q in A.queued_actions(p, "BuyUsed")}
    out = []
    for x in UM.offers():
        life = D.useful_life(x["Type"])
        age = UM.age_years(x)
        out.append({"id": x["Id"], "type": ref("type", x["Type"]), "price": money(x["Price"]),
                    "new_price": money(D.aircraft_price(x["Type"])) if D.aircraft_available_q(x["Type"], U.current_year()) else None,
                    "age_years": age, "life_left_years": max(0, life - age), "built": iso(x["Purchased"]),
                    "layout": list(x["Split"]), "seats": list(x["Seats"]), "seller": UM.seller_text(x),
                    "seized": x.get("How") == "seized", "offered_until": iso_month(x["Until"] - 1),
                    "asked_today": x["Id"] in asked,
                    "short": None if free >= x["Price"] else "Not enough cash: %s needed, %s available." % (
                        U.fmt_money(x["Price"]), U.fmt_money(max(0.0, free)))})
    return {"offers": out, "months": UM.months()}


def idle_advice(p):
    """{aircraft id: suggestion} for airline p's aircraft without a route, in the Fleet page's order. Build 74g (naive-bot
    bot K): each idle aircraft's advice counts the aircraft queued to join a route today and those advised before it, so
    three idle DC-3s are not all told "+$45,480 per month" for the same route (reports.idle_plan, which Assign all idle
    aircraft follows too). To-do 331: the Route cell's list of routes starts at the one recommended here"""
    from .. import reports as RP
    from .. import advice as ADV
    w = W()
    idle_ids = {a["Id"] for a in w.no_route_aircraft(p)}
    if not ADV.shown():
        # to-do 332 (Richard 13 Nov 2026): with Route advice off the game does not search a place for an idle aircraft
        own = U.cfg("Aircraft", "MonthlyFixedCostFraction")
        return {a["Id"]: {"Kind": "off", "Route": None, "Pair": None, "Profit": None, "Tried": 0,
                          "Ownership": own * D.aircraft_price(a["Type"])} for a in A.aircraft_of(p) if a["Id"] in idle_ids}
    return {a["Id"]: b for a, b in RP.idle_plan(p, sorted([a for a in A.aircraft_of(p) if a["Id"] in idle_ids],
                                                         key=lambda a: a["Id"]))}


def data_fleet(q):
    w = W()
    p = w.ensure_player()
    yr = U.current_year()
    acs = sorted(A.aircraft_of(p), key=lambda a: a["Id"])
    base = A.projected_airline_month(p)
    free = A.cash_available(p)
    queued_today = {}
    for x in A.queued_actions(p, "BuyAircraft"):
        queued_today[x["Args"]["Type"]] = queued_today.get(x["Args"]["Type"], 0) + 1
    # to-do 284 (13 Nov 2026, naive-bot tests): name only what is really held back (no income tax with taxes off)
    held_parts = (["the orders queued today"] if A.committed_cash(p) > 0 else []) + (["the income tax kept back"] if A.tax_held_text(p) else [])
    held = bool(held_parts)
    types = []
    for t in D.available_types(yr):
        ty = D.aircraft_type(t)
        price = D.aircraft_price(t)
        dm = A.estimated_delivery_month(t)
        short = ("Not enough cash for %s %s: %s needed, %s %s." % (
            "another" if t in queued_today else "a", t, U.fmt_money(price), U.fmt_money(max(0.0, free)),
            ("left after " + " and ".join(held_parts)) if held else "available")) if free < price else ""
        types.append({"type": ref("type", t), "price": money(price), "range": ty["Range"], "units": ty["Capacity"],
                      "speed": ty["Speed"], "delivery": iso_month(dm), "delivery_months": dm - U.current_month_index(),
                      "queued_today": queued_today.get(t, 0), "short": short or None,
                      "warn": (None if short else (A.order_warning(p, t, base) or None))})
    busy = A._trade_ins(p)
    olds = sorted([a for a in acs if a["Id"] not in busy], key=lambda a: (U.days_from_civil(a["Purchased"]), a["Id"]))
    fleet = []
    # to-do 307 (Richard 13 Nov 2026, from the naive-bot tests): aircraft without a route come first, each with the best
    # place for it today (Reports, idle_route_suggestion), or the plain word that no route would earn a profit
    idle_ids = {a["Id"] for a in w.no_route_aircraft(p)}
    advice = idle_advice(p)
    for a in sorted(acs, key=lambda a: (a["Id"] not in idle_ids, a["Id"])):
        x = {"aircraft": ref("aircraft", a["Id"]), "type": ref("type", a["Type"]),
             "route": route_ref(a["Route"]) if a["Route"] else None, "idle": None}
        x.update(aircraft_facts(a))
        if a["Id"] in idle_ids:
            b = advice[a["Id"]]
            x["idle"] = {"best_kind": b["Kind"], "best_route": route_ref(b["Route"]) if b["Route"] else None,
                         "best_pair": b["Pair"], "best_profit": money(b["Profit"]) if b["Profit"] is not None else None,
                         "profitable": b["Profit"] is not None and b["Profit"] > 0, "ownership": money(b["Ownership"]),
                         "options_valued": b["Tried"], "range": D.aircraft_type(a["Type"])["Range"],
                         # landing rights bought and not usable yet: the place may come when they are
                         "rights_waiting": [{"airport": airport_ref(r["Airport"]), "usable": iso(r["Effective"])}
                                            for r in sorted(A.rights_of(p), key=lambda r: U.days_from_civil(r["Effective"]))
                                            if not A.rights_effective_q(p, r["Airport"])]}
        fleet.append(x)

    def replaces(o):
        old = o.get("TradeIn")
        if not old:
            return None
        return {"aircraft": ref("aircraft", old), "still_owned": A.owns_aircraft_q(p, old),
                "type": S.aircraft[old]["Type"] if old in S.aircraft else None}
    orders = sorted(A.orders_of(p), key=lambda o: o["Delivery"])
    n_new = sum(1 for o in orders if not (o.get("TradeIn") and A.owns_aircraft_q(p, o["TradeIn"])))
    out = {"home": airport_ref(U.home_base(p)), "last_type": A.remembered_choice(p, "LastType"),
           # build 75d (UI check, 15 Nov 2026): the route on delivery of the last order is kept for the next one
           "last_order_route": A.remembered_choice(p, "LastOrderRoute"),
           "default_split": list(S.players[p]["DefaultSplit"]),
           "types_on_sale": types,
           "used": used_facts(p, free),      # build 89 (to-do 472)
           "trade_in_choices": [{"aircraft": ref("aircraft", a["Id"]), "type": a["Type"],
                                 "age_years": U.whole_years_between(a["Purchased"], U.current_date()),
                                 "route": route_ref(a["Route"]) if a["Route"] else None} for a in olds],
           "fleet_count": A.fleet_count(p), "fleet_limit": A.max_fleet(p) if A.max_fleet(p) < 10 ** 9 else None,
           "fleet_full": A.fleet_full_q(p),
           # to-do 244: the invitation to the half-yearly cabin layout studies (off by default), or null
           "layout_invite": MK.layout_invite(p) if not w.WY.refusal("layout_studies") else None,
           "fleet": fleet,
           "idle_count": sum(1 for x in fleet if x["idle"]),
           "orders": [{"order": ref("order", o["Id"]), "type": ref("type", o["Type"]), "replaces": replaces(o),
                       "paid": money(o["Price"]), "ordered": iso(o["Ordered"]), "delivery": iso_month(o["Delivery"]),
                       "refund_if_cancelled": money(A.order_cancel_value(o["Id"])),
                       # build 74h (to-do 327): the route it joins on delivery, or null
                       "route_on_delivery": {"id": o["Route"], "label": A.route_text(p, o["Route"])} if o.get("Route") else None,
                       # build 74t (to-do 377): another airline began flying a pair of that route since it was given, or null
                       "rival_note": o.get("RivalNote") if o.get("Route") else None}
                      for o in orders],
           # build 74h (to-do 327): the routes an order can be given to join on delivery (made, or queued today)
           "route_choices": [{"id": r["Id"], "label": A.route_text(p, r["Id"])} for r in sorted(
               [r for r in A.routes_of(p) if not r.get("Reposition")] +
               [dict(q["Args"], Id=q["Args"]["Route"]) for q in A.queued_actions(p, "CreateRoute") if not q["Args"].get("Reposition")],
               key=lambda r: r["Id"])],
           "fleet_after_orders": len(acs) + n_new,
           "queue": queue_facts(p),
           "keep_windows": bool(w.UI.get("keepwin", True))}
    return out, BUTTONS


def queue_facts(p):
    """the day's queue: what this airline asked for today, done at the end of the day (every page shows it)"""
    return [{"qid": x["Id"], "action": x["Action"], "args": {k: v for k, v in x["Args"].items() if k not in ("Draft", "Backup")},
             "in_todays_draft": bool(x["Args"].get("Draft")),
             # build 74r (to-do 370): bought at the airline's turn only if its pick is full by then
             "second_choice": bool(x["Args"].get("Backup"))} for x in S.queue if x["Player"] == p]
