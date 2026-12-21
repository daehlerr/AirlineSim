"""postoffice.py -- the federation's Post Office, its topics, its log, and its books (stage F0 of the federation design).

Every federate has one box. A message is addressed to one box, or published under a topic, and then a copy goes to the
box of every federate subscribed to the topic. No sender has priority: the messages due on a day are delivered together,
in an order that comes from the messages themselves (the day sent, then the sender in that day's order, drawn from the
game's seed, then the sender's own count), so that a game repeats exactly on one computer or several. Nothing posted on
day D takes effect before day D + 1.

The federates of stage F0 are the airlines (P1, P2, ...), the world and market (WORLD), the airports (AIRPORTS: the
classic airports, all behind one name until each city has its authority), and the bank (BANK).

Stage F0 carries what the game does already and changes no result: nothing in the game acts on what is published (stage
F1's business cases, cases.py, are the first mail the airlines act on). Once per
month the Post Office publishes, from the game's own records (history and the ledger), each federate's accounts and the
notices of the month, once per year history's calendar, the airports' fee table, and the bank's terms; and it checks the
books: every airline's change in cash is explained by what it earned from flying and by its recorded payments, so every
dollar that left one account entered another. Because the month is read from the records after it is played, the mail is
the same whichever engine played the days (Python or C++), and a game whose Post Office is switched on late gets the mail
of its whole past.

The mail (S.mail) is the Post Office's own part of the game: saved beside the game as <name>_mail.json, not handed to the
C++ engine, and changed only here (state.WRITERS). Switch: config "Federation": {"On": false}.
"""
import json

from .state import S, PAGE_READ
from . import util as U
from . import seams as SEAMS

WORLD, AIRPORTS, BANK = "WORLD", "AIRPORTS", "BANK"
OTHERS = (WORLD, AIRPORTS, BANK)
FEDERATE_WORDS = {WORLD: "the world and market", AIRPORTS: "the airports (classic)", BANK: "the bank (classic)"}

# topics: who publishes, how often, and what a message holds (the list a later federate reads to see what it can
# subscribe to). Stage F0 publishes the five marked "F0"; the rest are declared for the stages that bring them
TOPICS = {
    "Accounts": {"By": "every federate", "Rhythm": "monthly", "Stage": "F0",
                 "Holds": "revenue, cost, profit, cash, debt, net worth, fleet, routes, airports"},
    "Notices": {"By": "any federate", "Rhythm": "when it happens", "Stage": "F0",
                "Holds": "access granted, slots sold and bought, an airline gone, books that do not balance"},
    "Calendar": {"By": "world and market", "Rhythm": "yearly", "Stage": "F0",
                 "Holds": "the year's price level, fuel price and airline pay; the interest rates of the year before"},
    "FeeTable": {"By": "airports", "Rhythm": "yearly, or when changed", "Stage": "F0",
                 "Holds": "departure fee by aircraft type, the price of access by airport, slots, the delay"},
    "BankTerms": {"By": "bank", "Rhythm": "yearly, or when changed", "Stage": "F0",
                  "Holds": "interest on cash, lending, months of grace, the bank's share for landing rights"},
    "Timetables": {"By": "airline", "Rhythm": "when changed", "Stage": "F1", "Holds": "routes, flights per week, fares"},
    "Traffic": {"By": "world and market", "Rhythm": "monthly", "Stage": "F3", "Holds": "flights and travellers per airline at an airport"},
    "FeesDue": {"By": "world and market", "Rhythm": "monthly", "Stage": "F3", "Holds": "what each airline owes each airport"},
    "AccessForOffer": {"By": "airport", "Rhythm": "when it has a slot to grant", "Stage": "F3", "Holds": "terms sought, day answers are due"},
    "Rates": {"By": "bank", "Rhythm": "monthly", "Stage": "F2", "Holds": "base rates by kind of loan"},
    "Grades": {"By": "bank", "Rhythm": "monthly", "Stage": "F2", "Holds": "each borrower's grade"},
    "ForSale": {"By": "airline", "Rhythm": "when it happens", "Stage": "F1", "Holds": "rights or an airline offered, day bids are due"},
}
F0_TOPICS = [t for t, v in TOPICS.items() if v["Stage"] == "F0"]
# what a federate is subscribed to unless it chooses: the topics of stage F0, and (stage F1) rights offered for sale.
# Timetables are published for those who ask (the Mail page's Subscribe box)
DEFAULT_TOPICS = F0_TOPICS + ["ForSale"]
# kinds of message (the design's Appendix A); a kind names what the Body holds
KINDS = ("Accounts", "Notice", "Calendar", "FeeTable", "BankTerms", "Offer", "Answer", "Payment", "AccessForOffer", "Traffic",
         "FeesDue", "Rates", "Grades", "LoanRequest", "LoanOffer", "ForSale", "Timetables", "Done")

# the ledger's categories by the federate on the other side of the payment (classic rules): landing rights are bought
# from the airports; aircraft are sold to and bought used from the bank, and the bank stands behind every auction of a
# slot (payments between two airlines cancel there); everything else, and all flying, is with the world
COUNTERPARTY = {"LandingRights": AIRPORTS,
                "AircraftSale": BANK, "UsedPurchase": BANK, "SlotPurchase": BANK, "SlotSale": BANK}
NOTICE_WHAT = {"LandingRights": ("AccessGranted", "AccessRefunded"), "SlotPurchase": ("SlotBought", "SlotBought"),
               "SlotSale": ("SlotSold", "SlotSold")}
NOTICE_SENDER = {"LandingRights": AIRPORTS, "SlotPurchase": BANK, "SlotSale": BANK}
BOOKS_TOLERANCE = 1.0      # dollars, as debugcheck.CASH_TOLERANCE
BOOKS_KEPT = 1200          # months of books kept (a hundred years)
ORDER_NUMBERS_PER_DAY = 16    # the daily order of senders has a random stream of its own, as the monthly draft has

ON = [False]               # the switch, remembered here so that asking does not take the configuration back from the engine
_SEEN = {"key": None}      # (month, year) the mail was last brought up to date for


def blank():
    return {"Version": 1, "Counts": {}, "Pending": [], "Log": [], "Boxes": {}, "Read": {}, "Subscriptions": {},
            "Published": {"Month": 0, "Year": 0}, "Books": [], "Balances": {x: 0.0 for x in OTHERS}, "Gone": []}


def reset():
    """a new game, or a load of a game saved without mail: an empty Post Office"""
    S.mail = blank()
    _SEEN["key"] = None


def mail():
    if not isinstance(getattr(S, "mail", None), dict) or "Log" not in S.mail:
        S.mail = blank()
    return S.mail


def adopt(value):
    """a load: the saved mail (None or unreadable: an empty Post Office)"""
    S.mail = blank()
    if isinstance(value, dict) and isinstance(value.get("Log"), list):
        for k, v in value.items():
            S.mail[k] = v
        for k, v in blank().items():
            S.mail.setdefault(k, v)
    _SEEN["key"] = None


def to_save():
    """the mail as it is saved, or None when there is nothing to save"""
    m = mail()
    return m if (m["Log"] or m["Pending"] or m["Books"] or ON[0]) else None


# ---------- the switch ----------

def on_q():
    return ON[0]


def refresh():
    """reads the switch from the game's configuration (a new game, a load, a changed setting) and, when it is on, brings
    the mail up to date"""
    c = S.config if isinstance(S.config, dict) else {}
    f = c.get("Federation")
    ON[0] = bool(isinstance(f, dict) and f.get("On"))
    _SEEN["key"] = None
    if ON[0] and isinstance(S.clock, dict) and "Date" in S.clock:
        publish_due(S.clock["Date"])
    return ON[0]


def set_on(on):
    """the Mail page's switch; gives the status text"""
    f = S.config.get("Federation")
    if not isinstance(f, dict):
        f = S.config["Federation"] = {"On": False, "Airports": "classic", "Bank": "classic"}
    f["On"] = bool(on)
    U.log_line("GAME", "the Post Office is switched " + ("on" if on else "off"))
    refresh()
    if on:
        n = len(mail()["Log"])
        return ("The Post Office is on: each month's accounts and notices are published, and the books are checked. "
                "%d message%s in the log so far." % (n, "" if n == 1 else "s"))
    return "The Post Office is off: nothing more is published. The log so far is kept."


# ---------- federates, boxes, and subscriptions ----------

def federates():
    """every federate with a box: the airlines in their own order, then the world, the airports, and the bank"""
    return U.player_ids() + list(OTHERS)


def federate_kind(f):
    return {WORLD: "world and market", AIRPORTS: "airports", BANK: "bank"}.get(f, "airline")


def federate_name(f):
    return FEDERATE_WORDS[f] if f in FEDERATE_WORDS else U.player_name(f)


def subscriptions(f):
    """the topics federate f is subscribed to: DEFAULT_TOPICS unless it has chosen its own"""
    own = mail()["Subscriptions"].get(f)
    return list(DEFAULT_TOPICS) if own is None else list(own)


def subscribe(f, topics):
    """federate f's own choice of topics (None: back to every topic); gives the status text"""
    if f not in federates():
        return "Rejected: no federate %s" % f
    if topics is None:
        mail()["Subscriptions"].pop(f, None)
        return "%s is subscribed to every topic" % f
    bad = [t for t in topics if t not in TOPICS]
    if bad:
        return "Rejected: no topic %s (topics: %s)" % (", ".join(bad), ", ".join(TOPICS))
    mail()["Subscriptions"][f] = [t for t in TOPICS if t in set(topics)]
    return "%s is subscribed to %s" % (f, ", ".join(mail()["Subscriptions"][f]) or "nothing")


def sender_order(day, feds=None):
    """the federates in day `day`'s order of senders: drawn afresh each day from the game's seed, with a random stream of
    its own (the business cycle's and the draft's numbers are untouched)"""
    m = 2147483647
    s = max(1, 69621 * int(S.config.get("RandomSeed", 1)) % m) * pow(16807, ORDER_NUMBERS_PER_DAY * int(day) % (m - 1), m) % m
    s = max(1, s)
    ids = list(federates() if feds is None else feds)
    for i in range(len(ids) - 1, 0, -1):
        s = 16807 * s % m
        j = s * (i + 1) // m
        ids[i], ids[j] = ids[j], ids[i]
    return ids


# ---------- posting and delivery ----------

def _plain_q(v):
    try:
        json.dumps(v, allow_nan=False)
    except (TypeError, ValueError):
        return False
    return True


def _envelope(sender, kind, body, to, topic, sent, effective, reply_to, case):
    m = mail()
    n = m["Counts"].get(sender, 0) + 1
    m["Counts"][sender] = n
    msg = {"Id": "%s-%06d" % (sender, n), "Sender": sender, "Kind": kind, "Sent": int(sent), "Effective": int(effective)}
    if to is not None:
        msg["To"] = to
    else:
        msg["Topic"] = topic
    if reply_to:
        msg["ReplyTo"] = reply_to
    if case:
        msg["Case"] = case
    msg["Body"] = body
    m["Pending"].append(msg)
    return msg["Id"]


def post(sender, kind, body, to=None, topic=None, effective=None, reply_to=None, case=None):
    """federate `sender` posts a message today: addressed (to) or published (topic). Gives the message's Id, or a text
    starting "Rejected:". The Post Office sets the day sent; the message takes effect the next day at the earliest."""
    feds = federates()
    if sender not in feds:
        return "Rejected: no federate %s" % sender
    if (to is None) == (topic is None):
        return "Rejected: a message has one address (to) or one topic, not both and not neither"
    if to is not None and to not in feds:
        return "Rejected: no federate %s to address" % to
    if topic is not None and topic not in TOPICS:
        return "Rejected: no topic %s (topics: %s)" % (topic, ", ".join(TOPICS))
    if kind not in KINDS:
        return "Rejected: no kind of message %s (kinds: %s)" % (kind, ", ".join(KINDS))
    if not isinstance(body, dict) or not _plain_q(body):
        return "Rejected: the body is plain data (numbers, dates, names, and lists) under named fields"
    today = U.current_day()
    eff = today + 1 if effective is None else effective
    if not isinstance(eff, int) or eff < today + 1:
        return "Rejected: a message posted today takes effect tomorrow at the earliest (the next-day rule)"
    if reply_to is not None and not any(x["Id"] == reply_to for x in mail()["Log"]):
        return "Rejected: no delivered message %s to reply to" % reply_to
    return _envelope(sender, kind, body, to, topic, today, eff, reply_to, case)


def deliver(day):
    """the start of day `day`: every message due is put in the boxes before any federate decides, in the order of the
    messages themselves; gives how many were delivered"""
    m = mail()
    due = [x for x in m["Pending"] if x["Effective"] <= day]
    if not due:
        return 0
    m["Pending"] = [x for x in m["Pending"] if x["Effective"] > day]
    feds = federates()
    orders = {}

    def key(x):
        o = orders.get(x["Sent"])
        if o is None:
            o = orders[x["Sent"]] = {f: i for i, f in enumerate(sender_order(x["Sent"], feds))}
        return (x["Sent"], o.get(x["Sender"], len(o)), int(x["Id"].rsplit("-", 1)[1]))
    due.sort(key=key)
    subs = {f: set(subscriptions(f)) for f in feds}
    for x in due:
        i = len(m["Log"])
        m["Log"].append(x)
        if "To" in x:
            m["Boxes"].setdefault(x["To"], []).append(i)
        else:
            for f in feds:
                if f != x["Sender"] and x["Topic"] in subs[f]:
                    m["Boxes"].setdefault(f, []).append(i)
    return len(due)


def box(f, unread_only=False, mark=False):
    """federate f's box, oldest first: the messages addressed to it and the published ones it is subscribed to. A
    federate reads only its own box. mark: what is given counts as read from now on"""
    m = mail()
    idx = m["Boxes"].get(f, [])
    k = m["Read"].get(f, 0) if unread_only else 0
    out = [m["Log"][i] for i in idx[k:]]
    if mark:
        m["Read"][f] = len(idx)
    return out


def message(mid):
    for x in mail()["Log"]:
        if x["Id"] == mid:
            return x
    return None


# ---------- the monthly publishing and the books ----------

def _read_parts():
    """history and the ledger for the months not yet published. While the C++ engine holds the game they are read as a
    page reads them (a copy for this game day), so nothing has to be handed back to the engine"""
    was = getattr(PAGE_READ, "on", False)
    PAGE_READ.on = True
    try:
        return S.history, S.ledger
    finally:
        PAGE_READ.on = was


def _last_day(ym):
    return U.days_from_civil([ym[0], ym[1], U.days_in_month(ym[0], ym[1])])


def _calendar_body(year):
    from . import data as D
    out = {"Year": year, "PriceLevel": D.price_level(year), "NotCalculated": []}
    for name, has, value in (("FuelPrice", D.fuel_history_q, D.fuel_price), ("AirlinePay", D.labor_history_q, D.labor_level)):
        if has():
            out[name] = value(year)
        else:
            out[name] = None
            out["NotCalculated"].append("%s: this game does not follow its history" % name)
    # stage F1: the rates of the last full year, which is the latest anyone can know when the year begins (percent per year)
    from . import rates as RT
    out["InterestRates"] = RT.published(year - 1)
    out["InterestRatesYear"] = year - 1
    for k, v in out["InterestRates"].items():
        if v is None:
            out["NotCalculated"].append("InterestRates %s: %s" % (k, RT.rate(k, year - 1)[1].replace("not calculated: ", "")))
    return out


def _fee_table_body(year):
    from . import data as D
    air = SEAMS.airports()
    codes = [c for c in D.airport_codes() if D.airport_open_q(c, year)]
    return {"Year": year, "Airports": air.name,
            "DepartureFee": {t: air.departure_fee(t, year) for t in D.available_types(year)},
            "Access": {c: air.access_price(c, year) for c in codes},
            "Slots": {c: air.slots(c) for c in codes},
            "AccessDelayMonths": air.access_delay_months([year, 1, 1]),
            "Words": air.words}


def _bank_terms_body(year):
    b = SEAMS.bank()
    return {"Year": year, "Bank": b.name, "InterestOnCash": b.interest_rate(None, 0.0), "CreditLimit": b.credit_limit(None),
            "GraceMonths": b.grace_months(), "RightsShare": b.rights_share(), "Words": b.words}


def _publish_year(year, sent):
    _envelope(WORLD, "Calendar", _calendar_body(year), None, "Calendar", sent, sent + 1, None, None)
    _envelope(AIRPORTS, "FeeTable", _fee_table_body(year), None, "FeeTable", sent, sent + 1, None, None)
    _envelope(BANK, "BankTerms", _bank_terms_body(year), None, "BankTerms", sent, sent + 1, None, None)


def _publish_month(mi, rows, entries, start_cash):
    """month mi's mail: the notices of its ledger entries, every federate's accounts, and the books' row"""
    m = mail()
    ym = U.month_from_index(mi)
    sent = _last_day(ym)
    items = {}             # airline -> category -> amount
    for e in entries:
        p, cat = e["Player"], e["Category"]
        d = items.setdefault(p, {})
        d[cat] = d.get(cat, 0.0) + e["Amount"]
        if cat in NOTICE_WHAT:
            what = NOTICE_WHAT[cat][0 if e["Amount"] <= 0 else 1]
            _envelope(NOTICE_SENDER[cat], "Notice", {"What": what, "Federate": p, "Amount": abs(e["Amount"]),
                                                     "Day": e["Day"], "Detail": e["Detail"]},
                      None, "Notices", e["Day"], e["Day"] + 1, None, None)
    change = {x: 0.0 for x in OTHERS}
    unexplained = {}
    for h in rows:
        p = h["Player"]
        _envelope(p, "Accounts", {"Federate": p, "Month": list(ym), "Revenue": h["Revenue"], "Cost": h["Cost"],
                                  "Profit": h["Profit"], "Cash": h["Cash"], "Debt": 0.0, "NetWorth": h["NetWorth"],
                                  "Fleet": h["Fleet"], "Routes": h["Routes"], "Airports": h["Airports"]},
                  None, "Accounts", sent, sent + 1, None, None)
        mine = items.get(p, {})
        start = start_cash.get(p)
        moved = h["Profit"] + sum(mine.values())
        change[p] = moved
        change[WORLD] -= h["Profit"]
        for cat, amt in mine.items():
            change[COUNTERPARTY.get(cat, WORLD)] -= amt
        if start is not None and abs(h["Cash"] - start - moved) > BOOKS_TOLERANCE:
            unexplained[p] = h["Cash"] - start - moved
    for x in OTHERS:
        m["Balances"][x] = m["Balances"].get(x, 0.0) + change[x]
    notes = {WORLD: "ticket revenue paid to the airlines less flying costs, new aircraft, tax, and all else paid by them; "
                    "classic departure costs are among the flying costs",
             AIRPORTS: "the price of classic landing rights, less refunds",
             BANK: "aircraft bought back and sold used, and the auctions of slots"}
    for x in OTHERS:
        _envelope(x, "Accounts", {"Federate": x, "Month": list(ym), "Received": max(change[x], 0.0), "Paid": abs(min(change[x], 0.0)),
                                  "Net": change[x], "Balance": m["Balances"][x], "Holds": notes[x]},
                  None, "Accounts", sent, sent + 1, None, None)
    row = {"Month": mi, "Date": list(ym), "Change": change, "Unexplained": unexplained, "Balanced": not unexplained,
           "Sum": sum(change.values())}
    m["Books"].append(row)
    del m["Books"][:-BOOKS_KEPT]
    if unexplained:
        _envelope(WORLD, "Notice", {"What": "BooksDoNotBalance", "Month": list(ym),
                                    "Unexplained": {p: round(v, 2) for p, v in unexplained.items()}},
                  None, "Notices", sent, sent + 1, None, None)
    # an airline that left the game (bankrupt or closed): told once, with the month in which the Post Office saw it gone
    for p in U.player_ids():
        pl = S.players[p]
        if pl.get("Bankrupt") and p not in m["Gone"]:
            m["Gone"].append(p)
            closed = pl.get("Closed")
            _envelope(BANK, "Notice", {"What": "AirlineGone", "Federate": p, "How": "closed" if closed else "bankrupt",
                                       "Day": U.days_from_civil(closed) if closed else None,
                                       "NotCalculated": [] if closed else ["Day: the classic rules do not record the day of a "
                                                                           "bankruptcy; it was seen gone by the end of this month"]},
                      None, "Notices", sent, sent + 1, None, None)
    return row


def publish_due(date):
    """brings the mail up to date for the game date: every finished month not yet published (accounts, notices, the books)
    and every year begun (calendar, fee table, bank terms), then delivers what is due. Gives the number of messages
    delivered. Reads the game's records only, so it gives the same mail whenever it is called."""
    m = mail()
    hist, ledger = _read_parts()
    done = m["Published"]["Month"]
    by_month = {}
    for h in reversed(hist):
        if h["Month"] <= done:
            break
        by_month.setdefault(h["Month"], []).append(h)
    start_year = S.config["StartDate"][0]
    year0 = max(m["Published"]["Year"] + 1, start_year)
    if by_month:
        first = min(by_month)
        entries = {}
        for e in reversed(ledger):
            mi = U.month_index(e["Date"])
            if mi < first:
                break
            entries.setdefault(mi, []).append(e)
        start = {}
        if first == 1:
            start = {p: U.start_cash(p) for p in U.player_ids()}
        else:
            for h in reversed(hist):
                if h["Month"] == first - 1:
                    start[h["Player"]] = h["Cash"]
                elif h["Month"] < first - 1:
                    break
        for mi in sorted(by_month):
            rows = list(reversed(by_month[mi]))
            ym = U.month_from_index(mi)
            for y in range(year0, ym[0] + 1):
                # a year's calendar is sent on the day before the year (or the game) begins
                _publish_year(y, U.days_from_civil(S.config["StartDate"] if y == start_year else [y, 1, 1]) - 1)
                m["Published"]["Year"] = y
            year0 = max(year0, ym[0] + 1)
            _publish_month(mi, rows, list(reversed(entries.get(mi, []))), start)
            start = {h["Player"]: h["Cash"] for h in rows}
            m["Published"]["Month"] = mi
    for y in range(year0, date[0] + 1):
        _publish_year(y, U.days_from_civil(S.config["StartDate"] if y == start_year else [y, 1, 1]) - 1)
        m["Published"]["Year"] = y
    return deliver(U.days_from_civil(date))


def _today():
    """the game's date, without taking the clock back from the C++ engine when it holds the game"""
    if S.engine_fetch is not None and not S.holds("clock"):
        from . import cppengine as ENG
        d = ENG.date()
        if d is not None:
            return list(d)
    return list(S.clock["Date"])


def after_step():
    """after each step of the clock: when a month has turned, the mail is brought up to date. With the Post Office off
    this only reads the switch."""
    if not ON[0]:
        return 0
    d = _today()
    key = (d[0], d[1])
    n = 0
    if _SEEN["key"] != key:
        _SEEN["key"] = key
        n = publish_due(d)
    # stage F1: while a business case is open, the federate step (offers lapse, computer-run airlines answer, agreed
    # trades are carried out)
    from . import cases as CS
    with CS.held():
        if CS.busy_q():
            n += CS.step(U.days_from_civil(d))
    return n


def limit_days(limit):
    """stage F1: the days the clock may play in one step while a business case is open: up to the next day on which the
    federation has something to do (an answer due from a computer-run airline, a due date passing, a transfer day), so
    that a step of several days never plays past it. With the Post Office off, or no case open, the limit as given"""
    if not ON[0]:
        return limit
    from . import cases as CS
    with CS.held():
        if not CS.busy_q():
            return limit
        if not limit:
            return limit
        today = U.days_from_civil(_today())
        nb = CS.next_business(today)
        # the analysis of the deals is done beside the clock (dealworker.py): some days before a day whose step values
        # something (cases.lead) the clock stops, and the game as it is then goes to the helper program, which works
        # while those days are played
        from . import dealworker as DW
        if DW.wanted_q():
            k = CS.lead()
            for v in CS.valuing_days(today):
                if v - k == today:
                    DW.submit(v)             # the helper has k days of the clock for this day's figures
                elif v - k > today:
                    nb = min(nb, v - k - today)
        return max(1, min(limit, nb))


# ---------- what the Mail page shows ----------

def books_problems():
    """the months whose books do not balance, as texts"""
    out = []
    for r in mail()["Books"]:
        for p, v in r["Unexplained"].items():
            out.append("%s: %s's cash changed by %s more than its flying and its recorded payments explain" % (
                U.date_string(r["Date"]), U.player_name(p), U.fmt_money(v)))
    return out


def summary():
    m = mail()
    return {"on": ON[0], "messages": len(m["Log"]), "waiting": len(m["Pending"]),
            "months_checked": len(m["Books"]), "months_unbalanced": sum(1 for r in m["Books"] if not r["Balanced"]),
            "balances": dict(m["Balances"]), "published_to": m["Published"]["Month"]}
