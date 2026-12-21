"""flow/money.py -- build 73 (flow-model phase F1): the month's flow turned into money, route by route and airline by
airline, with the game's own fares and costs.

  revenue    each path's travellers x the fare charged; handling (data.variable_costs) is a cost per passenger; fares
             above the regulated cap are charged at the cap, as the game does (simulation.settle_round)
  routes     a nonstop or through ticket's revenue goes to its route; a connecting ticket's is split between the routes
             it rides by the miles flown on each (the game's ConnectingOwnShare rule)
  costs      from the month's schedule (flow.network.schedule): each departure's block hours x the type's hourly cost,
             plus its departure fee; ownership 0.5% of the aircraft's price a month (Aircraft.MonthlyFixedCostFraction),
             as in pricing._project_core
"""
from ..state import S
from .. import data as D
from ..util import cfg
from ..xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

CLASS_NAMES = ("First", "Economy", "Cargo")


def _blank(rid):
    r = S.routes[rid]
    return {"Route": rid, "Owner": r["Owner"], "Revenue": 0.0, "Handling": 0.0, "Flying": 0.0, "Fees": 0.0, "Ownership": 0.0, "Mail": 0.0,
            "Profit": 0.0, "Passengers": [0.0, 0.0, 0.0], "Departures": 0, "Aircraft": 0, "LegLoad": {}, "LegSeats": {}}


def tally(nw, nets, sols):
    """nets, sols: per class c (0, 1, 2) the flow problem and its solution (None to leave a class out). Returns
    {"Routes": {rid: {...}}, "Airlines": {p: {...}}, "Carried": [per class], "Turned": [per class],
     "OtherAirlines": [per class]}"""
    yr = nw["ym"][0]
    vc = D.variable_costs(yr)
    legs = nw["legs"]
    out = {rid: _blank(rid) for rid in {g["Route"] for g in legs}}
    carried, turned, oa = [0.0] * 3, [0.0] * 3, [0.0] * 3
    for c, (net, sol) in enumerate(zip(nets, sols)):
        if net is None or sol is None:
            continue
        nl = net.nlegs
        for P, x in zip(net.P, sol["X"]):
            if x <= 0:
                continue
            if P["Kind"] == "OA":
                oa[c] += x
                continue
            carried[c] += x
            rev, hand = P["Fare"] * x, vc[c] * x
            if P["Kind"] in ("", "T"):
                o = out[P["Route"]]
                o["Revenue"] += rev
                o["Handling"] += hand
                o["Passengers"][c] += x
                continue
            ls = [l for l, _ in P["First"]] + [l for l, _ in P["Later"]]
            mi = [legs[l]["Miles"] for l in ls]
            tot = float(sum(mi)) or 1.0
            for l, m in zip(ls, mi):
                o = out[legs[l]["Route"]]
                o["Revenue"] += rev * m / tot
                o["Handling"] += hand * m / tot
                o["Passengers"][c] += x * m / tot
        turned[c] = sum(sol["Turned"])
        for l in range(nl):
            g = legs[l]
            o = out[g["Route"]]
            o["LegLoad"].setdefault(g["Leg"], [0.0, 0.0, 0.0])[c] = sol["Load"][l]
            o["LegSeats"].setdefault(g["Leg"], [0.0, 0.0, 0.0])[c] = net.C[l]
    miles = {(g["Route"], g["Leg"]): g["Miles"] for g in legs}
    own = cfg("Aircraft", "MonthlyFixedCostFraction")
    from .. import pricing as PR
    for rid, deps in nw["schedule"].items():
        if rid not in out:
            out[rid] = _blank(rid)
        o = out[rid]
        r = S.routes[rid]
        pairs = None
        for day, aid, typ, leg, t in deps:
            mi = miles.get((rid, leg))
            if mi is None:
                if pairs is None:
                    from .. import actions as A
                    pairs = A.route_leg_pairs(r)
                mi = PR.distance(*pairs[leg])
            o["Flying"] += D.block_hours(typ, mi) * D.hourly_cost(typ, yr, D.aircraft_age_years(aid, S.clock["Date"]))     # to-do 179
            o["Fees"] += D.departure_cost(typ, yr)
            o["Mail"] += D.mail_pay(mi, yr)        # to-do 469: air mail pay
            o["Departures"] += 1
    for acs_rid, acs in PR.route_index()["ByRoute"].items():
        if acs_rid in out:
            out[acs_rid]["Aircraft"] = len(acs)
            out[acs_rid]["Ownership"] = sum(own * D.aircraft_price(a["Type"]) for a in acs)
    airlines = {}
    for o in out.values():
        o["Profit"] = o["Revenue"] + o["Mail"] - o["Handling"] - o["Flying"] - o["Fees"] - o["Ownership"]
        a = airlines.setdefault(o["Owner"], {"Revenue": 0.0, "Handling": 0.0, "Flying": 0.0, "Fees": 0.0, "Ownership": 0.0, "Mail": 0.0,
                                             "Profit": 0.0, "Passengers": [0.0, 0.0, 0.0], "Routes": 0, "Aircraft": 0})
        for k in ("Revenue", "Handling", "Flying", "Fees", "Ownership", "Mail", "Profit"):
            a[k] += o[k]
        for c in range(3):
            a["Passengers"][c] += o["Passengers"][c]
        a["Routes"] += 1
        a["Aircraft"] += o["Aircraft"]
    return {"Routes": out, "Airlines": airlines, "Carried": carried, "Turned": turned, "OtherAirlines": oa}
