"""to-do 239 part 2: the reports view, moved from web.py (the server keeps the shared pieces)"""
import math
import urllib.parse

from .. import pricing as PR
from .. import reports as RPT
from .. import util as U
from .. import ways as WY
from ..web import (aircraft_window_link, color_of, esc, hidden, layout, pop, rgb, select, svg_symbol, symbol_of, table)
from .common import day, estimate_owner, month, route_tag, try_html


def report_tip(k):
    """a report's tip; build 74h (to-do 323, Richard 13 Nov 2026: a Classic guide and pages do not refer to policies): without
    the Policy page, Routes considered's says nothing of what a policy weighed"""
    t = REPORT_TIPS.get(k, "")
    if k == "Considered" and not WY.page_shown("policy"):
        t = "Try a route, and the best new routes between your airports, worked out when asked"
    return t


REPORT_TIPS = {
    "Statement": "by aircraft: flights, hours, passengers, load factor, revenue and costs",
    "Airlines": "every airline side by side: cash, net worth, fleet, orders, routes, airports, passengers and profit",
    "Routes": "one line per route; double-click a route for its legs and its demand by trip",
    "Aircraft": "every aircraft, also those sold or seized",
    "History": "your airline month by month: cash, net worth, fleet, routes, revenue, cost and profit",
    "Ledger": "your latest 100 purchases and sales (aircraft, landing rights) with their amounts",
    "Considered": "Try a route; the best new routes between your airports, worked out when asked; and what your policy weighed this month, with its runners-up",
    "FlowTraces": "in Flow mode, where the last period's travellers went: exact sums from an airport or on one leg, and sampled travellers followed flight by flight",
    "FlowModel": "last month solved by the flow model on today's network, against what the simulator flew: every airline's passengers, revenue and costs, and the fit leg by leg",
    "OtherAirlines": "last month, in each market you sold: your travellers and those who chose Other Airlines (every airline not in the game), and the seats Other Airlines offers now",
}


def year_ticks(x0, x1, most=12):
    """build 65a (to-do 211): the round years from x0 to x1 to label on a chart: a gap of 1, 2, 5, 10, 20 or 50 years, the
    smallest that gives at most `most` labels, each a multiple of the gap"""
    a, b = math.ceil(x0), math.floor(x1)
    for gap in (1, 2, 5, 10, 20, 50, 100):
        first = -(-a // gap) * gap
        ys = list(range(first, b + 1, gap))
        if len(ys) <= most:
            return ys
    return ys


def history_chart(series=None, sc="linear", dl="year"):
    """the History report's chart: every airline's net worth (facts "net_worth"; None: worked out now). To-do 443 (Richard 23
    Nov 2026): sc "linear" or "log" (the vertical axis), dl "year" (dollars of each year) or "1946" (fixed 1946 dollars)"""
    from . import scales as SC
    if series is None:
        from ..pages.reports import net_worth_series
        series = net_worth_series()
    ps = [x["airline"]["id"] for x in series]
    names = {x["airline"]["id"]: x["airline"]["name"] for x in series}
    data = {x["airline"]["id"]: SC.deflate([(U.year_fraction(h["date"]), h["net_worth"]) for h in x["points"]], dl)
            for x in series}
    if all(len(v) < 2 for v in data.values()):
        return "<p>History appears after the first full month.</p>"
    xs = [pt[0] for v in data.values() for pt in v]
    x0, x1 = min(xs), max(xs)
    if x1 == x0:
        x1 = x0 + 1
    W, H, L, B = 820, 360, 90, 30
    ax = SC.axis([pt[1] for v in data.values() for pt in v], sc, 10, H - B)
    if ax is None:
        return '<p class="muted">No month has a net worth above $0, so the logarithmic scale has nothing to draw.</p>'
    sy, ticks, kept = ax
    dropped = sum(1 for v in data.values() for pt in v if not kept(pt[1]))

    def sx(x):
        return L + (x - x0) / (x1 - x0) * (W - L - 10)
    parts = ['<svg viewBox="0 0 %d %d" width="100%%" style="max-width:%dpx" role="img" aria-label="Net worth history">' % (W, H, W),
             '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="currentColor"/>' % (L, H - B, W - 10, H - B),
             '<line x1="%d" y1="10" x2="%d" y2="%d" stroke="currentColor"/>' % (L, L, H - B)]
    for y in ticks:
        parts.append('<text x="%d" y="%.1f" font-size="11" text-anchor="end" fill="currentColor">%s</text>' % (L - 4, sy(y) + 4, esc(SC.short_money(y))))
        if sc == "log":
            parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="currentColor" stroke-opacity="0.15"/>' % (L, sy(y), W - 10, sy(y)))
    # build 65a (to-do 211, Richard): round years only, 1, 2, 5, 10, 20 or 50 apart, so about 12 labels fit (a 100-year
    # game wrote every year and they overlapped), each with a tick on the axis
    for yr in year_ticks(x0, x1):
        parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="currentColor"/>' % (sx(yr), H - B, sx(yr), H - B + 4))
        parts.append('<text x="%.1f" y="%d" font-size="11" text-anchor="middle" fill="currentColor">%d</text>' % (sx(yr), H - B + 16, yr))
    for i, x in enumerate(ps):
        for run in SC.runs(data[x], kept):
            pts = " ".join("%.1f,%.1f" % (sx(a), sy(b)) for a, b in run)
            parts.append('<polyline fill="none" stroke="%s" stroke-width="2" points="%s"/>' % (rgb(color_of(x)), pts))
        # build 38 (37.3): each line carries its airline's symbol (about a dozen along it), as does the key
        step = max(1, len(data[x]) // 12)
        for a, b in data[x][i % step::step]:
            if kept(b):
                parts.append(svg_symbol(symbol_of(x), sx(a), sy(b), 4, rgb(color_of(x)), 1.6))
        parts.append(svg_symbol(symbol_of(x), L + 16, 16 + 16 * i, 4, rgb(color_of(x)), 1.6))
        parts.append('<text x="%d" y="%d" font-size="12" fill="%s">%s</text>' % (L + 26, 20 + 16 * i, rgb(color_of(x)), esc(names[x])))
    parts.append("</svg>")
    return "".join(parts) + SC.note(sc, dl, dropped)


def possible_from(x):
    """build 74z (to-do 385, Richard 14 Nov 2026): the day a Best new routes row's pair becomes possible, as an iso date, or
    None when it is possible now (a route study's row whose day has come since it was bought counts as now)"""
    uf = x.get("UsableFrom")
    if not uf:
        return None
    if U.days_from_civil(list(uf)) <= U.days_from_civil(list(U.current_date())):
        return None
    return "%04d-%02d-%02d" % tuple(uf[:3])


def create_cell(x):
    """to-do 270 (Richard 13 Nov 2026): a row's Create button (the route a-b at the fares of the row's estimate, made at the
    end of the day), or what has been asked already"""
    if x.get("Queued"):
        return '<span class="muted">created: %s, made at the end of today</span>' % esc(x["Queued"])
    uf = possible_from(x)
    if uf:
        # build 74z (to-do 385): a pair with an airport whose landing rights are not usable yet cannot be created before then
        return '<span class="muted">can be created from %s</span>' % esc(day(uf))
    return ('<form method="post" action="/action" class="inline">%s%s%s%s%s%s<button title="add %s as a repeating route at the '
            'fares of this estimate (made at the end of today; no aircraft is bought or assigned)">Create</button></form>' % (
                hidden("do", "create_best_route"), hidden("back", "here"), hidden("a", x["A"]), hidden("b", x["B"]),
                hidden("type", x["Type"]), hidden("n", str(x["Aircraft"])), esc(x["Pair"])))


def considered_html(facts, q):
    """build 56 (to-do 83, Richard): Reports, Routes considered"""
    conn = PR.connecting_in_estimates_q()
    tried = q.get("try", "").strip()
    shown = facts["best_new_routes"] is not None
    # to-do 272 (Richard 13 Nov 2026): Try a route and the table stay together: each form carries the other's question
    out = [try_html(facts["try"], tried, "/reports#try", conn,
                    hidden_fields=(("report", "Considered"),) + ((("best", "1"),) if shown else ())
                    + ((("type", facts["best_type"]),) if shown and facts.get("best_type") else ()))]
    from .. import advice as ADV
    # build 75k (to-do 414, Richard 17 Nov 2026): Best new routes and the route study for one type, or every type
    bt = facts.get("best_type")
    # to-do 438 (Richard 22 Nov 2026): every type of the game; one you can neither order now nor own is marked "not on
    # sale" and carries its warning, which the Buy button asks you to confirm
    warns = facts.get("study_type_warnings") or {}
    tsel = "Type <select name=\"type\">%s</select>" % "".join(
        ['<option value=""%s>every type</option>' % ("" if bt else " selected")]
        + ['<option value="%s"%s%s>%s only%s</option>' % (esc(t), " selected" if t == bt else "",
                                                          ' data-warn="%s"' % esc(warns[t]) if t in warns else "",
                                                          esc(t), " (not on sale; you have none)" if t in warns else "")
           for t in facts.get("study_types", [])])
    ask = ('<input type="hidden" name="confirm_type" value="">', ' onsubmit="var s=this.elements[\'type\'];'
           'var w=s.options[s.selectedIndex].getAttribute(\'data-warn\');if(w){if(!confirm(w+\' Buy the route study all '
           'the same?\'))return false;this.elements[\'confirm_type\'].value=\'1\';}return true;"')
    for_t = (" for %ss only" % esc(bt)) if bt and shown else ""
    if ADV.shown():
        out.append('<h2 id="best">Best new routes between your airports%s</h2>' % for_t)
        if bt and shown and bt in warns:
            out.append('<p class="muted">%s</p>' % esc(warns[bt]))
    else:
        # to-do 332 (Richard 13 Nov 2026): with Route advice off the game does not search the pairs for you
        rs = facts["route_study"]
        out.append('<h2 id="best">Best new routes between your airports: route study%s</h2><form method="post" action="/action" '
                   'class="card"%s>%s%s%s%s <button>Buy a route study (%s)</button> <span class="muted">Route advice is off (<a '
                   'href="/game#advice">Game page</a>), so the game does not search the routes for you; Try a route above '
                   'gives the traffic and profit of any route you name. A route study, part of the detailed market report, '
                   'ranks every pair of airports where you hold landing rights and fly no leg yet (rights still waiting included: '
                   'such a row says from when the route is possible), and values the best 20 as Try a route does, at a detailed study\'s price; with one type chosen, for that type alone. Any type of the game can be chosen: for one you can neither order now nor own, the game asks first. Every study you buy is kept: Your route studies, below, lists them.%s</span></form>' % (
                       for_t, ask[1], hidden("do", "route_study"), hidden("back", "here"), ask[0], tsel,
                       esc(U.fmt_money(rs["price"])),
                       (" The study below was bought on %s, and its figures are of that day." % esc(day(rs["bought"])))
                       if rs["bought"] else " None bought yet."))
    # to-do 417 (Richard 18 Nov 2026): every route study bought, with its date and the type it was limited to; a click shows it
    studies = facts.get("route_studies") or []
    if studies:
        cur = (facts.get("route_study") or {}).get("number") if shown else None
        out.append('<h3 id="studies">Your route studies (%d)</h3>' % len(studies) + table(
            [dict({"Study": "%s%d" % ("&#9654; " if x["number"] == cur else "", x["number"]),
                   "Bought": esc(day(x["bought"])),
                   "Filter": esc("%s only" % x["type"]) if x["type"] else "none (every type)",
                   "Routes ranked": x["routes"], "Cost": esc(U.fmt_money(x["cost"])),
                   "": ("shown below" if x["number"] == cur else
                        '<a href="/reports?report=Considered&amp;study=%d#best">Show</a>' % x["number"])},
                  **({"_class": "nowrow", "_title": "the study shown below"} if x["number"] == cur else {}))
             for x in studies], ["Study", "Bought", "Filter", "Routes ranked", "Cost", ""], raw=("Study", "Bought", "Filter", "Cost", ""))
            + '<p class="muted">Newest first. Show opens a study below, with its figures of the day it was bought (pairs you '
              'fly now are left out, and said so). %s</p>' % ("The table below is the study marked &#9654;." if cur else
                                                               "None is shown now."))
    if shown:
        rows = list(facts["best_new_routes"])
        tv = facts.get("tried_vs_best")
        t = facts["try"]
        extra = None
        if tv is not None and not tv["in_table"] and t.get("best"):
            # the tried route as one more row, marked, at the place its profit would give it
            b0 = t["best"]
            one = next((x["with_1_aircraft"] for x in t["rows"] if x["type"]["id"] == b0["type"]["id"] and not x["as_it_flies_now"]), None)
            others = ["%d %s: %s" % (x["aircraft"], x["type"]["id"], U.fmt_money(x["profit_a_month"])) for x in t["rows"]
                      if x["type"]["id"] != b0["type"]["id"] and not x["as_it_flies_now"] and isinstance(x["profit_a_month"], (int, float))]
            rank = 1 + sum(1 for x in rows if x["Profit"] > b0["profit_a_month"])
            extra = {"Pair": "-".join(c["id"] for c in t["stops"]), "Possible": "-", "Miles": "{:,.0f}".format(t["longest"]), "Quick estimate": "-",
                     "Best": "%d %s" % (b0["aircraft"], b0["type"]["id"]), "Profit per month": U.fmt_money(b0["profit_a_month"]),
                     "With 1 aircraft": U.fmt_money(one) if isinstance(one, (int, float)) else "-",
                     "Connecting": "{:,.0f}".format(next((x["connecting_a_month"] for x in t["rows"] if x["type"]["id"] == b0["type"]["id"]), 0)),
                     "Other types": "; ".join(others) or "-",
                     "": '<b>&#9654; tried</b>: would be %s of %d' % (RPT.ordinal(rank), len(rows) + 1),
                     "_class": "nowrow", "_title": "the route you tried (Try a route), not in the table: " + tv["why"], "_rank": rank,
                     "_id": "triedrow"}
        if rows or extra:
            cells = [{"Pair": x["Pair"], "Possible": ("from " + day(possible_from(x))) if possible_from(x) else "now",
                      "Miles": "{:,.0f}".format(x["Miles"]),
                      "Quick estimate": "%s (%s)" % (U.fmt_money(x["Quick"]), x["QuickType"]),
                      "Best": "%d %s" % (x["Aircraft"], x["Type"]), "Profit per month": U.fmt_money(x["Profit"]),
                      "With 1 aircraft": U.fmt_money(x["One"]), "Connecting": "{:,.0f}".format(x["Connecting"]),
                      "Other types": "; ".join(x["Others"]) or "-",
                      "": create_cell(x) + (' <b>&#9654; tried</b>' if tv is not None and tv["in_table"] and x["Pair"] in (
                          "-".join(c["id"] for c in t["stops"]), "-".join(reversed([c["id"] for c in t["stops"]]))) else ""),
                      **({"_class": "nowrow", "_title": "the route you tried (Try a route)", "_id": "triedrow"} if tv is not None and tv["in_table"] and x["Pair"] in (
                          "-".join(c["id"] for c in t["stops"]), "-".join(reversed([c["id"] for c in t["stops"]]))) else {})}
                     for x in rows]
            if extra:
                cells.insert(extra.pop("_rank") - 1, extra)
            out.append(table(cells, ["Pair", "Possible", "Miles", "Quick estimate", "Best", "Profit per month", "With 1 aircraft"]
                             + (["Connecting"] if conn else []) + ["Other types", ""], raw=("",)))
            if tv is not None:
                # Richard 13 Nov 2026 03:42Z: the page opens with the tried route in sight, in the middle of the table's box
                out.append('<script>(function(){function go(){var r=document.getElementById("triedrow");if(r){r.scrollIntoView({block:"center"});}}'
                           'setTimeout(go,60);window.addEventListener("load",function(){setTimeout(go,60);});})();</script>')
            if tv is not None and not tv["in_table"]:
                out.append('<p>&#9654; <b>%s</b>, the route you tried, is not one of the table\'s routes: %s. Its row above is '
                           'its Try a route estimate, placed by its profit.</p>' % (esc(extra["Pair"] if extra else tried), esc(tv["why"])))
        else:
            out.append('<p class="muted">No pair: you fly every pair of your usable airports already, or none is in range of a type on sale.</p>')
        left = facts.get("best_left_out") or []
        if left:
            # build 75g (Richard 15 Nov 2026): a pair flown since the study was bought is left out, and said so
            out.append('<p class="muted">Left out, as you fly them now: %s.</p>' % esc(", ".join(
                "%s (route %s)" % (x["pair"], route_tag(x["route"])) for x in left)))
    out.append('' if not ADV.shown() else '<form method="get" action="/reports#best" class="card">%s%s%s%s <button>Work them out</button> '
               '<span class="muted">Every pair of airports where you have usable landing rights and fly no leg yet is ranked by '
               'the quick estimate (one aircraft of the best type, the estimate of Expand by range and the computer airlines); '
               'the best 20 are then valued with the full estimate %s for a new route (as Try a route), for each type '
               'on sale, aircraft added one at a time while one more adds profit (up to 12). Mixes of types are not tried. This '
               'takes a few seconds, so it is worked out only when you press the button. With one type chosen in Type (such as DC-3 '
               'only), every pair is ranked and valued for that type alone, for aircraft you want to move.</span></form>' % (
                   hidden("report", "Considered"), hidden("best", "1"), hidden("try", tried) if tried else "", tsel, estimate_owner()))
    rows = facts["considered_this_month"]
    if not WY.page_shown("policy"):
        return "".join(out)     # build 74h (to-do 323): no policy section where the way has no policies (Classic)
    out.append('<h2 id="policy">What your policy weighed this month</h2>')
    if rows:
        out.append(table([{"Date": U.date_string(e["Date"]), "Order": e["Order"], "Decision": e["Action"], "Result": e["Result"],
                           "Why": e["Reason"], "Runners-up": "; ".join(e["RunnersUp"])} for e in rows[:60]],
                         ["Date", "Order", "Decision", "Result", "Why", "Runners-up"]))
        if len(rows) > 60:
            out.append('<p class="muted">The latest 60 of %d; the Policy page\'s decision log has them all.</p>' % len(rows))
    else:
        out.append('<p class="muted">None yet this month: decisions that weigh routes or places for aircraft (Routes for idle '
                   'aircraft, Rebalance, Improve routes) keep their runners-up, and they show here.</p>')
    return "".join(out)


REPORT_LIST = [("Statement", "Monthly statement by aircraft"), ("Airlines", "All airlines"), ("Routes", "Routes"),
               ("Aircraft", "Aircraft (any period)"), ("History", "Net worth history"), ("Ledger", "Purchases and sales"),
               ("Considered", "Routes considered"), ("OtherAirlines", "Other Airlines"), ("FlowModel", "Flow model against last month"),
               ("FlowTraces", "Traveller traces (Flow mode)")]


def page_reports(q):
    from ..pages.reports import data_reports
    q = dict(q)
    rep = q.get("report", "Statement")
    reports = [(k, l) for k, l in REPORT_LIST if WY.report_shown(k)]       # build 72: Classic's reports
    if rep not in dict(reports):
        rep = q["report"] = "Statement"
    facts, _buttons = data_reports(q)
    period = q.get("period", "LastMonth")
    periods = [(x["period"], x["title"]) for x in facts["periods"]]
    months = [("", "Latest completed month")] + [(x["month"], month(x["date"])) for x in facts["months"]]
    out = ['<form method="get" action="/reports" class="row">Report %s ' % select("report", reports, rep, 'onchange="this.form.submit()" title="%s"' % esc(
        "; ".join("%s: %s" % (l, report_tip(v)) for v, l in reports if v in REPORT_TIPS)))]
    if rep == "Statement":
        out.append("Month " + select("month", months, q.get("month", "")))
    elif rep in ("Considered", "OtherAirlines", "FlowModel", "FlowTraces"):
        pass
    else:
        out.append("Period " + select("period", periods, period))
    if rep == "History":
        # to-do 443 (Richard 23 Nov 2026): the chart's scale and dollars
        from . import scales as SC
        out.append(SC.selects(*SC.choice(q)))
    out.append(" <button>Show</button></form>")
    if rep in REPORT_TIPS:
        out.append('<p class="muted">%s</p>' % esc(report_tip(rep)[0].upper() + report_tip(rep)[1:] + "."))
    if rep == "Statement":
        st = facts["statement"]
        if "Error" in st:
            out.append('<p class="muted">%s</p>' % esc(st["Error"]))
        else:
            allr = st["Aircraft"] + [st["Totals"]]
            out.append("<h2>Monthly statement: %s, %s</h2>" % (esc(st["Airline"]), esc(st["Month"])))
            out.append("<h3>Activity by aircraft</h3>" + table(allr, ["Aircraft", "Type", "Route(s)", "Flights", "Hours", "Miles", "First", "Economy", "Cargo100kg", "LoadFactor"]))
            fin = allr
            out.append("<h3>Revenue and expenses by aircraft</h3>" + table(fin, ["Aircraft", "Revenue"] + (["Mail pay"] if any(x.get("Mail pay") for x in fin) else []) + ["Flying cost", "Departure fees", "Handling", "Ownership", "Expenses", "Profit"]
                                                                           + (["Depreciation"] if st.get("Tax") else [])))
            out.append('<p class="muted">Flying cost = crew, fuel and maintenance per block hour; departure fees = landing and ground charges; handling = per passenger or 100 kg of cargo; mail pay = earned per aircraft-mile flown; ownership = insurance and overhead (0.5% of the aircraft\'s price per month).</p>')
            # build 74p (naive-bot X, 14 Nov 2026): the month's own ownership charge comes off on its 1st and is in the
            # Ownership column above, so the cash the month starts from is the cash before it (the top bar on the 1st,
            # and an automatic save of the 1st, already show the cash after it)
            cash = [("Cash at start of month, before its ownership charge (taken on the 1st, in Ownership above)", st["CashStart"]), ("Operating profit (revenue less expenses, table above)", st["OperatingProfit"])]
            cash += list(st["CashItems"].items())
            out.append("<h3>Cash for the month</h3><table>" + "".join('<tr><td>%s</td><td class="n">%s</td></tr>' % (esc(k), esc(U.fmt_money(v))) for k, v in cash)
                       + '<tr class="total"><td>Cash at end of month</td><td class="n">%s</td></tr>' % esc(U.fmt_money(st["CashEnd"]))
                       + ("".join('<tr><td>%s</td><td class="n">%s</td></tr>' % (esc(k), esc(U.fmt_money(v))) for k, v in (
                           ("Ownership charge for %s, taken on its 1st" % st["NextOwnership"]["Month"], -st["NextOwnership"]["Ownership"]),
                           ("Cash after it (where %s began)" % st["NextOwnership"]["Month"], st["NextOwnership"]["CashAfter"])))
                          if st.get("NextOwnership") else "") + "</table>")
            tx = st.get("Tax")
            if tx:
                # build 53 (to-do 4): depreciation and income tax; they are not in the cash above (tax is paid each quarter)
                rows = [("Operating profit (table above)", tx["Operating"]), ("Depreciation (no cash)", -tx["Depreciation"]),
                        ("Profit before tax", tx["Operating"] - tx["Depreciation"])]
                if tx["Rights"]:
                    rows.append(("Landing rights and slots bought less sold (expensed)", tx["Rights"]))
                if tx["Refits"]:
                    rows.append(("Cabin refits", tx["Refits"]))
                if tx.get("Studies"):
                    rows.append(("Market studies", tx["Studies"]))
                if tx["Gains"]:
                    rows.append(("Gain on aircraft sold over book value" if tx["Gains"] > 0 else "Loss on aircraft sold below book value", tx["Gains"]))
                rows.append(("Taxable income", tx["Income"]))
                if tx["LossUsed"]:
                    rows.append(("Less losses carried forward from earlier months", -tx["LossUsed"]))
                rows.append(("Income tax at %s" % U.fmt_pct(tx["Rate"]), -tx["Tax"]))
                rows.append(("Profit after tax", tx["Operating"] - tx["Depreciation"] - tx["Tax"]))
                out.append("<h3>Depreciation and income tax</h3><table>" + "".join(
                    '<tr%s><td>%s</td><td class="n">%s</td></tr>' % (' class="total"' if k.startswith("Profit after") else "", esc(k), esc(U.fmt_money(v)))
                    for k, v in rows) + "</table>")
                out.append('<p class="muted">Losses still to carry forward: %s. Income tax owed now (paid on the 15th of January, April, '
                           'July and October; net worth counts it): %s.</p>' % (esc(U.fmt_money(tx["LossCarried"])), esc(U.fmt_money(st["TaxOwed"]))))
            rt = st.get("TaxReturn")
            if rt:
                # build 54 (to-do 138): the year's return, settled this month
                rows = [("Taxable income of the year (the months' own)", rt["Income"])]
                if rt["LossUsed"]:
                    rows.append(("Less losses carried in from earlier years", -rt["LossUsed"]))
                rows.append(("Income tax at %s" % U.fmt_pct(rt["Rate"]), rt["Tax"]))
                rows.append(("Less the monthly estimates already paid", -rt["Estimates"]))
                for y, a_, f in rt["CarriedBack"]:
                    rows.append(("Less tax of %d refunded: %s of this year's loss carried back" % (y, U.fmt_money(a_)), -f))
                rows.append(("Paid now" if rt["Due"] >= 0 else "Refunded now", abs(rt["Due"])))
                out.append("<h3>Income tax return for %d</h3><table>" % rt["Year"] + "".join(
                    '<tr%s><td>%s</td><td class="n">%s</td></tr>' % (' class="total"' if k.startswith(("Paid now", "Refunded now")) else "", esc(k), esc(U.fmt_money(v)))
                    for k, v in rows) + "</table>")
                out.append('<p class="muted">Losses carried forward after this return: %s%s.</p>' % (
                    esc(U.fmt_money(rt["LossCarried"])), (" (%s expired unused)" % esc(U.fmt_money(rt["Expired"]))) if rt.get("Expired") else ""))
    elif rep == "Airlines":
        out.append(table(facts["rows"]))
        out.append('<p class="muted"><b>Airports</b>: where the airline\'s landing rights are usable now, its home base included; '
                   '<b>Pending</b>: airports whose rights it has bought but cannot use yet (the wait after buying is the same '
                   'for every airline).</p>')
        # to-do 360 (naive-bot tests, 14 Nov 2026): what each airline's net worth is made of
        out.append('<h3 id="networth">Net worth, part by part (today)</h3>' + table(facts["net_worth"]) +
                   '<p class="muted">Net worth is what the airline would have if it stopped today: its cash, what its aircraft '
                   'would sell for, what its orders would be refunded if cancelled, and its landing rights at the bank\'s bid '
                   '(its home base counts nothing), less the income tax it owes. An airline with many aircraft on order can '
                   'show a high net worth with few aircraft flying: its orders count at their refund value.</p>')
    elif rep == "Routes":
        # one line per route; one route's legs in a details window, opened by its link or a double click on its row (build 33)
        rows = [{k: v for k, v in r.items() if k != "route"} for r in facts["rows"]]
        for r in rows:
            r["Details"] = pop("/route_details?" + urllib.parse.urlencode({"route": r["Route"], "period": period}), "details", "routedetails")
        out.append(table(rows, raw=("Details",)))
        out.append('<p class="muted">One line per route, all legs and both directions together; a passenger who flies two legs '
                   'counts once on each. Double-click a route (or click details) to see its legs and demand in a window of its own; '
                   'the next route you open replaces it there.</p>')
        out.append('<p class="muted">Demand by trip is in each route\'s details window.</p>')
        # build 60 (Richard 6 Nov): why Trim losers keeps a losing route
        out.append('<p class="muted"><b>LF</b> is the whole route\'s load factor (a first-class seat counts as two units, '
                   'as in the airline totals); each leg\'s first, economy and cargo load factors are in its details window. '
                   '<b>Connecting revenue</b> is what Trim losers credits the route for the passengers it brought to a change of '
                   'plane: the onward flights\' share of their fares, only for seats the onward flights would otherwise not have '
                   'sold (kept 13 months, so All counts the last 13). <b>Profit with connecting</b> is the two together. '
                   '<b>Trim losers</b> says what the policy sees on the 1st, whatever the period chosen: the longest run of losing '
                   'months among the route\'s aircraft, connecting revenue counted, and when it moves them.</p>')
    elif rep == "Aircraft":
        # build 34 (to-do 29): aircraft sold or seized in the period are listed too
        rows = [{k: v for k, v in r.items() if k not in ("aircraft", "still_owned", "route")} for r in facts["rows"]]
        # build 60b (Richard 6 Nov 22:44Z): an aircraft still yours opens its window (move, refit, sell)
        for r, f in zip(rows, facts["rows"]):
            if f["still_owned"]:
                r["Aircraft"] = aircraft_window_link(r["Aircraft"])
            if f["route"]:
                r["Route"] = pop("/route_details?" + urllib.parse.urlencode({"route": r["Route"], "period": period}), route_tag(f["route"]), "routedetails")
        out.append('<p class="muted">Click an aircraft\'s id to open its window: move it to another route, take it off, refit '
                   'or sell it. Click a route to open its details window, with the other aircraft that fly it.</p>'
                   + table(rows, raw=("Aircraft", "Route")))
    elif rep == "History":
        from . import scales as SC
        out.append(history_chart(facts["net_worth"], *SC.choice(q)))
        out.append(table(list(reversed(facts["rows"]))))
    elif rep == "Ledger":
        out.append(table(facts["rows"]))
    elif rep == "Considered":
        out.append(considered_html(facts, q))
    elif rep == "OtherAirlines":
        out.append(other_airlines_html(facts["other_airlines"]))
    elif rep == "FlowModel":
        out.append(flow_report_html(facts["flow_model"]))
    elif rep == "FlowTraces":
        out.append(flow_traces_html(facts["flow_traces"], q))
    return layout("reports", "Reports", "".join(out))


def latest_words(pd):
    """to-do 425: why an earlier week is traced"""
    lt = pd.get("latest")
    if not lt:
        return ""
    return (" The period settled last, %d day%s from %s, was shorter than a week, so the traces are of this full week "
            "before it." % (lt["days"], "" if lt["days"] == 1 else "s", esc(day(lt["from"]))))


def flow_traces_html(f, q):
    """build 74 (flow model F2): Reports, Traveller traces (facts "flow_traces")"""
    if not f["ready"]:
        return ('<p class="muted">%s</p>' % esc(
            "Nothing to trace yet: play a period in Flow mode first (Game page, How passengers are settled)." if f["flow_mode"]
            else "Traveller traces come from the flow model, so they are there in Flow mode (Game page, How passengers are "
                 "settled: by the flow model), after its first period. Day by day, Tracking follows simulated passengers."))
    pd = f["period"]
    out = ['<p>%s: %d day%s from %s, %s departures.%s</p>' % (
        "Last full week settled" if pd.get("latest") else "Last period settled",
        pd["days"], "" if pd["days"] == 1 else "s", esc(day(pd["from"])), "{:,}".format(pd["departures"]), latest_words(pd))]
    out.append('<form method="get" action="/reports" class="row">%sFrom airport <input name="from" size="5" value="%s"> '
               'Route <input name="route" size="7" value="%s"> leg <input name="leg" size="2" value="%s"> '
               'Sample <input name="sample" size="3" value="%s"> travellers, seed <input name="seed" size="4" value="%s"> '
               '<button>Trace</button></form>' % (hidden("report", "FlowTraces"), esc(q.get("from", "")), esc(q.get("route", "")),
                                                  esc(q.get("leg", "1")), esc(q.get("sample", "20")), esc(q.get("seed", "1"))))
    if f.get("from"):
        rows = [{"To": r["to"]["id"], "Airline": r["airline"]["name"], "Trip": r["Trip"],
                 "Travellers": "{:,.0f}".format(r["Travellers"])} for r in f["from"]["rows"][:60]]
        out.append('<h3>Where the travellers from %s went</h3>' % esc(f["from"]["airport"]))
        out.append(table(rows, ["To", "Airline", "Trip", "Travellers"]) if rows else '<p class="muted">Nobody flew from there.</p>')
    if f.get("leg"):
        rows = [{"From": r["From"], "To": r["To"], "Trip": r["Trip"], "Travellers": "{:,.0f}".format(r["Travellers"])}
                for r in f["leg"]["rows"][:60]]
        out.append('<h3>Who rode %s, leg %d</h3>' % (esc(route_tag(f["leg"]["route"])), f["leg"]["leg"]))
        if rows:
            # to-do 423 (Richard 19 Nov 2026): the same travellers drawn on the Map, by itinerary
            from .map import trace_map_link
            codes = list(dict.fromkeys([c for r in f["leg"]["rows"][:60] for c in (r["From"], r["To"])] + f["leg"].get("stops", [])))
            out.append('<p><a href="%s">&#10148; Draw their paths on the Map</a> <span class="muted">(from where they started to where '
                       'they were going, every airport on the way)</span></p>' % esc(trace_map_link(f["leg"]["route"]["id"], f["leg"]["leg"], codes)))
        out.append(table(rows, ["From", "To", "Trip", "Travellers"]) if rows else '<p class="muted">Nobody, or no such leg flew.</p>')
    if f.get("sample"):
        sm = f["sample"]
        out.append('<h3>%d sampled travellers%s</h3>' % (sm["n"], " from " + esc(sm["origin"]) if sm["origin"] else ""))
        if not sm["travellers"]:
            out.append('<p class="muted">Nobody to sample%s.</p>' % (" from " + esc(sm["origin"]) if sm["origin"] else ""))
        for t in sm["travellers"]:
            hops = "; ".join("%s %s-%s on %s, %s to %s" % (h["Route"], h["From"], h["To"], h["Aircraft"], h["departs"], h["arrives"])
                             for h in t["hops"])
            out.append('<p>#%d, %s, %s to %s with %s (%s), fare %s: %s</p>' % (
                t["Traveller"], esc(t["Class"]), esc(t["From"]), esc(t["To"]), esc(U.player_name(t["Airline"])),
                esc(t["Trip"]), U.fmt_money(t["Fare"]), esc(hops)))
    out.append('<p class="muted">Exact sums are the flow model\'s own travellers, itinerary by itinerary (first and economy). '
               'Sampled travellers are drawn from them in proportion, like particles released into a solved flow, and put on the '
               'period\'s actual departures: the first flight by its seats, a through trip on the same aircraft, a change of plane '
               'on the first onward flight after the minimum connecting time. The same seed gives the same travellers.</p>')
    return "".join(out)


def flow_report_html(r):
    """build 73 (flow model F1, Analytical Tool): Reports, Flow model against last month (facts "flow_model")"""
    if not r["asked"]:
        return ('<form method="get" action="/reports" class="row">%s%s<button>Work it out</button> <span class="muted">one solve of '
                'last month, every class, a few seconds. Best on the 1st of a month, before this month\'s changes: the network is '
                'today\'s, the demand last month\'s, and the aircraft are stepped through last month\'s days from where they are now.'
                '</span></form>' % (hidden("report", "FlowModel"), hidden("go", "1")))
    if r.get("error"):
        return '<p class="status err">✖ The flow model could not work this out: %s.</p>' % esc(r["error"])

    def pair(v, money=False):
        a, b = v["flow_model"], v["simulator"]
        f = U.fmt_money if money else (lambda x: "{:,.0f}".format(x))
        return f(a), f(b), ("%+.1f%%" % (100.0 * (a - b) / b)) if b else "-"
    rows = []
    for x in r["airlines"]:
        for k, money in (("passengers", False), ("cargo", False), ("revenue", True), ("costs", True)):
            m, g, d = pair(x[k], money)
            rows.append({"Airline": x["name"], "Figure": k.capitalize() + (" (100 kg)" if k == "cargo" else ""),
                         "Flow model": m, "Simulator": g, "Difference": d})
    y, mo = (int(v) for v in r["month"].split("-"))
    out = ['<h3>%s: flow model against the simulator</h3>' % esc(U.date_string([y, mo]))]
    out.append(table(rows, ["Airline", "Figure", "Flow model", "Simulator", "Difference"]))
    out.append('<p>Economy loads leg by leg (%d legs): R squared %s, mean error %s of the mean load. Seats: %s in the model, %s flown. '
               'Trips (first and economy) in the model: %s. %s <span class="muted">Worked out in %.1f s.</span></p>' % (
                   r["legs_compared"], "%.3f" % r["leg_load_r_squared"] if r["leg_load_r_squared"] is not None else "-",
                   "%.1f%%" % (100 * r["leg_mean_error"]) if r["leg_mean_error"] is not None else "-",
                   "{:,.0f}".format(r["seats"]["flow_model"]), "{:,.0f}".format(r["seats"]["simulator"]),
                   "; ".join("%s %s" % (k, "{:,.0f}".format(v)) for k, v in r["trips_by_kind"].items()),
                   "Seats sold by seat values (from 1978)." if r["seat_values"] else "Seats first come, first served.",
                   r["seconds"]))
    out.append('<p class="muted">Passengers count a passenger once on each leg flown, as the game\'s statistics do. Costs are '
               'handling, flying and departure fees (ownership is the same both ways and left out). The flow model solves the whole '
               'month at once: every airline\'s routes, through and connecting tickets, Other Airlines, and travellers who try their '
               'second choice when their first is full, with the game\'s own demand, fares, frequencies, seat rules and day rules.</p>')
    return "".join(out)


def other_airlines_html(oa):
    """build 60 (Richard, 6 Nov 2026): the travellers who chose Other Airlines in the airline's markets last month (facts
    "other_airlines"); build 76 (to-do 445): Other Airlines year by year beside the airlines in the game, as estimates"""
    if not oa["on"]:
        return ('<p class="muted">This game has no Other Airlines (strength 0). The Game page sets it for new games, the '
                'Settings page (OtherAirlines.Strength) for this one.</p>')
    rows = [{"Market": "%s-%s" % (r["from"]["id"], r["to"]["id"]), "Your travellers": r["your_travellers"],
             "Other Airlines' travellers": r["other_airlines_travellers"],
             "Other Airlines' share": "%.0f%%" % (100.0 * r["other_airlines_share"]) if r["other_airlines_share"] is not None else "",
             "Other Airlines' seats per month now (estimate)": r["other_airlines_seats_a_month"]} for r in oa["rows"]]
    tot_m = sum(r["Your travellers"] for r in rows)
    tot_o = sum(r["Other Airlines' travellers"] for r in rows)
    after = ("at a fare that covers the cost of the cheapest aircraft that can fly the distance, offering the seats that "
             "carry the travellers at that fare (phased in over five years)" if oa.get("response", "market") == "market"
             else "at the market fare, keeping the seats it had then")
    head = ('<h2>Other Airlines, %s</h2><p class="muted">Other Airlines stands for every airline not in the game (strength %g: '
            '0 none, 1 history). It sells at the regulated fare until %d and after that %s, and gives way seat for '
            'seat to the airlines in the game. Travellers who chose it are lost to you. Your markets last month: %s travellers '
            'flew with you, %s with Other Airlines. First and economy class; connecting trips not counted.</p>' % (
                esc(month(oa["month"])), oa["strength"], oa["freeze_year"], after,
                format(int(round(tot_m)), ","), format(int(round(tot_o)), ",")))
    out = [head, table(rows) if rows else '<p class="muted">No markets sold last month.</p>']
    out.append(other_airlines_years_html(oa.get("years") or []))
    return "".join(out)


def _pct(x):
    return "%.0f%%" % (100.0 * x) if x is not None else "not calculated"


def other_airlines_years_html(years):
    """to-do 445: Other Airlines year by year beside the airlines in the game; every Other Airlines figure but its
    travellers and passenger-miles is an estimate"""
    head = ('<h2>Other Airlines year by year (estimates)</h2><p class="muted">Other Airlines in the markets where it carried '
            'travellers, beside all the airlines in the game. Its travellers and passenger-miles are counted; everything else '
            'about it is an <b>estimate</b>: its seats are what it offered on those markets, its revenue its travellers at its '
            'fares, and its cost each seat flown at the cost of the cheapest aircraft on sale that year that can fly the '
            'distance, plus the cost per passenger. First and economy class only; cargo left out.</p>')
    if not years:
        return head + '<p class="muted">No month has ended yet with Other Airlines in the game.</p>'
    nc = "not calculated"
    rows = [{"Year": str(r["year"]) + ("" if r["months"] == 12 else " (%d months)" % r["months"]),
             "Other Airlines' travellers": r["oa_passengers"],
             "Its passenger-miles (millions)": round(r["oa_passenger_miles"] / 1e6, 1),
             "Its load factor (estimate)": _pct(r["oa_load_factor"]),
             "Its average fare (estimate)": U.fmt_money(r["oa_average_fare"]) if r["oa_average_fare"] is not None else nc,
             "Its cents per passenger-mile (estimate)": "%.1f" % r["oa_cents_per_mile"] if r["oa_cents_per_mile"] is not None else nc,
             "Its revenue (estimate)": U.fmt_money(r["oa_revenue"]), "Its profit (estimate)": U.fmt_money(r["oa_profit"]),
             "Its margin (estimate)": _pct(r["oa_margin"]),
             "Game airlines' travellers": r["game_passengers"], "Game airlines' load factor": _pct(r["game_load_factor"]),
             "Game airlines' margin": _pct(r["game_margin"]),
             "Other Airlines' share of travellers": _pct(r["oa_share"])} for r in reversed(years)]
    return head + table(rows)
