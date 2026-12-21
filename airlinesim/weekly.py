"""The weekly split by airline (build 50, to-do 108 second part; Richard's scheme of 26 Oct 2026).

The airlines publish their statistics once a week and work independently in between, each in a process of its own,
so a game with several airlines plays on several processor cores at once.

The month is cut into periods: days 1-7, 8-14, 15-21, 22-28 and 29 to the end (a run of the clock that stops sooner
ends its period there; the next run starts a new one). At the start of each period the main process works out, for
every city pair and class, each airline's share of the travellers from every airline's fares and flights at that moment
(share_table), with the rule the passengers use every day (demand.share_travellers). The travellers an airline turned
away last period for want of seats go to the other airlines this period. Then every airline plays the period's days in
a process of its own (simulation.advance_airline_day): its aircraft fly, its passengers board from its share only, its
policy orders run and its actions are done; the other airlines stand still in its process as they were at the start of
the period. At the end the processes' results are merged by owner (merge), and the main process does what belongs to
every airline: the draft on the 1st, auctions, bankruptcy and the month's turn (simulation.start_period, finish_period).

The result is the same to the cent whatever the number of processes. With the switch off (Game page; S.config
"WeeklySplit") the game plays one day at a time in one process, as up to build 49.
"""
import contextlib
import gc
import math
import os
import pickle
import select
import signal
import time

from .state import S, ROOT
from .util import current_day, current_date, days_in_month, days_from_civil, cfg, player_ids, active_player_q
from . import util as U
from . import data as D
from . import demand as DM
from . import actions as A
from . import auctions as AU
from . import fleet as F
from . import rights as R
from . import pricing as PR
from . import policy as POL
from . import simulation as SIM
from . import tracking as T
from . import otherair as OAM
from .xmath import xexp, psum as sum    # to-do 452: the game's own mathematics and adding up

SUFFIX = "abcdefghijklmnopqrstuvwxyz"
PROCESSES = 0               # processes at once; 0: one per processor core (the result does not depend on it)
CHECK = False               # tests: each airline's process checks that it left the other airlines' records alone
LAST = {"Processes": 0}
FORCE = None                # tests: True or False overrides the game's switch
# build 51: an airline's process that uses no processor time for this many seconds before it has sent its result is
# stuck (Richard's game under PyPy, 28 Oct 2026: two processes asleep for 13 minutes on 8 Dec 1947); it is ended and
# its week played again, at most TRIES times in all
STUCK_SECONDS = 20.0
TRIES = 3
CLOSE_IN_CHILD = []         # build 51: files an airline's process closes at once (the web page's listening socket)
STALL = {}                  # tests: {player: tries} the airline's process sleeps forever on its first tries
SLOW = 0.0                  # tests: seconds each airline's process waits before it plays (build 51b)
# build 51b: set by the web page while the clock runs in the background: a context manager the main process is in while
# it only waits for the airlines' processes, so that the pages can read the game meanwhile (as it was when the week began)
WHILE_AIRLINES_PLAY = None


def on_q():
    """the weekly split is on (Game page) and can run here. New games have it off (data/config.json, to-do 452:
    the C++ engine plays day by day, and Python plays the same game); a game saved without the key keeps it on"""
    on = bool(S.config.get("WeeklySplit", True)) if FORCE is None else FORCE
    return on and hasattr(os, "fork") and not T.active()


def set_on(on):
    S.config["WeeklySplit"] = bool(on)
    U.log_line("GAME", "Weekly split by airline switched " + ("on" if on else "off"))
    return "Weekly split by airline is " + (
        "on: each airline plays the week in a process of its own." if on else "off: one day at a time in one process.")


def state_text():
    """the switch's state for the Game page"""
    cores = os.cpu_count() or 1
    from . import cppengine as ENG
    if ENG.status()["plays"] == "C++":
        # to-do 452, step 6: the engine plays one day at a time, as the game does with the split off
        return ("The C++ engine plays this game's days (Settings, Engine), one day at a time in one process, so the split "
                "is not used: the game goes as it does with the split off.")
    if not hasattr(os, "fork"):
        return "This system cannot start processes the way the split needs, so the game plays one day at a time."
    if T.active():
        return "Traced flights are on (Tracking), so the game plays one day at a time while they are."
    return "This computer has %d processor core%s; up to %d airline%s play at once." % (
        cores, "" if cores == 1 else "s", processes(), "" if processes() == 1 else "s")


def processes():
    return max(1, PROCESSES or os.cpu_count() or 1)


def period_length(date):
    """days from date to the end of its period (days 1-7, 8-14, 15-21, 22-28, 29 to the month's end)"""
    dim = days_in_month(date[0], date[1])
    return min(b for b in (8, 15, 22, 29, dim + 1) if b > date[2]) - date[2]


# ---------- the shares, once per period ----------
def share_table():
    """("from|dest" -> {owner: [factor F, E, C, share F, E, C, exp(-Pmin / pref) F, E, C]}, travellers per day handed to each airline): the factor on the market's
    demand that airline owner sees in its own process. factor = share * exp((P - Pmin) / pref), share = w / sum(w),
    w = frequency weight * exp(-(P - Pmin) / (sens * pref)), P the owner's cheapest perceived fare on the pair (a fare
    above the regulated cap counts as the cap). The second term makes the travellers who fly at all, summed over the
    airlines, the same as when they choose among them all at once. Then the travellers each airline turned away last
    period (economy "Weekly") are shared among the other airlines of the pair by their weights."""
    with PR.frozen_index():
        return _share_table()


def _share_table():
    ym = list(current_date())[:2]
    sens = cfg("Demand", "PriceSensitivity")
    cap_factor = D.fare_cap_factor(ym[0])
    idx = PR.route_index()
    offers = {}         # (o, d) -> {owner: cheapest perceived fare [F, E, C]}

    def note(o, d, owner, price):
        pref = DM.market_params(o, d, ym)["Pref"]
        if cap_factor < math.inf:
            price = [min(price[c], cap_factor * pref[c]) for c in range(3)]
        cur = offers.setdefault((o, d), {}).get(owner)
        offers[(o, d)][owner] = list(price) if cur is None else [min(cur[c], price[c]) for c in range(3)]

    for k in sorted(set(idx["Pairs"]) | set(idx["Through"])):
        o, d = k.split("|")
        for q in PR.pair_offers(o, d, other_airlines=False):
            note(o, d, q[0], q[1])
    if A.change_planes_q():
        for p in player_ids():
            for oh, lst in A.airline_connections(p).items():
                o = oh.split("|")[0]
                for x in lst:
                    tc = PR.time_cost(o, x[0], x[6], ym)
                    pr = A.connection_price(p, o, x[0])
                    note(o, x[0], p, [pr[c] + tc[c] for c in range(3)])
    if A.interline_q():
        # build 54a (to-do 139): interline tickets (Regional games) are the first airline's offers on the pair
        for p in player_ids():
            for oh, lst in A.airline_interline(p).items():
                o = oh.split("|")[0]
                for x in lst:
                    tc = PR.time_cost(o, x[0], x[7], ym)
                    pr = A.connection_price(p, o, x[0])
                    note(o, x[0], p, [pr[c] + tc[c] for c in range(3)])
    wk = S.economy.get("Weekly", {})
    lost_all, got = wk.get("Lost", {}), wk.get("SpillIn", {})
    dim = days_in_month(ym[0], ym[1])
    table, spill_in = {}, {}
    OA_DAILY.clear()
    for (o, d), by in offers.items():
        mp = DM.market_params(o, d, ym)
        pref, a = mp["Pref"], mp["A"]
        owners = sorted(by)
        fw = {q: DM.frequency_weight(max(1.0, PR.market_frequency(q, o, d)), max(1.0, PR.market_frequency(q, o, d)))
              for q in owners}
        out = {q: [0.0] * 9 for q in owners}      # factor F, E, C; share F, E, C; exp(-Pmin / pref) F, E, C
        lost = lost_all.get(o + "|" + d, {})
        # build 60: Other Airlines takes its share first, up to its seats; what it cannot carry goes to the airlines
        oa = OAM.offer(o, d, PR.pair_offers(o, d, other_airlines=False), ym) if OAM.on_q() else None
        for c in range(3):
            if pref[c] <= 0:
                continue
            oa_c = oa is not None and oa[2][c] > 1e-9
            pmin = min([by[q][c] for q in owners] + ([oa[1][c]] if oa_c else []))
            w = {q: fw[q] * xexp(-min(50.0, max(0.0, (by[q][c] - pmin) / (sens * pref[c])))) for q in owners}
            tw = sum(w.values())
            keep = 1.0          # the part of the travellers left to the airlines
            if oa_c:
                w_oa = OAM.weight(oa[3]) * xexp(-min(50.0, max(0.0, (oa[1][c] - pmin) / (sens * pref[c]))))
                q0 = a[c] * xexp(-max(0.0, pmin) / pref[c])
                s_oa = w_oa / (tw + w_oa)
                if q0 > 0 and s_oa * q0 > oa[2][c]:
                    s_oa = oa[2][c] / q0
                keep = 1.0 - s_oa
                OA_DAILY.setdefault((o, d), [0.0, 0.0, 0.0])[c] = s_oa * q0 / dim
            for q in owners:
                out[q][3 + c] = keep * w[q] / tw if tw > 0 else keep / len(owners)
                out[q][c] = out[q][3 + c] * xexp(min(50.0, max(0.0, (by[q][c] - pmin) / pref[c])))
                out[q][6 + c] = xexp(-max(0.0, pmin) / pref[c])
            # travellers turned away last period, less those the airline was itself handed by the others (else the
            # same travellers would go back and forth), go to the other airlines in proportion to their weights
            for p in sorted(lost):
                x = max(0.0, lost[p][c] - got.get("|".join([o, d, p]), [0.0] * 3)[c])
                rest = sum(w[q] for q in owners if q != p)
                if x <= 0 or rest <= 0 or a[c] <= 0:
                    continue
                for q in owners:
                    if q == p:
                        continue
                    den = a[c] / dim * xexp(-by[q][c] / pref[c])
                    if den > 0:
                        out[q][c] += x * w[q] / rest / den
                        v = spill_in.setdefault("|".join([o, d, q]), [0.0, 0.0, 0.0])
                        v[c] += x * w[q] / rest
        table[o + "|" + d] = out
    return table, spill_in


OA_DAILY = {}       # build 60: (from, dest) -> Other Airlines' travellers per day [F, E, C] this period (share_table)


def no_seat_totals():
    """(month, "from|dest", owner) -> travellers who found no seat [F, E, C] so far (the demand report)"""
    out = {}
    for m, rows in S.economy.get("Demand", {}).items():
        for k, v in rows.items():
            owner, _, frm, dest, _ = k.split("|")
            a = out.setdefault((m, frm + "|" + dest, owner), [0.0, 0.0, 0.0])
            for c in range(3):
                a[c] += v[6 + c]
    return out


def turned_away(before, ndays):
    """"from|dest" -> {owner: travellers per day who found no seat [F, E, C]} since before (no_seat_totals)"""
    out = {}
    for k, v in sorted(no_seat_totals().items()):
        b = before.get(k, [0.0, 0.0, 0.0])
        x = [(v[c] - b[c]) / ndays for c in range(3)]
        if sum(x) > 1e-6:
            cur = out.setdefault(k[1], {}).setdefault(k[2], [0.0, 0.0, 0.0])
            for c in range(3):
                cur[c] = round(cur[c] + x[c], 4)
    return out


# ---------- build 54a (to-do 139): interline tickets by seat blocks ----------
# Day by day, a passenger who changes airline at a shared port waits there for the partner's flight. Under the weekly
# split the partner's flights fly in another process, so the airlines work as with a block-space agreement: at the start
# of each period the partner q holds, on its flights from the shared port H to the destination D, a block of seats per day
# for each airline p that sells H-D onward (interline_blocks); p sells interline tickets only up to the day's block, and
# q's own passengers cannot have the held seats. When the period ends the passengers p sold are booked on q's flights
# that held the seats (settle_interline): q gets its share of the fare (split by miles) and the passengers count on its
# legs. A block bigger than the sales flies its spare seats empty that period; the next period's block is sized again.
_IL = {"Blocks": {}, "Holds": {}}


def interline_blocks(table):
    """({p: {"q|H|D": [F, E, C]}}, {q: {"H|D": [F, E, C]}}): the seats per day q holds for p's interline passengers, and
    what each q holds in all. The block is the travellers expected to buy p's interline tickets O-H-D a day (the
    market's travellers who fly x p's share of them, from the shares worked out for the period, split evenly among p's
    offers on the pair), at most p's own seats per day from O to H, summed over the origins O; and all blocks on q's H-D
    together at most q's own seats per day from H to D."""
    blocks, holds = {}, {}
    if not A.interline_q():
        return blocks, holds
    ym = list(current_date())[:2]
    dim = days_in_month(ym[0], ym[1])
    for p in player_ids():
        if not active_player_q(p):
            continue
        il = A.airline_interline(p)
        n_off = {}
        for oh, lst in list(A.airline_connections(p).items()) + list(il.items()):
            o = oh.split("|")[0]
            for x in lst:
                n_off[(o, x[0])] = n_off.get((o, x[0]), 0) + 1
        for oh, lst in sorted(il.items()):
            o, h = oh.split("|")
            first = [x / 30.4 for x in PR.own_pair_capacity(p, o, h)]
            for x in lst:
                f = table.get(o + "|" + x[0], {}).get(p)
                if f is None:
                    continue
                a = DM.market_params(o, x[0], ym)["A"]
                key = x[6] + "|" + h + "|" + x[0]
                v = blocks.setdefault(p, {}).setdefault(key, [0.0, 0.0, 0.0])
                for c in range(3):
                    v[c] += min(first[c], a[c] / dim * f[3 + c] * f[6 + c] / n_off[(o, x[0])])
    tot = {}
    for p, bl in blocks.items():
        for key, v in bl.items():
            t = tot.setdefault(key, [0.0, 0.0, 0.0])
            for c in range(3):
                t[c] += v[c]
    for key, t in sorted(tot.items()):
        q, h, d = key.split("|")
        cap = [x / 30.4 for x in PR.own_pair_capacity(q, h, d)]
        k = [min(1.0, cap[c] / t[c]) if t[c] > 0 else 0.0 for c in range(3)]
        for p, bl in blocks.items():
            if key in bl:
                bl[key] = [bl[key][c] * k[c] for c in range(3)]
        if sum(t[c] * k[c] for c in range(3)) > 1e-9:
            holds.setdefault(q, {})[h + "|" + d] = [t[c] * k[c] for c in range(3)]
    return blocks, holds


def settle_interline(results):
    """books the interline passengers each airline sold this period on the partner's flights that held the seats: the
    partner gets the rest of the fare and the passengers count on its legs (in proportion to the seats each departure
    held). Passengers beyond the seats held (the partner's flight did not fly, or had fewer seats free) get the fare of
    their first flight back, as a missed connection. Gives {"q|H|D": {"Held": [F, E, C], "Sold": [F, E, C]}}."""
    sold, held = {}, {}
    for p in sorted(results):
        for x in results[p].get("ILSold", []):
            sold.setdefault(x["Link"], []).append(x)
        for x in results[p].get("ILHeld", []):
            held.setdefault(x["Link"], []).append(x)
    out = {}
    for link in sorted(set(sold) | set(held)):
        q = link.split("|")[0]
        xs, hs = sold.get(link, []), held.get(link, [])
        n = [sum(x["Load"][c] for x in xs) for c in range(3)]
        rev2 = [sum(x["Rev2"][c] for x in xs) for c in range(3)]
        cap = [sum(h["Seats"][c] for h in hs if h["First"]) for c in range(3)]
        flew = [min(n[c], cap[c]) for c in range(3)]
        fh = [flew[c] / cap[c] if cap[c] > 1e-12 else 0.0 for c in range(3)]      # share of the held seats filled
        fs = [flew[c] / n[c] if n[c] > 1e-12 else 0.0 for c in range(3)]          # share of the sold passengers carried
        per = [rev2[c] / n[c] if n[c] > 1e-12 else 0.0 for c in range(3)]
        for h in hs:
            ld = [h["Seats"][c] * fh[c] for c in range(3)]
            rv = [round(ld[c] * per[c] * h["Share"], 2) for c in range(3)]
            if sum(ld) <= 1e-9:
                continue
            U.add_cash(q, sum(rv))
            U.add_stat(h["Month"], q, h["Route"], h["Aircraft"], h["From"], h["To"],
                       [0.0] * 4 + ld + rv + [0.0] * 6 + ([ld[0] + ld[1], ld[2]] if h["First"] else [0.0, 0.0]))
        for x in xs:
            if any(fs[c] < 1 - 1e-9 and x["Load"][c] > 1e-12 for c in range(3)):
                SIM.refund_missed_connection(dict(x, Rev1=[x["Rev1"][c] * (1 - fs[c]) for c in range(3)]), x["Month"])
        out[link] = {"Held": [round(v, 2) for v in cap], "Sold": [round(v, 2) for v in n]}
    return out


# ---------- an airline's own process ----------
def _others(p):
    return pickle.dumps(({q: v for q, v in S.players.items() if q != p},
                         {k: v for k, v in S.aircraft.items() if v["Owner"] != p},
                         {k: v for k, v in S.routes.items() if v["Owner"] != p},
                         {k: v for k, v in S.rights.items() if v["Player"] != p},
                         {k: v for k, v in S.orders.items() if v["Player"] != p}), 4)


def work(p, slot, ndays, table):
    """airline p's period, in its own process; gives what it changed. ndays None (build 75, Flow mode): its policy orders
    and actions of today only, after the flow model has settled the period (decide)"""
    POL.ONLY_PLAYER = p
    U.ID_SUFFIX = SUFFIX[slot % len(SUFFIX)]
    U.HOLD_LOG = True
    if ndays is None:
        return _decide_work(p)

    def scale(o, d, c):
        by = table.get(o + "|" + d)
        if by is None:
            return 1.0          # nobody sold this pair at the start of the period
        f = by.get(p)
        # a pair the airline began to sell during the period, against others, sells from the next period
        return 0.0 if f is None else f[c]
    def report(o, d, c):
        f = table.get(o + "|" + d, {}).get(p)
        return None if f is None else [f[3 + c], f[6 + c]]
    SIM.DEMAND_SCALE = scale
    SIM.DEMAND_REPORT = report
    SIM.WAIT_SELF = p           # build 59: its travellers wait for its own next flight
    if A.interline_q():
        # build 54a (to-do 139): interline tickets sell into the partners' blocks; the airline holds its partners' blocks
        SIM.IL_SELF = p
        SIM.IL_BLOCK = _IL["Blocks"].get(p, {})
        SIM.IL_HOLD = _IL["Holds"].get(p, {})
    S.queue = [q for q in S.queue if q["Player"] == p]
    S.economy["Transfers"] = {k: v for k, v in S.economy.get("Transfers", {}).items() if k.split("|")[0] == p}
    S.messages = []             # the airline's new messages only (the main process keeps the others)
    n_led, n_log = len(S.ledger), len(U._log_buffer)
    act0 = dict(S.economy.get("ActivityThisMonth", {}))
    counters0 = dict(S.counters)
    auctions0 = set(S.auctions)
    mi0 = U.current_month_index()
    before = _others(p) if CHECK else None
    if STALL.get(p, 0) > 0:
        time.sleep(10 ** 6)
    if SLOW:
        time.sleep(SLOW)
    for _ in range(ndays):
        SIM.advance_airline_day(p)
    return _result(p, n_led, n_log, act0, counters0, auctions0, mi0, before)


def _decide_work(p):
    """build 75 (Richard, 12 Nov 2026): Flow mode under the weekly split. The airline's orders run in its own process, so
    they see the other airlines as they were before today's orders, as in the split (where an airline's week is played
    without its rivals' moves of that week)"""
    S.queue = [q for q in S.queue if q["Player"] == p]
    S.messages = []
    n_led, n_log = len(S.ledger), len(U._log_buffer)
    act0 = dict(S.economy.get("ActivityThisMonth", {}))
    counters0 = dict(S.counters)
    auctions0 = set(S.auctions)
    mi0 = U.current_month_index()
    before = _others(p) if CHECK else None
    if STALL.get(p, 0) > 0:
        time.sleep(10 ** 6)
    POL.daily_tick()
    POL.turn_tick()
    A.process_queue()
    return _result(p, n_led, n_log, act0, counters0, auctions0, mi0, before)


def _result(p, n_led, n_log, act0, counters0, auctions0, mi0, before):
    act = S.economy.get("ActivityThisMonth", {})
    return {"Player": S.players[p],
            "Aircraft": {k: v for k, v in S.aircraft.items() if v["Owner"] == p},
            "Routes": {k: v for k, v in S.routes.items() if v["Owner"] == p},
            "Rights": {k: v for k, v in S.rights.items() if v["Player"] == p},
            "Orders": {k: v for k, v in S.orders.items() if v["Player"] == p},
            "Queue": [q for q in S.queue if q["Player"] == p],
            "Auctions": {aid: {"Bids": [b for b in a["Bids"] if b[0] == p], "Passed": [x for x in a["Passed"] if x == p]}
                         for aid, a in S.auctions.items() if aid in auctions0},
            "NewAuctions": {aid: a for aid, a in S.auctions.items() if aid not in auctions0},
            "Demand": {m: {k: v for k, v in rows.items() if k.split("|")[0] == p}
                       for m, rows in S.economy.get("Demand", {}).items() if int(m) >= mi0},
            "Transfers": S.economy.get("Transfers", {}),
            "LastFlown": {k: v[p] for k, v in S.economy.get("LastFlown", {}).items() if p in v},
            "Activity": {k: act.get(k, 0) - act0.get(k, 0) for k in act if act.get(k, 0) != act0.get(k, 0)},
            "Counters": {k: v for k, v in S.counters.items() if counters0.get(k) != v},
            "Messages": S.messages, "Ledger": S.ledger[n_led:], "Log": U._log_buffer[n_log:],
            "Stats": {m: {k: v for k, v in rows.items() if k.split("|")[0] == p} for m, rows in S.stats.items()
                      if m.lstrip("-").isdigit() and int(m) >= mi0},
            "ILSold": SIM.IL_SOLD, "ILHeld": SIM.IL_HELD,
            # build 89 (to-do 472): the aircraft it sold, which the bank offers
            "UsedListed": {k: v for k, v in (S.economy.get("UsedAircraft") or {}).items() if v.get("Seller") == p},
            "OthersChanged": CHECK and _others(p) != before}


def _stack_file(pid):
    return os.path.join(ROOT, "saves", "weekly_stuck_%d.txt" % pid)


def _start(p, slot, ndays, table):
    """forks airline p's process; gives (pid, the pipe it writes its result to)"""
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        code = 0
        os.close(r)
        for fd in CLOSE_IN_CHILD:
            # a stuck process kept the port, so the game could not start again until it was ended (Richard, 28 Oct)
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            # build 51: if the process gets stuck, the main process asks it (signal SIGUSR1) where it is
            import faulthandler
            fh = open(_stack_file(os.getpid()), "w")
            faulthandler.register(signal.SIGUSR1, file=fh, all_threads=True)
        except Exception:
            pass
        try:
            data = pickle.dumps(("ok", work(p, slot, ndays, table)), 4)
        except BaseException as e:
            import traceback
            data = pickle.dumps(("error", "%s: %s\n%s" % (type(e).__name__, e, traceback.format_exc())), 4)
            code = 1
        try:
            with os.fdopen(w, "wb") as f:
                f.write(data)
        finally:
            os._exit(code)
    os.close(w)
    return pid, r


def _cpu(pid):
    """processor time the process has used so far (clock ticks), or None where the system does not say (/proc). Build
    56: a process that is running (R) or waiting for the disk or for memory (D) is working, so it gives None then too:
    on a computer short of memory a process can wait many seconds for its pages without using processor time"""
    try:
        with open("/proc/%d/stat" % pid) as f:
            parts = f.read().rsplit(")", 1)[1].split()
        if parts[0] in ("R", "D"):
            return None
        return int(parts[11]) + int(parts[12])
    except (OSError, IndexError, ValueError):
        return None


def _ready(fds, timeout):
    """the pipes in fds that have something to read (or have closed), waiting at most timeout seconds"""
    if hasattr(select, "poll"):
        pl = select.poll()
        for fd in fds:
            pl.register(fd, select.POLLIN | select.POLLHUP | select.POLLERR)
        return [fd for fd, _ in pl.poll(timeout * 1000)]
    return select.select(list(fds), [], [], timeout)[0]


def _collect(running):
    """the results of the airlines' processes {p: result}, read from all their pipes at once (so none waits to write
    while another is read); an airline whose process is stuck is in the second dict, with what it was doing"""
    bufs = {r: [] for _, (_, r) in running}
    who = {r: (p, pid) for p, (pid, r) in running}
    seen = {pid: (_cpu(pid), time.time()) for _, (pid, _) in running}
    open_ = set(bufs)
    stuck = {}
    while open_:
        # build 56: poll, not select: select() fails once a file number passes 1023 (a long session under PyPy)
        ready = _ready(open_, 2.0)
        for r in ready:
            chunk = os.read(r, 1 << 20)
            if chunk:
                bufs[r].append(chunk)
                seen[who[r][1]] = (seen[who[r][1]][0], time.time())
            else:
                open_.discard(r)
        now = time.time()
        for r in list(open_):
            p, pid = who[r]
            c = _cpu(pid)
            if c is None or c != seen[pid][0]:
                seen[pid] = (c, now)
            elif now - seen[pid][1] > STUCK_SECONDS:
                stuck[p] = _end_stuck(pid)
                open_.discard(r)
    out = {}
    for p, (pid, r) in running:
        os.close(r)
        if p in stuck:
            continue
        # build 92 (Richard's test run with 16 processes: "no stack files are left in saves/" failed): the file goes
        # before the process is reaped, so no file is ever left without its process, even for a moment
        try:
            os.remove(_stack_file(pid))
        except OSError:
            pass
        os.waitpid(pid, 0)
        data = b"".join(bufs[r])
        if not data:
            raise RuntimeError("an airline's process ended without a result")
        kind, res = pickle.loads(data)
        if kind != "ok":
            raise RuntimeError("an airline's process failed: " + res)
        out[p] = res
    return out, stuck


def _end_stuck(pid):
    """asks a stuck process where it is, ends it, and gives its answer"""
    try:
        os.kill(pid, signal.SIGUSR1)
        time.sleep(1.0)
    except OSError:
        pass
    # build 92: its answer is read and its file removed before the process is ended and reaped (see _collect)
    fn = _stack_file(pid)
    try:
        with open(fn) as f:
            text = f.read().strip()
    except OSError:
        text = ""
    try:
        os.remove(fn)
    except OSError:
        pass
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    os.waitpid(pid, 0)
    return text or "(it did not say)"


# ---------- the main process ----------
def merge(p, res):
    """takes airline p's records from its process"""
    S.players[p] = res["Player"]
    for part, key, field in (("aircraft", "Aircraft", "Owner"), ("routes", "Routes", "Owner"),
                             ("rights", "Rights", "Player"), ("orders", "Orders", "Player")):
        d = getattr(S, part)
        for k in [k for k, v in d.items() if v[field] == p]:
            del d[k]
        d.update(res[key])
    S.queue = [q for q in S.queue if q["Player"] != p] + res["Queue"]
    for aid, x in res["Auctions"].items():
        if aid in S.auctions:
            a = S.auctions[aid]
            a["Bids"] = [b for b in a["Bids"] if b[0] != p] + x["Bids"]
            a["Passed"] = [y for y in a["Passed"] if y != p] + x["Passed"]
    AU.add_auctions(res["NewAuctions"])     # landing slots the airline put up for sale
    dem = S.economy.setdefault("Demand", {})
    for m, rows in res["Demand"].items():
        mm = dem.setdefault(m, {})
        for k in [k for k in mm if k.split("|")[0] == p]:
            del mm[k]
        mm.update(rows)
    tr = S.economy.setdefault("Transfers", {})
    for k in [k for k in tr if k.split("|")[0] == p]:
        del tr[k]
    tr.update(res["Transfers"])
    lf = S.economy.setdefault("LastFlown", {})
    for k, v in res.get("LastFlown", {}).items():
        lf.setdefault(k, {})[p] = v
    act = S.economy.setdefault("ActivityThisMonth", {})
    for k, v in res["Activity"].items():
        act[k] = act.get(k, 0) + v
    U.merge_counters(res["Counters"])
    U.merge_stats(p, res["Stats"])
    if res.get("UsedListed"):
        S.economy.setdefault("UsedAircraft", {}).update(res["UsedListed"])     # build 89 (to-do 472)


def decide():
    """build 75 (Richard, 12 Nov 2026): Flow mode's policy orders under the weekly split, one process per active airline:
    each airline's orders and actions see its rivals as they were before today's orders (flow.mode, simulation)"""
    players = [p for p in player_ids() if active_player_q(p)]
    slots = {p: i for i, p in enumerate(player_ids())}
    day0 = current_day()
    gc.collect()
    results = {}
    k = processes()
    for i in range(0, len(players), k):
        todo = players[i:i + k]
        for t in range(1, TRIES + 1):
            running = [(p, _start(p, slots[p], None, None)) for p in todo]
            with (WHILE_AIRLINES_PLAY() if WHILE_AIRLINES_PLAY else contextlib.nullcontext()):
                got, stuck = _collect(running)
            results.update(got)
            for p, where in stuck.items():
                U.log_line("PROBLEM", "Flow mode's orders, %s: %s's process stopped working and was ended; try %d of %d. "
                           "Where it was:\n%s" % (U.date_string(current_date()), U.player_name(p), t, TRIES, where))
            U.flush_log()
            todo = [p for p in todo if p in stuck]
            for p in todo:
                STALL[p] = STALL.get(p, 0) - 1
            if not todo:
                break
        if todo:
            # as the split: the orders still run, in this process (each airline then sees the others' orders of today)
            U.log_line("PROBLEM", "Flow mode's orders, %s: %s played in one process" % (
                U.date_string(current_date()), ", ".join(U.player_name(p) for p in todo)))
            for p in todo:
                POL.ONLY_PLAYER = p
                try:
                    POL.daily_tick()
                    POL.turn_tick()
                finally:
                    POL.ONLY_PLAYER = None
    msgs, led, logs = [], [], []
    for p in players:
        res = results.get(p)
        if res is None:
            continue
        if res["OthersChanged"]:
            raise RuntimeError("airline %s's process changed another airline's records" % p)
        merge(p, res)
        msgs.extend(res["Messages"])
        led.extend(res["Ledger"])
        logs.extend(res["Log"])
    U.merge_entries(sorted(msgs, key=lambda x: days_from_civil(x["Date"])), sorted(led, key=lambda x: x["Day"]), logs)
    F.fit_deliveries()
    R.fit_slots(day0)
    A.settle_used()             # build 89 (to-do 472): used aircraft asked for during the period
    PR.invalidate_route_index()


def run_period(limit):
    """plays the rest of this period, at most limit days, with one process per active airline; gives the days played"""
    date = list(current_date())
    day0 = current_day()
    n = max(1, min(period_length(date), limit, days_from_civil(S.config["EndDate"]) - current_day() + 1))
    w0 = SIM.draft_watch()
    SIM.start_period()
    if n > 1 and SIM.draft_stop_q(w0):
        # to-do 359 (naive-bot X, 14 Nov 2026): the draft did something the clock stops for: play only this day, so the
        # person learns it the next morning, not a week later
        n = 1
    table, spill_in = share_table()
    mi = U.current_month_index()
    for (o, d), v in sorted(OA_DAILY.items()):
        for c in range(3):
            OAM.record(mi, o, d, c, v[c] * n)
    with PR.frozen_index():
        _IL["Blocks"], _IL["Holds"] = interline_blocks(table)
    before = no_seat_totals()
    players = [p for p in player_ids() if active_player_q(p)]
    slots = {p: i for i, p in enumerate(player_ids())}
    # build 56: the airlines' processes start from a tidy copy of the game. Without this PyPy let the main process grow by
    # about 30 MB a week (garbage it had not yet collected), and every airline's process copied it, until a long game
    # ran short of memory and the processes stalled (Richard's Regional game, 8 Oct 1952). Costs about 0.2 s a period.
    gc.collect()
    results = {}
    k = processes()
    LAST["Processes"] = min(k, len(players))
    for i in range(0, len(players), k):
        todo = players[i:i + k]
        for t in range(1, TRIES + 1):
            running = [(p, _start(p, slots[p], n, table)) for p in todo]
            with (WHILE_AIRLINES_PLAY() if WHILE_AIRLINES_PLAY else contextlib.nullcontext()):
                got, stuck = _collect(running)
            results.update(got)
            for p, where in stuck.items():
                U.log_line("PROBLEM", "weekly split, %s: %s's process stopped working (no processor time for %d s) and was "
                           "ended; try %d of %d. Where it was:\n%s" % (U.date_string(date), U.player_name(p), STUCK_SECONDS, t,
                                                                     TRIES, where))
            U.flush_log()
            todo = [p for p in todo if p in stuck]
            for p in todo:
                STALL[p] = STALL.get(p, 0) - 1
            if not todo:
                break
        if todo:
            # build 56 (Richard's Regional game, 8 Oct 1952): the game no longer stops; the period is played again one
            # day at a time in this process (the draft of its first day is already done), and the split goes on next period
            U.log_line("PROBLEM", "weekly split, %s: the process of %s got stuck %d times; this period (%d days) is played "
                       "one day at a time in one process instead" % (U.date_string(date),
                                                                    ", ".join(U.player_name(p) for p in todo), TRIES, n))
            U.flush_log()
            # Richard (4 Nov): the player is told, not only the log
            U.log_message("ALL", "⚠ The weekly split could not play the week from %s for %s (its process got stuck %d times), "
                            "so the game played it one day at a time in one process instead: slower, the same rules. It tries "
                            "the split again next week. The Log page has the details." % (
                                U.date_string(date), ", ".join(U.player_name(p) for p in todo), TRIES))
            LAST["OneProcess"] = LAST.get("OneProcess", 0) + 1
            S.economy["Weekly"] = {}
            k = 0
            while k < n and not SIM.game_over_q():
                SIM.advance_one_day(period_started=(k == 0))
                k += 1
            return k
    msgs, led, logs = [], [], []
    for p in players:
        res = results[p]
        if res["OthersChanged"]:
            raise RuntimeError("airline %s's process changed another airline's records" % p)
        merge(p, res)
        msgs.extend(res["Messages"])
        led.extend(res["Ledger"])
        logs.extend(res["Log"])
    # the period's messages and ledger entries in date order (each airline's own order kept within a day)
    U.merge_entries(sorted(msgs, key=lambda x: days_from_civil(x["Date"])), sorted(led, key=lambda x: x["Day"]), logs)
    il = settle_interline(results)
    F.fit_deliveries()
    R.fit_slots(day0)
    A.settle_used()             # build 89 (to-do 472): used aircraft asked for during the period
    PR.invalidate_route_index()
    S.economy["Weekly"] = {"Lost": turned_away(before, n), "SpillIn": spill_in}
    if il:
        S.economy["Weekly"]["Interline"] = il       # build 54a: the period's blocks, held and sold
    SIM.finish_period(n)
    return n
