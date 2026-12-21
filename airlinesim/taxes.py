"""build 53 (to-do 4, Richard): depreciation and income tax.

With Taxes.On (data/config.json; on for new games, off in games saved before build 53, a switch on the Game page):
- each aircraft loses what was paid for it in equal monthly parts over its type's useful life (UsefulLife in
  data/aircraft.json: DC-3 30 years, DC-4, DC-6, Viscount and Electra 20, the jets 25). Depreciation moves no cash: it
  is booked on the aircraft's ownership row of the month (stats entry 18), and the sale value follows the same life;
- income tax is worked out at the end of every month on the month's taxable income: operating profit, less
  depreciation, less landing rights and slots bought (expensed in the month they are bought), less cabin refits, plus
  slots sold and the gain (or loss) on aircraft sold over their book value. A loss is carried forward against later
  profits, without limit. The rate is the US federal corporate top rate of the year (Taxes.IncomeTaxRates). The tax is
  owed at once (net worth counts it) and paid in cash on the 15th of January, April, July and October (build 62; the 1st until build 61).
Operating profit everywhere else (reports, the policy's profit_12_months, ...) stays what it was: revenue less the
costs paid in cash.
"""
from .state import S
from . import data as D
from .util import (adjust_cash, log_message, month_index, current_month_index, current_date, player_ids, active_player_q,
                   player_name, fmt_money, date_string, month_from_index, add_stat, pad_stat)
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

RATES = [[1946, 0.38], [1950, 0.42], [1951, 0.5075], [1952, 0.52], [1964, 0.5], [1965, 0.48], [1968, 0.528], [1970, 0.492],
         [1971, 0.48], [1979, 0.46], [1987, 0.4], [1988, 0.34], [1993, 0.35], [2018, 0.21]]
# ledger categories that count in taxable income as they move cash (rights and slots expensed when bought, Richard)
TAXED_ITEMS = ("LandingRights", "SlotPurchase", "SlotSale", "Refit", "MarketStudy")    # build 57: market studies (R7b)
DEP = 18           # stats entry: depreciation (on the aircraft's FIXED row)


def settings():
    t = S.config.get("Taxes")
    return t if isinstance(t, dict) else {"On": False, "IncomeTaxRates": RATES}


def on_q():
    return bool(settings().get("On"))


def set_on(on):
    t = dict(settings())
    t["On"] = bool(on)
    t.setdefault("IncomeTaxRates", RATES)
    S.config["Taxes"] = t
    return "Taxes and depreciation: %s." % ("on: from this month aircraft depreciate and income tax is owed every month, "
                                            "paid each quarter" if on else "off")


def rate(yr):
    r = 0.0
    for y, x in settings().get("IncomeTaxRates") or RATES:
        if yr >= y:
            r = x
    return r


def record(p):
    return S.players[p].setdefault("Tax", {"Loss": 0.0, "Owed": 0.0, "Gains": 0.0, "Months": {}})


def paid(a):
    """what the airline paid for the aircraft (orders since build 53 keep it; else the type's price in the year it came;
    build 89, to-do 472: a used aircraft, what it paid the bank)"""
    if a.get("UsedPrice") is not None:
        return float(a["UsedPrice"])
    return float(a.get("Paid") or D.aircraft_price(a["Type"], a["Purchased"][0]))


def life_months(typ):
    return 12 * D.useful_life(typ)


def _span(a):
    """(the month the airline's write-off starts, its months): from delivery over the type's life; a used aircraft
    (build 89) from the month after it was bought (its first 1st) over the life it has left (at least one month)"""
    if a.get("UsedSince"):
        m0 = month_index(a["UsedSince"]) + 1
        return m0, max(1, month_index(a["Purchased"]) + life_months(a["Type"]) - m0)
    return month_index(a["Purchased"]), life_months(a["Type"])


def month_depreciation(a, mi):
    """the part of the price written off in month mi: equal parts from the month the aircraft came, over its life"""
    m0, n = _span(a)
    k = mi - m0
    return round(paid(a) / n, 2) if 0 <= k < n else 0.0


def book_value(a, mi=None):
    """price paid less the depreciation through month mi (this month's included: it is booked on the 1st)"""
    mi = current_month_index() if mi is None else mi
    m0, n = _span(a)
    k = mi - m0 + 1
    return round(paid(a) * max(0.0, min(1.0, 1.0 - k / float(n))), 2)


def note_sale(a, proceeds):
    """an aircraft sold: its gain over book value (a loss below it) counts in this month's taxable income"""
    if on_q():
        t = record(a["Owner"])
        t["Gains"] = round(t.get("Gains", 0.0) + proceeds - book_value(a), 2)


def depreciate(mi, a):
    """the month's depreciation of aircraft a, booked with its ownership cost (no cash moves)"""
    if not on_q():
        return
    d = month_depreciation(a, mi)
    if d:
        v = [0.0] * (DEP + 1)
        v[DEP] = d
        add_stat(mi, a["Owner"], "FIXED", a["Id"], "-", "-", v)


def month_depreciation_total(p, mi):
    return pad_stat(S.stats.get(str(mi), {}).get(p + "|*|*|*|*", []))[DEP] if str(mi) in S.stats else 0.0


def month_end(m):
    """at the start of month m + 1: each active airline's income tax for month m, owed at once"""
    if not on_q():
        return
    from .reports import month_totals
    yr = month_from_index(m)[0]
    items = {}
    for x in reversed(S.ledger):
        mi = month_index(x["Date"])
        if mi < m:
            break
        if mi == m and x["Category"] in TAXED_ITEMS:
            items.setdefault(x["Player"], {}).setdefault(x["Category"], 0.0)
            items[x["Player"]][x["Category"]] += x["Amount"]
    for p in player_ids():
        if not active_player_q(p):
            continue
        t = record(p)
        op = month_totals(p, m)["Profit"]
        dep = month_depreciation_total(p, m)
        it = items.get(p, {})
        gains = t.get("Gains", 0.0)
        income = round(op - dep + sum(it.values()) + gains, 2)
        used = 0.0
        if income < 0:
            t["Loss"] = round(t.get("Loss", 0.0) - income, 2)
            base = 0.0
        else:
            used = min(t.get("Loss", 0.0), income)
            t["Loss"] = round(t.get("Loss", 0.0) - used, 2)
            base = income - used
        r = rate(yr)
        tax = round(r * base, 2)
        t["Owed"] = round(t.get("Owed", 0.0) + tax, 2)
        t["Gains"] = 0.0
        t["Months"][str(m)] = {"Operating": round(op, 2), "Depreciation": round(dep, 2),
                               "Rights": round(it.get("LandingRights", 0.0) + it.get("SlotPurchase", 0.0) + it.get("SlotSale", 0.0), 2),
                               "Refits": round(it.get("Refit", 0.0), 2),
                               "Studies": round(it.get("MarketStudy", 0.0), 2), "Gains": round(gains, 2), "Income": income,
                               "LossUsed": round(used, 2), "LossCarried": t["Loss"], "Rate": r, "Tax": tax}


def quarter_payment():
    """on the 15th of January, April, July and October (build 62, to-do 194; the 1st until build 61): the tax owed for the
    quarter just ended is paid"""
    d = current_date()
    if d[1] not in (1, 4, 7, 10) or d[2] != 15:
        return
    for p in player_ids():
        t = S.players[p].get("Tax")
        if not t or not active_player_q(p) or t.get("Owed", 0.0) <= 0:
            continue
        owed = t["Owed"]
        short = S.players[p]["Cash"] < owed
        adjust_cash(p, -owed, "IncomeTax", "Income tax for the quarter to " + date_string(month_from_index(month_index(d) - 1)))
        t["Owed"] = 0.0
        log_message(p, "%s paid %s income tax for the three months to %s." % (
            player_name(p), fmt_money(owed), date_string(month_from_index(month_index(d) - 1))))
        # build 55 (to-do 144, Richard): a payment the cash does not cover bounces; the IRS charges a share of the payment
        # (today 2% of a payment of $1,250 or more); no bank fee (a flat few dollars, left out)
        pen = round(float(settings().get("BouncePenalty", 0.02)) * owed, 2)
        if short and pen > 0 and owed >= float(settings().get("BounceMinimum", 1250)):
            adjust_cash(p, -pen, "TaxPenalty", "Bounced tax payment: %s of %s" % (
                "{:g}%".format(100 * float(settings().get("BouncePenalty", 0.02))), fmt_money(owed)))
            log_message(p, "The tax payment of %s bounced (cash did not cover it): penalty %s. Keep the tax owed in your "
                           "reserve (Policy page, Reserve) to avoid it." % (fmt_money(owed), fmt_money(pen)))


def next_payment_date(d=None):
    """build 62 (to-do 193): the next tax day (the 15th of January, April, July or October) on or after date d (today)"""
    d = list(d or current_date())
    y, m = d[0], d[1]
    while True:
        if m in (1, 4, 7, 10) and (m != d[1] or y != d[0] or d[2] <= 15):
            return [y, m, 15]
        m += 1
        if m > 12:
            y, m = y + 1, 1


def accrued(p):
    """build 55 (to-do 143, Richard): the income tax on this month's income so far (the month is taxed only at its end, so
    without this the policy could spend the month's tax money): operating profit to date, less the depreciation of the
    days gone (last month's rate), plus this month's taxed ledger items and sale gains, less losses carried forward"""
    if not on_q():
        return 0.0
    t = S.players.get(p, {}).get("Tax")
    if not t or not active_player_q(p):
        return 0.0
    from .reports import month_totals
    from .util import days_in_month
    d = current_date()
    m = month_index(d)
    frac = (d[2] - 1) / float(days_in_month(d[0], d[1]))
    income = month_totals(p, m)["Profit"] - month_depreciation_total(p, m - 1) * frac + t.get("Gains", 0.0)
    for x in reversed(S.ledger):
        if month_index(x["Date"]) < m:
            break
        if x["Player"] == p and x["Category"] in TAXED_ITEMS:
            income += x["Amount"]
    base = max(0.0, income - t.get("Loss", 0.0))
    return round(rate(d[0]) * base, 2)


# build 54 (to-do 138, Richard): the US rules for a net operating loss, by the year the loss is made: [from year, years
# carried back, years carried forward (None: without limit)]. Revenue Act of 1942; 1950; Internal Revenue Code of 1954;
# 1958; Tax Reform Act of 1976; 1981; Taxpayer Relief Act of 1997 (losses from 1998); Tax Cuts and Jobs Act of 2017
# (losses from 2018: none back, forward without limit; its 80% limit is left out)
CARRY = [[1942, 2, 2], [1950, 1, 5], [1954, 2, 5], [1958, 3, 5], [1976, 3, 7], [1981, 3, 15], [1998, 2, 20], [2018, 0, None]]


def carry_years(yr):
    """(years back, years forward or None) for a loss made in year yr"""
    out = CARRY[0][1:]
    for y, back, fwd in settings().get("LossCarry") or CARRY:
        if yr >= y:
            out = [back, fwd]
    return out[0], out[1]


def annual_return():
    """build 54 (to-do 138, Richard): with the quarter's payment, each airline's return for the year before, on 15 April
    since build 62 (to-do 194; 1 April until build 61): the year's taxable income
    (the months' own, summed) less losses carried in from earlier years (oldest first, while they last), at the year's
    rate; less the monthly estimates already paid. A losing year is carried back first (the earliest year first, as far
    back as the rules of its year allow), each year's tax refunded at that year's rate; what is left is carried forward,
    for as many years as the rules allow. The difference is paid or refunded at once"""
    if not on_q():
        return
    d = current_date()
    if d[1] != 4 or d[2] != 15:
        return
    yr = d[0] - 1
    for p in player_ids():
        if not active_player_q(p):
            continue
        t = S.players[p].get("Tax")
        if not t:
            continue
        months = {int(k): v for k, v in t.get("Months", {}).items() if month_from_index(int(k))[0] == yr}
        years = t.setdefault("Years", {})
        if not months or str(yr) in years:
            continue
        inc = round(sum(v["Income"] for v in months.values()), 2)
        est = round(sum(v["Tax"] for v in months.values()), 2)
        nols = [x for x in t.setdefault("NOL", []) if x.get("Expires") is None or x["Expires"] >= yr]
        expired = round(sum(x["Amount"] for x in t["NOL"] if x not in nols), 2)
        used, refund, back_rows = 0.0, 0.0, []
        r = rate(yr)
        if inc >= 0:
            for x in sorted(nols, key=lambda x: x["Year"]):
                u = min(x["Amount"], inc - used)
                x["Amount"] = round(x["Amount"] - u, 2)
                used += u
            nols = [x for x in nols if x["Amount"] > 0.005]
            taxable = round(inc - used, 2)
        else:
            taxable = 0.0
            loss = -inc
            back, fwd = carry_years(yr)
            for y in range(yr - back, yr):
                rec = years.get(str(y))
                if not rec or loss <= 0:
                    continue
                room = rec["Taxable"] - rec.get("Absorbed", 0.0)
                a = min(loss, room)
                if a > 0:
                    rec["Absorbed"] = round(rec.get("Absorbed", 0.0) + a, 2)
                    refund += a * rec["Rate"]
                    back_rows.append([y, round(a, 2), round(a * rec["Rate"], 2)])
                    loss -= a
            if loss > 0.005:
                nols.append({"Year": yr, "Amount": round(loss, 2), "Expires": yr + fwd if fwd is not None else None})
        tax = round(r * taxable, 2)
        refund = round(refund, 2)
        due = round(tax - est - refund, 2)
        t["NOL"] = nols
        t["Loss"] = round(sum(x["Amount"] for x in nols), 2)       # the monthly estimates use what is carried forward
        years[str(yr)] = {"Income": inc, "LossUsed": round(used, 2), "Taxable": taxable, "Rate": r, "Tax": tax,
                          "Estimates": est, "CarriedBack": back_rows, "Refund": refund, "Due": due, "LossCarried": t["Loss"],
                          "Expired": expired, "Settled": month_index(d)}
        if abs(due) >= 0.005:
            adjust_cash(p, -due, "IncomeTax", "Income tax return for %d: %s" % (yr, "paid" if due > 0 else "refunded"))
        log_message(p, "%s: income tax return for %d: taxable income %s, tax %s at %g%%, estimates paid %s%s; %s." % (
            player_name(p), yr, fmt_money(taxable), fmt_money(tax), round(100 * r, 2), fmt_money(est),
            (", loss carried back %s" % "; ".join("to %d: %s refunded" % (y, fmt_money(f)) for y, a, f in back_rows)) if back_rows else "",
            ("paid %s more" % fmt_money(due)) if due > 0.005 else ("%s refunded" % fmt_money(-due)) if due < -0.005 else "nothing more due"))


def return_line(p, m):
    """the year's return settled in month m, if any (the statement shows it)"""
    t = S.players.get(p, {}).get("Tax") or {}
    for y, rec in (t.get("Years") or {}).items():
        if rec.get("Settled") == m:
            return dict(rec, Year=int(y))
    return None


def owed(p):
    t = S.players.get(p, {}).get("Tax")
    return t.get("Owed", 0.0) if t else 0.0


def month_line(p, m):
    t = S.players.get(p, {}).get("Tax")
    return (t or {}).get("Months", {}).get(str(m))
