"""to-do 239: the Tracking page's facts: tracer switches, traced aircraft compared on a leg, traced flights, travellers"""
from ..state import S
from .. import util as U
from .. import actions as A
from ..api import ref, ref_if, route_ref, W

BUTTONS = ("tracking", "untrace_all", "clear_tracking", "track_aircraft")


def data_tracking(q):
    from .. import tracking as T
    w = W()
    p = w.ensure_player()
    st = T.tracking_settings()
    mine = sorted(A.aircraft_of(p), key=lambda a: a["Id"])
    out = {"settings": {"flights": st["Flights"], "travellers": st["Travellers"], "per_day": st["PerDay"],
                        "cargo": st["Cargo"], "flyers_only": st["FlyersOnly"]},
           "routes": [{"route": route_ref(r["Id"]), "traced": bool(st["Flights"] and r["Id"] in st["Routes"]),
                       "aircraft": [ref("aircraft", a["Id"]) for a in mine if a["Route"] == r["Id"]]} for r in A.routes_of(p)],
           "single_aircraft": [ref("aircraft", a) for a in st["Aircraft"] if a in S.aircraft and S.aircraft[a]["Owner"] == p]
           if st["Flights"] else []}
    legs = T.traced_legs()
    out["legs"] = legs
    if legs:
        leg = q.get("leg") if q.get("leg") in legs else legs[0]
        on_leg = sorted({v["Aircraft"] for v in T.flight_traces() if v["From"] + "-" + v["To"] == leg})
        pick = [a for a in on_leg if q.get("cmp_" + a)] or on_leg
        out["compare"] = {"leg": leg, "aircraft": [ref("aircraft", a) for a in on_leg], "picked": pick,
                          "rows": T.compare_aircraft(leg, pick), "flows": T.leg_flows(leg, pick)}
    flt = q.get("aircraft", "")
    out["aircraft_filter"] = flt
    out["traced_aircraft"] = [ref_if("aircraft", a) for a in sorted({t["Aircraft"] for t in T.flight_traces()})]
    out["flights"] = [{"trace": t["Id"], "departs": U.time_string(t["Time"]), "aircraft": ref_if("aircraft", t["Aircraft"]),
                       "route": ref_if("route", t["Route"]) if t.get("Route") else None, "from": t["From"], "to": t["To"],
                       "loads": t.get("Loads", [0, 0, 0]), "seats": t["Seats"],
                       "load_factor": sum(t.get("Loads", [0, 0, 0])) / max(1e-9, sum(t["Seats"])),
                       "revenue": t.get("Revenue", 0.0)} for t in T.flight_traces(flt or None)[:400]]
    rows, cols = T.traveller_summary()
    out["travellers"] = {"columns": ["Trip", "Flew on"] + list(cols), "rows": rows}
    return out, BUTTONS
