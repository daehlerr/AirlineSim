"""build 75 (to-do 386, Richard 14 Nov 2026: "go ahead with network play"): several people play one game over a network, each
in a browser of their own, through the same pages.

How it works
- The host starts the game with run.py --network (and --host 0.0.0.0 so that other computers can reach it). Every page
  then asks for a join code first. The host's code (printed in the terminal, kept in saves/netplay.json) opens the game
  as it always was: any airline, Game Admin, the game's setup. Each human airline has a code of its own; the host gives
  them out from the Game page (box Network play), as a code or as a link with ?join=CODE.
- A code is kept by the browser as a cookie (airlinesim_seat), so a person joins once. A script may send it in the
  header X-AirlineSim-Seat instead (the /api interface).
- A seat is what a code opens: the host's seat, or one airline's. An airline's seat plays only that airline: Acting as
  offers only it, and the game's setup (new game, load, save, the Game and Settings pages' switches, the clock buttons)
  is the host's. With Take turns on (Game page), End my turn is how a player moves the clock.
- Each seat has its own page state (web.UIState): the airline acted as, the status line, each page's last choices, the
  days box and the text size. A status line set by the clock (the end of a run, a stop) reaches every seat.

Nothing here changes the game itself: it only decides who may press what, and keeps each person's pages apart.
"""
import json
import os
import secrets
import threading
import time

from .state import S, ROOT
from . import util as U

FILE = os.path.join(ROOT, "saves", "netplay.json")
COOKIE = "airlinesim_seat"
HEADER = "X-AirlineSim-Seat"
HOST = "HOST"           # the seat of the host's code
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"    # no 0/O, 1/I: codes are read aloud and typed
STATE = {"on": False, "host": None, "codes": {}}  # codes: {airline id: code}
SEEN = {}               # seat -> (time, page) of its last request, for the host's box
CURRENT = threading.local()

# what an airline's seat may press: playing its airline (what the Game Admin may not do, web.ADMIN_BLOCKED), its turn,
# and its own page settings
PLAYER_ACTIONS = ("end_turn", "turn_back", "font", "beep", "keepwin", "rights_lost_seen", "idle_cash_seen", "outlook_type", "mini_region",
                  "route_study", "act_as", "act_as_no", "keep_question")


def on_q():
    return STATE["on"]


def new_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def _write():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"host": STATE["host"], "codes": STATE["codes"]}, f, indent=1)
        os.replace(tmp, FILE)
    except OSError:
        pass


def start(host_code=None, keep_file=True):
    """turns network play on for this run of the program: the host's code (given, kept from the last run, or new) and a
    code for each human airline; returns the host's code"""
    old = {}
    if keep_file and os.path.isfile(FILE):
        try:
            with open(FILE, encoding="utf-8") as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = {}
    STATE["on"] = True
    STATE["host"] = (host_code or old.get("host") or new_code()).strip().upper()
    STATE["codes"] = {k: v for k, v in (old.get("codes") or {}).items() if isinstance(v, str)}
    ensure_codes()
    return STATE["host"]


def stop():
    STATE["on"] = False
    SEEN.clear()


def ensure_codes():
    """a code for every human airline of the game (kept for an airline id across games and runs)"""
    changed = False
    for p in (U.player_ids() if S.players else []):
        if U.human_q(p) and not STATE["codes"].get(p):
            STATE["codes"][p] = new_code()
            changed = True
    if changed:
        _write()
    elif STATE["on"] and not os.path.isfile(FILE):
        _write()


def new_airline_code(p):
    """the host gives an airline a new code (the old one stops working; a browser that joined with it must join again)"""
    STATE["codes"][p] = new_code()
    _write()
    return STATE["codes"][p]


def canonical(code):
    """a code as typed (any case, spaces or a dash) as it is kept"""
    return (code or "").strip().upper().replace(" ", "").replace("-", "")


def seat_of(code):
    """the seat a code opens (HOST or an airline id), or None"""
    code = canonical(code)
    if not code:
        return None
    if secrets.compare_digest(code, STATE["host"] or ""):
        return HOST
    for p, c in STATE["codes"].items():
        if secrets.compare_digest(code, c) and p in S.players and U.human_q(p):
            return p
    return None


def cookie_code(header):
    """the code in a request's Cookie header, or None"""
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE:
            return v.strip()
    return None


def set_current(seat, page="", base=None):
    CURRENT.seat = seat
    CURRENT.base = base
    if seat is not None:
        SEEN[seat] = (time.time(), page)


def current():
    """the seat of the request this thread serves (None: no network play, or the clock's own thread)"""
    return getattr(CURRENT, "seat", None) if STATE["on"] else None


def base_url():
    """this game's address as the current request reached it ("http://host:port"), for the join links"""
    return getattr(CURRENT, "base", None) or ""


def seat_airline():
    """the airline of the current request's seat, or None (the host, or no network play)"""
    s = current()
    return s if s not in (None, HOST) else None


def refusal(f):
    """why an airline's seat cannot press this button (a status line), or None when it can"""
    p = seat_airline()
    if p is None:
        return None
    from . import web as W
    do = f.get("do", "")
    if do == "end_turn" and f.get("for") not in (p, None, ""):
        return "Rejected: only the host may end another airline's turn"
    if do == "act_as" and f.get("p") not in (p, None, ""):
        return "Rejected: in a network game you play only your own airline, %s" % U.player_name(p)
    if do in PLAYER_ACTIONS or do in W.ADMIN_BLOCKED:
        return None
    if do in ("advance", "stop", "start_by_hand"):
        return ("Rejected: in a network game the host moves the clock; with Take turns on (Game page), press End my turn "
                "and the clock moves when every airline has ended its turn")
    return "Rejected: in a network game only the host may do that (%s)" % do.replace("_", " ")


def seats_table():
    """the host's box: [{airline, name, code, last seen}]"""
    out = []
    for p in U.player_ids():
        if not U.human_q(p):
            continue
        seen = SEEN.get(p)
        out.append({"Airline": p, "Name": U.player_name(p), "Code": STATE["codes"].get(p, ""),
                    "LastSeen": (time.time() - seen[0]) if seen else None, "Page": seen[1] if seen else ""})
    return out
