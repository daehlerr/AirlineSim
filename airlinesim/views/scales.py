"""to-do 443 (Richard 23 Nov 2026): the money charts' two switches, the vertical axis linear or logarithmic, and dollars of
each year or fixed 1946 dollars (the game's price level, data.price_level). Used by the History report's Net worth chart
and the Compare page's money charts"""
import math

from .. import data as D
from ..web import esc, select

SCALES = (("linear", "linear"), ("log", "logarithmic"))
DOLLARS = (("year", "dollars of each year"), ("1946", "1946 dollars"))


def choice(q):
    """(scale, dollars) asked in the query q, else linear and dollars of each year"""
    sc = q.get("scale") if q.get("scale") in dict(SCALES) else "linear"
    dl = q.get("dollars") if q.get("dollars") in dict(DOLLARS) else "year"
    return sc, dl


def selects(sc, dl):
    """the two boxes, for a GET form"""
    return (' <span class="nw">Scale %s</span> <span class="nw">Dollars %s</span>' % (
        select("scale", SCALES, sc, 'title="linear: equal steps of dollars; logarithmic: equal steps for each tenfold rise, '
               'so a steady rate of growth draws a straight line"'),
        select("dollars", DOLLARS, dl, 'title="dollars of each year: as the game counts them; 1946 dollars: each amount '
               'divided by the price level of its month, so inflation is taken out"')))


def short_money(v):
    """an axis label: $950, $12K, $3.5M, $120B, $2.96T (the full amounts are long enough to be cut off at the chart's edge)"""
    a = abs(v)
    for k, sfx in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= k:
            x = v / k
            txt = ("%.0f" % x) if abs(x) >= 100 or abs(x - round(x)) < 1e-9 else ("%.1f" % x if abs(x) >= 10 else "%.2f" % x).rstrip("0").rstrip(".")
            return ("-$" if v < 0 else "$") + txt.lstrip("-") + sfx
    return ("-$%.0f" if v < 0 else "$%.0f") % a


def level(t):
    """the price level at year fraction t (1946 = 1), log-interpolated within the year"""
    y = int(math.floor(t))
    a, b = D.price_level(y), D.price_level(y + 1)
    return a * (b / a) ** (t - y)


def deflate(points, dl, when=lambda x: x):
    """points [(x, dollars)] in the dollars chosen; when(x) gives x's year fraction"""
    if dl != "1946":
        return list(points)
    return [(x, v / level(when(x))) for x, v in points]


def note(sc, dl, dropped):
    """the words under a chart: what it shows and what it leaves out"""
    out = []
    if dl == "1946":
        out.append("in 1946 dollars (each month's amount divided by that month's price level)")
    if sc == "log":
        out.append("on a logarithmic scale: each step up is ten times the one below, so a steady rate of growth is a straight line")
    if dropped:
        out.append("a logarithmic scale cannot show zero or less, so %d month%s at or below $0 %s not drawn" % (
            dropped, "" if dropped == 1 else "s", "is" if dropped == 1 else "are"))
    return ('<p class="muted">Drawn %s.</p>' % esc("; ".join(out))) if out else ""


def log_ticks(lo, hi):
    """round values to label from lo to hi (both above 0): the powers of ten, with 2 and 5 times them when the range spans
    fewer than three of them"""
    a, b = int(math.floor(math.log10(lo))), int(math.ceil(math.log10(hi)))
    steps = (1, 2, 5) if b - a < 3 else (1,)
    ticks = [m * 10.0 ** e for e in range(a, b + 1) for m in steps]
    return [t for t in ticks if lo * 0.999 <= t <= hi * 1.001] or [lo, hi]


def axis(ys, sc, top, bottom):
    """(to_pixel, ticks, kept) for values ys drawn from pixel bottom (lowest) to top: linear from min(ys, 0) to max(ys), five
    labels; logarithmic over the values above 0 (kept(v) tells whether a value can be drawn)"""
    if sc == "log":
        pos = [y for y in ys if y > 0]
        if not pos:
            return None
        lo, hi = min(pos), max(pos)
        if hi <= lo:
            lo, hi = lo / 10.0, hi * 10.0
        lo = 10.0 ** math.floor(math.log10(lo))
        hi = 10.0 ** math.ceil(math.log10(hi)) if math.log10(hi) - math.floor(math.log10(hi)) > 1e-9 else hi
        ll, lh = math.log10(lo), math.log10(hi)
        return ((lambda y: bottom - (math.log10(y) - ll) / (lh - ll) * (bottom - top)), log_ticks(lo, hi), (lambda y: y > 0))
    y0, y1 = min(list(ys) + [0.0]), max(list(ys) + [0.0])
    if y1 == y0:
        y1 = y0 + 1
    return ((lambda y: bottom - (y - y0) / (y1 - y0) * (bottom - top)), [y0 + (y1 - y0) * k / 4 for k in range(5)],
            (lambda y: True))


def runs(points, kept):
    """the points split where a value cannot be drawn, so a line does not jump across the gap"""
    out, cur = [], []
    for x, y in points:
        if kept(y):
            cur.append((x, y))
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out
