"""The Deals page's facts (federation stage F1): the business cases an airline is a party to (the Game Admin: every
case, with both sides' private notes), the sales by bids it could bid in, what it could offer to buy, sell, or swap,
its own valuation of landing rights it asks about, and its record of its own estimates. A person sees only their own
airline's notes, the other side's steps only once they have arrived, and of the bids in a sale only their own (the
seller: every bid that has arrived)."""
from ..state import S
from .. import util as U
from .. import postoffice as PO
from .. import cases as CS
from .. import valuation as VAL
from .. import banker as BK
from ..api import iso, W

BUTTONS = ("deal_offer", "deal_counter", "deal_accept", "deal_reject", "deal_withdraw", "deal_sale", "deal_bid", "deal_award",
           "deal_banker")


def _day(n):
    return None if n is None else iso(U.civil_from_days(n))


def _valuation(v):
    if v is None:
        return None
    return {"role": v["Role"], "airline": v["Airline"], "airport": v["Airport"], "per_month": v["PerMonth"], "value": v["Value"],
            "reserve": v["Reserve"], "rate_percent": v.get("Rate"), "growth_per_year": v.get("Growth"), "months": v.get("Months"),
            "assumptions": list(v["Assumptions"]), "left_out": list(v["LeftOut"])}


def _banker(r):
    """one report of the Investment Banker, as the Deals page shows it"""
    g = r["Gain"]
    return {"date": iso(r["Date"]), "airport": r["Airport"], "years": r["Years"], "cost": r["Cost"], "error": r["Error"],
            "advantage": r["Advantage"],
            "gain": {"route": g["Route"], "type": g["Type"], "per_month": g["PerMonth"], "total": g["Total"], "value": g["Value"],
                     "rate_percent": g["Rate"], "growth_per_year": g["Growth"], "record": g["Record"],
                     "assumptions": list(g["Assumptions"]), "left_out": list(g["LeftOut"])},
            "holders": [{"airline": h["Airline"], "can_sell": h["CanSell"], "why": h["Why"], "routes": h["Routes"],
                         "aircraft": h["Aircraft"], "asks": h["Asks"], "low": h["Low"], "high": h["High"], "left": h["Left"],
                         "words": h["Words"]} for h in r["Holders"]]}


def _notes(p, cid):
    n = CS.notes_of(p, cid)
    if n is None:
        return None
    return {"airline": p, "name": U.player_name(p), "role": n.get("Role"), "reserve": n.get("Reserve"),
            "other_reserve_estimate": n.get("OtherReserveEstimate"), "room": n.get("Room"), "worked_out": _day(n.get("Day")),
            "valuation": _valuation(n.get("Valuation")), "swap_valuation": _valuation(n.get("SwapValuation")),
            "decisions": [{"day": _day(d["Day"]), "text": d["Text"]} for d in n.get("Decisions", [])]}


def _record(p):
    """airline p's record of its own estimates, as the Deals page shows it"""
    rows = (CS.store()["Record"].get(p) or [])[-(VAL.par_int("RecordMonths", 1) if S.players else 4):]
    tr = VAL.track_record(p)
    return {"factor": tr["Factor"], "own": tr["Own"], "words": tr["Words"],
            "months": [{"month": iso(U.month_from_index(r["Month"]) + [1])[:7], "estimated": r["Estimated"], "earned": r["Earned"],
                        "routes": r["Routes"]} for r in rows]}


def _case(c, me, admin):
    t = c["Terms"]
    sale = c["Kind"] == "RightsSale"
    party = me in CS.parties(c)
    hist = CS.visible_history(c, None if admin else me)
    waiting = CS.awaiting(c)
    arrived = waiting is not None and (sale or CS.seen_q(c, waiting))
    offers = CS.offers_made(c)
    prev = None
    rows = []
    for h in hist:
        price = (h["Terms"] or {}).get("Price")
        rows.append({"step": h["Step"], "date": _day(h["Day"]), "phase": h["Phase"], "action": h["Action"],
                     "by": h["By"], "to": h["To"], "price": price,
                     "change": (price - prev) if (price is not None and prev is not None and h["Action"] == "Counter-offer") else None,
                     "airport": (h["Terms"] or {}).get("Airport") if h["Action"] == "Transfer" else None,
                     "routes_ended": (h["Terms"] or {}).get("RoutesEnded"), "answer_due": _day(h["AnswerDue"]), "message": h["Message"]})
        if price is not None and h["Action"] in ("Offer", "Counter-offer"):
            prev = price
    mine = last = None
    if not admin and not sale and party:
        lo, ot = CS.last_offer(c, me), CS.last_offer(c, CS.other(c, me))
        mine = lo["Terms"]["Price"] if lo else None
        last = ot["Terms"]["Price"] if ot and (ot["Day"] < U.current_day()) else None
    seen_terms = dict(t)
    if not admin and hist and not sale:
        offs = [h for h in hist if h["Action"] in ("Offer", "Counter-offer")]
        if offs:
            seen_terms = dict(offs[-1]["Terms"])
    today = U.current_day()
    bids = None
    if "Bids" in c:
        seller = c["Offeror"]
        bids = [{"airline": b, "price": x["Price"], "date": _day(x["Day"])} for b, x in sorted(c["Bids"].items())
                if admin or b == me or (me == seller and x["Day"] < today)]
    open_sale = sale and c["Status"] == "ForSale"
    notes = [_notes(p, c["Id"]) for p in CS.parties(c)] if admin else [_notes(me, c["Id"])]
    out = {"id": c["Id"], "kind": c["Kind"], "status": c["Status"], "offeror": c["Offeror"], "receiver": c["Receiver"],
           "airport": t["Airport"], "holder": t["Holder"], "buyer": t["Buyer"], "price": seen_terms.get("Price"),
           "swap": seen_terms.get("Swap"), "sale": sale, "from_case": c.get("From"), "to_sale": c.get("Sale"),
           "terms_words": CS.terms_text(seen_terms), "opened": _day(c["Opened"]), "answer_due": _day(c["AnswerDue"]),
           "bids_due": _day(c.get("BidsDue")), "bids": bids,
           "transfer_day": _day(c["TransferDay"]), "waiting_for": waiting, "lapsed_because": c.get("LapsedBecause"),
           "offers_made": offers, "counter_offers_left": max(0, 1 + int(CS.setting("CounterOffers")) - offers),
           "gap": abs(mine - last) if (mine is not None and last is not None and c["Status"] in ("Offered", "Countered")) else None,
           "case_shown": c["CaseShown"], "left_out": list(c["LeftOut"]), "history": rows,
           "can_answer": (not admin) and not sale and waiting == me and arrived,
           "can_withdraw": (not admin) and not sale and waiting is not None and waiting != me and party,
           # a first offer to buy may be answered by opening a sale by bids
           "can_open_sale": ((not admin) and not sale and waiting == me and arrived and me == t["Holder"] and offers == 1
                             and not t.get("Swap") and bool(CS.sale_buyers(me, t["Airport"], but=t["Buyer"]))),
           "can_bid": ((not admin) and open_sale and me != c["Offeror"] and today <= c["BidsDue"]
                       and (me in c["Bids"] or c["Opened"] < today) and not CS.trade_problem(me, c["Offeror"], t["Airport"])),
           "can_award": (not admin) and open_sale and me == c["Offeror"] and today > c["BidsDue"],
           "can_close_sale": (not admin) and open_sale and me == c["Offeror"],
           "notes": [x for x in notes if x]}
    return out


def _mine_q(c, me):
    """does airline `me` see case c: a party to it; or a sale by bids it could bid in, once the notice has arrived"""
    if me in CS.parties(c):
        return bool(CS.visible_history(c, me))
    return (c["Kind"] == "RightsSale" and c["Status"] == "ForSale" and c["Opened"] < U.current_day()
            and not CS.trade_problem(me, c["Offeror"], c["Terms"]["Airport"]))


def data_deals(q):
    w = W()
    admin = w.admin_q()
    loaded = bool(S.players)
    out = {"game_admin": admin, "game_loaded": loaded, "on": PO.on_q(),
           "settings": {k: VAL.par(k) for k in VAL.DEFAULTS} if loaded else dict(VAL.DEFAULTS)}
    if not loaded:
        return out, BUTTONS
    out["settings"]["HorizonYears"] = VAL.horizon_months() // 12
    r, words = VAL.rate_now()
    out["rate_percent"], out["rate_words"] = r, words
    me = w.ensure_player()
    out["airline"] = me
    out["names"] = {p: U.player_name(p) for p in U.player_ids()}
    cs = sorted(CS.cases().values(), key=lambda c: (c["Status"] not in CS.OPEN, -c["Opened"], c["Id"]))
    if not admin:
        cs = [c for c in cs if _mine_q(c, me)]
    out["cases"] = [_case(c, me, admin) for c in cs]
    out["tradable"] = {"buy": [], "sell": []}
    out["valued"] = None
    out["order"] = None
    out["record"] = None
    out["banker"] = None
    if not admin and U.active_player_q(me) and PO.on_q():
        md, st = CS.order_of(me)
        out["order"] = {"mode": md, "every": int(st["Every"]),
                        "next_search": _day(CS.next_seek(me, U.current_day())) if md in ("act", "suggest") else None}
        out["record"] = _record(me)
        out["started_this_year"] = len(CS.started(me))
        # the Investment Banker: the airports the airline could ask about, the price today, and the reports it has
        out["banker"] = {"airports": BK.airports(me) if CS.trade_on_q() else [], "cost": BK.cost(), "error": BK.error(),
                         "years": VAL.horizon_months() // 12, "most_years": BK.MOST_YEARS,
                         "reports": [_banker(r) for r in BK.reports(me)]}
        tr = CS.tradable(me)
        out["tradable"] = {"buy": [{"holder": h, "airport": a} for h, a in tr["buy"]],
                           "sell": [{"airport": a, "buyers": bs} for a, bs in tr["sell"]]}
        # "Value it": the airline's own valuation of the rights it picked (valueit=buy with pick=P1|DFW, or valueit=sell
        # with pick=DFW)
        side, pick = q.get("valueit", ""), (q.get("pick") or "").split("|")
        if side == "buy" and len(pick) == 2 and (pick[0], pick[1]) in tr["buy"]:
            out["valued"] = dict(_valuation(VAL.value_rights(me, pick[1], "buyer")), side="buy", other=pick[0],
                                 swaps=[y for y in CS.swappable(me, pick[0]) if y != pick[1]])
        elif side == "sell" and len(pick) == 1 and pick[0] in [x for x, _b in tr["sell"]]:
            out["valued"] = dict(_valuation(VAL.value_rights(me, pick[0], "holder")), side="sell", other=None, swaps=[])
    elif admin and PO.on_q():
        out["records"] = {p: _record(p) for p in U.player_ids() if U.active_player_q(p)}
    return out, BUTTONS
