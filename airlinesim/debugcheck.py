"""debugcheck.py -- the Debug switch: checks of the game's own bookkeeping at the end of every day (Debug.wl).

With Debug on (Game page; S.config["Debug"], saved with the game), after each simulated day the whole state is
checked: each airline's cash against its month so far, loads against seats, prices, references between records,
ids and counters, and the whole numbers that dates, seat splits and positions must be. When a check fails, the
game is saved as Debug_YYYY_MM_DD (in saves/), the log gets a DEBUG entry naming every failed check, the records
and numbers involved and the latest log lines before it, and the clock stops (web.py). With Debug off the only
cost is reading the switch once a day.
"""
import math
import os

from .state import S
from . import util as U
from . import data as D
from . import actions as A
from . import saveload as SL
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

STATUSES = ("Idle", "Ground", "Flying", "Refit", "Blocked")
CASH_TOLERANCE = 1.0       # dollars; sums of a month of fares in floating point agree far better than this
LOAD_TOLERANCE = 1e-6
MAX_PROBLEMS = 50          # listed in one report; the count says how many there were

# the clock stop waiting for web.py: the text of the last failure, or None
pending = {"text": None}
# where Debug saves go: None is the saves folder (the tests use a scratch folder)
save_dir = {"dir": None}


def enabled():
    return isinstance(S.config, dict) and bool(S.config.get("Debug"))


def set_debug(on):
    S.config["Debug"] = bool(on)
    U.log_line("DEBUG", "Debug checks switched " + ("on" if on else "off"))
    return "Debug checks are " + ("on: the game is checked at the end of every day." if on else "off.")


# ---------- small tests ----------
def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _date(d, n=3):
    return isinstance(d, list) and len(d) == n and all(_int(x) for x in d)


def _split(s):
    return isinstance(s, list) and len(s) == 3 and all(_int(x) and x >= 0 for x in s) and sum(s) == 100


def _prices(p):
    return isinstance(p, list) and len(p) == 3 and all(_num(x) and x >= 0 for x in p)


def _id_number(i, prefix):
    s = str(i)
    return int(s[len(prefix):]) if s.startswith(prefix) and s[len(prefix):].isdigit() else None


# ---------- the checks ----------
def run_checks():
    """every problem found in the state, as dicts {Check, What, Detail}"""
    out = []

    def bad(check, what, detail):
        out.append({"Check": check, "What": what, "Detail": detail})

    # clock
    c = S.clock
    if not (_int(c.get("Day")) and _date(c.get("Date"))):
        bad("whole numbers", "clock", "Day %r, Date %r" % (c.get("Day"), c.get("Date")))
    elif U.civil_from_days(c["Day"]) != c["Date"]:
        bad("clock", "clock", "Day %d is %s, but Date is %s" % (c["Day"], U.civil_from_days(c["Day"]), c["Date"]))

    # players and their cash
    for p, pl in S.players.items():
        if pl.get("Id") != p:
            bad("ids", p, "player record has Id %r" % pl.get("Id"))
        if not _num(pl.get("Cash")):
            bad("numbers", p, "cash is %r" % pl.get("Cash"))
        if not _split(pl.get("DefaultSplit")):
            bad("whole numbers", p, "default split %r is not three whole numbers adding to 100" % pl.get("DefaultSplit"))
        for k, v in (pl.get("ConnectionPrices") or {}).items():
            if not _prices(v):
                bad("prices", p, "connecting fare %s is %r" % (k, v))
    out.extend(cash_problems())

    # rights
    for k, r in S.rights.items():
        if r.get("Id") != k:
            bad("ids", k, "rights record has Id %r" % r.get("Id"))
        if r.get("Player") not in S.players:
            bad("references", k, "landing rights held by unknown airline %r" % r.get("Player"))
        if not D.airport_exists_q(r.get("Airport")):
            bad("references", k, "landing rights at unknown airport %r" % r.get("Airport"))
        if not (_date(r.get("Purchased")) and _date(r.get("Effective"))):
            bad("whole numbers", k, "dates %r, %r" % (r.get("Purchased"), r.get("Effective")))

    # routes
    for k, r in S.routes.items():
        if r.get("Id") != k:
            bad("ids", k, "route record has Id %r" % r.get("Id"))
        if r.get("Owner") not in S.players:
            bad("references", k, "route owned by unknown airline %r" % r.get("Owner"))
        aps = r.get("Airports") or []
        if len(aps) < 2 or not all(D.airport_exists_q(x) for x in aps):
            bad("references", k, "airports %r" % aps)
            continue
        pr = r.get("Prices") or []
        if len(pr) != A.leg_count(r):
            bad("prices", k, "%d legs but %d sets of prices" % (A.leg_count(r), len(pr)))
        for i, x in enumerate(pr):
            if not _prices(x):
                bad("prices", k, "leg %d prices %r" % (i + 1, x))
        for m, x in (r.get("ThroughPrices") or {}).items():
            if not _prices(x):
                bad("prices", k, "through fare %s is %r" % (m, x))

    # aircraft: where they are, what they carry
    for k, a in S.aircraft.items():
        if a.get("Id") != k:
            bad("ids", k, "aircraft record has Id %r" % a.get("Id"))
        if a.get("Owner") not in S.players:
            bad("references", k, "owned by unknown airline %r" % a.get("Owner"))
        seats = a.get("Seats")
        if not (isinstance(seats, list) and len(seats) == 3 and all(_int(x) and x >= 0 for x in seats)):
            bad("whole numbers", k, "seats %r" % seats)
            seats = None
        if not _split(a.get("Split")):
            bad("whole numbers", k, "split %r" % a.get("Split"))
        if not (_int(a.get("Pos")) and _int(a.get("BlockDay", 0))):
            bad("whole numbers", k, "Pos %r, BlockDay %r" % (a.get("Pos"), a.get("BlockDay")))
        st = a.get("Status")
        if st not in STATUSES:
            bad("aircraft", k, "unknown status %r" % st)
        if st == "Flying":
            if not (D.airport_exists_q(a.get("From")) and D.airport_exists_q(a.get("To"))):
                bad("aircraft", k, "flying from %r to %r" % (a.get("From"), a.get("To")))
            elif not (_num(a.get("DepartTime")) and _num(a.get("ArriveTime")) and a["ArriveTime"] >= a["DepartTime"]):
                bad("aircraft", k, "departs %r, arrives %r" % (a.get("DepartTime"), a.get("ArriveTime")))
        elif not D.airport_exists_q(a.get("Location")):
            bad("aircraft", k, "on the ground at unknown airport %r" % a.get("Location"))
        rid = a.get("Route", "")
        if rid:
            r = S.routes.get(rid)
            if r is None:
                # the game takes an aircraft off a deleted route at its next departure; until then it may point at it
                if st not in ("Flying", "Ground", "Blocked"):
                    bad("references", k, "on route %s, which does not exist" % rid)
            else:
                if r.get("Owner") != a.get("Owner"):
                    bad("references", k, "flies route %s of %s" % (rid, r.get("Owner")))
                if _int(a.get("Pos")) and not 1 <= a["Pos"] <= len(r.get("Airports") or []):
                    bad("aircraft", k, "position %d on a route of %d airports" % (a["Pos"], len(r.get("Airports") or [])))
        on = a.get("Onboard") or []
        tot = [0.0, 0.0, 0.0]
        for g in on:
            ld = g.get("Load")
            if not (isinstance(ld, list) and len(ld) == 3 and all(_num(x) and x >= -LOAD_TOLERANCE for x in ld)):
                bad("loads", k, "group bound for %s has load %r" % (g.get("Dest"), ld))
                continue
            tot = [tot[i] + ld[i] for i in range(3)]
            if not D.airport_exists_q(g.get("Dest")):
                bad("references", k, "group on board bound for unknown airport %r" % g.get("Dest"))
            for rv in g.get("Rev") or []:
                if not (isinstance(rv, list) and all(_num(x) for x in rv)):
                    bad("numbers", k, "group bound for %s has revenue %r" % (g.get("Dest"), rv))
        if seats is not None and any(tot[i] > seats[i] + LOAD_TOLERANCE for i in range(3)):
            bad("loads", k, "carries %s but has seats %s" % ([round(x, 3) for x in tot], seats))

    # travellers waiting at hubs
    for key, lst in (S.economy.get("Transfers") or {}).items():
        owner, _, hub = key.partition("|")
        for g in lst:
            if (g.get("Partner") or g.get("Owner")) != owner or g.get("Hub") != hub:
                bad("references", key, "a waiting group of %r at %r is filed under %s" % (g.get("Owner"), g.get("Hub"), key))
            ld = g.get("Load")
            if not (isinstance(ld, list) and len(ld) == 3 and all(_num(x) and x >= -LOAD_TOLERANCE for x in ld)):
                bad("loads", key, "waiting group bound for %s has load %r" % (g.get("Dest"), ld))
            if not (_num(g.get("Ready")) and _num(g.get("Expires")) and g["Expires"] >= g["Ready"]):
                bad("numbers", key, "waiting group ready %r, expires %r" % (g.get("Ready"), g.get("Expires")))

    # orders, queue, auctions
    for k, o in S.orders.items():
        if o.get("Id") != k:
            bad("ids", k, "order record has Id %r" % o.get("Id"))
        if o.get("Player") not in S.players:
            bad("references", k, "ordered by unknown airline %r" % o.get("Player"))
        if not (_split(o.get("Split")) and _int(o.get("Delivery"))):
            bad("whole numbers", k, "split %r, delivery %r" % (o.get("Split"), o.get("Delivery")))
    for q in S.queue:
        if q.get("Player") not in S.players:
            bad("references", q.get("Id"), "queued by unknown airline %r" % q.get("Player"))
        if not (_int(q.get("Day")) and _int(q.get("Seq"))):
            bad("whole numbers", q.get("Id"), "Day %r, Seq %r" % (q.get("Day"), q.get("Seq")))
    for k, au in S.auctions.items():
        if au.get("Id") != k:
            bad("ids", k, "auction record has Id %r" % au.get("Id"))
        if not (_int(au.get("Opened")) and _int(au.get("Closes"))):
            bad("whole numbers", k, "Opened %r, Closes %r" % (au.get("Opened"), au.get("Closes")))

    # counters: the next id of each kind must not be one already used
    for part, cname, prefix in ((S.aircraft, "Aircraft", "AC"), (S.routes, "Route", "R"), (S.rights, "Rights", "LR"),
                                (S.auctions, "Auction", "AU"), (S.orders, "Order", "OR")):
        n = S.counters.get(cname)
        used = [x for x in (_id_number(i, prefix) for i in part) if x is not None]
        if not _int(n):
            bad("whole numbers", "counters", "%s counter is %r" % (cname, n))
        elif used and max(used) > n:
            bad("ids", "counters", "%s counter is %d but id %s%04d exists" % (cname, n, prefix, max(used)))

    # monthly statistics: this month's and last month's (the only ones a day changes; earlier ones were checked
    # when they were current)
    keys = [m for m in S.stats if not m.lstrip("-").isdigit()]
    if keys:
        bad("whole numbers", "stats", "month keys %r" % keys)
    for m in (str(U.current_month_index() - 1), str(U.current_month_index())):
        for k, v in S.stats.get(m, {}).items():
            if not (isinstance(v, list) and all(_num(x) for x in v)):
                bad("numbers", "stats " + m, "%s: %r" % (k, v))
    return out


def month_cash(m):
    """{player: (cash at the start of month m, operating profit so far, other cash items so far)}, computed the way
    the monthly statement (reports.monthly_statement) computes them, in one pass over the month's figures"""
    op, items, start = {}, {}, {}
    for k, v in S.stats.get(str(m), {}).items():
        parts = k.split("|")
        if parts[1] == "*":
            continue
        v = U.pad_stat(v)
        op[parts[0]] = op.get(parts[0], 0.0) + (0.0 if parts[1] == "FIXED" else v[7] + v[8] + v[9]) - v[10]
    for x in reversed(S.ledger):          # the ledger is in date order: this month's entries are at its end
        mi = U.month_index(x["Date"])
        if mi < m:
            break
        if mi == m:
            items[x["Player"]] = items.get(x["Player"], 0.0) + x["Amount"]
    if m == 1:
        start = {p: U.start_cash(p) for p in S.players}
    else:
        for h in reversed(S.history):
            if h["Month"] == m - 1:
                start.setdefault(h["Player"], h["Cash"])
            elif h["Month"] < m - 1:
                break
    return {p: (start.get(p), op.get(p, 0.0), items.get(p, 0.0)) for p in S.players}


def cash_problems():
    """each airline's cash = cash at the start of this month + this month's operating profit + other cash items"""
    out = []
    mc = month_cash(U.current_month_index())
    for p, pl in S.players.items():
        if pl.get("Bankrupt") or not _num(pl.get("Cash")):
            continue
        start, op, items = mc[p]
        if start is None:
            continue
        expected = start + op + items
        if abs(expected - pl["Cash"]) > CASH_TOLERANCE:
            out.append({"Check": "cash", "What": p, "Detail": "%s has cash %.2f; start of month %.2f + operating profit %.2f + "
                        "other items %.2f = %.2f (difference %.2f)" % (
                            U.player_name(p), pl["Cash"], start, op, items, expected, pl["Cash"] - expected)})
    return out


# ---------- after each day ----------
def debug_save_name():
    d = S.clock["Date"]
    base = "Debug_%04d_%02d_%02d" % tuple(d)
    name, k = base, 1
    while os.path.exists(SL.save_file_name(save_dir["dir"], name, "clock")):
        k += 1
        name = "%s_%d" % (base, k)
    return name


def after_day():
    """called by advance_one_day; returns the problems found (none when Debug is off)"""
    if not enabled():
        return []
    try:
        problems = run_checks()
    except Exception as e:      # a check that cannot even run is itself a finding
        problems = [{"Check": "check failed to run", "What": "-", "Detail": "%s: %s" % (type(e).__name__, e)}]
    if not problems:
        return []
    recent = list(U.recent_log)
    name = debug_save_name()
    saved = SL.save_game(name, save_dir["dir"])
    U.log_line("DEBUG", "%d problem(s) found at the end of %s; the game was saved as %s (%s)" % (
        len(problems), U.date_string(U.civil_from_days(S.clock["Day"] - 1)), name, saved))
    for x in problems[:MAX_PROBLEMS]:
        U.log_line("DEBUG", "  %s | %s | %s" % (x["Check"], x["What"], x["Detail"]))
    if len(problems) > MAX_PROBLEMS:
        U.log_line("DEBUG", "  ... and %d more" % (len(problems) - MAX_PROBLEMS))
    U.log_line("DEBUG", "  latest log lines before the checks:")
    for line in recent:
        U.log_line("DEBUG", "    " + line)
    U.flush_log()
    first = problems[0]
    pending["text"] = "Debug: %d problem(s), first: %s, %s: %s. Saved as %s; details in the log (Log page)." % (
        len(problems), first["Check"], first["What"], first["Detail"], name)
    return problems


def take_pending():
    t, pending["text"] = pending["text"], None
    return t
