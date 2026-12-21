"""flow/mode.py -- build 74 (flow-model phase F2, Richard's go 10 Nov 2026 23:56Z): Flow mode, the game played with its
passengers settled by the flow model.

The aircraft still fly day by day by the game's own rules (simulation.aircraft_step: curfew, block hours, turnarounds, even
spacing, timetable cap, refits, repositioning, deliveries), so departures, positions, block hours and costs are exactly the
simulator's. Only the passengers are settled differently: once a period (a week, days 1-7, 8-14, 15-21, 22-28 and the 29th
to the month's end, or a whole month) by the flow model, from the departures that actually flew that period.

  each day         departures are recorded; their flying cost and departure fee are paid that day (cash and the stats, as
                   the simulator books them), with no passengers on board
  the period's     the flow model (flow.network, flow.solve) settles every class at once: the period's part of the month's
  last day         demand, the weekly split and the departure rounds from what flew, second choices, the seat law of the
                   year (first come, first served; seat values from 1978); then each path's travellers pay its fare, split
                   over the legs it rides by miles as the simulator splits through and connecting fares, and handling once
                   per traveller; each leg's travellers and money go to its departures in proportion to their seats
  the policies     run daily, weekly (the first day of each period of the weekly split) or monthly (the 1st), as the player
                   chooses; Rescue still checks every day

Settings (S.config, saved with the game; the Game page remembers the last choice for new games):
  PassengersBy  "day" (the simulator, the default) | "flow"
  FlowPeriod    "week" (default) | "month"
  FlowPolicies  "daily" | "weekly" (default) | "monthly"
"""
import math
import time
from ..state import S
from .. import data as D, util as U, otherair as OAM, actions as A, demand as DM
from . import network as NW, solve as SV
from ..xmath import xexp, psum as sum    # to-do 452: the game's own mathematics and adding up

MODES = ("day", "flow")
PERIODS = ("week", "month")
POLICY_EVERY = ("daily", "weekly", "monthly")
LAST = {}           # the last period settled: {"nw", "nets", "sols", "Seconds", "Days", "From", ...} (tracing reads it)
ENGINE_SETTLED = [False]     # to-do 452, step 6: the C++ engine settled the last period: LAST is filled when it is read
LAST_FULL = {}      # to-do 425 (Richard 19 Nov 2026): the last period of a week or more, for traces when the last one was short
# build 75: the travellers of a period are settled to 0.03% of the largest itinerary's (with second choices within the round
# a few weeks of a big network keep a small swing below 1e-4; the totals then differ by under 0.2% from 5,000 sweeps)
FLOW_TOL = 3e-4
FORCE = None        # tests: "flow" or "day" overrides the game's setting


DECISIONS = ("one", "split")    # build 75: Flow mode's policy orders in one process, or as the weekly split
ROUND_FACTOR = 0.5              # build 75: fitted (see round_factor): flown passengers of 5 test weeks, 1948-1955


def on_q():
    m = FORCE if FORCE is not None else (S.config or {}).get("PassengersBy", "day")
    return m == "flow"


def period_kind():
    v = (S.config or {}).get("FlowPeriod", "week")
    return v if v in PERIODS else "week"


def policy_every():
    v = (S.config or {}).get("FlowPolicies", "weekly")
    return v if v in POLICY_EVERY else "weekly"


def decisions_kind():
    """build 75 (Richard's choice, 12 Nov 2026): "split" by default: under the weekly split each airline's orders see the
    others as they were before, as day by day under the split. Build 75w (Richard's choice 2, 20 Nov 2026, for a fast
    game): settled by the month the default is "one", every airline in one process, which made a game about a third faster
    (goal-test round 166); by the week it stays "split". A choice made on the Game page holds whatever the period, until
    the page's "as the period suggests" (build 75x) drops it. Build 75z (Richard 21 Nov 2026, accepting the recommendation
    of goal-test rounds 170 and 172: one process about 20% faster by the week, net worth within a few percent over ten
    years): "one" by the week too, so the default is "one" for either period; the page's first choice is now "the
    default" """
    v = (S.config or {}).get("FlowDecisions")
    if v in DECISIONS:
        return v
    return "one"


def set_mode(mode=None, period=None, policies=None, second=None, decisions=None, factor=None):
    """the Game page's switches; the log notes each change. Gives the text the page shows"""
    changed = []
    if mode in MODES and mode != S.config.get("PassengersBy", "day"):
        S.config["PassengersBy"] = mode
        changed.append("passengers settled " + ("by the flow model" if mode == "flow" else "day by day (discrete time steps)"))
        clear_carried()
    if period in PERIODS and period != period_kind():
        S.config["FlowPeriod"] = period
        changed.append("Flow mode's period: a " + period)
    if policies in POLICY_EVERY and policies != policy_every():
        S.config["FlowPolicies"] = policies
        changed.append("policies in Flow mode: " + policies)
    if second in ("on", "off") and (second == "on") != second_choices_q():
        S.config["FlowSecondChoices"] = second == "on"
        changed.append("second choices in Flow mode " + second)
    # build 75x: "auto" (the Game page's first choice) drops a choice made before, so the decisions follow the default
    if decisions == "auto" and "FlowDecisions" in S.config:
        del S.config["FlowDecisions"]
        changed.append("decisions in Flow mode: the default (now %s)" % (
            "in one process" if decisions_kind() == "one" else "as the weekly split"))
    if decisions in DECISIONS and decisions != decisions_kind():
        S.config["FlowDecisions"] = decisions
        changed.append("decisions in Flow mode: " + ("as the weekly split" if decisions == "split" else "in one process"))
    if factor not in (None, ""):
        try:
            x = float(factor)
        except ValueError:
            return "The round factor must be a number from 0 to 1. " + state_text()
        if not 0.0 <= x <= 1.0:
            return "The round factor must be a number from 0 to 1. " + state_text()
        if abs(x - float(S.config.get("FlowRoundFactor", ROUND_FACTOR))) > 1e-12:
            S.config["FlowRoundFactor"] = x
            changed.append("Flow mode's round factor: %g" % x)
    for x in changed:
        U.log_line("GAME", "%s: %s" % (U.date_string(S.clock["Date"]), x))
    return state_text() if changed else "No change. " + state_text()


def state_text():
    if not on_q():
        return "Passengers are settled day by day, departure by departure (discrete time steps)."
    return ("Passengers are settled by the flow model once a %s; policies run %s." %
            (period_kind(), {"daily": "every day", "weekly": "once a week", "monthly": "on the 1st of each month"}[policy_every()]))


class _EngineNet:
    """a class's paths of a period the C++ engine settled, as flow.trace and flow.leg_flows read a network: P (the paths
    that carried someone), mk (each path's market), C (seats by leg)"""
    __slots__ = ("P", "mk", "C")


def _from_engine(d):
    """the engine's text of a period -> what LAST holds (the parts the pages read: nw legs and lid, nets, sols X and Load,
    ByLeg, From, Days, Departures, Seconds, Sweeps, ym)"""
    out = {"From": d["From"], "Days": d["Days"], "Departures": d.get("Departures", 0), "Seconds": d.get("Seconds", 0.0)}
    if "legs" not in d:
        return out
    legs = [{"Route": r, "Leg": L, "From": a, "To": b, "Owner": own} for r, L, a, b, own in d["legs"]]
    nets, sols = [None] * 3, [None] * 3
    for c, n in enumerate(d["nets"]):
        net = _EngineNet()
        net.C = n["C"]
        net.mk = [{"Key": (p[0], p[1])} for p in n["paths"]]
        net.P = [{"m": i, "Owner": p[2], "Kind": p[3], "Fare": p[4], "First": [tuple(x) for x in p[6]],
                  "Later": [tuple(x) for x in p[7]]} for i, p in enumerate(n["paths"])]
        nets[c], sols[c] = net, {"X": [p[5] for p in n["paths"]], "Load": n["Load"]}
    out.update({"nw": {"legs": legs, "lid": {(g["Route"], g["Leg"]): l for l, g in enumerate(legs)}}, "nets": nets, "sols": sols,
                "ByLeg": {(rid, L): [{"Time": t, "Hours": h, "Aircraft": ac, "Seats": s} for t, h, ac, s in ds]
                          for rid, L, ds in d["ByLeg"]},
                "Sweeps": d.get("Sweeps", 0), "ym": tuple(d["ym"])})
    return out


def refresh_last():
    """to-do 452, step 6: when the C++ engine settled the last period, LAST (and LAST_FULL) are filled from it the first
    time something reads them, not after every period"""
    if not ENGINE_SETTLED[0]:
        return
    ENGINE_SETTLED[0] = False
    from .. import cppengine as ENG
    v = ENG.flow_last()
    LAST.clear()
    LAST_FULL.clear()
    if v:
        if v[0]:
            LAST.update(_from_engine(v[0]))
        if v[1]:
            LAST_FULL.update(LAST if v[1] == v[0] else _from_engine(v[1]))


def last_text():
    """the last period the flow model settled, for the Game page"""
    refresh_last()
    if not LAST.get("From"):
        return ""
    return ("Last period settled by the flow model: %d day%s from %s, %d departures, %.1f s." % (
        LAST["Days"], "" if LAST["Days"] == 1 else "s", U.date_string(LAST["From"]), LAST.get("Departures", 0),
        LAST.get("Seconds", 0.0)))


def second_choices_q():
    """FlowSecondChoices (config, off by default; Analytical Tool): every traveller whose first choice is full tries the
    next best offer with seats, as in the flow model's estimates (section 16). Off, Flow mode follows the game's own rule
    (spill_kind). Whole games played both ways (build 74 test runs, 1946-1950) came closest to day by day that way"""
    import os
    v = os.environ.get("FLOW_SPILL")
    if v is not None:
        return v == "1"
    return bool((S.config or {}).get("FlowSecondChoices", False))


def spill_kind():
    """second choices in Flow mode: as the game plays (a traveller who finds a flight full takes another flight of the same
    departure round), or every second choice as in the estimates (FlowSecondChoices)"""
    if second_choices_q():
        return "all"
    import os
    v = os.environ.get("FLOW_RULE")          # experiments: others | none | rounds | rounds+others
    if v:
        return v
    # build 75 (Richard's choice B, 11 Nov 2026): second choices within the departure round, as the game's settlement.
    # The weekly split's next-week hand-over is left out: with it, 5 whole games ran +17 to +26% rich by 1950-1955;
    # without it, the median was +2.9% (1950) and -3.1% (1955)
    return "rounds"


DECIDE_SPLIT = None          # tests and experiments: True or False overrides split_decisions_q


def split_decisions_q():
    """build 75 (Richard's choice, 12 Nov 2026): under the weekly split (Game page) Flow mode's policy orders run one
    process per airline (weekly.decide), so each airline decides without its rivals' moves of the same day, as in the split"""
    import os
    if DECIDE_SPLIT is not None:
        return DECIDE_SPLIT
    if os.environ.get("FLOW_DECIDE") in ("0", "1"):
        return os.environ["FLOW_DECIDE"] == "1"
    if decisions_kind() != "split":
        return False
    from .. import weekly as WK
    return WK.on_q()


def start_shares():
    """build 75 (Richard, 12 Nov 2026): under the weekly split each airline sells a pair from its part of the travellers
    worked out as the period begins (weekly.share_table): ({"from|dest": {owner: factor [F, E, C]}}, travellers handed
    over). The factor times the market's demand at the airline's own fare is what it sells from: its share, plus the
    travellers the pair's other airlines turned away last period. A pair nobody sold then is each airline's whole (less
    Other Airlines' part); an airline that began to sell a pair others sold has none of it until the next period. The
    flow model's first choices follow the same factors"""
    from .. import weekly as WK
    keep_oa = dict(WK.OA_DAILY)
    try:
        table, spill_in = WK.share_table()
    finally:
        WK.OA_DAILY.clear()
        WK.OA_DAILY.update(keep_oa)
    return {k: {q: v[0:3] for q, v in by.items()} for k, by in table.items()}, spill_in


def round_factor():
    """build 75 (Richard's choice, 12 Nov 2026): the fitted factor on Flow mode's second choices within a departure round
    when the airlines decide as under the weekly split (config FlowRoundFactor); 1 otherwise"""
    import os
    if os.environ.get("FLOW_K"):
        return float(os.environ["FLOW_K"])
    if not split_decisions_q():
        return 1.0
    return float((S.config or {}).get("FlowRoundFactor", ROUND_FACTOR))


def clear_carried():
    """passengers on board and waiting to change planes do not cross from one mode to the other, nor from one Flow period to
    the next (each period is settled as a whole)"""
    S.economy["Transfers"] = {}
    for a in S.aircraft.values():
        if a.get("Onboard"):
            a["Onboard"] = []


def period_days(date):
    """days from date to the end of its period"""
    dim = U.days_in_month(date[0], date[1])
    if period_kind() == "month":
        return dim + 1 - date[2]
    return min(b for b in (8, 15, 22, 29, dim + 1) if b > date[2]) - date[2]


def policies_today(date):
    """the policy orders run today (after the day's flights, as in the simulator)"""
    ev = policy_every()
    if ev == "daily":
        return True
    if ev == "monthly":
        return date[2] == 1
    return date[2] in (1, 8, 15, 22, 29)


def guards():
    """on the days the policies do not run: the money guard that cannot wait (Rescue sells or cancels while cash is below
    zero)"""
    from .. import policy as POL, policyfleet as POLF
    for p in U.player_ids():
        if U.active_player_q(p) and (POL.ONLY_PLAYER is None or p == POL.ONLY_PLAYER):
            POLF.rescue(p)


# ---------------------------------------------------------------- the period
class Period(object):
    """the departures flown so far this period"""

    def __init__(self, date, ndays):
        self.start = list(date)
        self.day0 = U.days_from_civil(date)
        self.ndays = ndays
        self.deps = []
        self.shares = None      # build 75: each airline's share of every pair's travellers as the period began (split)
        # build 75u (speed, Richard 20 Nov 2026): a month settled at once pays fares as the departures fly (advance_rate),
        # so cash does not fall below zero for weeks and make Rescue sell aircraft; the advances are taken back when the
        # month is settled. Weekly periods are paid at their end, as before
        self.advance = {} if ndays > 7 else None
        self._rates = None
        self.snaps = []         # build 75u: [(first day, shares)] of the later weeks of a month settled at once (split)

    def last_day_q(self, date):
        return U.days_from_civil(date) >= self.day0 + self.ndays - 1

    def record(self, deps, date):
        """the day's departures: their flying cost and departure fee are paid now"""
        mi = U.month_index(date)
        yr = date[0]
        day = U.days_from_civil(date)
        act = S.economy["ActivityThisMonth"]
        for d in deps:
            fly = round(d["Hours"] * D.hourly_cost(d["Type"], yr, D.aircraft_age_years(d["Aircraft"], date)), 2)     # to-do 179
            depc = round(D.departure_cost(d["Type"], yr), 2)
            mail = 0.0 if d.get("NoSales") else round(D.mail_pay(d["Miles"], yr), 2)     # to-do 469
            U.add_cash(d["Owner"], -(fly + depc - mail))
            U.add_stat(mi, d["Owner"], d["Route"], d["Aircraft"], d["From"], d["To"],
                       [1.0] + [float(x) for x in d["Seats"]] + [0.0] * 6 + [fly + depc - mail, d["Miles"], d["Hours"], fly, depc, 0.0,
                                                                             0.0, 0.0, 0.0, mail])
            act[d["From"]] = act.get(d["From"], 0) + 1
            self.deps.append({"Day": day, "Aircraft": d["Aircraft"], "Owner": d["Owner"], "Type": d["Type"], "Route": d["Route"],
                              "Leg": d["Leg"] - 1, "From": d["From"], "To": d["To"], "Time": d["Time"], "Hours": d["Hours"],
                              "Seats": [float(x) for x in d["Seats"]], "NoSales": bool(d.get("NoSales"))})
        if self.shares is not None and self.ndays > 7 and date[2] in (7, 14, 21, 28) and not self.last_day_q(date):
            # build 75u: under the split, a month settled at once takes each week's shares (start_shares) for that week's
            # days, as weekly periods do, so an airline new to a pair waits a week for its share, not the whole month
            self.snaps.append((day + 1, start_shares()[0]))
        if self.advance is not None:
            paid = {}
            for d in deps:
                if not d.get("NoSales"):
                    v = self.advance_rate(d) * sum(float(x) for x in d["Seats"])
                    if v > 0:
                        paid[d["Owner"]] = paid.get(d["Owner"], 0.0) + v
            for p in sorted(paid):
                v = round(paid[p], 2)
                self.advance[p] = self.advance.get(p, 0.0) + v
                U.adjust_cash(p, v, "FareAdvance", "fares of %s's departures, paid as flown; the month is settled on its "
                              "last day" % U.date_string(date))

    def advance_rate(self, d):
        """fares less handling per seat flown that a departure is paid as it flies in a month settled at once: its leg's rate
        last month; for a leg new this month, the leg's own fares at the airline's load factor last month (70% at first)"""
        if self._rates is None:
            self._rates = {}
            prev = S.stats.get(str(U.month_index(self.start) - 1)) or {}
            sums = {}
            for k, v in prev.items():
                o, rid, _, frm, to = k.split("|")
                key = (o, "*") if rid == "*" else (o, rid, frm, to)
                x = sums.setdefault(key, [0.0, 0.0, 0.0])
                v = U.pad_stat(v)
                # build 75x (goal-test round 167): fares less handling (entry 15); entry 10 is the whole cost, flying and
                # fees included, which are paid each day as the departures fly, so the advances paid little more than a third
                # of the fares and cash fell below zero late in the month (Rescue cancelled orders)
                x[0] += sum(v[7:10]) - v[15]
                x[1] += sum(v[1:4])
                x[2] += sum(v[4:7])
            self._rates = {k: (x[2] / x[1] if len(k) == 2 else x[0] / x[1]) for k, x in sums.items() if x[1] > 0}
        r = self._rates.get((d["Owner"], d["Route"], d["From"], d["To"]))
        if r is None:
            lf = min(1.0, self._rates.get((d["Owner"], "*"), 0.7))
            rt = S.routes.get(d["Route"])
            L = d["Leg"] - 1
            pr = (rt or {}).get("Prices") or []
            seats = [float(x) for x in d["Seats"]]
            if not (0 <= L < len(pr)) or not sum(seats):
                return 0.0
            vc = D.variable_costs(self.start[0])
            r = sum(lf * seats[c] * max(0.0, pr[L][c] - vc[c]) for c in range(3)) / sum(seats)
        return max(0.0, r)

    def flown(self):
        """{"Schedule", "Seats", "Days"} for flow.network.build, and the departures of each leg"""
        sched, seats, by_leg = {}, {}, {}
        for d in self.deps:
            rid = d["Route"]
            if rid not in S.routes or d["NoSales"]:
                continue
            pairs = A.route_leg_pairs(S.routes[rid])
            L = d["Leg"]
            if not (0 <= L < len(pairs) and tuple(pairs[L]) == (d["From"], d["To"])):
                # the route changed under the aircraft this period: find the leg by its airports
                L = next((i for i, pr in enumerate(pairs) if tuple(pr) == (d["From"], d["To"])), None)
                if L is None:
                    continue
            sched.setdefault(rid, []).append((d["Day"], d["Aircraft"], d["Type"], L, d["Time"]))
            s = seats.setdefault((rid, L), [0.0, 0.0, 0.0])
            for c in range(3):
                s[c] += d["Seats"][c]
            by_leg.setdefault((rid, L), []).append(d)
        return {"Schedule": sched, "Seats": seats, "Days": self.ndays}, by_leg

    def settle(self, date):
        """the period's passengers by the flow model, booked to its departures"""
        t0 = time.time()
        rec, by_leg = self.flown()
        rec["StartShares"] = self.shares
        if self.shares is not None and self.snaps:
            parts = [(self.day0, self.shares)] + list(self.snaps)
            end = self.day0 + self.ndays
            ws = []
            for k, (d0, tb) in enumerate(parts):
                d1 = min(end, parts[k + 1][0] if k + 1 < len(parts) else end)
                if d1 > d0:
                    ws.append(((d1 - d0) / float(self.ndays), tb))
            rec["StartShares"] = ws
        ym = tuple(self.start[:2])
        mi = U.month_index(self.start)
        LAST.clear()
        ENGINE_SETTLED[0] = False
        if not rec["Schedule"]:
            LAST.update({"From": self.start, "Days": self.ndays, "Seconds": 0.0, "Departures": len(self.deps)})
            self.take_back()
            return
        from ..pricing import frozen_index
        with frozen_index():
            nw = NW.build(ym, rec=rec)
            vals = NW.seat_values_q(ym)
            drop = NW.bid_drop(nw["legs"], ym) if vals else None
            nets, sols, sweeps = [None] * 3, [None] * 3, 0
            for c in range(3):
                net = NW.paths(nw, c, drop=drop)
                sol = SV.solve(net, values=vals, tol=FLOW_TOL, maxit=1000, spill=spill_kind(),
                               open_power=SV.OPEN_POWER_SPLIT if (S.config or {}).get("WeeklySplit", True) else SV.OPEN_POWER,
                               round_factor=round_factor())
                if rebooking_q():
                    rebook(net, sol)
                nets[c], sols[c] = net, sol
                sweeps += sol["Sweeps"]
            book(nw, nets, sols, by_leg, mi)
        self.take_back()
        LAST.update({"nw": nw, "nets": nets, "sols": sols, "From": self.start, "Days": self.ndays, "ByLeg": by_leg,
                     "Seconds": time.time() - t0, "Sweeps": sweeps, "Departures": len(self.deps), "ym": ym})
        if self.ndays >= 7:
            LAST_FULL.clear()
            LAST_FULL.update(LAST)


def rebooking_q():
    """to-do 435 (Richard, 22 Nov 2026): Flow mode rebooks travellers turned away as day by day does (Demand.SameDayRebooking,
    on by default). With FlowSecondChoices every second choice is already in the solve, so there is nothing left to rebook.
    FLOW_REBOOK=0|1 overrides it in experiments"""
    import os
    v = os.environ.get("FLOW_REBOOK")
    if v in ("0", "1"):
        return v == "1"
    from .. import simulation as SIM
    return SIM.rebooking_on_q() and spill_kind() != "all"


def rebook(net, sol):
    """to-do 435 (Richard, 22 Nov 2026), day by day's same-day rebooking (simulation.rebook_turned_away, to-do 274) in Flow
    mode: after the solve, the travellers each market turned away (no seat at a fare they would pay, after their second
    choices within the departure round) are offered the seats still free on the market's nonstop flights of every airline,
    by fare and frequency as in any choice (demand.share_travellers); Other Airlines take no part. They only fill seats
    nobody else took, so no traveller already booked loses a seat. Changes sol in place: X, Sold, Load and Turned, and
    sol["Rebooked"] per path. Returns the travellers rebooked"""
    nl = getattr(net, "nlegs", len(net.C))
    nP = len(net.P)
    X, Phi, D0, W = sol["X"], sol["Phi"], net.D0, net.W
    free = [max(0.0, net.C[l] - sol["Load"][l]) for l in range(nl)]
    by_m = {}
    for p in range(nP):
        by_m.setdefault(net.m_of[p], []).append(p)
    add = [0.0] * nP
    total = 0.0
    for m in sorted(by_m, key=lambda k: net.mk[k]["Key"]):
        t = sol["Turned"][m]
        if t <= 1e-9:
            continue
        mk = net.mk[m]
        pref, sens = mk["Pref"], mk["Sens"]
        offers = mk["Offers"]
        pmin = min(o[3] for o in offers)
        ps = by_m[m]
        cand = []
        for p in ps:
            P = net.P[p]
            if P["Kind"] != "" or P["Later"] or len(P["First"]) != 1:
                continue
            l = P["First"][0][0]
            if l < nl and free[l] > 1e-9:
                cand.append((p, l))
        if not cand:
            continue
        # the turned-away travellers as a demand scale (as day by day keeps them: before any fare), each counted at the
        # fare of the offer that turned it away
        num = den = 0.0
        for p in ps:
            r = D0[p] * (1.0 - Phi[p])
            if r > 0:
                num += r * xexp(min(50.0, (offers[net.P[p]["qi"]][3] - pmin) / pref))
                den += r
        if den <= 0:
            continue
        left = t * xexp(min(50.0, pmin / pref)) * num / den
        groups = []
        for p, l in cand:
            pi = offers[net.P[p]["qi"]][3]
            e = xexp(-min(50.0, (pi - pmin) / (sens * pref)))
            groups.append([pi, free[l], W[p] / e if e > 0 else 1.0])
        got = DM.share_travellers(left, pref, sens, groups)
        for (p, l), x in zip(cand, got):
            if x <= 1e-9:
                continue
            x = min(x, free[l], sol["Turned"][m])    # to-do 452: never more than were turned away (a last-digit excess)
            add[p] += x
            free[l] -= x
            X[p] += x
            sol["Sold"][l] += x
            sol["Load"][l] += x
            sol["Turned"][m] = max(0.0, sol["Turned"][m] - x)
            total += x
    sol["Rebooked"] = add
    return total


def _take_back(period):
    for p in sorted(period.advance or {}):
        v = period.advance[p]
        if v and p in S.players:
            U.adjust_cash(p, -v, "FareAdvance", "fares paid as flown this month, taken back as the month is settled")
    if period.advance is not None:
        period.advance = {}


Period.take_back = _take_back


def _cents(v):
    return [round(x, 2) for x in v]


def _legs_of(P):
    return [l for l, _ in P["First"]] + [l for l, _ in P["Later"]]


def book(nw, nets, sols, by_leg, mi):
    """each path's travellers and fares onto the legs it rides, then onto the legs' departures; Other Airlines' travellers
    to their record; the Demand report's rows"""
    yr = nw["ym"][0]
    vc = D.variable_costs(yr)
    legs = nw["legs"]
    nl = len(legs)
    rev = [[0.0, 0.0, 0.0] for _ in range(nl)]
    hand = [[0.0, 0.0, 0.0] for _ in range(nl)]
    xfer = [[0.0, 0.0, 0.0] for _ in range(nl)]
    load = [[0.0, 0.0, 0.0] for _ in range(nl)]
    from .. import simulation as SIM
    for c in range(3):
        net, sol = nets[c], sols[c]
        if net is None or sol is None:
            continue
        # the solver stops when the travellers have settled to TOL, which can leave a full leg a fraction of a percent over its
        # seats: such paths are scaled down to fit, so no departure carries more than its seats
        fit = [min(1.0, net.C[l] / sol["Load"][l]) if sol["Load"][l] > net.C[l] else 1.0 for l in range(nl)]
        rows = {}
        for i, P in enumerate(net.P):
            x = sol["X"][i]
            if P["Kind"] != "OA" and x > 0:
                x *= min(fit[l] for l in _legs_of(P))
                for l, u in P["First"]:
                    load[l][c] += u * x
                for l, v in P["Later"]:
                    load[l][c] += v * x
            mk = net.mk[P["m"]]
            o, dd = mk["Key"]
            if P["Kind"] == "OA":
                if x > 0:
                    OAM.record(mi, o, dd, c, x)
                continue
            ls = _legs_of(P)
            if x > 0:
                mi_ = [legs[l]["Miles"] for l in ls]
                tot = float(sum(mi_)) or 1.0
                for l, m in zip(ls, mi_):
                    rev[l][c] += P["Fare"] * x * m / tot
                hand[ls[0]][c] += vc[c] * x
                if P["Kind"].startswith("C:"):
                    for l, _ in P["Later"]:
                        xfer[l][c] += x
            # the Demand report: wanted (first choices), flew, no seat, from full flights (second choices)
            first = legs[ls[0]]
            key = (first["Owner"], first["Route"], o, dd, P["Kind"])
            r = rows.setdefault(key, [0.0, 0.0, 0.0])
            r[0] += net.D0[i]
            r[1] += x
            # build 75: no seat = first choices the offer could not carry, as the game counts them (the excess of its
            # own travellers, before they try the other offers); the second choices it carried are "from full flights"
            r[2] += net.D0[i] * (1.0 - sol["Phi"][i])
        for (owner, route, o, dd, kind), (want, flew, noseat) in rows.items():
            if want <= 0 and flew <= 0:
                continue
            m = ({"Conn": True, "Hub": kind[2:]} if kind.startswith("C:") else {"Legs": 2 if kind == "T" else 1})
            SIM._add_demand(mi, owner, route, o, dd, m, c,
                            [want, flew, max(0.0, noseat), max(0.0, flew - (want - noseat)), 0.0, 0.0])
    for l, g in enumerate(legs):
        deps = by_leg.get((g["Route"], g["Leg"]), [])
        if not deps:
            continue
        tot = [sum(d["Seats"][c] for d in deps) for c in range(3)]
        # the leg's period, split over its departures by seats, then summed per aircraft (the stats are kept per aircraft)
        per = {}
        for d in deps:
            f = [d["Seats"][c] / tot[c] if tot[c] > 0 else 1.0 / len(deps) for c in range(3)]
            v = per.setdefault(d["Aircraft"], [[0.0] * 3, [0.0] * 3, [0.0] * 3, [0.0] * 3])
            for c in range(3):
                v[0][c] += load[l][c] * f[c]
                v[1][c] += rev[l][c] * f[c]
                v[2][c] += hand[l][c] * f[c]
                v[3][c] += xfer[l][c] * f[c]
        for aid in sorted(per):
            ld, rv, hd, xf = per[aid]
            rv = _cents(rv)
            h = round(sum(hd), 2)
            U.add_cash(g["Owner"], sum(rv) - h)
            U.add_stat(mi, g["Owner"], g["Route"], aid, g["From"], g["To"],
                       [0.0, 0.0, 0.0, 0.0] + ld + rv + [h, 0.0, 0.0, 0.0, 0.0, h, xf[0] + xf[1], xf[2]])


# ---------------------------------------------------------------- the clock
CURRENT = [None]    # the Period being flown (simulation.advance_one_day records into it)


def run_period(limit):
    """plays the rest of this period, at most limit days, day by day for the aircraft, then settles its passengers. A period
    cut short by limit (or a stop) is settled at the end of the days played, so no departure is left unsettled. Gives the
    days played"""
    from .. import simulation as SIM, debugcheck as DBG
    date = list(U.current_date())
    n = max(1, min(period_days(date), limit, U.days_from_civil(S.config["EndDate"]) - U.current_day() + 1))
    clear_carried()
    CURRENT[0] = Period(date, n)
    split = split_decisions_q()
    if split:
        from .. import weekly as WK
        before = WK.no_seat_totals()
        CURRENT[0].shares, spill_in = start_shares()
    k = 0
    try:
        while k < n and not SIM.game_over_q():
            SIM.advance_one_day()
            k += 1
            if DBG.pending["text"]:
                break
    finally:
        if CURRENT[0] is not None:          # settled on the last day already, unless the days were cut short
            p, CURRENT[0] = CURRENT[0], None
            if p.deps:
                p.ndays = k
                p.settle(U.current_date())
    if split and k > 0:
        # as the split: the travellers each airline turned away this period go to the pair's other airlines next period
        S.economy["Weekly"] = {"Lost": WK.turned_away(before, k), "SpillIn": spill_in}
    return k


def end_of_day(date):
    """called by simulation.advance_one_day after the day's flights: the period's last day settles its passengers, before
    the policies run and before the month turns"""
    p = CURRENT[0]
    if p is not None and p.last_day_q(date):
        CURRENT[0] = None
        p.settle(date)
