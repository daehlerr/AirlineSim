"""to-do 239: the Map page's facts: the area shown, the airports in it (place, people, who holds rights), and the routes
of the airlines chosen (stops in order, aircraft on each). Drawing (projection, labels, sizes) is the view's job."""
import math

from ..state import S
from .. import util as U
from .. import data as D
from .. import actions as A
from ..api import ref, iso, airport_ref, airline_ref, route_ref, W

BUTTONS = ()


def data_map(q):
    from .. import reports as RP
    from .. import regional as RG
    w = W()
    p = w.ensure_player()
    region = q.get("region", "World")
    center = q.get("center", "")
    if not (center and D.airport_exists_q(center)):
        center = U.home_base(p)
    try:
        radius = max(100.0, float(q.get("radius", "1000")))
    except ValueError:
        radius = 1000.0
    who = q.get("who", "all")
    fleet = q.get("fleet", "all")
    if fleet not in ("all", "short", "long") and fleet not in S.data["AircraftTypes"]:
        fleet = "all"
    view = w._map_box(q.get("box", "")) if region == "custom" else None
    if region == "custom" and view is None:
        region = "World"
    if view:
        box, title = view, "Zoomed view"
    elif region == "around":
        la, lo = w.map_pos(center)
        k = 69.0 * max(0.2, math.cos(math.radians(la)))
        box = (lo - radius / k, lo + radius / k, max(-85, la - radius / 69.0), min(85, la + radius / 69.0))
        title = "Within %d miles of %s" % (round(radius), D.airport_label(center))
    else:
        box = w.MAP_REGIONS.get(region, w.MAP_REGIONS["World"])
        title = region if region in w.MAP_REGIONS else "World"
    west, east, south, north = box
    c = (west + east) / 2.0
    active = [x for x in U.player_ids() if U.active_player_q(x)]
    target = p if who == "me" else (who if who in active else None)
    if who not in ("all", "me") and target is None:
        who = "all"
    ps = [target] if target is not None else active

    def flies(a):
        return fleet == "all" or a["Type"] == fleet or (fleet in ("short", "long") and D.aircraft_type(a["Type"]).get("Role") == fleet)
    on_route = {}
    for a in S.aircraft.values():
        if a["Route"] and flies(a):
            on_route.setdefault(a["Route"], []).append(a)
    from .. import ways as WY
    me0 = w.ensure_player()
    # build 104b (to-do 518, Richard 7 Dec 2026): another airline's routes only while aircraft fly them, its rights only at
    # the airports those routes serve, and no routes still to start
    flown = {x: {r["Id"] for r in RP.flown_routes(x)} for x in ps if WY.rival_view(me0, x)}
    routes = sorted([r for r in S.routes.values() if r["Owner"] in ps and (fleet == "all" or r["Id"] in on_route)
                     and (r["Owner"] not in flown or r["Id"] in flown[r["Owner"]])],
                    key=lambda r: (r["Owner"], r["Id"]))
    pend = [r for x in ps if x not in flown for r in RP.pending_routes(x)] if fleet == "all" else []

    def in_box(code):
        la, lo = w.map_pos(code)
        x = w.wrap_lon(lo, c)
        return south - 1 <= la <= north + 1 and west - 1 <= x <= east + 1
    yr = U.current_year()
    holders = {}
    for x in ps:
        eff = set(A.effective_airports(x))
        for k in A.held_airports(x):
            if x in flown and k not in RP.flown_airports(x):
                continue
            holders.setdefault(k, []).append({"airline": airline_ref(x), "usable": k in eff,
                                              "usable_from": iso((A.rights_record(x, k) or {}).get("Effective"))})
    airports = []
    for k in D.airport_codes():
        if not in_box(k):
            continue
        la, lo = w.map_pos(k)
        airports.append(dict(airport_ref(k), lat=la, lon=lo, open=D.airport_open_q(k, yr), opens=D.airport(k).get("Opens"),
                             population_k=D.city_population(k, U.year_fraction(U.current_date())),
                             market_k=D.market_size(k, U.year_fraction(U.current_date())),
                             holders=holders.get(k, []), **({"shared": True} if RG.on_q() and RG.shared_q(k) else {})))
    traces = map_traces(q.get("trace", ""))
    every = {}
    for a in S.aircraft.values():
        if a["Route"]:
            every.setdefault(a["Route"], []).append(a)
    # Richard 25 Nov 2026: each of the viewing airline's routes' load factor last month, all its legs and both directions
    # (None: not flown then). Other airlines' load factors are not public, as their route reports are not
    me = w.ensure_player()
    lf_rows = {}
    for pk, v in RP.stat_rows("LastMonth", lambda k: k["Player"] == me and k["Route"] not in ("FIXED", "*")):
        lf_rows.setdefault(pk["Route"], []).append((pk, v))
    lf_last = {}
    for rid, rs in lf_rows.items():
        sm = RP.vector_summary(RP.sum_vectors(rs))
        if sm["Departures"] > 0:
            lf_last[rid] = sm["LoadFactor"]
    return {"title": title, "region": region, "regions": list(w.MAP_REGIONS) + ["around", "custom"],
            "box": {"west": west, "east": east, "south": south, "north": north},
            "center": airport_ref(center), "radius": radius, "who": who, "fleet": fleet,
            "airlines": [dict(airline_ref(x), symbol=w.symbol_of(x), color=w.rgb(w.color_of(x))) for x in ps],
            "active_airlines": [airline_ref(x) for x in active],
            "regional": bool(RG.on_q()),
            # the choices of the map form: any airline's route to highlight, and the aircraft types (on sale or flying)
            "highlight_choices": [dict(route_ref(r["Id"]), stops=list(r["Airports"])) for r in sorted(S.routes.values(), key=lambda r: r["Id"])],
            "fleet_choices": [t for t in S.data["AircraftTypes"] if D.aircraft_available_q(t, yr) or any(a["Type"] == t for a in S.aircraft.values())],
            "airports": airports,
            "routes": [{"route": route_ref(r["Id"]), "airline": airline_ref(r["Owner"]), "stops": list(r["Airports"]),
                        "repeat": r["Type"] == "Periodic",
                        "aircraft": [ref("aircraft", a["Id"]) for a in on_route.get(r["Id"], [])],
                        # every aircraft on the route, whatever the Aircraft filter (a route with none is drawn dotted)
                        "all_aircraft": [{"aircraft": ref("aircraft", a["Id"]), "type": a["Type"]} for a in every.get(r["Id"], [])],
                        "load_factor_last_month": lf_last.get(r["Id"]), "own": r["Owner"] == me}
                       for r in routes],
            "routes_starting_end_of_today": [{"id": r["Id"], "airline": airline_ref(r["Owner"]) if "Owner" in r else None,
                                              "name": r["Name"], "stops": list(r["Airports"]), "repeat": r["Type"] == "Periodic"}
                                             for r in pend],
            "traces": traces,
            "flows": map_flows(q.get("flows", "off"), q.get("flowsby", "pair"), ps, {r["Id"] for r in routes},
                               top=q.get("flowtop", "all"), at=q.get("flowat", "any"))}, BUTTONS


MAP_TRACE_PATHS = 60     # to-do 423: the most itineraries drawn; the rest are counted in words


def map_traces(text):
    """to-do 423 (Richard 19 Nov 2026): in Flow mode, the itineraries of the travellers on one leg ("R0003:2", the leg
    numbered from 1), from where they started to where they were going, for the map to draw; and the legs to choose from"""
    from ..flow import mode as FM, trace as TRC
    out = {"flow_mode": FM.on_q(), "ready": TRC.ready_q(), "asked": None}
    if out["ready"]:
        L = TRC.src()
        out["period"] = {"from": iso(L["From"]), "days": L["Days"]}
        if L is not FM.LAST and FM.LAST.get("From"):
            out["period"]["latest"] = {"from": iso(FM.LAST["From"]), "days": FM.LAST["Days"]}   # to-do 425
        out["choices"] = [{"value": "%s:%d" % (rid, L0 + 1), "route": route_ref(rid), "leg": L0 + 1, "from": a, "to": b}
                          for rid, L0, a, b in TRC.leg_choices() if rid in S.routes]
    rid, _, n = (text or "").strip().partition(":")
    if not rid or rid == "None":
        return out
    out["asked"] = {"route": route_ref(rid) if rid in S.routes else {"ref": "route", "id": rid, "name": rid}, "leg": int(n) if n.isdigit() else 1}
    if not out["ready"] or rid not in S.routes:
        return out
    L0 = max(0, out["asked"]["leg"] - 1)
    pairs = A.route_leg_pairs(S.routes[rid])
    if L0 < len(pairs):
        out["asked"]["from"], out["asked"]["to"] = pairs[L0]
    # the same airports, trip and airline flown on different routes (two routes over the same legs) make one line
    merged = {}
    for r in TRC.paths_on_leg(rid, L0):
        k = (tuple(r["Stops"]), r["Trip"], r["Airline"])
        if k in merged:
            merged[k]["Travellers"] += r["Travellers"]
            merged[k]["Ways"].append(r["Hops"])
        else:
            merged[k] = dict(r, Ways=[r["Hops"]])
    rows = sorted(merged.values(), key=lambda r: (-r["Travellers"], r["From"], r["To"], r["Stops"]))
    total = sum(r["Travellers"] for r in rows)
    # itineraries with under half a traveller (a table would show 0) are counted, not drawn
    keep = [r for r in rows if r["Travellers"] >= 0.5][:MAP_TRACE_PATHS]
    out["total_travellers"] = total
    out["paths"] = [{"from": r["From"], "to": r["To"], "stops": r["Stops"], "ways": [[{"route": h[0], "leg": h[1] + 1} for h in hs] for hs in r["Ways"]],
                     "trip": r["Trip"], "airline": airline_ref(r["Airline"]),
                     "travellers": r["Travellers"], "share": r["Travellers"] / total if total > 0 else None} for r in keep]
    rest = rows[len(keep):]
    out["left_out"] = {"paths": len(rest), "travellers": sum(r["Travellers"] for r in rest),
                       "tiny_only": bool(rest) and all(r["Travellers"] < 0.5 for r in rest)}
    return out


FLOW_SOURCE_WORDS = {"off": "Off",
                     "settled": "the flow model, last period settled",
                     "coming": "the flow model, the coming month",
                     "flown": "flown last month"}
MAP_FLOW_ROWS = 40       # the arrows listed under the map, the busiest first; the rest are counted in words
FLOW_TOPS = ("all", "200", "100", "50", "20", "10")      # build 75w (Richard): the busiest arrows only, to reduce clutter


def map_flows(source, by, ps, shown, top="all", at="any"):
    """build 75v (Richard's 2-c, 20 Nov 2026): the Map as a two-way network graph: one arrow for each direction of each
    leg, sized by its travellers (first and economy) a week. by "pair": every route of the airlines shown between two
    airports in one arrow each way; by "route": each route's own legs. Sources (flow.leg_flows): Flow mode's last period
    settled, the coming month as the flow model solves it now, or last month as flown. The routes shown are the map's
    (airline and Aircraft choices). Build 75w (Richard 20 Nov 2026: "we'll need filters to allow the users to reduce clutter"):
    at, an airport: only the legs from or to it; top, a number: only that many arrows, the busiest (the rest counted)"""
    from .. import flow as FL
    from ..flow import mode as FM, trace as TRC
    source = source if source in FLOW_SOURCE_WORDS else "off"
    by = by if by in ("pair", "route") else "pair"
    ready = {"settled": FM.on_q() and TRC.ready_q(), "coming": True,
             # to-do 487: the statistics part is read only when last month's flows are shown (it is 56 MB by 1967 and
             # was read on every Map drawing); otherwise the game has a last month once it began before this month
             "flown": U.current_month_index() > 1 and (bool(S.stats.get(str(U.current_month_index() - 1))) if source == "flown"
                                                        else U.month_index(S.config["StartDate"]) < U.current_month_index())}
    top = top if top in FLOW_TOPS or (str(top).isdigit() and int(top) > 0) else "all"      # the /api takes any number
    at = at if at != "any" and D.airport_exists_q(at) else "any"
    out = {"source": source, "by": by, "per": "week", "top": top, "at": at, "at_choices": [], "left_out": None,
           "sources": [{"value": k, "label": FLOW_SOURCE_WORDS[k], "ready": ready.get(k, True)} for k in FLOW_SOURCE_WORDS],
           "arrows": [], "period": None, "note": None}
    if source == "off":
        return out
    if not ready[source]:
        out["note"] = ("Flow mode has not settled a period yet: play a few days in Flow mode first." if source == "settled" and FM.on_q() else
                       "only Flow mode settles periods with the flow model (Game page, How passengers are settled); the coming "
                       "month as the flow model solves it now works in every game." if source == "settled" else
                       "no month has been flown yet.")
        return out
    v = FL.leg_flows(source)
    if v is None:
        out["note"] = "nothing to show yet."
        return out
    k = 7.0 / v["Days"] if v["Days"] else None
    out["period"] = {"from": iso(v["From"]), "days": v["Days"]}
    groups = {}
    for g in v["Legs"]:
        if g["Owner"] not in ps or g["Route"] not in shown:
            continue
        key = (g["From"], g["To"]) if by == "pair" else (g["From"], g["To"], g["Route"])
        x = groups.setdefault(key, {"from": g["From"], "to": g["To"], "travellers": 0.0, "seats": 0.0, "routes": [],
                                    "owners": []})
        x["travellers"] += g["Travellers"] * k
        x["seats"] += g["Seats"] * k
        if g["Route"] not in x["routes"]:
            x["routes"].append(g["Route"])
        if g["Owner"] not in x["owners"]:
            x["owners"].append(g["Owner"])
    arrows = []
    for x in groups.values():
        if x["travellers"] < 0.5 and x["seats"] <= 0:
            continue
        arrows.append({"from": x["from"], "to": x["to"], "travellers": x["travellers"], "seats": x["seats"],
                       "load_factor": x["travellers"] / x["seats"] if x["seats"] > 0 else None,
                       "routes": [route_ref(r) if r in S.routes else {"ref": "route", "id": r, "name": r} for r in sorted(x["routes"])],
                       "airlines": [airline_ref(o) for o in sorted(x["owners"])]})
    arrows.sort(key=lambda a: (-a["travellers"], a["from"], a["to"], a["routes"][0]["id"]))
    out["at_choices"] = sorted({a["from"] for a in arrows} | {a["to"] for a in arrows} | ({at} if at != "any" else set()))
    # the same pair (by route: the same route) the other way, for the hover text and the table
    back = {}
    for a in arrows:
        k = (a["from"], a["to"]) + ((a["routes"][0]["id"],) if by == "route" else ())
        back[k] = back.get(k, 0.0) + a["travellers"]
    for a in arrows:
        a["other_way"] = back.get((a["to"], a["from"]) + ((a["routes"][0]["id"],) if by == "route" else ()))
    if at != "any":
        arrows = [a for a in arrows if at in (a["from"], a["to"])]
    if top != "all" and len(arrows) > int(top):
        rest = arrows[int(top):]
        arrows = arrows[:int(top)]
        out["left_out"] = {"arrows": len(rest), "travellers": sum(a["travellers"] for a in rest)}
    out["arrows"] = arrows
    out["total_travellers"] = sum(a["travellers"] for a in arrows)
    return out
