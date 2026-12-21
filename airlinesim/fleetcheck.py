"""fleetcheck.py -- build 61 (Richard, 6 Nov 2026): the fleet check.

At the end of each day, after the day's sales (in the weekly split, at the end of each period), every airline that owns
more aircraft than the fleet limit (MaxFleetSize; none in a game with no limit) is:
  1. warned: a message and a red line on the Game page (and at the top of the airline's own pages); the clock is not
     stopped. Warned again only at a new high, until the fleet is back at the limit;
  2. diagnosed: at each warning, saves/FleetCheck_YYYY_MM_DD_<airline>.zip holds the game saved that day, a report of how
     each aircraft over the limit came into the fleet, the policy's pending replacement, trade-in, fleet-mix and closing
     lists, and two months of the airline's decision log and messages: the package to send to Claude to find the cause;
  3. brought back to the limit: one aircraft per month is sold, the weakest (last month's profit with the connecting
     revenue of its route counted, as Trim losers judges), each sale told in the messages and the decision log.

A normal replacement never fires it: the new aircraft is delivered at the end of a month's last day, after the check,
and the old one is sold the next day, before the next check; if the old one is in the air then, its sale waits for it to
land, and an aircraft sold that way no longer counts (build 61a)."""

import io
import json
import os
import shutil
import tempfile
import zipfile

from .state import S
from .util import (current_day, current_date, current_month_index, date_string, fmt_money, player_ids, player_name,
                   active_player_q, log_message, civil_from_days, month_index)
from . import data as D
from . import actions as A
from . import policy as POL

ZIP_DIR = None          # where the diagnosis zips go: None is the saves folder (the tests point it elsewhere)
LOG_DAYS = 61           # decision log and messages kept in the zip: about two months


def leaving(p):
    """build 61a: aircraft whose sale waits for them to land (a sale queued while in the air is held in the aircraft's
    Pending list): already sold as far as the fleet check goes. A replacement's old aircraft often flies when its sale
    is queued, so without this a normal replacement could set off the check for a day or two."""
    return {a["Id"] for a in A.aircraft_of(p) if any(x.get("Action") == "SellAircraft" for x in a.get("Pending", []))}


def owned(p):
    """the aircraft the airline owns, less those sold and waiting to land"""
    return len(A.aircraft_of(p)) - len(leaving(p))


def state(p):
    """the airline's fleet-check record while it is over the limit: {"High", "Since", "Zips", "Sold", "SoldMonth"}"""
    return S.players[p].get("FleetCheck")


def check_day():
    """end of the day: warn, diagnose and sell down every airline over the fleet limit"""
    for p in player_ids():
        if not active_player_q(p):
            continue
        lim = A.max_fleet(p)        # build 72: per airline (fleet limits per territory)
        n = owned(p)
        st = S.players[p].get("FleetCheck")
        if n <= lim:
            if st:
                del S.players[p]["FleetCheck"]
                log_message(p, ("Fleet check: %s is back at the fleet limit of %d aircraft (%d sold by the fleet check)." % (
                    player_name(p), lim, st.get("Sold", 0))) if lim < 10 ** 9 else (
                    "Fleet check: the game has no fleet limit now (%d sold by the fleet check)." % st.get("Sold", 0)))
            continue
        if st is None:
            st = S.players[p]["FleetCheck"] = {"High": 0, "Since": list(current_date()), "Zips": [], "Sold": 0, "SoldMonth": None}
        if n > st["High"]:
            st["High"] = n
            name = diagnose(p, n, lim)
            if name:
                st["Zips"] = (st.get("Zips") or [])[-4:] + [name]
            log_message(p, "Fleet check: %s owns %d aircraft, more than the fleet limit of %d. The game goes on. %s"
                           "One aircraft per month, the weakest, is sold until the fleet is back at the limit." % (
                               player_name(p), n, lim,
                               ("A diagnosis is saved as saves/%s: please send it to Claude, so the cause can be found. " % name)
                               if name else ""))
        mi = current_month_index()
        if st.get("SoldMonth") != mi:
            if sell_weakest(p, n, lim):
                st["SoldMonth"] = mi
                st["Sold"] = st.get("Sold", 0) + 1


def busy(p):
    from . import policyfleet as POLF
    return POLF.trim_busy(p) | leaving(p)


def ranking(p):
    """the airline's aircraft from the weakest: last month's profit with its route's connecting revenue shared among the
    aircraft that flew it (Trim losers' measure). Aircraft another order is already selling or trading in are left out,
    and so are aircraft delivered this month (nothing to judge yet) while any other is left"""
    from . import policyfleet as POLF
    mi = current_month_index()
    last = POLF._month_aircraft(p, mi - 1, True)
    skip = busy(p)
    rows = []
    for a in A.aircraft_of(p):
        if a["Id"] in skip:
            continue
        new = month_index(a["Purchased"]) >= mi
        dep, prof = last.get(a["Id"], (0.0, 0.0))
        rows.append((new, prof, a["Id"], dep))
    rows.sort()
    return [(S.aircraft[aid], prof, dep, new) for new, prof, aid, dep in rows]


def sell_weakest(p, n, lim):
    rk = ranking(p)
    if not rk:
        return False
    a, prof, dep, new = rk[0]
    res = A.sell_aircraft(p, a["Id"])
    text = "sell %s %s (about %s; last month %s%s)" % (
        a["Type"], a["Id"], fmt_money(D.aircraft_sale_value(a["Id"])), fmt_money(prof),
        ", connecting passengers counted" if dep else ", flew nothing")
    why = "the airline owns %d aircraft, more than the fleet limit of %d: the fleet check sells the weakest aircraft, one a " \
          "month, until the fleet is back at the limit" % (n, lim)
    did = POL.log_decision(p, "Fleet check", "act", a["Id"], text, "queued" if res.startswith("Queued") else "not done: " + res, why)
    if res.startswith("Queued"):
        log_message(p, "Fleet check: %s owns %d aircraft (limit %d): %s." % (player_name(p), n, lim, text), why=did)
        return True
    return False


# ---------- the diagnosis ----------
def _date_tag():
    y, m, d = current_date()[:3]
    return "%04d_%02d_%02d" % (y, m, d)


def zip_dir():
    if ZIP_DIR:
        return ZIP_DIR
    from . import saveload as SL
    return SL.saves_directory(None)


def diagnose(p, n, lim, base=None):
    """writes the diagnosis zip; gives its file name, or None when it could not be written (logged). base: the name the
    C++ engine noted (to-do 452, step 6), when it played the day and Python writes the zip at the day's end"""
    from . import saveload as SL
    from .util import log_line
    base = base or "FleetCheck_%s_%s" % (_date_tag(), p)
    folder = zip_dir()
    tmp = tempfile.mkdtemp(prefix="fleetcheck_")
    try:
        os.makedirs(folder, exist_ok=True)
        SL.save_game(base, tmp, auto=True)
        name = base + ".zip"
        with zipfile.ZipFile(os.path.join(folder, name), "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(os.listdir(tmp)):
                z.write(os.path.join(tmp, f), "save/" + f)
            z.writestr("README.txt", readme(p, base))
            z.writestr("fleet_report.txt", report(p, n, lim))
            z.writestr("pending_lists.json", json.dumps(pending_lists(p), indent=1, default=str))
            z.writestr("decision_log.json", json.dumps(recent_decisions(p), indent=1, default=str))
            z.writestr("messages.json", json.dumps(recent_messages(p), indent=1, default=str))
        log_line("FLEET", "%s: %d aircraft, limit %d; diagnosis %s" % (player_name(p), n, lim, os.path.join(folder, name)))
        return name
    except OSError as e:
        log_line("PROBLEM", "fleet check: the diagnosis could not be saved: %s" % e)
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def readme(p, base):
    from . import BUILD
    return ("AirlineSim fleet check, build %s\n\n%s owned more aircraft than the fleet limit on %s.\n\n"
            "save/            the game as saved at the end of that day (load it as %s from a folder holding these files)\n"
            "fleet_report.txt how each aircraft over the limit came into the fleet\n"
            "pending_lists.json  the policy's pending replacements, failed replacements, fleet-mix trade-ins, closings,\n"
            "                 orders and queued actions\n"
            "decision_log.json   the airline's decision log for the last two months\n"
            "messages.json    the airline's messages for the last two months\n\n"
            "Send this zip to Claude so the cause can be found.\n" % (BUILD, player_name(p), date_string(current_date()), base))


def _origin(p, a):
    """how aircraft a came into the fleet, and whether what it was meant to replace is still here"""
    tag = a.get("Tag", "")
    if not tag:
        return "ordered with no replacement tag (an ordinary purchase: Order aircraft, Spend, Buy by hand, or a starting fleet)"
    kind, _, old = tag.partition("|")
    words = {"Replace": "a replacement ordered by Replace", "Hand": "a trade-in ordered by hand on the Fleet page",
             "Mix": "a Fleet mix trade-in",
             "Close": "a route-closing trade-in"}.get(kind, "tag " + kind)
    if not old:
        return words
    if old in S.aircraft and S.aircraft[old]["Owner"] == p:
        o = S.aircraft[old]
        return "%s for %s, which is STILL IN THE FLEET (%s, route %s): the pair counts twice" % (
            words, old, o["Type"], o["Route"] or "none")
    return "%s for %s, which has been sold" % (words, old)


def report(p, n, lim):
    out = io.StringIO()
    w = out.write
    w("%s (%s) on %s: %d aircraft owned, fleet limit %d, %d over.\n" % (player_name(p), p, date_string(current_date()), n, lim, n - lim))
    w("Orders not yet delivered: %d. Sales queued: %d.\n\n" % (len(A.orders_of(p)), len(A.queued_actions(p, "SellAircraft"))))
    fleet = sorted(A.aircraft_of(p), key=lambda a: (list(a["Purchased"]), a["Id"]), reverse=True)
    w("The %d newest aircraft, newest first (the cause is often older: see the next list):\n" % (n - lim))
    for a in fleet[:n - lim]:
        w("  %s %s delivered %s, route %s: %s\n" % (a["Id"], a["Type"], date_string(a["Purchased"]), a["Route"] or "none",
                                                  _origin(p, a)))
    pairs = [a for a in fleet if a.get("Tag", "").partition("|")[2] in S.aircraft
             and S.aircraft[a["Tag"].partition("|")[2]]["Owner"] == p]
    w("\nEvery delivered replacement whose old aircraft is still in the fleet (%d):\n" % len(pairs))
    for a in pairs:
        w("  %s %s delivered %s: %s\n" % (a["Id"], a["Type"], date_string(a["Purchased"]), _origin(p, a)))
    w("\nWhole fleet, newest first:\n")
    for a in fleet:
        w("  %s %-10s delivered %s route %-8s tag %s\n" % (a["Id"], a["Type"], date_string(a["Purchased"]), a["Route"] or "none",
                                                           a.get("Tag", "") or "-"))
    return out.getvalue()


def pending_lists(p):
    pl = S.players[p]
    return {"PolicyReplace": pl.get("PolicyReplace", []), "PolicyReplaceFailed": pl.get("PolicyReplaceFailed", {}),
            "PolicyMix": pl.get("PolicyMix", []),
            "PolicyClose": pl.get("PolicyClose", []),
            "Orders": [o for o in A.orders_of(p)],
            "Queue": [q for q in S.queue if q["Player"] == p],
            "FleetLimit": A.max_fleet(p), "Owned": owned(p)}


def recent_decisions(p):
    since = current_day() - LOG_DAYS
    return [e for e in POL.decision_log(p) if e.get("Day", 0) >= since]


def recent_messages(p):
    from .util import days_from_civil
    since = current_day() - LOG_DAYS
    return [m for m in S.messages if m["Player"] in (p, "ALL") and days_from_civil(m["Date"]) >= since]


def red_line(p):
    """the Game page's red line (and the top of the airline's own pages) while the airline is over the limit"""
    st = state(p)
    if not st:
        return ""
    return ("%s owns %d aircraft, more than the fleet limit of %d, since %s (most %d). The weakest aircraft is sold once a "
            "month until the fleet is back at the limit (%d sold so far)%s" % (
                player_name(p), owned(p), A.max_fleet(p), date_string(st["Since"]), st["High"], st.get("Sold", 0),
                ("; diagnosis saved as saves/%s: please send it to Claude" % st["Zips"][-1]) if st.get("Zips") else ""))
