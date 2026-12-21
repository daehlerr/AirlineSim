"""to-do 239 part 2: the routes view, moved from web.py (the server keeps the shared pieces)"""
import re
import urllib.parse

from .. import data as D
from .. import pricing as PR
from .. import util as U
from .. import ways as WY
from ..web import (aircraft_window_link, button, esc, explanation_box, fmt_cell, hidden, layout, pop, select, shown_if, study_file_name, study_head, study_parts, table)
from .common import FLOW_NOTE, CellNotes, choice_label, city_names, day, flow_part_html, queue_html, route_tag, try_html


def price_str(x):
    return ("%.2f" % x) if x < 100 else ("%d" % round(x))


def route_card_link(rid, text=None):
    """build 39 (38.2): a route id in the Routes page tables goes to that route's card (rename, prices, spacing) further down;
    build 75l (to-do 420): the link names the route with its airports (text, "R0117 (BOS-LAX)")"""
    return '<a href="/routes?route=%s#route-card" title="this route\'s card: rename, optimize, spacing, fares">%s</a>' % (
        esc(rid), esc(text or rid))


# to-do 521 (Richard 7 Dec 2026: "an enormous, solid block of unreadable text ... distinguish column headings from the text
# that describes their contents"): one entry per column, in the table's order, its heading in bold; then the row colours
OUTLOOK_COLUMNS = [
    ("Aircraft now", "Your aircraft on the route."),
    ("Competitors' aircraft", "Other airlines' aircraft on routes that fly any of its city pairs."),
    ("Total", "The two added together."),
    ("Type", "The type the row's figures count: the aircraft on the route, or, for a route with none, the type it is projected "
             "with. When Best share and Most aircraft count another type of yours, that type is named too."),
    ("Projected profit per month", "This month, at the route's fares now, with the aircraft on it now: revenue less handling, "
     "flying cost, departure fees, and ownership of its aircraft. Connecting tickets are not counted, and the other airlines' "
     "fares and flights are taken as they are now. A route with no aircraft shows one aircraft of the type on sale that would do "
     "best on it (or of the type chosen in Type for routes with no aircraft), at the fares Try a route would set, since such a "
     "route keeps reference fares until it flies."),
    ("At optimized fares", "The projected profit with the aircraft on it now, at the fares Optimize prices would set today."),
    ("Last month's profit", "The route's result last month, less one month's ownership of the aircraft on it now."),
    ("Most profitable number of aircraft", "The number of aircraft of the route's type that gives the greatest projected "
     "profit, with that profit. Each number is priced as Try a route prices it (on a route with aircraft, at its fares now when "
     "those do better). When no number earns a profit, it says so and gives the least loss."),
    ("Aircraft to add (minus: too many)", "The most profitable number less the aircraft on the route now: 2 means two more "
     "would earn more, and -2 means two fewer would (0 when no number earns a profit). Click the heading to sort by it, and "
     "again to sort the other way."),
    ("One more aircraft adds per month", "What one more aircraft of the row's type would add to the route's projected profit, "
     "plus or minus (for a route with none, what its first would earn). The green row of each type has the largest."),
    ("Best share of your fleet", "Your aircraft given out one at a time, each to the route of its type where it adds the most "
     "projected profit, while it adds any. Where several together add more per aircraft than one alone (a busy pair where one "
     "aircraft loses but five pay), they go out together. Best share is relative: 0 means a better route exists for each of "
     "your aircraft, not that the route is full."),
    ("Most aircraft still in profit", "The most aircraft the route could have with its projected profit above zero (none when "
     "no number does), each number at the route's fares now or as Try a route would set them, whichever does better."),
]
OUTLOOK_HELP = ('<div style="font-weight:400;font-size:1rem"><p>The columns, from left to right:</p><dl class="olhelp">%s</dl>'
                '<p><b>Row colours</b></p><ul class="olhelp">'
                '<li><span style="background:#ffd83b;color:#1f1f1f">&nbsp;Yellow, &#9660; and a type&nbsp;</span>: more of your '
                'aircraft than the best share. A better route exists for the extra ones, so one of that type could leave.</li>'
                '<li><span style="background:#9be29b;color:#1f1f1f">&nbsp;Green, &#9650; and a type&nbsp;</span>: the best route '
                'for one more aircraft of that type, where it would add the most projected profit now (one row for each type you '
                'own, when one more adds any). Move one there from a yellow row of the same type, or buy one.</li>'
                '<li><span style="background:#c62828;color:#ffffff">&nbsp;Red, &#10006;&nbsp;</span>: more aircraft than the most '
                'still in profit. The route itself would make more with fewer.</li>'
                '<li><b>Grey</b>: a route flown once (an empty or repositioning flight to another route). It ends by itself and '
                'gets no advice.</li></ul>'
                '<p>A figure that is not worked out says why, instead of showing 0.</p>'
                '<style>.olhelp dt{font-weight:700;margin-top:.6em}.olhelp dd{margin:0 0 0 1.2em}.olhelp li{margin:.3em 0}</style></div>') % "".join(
                    '<dt>%s</dt><dd>%s</dd>' % (h.replace("'", "&#39;"), t.replace("'", "&#39;")) for h, t in OUTLOOK_COLUMNS)


def flow_outlook_line(fo):
    """build 73: the Route outlook's flow-model button, or the month it solved and how long it took"""
    if fo is None:
        return ""
    if not fo["asked"]:
        return ('<form method="get" action="/routes#outlook" class="row">%s<button>Add flow model figures</button> <span class="muted">'
                'one solve of the whole month, a few seconds</span></form>' % hidden("flow", "1"))
    if fo.get("error"):
        return '<p class="status err">✖ The flow model could not work this out: %s.</p>' % esc(fo["error"])
    y, m = (int(v) for v in fo["month"].split("-"))
    return '<p class="muted">Flow model: %s, %d days from today, worked out in %.1f s.</p>' % (
        U.date_string([y, m]), fo["days"], fo["seconds"])


def hide_href(rid):
    """to-do 477 (Richard 27 Nov 2026: "[Hide] seems to have no effect"): the Routes page without the Route outlook. A page
    opened with no query gets the one it had last (outlook=1, web.remembered_query), so Hide says outlook=0"""
    return "/routes?" + urllib.parse.urlencode(([("route", rid)] if rid else []) + [("outlook", "0")])


def again_form(back):
    """to-do 477 (Richard 27 Nov 2026: "I want to regenerate the route outlook"): the outlook worked out again from the game
    as it is now, beside the game as always"""
    return ('<form method="post" action="/action" class="row">%s%s<button>Work it out again</button> <span class="muted">from '
            'the game as it is now; it is also worked out again by itself after every change</span></form>' % (
                hidden("do", "outlook_again"), hidden("back", back)))


def bg_line(bg):
    """to-do 475: when the outlook shown was worked out, and whether a newer one is being worked out beside the game (the
    Dashboard, and the Routes page's own script, look for id="embpending" and draw it again a few seconds later)"""
    parts = []
    if bg.get("asof"):
        if bg.get("pending") and bg.get("changed"):
            parts.append("This outlook is from before your last change (the game as it was on %s)." % day(bg["asof"]))
        else:
            parts.append("Worked out from the game as it was on %s, beside the game: the game did not wait for it." % day(bg["asof"]))
    if bg.get("error"):
        parts.append("The new outlook could not be worked out: %s." % esc(bg["error"]))
    elif bg.get("pending"):
        parts.append('<span id="embpending">%s is being worked out beside the game at the lowest priority%s; it appears here '
                     'by itself when it is ready.</span>' % (
                         "The new one" if bg.get("asof") else "The Route outlook",
                         " (from the game as it was on %s)" % day(bg["working_from"]) if bg.get("working_from") and not bg.get("changed") else ""))
    return '<p class="muted">%s</p>' % " ".join(parts)


# to-do 475: the Routes page looks every 2 seconds whether the new outlook is ready, and then draws itself again, keeping its
# place; not while you are typing or choosing on the page
OUTLOOK_POLL_JS = r"""<script>(function () {
  if (window.asEmbed || !document.getElementById('embpending')) return;
  var touched = 0;
  ['keydown', 'input', 'change', 'mousedown', 'focusin'].forEach(function (k) {
    document.addEventListener(k, function () { touched = Date.now(); }, true);
  });
  function busy() {
    var a = document.activeElement;
    return Date.now() - touched < 8000 || document.querySelector('select.pickopen') ||
      (a && (a.tagName === 'TEXTAREA' || a.tagName === 'SELECT' || (a.tagName === 'INPUT' && a.type !== 'button' && a.type !== 'submit')));
  }
  function look() {
    fetch(location.pathname + location.search, { cache: 'no-store' }).then(function (r) { return r.text(); }).then(function (t) {
      if (t.indexOf('id="embpending"') < 0 && !busy()) { if (window.asReload) window.asReload(); else location.reload(); }
      else setTimeout(look, 2000);
    }).catch(function () { setTimeout(look, 4000); });
  }
  setTimeout(look, 2000);
})();</script>"""


ROUTE_NAME_JS = """<script>(function(){var f=document.querySelector('form input[name=do][value=create_route]');f=f&&f.form;
if(!f)return;var dl=document.getElementById('rtnames');function upd(){var s=[];f.querySelectorAll('select[name^=stop]').forEach(
function(e){if(e.value)s.push(e.value);});dl.innerHTML='';if(s.length){var o=document.createElement('option');o.value=s.join('-');
dl.appendChild(o);}}f.addEventListener('change',upd);upd();})();</script>"""



# to-do 533 (Richard 8 Dec 2026): a route's Keep last switch (off unless ticked): no policy order takes its last aircraft
# off it or deletes it, so a skeleton network stays flown for coverage
KEEP_LAST_TIP = ("Keep last: while ticked, no policy order takes this route's last aircraft off it (move, sale or trade-in), "
                 "changes its stops, or deletes the route, so it keeps its structure, for example a skeleton network for "
                 "coverage. Unticked, the policy may change its stops, take every aircraft off it, and delete it once it is "
                 "empty, whether you made it or the policy did.")
KEEP_LAST_BOX = ('<label title="%s"><input type="checkbox" name="keep_last" value="1"> Keep last</label>' % KEEP_LAST_TIP)


def keep_last_form(rid, on, back):
    """the Keep last tick box of a row of Your routes: ticking or unticking it sends the change at once"""
    return ('<form method="post" action="/action" style="display:inline">%s%s%s<input type="checkbox" name="on" value="1"%s '
            'title="%s" aria-label="Keep last on route %s" onchange="this.form.submit()"></form>' % (
                hidden("do", "route_keep_last"), hidden("route", rid), hidden("back", back), " checked" if on else "",
                KEEP_LAST_TIP, rid))

def page_routes(q, path="/routes", parts=None, facts=None):
    """the Routes page; parts (to-do 520, the Combined page): a dict that gets the page's pieces (create, try_form,
    try_result, advice, routes) instead of a page; path: the page the buttons come back to"""
    from ..pages.routes import data_routes
    if facts is None:
        facts, _buttons = data_routes(q)
    rid = q.get("route", "")
    rs = facts["routes"]
    # build 88: with the Route outlook shown, a button on the page comes back with it shown (the page keeps its place)
    shown_ol = facts.get("outlook") is not None
    back = path + ("?" + urllib.parse.urlencode([(k, v) for k, v in (("route", rid), ("outlook", "1" if shown_ol else ""))
                                                       if v]) if rid or shown_ol else "")
    # to-do 475: the Dashboard's Route outlook panel: the outlook alone, worked out away from the clock once a month
    only_ol = q.get("only") == "outlook"
    # to-do 520 (Richard 7 Dec 2026): the Combined page's Route outlook, in a window of its own with a Close button (win=1)
    win = only_ol and q.get("win") == "1"

    def ol_layout(title, body):
        if win:
            from ..web import details_layout
            # while it is being worked out, the window looks again every 2 seconds (the script names the mark it looks
            # for, so it is added only then)
            return details_layout(title, body + (OUTLOOK_POLL_JS if 'id="embpending"' in body else ""))
        return layout("routes", title, body)
    if only_ol:
        from .. import web as WB
        back = "/routes?only=outlook" + ("&embed=1" if getattr(WB.EMBED, "on", False) else "") + ("&win=1" if win else "")
        if not rs:
            return ol_layout("Route outlook", "<p>You have no routes yet, so there is no Route outlook.</p>")
        if facts["outlook"].get("rows") is None:
            return ol_layout("Route outlook", bg_line(facts["outlook"]["bg"]))
    stop_opts = [("", "-")] + [(a["id"], a["id"]) for a in facts["stops_usable"]]
    out = ["<h2>Create a route (airports where you have usable landing rights)</h2>",
           '<form method="post" action="/action" class="card">%s%s<div class="row">%s %s</div><div class="row">Name <input name="name" size="18" list="rtnames" autocomplete="off" placeholder="the airports, if left empty"><datalist id="rtnames"></datalist> %s <button>Create</button></div></form>' % (
               hidden("do", "create_route"), hidden("back", back),
               select("type", [("Periodic", "Periodic (repeat)"), ("Finite", "Finite (once)")]),
               " ".join(select("stop%d" % k, stop_opts) for k in range(1, facts["most_stops"] + 1)), KEEP_LAST_BOX)]
    # to-do 476 (Richard 27 Nov 2026): the first name suggested is the airports in order (NYC-GOH-LON-GOH), the name a route
    # made without one gets; the browser's own list of names typed before is turned off so it cannot come first
    out.append(ROUTE_NAME_JS)
    n_create = len(out)
    # build 54 (to-do 84): Try a route; build 56 (to-do 83) moved it to Reports, Routes considered; build 57 (to-do 167,
    # Richard): it is back here, by the form that creates a route, and stays on Routes considered too
    tried = try_html(facts["try"], q.get("try", "").strip(), "/routes#try" if parts is None else path, PR.connecting_in_estimates_q(),
                     hidden_fields=())
    n_try = len(out)
    out.append(tried)
    from .. import advice as ADV
    if ADV.shown():
        out.append('<p class="muted">The best new routes between your airports%s are on '
                   '<a href="/reports?report=Considered#best">Reports, Routes considered</a>.</p>' % (
                       ", and what your policy weighed this month," if WY.page_shown("policy") else ""))
    else:
        # build 74t (to-do 378, naive bots: with Route advice off, the bots that bought the route study early won 3 of 3)
        out.append('<p class="muted">Route advice is off: try the pairs you think best above, or <a href="/reports?report='
                   'Considered#best">buy a route study</a> (Reports, Routes considered), which ranks the best new routes '
                   'between your airports for the types that would arrive in time.</p>')
    pend = facts["rights_not_usable_yet"]
    if pend:
        out.append('<p class="warn">Landing rights not usable yet (routes cannot use them until then): %s</p>' % esc(
            ", ".join(a["id"] + " from " + day(a["usable_from"]) for a in pend)))
    pr = facts["routes_starting_end_of_today"]
    if pr:
        from ..web import next_day_words
        out.append('<p class="warn">&#9203; Waiting to be created at the end of today (' + next_day_words() + '): %s. They are '
                   'listed in Your routes below, marked &#9203; waiting.</p>' % esc(
            "; ".join(route_tag(r["route"]) for r in pr)))
    n_routes = len(out)
    out.append("<h2>Your routes</h2>")
    # build 58 (Richard 5 Nov): a route made by hand that keeps losing money is flagged, never changed by the policy;
    # to-do 533 (Richard 8 Dec 2026): a route whose last aircraft Keep last keeps, instead
    losing = facts["losing_by_hand"]
    if losing:
        out.append('<p class="warn" id="handlosing">&#10006; Keep last on and losing money (Trim losers keeps their last aircraft: change '
                   'them, untick Keep last, or delete them): %s</p>' % esc("; ".join(
                       "%s, %d month%s in a row, last month %s" % (
                           route_tag(r["route"]), r["months"],
                           "s" if r["months"] != 1 else "", U.fmt_money(r["last_month"]))
                       for r in losing)))
    # build 62 (to-do 191, Richard): one row per route, its legs summed; each leg, its fares and the through tickets are in
    # the route's Details window
    rows = []
    for r in rs:
        r_id = r["route"]["id"]
        rows.append({"Route": route_card_link(r_id, route_tag(r["route"])), "Name": r["name"], "Stops": "-".join(r["stops"]),
                     "Legs": r["legs"], "Miles": r["miles"],
                     "Aircraft": " ".join(aircraft_window_link(a["id"]) for a in r["aircraft"]),
                     "Keep last": keep_last_form(r_id, r.get("keep_last"), back),
                     "Details": pop("/route_details?" + urllib.parse.urlencode({"route": r_id, "period": "LastMonth"}), "details", "routedetails")})
    # to-do 419 (Richard 18 Nov 2026: "I cannot find it in the list of my routes"): a route asked for today is a row too,
    # marked waiting, with Cancel, until it is made at the end of today
    for r in pr:
        rows.append({"Route": "%s &#9203; waiting" % esc(route_tag(r["route"])), "Name": r["name"], "Stops": "-".join(r["airports"]),
                     "Legs": "-", "Miles": "-",
                     "Aircraft": " ".join(aircraft_window_link(a["id"]) for a in r.get("aircraft", [])), "Keep last": "",
                     "Details": "made at the end of today " + (button("cancel", "Cancel", path, hidden("qid", r["qid"]),
                                                                       attrs='title="take back the new route before it is made"')
                                                                if r.get("qid") else ""),
                     "_class": "waitrow", "_title": "asked for today: made at the end of today"})
    routes_table = table(rows, raw=("Route", "Aircraft", "Keep last", "Details"))
    if parts is not None:
        cut = tried.find("</form>") + len("</form>")
        parts["create"] = "".join(out[:n_create])
        parts["try_form"] = tried[:cut]
        parts["try_result"] = tried[cut:]
        adv = "".join(out[n_try + 1:n_routes])
        # Richard 8 Dec 2026 (the Combined page on his 14-inch laptop): the route advice note behind a [?] button
        m = re.search(r'<p class="muted">((?:Route advice is off|The best new routes).*?)</p>', adv, re.S)
        parts["advice_note"] = m.group(1) if m else ""
        parts["advice"] = adv.replace(m.group(0), "", 1) if m else adv
        parts["routes"] = "".join(out[n_routes + 1:]) + (routes_table if rows else '<p class="muted">No routes yet.</p>')
        parts["n_routes"] = len(rows)
        return parts
    if not rs:
        out.append(routes_table)
    if rs and not shown_ol:
        # build 88 (Richard 27 Nov 2026: "please do NOT generate the Route outlook unless the player asks for it"): a
        # button asks for it
        out.append(routes_table)
        out.append('<h3 id="outlook">Route outlook</h3><form method="get" action="/routes" class="row">%s%s<button>Show the Route '
                   'outlook</button> <span class="muted">projected profit per month, the best number of aircraft and the best share '
                   'of your fleet for each route; it takes a few seconds, since each route is projected with many numbers of '
                   'aircraft</span></form>' % (hidden("outlook", "1"), hidden("route", rid) if rid else ""))
        if WY.page_shown("dashboard"):
            # to-do 475 (Richard 27 Nov 2026): the outlook kept in view in the Dashboard's own window, worked out once a month
            # away from the clock, while this window is used for the Fleet page
            from ..pages import dashboard as PD
            out.append('<p class="muted">Or keep it in view while you work on other pages: <a href="/dashboard?add=%s" '
                       'onclick="var x = window.open(this.href, \'%s\', \'width=1400,height=900\'); if (x) { x.focus(); return false; }">'
                       'the Route outlook on the Dashboard, in its own window</a>, worked out once a month without the clock '
                       'waiting for it.</p>' % (urllib.parse.quote(PD.OUTLOOK_PANEL, safe="/"), PD.WINDOW_NAME))
    if rs and shown_ol and facts["outlook"].get("rows") is None:
        # to-do 475: the outlook is being worked out beside the game; the page draws itself again when it is ready
        out.append(routes_table)
        out.append('<h3 id="outlook">Route outlook <a href="%s" class="muted" style="font-size:80%%;font-weight:normal" '
                   'title="the page without the Route outlook">Hide</a></h3>%s%s' % (
                       esc(hide_href(rid)), bg_line(facts["outlook"]["bg"]),
                       OUTLOOK_POLL_JS))
    elif rs and shown_ol:
        # build 34 (to-do 33): projected monthly profit at today's fares and aircraft, beside last month's, and how many
        # aircraft each route should have (projections assume the other airlines' fares and flights stay as they are)
        ol = facts["outlook"]
        # build 62 (to-do 189, Richard): the type a route with no aircraft is projected with, remembered between runs
        otype = ol["type"]
        onote = ""
        if ol["type_asked"] != otype:
            onote = ' <span class="muted">(%s is not on sale now, so the best of your own types is used)</span>' % esc(ol["type_asked"])
        oform = ('<form method="post" action="/action" class="row" onchange="this.submit()">%s%sType for routes with no aircraft %s%s '
                 '<span class="muted">(%s)</span></form>' % (
                     hidden("do", "outlook_type"), hidden("back", back),   # build 75d: no #outlook (the page keeps its place)
                     select("type", [("yours", "best of your types (%s)" % (", ".join(ol["your_types"]) or "none yet")),
                                     ("best", "best on sale")] + [(x, x) for x in ol["types"][2:]], otype), onote,
                     # to-do 416 (Richard 17 Nov 2026): one type chosen, every column counts that type only
                     ("every column counts %ss only: Best share counts your %ss, and a route flown by other types is not "
                      "worked out; its own aircraft and Projected profit stay as they are" % (esc(otype), esc(otype)))
                     if otype not in ("yours", "best") else
                     "not a filter: routes you fly keep their own aircraft; the Type column names the type each row counts"))
        orows = []
        # build 74zb (Richard 14 Nov 2026): the notes that repeated down the columns, once each, in a box beside Your routes
        notes = CellNotes()
        cell = lambda k, v: esc(fmt_cell(k, v))
        for x in ol["rows"]:
            r_id = x["route"]["id"]
            n = x["aircraft_now"]
            if x["once"]:
                # build 39 (38.8): a route flown once (an empty flight to another route, or a repositioning flight) ends
                # by itself: no advice and no mark, only the row, greyed
                na = "no advice " + notes.ref("Flown once: a route flown once (an empty flight to another route, or a "
                                              "repositioning flight) ends by itself when flown, so it gets no advice.")
                orows.append({"_class": "once", "_title": "flown once; deleted or left when flown", "Route": route_card_link(r_id, route_tag(x["route"])),
                              "Name": x["route"]["name"], "Type": ", ".join(x.get("types_now") or []) or "-", "Aircraft now": n, "Competitors' aircraft": x["competitors_aircraft"],
                              "Total": x["total"], "Projected profit per month": "once: ends when flown", "Last month's profit": None,
                              "At optimized fares": na, "Flow model profit per month": "-",
                              "Most profitable number of aircraft": na, "Aircraft to add (minus: too many)": na,
                              "One more aircraft adds per month": na,
                              "Best share of your fleet": na, "Most aircraft still in profit": na})
                continue
            if n:
                proj = cell("Projected profit per month", x["projected_profit"])
            elif x.get("out_of_range"):
                lg = x["longest_leg"]
                proj = "cannot fly it (leg %s-%s %s mi) " % (esc(lg["from"]["id"]), esc(lg["to"]["id"]), "{:,.0f}".format(lg["miles"])) + notes.ref(
                    "Cannot fly it: the longest leg is beyond the range of %s (%s mi), the type for routes with no aircraft "
                    "(the box above this table)." % (otype, "{:,.0f}".format(D.aircraft_type(otype)["Range"])))
            else:
                # build 36 (to-do 53): a route with no aircraft shows one aircraft of the type on sale that does best on it;
                # build 62 (to-do 189, Richard): or of the type chosen in Projected with
                # build 74h (to-do 322): by default the best of your own types; one of another type says so
                proj = ("%s with 1 %s%s" % (esc(U.fmt_money(x["projected_profit"])), esc(x["projected_with"]["id"]),
                                             (" " + notes.ref("None of your types can fly it, so it is projected with the type "
                                                              "on sale that does best on it.")) if x.get("projected_not_yours") else "")
                        if x["projected_with"] else "no type in range")
            # build 37 (to-do 69): amber when the route has more of your aircraft than its best share, red when it also has
            # more than the most still in profit
            # build 38 (Richard's 37.3): strong colours, and a mark in Aircraft now so the row is told without colour too
            mark, now = {}, n
            if x["mark"] == "too_many":
                mark = {"_class": "toomany", "_title": "more aircraft than the most still in profit: the route itself would make more with fewer"}
                now = "%d &#10006;" % n
            elif x["mark"] == "over_best_share":
                # build 75k (to-do 411, Richard 17 Nov 2026): a downward arrowhead (one could leave), with the type to move
                mark = {"_class": "over", "_title": "more of your aircraft than its best share: a better route exists for the "
                                                    "extra ones (a %s could move to the green %s row, marked \u25b2)" % (x["advice_type"], x["advice_type"])}
                now = "%d &#9660; %s" % (n, esc(x["advice_type"] or ""))
            elif x.get("add_here"):
                # build 75k (to-do 411): green with an upward arrowhead: the best route for one more aircraft of its type
                mark = {"_class": "addhere", "_title": "the best route for one more of your %ss: it would add %s per month" % (
                    x["advice_type"], U.fmt_money(x["add_gain"]))}
                now = "%d &#9650; %s" % (n, esc(x["advice_type"]))
            # to-do 262 (Richard 13 Nov 2026, GENERAL RULE: if something is not worked out, say so; never a default zero)
            at = x["advice_type"]
            if n:
                opt = esc(U.fmt_money(x["optimized_profit"]))
            else:
                opt = "not worked out " + notes.ref("Not worked out: the route has no aircraft on it, so it has no fares to "
                                                    "optimize. Its Projected profit is priced as Try a route prices it.")
            bc = x.get("best_count")
            if bc is None:
                best_n = "not worked out " + notes.ref("Not worked out: %s." % x.get("best_count_why", "no type in range"))
            elif bc["profit"] > 0:
                best_n = esc("%d %s: %s" % (bc["aircraft"], bc["type"]["id"], U.fmt_money(bc["profit"])))
            else:
                best_n = esc("none (least loss: %d %s at %s) " % (bc["aircraft"], bc["type"]["id"], U.fmt_money(bc["profit"]))) + notes.ref(
                    "None earns a profit: no number of aircraft of the route's type earns a profit on it; the figure is "
                    "the number that loses least, and its loss.")
            # build 75g (Richard 15 Nov 2026): how many aircraft to add for the most profitable number (minus: how many too
            # many), a plain number so the table sorts by it, either way
            if bc is None:
                add = "not worked out " + notes.ref("Not worked out: %s." % x.get("best_count_why", "no type in range"))
            else:
                add = "%d" % ((bc["aircraft"] if bc["profit"] > 0 else 0) - n)
                if bc.get("last_sale") and bc["profit"] > 0 and bc["aircraft"] > n:
                    # to-do 437 (Richard 22 Nov 2026): a type no longer on sale is counted all the same, and the note says so
                    add += " " + notes.ref("No longer on sale: the %s was last on sale in %d, so no more can be ordered; the "
                                           "count is for %ss all the same. A type on sale may do as well (Try a route)."
                                           % (bc["type"]["id"], bc["last_sale"], bc["type"]["id"]))
            no_type = (lambda: "not worked out " + notes.ref("Not worked out: %s." % x.get("best_count_why", "no type in range")))
            if not at:
                share = no_type()   # no type can fly the route (build 74za): nothing to count
            elif not x["owned_of_type"]:
                share = "not worked out " + notes.ref("Not worked out: you have no %s, the type Best share counts on the "
                                                      "route (Type column)." % at)
            elif x["best_share"] == 0 and x["next_gain"] <= 0:
                share = esc("0: one would lose %s per month " % U.fmt_money(-x["next_gain"])) + notes.ref(
                    "0, one would lose: one more of your aircraft of the type Best share counts (Type column) would lose "
                    "money on this route; the figure is how much per month.")
            elif x["best_share"] == 0 and n and x["mark"] == "over_best_share":
                # build 75k (to-do 411, Richard's 1947 save: R0006 said "0: one would add $33,239" beside one too many): the
                # aircraft already there earns that, and the green row of its type earns more
                share = esc("0: one there adds %s per month; more on the green %s row " % (
                    U.fmt_money(x["next_gain"]), x["advice_type"])) + notes.ref(
                    "0, more on the green row: the first aircraft of this type on this route adds what is shown per month, but "
                    "on the route marked green with the same type (\u25b2) one adds more, so your aircraft of this type do "
                    "better there: one could move from here (\u25bc) to there.")
            elif x["best_share"] == 0:
                share = esc("0: one would add %s per month " % U.fmt_money(x["next_gain"])) + notes.ref(
                    "0, one would add: your aircraft of the type Best share counts (Type column) each add more on other "
                    "routes; the figure is what one more would add on this route per month.")
            else:
                share = cell("Best share of your fleet", x["best_share"])
            # build 75k (Richard 17 Nov 2026): on every row, what one more aircraft of the row's type would add to the route as
            # it is now, plus or minus
            if not at or x.get("add_gain") is None:
                more = no_type()
            else:
                more = U.fmt_money(x["add_gain"])
            most = cell("Most aircraft still in profit", x["most_in_profit"]) if x["most_in_profit"] else no_type() if not at else "none " + notes.ref(
                "None: no number of aircraft of the type Most aircraft counts (Type column) earns a profit on this route.")
            # to-do 266 (Richard 13 Nov 2026: he took Projected with DC-4 for a filter): the type each row counts, and the
            # type Best share and Most aircraft count when that is another one (the best type you own, for a route with none)
            tnow = ", ".join(x["types_now"]) if x["types_now"] else (x["projected_type"] or "none in range")
            ttxt = tnow if (not at or at in x["types_now"] or at == x["projected_type"]) else "%s (Best share and Most aircraft: your %ss)" % (tnow, at)
            orows.append(dict(mark, **{"Route": route_card_link(r_id, route_tag(x["route"])), "Name": x["route"]["name"], "Type": ttxt,
                          "Aircraft now": now, "Competitors' aircraft": x["competitors_aircraft"], "Total": x["total"],
                          "Projected profit per month": proj, "At optimized fares": opt, "Last month's profit": x["last_month_profit"],
                          "Flow model profit per month": U.fmt_money(x["flow_profit"]) if x.get("flow_profit") is not None else "-",
                          "Most profitable number of aircraft": best_n, "Aircraft to add (minus: too many)": add,
                          "One more aircraft adds per month": more,
                          "Best share of your fleet": share, "Most aircraft still in profit": most}))
        # build 37 (to-do 65): aircraft not on a route yet (Aircraft now counts only those on the route; Best share counts them too)
        loose = ol["not_on_a_route"]
        loose_html = ('<p>Not on a route yet: %s. <span class="muted">Best share counts them; Aircraft now does not.</span></p>' % ", ".join(
            "%s %s at %s" % (aircraft_window_link(a["aircraft"]["id"]), esc(a["type"]), esc(a["location"]["id"])) for a in loose)) if loose else ""
        # build 73 (flow model F1): the flow model's column, on request
        fo = ol.get("flow")
        shown_flow = bool(fo and fo["asked"] and not fo.get("error"))
        keys = [k for k in (orows[0] if orows else {}) if not k.startswith("_") and (shown_flow or k != "Flow model profit per month")] or None
        # build 74zb (Richard 14 Nov 2026): the notes box to the right of Your routes, just above the Route outlook
        ol_start = len(out)
        if only_ol:
            out.append((bg_line(ol["bg"]) if ol.get("bg") else "") + (notes.box("Route outlook notes") if notes.texts else ""))
        else:
            out.append('<div class="notesbeside"><div>%s</div>%s</div>' % (routes_table, notes.box("Route outlook notes"))
                       if notes.texts else routes_table)
        out.append('<h3 id="outlook">Route outlook %s <a href="%s" class="muted" style="font-size:80%%;font-weight:normal" '
                   'title="the page without the Route outlook">Hide</a></h3>' % (explanation_box("xoutlook", "Route outlook", OUTLOOK_HELP + (
                   '<p>Flow model profit per month (Enhanced Game and Analytical Tool, on request): the route\'s profit in the flow '
                   'model\'s month, the whole network solved at once, connecting tickets included (their revenue split between the '
                   'routes they ride by miles). Choose a route below for what it adds to your airline as a whole.</p>' + FLOW_NOTE
                   if fo is not None else "")), esc(hide_href(rid)))
                   + (bg_line(ol["bg"]) + OUTLOOK_POLL_JS if ol.get("bg") and not only_ol else "")
                   + ("" if only_ol and not win else again_form(back)) + oform + flow_outlook_line(fo) + table(orows, raw=("Route", "Aircraft now", "Projected profit per month", "At optimized fares",
                                                     "Most profitable number of aircraft", "Aircraft to add (minus: too many)", "One more aircraft adds per month", "Best share of your fleet",
                                                     "Most aircraft still in profit"), keys=keys) + loose_html)
        if only_ol:
            # the panel has no Hide link and no flow-model button: both would draw the Routes page itself, with the clock waiting
            body = re.sub(r' <a href="[^"]*" class="muted" style="font-size:80%;font-weight:normal" title="the page without the '
                          r'Route outlook">Hide</a>', "", "".join(out[ol_start:]))
            body = re.sub(r'<form method="get" action="/routes#outlook".*?</form>', "", body, flags=re.S)
            return ol_layout("Route outlook", body)
    out.append('<form method="get" action="/routes" class="row">%sRoute %s <button>Choose</button> <span class="muted">Choose a route to '
               'rename it, optimize or compare its prices, space its aircraft evenly (or not), and set its fares by hand.</span></form>' % (
        hidden("outlook", "1") if shown_ol else "", select(
            "route", [("", "choose")] + [(r["route"]["id"], choice_label(r["route"])) for r in rs], rid)))
    c = facts.get("card")
    if c:
        rf = hidden("route", rid)
        # build 39 (38.2): the card's forms came back to the card (#route-card); build 75d (UI check, 15 Nov 2026): the page
        # keeps its place by itself since build 74y, and the anchor made it jump, so they come back to the same address
        cb = back
        out.append('<div class="card" id="route-card"><h3 style="margin-top:0">Route %s %s <a href="#outlook" class="muted" style="font-size:80%%;font-weight:normal">'
                   'back to the outlook</a></h3><form method="post" action="/action" class="row">%s%s%sNew name for this route <input name="name" value="%s"> <button>Rename</button></form>' % (
            esc(rid), esc("-".join(c["stops"]) + " (%s)" % city_names(c["stops"])), hidden("do", "rename_route"), hidden("back", cb), rf, esc(c["route"]["name"])))
        # build 73 (flow model F1): what the route adds to the airline as a whole
        out.append(flow_part_html(c.get("network_effect"), ("/routes", [("route", rid), ("routeflow", "1")]),
                                  "What this route adds (flow model)"))
        out.append('<div class="row">%s <a href="%s&compare=1#compare">Compare prices</a></div>' % (
            button("optimize_route", "Optimize prices now", cb, rf), back))
        out.append('<form method="post" action="/action" class="row" onchange="this.submit()">%s%s%s<label><input type="checkbox" name="on" value="1"%s> '
                   'Space aircraft evenly</label> <span class="muted">An aircraft waits at each airport until the route\'s last other '
                   'departure from there left at least one full trip around the route (about %.1f days for a %s) divided by the number of aircraft '
                   'on the route (%d) ago, so that they do not fly bunched together.</span></form>' % (
                       hidden("do", "route_spacing"), hidden("back", cb), rf, " checked" if c["spacing"] else "",
                       c["cycle_days"], c["cycle_type"], c["aircraft"]))
        # build 39 (to-do 50): an express route gives its end-to-end passengers seats first
        if c["express_possible"]:
            out.append('<form method="post" action="/action" class="row" onchange="this.submit()">%s%s%s<label><input type="checkbox" name="on" value="1"%s> '
                       'Express</label> <span class="muted">Passengers going furthest along the route (the most legs on board) get '
                       'seats first; the rest share what is left. Until 1978 seats are otherwise first come, first served; from 1978 '
                       'seat values already favour the longest trips.</span></form>' % (
                           hidden("do", "route_express"), hidden("back", cb), rf, " checked" if c["express"] else ""))
        # build 59 (item 3): the timetable cap, Departures per week
        if c["repeat"]:
            tt = c["timetable"]
            out.append('<form method="post" action="/action" class="row">%s%s%sDepartures per week <input name="value" size="5" value="%s"> '
                       '<button>Set</button> <span class="muted">all (as many as the aircraft fly: about %.1f trips per week now), a number '
                       '(at most that many trips around the route per week, spread evenly), or auto (the number with the best projected '
                       'profit, chosen again each month). Now: %s.%s</span></form>' % (
                           hidden("do", "route_timetable"), hidden("back", cb), rf, esc(str(tt["setting"])), tt["natural_trips_a_week"],
                           esc(tt["now"]), ' <b>&#9888; Loses money at every number: flies once a week.</b>' if tt["loses_at_every_number"] else ""))
        cap = c["fare_cap_factor"]
        capnote = "  (max %gx)" % cap if cap is not None else ""
        trio = lambda fs: (fs["first"], fs["economy"], fs["cargo"])

        def fare_box(name, k, v, charged):
            """to-do 280: a fare box, and under it what is charged when the fare is over the cap"""
            ch = (charged or {}).get(("first", "economy", "cargo")[k])
            return '<td><input class="num" name="%s" value="%s">%s</td>' % (
                name, price_str(v), ('<br><span class="warn" title="fares are regulated until 1978: nothing above the cap is '
                                     'charged">&#9888; charged %s (cap)</span>' % esc(U.fmt_money(ch))) if ch is not None else "")
        # build 36 (to-do 42): a Miles column (through tickets: the miles flown on board)
        f = ['<form method="post" action="/action">%s%s%s<table><tr><th>Leg</th><th>Miles</th><th>First $</th><th>Economy $</th><th>Cargo $ /100 kg</th><th></th></tr>' % (
            hidden("do", "set_prices"), hidden("back", cb), rf)]
        for L, leg in enumerate(c["legs"]):
            f.append('<tr><td>%s</td><td class="n">%s</td>%s<td>reference %s%s</td></tr>' % (
                esc(leg["from"]["id"] + "-" + leg["to"]["id"]), "{:,.0f}".format(leg["miles"]),
                "".join(fare_box("p_%d_%d" % (L, k), k, v, leg.get("charged")) for k, v in enumerate(trio(leg["fares"]))),
                esc(" / ".join(U.fmt_money(x) for x in trio(leg["reference_fares"]))), capnote))
        if c["through_fares"]:
            f.append("<tr><th>Through ticket</th><th>Miles</th><th>First $</th><th>Economy $</th><th>Cargo $ /100 kg</th><th></th></tr>")
            for t in c["through_fares"]:
                f.append('<tr><td>%s (through)</td><td class="n" title="miles flown on board; nonstop %s">%s</td>%s<td>reference %s</td></tr>' % (
                    esc(t["from"]["id"] + "-" + t["to"]["id"]), "{:,.0f}".format(t["miles"]), "{:,.0f}".format(t["miles_flown"]),
                    "".join(fare_box("t_%s_%d" % (esc(t["key"]), k), k, v, t.get("charged")) for k, v in enumerate(trio(t["fares"]))),
                    esc(" / ".join(U.fmt_money(x) for x in trio(t["reference_fares"])))))
        f.append('</table><button>Apply these prices</button>%s</form></div>' % (
            ' <span class="muted">The boxes show the fares queued for the end of today.</span>' if c.get("fares_queued") else ""))
        out.append("".join(f))
        if "price_comparison" in c:
            out.append('<h3 id="compare">Prices on the same city pairs (all airlines)</h3>' + table(c["price_comparison"]))
    # connecting tickets: one change of plane between two of the airline's routes
    ct = facts["connecting_tickets"] if WY.shown("connecting") else []     # build 72 (to-do 237): Enhanced and Analytical
    if ct:
        trio = lambda fs: (fs["first"], fs["economy"], fs["cargo"])
        # build 59 (item 13, Richard): the table hides behind a "Connecting tickets" check box, unticked at first and remembered
        cpart = ['<p class="muted">Passengers change planes at the hub; one fare per city pair, set by Optimize prices.</p>',
                 table([{"From-To": x["from"]["id"] + "-" + x["to"]["id"], "Via": x["via"], "Miles": x["miles"], "Hours over nonstop": x["hours_over_nonstop"],
                         "First": x["fares"]["first"], "Economy": x["fares"]["economy"], "Cargo": x["fares"]["cargo"],
                         "Ref. economy": x["reference_fares"]["economy"]} for x in ct], paged=True)]
        if q.get("connedit") == "1":
            f = ['<form method="post" action="/action">%s%s<table><tr><th>Connecting ticket</th><th>First $</th><th>Economy $</th><th>Cargo $ /100 kg</th></tr>' % (
                hidden("do", "set_conn_prices"), hidden("back", back))]
            for x in ct:
                f.append("<tr><td>%s</td>%s</tr>" % (esc(x["from"]["id"] + "-" + x["to"]["id"]), "".join(
                    '<td><input class="num" name="cp_%s_%d" value="%s"></td>' % (esc(x["key"]), k, price_str(v)) for k, v in enumerate(trio(x["fares"])))))
            f.append('</table><button>Apply connecting fares</button></form>')
            cpart.append("".join(f))
        else:
            sep = "&" if "?" in back else "?"
            cpart.append('<p><a href="%s%sconnedit=1">Edit connecting fares</a></p>' % (back, sep))
        out.append(shown_if("connecting_tickets", "Connecting tickets", "".join(cpart), force=q.get("connedit") == "1"))
    if rs:
        # only routes with no aircraft can be deleted; never chosen in advance
        empty = facts["deletable"]
        if empty:
            out.append('<form method="post" action="/action" class="row card" onsubmit="return confirm(\'Delete this route?\')">%s%sDelete a route with no aircraft %s '
                       '<button>Delete</button> <span class="muted">(deleted at the end of today)</span></form>' % (
                           hidden("do", "delete_route"), hidden("back", "/routes"), select("route", [("", "choose")] + [(r["id"], choice_label(r)) for r in empty])))
        else:
            out.append('<p class="muted">A route can be deleted once no aircraft is assigned to it (move its aircraft on the Fleet page first).</p>')
    oe = facts["optimize_every_months"]
    out.append('<div class="row card"><form method="post" action="/action" class="inline">%s%sOptimize all my route prices every <input class="num" name="months" value="%d"> months, and a route when its aircraft change in number or type (0 = off: you set every fare; now: %d) <button>Set</button></form> %s'
               ' <span class="muted">(at the end of today)</span></div>' % (
        hidden("do", "schedule"), hidden("back", back), oe, oe,
        button("optimize_all", "Optimize all now", back, attrs='title="re-price all your routes at the end of today"')))
    out.append(queue_html(facts["queue"], back))
    if WY.shown("market_study"):
        out.append(market_study_html(facts["market_study"]))
    return layout("routes", "Routes", "".join(out))


def market_study_html(ms, q=None):
    """build 57 (to-do R7b, Richard): buy a market study of any city pair; the airline's studies, newest first. ms: the
    facts' "market_study" (an airline's id: worked out now)"""
    if isinstance(ms, str):
        from ..pages.routes import market_study_facts
        ms = market_study_facts(ms)
    pair = ms["pair"]
    err = {k: v["error"] for k, v in ms["kinds"].items()}
    cost = {k: v["cost"] for k, v in ms["kinds"].items()}
    out = ['<h2 id="study">Market study</h2>'
           '<form method="post" action="/action" class="card">%s%s<div class="row">City pair '
           '<input name="pair" size="28" value="%s" placeholder="ATL-NYC, or Atlanta, Boston"> '
           '<button name="kind" value="quick" title="rough: about &plusmn;%.0f%%">Quick study (%s)</button> '
           '<button name="kind" value="detailed" title="close: about &plusmn;%.0f%%, with next year and other fares">Detailed study (%s)</button>'
           '</div><span class="muted">Any two cities, whether you hold their landing rights or not. A study tells how many people '
           'want to travel between them each month, each way, at the reference fares, and which airlines fly the pair now with '
           'their seats and fares. A quick study is off by about &plusmn;%.0f%% (one standard deviation), a detailed one by about '
           '&plusmn;%.0f%%, and the detailed one adds the market a year from now and the travellers at other fares. Prices grow '
           'with the price level; the cost is an expense for income tax. Try a route, above, estimates what one route would '
           'carry; a study measures the market itself.</span></form>' % (
               hidden("do", "market_study"), hidden("back", "here"), esc(pair),
               100 * err["quick"], esc(U.fmt_money(cost["quick"])), 100 * err["detailed"],
               esc(U.fmt_money(cost["detailed"])), 100 * err["quick"], 100 * err["detailed"])]
    out.append(layout_studies_html(ms))
    lst = ms["studies"]
    if not lst:
        out.append('<p class="muted">No market studies yet.</p>')
    for n, st in enumerate(lst):
        parts = study_parts(st)
        # build 70 (to-do 232, Richard): each study can be saved as a file, a spreadsheet (.csv) or a page (.html)
        q = urllib.parse.urlencode({"pair": "-".join(st["Pair"]), "date": "%04d-%02d-%02d" % tuple(st["Date"]), "kind": st["Kind"]})
        body = ('<p class="row">Save this study as a file: <a href="/study?%s&amp;format=csv" download="%s.csv">spreadsheet (.csv)</a> '
                '&middot; <a href="/study?%s&amp;format=html" download="%s.html">page (.html)</a> '
                '<span class="muted">(your browser saves it, usually in Downloads)</span></p>' % (
                    esc(q), esc(study_file_name(st)), esc(q), esc(study_file_name(st))))
        for title, note, cols, rows, tail in parts:
            body += (("<h3>%s</h3>" % esc(title)) if title else "") + ('<p class="muted">%s</p>' % esc(note) if note else "")
            body += table(rows, cols) if rows else ""
            body += '<p class="muted">%s</p>' % esc(tail) if tail else ""
        out.append('<details class="card"%s><summary>%s</summary>%s</details>' % (" open" if n == 0 else "", esc(study_head(st)), body))
    return "".join(out)


def layout_studies_html(ms):
    """build 71b (to-do 243, Richard): the switch for the automatic cabin layout studies (off by default since to-do 244)
    and the last one"""
    on = ms["layout_studies"]["on"]
    last = ms["layout_studies"]["last"]
    if last:
        was, best = last["Was"], last["Best"]
        res = ("Last study, %s: the %s on %d route%s; %s (cost %s)." % (
            U.date_string(last["Date"]), last["Type"], len(last["Routes"]), "" if len(last["Routes"]) == 1 else "s",
            ("default split kept at %d/%d/%d" % tuple(was)) if list(best) == list(was) else
            ("default split %d/%d/%d \u2192 %d/%d/%d, %s per month more" % (
                was[0], was[1], was[2], best[0], best[1], best[2], U.fmt_money(last["Profit"] - last["NowProfit"]))),
            U.fmt_money(last["Cost"])))
    else:
        res = "No layout study yet."
    return ('<form method="post" action="/action" class="card" id="layoutstudies">%s%s<div class="row"><label>'
            '<input type="checkbox" name="on" value="1"%s onchange="this.form.submit()"> <b>Cabin layout studies</b> every '
            '1 January and 1 July</label> <span class="muted">%s</span> <noscript><button>Save</button></noscript></div>'
            '<span class="muted">Off by default. On, the airline buys a detailed study (%s now) twice a year: for the type of its '
            'newest aircraft, the cabin split that earns most over all the routes that type flies, which becomes the default '
            'split for the aircraft it buys. Aircraft already flying keep their cabins. No study is made, and nothing paid, '
            'when the airline cannot afford it. %s</span></form>' % (
                hidden("do", "layout_studies"), hidden("back", "here"), " checked" if on else "",
                "on" if on else "off", esc(U.fmt_money(ms["kinds"]["detailed"]["cost"])), esc(res)))
