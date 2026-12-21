"""banker.py -- the Investment Banker's report on an airport (federation stage F1): an airline that wants landing
rights at an airport where no slot is free pays the banker to estimate the deals it could make there:

(a) what the airline is likely to gain with the rights over the next X years (X is the airline's to choose): the gain
    per month of the best new route it could fly there, extended by the forecast from the past (valuation.forecast,
    never the years to come), summed in the dollars of each day, and brought back to today at the valuing rate;
(b) for each airline that holds rights there, the least it is likely to accept. The banker works that out as the
    holder itself would (valuation.value_rights as the holder, with the advantage it asks), since a banker gets to see
    more of an airline than its competitors do; its figure is off by the report's error (Federation "BankerError", one
    standard deviation, as a market study's is). The holder's own reserve stays private: nobody is shown it.

The report costs Federation "BankerReportCost" in 1946 dollars (it grows with prices), more than a detailed market
study; the payment is ledger category MarketStudy, an expense for income tax. The error comes from its own random
numbers (the game's seed, the airline, the holder, the airport, and the month), so a report never changes the game's
own random numbers, and the same report bought twice in a month says the same thing. The reports are kept with the
game's mail (BankerReports), the last Federation "BankerKept" per airline. Until stage F5 the banker is this stand-in.
"""
import random
import zlib

from .state import S
from . import util as U
from . import data as D
from . import postoffice as PO
from . import valuation as VAL
from .xmath import xexp, xgauss, xpow, psum as sum

MOST_YEARS = 30


def cost(yr=None):
    """the price of a report today: BankerReportCost in 1946 dollars, grown with prices"""
    yr = yr or U.current_year()
    return float(round(float(VAL.par("BankerReportCost")) * D.price_level(yr)))


def error():
    return max(0.0, float(VAL.par("BankerError")))


def _noise(p, holder, code):
    """a factor around 1 with the report's error (log-normal, cut at 2.5 standard deviations), seeded by the game's
    seed, the airline, the holder, the airport, and the month"""
    key = "banker|%s|%s|%s|%s|%d" % (S.config.get("RandomSeed", 1), p, holder, code, U.current_month_index())
    rng = random.Random(zlib.crc32(key.encode("utf-8")))
    return xexp(error() * max(-2.5, min(2.5, xgauss(rng))))


def reports(p):
    """airline p's reports, the latest first"""
    return list(reversed((PO.mail().get("BankerReports") or {}).get(p) or []))


def airports(p):
    """the airports airline p could ask about: it holds no rights there, no slot is free for it, the airport is open,
    it may hold rights there, and another active airline holds rights or has its home base there"""
    from . import rights as RI
    from . import regional as RG
    if p not in S.players or not U.active_player_q(p):
        return []
    yr = U.current_year()
    held = set()
    for q in U.player_ids():
        if q != p and U.active_player_q(q):
            held.add(U.home_base(q))
            held.update(r["Airport"] for r in RI.rights_of(q))
    return sorted(c for c in held if c and D.airport_exists_q(c) and D.airport_open_q(c, yr) and not RI.rights_held_q(p, c)
                  and not RI.purchasable_q(p, c) and RG.allowed_q(p, c))


def problem(p, code, years):
    """why airline p cannot have a report on `code` over `years` years, in words, or "" """
    from . import cases as CS
    from . import rights as RI
    from . import regional as RG
    if not PO.on_q():
        return "the Post Office is off: deals travel as mail (switch it on on the Mail page)"
    if not CS.trade_on_q():
        return "deals in landing rights are switched off in this game (Federation Trade in its settings)"
    if p not in S.players or not U.active_player_q(p):
        return "%s is not an active airline" % (U.player_name(p) if p in S.players else str(p))
    if not D.airport_exists_q(code):
        return "there is no airport %s" % code
    if not isinstance(years, int) or not 1 <= years <= MOST_YEARS:
        return "the years are a whole number from 1 to %d" % MOST_YEARS
    if RI.rights_held_q(p, code):
        return "%s already holds landing rights at %s" % (U.player_name(p), code)
    if not D.airport_open_q(code, U.current_year()):
        return "%s opens only in %d" % (D.name_and_code(code), D.airport(code)["Opens"])
    if not RG.allowed_q(p, code):
        return "%s is outside %s's territory, and not a shared port" % (code, U.player_name(p))
    if RI.purchasable_q(p, code):
        return "a slot is still free at %s: the airport sells you landing rights for %s, and no deal is needed" % (
            code, U.fmt_money(D.landing_rights_price(code)))
    if code not in airports(p):
        return "no other airline holds landing rights at %s" % code
    return ""


def gain(p, code, years):
    """(a): what airline p is likely to gain with rights at `code` over `years` years: {"Route", "Type", "PerMonth",
    "Years", "Rate", "Growth", "Total", "Value", "Record", "Assumptions", "LeftOut"}. Total: the gains of the years
    added up in the dollars of each day; Value: the same brought back to today at the valuing rate. None where not
    calculated, with the reason in LeftOut"""
    st = VAL.buyer_stream(p, code)
    out = {"Route": st["Route"], "Type": st["Type"], "PerMonth": st["PerMonth"], "Years": years, "Rate": None, "Growth": None,
           "Total": None, "Value": None, "Record": None, "Assumptions": list(st["Assumptions"]), "LeftOut": list(st["LeftOut"])}
    if st["PerMonth"] is None:
        return out
    f = VAL.forecast(st["Pairs"])
    out["Growth"] = f["Growth"]
    out["Assumptions"].append(f["Words"])
    per = st["PerMonth"]
    tr = VAL.track_record(p)
    if tr["Factor"] is None:
        out["LeftOut"].append(tr["Words"])
    else:
        out["Record"] = tr["Factor"]
        per *= tr["Factor"]
        out["Assumptions"].append(tr["Words"])
    months = 12 * years
    out["Total"] = per * sum(xpow(1.0 + f["Growth"], m / 12.0) for m in range(1, months + 1))
    r, rwords = VAL.rate_now()
    out["Rate"] = r
    if r is None:
        out["LeftOut"].append("the worth today is " + rwords)
    else:
        out["Value"] = per * VAL.annuity(r, f["Growth"], months)
        out["Assumptions"].append("brought back to today at %s" % rwords)
    return out


def holders(p, code, worth):
    """(b): for each airline with rights at `code`: {"Airline", "CanSell", "Why", "Routes", "Aircraft", "Asks", "Low",
    "High", "Left", "Words"}. Asks: the banker's estimate of the least the holder is likely to accept (None where it
    cannot sell or the figure is not calculated); Low and High: one standard deviation either way; Left: what the deal
    would leave airline p at that price, worth (its gain brought back to today) less Asks"""
    from . import cases as CS
    from . import rights as RI
    e = error()
    out = []
    for q in U.player_ids():
        if q == p or not U.active_player_q(q):
            continue
        home = code == U.home_base(q)
        if not home and RI.rights_record(q, code) is None:
            continue
        row = {"Airline": q, "CanSell": False, "Why": "", "Routes": len(VAL._routes_through(q, code)),
               "Aircraft": sum(len(VAL._flown(r)) for r in VAL._routes_through(q, code)),
               "Asks": None, "Low": None, "High": None, "Left": None, "Words": ""}
        why = CS.trade_problem(p, q, code)
        if why:
            row["Why"] = why
            out.append(row)
            continue
        row["CanSell"] = True
        v = VAL.value_rights(q, code, "holder")
        if v["Reserve"] is None:
            row["Why"] = "the banker could not work out what the rights are worth to %s" % U.player_name(q)
            out.append(row)
            continue
        asks = float(round(v["Reserve"] * _noise(p, q, code)))
        row.update(Asks=asks, Low=float(round(asks * xexp(-e))), High=float(round(asks * xexp(e))))
        if worth is not None:
            row["Left"] = worth - asks
            if worth <= 0:
                row["Words"] = "the rights are projected to gain you nothing, so no price would pay"
            elif asks <= worth / (1.0 + VAL.advantage()):
                row["Words"] = "a deal at about that price would leave you a significant advantage"
            elif asks <= worth:
                row["Words"] = "a deal at about that price would leave you a gain, but less than the advantage an airline asks of a deal"
            else:
                row["Words"] = "at about that price the rights would cost you more than they are projected to gain you"
        out.append(row)
    return sorted(out, key=lambda r: (not r["CanSell"], r["Asks"] is None, r["Asks"] or 0.0, r["Airline"]))


def report(p, code, years=None):
    """airline p buys the banker's report on `code` over `years` years (the game's HorizonYears when None); gives the
    record kept, or a text starting "Rejected:" """
    from . import actions as AC
    code = (code or "").strip().upper()
    if years is None:
        years = VAL.horizon_months() // 12
    why = problem(p, code, years)
    if why:
        return AC.reject(why)
    price = cost()
    if S.players[p]["Cash"] < price:
        return AC.reject("the Investment Banker's report costs %s and %s has %s" % (
            U.fmt_money(price), U.player_name(p), U.fmt_money(S.players[p]["Cash"])))
    g = gain(p, code, years)
    rec = {"Date": list(U.current_date()), "Airport": code, "Years": years, "Cost": price, "Error": error(),
           "Gain": g, "Holders": holders(p, code, g["Value"]),
           "Advantage": VAL.advantage()}
    U.adjust_cash(p, -price, "MarketStudy", "Investment Banker's report on landing rights at %s" % code)
    kept = PO.mail().setdefault("BankerReports", {}).setdefault(p, [])
    kept.append(rec)
    del kept[:-VAL.par_int("BankerKept", 1)]
    U.log_message(p, "The Investment Banker's report on landing rights at %s is on the Deals page (%s)." % (code, U.fmt_money(price)))
    return rec
