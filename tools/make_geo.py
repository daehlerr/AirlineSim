"""Makes data/geo/*.json, the land and country borders drawn on the maps, from Natural Earth (public domain,
https://www.naturalearthdata.com/; GeoJSON copies at https://github.com/nvkelso/natural-earth-vector/tree/master/geojson).

    python3 tools/make_geo.py FOLDER     (FOLDER holds ne_110m_land.geojson, ne_50m_land.geojson,
                                          ne_110m_lakes.geojson, ne_50m_lakes.geojson and
                                          ne_50m_admin_0_boundary_lines_land.geojson)

Each output file is {"source": ..., "scale": 100, "lines": [[x0, y0, dx1, dy1, dx2, dy2, ...], ...]}: longitudes and
latitudes in hundredths of a degree, the first point whole and each next one as the change from the one before (shorter
files). Points closer than TOL degrees to the line through their neighbours are dropped (Douglas-Peucker), so the files
stay small; land is a list of closed rings, borders a list of open lines."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "geo")
SOURCE = ("Natural Earth (public domain, naturalearthdata.com), %s, simplified for AirlineSim")


def dp(pts, tol):
    """Douglas-Peucker: the points that keep the line within tol of the original"""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L = (dx * dx + dy * dy) ** 0.5
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * (x - x1) - dx * (y - y1)) / L if L > 0 else ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
            if d > best:
                best, bi = d, i
        if bi >= 0 and best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def lines_of(path, kind):
    g = json.load(open(path, encoding="utf-8"))
    out = []
    for f in g["features"]:
        geo = f["geometry"]
        t, c = geo["type"], geo["coordinates"]
        if kind == "land":
            polys = [c] if t == "Polygon" else c
            for poly in polys:
                out += poly          # outer ring and any holes (lakes inside the land are few at these scales)
        else:
            out += [c] if t == "LineString" else c
    return out


def encode(lines, tol, closed, min_pts):
    res = []
    for ln in lines:
        pts = dp([(float(x), float(y)) for x, y in ln], tol)
        if len(pts) < min_pts:
            continue
        q = [(int(round(x * 100)), int(round(y * 100))) for x, y in pts]
        flat, px, py = [], 0, 0
        for i, (x, y) in enumerate(q):
            if i and x == px and y == py:
                continue
            flat += [x - px, y - py] if i else [x, y]
            px, py = x, y
        res.append(flat)
    return res


def main(folder):
    os.makedirs(OUT, exist_ok=True)
    jobs = [("land_110m", "ne_110m_land.geojson", "land", 0.05, 4, "1:110m land"),
            ("land_50m", "ne_50m_land.geojson", "land", 0.03, 4, "1:50m land"),
            ("lakes_110m", "ne_110m_lakes.geojson", "land", 0.05, 4, "1:110m lakes"),
            ("lakes_50m", "ne_50m_lakes.geojson", "land", 0.03, 4, "1:50m lakes"),
            ("borders_50m", "ne_50m_admin_0_boundary_lines_land.geojson", "border", 0.03, 2, "1:50m country boundary lines")]
    for name, src, kind, tol, min_pts, what in jobs:
        lines = encode(lines_of(os.path.join(folder, src), kind), tol, kind == "land", min_pts)
        doc = {"source": SOURCE % what, "scale": 100, "lines": lines}
        p = os.path.join(OUT, name + ".json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, separators=(",", ":"))
        print(p, len(lines), "lines", sum(len(x) // 2 for x in lines), "points", os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
