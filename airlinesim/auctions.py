"""auctions.py -- selling landing slots (spec 3-e) and bankruptcy (spec 3-m) (Auctions.wl).

An auction runs for Config "Auction" -> "DurationDays" days, or until every eligible player
has bid or passed. The bank always bids BankBidFraction (one half) of the price originally
paid. The highest bid above the bank's wins; ties go to the earlier bid. If nobody beats the
bank, the seller receives the bank's bid and the slot becomes free for purchase.
"""
from .state import S
from .util import (cfg, current_day, current_date, civil_from_days, add_months, date_string, next_id, log_message,
                   adjust_cash, fmt_money, player_ids, player_name, active_player_q, days_from_civil, days_in_month)
from . import data as D
from . import seams as SEAMS
from . import actions as A
from . import regional as RG


def auctions_on_q():
    """build 104a (to-do 512, Richard 5 Dec 2026: computers and humans face the same game): Auction "On" false (a new
    Classic game) means no auctions at all: a failed airline's landing slots are simply free again, and no slot is sold"""
    return S.config.get("Auction", {}).get("On", True) is not False


def free_slots_of_failed(p, rights):
    """the landing slots of a bankrupt or closed airline: to auction, or (auctions off) free again at once"""
    if auctions_on_q():
        for r in rights:
            open_auction("BANK", r["Airport"], r["Price"])
    elif rights:
        log_message("ALL", "%s's landing slots are free again: %s." % (
            player_name(p), ", ".join(sorted(r["Airport"] for r in rights))))


def open_auction(seller, code, original_price):
    aid = next_id("Auction", "AU")
    S.auctions[aid] = {"Id": aid, "Airport": code, "Seller": seller, "OriginalPrice": float(original_price),
                       "BankBid": SEAMS.bank().auction_bid(original_price),
                       "Opened": current_day(), "Closes": current_day() + cfg("Auction", "DurationDays"),
                       "Bids": [], "Passed": [], "Status": "Open"}
    log_message("ALL", "Auction %s: a landing slot at %s (seller: %s). The bank bids %s. Closes %s." % (
        aid, D.airport_label(code), player_name(seller), fmt_money(S.auctions[aid]["BankBid"]),
        date_string(civil_from_days(S.auctions[aid]["Closes"]))))
    return aid


def add_auctions(new):
    """build 50, the weekly split: auctions an airline opened in its own process (a slot it sold)"""
    S.auctions.update(new)


def eligible_bidders(aid):
    a = S.auctions[aid]
    # build 54 (to-do 128): in a Regional game only the airlines whose territory holds the airport (or a shared port) bid
    return [p for p in player_ids() if active_player_q(p) and p != a["Seller"] and not A.rights_held_q(p, a["Airport"])
            and RG.allowed_q(p, a["Airport"])]


def responded_q(aid, p):
    a = S.auctions[aid]
    return p in a["Passed"] or any(b[0] == p for b in a["Bids"])


def open_auctions():
    return [a for a in S.auctions.values() if a["Status"] == "Open"]


def do_sell_slot(p, code):
    r = A.rights_record(p, code)
    if not auctions_on_q():
        log_message(p, "No slot sold at " + code + ": this game has no auctions.")
    elif r is None:
        log_message(p, "No slot at " + code + " to sell.")
    elif any(code in rt["Airports"] for rt in A.routes_of(p)):
        log_message(p, "Slot at " + code + " not sold: routes still use it.")
    else:
        A.remove_rights(r["Id"])
        open_auction(p, code, r["Price"])


def do_bid(p, aid, amount):
    """bids are [player, amount, sequence]; a new bid replaces the player's earlier one"""
    if aid in S.auctions and S.auctions[aid]["Status"] == "Open" and p in eligible_bidders(aid):
        a = S.auctions[aid]
        a["Bids"] = [b for b in a["Bids"] if b[0] != p] + [[p, float(amount), S.counters["Queue"]]]
        a["Passed"] = [x for x in a["Passed"] if x != p]
        log_message(p, "%s bid %s in auction %s." % (player_name(p), fmt_money(amount), aid))


def do_pass(p, aid):
    if aid in S.auctions and S.auctions[aid]["Status"] == "Open":
        a = S.auctions[aid]
        if p not in a["Passed"]:
            a["Passed"] = a["Passed"] + [p]
        a["Bids"] = [b for b in a["Bids"] if b[0] != p]


def process_auctions():
    for a in open_auctions():
        if current_day() + 1 >= a["Closes"] or all(responded_q(a["Id"], q) for q in eligible_bidders(a["Id"])):
            resolve_auction(a["Id"])


def resolve_auction(aid):
    a = S.auctions[aid]
    date = list(current_date())
    bids = sorted(a["Bids"], key=lambda b: (-b[1], b[2]))
    winner = None
    for b in bids:
        if winner is None and b[1] > a["BankBid"] and b[0] in eligible_bidders(aid) and S.players[b[0]]["Cash"] >= b[1]:
            winner = b
    a["Status"] = "Closed"
    if winner is None:
        if active_player_q(a["Seller"]):
            adjust_cash(a["Seller"], a["BankBid"], "SlotSale", "Bank bought slot at " + a["Airport"])
        log_message("ALL", "Auction %s closed: no bid beat the bank, the slot at %s is free again%s." % (
            aid, a["Airport"],
            (" and " + player_name(a["Seller"]) + " receives " + fmt_money(a["BankBid"])) if active_player_q(a["Seller"]) else ""))
    else:
        adjust_cash(winner[0], -winner[1], "SlotPurchase", "Won auction " + aid + " at " + a["Airport"])
        if active_player_q(a["Seller"]):
            adjust_cash(a["Seller"], winner[1], "SlotSale", "Sold slot at " + a["Airport"] + " in " + aid)
        if cfg("Auction", "ImmediateTransfer") is True:
            eff = date
        else:
            eff = add_months(date, D.rights_delay_months(date)) + [1]
        A.grant_rights(winner[0], a["Airport"], winner[1], date, eff)
        log_message("ALL", "Auction %s: %s wins the slot at %s for %s; usable from %s." % (
            aid, player_name(winner[0]), D.airport_label(a["Airport"]), fmt_money(winner[1]), date_string(eff)))
    # closed auctions are kept for the record but no longer occupy a slot
    return aid


# ---------- bankruptcy (spec 3-m) ----------
def grace_months():
    """months an airline may stay below zero, as the bank seam answers (seams.py)"""
    return SEAMS.bank().grace_months()


def red_deadline(day):
    """the day by whose end cash must be back above zero, GraceMonths calendar months after `day` (build 34)"""
    d = civil_from_days(day)
    ym = add_months(d[:2], grace_months())
    return days_from_civil([ym[0], ym[1], min(d[2], days_in_month(ym[0], ym[1]))])


def check_bankruptcies():
    """build 34: an airline whose cash is below zero at the end of a day is warned and has GraceMonths (3) to get back
    above zero; still below zero at the end of the last day, it is bankrupt. Back above zero at the end of any day
    ends the spell, and a later spell gets the full time again. While below zero it can order no aircraft and buy no
    landing rights (both need the cash). Computers follow the same rule."""
    day = current_day()
    for p in player_ids():
        if not active_player_q(p):
            continue
        pl = S.players[p]
        if pl["Cash"] >= 0:
            if "RedDeadline" in pl:
                del pl["RedDeadline"]
                pl.pop("RedSince", None)
                log_message(p, "%s is back above zero (cash %s); the bankruptcy warning is over." % (player_name(p), fmt_money(pl["Cash"])))
            continue
        if grace_months() <= 0:
            declare_bankrupt(p)
            continue
        if "RedDeadline" not in pl:
            pl["RedSince"] = day
            pl["RedDeadline"] = red_deadline(day)
            log_message("ALL", "WARNING: %s's cash is below zero (%s). It is bankrupt only if cash stays below zero until the end "
                        "of %s; if %s is back above zero at the end of any day, the warning is over with no penalty. "
                        "Until then it can order no aircraft and buy no landing rights." % (
                            player_name(p), fmt_money(pl["Cash"]), date_string(civil_from_days(pl["RedDeadline"])), player_name(p)))
        elif day >= pl["RedDeadline"]:
            declare_bankrupt(p)


# ---------- build 89 (to-do 473): closing an airline that has stopped ----------
def close_idle_on_q():
    """CloseIdle "On" (new games; a game saved before build 89 has no key and plays as before; the Game page switch)"""
    c = S.config.get("CloseIdle") if isinstance(S.config, dict) else None
    return isinstance(c, dict) and c.get("On") is True


def close_idle_months():
    try:
        return max(1, int((S.config.get("CloseIdle") or {}).get("Months", 12)))
    except (TypeError, ValueError):
        return 12


def set_close_idle(on):
    c = dict(S.config.get("CloseIdle") or {"Months": 12})
    c["On"] = bool(on)
    S.config["CloseIdle"] = c
    n = close_idle_months()
    return ("Close stopped airlines: %s." % (
        "on: a computer airline with no aircraft for %d months, none on order and no growth in net worth over them is "
        "closed (its landing rights %s); a player is told" % (n, "go to auction" if auctions_on_q() else "are free again") if on else
        "off: an airline with no aircraft stays in the game"))


def stopped_q(p, mi):
    """airline p had no aircraft at the end of each of the last CloseIdle months (to the end of month mi - 1), has none
    and none on order now, and its net worth at the end of month mi - 1 is no higher than at the end of the month before
    those months"""
    if A.aircraft_of(p) or A.orders_of(p) or A.queued_actions(p, "BuyAircraft") or A.queued_actions(p, "BuyUsed"):
        return False
    n = close_idle_months()
    rows = {h["Month"]: h for h in S.history if h["Player"] == p and mi - 1 - n <= h["Month"] <= mi - 1}
    if any(m not in rows for m in range(mi - 1 - n, mi)):
        return False
    if any(rows[m].get("Fleet", 0) for m in range(mi - n, mi)):
        return False
    return rows[mi - 1]["NetWorth"] <= rows[mi - 1 - n]["NetWorth"] + 0.5


def check_stopped_airlines(mi):
    """the 1st of month mi: a computer airline that has stopped (stopped_q) is closed; a player is told once a year"""
    if not close_idle_on_q():
        return
    n = close_idle_months()
    for p in player_ids():
        if not active_player_q(p) or not stopped_q(p, mi):
            continue
        pl = S.players[p]
        if pl["Type"] == "Computer":
            close_airline(p, n)
        elif mi - pl.get("StoppedTold", -10 ** 6) >= 12:
            pl["StoppedTold"] = mi
            log_message(p, "%s has had no aircraft for %d months and its net worth has not grown: buy an aircraft (Fleet "
                        "page: new, or used from the bank) to start flying again." % (player_name(p), n))


def close_airline(p, n):
    """build 89 (to-do 473): the airline leaves the game: its cash is paid out to its owners, its routes and queued actions
    end, and its landing slots go to auction, as for a bankrupt airline"""
    rights = A.rights_of(p)
    pl = S.players[p]
    cash = pl["Cash"]
    pl["Bankrupt"] = True           # out of the game, as a bankrupt airline
    pl["Closed"] = list(current_date())
    A.clear_selection(p)
    A.drop_fleet_of(p, "closed")
    A.drop_routes_of(p)
    A.drop_queued_of(p)
    for a in open_auctions():
        a["Bids"] = [b for b in a["Bids"] if b[0] != p]
    A.drop_rights_of(p)
    if cash > 0:
        adjust_cash(p, -cash, "PaidOut", "Cash paid out to its owners when the airline closed")
    log_message("ALL", "%s is CLOSED: it has had no aircraft for %d months and its net worth has not grown. Its owners "
                "take its cash (%s) and its landing slots %s." % (player_name(p), n, fmt_money(max(0.0, cash)),
                                                 "go to auction" if auctions_on_q() else "are free again"))
    free_slots_of_failed(p, rights)


def in_the_red_q(p):
    return p in S.players and "RedDeadline" in S.players[p]


def declare_bankrupt(p):
    rights = A.rights_of(p)
    S.players[p]["Bankrupt"] = True
    A.clear_selection(p)
    A.drop_fleet_of(p, "seized (bankruptcy)")
    A.drop_routes_of(p)
    A.drop_queued_of(p)
    for a in open_auctions():
        a["Bids"] = [b for b in a["Bids"] if b[0] != p]
    A.drop_rights_of(p)
    log_message("ALL", "%s is BANKRUPT (cash %s). Its aircraft revert to the bank and its landing slots %s." % (
        player_name(p), fmt_money(S.players[p]["Cash"]), "go to auction" if auctions_on_q() else "are free again"))
    free_slots_of_failed(p, rights)
