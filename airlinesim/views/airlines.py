"""to-do 239 part 2: the Airlines page, drawn from its facts (pages/airlines.py)"""
from ..pages.airlines import data_airlines
from ..web import (esc, kv_table, layout, select, table)


def page_airlines(q):
    facts, _ = data_airlines(q)
    who = facts["airline"]
    opts = [(x["id"], x["name"]) for x in facts["choices"]]
    rows = [{k: v for k, v in r.items() if k != "route"} for r in facts["routes"]]
    out = ['<form method="get" action="/airlines" class="row">Airline %s <button>Show</button> <span class="muted">(%s)</span></form>' % (
               select("p", opts, who["id"]),
               "what it flies: its routes with aircraft on them, their fares and aircraft, and their airports" if facts.get("rival")
               else "published information: routes, fares, aircraft on each route, fleet, airports"),
           kv_table(facts["profile"]), "<h2>Routes of %s</h2>" % esc(who["name"]), table(rows)]
    return layout("airlines", "Airlines", "".join(out))
