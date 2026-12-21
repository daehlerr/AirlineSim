"""to-do 239 part 2: the compare view, moved from web.py (the server keeps the shared pieces)"""
import math

from .. import util as U
from ..web import (PLAYER_COLORS, PLAYER_SYMBOLS, _month_label, esc, layout, rgb, select, shown_if, svg_symbol, table)


# ---------- build 47 (to-do 110): the Compare page ----------
COMPARE_TOPICS = [("money", "Money"), ("buying", "Buying"), ("types", "Aircraft types"), ("routes", "Routes"), ("policies", "Policies")]


LENGTH_BANDS = [(0, 500, "under 500 miles"), (500, 1000, "500-999 miles"), (1000, 2000, "1,000-1,999 miles"), (2000, 10 ** 9, "2,000 miles or more")]


def _counts_text(d):
    return ", ".join("%d %s" % (n, t) for t, n in sorted(d.items(), key=lambda x: (-x[1], x[0]))) if d else "-"


def _add_counts(acc, d):
    for t, n in d.items():
        acc[t] = acc.get(t, 0) + n


def CV_text(x):
    """build 62 (to-do 200): a month of the analysis record's people served, as text"""
    if "People" not in x:
        return "-"
    from .. import coverage as CV
    return "%s (%.1f%%)" % (CV.people_text(x["People"]), 100.0 * x.get("PeopleShare", 0.0))


def compare_chart(series, title, fmt=U.fmt_money, sc="linear", dl=None):
    """lines by month, one per airline: each carries its airline's symbol (about a dozen along it) and its name in the key,
    so no line is told apart by colour alone; another game's airlines are dashed. To-do 443 (Richard 23 Nov 2026): sc
    "linear" or "log" (the vertical axis); dl "year" or "1946" for dollars (None: not money)"""
    from . import scales as SC

    def when(mi):
        ym = U.month_from_index(mi)
        return ym[0] + (ym[1] - 1) / 12.0
    series = [dict(sr, Points=SC.deflate(sr["Points"], dl, when)) for sr in series] if dl else series
    pts = [pt for sr in series for pt in sr["Points"]]
    if len(pts) < 2:
        return '<p class="muted">The chart needs two months or more.</p>'
    xs = [x for x, _ in pts]
    x0, x1 = min(xs), max(xs)
    x1 = x1 if x1 > x0 else x0 + 1
    W, H, L, B = 860, 340, 95, 30
    ax = SC.axis([y for _, y in pts], sc, 10, H - B)
    if ax is None:
        return '<h3>%s</h3><p class="muted">No month is above zero, so the logarithmic scale has nothing to draw.</p>' % esc(title)
    sy, ticks, kept = ax
    dropped = len({x for x, y in pts if not kept(y)})

    def sx(x):
        return L + (x - x0) / (x1 - x0) * (W - L - 10)
    parts = ['<svg viewBox="0 0 %d %d" width="100%%" style="max-width:%dpx" role="img" aria-label="%s">' % (W, H, W, esc(title)),
             '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="currentColor"/>' % (L, H - B, W - 10, H - B),
             '<line x1="%d" y1="10" x2="%d" y2="%d" stroke="currentColor"/>' % (L, L, H - B)]
    for y in ticks:
        parts.append('<text x="%d" y="%.1f" font-size="11" text-anchor="end" fill="currentColor">%s</text>' % (L - 4, sy(y) + 4, esc(SC.short_money(y) if fmt is U.fmt_money else fmt(y))))
        if sc == "log":
            parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="currentColor" stroke-opacity="0.15"/>' % (L, sy(y), W - 10, sy(y)))
    if sc != "log" and min(ticks) < 0 < max(ticks):
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="currentColor" stroke-dasharray="2,3"/>' % (L, sy(0), W - 10, sy(0)))
    step_x = max(1, int(math.ceil((x1 - x0) / 10.0)))
    for x in range(int(x0), int(x1) + 1, step_x):
        parts.append('<text x="%.1f" y="%d" font-size="11" text-anchor="middle" fill="currentColor">%s</text>' % (
            sx(x), H - B + 16, esc(_month_label(x))))
    for i, sr in enumerate(series):
        p = sr["Points"]
        dash = ' stroke-dasharray="6,4"' if sr.get("Dashed") else ""
        for run in SC.runs(p, kept):
            parts.append('<polyline fill="none" stroke="%s" stroke-width="2"%s points="%s"/>' % (
                sr["Color"], dash, " ".join("%.1f,%.1f" % (sx(a), sy(b)) for a, b in run)))
        step = max(1, len(p) // 12)
        for a, b in p[i % step::step]:
            if kept(b):
                parts.append(svg_symbol(sr["Symbol"], sx(a), sy(b), 4, sr["Color"], 1.6))
        parts.append(svg_symbol(sr["Symbol"], L + 16, 16 + 16 * i, 4, sr["Color"], 1.6))
        parts.append('<text x="%d" y="%d" font-size="12" fill="%s">%s</text>' % (L + 26, 20 + 16 * i, sr["Color"], esc(sr["Label"])))
    parts.append("</svg>")
    return "<h3>%s</h3>" % esc(title) + "".join(parts) + SC.note(sc, dl, dropped)


def page_compare(q):
    """build 47 (to-do 110): any airlines of this game, and of another saved game, side by side over chosen months:
    money, buying, aircraft types, routes and policies, from the analysis record (analysis.py)"""
    from ..pages.compare import data_compare
    facts, _buttons = data_compare(q)
    out = ['<h2>Compare airlines</h2><p class="muted">From the analysis record (switched on and off on the Game page): '
           'each month\'s money, buying, aircraft types, routes and policy of every airline. Choose the airlines, the '
           'months and what to compare; another saved game of the same start (the same seed, say, with another policy) '
           'can be set beside this one. The page sets the results side by side; why they differ is for you to judge.</p>']
    other = facts["other_game"] or ""
    note = ('<p class="warn">%s.</p>' % esc(facts["note"][0].upper() + facts["note"][1:])) if facts["note"] else ""
    ms = [x["month"] for x in facts["months_recorded"]]
    games = facts["saved_games"]
    if not ms:
        out.append(note + '<p>Nothing recorded yet: the record writes each month down when the month ends%s.</p>' % (
            "" if facts["record_on"] else " (it is off: turn it on on the Game page)"))
        return layout("compare", "Compare", "".join(out))
    # the airlines that can be chosen: every airline with a month recorded (srcs: their names and colours, by game)
    keys = [(x["game"], x["airline"]) for x in facts["airlines"]]
    srcs = {}
    for x in facts["airlines"]:
        srcs.setdefault(x["game"], ({}, {}))[1][x["airline"]] = {"Name": x["name"], "Color": x["color"]}

    def label(k):
        sk, p = k
        nm = srcs[sk][1].get(p, {}).get("Name", p)
        return nm if sk == "A" else "%s (%s)" % (nm, other)

    def field(k):
        return "s_%s_%s" % k

    chosen = [(x["game"], x["airline"]) for x in facts["airlines"] if x["chosen"]]
    topic, lo, hi = facts["topic"], facts["from"], facts["to"]
    from . import scales as SC
    sc, dl = SC.choice(q)
    mopts = [(m, _month_label(m)) for m in ms]
    form = ['<form method="get" action="/compare" class="card"><div class="row">Airlines: %s</div>' % " ".join(
        '<label><input type="checkbox" name="%s" value="1"%s> %s %s</label>' % (
            field(k), " checked" if k in chosen else "", symbol_svg_of(k, srcs), esc(label(k))) for k in keys),
        '<div class="row">Compare %s from %s to %s (months recorded: %s to %s) Saved game beside this one %s %s <button>Compare</button></div></form>' % (
            select("topic", COMPARE_TOPICS, topic), select("from", mopts, lo), select("to", mopts, hi),
            esc(_month_label(ms[0])), esc(_month_label(ms[-1])),
            select("game", [("", "none")] + [(g, g) for g in games], other),
            # to-do 443 (Richard 23 Nov 2026): the money charts' scale and dollars
            SC.selects(sc, dl) if topic == "money" else "")]
    out.append(note + "".join(form))

    def months_of(k):
        return [(x["month"], x["record"]) for x in facts["months"]["%s_%s" % k]]

    def color(k):
        c = PLAYER_COLORS[(srcs[k[0]][1].get(k[1], {}).get("Color", 1) - 1) % len(PLAYER_COLORS)]
        return rgb(c, 0.8 if k[0] == "B" else 1.0)

    def sym(k):
        return PLAYER_SYMBOLS[(srcs[k[0]][1].get(k[1], {}).get("Color", 1) - 1) % len(PLAYER_SYMBOLS)]

    data = {k: months_of(k) for k in chosen}
    period = "%s to %s" % (_month_label(lo), _month_label(hi))
    if topic == "money":
        out.append(compare_chart([{"Label": label(k), "Color": color(k), "Symbol": sym(k), "Dashed": k[0] == "B",
                                   "Points": [(m, x["NetWorth"]) for m, x in data[k]]} for k in chosen], "Net worth at each month's end",
                                  sc=sc, dl=dl))
        out.append(compare_chart([{"Label": label(k), "Color": color(k), "Symbol": sym(k), "Dashed": k[0] == "B",
                                   "Points": [(m, x["Profit"]) for m, x in data[k]]} for k in chosen], "Profit each month", dl=dl))
        # build 62 (to-do 200): people served (records written before build 62 have none)
        if any("People" in x for k in chosen for _, x in data[k]):
            out.append(compare_chart([{"Label": label(k), "Color": color(k), "Symbol": sym(k), "Dashed": k[0] == "B",
                                       "Points": [(m, x["People"] / 1000.0) for m, x in data[k] if "People" in x]} for k in chosen],
                                     "People served at each month's end (millions)", fmt=lambda v: "%.1fM" % v))
        rows = []
        for k in chosen:
            d = data[k]
            if not d:
                continue
            pax = sum(x["Passengers"] for _, x in d)
            rows.append({"Airline": label(k), "Net worth at the start": d[0][1]["NetWorth"] - d[0][1]["Profit"],
                         "Net worth at the end": d[-1][1]["NetWorth"], "Revenue": sum(x["Revenue"] for _, x in d),
                         "Cost": sum(x["Cost"] for _, x in d), "Profit": sum(x["Profit"] for _, x in d), "Passengers": pax,
                         "Load factor": U.fmt_pct(sum(x["LoadFactor"] for _, x in d) / len(d)),
                         "Aircraft at the end": sum(d[-1][1]["Fleet"].values()), "Routes at the end": len([r for r in d[-1][1]["Routes"].values() if r["Aircraft"]]),
                         "Airports at the end": d[-1][1]["Airports"],
                         "People served at the end": CV_text(d[-1][1])})
        out.append("<h3>%s</h3>" % esc(period) + table(rows) +
                   '<p class="muted">Net worth at the start: at the end of the first month less its profit (about the start of it).</p>')
        rows = []
        for m in range(lo, hi + 1):
            row = {"Month": _month_label(m)}
            for k in chosen:
                x = dict(data[k]).get(m)
                row["%s net worth" % label(k)] = x["NetWorth"] if x else ""
                row["%s profit" % label(k)] = x["Profit"] if x else ""
            rows.append(row)
        out.append("<h3>Month by month</h3>" + table(rows))
    elif topic == "buying":
        rows = []
        for k in chosen:
            d = data[k]
            if not d:
                continue
            o, dl, sd = {}, {}, {}
            for _, x in d:
                _add_counts(o, x["Ordered"])
                _add_counts(dl, x["Delivered"])
                _add_counts(sd, x["Sold"])
            rows.append({"Airline": label(k), "Ordered": _counts_text(o), "Delivered": _counts_text(dl), "Sold": _counts_text(sd),
                         "Landing rights bought": sum(len(x["Rights"]) for _, x in d),
                         "Paid for landing rights": sum(x["RightsCost"] for _, x in d),
                         "Fleet at the end": _counts_text(d[-1][1]["Fleet"]), "On order at the end": _counts_text(d[-1][1]["OnOrder"])})
        out.append("<h3>%s</h3>" % esc(period) + table(rows))
        rows = []
        for m in range(lo, hi + 1):
            row = {"Month": _month_label(m)}
            for k in chosen:
                x = dict(data[k]).get(m)
                if not x:
                    row[label(k)] = ""
                    continue
                bits = [("ordered " + _counts_text(x["Ordered"])) if x["Ordered"] else "",
                        ("sold " + _counts_text(x["Sold"])) if x["Sold"] else "",
                        ("rights " + ", ".join(x["Rights"])) if x["Rights"] else ""]
                row[label(k)] = "; ".join(b for b in bits if b) or "-"
            rows.append(row)
        out.append("<h3>Month by month: aircraft ordered and sold, landing rights bought</h3>" + table(rows))
    elif topic == "types":
        rows = []
        for k in chosen:
            d = data[k]
            acc = {}
            for _, x in d:
                for t, v in x["Types"].items():
                    a = acc.setdefault(t, [0, 0, 0, 0, 0, 0])
                    for i in range(6):
                        a[i] += v[i]
            for t, a in sorted(acc.items()):
                rows.append({"Airline": label(k), "Type": t, "Aircraft at the end": d[-1][1]["Fleet"].get(t, 0) if d else 0,
                             "Aircraft-months flown": a[0], "Departures": a[1], "Passengers": a[2], "Revenue": a[3], "Cost": a[4],
                             "Profit": a[5], "Profit per aircraft-month": round(a[5] / a[0]) if a[0] else ""})
        out.append("<h3>%s: each type's results (its fixed costs counted)</h3>" % esc(period) + table(rows, filters=True))
    elif topic == "routes":
        rows, best = [], []
        for k in chosen:
            d = data[k]
            acc = {}
            for _, x in d:
                for rid, r in x["Routes"].items():
                    a = acc.setdefault(rid, {"Name": r["Name"], "Airports": r["Airports"], "Miles": r["Miles"], "Months": 0, "Passengers": 0,
                                             "Revenue": 0, "Profit": 0, "Feed": 0, "Aircraft": {}})
                    a["Months"] += 1 if r["Departures"] else 0
                    for f in ("Passengers", "Revenue", "Profit", "Feed"):
                        a[f] += r[f]
                    a["Aircraft"] = r["Aircraft"]
            last = d[-1][1]["Routes"] if d else {}
            for lo_m, hi_m, name in LENGTH_BANDS:
                rs = [(rid, a) for rid, a in acc.items() if lo_m <= a["Miles"] < hi_m and a["Months"]]
                if not rs:
                    continue
                rows.append({"Airline": label(k), "Length": name, "Routes flown": len(rs),
                             "Aircraft on them at the end": sum(sum(last.get(rid, {}).get("Aircraft", {}).values()) for rid, _ in rs),
                             "Passengers": sum(a["Passengers"] for _, a in rs), "Revenue": sum(a["Revenue"] for _, a in rs),
                             "Profit": sum(a["Profit"] for _, a in rs), "Connecting revenue": sum(a["Feed"] for _, a in rs),
                             "Average miles": round(sum(a["Miles"] for _, a in rs) / len(rs))})
            ranked = sorted([a for a in acc.values() if a["Months"]], key=lambda a: -(a["Profit"] + a["Feed"]))
            for tag, part in (("best", ranked[:5]), ("worst", ranked[-5:] if len(ranked) > 5 else [])):
                for a in part:
                    best.append({"Airline": label(k), "Rank": tag, "Route": a["Name"], "Airports": "-".join(a["Airports"]),
                                 "Miles": a["Miles"], "Months flown": a["Months"], "Aircraft at the end": _counts_text(a["Aircraft"]),
                                 "Profit": a["Profit"], "Connecting revenue": a["Feed"], "Together": a["Profit"] + a["Feed"]})
        # build 59 (item 15, Richard): four flat bar charts; the table under a "Table" check box
        out.append("<h3>%s: routes by length</h3>" % esc(period) + band_charts(rows, chosen, label, srcs) +
                   '<p class="muted">Point at a bar for its value, connecting revenue and average miles. Connecting revenue: what '
                   'the route\'s passengers paid for their onward flights on the airline\'s other routes, only for seats those '
                   'flights would otherwise not have sold.</p>' + shown_if("compare_lengths_table", "Table", table(rows)))
        out.append("<h3>Each airline's five best and five worst routes (profit and connecting revenue together)</h3>" + table(best, filters=True))
    else:
        texts = {k: facts["policy_texts"]["%s_%s" % k] for k in chosen}
        changes = {k: facts["policy_changes"]["%s_%s" % k] for k in chosen}
        lines = {k: [ln.strip() for ln in (t or "").splitlines() if ln.strip() and not ln.strip().startswith("#")] for k, t in texts.items()}
        common = set.intersection(*[set(v) for v in lines.values()]) if lines else set()
        cells = []
        for k in chosen:
            if texts[k] is None:
                cells.append('<td class="muted">no policy recorded by %s</td>' % esc(_month_label(hi)))
                continue
            since = max((m for m in changes[k] if m <= hi), default=None)
            body = "".join(('<div>%s</div>' % esc(ln)) if ln in common else ('<div><b>&#8800; %s</b></div>' % esc(ln)) for ln in lines[k])
            cells.append('<td style="font-family:monospace;white-space:pre-wrap">%s<div class="muted">(as written since %s)</div></td>' % (
                body, esc(_month_label(since)) if since else "?"))
        out.append("<h3>Policies at the end of %s</h3><p class=\"muted\">A line marked &#8800; (and in bold) is not in every "
                   "policy shown; unmarked lines are the same in all of them.</p>" % esc(_month_label(hi)) +
                   '<div class="tw"><table><tr>%s</tr><tr>%s</tr></table></div>' % (
                       "".join("<th>%s</th>" % esc(label(k)) for k in chosen), "".join(cells)))
        # when each airline's policy changed
        rows = []
        for k in chosen:
            for m in changes[k]:
                if lo <= m <= hi:
                    rows.append({"Airline": label(k), "Policy as written from the end of": _month_label(m)})
        if rows:
            out.append("<h3>Policy changes in %s</h3>" % esc(period) + table(rows))
    return layout("compare", "Compare", "".join(out))


def _short_num(v, money=False):
    a = abs(v)
    t = ("%.1fM" % (a / 1e6)) if a >= 1e6 else ("%.0fK" % (a / 1e3)) if a >= 1e4 else ("{:,.0f}".format(a))
    return ("-" if v < 0 else "") + ("$" if money else "") + t


BAND_SHORT = ["under 500", "500-999", "1,000-1,999", "2,000+"]


_HATCH = ['', '<path d="M0,6 L6,0" stroke="#fff" stroke-width="1.6"/>', '<path d="M0,0 L6,6 M0,6 L6,0" stroke="#fff" stroke-width="1.2"/>',
          '<circle cx="3" cy="3" r="1.3" fill="#fff"/>', '<path d="M0,3 L6,3" stroke="#fff" stroke-width="1.6"/>',
          '<path d="M3,0 L3,6" stroke="#fff" stroke-width="1.6"/>']


def band_charts(rows, chosen, label, srcs):
    """build 59 (item 15, Richard): routes by length as four small flat bar charts (Routes flown, Aircraft, Passengers,
    Profit), each with its own axis: the four length groups along the bottom, one bar for each airline ticked. Each airline
    has its own fill pattern and its symbol on top of its bars (so colour is not needed); pointing at a bar shows its value,
    connecting revenue and average miles"""
    names = [name for _, _, name in LENGTH_BANDS]
    by = {(r["Airline"], r["Length"]): r for r in rows}
    labs = [label(k) for k in chosen]
    if not labs:
        return ""
    metrics = [("Routes flown", "Routes flown", False), ("Aircraft", "Aircraft on them at the end", False),
               ("Passengers", "Passengers", False), ("Profit", "Profit", True)]
    W, H, L, B, T = 300, 204, 46, 34, 30     # T leaves room for the title above the airlines' symbols
    pw, ph = W - L - 6, H - B - T
    defs = []
    for i, k in enumerate(chosen):
        c = (srcs[k[0]][1].get(k[1], {}).get("Color", 1) - 1)
        col = rgb(PLAYER_COLORS[c % len(PLAYER_COLORS)])
        defs.append('<pattern id="bp%d" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="%s"/>%s</pattern>'
                    % (i, col, _HATCH[i % len(_HATCH)]))
    charts = []
    for title, field, money in metrics:
        vals = [[float(by.get((lab, nm), {}).get(field, 0) or 0) for lab in labs] for nm in names]
        lo = min([0.0] + [v for g in vals for v in g])
        hi = max([0.0] + [v for g in vals for v in g])
        if hi - lo <= 0:
            hi = lo + 1.0

        def y(v):
            return T + ph * (hi - v) / (hi - lo)
        parts = ['<svg width="%d" height="%d" role="img" aria-label="%s by route length"><defs>%s</defs>' % (W, H, esc(title), "".join(defs)),
                 '<text x="%d" y="13" font-size="12" font-weight="bold">%s</text>' % (L, esc(title))]
        for v in sorted({lo, 0.0, hi}):
            parts.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#999" stroke-width="%s"/>' % (L, L + pw, y(v), y(v), "1.2" if v == 0 else "0.5"))
            parts.append('<text x="%d" y="%.1f" font-size="10" text-anchor="end">%s</text>' % (L - 3, y(v) + 3, esc(_short_num(v, money))))
        gw = pw / len(names)
        n = len(labs)
        bw = min(22.0, (gw - 8) / max(1, n))
        for gi, nm in enumerate(names):
            x0 = L + gi * gw + (gw - bw * n) / 2
            for i, lab in enumerate(labs):
                v = vals[gi][i]
                r = by.get((lab, nm))
                x = x0 + i * bw
                top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
                tip = "%s, %s: %s %s" % (lab, nm, _short_num(v, money) if money else "{:,.0f}".format(v), title.lower())
                if r:
                    tip += "; connecting revenue %s; average miles %s" % (U.fmt_money(r["Connecting revenue"]), "{:,}".format(r["Average miles"]))
                parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#bp%d)" stroke="#333" stroke-width="0.6"><title>%s</title></rect>'
                             % (x + 1, top, max(0.5, bw - 2), max(0.5, bot - top), i, esc(tip)))
                if r:
                    c = (srcs[chosen[i][0]][1].get(chosen[i][1], {}).get("Color", 1) - 1)
                    sy = (top - 6) if v >= 0 else (bot + 6)
                    parts.append(svg_symbol(PLAYER_SYMBOLS[c % len(PLAYER_SYMBOLS)], x + bw / 2, sy, 3.5,
                                            rgb(PLAYER_COLORS[c % len(PLAYER_COLORS)]), 1.2))
            parts.append('<text x="%.1f" y="%d" font-size="10" text-anchor="middle">%s</text>' % (L + gi * gw + gw / 2, H - B + 14, esc(BAND_SHORT[gi])))
        parts.append('<text x="%.1f" y="%d" font-size="10" text-anchor="middle" fill="#666">miles</text></svg>' % (L + pw / 2, H - 4))
        charts.append("".join(parts))
    legend = " ".join('<span style="white-space:nowrap"><svg width="22" height="14"><defs>%s</defs><rect x="1" y="1" width="12" height="12" '
                      'fill="url(#bp%d)" stroke="#333" stroke-width="0.6"/></svg>%s %s</span>' % (defs[i], i, symbol_svg_of(k, srcs), esc(label(k)))
                      for i, k in enumerate(chosen))
    return ('<div class="row">%s</div><div style="display:flex;flex-wrap:wrap;gap:10px">%s</div>' % (legend, "".join(
        '<div class="card" style="padding:4px">%s</div>' % c for c in charts)))


def symbol_svg_of(k, srcs):
    c = (srcs[k[0]][1].get(k[1], {}).get("Color", 1) - 1)
    return '<svg width="14" height="14" class="legend-line">%s</svg>' % svg_symbol(
        PLAYER_SYMBOLS[c % len(PLAYER_SYMBOLS)], 7, 7, 4.5, rgb(PLAYER_COLORS[c % len(PLAYER_COLORS)]), 1.6)
