"""to-do 239 part 2: the Auctions page, drawn from its facts (pages/auctions.py)"""
from .. import data as D
from .. import util as U
from ..pages.auctions import data_auctions
from ..web import (hidden, layout, table)
from .common import day, queue_html


def page_auctions(q):
    facts, _ = data_auctions(q)
    back = "/auctions"
    out = ["<h2>Open auctions</h2>"]
    if not facts["auctions"]:
        out.append("<p>No open auctions.</p>")
    else:
        rows = []
        for a in facts["auctions"]:
            mine = ""
            if a["you_may_bid"]:
                mine = ('<form method="post" action="/action" class="inline">%s%s<input class="num" name="amount"> <button name="do" value="bid">Bid</button> '
                        '<button name="do" value="pass">Pass</button></form>' % (hidden("back", back), hidden("auction", a["auction"])))
            rows.append({"Auction": a["auction"], "Airport": D.airport_label(a["airport"]["id"]), "Seller": a["seller"]["name"],
                         "Bank bid": a["bank_bid"], "Closes": day(a["closes"]),
                         "Bids so far": ", ".join(b["airline"]["name"] + " " + U.fmt_money(b["amount"]) for b in a["bids"]),
                         "Your bid": mine or "-"})
        out.append(table(rows, raw=("Your bid",)))
    out.append(queue_html(facts["queue"], back))
    return layout("auctions", "Auctions", "".join(out))
