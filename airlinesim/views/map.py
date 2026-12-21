"""to-do 239 part 2: the map view, moved from web.py (the server keeps the shared pieces)"""
import math
import urllib.parse

from .. import data as D
from .. import geo as GEO
from .. import regional as RG
from .. import reports as RP
from .. import util as U
from .common import day, route_tag
from .reports import latest_words
from ..web import (PLAYER_SYMBOLS, UI, color_of, ensure_player, esc, hidden, layout, rgb, select, svg_symbol, symbol_icon, symbol_of, table)


# ---------- map ----------
# {west longitude, east longitude, south latitude, north latitude}; east may exceed 180 to cross the date line
MAP_REGIONS = {
    "World": (-180, 180, -58, 75), "North America": (-170, -50, 12, 72), "USA (lower 48)": (-127, -65, 23, 50),
    "Caribbean and Central America": (-102, -58, 5, 34), "South America": (-88, -30, -56, 14), "North Atlantic": (-80, 5, 30, 68),
    "Europe": (-25, 45, 34, 71), "Western Europe": (-11, 20, 36, 60), "Mediterranean": (-10, 40, 29, 47), "Africa": (-20, 55, -36, 38),
    "Middle East": (25, 65, 12, 45), "South Asia": (60, 100, 5, 35), "Southeast Asia": (90, 130, -12, 25), "East Asia": (100, 150, 18, 50),
    "Oceania": (110, 180, -48, 0), "Pacific": (130, 235, -25, 65)}



SIZE_BY = ("market", "population")   # build 74y (to-do 383): what the Map's circles show

def map_pos(c):
    a = D.airport(c)
    return a["Lat"], a["Lon"]


def gc_points(a, b, n=24):
    """points (lon, lat) along the great circle from airport a to airport b, with longitudes kept continuous"""
    p1 = [math.radians(x) for x in map_pos(a)]
    p2 = [math.radians(x) for x in map_pos(b)]
    v1 = (math.cos(p1[0]) * math.cos(p1[1]), math.cos(p1[0]) * math.sin(p1[1]), math.sin(p1[0]))
    v2 = (math.cos(p2[0]) * math.cos(p2[1]), math.cos(p2[0]) * math.sin(p2[1]), math.sin(p2[0]))
    om = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(v1, v2)))))
    if om < 1e-6:
        pts = [v1, v2]
    else:
        pts = []
        for i in range(n + 1):
            t = i / n
            s1 = math.sin((1 - t) * om) / math.sin(om)
            s2 = math.sin(t * om) / math.sin(om)
            pts.append(tuple(s1 * x + s2 * y for x, y in zip(v1, v2)))
    ll = [[math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(max(-1.0, min(1.0, p[2]))))] for p in pts]
    for k in range(1, len(ll)):
        ll[k][0] += 360.0 * round((ll[k - 1][0] - ll[k][0]) / 360.0)
    return ll


def wrap_lon(x, c):
    """shift a longitude into the window centred on the region"""
    return c + (x - c + 180.0) % 360.0 - 180.0


def wrap_path(path, c):
    d = wrap_lon(path[0][0], c) - path[0][0]
    return [[x + d, y] for x, y in path]


def route_stops(r):
    return r["Airports"] + [r["Airports"][0]] if r["Type"] == "Periodic" else r["Airports"]


def key_glyph(inner, half, label=""):
    """build 60 (Richard, 6 Nov 2026: "make the legend show the same symbol at the same size"): one legend picture drawn in
    the map's own units, centred on 0,0; the page scales it with the map (mapkey_scale in map_zoom_script)"""
    return ('<svg class="legend-line mapkey" width="%.1f" height="%.1f" data-s="%.2f" viewBox="%.2f %.2f %.2f %.2f"%s>%s</svg>' %
            (2 * half, 2 * half, 2 * half, -half, -half, 2 * half, 2 * half, ' aria-label="%s"' % esc(label) if label else "", inner))


def dot_legend(ps, size=False, k=None, sizeby="market"):
    """what the airport circles and the airline symbols mean (build 38, Richard's 37.3); build 60: every symbol is the map's
    own, at the map's size (k: the sizes route_map used)"""
    k = k or {"rad": 2.6, "big": 6.0, "ring": 2.5, "ring_w": 2.0, "sym": 3.5, "sym_w": 1.3, "pop": None}
    rad, big = k["rad"], k["big"]
    hold = symbol_of(ps[0]) if ps else "x"
    def held(stroke):
        return key_glyph('<circle r="%.1f" fill="var(--map-bg)" stroke="%s" stroke-width="1.6"/>%s' % (
            big, stroke, svg_symbol(hold, 0, 0, big * 0.5, "var(--fg)", k["sym_w"])), big + 1.5)
    items = ['<span>%s other airports</span>' % key_glyph(
                 '<circle r="%.1f" fill="none" stroke="var(--map-pt)" stroke-width="1.1"/>' % rad, rad + 1.5),
             # build 39 (38.12)
             '<span>%s not open yet</span>' % key_glyph(
                 '<circle r="%.1f" fill="none" stroke="var(--map-pt)" stroke-width="1" stroke-dasharray="1,1.6"/>' % (rad + 0.8), rad + 2.0),
             '<span>%s landing rights usable (the holder\'s symbol inside)</span>' % held("var(--fg)"),
             '<span>%s bought, not usable yet</span>' % held("var(--map-pend)")]
    if RG.on_q():
        r2 = rad + k["ring"]
        items.append('<span>%s shared port (any airline)</span>' % key_glyph(
            '<circle r="%.1f" fill="none" stroke="var(--map-pt)" stroke-width="1.1"/><circle r="%.1f" fill="none" stroke="var(--fg)" '
            'stroke-width="%.1f"/>' % (rad, r2, k["ring_w"]), r2 + k["ring_w"]))
    if size and k.get("pop"):
        # build 60 (Richard, 6 Nov 2026): the circle of a city of one million people at this zoom; to-do 257: a market of 1,000
        pr = k["pop"]
        what = ("a market of 1,000: one million people at the 1946 US income" if sizeby == "market" else
                "one million people")
        items.append(('<span>%s ' + what + '; airports with hardly any people, such as the '
                     'fuel stops CIS, AWK and SYA, have no grey circle</span>') % key_glyph(
                         '<circle r="%.1f" fill="var(--muted)" fill-opacity="0.18" stroke="var(--muted)" stroke-width="0.8"/>' % pr, pr + 1.0))
    if k.get("radius"):
        # to-do 261: the dashed line of Within N miles of an airport
        items.append('<span>%s %s</span>' % (key_glyph('<line x1="-9" y1="0" x2="9" y2="0" stroke="var(--fg)" stroke-opacity="0.6" '
                                                       'stroke-width="1.2" stroke-dasharray="6,4"/>', 10.0), esc(k["radius"])))
    items += ['<span>%s <b style="color:%s">%s</b></span>' % (key_glyph(
                  svg_symbol(symbol_of(x), 0, 0, k["sym"], "var(--map-bg)", 4.5) + svg_symbol(symbol_of(x), 0, 0, k["sym"], "var(--fg)", 1.6),
                  k["sym"] + 2.5, U.player_name(x)), rgb(color_of(x)), esc(U.player_name(x)))
              for x in ps]
    return '<div id="mapkey" class="row card">%s</div>' % " &nbsp;&nbsp; ".join(items)


def _map_box(text):
    """build 52 (to-do 122): the box "west,east,south,north" of a zoomed or panned map, or None when it is not a sensible one"""
    try:
        w, e, s, n = [float(x) for x in text.split(",")]
    except ValueError:
        return None
    if not all(math.isfinite(v) for v in (w, e, s, n)):
        return None
    s, n = max(-85.0, s), min(85.0, n)
    if e - w > 360.0:
        m = (w + e) / 2.0
        w, e = m - 180.0, m + 180.0
    if e - w < 2.0 or n - s < 1.0:
        return None
    # keep the centre within one turn of the globe, so that panning round and round does not run off
    d = 360.0 * math.floor(((w + e) / 2.0 + 180.0) / 360.0)
    return (w - d, e - d, s, n)


def map_zoom_bar(note=""):
    """build 52 (to-do 122): buttons that zoom and pan the map; the wheel, dragging and the arrow keys do the same.
    Build 74x (Richard 14 Nov 2026): the map's key (note) opens under a Legend button to the right of them"""
    b = '<button type="button" data-zoom="%s" title="%s">%s</button>'
    legend = ('' if not note else
              ' <button type="button" id="mapnotebtn" aria-expanded="false" aria-controls="mapnote" title="what the colours, '
              'symbols, lines and circles mean" onclick="var n=document.getElementById(\'mapnote\'),o=n.hidden;n.hidden=!o;'
              'this.setAttribute(\'aria-expanded\',o?\'true\':\'false\');this.innerHTML=o?\'Legend &#9662;\':\'Legend &#9656;\';'
              'try{localStorage.setItem(\'asMapNote\',o?\'1\':\'\');}catch(e){}">Legend &#9656;</button>')
    after = ('' if not note else '<div id="mapnote" hidden>%s</div><script>try{if(localStorage.getItem("asMapNote")){'
             'document.getElementById("mapnotebtn").click();}}catch(e){}</script>' % note)
    return ('<div class="row" id="mapzoom">' + " ".join(b % x for x in (
        ("in", "zoom in (mouse wheel up, or the + key while the pointer is on the map)", "+ Zoom in"),
        ("out", "zoom out (mouse wheel down, or the - key)", "&minus; Zoom out"),
        ("left", "pan west (drag the map, or the left arrow key while the pointer is on the map)", "&larr;"),
        ("right", "pan east", "&rarr;"), ("up", "pan north", "&uarr;"), ("down", "pan south", "&darr;"),
        ("world", "back to the whole world", "World"))) + legend +
        ' <span class="muted">Wheel to zoom at the pointer, drag to pan; arrow keys and + / &minus; work while the pointer is on the map.'
        ' Each view is drawn afresh, so it stays sharp.</span></div>' + after)


def map_size_bar():
    """build 75z (Richard, 20 Nov 2026: "I would like to be able to resize the Map view for larger or smaller screens"):
    buttons that make the map smaller or larger on the screen (a fifth each time), fit it to the window (as large as
    the window shows whole) or put it back to the standard 1,100 pixels; the choice is kept in this browser and holds
    for every view drawn (zoom, pan, filters). The map is the same drawing at any size: only the screen size changes"""
    b = '<button type="button" data-msize="%s" title="%s">%s</button>'
    return ('<div class="row" id="mapsize"><span class="nw">Map size on the screen:</span> ' + " ".join(b % x for x in (
        ("smaller", "make the map a fifth smaller", "&minus; Smaller"),
        ("larger", "make the map a fifth larger (it may grow wider than the window; scroll sideways)", "+ Larger"),
        ("fit", "as large as the window shows whole, and again whenever the window changes size", "Fit window"),
        ("standard", "back to the standard size: up to 1,100 pixels wide", "Standard"))) +
        ' <span class="muted" id="mapsizenow"></span></div>')


def map_zoom_script():
    """build 52 (to-do 122): turn the wheel, a drag, the buttons or the keys into a new box and draw the map for it;
    build 53 (to-do 129, Richard): the new view replaces only the map, its heading and its form, so the page does not
    jump back to the top (a full page load if that fails)"""
    return r'''<script>(function () {
  var cur = null;
  // build 60 (Richard, 6 Nov 2026): the legend's pictures are in the map's units; scale them as the map is scaled
  function mapkeyScale() {
    var m = document.getElementById('routemap'); if (!m) return;
    var k = m.getBoundingClientRect().width / m.viewBox.baseVal.width; if (!(k > 0)) return;
    [].forEach.call(document.querySelectorAll('svg.mapkey'), function (g) {
      var s = +g.getAttribute('data-s') * k; g.setAttribute('width', s.toFixed(1)); g.setAttribute('height', s.toFixed(1)); });
  }
  window.addEventListener('resize', mapkeyScale);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mapkeyScale);
  // build 75z (Richard, 20 Nov 2026: "resize the Map view for larger or smaller screens"): the map's width on the
  // screen, kept in this browser: "standard" (1,100 pixels at most), "fit" (as large as the window shows whole) or pixels
  // without browser storage (a private window) the choice holds until the page is left
  // build 91 (Richard 27 Nov 2026: in the Dashboard the map took too much space and hid its controls): a Dashboard panel
  // keeps its own size, apart from the Map page's, and fits the panel by itself
  var sizeMemo = null, embedded = !!document.getElementById('embdate'), SIZEKEY = embedded ? 'asDashMapSize' : 'asMapSize';
  function mapSizeGet() { var v = null; try { v = localStorage.getItem(SIZEKEY); } catch (e) {} return v || sizeMemo || (embedded ? 'fit' : 'standard'); }
  function px(n) { return Math.round(n).toLocaleString('en-US'); }
  function mapSize() {
    var m = document.getElementById('routemap'), mv = document.getElementById('mapview'); if (!m || !mv) return;
    var v = mapSizeGet(), main = document.querySelector('main'), ratio = m.viewBox.baseVal.height / m.viewBox.baseVal.width, w, words;
    if (v === 'standard') {
      mv.style.width = ''; mv.style.maxWidth = m.viewBox.baseVal.width + 'px'; m.style.maxWidth = m.viewBox.baseVal.width + 'px';
      if (main) main.style.maxWidth = '';
      words = 'standard: up to ' + px(m.viewBox.baseVal.width) + ' pixels wide, narrower if the window is';
    } else {
      if (v === 'fit') {
        // Richard 25 Nov 2026: in a Dashboard panel the window is the panel itself (its frame), so the map fits the panel;
        // build 91: below the map's controls, which stay in view (on the Map page, scroll down to the map)
        var room = window.innerHeight - 16 - (embedded ? Math.max(0, mv.getBoundingClientRect().top + window.scrollY) : 0);
        w = Math.min(document.documentElement.clientWidth - 32, room / ratio);
        words = (embedded ? 'fits this panel below its controls: ' : 'fits the window: ') + px(w) + ' pixels wide, the whole map in view' +
                (embedded ? ' (make the panel taller for a larger map)' : ' once scrolled down to it');
      } else {
        w = +v; words = px(w) + ' pixels wide' + (w > document.documentElement.clientWidth - 32 ? ', wider than the window (scroll sideways)' : '');
      }
      w = Math.max(320, Math.round(w));
      if (main) main.style.maxWidth = 'none';
      mv.style.maxWidth = 'none'; m.style.maxWidth = 'none'; mv.style.width = w + 'px';
    }
    var o = document.getElementById('mapsizenow'); if (o) o.textContent = 'Now ' + words + '.';
    mapkeyScale();
  }
  window.asMapSize = mapSize;
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-msize]'); if (!b) return;
    var mv = document.getElementById('mapview'); if (!mv) return;
    var a = b.getAttribute('data-msize'), now = mv.getBoundingClientRect().width, v;
    if (a === 'smaller') v = String(Math.max(320, Math.round(now / 1.2)));
    else if (a === 'larger') v = String(Math.min(6000, Math.round(now * 1.2)));
    else v = a;
    sizeMemo = v; try { localStorage.setItem(SIZEKEY, v); } catch (e) {}
    mapSize();
  });
  window.addEventListener('resize', function () { if (mapSizeGet() !== 'standard') mapSize(); });
  function init() {
    var m = document.getElementById('routemap'); if (!m) return;
    mapkeyScale();
    var b = m.getAttribute('data-box').split(',').map(Number), W = b[0], E = b[1], S = b[2], N = b[3];
    var f = document.querySelector('form[action="/map"]');
    var rs = f && f.querySelector('select[name=region]'), ar = document.getElementById('around');
    // build 55 (to-do 142, Richard): every option is kept the moment it changes: the address is updated (so the redraw
    // when the clock stops keeps it) and the game remembers it for the next time the Map is opened
    var redraw = null;
    if (f && !f.getAttribute('data-keep')) {
      f.setAttribute('data-keep', '1');
      f.addEventListener('change', function () {
        var kp = new URLSearchParams(new FormData(f));
        if (!kp.get('cf')) kp.set('cf', '1');
        var qs = kp.toString();
        try { history.replaceState(null, '', '/map?' + qs); } catch (e) {}
        fetch('/keepquery?' + new URLSearchParams({ page: 'map', q: qs }).toString(), { credentials: 'same-origin' }).catch(function () {});
        // Richard 29 Nov 2026 (a Dashboard panel's map took seconds to show North America): a changed setting draws the
        // map at once, as Draw map does, also while the clock runs; the page keeps its place. A region other than the
        // zoomed view drops the zoomed box
        var rg = f.querySelector('select[name=region]'), bx = f.querySelector('input[name=box]');
        if (rg && bx && rg.value !== 'custom') bx.remove();
        clearTimeout(redraw);
        redraw = setTimeout(function () { if (f.requestSubmit) f.requestSubmit(); else f.submit(); }, 150);
      });
    }
    if (rs && ar) rs.onchange = function () { ar.style.display = this.value == 'around' ? '' : 'none'; };
    function show(url) {
      m.style.opacity = '0.6';
      fetch(url, { credentials: 'same-origin' }).then(function (r) { if (!r.ok) throw r.status; return r.text(); }).then(function (html) {
        var d = new DOMParser().parseFromString(html, 'text/html');
        ['mapview', 'maphead', 'mapkey', 'maptracehead', 'maptraces', 'mapflowhead', 'mapflows'].forEach(function (id) { var o = document.getElementById(id), n = d.getElementById(id); if (o && n) o.replaceWith(n); });
        var fo = document.querySelector('form[action="/map"]'), fn = d.querySelector('form[action="/map"]'); if (fo && fn) fo.replaceWith(fn);
        try { history.replaceState(null, '', url); } catch (e) {}
        init();
        mapSize();
        if (window.asLastFilter && window.onTableFilter) window.onTableFilter.apply(null, window.asLastFilter);
      }).catch(function () { location.href = url; });
    }
    function go(w, e, s, n) {
      if (e - w > 360) { var c = (w + e) / 2; w = c - 180; e = c + 180; }
      if (e - w < 2) { var c2 = (w + e) / 2; w = c2 - 1; e = c2 + 1; }
      if (n - s < 1) { var c3 = (s + n) / 2; s = c3 - 0.5; n = c3 + 0.5; }
      if (n > 85) { s -= n - 85; n = 85; } if (s < -85) { n += -85 - s; s = -85; } n = Math.min(n, 85);
      var p = new URLSearchParams(f ? new FormData(f) : '');
      p.set('region', 'custom'); p.set('box', [w, e, s, n].map(function (v) { return v.toFixed(4); }).join(','));
      if (!p.get('cf')) p.set('cf', '1');
      show('/map?' + p.toString());
    }
    function at(ev) {   // the longitude and latitude under the pointer, and where it is across and down the map (0 to 1)
      var r = m.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
      return { fx: fx, fy: fy, lon: W + fx * (E - W), lat: N - fy * (N - S) };
    }
    function zoom(k, pt) {   // k > 1 zooms in, keeping the point under the pointer (or the centre) where it is
      pt = pt || { fx: 0.5, fy: 0.5, lon: (W + E) / 2, lat: (S + N) / 2 };
      var w = (E - W) / k, h = (N - S) / k, w0 = pt.lon - pt.fx * w, n0 = pt.lat + pt.fy * h;
      go(w0, w0 + w, n0 - h, n0);
    }
    function pan(dx, dy) { go(W + dx * (E - W), E + dx * (E - W), S + dy * (N - S), N + dy * (N - S)); }
    var acts = { 'in': function () { zoom(2); }, 'out': function () { zoom(0.5); }, left: function () { pan(-0.25, 0); },
      right: function () { pan(0.25, 0); }, up: function () { pan(0, 0.25); }, down: function () { pan(0, -0.25); },
      world: function () { var p = new URLSearchParams(f ? new FormData(f) : ''); p.set('region', 'World'); p.delete('box');
        show('/map?' + p.toString()); } };
    [].forEach.call(document.querySelectorAll('#mapzoom [data-zoom]'), function (x) { x.onclick = acts[x.getAttribute('data-zoom')]; });
    // the wheel: each notch zooms by half again, shown at once by stretching the picture, drawn afresh when the wheel stops
    var k = 1, last = null, timer = null;
    m.addEventListener('wheel', function (ev) {
      ev.preventDefault(); last = at(ev);
      k *= ev.deltaY < 0 ? 1.5 : 1 / 1.5; k = Math.max(1 / 16, Math.min(16, k));
      m.style.transformOrigin = (last.fx * 100) + '% ' + (last.fy * 100) + '%'; m.style.transform = 'scale(' + k + ')';
      clearTimeout(timer); timer = setTimeout(function () { if (Math.abs(k - 1) > 0.01) zoom(k, last); else m.style.transform = ''; }, 350);
    }, { passive: false });
    // dragging: the picture follows the pointer; let go to draw the new view (a plain click stays a click)
    var drag = null;
    m.addEventListener('pointerdown', function (ev) { if (ev.button !== 0) return; drag = { x: ev.clientX, y: ev.clientY, moved: false };
      m.setPointerCapture(ev.pointerId); });
    m.addEventListener('pointermove', function (ev) {
      if (!drag) return; var dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) { drag.moved = true; m.style.cursor = 'grabbing'; }
      if (drag.moved) m.style.transform = 'translate(' + dx + 'px,' + dy + 'px)';
    });
    m.addEventListener('pointerup', function (ev) {
      if (!drag) return; var d = drag; drag = null; m.style.cursor = '';
      if (!d.moved) return;
      var r = m.getBoundingClientRect();
      pan(-(ev.clientX - d.x) / r.width, (ev.clientY - d.y) / r.height);
    });
    cur = { acts: acts, over: m.matches(':hover') };
    m.addEventListener('mouseenter', function () { cur.over = true; }); m.addEventListener('mouseleave', function () { cur.over = false; });
  }
  init();
  mapSize();
  // the arrow and + - keys while the pointer is over the map (one listener for every view drawn)
  document.addEventListener('keydown', function (ev) {
    var t = ev.target;
    if (!cur || !cur.over || ev.ctrlKey || ev.metaKey || ev.altKey || (t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName))) return;
    var a = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down', '+': 'in', '=': 'in', '-': 'out' }[ev.key];
    if (a) { ev.preventDefault(); ev.stopImmediatePropagation(); cur.acts[a](); }
  }, true);
})();</script>'''


def preview_setup(q):
    """build 74z (to-do 384): the next new game's world as the Game page's World box gives it, or as the query names it
    (world, world_seed): (mode, seed, start year, fixed airports)"""
    from .. import web as WB
    mode = q.get("world") if q.get("world") in D.WORLD_MODES else WB.UI.get("world", "off")
    try:
        seed = int(q.get("world_seed"))
    except (TypeError, ValueError):
        seed = WB.next_world_seed()
    try:
        yr = int(str(WB.UI.get("start_date") or "")[:4])
    except ValueError:
        yr = D.default_config()["StartDate"][0]
    return mode, seed, yr, WB.new_game_config().get("WorldFixed", [])


def place_labels(items, fs, width, height):
    """build 75g (Richard 15 Nov 2026: airport codes missing on the Map, NYC among them): items are (text, x, y, gap) in
    the order they should get the best places; each label goes to the right of its airport, else to the left, above or
    below, the first place that neither overlaps a label already placed nor leaves the map; when none is free it goes to
    the right anyway, so no airport is left without its label. Gives (text, x, y, text-anchor)"""
    placed, out = [], []
    for txt, x, y, gap in items:
        w, h = 0.72 * fs * len(txt) + 2, float(fs)

        def box(c):
            cx, cy, a = c
            x0 = cx if a == "start" else (cx - w if a == "end" else cx - w / 2)
            return x0, cy - 0.8 * h, x0 + w, cy + 0.2 * h
        cands = [(x + gap, y - 3, "start"), (x - gap, y - 3, "end"), (x, y - gap - 2, "middle"), (x, y + gap + h - 1, "middle")]
        choice = cands[0]
        for c in cands:
            b = box(c)
            if b[0] < 0 or b[2] > width or b[1] < 0 or b[3] > height:
                continue
            if not any(b[0] < q[2] and q[0] < b[2] and b[1] < q[3] and q[1] < b[3] for q in placed):
                choice = c
                break
        placed.append(box(choice))
        out.append((txt,) + choice)
    return out


def page_map_preview(q):
    """build 74z (to-do 384, Richard 14 Nov 2026: "please have the Map page draw the world with the market figures from the
    currently selected city-shuffle. As a player, I want to see whether the game will be of interest before I start it"):
    the next new game's world, dealt as the Game page's World box and world seed would deal it, with each airport's grey
    circle (market or population) at the start; the game in progress (its routes, rights, numbers) is not drawn"""
    mode, seed, yr, fixed = preview_setup(q)
    if q.get("keep") == "1":
        # to-do 550 (Richard 21 Dec 2026: back on the Game page the World box was "real world" again): opened from the
        # Game page's See it on the Map, the World box and world seed shown are kept as the next game's choice
        from .. import web as WB
        WB.UI["world"] = mode
        if q.get("world_seed_mode") in ("random", "specified"):
            WB.UI["world_seed_mode"] = q["world_seed_mode"]
        if q.get("world_seed_mode") != "random" and str(q.get("world_seed") or "").isdigit() and int(q["world_seed"]) > 0:
            WB.UI["world_seed"] = int(q["world_seed"])
        WB.save_settings()
    world = D.preview_world(mode, seed, yr, fixed)
    region = q.get("region") if q.get("region") in MAP_REGIONS else "World"
    sizeby = q.get("sizeby") if q.get("sizeby") in SIZE_BY else "market"
    w, e, s, n = MAP_REGIONS[region]
    c = (w + e) / 2.0
    mid_lat = (s + n) / 2.0
    Wd = 1100.0
    H = Wd * (n - s) / ((e - w) * max(0.3, math.cos(math.radians(mid_lat))))
    X = lambda lon: (lon - w) / (e - w) * Wd
    Y = lambda lat: (n - lat) / (n - s) * H
    opened = [k for k in D.airport_codes() if D.airport(k)["Opens"] <= yr]
    val = lambda k: world[k]["Market"] if sizeby == "market" else world[k]["Pop"]
    # to-do 436 (Richard 22 Nov 2026): 1946's largest market is the standard circle whatever the year, times Map.CircleSize
    ref = D.circle_reference(sizeby)
    zoom = min(4.0, math.sqrt(360.0 / max(1.0, e - w))) * D.circle_size()
    inside = lambda k: s - 1 <= map_pos(k)[0] <= n + 1 and w - 1 <= wrap_lon(map_pos(k)[1], c) <= e + 1
    svg = ['<svg id="routemap" viewBox="0 0 %.0f %.0f" width="100%%" style="max-width:%.0fpx;background:var(--map-bg);'
           'border:1px solid var(--line)" role="img" aria-label="Preview of the next game\'s world">' % (Wd, H, Wd),
           '<style>.lbl{paint-order:stroke;stroke:var(--label-halo);stroke-width:3px;stroke-linejoin:round}</style>']
    svg.append(GEO.map_layer(w, e, s, n, X, Y, Wd, H, map_borders_chosen()))     # to-do 548: the land, as on the Map
    grid = 30 if e - w > 90 else (10 if e - w > 30 else 5)
    gx = grid * math.ceil(w / grid)
    while gx <= e:
        svg.append('<line x1="%.1f" y1="0" x2="%.1f" y2="%.1f" stroke="var(--map-grid)" stroke-width="0.7"/>' % (X(gx), X(gx), H))
        gx += grid
    gy = grid * math.ceil(s / grid)
    while gy <= n:
        svg.append('<line x1="0" y1="%.1f" x2="%.1f" y2="%.1f" stroke="var(--map-grid)" stroke-width="0.7"/>' % (Y(gy), Wd, Y(gy)))
        svg.append('<text x="3" y="%.1f" font-size="10" fill="var(--muted)">%d&#176;</text>' % (Y(gy) - 2, gy))
        gy += grid

    def people(pk):
        return ("%.1f million" % (pk / 1000.0)) if pk >= 1000 else ("%s thousand" % format(int(round(pk)), ",")
                                                                    if round(pk) else "under a thousand")

    def tip(k):
        v = world[k]
        return "%s: market %s (%s people, income %.2f of the 1946 US)%s" % (
            D.airport_label(k), format(int(round(v["Market"])), ",") if round(v["Market"]) else "under 1", people(v["Pop"]),
            v["Income"], " (numbers dealt from %s)" % D.airport_label(v["From"]) if v["From"] else "")
    shown = [k for k in opened if inside(k)]
    for k in sorted(shown, key=lambda k: -val(k)):
        la, lo = map_pos(k)
        rad = 15.0 * zoom * math.sqrt(val(k) / ref)
        if rad >= 0.5:
            svg.append('<circle class="popsize" cx="%.1f" cy="%.1f" r="%.1f" fill="var(--muted)" fill-opacity="0.18" '
                       'stroke="var(--muted)" stroke-width="0.8"><title>%s</title></circle>' % (
                           X(wrap_lon(lo, c)), Y(la), rad, esc(tip(k))))
    dot = 2.6 if e - w > 90 else 3.0
    for k in shown:
        la, lo = map_pos(k)
        svg.append('<g><title>%s</title><circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="var(--map-pt)" '
                   'stroke-width="1.1"/></g>' % (esc(tip(k)), X(wrap_lon(lo, c)), Y(la), dot))
    # every airport carries its code (build 75g, Richard: before, only the 25 or 40 biggest markets did, so a home city
    # dealt a small market, such as New York with a market of 2, had none); the biggest markets get the best places
    items = []
    for k in sorted(shown, key=lambda k: -val(k)):
        la, lo = map_pos(k)
        items.append((k, X(wrap_lon(lo, c)), Y(la), dot + 2))
    for txt, x, y, anchor in place_labels(items, 11, Wd, H):
        svg.append('<text class="lbl" x="%.1f" y="%.1f" font-size="11" fill="var(--fg)" text-anchor="%s">%s</text>' % (
            x, y, anchor, esc(txt)))
    svg.append("</svg>")
    top = sorted(opened, key=lambda k: -world[k]["Market"])[:12]
    rows = [{"Airport": D.airport_label(k), "Region": D.airport(k)["Region"], "Market": int(round(world[k]["Market"])),
             "People": people(world[k]["Pop"]), "Income": "%.2f" % world[k]["Income"],
             "Numbers from": D.airport_label(world[k]["From"]) if world[k]["From"] else "its own"} for k in top]
    label = D.WORLD_LABELS[mode] + ("" if mode == "off" else ", world seed %d" % seed)
    form = ('<form method="get" action="/map" class="card">%s<div class="row"><span class="nw">Region %s</span> '
            '<span class="nw">World %s</span> <span class="nw">world seed <input class="num" name="world_seed" value="%d"></span> '
            '<span class="nw">circles by %s</span> <button>Draw preview</button> <a href="/map?cf=1">Back to this game\'s map</a> '
            '<a href="/game#new">Game page</a></div></form>' % (
                hidden("preview", "next"), select("region", [(r, r) for r in MAP_REGIONS], region),
                select("world", [(m, D.WORLD_LABELS[m]) for m in D.WORLD_MODES], mode), seed,
                select("sizeby", [("market", "market"), ("population", "population")], sizeby)))
    head = ('<h2 id="maphead">Preview: the next new game\'s world (%s, at the start of %d)</h2><p class="warn">&#9888; This is '
            '<b>not</b> the game in progress: no routes or landing rights are drawn. It is the world a new game started now '
            'would be dealt, with the World box and world seed above (as the Game page\'s set-up form has them unless you change '
            'them here). A circle\'s area is the airport\'s %s; hover over an airport for its people, income and market.</p>' % (
                esc(label), yr, "market (people times income to the power 1.5, in proportion to the travellers it makes)"
                if sizeby == "market" else "people"))
    note = ('<p class="muted">Changing the World box or the world seed here only draws another preview; the next game takes '
            'what the Game page\'s set-up form says. Fuel stops and the airports that open later keep their own numbers.</p>')
    return layout("map", "Map", form + head + "".join(svg) + "<h3>The twelve largest markets</h3>" + table(rows) + note)


# ---------- to-do 423: traveller paths ----------
TRACE_DASH = {"nonstop": "", "through (stays on board)": "10,4"}     # connecting trips: "3,4"


def trace_dash(trip):
    return TRACE_DASH.get(trip, "3,4")


def trace_width(x, top):
    """a path's line is as wide as its travellers: 1.2 px for the fewest up to 9 px for the most"""
    return 1.2 + 7.8 * (x / top if top > 0 else 0.0)


def trace_points(stops, c):
    """the great-circle legs of an itinerary as one line, its longitudes kept continuous from leg to leg"""
    pts = []
    for a, b in zip(stops, stops[1:]):
        seg = gc_points(a, b)
        if pts:
            d = 360.0 * round((pts[-1][0] - seg[0][0]) / 360.0)
            pts.extend([[x + d, y] for x, y in seg[1:]])
        else:
            pts.extend(seg)
    return wrap_path(pts, c) if pts else pts


def trace_words(t, tr):
    via = t["stops"][1:-1]
    return "%s: %s travellers (%s of the leg's), %s%s, with %s" % (
        " \u2192 ".join(t["stops"]), "{:,.0f}".format(t["travellers"]), "%.0f%%" % (100 * t["share"]) if t["share"] is not None else "share not worked out",
        t["trip"], (", changing or stopping at " + ", ".join(via)) if via and not t["trip"].startswith("connecting") else "",
        t["airline"]["name"])


def trace_layer(tr, c, X, Y, pts_attr, seen, W, H):
    """the travellers on one leg drawn by itinerary: one line per itinerary from its first airport (a small square) to its
    last (an arrowhead), as wide as its travellers, solid for nonstop, long dashes for through trips, dots for connections;
    the traced leg itself a dashed line on a light band, labelled with its travellers"""
    paths = tr["paths"]
    top = max(t["travellers"] for t in paths)
    out = ['<g id="tracelayer"><defs><marker id="trarrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="12" markerHeight="12" '
           'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="var(--fg)"/></marker></defs>']
    for t in paths:          # the biggest first, so the smaller lines lie on top of them
        pts = trace_points(t["stops"], c)
        if len(pts) < 2:
            continue
        dash = trace_dash(t["trip"])
        x0, y0 = X(pts[0][0]), Y(pts[0][1])
        out.append('<g class="trace"><title>%s</title><polyline fill="none" stroke="var(--fg)" stroke-opacity="0.55" stroke-width="%.1f" '
                   'stroke-linecap="round" stroke-linejoin="round"%s marker-end="url(#trarrow)" points="%s"/>'
                   '<rect x="%.1f" y="%.1f" width="7" height="7" fill="var(--fg)" stroke="var(--map-bg)" stroke-width="1"/></g>' % (
                       esc(trace_words(t, tr)), trace_width(t["travellers"], top), ' stroke-dasharray="%s"' % dash if dash else "",
                       pts_attr(pts), x0 - 3.5, y0 - 3.5))
    a = tr["asked"]
    if a.get("from") and a.get("to"):
        pts = wrap_path(gc_points(a["from"], a["to"]), c)
        words = "%s leg %d, %s to %s: %s travellers last period" % (route_tag(a["route"]), a["leg"], a["from"], a["to"],
                                                                   "{:,.0f}".format(tr["total_travellers"]))
        out.append('<g class="traceleg"><title>%s</title><polyline fill="none" stroke="var(--map-bg)" stroke-width="8" stroke-linecap="round" points="%s"/>'
                   '<polyline fill="none" stroke="var(--fg)" stroke-width="3" stroke-dasharray="7,4" points="%s"/></g>' % (
                       esc(words), pts_attr(pts), pts_attr(pts)))
        mid = pts[len(pts) // 2]
        if seen(*mid):
            out.append('<text class="lbl" x="%.1f" y="%.1f" font-size="12" font-weight="bold" text-anchor="middle" fill="var(--fg)">'
                       '%s travellers</text>' % (min(max(X(mid[0]), 60.0), W - 60.0), max(Y(mid[1]) - 9, 12), "{:,.0f}".format(tr["total_travellers"])))
    out.append('</g>')
    return "".join(out)


def trace_box_for(codes):
    """the "west,east,south,north" box of a map that shows all these airports with a margin (longitudes taken the short
    way round from the first)"""
    if not codes:
        return None
    la0, lo0 = map_pos(codes[0])
    lons, lats = [], []
    for k in codes:
        la, lo = map_pos(k)
        lons.append(lo0 + (lo - lo0 + 180.0) % 360.0 - 180.0)
        lats.append(la)
    w, e, s, n = min(lons), max(lons), min(lats), max(lats)
    mx, my = max(4.0, 0.12 * (e - w)), max(3.0, 0.12 * (n - s))
    w, e, s, n = w - mx, e + mx, max(-85.0, s - my), min(85.0, n + my)
    if e - w > 360.0:
        w, e = -180.0, 180.0
    return "%.2f,%.2f,%.2f,%.2f" % (w, e, s, n)


def trace_map_link(rid, leg, codes):
    """the Map drawing the travellers' paths on a leg, zoomed to the airports they used"""
    box = trace_box_for(codes)
    q = [("cf", "1"), ("trace", "%s:%d" % (rid, leg)), ("size", "1"), ("labels", "Codes")]
    q += [("region", "custom"), ("box", box)] if box else [("region", "World")]
    return "/map?" + "&".join("%s=%s" % (k, urllib.parse.quote(v, safe=":,")) for k, v in q)


def trace_form(tr):
    """the map form's choice of a leg whose travellers' paths are drawn (Flow mode, once a period has been settled)"""
    if not tr.get("ready"):
        a = tr.get("asked")
        return hidden("trace", "%s:%d" % (a["route"]["id"], a["leg"])) if a else ""
    cur = "%s:%d" % (tr["asked"]["route"]["id"], tr["asked"]["leg"]) if tr.get("asked") else "None"
    opts = [("None", "none")] + [(x["value"], "%s leg %d %s-%s" % (route_tag(x["route"]), x["leg"], x["from"], x["to"])) for x in tr["choices"]]
    return ('<span class="nw" title="Flow mode: draw where the travellers on one leg started and where they were going, last period">'
            'Traveller paths on %s</span> ' % select("trace", opts, cur))


def trace_head(tr):
    """a line above the map saying whose paths are drawn, or why none are"""
    a = tr.get("asked")
    if not a:
        return '<p id="maptracehead" hidden></p>'
    what = "%s leg %d" % (esc(route_tag(a["route"])), a["leg"])
    if not tr.get("ready"):
        txt = ('&#9888; No traveller paths to draw for %s: %s' % (what, esc(
            "play a period in Flow mode first; the paths are the flow model's last period." if tr.get("flow_mode") else
            "traveller paths come from the flow model, so the Map draws them in Flow mode (Game page, How passengers are settled: "
            "by the flow model), after its first period. Day by day, Tracking follows simulated passengers.")))
        return '<p id="maptracehead" class="warn">%s</p>' % txt
    if not tr.get("paths"):
        return '<p id="maptracehead" class="warn">&#9888; Nobody rode %s in the period settled last (%d days from %s), or the leg did not fly.</p>' % (
            what, tr["period"]["days"], esc(day(tr["period"]["from"])))
    return ('<p id="maptracehead"><b>Traveller paths on %s%s</b>: %s travellers in the %d days from %s, by itinerary from where they '
            'started (&#9632;) to where they were going (&#10148;). The other routes are drawn faint. The table under the map lists '
            'the paths.%s</p>' % (what, " (%s to %s)" % (esc(a["from"]), esc(a["to"])) if a.get("from") else "",
                                 "{:,.0f}".format(tr["total_travellers"]), tr["period"]["days"], esc(day(tr["period"]["from"])),
                                 latest_words(tr["period"])))


def trace_ways(ways, most=3):
    """the legs an itinerary flew, as route and leg; when many routes fly the same airports (a 1952 hub had 20 ways from New
    York to Pittsburgh), the first few ways and how many more"""
    words = "; or ".join(", ".join("%s leg %d" % (h["route"], h["leg"]) for h in hs) for hs in ways[:most])
    n = len(ways) - most
    return words + ("; and %d more way%s over other routes" % (n, "" if n == 1 else "s") if n > 0 else "")


def trace_table(tr):
    """the paths drawn, as a table with a sample of each line"""
    if not tr.get("paths"):
        return '<div id="maptraces"></div>'
    top = max(t["travellers"] for t in tr["paths"])
    rows = []
    for t in tr["paths"]:
        dash = trace_dash(t["trip"])
        sample = ('<svg width="50" height="12" class="legend-line"><line x1="2" y1="6" x2="44" y2="6" stroke="var(--fg)" stroke-opacity="0.7" '
                  'stroke-width="%.1f"%s/><path d="M42,1 L50,6 L42,11 z" fill="var(--fg)"/></svg>' % (
                      trace_width(t["travellers"], top), ' stroke-dasharray="%s"' % dash if dash else ""))
        rows.append({"": sample, "Started at": t["from"], "Airports on the way": "-".join(t["stops"]), "Going to": t["to"], "Trip": t["trip"],
                     "Airline": t["airline"]["name"], "Legs flown": trace_ways(t["ways"]),
                     "Travellers": "{:,.0f}".format(t["travellers"]),
                     "Share": "%.1f%%" % (100 * t["share"]) if t["share"] is not None else "not worked out"})
    lo = tr["left_out"]
    n_lo = lo["paths"]
    more = ("" if not n_lo else '<p class="muted">%s not drawn.</p>' % (
        ("%d itinerar%s with under half a traveller %s" % (n_lo, "y" if n_lo == 1 else "ies", "is" if n_lo == 1 else "each are"))
        if lo.get("tiny_only") else "%d smaller itinerar%s (%s travellers) %s" % (
            n_lo, "y" if n_lo == 1 else "ies", "{:,.0f}".format(lo["travellers"]), "is" if n_lo == 1 else "are")))
    return ('<div id="maptraces"><h3>Traveller paths on %s leg %d</h3>%s%s<p class="muted">The flow model\'s own travellers (first and '
            'economy) of the last period it settled, itinerary by itinerary, so each line is everyone who took that path, not one '
            'person; Reports, Traveller traces samples single travellers with their flights. Line width grows with the travellers; '
            'solid lines are nonstop trips, long dashes through trips (the traveller stays on board), dots trips that change '
            'plane. A square marks where they started, an arrowhead where they were going; the traced leg is the dashed line on '
            'a light band.</p></div>' % (
                esc(route_tag(tr["asked"]["route"])), tr["asked"]["leg"], table(rows, raw=("",)), more))


# ---------- build 75v (Richard's 2-c): flows, the map as a two-way network graph ----------
FLOW_GAP = 3.0           # px between the line of a leg's two directions (and between two routes' lines on one pair)
FLOW_HEAD_AT = 0.3       # build 75w (Richard): an arrowhead this far along from where its arrow starts, so the two heads
                         # of a leg stand apart and face each other, each pointing at the other's first airport


def flow_width(x, top):
    """an arrow is as wide as its travellers: 1.5 px for the fewest up to 12 px for the busiest leg shown"""
    return 1.5 + 10.5 * (x / top if top > 0 else 0.0)


def flow_offset(pts, d):
    """the screen points pts moved d px to the right of the way they run, so the two directions of a leg lie side by side
    (each keeps to its right, as traffic does)"""
    out = []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        h = math.hypot(dx, dy) or 1.0
        out.append((x - dy / h * d, y + dx / h * d))
    return out


def flow_point(pts, f):
    """the point a share f of the way along a line of screen points, and the direction of the line there"""
    segs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    goal, run = f * sum(segs), 0.0
    for (a, b), s in zip(zip(pts, pts[1:]), segs):
        if run + s >= goal and s > 0:
            t = (goal - run) / s
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), ((b[0] - a[0]) / s, (b[1] - a[1]) / s)
        run += s
    a, b = pts[-2], pts[-1]
    s = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    return b, ((b[0] - a[0]) / s, (b[1] - a[1]) / s)


def flow_head_mark(pts, w, f=0.5):
    """an arrowhead a share f of the way along the line (the middle by default), pointing the way the travellers go, a
    little wider than the line"""
    (x1, y1), (ux, uy) = flow_point(pts, f)
    ln, hw = 5.0 + 1.3 * w, 2.5 + 0.9 * w
    tx, ty = x1 + ux * ln / 2, y1 + uy * ln / 2
    bx, by = x1 - ux * ln / 2, y1 - uy * ln / 2
    return "%.1f,%.1f %.1f,%.1f %.1f,%.1f" % (tx, ty, bx - uy * hw, by + ux * hw, bx + uy * hw, by - ux * hw)


def flow_words(a, fl):
    lf = a["load_factor"]
    back = a.get("other_way")
    return "%s → %s: %s travellers per week, %s seats%s; the other way %s. %s: %s" % (
        a["from"], a["to"], "{:,.0f}".format(a["travellers"]), "{:,.0f}".format(a["seats"]),
        " (%.0f%% full)" % (100 * lf) if lf is not None else " (no seats: load factor not worked out)",
        "{:,.0f}".format(back) if back is not None else "none shown",
        "Routes" if len(a["routes"]) > 1 else "Route", ", ".join(route_tag(r) for r in a["routes"]) +
        " (%s)" % ", ".join(x["name"] for x in a["airlines"]))


def flow_layer(fl, c, X, Y):
    """one arrow for each direction of each leg (or each route's leg), as wide as its travellers per week, beside the other
    direction; an arrowhead a third of the way along shows the way (build 75w: the two heads of a leg face each other). By pair the arrows are in the text colour; by route each is in its
    airline's colour with its symbol beside the arrowhead, so the airlines are told apart without colour"""
    arrows = fl["arrows"]
    top = max(a["travellers"] for a in arrows)
    by_route = fl["by"] == "route"
    stack = {}
    out = ['<g id="flowlayer">']
    for a in arrows:         # the busiest first, so on one pair the busiest route keeps nearest the line between the airports
        w = flow_width(a["travellers"], top)
        k = (a["from"], a["to"])
        d0 = stack.get(k, 0.0)
        stack[k] = d0 + w + FLOW_GAP
        geo = wrap_path(gc_points(a["from"], a["to"]), c)
        pts = flow_offset([(X(x), Y(y)) for x, y in geo], d0 + FLOW_GAP + w / 2.0)
        own = a["airlines"][0]["id"]
        col = rgb(color_of(own)) if by_route else "var(--fg)"
        line = " ".join("%.1f,%.1f" % q for q in pts)
        out.append('<g class="flow"><title>%s</title><polyline fill="none" stroke="%s" stroke-opacity="%s" stroke-width="%.1f" '
                   'stroke-linecap="butt" stroke-linejoin="round" points="%s"/><polygon points="%s" fill="%s" stroke="var(--map-bg)" '
                   'stroke-width="0.8"/>' % (esc(flow_words(a, fl)), col, "0.75" if by_route else "0.55", w, line,
                                             flow_head_mark(pts, w, FLOW_HEAD_AT), col))
        if by_route:
            (sx, sy), _ = flow_point(pts, 0.55)
            out.append(svg_symbol(symbol_of(own), sx, sy, 3.5, "var(--map-bg)", 3.5))
            out.append(svg_symbol(symbol_of(own), sx, sy, 3.5, "var(--fg)", 1.4))
        out.append('</g>')
    out.append('</g>')
    return "".join(out)


def flow_form(fl):
    """the map form's choice of flows: off, or where the travellers on each leg come from, and by airport pair or route"""
    opts = [(x["value"], x["label"] + ("" if x["ready"] else " (not yet)")) for x in fl["sources"]]
    out = ('<span class="nw" title="Draw each direction of each leg as an arrow as wide as its travellers per week">Flows %s</span> '
           '<span class="nw">by %s</span> ' % (select("flows", opts, fl["source"]),
                                               select("flowsby", [("pair", "airport pair"), ("route", "route")], fl["by"])))
    if fl["source"] == "off":
        return out + hidden("flowtop", fl.get("top", "all")) + hidden("flowat", fl.get("at", "any"))
    # build 75w (Richard 20 Nov 2026): filters against clutter, beside the map's own (airline, Aircraft, region and zoom)
    tops = [("all", "all arrows")] + [(t, "the busiest %s" % t) for t in ("200", "100", "50", "20", "10")]
    ats = [("any", "any airport")] + [(k, k) for k in fl.get("at_choices", [])]
    return out + ('<span class="nw" title="only the busiest arrows; the line widths keep to the busiest shown">show %s</span> '
                  '<span class="nw" title="only the legs from or to one airport, such as a hub">at %s</span> ' % (
                      select("flowtop", tops, fl.get("top", "all")), select("flowat", ats, fl.get("at", "any"))))


def flow_source_words(fl):
    per = fl.get("period") or {}
    days = per.get("days")
    when = " (%d day%s from %s)" % (days, "" if days == 1 else "s", esc(day(per["from"]))) if per.get("from") else ""
    return {"settled": "the flow model's last period settled%s" % when,
            "coming": "the coming month as the flow model solves it now%s" % when,
            "flown": "last month as flown%s" % when}.get(fl["source"], "")


def flow_head(fl):
    """a line above the map saying what the arrows show, or why there are none"""
    if fl["source"] == "off":
        return '<p id="mapflowhead" hidden></p>'
    if fl.get("note"):
        return '<p id="mapflowhead" class="warn">&#9888; No flows to draw from %s: %s</p>' % (
            esc(dict((x["value"], x["label"]) for x in fl["sources"])[fl["source"]]), esc(fl["note"]))
    if not fl["arrows"]:
        return '<p id="mapflowhead" class="warn">&#9888; No travellers on the routes shown%s, from %s.</p>' % (
            " from or to %s" % esc(fl["at"]) if fl.get("at", "any") != "any" else "", flow_source_words(fl))
    filt = []
    if fl.get("at", "any") != "any":
        filt.append("only the legs from or to %s" % esc(fl["at"]))
    lo = fl.get("left_out")
    if lo:
        filt.append("the busiest %s only (%d more, %s travellers per week, left out)" % (
            "arrow" if len(fl["arrows"]) == 1 else "%d arrows" % len(fl["arrows"]), lo["arrows"], "{:,.0f}".format(lo["travellers"])))
    return ('<p id="mapflowhead"><b>Flows</b>, from %s: %s travellers per week on the legs shown (first and economy; each traveller '
            'counted on every leg flown)%s. Each direction of each %s is its own arrow, keeping to its right, as wide as its '
            'travellers; its arrowhead (&#10148;), a third of the way along, points to where the travellers go, so the two heads '
            'of a leg face each other. The routes are drawn faint; Other Airlines\' travellers are not drawn. Hover over an arrow '
            'for its numbers; the table under the map lists them.</p>' % (
                flow_source_words(fl), "{:,.0f}".format(fl["total_travellers"]), "; " + "; ".join(filt) if filt else "",
                "route's leg" if fl["by"] == "route" else "leg"))


def flow_table(fl):
    """the arrows drawn, the busiest first, with a key of line widths"""
    from ..pages.map import MAP_FLOW_ROWS
    arrows = fl.get("arrows") or []
    if not arrows:
        return '<div id="mapflows"></div>'
    top = arrows[0]["travellers"]
    key = []
    for x in (top, top / 2.0, top / 10.0):
        w = flow_width(x, top)
        key.append('<span class="nw"><svg width="60" height="%d" class="legend-line"><line x1="2" y1="%.1f" x2="46" y2="%.1f" '
                   'stroke="var(--fg)" stroke-opacity="0.55" stroke-width="%.1f"/><polygon points="%s" fill="var(--fg)"/></svg> %s per week</span>' % (
                       int(w + 12), (w + 12) / 2.0, (w + 12) / 2.0, w,
                       flow_head_mark([(2.0, (w + 12) / 2.0), (46.0, (w + 12) / 2.0)], w), "{:,.0f}".format(x)))
    rows = []
    for a in arrows[:MAP_FLOW_ROWS]:
        lf = a["load_factor"]
        rows.append({"From": a["from"], "To": a["to"], "Travellers per week": "{:,.0f}".format(a["travellers"]),
                     "Seats per week": "{:,.0f}".format(a["seats"]),
                     "Full": "%.0f%%" % (100 * lf) if lf is not None else "not worked out (no seats)",
                     "The other way": "{:,.0f}".format(a["other_way"]) if a.get("other_way") is not None else "none shown",
                     "Routes": ", ".join(route_tag(r) for r in a["routes"]),
                     "Airlines": ", ".join(x["name"] for x in a["airlines"])})
    rest = arrows[MAP_FLOW_ROWS:]
    more = ("<p class=\"muted\">%d more arrow%s, %s travellers per week, are drawn but not listed.</p>" % (
        len(rest), "" if len(rest) == 1 else "s", "{:,.0f}".format(sum(a["travellers"] for a in rest))) if rest else "")
    return ('<div id="mapflows"><h3>Flows, from %s</h3><p>Line widths: %s</p>%s%s</div>' % (
        flow_source_words(fl), " ".join(key), table(rows), more))


NOT_PUBLIC_CELL = '<span title="another airline\'s: not public" style="display:block;min-height:1em">&nbsp;</span>'


def map_borders_chosen():
    """to-do 548: whether the Map page last drew the country borders (its kept query), for the Combined page's small map"""
    kept = (UI.get("pages") or {}).get("map", "")
    return dict(urllib.parse.parse_qsl(kept)).get("borders") == "1"


def page_map(q):
    if q.get("preview") == "next":
        return page_map_preview(q)
    from ..pages.map import data_map
    facts, _buttons = data_map(q)
    p = ensure_player()
    # to-do 520 (Richard 7 Dec 2026): the Combined page's small map: airports with the holders' symbols and the acting
    # airline's own routes, no route names, aircraft counts or market circles; clicking it opens this page
    mini = q.get("mini") == "1"
    labels = q.get("labels", "Codes")
    names = q.get("names", "1" if "region" not in q else "0") == "1"
    # on unless the map form (which sends "cf") left the box unticked, so maps remembered from older builds keep their counts
    counts = q.get("counts") == "1" or "cf" not in q
    highlight = q.get("highlight", "None")
    # build 48 (to-do 115): circles sized by population; to-do 251 (Richard 11 Nov 2026): on until the map form (which
    # sends "cf") leaves it unticked, and the page's remembered query keeps the player's last choice
    size = q.get("size") == "1" or "cf" not in q
    # build 74y (to-do 383, Richard 14 Nov 2026): what the circle's area shows, the market (the default) or the people
    sizeby = q.get("sizeby") if q.get("sizeby") in SIZE_BY else "market"
    # build 52 (to-do 125): only the routes flown by one aircraft type, or by the short- or long-haul types
    region, center, radius, who, fleet, title = facts["region"], facts["center"]["id"], facts["radius"], facts["who"], facts["fleet"], facts["title"]
    # build 52 (to-do 122): a view zoomed or panned with the mouse, the + and - buttons or the arrows: its own box
    view = region == "custom"
    bx = facts["box"]
    w, e, s, n = bx["west"], bx["east"], bx["south"], bx["north"]
    c = (w + e) / 2.0
    mid_lat = (s + n) / 2.0
    # build 34 (to-do 35): the airline box offers All airlines, the acting airline, or any one airline by name
    active = [x["id"] for x in facts["active_airlines"]]
    name_of = {x["id"]: x["name"] for x in facts["active_airlines"] + facts["airlines"]}
    ps = [x["id"] for x in facts["airlines"]]
    single = who != "all"
    # the routes as the drawing below reads them
    routes = [{"Id": r["route"]["id"], "Name": r["route"]["name"], "Tag": route_tag(r["route"]), "Owner": r["airline"]["id"], "Airports": r["stops"],
               "Type": "Periodic" if r["repeat"] else "Finite", "On": [a["id"] for a in r["aircraft"]],
               "All": [{"Type": a["type"]} for a in r["all_aircraft"]], "LF": r["load_factor_last_month"], "Own": r["own"]} for r in facts["routes"]]
    pend = [{"Id": r["id"], "Name": r["name"], "Owner": r["airline"]["id"], "Airports": r["stops"],
             "Type": "Periodic" if r["repeat"] else "Finite"} for r in facts["routes_starting_end_of_today"]]
    if mini:
        routes = [r for r in routes if r["Owner"] == p]
        pend = [r for r in pend if r["Owner"] == p]
        names, counts, size, labels = False, False, False, q.get("labels", "Codes")   # every airport code
    W = 1100.0 if not mini else 460.0      # to-do 520: drawn at about the size it is shown, so its marks stay readable
    H = W * (n - s) / ((e - w) * max(0.3, math.cos(math.radians(mid_lat))))
    wide = e - w > 90 and not mini

    def X(lon):
        return (lon - w) / (e - w) * W

    def Y(lat):
        return (n - lat) / (n - s) * H

    def pts_attr(path):
        return " ".join("%.1f,%.1f" % (X(x), Y(y)) for x, y in path)

    codes = [a["id"] for a in facts["airports"]]
    shown = {a["id"]: a for a in facts["airports"]}
    svg = ['<svg id="routemap" viewBox="0 0 %.0f %.0f" width="100%%" style="max-width:%.0fpx;background:var(--map-bg);border:1px solid var(--line);'
           'touch-action:none;cursor:grab" role="img" aria-label="Route map" data-box="%.4f,%.4f,%.4f,%.4f">' % (W, H, W, w, e, s, n),
           '<style>.lbl{paint-order:stroke;stroke:var(--label-halo);stroke-width:3px;stroke-linejoin:round}</style>']
    # to-do 548 (Richard 21 Dec 2026): the land and its coasts under everything, the country borders when ticked (the
    # small map follows the Map page's choice)
    borders = q.get("borders") == "1" if not mini else map_borders_chosen()
    svg.append(GEO.map_layer(w, e, s, n, X, Y, W, H, borders))
    grid = 30 if e - w > 90 else (10 if e - w > 30 else 5)
    gx = grid * math.ceil(w / grid)
    while gx <= e:
        svg.append('<line x1="%.1f" y1="0" x2="%.1f" y2="%.1f" stroke="var(--map-grid)" stroke-width="0.7"/>' % (X(gx), X(gx), H))
        gx += grid
    gy = grid * math.ceil(s / grid)
    while gy <= n:
        svg.append('<line x1="0" y1="%.1f" x2="%.1f" y2="%.1f" stroke="var(--map-grid)" stroke-width="0.7"/>' % (Y(gy), W, Y(gy)))
        svg.append('<text x="3" y="%.1f" font-size="10" fill="var(--muted)">%d&#176;</text>' % (Y(gy) - 2, gy))
        gy += grid
    hi = highlight != "None" and highlight in {r["id"] for r in facts["highlight_choices"]}
    # to-do 423 (Richard 19 Nov 2026): the paths of the travellers on one leg, drawn over faint routes
    tr = facts.get("traces") or {}
    tracing = bool(tr.get("paths"))
    # build 75v (Richard's 2-c, 20 Nov 2026): flows, an arrow for each direction of each leg, drawn over faint routes
    fl = facts.get("flows") or {"source": "off", "by": "pair", "sources": [], "arrows": []}
    flowing = bool(fl.get("arrows"))
    traced = (tr.get("asked") or {}).get("route", {}).get("id")

    def route_dash(r):
        # build 34 (to-do 37): solid when at least one aircraft is assigned, dotted when none is
        return "" if r["All"] else "3,4"

    def route_style(r):
        mine = r["Id"] == highlight
        width = 4.0 if mine else (2.6 if r["Owner"] == p else 1.6)
        op = (0.12 if tracing else 0.25) if (hi and not mine) or (tracing and not mine and r["Id"] != traced) else 0.9
        if flowing and not mine:
            op = min(op, 0.15)
        dash = route_dash(r)
        return 'stroke="%s" stroke-opacity="%.2f" stroke-width="%.1f"%s' % (rgb(color_of(r["Owner"])), op, width,
                                                                          ' stroke-dasharray="%s"' % dash if dash else "")

    def pending_style(r):
        return 'stroke="%s" stroke-opacity="0.35" stroke-width="2" stroke-dasharray="1,5"' % rgb(color_of(r["Owner"]))

    key = {"pop": None}
    if size:
        # build 48 (to-do 115): around each airport a circle; one scale for every map of the same zoom (the largest at the
        # start, 30 px across at world view), growing with the zoom up to four times; grey with an outline, under the
        # routes, so it carries no colour. To-do 257 (Richard, 12 Nov 2026): the area is proportional to the airport's market
        # this month, people times income (data.market_size), not to its people alone, so a big but poor city in a shuffled
        # world no longer looks big
        # build 74y (to-do 383, Richard 14 Nov 2026): the market is people times income to the power 1.5, in proportion to
        # the travellers the airport makes; or, with Size by population, the people alone
        t = U.current_year() + (U.current_date()[1] - 1) / 12.0
        # to-do 436 (Richard 22 Nov 2026): the standard circle is the largest market (or people) of 1946, whatever year the
        # game started in, so a game started later shows the world as grown; Map.CircleSize (Settings page) makes every
        # circle wider or narrower. Until then the standard was the largest at the game's start
        ref = D.circle_reference(sizeby)
        zoom = min(4.0, math.sqrt(360.0 / max(1.0, e - w))) * D.circle_size()
        for k in codes:
            if not D.airport_open_q(k, U.current_year()):
                continue
            la, lo = map_pos(k)
            pop = D.city_population(k, t)
            inc = D.city_income(k, t)
            mkt = D.market_size(k, t)
            rad = 15.0 * zoom * math.sqrt((mkt if sizeby == "market" else pop) / ref)
            key["pop"] = 15.0 * zoom * math.sqrt(1000.0 / ref)
            src = D.airport(k).get("DemandOf")
            if rad < 0.5:
                # build 60 (Richard, 6 Nov 2026): no circle at all where hardly anyone lives (before: a 1 px grey dot inside
                # the airport's circle, as at the fuel stops)
                continue
            svg.append('<circle class="popsize" cx="%.1f" cy="%.1f" r="%.1f" fill="var(--muted)" fill-opacity="0.18" stroke="var(--muted)" '
                       'stroke-width="0.8"><title>%s: market %s (%s people, income %.2f of the 1946 US)%s</title></circle>' % (
                           X(wrap_lon(lo, c)), Y(la), rad, esc(D.airport_label(k)), format(int(round(mkt)), ","),
                           ("%.1f million" % (pop / 1000.0)) if pop >= 1000 else "%s thousand" % format(int(round(pop)), ","), inc,
                           " (numbers dealt from %s in this shuffled world)" % esc(D.airport_label(src)) if src else ""))
    # to-do 261 (Richard 13 Nov 2026): Within N miles of an airport draws a dashed line at that distance, so the airports
    # inside it can be told from those the rectangular map also shows (its corners reach about 1.4 times the radius). The
    # line is the true great-circle distance, so on this map it is wider east-west the farther from the equator
    if region == "around":
        la0, lo0 = map_pos(center)
        f0, l0, dd = math.radians(la0), math.radians(lo0), radius / 3958.8
        pts = []
        for b in range(0, 361, 4):
            th = math.radians(b)
            f2 = math.asin(math.sin(f0) * math.cos(dd) + math.cos(f0) * math.sin(dd) * math.cos(th))
            l2 = l0 + math.atan2(math.sin(th) * math.sin(dd) * math.cos(f0), math.cos(dd) - math.sin(f0) * math.sin(f2))
            pts.append("%.1f,%.1f" % (X(wrap_lon(math.degrees(l2), c)), Y(math.degrees(f2))))
        key["radius"] = "%s miles from %s (the airports outside the dashed line are farther)" % (
            format(int(round(radius)), ","), D.airport_label(center))
        svg.append('<polyline class="radius" fill="none" stroke="var(--fg)" stroke-opacity="0.6" stroke-width="1.2" '
                   'stroke-dasharray="6,4" points="%s"><title>%s miles from %s</title></polyline>' % (
                       " ".join(pts), format(int(round(radius)), ","), esc(D.airport_label(center))))
    # build 47 (Richard): every mark of a route carries its id (data-r), so that the filter of the routes table under the
    # map also filters the map
    for r in routes:
        st = route_style(r)
        stops = route_stops(r)
        svg.append('<g data-r="%s">' % esc(r["Id"]))
        for a, b in zip(stops, stops[1:]):
            svg.append('<polyline fill="none" %s points="%s"/>' % (st, pts_attr(wrap_path(gc_points(a, b), c))))
        svg.append('</g>')
    for r in pend:
        st = pending_style(r)
        stops = route_stops(r)
        svg.append('<g data-r="%s">' % esc(r["Id"]))
        for a, b in zip(stops, stops[1:]):
            svg.append('<polyline fill="none" %s points="%s"/>' % (st, pts_attr(wrap_path(gc_points(a, b), c))))
        svg.append('</g>')
    def seen(x, y, m=12.0):
        return m <= X(x) <= W - m and m <= Y(y) <= H - m

    def spot(r, x, y, legs=None):
        """build 47 (Richard): where a route's name, symbol or count goes. The place on the leg it is drawn at, or, when that
        is off the map (zoomed in around an airport, the middle of a long leg is out of sight), the point of the route's
        legs in sight nearest to it, so that every route crossing the map is named; None when none of it is in sight"""
        if seen(x, y):
            return x, y
        pts = [pt for a, b in (legs or zip(route_stops(r), route_stops(r)[1:])) for pt in wrap_path(gc_points(a, b), c) if seen(*pt)]
        if not pts:
            return None
        return min(pts, key=lambda pt: (X(pt[0]) - X(x)) ** 2 + (Y(pt[1]) - Y(y)) ** 2)

    def tx(x):
        # a name centred on x stays inside the map
        return min(max(X(x), 45.0), W - 45.0)

    # build 38 (Richard's 37.3): a route also carries its airline's symbol on its first leg, each airline at its own place
    # along the leg so that two airlines on one pair do not cover each other
    for r in routes:
        if (tracing and r["Id"] != traced) or flowing:
            continue           # to-do 423: only the traced route keeps its symbol, so the travellers' paths stand out
        path = wrap_path(gc_points(r["Airports"][0], r["Airports"][1]), c)
        sp = spot(r, *path[min(len(path) - 1, int(len(path) * (0.3 + 0.1 * PLAYER_SYMBOLS.index(symbol_of(r["Owner"])))))])
        if sp is None:
            continue
        x, y = sp
        sz = 3.5 if wide else 4.5
        svg.append('<g data-r="%s">' % esc(r["Id"]))
        svg.append(svg_symbol(symbol_of(r["Owner"]), X(x), Y(y), sz, "var(--map-bg)", 4.5))
        svg.append(svg_symbol(symbol_of(r["Owner"]), X(x), Y(y), sz, "var(--fg)", 1.6))
        svg.append('</g>')
    # build 38 (Richard's 37.3): every airport is a small hollow circle. Where the airlines shown hold landing rights the circle
    # is bigger and holds each holder's symbol, in the text colour; the circle is dark when at least one of them can use its
    # rights, grey when all are still waiting; hovering names each holder and its state. (Before: dots in the airlines' colours.)
    # build 60 (Richard, 6 Nov 2026: CIS, GUM, AWK, SYA looked like grey dots): a little bigger and bolder on the world map
    rad = 2.6 if wide else 3.0
    holders = {}
    for k in codes:
        for h in shown[k]["holders"]:
            holders.setdefault(k, []).append((h["airline"]["id"], h["usable"], h["usable_from"]))
    yr = U.current_year()
    tnow = U.current_year() + (U.current_date()[1] - 1) / 12.0

    def facts_note(k):
        """to-do 260 (Richard 12 Nov 2026): every airport's own hover text gives its market and, in a shuffled world, where
        its numbers were dealt from, whoever holds rights there (the symbols drawn over an airport hid the grey circle's)"""
        pop, inc = D.city_population(k, tnow), D.city_income(k, tnow)
        mk = D.market_size(k, tnow)
        src = D.airport(k).get("DemandOf")
        # to-do 263 (Richard 13 Nov 2026): a fuel stop's few people say "under a thousand", not 0
        return " (market %s: %s people, income %.2f of the 1946 US%s)" % (
            format(int(round(mk)), ",") if round(mk) else "under 1",
            ("%.1f million" % (pop / 1000.0)) if pop >= 1000 else "%s thousand" % format(int(round(pop)), ",")
            if round(pop) else "under a thousand", inc,
            "; numbers dealt from %s in this shuffled world" % D.airport_label(src) if src else "")
    for k in codes:
        if k not in holders:
            la, lo = map_pos(k)
            if not D.airport_open_q(k, yr):
                # build 39 (38.12): an airport that has not opened yet (Belmopan 1970, Brasilia 1960) is a dotted circle,
                # and hovering says when it opens; it cannot be bought until then
                svg.append('<g><title>%s: opens %d (landing rights on sale from then)</title><circle cx="%.1f" cy="%.1f" r="%.1f" '
                           'fill="none" stroke="var(--map-pt)" stroke-width="1" stroke-dasharray="1,1.6"/></g>' % (
                               esc(D.airport_label(k)), D.airport(k).get("Opens", yr), X(wrap_lon(lo, c)), Y(la), rad + 0.8))
                continue
            svg.append('<g><title>%s</title><circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="var(--map-pt)" stroke-width="1.1"/></g>' % (
                esc(D.airport_label(k) + facts_note(k)), X(wrap_lon(lo, c)), Y(la), rad))
    big = 6.0 if wide else 10.5
    key.update({"rad": rad, "big": big, "ring": 2.5 if wide else 3.5, "ring_w": 2.0 if wide else 3.0, "sym": 3.5 if wide else 4.5,
                "sym_w": 1.3 if wide else 1.6})
    for k, hs in holders.items():
        la, lo = map_pos(k)
        cx, cy = X(wrap_lon(lo, c)), Y(la)
        tip = "%s: %s" % (D.airport_label(k), "; ".join(
            "%s %s" % (name_of[x], "usable" if ok else "bought, usable from %s" % day(frm))
            for x, ok, frm in hs)) + facts_note(k)
        svg.append('<g><title>%s</title><circle cx="%.1f" cy="%.1f" r="%.1f" fill="var(--map-bg)" stroke="%s" stroke-width="1.6"/>' % (
            esc(tip), cx, cy, big, "var(--fg)" if any(ok for _, ok, _ in hs) else "var(--map-pend)"))
        n_h = len(hs)
        d = 0.45 * big
        offs = [(0, 0)] if n_h == 1 else [(-d, 0), (d, 0)] if n_h == 2 else [(-d, -d), (d, -d), (-d, d), (d, d)]
        ssz = big * (0.5 if n_h == 1 else 0.32)
        for (x, ok, _), (dx, dy) in zip(hs, offs):
            svg.append(svg_symbol(symbol_of(x), cx + dx, cy + dy, ssz, "var(--fg)", 1.3 if wide else 1.6))
        svg.append("</g>")
    # build 55 (to-do 147, Richard): in a Regional game each shared port (open to every airline) has a bold ring round it
    if facts["regional"]:
        for k in codes:
            if shown[k].get("shared"):
                la, lo = map_pos(k)
                svg.append('<g><title>%s: shared port (any airline may buy landing rights here)%s</title><circle cx="%.1f" cy="%.1f" '
                           'r="%.1f" fill="none" stroke="var(--fg)" stroke-width="%.1f"/></g>' % (
                               esc(D.airport_label(k)), esc(facts_note(k)), X(wrap_lon(lo, c)), Y(la), (big if k in holders else rad) + (2.5 if wide else 3.5),
                               2.0 if wide else 3.0))
    # to-do 228 (Richard, 9 Nov 2026: a route between near airports, LON-PAR about 11 px at world view, lay hidden under the two
    # airport circles): a leg shorter on screen than four airport circles across is drawn again on top of the airport symbols
    short = 4 * big
    for rs, sty in ((routes, route_style), (pend, pending_style)):
        for r in rs:
            stops = route_stops(r)
            legs = []
            for a, b in zip(stops, stops[1:]):
                pts = wrap_path(gc_points(a, b), c)
                if sum(math.hypot(X(x1) - X(x0), Y(y1) - Y(y0)) for (x0, y0), (x1, y1) in zip(pts, pts[1:])) < short:
                    legs.append(pts)
            if legs:
                svg.append('<g data-r="%s" class="short">' % esc(r["Id"]))
                for pts in legs:
                    svg.append('<polyline fill="none" %s points="%s"/>' % (sty(r), pts_attr(pts)))
                svg.append('</g>')
    if flowing:
        svg.append(flow_layer(fl, c, X, Y))
    if tracing:
        svg.append(trace_layer(tr, c, X, Y, pts_attr, seen, W, H))
    if labels != "None":
        fs = 9 if wide else 12
        # build 75g (Richard 15 Nov 2026): labels that would overlap move to another side of their airport; airports held
        # by an airline first, then the biggest markets, get the best places
        tq = U.year_fraction(U.current_date())
        items = []
        for k in sorted(codes, key=lambda k: (k not in holders, -D.market_size(k, tq), k)):
            if labels == "Held" and k not in holders:
                continue           # labels=Held: only the airports where an airline holds rights
            la, lo = map_pos(k)
            txt = D.airport(k)["Name"] if labels == "City names" else k
            gap = big + 2 if k in holders else 4       # build 38: clear of the bigger circle of a held airport
            items.append((txt, X(wrap_lon(lo, c)), Y(la), gap))
        for txt, x, y, anchor in place_labels(items, fs, W, H):
            svg.append('<text class="lbl" x="%.1f" y="%.1f" font-size="%d" fill="var(--fg)"%s>%s</text>' % (
                x, y, fs, "" if anchor == "start" else ' text-anchor="%s"' % anchor, esc(txt)))
    if names:
        for r in routes:
            path = wrap_path(gc_points(r["Airports"][0], r["Airports"][1]), c)
            sp = spot(r, *path[math.ceil(len(path) / 2) - 1])
            if sp is None:
                continue
            x, y = sp
            # build 47: with several airlines each airline's names sit on their own line, so that two airlines flying the
            # same pair do not print their names on top of each other
            dy = 14 if single else 12 * ps.index(r["Owner"])
            svg.append('<text class="lbl" data-r="%s" x="%.1f" y="%.1f" font-size="11" font-weight="bold" text-anchor="middle" fill="%s"><title>%s</title>%s</text>' % (
                esc(r["Id"]), tx(x), min(Y(y) + dy, H - 4), rgb(color_of(r["Owner"])), esc(r["Tag"]), esc(r["Name"])))
        for r in pend:
            path = wrap_path(gc_points(r["Airports"][0], r["Airports"][1]), c)
            sp = spot(r, *path[math.ceil(len(path) / 2) - 1])
            if sp is None:
                continue
            x, y = sp
            svg.append('<text class="lbl" data-r="%s" x="%.1f" y="%.1f" font-size="11" font-style="italic" text-anchor="middle" fill="var(--muted)">%s (starts tomorrow)</text>' % (
                esc(r["Id"]), tx(x), Y(y), esc(r["Name"])))
    if single and counts:
        # each leg (both directions together) with the number of the airline's aircraft on routes that fly it
        legs = []
        for r in routes:
            stops = route_stops(r)
            for a, b in zip(stops, stops[1:]):
                lg = tuple(sorted([a, b]))
                if lg not in legs:
                    legs.append(lg)
        for lg in legs:
            ids, per = set(), []
            for r in routes:
                stops = route_stops(r)
                if lg in [tuple(sorted(pr)) for pr in zip(stops, stops[1:])]:
                    on = set(r["On"])
                    ids |= on
                    per.append("%s:%d" % (r["Id"], len(on)))
            path = wrap_path(gc_points(lg[0], lg[1]), c)
            sp = spot(None, *path[math.ceil(len(path) / 2) - 1], legs=[lg])
            if sp is None:
                continue
            x, y = sp
            # data-rc: the aircraft of each route on the leg, so that a filtered map counts only the routes it shows
            svg.append('<text class="lbl" data-rc="%s" x="%.1f" y="%.1f" font-size="10" text-anchor="middle" fill="var(--fg)">%d</text>' % (
                " ".join(per), tx(x), max(Y(y) - 6, 10), len(ids)))
    svg.append("</svg>")
    if mini:
        return "".join(svg).replace('id="routemap"', 'id="minimap"', 1).replace("touch-action:none;cursor:grab", "cursor:pointer", 1)
    # form
    region_opts = [(k, k) for k in MAP_REGIONS] + [("around", "Around an airport")] + ([("custom", "Zoomed view")] if view else [])
    fleet_opts = [("all", "all types"), ("short", "short haul"), ("long", "long haul")] + [(t, t) for t in facts["fleet_choices"]]
    ap_opts = [(k, D.airport_label(k)) for k in sorted(D.airport_codes(), key=lambda k: D.airport(k)["Name"])]
    route_opts = [("None", "none")] + [(r["id"], route_tag(r)) for r in facts["highlight_choices"]]     # to-do 420
    trace_box = trace_form(tr) + flow_form(fl)
    form = ('<form method="get" action="/map" class="card"><input type="hidden" name="cf" value="1"><div class="row">'
            # to-do 227: each label stays on one line with its box (nowrap), the row wraps only between pairs
            '<span class="nw">Region %s</span> '
            # the airport and radius matter only for "Around an airport", so they are shown only then
            '<span id="around"%s><span class="nw">Airport %s</span> <span class="nw">radius %s miles</span></span>%s</div>'
            '<script>document.querySelector("select[name=region]").onchange=function(){'
            'document.getElementById("around").style.display=this.value=="around"?"":"none";};</script>'
            '<div class="row"><span class="nw">Show %s</span> <span class="nw">Airport labels %s</span> <label class="nw"><input type="checkbox" name="names" value="1"%s> route names</label> '
            '<label class="nw" title="shown when the map shows one airline"><input type="checkbox" name="counts" value="1"%s> aircraft counts</label> '
            '<label class="nw" title="around each airport a grey circle whose area is proportional to its market this month (people times income to the power 1.5, '
            'in proportion to the travellers it makes) or to its people"><input type="checkbox" '
            'name="size" value="1"%s> show size by</label> %s <span class="nw">Highlight route %s</span> '
            '<span class="nw" title="only the routes flown by this aircraft type, or by the short- or long-haul types; the counts count only them">'
            'Aircraft %s</span> <label class="nw" title="the borders between countries, as dashed lines over the land (the small map '
            'on the Combined page follows this choice)"><input type="checkbox" name="borders" value="1"%s> country borders</label> '
            '%s<button>Draw map</button></div></form>' % (
                select("region", region_opts, region), "" if region == "around" else ' style="display:none"', select("center", ap_opts, center),
                select("radius", [(v, v) for v in (250, 500, 750, 1000, 1500, 2000, 3000)], int(radius)),
                hidden("box", "%.4f,%.4f,%.4f,%.4f" % (w, e, s, n)) if view else "",
                select("who", [("all", "All airlines"), ("me", "Acting airline only")] + [(x, name_of[x]) for x in active], who),
                select("labels", [(v, v) for v in ("Codes", "City names", "None")], labels), " checked" if names else "",
                " checked" if counts else "", " checked" if size else "",
                select("sizeby", [("market", "market"), ("population", "population")], sizeby), select("highlight", route_opts, highlight),
                select("fleet", fleet_opts, fleet), " checked" if borders else "", trace_box))
    flt = {"all": "", "short": ", short-haul aircraft", "long": ", long-haul aircraft"}.get(fleet, ", %s aircraft" % fleet)
    heading = '<h2 id="maphead">%s%s (as of %s) %s</h2>' % (esc(title), esc(flt), esc(U.date_string(U.current_date())), " ".join(
        '<span style="color:%s">%s %s</span>' % (rgb(color_of(x)), symbol_icon(x, rgb(color_of(x)), 14), esc(name_of[x])) for x in ps))
    note = ('<p class="muted">Each airline has its own colour and symbol (player 1 &#10005;, 2 &#9651;, 3 +, 4 &#9661;); each route carries '
            'its airline\'s symbol, and your routes are drawn thicker. A solid line is a route with at least one aircraft on it, a dotted '
            'line a route with none; faint, sparser dots are routes that start at the end of today. Every airport is a small circle '
            '(dotted when it has not opened yet; hovering says when it opens). Where '
            'the airlines shown hold landing rights the circle is bigger and holds each holder\'s symbol: a dark circle when the rights '
            'can be used, a grey one when they are bought but not usable yet. Point at an airport to see who holds it.</p>')
    # legend
    if not routes and not pend:
        legend = "<p>No routes to show yet.</p>"
    else:
        rows = []
        for r in routes:
            acs = r["All"]
            sample = symbol_icon(r["Owner"], rgb(color_of(r["Owner"]))) + ' <svg width="50" height="10" class="legend-line"><line x1="0" y1="5" x2="50" y2="5" %s/></svg>' % route_style(r).replace(
                'stroke-width="1.6"', 'stroke-width="3"').replace('stroke-width="2.6"', 'stroke-width="3"')
            rows.append({"": sample, "Route": r["Name"], "Airports": "-".join(r["Airports"]) + (" (repeat)" if r["Type"] == "Periodic" else " (once)"),
                         "Airline": name_of[r["Owner"]], "Aircraft": len(acs), "Types": RP.type_counts(acs),
                         "Load factor last month": (NOT_PUBLIC_CELL if not r["Own"] else
                                                    "%d%%" % round(100 * r["LF"]) if r["LF"] is not None else "not flown last month"),
                         "_data": r["Id"]})
        for r in pend:
            sample = '<svg width="50" height="10" class="legend-line"><line x1="0" y1="5" x2="50" y2="5" %s/></svg>' % pending_style(r)
            rows.append({"": sample, "Route": r["Name"], "Airports": "-".join(r["Airports"]) + " (starts at the end of today)",
                         "Airline": name_of[r["Owner"]], "Aircraft": 0, "Types": "-", "Load factor last month": "not flown yet",
                         "_data": r["Id"]})
        # build 47 (Richard): the filter of this table filters the map too (routes, their symbols, names and the
        # aircraft counts on the legs); the line above the map says how many routes it shows
        # Richard 25 Nov 2026: another airline's load factor is left empty, with the reason as its hover text and once above
        lf_note = ('<p class="muted">Load factor last month is shown for your own routes only: other airlines\' load factors '
                'are not public.</p>' if any(not r["Own"] for r in routes) else "")
        legend = '<div id="maplegend">%s%s</div>' % (lf_note, table(rows, raw=("", "Load factor last month")))
        if q.get("embed") == "1":
            # Richard 25 Nov 2026: in a Dashboard panel the routes table waits behind a button (most of the time it is not
            # needed; it helps to manage a crowded region). Open or closed is remembered in this browser
            legend = ('<details id="maplegendbox"><summary class="button" title="show or hide the table of the routes on the '
                      'map; its filter filters the map too">Routes table (%d route%s)</summary>%s</details>'
                      '<script>(function(){var d=document.getElementById("maplegendbox"),K="asDashMapRoutes";'
                      'try{d.open=localStorage.getItem(K)==="open";}catch(e){}'
                      'd.addEventListener("toggle",function(){try{localStorage.setItem(K,d.open?"open":"closed");}catch(e){}});'
                      '})();</script>') % (len(rows), "" if len(rows) == 1 else "s", legend)
    mapfilter = ('<p id="mapfilter" class="warn" style="display:none"></p><script>window.onTableFilter=function(t,shown,total){'
                 'window.asLastFilter=[t,shown,total];'
                 'var lg=document.getElementById("maplegend"),m=document.getElementById("routemap"),msg=document.getElementById("mapfilter");'
                 'if(!lg||!m||!lg.contains(t))return;var ok={};shown.forEach(function(r){ok[r.getAttribute("data-r")]=1;});'
                 'var all=shown.length>=total;'
                 '[].forEach.call(m.querySelectorAll("[data-r]"),function(e){e.style.display=all||ok[e.getAttribute("data-r")]?"":"none";});'
                 '[].forEach.call(m.querySelectorAll("[data-rc]"),function(e){var n=0,any=false;'
                 'e.getAttribute("data-rc").split(" ").forEach(function(x){var k=x.split(":");if(all||ok[k[0]]){any=true;n+=+k[1];}});'
                 'e.textContent=n;e.style.display=any?"":"none";});'
                 'var q=t.parentNode.parentNode.querySelector(".pager input[type=search]");'
                 'msg.textContent=all?"":"\u25BC Filtered: the map shows the "+shown.length+" of "+total+" routes that the filter of the routes table below keeps"+(q&&q.value?" (\u201C"+q.value+"\u201D)":"")+". Clear the filter to show them all.";'
                 'msg.style.display=all?"none":"";};</script>')
    return layout("map", "Map", form + heading + trace_head(tr) + flow_head(fl) + map_zoom_bar(note) + map_size_bar() + mapfilter + '<div id="mapview" style="overflow:hidden;max-width:%.0fpx">' % W +
                  "".join(svg) + "</div>" + map_zoom_script() + dot_legend(ps, size, key, sizeby) + trace_table(tr) + flow_table(fl) + legend)
