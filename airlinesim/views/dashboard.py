"""to-do 431 (Richard, 20 Nov 2026): the Dashboard, drawn from its facts (pages/dashboard.py)"""
import json
from ..pages.dashboard import data_dashboard
from ..web import (esc, layout)

DASH_CSS = """<style>
main { max-width:none; }
.dash { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:10px; }
.dpanel { border:1px solid var(--line); background:var(--card); display:flex; flex-direction:column; min-width:0; }
.dpanel.dfull { grid-column:1 / -1; }
.dhead { display:flex; flex-wrap:wrap; gap:6px; align-items:center; padding:4px 8px; border-bottom:1px solid var(--line); }
.dhead .dname { font-weight:bold; margin-right:auto; }
.dhead button { font-size:0.85em; padding:1px 6px; }
.dframe { position:relative; resize:vertical; overflow:hidden; min-height:160px; }
.dframe iframe { position:absolute; inset:0; width:100%; height:100%; border:0; background:var(--bg); }
.dframe iframe.next { visibility:hidden; }
@media (max-width: 900px) { .dash { grid-template-columns:minmax(0, 1fr); } }
</style>"""

DASH_JS = r"""<script>(function () {
  var F = JSON.parse(document.getElementById('dashfacts').textContent);
  var KEY = 'asDash', dash = document.getElementById('dash'), memo = null;
  function fresh() { return { panels: F.defaults.map(function (p) { return { url: p.url, width: p.width, height: p.height }; }),
                              every: F.default_update, by: 'seconds', paused: false }; }
  function load() {
    var v = null; try { v = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) {}
    return (v && v.panels) ? v : (memo || fresh());
  }
  var cfg = load();
  function save() { memo = cfg; try { localStorage.setItem(KEY, JSON.stringify(cfg)); } catch (e) {} }
  function plain(u) { return u.replace(/([?&])embed=1(&|$)/, function (m, a, b) { return b ? a : ''; }).replace(/[?&]$/, ''); }
  function embedded(u) { u = plain(u); return u + (u.indexOf('?') >= 0 ? '&' : '?') + 'embed=1'; }
  function nameOf(u) {
    var path = u.split('#')[0], best = null;
    F.choices.forEach(function (c) {
      var cp = c.url.split('?'), up = path.split('?');
      if (cp[0] !== up[0]) return;
      if (cp[1] && (up[1] || '').split('&').indexOf(cp[1]) < 0) return;
      if (!best || c.url.length > best.url.length) best = c;
    });
    return best ? best.name : path;
  }
  function btn(label, title, fn) {
    var b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.title = title;
    b.addEventListener('click', fn); return b;
  }
  function draw() {
    dash.innerHTML = '';
    cfg.panels.forEach(function (p, i) { dash.appendChild(panel(p, i)); });
    var none = document.getElementById('dashnone'); if (none) none.hidden = cfg.panels.length > 0;
  }
  function panel(p, i) {
    var d = document.createElement('section'); d.className = 'dpanel ' + (p.width === 'full' ? 'dfull' : 'dhalf');
    d.setAttribute('aria-label', nameOf(p.url));
    var h = document.createElement('div'); h.className = 'dhead';
    var n = document.createElement('span'); n.className = 'dname'; n.textContent = nameOf(p.url); h.appendChild(n);
    var asof = document.createElement('span'); asof.className = 'muted dasof'; h.appendChild(asof);
    h.appendChild(btn('◀ Move', 'move this panel one place earlier', function () { move(i, -1); }));
    h.appendChild(btn('Move ▶', 'move this panel one place later', function () { move(i, 1); }));
    h.appendChild(btn(p.width === 'full' ? 'Narrower' : 'Wider', 'the panel takes half the width or all of it',
                      function () { p.width = p.width === 'full' ? 'half' : 'full'; save(); draw(); }));
    h.appendChild(btn('Taller', 'make the panel taller (or drag its bottom right corner)', function () { tall(p, function () { return d.wrap; }, 1.25); }));
    h.appendChild(btn('Shorter', 'make the panel shorter (or drag its bottom right corner)', function () { tall(p, function () { return d.wrap; }, 0.8); }));
    // to-do 475: each panel may have its own schedule (the Route outlook: once a game month)
    var ps = document.createElement('select'); ps.title = 'how often this panel is drawn again while the clock runs';
    ps.setAttribute('aria-label', 'how often this panel is drawn again');
    [['', 'as the dashboard'], ['day', 'every game day'], ['week', 'every game week'], ['month', 'every game month'],
     ['year', 'every game year'], ['settle', 'every settling']].forEach(function (o) {
      var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; ps.appendChild(op);
    });
    ps.value = p.by || ''; ps.addEventListener('change', function () { p.by = ps.value; save(); });
    h.appendChild(ps);
    h.appendChild(btn('Open', 'open this panel, as it is now, as the whole page', function () { location.href = plain(p.url); }));
    h.appendChild(btn('✖ Remove', 'take this panel off the dashboard (the clock goes on)', function () { cfg.panels.splice(i, 1); save(); draw(); }));
    d.appendChild(h);
    var w = document.createElement('div'); w.className = 'dframe'; w.style.height = (p.height || 420) + 'px';
    w.title = 'drag the bottom right corner to make the panel taller or shorter';
    var f = document.createElement('iframe'); f.className = 'live'; f.title = nameOf(p.url); f.src = embedded(p.url);
    f.addEventListener('load', function () { loaded(f, p, asof, d); watch(f, d); });
    w.appendChild(f); d.appendChild(w);
    if (window.ResizeObserver) {
      new ResizeObserver(function () { var hh = Math.round(w.getBoundingClientRect().height); if (hh > 0 && Math.abs(hh - (p.height || 0)) > 2) { p.height = hh; save(); } }).observe(w);
    }
    d.wrap = w; d.asof = asof; d.p = p;
    return d;
  }
  // Richard 25 Nov 2026: a panel is not drawn again while you are choosing in it (a list open, typing), or for a few
  // seconds after you last touched it, so a choice made while the clock runs is not lost when the panel is redrawn
  var HANDS_OFF_MS = 8000;
  function watch(f, d) {
    try {
      ['mousedown', 'keydown', 'input', 'change', 'focusin', 'wheel'].forEach(function (k) {
        f.contentDocument.addEventListener(k, function () { if (d) d.touched = Date.now(); }, true);
      });
    } catch (e) {}
  }
  function handsOn(d, f) {
    if (d.touched && Date.now() - d.touched < HANDS_OFF_MS) return true;
    try {
      // a long list opened as a box (web.py), or typing in a box of the panel
      if (f.contentDocument.querySelector('select.pickopen')) return true;
      var a = f.contentDocument.activeElement;
      if (document.activeElement === f && a && (a.tagName === 'TEXTAREA' || (a.tagName === 'INPUT' && /^(text|search|number)$/.test(a.type)))) return true;
    } catch (e) {}
    return false;
  }
  // the game page a panel shows now, or '' while its frame is still the browser's empty page (about:blank), which must
  // never be kept as the panel's page
  function pageOf(loc) {
    return (/^https?:$/.test(loc.protocol) && loc.pathname.charAt(0) === '/') ? plain(loc.pathname + loc.search) : '';
  }
  function loaded(f, p, asof, d) {
    try {
      var loc = f.contentWindow.location, u = pageOf(loc);
      if (u && u !== plain(p.url)) { p.url = u; save(); }
      var dt = f.contentDocument.getElementById('embdate'); asof.textContent = dt ? 'as of ' + dt.textContent : '';
      // to-do 475: a Route outlook still being worked out away from the clock: look again in a few seconds
      if (d && f.contentDocument.getElementById('embpending')) {
        setTimeout(function () { if (d.wrap && !d.wrap.busy && d.wrap.querySelector('iframe.live') === f) refresh(d, true); }, 4000);
      }
    } catch (e) {}
  }
  function tall(p, w, k) {
    var el = w(); if (!el) return;
    p.height = Math.max(160, Math.min(3000, Math.round((el.getBoundingClientRect().height || p.height || 420) * k)));
    el.style.height = p.height + 'px'; save();
  }
  function move(i, k) {
    var j = i + k; if (j < 0 || j >= cfg.panels.length) return;
    var t = cfg.panels[i]; cfg.panels[i] = cfg.panels[j]; cfg.panels[j] = t; save(); draw();
  }
  // every panel is drawn afresh at the same moment: the new drawing loads hidden behind the old one, takes its scroll
  // place, and only then replaces it, so nothing flickers or jumps
  function refreshAll(force) { [].forEach.call(dash.children, function (d) { refresh(d, force === true); }); }
  function refresh(d, force) {
    var w = d.wrap, old = w && w.querySelector('iframe.live');
    if (!old || w.busy || (!force && handsOn(d, old))) return;
    var url = d.p.url;
    try { var u2 = pageOf(old.contentWindow.location); if (u2) { url = u2; d.p.url = url; } } catch (e) {}
    w.busy = true;
    var nf = document.createElement('iframe'); nf.className = 'next'; nf.title = old.title; nf.setAttribute('aria-hidden', 'true');
    nf.addEventListener('load', function first() {
      nf.removeEventListener('load', first);
      // you started choosing in the panel while its new drawing loaded: keep yours, drop the new one
      if (!force && handsOn(d, old)) { nf.remove(); w.busy = false; return; }
      try { nf.contentWindow.scrollTo(old.contentWindow.scrollX, old.contentWindow.scrollY); } catch (e) {}
      nf.className = 'live'; nf.removeAttribute('aria-hidden'); old.remove(); w.busy = false;
      loaded(nf, d.p, d.asof, d); watch(nf, d);
      nf.addEventListener('load', function () { loaded(nf, d.p, d.asof, d); watch(nf, d); });
    });
    nf.src = embedded(url);
    setTimeout(function () { if (w.busy && nf.className === 'next') { nf.remove(); w.busy = false; } }, 60000);
    w.appendChild(nf);
  }
  function choiceOf(u) { var c = null; F.choices.forEach(function (x) { if (x.url === u) c = x; }); return c; }
  function newPanel(u) {
    var c = choiceOf(u), outlook = c && c.by === 'month';
    return { url: u, width: (/^\/map/.test(u) || outlook) ? 'full' : 'half', height: outlook ? 620 : 460, by: (c && c.by) || '' };
  }
  // to-do 475: /dashboard?add=... (the Routes page's link) adds that panel once
  if (F.add && !cfg.panels.some(function (p) { return plain(p.url) === F.add; })) { cfg.panels.push(newPanel(F.add)); save(); }
  if (F.add && window.history && history.replaceState) history.replaceState(null, '', '/dashboard');
  // to-do 475: the Dashboard in its own window, which goes on while the game's pages are used in the other one
  var ow = document.getElementById('dashwin');
  if (window.name === F.window) ow.hidden = true;
  ow.addEventListener('click', function () {
    var x = window.open('/dashboard', F.window, 'width=1400,height=900');
    if (x) { try { x.focus(); } catch (e) {} }
  });
  // the tool bar
  var sel = document.getElementById('dashadd');
  document.getElementById('dashaddbtn').addEventListener('click', function () {
    if (!sel.value) return;
    cfg.panels.push(newPanel(sel.value)); save(); draw();
  });
  var ev = document.getElementById('dashevery'), by = document.getElementById('dashby'), secs = document.getElementById('dashsecs');
  function bySeen() { secs.style.display = by.value === 'seconds' ? '' : 'none'; }
  ev.value = String(cfg.every || F.default_update); by.value = cfg.by || 'seconds'; bySeen();
  ev.addEventListener('change', function () { cfg.every = +ev.value; save(); say(); });
  by.addEventListener('change', function () { cfg.by = by.value; save(); bySeen(); say(); });
  var pz = document.getElementById('dashpause'); pz.checked = !!cfg.paused;
  pz.addEventListener('change', function () { cfg.paused = pz.checked; save(); say(); });
  document.getElementById('dashnow').addEventListener('click', function () { refreshAll(true); });
  document.getElementById('dashreset').addEventListener('click', function () { cfg = fresh(); save(); draw(); ev.value = String(cfg.every); by.value = cfg.by; bySeen(); pz.checked = false; say(); });
  var line = document.getElementById('dashline');
  var BY_WORDS = { day: 'every game day', week: 'every game week', month: 'every game month', year: 'every game year',
                   settle: 'every time the passengers are settled' };
  function rate() { return (cfg.by || 'seconds') === 'seconds' ? 'every ' + cfg.every + ' second' + (cfg.every === 1 ? '' : 's') + ' of real time' : BY_WORDS[cfg.by]; }
  function say(st) {
    line.textContent = cfg.paused ? 'Updates paused: the panels stay as they are (the clock goes on).' :
      (st && st.on ? 'The clock is running: the panels are drawn again ' + rate() + ' (as soon as they can be, if the clock is faster).' :
       'While the clock runs, the panels are drawn again ' + rate() + '.');
  }
  // to-do 479 (Richard 27 Nov 2026): the Dashboard is not drawn again as the game goes on (its panels are), so its top bar
  // takes the game's date and Cash available from the clock's state
  function topbar(st) {
    var h = document.querySelector('header h1');
    if (h && st.today && h.textContent.indexOf(st.today) !== 0) h.textContent = h.textContent.replace(/^\d{1,2} [A-Za-z]{3} \d{4}/, st.today);
    var c = document.querySelector('header .cashbox');
    if (c && st.cash_html && c.outerHTML !== st.cash_html) c.outerHTML = st.cash_html;
    // to-do 490 (Richard 29 Nov 2026): and the last month's wall-clock time, on the status line's row
    var mt = document.getElementById('monthtime');
    if (mt && st.month_time && mt.textContent !== '\u23f1 ' + st.month_time) mt.textContent = '\u23f1 ' + st.month_time;
  }
  function days(a) { return Date.UTC(a[0], a[1] - 1, a[2]) / 86400000; }
  // game time: has the clock passed the next day, week, month, year or settling since the panels were last drawn?
  function due(st, last, b) {
    var a = st.ymd, l = last.ymd;
    if (!a || !l) return st.date !== last.date;
    if (b === 'day') return days(a) !== days(l);
    if (b === 'week') return days(a) - days(l) >= 7;
    if (b === 'month') return a[0] !== l[0] || a[1] !== l[1];
    if (b === 'year') return a[0] !== l[0];
    if (b === 'settle') return st.settled !== last.settled;
    return st.date !== last.date;
  }
  // follow the clock: when the game's date moves on, all panels are drawn again together (at most every N seconds)
  var last = null, lastTime = 0;
  function busy() { return [].some.call(dash.children, function (d) { return d.wrap && d.wrap.busy; }); }
  function poll() {
    fetch('/runstate', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (st) {
      say(st); topbar(st);
      var now = Date.now();
      // to-do 475: each panel by its own schedule, or the dashboard's; panels on the same schedule are drawn together
      [].forEach.call(dash.children, function (d) {
        if (!d.last) { d.last = st; d.lastTime = 0; }
        var b = (d.p && d.p.by) || cfg.by || 'seconds';
        var go = b === 'seconds' ? st.date !== d.last.date && now - d.lastTime >= (cfg.every || 2) * 1000 : due(st, d.last, b);
        if (!cfg.paused && st.date && go && d.wrap && !d.wrap.busy) { d.last = st; d.lastTime = now; refresh(d); }
      });
      setTimeout(poll, 500);
    }).catch(function () { setTimeout(poll, 3000); });
  }
  draw(); say(); setTimeout(poll, 500);
})();</script>"""


def page_dashboard(q):
    """to-do 431 (Richard, 20 Nov 2026: "I'll want the map to update itself ... reset map filters and settings without
    interrupting the game flow ... place graphs (e.g., net worth history) and tables (e.g., all airlines) on the dashboard,
    and swap them in and out without interrupting the game flow ... see things happening in approximate synchrony"):
    panels, each a page or report of the game drawn small (embed=1), all drawn again together as the clock moves"""
    facts, _ = data_dashboard(q)
    opts = "".join('<option value="%s">%s</option>' % (esc(c["url"]), esc(c["name"])) for c in facts["choices"])
    every = "".join('<option value="%d">%d</option>' % (s, s) for s in facts["update_seconds"])
    bar = ('<div class="card row" id="dashbar"><span class="nw">Add a panel: <select id="dashadd" aria-label="the page or report '
           'to add as a panel">%s</select> <button type="button" id="dashaddbtn">Add</button></span> '
           '<span class="nw">Draw the panels again <select id="dashby" aria-label="how often the panels are drawn again while '
           'the clock runs"><option value="seconds">every N seconds (real time)</option><option value="day">every game day</option>'
           '<option value="week">every game week</option><option value="month">every game month</option>'
           '<option value="year">every game year</option><option value="settle">every settling (%s)</option></select></span> '
           '<span class="nw" id="dashsecs">N = <select id="dashevery" aria-label="seconds between updates">%s</select> '
           'seconds</span> <label class="nw"><input type="checkbox" id="dashpause"> Pause updates</label> '
           '<button type="button" id="dashnow" title="draw every panel again now">Update now</button> '
           '<button type="button" id="dashreset" title="back to the Map, Net worth history and All airlines">Reset the panels</button> '
           '<button type="button" id="dashwin" title="the Dashboard in a window of its own, which goes on while you use the '
           'game\'s pages in this one">Open in its own window</button>'
           '<div class="muted" id="dashline" role="status" aria-live="polite"></div></div>' % (opts, esc(facts["settle_words"]), every))
    note = ('<p class="muted">Each panel is a page of the game, drawn small. Change a panel\'s own settings (the map\'s '
            'region, zoom, filters and flows; a report\'s choices) inside the panel; add, remove, move, widen or make a panel '
            'taller (drag its bottom right corner) above. None of this stops the clock, and it is all kept in this browser.</p>'
            '<p id="dashnone" class="muted" hidden>No panels: add one above, or press Reset the panels.</p>')
    facts_json = json.dumps(facts).replace("</", "<\\/")
    return layout("dashboard", "Dashboard", "<h2>Dashboard</h2>" + DASH_CSS + bar + note + '<div id="dash" class="dash"></div>' +
                  '<script type="application/json" id="dashfacts">%s</script>' % facts_json + DASH_JS)
