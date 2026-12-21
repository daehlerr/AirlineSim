"""to-do 239 part 2: the fleet view, moved from web.py (the server keeps the shared pieces)"""
import urllib.parse

from .. import util as U
from .. import ways as WY
from ..web import (button, ensure_player, esc, explanation_box, help_icon, hidden, layout, pair_layout_parts, pop, select, split_picker, study_layout_parts, table)
from .common import CellNotes, airport_text, day, limit_number, month, queue_html


def used_html(u, back):
    """build 89 (to-do 472): the used aircraft the bank offers, each with Buy"""
    if u is None:
        return ""
    # build 103 (Richard's manual comments, 1 Dec 2026, item 11): the Fleet page's long notes behind [Explanation] buttons
    head = ('<h2 id="used">Used aircraft from the bank (%d)</h2><div class="row">%s</div>' % (len(u["offers"]), explanation_box(
        "used_expl", "Used aircraft from the bank", '<p>An aircraft an airline sells goes to the bank, '
            'which offers it here for %d months at the price it paid. It keeps its age, its cabin layout, and its sale value by '
            'age; it is paid at the end of today and waits at your home base from tomorrow, without a route. The first airline '
            'to ask gets it.</p>' % u["months"])))
    if not u["offers"]:
        return head + '<p class="muted">The bank has no used aircraft for sale now.</p>'
    rows = []
    for x in u["offers"]:
        act = ('<span class="muted">asked today</span>' if x["asked_today"] else
               '<span class="muted" title="%s">%s</span>' % (esc(x["short"]), "not enough cash") if x["short"] else
               button("buy_used", "Buy", back, hidden("used", x["id"])))
        rows.append({"Aircraft": esc(x["id"]), "Type": esc(x["type"]["id"]), "Age": x["age_years"] or "under 1",
                     "Life left (years)": x["life_left_years"],
                     "Seats F/E/C": "%d/%d/%d" % tuple(x["seats"]), "Price": U.fmt_money(x["price"]),
                     "New today": U.fmt_money(x["new_price"]) if x["new_price"] is not None else "not built now",
                     "Sold by": esc(x["seller"]) + (" (seized)" if x["seized"] else ""),
                     "Offered until": esc(month(x["offered_until"])), "": act})
    return head + table(rows, raw=("Aircraft", "Type", "Sold by", "Offered until", ""))


def page_fleet(q, path="/fleet", parts=None, facts=None):
    """the Fleet page; parts (to-do 520, the Combined page): a dict that gets the page's pieces (order, aircraft, orders,
    queue) instead of a page; path: the page the buttons come back to"""
    from ..pages.fleet import data_fleet
    p = ensure_player()
    if facts is None:
        facts, _buttons = data_fleet(q)
    back = path
    split = facts["default_split"]
    # build 39 (38.11): delivery is a good-faith estimate from the production queue (orders placed and queued today), not
    # only the type's lead time
    # to-do 311 (13 Nov 2026, naive-bot F5): "if ordered today", so the list's estimate for a new order is not read later as
    # the delivery date of an order already placed (the On order rows give those)
    types = [(t["type"]["id"], "%s  %s  range %d mi, %d units, %d mph, if ordered today arrives about 1 %s (%d months)" % (
        t["type"]["id"], U.fmt_money(t["price"]), t["range"], t["units"], t["speed"], month(t["delivery"]), t["delivery_months"]))
        for t in facts["types_on_sale"]]
    by_type = {t["type"]["id"]: t for t in facts["types_on_sale"]}
    # the type last ordered and the route last assigned are this airline's defaults (saved with the game)
    last_type = facts["last_type"]
    # build 34 (to-do 30b; projected since 34a): a type whose order would leave a projected loss the cash left cannot carry has a
    # warning, which the page script shows for confirmation when Order is pressed, and beside the list for the type chosen.
    # build 59 (item 18): an order the cash cannot pay is refused at once, before any projected-loss question.
    # build 62 (to-do 192, Richard): the line speaks of ANOTHER order of a type queued today (the page comes back with that
    # type still chosen, and an order is paid only at the end of the day), and (to-do 193) counts the income tax kept back
    queued_txt = {t: ("Queued today: %d %s%s, paid at the end of today. " % (x["queued_today"], t, "s" if x["queued_today"] > 1 else ""))
                  for t, x in by_type.items() if x["queued_today"]}
    type_opts = "".join('<option value="%s" data-warn="%s" data-short="%s" data-queued="%s"%s>%s</option>' % (
        esc(t), esc(by_type[t]["warn"] or ""), esc(by_type[t]["short"] or ""), esc(queued_txt.get(t, "")),
        " selected" if t == last_type else "", esc(lbl)) for t, lbl in types)
    # build 52 (to-do 118, Richard): an order may name one of your aircraft to replace, oldest first; such an order is
    # allowed over the fleet limit, and on delivery the new aircraft takes the old one's route and the old one is sold
    trade_sel = select("trade_in", [("", "none: a new aircraft")] + [(a["aircraft"]["id"], "%s %s, %s%s" % (
        a["aircraft"]["id"], a["type"], ("%d years" % a["age_years"]) if a["age_years"] else "under a year", ", route " + a["route"]["label"] if a["route"] else ", no route"))
        for a in facts["trade_in_choices"]])
    # build 74h (to-do 327): the route the aircraft joins when it is delivered
    # build 75d (UI check, 15 Nov 2026: the box went back to none after every Order, and an aircraft ordered for the same
    # route then arrived with none): the route of the last order stays chosen while it exists
    lor = facts.get("last_order_route") or ""
    route_sel = select("route", [("", "none: it waits at home")] + [(r["id"], r["label"]) for r in facts["route_choices"]],
                       lor if lor in [r["id"] for r in facts["route_choices"]] else "")
    lim = limit_number(facts["fleet_limit"])
    trade_note = "Fleet %d of %d%s." % (facts["fleet_count"], lim, ": the limit is reached" if facts["fleet_full"] else "")
    order_expl = explanation_box("order_expl", "Ordering an aircraft", (
        '<p><b>To replace.</b> The fleet counts aircraft plus orders, a trade-in counted once. An order that replaces an aircraft '
        'may go over the limit: on delivery the new one takes the old one\'s route, or the Route on delivery chosen, and the old '
        'one is sold.</p><p><b>Route on delivery.</b> The new aircraft joins this route when it is delivered (changeable in On '
        'order below). With To replace, the new one joins this route and the old one is sold; with none it takes the old one\'s '
        'route. A route\'s estimate is today\'s: by the delivery date other airlines may fly the same pairs, as computers often '
        'open busy ones (Try a route says how many fly them now).</p><p><b>Delivery.</b> On the 1st of the first month the '
        'factory has a free slot after the type\'s lead time (the aircraft is there as that month begins, at the end of the last '
        'day of the month before), counting every airline\'s orders, including those queued today (orders are placed at the '
        'end of the day in the order they were queued).</p>'))
    when = "Paid now, delivered at %s after the maker's lead time." % airport_text(facts["home"])
    # Richard 8 Dec 2026: on the Combined page a short heading, the delivery words behind a [?] button
    out = [("<h2>Order an aircraft (paid now, delivered at %s after the maker's lead time)</h2>" % esc(airport_text(facts["home"]))
            if parts is None else '<h2 style="display:flex;align-items:center">Order an aircraft%s</h2>' % help_icon(
                "order_help", "Order an aircraft", "<p>%s</p>" % esc(when), when)),
           '<form method="post" action="/action" class="card" id="orderform">%s<div class="row"><select name="type">%s</select></div>'
           '<div class="row">To replace %s <span class="muted">%s</span></div>'
           '<div class="row">Route on delivery %s</div>'
           '<div class="row warn" id="orderwarn"></div><div class="row">%s '
           '<button name="do" value="buy_aircraft" data-key="r" title="key R">Order</button> <button name="do" value="default_split">Make default split</button> %s</div>'
           '<div class="row">%s</div></form>' % (
               hidden("back", back), type_opts, trade_sel, esc(trade_note), route_sel, split_picker(split),
               (market_research_link(p) if WY.shown("market_study") else "") + layout_invite_html(facts["layout_invite"]), order_expl),
           """<script>(function(){var f=document.getElementById('orderform'); if(!f) return; var s=f.querySelector('select[name=type]'),
w=document.getElementById('orderwarn'); function show(){var o=s.options[s.selectedIndex]; w.textContent=o?((o.getAttribute('data-queued')||'')+(o.getAttribute('data-short')||o.getAttribute('data-warn'))):'';
w.style.display=w.textContent?'':'none';} s.addEventListener('change',show); show();
f.addEventListener('submit',function(e){var b=e.submitter; var o=s.options[s.selectedIndex];
if(b&&b.value==='buy_aircraft'&&o&&o.getAttribute('data-warn')&&!confirm(o.getAttribute('data-warn')+' Order anyway?')) e.preventDefault();});})();</script>"""]
    n_order = len(out)
    rows = []
    if WY.shown("fleet.used"):      # build 104 (Richard 4 Dec 2026, manual 6-a): not in Classic
        out.append(used_html(facts.get("used"), back))
    n_used = len(out)
    out.append("<h2>Your aircraft</h2>")
    if facts.get("idle_count"):
        # to-do 307 (Richard 13 Nov 2026): aircraft without a route first, each with the best place for it today
        n = facts["idle_count"]
        from .. import advice as ADV
        out.append('<p class="warn">&#9888; %d aircraft without a route %s listed first%s. '
                   'Click none &#9662; in its Route column to put one on a route at once.</p>' % (
                       n, "is" if n == 1 else "are", ", each with the best place for it today" if ADV.shown() else ""))
    if facts.get("idle_count") and ADV.shown():
        # build 74h (to-do 328): all of them at once, where the notes advise, never onto a route where one would lose money
        good = sum(1 for a in facts["fleet"] if a.get("idle") and a["idle"]["profitable"])
        out.append('<form method="post" action="/action" class="inline">%s%s<button title="put each aircraft without a route '
                   'where its note advises; one whose best place would lose money stays where it is">Assign all idle aircraft</button>'
                   '</form> <span class="muted">%s</span>' % (hidden("do", "assign_all_idle"), hidden("back", back),
                   ("%d of them %s a route that earns a profit; the rest stay idle and the answer names them, for you to decide."
                    % (good, "has" if good == 1 else "have")) if good < n else
                   "Each goes where its note says, onto your route or a new route made for it today."))
    if facts["fleet"]:
        out.append('<div class="row">%s</div>' % explanation_box("aircraft_expl", "Your aircraft", '<p>Click an aircraft\'s id '
                   'to open its window: put it on a route or take it off, refit its cabin, or sell it. The window is reused for the '
                   'next aircraft you click. Click a Route cell (<b>none &#9662;</b> for an aircraft without a route) to choose a '
                   'route for it right in the table.</p>'))
    notes = CellNotes()     # build 74zb (Richard 14 Nov 2026): advice that repeated in every idle aircraft's Note, once
    for a in facts["fleet"]:
        aid = a["aircraft"]["id"]
        loc = a["location"]
        # build 34 (to-do 26): an aircraft's id opens its details window, which holds its actions
        link = pop("/aircraft_details?" + urllib.parse.urlencode({"aircraft": aid}), aid, "aircraftdetails")
        fl = a.get("flight")
        rows.append({"Id": link, "Type": a["type"]["id"], "Seats F/E/C": "%d/%d/%d" % (a["seats"]["first"], a["seats"]["economy"], a["seats"]["cargo"]),
                     "Status": a["status"],
                     "Where": (fl["from"]["id"] + " > " + fl["to"]["id"] + " (arr. " + fl["arrives"] + ")") if fl else (loc["id"] if isinstance(loc, dict) else loc),
                     "Route #": a["route"]["id"] if a["route"] else "-",
                     # to-do 253 (Richard 11 Nov 2026): a click on the route opens a list of routes right in the table
                     # build 74y (Richard 14 Nov 2026): the Route column only as wide as it needs, the Note column the rest
                     "Route": '<div class="rtcell"><a href="/aircraft_details?%s" class="rtpick" data-ac="%s" title="click to choose a route for %s '
                              'here">%s &#9662;</a>' % (esc(urllib.parse.urlencode({"aircraft": aid})), esc(aid), esc(aid),
                                                        esc(a["route"]["label"] if a["route"] else "none"))
                              + route_change_html(a, back) + "</div>",
                     "Age": a["age_years"] or "under 1", "SaleValue": a["sale_value"], "Waiting": ", ".join(a["waiting"]),
                     "Note": '<div class="notecell">%s</div>' % ((idle_advice_html(a, notes) + (" " + esc(a["note"]) if a["note"] else ""))
                                                                  if a.get("idle") else esc(a["note"] or ""))})
    out.append(notes.box("Notes on the Note column"))
    out.append(table(rows, raw=("Id", "Route", "Note")))
    out.append(ROUTE_PICK_JS)
    n_aircraft = len(out)
    orders = facts["orders"]
    if orders:
        # build 61 (Richard, 7 Nov 2026): which aircraft each order replaces, and the fleet once every order is delivered
        def replaces(o):
            r = o["replaces"]
            if not r:
                return "nothing: adds to the fleet"
            if r["still_owned"]:
                return "%s %s (sold when the new one arrives)" % (r["aircraft"]["id"], r["type"])
            return "%s, already sold: the new one adds to the fleet" % r["aircraft"]["id"]
        after = facts["fleet_after_orders"]
        n_new = after - len(facts["fleet"])
        out.append("<h2>On order</h2><p%s>You own %d aircraft and have %d on order; %d of the orders replace an aircraft you "
                   "own. Once every order is delivered and the aircraft they replace are sold, the fleet will be %d (%s)%s.</p>" % (
                       ' class="warn"' if after > lim else ' class="muted"', len(facts["fleet"]), len(orders), len(orders) - n_new,
                       after, ("limit %d" % facts["fleet_limit"]) if facts["fleet_limit"] else "no fleet limit",
                       ": over the limit, so the fleet check will sell the weakest aircraft, one per month" if after > lim else "")
                   + table([{"Order": o["order"]["id"], "Type": o["type"]["id"], "Replaces": replaces(o), "Paid": o["paid"],
                             "Ordered": day(o["ordered"]), "Delivery": "1 " + month(o["delivery"]),          # build 74q (to-do 367): the day it arrives
                             "Refund if cancelled": o["refund_if_cancelled"],
                             "Route on delivery": order_route_html(o, facts["route_choices"], back),
                             "": button("cancel_order", "Cancel order", back, hidden("order", o["order"]["id"]),
                                        confirm="Cancel order %s (%s) for a refund of %s?" % (
                                            o["order"]["id"], o["type"]["id"], U.fmt_money(o["refund_if_cancelled"])))}
                            for o in orders], raw=("", "Route on delivery")))
    if parts is not None:
        parts["order"] = "".join(out[:n_order])
        parts["aircraft"] = "".join(out[n_used + 1:n_aircraft]) if facts["fleet"] else '<p class="muted">No aircraft yet.</p>'
        parts["n_aircraft"] = len(facts["fleet"])
        parts["n_idle"] = facts.get("idle_count") or 0
        parts["orders"] = "".join(out[n_aircraft:]) if orders else '<p class="muted">No aircraft on order.</p>'
        parts["n_orders"] = len(orders)
        parts["queue"] = queue_html(facts["queue"], back)
        return parts
    out.append(queue_html(facts["queue"], back))
    return layout("fleet", "Fleet", "".join(out))


# to-do 253: the Route cell's list, fetched when clicked (route_menu) and put in the cell; Escape puts the cell back
ROUTE_PICK_JS = """<script>(function(){document.querySelectorAll('a.rtpick').forEach(function(a){a.addEventListener('click',function(e){
e.preventDefault(); var td=a.parentNode, was=td.innerHTML;
fetch('/route_menu?aircraft='+encodeURIComponent(a.getAttribute('data-ac'))).then(function(r){return r.text();}).then(function(h){
td.innerHTML=h; var s=td.querySelector('select'); if(s){s.focus(); s.addEventListener('keydown',function(k){if(k.key==='Escape') td.innerHTML=was;});}
}).catch(function(){location.href=a.href;});});});})();</script>"""


def order_route_html(o, choices, back):
    """build 74h (to-do 327, Richard 13 Nov 2026: assign-on-order "can be modified in the list of aircraft on order"): an On
    order row's route on delivery, with a list to change it"""
    cur = (o.get("route_on_delivery") or {}).get("id", "")
    r = o.get("replaces")
    # build 75s: an order that replaces an aircraft takes the old one's route unless another is chosen
    none = "the route of %s then" % r["aircraft"]["id"] if r and r.get("still_owned") else "none"
    opts = [("", none)] + [(r["id"], r["label"]) for r in choices]
    if cur and cur not in [r["id"] for r in choices]:
        opts.append((cur, "%s (no longer exists)" % cur))
    # build 75c (Richard 15 Nov 2026: "it is not necessary to require the user to hit [Set] ... the setting is easily
    # changed"): the route is set as soon as it is chosen (the page keeps its place); no Set button
    return ('<form method="post" action="/action" class="inline">%s%s%s%s<noscript><button>Set</button></noscript></form>%s' % (
        hidden("do", "order_route"), hidden("back", back), hidden("order", o["order"]["id"]),
        select("route", opts, cur, 'onchange="this.form.submit()" title="set as soon as you choose it"'),
        # build 74t (to-do 377): a rival arrived on the route since
        ' <span class="warn">&#9888; %s</span>' % esc(o["rival_note"]) if o.get("rival_note") else ""))


def idle_advice_html(a, notes=None):
    """to-do 307 (Richard 13 Nov 2026: "suggesting the most profitable route for each aircraft ... has to handle the
    situation where there is NO profitable route"): the Note cell of an aircraft without a route"""
    i = a["idle"]
    notes = notes or CellNotes()
    typ = a["type"]["id"]
    fm = U.fmt_money
    wait = i.get("rights_waiting") or []
    soon = (" Your landing rights at %s become usable on %s." % (
        " and ".join("%s (%s)" % (esc(w["airport"]["id"]), esc(day(w["usable"]))) for w in wait[:3]), "those dates") if len(wait) > 1
        else " Your landing rights at %s become usable on %s." % (esc(wait[0]["airport"]["id"]), esc(day(wait[0]["usable"])))) if wait else ""
    if i["best_kind"] == "off":
        # to-do 332: Route advice off
        return ('<b>&#9888; Idle.</b> It costs %s per month and sells for %s. %s%s' % (
            esc(fm(i["ownership"])), esc(fm(a["sale_value"])), notes.ref(
                "Idle: an aircraft without a route costs its ownership standing on the ground. Put it on a route (click "
                "none in its Route column; Try a route, on Reports, Routes considered, tells what a route you name would "
                "earn) or sell it for its sale value."), soon))
    if i["best_kind"] is None:
        return ('<b>&#9888; Idle.</b> None of your routes, and no pair of your airports, is within a %s\'s range (%s mi) yet.%s%s'
                % (esc(typ), "{:,}".format(i["range"]), soon, "" if wait else " Sells for %s. %s" % (esc(fm(a["sale_value"])), notes.ref(
                    "Out of range: buy landing rights at an airport within range of one you hold (Airports page), or sell "
                    "the aircraft."))))
    where = ("your route %s" % esc(i["best_route"]["label"])) if i["best_kind"] == "route" else (
        'a new route %s %s' % (esc(i["best_pair"]), notes.ref(
            "A new route: make it on Reports, Routes considered (or Create a route on the Routes page), then put the "
            "aircraft on it here.")))
    if i["profitable"]:
        return '<b>&#9888; Idle.</b> Best place for it now: %s, about %s per month more profit.' % (where, esc(fm(i["best_profit"])))
    loss = -i["best_profit"]
    tail = (" Idle it costs %s. %s" % (esc(fm(i["ownership"])), notes.ref(
        "Still worth flying: a loss on a route smaller than what the aircraft costs standing idle (its ownership per month) "
        "means flying it there still beats leaving it on the ground."))) if loss < i["ownership"] else (
        " Selling it would bring %s." % esc(fm(a["sale_value"])))
    return ('<b>&#9888; Idle. No route would earn a profit with it now.</b> The best of the %d places tried, %s, would lose '
            'about %s per month.%s' % (i["options_valued"], where, esc(fm(loss)), tail))


def route_change_html(a, back="/fleet"):
    """to-do 265 (Richard 13 Nov 2026: he pressed Assign and the route still read none): the route change asked for and not
    yet made, after the route the aircraft flies now, with a Cancel button while it is still in today's queue"""
    c = a.get("route_change")
    if not c:
        return ""
    what = ("to %s %s" % (c["route"]["label"], c["when"])) if c["assign"] else "taken off its route %s" % c["when"]
    cancel = ('<form method="post" action="/action" class="inline">%s%s%s<button title="cancel this change">Cancel</button></form>' % (
        hidden("do", "cancel"), hidden("qid", c["qid"]), hidden("back", back))) if c["qid"] else ""
    return ' <span class="warnline" style="white-space:normal">&#8594; %s</span> %s' % (esc(what), cancel)


def page_route_menu(q):
    """to-do 253 (Richard 11 Nov 2026): the Fleet page's Route cell, clicked: the routes the aircraft may join (as its window
    lists them, with any repositioning flight first) and Assign / Take off route, as a piece of the page"""
    from ..pages.windows import data_aircraft_details
    a, _buttons = data_aircraft_details(q)
    if not a.get("yours"):
        return '<span class="warn">not one of your aircraft</span>'
    aid = a["aircraft"]["id"]
    rts = []
    for m in a["routes_it_may_join"]:
        label = m["label"] + (" (starts at the end of today)" if m["starts_end_of_today"] else "")
        fx = m["repositioning_first"]
        if fx:
            label = "%s (repositioning flight %s first, about %s)" % (label, "-".join(fx["stops"]), U.fmt_money(fx["cost"]))
        rts.append((m["route"]["id"], label))
    cur = a["route"]["id"] if a["route"] else ""
    # to-do 271 (Richard 13 Nov 2026): picking a route assigns it at once, so there is no Assign button; the list always
    # opens at "choose a route" (the last route chosen marked), so any route picked, that one too, is a change
    last = a["last_route"] or ""
    rts = [(r, lab + (" (last route)" if r == last and r != cur else "") + (" (its route now)" if r == cur else "")) for r, lab in rts]
    off = ('<form method="post" action="/action" class="inline">%s%s%s<button>Take off route</button></form>' % (
        hidden("do", "unassign"), hidden("back", "here"), hidden("aircraft", aid))) if cur else ""
    # to-do 331 (Richard 13 Nov 2026): for an aircraft without a route, the route its Note recommends is first in the list
    # and already chosen, so the list opens on it; an Assign button beside it takes it (picking any other route still
    # assigns at once). A recommended new route, not made yet, is named under the list with its link instead.
    rec_id, rec_note = "", ""
    if not cur:
        from ..pages.fleet import idle_advice
        b = idle_advice(ensure_player()).get(aid)
        if b and b["Profit"] is not None and b["Profit"] > 0:
            if b["Kind"] == "route" and any(r == b["Route"] for r, _ in rts):
                rec_id = b["Route"]
                lab = next(l for r, l in rts if r == rec_id)
                rts = [(rec_id, "\u2605 %s, recommended: about %s per month" % (lab, U.fmt_money(b["Profit"])))] + \
                      [(r, l) for r, l in rts if r != rec_id]
            elif b["Kind"] == "new" and b.get("Pair"):
                rec_note = (' <span class="muted">\u2605 recommended: a new route %s, about %s per month '
                            '(make it on <a href="/reports?report=Considered&amp;best=1">Reports, Routes considered</a>)</span>' % (
                                esc(b["Pair"]), esc(U.fmt_money(b["Profit"]))))
    take = ('<button title="assign the recommended route (or the route chosen in the list)">Assign</button>'
            if rec_id else "")
    return ('<form method="post" action="/action" class="inline" autocomplete="off">%s%s%s%s %s</form> %s%s' % (
                hidden("do", "assign_route"), hidden("back", "here"), hidden("aircraft", aid),
                select("route", ([] if rec_id else [("", "choose a route")]) + rts, rec_id,
                       'onchange="if(this.value) this.form.submit()" '
                       'title="picking a route assigns it at once"'), take, off, rec_note))


def layout_invite_html(inv):
    """to-do 244 (Richard, 10 Nov 2026): once the airline's newest type flies enough routes for a reliable study, a link to
    the Routes page's switch for the half-yearly cabin layout studies (off by default), with a hover note"""
    if not inv:
        return ""
    tip = ("You fly the %s on %d routes, enough for a reliable cabin layout study. Turn on Cabin layout studies (Routes page, "
           "Market study) and on 1 January and 1 July the airline buys a detailed study (%s now) and takes the first / "
           "economy / cargo split that earns most over those routes as its default split for the aircraft it buys. Aircraft "
           "already flying keep their cabins. Off by default." % (inv["type"], inv["routes"], U.fmt_money(inv["cost"])))
    return ' &middot; <a href="/routes#layoutstudies" title="%s">Cabin layout studies</a>' % esc(tip)


def market_research_link(p):
    """build 66 (to-do 214, Richard): by Make default split on the Fleet page's Order an aircraft panel, a link to the
    Routes page's Market study and an Explanation box on the cabin layouts every study ends with (to-do 212), with the
    layouts of the airline's latest study when it has one"""
    from .. import market as MK
    last = next((st for st in MK.studies(p) if st.get("Layouts")), None)
    html = ('<p>A <b>market study</b> (at the bottom of the Routes page) measures how many people want to travel between any '
            'two cities. A quick study costs %s, a detailed one %s. Every study also ends with <b>Cabin layouts</b>: for each '
            'type you fly or can order within six months, the share of first class, economy and cargo (first / economy / '
            'cargo) that would earn most, next to what your own layout earns. One table is for the two cities the study '
            'names (your busiest route that flies them, with the aircraft on it now, or else a new nonstop route between '
            'them, with as many aircraft as Try a route picks), one for your busiest route (the route that carried most '
            'last month, at its fares and with as many aircraft as fly it now). Set that layout in the boxes here, then '
            'press <i>Make default split</i> or <i>Order</i>.</p>' % (esc(U.fmt_money(MK.cost("quick"))),
                                                                     esc(U.fmt_money(MK.cost("detailed")))))
    if last:
        a, b = last["Pair"]
        html += '<p class="muted">From your latest study (%s-%s, %s):</p>%s' % (
            esc(a), esc(b), esc(U.date_string(last["Date"])), study_layouts_html(last["Layouts"], last.get("PairLayouts")))
    else:
        html += '<p class="muted">You have bought no study since build 65b, so there are no layouts to show yet.</p>'
    return ('<a href="/routes#study" title="Market study on the Routes page: its cabin-layout table tells which first / economy '
            '/ cargo split earns most on your busiest route">Market research</a> %s' % explanation_box(
                "xlayouts", "Market research and cabin layouts", html))


def study_layouts_html(L, P=None):
    """build 65b (to-do 212, Richard): the study's cabin layouts on the airline's busiest route (market.layout_study);
    build 71 (to-do 233): and on the pair it names (market.pair_layout_study)"""
    out = ""
    for title, note, cols, rows, tail in pair_layout_parts(P, L) + study_layout_parts(L, P):
        out += ("<h3>%s</h3>" % esc(title)) if title else ""
        out += '<p class="muted">%s</p>' % esc(note) if note else ""
        out += table(rows, cols) if rows else ""
        out += '<p class="muted">%s</p>' % esc(tail) if tail else ""
    return out
