"""valuation.py -- what a deal is worth to an airline: the quick level (federation stage F1).

One comparison: the airline's money over the coming years with the deal and without it. For landing rights at an
airport:

  the holder     gives up the projected profit per month of its routes through the airport, less what the aircraft
                 freed would earn elsewhere (the airline's average projected profit per aircraft on its other routes)
  the buyer      gains the projected profit per month of the best new route it could fly to the airport from one of
                 its six largest cities within reach, with a type it owns or has on order, less what that aircraft would earn elsewhere (the same average)

Both come from the route estimates the game already has (pricing.project_route, pricing.project_new_stops). An
estimate is a picture of one month, at this month's markets, fares and costs. The stream extends it over the horizon
by a forecast made only from the past: the average yearly growth of the cities' markets and of the price level over
the last five years (or the years the game has run, if fewer; none in its first year). Nothing here reads a year that
has not come. The stream is brought back to today at the interest rate of the last full year (rates.py), in the
dollars of each day on both sides, so nothing is added or taken off for inflation:

    V = sum over m = 1..H of  M (1 + g)^(m/12) / (1 + r/12)^m

Estimates err, so the value is scaled by the airline's own record: what its routes earned over what it had estimated
for them a month before, over the last twelve months on record (track_record; an airline without a record uses every
airline's; with none on record the estimate is used as it is, and LeftOut says so).

The value, scaled, is the party's reserve: the most a buyer would pay, the least a holder would accept (never below what the
bank would bid for the slot at auction, since the holder can always have that). Everything that was not calculated is
listed in words under "LeftOut".

A valuation reads the game and changes nothing (pricing's trial records are taken out again by pricing itself).
"""
from .state import S
from . import util as U
from . import data as D
from . import rates as RT
from . import seams as SEAMS
from .xmath import psum as sum      # the game's own adding up
from .xmath import xpow

# the settings of deal-making (config "Federation", docs/CONFIG.md; the Settings page shows and changes them) and the
# values a game saved without them plays with
DEFAULTS = {"AnswerDays": 10, "CounterOffers": 3, "BuyerOpens": 0.25, "HolderOpens": 0.75, "Concede": 0.5,
            "HorizonYears": 10, "AnalysisDays": 5,
            "DealsPerYear": 1,         # cases an airline may open of its own accord in a calendar year; 0: no limit
            "Advantage": 0.25,         # the gain an airline wants from a deal, as a share of the price
            "AircraftYardstick": True,  # a buyer that can still add aircraft pays no more than aircraft earning the same cost
            "ForecastYears": 5,        # years of the game's past a forecast of growth looks back over
            "RecordEvery": 3,          # the estimates are noted on the 1st of every so many months (3: January, April, July, October)
            "RecordMonths": 4,         # months on record (one per quarter, so a year's) that scale a new estimate
            "RecordRoutes": 6,         # routes per airline whose estimates are noted each time (spread evenly over its routes)
            "RecordLeast": 3,          # fewer months than this are no record
            "RecordKept": 36,          # months of an airline's estimates set against results that are kept
            "RecordLimit": 2.0,        # the most a record may scale an estimate up by
            "BuyerTries": 6,           # the buyer's largest cities within reach of the airport from which a new route is tried
            "BuyerShortlist": 3,
            "BankerReportCost": 25000,  # the Investment Banker's report on an airport, in 1946 dollars (banker.py)
            "BankerError": 0.1,        # its error on what a holder would accept: one standard deviation, as a share
            "BankerKept": 5}       # the buyer's best new routes by the quick estimate that get the full estimate
MEMO = [None]              # route estimates remembered while the federate step works (cases.step), else None
# the helper program (dealworker.py): the step's work is split into turns (a new turn begins whenever the step changes
# the game: routes wound down, a trade carried out); TURN counts them. PRE: the figures the helper sent for this step,
# {turn: {key: figure}}, or None. OUT: in the helper itself, the figures written down for sending. COUNT: [figures
# taken from PRE, figures worked out here] in this step. MISSED: the keys worked out here although the helper sent figures
TURN = [0]
PRE = [None]
OUT = [None]
COUNT = [0, 0]


def step_begin(pre=None):
    MEMO[0] = {}
    TURN[0] = 0
    PRE[0] = pre
    COUNT[0] = COUNT[1] = 0


def step_end():
    MEMO[0] = None
    PRE[0] = None


def new_turn():
    """the step changed the game: what was remembered no longer holds"""
    MEMO[0].clear()
    TURN[0] += 1


def _remembered(key, work):
    memo = MEMO[0]
    if memo is None:
        return work()
    if key not in memo:
        pre = PRE[0]
        # the helper's figure of the same turn; else its figure of the turn nearest before, else nearest after (its copy
        # of the game was some days old and may have taken its turns elsewhere)
        turn = None
        if pre is not None:
            have = [t for t in pre if key in pre[t]]
            if have:
                turn = TURN[0] if TURN[0] in have else max([t for t in have if t < TURN[0]] or [min(have)])
        if turn is not None:
            memo[key] = pre[turn][key]
            COUNT[0] += 1
        else:
            memo[key] = work()
            COUNT[1] += 1
        if OUT[0] is not None:
            OUT[0].setdefault(TURN[0], {})[key] = memo[key]
    return memo[key]


def fed_cfg(key, default):
    f = S.config.get("Federation") if isinstance(S.config, dict) else None
    v = (f or {}).get(key, default)
    return default if v is None else v


def par(key):
    """the deal-making setting `key` of this game (Federation in its settings), or the value a game without it plays with"""
    return fed_cfg(key, DEFAULTS[key])


def par_int(key, least=0):
    return max(least, int(par(key)))


def horizon_months():
    """rights are held for ever; ten years are counted, and nothing after (Federation "HorizonYears")"""
    return int(round(12 * float(par("HorizonYears"))))


def rate_now(date=None):
    """(percent per year or None, words): the rate a deal is valued at today: the Baa corporate yield of the last full
    year, which is the latest a party can know"""
    y = (date or U.current_date())[0] - 1
    return RT.rate(RT.VALUING, y)


def years_of_past(date=None):
    """whole years of the game's own past a forecast may use, at most the setting ForecastYears"""
    date = list(date or U.current_date())
    return max(0, min(par_int("ForecastYears"), int(U.year_fraction(date[:2]) - U.year_fraction(S.config["StartDate"][:2]))))


def forecast(pairs, date=None):
    """{"Years", "MarketGrowth", "PriceGrowth", "Growth", "Words"}: the yearly growth the stream is extended by, from the
    past only. pairs: the city pairs the routes serve. MarketGrowth: the average yearly growth of the pairs' markets
    (travellers per month, without the business cycle) over the last Years years; PriceGrowth: the same for the price
    level; Growth: the two together. In the game's first year there is no past: no growth is assumed, and Words says so"""
    from . import demand as DM
    date = list(date or U.current_date())
    n = years_of_past(date)
    if n < 1:
        return {"Years": 0, "MarketGrowth": None, "PriceGrowth": None, "Growth": 0.0,
                "Words": "no growth assumed: the game is in its first year, so there is no past to forecast from"}
    ym, then = date[:2], [date[0] - n, date[1]]
    now_sum = sum(sum(DM.compute_market(a, b, ym, plain=True)["A"]) for a, b in pairs)
    old_sum = sum(sum(DM.compute_market(a, b, then, plain=True)["A"]) for a, b in pairs)
    pg = xpow(D.price_level(date[0] - 1) / D.price_level(date[0] - 1 - n), 1.0 / n) - 1.0
    if not pairs or old_sum <= 0 or now_sum <= 0:
        return {"Years": n, "MarketGrowth": None, "PriceGrowth": pg, "Growth": pg,
                "Words": "the markets' growth is not calculated (no market to measure %d year%s ago); prices are taken to rise "
                         "%.1f%% per year, as over the last %d year%s" % (n, "" if n == 1 else "s", 100 * pg, n, "" if n == 1 else "s")}
    mg = xpow(now_sum / old_sum, 1.0 / n) - 1.0
    return {"Years": n, "MarketGrowth": mg, "PriceGrowth": pg, "Growth": (1.0 + mg) * (1.0 + pg) - 1.0,
            "Words": "the markets are taken to grow %.1f%% per year and prices to rise %.1f%% per year, as each did on average "
                     "over the last %d year%s" % (100 * mg, 100 * pg, n, "" if n == 1 else "s")}


def annuity(rate_percent, growth, months):
    """what one dollar per month, growing by `growth` per year, is worth today over `months` months at rate_percent per year"""
    r = rate_percent / 1200.0
    return sum(xpow(1.0 + growth, m / 12.0) / xpow(1.0 + r, m) for m in range(1, months + 1))


def _profit(rid):
    """the projected profit per month of route rid (pricing.project_route), remembered while the federate step works"""
    from . import pricing as PR
    return _remembered(("profit", rid), lambda: PR.project_route(rid)["Profit"])


def track_record(p):
    """{"Factor", "Months", "Estimated", "Earned", "Own", "Words"}: how airline p's route estimates have come true. On the
    1st of each quarter the federate step notes the projected profit of up to RecordRoutes routes an airline flies, and a month later
    sets what the routes earned against it (cases.month_turn). Factor: what was earned over what was estimated, over the
    last RecordMonths months, never below 0 or above RecordLimit; an airline with fewer than RecordLeast months on record uses
    every airline's record; None, with the reason in Words, when there is none"""
    from . import postoffice as PO
    rec = PO.mail().get("Record") or {}

    def total(rows):
        return sum(r["Estimated"] for r in rows), sum(r["Earned"] for r in rows), len(rows)
    own = True
    months, least = par_int("RecordMonths", 1), par_int("RecordLeast", 1)
    e, a, n = total((rec.get(p) or [])[-months:])
    if n < least or e <= 0:
        own = False
        rows = []
        for q in sorted(rec):
            rows += rec[q][-months:]
        e, a, n = total(rows)
        if n < least or e <= 0:
            return {"Factor": None, "Months": n, "Estimated": e, "Earned": a, "Own": False,
                    "Words": "the airline's record of its own past estimates: fewer than %d months of estimates set against "
                             "results are on record, so the estimate is used as it is" % least}
    k = min(max(1.0, float(par("RecordLimit"))), max(0.0, a / e))
    return {"Factor": k, "Months": n, "Estimated": e, "Earned": a, "Own": own,
            "Words": "the estimate is scaled by %.2f: %s routes earned %s where %s had been estimated, over %d month%s on record" % (
                k, "its own" if own else "all airlines'", U.fmt_money(a), U.fmt_money(e), n, "" if n == 1 else "s")}


def _routes_through(p, code):
    from . import routes as RO
    return [r for r in RO.routes_of(p) if code in r["Airports"]]


def _flown(r):
    return [a for a in S.aircraft.values() if a["Route"] == r["Id"]]


def elsewhere(p, code):
    """(projected profit per month of one aircraft on airline p's routes that do not use `code`, or None; words): the
    average of those routes, which is what a buyer's new route must beat (the aircraft, or the cash that buys it, could
    have gone to a route like the others). From
    the projections noted on the 1st of this quarter for the airline's record of estimates (cases.month_turn: up to RecordRoutes
    routes, spread evenly over its routes); when none were noted this quarter, from as many routes projected now"""
    from . import routes as RO
    from . import postoffice as PO
    prof, n = 0.0, 0
    snap = (PO.mail().get("Estimates") or {}).get(p)
    if snap and 0 <= U.current_month_index() - snap["Month"] < par_int("RecordEvery", 1) and snap["Routes"]:
        for rid in sorted(snap["Routes"]):
            e, k = snap["Routes"][rid]
            r = S.routes.get(rid)
            if r is not None and r["Owner"] == p and code not in r["Airports"] and k:
                prof += e
                n += k
    else:
        rs = [r for r in RO.routes_of(p) if code not in r["Airports"] and not r.get("Reposition") and r.get("Type") == "Periodic"
              and _flown(r)]
        rs.sort(key=lambda r: r["Id"])
        k = par_int("RecordRoutes", 1)
        if len(rs) > k:
            rs = [rs[i * len(rs) // k] for i in range(k)]
        for r in rs:
            prof += _profit(r["Id"])
            n += len(_flown(r))
    if not n:
        return None, "what an aircraft would earn elsewhere is not calculated (%s flies no other route), so it is counted as nothing" % U.player_name(p)
    return prof / n, "an aircraft elsewhere is taken to earn %s per month, the average of %s's other routes" % (
        U.fmt_money(prof / n), U.player_name(p))


def _earned(p):
    """{route: profit} of airline p's routes last month, from its books"""
    from . import reports as RP
    return _remembered(("earned", p), lambda: {x["Route"]: x["Profit"] for x in RP.route_summary_report(p, "LastMonth")})


def _some(names, most=4):
    return ", ".join(names[:most]) + (", and %d more" % (len(names) - most) if len(names) > most else "")


def holder_stream(p, code, own=True):
    """what airline p gives up per month with its rights at `code`: {"Routes", "Aircraft", "Through", "Actual",
    "Elsewhere", "PerMonth", "Pairs", "Assumptions", "LeftOut"}: the profit of its routes through the airport. own:
    the airline values its own rights, and knows its books: a route that flew last month counts at what it earned then
    (Actual is the sum of those), and only a route too new for that at its projected profit. own False: another
    airline's estimate of the holder, which sees the holder's routes, fares, and fleet but not its books: every route
    at its projected profit. (By 1950 the projections of long routes with several stops ran far below what such
    routes earned, so that a holder valuing by projection counted rights worth millions as worth nothing.) What the
    aircraft freed would earn elsewhere is not taken off: had the airline a use for them as good, it would be flying
    it, so a careful holder does not count on one. (Until the rounds of 11 Dec 2026 each aircraft freed was counted at
    the average of the airline's other routes; holders whose routes there earned less than that average then counted
    their rights as worth nothing, sold them for the bank's bid, and were the worse for it a year on in 21 of 37 deals)"""
    from . import routes as RO
    through, actual, booked, n, pairs, names = 0.0, 0.0, 0, 0, [], []
    earned = _earned(p) if own else {}
    for r in _routes_through(p, code):
        k = len(_flown(r))
        names.append(RO.route_label(r["Id"]))
        if k and r.get("Type") == "Periodic" and not r.get("Reposition"):
            if r["Id"] in earned:
                through += earned[r["Id"]]
                actual += earned[r["Id"]]
                booked += 1
            else:
                through += _profit(r["Id"])
            n += k
        for pr in RO.route_leg_pairs(r):
            if tuple(pr) not in pairs:
                pairs.append(tuple(pr))
    left = ["the travellers its other routes would lose who change planes at %s" % code]
    notes = []
    if not n:
        # a holder that flies nothing there (no route, or none with an aircraft on it) gives up its chance to use the
        # rights: the profit of the best new route it could fly there, when that can be calculated and is above
        # nothing. As for routes it flies, what the aircraft would earn elsewhere is not taken off
        b = buyer_stream(p, code)
        if b["New"] is not None and b["New"] > 0:
            notes.append("%s flies no route through %s yet; it gives up the use it could make of the rights, and does not "
                         "take off what the aircraft would earn elsewhere" % (U.player_name(p), code))
            return {"Routes": names, "Aircraft": 0, "Through": 0.0, "Actual": 0.0, "Elsewhere": None, "PerMonth": b["New"],
                    "Pairs": b["Pairs"], "Assumptions": notes + b["Assumptions"][:1], "LeftOut": left + b["LeftOut"][:1]}
        notes.append("%s flies no route through %s, and no route it could fly there is projected to pay" % (U.player_name(p), code))
        return {"Routes": names, "Aircraft": 0, "Through": 0.0, "Actual": 0.0, "Elsewhere": None, "PerMonth": 0.0, "Pairs": [],
                "Assumptions": notes, "LeftOut": left}
    if booked:
        notes.append("its routes through %s (%s) earn %s per month with %d aircraft: what %d of them earned last month by its "
                     "books%s" % (code, _some(names), U.fmt_money(through), n, booked,
                                  "" if booked == len(names) else ", and the projected profit of the others, too new for that"))
    else:
        notes.append("its routes through %s (%s) are projected to earn %s per month with %d aircraft" % (
            code, _some(names), U.fmt_money(through), n))
    left.append("what the %d aircraft freed would earn elsewhere: a careful holder does not count on finding them work as "
                "good (had it a use as good, it would be flying it)" % n)
    return {"Routes": names, "Aircraft": n, "Through": through, "Actual": actual, "Elsewhere": None, "PerMonth": through,
            "Pairs": pairs, "Assumptions": notes, "LeftOut": left}


def buyer_stream(p, code):
    """what airline p would gain per month with rights at `code`: the best new two-airport route from an airport whose
    rights it can use, with a type it owns or has on order, less what that aircraft would earn elsewhere: {"Route",
    "Type", "New", "Elsewhere", "PerMonth", "Pairs", "Assumptions", "LeftOut"}"""
    from . import ai as AI
    from . import pricing as PR
    from . import rights as RI
    from . import fleet as FL
    left = ["the travellers the new route would bring to its other routes beyond those the estimate counts",
            "the use of the rights at once, where rights bought from the airport wait for their delay"]
    types = sorted({a["Type"] for a in FL.aircraft_of(p)} | {o["Type"] for o in FL.orders_of(p)})
    own = [c for c in RI.effective_airports(p) if c != code]
    out = {"Route": None, "Type": None, "New": None, "Elsewhere": None, "PerMonth": None, "Pairs": [], "Assumptions": [], "LeftOut": left}
    if not types or not own:
        left.append("the gain is not calculated: %s has %s" % (
            U.player_name(p), "no aircraft and none on order" if not types else "no other airport whose rights it can use"))
        return out
    counts = AI.ai_pair_counts()
    split = S.players[p]["DefaultSplit"]
    quick = []
    # tried from its largest cities within reach (the setting BuyerTries of them)
    reach = max(D.aircraft_type(t)["Range"] for t in types)
    year = U.current_year()
    own = sorted((o for o in own if U.distance(o, code) <= reach), key=lambda o: (-D.city_population(o, year), o))[:par_int("BuyerTries", 1)]
    for t in types:
        seats = D.seats_from_split(t, split)
        rng = D.aircraft_type(t)["Range"]
        for o in own:
            if U.distance(o, code) <= rng:
                others = counts.get(tuple(sorted((o, code))), 0)
                quick.append((AI.ai_route_profit(o, code, t, seats, others), o, t, others))
    if not quick:
        left.append("the gain is not calculated: no type %s owns or has ordered can fly to %s from an airport it holds" % (
            U.player_name(p), code))
        return out
    quick.sort(key=lambda x: (-x[0], x[1], x[2]))
    best = None
    for _q, o, t, others in quick[:par_int("BuyerShortlist", 1)]:
        est = PR.project_new_route(p, o, code, t, 1, others)["Profit"]
        if best is None or est > best[0]:
            best = (est, o, t)
    ew, words = elsewhere(p, code)
    out.update({"Route": "%s-%s" % (best[1], code), "Type": best[2], "New": best[0], "Elsewhere": ew,
                "PerMonth": best[0] - (ew or 0.0), "Pairs": [(best[1], code)]})
    out["Assumptions"].append("its best new route would be %s with one %s, projected to earn %s per month" % (
        out["Route"], best[2], U.fmt_money(best[0])))
    if ew is None:
        left.append(words)
    else:
        out["Assumptions"].append(words)
    return out


def value_stream(per_month, pairs):
    """{"Value", "Rate", "Growth", "Months", "Assumptions", "LeftOut"}: a stream of per_month dollars per month, extended
    by the forecast and brought back to today; Value None when the rate is not known"""
    r, rwords = rate_now()
    f = forecast(pairs)
    h = horizon_months()
    out = {"Rate": r, "Growth": f["Growth"], "Months": h, "Assumptions": [f["Words"]], "LeftOut": []}
    if r is None:
        out["Value"] = None
        out["LeftOut"].append("the value is " + rwords)
        return out
    out["Assumptions"].append("valued at %s; counted over %d years, and nothing after" % (rwords, h // 12))
    out["Factor"] = annuity(r, f["Growth"], h)
    out["Value"] = per_month * out["Factor"]
    return out


def advantage():
    """the advantage an airline wants from a deal (Federation "Advantage", 0.25): what it gets must be worth to it at
    least so much more than what it gives up. A holder's reserve is its valuation raised by it, a buyer's reserve its
    valuation lowered by it; the reserves decide every offer, answer, and bid an airline makes by itself or is advised
    to make. 0: any advantage will do"""
    return max(0.0, float(par("Advantage")))


def _share(x):
    return "%s%%" % ("%.1f" % (100.0 * x)).rstrip("0").rstrip(".")


def value_rights(p, code, role, cash_cap=True, own=True):
    """value_rights_now, remembered while the federate step works (the game does not change between two valuations
    of one step, except where the step itself clears what it remembered)"""
    return _remembered(("value", p, code, role, cash_cap, own), lambda: value_rights_now(p, code, role, cash_cap, own))


def value_rights_now(p, code, role, cash_cap=True, own=True):
    """airline p's own valuation of the landing rights at `code` as their "holder" or their "buyer": {"Role", "PerMonth",
    "Value", "Reserve", "Rate", "Growth", "Months", "Assumptions", "LeftOut", ...}. Reserve: the least a holder would
    accept, the most a buyer would pay, in whole dollars; None when it could not be calculated (LeftOut says why).
    cash_cap off (a swap, where the buyer does not pay the whole value in cash): the buyer's reserve is not held to the
    cash it has. own False: another airline's estimate of p's valuation, made without p's books (holder_stream)"""
    from . import rights as RI
    from . import auctions as AU
    from . import fleet as FL
    st = holder_stream(p, code, own) if role == "holder" else buyer_stream(p, code)
    out = {"Role": role, "Airline": p, "Airport": code, "PerMonth": st["PerMonth"], "Detail": st,
           "Assumptions": list(st["Assumptions"]), "LeftOut": list(st["LeftOut"]), "Value": None, "Reserve": None}
    if st["PerMonth"] is None:
        return out
    v = value_stream(st["PerMonth"], st["Pairs"])
    out.update({"Rate": v["Rate"], "Growth": v["Growth"], "Months": v["Months"], "Value": v["Value"]})
    out["Assumptions"] += v["Assumptions"]
    out["LeftOut"] += v["LeftOut"]
    if v["Value"] is None:
        return out
    tr = track_record(p)
    out["TrackRecord"] = tr
    if tr["Factor"] is None:
        out["LeftOut"].append(tr["Words"])
    else:
        # what the books show needs no scaling: the record scales the projected part alone
        booked = st.get("Actual", 0.0)
        out["Value"] = v["Factor"] * (booked + tr["Factor"] * (st["PerMonth"] - booked))
        if booked != st["PerMonth"]:
            out["Assumptions"].append(tr["Words"])
    res = out["Value"]
    adv = advantage()
    out["Advantage"] = adv
    if role == "holder":
        rec = RI.rights_record(p, code)
        if rec is not None and AU.auctions_on_q():
            floor = SEAMS.bank().auction_bid(rec["Price"])
            if floor > res:
                res = floor
                out["Assumptions"].append("what the bank would bid for the slot at auction (%s) is more than its routes there "
                                          "are worth to it, so that is what it counts the rights as worth" % U.fmt_money(floor))
        res = max(res, 0.0)
        if adv > 0:
            res *= 1.0 + adv
            out["Assumptions"].append("it sells only for a significant advantage: the least it accepts is %s, %s more than "
                                      "the rights are worth to it" % (U.fmt_money(res), _share(adv)))
    else:
        res = max(res, 0.0)
        # cash paid for rights is cash not spent on aircraft: while the airline can still add aircraft (its fleet is
        # below its limit and the type is on sale), the rights are worth no more to it than the aircraft that would
        # earn the same per month on its other routes cost
        ew, typ = st.get("Elsewhere"), st.get("Type")
        if (res > 0 and bool(par("AircraftYardstick")) and ew and ew > 0 and typ and D.aircraft_available_q(typ, U.current_year())
                and len(FL.aircraft_of(p)) + len(FL.orders_of(p)) < FL.max_fleet(p)):
            cap = st["PerMonth"] / ew * D.aircraft_price(typ)
            out["AircraftCap"] = cap
            if cap < res:
                res = cap
                out["Assumptions"].append(
                    "it can still add aircraft, and cash paid for rights is cash not spent on them: a %s costs %s and earns "
                    "%s per month on its other routes, so the %s per month the rights would bring are worth no more to it "
                    "than %s" % (typ, U.fmt_money(D.aircraft_price(typ)), U.fmt_money(ew), U.fmt_money(st["PerMonth"]), U.fmt_money(cap)))
        if adv > 0:
            res /= 1.0 + adv
            out["Assumptions"].append("it buys only for a significant advantage: the most it pays is %s, so that the rights "
                                      "are worth %s more to it than they cost" % (U.fmt_money(res), _share(adv)))
        if RI.purchasable_q(p, code):
            price = D.landing_rights_price(code)
            if price < res:
                res = price
                out["Assumptions"].append("a slot is free at %s, so it would pay a holder no more than the airport's price (%s)" % (
                    code, U.fmt_money(price)))
        cash = max(0.0, FL.cash_available(p))
        if cash_cap and cash < res:
            res = cash
            out["Assumptions"].append("it can pay no more than the cash it has available (%s): there are no loans yet" % U.fmt_money(cash))
    out["Reserve"] = float(round(res))
    return out
