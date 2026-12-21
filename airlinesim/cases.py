"""cases.py -- business cases: the record of a deal, its negotiation, and its carrying out (federation stage F1).

Stage F1's deals are in landing rights. A trade: an airline that holds rights at an airport passes them to another
airline for a price, on the 1st of the month after the two agree; either side may open the case: a buyer offers to
buy, or a holder offers to sell. A swap: the same case with two things given, the buyer's rights at another airport
passing to the holder in exchange (Terms "Swap"), with cash either way (a Price below zero is paid by the holder). A
sale by bids (Kind "RightsSale", Status "ForSale"): a holder publishes its rights for sale, every airline that could
buy may send one sealed bid by the due date, and the seller then takes a bid, or none; the case then goes on as a
trade agreed with that bidder.

The policy order Trade_rights (policy.py "TradeRights") is carried out here, between days: on an airline's search days
it looks for an airport to buy into (seek); it answers offers (decide), bids in sales (consider_sale), and chooses
among bids (choose). On the 1st of each month every airline's record of its estimates is kept and its timetable
published (month_turn).

A case is kept with the Post Office (S.mail["Cases"]; the engine never holds it) and every step of it travels as mail:
an Offer, an Answer, a Notice, a Payment. Its history is a numbered list of steps with fixed fields:

    Step, Day, Phase (Negotiation, Consents, Carrying out), Action, By, To, Terms (an offer's full terms), AnswerDue, Message

Status: Offered, Countered, ForSale, Accepted, Completed, Rejected, Lapsed, Withdrawn. A message takes effect the day after it is
sent, so the other side sees an offer, and may answer it, from the next day. No answer by the due date lets the offer
lapse. The number of counter-offers in one case is limited (Federation "CounterOffers", three).

Each party's private notes (S.mail["Notes"][airline][case]) hold its own valuation (valuation.py), its reserve, its
estimate of the other side's reserve, and how it chose each answer. A person reads only their own airline's notes; the
Game Admin reads both sides' (the God's-eye view).

An airline that answers by itself (a computer-run airline; a person's airline whose Trade_rights acts) answers by the
rule of the design's section 8.6, with three words:
    reserve   its own limit: the most a buyer would pay, the least a holder would accept
    room      from the holder's reserve up to the buyer's reserve, as this party sees it (its own reserve and its
              estimate of the other's); no room, no deal
    gap       the distance between the two latest offers, one from each side
Its first figure is, for a buyer, its estimate of the holder's reserve plus a share of the room (BuyerOpens, a quarter);
for a holder, its own reserve plus a larger share (HolderOpens, three quarters). After that it concedes a share of the
gap (Concede, half), never past its own reserve. It accepts as soon as the figure offered is at least as good for it
as the one it was about to send; when the last counter-offer allowed has been made it accepts if the figure is within
its reserve, and rejects otherwise.

Carrying out, on the transfer day (before the day is played): the buyer pays the holder, the rights record changes
holder and can be used at once, and the holder's routes through the airport end: each aircraft on them is taken off
(an aircraft at that airport, or flying to it, first flies on to the next airport of its route) and the routes are
deleted once no aircraft is on them. If the buyer cannot pay, or the holder no longer holds the rights, the case lapses
and nothing changes hands.

The federate step (step) runs between days, in Python, for the Python game and the C++ engine alike, and only while a
case is open or an airline's Trade_rights is on; so the engine needs no part of this (it only lists the order among
the policy's orders), and a game without deals is not slowed. The clock never plays past the step's next business
day (next_business), so a game comes out the same however its days are stepped.
"""
from .state import S
from . import util as U
from . import postoffice as PO

OPEN = ("Offered", "Countered", "ForSale", "Accepted")
ENDED = ("Completed", "Rejected", "Lapsed", "Withdrawn")
NEGOTIATION, CONSENTS, CARRYING_OUT = "Negotiation", "Consents", "Carrying out"
ORDER = "TradeRights"      # the policy order (policy.py); its work is done here, between days


def setting(key):
    from . import valuation as VAL
    return VAL.par(key)


# ---------- the store ----------

def store():
    m = PO.mail()
    if "Cases" not in m:
        m["Cases"] = {}
        m["Notes"] = {}
        m["CaseCounts"] = {}
        m["WindDown"] = []
    if "Trade" not in m:       # stage F1, second part
        m["Trade"] = {}        # airline -> {"Tried": {"holder|airport": day}}: what the order Trade_rights has offered for
        m["Record"] = {}       # airline -> [{"Month", "Estimated", "Earned", "Routes"}]: its estimates set against results
        m["Estimates"] = {}    # airline -> {"Month", "Routes": {route: [projected profit, aircraft]}}: noted on the 1st
        m["Timetables"] = {}   # airline -> {route: [airports, {type: aircraft}]}: as last published
    return m


def cases():
    return store()["Cases"]


def case(cid):
    return cases().get(cid)


def open_cases():
    return [c for c in cases().values() if c["Status"] in OPEN]


def busy_q():
    """is there anything for the federate step to do: an open case, routes still being wound down, or an airline whose
    order Trade_rights is on"""
    m = PO.mail()
    if m.get("WindDown") or m.get("Pending") or any(c["Status"] in OPEN for c in (m.get("Cases") or {}).values()):
        return True
    with held():
        return any(seeker_q(p) for p in facts()["Ids"])


def trade_on_q():
    """do airlines deal in landing rights in this game: the Post Office is on, and Federation "Trade" is not false"""
    return facts()["Trade"]


# What the clock's daily questions need to know of the game (is anything due today? how far may this step play?): the
# two switches, the game's first day, and of each airline whether it plays, who runs it, and its order. While the C++
# engine holds the game these are not asked of it again every day: reading the airlines took them back from the engine,
# and the next morning Python handed them over again with every policy's text, which by 1951 was most of the time a
# game with deals took more than a game without. They are read afresh whenever Python holds the airlines (a person
# changed something, or the step of a day with business read them), and on every day of an airline whose policy has if
# blocks, since the branch in force may change while the engine plays.
_FACTS = [None]


def forget():
    """a new game or a load"""
    _FACTS[0] = None


def facts():
    memo = _ORDERS[0]
    if memo is not None and "facts" in memo:
        return memo["facts"]
    f = _FACTS[0]
    with_engine = S.engine_fetch is not None and not S.holds("players")
    if f is None or f["Dynamic"] or not with_engine:
        from . import valuation as VAL
        f = {"Dynamic": False, "Airlines": {}}
        if S.engine_fetch is not None and not S.holds("config") and _FACTS[0] is not None:
            for k in ("Trade", "Helper", "Start", "Lead", "RecordEvery"):       # the settings as last read: a changed setting is read by Python
                f[k] = _FACTS[0][k]
        else:
            f["Trade"] = PO.on_q() and bool(VAL.fed_cfg("Trade", True))
            f["Helper"] = bool(VAL.fed_cfg("Helper", True))
            f["Lead"] = max(1, min(int(VAL.par("AnalysisDays")), int(setting("AnswerDays")) - 1)) if f["Helper"] else 1
            f["RecordEvery"] = VAL.par_int("RecordEvery", 1)
            f["Start"] = U.days_from_civil(list(S.config["StartDate"]))
        f["Ids"] = U.player_ids()
        for p in f["Ids"]:
            pol = S.players[p].get("Policy")
            if isinstance(pol, dict) and pol.get("Blocks"):
                f["Dynamic"] = True
            f["Airlines"][p] = {"Active": U.active_player_q(p), "Human": U.human_q(p), "Order": order_of(p)}
        _FACTS[0] = f
    if memo is not None:
        memo["facts"] = f
    return f


def lead():
    """days an airline that answers by itself takes over its analysis (Federation "AnalysisDays", 5; at most the days
    an answer may take, less one): an offer sent on day D is answered on day D + lead, a sale opened on day D gets its
    bids on day D + lead, and a search, a seller's choice, and the quarter's projections use the figures of lead days
    before. In those days the helper program does the analysis beside the clock (dealworker.py). With Federation
    "Helper" false there is no helper: the step does the analysis itself on the day, and the lead is one day"""
    return facts()["Lead"]


def _airline(p):
    return facts()["Airlines"].get(p) or {"Active": False, "Human": False, "Order": ("off", {"Every": 365})}


# ---------- the order Trade_rights ----------

_ORDERS = [None]           # the airlines' orders as read once, while the clock's hooks work (held), else None


class held:
    """with held(): the airlines' Trade_rights orders are read once (a policy is not changed while the clock steps)"""

    def __enter__(self):
        self.was = _ORDERS[0]
        if self.was is None:
            _ORDERS[0] = {}

    def __exit__(self, *exc):
        _ORDERS[0] = self.was
        return False


def order_of(p):
    """(mode, settings) of airline p's order Trade_rights; a policy written before the order existed has it off"""
    from . import policy as POL
    memo = _ORDERS[0]
    if memo is not None and p in memo:
        return memo[p]
    st = POL.default_settings(ORDER)
    o = None
    if p in S.players:
        # a policy without if blocks is read as it is kept (working out the policy in force took a twentieth of a game's
        # time, three times per day); with blocks, the lines of the branches that hold today count
        pol = S.players[p].get("Policy")
        if isinstance(pol, dict) and isinstance(pol.get("Orders"), dict) and ORDER in pol["Orders"] and not pol.get("Blocks"):
            o = pol["Orders"][ORDER]
        else:
            o = POL.policy_of(p)["Orders"].get(ORDER)
    md = "off"
    if o:
        st.update(o.get("Settings") or {})
        md = o.get("Mode", "off")
    if memo is not None:
        memo[p] = (md, st)
    return md, st


def auto_q(p):
    """does airline p answer by itself: a computer-run airline always (an offer must be answered), a person's airline
    when its order Trade_rights acts"""
    a = _airline(p)
    return a["Active"] and (not a["Human"] or a["Order"][0] == "act")


def advised_q(p):
    a = _airline(p)
    return a["Human"] and a["Order"][0] == "suggest"


def seeker_q(p):
    a = _airline(p)
    return facts()["Trade"] and a["Active"] and a["Order"][0] in ("act", "suggest")


def _seek_phase(p, day, every):
    f = facts()
    ids = f["Ids"]
    return (day - f["Start"] - (ids.index(p) * every) // len(ids)) % every


def seek_due_q(p, day):
    """is `day` one of airline p's search days: every Every days counted from the game's first day, each airline on a
    day of its own, so that the days do not depend on how the clock was stepped"""
    return seeker_q(p) and _seek_phase(p, day, max(1, int(_airline(p)["Order"][1]["Every"]))) == 0


def next_seek(p, today):
    every = max(1, int(_airline(p)["Order"][1]["Every"]))
    return today + every - _seek_phase(p, today, every)


def parties(c):
    """the airlines with a part in case c: the two sides, and in a sale by bids the seller and every bidder"""
    out = [c["Offeror"]] + ([c["Receiver"]] if c["Receiver"] else [])
    return out + [b for b in sorted(c.get("Bids") or {}) if b not in out]


def notes_of(p, cid):
    return (store()["Notes"].get(p) or {}).get(cid)


def _note(p, cid, **kv):
    n = store()["Notes"].setdefault(p, {}).setdefault(cid, {"Case": cid, "Airline": p, "Decisions": []})
    n.update(kv)
    return n


def _decision(p, cid, day, text):
    _note(p, cid)["Decisions"].append({"Day": day, "Text": text})


def money_words(t):
    """the cash part of a swap's terms, in words"""
    v = t["Price"]
    if not v:
        return "no cash changes hands"
    return "%s pays %s %s" % ((U.player_name(t["Buyer"]), U.player_name(t["Holder"]), U.fmt_money(v)) if v > 0 else
                              (U.player_name(t["Holder"]), U.player_name(t["Buyer"]), U.fmt_money(-v)))


def terms_text(t):
    if t.get("Buyer") is None:
        return "%s offers its landing rights at %s for sale by sealed bids" % (U.player_name(t["Holder"]), t["Airport"])
    if t.get("Swap"):
        return ("%s's landing rights at %s are exchanged for %s's at %s, and %s; they pass on the 1st of the month after both "
                "agree, and each airline's routes through the airport it gives up end that day" % (
                    U.player_name(t["Holder"]), t["Airport"], U.player_name(t["Buyer"]), t["Swap"], money_words(t)))
    return "%s buys %s's landing rights at %s for %s; they pass on the 1st of the month after both agree, and %s's routes through %s end that day" % (
        U.player_name(t["Buyer"]), U.player_name(t["Holder"]), t["Airport"], U.fmt_money(t["Price"]), U.player_name(t["Holder"]), t["Airport"])


def _step(c, phase, action, by, to, terms=None, due=None, message=None):
    c["History"].append({"Step": len(c["History"]) + 1, "Day": U.current_day(), "Phase": phase, "Action": action, "By": by, "To": to,
                         "Terms": dict(terms) if terms else None, "AnswerDue": due, "Message": message})
    return c["History"][-1]


def last_offer(c, by=None):
    for h in reversed(c["History"]):
        if h["Action"] in ("Offer", "Counter-offer") and (by is None or h["By"] == by):
            return h
    return None


def offers_made(c):
    return sum(1 for h in c["History"] if h["Action"] in ("Offer", "Counter-offer"))


def awaiting(c):
    """the airline whose answer the case waits for, or None"""
    if c["Status"] == "ForSale":       # a sale by bids waits for bids until their due date, then for the seller's choice
        return c["Offeror"] if U.current_day() > c["BidsDue"] else None
    if c["Status"] not in ("Offered", "Countered"):
        return None
    return last_offer(c)["To"]


def other(c, p):
    return c["Receiver"] if p == c["Offeror"] else c["Offeror"]


def seen_q(c, p, day=None):
    """has the latest step reached airline p: its own steps at once, the other side's from the day after they were sent"""
    h = c["History"][-1]
    return h["By"] == p or h["Day"] < (U.current_day() if day is None else day)


def visible_history(c, p, day=None):
    """the steps airline p may see today (None: every step, for the Game Admin): its own at once, the others' from the
    day after; bids are sealed, so a bid is seen only by its bidder and the seller"""
    if p is None:
        return list(c["History"])
    day = U.current_day() if day is None else day
    return [h for h in c["History"] if h["By"] == p or (h["Day"] < day and (h["Action"] != "Bid" or h["To"] == p))]


# ---------- what may be offered ----------

def promised(holder, buyer, code, but=None):
    """why rights at code cannot be dealt in again, in words, or "": under a case already agreed (but: one case left
    out) the holder's rights there are to pass, or the buyer is to receive rights there"""
    for c in cases().values():
        if c["Status"] != "Accepted" or c["Id"] == but:
            continue
        t = c["Terms"]
        moves = [(t["Holder"], t["Buyer"], t["Airport"])] + ([(t["Buyer"], t["Holder"], t["Swap"])] if t.get("Swap") else [])
        for a, b, x in moves:
            if x == code and a == holder:
                return "%s's rights at %s are already agreed to pass to %s (deal %s)" % (U.player_name(a), x, U.player_name(b), c["Id"])
            if x == code and b == buyer:
                return "%s is already to receive rights at %s (deal %s)" % (U.player_name(b), x, c["Id"])
    return ""


def trade_problem(buyer, holder, code, but=None):
    """why these rights cannot pass from holder to buyer, in words, or "" (but: a case whose own agreement is not
    counted against it)"""
    from . import rights as RI
    from . import regional as RG
    from . import data as D
    if not PO.on_q():
        return "the Post Office is off: deals travel as mail (switch it on on the Mail page)"
    if not trade_on_q():
        return "deals in landing rights are switched off in this game (Federation Trade in its settings)"
    if buyer == holder:
        return "an airline cannot deal with itself"
    for p in (buyer, holder):
        if p not in S.players or not U.active_player_q(p):
            return "%s is not an active airline" % (U.player_name(p) if p in S.players else str(p))
    if not D.airport_exists_q(code):
        return "there is no airport %s" % code
    if code == U.home_base(holder):
        return "%s is %s's home base, whose rights cannot be sold" % (code, U.player_name(holder))
    if RI.rights_record(holder, code) is None:
        return "%s holds no landing rights at %s" % (U.player_name(holder), code)
    if RI.rights_held_q(buyer, code):
        return "%s already holds landing rights at %s" % (U.player_name(buyer), code)
    if not RG.allowed_q(buyer, code):
        return "%s is outside %s's territory, and not a shared port" % (code, U.player_name(buyer))
    return promised(holder, buyer, code, but)


def _valid_price(price, swap=False):
    """the price in whole dollars, or None; in a swap the cash may go either way (a price below zero: the holder of
    the first airport pays), or be nothing"""
    try:
        v = float(price)
    except (TypeError, ValueError):
        return None
    if v != v or abs(v) >= 1e12 or (v <= 0 and not swap):
        return None
    return float(round(v))


def swap_problem(buyer, holder, code, swap, but=None):
    """why the buyer's rights at `swap` cannot pass to the holder in exchange, in words, or "" """
    if swap == code:
        return "an airport cannot be exchanged for itself"
    return trade_problem(holder, buyer, swap, but)


def swappable(p, q):
    """the airports of airline p whose rights could pass to airline q"""
    from . import rights as RI
    return sorted(r["Airport"] for r in RI.rights_of(p) if not trade_problem(q, p, r["Airport"]))


def tradable(p):
    """what airline p could open a case for: {"buy": [(holder, airport)], "sell": [(airport, [buyers])]}"""
    from . import rights as RI
    buy, sell = [], []
    if p not in S.players or not U.active_player_q(p):
        return {"buy": buy, "sell": sell}
    others = [q for q in U.player_ids() if q != p and U.active_player_q(q)]
    for q in others:
        for r in RI.rights_of(q):
            if not trade_problem(p, q, r["Airport"]):
                buy.append((q, r["Airport"]))
    for r in RI.rights_of(p):
        bs = [q for q in others if not trade_problem(q, p, r["Airport"])]
        if bs:
            sell.append((r["Airport"], bs))
    return {"buy": sorted(buy, key=lambda x: (x[1], x[0])), "sell": sorted(sell)}


# ---------- the moves ----------

def _post(sender, kind, body, to, cid, reply_to=None):
    mid = PO.post(sender, kind, body, to=to, case=cid, reply_to=reply_to)
    return None if str(mid).startswith("Rejected") else mid


def _publish(sender, body, cid):
    mid = PO.post(sender, "Notice", body, topic="Notices", case=cid)
    return None if str(mid).startswith("Rejected") else mid


def _tell(c, text, also=()):
    for p in sorted(set(parties(c)) | set(also)):
        if p in S.players and U.active_player_q(p):
            U.log_message(p, text)


def offer(p, with_whom, code, price, side="buy", swap=None):
    """airline p opens a case: side "buy": p offers to buy with_whom's landing rights at code for price; side "sell": p
    offers its own rights at code to with_whom for price. swap: an airport of the buyer's whose rights pass to the
    holder in exchange; the price is then the cash the buyer adds (below zero: the holder adds it; zero: none).
    Gives the case's identifier, or a text starting "Rejected:" """
    from . import actions as AC
    from . import valuation as VAL
    buyer, holder = (p, with_whom) if side == "buy" else (with_whom, p)
    swap = swap or None
    why = trade_problem(buyer, holder, code) or (swap_problem(buyer, holder, code, swap) if swap else "") or start_problem(p)
    if why:
        return AC.reject(why)
    v = _valid_price(price, bool(swap))
    if v is None:
        return AC.reject("the cash in a swap is a number of dollars (below zero: the other side pays; 0: none)" if swap else
                         "the price is a number of dollars above zero")
    if any(c["Status"] in OPEN and c["Terms"]["Airport"] == code and c["Terms"]["Holder"] == holder and c["Terms"]["Buyer"] == buyer
           for c in cases().values()):
        return AC.reject("there is already an open case for %s's rights at %s between these two airlines" % (U.player_name(holder), code))
    m = store()
    n = m["CaseCounts"].get(p, 0) + 1
    m["CaseCounts"][p] = n
    cid = "BC-%s-%06d" % (p, n)
    today = U.current_day()
    due = today + int(setting("AnswerDays"))
    terms = {"Airport": code, "Holder": holder, "Buyer": buyer, "Price": v}
    if swap:
        terms["Swap"] = swap
    c = m["Cases"][cid] = {"Id": cid, "Kind": "RightsTrade", "Offeror": p, "Receiver": with_whom, "Others": [],
                           "Terms": terms, "CaseShown": None, "OtherEffects": [], "LeftOut": [], "AnswerDue": due,
                           "History": [], "Status": "Offered", "Opened": today, "TransferDay": None}
    # the case shown: the offeror's estimate of what the deal is worth to the receiver, from what the receiver publishes
    # (its routes, fares and fleet) run through the game's estimates
    shown = VAL.value_rights(with_whom, code, "holder" if with_whom == holder else "buyer", own=False)
    c["CaseShown"] = {"By": p, "About": with_whom, "PerMonth": shown["PerMonth"], "Value": shown["Value"],
                      "Assumptions": shown["Assumptions"], "LeftOut": shown["LeftOut"]}
    c["LeftOut"] = ["effects that are not money (airports served, travellers a city gains): deals are valued in money alone so far"]
    if swap:
        c["Kind"] = "RightsSwap"
        c["LeftOut"].append("the case shown covers %s alone; each side values the airport it would receive for itself, and the "
                            "two airports are valued one at a time" % code)
    mid = _post(p, "Offer", {"Case": cid, "Offer": 1, "Terms": terms, "AnswerDue": due, "CaseShown": c["CaseShown"]}, with_whom, cid)
    _step(c, NEGOTIATION, "Offer", p, with_whom, terms, due, mid)
    _tell(c, "Deal %s: %s offers that %s. Answer due by %s (the Deals page)." % (
        cid, U.player_name(p), terms_text(terms), U.date_string(U.civil_from_days(due))))
    return cid


def _may_answer(p, cid):
    from . import actions as AC
    c = case(cid)
    if c is None:
        return None, AC.reject("there is no case %s" % cid)
    if awaiting(c) != p:
        return None, AC.reject("case %s is not waiting for %s's answer (it is %s)" % (cid, U.player_name(p) if p in S.players else p, c["Status"].lower()))
    if not seen_q(c, p):
        return None, AC.reject("the offer has not reached %s yet: a message takes effect the day after it is sent" % U.player_name(p))
    return c, ""


def counter(p, cid, price):
    from . import actions as AC
    c, why = _may_answer(p, cid)
    if c is None:
        return why
    v = _valid_price(price, bool(c["Terms"].get("Swap")))
    if v is None:
        return AC.reject("the price is a number of dollars" + ("" if c["Terms"].get("Swap") else " above zero"))
    left = 1 + int(setting("CounterOffers")) - offers_made(c)
    if left <= 0:
        return AC.reject("the last counter-offer allowed has been made (%d in a case): accept or reject" % int(setting("CounterOffers")))
    to = other(c, p)
    was = last_offer(c)
    terms = dict(c["Terms"], Price=v)
    today = U.current_day()
    due = today + int(setting("AnswerDays"))
    n = offers_made(c) + 1
    mid = _post(p, "Offer", {"Case": cid, "Offer": n, "Terms": terms, "AnswerDue": due}, to, cid, was["Message"])
    c["Terms"] = terms
    c["AnswerDue"] = due
    c["Status"] = "Countered"
    _step(c, NEGOTIATION, "Counter-offer", p, to, terms, due, mid)
    _tell(c, "Deal %s: %s counters with %s (offer %d). Answer due by %s." % (
        cid, U.player_name(p), U.fmt_money(v), n, U.date_string(U.civil_from_days(due))))
    return "Counter-offer sent in %s: %s" % (cid, U.fmt_money(v))


def transfer_day_after(day):
    d = U.civil_from_days(day)
    return U.days_from_civil(U.add_months(d, 1) + [1])


def accept(p, cid):
    c, why = _may_answer(p, cid)
    if c is None:
        return why
    to = other(c, p)
    was = last_offer(c)
    t = c["Terms"]
    bad = terms_problem(t)
    if bad:
        from . import actions as AC
        return AC.reject("the deal can no longer be made: " + bad)
    today = U.current_day()
    c["TransferDay"] = transfer_day_after(today)
    c["Status"] = "Accepted"
    c["AnswerDue"] = None
    mid = _post(p, "Answer", {"Case": cid, "Answer": "Accept", "Terms": t, "TransferDay": c["TransferDay"]}, to, cid, was["Message"])
    _step(c, NEGOTIATION, "Accept", p, to, None, None, mid)
    _agreed(c, p)
    if t.get("Swap"):
        return "Accepted %s: the rights at %s and at %s change hands on %s" % (
            cid, t["Airport"], t["Swap"], U.date_string(U.civil_from_days(c["TransferDay"])))
    return "Accepted %s: the rights at %s pass on %s for %s" % (cid, t["Airport"], U.date_string(U.civil_from_days(c["TransferDay"])), U.fmt_money(t["Price"]))


def terms_problem(t, but=None):
    """why a case's terms can no longer be carried out, in words, or "" """
    return trade_problem(t["Buyer"], t["Holder"], t["Airport"], but) or (
        swap_problem(t["Buyer"], t["Holder"], t["Airport"], t["Swap"], but) if t.get("Swap") else "")


def _agreed(c, by):
    """both sides have agreed: the notices of what will pass, and word to the parties"""
    t = c["Terms"]
    _publish(by, {"What": "RightsToPass", "Federate": t["Holder"], "To": t["Buyer"], "Airport": t["Airport"], "Day": c["TransferDay"],
                  "NotCalculated": ["Amount: the price is the parties' own"]}, c["Id"])
    if t.get("Swap"):
        _publish(by, {"What": "RightsToPass", "Federate": t["Buyer"], "To": t["Holder"], "Airport": t["Swap"], "Day": c["TransferDay"],
                      "NotCalculated": ["Amount: the price is the parties' own"]}, c["Id"])
    _tell(c, "Deal %s agreed: %s. The rights pass on %s." % (c["Id"], terms_text(t), U.date_string(U.civil_from_days(c["TransferDay"]))))


def reject(p, cid):
    c, why = _may_answer(p, cid)
    if c is None:
        return why
    to = other(c, p)
    was = last_offer(c)
    c["Status"] = "Rejected"
    c["AnswerDue"] = None
    mid = _post(p, "Answer", {"Case": cid, "Answer": "Reject"}, to, cid, was["Message"])
    _step(c, NEGOTIATION, "Reject", p, to, None, None, mid)
    _tell(c, "Deal %s: %s rejects the offer; the case is closed." % (cid, U.player_name(p)))
    return "The offer in %s is rejected; the case is closed" % cid


def withdraw(p, cid):
    from . import actions as AC
    c = case(cid)
    if c is None:
        return AC.reject("there is no case %s" % cid)
    if c["Status"] == "ForSale":
        return close_sale(p, cid)
    lo = last_offer(c)
    if c["Status"] not in ("Offered", "Countered") or lo["By"] != p:
        return AC.reject("only the airline whose offer is waiting for an answer can withdraw it")
    c["Status"] = "Withdrawn"
    c["AnswerDue"] = None
    mid = _post(p, "Answer", {"Case": cid, "Answer": "Withdraw"}, lo["To"], cid)
    _step(c, NEGOTIATION, "Withdraw", p, lo["To"], None, None, mid)
    _tell(c, "Deal %s: %s withdraws its offer; the case is closed." % (cid, U.player_name(p)))
    return "Withdrew the offer in %s" % cid


def _lapse(c, phase, why):
    c["Status"] = "Lapsed"
    c["AnswerDue"] = None
    c["LapsedBecause"] = why
    _step(c, phase, "Lapse", None, None)
    _tell(c, "Deal %s lapsed: %s." % (c["Id"], why))


# ---------- a sale by bids ----------

def started(p, year=None):
    """the cases airline p opened of its own accord in a calendar year (this year): its offers and the sales by bids it
    opened, whatever became of them; a sale by bids opened in answer to an offer is an answer, and is not counted"""
    year = U.current_year() if year is None else year
    return [c for c in cases().values() if c["Offeror"] == p and c.get("From") is None
            and U.civil_from_days(c["Opened"])[0] == year]


def start_problem(p):
    """why airline p cannot open another case this year, or "": an airline starts at most DealsPerYear deals per
    calendar year (Federation "DealsPerYear", 1; 0: no limit)"""
    from . import valuation as VAL
    most = VAL.par_int("DealsPerYear")
    n = len(started(p)) if most > 0 else 0
    if most > 0 and n >= most:
        return "%s has started %d deal%s this year, and an airline starts at most %d per year (Federation DealsPerYear in the settings)" % (
            U.player_name(p), n, "" if n == 1 else "s", most)
    return ""


def sale_buyers(p, code, but=None):
    """the airlines that could buy airline p's rights at code (but: one left out)"""
    return [q for q in U.player_ids() if q not in (p, but) and U.active_player_q(q) and not trade_problem(q, p, code)]


def open_sale(p, code, from_case=None):
    """airline p offers its landing rights at code for sale by sealed bids: published under the topic ForSale, bids due
    in AnswerDays days; the seller then chooses a bid, or none, within AnswerDays more. from_case: the case whose first
    offer the seller answers this way; that offer stands as a bid and its case is closed. Gives the sale's identifier,
    or a text starting "Rejected:" """
    from . import actions as AC
    from . import rights as RI
    if not PO.on_q():
        return AC.reject("the Post Office is off: deals travel as mail (switch it on on the Mail page)")
    if not trade_on_q():
        return AC.reject("deals in landing rights are switched off in this game (Federation Trade in its settings)")
    if p not in S.players or not U.active_player_q(p):
        return AC.reject("%s is not an active airline" % p)
    if RI.rights_record(p, code) is None:
        return AC.reject("%s holds no landing rights at %s" % (U.player_name(p), code))
    if code == U.home_base(p):
        return AC.reject("%s is %s's home base, whose rights cannot be sold" % (code, U.player_name(p)))
    if not sale_buyers(p, code):
        return AC.reject("no other airline could buy rights at %s now" % code)
    if any(c["Status"] == "ForSale" and c["Offeror"] == p and c["Terms"]["Airport"] == code for c in cases().values()):
        return AC.reject("%s's rights at %s are already for sale by bids" % (U.player_name(p), code))
    first = None
    if from_case is None and start_problem(p):
        return AC.reject(start_problem(p))
    if from_case is not None:
        c0, why = _may_answer(p, from_case)
        if c0 is None:
            return why
        t0 = c0["Terms"]
        if t0["Holder"] != p or t0["Airport"] != code or t0.get("Swap") or offers_made(c0) != 1:
            return AC.reject("only the holder can answer a first offer to buy its rights by opening a sale by bids")
        first = (c0, t0["Buyer"], t0["Price"], last_offer(c0))
    m = store()
    n = m["CaseCounts"].get(p, 0) + 1
    m["CaseCounts"][p] = n
    cid = "BC-%s-%06d" % (p, n)
    today = U.current_day()
    due = today + int(setting("AnswerDays"))
    choose = due + int(setting("AnswerDays"))
    c = m["Cases"][cid] = {"Id": cid, "Kind": "RightsSale", "Offeror": p, "Receiver": None, "Others": [],
                           "Terms": {"Airport": code, "Holder": p, "Buyer": None, "Price": None}, "CaseShown": None,
                           "OtherEffects": [], "AnswerDue": choose, "BidsDue": due, "Bids": {}, "From": from_case,
                           "LeftOut": ["effects that are not money (airports served, travellers a city gains): deals are valued in "
                                       "money alone so far"],
                           "History": [], "Status": "ForSale", "Opened": today, "TransferDay": None}
    mid = PO.post(p, "ForSale", {"Case": cid, "Federate": p, "Airport": code, "BidsDue": due}, topic="ForSale", case=cid)
    _step(c, NEGOTIATION, "Open sale", p, None, None, due, None if str(mid).startswith("Rejected") else mid)
    when = U.date_string(U.civil_from_days(due))
    if first:
        c0, b, price, was = first
        c["Bids"][b] = {"Price": price, "Day": today, "Message": was["Message"]}
        _step(c, NEGOTIATION, "Bid", b, p, {"Price": price}, None, was["Message"])
        c0["Status"] = "Rejected"
        c0["AnswerDue"] = None
        c0["Sale"] = cid
        mid = _post(p, "Answer", {"Case": from_case, "Answer": "SaleByBids", "Sale": cid, "BidsDue": due}, b, from_case, was["Message"])
        _step(c0, NEGOTIATION, "To sale by bids", p, b, None, None, mid)
        _tell(c0, "Deal %s: %s answers the offer by opening a sale by bids (deal %s); the offer of %s stands as a bid there, and "
                  "may be changed until %s. This case is closed." % (from_case, U.player_name(p), cid, U.fmt_money(price), when))
    U.log_message("ALL", "%s offers its landing rights at %s for sale by sealed bids, due by %s (deal %s, the Deals page)." % (
        U.player_name(p), code, when, cid))
    return cid


def bid(p, cid, price):
    """airline p's sealed bid in a sale by bids (a later bid of its own takes the place of an earlier one)"""
    from . import actions as AC
    c = case(cid)
    if c is None or c["Kind"] != "RightsSale":
        return AC.reject("there is no sale by bids %s" % cid)
    holder, code, today = c["Offeror"], c["Terms"]["Airport"], U.current_day()
    if c["Status"] != "ForSale" or today > c["BidsDue"]:
        return AC.reject("bids in %s are closed" % cid)
    if p == holder:
        return AC.reject("the seller does not bid in its own sale")
    if p not in c["Bids"] and c["Opened"] >= today:
        return AC.reject("the notice of the sale reaches %s tomorrow: a message takes effect the day after it is sent" % U.player_name(p))
    why = trade_problem(p, holder, code)
    if why:
        return AC.reject(why)
    v = _valid_price(price)
    if v is None:
        return AC.reject("the bid is a number of dollars above zero")
    mid = _post(p, "Offer", {"Case": cid, "Bid": v}, holder, cid)
    c["Bids"][p] = {"Price": v, "Day": today, "Message": mid}
    _step(c, NEGOTIATION, "Bid", p, holder, {"Price": v}, None, mid)
    U.log_message(p, "Deal %s: your sealed bid of %s for %s's rights at %s is sent." % (cid, U.fmt_money(v), U.player_name(holder), code))
    return "Bid sent in %s: %s" % (cid, U.fmt_money(v))


def bids_in(c):
    """the bids the seller may choose from, best first: those of airlines that could still buy, the highest first, the
    earlier of two equal bids first"""
    holder, code = c["Offeror"], c["Terms"]["Airport"]
    out = [(b, x) for b, x in c["Bids"].items() if not trade_problem(b, holder, code)]
    return sorted(out, key=lambda bx: (-bx[1]["Price"], bx[1]["Day"], bx[0]))


def _sale_of(p, cid):
    from . import actions as AC
    c = case(cid)
    if c is None or c["Kind"] != "RightsSale" or c["Status"] != "ForSale":
        return None, AC.reject("there is no open sale by bids %s" % cid)
    if c["Offeror"] != p:
        return None, AC.reject("only the seller can do that in %s" % cid)
    return c, ""


def _not_chosen(c, but=None):
    for b in sorted(c["Bids"]):
        if b != but and b in S.players:
            _post(c["Offeror"], "Answer", {"Case": c["Id"], "Answer": "NotChosen"}, b, c["Id"])


def award(p, cid, bidder=None):
    """the seller takes a bid (bidder None: the best), once the bids' due date has passed"""
    from . import actions as AC
    c, why = _sale_of(p, cid)
    if c is None:
        return why
    today = U.current_day()
    if today <= c["BidsDue"]:
        return AC.reject("bids are open until %s; the seller chooses from the day after" % U.date_string(U.civil_from_days(c["BidsDue"])))
    good = bids_in(c)
    if bidder is None and good:
        bidder = good[0][0]
    if bidder not in [b for b, _x in good]:
        return AC.reject("there is no bid by %s that could be taken" % (U.player_name(bidder) if bidder in S.players else bidder)
                         if bidder else "no bid was received")
    x = c["Bids"][bidder]
    t = c["Terms"] = {"Airport": c["Terms"]["Airport"], "Holder": p, "Buyer": bidder, "Price": x["Price"]}
    c["Receiver"] = bidder
    c["TransferDay"] = transfer_day_after(today)
    c["Status"] = "Accepted"
    c["AnswerDue"] = None
    reply = x["Message"] if x["Message"] and PO.message(x["Message"]) else None
    mid = _post(p, "Answer", {"Case": cid, "Answer": "Accept", "Terms": t, "TransferDay": c["TransferDay"]}, bidder, cid, reply)
    _step(c, NEGOTIATION, "Award", p, bidder, t, None, mid)
    _not_chosen(c, bidder)
    _agreed(c, p)
    return "Sold in %s: the rights at %s pass to %s on %s for %s" % (
        cid, t["Airport"], U.player_name(bidder), U.date_string(U.civil_from_days(c["TransferDay"])), U.fmt_money(t["Price"]))


def close_sale(p, cid):
    """the seller ends its sale by bids without selling"""
    c, why = _sale_of(p, cid)
    if c is None:
        return why
    c["Status"] = "Withdrawn"
    c["AnswerDue"] = None
    _step(c, NEGOTIATION, "Withdraw", p, None)
    _not_chosen(c)
    _tell(c, "Deal %s: %s ends its sale by bids without selling; the case is closed." % (cid, U.player_name(p)))
    return "Ended the sale by bids %s without selling" % cid


# ---------- how an airline that answers by itself answers ----------

def view(p, t):
    """airline p's private valuation of terms t, worked out today: (its reserve, its estimate of the other side's
    reserve, the room as it sees it, its valuation of the airport, its valuation of the airport given in exchange or
    None). In a swap the reserve is on the cash: what the airport received is worth to it less what the airport given
    up is worth, and never more cash than it has"""
    from . import valuation as VAL
    from . import fleet as FL
    x, y = t["Airport"], t.get("Swap")

    def side(who):
        # its own valuation is made from its books; its estimate of the other side is made without the other's books
        holder = who == t["Holder"]
        vx = VAL.value_rights(who, x, "holder" if holder else "buyer", cash_cap=not y, own=who == p)
        if not y:
            return vx["Reserve"], vx, None
        vy = VAL.value_rights(who, y, "buyer" if holder else "holder", cash_cap=False, own=who == p)
        if vx["Reserve"] is None or vy["Reserve"] is None:
            return None, vx, vy
        r = vx["Reserve"] - vy["Reserve"]
        cash = max(0.0, FL.cash_available(who))
        return float(round(max(r, -cash) if holder else min(r, cash))), vx, vy
    mine, vx, vy = side(p)
    theirs = side(t["Buyer"] if p == t["Holder"] else t["Holder"])[0]
    room = None
    if mine is not None and theirs is not None:
        room = (theirs - mine) if p == t["Holder"] else (mine - theirs)
    return mine, theirs, room, vx, vy


def own_view(p, c):
    """airline p's private valuation for case c, worked out today and kept in its notes: its reserve, its estimate of
    the other side's reserve, and the room as it sees it"""
    mine, theirs, room, vx, vy = view(p, c["Terms"])
    _note(p, c["Id"], Day=U.current_day(), Role=vx["Role"], Valuation=vx, SwapValuation=vy, Reserve=mine,
          OtherReserveEstimate=theirs, Room=room)
    return mine, theirs, room


def figure(c, p, reserve, other_reserve, room):
    """the figure airline p would send now, by the rule in this module's note; None when it sees no room"""
    t = c["Terms"]
    holder = p == t["Holder"]
    mine, theirs = last_offer(c, p), last_offer(c, other(c, p))
    if mine is None:
        if room is None or room < 0:
            return None
        v = reserve + float(setting("HolderOpens")) * room if holder else other_reserve + float(setting("BuyerOpens")) * room
    else:
        gap = abs(mine["Terms"]["Price"] - theirs["Terms"]["Price"])
        k = float(setting("Concede")) * gap
        v = max(reserve, mine["Terms"]["Price"] - k) if holder else min(reserve, mine["Terms"]["Price"] + k)
    return float(round(v))


def _m(v):
    return "not calculated" if v is None else U.fmt_money(v)


def advise(p, c):
    """what airline p's own valuation says to the offer waiting for it: (what, figure, words); what: "accept", "reject",
    "counter" (with the figure), or "sale" (answer by opening a sale by bids). Its notes are brought up to date"""
    t = c["Terms"]
    holder = p == t["Holder"]
    price = last_offer(c)["Terms"]["Price"]
    reserve, other_reserve, room = own_view(p, c)
    if reserve is None:
        return "reject", None, "rejects: it could not value the rights (see what was left out)"
    within = price >= reserve if holder else price <= reserve
    if offers_made(c) >= 1 + int(setting("CounterOffers")):
        return ("accept" if within else "reject"), None, "the last counter-offer allowed has been made; %s is %s its reserve of %s, so it %s" % (
            U.fmt_money(price), "within" if within else "outside", U.fmt_money(reserve), "accepts" if within else "rejects")
    if (holder and within and offers_made(c) == 1 and not t.get("Swap") and order_of(p)[1]["Bids"]
            and sale_buyers(p, t["Airport"], but=t["Buyer"])):
        return "sale", None, ("%s is within its reserve of %s, and another airline could buy too, so it opens a sale by bids to hear "
                              "from every airline; the offer stands as a bid" % (U.fmt_money(price), U.fmt_money(reserve)))
    mine = figure(c, p, reserve, other_reserve, room)
    if mine is None:
        if within:
            return "accept", None, "it sees no room by its own estimate of the other side, but %s is within its reserve of %s, so it accepts" % (
                U.fmt_money(price), U.fmt_money(reserve))
        return "reject", None, "rejects: no room as it sees it (its reserve %s, its estimate of the other side's %s)" % (
            U.fmt_money(reserve), _m(other_reserve))
    good = price >= mine if holder else price <= mine
    if good and within:
        return "accept", None, "accepts %s: at least as good for it as the %s it was about to send (reserve %s)" % (
            U.fmt_money(price), U.fmt_money(mine), U.fmt_money(reserve))
    return "counter", mine, "counters %s with %s (reserve %s; its estimate of the other side's reserve %s; room as it sees it %s)" % (
        U.fmt_money(price), U.fmt_money(mine), U.fmt_money(reserve), _m(other_reserve), _m(room))


def decide(p, cid):
    """the answer of an airline that answers by itself to the offer waiting for it; gives what it did, in words"""
    c = case(cid)
    what, mine, words = advise(p, c)
    _decision(p, cid, U.current_day(), words)
    if what == "accept":
        return accept(p, cid)
    if what == "counter":
        return counter(p, cid, mine)
    if what == "sale":
        out = open_sale(p, c["Terms"]["Airport"], from_case=cid)
        if not str(out).startswith("Rejected"):
            return out
        _decision(p, cid, U.current_day(), "the sale could not be opened (%s); it accepts the offer" % out)
        return accept(p, cid)
    return reject(p, cid)


def _advise_person(p, c, day):
    """Trade_rights on suggest: the person is told once what the order would answer"""
    n = _note(p, c["Id"])
    if n.get("Advised") == len(c["History"]):
        return 0
    what, mine, words = advise(p, c)
    n["Advised"] = len(c["History"])
    _decision(p, c["Id"], day, "Trade_rights suggests: " + words)
    U.log_message(p, "Deal %s: Trade_rights suggests that your airline %s. The answer is yours, on the Deals page." % (c["Id"], words))
    return 1


def choose(p, c, day):
    """a seller that answers by itself chooses among the bids, the day after they were due: the best bid if it is
    within its reserve, else none"""
    from . import valuation as VAL
    v = VAL.value_rights(p, c["Terms"]["Airport"], "holder")
    _note(p, c["Id"], Day=day, Role="holder", Valuation=v, Reserve=v["Reserve"], OtherReserveEstimate=None, Room=None)
    good = bids_in(c)
    if not good:
        return _lapse(c, NEGOTIATION, "no bid was received")
    b, x = good[0]
    if v["Reserve"] is None or x["Price"] < v["Reserve"]:
        _decision(p, c["Id"], day, "takes no bid: the best, %s, is below its reserve of %s" % (U.fmt_money(x["Price"]), _m(v["Reserve"])))
        _not_chosen(c)
        return _lapse(c, NEGOTIATION, "the seller took none of the bids")
    _decision(p, c["Id"], day, "takes the best of %d bid%s, %s by %s: within its reserve of %s" % (
        len(good), "" if len(good) == 1 else "s", U.fmt_money(x["Price"]), U.player_name(b), U.fmt_money(v["Reserve"])))
    return award(p, c["Id"], b)


def consider_sale(q, c, day):
    """an airline whose order Trade_rights is on looks once at a sale by bids: it bids the middle of the room as it sees
    it (its estimate of the seller's reserve plus the share Concede of the room), or passes"""
    n = _note(q, c["Id"])
    if n.get("Looked"):
        return 0
    n["Looked"] = True
    holder, code = c["Offeror"], c["Terms"]["Airport"]
    mine, theirs, room = own_view(q, dict(c, Terms={"Airport": code, "Holder": holder, "Buyer": q, "Price": None}))
    if mine is None or room is None or room <= 0:
        _decision(q, c["Id"], day, "does not bid: no room as it sees it (its reserve %s, its estimate of the seller's %s)" % (_m(mine), _m(theirs)))
        return 1
    v = float(round(theirs + float(setting("Concede")) * room))
    if v <= 0:
        _decision(q, c["Id"], day, "does not bid: the rights are worth nothing to it")
        return 1
    words = "bids %s: the middle of the room as it sees it (its reserve %s, its estimate of the seller's %s)" % (
        U.fmt_money(v), U.fmt_money(mine), U.fmt_money(theirs))
    if order_of(q)[0] == "act":
        _decision(q, c["Id"], day, words)
        bid(q, c["Id"], v)
    else:
        _decision(q, c["Id"], day, "Trade_rights suggests: " + words)
        U.log_message(q, "Deal %s: Trade_rights suggests that your airline %s. The bid is yours to send, on the Deals page, by %s." % (
            c["Id"], words, U.date_string(U.civil_from_days(c["BidsDue"]))))
    return 1


# ---------- the order Trade_rights looks for an airport ----------

def market_opened(p, code, types=None):
    """the quick estimate that ranks the airports of a search: the market the airport would open to airline p, that is
    the travel per month (economy, at no fare; today's markets, nothing of the future) between the airport and every
    airport the airline can use that a type it owns or has on order reaches from there. 0 when none does"""
    from . import data as D
    from . import demand as DM
    from . import fleet as FL
    from . import rights as RI
    if types is None:
        types = sorted({a["Type"] for a in FL.aircraft_of(p)} | {o["Type"] for o in FL.orders_of(p)})
    if not types:
        return 0.0
    reach = max(D.aircraft_type(t)["Range"] for t in types)
    ym = U.current_ym()
    return sum(DM.market_params(o, code, ym)["A"][1] for o in sorted(RI.effective_airports(p))
               if o != code and U.distance(o, code) <= reach)


def candidates(p, st, day):
    """[(market opened, airport, [holders])], biggest market first: the airports airline p might buy into: every slot is
    taken (else Expand by range buys from the airport), a type it owns or has on order reaches it from an airport it
    can use, and a holder could sell it (not its home base; not tried within RetryMonths; no case open between the two)"""
    from . import data as D
    from . import fleet as FL
    from . import rights as RI
    types = sorted({a["Type"] for a in FL.aircraft_of(p)} | {o["Type"] for o in FL.orders_of(p)})
    if not types:
        return []
    tried = store()["Trade"].setdefault(p, {"Tried": {}})["Tried"]
    since = day - 30 * int(st["RetryMonths"])
    busy = {(c["Terms"]["Holder"], c["Terms"]["Airport"]) for c in open_cases() if p in parties(c)}
    held = {}
    for q in U.player_ids():
        if q != p and U.active_player_q(q):
            for r in RI.rights_of(q):
                held.setdefault(r["Airport"], []).append(q)
    year = U.current_year()
    out = []
    for code in sorted(held):
        if RI.rights_held_q(p, code) or not D.airport_open_q(code, year) or RI.purchasable_q(p, code):
            continue
        hs = [q for q in held[code] if (q, code) not in busy and tried.get("%s|%s" % (q, code), -10 ** 9) <= since
              and not trade_problem(p, q, code)]
        if not hs:
            continue
        m = market_opened(p, code, types)
        if m > 0:
            out.append((m, code, hs))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def _swap_for(p, q, code):
    """the airport airline p would give airline q in exchange for q's rights at code: one p flies no route through,
    that q could take, the dearest by the airport's price; or None"""
    from . import data as D
    from . import valuation as VAL
    ys = [y for y in swappable(p, q) if y != code and not VAL._routes_through(p, y)]
    return max(ys, key=lambda y: (D.landing_rights_price(y), y)) if ys else None


def seek(p, day):
    """airline p's search day: the airports that open the biggest markets are valued in full, and a case is opened for the
    rights with most room (suggest: the person is told instead). Gives 1 if it offered or suggested, else 0"""
    md, st = order_of(p)
    mine_open = [c for c in open_cases() if c["Offeror"] == p]
    if len(mine_open) >= max(1, int(st["MaxOpen"])) or start_problem(p):
        return 0
    best = None
    for _quick, code, holders in candidates(p, st, day)[:max(1, min(10, int(st["Consider"])))]:
        for q in holders:
            t = {"Airport": code, "Holder": q, "Buyer": p, "Price": None}
            mine, theirs, room, _vx, _vy = view(p, t)
            if (mine is None or room is None or room <= 0) and st["Swap"]:
                y = _swap_for(p, q, code)
                if y:
                    t = dict(t, Swap=y)
                    mine, theirs, room, _vx, _vy = view(p, t)
            if mine is None or room is None or room <= 0:
                continue
            if best is None or room > best[0]:
                best = (room, t, mine, theirs)
    if best is None:
        return 0
    room, t, mine, theirs = best
    price = float(round(theirs + float(setting("BuyerOpens")) * room))
    if not t.get("Swap") and price <= 0:
        price = 1.0
    store()["Trade"][p]["Tried"]["%s|%s" % (t["Holder"], t["Airport"])] = day
    words = ("offers %s for %s's landing rights at %s" % (U.fmt_money(price), U.player_name(t["Holder"]), t["Airport"])) if not t.get("Swap") else (
        "offers its landing rights at %s for %s's at %s, with %s in cash (below zero: paid to it)" % (
            t["Swap"], U.player_name(t["Holder"]), t["Airport"], U.fmt_money(price)))
    why = "its reserve %s; its estimate of the holder's %s; room as it sees it %s" % (U.fmt_money(mine), U.fmt_money(theirs), U.fmt_money(room))
    if md != "act":
        U.log_message(p, "Trade_rights suggests that your airline %s (%s). The offer is yours to send, on the Deals page." % (words, why))
        return 1
    cid = offer(p, t["Holder"], t["Airport"], price, "buy", swap=t.get("Swap"))
    if str(cid).startswith("Rejected"):
        return 0
    own_view(p, case(cid))
    _decision(p, cid, day, "Trade_rights %s: %s" % (words, why))
    return 1


# ---------- carrying out ----------

def carry_out(c):
    """the transfer day: payment, the rights change holder (in a swap, both ways), and the routes of each airline
    through the airport it gives up end"""
    from . import rights as RI
    from . import fleet as FL
    t = c["Terms"]
    buyer, holder, code, price, swap = t["Buyer"], t["Holder"], t["Airport"], t["Price"], t.get("Swap")
    payer, payee, amount = (buyer, holder, price) if price >= 0 else (holder, buyer, -price)
    bad = terms_problem(t, c["Id"])
    if not bad and amount > 0 and S.players[payer]["Cash"] < amount:
        bad = "%s does not have the price (%s) in cash" % (U.player_name(payer), U.fmt_money(amount))
    if bad:
        return _lapse(c, CARRYING_OUT, bad)
    date = list(U.current_date())
    moves = [(holder, buyer, code)] + ([(buyer, holder, swap)] if swap else [])
    recs = [RI.rights_record(a, x) for a, _b, x in moves]
    if amount > 0:
        what = ("the swap of %s for %s" % (code, swap)) if swap else ("rights at %s" % code)
        mid = _post(payer, "Payment", {"Case": c["Id"], "From": payer, "To": payee, "Amount": amount,
                                       "Reason": "RightsSwap" if swap else "RightsTrade"}, payee, c["Id"])
        if swap:
            U.adjust_cash(payer, -amount, "SlotPurchase", "Paid %s in %s (deal %s)" % (U.player_name(payee), what, c["Id"]))
            U.adjust_cash(payee, amount, "SlotSale", "Paid by %s in %s (deal %s)" % (U.player_name(payer), what, c["Id"]))
        else:
            U.adjust_cash(buyer, -price, "SlotPurchase", "Bought %s's rights at %s (deal %s)" % (U.player_name(holder), code, c["Id"]))
            U.adjust_cash(holder, price, "SlotSale", "Sold rights at %s to %s (deal %s)" % (code, U.player_name(buyer), c["Id"]))
        _step(c, CARRYING_OUT, "Payment", payer, payee, {"Price": amount}, None, mid)
    done = []
    for (a, b, x), rec in zip(moves, recs):
        RI.remove_rights(rec["Id"])
        # a right bought for cash is booked at its price; in a swap each right keeps the price it was booked at
        RI.grant_rights(b, x, rec["Price"] if swap else price, date, date)
    for a, b, x in moves:
        ended = FL.end_routes_through(a, x, "its landing rights at %s passed to %s (deal %s)" % (x, U.player_name(b), c["Id"]))
        _step(c, CARRYING_OUT, "Transfer", a, b, {"Airport": x, "RoutesEnded": ended})
        done.append((a, b, x, ended))
    c["Status"] = "Completed"
    _step(c, CARRYING_OUT, "Complete", None, None)
    for a, b, x, ended in done:
        if ended:
            store()["WindDown"].append({"Case": c["Id"], "Airline": a, "Airport": x, "Routes": list(ended), "Since": U.current_day()})
        _publish(a, {"What": "RightsPassed", "Federate": a, "To": b, "Airport": x, "Day": U.current_day(),
                     "NotCalculated": ["Amount: the price is the parties' own"]}, c["Id"])
        U.log_message("ALL", "%s's landing rights at %s passed to %s (deal %s)." % (U.player_name(a), x, U.player_name(b), c["Id"]))
        paid = "" if swap else " for %s" % U.fmt_money(price)
        U.log_message(b, "Deal %s carried out: %s's rights at %s are yours%s, and you can use %s from today." % (
            c["Id"], U.player_name(a), x, paid, x))
        U.log_message(a, "Deal %s carried out: your rights at %s passed to %s%s%s." % (
            c["Id"], x, U.player_name(b), paid,
            ("; your routes through it end (%s), and their aircraft are taken off" % ", ".join(ended)) if ended else ""))
    if swap and amount > 0:
        U.log_message(payer, "Deal %s: you paid %s %s." % (c["Id"], U.player_name(payee), U.fmt_money(amount)))
        U.log_message(payee, "Deal %s: %s paid you %s." % (c["Id"], U.player_name(payer), U.fmt_money(amount)))


def wind_down():
    """routes ended by a transfer are deleted once no aircraft is on them; an aircraft put back on one is taken off again"""
    from . import fleet as FL
    from . import routes as RO
    m = store()
    keep = []
    for w in m["WindDown"]:
        left = []
        for rid in w["Routes"]:
            if rid not in S.routes or S.routes[rid]["Owner"] != w["Airline"]:
                continue
            if any(a["Route"] == rid for a in S.aircraft.values()):
                FL.end_routes_through(w["Airline"], w["Airport"], "", only=[rid])
                left.append(rid)
            else:
                RO.do_delete_route(w["Airline"], rid)
        if left:
            w["Routes"] = left
            keep.append(w)
    m["WindDown"] = keep


# ---------- the 1st of the month: the record of estimates, and the timetables ----------

def _flying(p):
    """{route: aircraft on it} for airline p's repeating routes with aircraft"""
    from . import routes as RO
    from . import fleet as FL
    on = {}
    for a in FL.aircraft_of(p):
        if a["Route"]:
            on[a["Route"]] = on.get(a["Route"], 0) + 1
    return {r["Id"]: on[r["Id"]] for r in RO.routes_of(p)
            if on.get(r["Id"]) and r.get("Type") == "Periodic" and not r.get("Reposition")}


def record_month_q(month):
    """are the estimates noted on the 1st of this month: every RecordEvery months, counted from January"""
    return (month - 1) % facts()["RecordEvery"] == 0


def month_turn(day):
    """the 1st of a month, before it is played. Each airline's record of its estimates: on the 1st of a quarter (January,
    April, July, October) the projections of up to RecordRoutes routes (a setting) are noted, spread evenly over its
    routes; a month later what the routes it flew all that month with the same number of aircraft earned is set against
    them. (Until the first rounds of stage F1 this was done every month; a third of the federation's time went on it.)
    Then each airline's timetable is published, if its routes or aircraft changed"""
    from . import reports as RP
    from . import valuation as VAL
    m = store()
    mi = U.month_index(U.civil_from_days(day))
    for p in U.player_ids():
        if not U.active_player_q(p):
            continue
        on = _flying(p)
        snap = m["Estimates"].get(p)
        if snap and snap["Month"] == mi - 1 and snap["Routes"]:
            rows = {x["Route"]: x for x in RP.route_summary_report(p, "LastMonth")}
            est = earned = 0.0
            n = 0
            for rid in sorted(snap["Routes"]):
                e, k = snap["Routes"][rid]
                if rid in rows and on.get(rid) == k:
                    est += e
                    earned += rows[rid]["Profit"]
                    n += 1
            if n:
                rec = m["Record"].setdefault(p, [])
                rec.append({"Month": mi - 1, "Estimated": est, "Earned": earned, "Routes": n})
                del rec[:-VAL.par_int("RecordKept", 1)]
        if record_month_q(U.civil_from_days(day)[1]):
            rids = sorted(on)
            k = VAL.par_int("RecordRoutes", 1)
            if len(rids) > k:      # a sample spread evenly over its routes
                rids = [rids[i * len(rids) // k] for i in range(k)]
            m["Estimates"][p] = {"Month": mi, "Routes": {rid: [VAL._profit(rid), on[rid]] for rid in rids}}
        _publish_timetable(p, on)


def _publish_timetable(p, on):
    """the topic Timetables: what changed in airline p's routes since it last published: routes new or changed (their
    airports, aircraft by type, and fares as they stand) and routes ended. A change of fares alone is not published"""
    m = store()
    now = {}
    for rid in sorted(on):
        types = {}
        for a in S.aircraft.values():
            if a["Route"] == rid:
                types[a["Type"]] = types.get(a["Type"], 0) + 1
        now[rid] = [list(S.routes[rid]["Airports"]), types]
    was = m["Timetables"].get(p)
    if was == now:
        return
    changed = [{"Route": rid, "Airports": v[0], "Aircraft": v[1], "Fares": S.routes[rid].get("Prices")}
               for rid, v in now.items() if (was or {}).get(rid) != v]
    ended = sorted(rid for rid in (was or {}) if rid not in now)
    m["Timetables"][p] = now
    PO.post(p, "Timetables", {"Federate": p, "Routes": len(now), "NewOrChanged": changed, "Ended": ended,
                              "NotCalculated": ["FlightsPerWeek: the game keeps no timetable by the week; the aircraft on a "
                                                "route fly it without pause"]}, topic="Timetables")


# ---------- the federate step ----------

def _first_of_month(day):
    d = U.civil_from_days(day)
    return U.days_from_civil(U.add_months(list(d[:2]), 1) + [1])


def next_business(today):
    """days from `today` to the next day on which the step has something to do (at least 1): a case's next day, an
    airline's next search day, and the 1st of the next month"""
    nxt = _first_of_month(today)
    if store()["WindDown"]:
        nxt = today + 1
    for p in facts()["Ids"]:
        if seeker_q(p):
            nxt = min(nxt, next_seek(p, today))
    for c in open_cases():
        if c["Status"] == "Accepted":
            d = c["TransferDay"]
        elif c["Status"] == "ForSale":
            if today < c["Opened"] + lead():
                d = c["Opened"] + lead()
            elif today <= c["BidsDue"]:
                d = c["BidsDue"] + 1
            else:
                d = today + 1 if auto_q(c["Offeror"]) else c["AnswerDue"] + 1
        else:
            p = awaiting(c)
            answers = c["History"][-1]["Day"] + lead()
            d = answers if auto_q(p) or (advised_q(p) and today < answers) else c["AnswerDue"] + 1
        nxt = min(nxt, d)
    return max(1, nxt - today)


def business_q(day):
    """is `day` a day on which the step has something to do: the step works on those days alone, however the clock was
    stepped (so an airline is asked for its bid in a sale once, the day after the sale opens, and not again on every
    day the clock happens to stop)"""
    return next_business(day - 1) <= 1


def valuing_days(today):
    """the days after `today` on which the step will value landing rights or project routes, as far as they are known
    today: the 1st of the next quarter (the record of estimates), each airline's next search day, the answer of an
    airline that answers by itself or is advised, the bids in a sale, a seller's choice. The game is handed to the
    helper program lead() days before each (dealworker.py)"""
    from . import valuation as VAL
    out = set()
    d = U.civil_from_days(today)
    ym = list(d[:2])
    for _ in range(facts()["RecordEvery"]):
        ym = U.add_months(ym, 1)
        if record_month_q(ym[1]):
            out.add(U.days_from_civil(ym + [1]))
            break
    for p in facts()["Ids"]:
        if seeker_q(p):
            out.add(next_seek(p, today))
    k = lead()
    for c in open_cases():
        if c["Status"] == "ForSale":
            out.add(c["Opened"] + k)
            if auto_q(c["Offeror"]):
                out.add(c["BidsDue"] + 1)
        elif c["Status"] in ("Offered", "Countered"):
            p = awaiting(c)
            if auto_q(p) or advised_q(p):
                out.add(c["History"][-1]["Day"] + k)
    return sorted(v for v in out if v > today)


def step(day, helper=False):
    """between days, while there is business: the mail due is delivered; on the 1st the records of estimates and the
    timetables are brought up to date; offers past their due date lapse, agreed trades whose day has come are carried
    out, airlines that answer by themselves answer the offers that have reached them, bid in sales, and choose among
    bids; and each airline whose search day it is looks for an airport to buy. Gives the number of things done"""
    if not PO.on_q() or not busy_q():
        return 0
    if not helper and not business_q(day):
        return PO.deliver(day)         # mail that is due is delivered whenever the clock stops; nothing else is done
    if S.engine_fetch is not None and not S.holds("players"):
        S.players                      # a day with business: the airlines as they are today, taken from the engine
        _ORDERS[0] = {} if _ORDERS[0] is not None else None
    from . import valuation as VAL
    from . import dealworker as DW
    # the figures the helper program worked out last evening for this day's step (dealworker.py); helper: this is the
    # helper itself, playing the step on its copy
    VAL.step_begin(None if helper else DW.collect(day))
    try:
        return _step_day(day)
    finally:
        if not helper:
            DW.note_step(VAL.COUNT[0], VAL.COUNT[1])
        VAL.step_end()


def _step_day(day):
    from . import valuation as VAL
    done = PO.deliver(day)
    if store()["WindDown"]:
        wind_down()
        VAL.new_turn()
    if U.civil_from_days(day)[2] == 1:
        month_turn(day)
    senders = PO.sender_order(day)
    order = {f: i for i, f in enumerate(senders)}
    todo = sorted(open_cases(), key=lambda c: (order.get(awaiting(c) or c["Offeror"], len(order)), c["Id"]))
    for c in todo:
        for p in parties(c)[:1 if c["Status"] == "ForSale" else 2]:
            if not U.active_player_q(p):
                if c["Status"] in OPEN:
                    _lapse(c, NEGOTIATION if c["Status"] != "Accepted" else CARRYING_OUT, "%s has left the game" % U.player_name(p))
                    done += 1
        if c["Status"] == "Accepted":
            if day >= c["TransferDay"]:
                carry_out(c)
                VAL.new_turn()
                done += 1
        elif c["Status"] == "ForSale":
            p = c["Offeror"]
            if day <= c["BidsDue"]:
                if day == c["Opened"] + lead():
                    for q in senders:
                        if q in S.players and seeker_q(q) and q in sale_buyers(p, c["Terms"]["Airport"]) and q not in c["Bids"]:
                            done += consider_sale(q, c, day)
            elif auto_q(p):
                choose(p, c, day)
                done += 1
            elif day > c["AnswerDue"]:
                _not_chosen(c)
                _lapse(c, NEGOTIATION, "%s chose no bid by the due date" % U.player_name(p))
                done += 1
        elif c["Status"] in ("Offered", "Countered"):
            p = awaiting(c)
            if day > c["AnswerDue"]:
                _lapse(c, NEGOTIATION, "%s gave no answer by the due date" % U.player_name(p))
                done += 1
            elif seen_q(c, p, day) and day >= c["History"][-1]["Day"] + lead():
                if auto_q(p):
                    decide(p, c["Id"])
                    done += 1
                elif advised_q(p):
                    done += _advise_person(p, c, day)
    for p in senders:
        if p in S.players and seek_due_q(p, day):
            done += seek(p, day)
    return done
