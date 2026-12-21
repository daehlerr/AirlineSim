"""to-do 239 part 2: small pieces the views share when they draw from a page's facts (airlinesim/pages/)"""
from .. import util as U
from .. import data as D
from ..web import (button, esc, explanation_box, hidden, table)


class CellNotes:
    """build 74zb (Richard 14 Nov 2026: "instead of repeating ... over and over ... replace with something like (See note
    x) and put all such notes in a box"): a note that would repeat almost word for word down a table's column is written
    once, numbered, in a notes box; the cell says (see note N) and shows the note when the pointer rests on it"""

    def __init__(self):
        self.texts = []

    def ref(self, text):
        """the cell's '(see note N)' for this note, numbering it the first time"""
        if text not in self.texts:
            self.texts.append(text)
        return '<span class="noteref" title="%s">(see note %d)</span>' % (esc(text), self.texts.index(text) + 1)

    def box(self, title="Notes"):
        """the numbered notes, or nothing when no cell needed one"""
        if not self.texts:
            return ""
        return '<div class="notesbox"><b>%s</b>%s</div>' % (esc(title), "".join(
            '<p><b>%d.</b> %s</p>' % (k + 1, esc(t)) for k, t in enumerate(self.texts)))


def estimate_owner():
    """build 74h (to-do 323, Richard 13 Nov 2026): whose estimate Try a route is: "your policy uses" where the way shows
    policies, else "the computer airlines use" (Classic has no Policy page; its computers play on Autopilot)"""
    from .. import ways as WY
    return "your policy uses" if WY.page_shown("policy") else "the computer airlines use"


def day(iso):
    """an ISO date of the facts ("1952-07-01") as the pages write it (01 Jul 1952)"""
    y, m, d = (int(x) for x in iso.split("-"))
    return U.date_string([y, m, d])


def city_names(stops):
    """build 75g (Richard 15 Nov 2026): a route's cities, "London-Paris", beside its codes LON-PAR"""
    out = []
    for c in stops:
        try:
            out.append(D.airport(c)["Name"])
        except (KeyError, TypeError):
            out.append(c)
    return "-".join(out)


def airport_text(a):
    """an airport reference as the pages write it: code and name ("ATL Atlanta")"""
    return a["id"] + " " + a["name"] if a.get("name") and a["name"] != a["id"] else a["id"]


def queue_html(queue, back):
    """the day's queue (facts "queue"), with a Cancel button for each"""
    if not queue:
        return ""
    rows = []
    for x in queue:
        args = ", ".join("%s: %s" % (k, v) for k, v in x["args"].items())
        if x.get("second_choice"):
            args += " (second choice: bought at your turn in today's draft only if your pick is full by then)"
        elif x["in_todays_draft"]:
            args += " (bought at your turn in today's draft)"
        rows.append({"Id": x["qid"], "Action": x["action"], "Details": esc(args),
                     "": button("cancel", "Cancel", back, hidden("qid", x["qid"]))})
    from ..web import next_day_words
    return "<h3>Waiting for the end of today (%s)</h3>" % next_day_words() + table(rows, raw=("Details", ""))


def route_tag(r):
    """build 75l (to-do 420): a route reference as a line or a table cell names it, with its airports ("R0117 (BOS-LAX)")"""
    return r.get("tag") or r["id"]


def choice_label(r):
    """a route reference as route lists write it: the id first ("R0003 Windy: ATL-CHI (repeat)")"""
    lab = r.get("label", r["id"])
    return lab if lab.startswith(r["id"]) else r["id"] + " " + lab


def month(iso):
    """an ISO month of the facts ("1952-07-01") as the pages write a month (Jul 1952)"""
    y, m = (int(x) for x in iso.split("-")[:2])
    return U.date_string([y, m])


def limit_number(n):
    """a limit of the facts (None: no limit) as the game counts it (a very large number)"""
    return n if n is not None else 10 ** 9


FLOW_NOTE = ('<p>The flow model (build 73) solves the whole month at once: every airline\'s routes, through and connecting '
             'tickets, Other Airlines, and travellers who try their second choice when their first is full, with the game\'s own '
             'demand, fares, frequencies, seat rules and day rules for the aircraft. It is solved twice, with the change and '
             'without it, and the figures are the differences. So it counts what a route takes from your other routes and what '
             'it feeds them, which a one-route estimate cannot see. Other airlines\' fares, routes and aircraft are taken as they are '
             'now. Profit is revenue less handling, flying cost, departure fees and the ownership of the aircraft (for a route '
             'you fly now, as if its aircraft were sold). A connecting ticket\'s revenue is split between the routes it rides by '
             'miles. Nothing in the game changes.</p>')


def flow_effect_html(e):
    """build 73 (flow model F1): a network effect, drawn from its facts (pages/routes.effect_facts)"""
    rt, ot, al = e["route_itself"], e["other_routes"], e["airline"]
    rows = [{"": "The route itself", "Profit per month": U.fmt_money(rt["profit_a_month"]), "Revenue": U.fmt_money(rt["revenue_a_month"]),
             "Passengers": "{:,.0f}".format(rt["passengers_a_month"])},
            {"": "Your other routes", "Profit per month": U.fmt_money(ot["profit_a_month"]), "Revenue": U.fmt_money(ot["revenue_a_month"]),
             "Passengers": "{:+,.0f}".format(ot["passengers_a_month"])},
            {"_class": "nowrow", "": "Your airline as a whole", "Profit per month": U.fmt_money(al["profit_a_month"]),
             "Revenue": U.fmt_money(al["revenue_a_month"]), "Passengers": "{:+,.0f}".format(al["passengers_a_month"])}]
    oth = ["%s %s" % (esc(a["name"]), esc(U.fmt_money(a["profit_a_month"]))) for a in e["other_airlines"]]

    def lst(rs):
        return "".join("<li>%s (%s): %+.0f passengers, %s per month</li>" % (
            esc(route_tag(r["route"])), esc(r["airline"]["name"]), r["passengers_a_month"], esc(U.fmt_money(r["profit_a_month"])))
            for r in rs) or "<li>none</li>"
    expl = FLOW_NOTE + ('<p>Routes it takes most travellers from:</p><ul>%s</ul><p>Routes that gain most:</p><ul>%s</ul>' % (
        lst(e["takes_most_from"]), lst(e["gives_most_to"])))
    return ('<h3 id="flow">Network effect (flow model): %s %s</h3>%s<p>Other airlines: %s. Across the game, %s more travellers fly '
            'and %s fewer are turned away (first and economy). <span class="muted">Worked out in %.1f s.</span></p>' % (
                esc(e["what"]), explanation_box("xflow", "Network effect (flow model)", expl),
                table(rows, ["", "Profit per month", "Revenue", "Passengers"]), "; ".join(oth) or "no change",
                "{:,.0f}".format(e["more_travellers_flown"]), "{:,.0f}".format(e["fewer_turned_away"]), e["seconds"]))


def flow_button(action, fields, label="Network effect (flow model)"):
    """build 73: the button that works out the network effect (a few seconds, so only when pressed)"""
    return ('<form method="get" action="%s#flow" class="row">%s<button>%s</button> <span class="muted">what the route adds to '
            'your airline as a whole, its other routes included; takes a few seconds</span></form>' % (
                esc(action.split("#")[0]), "".join(hidden(k, v) for k, v in fields), esc(label)))


def flow_part_html(f, fields, label):
    """build 73: a network effect's button, its result, or why it could not be worked out (facts {asked, effect, error})"""
    if not f:
        return ""
    if not f["asked"]:
        return flow_button(fields[0], fields[1], label)
    if f.get("error"):
        return '<p class="status err">✖ The flow model could not work this out: %s.</p>' % esc(f["error"])
    return flow_effect_html(f["effect"])


def fare_words(f, f1=None):
    """to-do 428 (Richard 19 Nov 2026): the Try a route table's Fare cell: the economy fare (first leg) the estimate used for the
    count shown, as a multiple of the usual (reference) fare, set for the aircraft's seats, or the route's fares now; and
    the one-aircraft fare when it differs"""
    def one(x):
        if not x or x.get("economy") is None:
            return "its fares now" if x and x.get("how") == "now" else "-"
        how = ("%g\u00d7 the usual" % x["factor"]) if x.get("how") == "reference" else "set for its seats"
        return "$%.2f (%s)" % (x["economy"], how)
    w = one(f)
    if f1 and f1 != f and f1.get("economy") is not None:
        w += "; with 1 aircraft %s" % one(f1)
    return w


def try_html(t, tried, action, conn, hidden_fields=(("report", "Considered"),)):
    """build 54 (to-do 84, Richard): Try a route, drawn from its facts t (pages/routes.try_facts; None when nothing was
    tried); conn: passengers connecting to other routes are counted in the estimates (the Game page switch)"""
    out = []
    expl = ('<p>Airport codes or names, separated by - or commas, whether you hold their landing rights or not. The route is '
            'flown as the game flies a repeating route: the stops in order, then back to the first (for a line out and back, '
            'write it out: ATL-CHI-DEN-CHI). For each type on sale that can fly every leg, aircraft are added one at a time '
            'while one more adds profit.</p><p>The estimate is the one %s for a new route: this month\'s demand, '
            'the travellers who wait for a flight on days it does not fly (fewer the longer they would wait), the seats other '
            'airlines already fly on the same pairs, fares set from demand, reference fares for through tickets; %s.</p>' % (
                estimate_owner(),
                "passengers connecting to your other routes counted, in seats both flights would otherwise fly empty (Game page switch)"
                if conn else "passengers connecting to your other routes are not counted (the Game page switch is off)"))
    out.append('<h2 id="try">Try a route</h2><form method="get" action="%s" class="card">%s<div class="row">'
               '<input name="try" size="44" value="%s" placeholder="ATL-NYC, or Atlanta, Chicago, Denver, Chicago, or a route number such as R0108a"> '
               '<button>Try</button> %s</div></form>' % (
                   esc(action.split("#")[0]), "".join(hidden(k, v) for k, v in hidden_fields), esc(tried),
                   explanation_box("xtry", "Try a route", expl)))
    if t:
        if t["problems"]:
            pt = "; ".join(t["problems"])          # build 59 (item 17): no full stop after a question mark
            out.append('<p class="status err">✖ Try a route: %s%s</p>' % (esc(pt), "" if pt.endswith(("?", ".", "!")) else "."))
        else:
            def _m(v):
                return U.fmt_money(v) if isinstance(v, (int, float)) else (v or "")
            rows = [dict({"Type": x["type"]["id"], "Aircraft": x["aircraft"], "Profit per month": _m(x["profit_a_month"]),
                          "With 1 aircraft": _m(x["with_1_aircraft"]),
                          "Revenue per month": _m(x["revenue_a_month"]), "Passengers per month": "{:,}".format(x["passengers_a_month"]),
                          "Connecting": "{:,}".format(x["connecting_a_month"]),
                          "Fare": fare_words(x.get("fare"), x.get("fare_with_1")),
                          "Price each": _m(x["price_each"])}, **({"_class": "nowrow", "_title": "the route as it flies now"} if x["as_it_flies_now"] else {}))
                    for x in t["rows"]]
            out.append("<h3>%s%s</h3>" % (esc(t["route"]["id"] + " ") if t.get("route") else "", esc(" - ".join(D.name_and_code(c["id"]) for c in t["stops"]) + " (longest leg %s, %s miles)" % (t.get("longestLeg", ""), "{:,.0f}".format(t["longest"])))))
            if rows:
                out.append(table(rows, ["Type", "Aircraft", "Profit per month", "With 1 aircraft", "Revenue per month",
                                        "Passengers per month"] + (["Connecting"] if conn else []) + ["Fare", "Price each"]))
                b0 = t["best"]
                out.append('<p>Best: <b>%d %s%s</b>, about %s per month.</p>' % (b0["aircraft"], b0["type"]["id"], "s" if b0["aircraft"] > 1 else "",
                                                                             esc(U.fmt_money(b0["profit_a_month"]))))
                # build 73 (flow model F1): what the route adds to the airline as a whole, on request
                f = t.get("flow")
                if f:
                    out.append(flow_part_html(f, (action, list(hidden_fields) + [("try", tried), ("flow", "1")]),
                                              "Network effect (flow model)" + ("" if f["aircraft"] is None else ": %d %s" % (
                                                  f["aircraft"], f["type"]["id"]))))
                if conn:
                    out.append('<p class="muted">Passengers per month include the connecting ones (the Connecting column): passengers '
                               'changing plane between this route and your other routes, on trips your airline does not sell '
                               'today.</p>')
            for n in t["notes"]:
                out.append('<p class="muted">Note: %s.</p>' % esc(n[0].upper() + n[1:]))
    return "".join(out)
