"""Land and country borders under the maps (Richard 21 Dec 2026: "Yes, please add land masses (with an option for
country borders)"). The shapes are Natural Earth's (public domain), simplified by tools/make_geo.py into data/geo/.

The maps are drawn with longitude and latitude as straight x and y (see views/map.py), so a shape is drawn with the same
X and Y as the airports. A shape is drawn once for each copy of the world that the view crosses (a view of the Pacific
runs past 180 degrees east), only where it is in the view: its points far outside are pulled to the edge of the view and
points closer than about a pixel to the one before are left out, so even a zoomed view stays small."""
import json
import os

from . import data as D

_CACHE = {}
# a view wider than this many degrees uses the coarser land (the world, the mini map); a narrower one the finer land
COARSE_SPAN = 100.0


def _load(name):
    if name not in _CACHE:
        p = os.path.join(D.data_directory(), "geo", name + ".json")
        try:
            doc = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            _CACHE[name] = []
            return _CACHE[name]
        k = float(doc.get("scale", 100))
        shapes = []
        for flat in doc["lines"]:
            pts, x, y = [], 0, 0
            for i in range(0, len(flat), 2):
                x, y = (flat[i], flat[i + 1]) if i == 0 else (x + flat[i], y + flat[i + 1])
                pts.append((x / k, y / k))
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            shapes.append((pts, min(xs), max(xs), min(ys), max(ys)))
        _CACHE[name] = shapes
    return _CACHE[name]


def _path(pts, dx, X, Y, W, H, closed):
    """an SVG path for one shape shifted by dx degrees: points outside the view (with a margin) pulled to its edge, and
    points within about 0.7 pixel of the last one kept left out"""
    m = 4.0
    out, last = [], None
    for lon, lat in pts:
        x, y = X(lon + dx), Y(lat)
        x = -m if x < -m else (W + m if x > W + m else x)
        y = -m if y < -m else (H + m if y > H + m else y)
        if last is not None and abs(x - last[0]) < 0.7 and abs(y - last[1]) < 0.7:
            continue
        out.append("%.1f %.1f" % (x, y))
        last = (x, y)
    if len(out) < (3 if closed else 2):
        return ""
    return "M" + "L".join(out) + ("Z" if closed else "")


def _layer(name, w, e, s, n, X, Y, W, H, closed):
    paths = []
    for pts, x0, x1, y0, y1 in _load(name):
        if y1 < s or y0 > n:
            continue
        for dx in (-360.0, 0.0, 360.0):
            if x1 + dx < w or x0 + dx > e:
                continue
            d = _path(pts, dx, X, Y, W, H, closed)
            if d:
                paths.append(d)
    return paths


def map_layer(w, e, s, n, X, Y, W, H, borders=False):
    """the SVG for the land (and, if asked, the country borders) of the view west w to east e, south s to north n,
    drawn under everything else on the map; "" when the shapes are missing"""
    scale = "110m" if e - w > COARSE_SPAN else "50m"
    land = _layer("land_" + scale, w, e, s, n, X, Y, W, H, True)
    if not land:
        return ""
    out = ['<g id="maplandlayer" pointer-events="none"><path d="%s" fill="var(--map-land)" stroke="var(--map-coast)" '
           'stroke-width="0.8" stroke-linejoin="round" fill-rule="nonzero"/>' % "".join(land)]
    # the big lakes (the Great Lakes, Victoria, Baikal ...) as water over the land
    lakes = _layer("lakes_" + scale, w, e, s, n, X, Y, W, H, True)
    if lakes:
        out.append('<path d="%s" fill="var(--map-bg)" stroke="var(--map-coast)" stroke-width="0.6" stroke-linejoin="round"/>'
                   % "".join(lakes))
    if borders:
        b = _layer("borders_50m", w, e, s, n, X, Y, W, H, False)
        if b:
            out.append('<path id="mapborders" d="%s" fill="none" stroke="var(--map-border)" stroke-width="0.7" '
                       'stroke-dasharray="3,2" stroke-linejoin="round"/>' % "".join(b))
    out.append("</g>")
    return "".join(out)
