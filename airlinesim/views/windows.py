"""to-do 239 part 2: the details windows, drawn from their facts (pages/windows.py)"""
import urllib.parse

from .. import util as U
from ..pages.windows import (data_aircraft_details, data_person, data_route_details, data_trace, data_track_aircraft,
                             data_travellers, fare_facts)
from ..web import (UI, aircraft_window_link, button, details_layout, error_q, esc, fmt_cell, hidden, kv_table, pop, select,
                   split_picker, status_html, table)
from .common import airport_text, day, route_tag


def _loads_cells(v):
    return {"First": "%.1f" % v[0], "Economy": "%.1f" % v[1], "Cargo (100 kg)": "%.1f" % v[2]}


def page_track_aircraft(q):
    """details window: the single aircraft to trace (besides whole routes)"""
    facts, _ = data_track_aircraft(q)
    chk = lambda name, on: '<input type="checkbox" name="%s" value="1"%s>' % (name, " checked" if on else "")
    rows = [{"Trace": chk("ac_" + a["aircraft"]["id"], a["traced"]), "Aircraft": a["aircraft"]["id"], "Type": a["type"],
             "Route": a["route"]["label"] if a["route"] else "idle",
             "Route traced": "yes" if a["route_traced"] else ""} for a in facts["aircraft"]]
    body = ('<form method="post" action="/action" onchange="this.submit()">%s%s<p>Tick the aircraft to trace on their own. '
            'An aircraft on a traced route is traced anyway. Each change is saved at once.</p>%s</form>' % (
                hidden("do", "track_aircraft"), hidden("back", "/track_aircraft?saved=1"), table(rows, raw=("Trace",))))
    return details_layout("Track individual aircraft", body)


def page_trace(q):
    """details window: one traced flight"""
    r, _ = data_trace(q)
    if not r["kept"]:
        return details_layout("Traced flight", "<p>This trace is no longer kept (traces older than %d days are dropped).</p>" % r["keep_days"])
    out = ["<h2>%s %s (%s), route %s, %s to %s, departs %s, arrives %s</h2>" % (
        esc(r["aircraft"]["id"]), esc(r["type"]), esc(r["airline"]["name"]), esc(route_tag(r["route"]) if r["route"] else ""),
        esc(r["from"]["id"]), esc(r["to"]["id"]), esc(r["departs"]), esc(r["arrives"]))]
    rows = [dict({"On this flight": w["Kind"], "Trip": w["Orig"] + "-" + w["Dest"]}, **_loads_cells(w["Load"]),
                 **{"Fare F/E/C": "/".join("$%d" % round(x) for x in w["Fare"]) if w["Fare"] else "", "Note": w["Note"]})
            for w in r["rows"]]
    if r["loads"] is not None:
        rows.append(dict({"On this flight": "TOTAL on board", "Trip": ""}, **_loads_cells(r["loads"]), **{"Fare F/E/C": "", "Note": ""}))
        rows.append(dict({"On this flight": "Seats", "Trip": ""}, **_loads_cells(r["seats"]),
                         **{"Fare F/E/C": "", "Note": "revenue %s, cost %s" % (U.fmt_money(r["revenue"]), U.fmt_money(r["cost"]))}))
    out.append(table(rows))
    out.append("<h3>What happened to them afterwards</h3>")
    ev = r["afterwards"]
    out.append(table([{"Time": e["time"], "Event": e["text"]} for e in ev]) if ev else
               '<p class="muted">Nothing yet: everyone on board got off at %s, or the rest of their trip is still to come.</p>' % esc(r["to"]["id"]))
    return details_layout("%s %s-%s" % (r["aircraft"]["id"], r["from"]["id"], r["to"]["id"]), "".join(out))


def page_person(q):
    """details window: one traveller's story"""
    v, _ = data_person(q)
    if not v["kept"]:
        return details_layout("Traveller", "<p>This traveller is no longer kept (only the newest finished travellers are).</p>")
    out = ["<h2>%s (%s)</h2>" % (esc(v["name"]), esc(v["status"])),
           "<p>%s to %s, %s%s</p>" % (esc(airport_text(v["from"])), esc(airport_text(v["to"])), esc(v["class"]),
                                      esc(", flew on " + v["flew_on"]) if v["flew_on"] else ""),
           table([{"Time": e["time"], "": e["text"]} for e in v["events"]])]
    return details_layout(v["name"], "".join(out))


def page_travellers(q):
    """details window: the list of travellers, with a pick list on every column; each story opens in another window"""
    facts, _ = data_travellers(q)
    rows = [{"Started": day(x["started"]), "Name": x["name"], "Trip": x["from"] + "-" + x["to"],
             "Flew on": x["flew_on"], "Class": x["class"], "Status": x["status"],
             " ": pop("/person?id=" + x["person"], "story")} for x in facts["travellers"]]
    body = ('<p class="muted">Choose values under the headings to show only some travellers, or type in the filter box. '
            'A story opens in a window of its own.</p>' + table(rows, raw=(" ",), filters=True))
    return details_layout("Travellers", body)


# details windows (opened by pop() links): not remembered as a page's default
def page_aircraft_details(q):
    """details window (build 34, to-do 26): one aircraft's facts and actions: assign a route (only routes it can join;
    the route assigned last is the default), take it off its route, refit its cabin, sell it"""
    a, _ = data_aircraft_details(q)
    aid = a["aircraft"]["id"]
    if not a["yours"]:
        st = UI.get("status", "") if q.get("saved") else ""
        return details_layout("Aircraft " + aid, "%s<p>%s is not one of %s's aircraft (sold, or another airline's).</p>" % (
            '<div class="status">%s</div>' % esc(st) if st else "", esc(aid), esc(a["airline"]["name"])))
    back = "/aircraft_details?" + urllib.parse.urlencode({"aircraft": aid, "saved": "1"})
    title = "%s %s" % (aid, a["type"]["id"])
    seats = a["seats"]
    where = a["location"]["id"] if isinstance(a["location"], dict) else a["location"]
    if a["status"] == "Flying":
        where = a["flight"]["from"]["id"] + " > " + a["flight"]["to"]["id"] + " (arr. " + a["flight"]["arrives"] + ")"
    # to-do 421 (Richard 19 Nov 2026): price paid beside the sale value; ordered and delivered beside the age
    if a["price_paid"] is not None:
        paid = U.fmt_money(a["price_paid"])
    elif a["starting_fleet"]:
        paid = "nothing: part of the starting fleet (counted at the new price of %d, %s)" % (int(a["delivered"][:4]), U.fmt_money(a["price_new_then"]))
    else:
        paid = "not recorded"
    if a["ordered"]:
        ordered = day(a["ordered"])
    elif a["starting_fleet"]:
        ordered = "not ordered: part of the starting fleet"
    else:
        ordered = "not recorded (delivered before build 75m)"
    ym = divmod(a["age_months"], 12)
    age = ", ".join(x for x in ("%d year%s" % (ym[0], "" if ym[0] == 1 else "s") if ym[0] else "",
                                "%d month%s" % (ym[1], "" if ym[1] == 1 else "s") if ym[1] else "") if x) or "under a month"
    facts = {"Type": a["type"]["id"], "Seats F/E/C": "%s/%s/%s" % (seats["first"], seats["economy"], seats["cargo"]),
             "Status": a["status"], "Where": where, "Route": a["route_label"] or "none",
             "Ordered": ordered, "Delivered": day(a["delivered"]), "Age": age,
             "Price paid": paid, "Sale value now": U.fmt_money(a["sale_value"]),
             "Waiting": ", ".join(a["waiting"]) or "-", "Note": a["note"] or "-"}
    # to-do 265 (Richard 13 Nov 2026): the route change asked for and not yet made, with Cancel
    from .fleet import route_change_html
    if a.get("route_change"):
        facts["Route"] = facts["Route"] + " (change asked for, below)"
    # build 37 (to-do 67/68): every route the aircraft can fly, id first; one it cannot join where it is, or along its
    # route, shows the empty flight to its nearest airport and the cost (Assign route flies it there first)
    rts = []
    for m in a["routes_it_may_join"]:
        label = m["label"] + (" (starts at the end of today)" if m["starts_end_of_today"] else "")
        fx = m["repositioning_first"]
        if fx:
            label = "%s (repositioning flight %s first, about %s)" % (label, "-".join(fx["stops"]), U.fmt_money(fx["cost"]))
        rts.append((m["route"]["id"], label))
    pick = a["last_route"] or ""
    route_sel = select("route", [("", "choose a route")] + rts, pick)
    route_html = ('<h3>Route</h3><form method="post" action="/action" class="card" autocomplete="off">%s%s<div class="row">Route %s '
            '<button name="do" value="assign_route" data-key="a" title="key A">Assign route</button> <button name="do" value="unassign">Take off route</button></div>'
            '<p class="muted">Every route within its range is listed. On a route through where it is (in the air, the airport it is flying to) '
            'or through an airport its route still reaches, it flies on to the first such airport, selling no new tickets, and changes '
            'route there; passengers who can no longer get home are refunded in full. For any other route the list shows the '
            'repositioning flight to the route\'s nearest airport and its cost: as many legs as it needs, through airports where you '
            'hold usable landing rights, selling tickets to its own stops. Assign route makes that flight first (a route flown once, '
            'deleted once flown), then the aircraft joins the route.%s</p></form>' % (
                hidden("back", back), hidden("aircraft", aid), route_sel,
                "" if rts else ' <span class="warn">None of your routes is within its range: create one on the Routes page.</span>'))
    side = ('<h3>Cabin</h3><form method="post" action="/action" class="card">%s%s<div class="row">%s <button name="do" value="refit">Refit</button></div></form>' % (
                hidden("back", back), hidden("aircraft", aid), split_picker(a["default_split"])) +
            '<h3>Sell</h3>' + button("sell_aircraft", "Sell %s for about %s" % (aid, U.fmt_money(a["sale_value"])), back,
                                     hidden("aircraft", aid), confirm="Sell %s?" % aid)
            # build 74s (to-do 373): when the sale is made, and so when its money comes
            + ('<p class="muted">%s.</p>' % esc(a["sale_when"][0].upper() + a["sale_when"][1:]) if a.get("sale_when") else ""))
    perf_html = performance_html(a["type"]["id"], a["performance"])
    # build 36 (to-do 41): Cabin and Sell beside the facts (they wrap below on a narrow window), the Route section underneath
    body = ["<h2>%s</h2>" % esc(title),
            '<div style="display:flex;flex-wrap:wrap;gap:0 24px;align-items:flex-start"><div>%s</div><div>%s</div></div>' % (
                kv_table(facts) + (('<p>Route change: %s</p>' % route_change_html(a, "/aircraft_details?aircraft=" + a["aircraft"]["id"]))
                                   if a.get("route_change") else ""), side),
            route_html, perf_html]
    st = UI.get("status", "")
    if q.get("saved") and st:
        body.insert(1, status_html(st, error_q(st)))
    return details_layout("Aircraft " + title, "".join(body))


def performance_html(typ, f):
    """to-do 422 (Richard 19 Nov 2026): the type's performance and costs, and this aircraft's own results"""
    m = U.fmt_money
    role = {"short": "short haul", "long": "long haul"}.get(f["role"], "not given")
    until = ("until the end of %d" % f["on_sale_until"]) if f["on_sale_until"] else "with no last year"
    facts = {"Role": role + " (Mix and Replace same_role go by it)", "Range": "{:,} miles (the longest leg it can fly)".format(f["range"]),
             "Speed": "%d mph (block time = miles / speed + %g hours of taxiing)" % (f["speed"], U.cfg("Aircraft", "TaxiHours")),
             "Capacity": "%d units (a first-class seat takes %d)" % (f["capacity_units"], f["first_seat_units"]),
             "New price now": m(f["price_new_now"]),
             "On sale": "from %d, %s; delivered about %d months after ordering" % (f["on_sale_from"], until, f["lead_months"]),
             "Useful life": "%d years (%d left; Replace max_age=life replaces it a year before)" % (f["useful_life"], f["life_left_years"]),
             "A flying hour": m(f["hourly_cost"]) + " (flying costs with overheads, at this year's prices)",
             "A departure": m(f["departure_cost"]) + " (the fee for each departure)",
             "Ownership": m(f["ownership_a_month"]) + " per month, flying or not (a share of the new price)",
             "Each passenger": m(f["handling_per_passenger"]) + " handling (economy; first class twice that), the same for every type",
             "Turnaround": "%g hours on the ground between legs" % f["turnaround_hours"]}
    legs = [{"Leg": "{:,} miles".format(x["miles"]), "Block hours": "%.2f" % x["block_hours"], "Cost of the leg": m(x["cost"]),
             "Per seat (seats now)": m(x["cost_per_seat"]) if x["cost_per_seat"] is not None else "not worked out: no seats",
             "Legs per day at most": "%.1f" % x["legs_a_day"]} for x in f["sample_legs"]]

    def res(name, r):
        if r is None:
            return {"Period": name, "Departures": "did not fly", "Passengers": "-", "Load factor": "-", "Revenue": "-",
                    "Cost": "-", "Profit": "-"}
        return {"Period": name, "Departures": "{:,}".format(r["departures"]), "Passengers": "{:,}".format(r["passengers"]),
                "Load factor": "%.0f%%" % (100 * r["load_factor"]), "Revenue": m(r["revenue"]), "Cost": m(r["cost"]),
                "Profit": m(r["profit"])}
    return ("<h3>How a %s performs</h3>" % esc(typ) + kv_table(facts)
            + '<p class="muted">Cost of a leg: block hours times the hourly cost, plus the departure; ownership and passenger '
              'handling come on top. The longest leg is its range.</p>' + table(legs)
            + "<h3>This aircraft's results</h3>" + table([res("Last month", f["last_month"]), res("Last 12 months", f["last_12_months"])])
            + '<p class="muted">Its own flights on every route, its ownership cost included (the Reports page has the same '
              'figures by route).</p>')


DEMAND_NOTE = ('<p class="muted">Travellers over the period (cargo in 100 kg). <b>Wanted</b>: travellers whose first choice was this trip at your fare. '
               '<b>No seat</b>: of those, turned away because no seat was left for them (the aircraft was full, the onward flight was full, '
               'or the seats were kept for passengers paying more per leg). <b>From full flights</b>: carried here after finding their first choice full. '
               '<b>Other airline</b> and <b>Stayed home</b> (put off by the fare and travel time): the rest of the market, shared among your offers on it. '
               'Wanted + Other airline + Stayed home is the whole market. Kept for the last 13 months.</p>')


def route_fare_rows(r):
    """build 62 (to-do 191): each leg of route r with its fares now (out / back, both directions together), and its through
    tickets (passengers who stay on board at the stops in between); until build 61 these were the rows of Your routes"""
    return fare_rows(fare_facts(r))


def fare_rows(fares):
    """the Fares table from the facts (pages/windows.fare_facts)"""
    rows = []
    for x in fares:
        if x["leg"] == "through":
            f = x["fares"][0]
            rows.append({"Leg": "through", "From-To": x["name"], "Miles": x["miles"], "First": f[0], "Economy": f[1], "Cargo": f[2]})
        else:
            rows.append({"Leg": x["leg"], "From-To": x["name"], "Miles": x["miles"],
                         **{k: " / ".join(fmt_cell("Economy", d[c]) for d in x["fares"]) for c, k in enumerate(("First", "Economy", "Cargo"))}})
    return rows


def page_route_details(q):
    """details window (build 33): one route's legs and demand by trip, for the period chosen on the Reports page"""
    facts, _ = data_route_details(q)
    rid, period = facts["route"]["id"], facts["period"]
    names = {"ThisMonth": "this month", "LastMonth": "last month", "Last12Months": "last 12 months", "All": "whole game"}
    name = facts["route"]["name"] if facts["exists"] else "(deleted)"
    title = "Route %s, %s" % (route_tag(facts["route"]) if facts["exists"] else rid + " " + name, names.get(period, period))
    # build 75g (Richard 15 Nov 2026): the route's airports and their cities under the title
    from ..state import S
    from .common import city_names
    stops = S.routes[rid]["Airports"] if rid in S.routes else []
    # build 60b (Richard 6 Nov 22:38Z): the aircraft flying the route now, each id opening its own window (move, refit, sell)
    acs = [dict({k: v for k, v in x.items() if k != "aircraft"}, Id=aircraft_window_link(x["Id"])) for x in facts["aircraft_now"]]
    planes = ("<h3>Aircraft on this route now</h3>" + (
        '<p class="muted">Click an id to open the aircraft\'s window: move it to another route, take it off, refit or sell '
        'it. Last month\'s figures are its own flights on this route; its connecting revenue is an equal share of the '
        'route\'s, as Trim losers counts it, and Losing months is Trim losers\' count (connecting revenue counted).</p>'
        + table(acs, raw=("Id",)) if acs else '<p class="muted">No aircraft flies this route now.</p>'))
    fares = fare_rows(facts["fares"])
    body = ("<h2>%s</h2>" % esc(title) + ('<p>%s (%s)</p>' % (esc("-".join(stops)), esc(city_names(stops))) if stops else "") + planes + "<h3>Legs (both directions together)</h3>" + table(facts["legs"])
            + ("<h3>Fares now (out / back) and through tickets</h3>" + table(fares) if fares else "")
            + "<h3>Demand by trip</h3>" + table(facts["demand_by_trip"], filters=True) + DEMAND_NOTE)
    return details_layout(title, body)
