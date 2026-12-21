"""to-do 239: the details windows' facts: one aircraft (with the routes it may join), one route's legs and demand, a
traced flight, a traveller, the list of travellers, the aircraft traced on their own"""
from ..state import S
from .. import util as U
from .. import data as D
from .. import actions as A
from ..api import ref, ref_if, iso, money, airport_ref, airline_ref, route_ref, aircraft_facts, W

AIRCRAFT_BUTTONS = ("assign_route", "unassign", "refit", "sell_aircraft")


def data_aircraft_details(q):
    from .. import reports as RP
    from .. import policy as POL
    from .. import routeplan as RPL
    w = W()
    p = w.ensure_player()
    aid = q.get("aircraft", "")
    a = S.aircraft.get(aid)
    if not a or a["Owner"] != p:
        return {"aircraft": {"id": aid}, "yours": False, "airline": airline_ref(p)}, ()
    rng = D.aircraft_type(a["Type"])["Range"]
    rts = [(r, False) for r in A.routes_of(p) if r["Id"] not in S.players[p].get("PolicyFerries", [])]
    rts += [(r, True) for r in RP.pending_routes(p)]
    tree = RPL.Tree(p, a["Type"], A.aircraft_at(a))
    may = []
    for r, pending in rts:
        if any(U.distance(*pr) > rng for pr in A.route_leg_pairs(r)):
            continue
        fx = POL.hand_ferry(p, a, r["Airports"], tree)
        if fx is None:
            may.append({"route": route_ref(r["Id"]) if not pending else {"id": r["Id"], "name": r["Name"]},
                        "label": A.route_choice_label(r["Id"]) if not pending else U.route_tag(r["Id"]),
                        "starts_end_of_today": pending, "repositioning_first": None})
        elif fx:
            may.append({"route": route_ref(r["Id"]) if not pending else {"id": r["Id"], "name": r["Name"]},
                        "label": A.route_choice_label(r["Id"]) if not pending else U.route_tag(r["Id"]),
                        "starts_end_of_today": pending, "repositioning_first": {"stops": list(fx[2]), "cost": fx[1]}})
    last = A.remembered_choice(p, "LastRoute")
    out = {"aircraft": ref("aircraft", aid), "yours": True, "type": ref("type", a["Type"]),
           "route": route_ref(a["Route"]) if a["Route"] else None, "range": rng,
           "routes_it_may_join": may, "last_route": last if last in [m["route"]["id"] for m in may] else None,
           "default_split": list(S.players[p]["DefaultSplit"]),
           "route_label": A.route_choice_label(a["Route"]) if a["Route"] else None}
    out.update(aircraft_facts(a))
    out["sale_value"] = D.aircraft_sale_value(aid)            # unrounded: the window writes it as the game does
    out["sale_when"] = A.sale_when_text(aid)                  # build 74s (to-do 373): when a sale asked for now is made
    out["performance"] = aircraft_performance(p, a)
    return out, AIRCRAFT_BUTTONS


def aircraft_performance(p, a):
    """to-do 422 (Richard 19 Nov 2026: "I also need to see performance details of the aircraft, so I can learn how to use
    them"): the type's figures as the game uses them (range, speed, capacity, role, price, life, delivery wait) and its
    costs at this year's prices (a flying hour, a departure, ownership per month, handling a passenger; two sample legs),
    and the aircraft's own results last month and over the last 12 months (None for a period it did not fly in)"""
    from .. import reports as RP
    t = D.aircraft_type(a["Type"])
    yr = U.current_year()
    hr, dep = D.hourly_cost(a["Type"], yr), D.departure_cost(a["Type"], yr)
    own = U.cfg("Aircraft", "MonthlyFixedCostFraction") * D.aircraft_price(a["Type"])
    seats = list(a["Seats"])
    nseats = seats[0] + seats[1]

    def leg(miles):
        blk = D.block_hours(a["Type"], miles)
        cost = blk * hr + dep
        return {"miles": miles, "block_hours": round(blk, 2), "cost": money(cost),
                "cost_per_seat": round(cost / nseats, 2) if nseats else None,
                "legs_a_day": round(D.legs_per_day(blk), 2)}
    legs = [leg(m) for m in sorted({min(500, t["Range"]), t["Range"]})]

    def results(period):
        rows = RP.stat_rows(period, lambda k: k["Player"] == p and k["Aircraft"] == a["Id"])
        if not rows:
            return None
        s = RP.vector_summary(RP.sum_vectors(rows))
        return {"departures": s["Departures"], "passengers": s["Passengers"], "load_factor": round(s["LoadFactor"], 4),
                "revenue": round(s["Revenue"], 2), "cost": round(s["Cost"], 2), "profit": round(s["Profit"], 2),
                "miles": round(s["Miles"]), "hours": round(s["Hours"], 1)}
    age = U.whole_years_between(a["Purchased"], U.current_date())
    life = D.useful_life(a["Type"])
    return {"role": t.get("Role"), "range": t["Range"], "speed": t["Speed"], "capacity_units": t["Capacity"],
            "first_seat_units": 2, "price_new_now": round(D.aircraft_price(a["Type"]), 2),
            "on_sale_from": t["Release"], "on_sale_until": t.get("LastSale"), "lead_months": D.lead_months(a["Type"]),
            "useful_life": life, "life_left_years": max(0, life - age),
            "hourly_cost": round(hr, 2), "departure_cost": round(dep, 2), "ownership_a_month": round(own, 2),
            "handling_per_passenger": round(D.variable_costs(yr)[1], 2), "turnaround_hours": U.cfg("Aircraft", "TurnaroundHours"),
            "sample_legs": legs, "last_month": results("LastMonth"), "last_12_months": results("Last12Months")}


def data_route_details(q):
    from .. import reports as RP
    w = W()
    p = w.ensure_player()
    rid = q.get("route", "")
    period = q.get("period", "LastMonth")
    acs = RP.route_aircraft(p, rid)
    for x in acs:
        x["aircraft"] = ref("aircraft", x["Id"])
    return {"route": route_ref(rid) if rid in S.routes else {"id": rid}, "exists": rid in S.routes, "period": period,
            "aircraft_now": acs,
            "legs": [x for x in RP.route_report(p, period) if x["Route"] == rid],
            "fares": fare_facts(S.routes[rid]) if rid in S.routes else [],
            "demand_by_trip": [x for x in RP.demand_report(p, period) if x.get("Route") == rid]}, ()


def fare_facts(r):
    """each leg of route r with its fares now, one [first, economy, cargo] per direction (out, back), and its through
    tickets (passengers who stay on board at the stops in between)"""
    from .. import reports as RP
    pairs = A.route_leg_pairs(r)
    out = [{"leg": pairs.index(ds[0]) + 1, "name": name, "miles": U.distance(*ds[0]),
            "fares": [list(r["Prices"][pairs.index(d)]) for d in ds]} for name, ds in RP.combined_legs(r)]
    for tk in A.route_through_markets(r):
        out.append({"leg": "through", "name": tk[0] + "-" + tk[1], "miles": U.distance(tk[0], tk[1]),
                    "fares": [list(A.through_price(r, tk[0], tk[1]))]})
    return out


def data_trace(q):
    from .. import tracking as T
    r = T.state()["Traces"].get(q.get("id", ""))
    if r is None:
        return {"trace": q.get("id", ""), "kept": False, "keep_days": T.KEEP_DAYS}, ()
    return {"trace": q.get("id", ""), "kept": True, "aircraft": ref_if("aircraft", r["Aircraft"]), "type": r["Type"],
            "airline": airline_ref(r["Owner"]), "route": ref_if("route", r["Route"]) if r.get("Route") else None,
            "from": airport_ref(r["From"]), "to": airport_ref(r["To"]), "departs": U.time_string(r["Time"]),
            "arrives": U.time_string(r["Arrive"]), "rows": r["Rows"], "loads": r.get("Loads"), "seats": r.get("Seats"),
            "revenue": r.get("Revenue"), "cost": r.get("Cost"),
            "afterwards": [{"time": U.time_string(e["Time"]), "text": e["Text"]} for e in sorted(r["Events"], key=lambda e: e["Time"])]}, ()


def data_person(q):
    from .. import tracking as T
    v = T.state()["People"].get(q.get("id", ""))
    if v is None:
        return {"person": q.get("id", ""), "kept": False}, ()
    return {"person": q.get("id", ""), "kept": True, "name": v["Name"], "status": T.status_label(v),
            "from": airport_ref(v["Orig"]), "to": airport_ref(v["Dest"]), "class": T.CLASS_NAMES[v["Class"]],
            "flew_on": T.flew_text(v) if v.get("Flew") else None,
            "events": [{"time": U.time_string(e["Time"]), "text": e["Text"]} for e in v["Events"]]}, ()


def data_travellers(q):
    from .. import tracking as T
    return {"travellers": [{"person": x["Id"], "started": iso(U.civil_from_days(x["Day"])), "name": x["Name"],
                            "from": x["Orig"], "to": x["Dest"], "flew_on": T.flew_text(x), "class": T.CLASS_NAMES[x["Class"]],
                            "status": T.status_label(x)} for x in T.travellers()]}, ()


def data_track_aircraft(q):
    from .. import tracking as T
    w = W()
    p = w.ensure_player()
    st = T.tracking_settings()
    return {"aircraft": [{"aircraft": ref("aircraft", a["Id"]), "type": a["Type"],
                          "route": route_ref(a["Route"]) if a["Route"] else None,
                          "traced": bool(st["Flights"] and a["Id"] in st["Aircraft"]),
                          "route_traced": bool(st["Flights"] and a["Route"] in st["Routes"])}
                         for a in sorted(A.aircraft_of(p), key=lambda a: a["Id"])]}, ("track_aircraft",)
