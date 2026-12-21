"""The Deals page (federation stage F1), drawn from its facts (pages/deals.py)"""
from ..pages.deals import data_deals
from .. import util as U
from ..web import (esc, hidden, layout, select, table)
from .common import day

STATUS_WORDS = {"Offered": "offered", "Countered": "countered", "ForSale": "for sale by bids", "Accepted": "agreed; waiting for the transfer day",
                "Completed": "completed", "Rejected": "rejected", "Lapsed": "lapsed", "Withdrawn": "withdrawn"}


def _money(v):
    return "not calculated" if v is None else U.fmt_money(v)


def _valuation_html(v, names, title):
    if v is None:
        return ""
    who = names.get(v["airline"], v["airline"])
    head = "%s: %s as the %s of landing rights at %s" % (esc(title), esc(who), "holder" if v["role"] == "holder" else "buyer", esc(v["airport"]))
    rows = ['<tr><td>%s per month</td><td class="num">%s</td></tr>' % (
        "Given up" if v["role"] == "holder" else "Gained", _money(v["per_month"]))]
    if v.get("rate_percent") is not None:
        rows.append('<tr><td>Rate, and growth of the stream</td><td class="num">%.2f%% per year; %.1f%% per year</td></tr>' % (
            v["rate_percent"], 100 * (v.get("growth_per_year") or 0.0)))
    rows.append('<tr><td>Value over %s</td><td class="num">%s</td></tr>' % (
        ("%d years" % (v["months"] // 12)) if v.get("months") else "the horizon", _money(v["value"])))
    rows.append('<tr><td><b>Reserve</b>: %s</td><td class="num"><b>%s</b></td></tr>' % (
        "the least it would accept" if v["role"] == "holder" else "the most it would pay", _money(v["reserve"])))
    return ('<div class="card"><b>%s</b><table>%s</table><p class="muted">Assumptions: %s.</p><p class="muted">Left out '
            '(not calculated): %s.</p></div>' % (head, "".join(rows), esc("; ".join(v["assumptions"]) or "none"),
                                                 esc("; ".join(v["left_out"]) or "nothing")))


def _record_html(rec, title):
    """an airline's record of its estimates: the scaling its valuations use, and the months behind it"""
    if rec is None:
        return ""
    rows = [{"Month": m["month"], "Routes": m["routes"], "Estimated profit": U.fmt_money(m["estimated"]),
             "Earned": U.fmt_money(m["earned"])} for m in rec["months"]]
    return ('<details class="card"><summary><b>%s</b>: %s</summary><p class="muted">On the 1st of each month the projected profit '
            'of up to six of the airline\'s routes is noted, and a month later it is set against what those routes earned (routes '
            'flown all month with the same number of aircraft). A valuation is scaled by what was earned over what was estimated, '
            'over the last four months on record (one per quarter).</p>%s</details>' % (
                esc(title), esc(rec["words"]), table(rows) if rows else '<p class="muted">No month is on record yet.</p>'))


def _history_html(c, names):
    out = []
    for phase in ("Negotiation", "Consents", "Carrying out"):
        rows = []
        for h in c["history"]:
            if h["phase"] != phase:
                continue
            price = "" if h["price"] is None else U.fmt_money(h["price"])
            if h["change"] is not None:
                price += " (%s%s)" % ("+" if h["change"] > 0 else "−", U.fmt_money(abs(h["change"])))
            if h["action"] == "Transfer":
                price = "rights at %s%s" % (h["airport"] or "the airport",
                                            ("; routes ended: " + ", ".join(h["routes_ended"])) if h["routes_ended"] else "")
            rows.append({"Step": h["step"], "Date": day(h["date"]), "Action": h["action"],
                         "By": names.get(h["by"], h["by"] or ""), "To": names.get(h["to"], h["to"] or ""),
                         "Price": price, "Answer due": day(h["answer_due"]) if h["answer_due"] else "",
                         "Message": h["message"] or ""})
        if rows:
            out.append("<h4>%s</h4>%s" % (phase, table(rows)))
    return "".join(out)


def _case_html(c, facts):
    names = facts["names"]
    me = facts.get("airline")
    back = "/deals#" + c["id"]
    head = '<b>%s</b> &middot; %s &middot; <b>%s</b>' % (esc(c["id"]), esc(c["terms_words"]), esc(STATUS_WORDS[c["status"]]))
    lines = []
    if c["status"] in ("Offered", "Countered"):
        w = names.get(c["waiting_for"], c["waiting_for"])
        lines.append("Waiting for %s's answer, due by %s. Offers made: %d; counter-offers left: %d.%s" % (
            esc(w), day(c["answer_due"]), c["offers_made"], c["counter_offers_left"],
            (" Gap between the two latest offers: %s." % U.fmt_money(c["gap"])) if c["gap"] is not None else ""))
    if c["status"] == "ForSale":
        n = len(c["bids"] or [])
        if c["waiting_for"]:
            lines.append("Bids were due by %s. %s chooses a bid, or none, by %s." % (
                day(c["bids_due"]), esc(names.get(c["offeror"], c["offeror"])), day(c["answer_due"])))
        else:
            lines.append("Sealed bids are due by %s; the seller then chooses a bid, or none, by %s. A bid may be changed until "
                         "the due date." % (day(c["bids_due"]), day(c["answer_due"])))
        if c["bids"] is not None and (facts["game_admin"] or me == c["offeror"]):
            lines.append("Bids%s: %s." % ("" if facts["game_admin"] else " that have reached you", ", ".join(
                "%s %s (%s)" % (esc(names.get(b["airline"], b["airline"])), U.fmt_money(b["price"]), day(b["date"]))
                for b in sorted(c["bids"], key=lambda b: -b["price"])) or "none"))
        elif n:
            lines.append("Your bid: %s." % U.fmt_money(c["bids"][0]["price"]))
    if c["from_case"]:
        lines.append("Opened in answer to the offer in %s, which stands as a bid here." % esc(c["from_case"]))
    if c["to_sale"]:
        lines.append("The holder answered by opening a sale by bids, %s; the offer stands as a bid there." % esc(c["to_sale"]))
    if c["status"] == "Accepted":
        lines.append("The rights pass on %s: the payment is made, and each airline's routes through the airport it gives up "
                     "end that day." % day(c["transfer_day"]))
    if c["lapsed_because"]:
        lines.append("Lapsed because %s." % esc(c["lapsed_because"]))
    forms = []
    if c["can_answer"]:
        forms.append('<form method="post" action="/action" class="inline">%s%s%s<button title="agree to the terms now offered">Accept %s</button></form>' % (
            hidden("do", "deal_accept"), hidden("back", back), hidden("case", c["id"]),
            "the swap" if c["swap"] else U.fmt_money(c["price"])))
        if c["counter_offers_left"] > 0:
            forms.append('<form method="post" action="/action" class="inline">%s%s%s<input name="price" size="12" inputmode="numeric" '
                         'aria-label="your price in dollars" placeholder="your price"> <button>Counter-offer</button></form>' % (
                             hidden("do", "deal_counter"), hidden("back", back), hidden("case", c["id"])))
        forms.append('<form method="post" action="/action" class="inline">%s%s%s<button>Reject</button></form>' % (
            hidden("do", "deal_reject"), hidden("back", back), hidden("case", c["id"])))
    if c["can_open_sale"]:
        forms.append('<form method="post" action="/action" class="inline">%s%s%s%s<button title="answer by offering the rights to every '
                     'airline by sealed bids; this offer stands as a bid">Open a sale by bids</button></form>' % (
                         hidden("do", "deal_sale"), hidden("back", "/deals"), hidden("case", c["id"]), hidden("airport", c["airport"])))
    if c["can_bid"]:
        forms.append('<form method="post" action="/action" class="inline">%s%s%s<input name="price" size="12" inputmode="numeric" '
                     'aria-label="your sealed bid in dollars" placeholder="your bid"> <button>Send sealed bid</button></form>' % (
                         hidden("do", "deal_bid"), hidden("back", back), hidden("case", c["id"])))
    if c["can_award"]:
        for b in sorted(c["bids"] or [], key=lambda b: -b["price"]):
            forms.append('<form method="post" action="/action" class="inline">%s%s%s%s<button>Sell to %s for %s</button></form>' % (
                hidden("do", "deal_award"), hidden("back", back), hidden("case", c["id"]), hidden("bidder", b["airline"]),
                esc(names.get(b["airline"], b["airline"])), U.fmt_money(b["price"])))
    if c["can_close_sale"]:
        forms.append('<form method="post" action="/action" class="inline">%s%s%s<button>End the sale without selling</button></form>' % (
            hidden("do", "deal_withdraw"), hidden("back", back), hidden("case", c["id"])))
    if c["can_withdraw"]:
        forms.append('<form method="post" action="/action" class="inline">%s%s%s<button>Withdraw my offer</button></form>' % (
            hidden("do", "deal_withdraw"), hidden("back", back), hidden("case", c["id"])))
    if c["waiting_for"] == me and not c["can_answer"] and not c["sale"] and not facts["game_admin"]:
        lines.append("The offer reaches you tomorrow: a message takes effect the day after it is sent.")
    shown = c["case_shown"]
    cs = ""
    if shown:
        cs = ('<p><b>The case shown</b> by %s: what the deal is worth to %s by its estimate: %s per month, %s over the horizon. '
              '<span class="muted">Assumptions: %s. Left out: %s.</span></p>' % (
                  esc(names.get(shown["By"], shown["By"])), esc(names.get(shown["About"], shown["About"])), _money(shown["PerMonth"]),
                  _money(shown["Value"]), esc("; ".join(shown["Assumptions"]) or "none"), esc("; ".join(shown["LeftOut"]) or "nothing")))
    notes = []
    for n in c["notes"]:
        title = "Private notes of %s" % n["name"] if facts["game_admin"] else "Your private notes"
        body = _valuation_html(n["valuation"], names, title) if n["valuation"] else '<div class="card"><b>%s</b></div>' % esc(title)
        if n["swap_valuation"]:
            body += _valuation_html(n["swap_valuation"], names, "The airport in exchange")
        extra = []
        if n["reserve"] is not None or n["other_reserve_estimate"] is not None:
            extra.append("Its estimate of the other side's reserve: %s. Room as it sees it: %s. Worked out on %s." % (
                _money(n["other_reserve_estimate"]), _money(n["room"]), day(n["worked_out"]) if n["worked_out"] else "no day"))
        if n["decisions"]:
            extra.append("How it chose: <ul>%s</ul>" % "".join("<li>%s: %s</li>" % (day(d["day"]), esc(d["text"])) for d in n["decisions"]))
        notes.append(body + ("<p>%s</p>" % " ".join(extra) if extra else ""))
    return ('<details class="card" id="%s"%s><summary>%s</summary>%s<div class="row">%s</div>%s%s<p class="muted">Left out of this '
            'case: %s.</p>%s</details>' % (
                esc(c["id"]), " open" if c["status"] in ("Offered", "Countered", "ForSale", "Accepted") else "", head,
                "".join("<p>%s</p>" % x for x in lines), " ".join(forms), cs, _history_html(c, names),
                esc("; ".join(c["left_out"]) or "nothing"), "".join(notes)))


def _banker_report_html(r, names):
    g = r["gain"]
    rows = [{"Gain per month now": _money(g["per_month"]),
             "Added up over %d years" % r["years"]: _money(g["total"]),
             "Worth today": _money(g["value"])}]
    hs = []
    for h in r["holders"]:
        hs.append({"Holder": names.get(h["airline"], h["airline"]),
                   "Flies there": "%d route%s, %d aircraft" % (h["routes"], "" if h["routes"] == 1 else "s", h["aircraft"]),
                   "Least it is likely to accept": _money(h["asks"]) if h["can_sell"] else "cannot sell",
                   "Likely between": ("%s and %s" % (U.fmt_money(h["low"]), U.fmt_money(h["high"]))) if h["asks"] is not None else "",
                   "Would leave you": _money(h["left"]) if h["asks"] is not None else "",
                   "The banker's word": h["words"] or h["why"]})
    best = g["route"] and "Your best new route there would be %s with one %s. " % (esc(g["route"]), esc(g["type"])) or ""
    return ('<details class="card" open><summary><b>%s over %d years</b>, reported on %s for %s</summary>'
            '<p><b>(a) What you are likely to gain.</b> %sAdded up: each year\'s gain in the dollars of that year. Worth '
            'today: the same brought back to today at the interest rate, which is the figure to set against a price.</p>%s'
            '<p class="muted">Assumptions: %s.</p><p class="muted">Left out (not calculated): %s.</p>'
            '<p><b>(b) What each holder is likely to ask.</b> The banker\'s estimate of the least each would accept; it is off '
            'by about &plusmn;%.0f%% (one standard deviation), and <i>Likely between</i> is that much either way. Offer '
            'below it and expect a counter-offer or a rejection. <i>Would leave you</i> is your gain\'s worth today less that '
            'price.</p>%s</details>' % (
                esc(r["airport"]), r["years"], day(r["date"]), _money(r["cost"]), best, table(rows),
                esc("; ".join(g["assumptions"]) or "none"), esc("; ".join(g["left_out"]) or "nothing"), 100 * r["error"],
                table(hs) if hs else '<p class="muted">No airline holds rights there now.</p>'))


def _banker_html(bk, names):
    """Ask the Investment Banker: the form, and the reports kept"""
    if bk is None:
        return ""
    out = ['<div class="card" id="banker"><b>Ask the Investment Banker about an airport</b><p class="muted">For an airport where '
           'no slot is free: what you are likely to gain with landing rights there over the years you choose, and what each '
           'airline that holds rights there is likely to ask for them. A report costs %s. It sends nothing to anyone and '
           'starts no deal.</p>' % _money(bk["cost"])]
    if bk["airports"]:
        out.append('<form method="post" action="/action" class="row">%s%s%s over <input name="years" size="3" inputmode="numeric" '
                   'value="%d" aria-label="years to count, 1 to %d"> years <button title="costs %s; the report appears below">'
                   'Buy the report</button></form>' % (
                       hidden("do", "deal_banker"), hidden("back", "/deals#banker"), select("airport", [(c, c) for c in bk["airports"]]),
                       bk["years"], bk["most_years"], _money(bk["cost"])))
    else:
        out.append('<p class="muted">There is no such airport now: wherever other airlines hold rights and you hold none, a '
                   'slot is still free, and the airport sells it to you.</p>')
    out += [_banker_report_html(r, names) for r in bk["reports"]]
    out.append('</div>')
    return "".join(out)


def _limits_words(st):
    """the two settings that keep deals few and worth making, in words"""
    n, adv = int(st["DealsPerYear"]), max(0.0, float(st["Advantage"]))
    out = []
    if n > 0:
        out.append("An airline starts at most %s per calendar year (an offer, or a sale by bids opened of its own accord)." % (
            "one deal" if n == 1 else "%d deals" % n))
    if adv > 0:
        pc = ("%.1f" % (100 * adv)).rstrip("0").rstrip(".")
        out.append("An airline that answers by itself, or is advised by its policy, deals only for a significant advantage: "
                   "a buyer pays at most what leaves the rights worth %s%% more to it than they cost, and a holder accepts "
                   "at least %s%% more than the rights are worth to it; the reserves shown here already include this." % (pc, pc))
    return " ".join(out)


def page_deals(q):
    facts, _ = data_deals(q)
    st = facts["settings"]
    out = ['<h2>Deals</h2><p class="muted">Business cases between federates. At this stage the deals are in landing rights: an '
           'airline that holds rights at an airport passes them to another airline for a price, or in exchange for rights at '
           'another airport with a balance in cash (a swap). Either side may open the case. '
           'An offer reaches the other side the next day and must be answered within %d days, or it lapses; a case has at most '
           '%d counter-offers. A holder may instead offer its rights to every airline in a sale by sealed bids, also as its '
           'answer to a first offer, which then stands as a bid: bids are due in %d days, and the seller then chooses one, or '
           'none. When both agree, the rights pass on the 1st of the next month: the payment is made, the new holder can use '
           'the airport at once, and the old holder\'s routes through it end. Each side values the rights for itself (its '
           '<i>reserve</i>: the most a buyer would pay, the least a holder would accept) and never shows it. %s The policy order '
           'Trade_rights does all of this for an airline (the Policy page). The figures in this paragraph are settings of the game '
           '(Federation, on the Settings page).</p>' % (
               int(st["AnswerDays"]), int(st["CounterOffers"]), int(st["AnswerDays"]), _limits_words(st))]
    if not facts["game_loaded"]:
        out.append('<p class="muted">Cases are listed here once a game is loaded.</p>')
        return layout("deals", "Deals", "".join(out))
    if not facts["on"]:
        out.append('<div class="card"><b>The Post Office is off.</b> Deals travel as mail: switch the Post Office on on the '
                   '<a href="/mail">Mail</a> page first.</div>')
    out.append('<p>Deals are valued at %s. <span class="muted">Counted over %d years, in the dollars of each day; the future is forecast '
               'from the last %d years and never read.</span></p>' % (
                   esc(facts["rate_words"]) if facts["rate_percent"] is not None else esc(facts["rate_words"]), int(st["HorizonYears"]),
                   int(st["ForecastYears"])))
    names = facts["names"]
    tr = facts["tradable"]
    if facts["game_admin"]:
        out.append('<p class="muted">Game Admin: every case is listed, with both sides\' private notes. The Game Admin makes no offers.</p>')
    elif facts["on"]:
        od = facts.get("order")
        if od:
            out.append('<p>Your order Trade_rights is <b>%s</b>%s. <span class="muted">Change it on the <a href="/policy">Policy</a> '
                       'page.</span></p>' % (esc(od["mode"]), (": it searches every %d days, next on %s" % (od["every"], day(od["next_search"])))
                                             if od["next_search"] else ""))
        if int(st["DealsPerYear"]) > 0:
            k, most = facts.get("started_this_year", 0), int(st["DealsPerYear"])
            out.append('<p>%s</p>' % esc("You have started %d deal%s this year; the most is %d per year%s." % (
                k, "" if k == 1 else "s", most, ", so your next can be started in January" if k >= most else "")))
        out.append(_record_html(facts.get("record"), "Your record of your own estimates"))
        out.append(_banker_html(facts.get("banker"), names))
        v = facts["valued"]
        if tr["buy"]:
            opts = [("%s|%s" % (x["holder"], x["airport"]), "%s, held by %s" % (x["airport"], names[x["holder"]])) for x in tr["buy"]]
            cur = "%s|%s" % (v["other"], v["airport"]) if v and v["side"] == "buy" else None
            out.append('<div class="card" id="buy"><b>Offer to buy landing rights</b><form method="get" action="/deals#buy" class="row">'
                       '%s <button name="valueit" value="buy" title="your own valuation of these rights, shown below; nothing is sent">Value it</button>'
                       '</form>' % select("pick", opts, cur))
            if v and v["side"] == "buy":
                out.append(_valuation_html(v, names, "Your valuation"))
                out.append('<form method="post" action="/action" class="row">%s%s%s%s%s<input name="price" size="12" inputmode="numeric" '
                           'aria-label="the price you offer in dollars" placeholder="price"> <button>Send offer to %s</button></form>' % (
                               hidden("do", "deal_offer"), hidden("back", "/deals"), hidden("side", "buy"), hidden("with", v["other"]),
                               hidden("airport", v["airport"]), esc(names[v["other"]])))
                if v.get("swaps"):
                    out.append('<form method="post" action="/action" class="row">%s%s%s%s%s Or a swap: give your rights at %s and add '
                               '<input name="price" size="12" inputmode="numeric" aria-label="the cash you add in dollars; below zero: '
                               'the cash you ask; empty: none" placeholder="cash, or -cash"> <button title="the cash you add; a number '
                               'below zero is cash you ask of the other airline; empty: no cash">Send swap offer to %s</button></form>' % (
                                   hidden("do", "deal_offer"), hidden("back", "/deals"), hidden("side", "buy"), hidden("with", v["other"]),
                                   hidden("airport", v["airport"]), select("swap", [(y, y) for y in v["swaps"]]), esc(names[v["other"]])))
            out.append('</div>')
        if tr["sell"]:
            opts = [(x["airport"], x["airport"]) for x in tr["sell"]]
            cur = v["airport"] if v and v["side"] == "sell" else None
            out.append('<div class="card" id="sell"><b>Offer your landing rights for sale</b><form method="get" action="/deals#sell" class="row">'
                       '%s <button name="valueit" value="sell" title="your own valuation of these rights, shown below; nothing is sent">Value it</button>'
                       '</form>' % select("pick", opts, cur))
            if v and v["side"] == "sell":
                buyers = next(x["buyers"] for x in tr["sell"] if x["airport"] == v["airport"])
                out.append(_valuation_html(v, names, "Your valuation"))
                out.append('<form method="post" action="/action" class="row">%s%s%s%s to %s for <input name="price" size="12" '
                           'inputmode="numeric" aria-label="the price you ask in dollars" placeholder="price"> <button>Send offer</button></form>' % (
                               hidden("do", "deal_offer"), hidden("back", "/deals"), hidden("side", "sell"), hidden("airport", v["airport"]),
                               select("with", [(b, names[b]) for b in buyers])))
                out.append('<form method="post" action="/action" class="row">%s%s%s<button title="every airline that could buy is '
                           'told tomorrow; sealed bids are due in %d days; you then choose one, or none">Or open a sale by bids '
                           'for %s</button></form>' % (hidden("do", "deal_sale"), hidden("back", "/deals"),
                                                      hidden("airport", v["airport"]), int(st["AnswerDays"]), esc(v["airport"])))
            out.append('</div>')
        if not tr["buy"] and not tr["sell"]:
            out.append('<p class="muted">There are no landing rights you could offer to buy or to sell now.</p>')
    for p, rec in sorted((facts.get("records") or {}).items()):
        out.append(_record_html(rec, "%s's record of its own estimates" % names.get(p, p)))
    cases = facts["cases"]
    out.append('<h3 id="cases">Cases (%d)</h3>' % len(cases))
    if not cases:
        out.append('<p class="muted">No case yet.</p>')
    for c in cases:
        out.append(_case_html(c, facts))
    return layout("deals", "Deals", "".join(out))
