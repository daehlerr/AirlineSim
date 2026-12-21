"""util.py -- dates, random numbers, distances, ids, messages, small helpers (Util.wl)."""
import collections
import datetime
import math
import os
import re

from .state import S, ROOT
from .xmath import xlog, xsin, xcos, xasin    # to-do 452: the game's own mathematics and adding up

INF = math.inf

# ---------- configuration access ----------
def cfg(k1, k2=None):
    v = S.config[k1]
    return v if k2 is None else v[k2]


# ---------- calendar (proleptic Gregorian; day numbers = days since 1970-01-01) ----------
# Integer-only algorithms (H. Hinnant), the same as the Wolfram version.
def days_from_civil(date):
    y0, m, d = int(date[0]), int(date[1]), int(date[2])
    y = y0 - 1 if m <= 2 else y0
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z0):
    z = int(z0) + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return [y + 1 if m <= 2 else y, m, d]


def days_in_month(y, m):
    nxt = [y + 1, 1, 1] if m == 12 else [y, m + 1, 1]
    return days_from_civil(nxt) - days_from_civil([y, m, 1])


def add_months(ym, k):
    """[y, m] shifted by k months (ym may also be a full date)."""
    y, m = ym[0], ym[1]
    return [y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1]


RUN_UNITS = ("days", "weeks", "months", "years")


def run_length_days(n, unit, date):
    """Richard 20 Nov 2026 (a game to share: run length in days, weeks, months or years): the days from date to n units
    later. Months and years are calendar ones: 3 months from 15 January is 15 April, and a day the month lacks becomes its
    last day (31 January + 1 month = 28 or 29 February)."""
    n = max(1, int(n))
    if unit == "weeks":
        return 7 * n
    if unit in ("months", "years"):
        k = n * (12 if unit == "years" else 1)
        y, m = add_months(date, k)
        d = min(int(date[2]), days_in_month(y, m))
        return days_from_civil([y, m, d]) - days_from_civil(date)
    return n


def run_length_words(n, unit):
    """'3 months', '1 year', '30 days'"""
    n = max(1, int(n))
    word = unit if unit in RUN_UNITS else "days"
    return "%d %s" % (n, word[:-1] if n == 1 else word)


def month_index(date):
    """Month number within the game: the start month is 1 (January 1946 = 1 by default)."""
    sd = S.config["StartDate"]
    return 12 * (date[0] - sd[0]) + (date[1] - sd[1]) + 1


def month_from_index(k):
    return add_months(S.config["StartDate"][:2], k - 1)


def current_date():
    return S.clock["Date"]


def current_day():
    return S.clock["Day"]


def current_year():
    return S.clock["Date"][0]


def current_ym():
    return S.clock["Date"][:2]


def current_month_index():
    return month_index(S.clock["Date"])


def year_fraction(date):
    if len(date) >= 3:
        return float(date[0] + (date[1] - 1) / 12 + (date[2] - 1) / 365)
    return float(date[0] + (date[1] - 1) / 12)


def whole_years_between(d1, d2):
    y1, m1, dd1 = d1[:3]
    y2, m2, dd2 = d2[:3]
    return y2 - y1 - (1 if (m2 < m1 or (m2 == m1 and dd2 < dd1)) else 0)


def whole_months_between(d1, d2):
    """to-do 421: whole months from d1 to d2 (1 Mar to 28 Mar: 0; 15 Jan to 15 Mar: 2)"""
    y1, m1, dd1 = d1[:3]
    y2, m2, dd2 = d2[:3]
    return (y2 - y1) * 12 + m2 - m1 - (1 if dd2 < dd1 else 0)


MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def date_string(d):
    if isinstance(d, (list, tuple)) and len(d) == 3:
        return "%02d %s %d" % (d[2], MONTH_NAMES[d[1] - 1], d[0])
    if isinstance(d, (list, tuple)) and len(d) == 2:
        return "%s %d" % (MONTH_NAMES[d[1] - 1], d[0])
    return "-"


def time_string(t):
    """fractional day -> "dd Mon yyyy hh:mm" """
    if not isinstance(t, (int, float)):
        return "-"
    d = math.floor(t)
    h = round(24 * (t - d) * 60)
    return "%s %02d:%02d" % (date_string(civil_from_days(d + h // 1440)), (h % 1440) // 60, h % 60)


# ---------- random numbers: Park-Miller minimal standard, state kept in S.economy ----------
def rng_next():
    s = (16807 * S.economy["RNG"]) % 2147483647
    S.economy["RNG"] = s
    return s / 2147483647


def rng_normal():
    u1 = rng_next()
    u2 = rng_next()
    return math.sqrt(-2.0 * xlog(max(u1, 1e-12))) * xcos(2.0 * math.pi * u2)


# ---------- geography ----------
EARTH_RADIUS_MILES = 3958.8


def distance(a, b):
    key = a + "|" + b
    v = S.distance_cache.get(key)
    if v is not None:
        return v
    pa = S.data["Airports"][a]
    pb = S.data["Airports"][b]
    la1, lo1, la2, lo2 = (x * 0.017453292519943295 for x in (pa["Lat"], pa["Lon"], pb["Lat"], pb["Lon"]))   # degrees to radians
    s1 = xsin((la2 - la1) / 2)
    s2 = xsin((lo2 - lo1) / 2)
    h = s1 * s1 + xcos(la1) * xcos(la2) * s2 * s2
    d = 2.0 * EARTH_RADIUS_MILES * xasin(min(1.0, math.sqrt(h)))
    S.distance_cache[key] = d
    return d


# ---------- ids ----------
def next_number(kind):
    """the next number of a counter in S.counters (util.py owns the counters; build 38)"""
    n = S.counters.get(kind, 0) + 1
    S.counters[kind] = n
    return n


def next_id(kind, prefix):
    n = next_number(kind)
    # The Wolfram version uses IntegerString[n, 10, 4], which keeps only the last 4 digits once n
    # passes 9999 (queue ids can get there in a long game); here ids simply grow to 5+ digits.
    return prefix + "%04d" % n + ID_SUFFIX


ID_SUFFIX = ""      # build 50 (to-do 108): in an airline's own process (weekly split) its letter, so ids made in parallel differ


# ---------- log file: saves/AirlineSim_log.txt ----------
# One line per game message, panel action, error and timing; buffered and written by flush_log().
_log_buffer = []
# the newest log lines, kept in memory for the Debug report (debugcheck.py); the log file has them all
recent_log = collections.deque(maxlen=25)


# build 62 (to-do 183, Richard): the tests set LOG_FILE to a scratch file, so their games never write into the log of
# the player's own game (saves/AirlineSim_log.txt)
LOG_FILE = None


def log_file():
    return LOG_FILE or os.path.join(ROOT, "saves", "AirlineSim_log.txt")


def log_line(kind, text):
    gd = date_string(S.clock["Date"]) if isinstance(S.clock, dict) and "Date" in S.clock else "-"
    line = "%s | game %s | %s | %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), gd, kind, text.replace("\n", " "))
    _log_buffer.append(line)
    if kind != "DEBUG":
        recent_log.append(line)
    if len(_log_buffer) > 2000:
        flush_log()


HOLD_LOG = False     # build 50: an airline's own process (weekly split) keeps its log lines for the main process


def flush_log():
    global _log_buffer
    if _log_buffer and not HOLD_LOG:
        try:
            f = log_file()
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "a", encoding="utf-8") as fh:
                fh.write("\n".join(_log_buffer) + "\n")
        except OSError:
            pass
        _log_buffer = []


def show_log(n=60):
    flush_log()
    try:
        with open(log_file(), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        lines = []
    return lines[-n:] if n > 0 else []


def clear_log():
    flush_log()
    try:
        os.remove(log_file())
    except OSError:
        pass
    return "Log cleared: " + log_file()


# ---------- messages and ledger ----------
def _route_or_queued(rid):
    r = S.routes.get(rid)
    if r is not None:
        return r
    q = next((q for q in S.queue if q["Action"] == "CreateRoute" and q["Args"].get("Route") == rid), None)
    return q["Args"] if q else None


def route_tag(rid):
    """build 75l (to-do 420, Richard 18 Nov 2026: "Please name routes with their airport codes ... Perhaps: R0117
    (BOS-LAX)"): a route as every page and message names it: its id, its own name when that is neither the id nor its
    airports, and its airports now in parentheses ("R0117 (BOS-LAX)", "R0003 Windy (ATL-CHI)"); a route made or asked
    for today; an id no route has is given as it is"""
    r = _route_or_queued(rid)
    if r is None:
        return rid
    line = "-".join(r["Airports"])
    nm = (r.get("Name") or rid).strip()
    # goal-test round 153: a name that ends with the airports ("Computer 1 NYC-PIT", "Reposition AC0035 NYC-PHL") does
    # not give them twice
    if nm.endswith(" " + line):
        nm = nm[:-len(line) - 1].rstrip()
    return "%s%s (%s)" % (rid, "" if nm in (rid, line, "") else " " + nm, line)


_RID = None


def with_route_airports(text):
    """to-do 420: a message with each route id given as route_tag names it. An id already named so is left as it is;
    one followed by its own name ("R0114b Computer 1 BOS-DTT") or by its airports ("R0117 BOS-LAX") is named in their
    place; one followed by other airports (in parentheses, after a colon or a space), or written in parentheses, is left as it is"""
    global _RID
    if not isinstance(text, str) or "R" not in text:
        return text
    if _RID is None:
        _RID = re.compile(r"(?<![\w(/=])(R\d{4,}[a-z]?)\b")
    out, pos = [], 0
    for m in _RID.finditer(text):
        if m.start() < pos:
            continue
        rid = m.group(1)
        r = _route_or_queued(rid)
        if r is None:
            continue
        tag = route_tag(rid)
        out.append(text[pos:m.start()])
        rest = text[m.end():]
        nm = (r.get("Name") or "").strip()
        line = "-".join(r["Airports"])
        if text.startswith(tag, m.start()):
            out.append(tag)
            pos = m.start() + len(tag)
        elif nm and nm != rid and re.match(re.escape(" " + nm) + r"(?![\w-])", rest):
            out.append(tag)              # "R0114b Computer 1 BOS-DTT" becomes "R0114b Computer 1 (BOS-DTT)"
            pos = m.end() + 1 + len(nm)
        elif re.match(re.escape(" " + line) + r"(?![\w-])", rest):
            out.append(tag)              # "R0117 BOS-LAX" becomes "R0117 (BOS-LAX)"
            pos = m.end() + 1 + len(line)
        elif re.match(r"\s*\([A-Z0-9]{3}-|:\s*[A-Z0-9]{3}-| [A-Z0-9]{3}(?:-[A-Z0-9]{3})+(?![\w-])", rest):
            out.append(rid)
            pos = m.end()
        else:
            out.append(tag)
            pos = m.end()
    out.append(text[pos:])
    return "".join(out)


def log_message(player, text=None, why=None):
    """a game message; `why` (build 38: given by policy.tell) is the decision-log entry its Why? link opens. Build 75l
    (to-do 420): routes are named with their airports (with_route_airports)"""
    if text is None:
        player, text = "ALL", player
    text = with_route_airports(text)
    keep = S.config.get("MessagesKept", 500)
    m = {"Date": list(current_date()), "Player": player, "Text": text}
    if why is not None:
        m["Why"] = why
    S.messages.append(m)
    if len(S.messages) > keep:
        S.messages = S.messages[-keep:]
    log_line("GAME", ("" if player == "ALL" else player_name(player) + ": ") + text)
    return text


def merge_entries(messages, ledger, log_lines):
    """build 50, the weekly split: the messages, ledger entries and log lines the airlines' own processes made"""
    S.messages.extend(messages)
    keep = S.config.get("MessagesKept", 500)
    if len(S.messages) > keep:
        S.messages = S.messages[-keep:]
    S.ledger.extend(ledger)
    _log_buffer.extend(log_lines)
    recent_log.extend(line for line in log_lines if "| DEBUG |" not in line)


def merge_counters(counters):
    """build 50, the weekly split: counters an airline's own process moved on (ids stay apart: they carry its letter)"""
    for k, v in counters.items():
        S.counters[k] = max(S.counters.get(k, 0), v)


def merge_stats(p, months):
    """build 50, the weekly split: airline p's statistics rows from its own process"""
    for m, rows in months.items():
        mm = S.stats.setdefault(m, {})
        for k in [k for k in mm if k.split("|")[0] == p]:
            del mm[k]
        mm.update(rows)


def start_cash(p):
    """build 57 (to-do 162): the cash airline p started with (a starting position may give each airline its own)"""
    v = (S.players.get(p) or {}).get("StartCash")
    return float(v) if v is not None else float(S.config["StartingCash"])


def adjust_cash(p, amount, category, detail):
    before = S.players[p]["Cash"]
    S.players[p]["Cash"] = before + amount
    S.ledger.append({"Day": current_day(), "Date": list(current_date()), "Player": p,
                     "Category": category, "Amount": float(amount), "Detail": detail})
    if before >= 0 > S.players[p]["Cash"]:
        note_dip(p, "%s %s (%s)" % (CATEGORY_WORDS.get(category, category), fmt_money(-amount), detail))
    return amount


def add_cash(p, amount):
    """Flight revenue and costs go to S.stats instead of the ledger (too many entries)."""
    before = S.players[p]["Cash"]
    S.players[p]["Cash"] = before + amount
    if before >= 0 > S.players[p]["Cash"]:
        note_dip(p, "operating costs")


# build 55 (to-do 143, Richard): cash going below zero is recorded every time it happens, even for part of a day (a payment
# at the start of a month that the day's ticket sales make up again before the day ends): a message naming the payment,
# a log line, and the airline's "Dips" list, which the Game page and the Export to Claude show
CATEGORY_WORDS = {"FareAdvance": "fares paid as flown", "IncomeTax": "income tax", "TaxPenalty": "tax penalty", "AircraftPurchase": "aircraft order",
                  "LandingRights": "landing rights", "Refit": "refit", "SlotPurchase": "landing slot",
                  "MarketStudy": "market study", "UsedPurchase": "used aircraft",
                  "StartingPosition": "starting position"}
DIPS_KEPT = 50


def note_dip(p, cause):
    pl = S.players[p]
    dips = pl.setdefault("Dips", [])
    day = current_day()
    rec = {"Day": day, "Date": list(current_date()), "Cash": round(pl["Cash"], 2), "Cause": cause}
    if dips and dips[-1]["Day"] == day and dips[-1]["Cause"] == cause:
        dips[-1] = rec               # the same cause again the same day: one entry
        return
    dips.append(rec)
    if len(dips) > DIPS_KEPT:
        del dips[:-DIPS_KEPT]
    if "RedDeadline" not in pl:      # once warned of bankruptcy, the warning says it
        log_message(p, "Cash went below zero (%s) on %s: %s. Cash below zero at the end of a day starts the bankruptcy "
                       "countdown; a payment the day's sales make up again costs nothing more." % (
                           fmt_money(pl["Cash"]), date_string(current_date()), cause))


# Stats: S.stats = {"monthIndex": {"owner|route|aircraft|from|to": vector}}, plus one summary row per
# owner and month under "owner|*|*|*|*".
# Vector: [departures, capF, capE, capC, loadF, loadE, loadC, revF, revE, revC, cost, miles, hours,
#          flyingCost, departureFees, handlingCost, connectingPassengers, connectingCargo];
# cost is the total (for FIXED rows: aircraft ownership). 17-18: passengers and cargo that changed planes onto the flight.
# build 53 (to-do 4): entry 19, on FIXED rows only, the month's depreciation (no cash; taxes.py)
# to-do 469: entry 20, the flight's air mail pay (data.mail_pay); cost (entry 11) is net of it, so revenue - cost is the profit
STAT_LENGTH = 20


def pad_stat(v):
    """games saved before the cost breakdown was added have 13-element vectors"""
    return v if len(v) >= STAT_LENGTH else list(v) + [0.0] * (STAT_LENGTH - len(v))


def add_stat(mi, owner, route, ac, frm, to, vec):
    m = str(mi)
    if m not in S.stats:
        S.stats[m] = {}
    _add_stat_key(m, "|".join([owner, route, ac, frm, to]), vec)
    _add_stat_key(m, owner + "|*|*|*|*", vec)


def _add_stat_key(m, k, vec):
    row = S.stats[m].get(k)
    v = pad_stat(vec)
    # build 39 (38.14): figures are kept to the cent (and passengers to the hundredth) as they are recorded, so a save is
    # about 2.5 times smaller and a game played straight through holds the same numbers as one saved and loaded
    if row is None:
        S.stats[m][k] = [round(float(x), 2) for x in v]
    else:
        row = pad_stat(row)
        S.stats[m][k] = [round(a + b, 2) for a, b in zip(row, v)]


# ---------- formatting ----------
def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and not (isinstance(x, float) and math.isnan(x))


def fmt_money(x):
    if not is_num(x) or math.isinf(x):
        return "-"
    return ("-$" if x < 0 else "$") + "{:,}".format(round(abs(x)))


def fmt_num(x, digits=0):
    if not is_num(x) or math.isinf(x):
        return "-"
    if digits == 0:
        return "{:,}".format(round(x))
    return "{:,.{}f}".format(float(x), digits)


def fmt_pct(x):
    if not is_num(x):
        return "-"
    return str(round(100 * x)) + "%"


def wl_round(x, step):
    """Round[x, step]"""
    return round(x / step) * step


def round_price(x):
    return round(round(float(x) / 0.01) * 0.01, 2) if x < 10 else float(round(x))


def player_ids():
    return list(S.players.keys())


def player_name(p):
    if p == "BANK":
        return "Bank"
    if p == "OA":
        return "Other Airlines"         # build 60: otherair.py
    return S.players.get(p, {}).get("Name", p)


def gone_word(p):
    """build 89 (to-do 473): how an airline left the game: "closed" or "bankrupt" ("" while it plays)"""
    pl = S.players.get(p) or {}
    return "closed" if pl.get("Closed") else "bankrupt" if pl.get("Bankrupt") else ""


def active_player_q(p):
    pl = S.players.get(p)
    return pl is not None and pl["Type"] in ("Human", "Computer") and not pl.get("Bankrupt")


def human_q(p):
    return active_player_q(p) and S.players[p]["Type"] == "Human"


def computer_q(p):
    return active_player_q(p) and S.players[p]["Type"] == "Computer"


def home_base(p=None):
    """the game's home base, or (build 54, to-do 128: a Regional game) airline p's own, its territory's hub"""
    if p is not None:
        h = (S.players.get(p) or {}).get("HomeBase")
        if h:
            return h
    return S.config["HomeBase"]
