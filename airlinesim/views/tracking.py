"""to-do 239 part 2: the tracking view, moved from web.py (the server keeps the shared pieces)"""
from .. import tracking as T
from ..web import (UI, button, esc, hidden, layout, pop, select, table)
from .common import choice_label, route_tag


def keepwin_form(back):
    """the switch beside a list of details links: keep each details window open, or reuse one window"""
    return ('<form method="post" action="/action" class="row" onchange="this.submit()">%s%s<span class="muted">Details open in a separate window.</span> '
            '<label><input type="checkbox" name="keep" value="1"%s> keep old details windows open (to compare); '
            'unticked, each one replaces the last</label></form>' % (
                hidden("do", "keepwin"), hidden("back", back), " checked" if UI.get("keepwin", True) else ""))


# build 38 (37.3): the Okabe-Ito colours (apart for colour-blind viewers), and a line pattern per aircraft as well
TRACE_COLORS = ["#0072b2", "#d55e00", "#009e73", "#cc79a7", "#e69f00", "#56b4e9", "#7a5c00", "#555555"]


TRACE_DASHES = ["", "8,4", "2,3", "8,3,2,3", "12,4", "4,4", "1,5", "12,3,2,3,2,3"]


def _flow_label(kind, ap, side):
    if side == "In":
        return {"through": "on board from %s", "connecting": "changed planes, from %s", "local": "bought at %s"}[kind] % ap
    return {"arrive": "got off at %s", "stay": "stayed on to %s", "connect": "changed planes for %s"}[kind] % ap


def flow_svg(leg, flows):
    """schematic flow diagram for one leg: where each traced aircraft's passengers came from (left) and went (right)"""
    acs = sorted(flows)
    if not acs:
        return ""
    # lines and labels show passengers per departure, as the table above does; the legend keeps the totals
    totals = {a: flows[a]["OnBoard"] for a in acs}
    per = lambda a, v: v / max(1, flows[a]["Departures"])
    flows = {a: dict(flows[a], In={k: per(a, v) for k, v in flows[a]["In"].items()}, Out={k: per(a, v) for k, v in flows[a]["Out"].items()},
                     OnBoard=per(a, flows[a]["OnBoard"])) for a in acs}
    col = {a: TRACE_COLORS[k % len(TRACE_COLORS)] for k, a in enumerate(acs)}
    dash = {a: (' stroke-dasharray="%s"' % TRACE_DASHES[k % len(TRACE_DASHES)]) if TRACE_DASHES[k % len(TRACE_DASHES)] else ""
            for k, a in enumerate(acs)}
    order = {"through": 0, "connecting": 1, "local": 2, "arrive": 0, "connect": 1, "stay": 2}

    def nodes(side):
        tot = {}
        for a in acs:
            for key, v in flows[a][side].items():
                tot[key] = tot.get(key, 0.0) + v
        return sorted((k for k in tot if tot[k] >= 0.5), key=lambda k: (order[k[0]], -tot[k], k[1]))
    ins, outs = nodes("In"), nodes("Out")
    n = len(acs)
    gap = 17
    step = max(46, n * gap + 18)
    H = max(len(ins), len(outs), 1) * step + 50
    W, cy = 920, None
    cy = H / 2
    ax, bx, lx, rx = 380, 540, 200, 720
    big = max([v for a in acs for side in ("In", "Out") for v in flows[a][side].values()] + [1.0])
    off = lambda i: (i - (n - 1) / 2.0) * gap
    fr, to = leg.split("-", 1)
    svg = ['<svg viewBox="0 0 %d %d" width="100%%" style="max-width:%dpx;border:1px solid var(--line);background:var(--card)" '
           'role="img" aria-label="Passenger flows on %s">' % (W, H, W, esc(leg))]

    def side(keys, sd):
        y0 = cy - (len(keys) - 1) * step / 2.0
        for j, key in enumerate(keys):
            ny = y0 + j * step
            tx, anchor = (lx - 8, "end") if sd == "In" else (rx + 8, "start")
            svg.append('<text x="%d" y="%.1f" font-size="12" text-anchor="%s" fill="var(--fg)">%s</text>' % (
                tx, ny + 4, anchor, esc(_flow_label(key[0], key[1], sd))))
            for i, a in enumerate(acs):
                v = flows[a][sd].get(key, 0.0)
                if v < 0.5:
                    continue
                y1, y2 = ny + off(i), cy + off(i) * 0.6
                w = 1.5 + 7.0 * v / big
                if sd == "In":
                    x1, x2, lab_x, lab_anchor = lx, ax, lx + 6, "start"
                    d = "M%d %.1f C%d %.1f %d %.1f %d %.1f" % (x1, y1, (x1 + x2) / 2, y1, (x1 + x2) / 2, y2, x2, y2)
                else:
                    x1, x2, lab_x, lab_anchor = bx, rx, rx - 6, "end"
                    d = "M%d %.1f C%d %.1f %d %.1f %d %.1f" % (x1, y2, (x1 + x2) / 2, y2, (x1 + x2) / 2, y1, x2, y1)
                svg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-opacity="0.75"%s/>' % (d, col[a], w, dash[a]))
                svg.append('<text x="%d" y="%.1f" font-size="11" font-weight="bold" text-anchor="%s" fill="%s">%s</text>' % (
                    lab_x, y1 - w / 2 - 2, lab_anchor, col[a], ("%.1f" % v) if v < 10 else "%d" % round(v)))
    side(ins, "In")
    side(outs, "Out")
    for i, a in enumerate(acs):
        y = cy + off(i) * 0.6
        svg.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="%.1f" stroke-opacity="0.75"%s/>' % (
            ax, y, bx, y, col[a], 1.5 + 7.0 * flows[a]["OnBoard"] / max(big, flows[a]["OnBoard"]), dash[a]))
    for x, ap in ((ax, fr), (bx, to)):
        svg.append('<circle cx="%d" cy="%.1f" r="5" fill="var(--fg)"/>' % (x, cy))
        svg.append('<text x="%d" y="%.1f" font-size="13" font-weight="bold" text-anchor="middle" fill="var(--fg)">%s</text>' % (
            x, cy - n * gap * 0.3 - 12, esc(ap)))
    svg.append('<text x="%d" y="18" font-size="12" text-anchor="middle" fill="var(--muted)">passengers (first + economy) '
               'per departure, averaged over the traced departures as in the table</text>' % ((ax + bx) / 2))
    svg.append("</svg>")
    legend = " &nbsp; ".join(
        '<span style="color:%s;font-weight:bold"><svg width="36" height="10" class="legend-line"><line x1="0" y1="5" x2="36" y2="5" '
        'stroke="%s" stroke-width="3"%s/></svg> %s</span> <span class="muted">%d departures, %d passengers on this leg in all</span>' % (
            col[a], col[a], dash[a], esc(a), flows[a]["Departures"], int(round(totals[a]))) for a in acs)
    return "".join(svg) + '<div class="row">%s</div>' % legend


def page_tracking(q):
    from ..pages.tracking import data_tracking
    facts, _buttons = data_tracking(q)
    st = facts["settings"]
    chk = lambda name, on: '<input type="checkbox" name="%s" value="1"%s>' % (name, " checked" if on else "")
    rts = "".join('<div><label>%s %s</label> <span class="muted">%s</span></div>' % (
        chk("rt_" + r["route"]["id"], r["traced"]), esc(choice_label(r["route"])),
        esc(" ".join(a["id"] for a in r["aircraft"]) or "no aircraft yet")) for r in facts["routes"]) \
        or '<span class="muted">(no routes)</span>'
    singles = [a["id"] for a in facts["single_aircraft"]]
    out = ['<p class="muted">Optional tracers that follow passengers and cargo through the network without changing the game. '
           'They start with the next day you simulate, and they make the simulation a little slower, so leave them off when you do not need them. '
           'See HOW_IT_WORKS.md, section "Tracking".</p>',
           # every change is saved at once (the form submits itself), so a setting cannot be lost by pressing
           # Next day or Next month before saving; ticking a route (or an aircraft) is what switches flight traces on
           '<form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
           '<div><b>Flight traces</b> for every aircraft on these routes (also aircraft added to a route later; tick none to switch them off):</div>%s'
           '<div class="row">Single aircraft traced: %s %s</div>'
           '<div class="row"><label>%s <b>Travellers</b></label> <input class="num" name="per_day" value="%d" size="3"> per day, '
           '<label>%s include cargo packages</label> <label>%s only travellers who buy a ticket</label> '
           '<span class="muted">(those who stay home show where the service falls short)</span></div>'
           '<p class="muted">Changes are saved as soon as you make them (the number of travellers when you press Enter or leave the box).</p></form>' % (
               hidden("do", "tracking"), hidden("back", "/tracking"), rts,
               esc(", ".join(singles) or "none"), pop("/track_aircraft", "Track individual aircraft…", "aircraft"),
               chk("travellers", st["travellers"]), st["per_day"], chk("cargo", st["cargo"]), chk("flyers", st["flyers_only"])),
           '<div class="row">%s %s</div>' % (
               # unticks every route and aircraft (stops flight traces); the traces already recorded are kept
               button("untrace_all", "Clear all flights", "/tracking"),
               button("clear_tracking", "Clear tracking records", "/tracking", confirm="Delete all flight traces and travellers?"))]
    # comparison of traced aircraft on one leg
    legs = facts["legs"]
    if legs:
        cmp = facts["compare"]
        leg, pick = cmp["leg"], cmp["picked"]
        on_leg = [a["id"] for a in cmp["aircraft"]]
        out.append("<h2>Compare traced aircraft</h2>")
        # the leg and the aircraft ticks redraw the comparison at once
        out.append('<form method="get" action="/tracking" class="row" onchange="this.submit()">Leg %s %s '
                   '<span class="muted">(untick an aircraft to leave it out; with none ticked, all are shown)</span></form>' % (
            select("leg", [(x, x) for x in legs], leg),
            " ".join('<label>%s %s</label>' % (chk("cmp_" + a, a in pick), esc(a)) for a in on_leg)))
        out.append('<p class="muted">Passenger figures are averages per departure on %s. Through passengers stayed on board from the '
                   'previous stop; connecting passengers changed planes here; local passengers started their trip here. "Same day as another" counts departures on days when another of '
                   'these aircraft also left: they split that day\'s travellers between them.</p>' % esc(leg))
        out.append(table(cmp["rows"]))
        out.append(flow_svg(leg, cmp["flows"]))
    # lists
    flt = facts["aircraft_filter"]
    out.append("<h2>Traced flights</h2>")
    out.append('<form method="get" action="/tracking" class="row" onchange="this.submit()">%sAircraft %s</form>' % (
        hidden("leg", q.get("leg", "")) if q.get("leg") else "",
        select("aircraft", [("", "all")] + [(a["id"], a["id"]) for a in facts["traced_aircraft"]], flt)))
    out.append(keepwin_form("/tracking"))
    out.append(table([{"Departs": t["departs"], "Aircraft": t["aircraft"]["id"], "Route": route_tag(t["route"]) if t["route"] else "",
                       "Leg": t["from"] + "-" + t["to"], "On board": T.loads_text(t["loads"]), "LoadFactor": t["load_factor"],
                       "Revenue": t["revenue"], " ": pop("/trace?id=" + t["trace"], "details")} for t in facts["flights"]], raw=(" ",)))
    out.append("<h2>Travellers</h2>")
    rows, cols = facts["travellers"]["rows"], facts["travellers"]["columns"][2:]
    if rows:
        out.append('<p class="muted">Travellers counted by trip and the routes they flew, in columns of status and class. '
                   '"Stayed home: seats full" means every seat was taken; "fare" that the fare and travel time were not worth it. %s</p>' % (
                       pop("/travellers", "Show the list of travellers (with their stories)…", "list")))
    out.append(table(rows, ["Trip", "Flew on"] + cols, filters=True) if rows else '<p class="muted">(nothing to report yet)</p>')
    return layout("tracking", "Tracking", "".join(out))
