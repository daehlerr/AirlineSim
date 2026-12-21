"""to-do 239: the Reports page's facts: the report chosen (Statement, Airlines, Routes, Aircraft, History, Ledger, Routes
considered, Other Airlines) for the period or month chosen. Rows are the reports' own (reports.py): numbers stay numbers."""
from ..state import S
from .. import util as U
from .. import actions as A
from ..api import iso, money, airport_ref, airline_ref, route_ref, ref, W

BUTTONS = ()
PERIODS = [("ThisMonth", "This month"), ("LastMonth", "Last month"), ("Last12Months", "Last 12 months"), ("All", "Whole game")]


def data_reports(q):
    from .. import reports as RP
    from .. import simulation as SIM
    w = W()
    p = w.ensure_player()
    rep = q.get("report", "Statement")
    if rep not in dict(w.REPORT_LIST):
        rep = "Statement"
    period = q.get("period", "LastMonth") if q.get("period", "LastMonth") in dict(PERIODS) else "LastMonth"
    out = {"report": rep, "reports": [{"report": k, "title": t, "tip": _report_tip(k) or None} for k, t in w.REPORT_LIST],
           "period": period, "periods": [{"period": k, "title": t} for k, t in PERIODS],
           "months": [{"month": m, "date": iso(U.month_from_index(m))} for m in RP.completed_months()],
           "month_time": SIM.month_time_text()}
    if rep == "Statement":
        m = q.get("month", "")
        out["month"] = int(m) if m.isdigit() else None
        out["statement"] = RP.monthly_statement(p, out["month"])
    elif rep == "Airlines":
        out["rows"] = RP.airline_report(period, viewer=p)          # to-do 518: rivals' rows show what they fly
        out["net_worth"] = RP.net_worth_report(viewer=p)          # to-do 360
    elif rep == "Routes":
        rows = RP.route_summary_report(p, period)
        for r in rows:
            r["route"] = route_ref(r["Route"]) if r["Route"] in S.routes else None
        out["rows"] = rows
    elif rep == "Aircraft":
        rows = RP.aircraft_report(p, period, include_gone=True)
        mine = {a["Id"] for a in A.aircraft_of(p)}
        for r in rows:
            r["aircraft"] = ref("aircraft", r["Aircraft"]) if r["Aircraft"] in S.aircraft else None
            r["still_owned"] = r["Aircraft"] in mine
            r["route"] = route_ref(r["Route"]) if r.get("Route") in S.routes else None
        out["rows"] = rows
    elif rep == "History":
        out["rows"] = [{k: h[k] for k in ("Date", "Cash", "NetWorth", "Fleet", "Routes", "Airports", "Revenue", "Cost",
                                          "Profit", "LoadFactor")} for h in RP.history_report(p)]
        # the chart: every airline's net worth, month by month
        out["net_worth"] = net_worth_series()
    elif rep == "Ledger":
        out["rows"] = [{k: v for k, v in x.items() if k not in ("Day", "Player")} for x in RP.ledger_report(p, 100)]
    elif rep == "Considered":
        # worked out only when asked (Work them out): it takes a few seconds
        from .. import advice as ADV
        # to-do 332: with Route advice off the game does not search the pairs for the player
        # build 75k (to-do 414, Richard): Best new routes for one type when asked (type=DC-3), else every type
        out["study_types"] = RP.study_types(p)
        out["best_type"] = q.get("type") if q.get("type") in out["study_types"] else None
        # to-do 438 (Richard 22 Nov 2026): a type the airline can neither order now nor owns, with its warning
        out["study_type_warnings"] = {t: w for t in out["study_types"] for w in [RP.study_type_warning(p, t)] if w}
        out["best_new_routes"] = RP.best_new_routes(p, only_type=out["best_type"]) if q.get("best") == "1" and ADV.shown() else None
        from .. import market as MK
        # to-do 417 (Richard 18 Nov 2026): every route study bought, newest first; study=N shows that one (else the latest)
        studies = MK.route_studies(p)
        out["route_studies"] = [{"number": x["No"], "bought": iso(x["Date"]), "type": x.get("Type"), "routes": len(x["Rows"]),
                                 "cost": money(x["Cost"])} for x in reversed(studies)]
        asked = next((x for x in studies if str(x["No"]) == q.get("study", "")), None)
        rs = asked or (studies[-1] if studies and not ADV.shown() else None)
        if rs is not None:
            # with Route advice off, the route study the airline bought (market.route_study), with its date; a study chosen
            # from the list in either case
            out["best_new_routes"] = rs["Rows"]
            out["best_type"] = rs.get("Type")
        out["route_study"] = {"bought": iso(rs["Date"]) if rs else None, "cost": money(rs["Cost"]) if rs else None,
                              "price": money(MK.cost("detailed")), "number": rs["No"] if rs else None}
        if out["best_new_routes"] is not None:
            # build 75g (Richard 15 Nov 2026): no pair the airline flies now (a study bought earlier keeps its rows)
            out["best_new_routes"], left = RP.drop_flown_rows(p, out["best_new_routes"])
            out["best_left_out"] = [{"pair": x[0], "route": {"id": x[2], "name": x[1]}} for x in left]
        out["considered_this_month"] = RP.considered_this_month(p)
        out["try"] = __import__("airlinesim.pages.routes", fromlist=["x"]).try_facts(p, q.get("try", "").strip(),
                                                                                     flow=q.get("flow") == "1")
        # to-do 272 (Richard 13 Nov 2026): a route tried while the table is shown is set against it
        t = out["try"]
        out["tried_vs_best"] = (RP.tried_against_best(p, [c["id"] for c in t["stops"]], out["best_new_routes"])
                                if t and not t["problems"] and out["best_new_routes"] is not None else None)
    elif rep == "OtherAirlines":
        out["other_airlines"] = other_airlines(p)
    elif rep == "FlowModel":
        # build 73 (flow model F1, Analytical Tool): worked out only when asked (go=1): a few seconds
        out["flow_model"] = flow_model(q.get("go") == "1")
    elif rep == "FlowTraces":
        out["flow_traces"] = flow_traces(q)
    return out, BUTTONS


def net_worth_series():
    """every airline's net worth, month by month (the History report's chart)"""
    from .. import reports as RP
    w = W()
    return [{"airline": airline_ref(x), "symbol": w.symbol_of(x),
             "points": [{"date": h["Date"], "net_worth": h["NetWorth"]} for h in RP.history_report(x)]}
            for x in U.player_ids() if S.players[x]["Type"] in ("Human", "Computer")]


def other_airlines(p):
    """the travellers who chose Other Airlines in the airline's markets last month (as the page's table)"""
    from .. import otherair as OAM
    from .. import pricing as PR
    if not OAM.on_q():
        return {"on": False}
    mi = U.current_month_index() - 1
    oa = OAM.month_rows(mi)
    mine = {}
    for k, v in (S.economy.get("Demand") or {}).get(str(mi), {}).items():
        owner, _, frm, dest, kind = k.split("|")
        if owner == p and not kind.startswith("C:"):
            mine[frm + "|" + dest] = mine.get(frm + "|" + dest, 0.0) + v[3] + v[4]
    rows = []
    for key in sorted(mine):
        frm, dest = key.split("|")
        o = OAM.offer(frm, dest, PR.pair_offers(frm, dest, other_airlines=False))
        got = oa.get(key, [0.0, 0.0, 0.0])
        theirs = got[0] + got[1]
        rows.append({"from": airport_ref(frm), "to": airport_ref(dest), "your_travellers": round(mine[key]),
                     "other_airlines_travellers": round(theirs),
                     "other_airlines_share": theirs / (theirs + mine[key]) if theirs + mine[key] > 0 else None,
                     "other_airlines_seats_a_month": round(o[2][0] + o[2][1]) if o else 0})
    rows.sort(key=lambda r: (-r["other_airlines_travellers"], r["from"]["id"], r["to"]["id"]))
    return {"on": True, "month": iso(U.month_from_index(mi)), "strength": OAM.strength(), "freeze_year": int(OAM.freeze_year()),
            "response": str(OAM.settings().get("Response", "market")), "rows": rows, "years": other_airlines_years()}


def other_airlines_years():
    """build 76 (to-do 445, Richard 23 Nov 2026: "Please include what you can about Other Airlines in reports, and label them
    as estimates"): year by year, Other Airlines' totals (otherair.close_month; its seats, revenue and cost are estimates)
    beside the airlines in the game. A year's figures are those of its months played so far"""
    from .. import otherair as OAM
    years = {}
    for mi, t in OAM.history_rows():
        y = U.month_from_index(mi)[0]
        a = years.setdefault(y, {"months": 0, "oa": dict.fromkeys(("Passengers", "PassengerMiles", "Seats", "SeatMiles",
                                                                   "Revenue", "Cost"), 0.0),
                                 "game": dict.fromkeys(("Passengers", "Revenue", "Cost", "Seats"), 0.0)})
        a["months"] += 1
        for k in a["oa"]:
            a["oa"][k] += t.get(k, 0.0)
        for p in U.player_ids():
            v = U.pad_stat(S.stats.get(str(mi), {}).get(p + "|*|*|*|*", [0.0] * U.STAT_LENGTH))
            a["game"]["Passengers"] += v[4] + v[5]
            a["game"]["Seats"] += v[1] + v[2]
            a["game"]["Revenue"] += v[7] + v[8] + v[9]
            a["game"]["Cost"] += v[10]
    out = []
    for y in sorted(years):
        o, g = years[y]["oa"], years[y]["game"]
        both = o["Passengers"] + g["Passengers"]
        out.append({"year": y, "months": years[y]["months"],
                    "oa_passengers": round(o["Passengers"]), "oa_passenger_miles": round(o["PassengerMiles"]),
                    "oa_load_factor": o["PassengerMiles"] / o["SeatMiles"] if o["SeatMiles"] > 0 else None,
                    "oa_average_fare": money(o["Revenue"] / o["Passengers"]) if o["Passengers"] > 0 else None,
                    "oa_cents_per_mile": 100.0 * o["Revenue"] / o["PassengerMiles"] if o["PassengerMiles"] > 0 else None,
                    "oa_revenue": money(o["Revenue"]), "oa_cost": money(o["Cost"]), "oa_profit": money(o["Revenue"] - o["Cost"]),
                    "oa_margin": (o["Revenue"] - o["Cost"]) / o["Revenue"] if o["Revenue"] > 0 else None,
                    "game_passengers": round(g["Passengers"]),
                    "game_load_factor": g["Passengers"] / g["Seats"] if g["Seats"] > 0 else None,
                    "game_margin": (g["Revenue"] - g["Cost"]) / g["Revenue"] if g["Revenue"] > 0 else None,
                    "oa_share": o["Passengers"] / both if both > 0 else None})
    return out


def flow_traces(q):
    """build 74 (flow model F2): traveller tracing in Flow mode, from the last period the flow model settled"""
    from ..flow import mode as FM, trace as TRC
    out = {"flow_mode": FM.on_q(), "ready": TRC.ready_q()}
    if not out["ready"]:
        return out
    L = TRC.src()
    out["period"] = {"from": iso(L["From"]), "days": L["Days"], "departures": L.get("Departures", 0)}
    if L is not FM.LAST and FM.LAST.get("From"):
        # to-do 425: the last period was shorter than a week, so the last full week is traced
        out["period"]["latest"] = {"from": iso(FM.LAST["From"]), "days": FM.LAST["Days"]}
    code = (q.get("from") or "").strip().upper()
    if code:
        out["from"] = {"airport": code, "rows": [dict(r, to=airport_ref(r["To"]), airline=airline_ref(r["Airline"]))
                                                 for r in TRC.sums_from(code)]}
    rid, leg = (q.get("route") or "").strip(), q.get("leg")
    if rid and rid in S.routes:
        L0 = max(0, int(leg) - 1) if (leg or "").isdigit() else 0
        out["leg"] = {"route": route_ref(rid), "leg": L0 + 1, "rows": TRC.sums_on_leg(rid, L0),
                      # to-do 423: every airport on the way, so the Map link can show them all
                      "stops": list(dict.fromkeys(k for r in TRC.paths_on_leg(rid, L0)[:60] for k in r["Stops"]))}
    if q.get("sample"):
        try:
            n = max(1, min(200, int(q.get("sample"))))
        except ValueError:
            n = 20
        seed = int(q.get("seed") or 1) if (q.get("seed") or "1").isdigit() else 1
        out["sample"] = {"n": n, "seed": seed, "origin": code or None,
                         "travellers": [dict(t, hops=[dict(h, departs=TRC.when_text(h["Departs"]), arrives=TRC.when_text(h["Arrives"]))
                                                      for h in t["Hops"]]) for t in TRC.sample(n, seed, code or None)]}
    return out


def flow_model(asked):
    """build 73: last month solved by the flow model on today's network, against what the simulator flew"""
    if not asked:
        return {"asked": False}
    from .. import flow as FLOW
    try:
        r = FLOW.against_last_month()
    except Exception as ex:
        return {"asked": True, "error": str(ex)}
    return {"asked": True, "month": iso(list(r["ym"]) + [1])[:7], "seat_values": r["SeatValues"], "seconds": r["Seconds"],
            "airlines": [dict(airline_ref(x["Airline"]), **{k.lower(): {"flow_model": x[k][0], "simulator": x[k][1]}
                                                               for k in ("Passengers", "Cargo", "Revenue", "Costs")})
                         for x in r["Airlines"]],
            "legs_compared": r["Legs"], "leg_load_r_squared": r["LegR2"], "leg_mean_error": r["LegError"],
            "seats": {"flow_model": r["Seats"][0], "simulator": r["Seats"][1]},
            "trips_by_kind": {k: v for k, v in sorted(r["Kinds"].items())}}


def _report_tip(k):
    """build 74h (to-do 323): the report's tip as the way to play words it"""
    from ..views.reports import report_tip
    return report_tip(k)
