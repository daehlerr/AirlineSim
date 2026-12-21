"""airlines.py -- player settings that take effect at once (type, name).

Split out of actions.py in build 38 (to-do 59).
"""
from .state import S
from .util import (log_message, player_name, gone_word, current_date, adjust_cash, fmt_money)


# =====================================================================
#  Player settings that take effect at once
# =====================================================================

def set_player_type(p, typ):
    if p not in S.players:
        return reject("unknown player")
    if typ not in ("Human", "Computer", "Inactive"):
        return reject("type must be Human, Computer or Inactive")
    if S.players[p].get("Bankrupt"):
        return reject("player is %s" % gone_word(p))
    joins = S.players[p]["Type"] == "Inactive" and typ != "Inactive" and joins_first_time_q(p)
    if typ != S.players[p]["Type"]:
        from . import policy as POL
        POL.on_type_change(p, typ)
    S.players[p]["Type"] = typ
    if typ != "Human":
        clear_selection(p)
    said = log_message(p, player_name(p) + " is now " + typ + ".")
    if joins:
        S.players[p]["Joined"] = list(current_date())
        if join_start() == "year":
            give_year_position(p)
    return said


# ---------- to-do 488 (Richard 29 Nov 2026): the start of an airline switched on during the game ----------
JOIN_CHOICES = ("game", "year")


def join_start():
    """JoinStart: "game" (an airline switched on from Inactive during the game starts with what it was given when the game
    started, as before) or "year" (with the starting position of the year it joins, as a new game started then)"""
    v = S.config.get("JoinStart") if isinstance(S.config, dict) else None
    return v if v in JOIN_CHOICES else "game"


def set_join_start(v):
    if v not in JOIN_CHOICES:
        return reject("choose game or year")
    S.config["JoinStart"] = v
    return ("An airline switched on during the game starts with %s." % (
        "the starting position of the year it joins: one new aircraft of that year's short-range type and the cash that "
        "buys five more, as a new game started then" if v == "year" else "what it was given when the game started"))


def joins_first_time_q(p):
    """the airline was Inactive when the game started and has never played: no route, no aircraft but those it was given
    at the start, none sold or lost, and not switched on before; and the game is past its first day"""
    from .util import days_from_civil
    start = list(S.config.get("StartDate") or [])
    k = int(p[1:]) - 1 if p[1:].isdigit() else -1
    rows = S.config.get("Players") or []
    if not (0 <= k < len(rows)) or rows[k].get("Type") != "Inactive" or S.players[p].get("Joined"):
        return False
    if not start or days_from_civil(current_date()) <= days_from_civil(start):
        return False
    if S.players[p].get("GoneAircraft") or any(r.get("Owner") == p for r in S.routes.values()):
        return False
    return all(list(a.get("Purchased") or []) == start for a in S.aircraft.values() if a["Owner"] == p)


def give_year_position(p):
    """the airline's starting aircraft (never flown) are replaced by one new aircraft of this year's short-range type at its
    home base, and its cash becomes the buying power of five more, as a game started this year would give"""
    from . import positions as POS, data as D
    from .fleet import replace_starting_fleet
    yr = current_date()[0]
    offered = D.offered_setting(S.config)
    typ = POS.era_type(yr, offered)
    cash = POS.era_cash(yr, "auto", typ, offered, count=1)
    home = replace_starting_fleet(p, typ)
    diff = cash - S.players[p]["Cash"]
    if abs(diff) >= 0.5:
        adjust_cash(p, diff, "StartingPosition", "Starting position of %d" % yr)
    return log_message(p, "%s joins with the starting position of %d: one new %s at %s and %s." % (
        player_name(p), yr, typ, home, fmt_money(cash)))


def set_player_name(p, name):
    if p in S.players:
        S.players[p]["Name"] = name
        return name
    return reject("unknown player")


# other boxes, imported last so the import cycle between them resolves (build 38)
from .actions import reject  # noqa: E402
from .rights import clear_selection  # noqa: E402
