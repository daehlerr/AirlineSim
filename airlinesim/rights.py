"""rights.py -- landing rights: holding, buying (the monthly draft), and selling a slot by auction.

Owns S.rights and S.locks["Selection"]. Split out of actions.py in build 38 (to-do 59).
"""
from .state import S
from .util import (cfg, current_day, current_date, current_year, current_month_index, days_from_civil, add_months,
                   date_string, next_id, log_message, adjust_cash, fmt_money, player_name, active_player_q, human_q,
                   home_base)
from . import data as D
from . import regional as RG
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


# =====================================================================
#  Landing rights (spec 3-e, 3-f, 3-g)
# =====================================================================

def rights_of(p):
    return [r for r in S.rights.values() if r["Player"] == p]


def rights_record(p, code):
    for r in S.rights.values():
        if r["Player"] == p and r["Airport"] == code:
            return r
    return None


def rights_held_q(p, code):
    """held = bought, whether or not the delay has passed yet"""
    return code == home_base(p) or rights_record(p, code) is not None


def rights_effective_q(p, code):
    if code == home_base(p):
        return True
    r = rights_record(p, code)
    return r is not None and days_from_civil(r["Effective"]) <= current_day()


def effective_airports(p):
    return [c for c in D.airport_codes() if rights_effective_q(p, c)]


def held_airports(p):
    return [c for c in D.airport_codes() if rights_held_q(p, c)]


def slots_used(code):
    """a slot is occupied by a rights record, an open auction of that slot, or a queued purchase (a pick waiting for
    today's draft holds no slot until its airline's turn)"""
    return (sum(1 for r in S.rights.values() if r["Airport"] == code)
            + sum(1 for a in S.auctions.values() if a["Airport"] == code and a["Status"] == "Open")
            + sum(1 for q in queued_for("BuyRights") if q["Args"]["Airport"] == code and not q["Args"].get("Draft")))


def holders_of(code):
    out = []
    for r in S.rights.values():
        if r["Airport"] == code and r["Player"] not in out:
            out.append(r["Player"])
    return out


def purchasable_q(p, code):
    # build 54 (to-do 128): in a Regional game only inside the airline's territory or at a shared port (more slots there)
    return (D.airport_exists_q(code) and code != home_base(p) and D.airport_open_q(code, current_year())
            and not rights_held_q(p, code) and slots_used(code) < RG.slots(code) and RG.allowed_q(p, code))


def available_airports(p):
    return [c for c in D.airport_codes() if purchasable_q(p, c)]


def bought_rights_this_month_q(p):
    # build 104 (manual 2-d): a second choice queued alone leaves the first-choice box open
    return S.players[p].get("BoughtThisMonth") is True or any(not q["Args"].get("Backup") for q in queued_actions(p, "BuyRights"))


# ---------- the monthly draft (to-do 14, build 29) ----------
# Landing rights are drafted at the start of the first day of each month (and of the game): the active airlines take
# turns in a new random order each month (ai.landing_rights_draft). At its turn a computer airline chooses and queues
# its purchase, and a purchase an airline queued before the day began (a human's pick, made while the game showed the
# 1st) takes its place in the queue, unless an airline earlier in the draft has taken the last slot: then it is
# dropped, and the human is told and may buy at another airport later in the month. Until the draft a human's pick
# holds no slot (Args "Draft"). The queue carries the purchases out at the end of the day, in draft order; purchases
# queued on other days are made at the end of their day, in the order they were queued.
# The order comes from the game's random seed and the month alone: a Park-Miller stream of its own (seeded with
# 48271 x RandomSeed), in which each month has its own block of DRAFT_NUMBERS_PER_MONTH numbers, shuffles the list of
# airlines (Fisher-Yates, in whole numbers) and the active ones keep that order. So both versions draw the same order,
# a replayed or reloaded game repeats it, and the game's other random numbers (the business cycle) are untouched.
DRAFT_NUMBERS_PER_MONTH = 64


def draft_day_q():
    """the landing-rights draft is held at the start of today: the first of a month, or the game's first day"""
    d = list(current_date())
    return d[2] == 1 or d == list(S.config["StartDate"])


def draft_order(mi=None):
    """the active airlines in the order of month mi's draft (default: this month)"""
    m = 2147483647
    mi = current_month_index() if mi is None else mi
    s = max(1, 48271 * int(S.config.get("RandomSeed", 1)) % m) * pow(16807, DRAFT_NUMBERS_PER_MONTH * max(0, mi), m) % m
    ids = list(S.players.keys())
    for i in range(len(ids) - 1, 0, -1):
        s = 16807 * s % m
        j = s * (i + 1) // m
        ids[i], ids[j] = ids[j], ids[i]
    return [p for p in ids if active_player_q(p)]


def draft_order_text(mi=None):
    return ", ".join(player_name(p) for p in draft_order(mi))


def begin_airport_selection(p):
    if not active_player_q(p):
        return reject("only an active airline can begin a selection")
    if bought_rights_this_month_q(p):
        return reject(player_name(p) + " has already bought landing rights this month: buy the next airport next month")
    lock = S.locks["Selection"]
    if lock is not None and lock != p:
        return reject(player_name(lock) + " is selecting an airport; please wait until they buy one or cancel")
    S.locks["Selection"] = p
    return "Selection started"


def end_airport_selection(p):
    if S.locks["Selection"] == p:
        S.locks["Selection"] = None
    return "Selection ended"


def usable_if_bought_today():
    """to-do 361 (naive-bot W and X, 14 Nov 2026): (the day landing rights bought today become usable, whether that is
    after the game's last day). A purchase is made at the end of today (on the 1st in the draft), with the delay of today's
    year (data.rights_delay_months)"""
    date = list(current_date())
    eff = add_months(date, D.rights_delay_months(date)) + [1]
    return eff, days_from_civil(eff) > days_from_civil(S.config["EndDate"])


def first_pick(p):
    """build 74r (to-do 370): the airport of the airline's pick queued for today's draft (not a second choice), or None"""
    for q in queued_actions(p, "BuyRights"):
        if q["Args"].get("Draft") and not q["Args"].get("Backup"):
            return q["Args"]["Airport"]
    return None


def second_pick(p):
    """build 74r (to-do 370): the airport of the airline's second choice queued for today's draft, or None"""
    for q in queued_actions(p, "BuyRights"):
        if q["Args"].get("Backup"):
            return q["Args"]["Airport"]
    return None


def second_choice_open_q(p):
    """build 74r (to-do 370, naive bots F2 and C2, 14 Nov 2026: airlines earlier in the draft took the airport a bot had
    queued, and it bought nothing that month): on the day of the draft a person's airline with a pick queued may queue one
    second choice, bought at its turn only if the pick is full by then"""
    # build 104 (Richard 4 Dec 2026, manual 2-d): the two boxes are on the page together, so a second choice may be
    # queued before or after the pick; with no pick at the draft it is bought as one
    return (draft_day_q() and human_q(p) and S.players[p].get("BoughtThisMonth") is not True
            and second_pick(p) is None)


def buy_second_choice(p, code):
    """build 74r (to-do 370): queue a second choice for today's draft (second_choice_open_q). Cash: it is bought only
    instead of the pick, so only what it costs above the pick must be free"""
    first = first_pick(p)
    if not active_player_q(p):
        return reject("player is not active")
    if not D.airport_exists_q(code):
        return reject("unknown airport " + str(code) + ": use a code from the Airports page, or Find an airport")
    if not second_choice_open_q(p):
        return reject("a second choice is queued only on the 1st of a month, before the draft (and only one)")
    if code == first:
        return reject(code + " is your pick already: choose another airport as the second choice")
    if not purchasable_q(p, code):
        return reject(code + " is not available: its slots are taken, you hold it already, or it has not opened yet "
                      "(see its row on the Airports page)")
    if "RedDeadline" in S.players[p]:
        return reject("no landing rights while cash is below zero: bring cash back above zero first")
    extra = max(0.0, D.landing_rights_price(code) - (D.landing_rights_price(first) if first else 0.0))
    if extra > 0 and short_of_cash(p, extra):
        return short_of_cash(p, extra)
    queue_action(p, "BuyRights", {"Airport": code, "Draft": True, "Backup": True})
    if first is None:
        return ("Queued as your second choice: landing rights at %s for about %s, bought at your turn in today's draft only "
                "if your first choice is full by then (with no first choice, it is bought as one; order: %s)" % (
                    D.airport_label(code), fmt_money(D.landing_rights_price(code)), draft_order_text()))
    return ("Queued as your second choice: landing rights at %s for about %s, bought at your turn in today's draft only if "
            "an airline before you takes the last slot at %s (order: %s)" % (
                D.airport_label(code), fmt_money(D.landing_rights_price(code)), first, draft_order_text()))


def buy_landing_rights(p, code, second=False):
    if second:
        return buy_second_choice(p, code)
    price = D.landing_rights_price(code) if D.airport_exists_q(code) else 0
    lock = S.locks["Selection"]
    if not active_player_q(p):
        res = reject("player is not active")
    elif not D.airport_exists_q(code):
        res = reject("unknown airport " + str(code) + ": use a code from the Airports page, or Find an airport")
    elif bought_rights_this_month_q(p):
        res = reject("landing rights may be bought only once per month: buy the next airport next month")
    elif lock is not None and lock != p:
        res = reject(player_name(lock) + " is selecting an airport; please wait until they buy one or cancel")
    elif code == second_pick(p):
        res = reject(code + " is your second choice already: choose another airport as the first choice")
    elif not purchasable_q(p, code):
        res = reject(code + " is not available: its slots are taken, you hold it already, or it has not opened yet "
                     "(see its row on the Airports page)")
    elif "RedDeadline" in S.players[p]:
        res = reject("no landing rights while cash is below zero: bring cash back above zero first (sell an aircraft, "
                     "or wait for revenue)")
    elif short_of_cash(p, price):
        res = short_of_cash(p, price)
    else:
        # a human's purchase queued on the day of the draft is that airline's pick: it is placed at its turn
        pick = draft_day_q() and human_q(p)
        queue_action(p, "BuyRights", {"Airport": code, "Draft": True} if pick else {"Airport": code})
        res = "Queued: landing rights at " + D.airport_label(code) + " for about " + fmt_money(price)
        if pick:
            res += "; bought at your turn in today's draft (order: " + draft_order_text() + ")"
        eff, late = usable_if_bought_today()
        if late:
            # to-do 361
            res += ("; note: they become usable on %s, after this game ends on %s, so no route can use them (cancel it on "
                    "the Fleet page's queue if you did not mean to)" % (date_string(eff), date_string(S.config["EndDate"])))
    end_airport_selection(p)
    return res


def note_rights_lost(p, code, why):
    """to-do 277 (13 Nov 2026, naive-bot tests): a queued landing-rights purchase that was not made is logged and also kept
    for the alert on every page (web.py), until the player presses OK: three of seven bot games lost a purchase in the draft
    and never knew, since the log is only on Utilities, Messages"""
    log_message(p, "Landing rights at " + code + " not bought: " + why + ".")
    count_rights_lost(p)
    lost = S.players[p].setdefault("RightsLost", [])
    lost.append({"Airport": code, "Date": list(current_date()), "Why": why})
    del lost[:-10]


def rights_lost_count(p):
    """build 74r: how many purchases the airline has lost so far (the clock's stop checks compare it, since the alert's
    list now also shrinks by itself, expire_rights_lost)"""
    pl = S.players[p]
    return pl.get("RightsLostN", len(pl.get("RightsLost", [])))


def count_rights_lost(p):
    S.players[p]["RightsLostN"] = rights_lost_count(p) + 1


def expire_rights_lost():
    """build 74r (naive-bot tests, 14 Nov 2026): the alert about landing rights not bought clears itself at the next
    month's draft (the messages stay on Utilities, Messages); before, it stayed until OK was pressed"""
    today = days_from_civil(list(current_date()))
    for pl in S.players.values():
        if pl.get("RightsLost"):
            pl["RightsLost"] = [x for x in pl["RightsLost"] if days_from_civil(x["Date"]) >= today]
            if not pl["RightsLost"]:
                del pl["RightsLost"]


def dismiss_rights_lost(p):
    """to-do 277: the player has seen the alert"""
    S.players[p].pop("RightsLost", None)
    return "OK: the alert about landing rights not bought is gone (the messages stay on Utilities, Messages)."


def do_buy_rights(p, code):
    price = D.landing_rights_price(code)
    date = list(current_date())
    if not active_player_q(p):
        return
    if S.players[p].get("BoughtThisMonth") is True:
        note_rights_lost(p, code, "already bought this month")
    elif rights_held_q(p, code):
        note_rights_lost(p, code, "already held")
    # the queued entry itself has already been removed from the queue at this point
    elif slots_used(code) >= RG.slots(code):
        note_rights_lost(p, code, "no slot left")
    elif not RG.allowed_q(p, code):
        note_rights_lost(p, code, "outside your territory (%s), and not a shared port" % RG.territory_of(p))
    elif S.players[p]["Cash"] < price:
        note_rights_lost(p, code, "not enough cash")
    else:
        delay = D.rights_delay_months(date)
        eff = add_months(date, delay) + [1]
        grant_rights(p, code, price, date, eff)
        S.players[p]["BoughtThisMonth"] = True
        adjust_cash(p, -price, "LandingRights", "Bought rights at " + code)
        log_message(p, "%s bought landing rights at %s for %s; usable from %s (%d-month delay)." % (
            player_name(p), D.airport_label(code), fmt_money(price), date_string(eff), delay))


def fit_slots(since):
    """build 50, the weekly split: airlines that buy landing rights in their own processes in the same week may together
    take more slots than an airport has. Purchases made before day `since` stay; of the newer ones the first bought
    (same day: airline order) keep a slot, the others are undone and refunded, and their airline is told."""
    by = {}
    for r in S.rights.values():
        by.setdefault(r["Airport"], []).append(r)
    for code in sorted(by):
        old = [r for r in by[code] if days_from_civil(r["Purchased"]) < since]
        new = sorted([r for r in by[code] if days_from_civil(r["Purchased"]) >= since],
                     key=lambda r: (days_from_civil(r["Purchased"]), r["Player"], r["Id"]))
        room = max(0, RG.slots(code) - len(old))
        for r in new[room:]:
            p = r["Player"]
            del S.rights[r["Id"]]
            S.players[p]["BoughtThisMonth"] = False
            adjust_cash(p, r["Price"], "LandingRights", "Refund: rights at " + code)
            log_message(p, "Landing rights at %s undone and %s refunded: other airlines bought the last slot the same "
                        "week." % (D.airport_label(code), fmt_money(r["Price"])))
            # to-do 277: and in the alert on every page
            count_rights_lost(p)
            lost = S.players[p].setdefault("RightsLost", [])
            lost.append({"Airport": code, "Date": list(current_date()), "Why": "undone and %s refunded: other airlines bought the "
                         "last slot the same week" % fmt_money(r["Price"])})
            del lost[:-10]


# =====================================================================
#  Selling a landing slot by auction (spec 3-e)
# =====================================================================

def sell_landing_slot(p, code):
    if not active_player_q(p):
        return reject("player is not active")
    if code == home_base(p):
        return reject("home-base rights cannot be sold")
    if rights_record(p, code) is None:
        return reject(player_name(p) + " holds no slot at " + str(code))
    if any(code in r["Airports"] for r in routes_of(p)):
        return reject("delete the routes that use " + code + " first")
    queue_action(p, "SellSlot", {"Airport": code})
    return "Queued: auction of your slot at " + code


def place_bid(p, aid, amount):
    from . import auctions as AU
    if aid not in S.auctions or S.auctions[aid]["Status"] != "Open":
        return reject("no open auction " + str(aid))
    if p not in AU.eligible_bidders(aid):
        return reject(player_name(p) + " cannot bid in auction " + aid)
    if amount <= S.auctions[aid]["BankBid"]:
        return reject("the bank already bids " + fmt_money(S.auctions[aid]["BankBid"]) + ": bid more than that")
    if short_of_cash(p, amount):
        return short_of_cash(p, amount)
    queue_action(p, "Bid", {"Auction": aid, "Amount": float(amount)})
    return "Queued: bid " + fmt_money(amount) + " in " + aid


def pass_auction(p, aid):
    if aid in S.auctions:
        queue_action(p, "Pass", {"Auction": aid})
        return "Queued: pass in " + aid
    return reject("no auction " + str(aid))


# ---------- doors for the other boxes (build 38, to-do 59): the only ways they change S.rights, the selection lock or
# the players' BoughtThisMonth ----------
def grant_rights(p, code, price, purchased, effective):
    """a new landing-rights record (a purchase, or a slot won at auction); gives its id"""
    rid = next_id("Rights", "LR")
    S.rights[rid] = {"Id": rid, "Player": p, "Airport": code, "Price": price, "Purchased": purchased, "Effective": effective}
    return rid


def remove_rights(rid):
    """a record leaves the game (its slot is put up for auction)"""
    S.rights.pop(rid, None)


def drop_rights_of(p):
    """a bankrupt airline loses all its landing rights"""
    S.rights = {k: v for k, v in S.rights.items() if v["Player"] != p}


def clear_selection(p=None):
    """free the airport-selection lock (only if p holds it, when p is given)"""
    if p is None or S.locks["Selection"] == p:
        S.locks["Selection"] = None


def new_month_rights():
    """1st of the month: every airline may buy landing rights again"""
    for pl in S.players.values():
        pl["BoughtThisMonth"] = False


# other boxes, imported last so the import cycle between them resolves (build 38)
from .actions import queue_action, queued_actions, queued_for, reject  # noqa: E402
from .fleet import short_of_cash  # noqa: E402
from .routes import routes_of  # noqa: E402
