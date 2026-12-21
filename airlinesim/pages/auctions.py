"""to-do 239: the Auctions page's facts: open slot auctions, who may bid, the bids so far"""
from .. import util as U
from ..api import iso, money, airport_ref, airline_ref, W
from .fleet import queue_facts

BUTTONS = ("bid", "pass", "cancel")


def data_auctions(q):
    from .. import auctions as AU
    w = W()
    p = w.ensure_player()
    rows = []
    for a in AU.open_auctions():
        rows.append({"auction": a["Id"], "airport": airport_ref(a["Airport"]), "seller": airline_ref(a["Seller"]),
                     "bank_bid": money(a["BankBid"]), "closes": iso(U.civil_from_days(a["Closes"])),
                     "bids": [{"airline": airline_ref(b[0]), "amount": money(b[1])} for b in a["Bids"]],
                     "you_may_bid": p in AU.eligible_bidders(a["Id"])})
    return {"auctions": rows, "queue": queue_facts(p)}, BUTTONS
