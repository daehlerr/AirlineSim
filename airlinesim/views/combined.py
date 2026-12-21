"""to-do 520 (Richard 7 Dec 2026): the Combined page, for a Classic game played from one page. Three columns side by side:
Airports (the landing-rights choices, Your airports, a small map), Routes (Try a route, Create a route, Your routes) and
Fleet (Order an aircraft, Your aircraft, On order). The columns never move under one another: on a narrow window they keep
a smallest width and the page scrolls sideways. The long lists open in boxes over the page, so the page itself keeps its
layout; a box left open stays open when the page comes back after a button."""
import re

from ..web import UI, esc, explanation_box, help_icon, hidden, layout, select
from .common import queue_html
from .airports import page_airports
from .fleet import page_fleet
from .map import MAP_REGIONS, page_map
from .routes import page_routes

PATH = "/combined"
# the day's queued actions go under the column they belong to; any other action goes under Routes
AIRPORT_ACTIONS = {"BuyRights", "SellSlot", "Bid", "Pass"}
FLEET_ACTIONS = {"BuyAircraft", "BuyUsed", "CancelOrder", "SellAircraft", "Refit", "AssignRoute", "UnassignRoute"}
MINI_BOX = "-128,-62,17,56"     # west, east, south, north: North America from Mexico to southern Canada
# to-do 532 (Richard 8 Dec 2026): the small map's regions, as boxes (west, east, south, north): his four first, then the Map
# page's other regions; Asia and Pacific runs from India east to Hawaii
MINI_REGIONS = {"North America": MINI_BOX, "Europe": None, "Asia and Pacific": "65,205,-48,55", "World": None}
MINI_REGIONS.update((k, None) for k in MAP_REGIONS if k not in MINI_REGIONS)
MINI_REGIONS = {k: v or ",".join("%g" % x for x in MAP_REGIONS[k]) for k, v in MINI_REGIONS.items()}
# a region chosen draws the map in its box at once: the page comes back from the server and only the map is taken from it
MINI_SCRIPT = r"""<script>(function () {
  var f = document.getElementById('cmapform'); if (!f || f.getAttribute('data-on')) return; f.setAttribute('data-on', '1');
  f.addEventListener('change', function () {
    var m = document.getElementById('cmapmap'); if (m) m.style.opacity = '0.6';
    fetch('/action', { method: 'POST', body: new URLSearchParams(new FormData(f)), credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw r.status; return r.text(); })
      .then(function (html) {
        var n = new DOMParser().parseFromString(html, 'text/html').getElementById('cmapmap');
        if (m && n) m.replaceWith(n); else location.reload();
      }).catch(function () { f.submit(); });
  });
})();</script>"""

STYLE = """<style>
main{max-width:none}
.cmbwrap{overflow-x:auto;padding-bottom:6px}
.cmb{display:grid;grid-template-columns:repeat(3,minmax(410px,1fr));gap:12px;align-items:start}
.ccol{border:1px solid var(--line);border-radius:6px;padding:6px 10px;min-width:0}
.ccol>h2{margin:.2em 0 .4em}
.csec{margin:0 0 10px 0}
.csec h2,.csec h3{font-size:1.05em;margin:.4em 0 .3em}
.cmb select{max-width:100%}
.cmb .row.card{flex-wrap:wrap}
.cmb .row.card>span[style*="10em"]{width:auto!important;min-width:7em}
.cmb .row.card select[style*="36em"]{width:auto!important;flex:1 1 14em;min-width:0}
.cmb input[name=try]{width:100%;box-sizing:border-box}
.cmb #orderform select{max-width:100%}
.cyours{height:11.6em;overflow-y:scroll;overflow-x:hidden;width:fit-content;max-width:100%;border:1px solid var(--line);border-radius:4px;scrollbar-color:var(--muted) var(--line)}
.cyours::-webkit-scrollbar{width:14px}
.cyours .tw{overflow:visible}
.cyours::-webkit-scrollbar-track{background:var(--line)}
.cyours::-webkit-scrollbar-thumb{background:var(--muted);border-radius:7px;border:2px solid var(--line)}
.cmini{display:block;margin-top:4px}
.cmini svg{width:100%;height:auto;display:block}
.xbox.cwide{width:min(1150px,94vw)}
.cqueue{overflow-x:auto}
.idlebox{margin:0!important;padding:0!important;border:0!important;height:0;overflow:visible}
.idlebox>.xbtn{display:none}
.errpop{margin:0!important;padding:0!important;border:0!important;height:0;overflow:visible}
.errpop>.xbtn{display:none}
/* Richard 8 Dec 2026 (14-inch laptop): labels on the line of their lists; the new-route airport boxes on two rows */
.cmb form.row{flex-wrap:nowrap;white-space:nowrap}
.cmb form.row{max-width:100%;box-sizing:border-box}
.cmb form.row>select{flex:1 1 0;min-width:0;width:auto}
.cmb select[name^=stop]{width:4.1em;padding-left:2px;padding-right:0}
.cmb #col_routes .card .row{gap:4px 4px}
/* Richard 21 Dec 2026: a queued choice (its list, Cancel and "queued") stays on its one line, so the rows keep their height
   and Your airports under them does not move */
.cmb #rights_choices .row.card{flex-wrap:nowrap;white-space:nowrap}
.cmb #rights_choices .row.card select{flex:1 1 0!important;min-width:0}
/* to-do 533: the Name box narrower, so Keep last and Create stay on its line */
.cmb #col_routes input[name=name]{width:10em;min-width:0}
</style>"""


def page_combined(q):
    from ..pages.combined import data_combined
    facts, _buttons = data_combined(q)
    ap = page_airports(q, path=PATH, parts={}, facts=facts["airports"])
    rt = page_routes(q, path=PATH, parts={}, facts=facts["routes"])
    fl = page_fleet(q, path=PATH, parts={}, facts=facts["fleet"])
    # the small map: North America, airports with the holders' symbols and your own routes; a click opens the Map page
    region = UI.get("mini_region") if UI.get("mini_region") in MINI_REGIONS else "North America"
    box = MINI_REGIONS[region]
    mini = page_map({"region": "custom", "box": box, "mini": "1"})
    mini_form = ('<form id="cmapform" method="post" action="/action" class="row">%s%sRegion %s</form>' % (
        hidden("do", "mini_region"), hidden("back", "here"), select("region", [(k, k) for k in MINI_REGIONS], region)))
    airports = ['<h2>Airports</h2>',
                '<div class="csec">%s%s</div>' % (ap["head"], ap["choices"]),
                '<div class="csec">%s<div class="cyours">%s</div></div>' % (ap["yours_sort"], ap["yours"]),
                # the small map behind a button (Richard 8 Dec 2026: the page must fit his 14-inch laptop), in a box over
                # the page; a click on the map opens the Map page
                '<div class="csec row">%s</div>' % explanation_box(
                    "cmap", "Small map", '%s<a class="cmini" id="cmapmap" href="/map?region=custom&amp;box=%s&amp;cf=1" title="open '
                    'the Map page">%s</a>%s' % (mini_form, box, mini, MINI_SCRIPT), label="Small map", width="min(520px,94vw)")]
    outlook = ('<button type="button" title="the Route outlook in a window of its own, which can stay open beside this page '
               '(worked out again after every change, beside the game, so the clock does not wait for it; press this button again to see the latest)" onclick="var w = window.open(\'/routes?only=outlook'
               '&amp;win=1\', \'asimOutlook\', \'width=1300,height=800,resizable=yes,scrollbars=yes\'); if (w) w.focus();">'
               'Route outlook</button>')
    note = rt.get("advice_note", "")
    advice_q = help_icon("advice_help", "Route advice", "<p>%s</p>" % note, re.sub(r"<[^>]+>", "", note)) if note else ""
    routes = ['<h2>Routes</h2>',
              '<div class="csec">%s<div class="row">%s %s%s</div>%s</div>' % (
                  rt["try_form"], outlook, advice_q,
                  # a route tried: its answer in a box over the page, open when the page comes; the button is always
                  # there (greyed before a try), so nothing below it moves
                  explanation_box("ctry", "Try a route", rt["try_result"], label="Last try", open_=True, width="min(1150px,94vw)")
                  if rt["try_result"].strip() else
                  '<button type="button" disabled title="the answer of a route tried opens here">Last try &#9656;</button>',
                  rt["advice"]),
              '<div class="csec">%s</div>' % rt["create"],
              '<div class="csec row">%s</div>' % explanation_box(
                  "croutes", "Your routes", rt["routes"], label="Your routes (%d)" % rt["n_routes"], width="min(1150px,94vw)")]
    fleet = ['<h2>Fleet</h2>',
             '<div class="csec">%s</div>' % fl["order"],
             '<div class="csec row">%s%s</div>' % (
                 explanation_box("caircraft", "Your aircraft", fl["aircraft"], label="Your aircraft (%d)" % fl["n_aircraft"],
                                 width="min(1150px,94vw)"),
                 ' <span class="warn">&#9888; %d without a route</span>' % fl["n_idle"] if fl["n_idle"] else ""),
             '<div class="csec row">%s</div>' % explanation_box(
                 "corders", "On order", fl["orders"], label="On order (%d)" % fl["n_orders"], width="min(1150px,94vw)")]
    queue = facts["airports"]["queue"]

    def waiting(kinds, rest=False):
        part = [x for x in queue if ((x["action"] not in AIRPORT_ACTIONS | FLEET_ACTIONS) if rest else x["action"] in kinds)]
        return '<div class="csec cqueue">%s</div>' % queue_html(part, PATH) if part else ""
    airports.append(waiting(AIRPORT_ACTIONS))
    routes.append(waiting(None, rest=True))
    fleet.append(waiting(FLEET_ACTIONS))
    body = (STYLE + '<div class="cmbwrap"><div class="cmb"><div class="ccol" id="col_airports">%s</div>'
            '<div class="ccol" id="col_routes">%s</div><div class="ccol" id="col_fleet">%s</div></div></div>' % (
                "".join(airports), "".join(routes), "".join(fleet)))
    return layout("combined", "Combined", body)
