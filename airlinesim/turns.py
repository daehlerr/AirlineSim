"""Build 74x (to-do 381, Richard 14 Nov 2026): Take turns, for a game with two or more human airlines.

With Take turns on, no player moves the clock for the others. Each human airline plays its turn and presses End my turn;
when every human airline has, the clock plays one turn's length (a day, a week, to the next 1st or 15th, or a month).
When the clock stops early (say, a human airline lost its pick in the monthly draft), only the airlines it stopped for owe
a turn (the ones that lost a pick; anything else stops it for all), and the clock then goes on to the same end.

The setting lives in the game (config "TakeTurns": {"On", "Length", "Until"}); each airline's turn in "TurnDone".
Owns: config TakeTurns, players TurnDone (state.WRITERS)."""
import time

from .state import S
from .util import (current_date, days_from_civil, civil_from_days, date_string, player_name, human_q, log_message,
                   add_months)

LENGTHS = ("day", "week", "half", "month")
LENGTH_LABELS = {"day": "a day", "week": "a week", "half": "to the next 1st or 15th", "month": "a month (to the next 1st)"}


def setting():
    return S.config.get("TakeTurns") or {}


def humans():
    """the human airlines that take turns: active, not bankrupt"""
    return [p for p in S.players if human_q(p) and not S.players[p].get("Bankrupt")]


def on_q():
    """Take turns is on and the game has two or more human airlines (with one, it does nothing)"""
    return bool(setting().get("On")) and len(humans()) >= 2


def length():
    x = setting().get("Length", "month")
    return x if x in LENGTHS else "month"


def set_take_turns(on, how="month"):
    """the Game page's setting; a new turn starts for everyone"""
    if how not in LENGTHS:
        how = "month"
    S.config["TakeTurns"] = {"On": bool(on), "Length": how, "Until": None}
    for p in S.players:
        S.players[p].pop("TurnDone", None)
    if on:
        return "Take turns is on: each human airline presses End my turn, and the clock moves %s when all have." % (
            LENGTH_LABELS[how])
    return "Take turns is off: any clock button moves the clock for every airline."


# build 75a (naive bots in a network game: "a page opened while waiting never updates"): when each airline ended its turn,
# wall-clock seconds, for the top bar (not saved: it says only how long the others have waited)
ENDED_AT = {}


def ended_ago(p):
    """seconds since p ended its turn (None: not ended, or ended before this run of the program)"""
    t = ENDED_AT.get(p)
    return (time.time() - t) if (t and done_q(p)) else None


def signature():
    """what changes when a turn moves on: the date and who has ended a turn (the waiting page compares it, build 75a)"""
    if not on_q():
        return ""
    return "%s|%s" % ("-".join(str(x) for x in current_date()), ",".join(p for p in humans() if done_q(p)))


def done_q(p):
    return bool(S.players.get(p, {}).get("TurnDone"))


def still_to_move():
    return [p for p in humans() if not done_q(p)]


def target(how=None):
    """the date the next turn plays to"""
    how = how or length()
    d = list(current_date())
    if how == "day":
        return civil_from_days(days_from_civil(d) + 1)
    if how == "week":
        return civil_from_days(days_from_civil(d) + 7)
    if how == "half":
        return [d[0], d[1], 15] if d[2] < 15 else add_months(d, 1) + [1]
    return add_months(d, 1) + [1]


def until():
    u = setting().get("Until")
    return list(u) if u else None


def days_to_play():
    """what the clock plays when the last airline ends its turn: the days left to a turn the clock stopped short of,
    else one turn's length (as the clock buttons' days: a number, "half" or "month")"""
    u = until()
    if u and days_from_civil(u) > days_from_civil(list(current_date())):
        return days_from_civil(u) - days_from_civil(list(current_date()))
    return {"day": 1, "week": 7, "half": "half", "month": "month"}[length()]


def end_turn(p):
    """p ends its turn. Returns (text, all_done)"""
    if p not in humans():
        return "Rejected: only a human airline takes turns", False
    if done_q(p):
        left = still_to_move()
        return ("%s has already ended its turn; waiting for %s." % (player_name(p), names(left)), not left)
    S.players[p]["TurnDone"] = True
    ENDED_AT[p] = time.time()
    left = still_to_move()
    if left:
        return "%s ended its turn; waiting for %s." % (player_name(p), names(left)), False
    return "%s ended its turn; every human airline has: the clock moves." % player_name(p), True


def take_back(p):
    if not done_q(p):
        return "Rejected: %s has not ended its turn" % player_name(p)
    S.players[p].pop("TurnDone", None)
    return "%s takes its turn back: play on, then press End my turn." % player_name(p)


def before_run():
    """the clock starts the turn: the date it plays to, and each airline's lost picks so far"""
    u = until()
    if not (u and days_from_civil(u) > days_from_civil(list(current_date()))):
        S.config["TakeTurns"]["Until"] = target()
    return {p: S.players[p].get("RightsLostN", 0) for p in humans()}


def after_run(lost_before):
    """the clock stopped: a new turn for every human airline, or, when it stopped short of the turn's end, a turn only
    for the airlines it stopped for (a lost draft pick), every one when it stopped for anything else"""
    u = until()
    short = bool(u) and days_from_civil(list(current_date())) < days_from_civil(u)
    hs = humans()
    if not short:
        S.config["TakeTurns"]["Until"] = None
        owe = hs
    else:
        owe = [p for p in hs if S.players[p].get("RightsLostN", 0) > lost_before.get(p, 0)] or hs
    for p in hs:
        if p in owe:
            S.players[p].pop("TurnDone", None)
        else:
            S.players[p]["TurnDone"] = True
    if short and len(owe) < len(hs):
        for p in hs:
            if p not in owe:
                log_message(p, "The clock stopped on %s for %s; your turn is kept as done, and the clock goes on to %s when "
                            "%s %s ended %s turn." % (date_string(list(current_date())), names(owe), date_string(u), names(owe),
                                                       "has" if len(owe) == 1 else "have", "its" if len(owe) == 1 else "their"))
    return owe


def names(ps):
    ps = [player_name(p) for p in ps]
    return ps[0] if len(ps) == 1 else ", ".join(ps[:-1]) + " and " + ps[-1] if ps else "nobody"


def state(viewer=None):
    """for the interface's header (and the top bar): {on, length, until, you_owe_turn, still_to_move, draft_order}"""
    from .rights import draft_order
    if not on_q():
        return {"on": False}
    return {"on": True, "length": length(), "plays_to": date_string(until() or target()),
            "you_owe_turn": bool(viewer in humans() and not done_q(viewer)),
            "still_to_move": [player_name(p) for p in still_to_move()],
            "ended": [{"airline": player_name(p), "seconds_ago": None if ended_ago(p) is None else round(ended_ago(p))}
                      for p in humans() if done_q(p)],      # build 75a
            "draft_order": [player_name(p) for p in draft_order()]}
