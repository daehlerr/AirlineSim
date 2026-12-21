"""The UI interface (to-do 239, Richard 10 Nov 2026): every page's facts as JSON, every thing by its name, and every button
pressed by sending JSON, so that other screens (for example a student of human-computer interaction trying new layouts)
can sit beside the game's own pages on the same running game.

Addresses (all on the game's own address, 127.0.0.1):
  GET  /api                      the index: build, pages, kinds of things, actions with their fields
  GET  /api/state                the clock and the status line (asked every second or so while the clock runs)
  GET  /api/page/<page>?...      one page's facts (the page's own query words, e.g. /api/page/airlines?p=P2)
  GET  /api/<kind>/<name>        one thing by name: aircraft/AC0021, route/R12, airport/JFK, airline/P1, order/O0007
  POST /api/action               a button: {"do": "assign_route", "aircraft": "AC0021", "route": "R12"}

Rules every answer keeps (docs/UI_API.md):
  - a link between pages is a reference by name, {"ref": "aircraft", "id": "AC0021"}, never a fixed URL;
  - money is a number of dollars, a date ISO text "1952-07-01", a share a fraction (0.15);
  - text that depends on the game (a warning, a reason) comes with the facts, under "notes" or "warn";
  - the facts functions only read the game: every change goes through /api/action, the same door as a page's button.
"""
import json
import urllib.parse

from .state import S
from . import BUILD
from . import util as U
from . import data as D
from . import actions as A
from . import turns as TT

API_VERSION = 1

KINDS = ("aircraft", "route", "airport", "airline", "order", "type")


# ---------------------------------------------------------------- the shared vocabulary

def ref(kind, ident):
    """a reference to a thing by its name: the client decides what it opens"""
    return {"ref": kind, "id": ident}


def ref_if(kind, ident):
    """a reference only to a thing that still exists (an aircraft sold, a route deleted: just its name)"""
    there = {"aircraft": S.aircraft, "route": S.routes, "order": S.orders, "airline": S.players}.get(kind)
    return ref(kind, ident) if there is None or ident in there else {"id": ident, "gone": True}


def iso(date):
    """[y, m, d] -> "1952-07-01"; None or an empty date -> None"""
    if not date:
        return None
    try:
        return "%04d-%02d-%02d" % (int(date[0]), int(date[1]), int(date[2]) if len(date) > 2 else 1)
    except (TypeError, ValueError, IndexError):
        return None


def iso_month(mi):
    """a month index (fleet delivery months) -> "1952-07-01" """
    return iso(U.month_from_index(mi))


def text_of(h):
    """the words of a piece of a page's HTML"""
    import html
    import re
    return html.unescape(re.sub(r"<[^>]+>", "", h or "")).strip()


def money(x):
    try:
        return round(float(x), 2)
    except (TypeError, ValueError):
        return None


def airport_ref(code):
    return {"ref": "airport", "id": code, "name": D.airport(code)["Name"] if D.airport_exists_q(code) else code}


def airline_ref(p):
    return {"ref": "airline", "id": p, "name": U.player_name(p) if p in S.players else p}


def route_ref(rid):
    """a route by name; label is how the pages name it in lists ("R0003 Windy (ATL-CHI), repeats"); build 75l (to-do 420):
    tag is how pages and messages name it in a line or a table cell ("R0003 Windy (ATL-CHI)": id, own name, airports)"""
    return {"ref": "route", "id": rid, "name": S.routes[rid]["Name"] if rid in S.routes else rid, "label": A.route_label(rid),
            "tag": U.route_tag(rid)}


# ---------------------------------------------------------------- the frame of every answer

def W():
    from . import web
    return web


def viewer():
    w = W()
    p = w.ensure_player()
    return {"airline": p, "name": U.player_name(p), "admin": w.admin_q(),
            "computer": U.computer_q(p), "type": S.players[p]["Type"]}


def header():
    """what the top of every page shows: the date, the clock, cash and the lines that stay while they are true"""
    from . import simulation as SIM
    from . import fleetcheck as FC
    from . import policy as POL
    w = W()
    p = w.ensure_player()
    pl = S.players[p]
    alerts = []
    if "RedDeadline" in pl:
        alerts.append({"kind": "below_zero", "text": "Cash is below zero: bankrupt only if it stays below zero until the end of %s." % (
            U.date_string(U.civil_from_days(pl["RedDeadline"]))), "deadline": iso(U.civil_from_days(pl["RedDeadline"]))})
    if pl.get("StrandedSince"):
        alerts.append({"kind": "stranded", "since": iso(pl["StrandedSince"]) if isinstance(pl["StrandedSince"], list) else None,
                       "text": text_of(w.stranded_line(p))})
    if FC.state(p):
        alerts.append({"kind": "fleet_check", "text": "Fleet check: %s." % FC.red_line(p)})
    if pl.get("PolicyAskOpen"):
        alerts.append({"kind": "policy_asks", "text": pl.get("PolicyAskText", ""), "page": "policy"})
    waiting = POL.suggestions(p)
    if waiting:
        alerts.append({"kind": "policy_proposes", "count": len(waiting), "page": "policy"})
    lost = [a for a in w.no_route_aircraft(p)
            if not (POL.mode(p, "RouteIdle") == "act" and a["Id"] not in pl.get("PolicyNothing", {}))]
    if lost:
        alerts.append({"kind": "no_route", "aircraft": [ref("aircraft", a["Id"]) for a in lost],
                       "text": "%d aircraft without a usable route" % len(lost)})
    yr, mo = U.current_date()[:2]
    for kind, t in D.type_announcements(yr, mo):
        alerts.append({"kind": "new_type", "type": ref("type", t), "text": D.type_announcement_text(kind, t)})
    status = w.UI.get("status", "")
    return {"date": iso(SIM.game_date()), "game_over": SIM.game_over_q(), "started": SIM.started_q(),
            "cash": money(pl["Cash"]), "cash_available": money(A.cash_available(p)),
            "status": status, "status_is_error": w.error_q(status), "alerts": alerts,
            # build 67a (to-do 218): a clock button with a human airline on policy Off asks first: choose a policy, or
            # press start_by_hand
            "asks_before_start": bool(w.START_ASK.get("f")) and not SIM.started_q(),
            "clock": clock_state(),
            # build 74x (to-do 381): Take turns: {on, length, plays_to, you_owe_turn, still_to_move, draft_order}
            "turn": TT.state(p)}


def clock_state():
    w = W()
    with w.RUN_LOCK:
        r = dict(w.RUN)
    return {"running": bool(r["on"]), "label": r["label"], "days_done": r["k"], "days_asked": r["n"],
            "playing": iso(r["date"]), "stopping": bool(r["stop"]), "held": len(r["held"])}


def frame(page, data, actions=()):
    return {"api": API_VERSION, "build": BUILD, "page": page, "viewer": viewer(), "header": header(),
            "data": data, "actions": allowed(actions)}


def allowed(actions):
    """the buttons the page offers that the viewer may press now (the Game Admin only looks)"""
    w = W()
    if not w.admin_q():
        return list(actions)
    p = w.ensure_player()
    return [a for a in actions if a not in w.ADMIN_BLOCKED or (a.startswith("policy_") and U.computer_q(p))]


# ---------------------------------------------------------------- things by name

def thing(kind, ident):
    """one aircraft, route, airport, airline, order or aircraft type; None if there is none of that name. The viewer's own
    things are shown in full; another airline's only as the Airlines page publishes them."""
    w = W()
    p = w.ensure_player()
    mine = lambda owner: owner == p or w.admin_q()
    if kind == "aircraft" and ident in S.aircraft:
        a = S.aircraft[ident]
        out = {"id": a["Id"], "kind": "aircraft", "airline": airline_ref(a["Owner"]), "type": ref("type", a["Type"]),
               "route": route_ref(a["Route"]) if a["Route"] else None}
        if mine(a["Owner"]):
            out.update(aircraft_facts(a))
        return out
    if kind == "route" and ident in S.routes:
        r = S.routes[ident]
        out = {"id": r["Id"], "kind": "route", "name": r["Name"], "airline": airline_ref(r["Owner"]),
               "airports": [airport_ref(c) for c in r["Airports"]], "repeat": r["Type"] == "Periodic",
               "aircraft": [ref("aircraft", a["Id"]) for a in sorted(S.aircraft.values(), key=lambda a: a["Id"])
                            if a["Route"] == r["Id"]]}
        if mine(r["Owner"]):
            out.update(route_facts(r))
        return out
    if kind == "airport" and D.airport_exists_q(ident):
        return airport_facts(ident)
    if kind == "airline" and ident in S.players:
        return airline_facts(ident)
    if kind == "order" and ident in S.orders:
        o = S.orders[ident]
        if not mine(o["Player"]):
            return {"id": ident, "kind": "order", "airline": airline_ref(o["Player"])}
        return order_facts(o)
    if kind == "type" and (ident in S.data["AircraftTypes"] or ident in D.catalogue()):
        return type_facts(ident)
    return None


def aircraft_facts(a):
    seats = list(a["Seats"])
    out = {"split": list(a["Split"]), "seats": {"first": seats[0], "economy": seats[1], "cargo": seats[2]},
           "status": a["Status"], "location": airport_ref(a["Location"]) if D.airport_exists_q(a["Location"]) else a["Location"],
           "bought": iso(a["Purchased"]), "age_years": U.whole_years_between(a["Purchased"], U.current_date()),
           "sale_value": money(D.aircraft_sale_value(a["Id"])), "waiting": [x["Action"] for x in a["Pending"]],
           "note": a["Note"]}
    # to-do 421 (Richard 19 Nov 2026): the aircraft window shows the price paid beside the sale value, and when it was
    # ordered and delivered beside its age. delivered is the day it joined the fleet (bought); ordered is None for the
    # starting fleet and for aircraft delivered before build 75m (not recorded then); price_paid is None for the starting
    # fleet (nothing paid: the game counts the new price in its year, price_new_then, for depreciation and the sale value)
    start = not a.get("Paid") and list(a["Purchased"][:3]) == list(S.config["StartDate"][:3])
    out.update({"delivered": iso(a["Purchased"]), "ordered": iso(a.get("Ordered")), "starting_fleet": start,
                "price_paid": money(a["Paid"]) if a.get("Paid") else None,
                "price_new_then": money(D.aircraft_price(a["Type"], a["Purchased"][0])),
                "age_months": U.whole_months_between(a["Purchased"], U.current_date())})
    if a["Status"] == "Flying":
        out["flight"] = {"from": airport_ref(a["From"]), "to": airport_ref(a["To"]), "arrives": U.time_string(a["ArriveTime"])}
    # to-do 265 (Richard 13 Nov 2026): a route change asked for and not yet made (Assign or Take off route), so the Fleet page
    # and the aircraft's window show it: queued today (made at the end of the day, or when it lands if it is in the air
    # then), or waiting for the aircraft to land. The last one asked wins, as when the day ends
    chg = None
    for x in a["Pending"]:
        if x["Action"] in ("AssignRoute", "UnassignRoute"):
            chg = {"qid": None, "when": "when it lands", "x": x}
    for x in S.queue:
        if x["Action"] in ("AssignRoute", "UnassignRoute") and x["Args"].get("Aircraft") == a["Id"]:
            chg = {"qid": x["Id"], "when": "when it lands" if a["Status"] == "Flying" else "at the end of today", "x": x}
    if chg:
        x = chg.pop("x")
        rid = x["Args"].get("Route") if x["Action"] == "AssignRoute" else None
        chg.update({"assign": rid is not None, "route": route_ref(rid) if rid else None})
    out["route_change"] = chg
    if a.get("Tag"):
        out["tag"] = a["Tag"]
    return out


def route_facts(r):
    pairs = A.route_leg_pairs(r)
    legs = []
    for k, (x, y) in enumerate(pairs):
        pr = r["Prices"][k] if k < len(r["Prices"]) else [None, None, None]
        legs.append({"from": airport_ref(x), "to": airport_ref(y), "miles": round(U.distance(x, y)),
                     "fares": {"first": money(pr[0]), "economy": money(pr[1]), "cargo": money(pr[2])}})
    through = []
    for t in A.route_through_markets(r):
        tp = A.through_price(r, t[0], t[1])
        through.append({"from": airport_ref(t[0]), "to": airport_ref(t[1]), "miles": round(U.distance(t[0], t[1])),
                        "miles_flown": round(sum(U.distance(*pairs[L]) for L in A.through_legs(t, len(pairs)))),
                        "fares": {"first": money(tp[0]), "economy": money(tp[1]), "cargo": money(tp[2])}})
    out = {"legs": legs, "through_fares": through, "created": iso(r.get("Created")), "spacing": bool(r.get("Spacing")),
           "express": bool(r.get("Express")), "made_by": r.get("MadeBy", "hand"), "keep_last": bool(r.get("KeepLast")), "reposition": bool(r.get("Reposition"))}
    if "Timetable" in r:
        out["timetable"] = r["Timetable"]
    return out


def airport_facts(code):
    from . import rights as RT
    w = W()
    p = w.ensure_player()
    ap = D.airport(code)
    rec = RT.rights_record(p, code)
    out = {"id": code, "kind": "airport", "name": ap["Name"], "country": ap.get("Country"), "region": ap.get("Region"),
           "population": ap.get("Population"), "lat": ap.get("Lat"), "lon": ap.get("Lon"),
           "rights_price": money(D.landing_rights_price(code)), "growth": D.airport_growth(code),
           "miles_from_home": round(U.distance(U.home_base(p), code)) if code != U.home_base(p) else 0,
           "yours": {"held": RT.rights_held_q(p, code), "usable": RT.rights_effective_q(p, code),
                     "home": code == U.home_base(p),
                     "usable_from": iso(rec["Effective"]) if rec else None, "paid": money(rec.get("Price")) if rec else None},
           "airlines": [airline_ref(x) for x in U.player_ids() if RT.rights_held_q(x, code)]}
    return out


def airline_facts(p):
    from . import reports as RP
    w = W()
    me = w.ensure_player()
    pl = S.players[p]
    acs = A.aircraft_of(p)
    eff = A.effective_airports(p)
    held = A.held_airports(p)
    used = sorted({c for r in A.routes_of(p) for c in r["Airports"]})
    out = {"id": p, "kind": "airline", "name": pl["Name"], "run_by": pl["Type"], "bankrupt": bool(pl.get("Bankrupt")),
           "home": airport_ref(U.home_base(p)), "symbol": w.symbol_of(p),
           "fleet": [ref("aircraft", a["Id"]) for a in sorted(acs, key=lambda a: a["Id"])],
           "fleet_by_type": _count([a["Type"] for a in acs]),
           "routes": [route_ref(r["Id"]) for r in sorted(A.routes_of(p), key=lambda r: r["Id"])],
           "airports_in_use": [airport_ref(c) for c in used],
           "airports_usable_not_in_use": [airport_ref(c) for c in sorted(set(eff) - set(used))],
           "airports_not_yet_usable": [dict(airport_ref(c), usable_from=iso(A.rights_record(p, c)["Effective"]))
                                       for c in sorted(set(held) - set(eff))],
           "orders": [{"type": ref("type", o["Type"]), "delivery": iso_month(o["Delivery"])}
                      for o in sorted(A.orders_of(p), key=lambda o: o["Delivery"])],
           "published": RP.airline_profile(p)}
    from . import ways as WY
    if WY.rival_view(me, p):
        # build 104b (to-do 518, Richard 7 Dec 2026): another airline shows only what it flies
        fl = RP.flown_routes(p)
        out.update({"fleet": [ref("aircraft", a["Id"]) for a in sorted(RP.flying_aircraft(p), key=lambda a: a["Id"])],
                    "fleet_by_type": _count([a["Type"] for a in RP.flying_aircraft(p)]),
                    "routes": [route_ref(r["Id"]) for r in sorted(fl, key=lambda r: r["Id"])],
                    "airports_in_use": [airport_ref(c) for c in RP.flown_airports(p)],
                    "airports_usable_not_in_use": None, "airports_not_yet_usable": None, "orders": None,
                    "published": RP.airline_profile(p, rival=True)})
    if p == me or w.admin_q():
        out["cash"] = money(pl["Cash"])
        out["cash_available"] = money(A.cash_available(p))
        out["default_split"] = list(pl["DefaultSplit"])
    return out


def order_facts(o):
    return {"id": o["Id"], "kind": "order", "airline": airline_ref(o["Player"]), "type": ref("type", o["Type"]),
            "paid": money(o["Price"]), "ordered": iso(o["Ordered"]), "delivery": iso_month(o["Delivery"]),
            "replaces": ref("aircraft", o["TradeIn"]) if o.get("TradeIn") else None,
            "refund_if_cancelled": money(A.order_cancel_value(o["Id"]))}


def type_facts(t):
    yr = U.current_year()
    if t not in S.data["AircraftTypes"]:
        # a catalogue type this game does not offer (Game page, Aircraft types)
        ty = D.catalogue()[t]
        out = {"id": t, "kind": "type", "in_game": False, "on_sale": False}
    else:
        ty = D.aircraft_type(t)
        out = {"id": t, "kind": "type", "in_game": True, "on_sale": t in D.available_types(yr)}
    for k, v in ty.items():
        if k != "Type" and (isinstance(v, (int, float, str, bool)) or v is None):
            out[k[0].lower() + k[1:]] = v
    if out["on_sale"]:
        out["price"] = money(D.aircraft_price(t))
        out["delivery"] = iso_month(A.estimated_delivery_month(t))
    return out


def _count(xs):
    out = {}
    for x in xs:
        out[x] = out.get(x, 0) + 1
    return out


# ---------------------------------------------------------------- buttons

# every button's "do" and its fields (the same as the page's form). Values are text, as a form sends them; a tick is "1".
ACTIONS = {
    # the clock
    "advance": {"page": "every page", "fields": {"days": "1, 7, half (to the next 1st or 15th), month, or n with the field n",
                                                 "n": "the number when days is n",
                                                 "unit": "with days n: days (the default), weeks, months or years; "
                                                         "months and years are calendar ones, to the same day of the month"},
                "says": "starts the clock; it plays in the background: ask /api/state until running is false"},
    "stop": {"page": "every page", "fields": {}, "says": "stops the clock at the end of the day it is playing"},
    "end_turn": {"page": "every page", "fields": {"for": "optional, the host only (build 75a): another human airline whose turn "
                                                         "the host ends (one that is away)"},
                 "says": "with Take turns on: this airline ends its turn; when every "
                 "human airline has, the clock plays one turn (see header.turn)"},
    "turn_back": {"page": "every page", "fields": {}, "says": "with Take turns on: takes back this airline's ended turn "
                  "while others are still to move"},
    "start_by_hand": {"page": "every page", "fields": {}, "says": "starts a game in which a human airline has no policy"},
    # who you are
    "act_as": {"page": "every page", "fields": {"p": "an airline id (P1..P4) or ADMIN",
                                                "sure": "1 to act as another person's airline without being asked"}},
    "act_as_no": {"page": "every page", "fields": {}, "says": "closes the box that asks before acting as another "
                  "person's airline, staying as you are"},
    "handover_pick": {"page": "the hand-over page (one screen, Take turns)", "fields": {"p": "the human airline at the screen"},
                      "says": "build 104b (to-do 513): the person at the screen says who they are after another ended its turn"},
    "admin_view": {"page": "every page", "fields": {"p": "the airline the Game Admin looks at"}},
    "font": {"page": "every page", "fields": {"d": "1 larger, -1 smaller"}},
    # Game page
    "save_players": {"page": "game", "fields": {"name_<P>": "name", "type_<P>": "Human, Computer or Inactive",
                                                "months_<P>": "months between automatic price optimizations",
                                                "policy_<P>": "policy at start", "territory_<P>": "territory (Regional game)",
                                                "cabotage_<P>": "1 for strict cabotage"}},
    "territory_mode": {"page": "game", "fields": {"mode": "Global or Regional"}},
    "setup_types": {"page": "game", "fields": {"ac_<type>": "1 for each aircraft type in the game (before day one)"}},
    "setup_again": {"page": "game", "fields": {}},
    "setup_keep": {"page": "game", "fields": {}},
    "add_types": {"page": "game", "fields": {"add_<type>": "1 for each catalogue type to add to the game in progress"}},
    "set_end_year": {"page": "game", "fields": {"year": "the game's last year"}},
    "new_game": {"page": "game", "fields": {"home": "home base code, or largest (to-do 255: the largest market in each airline's region that its starting aircraft can fly from)", "end": "last year", "start": "start date 1946-01-01",
                                            "start_fleet": "1-20 or auto", "position": "a starting position or empty",
                                            "seed_mode": "random or fixed", "seed": "the seed",
                                            "world": "the world (off or shuffled)", "world_seed_mode": "random or fixed",
                                            "world_seed": "the world's seed", "oa_strength": "Other Airlines strength",
                                            "ac_<type>": "1 for each aircraft type", "question_action": "clear or keep"}},
    "save": {"page": "game", "fields": {"name": "base name"}},
    "export": {"page": "game", "fields": {"name": "base name"}},
    "load": {"page": "game", "fields": {"name": "a saved game", "current_config": "1 to use data/config.json"}},
    "autosave": {"page": "game", "fields": {"on": "1 or empty"}},
    "stop_on": {"page": "game", "fields": {"<stop>": "1 for each stop of the clock wanted (see /api/page/game stops)"}},
    "beep": {"page": "game", "fields": {"on": "1 or empty"}},
    "weekly": {"page": "game", "fields": {"on": "1 or empty"}},
    "taxes": {"page": "game", "fields": {"on": "1 or empty"}},
    "used_on": {"page": "game", "fields": {"on": "1 or empty (build 89: the bank offers the aircraft airlines sell)"}},
    "close_idle": {"page": "game", "fields": {"on": "1 or empty (build 89: a computer airline stopped for a year is closed)"}},
    "join_start": {"page": "game", "fields": {"start": "game (what it was given when the game started) or year (the starting "
                                                       "position of the year it joins), for an airline switched on from Inactive"}},
    "route_advice": {"page": "game", "fields": {"on": "1 or empty (to-do 332: the game searches the routes for you)"}},
    "route_study": {"page": "reports", "fields": {"type": "aircraft type, or none for every type",
                                                  "confirm_type": "1 to buy a study for a type you can neither order now nor own"}},
    "flow_mode": {"page": "game", "fields": {"mode": "day or flow", "period": "week or month",
                                             "policies": "daily, weekly or monthly", "second": "on or off (Analytical Tool)",
                                             "decisions": "auto (by the month in one process, by the week as the weekly split), one or split"}},
    "connest": {"page": "game", "fields": {"on": "1 or empty"}},
    "debug": {"page": "game", "fields": {"on": "1 or empty"}},
    "take_turns": {"page": "game", "fields": {"on": "1 or empty", "length": "day, week, half or month"},
                   "says": "Take turns, for a game with two or more human airlines"},
    "net_new_code": {"page": "game", "fields": {"p": "a human airline's id"},
                     "says": "network play (run.py --network): the host gives the airline a new join code"},
    "analysis": {"page": "game", "fields": {"on": "1 or empty"}},
    "export_claude": {"page": "game", "fields": {"question": "the question for Claude"}},
    "position_show": {"page": "game", "fields": {"name": "a starting position"}},
    "position_check": {"page": "game", "fields": {"name": "name", "text": "a starting position's text"}},
    "position_save": {"page": "game", "fields": {"name": "name", "text": "a starting position's text"}},
    "position_from_game": {"page": "game", "fields": {"name": "name"}},
    "position_delete": {"page": "game", "fields": {"name": "a starting position"}},
    # Airports page
    "buy_rights": {"page": "airports", "fields": {"code": "airport code", "second": "1 queues a second choice for today's draft (bought only if the pick is full at your turn)",
                                                     "code2": "with both choice lists open (build 104c): the second choice's airport; code is then the first choice, and either button queues both"}},
    "sell_slot": {"page": "airports", "fields": {"code": "airport code"}},
    # Fleet page and the aircraft window
    "buy_used": {"page": "fleet", "fields": {"used": "the id of a used aircraft the bank offers (/api/page/fleet used)"}},
    "buy_aircraft": {"page": "fleet", "fields": {"type": "aircraft type", "trade_in": "an aircraft to replace, or empty",
                                                 "route": "route joined on delivery, or empty (build 74h)",
                                                 "f": "first class %", "e": "economy %", "c": "cargo %"}},
    "default_split": {"page": "fleet", "fields": {"f": "first class %", "e": "economy %", "c": "cargo %"}},
    "cancel_order": {"page": "fleet", "fields": {"order": "order id"}},
    # build 74h (to-dos 327, 328)
    "order_route": {"page": "fleet", "fields": {"order": "order id", "route": "route id, or empty for none"}},
    "assign_all_idle": {"page": "fleet", "fields": {}},
    "assign_route": {"page": "aircraft", "fields": {"aircraft": "aircraft id", "route": "route id"}},
    "unassign": {"page": "aircraft", "fields": {"aircraft": "aircraft id"}},
    "refit": {"page": "aircraft", "fields": {"aircraft": "aircraft id", "f": "first %", "e": "economy %", "c": "cargo %"}},
    "sell_aircraft": {"page": "aircraft", "fields": {"aircraft": "aircraft id"}},
    "cancel": {"page": "every page", "fields": {"qid": "a queued action's id (the day's queue)"}},
    "keepwin": {"page": "fleet", "fields": {"keep": "1 or empty"}},
    # Routes page
    "create_route": {"page": "routes", "fields": {"stop1": "airport code", "stop2": "...", "stop8": "up to 8 stops",
                                                  "type": "Periodic (repeat) or Once", "name": "route name",
                                                  "keep_last": "1: Keep last on from the start (to-do 533)"}},
    "rename_route": {"page": "routes", "fields": {"route": "route id", "name": "new name"}},
    # to-do 277: the alert about landing rights not bought, seen (any page)
    "rights_lost_seen": {"page": "airports", "fields": {}},
    "idle_cash_seen": {"page": "every page", "fields": {}},
    "mini_region": {"page": "combined", "fields": {"region": "a region of the Combined page's small map"}},
    # to-do 270: Reports, Routes considered, a Best new routes row's Create button
    "create_best_route": {"page": "reports", "fields": {"a": "airport code", "b": "airport code", "type": "aircraft type",
                                                       "n": "aircraft the fares are set for"}},
    "delete_route": {"page": "routes", "fields": {"route": "route id"}},
    "optimize_route": {"page": "routes", "fields": {"route": "route id"}},
    "optimize_all": {"page": "routes", "fields": {}},
    "route_spacing": {"page": "routes", "fields": {"route": "route id", "on": "1 or empty"}},
    "route_keep_last": {"page": "routes", "fields": {"route": "route id", "on": "1 or empty"}},
    "route_express": {"page": "routes", "fields": {"route": "route id", "on": "1 or empty"}},
    "route_timetable": {"page": "routes", "fields": {"route": "route id", "value": "all, a number, or auto"}},
    "set_prices": {"page": "routes", "fields": {"route": "route id", "p_<leg>_<class>": "fare, leg from 0, class 0 first 1 economy 2 cargo",
                                                "t_<key>_<class>": "through fare"}},
    "set_conn_prices": {"page": "routes", "fields": {"cp_<FROM>|<TO>_<class>": "connecting fare"}},
    "schedule": {"page": "routes", "fields": {"months": "months between automatic optimizations (0 never)"}},
    "market_study": {"page": "routes", "fields": {"pair": "two codes, as NYC-LON", "kind": "quick or detailed"}},
    "layout_studies": {"page": "routes", "fields": {"on": "1 or empty"}},
    "outlook_type": {"page": "routes", "fields": {"type": "aircraft type for the Route outlook: yours (default, build 74h), best, or a type"}},
    "outlook_again": {"page": "routes", "fields": {}},     # to-do 477: the Route outlook worked out again from the game as it is now
    # Policy page
    "policy_text": {"page": "policy", "fields": {"text": "the whole policy as text"}},
    "policy_set": {"page": "policy", "fields": {"...": "the order boxes of the Policy page's form"}},
    "policy_load": {"page": "policy", "fields": {"preset": "a built-in or saved policy"}},
    "policy_save_preset": {"page": "policy", "fields": {"preset_name": "name", "pname": "name"}},
    "policy_ok": {"page": "policy", "fields": {"sid": "a proposal's id"}},
    "policy_dismiss": {"page": "policy", "fields": {"sid": "a proposal's id"}},
    "policy_undismiss": {"page": "policy", "fields": {"did": "a dismissed proposal's id"}},
    "policy_hold_tax": {"page": "policy", "fields": {"answer": "the answer to the tax question"}},
    # Auctions page
    "bid": {"page": "auctions", "fields": {"auction": "auction id", "amount": "dollars"}},
    "pass": {"page": "auctions", "fields": {"auction": "auction id"}},
    # Settings page
    "settings_game": {"page": "settings", "fields": {"g:<Key>": "a setting of the game in progress"}},
    "settings_next": {"page": "settings", "fields": {"n:<Key>": "a setting for new games"}},
    "settings_reset_game": {"page": "settings", "fields": {}},
    "engine_set": {"page": "settings", "fields": {"v": "cpp or python: which engine plays the days"}},
    "engine_cores": {"page": "settings", "fields": {"v": "all or one: the cores the C++ engine uses"}},
    "engine_compare": {"page": "settings", "fields": {}},
    "settings_reset_next": {"page": "settings", "fields": {}},
    "fuel_check": {"page": "settings", "fields": {}},
    "fuel_update": {"page": "settings", "fields": {}},
    "fuel_link": {"page": "settings", "fields": {"name": "jet_wholesale, crude or jet_spot", "url": "the web address (empty: the original)"}},
    "labor_check": {"page": "settings", "fields": {}},
    "labor_update": {"page": "settings", "fields": {}},
    "labor_link": {"page": "settings", "fields": {"name": "pay_1948, pay_1987 or pay_1998", "url": "the web address (empty: the original)"}},
    "rates_check": {"page": "settings", "fields": {}},     # federation stage F1: the interest rates from history
    "rates_update": {"page": "settings", "fields": {}},
    "rates_link": {"page": "settings", "fields": {"name": "short, prime, corporate_aaa, corporate_baa or municipal", "url": "the web address (empty: the original)"}},
    # other airlines (Game Admin and the Players table)
    "set_type": {"page": "game", "fields": {"p": "airline", "type": "Human, Computer or Inactive"}},
    "schedule_other": {"page": "game", "fields": {"p": "airline", "months": "months"}},
    # Log and Tracking pages
    "clear_log": {"page": "log", "fields": {}},
    "mail_on": {"page": "mail", "fields": {"on": "1 or empty"}},     # federation stage F0: the Post Office's switch
    # federation stage F1: business cases (the Deals page)
    "deal_offer": {"page": "deals", "fields": {"side": "buy or sell", "with": "the other airline's id", "airport": "airport code", "price": "dollars",
                                               "swap": "optional: an airport of the buyer's given in exchange (the price is then the cash the "
                                                       "buyer adds; below zero: the holder adds it)"}},
    "deal_sale": {"page": "deals", "fields": {"airport": "airport code of your own rights", "case": "optional: the case whose first offer this answers"}},
    "deal_bid": {"page": "deals", "fields": {"case": "case id of a sale by bids", "price": "dollars"}},
    "deal_award": {"page": "deals", "fields": {"case": "case id of your sale by bids", "bidder": "optional: the airline whose bid is taken (else the best)"}},
    "deal_banker": {"page": "deals", "fields": {"airport": "code of an airport where no slot is free and you hold no rights",
                                                "years": "optional: years the gain is counted over, 1 to 30 (else the game's HorizonYears)"}},
    "deal_counter": {"page": "deals", "fields": {"case": "case id", "price": "dollars"}},
    "deal_accept": {"page": "deals", "fields": {"case": "case id"}},
    "deal_reject": {"page": "deals", "fields": {"case": "case id"}},
    "deal_withdraw": {"page": "deals", "fields": {"case": "case id"}},
    "tracking": {"page": "tracking", "fields": {"travellers": "1 or empty", "flyers": "1 or empty", "cargo": "1 or empty",
                                                "per_day": "people followed a day", "rt_<route>": "1 for each route followed"}},
    "track_aircraft": {"page": "track_aircraft", "fields": {"ac_<aircraft>": "1 for each aircraft traced on its own"}},
    "untrace_all": {"page": "tracking", "fields": {}},
    "clear_tracking": {"page": "tracking", "fields": {}},
    # build 72 (three ways to play)
    "set_way": {"page": "way", "fields": {"way": "classic, enhanced or analytical",
                                          "resume": "optional: the save the Way to play page offers after a restart (go on with it)"},
                "says": "the way to play: which pages, boxes and buttons are shown, and a new game's defaults"},
    # road-trip test (Richard 19 Nov 2026)
    "quit": {"page": "game", "fields": {}, "says": "Save and quit: saves the game as Auto_Quit and stops the program"},
    "way_seed": {"page": "way", "fields": {"mode": "clock or fixed", "seed": "a whole number, 1 or more (mode fixed)"},
                 "says": "Classic and Enhanced Game: a new seed from the clock for every new game, or always this one"},
    "fleet_limits": {"page": "game", "fields": {"lim_<k>": "the fleet limit of territory k (0 the first), empty for none"},
                     "says": "Analytical Tool: fleet limits per territory for new Regional games"},
    "replay_seed": {"page": "game", "fields": {}, "says": "Play this seed again: a new game with this game's seed, world and start"},
}


def action(fields):
    """POST /api/action: presses one button through the same door as a page (web.press), and says what happened"""
    w = W()
    f = {str(k): ("1" if v is True else "" if v in (False, None) else str(v)) for k, v in fields.items()}
    if not f.get("do"):
        return 400, {"ok": False, "error": "no action: send {\"do\": ...}; GET /api lists every action"}
    if f["do"] not in ACTIONS:
        return 400, {"ok": False, "error": "no such action: %s; GET /api lists every action" % f["do"]}
    what = w.press(f)
    status = w.UI.get("status", "")
    st = clock_state()
    return 200, {"ok": not w.error_q(status), "status": status, "error": w.error_q(status), "held": bool(what["held"]),
                 "running": st["running"], "clock": st}


# ---------------------------------------------------------------- the index

def index():
    from . import pages as PG
    w = W()
    return {"api": API_VERSION, "build": BUILD,
            "pages": [{"page": k, "title": t, "address": "/api/page/" + k, "key": w.PAGE_KEYS.get(k)}
                      for k, t in w.PAGES + w.UTILITY_PAGES + [("way", "Way to play")] if k in PG.PAGE_DATA and __import__(
                          "airlinesim.ways", fromlist=["x"]).page_shown(k)]
                     + [{"page": k, "title": t, "address": "/api/page/" + k, "window": True}
                        for k, t in PG.WINDOWS if k in PG.PAGE_DATA],
            "kinds": [{"kind": k, "address": "/api/%s/<name>" % k} for k in KINDS],
            "actions": ACTIONS,
            "rules": ["a link is a reference by name: {\"ref\": kind, \"id\": name}; GET /api/<kind>/<name> opens it",
                      "money is a number of dollars; a date is ISO text 1952-07-01; a share is a fraction",
                      "every answer has api, build, page, viewer, header, data and actions",
                      "POST /api/action takes the page's form fields as JSON; while the clock runs a change is held until it stops"]}


# ---------------------------------------------------------------- the server's side

def get(path, query):
    """(code, answer) for GET /api..."""
    from . import pages as PG
    parts = [x for x in path.split("/") if x][1:]          # after "api"
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query, keep_blank_values=True).items()}
    if not parts:
        return 200, index()
    if parts == ["state"]:
        return 200, {"api": API_VERSION, "build": BUILD, "viewer": viewer(), "header": header()}
    if parts[0] == "page" and len(parts) == 2:
        fn = PG.PAGE_DATA.get(parts[1])
        if fn is None:
            return 404, {"ok": False, "error": "no such page: %s" % parts[1]}
        from . import ways as WY
        if not WY.page_shown(parts[1]):
            # build 72: a page the way to play hides
            return 404, {"ok": False, "error": "the %s page is not part of %s; it is shown in %s" % (
                parts[1], WY.label(), WY.shown_in(WY.PAGE_MIN.get(parts[1], "classic")))}
        data, acts = fn(q)
        return 200, frame(parts[1], data, acts)
    if len(parts) == 2 and parts[0] in KINDS:
        name = urllib.parse.unquote(parts[1])
        t = thing(parts[0], name)
        if t is None:
            return 404, {"ok": False, "error": "no %s named %s" % (parts[0], name)}
        return 200, {"api": API_VERSION, "build": BUILD, "viewer": viewer(), "data": t}
    return 404, {"ok": False, "error": "no such address; GET /api lists them"}


def dumps(x):
    return json.dumps(x, ensure_ascii=False, default=str).encode("utf-8")
