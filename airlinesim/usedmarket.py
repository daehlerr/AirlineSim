"""usedmarket.py -- used aircraft (build 89, to-do 472; Richard 27 Nov 2026: an airline with no aircraft that cannot
afford a new one should be able to buy a used aircraft that other airlines sold).

An aircraft an airline sells (by hand, by its policy, or seized when it goes bankrupt) goes to the bank, which offers it
for sale for UsedAircraft "Months" (12) at the price the bank paid for it. It keeps its age (the date it was first
delivered), its layout and its price when new. Any airline may buy it: the price is paid at the end of the day and the
aircraft waits idle at the buyer's home base the next morning. An aircraft worth nothing when sold (at the end of its
useful life) is scrapped, not offered. An offer not taken in time is scrapped.

Owns S.economy["UsedAircraft"]: {aircraft id: {"Id", "Type", "Split", "Seats", "Purchased", "Paid", "Price", "Seller",
"Listed" (date), "Until" (the month index from which it is no longer offered)}}.

The rule is on when S.config["UsedAircraft"]["On"] is True (new games; a game saved before build 89 has no key and plays
as before; the Game page turns it on or off).
"""
from .state import S
from .util import (current_date, current_month_index, month_from_index, date_string, fmt_money, player_name, log_message,
                   whole_years_between)
from . import data as D

DEFAULT_MONTHS = 12


def on_q():
    c = S.config.get("UsedAircraft") if isinstance(S.config, dict) else None
    return isinstance(c, dict) and c.get("On") is True


def months():
    try:
        return max(1, int((S.config.get("UsedAircraft") or {}).get("Months", DEFAULT_MONTHS)))
    except (TypeError, ValueError):
        return DEFAULT_MONTHS


def set_on(on):
    """the Game page switch"""
    c = dict(S.config.get("UsedAircraft") or {"Months": DEFAULT_MONTHS})
    c["On"] = bool(on)
    S.config["UsedAircraft"] = c
    return ("Used aircraft: %s." % (
        "on: an aircraft an airline sells is offered by the bank for %d months at the price it paid, on the Fleet page" % months()
        if on else "off: an aircraft an airline sells goes to the bank and leaves the game"))


def offers():
    """the offers, cheapest first: [{"Id", "Type", "Split", "Seats", "Purchased", "Paid", "Price", "Seller", "Listed", "Until"}]"""
    return sorted((S.economy.get("UsedAircraft") or {}).values(), key=lambda x: (x["Price"], x["Id"]))


def offer(uid):
    return (S.economy.get("UsedAircraft") or {}).get(uid)


def age_years(x):
    """whole years since it was first delivered"""
    return whole_years_between(x["Purchased"], current_date())


def list_sold(a, price, how="sold"):
    """aircraft record a, sold to the bank for price: offered for sale (when the rule is on and it is worth anything)"""
    if not on_q() or price <= 0:
        return False
    S.economy.setdefault("UsedAircraft", {})[a["Id"]] = {
        "Id": a["Id"], "Type": a["Type"], "Split": list(a["Split"]), "Seats": list(a["Seats"]),
        "Purchased": list(a["Purchased"]), "Paid": float(a.get("Paid") or D.aircraft_price(a["Type"], a["Purchased"][0])),
        "Price": float(price), "Seller": a["Owner"], "How": how, "Listed": list(current_date()),
        "Until": current_month_index() + months()}
    return True


def expire(mi):
    """the 1st of month mi: offers whose time is up are scrapped"""
    u = S.economy.get("UsedAircraft")
    if not u:
        return
    for uid in [k for k, x in u.items() if x["Until"] <= mi]:
        del u[uid]


def take(uid):
    """the offer, taken off the market (it was bought)"""
    return S.economy.get("UsedAircraft", {}).pop(uid, None)


def until_text(x):
    """the last month it is offered"""
    return date_string(month_from_index(x["Until"] - 1))


def age_text(x):
    n = age_years(x)
    return "under a year old" if n < 1 else "1 year old" if n == 1 else "%d years old" % n


def offer_text(x):
    return "%s %s, %s" % (x["Type"], x["Id"], age_text(x))


def seller_text(x):
    s = x.get("Seller")
    return player_name(s) if s in S.players else str(s or "-")


def cheapest_new(y=None):
    """the price of the cheapest type on sale new this year, or None"""
    y = y or current_date()[0]
    ps = [D.aircraft_price(t) for t in D.available_types(y)]
    return min(ps) if ps else None


def buyable(room):
    """the offers cash of room pays for, cheapest first"""
    return [x for x in offers() if x["Price"] <= room]


def note_bought(p, x, aid):
    log_message("ALL", "%s bought a used %s (%s, now %s, %s) from the bank for %s." % (
        player_name(p), x["Type"], x["Id"], aid, age_text(x), fmt_money(x["Price"])))
