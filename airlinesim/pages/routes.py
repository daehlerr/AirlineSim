"""to-do 239: the Routes page's facts: create a route, Try a route, your routes, the Route outlook, one route's card
(fares, spacing, express, timetable), connecting tickets, optimization, market studies and layout studies"""
import copy
import math

from ..state import S
from .. import util as U
from .. import data as D
from .. import actions as A
from ..api import ref, iso, money, airport_ref, airline_ref, route_ref, route_facts, W
from .fleet import queue_facts

BUTTONS = ("create_route", "rename_route", "delete_route", "optimize_route", "optimize_all", "route_spacing", "route_keep_last",
           "route_express", "route_timetable", "set_prices", "set_conn_prices", "schedule", "market_study",
           "layout_studies", "outlook_type", "outlook_again", "cancel")


def _fares(xs):
    return {"first": money(xs[0]), "economy": money(xs[1]), "cargo": money(xs[2])}


def _charged(fares, ref_, cap):
    """to-do 280: for each class whose fare is over the regulated cap (cap x the reference fare), the fare charged; None
    for a class charged as set (and for every class with no cap)"""
    out = {}
    for k, name in enumerate(("first", "economy", "cargo")):
        v = fares.get(name)
        lim = cap * float(ref_[k]) if cap < math.inf else None
        out[name] = money(lim) if (lim is not None and v is not None and v > lim + 0.005) else None
    return out


def effect_facts(x, what):
    """build 73 (flow model F1): a network effect (flow.network_effect or flow.route_effect) as facts"""
    rt = x["Route"] or {"Profit": 0.0, "Revenue": 0.0, "Passengers": 0.0}
    al = x["Airline"]

    def fig(d):
        return {"profit_a_month": money(d["Profit"]), "revenue_a_month": money(d["Revenue"]), "passengers_a_month": d["Passengers"]}

    def moved(rs):
        return [{"route": route_ref(r["Route"]) if r["Route"] in S.routes else {"ref": "route", "id": r["Route"]},
                 "airline": airline_ref(r["Owner"]), "passengers_a_month": r["Passengers"], "profit_a_month": money(r["Profit"])}
                for r in rs]
    return {"what": what, "route_itself": fig(rt),
            "other_routes": {"profit_a_month": money(al["Profit"] - rt["Profit"]), "revenue_a_month": money(al["Revenue"] - rt["Revenue"]),
                             "passengers_a_month": al["Passengers"] - rt["Passengers"]},
            "airline": fig(al),
            "other_airlines": [dict(airline_ref(q), profit_a_month=money(v["Profit"])) for q, v in x["Change"].items()
                               if q != x.get("Owner") and abs(v["Profit"]) >= 1],
            "takes_most_from": moved(x["Losers"]), "gives_most_to": moved(x["Gainers"]),
            "more_travellers_flown": x["Flown"], "fewer_turned_away": -x["Turned"], "seconds": x["Seconds"]}


def flow_try_facts(p, tr, asked):
    """build 73: Try a route's network effect by the flow model, worked out only when asked (flow=1)"""
    from .. import ways as WY
    if not WY.shown("flow.estimates") or not tr.get("Best"):
        return None
    own = tr.get("Route") if tr.get("Route") in S.routes else None
    b0 = tr["Best"]
    out = {"asked": asked, "of": "route as it flies now" if own else "new route",
           "type": None if own else ref("type", b0["Type"]), "aircraft": None if own else b0["Aircraft"]}
    if asked:
        from .. import flow as FLOW
        try:
            if own:
                x = FLOW.route_effect(own)
                what = "route %s as it flies now" % own
            else:
                x = FLOW.network_effect(p, tr["Stops"], b0["Type"], b0["Aircraft"])
                what = "%d %s%s" % (b0["Aircraft"], b0["Type"], "s" if b0["Aircraft"] > 1 else "")
            x["Owner"] = p
            out["effect"] = effect_facts(x, what)
        except Exception as ex:          # an estimate must never stop the page
            out["error"] = str(ex)
    return out


def _fare_ref(f):
    """to-do 428: {"economy": dollars or None, "factor": multiple of the reference fare or None, "how": "reference", "seats"
    or "now"} of the fare an estimate used, or None"""
    if not f:
        return None
    return {"economy": None if f.get("Fare") is None else round(f["Fare"], 2), "factor": f.get("Factor"), "how": f.get("How")}


def try_facts(p, tried, flow=False):
    from .. import reports as RP
    from .. import pricing as PR
    if not tried:
        return None
    tr = RP.try_route(p, tried)
    if tr["Problems"]:
        return {"asked": tried, "problems": list(tr["Problems"])}
    out = {"asked": tried, "problems": [], "route": route_ref(tr["Route"]) if tr.get("Route") else None,
           "stops": [airport_ref(c) for c in tr["Stops"]], "connecting_counted": PR.connecting_in_estimates_q(),
           "rows": [{"type": ref("type", x["Type"]), "aircraft": x["Aircraft"], "profit_a_month": x["Profit per month"],
                     "with_1_aircraft": x["With 1 aircraft"], "revenue_a_month": x["Revenue per month"],
                     "passengers_a_month": x["Passengers per month"], "connecting_a_month": x["Connecting a month"],
                     "price_each": x["Price each"], "as_it_flies_now": bool(x.get("_now")),
                     # to-do 428: the economy fare (first leg) the estimate used, for the best count and for one aircraft
                     "fare": _fare_ref(x.get("Fare")), "fare_with_1": _fare_ref(x.get("Fare with 1"))} for x in tr["Rows"]]}
    for k in ("Longest", "LongestLeg", "Miles"):
        if k in tr:
            out[k[0].lower() + k[1:]] = tr[k]
    out["notes"] = list(tr.get("Notes") or [])
    if tr.get("Best"):
        b = tr["Best"]
        out["best"] = {"type": ref("type", b["Type"]), "aircraft": b["Aircraft"], "profit_a_month": b["Profit per month"]}
    out["flow"] = flow_try_facts(p, tr, flow)       # build 73
    return out


# build 88 (Richard 27 Nov 2026, his 1958 save: "the game engine took perhaps a minute to let me change from one page to
# another"): the Route outlook projects every route with many numbers of aircraft (7 seconds for his 21 routes), and it was
# worked out again at every visit. It is kept and shown again while the game is as it was (same day, routes, aircraft,
# orders, settings and type asked, and no button pressed since); anything else works it out again. With the flow model's
# estimate asked for, it is always worked out
OUTLOOK_KEPT = {}


def outlook_asked(q):
    """build 88: the Route outlook is asked for (outlook=1, or flow=1 for the flow model's figures); the tests set
    ASIM_OUTLOOK_ALWAYS=1 so every Routes page they draw has it"""
    import os
    return q.get("outlook") == "1" or q.get("flow") == "1" or os.environ.get("ASIM_OUTLOOK_ALWAYS") == "1"


def _outlook_key(p, q, w):
    from .. import ways as WY
    if q.get("flow") == "1":
        return None
    try:
        game = repr((S.routes, S.aircraft, S.orders, S.config, S.rights, S.queue, S.clock, S.counters,
                     sorted((k, v.get("Cash"), v.get("DefaultSplit"), v.get("ConnectionPrices"), v.get("OptimizeEvery"))
                            for k, v in S.players.items())))
    except Exception:
        return None
    return (id(S.data), U.current_day(), p, w.UI.get("outlook_type") or "yours", WY.label(), bool(w.UI.get("admin")),
            getattr(w, "PRESSED", [0])[0], hash(game), len(game))


def outlook_facts(p, rs, q, w):
    """the Route outlook of airline p (routes rs): kept while the game is as it was (build 88); after a change, the last one
    at once, marked, while the helper works out the new one beside the game (to-do 475)"""
    import os
    key = _outlook_key(p, q, w)
    kept = OUTLOOK_KEPT.get(p)
    if key is not None and kept is not None and kept[0] == key:
        return copy.deepcopy(kept[1])

    def keep(k, v, asof):
        if len(OUTLOOK_KEPT) > 8:
            OUTLOOK_KEPT.clear()
        OUTLOOK_KEPT[p] = (k, copy.deepcopy(v), list(asof))

    def sync():
        v = _outlook_work(p, rs, q, w)
        if key is not None:
            keep(key, v, U.current_date())
        return v
    # the flow model's figures (no key) are worked out here, and the tests may ask for the old way (ASIM_OUTLOOK_SYNC=1)
    if key is None or os.environ.get("ASIM_OUTLOOK_SYNC") == "1":
        return sync()
    v, done = _bg_facts("page", key, p, kept, sync)
    if done is not None:
        keep(key, done[0], done[1])
        return copy.deepcopy(done[0])
    return v


# to-do 475 (Richard 27 Nov 2026: "As long as the dashboard's route outlook does not interfere with or slow down the main
# game, please proceed"; and "When I click [Create] for a new route, the game is *working* for about 20 seconds before it
# comes back"): the Route outlook is worked out beside the game by a helper program at the lowest priority
# (outlookworker.py), from a copy of the game handed to it in memory, so neither the clock nor the page waits for it. The
# Dashboard's panel (/routes?only=outlook) asks for one a month; the Routes page asks for one whenever the game has changed
# and shows the last one, marked, until the new one is ready


def _bg_key(p, w):
    """the Dashboard panel's outlook: one per game month"""
    from .. import ways as WY
    game = (id(S.data), str((S.config or {}).get("StartDate")))
    return (game, U.current_month_index(), p, w.UI.get("outlook_type") or "yours", WY.label(), bool(w.UI.get("admin")))


def _same_game(k1, k2):
    return k1 is not None and k2 is not None and k1[0] == k2[0]


def _bg_facts(slot, key, p, last, sync=None):
    """the outlook for key from the helper if it is ready, else the last one (last: (key, facts, asof) or None) with
    {"bg": ...}; asks the helper for it when it is not asked for yet. With the helper failed, sync() works it out here"""
    from .. import outlookworker as OW
    r = OW.result(key)
    if r is not None:
        v = copy.deepcopy(r[0])
        v["bg"] = {"asof": iso(r[1]), "pending": False, "working_from": None, "error": None, "changed": False}
        return v, r
    err = OW.error(key)
    if err is None:
        try:
            OW.submit(slot, key, p, U.current_date())
        except Exception as e:          # the helper could not be asked: never stop the page
            err = "the helper program could not be started (%s)" % e
    if err is not None and sync is not None:
        return sync(), None
    if last is not None and not _same_game(last[0], key):
        last = None
    wf = OW.working(slot, key)
    bg = {"asof": iso(last[2]) if last else None, "pending": True, "working_from": iso(wf) if wf else None,
          "error": err, "changed": slot == "page"}
    if last is None:
        return {"bg": bg, "rows": None}, None
    v = copy.deepcopy(last[1])
    v["bg"] = bg
    return v, None


def background_outlook(p, rs, q, w):
    """to-do 475: the Route outlook for the Dashboard's panel: this month's once the helper has worked it out, else the
    last one (rows None when there is none yet), with {"bg": {"asof", "pending", "working_from", "error"}}"""
    from .. import outlookworker as OW
    v, _ = _bg_facts("panel", _bg_key(p, w), p, OW.latest("panel", p))
    return v


def _outlook_work(p, rs, q, w):
    from .. import reports as RP
    from .. import pricing as PR
    last = {x["Route"]: x["Profit"] for x in RP.route_summary_report(p, "LastMonth")}
    own = U.cfg("Aircraft", "MonthlyFixedCostFraction")
    on_sale = list(D.available_types(U.current_year()))
    # build 74h (to-do 322, Richard 13 Nov 2026: "estimates of a route's profitability should apply to the type of aircraft
    # the user is interested in"): by default a route with no aircraft is projected with the best of the airline's own
    # types (owned or on order), as the Best share column already gives it aircraft
    otype = asked = w.UI.get("outlook_type") or "yours"
    if otype not in ("best", "yours") and otype not in on_sale:
        otype = "yours"
    # to-do 416 (Richard 17 Nov 2026): with one type chosen, every column counts that type
    adv = PR.route_aircraft_advice(p, priced=True, only_type=otype if otype in on_sale else None)
    yours = sorted({a["Type"] for a in A.aircraft_of(p)} | {o["Type"] for o in A.orders_of(p)})
    rows = []
    # build 73 (flow model F1): the flow model's profit for each route, on request (one solve of the whole month)
    from .. import ways as WY
    fl, flow = None, None
    if WY.shown("flow.estimates"):
        flow = {"asked": q.get("flow") == "1"}
        if flow["asked"]:
            from .. import flow as FLOW
            try:
                fl = FLOW.estimate()
                flow.update({"month": iso(list(fl["ym"]) + [1])[:7], "days": fl["Days"], "seconds": fl["Seconds"]})
            except Exception as ex:
                flow["error"] = str(ex)
    for r in rs:
        acs_r = [a for a in A.aircraft_of(p) if a["Route"] == r["Id"]]
        comp = PR.competitor_aircraft(r["Id"])
        row = {"route": route_ref(r["Id"]), "aircraft_now": len(acs_r), "competitors_aircraft": comp,
               "total": len(acs_r) + comp, "once": r["Type"] == "Finite"}
        if fl is not None:
            fr = fl["Routes"].get(r["Id"])
            row["flow_profit"] = money(fr["Profit"]) if fr else None
        if r["Type"] == "Finite":
            rows.append(row)
            continue
        # to-do 262 (Richard 13 Nov 2026): a route with no aircraft keeps reference fares (the monthly optimization has no
        # seats to price), so the aircraft it is tried with is priced as Try a route prices it; a route with aircraft
        # also gets its profit at the fares Optimize prices would set today; every route gets the number of aircraft
        # with the greatest profit
        ctype = None
        if acs_r:
            row["projected_profit"] = money(PR.project_route(r["Id"])["Profit"])
            row["optimized_profit"] = money(PR.project_route_optimized(r["Id"])["Profit"])
            ctype = PR._route_seats_type(r)[0]
        elif otype in ("best", "yours"):
            bt, bv = PR.best_type_for_route(r["Id"], priced=True, among=yours if otype == "yours" else None)
            if otype == "yours" and not bt:
                # none of the airline's types can fly it: the best on sale, said so
                bt, bv = PR.best_type_for_route(r["Id"], priced=True)
                row["projected_not_yours"] = bool(bt)
            row["projected_profit"], row["projected_with"] = (money(bv), ref("type", bt)) if bt else (None, None)
            ctype = bt
        elif otype in PR.route_types(r) or (otype in yours and PR.can_fly_route(r, otype)):
            row["projected_profit"] = money(PR.project_route_priced(r["Id"], 1, otype)["Profit"])
            row["projected_with"] = ref("type", otype)
            ctype = otype
        else:
            row["projected_profit"], row["out_of_range"] = None, True
            lg = max(A.route_leg_pairs(r), key=lambda ab: U.distance(*ab))
            row["longest_leg"] = {"from": airport_ref(lg[0]), "to": airport_ref(lg[1]), "miles": round(U.distance(*lg))}
        other = adv[r["Id"]].get("Other type")
        if other:
            # to-do 416: flown by other types than the one chosen: nothing is counted for it
            row["best_count"] = None
            row["best_count_why"] = "the route is flown by %s, not %ss (Projected with %s, above the table)" % (
                " and ".join("%ss" % t for t in sorted({a["Type"] for a in acs_r})), otype, otype)
        elif ctype and PR.can_fly_route(r, ctype):
            # to-do 437 (Richard 22 Nov 2026): a type that can fly the route is counted whether or not it is on sale this
            # year; until then only types on sale were, and five B737-100s of a 1970 start (sold 1968-1969) on NYC-CHI
            # read "B737-100 cannot fly every leg"
            bn = PR.best_count_priced(r["Id"], ctype)
            row["best_count"] = {"aircraft": bn[0], "profit": money(bn[1]), "type": ref("type", ctype),
                                 "last_sale": None if ctype in D.available_types(U.current_year()) else D.last_sale_year(ctype)}
        else:
            row["best_count"] = None
            row["best_count_why"] = ("no type on sale can fly it" if not ctype else "%s cannot fly every leg" % ctype)
        bs, most = adv[r["Id"]]["Best share"], adv[r["Id"]]["Most aircraft"]
        row["advice_type"] = adv[r["Id"]]["Type"]
        # to-do 266 (Richard 13 Nov 2026): the type each row's figures count
        row["types_now"] = sorted({a["Type"] for a in acs_r})
        row["projected_type"] = ctype
        row["owned_of_type"] = adv[r["Id"]]["Owned of type"]
        row["next_gain"] = money(adv[r["Id"]]["Next gain"])
        row["add_gain"] = money(adv[r["Id"]]["Add gain"])
        row.update({"best_share": bs, "most_in_profit": most,
                    "other_type": bool(other),
                    "mark": None if other else "too_many" if len(acs_r) > most else "over_best_share" if len(acs_r) > bs else None,
                    "last_month_profit": money(last[r["Id"]] - sum(own * D.aircraft_price(a["Type"]) for a in acs_r))
                    if r["Id"] in last else None})
        rows.append(row)
    # build 75k (to-do 411, Richard 17 Nov 2026): for each type the airline owns, the route where one more aircraft of
    # it would add the most projected profit (only when it adds any, on a route not marked as having too many)
    for t in sorted({x.get("advice_type") for x in rows if x.get("advice_type")}):
        cand = [x for x in rows if not x["once"] and x.get("advice_type") == t and x.get("owned_of_type")
                and not x.get("mark") and x.get("add_gain") is not None and x["add_gain"] > 0]
        if cand:
            max(cand, key=lambda x: (x["add_gain"], x["route"]["id"]))["add_here"] = True
    return {"type": otype, "type_asked": asked, "types": ["yours", "best"] + on_sale, "your_types": yours, "rows": rows, "flow": flow,
                      "not_on_a_route": [{"aircraft": ref("aircraft", a["Id"]), "type": a["Type"],
                                          "location": airport_ref(a["Location"])}
                                         for a in A.aircraft_of(p) if not a["Route"]]}


def data_routes(q):
    from .. import reports as RP
    from .. import pricing as PR
    from .. import demand as DM
    w = W()
    p = w.ensure_player()
    eff = A.effective_airports(p)
    rs = A.routes_of(p)
    rid = q.get("route", "")
    held = A.held_airports(p)
    out = {"stops_usable": [airport_ref(c) for c in eff], "route_kinds": ["Periodic", "Finite"], "most_stops": 8,
           "try": try_facts(p, q.get("try", "").strip(), flow=q.get("flow") == "1"),
           "rights_not_usable_yet": [dict(airport_ref(c), usable_from=iso(A.rights_record(p, c)["Effective"]))
                                     for c in sorted(set(held) - set(eff))],
           # to-do 419: with the queue entry, so Your routes can list it with Cancel
           "routes_starting_end_of_today": [{"route": route_ref(r["Id"]), "name": r["Name"], "airports": list(r["Airports"]),
                                             "qid": r.get("Qid"),
                                             "aircraft": [{"id": a["Id"], "type": a["Type"]} for a in A.aircraft_of(p)
                                                          if a["Route"] == r["Id"]]}
                                            for r in RP.pending_routes(p)],
           "losing_by_hand": [{"route": route_ref(r["Id"]), "stops": list(r["Airports"]), "months": r["PolicyLosing"]["Months"],
                               "last_month": money(r["PolicyLosing"]["Last"])}
                              for r in rs if r.get("PolicyLosing") and U.current_day() - r["PolicyLosing"]["Day"] <= 40]}
    mine = []
    for r in rs:
        cl = RP.combined_legs(r)
        mine.append({"route": route_ref(r["Id"]), "name": r["Name"], "stops": list(r["Airports"]), "legs": len(cl),
                     "miles": round(sum(U.distance(*ds[0]) for _, ds in cl)), "repeat": r["Type"] == "Periodic",
                     "keep_last": bool(r.get("KeepLast")),
                     "aircraft": [ref("aircraft", a["Id"]) for a in A.aircraft_of(p) if a["Route"] == r["Id"]]})
    out["routes"] = mine
    if rs:
        # build 88 (Richard 27 Nov 2026: "please do NOT generate the Route outlook unless the player asks for it"): worked out
        # only when asked for (outlook=1, the Show the Route outlook button; or the flow model's figures, flow=1)
        out["outlook_asked"] = outlook_asked(q)
        if q.get("only") == "outlook" and q.get("win") != "1":
            # to-do 475: the Dashboard's Route outlook panel, worked out away from the clock once a month (the Combined
            # page's outlook window, win=1, follows every change, as the Routes page does)
            out["outlook_asked"] = True
            out["outlook"] = background_outlook(p, rs, q, w)
        else:
            out["outlook_asked"] = out["outlook_asked"] or q.get("only") == "outlook"
            out["outlook"] = outlook_facts(p, rs, q, w) if out["outlook_asked"] else None
    if rid in S.routes and S.routes[rid]["Owner"] == p:
        r = S.routes[rid]
        card = {"route": route_ref(rid), "stops": list(r["Airports"]), "repeat": r["Type"] == "Periodic"}
        card.update(route_facts(r))
        ty = next((a["Type"] for a in S.aircraft.values() if a["Route"] == rid), "DC-3")
        card["aircraft"] = sum(1 for a in S.aircraft.values() if a["Route"] == rid)
        card["cycle_days"], card["cycle_type"] = A.route_cycle_days(r, ty), ty
        card["express_possible"] = len(set(r["Airports"])) >= 3
        if r["Type"] == "Periodic":
            card["timetable"] = {"setting": A.timetable_setting(r), "natural_trips_a_week": A.natural_trips_a_week(r),
                                 "now": A.timetable_text(r), "loses_at_every_number": bool(r.get("TimetableLoss"))}
        cap = D.fare_cap_factor(U.current_year())
        card["fare_cap_factor"] = cap if cap < math.inf else None
        # to-do 280 (13 Nov 2026, naive-bot tests): the boxes show fares already queued for the end of today, so a second
        # Apply does not put back the first change; and a fare over the regulated cap says what will be charged
        qd = [x["Args"] for x in A.queued_actions(p, "SetPrices") if x["Args"].get("Route") == rid]
        card["fares_queued"] = bool(qd)
        for L, leg in enumerate(card["legs"]):
            if qd and L < len(qd[-1]["Prices"]):
                leg["fares"] = _fares(qd[-1]["Prices"][L])
            ref_ = DM.reference_fares(leg["from"]["id"], leg["to"]["id"])
            leg["reference_fares"] = _fares(ref_)
            leg["charged"] = _charged(leg["fares"], ref_, cap)
        for t in card["through_fares"]:
            t["key"] = A.through_key(t["from"]["id"], t["to"]["id"])
            if qd and t["key"] in qd[-1].get("Through", {}):
                t["fares"] = _fares(qd[-1]["Through"][t["key"]])
            ref_ = DM.reference_fares(t["from"]["id"], t["to"]["id"])
            t["reference_fares"] = _fares(ref_)
            t["charged"] = _charged(t["fares"], ref_, cap)
        if q.get("compare") == "1":
            card["price_comparison"] = PR.price_comparison(rid)
        # build 73 (flow model F1): what the route adds to the airline as a whole, on request (routeflow=1)
        from .. import ways as WY
        if WY.shown("flow.estimates") and r["Type"] == "Periodic":
            ne = {"asked": q.get("routeflow") == "1"}
            if ne["asked"]:
                from .. import flow as FLOW
                try:
                    x = FLOW.route_effect(rid)
                    x["Owner"] = p
                    ne["effect"] = effect_facts(x, "route %s as it flies now" % rid)
                except Exception as ex:
                    ne["error"] = str(ex)
            card["network_effect"] = ne
        out["card"] = card
    out["connecting_tickets"] = [{"from": airport_ref(x["From"]), "to": airport_ref(x["To"]), "via": x["Via"],
                                  "miles": x["Miles"], "hours_over_nonstop": x["ExtraHours"], "fares": _fares(x["Prices"]),
                                  "reference_fares": _fares(x["ReferenceFares"]), "key": x["From"] + "|" + x["To"]}
                                 for x in A.connecting_tickets(p)]
    out["deletable"] = [route_ref(r["Id"]) for r in rs if not any(a["Route"] == r["Id"] for a in S.aircraft.values())]
    out["optimize_every_months"] = S.players[p]["OptimizeEvery"]
    out["queue"] = queue_facts(p)
    out["market_study"] = market_study_facts(p)
    return out, BUTTONS


def market_study_facts(p):
    """the Market study panel: the pair last asked, what each kind costs and how far off it may be, the airline's studies
    (newest first), and the automatic cabin layout studies (on or off, and the last one)"""
    from .. import market as MK
    return {"pair": W().UI.get("study_pair", ""),
            "kinds": {k: {"cost": money(MK.cost(k)), "error": MK.error(k)} for k in ("quick", "detailed")},
            "studies": MK.studies(p),
            "layout_studies": {"on": bool(MK.layout_studies_on(p)), "last": S.players[p].get("LayoutStudy")}}

