"""web.py -- local web front end (the counterpart of GUI.wl), standard library only.

run.py starts it on http://localhost:8000 and opens the browser. Pages are rendered on the server as plain
HTML with forms; every button POSTs to /action, which calls the public game functions, keeps the result as
the status line and redirects back to the page (post/redirect/get). Selections (route, map region, report)
are query parameters; the acting player and the status line are kept in UI below (one local user).
The acting player, the last choices made on each page (its query), the days box, the save name and the text
size are also written to saves/ui_settings.json, so they are still the defaults after a restart. Details
(a traced flight, a traveller's story, the list of travellers, the aircraft to trace) open in a separate
window that stays until it is closed.

Pages, as in the Wolfram panel: Game (new game, save/load, players), Airports, Fleet, Routes, Airlines,
Auctions, Reports, Map, Messages, Log. Every action takes effect at the end of the current day, as in the game.
"""
import contextlib
import html
import http.server
import copy
import json
import os
import queue
import re
import sys
import threading
import time
import traceback
import urllib.parse

from .state import S, ROOT
from . import state as S_STATE
from . import BUILD
from . import util as U
from . import data as D
from . import actions as A
from . import pricing as PR
from . import weekly as WK
from . import taxes as TX
from . import regional as RG
from . import simulation as SIM
from . import saveload as SL
from . import tracking as T
from . import debugcheck as DBG
from . import policy as POL
from . import fleetcheck as FC
from . import market as MK
from . import ways as WY
from . import api as API
from . import panelworker as PW
from . import turns as TT
from . import netplay as NP

# build 72: the start page asks the way to play while none is chosen; the tests' web server turns it off (everything shown)
ASK_WAY = True
WAY_ASKED = {"run": False,     # to-do 258: the way to play has been asked since this run of the program began
             "pressed": False}  # to-do 415: a way was pressed (or given to run.py --play) since this run began


def way_pending():
    """to-do 415 (Richard 17 Nov 2026): the start page is still asking the way to play: no way has been pressed since the
    program started. The clock and page buttons are greyed out (with a written note) and refused, with a message, until one
    is. A network game's other seats are not held: the host chooses."""
    return bool(ASK_WAY and not WAY_ASKED["pressed"] and NP.seat_airline() is None)


WAY_FIRST = ("Rejected: choose a way to play first: press Classic, Enhanced Game or Analytical Tool on this page. The clock "
             "buttons and the pages work once a way is chosen.")
class UIState(dict):
    """build 75 (network play, netplay.py): the page state. Without network play, one dict, as always. With it, the keys of
    SEAT_KEYS belong to each seat (each person's browser): the request's thread names its seat (netplay.current()) and
    reads and writes that seat's values; the clock's own thread, and the tests, use the shared ones. A status line set
    outside any seat (the clock's end of a run) reaches every seat once."""
    SEAT_KEYS = ("player", "status", "err_seq", "pages", "ndays", "nunit", "font", "keepwin", "beep", "view", "admin", "act_ask",
                 "policy_retry", "study_pair", "outlook_type", "airport_sorts", "mini_region")

    def __init__(self, *a, **kw):
        dict.__init__(self, *a, **kw)
        self.seats = {}
        self.shared_seq = 0

    def _seat(self, k):
        if k not in self.SEAT_KEYS:
            return None
        from . import netplay as NP
        seat = NP.current()
        if seat is None:
            return None
        d = self.seats.get(seat)
        if d is None:
            d = self.seats[seat] = {kk: copy.deepcopy(dict.get(self, kk)) for kk in self.SEAT_KEYS if dict.__contains__(self, kk)}
            d["_seen"] = self.shared_seq
            if seat != NP.HOST:
                d["player"], d["admin"] = seat, False
                d["status"] = "You play %s in this network game." % U.player_name(seat) if seat in S.players else ""
        if k == "status" and d.get("_seen", 0) < self.shared_seq:
            d["_seen"] = self.shared_seq
            d["status"] = dict.get(self, "status")
        return d

    def __getitem__(self, k):
        d = self._seat(k)
        return d[k] if d is not None else dict.__getitem__(self, k)

    def get(self, k, default=None):
        d = self._seat(k)
        return d.get(k, default) if d is not None else dict.get(self, k, default)

    def __contains__(self, k):
        d = self._seat(k)
        return k in d if d is not None else dict.__contains__(self, k)

    def __setitem__(self, k, v):
        d = self._seat(k)
        if d is not None:
            if k == "status":
                d["_seen"] = self.shared_seq
            d[k] = v
        else:
            if k == "status":
                self.shared_seq += 1
            dict.__setitem__(self, k, v)

    def __delitem__(self, k):
        d = self._seat(k)
        if d is not None:
            del d[k]
        else:
            dict.__delitem__(self, k)

    def pop(self, k, *default):
        d = self._seat(k)
        return d.pop(k, *default) if d is not None else dict.pop(self, k, *default)

    def setdefault(self, k, default=None):
        d = self._seat(k)
        return d.setdefault(k, default) if d is not None else dict.setdefault(self, k, default)

    def shared(self, k, default=None):
        """the shared value, whoever asks (the settings kept between runs)"""
        return dict.get(self, k, default)


UI = UIState({"player": None, "status": "Actions take effect at the end of the current day; press Next day to see them.",
              "ndays": 30, "nunit": "days", "savename": "MyGame", "font": 14, "keepwin": True, "pages": {}, "beep": True})
# kept between runs (inside the game's own folder): the acting player, each page's last query, the days box, the save name
# the text size, whether old details windows stay open and the Players table (build 33a); the status line is not kept
SETTINGS_FILE = os.path.join(ROOT, "saves", "ui_settings.json")
# build 37 (to-do 63): claude_link dropped (the export no longer opens a thread); claude_exported is the question as last exported
SETTINGS_KEYS = ("player", "ndays", "nunit", "savename", "font", "keepwin", "pages", "airport_sorts", "mini_region", "players", "claude_question", "claude_exported", "beep",
                 "analysis_new", "seed_mode", "seed", "world", "world_seed_mode", "world_seed", "preset_last", "autosave",
                 "config_next", "route_advice",     # to-do 332: Route advice for new games; build 57 (to-do 48): the Settings page's changes for new games
                 "territory_mode",  # build 59 (item 16): the Territory column's Global or Regional
                 "outlook_type",    # build 62 (to-do 189): Route outlook, Projected with
                 "way",             # build 72: the way to play (ways.py)
                 "terr_limits",     # build 72: the Analytical Tool's fleet limit per territory, for new Regional games
                 "flow_mode", "flow_period", "flow_policies",   # build 74: Flow mode's switches, for new games
                 "aircraft_offered", "end_year",
                 "engine",          # to-do 452, step 6: "python" when the Settings page chose Python for the days
                 "cores",           # to-do 452: "one" when the Settings page chose one core for the C++ engine
                 "join_start")      # to-do 488: the start of an airline switched on during the game, for new games   # Richard 19 Nov 2026: the types ticked and the last year, kept between runs
# query keys that only open something once (a comparison, an editor) and are not kept as the page's default
TRANSIENT_KEYS = ("compare", "connedit", "saved", "why", "preview", "world", "world_seed",   # 74z: a preview is not kept
                  "world_seed_mode", "keep")     # to-do 550: the World box kept once, from the Game page's link
FONT_SIZES = (10, 28)
LOCK = threading.RLock()
# build 38 (Richard's 37.3): colours that stay apart for colour-blind viewers (the Okabe-Ito set: blue, vermillion, bluish
# green, reddish purple), and a symbol per airline so nothing is told by colour alone: player 1 x, 2 triangle, 3 +, 4 upside-down
PLAYER_COLORS = [(0.0, 0.447, 0.698), (0.835, 0.369, 0.0), (0.0, 0.620, 0.451), (0.800, 0.475, 0.655)]
PLAYER_SYMBOLS = ["x", "up", "plus", "down"]
SYMBOL_CHARS = {"x": "&#10005;", "up": "&#9651;", "plus": "+", "down": "&#9661;"}
PAGES = [("game", "Game"), ("combined", "Combined"), ("airports", "Airports"), ("routes", "Routes"), ("fleet", "Fleet"), ("policy", "Policy"), ("airlines", "Airlines"),
         ("auctions", "Auctions"), ("reports", "Reports"), ("map", "Map"), ("dashboard", "Dashboard"), ("tracking", "Tracking")]
# build 57 (to-do 149, Richard): the utilities in one Utilities menu at the end of the page list
UTILITY_PAGES = [("settings", "Settings"), ("messages", "Messages"), ("log", "Log"), ("compare", "Compare"), ("mail", "Mail"), ("deals", "Deals"),
                 ("sitemap", "Site map")]      # build 67 (to-do 215)

# build 48 (to-do 102): one key per page, in menu order (D, W, H, M, N and B are the clock's and the tables')
# build 104 (Richard 4 Dec 2026, manual item 3): the order of play, Airports, Routes, Fleet
# to-do 520 (Richard 7 Dec 2026): C Combined, S Settings (was C), and the clock's Stop is Q (was S)
PAGE_KEYS = {"game": "1", "combined": "c", "airports": "2", "routes": "3", "fleet": "4", "policy": "5", "airlines": "6", "auctions": "7",
             "reports": "8", "compare": "9", "map": "0", "dashboard": "k", "tracking": "t", "messages": "e", "log": "l", "settings": "s",
             "sitemap": "i", "mail": "o", "deals": "y"}

esc = html.escape


# ---------- settings kept between runs ----------
def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    if isinstance(d, dict):
        for k in SETTINGS_KEYS:
            # build 36a: a setting saved as null (never set in that run) keeps its default; it used to crash the Game page
            if d.get(k) is not None:
                UI[k] = d[k]
        # build 37: before build 37 the question was kept only when it was exported
        if "claude_exported" not in d and d.get("claude_question"):
            UI["claude_exported"] = d["claude_question"]
    if not isinstance(UI.get("pages"), dict):
        UI["pages"] = {}
    WY.set_way(UI.get("way"))       # build 72
    if UI.get("engine") == "python":
        from . import cppengine as ENG
        ENG.turn_on(False)          # to-do 452, step 6: the Settings page's choice, kept between runs
    if UI.get("cores") == "one":
        from . import cppengine as ENG
        ENG.set_cores(False)        # to-do 452: one core, chosen on the Settings page, kept between runs


def save_settings():
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: UI.shared(k) for k in SETTINGS_KEYS}, f, indent=1)     # build 75: never one seat's own
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass


# ---------- the Players table (build 33a): one table for the game in progress and the next new game ----------
PLAYER_TYPES = ("Human", "Computer", "Inactive")


def remembered_players():
    """the players last saved in the Players table, for the game started when the program starts and for new games;
    None when there are none (data/config.json then gives the players)"""
    ps = UI.get("players")
    if not isinstance(ps, list) or not ps:
        return None
    out = []
    for x in ps:
        if not isinstance(x, dict) or x.get("Type") not in PLAYER_TYPES:
            return None
        out.append({"Name": str(x.get("Name") or "Airline %d" % (len(out) + 1)), "Type": x["Type"],
                    "OptimizeEvery": max(0, _int(x.get("OptimizeEvery"), 0)),
                    "StartPolicy": POL.preset_alias(str(x.get("StartPolicy") or "")),
                    "Territory": str(x.get("Territory") or ""), "StrictCabotage": bool(x.get("StrictCabotage"))})
    # build 56b (to-do 161, Richard): never fewer rows than data/config.json has (a table kept from a game with fewer
    # airlines, such as Test_b48_world's three, used to leave no way to add the fourth back)
    for k in range(len(out) + 1, _config_rows() + 1):
        out.append(_default_row(k))
    return out


def _config_rows():
    """build 56b (to-do 161): the number of rows data/config.json's Players list has (4)"""
    try:
        return len(D.default_config().get("Players") or [])
    except Exception:
        return 0


def _default_row(k, name=None):
    """build 56b (to-do 161): row k of the Players table for an airline the game does not have: inactive, with
    data/config.json's name and months"""
    try:
        cps = D.default_config().get("Players") or []
    except Exception:
        cps = []
    c = cps[k - 1] if 0 < k <= len(cps) and isinstance(cps[k - 1], dict) else {}
    return {"Name": name or str(c.get("Name") or "Airline %d" % k), "Type": "Inactive",
            "OptimizeEvery": max(0, _int(c.get("OptimizeEvery"), 3)), "StartPolicy": "", "Territory": RG.INACTIVE,
            # build 72: the Analytical Tool ticks strict cabotage for a new airline (history); a row once set keeps its tick
            "StrictCabotage": WY.chosen() == "analytical"}


def extra_ids():
    """build 56b (to-do 161): the Players table's rows past the game's own airlines (P4 when the game has three): kept
    for new games only"""
    return ["P%d" % k for k in range(len(U.player_ids()) + 1, max(_config_rows(), len(U.player_ids())) + 1)]


def extra_row(x):
    """build 56b (to-do 161): the remembered row of an airline the game in progress does not have (default: inactive)"""
    k = int(x[1:])
    ps = UI.get("players") or []
    r = ps[k - 1] if 0 < k <= len(ps) and isinstance(ps[k - 1], dict) and ps[k - 1].get("Type") in PLAYER_TYPES else None
    if not r:
        return _default_row(k)
    return {"Name": str(r.get("Name") or "Airline %d" % k), "Type": r["Type"], "OptimizeEvery": max(0, _int(r.get("OptimizeEvery"), 0)),
            "StartPolicy": POL.preset_alias(str(r.get("StartPolicy") or "")), "Territory": _territory_for(r["Type"], str(r.get("Territory") or "")),
            "StrictCabotage": bool(r.get("StrictCabotage"))}


def remember_players(override=None, reset_extra=False):
    """keep the current game's players (one row replaced by override = (player, row)) as the Players table; build 56b
    (to-do 161): the rows past the game's airlines are kept, or made inactive (reset_extra, after a load)"""
    rows = []
    for x in U.player_ids():
        pl = S.players[x]
        # build 54b (to-do 141): the territory chosen in the Players table is kept (it was lost when a game started)
        rows.append(override[1] if override and override[0] == x else
                    {"Name": pl["Name"], "Type": pl["Type"], "OptimizeEvery": pl["OptimizeEvery"],
                     # build 72: a Classic game gives no policy at start; the table keeps the one chosen for the other ways
                     "StartPolicy": pl.get("StartPolicy", "") if WY.shown("players.policy") else _remembered_start(x), "Territory": _territory_for(pl["Type"], _remembered_territory(x)),
                     "StrictCabotage": _remembered_cabotage(x)})
    rows += [_default_row(int(x[1:]), extra_row(x)["Name"]) if reset_extra else extra_row(x) for x in extra_ids()]
    UI["players"] = rows
    save_settings()


def months_of(x):
    """the player's optimization months, counting a change waiting for the end of today"""
    qs = A.queued_actions(x, "Schedule")
    return qs[-1]["Args"]["Months"] if qs else S.players[x]["OptimizeEvery"]


def save_players(f):
    """the Players table: each airline's name, type and optimization months; applied to this game and kept for new games"""
    rows, said, heres = {}, [], {}
    for x in U.player_ids() + extra_ids():
        # build 56b (to-do 161): a row past the game's airlines is kept for new games only
        pl = S.players[x] if x in S.players else extra_row(x)
        name = " ".join(f.get("name_" + x, "").split()) or pl["Name"]
        typ = f.get("type_" + x, pl["Type"])
        months = _int(f.get("months_" + x), -1)
        # build 72: Classic is Route idle; Classic's table has no Policy at start, so the one remembered is kept
        start = POL.preset_alias(f.get("policy_" + x, pl.get("StartPolicy", "") if WY.shown("players.policy") or x not in S.players
                                       else _remembered_start(x)))
        # build 54 (to-do 128): the territory the airline gets in a new Regional game; build 54b (to-do 141): Global,
        # a territory or Inactive, which also decide the game type and the airline's type (RG.resolve, below)
        here = table_territory(x) if x in S.players else pl["Territory"]
        heres[x] = (here, _remembered_cabotage(x) if x in S.players else bool(pl.get("StrictCabotage")))
        terr = f.get("territory_" + x, here)
        if not RG.valid_choice(terr):
            return "Rejected: %s: no territory named %s (choose %s, or several territories joined by +)" % (
                name, terr, ", ".join(RG.choices()))
        if RG.territory_q(terr):
            terr = RG.JOIN.join(RG.parts(terr))
        if start and start not in POL.preset_names():
            return "Rejected: %s: no policy named %s" % (name, start)
        if typ not in PLAYER_TYPES:
            return "Rejected: %s: type must be Human, Computer or Inactive" % name
        if months < 0:
            return "Rejected: %s: give a whole number of months, 0 or more" % name
        # build 54b: when only the type changed, the type decides (Inactive <-> the territory Inactive), as on the page
        if typ != pl["Type"] and terr == here:
            terr = RG.INACTIVE if typ == "Inactive" else (RG.GLOBAL if terr == RG.INACTIVE else terr)
        cab = (f.get("cabotage_" + x) == "1") if ("cabotage_" + x) in f else (
            _remembered_cabotage(x) if x in S.players else bool(pl.get("StrictCabotage")))
        rows[x] = {"Name": name, "Type": typ, "OptimizeEvery": months, "StartPolicy": start, "Territory": terr,
                   "StrictCabotage": cab}
    xs = list(rows)
    for x, r in zip(xs, RG.resolve([rows[x] for x in xs])[1]):
        if rows[x]["Type"] == "Inactive" != r["Type"] and rows[x]["OptimizeEvery"] == 0:
            rows[x]["OptimizeEvery"] = {"Computer": 3, "Human": 1}[r["Type"]]     # made active by its territory
        rows[x]["Type"], rows[x]["Territory"] = r["Type"], r["Territory"]
    for x, row in rows.items():
        if x not in S.players:
            if row != extra_row(x):
                said.append("%s: kept for new games (not in this game)" % row["Name"])
            continue
        pl, done = S.players[x], []
        # build 43 (to-do 79): the policy each new game starts with for this airline
        if row["StartPolicy"] != pl.get("StartPolicy", "") and WY.shown("players.policy"):
            pl["StartPolicy"] = row["StartPolicy"]
            done.append("new games start with the policy %s" % (row["StartPolicy"] or "of its type (%s)" % (
                "Computer" if row["Type"] == "Computer" else "Off")))
        # to-do 531 (Richard 8 Dec 2026: set in Nov 1947, Player 1's $5.8M sat idle a year, as the setting applied only
        # to new games): during a game under way, an airline with no policy in force takes its Policy at start now as
        # well, also when the table is saved again unchanged (his save already had Computer as Policy at start)
        if row["StartPolicy"] and pl.get("Policy") is None and not pl.get("Bankrupt") and SIM.game_loaded_q() \
                and not game_not_begun_q() and WY.shown("players.policy"):
            txt = POL.preset_text(row["StartPolicy"])
            res = POL.set_policy_text(x, txt, {}, strict=True) if txt is not None else "Rejected"
            if not str(res).startswith("Rejected") and S.players[x].get("Policy") is not None:
                done.append("it had no policy in force, so %s is in force in this game now" % row["StartPolicy"])
        if row["Name"] != pl["Name"]:
            A.set_player_name(x, row["Name"])
            done.append("name")
        if pl.get("Bankrupt"):
            if row["Type"] != pl["Type"] or row["OptimizeEvery"] != months_of(x):
                done.append("kept for new games (bankrupt in this game)")
        else:
            if row["Type"] != pl["Type"]:
                res = A.set_player_type(x, row["Type"])
                if str(res).startswith("Rejected"):
                    return res
                done.append(row["Type"])
            if row["OptimizeEvery"] != months_of(x):
                res = A.set_optimization_schedule(x, row["OptimizeEvery"])
                if str(res).startswith("Rejected"):
                    return res
                done.append("optimizes every %d month(s) from the end of today" % row["OptimizeEvery"] if row["OptimizeEvery"]
                            else "no automatic optimization from the end of today")
        # build 68a (Richard 9 Nov 2026): a territory or strict cabotage ticked is named too (it said "nothing changed")
        later = "" if game_not_begun_q() else " (for new games)"
        if row["Territory"] != heres[x][0] and RG.INACTIVE not in (row["Territory"], heres[x][0]):
            done.append("territory %s%s" % (
                "none" if row["Territory"] == RG.GLOBAL else row["Territory"].replace(RG.JOIN, " + "), later))
        if row["StrictCabotage"] != heres[x][1]:
            done.append("strict cabotage %s%s" % ("on" if row["StrictCabotage"] else "off", later))
            # build 71 (to-do 235, Richard 9 Nov 2026: found on for all four airlines, never ticked): every change is logged
            U.log_line("PANEL", "Players table: %s strict cabotage %s (was %s)%s" % (
                row["Name"], "on" if row["StrictCabotage"] else "off", "on" if heres[x][1] else "off", later))
        if done:
            said.append("%s: %s" % (row["Name"], ", ".join(done)))
    UI["players"] = [rows[x] for x in U.player_ids() + extra_ids()]
    save_settings()
    return "Players saved. " + "; ".join(said) + "." if said else "Players: nothing changed."


def game_not_begun_q():
    """build 57b (Richard): the game in progress has not begun; build 67 (to-do 217, Richard): not started, that is no
    progress button (Next day, Next week, Next 1st/15th, Next month, days) pressed yet (simulation.started_q)"""
    return isinstance(S.config, dict) and SIM.game_loaded_q() and not SIM.started_q()


def setup_undo_count():
    """build 67 (to-do 217): what setting the unstarted game up again would undo: the human airlines' purchases and orders
    queued today, and their bids"""
    humans = {x for x in U.player_ids() if S.players[x]["Type"] == "Human"}
    return (sum(1 for q in S.queue if q.get("Player") in humans)
            + sum(1 for a in S.auctions for b in (a.get("Bids") or {}) if b in humans))


REGIONAL_MISSING = "Rejected: Start new game: a Regional game needs at least one territory ticked for "
SETUP_WORDS = "not started yet: it starts when you press Next day, Next week, Next 1st/15th, Next month or days"


def setup_again(res, confirmed=False):
    """build 67 (to-do 217, Richard): the game is not started and a change only a new game can take was made (Players
    table, Global/Regional, aircraft types): set the game up again with it. When the human airlines have already bought or
    ordered something today, ask first (the Game page's Set up again button, confirmed=True)"""
    n = setup_undo_count()
    if n and not confirmed:
        UI["setup_pending"] = True
        return res + (" The game is not set up again yet: you bought, ordered or bid %d time%s today, which setting it up again "
                      "would undo. On the Game page press Set up again and undo, or start playing to keep the game as it "
                      "is." % (n, "" if n == 1 else "s"))
    UI.pop("setup_pending", None)
    UI.pop("types_unapplied", None)
    res2 = do_action({"do": "new_game", "setup_again": "1", "home": home_choice(), "end": str(S.config["EndDate"][0]),
                      "question_action": "keep", "question": UI.get("claude_question") or ""})
    if res2.startswith(REGIONAL_MISSING):
        # build 68 (to-do 221, Richard): a Regional game being set up with a territory still to tick is a step not yet
        # done, not an error: a plain note, and the game stays as it was until the last territory is ticked
        names = res2[len(REGIONAL_MISSING):].split(": tick one")[0]
        return res + (" Still to do for the Regional game: tick a territory for %s (or make %s Inactive, or choose Global "
                      "above the Territory column); the game is set up again once every active airline has one." % (
                          names, "it" if " and " not in names else "them"))
    if res2.startswith("Rejected"):
        return res + " " + res2
    if res2.startswith("New game started: "):
        res2 = res2[len("New game started: "):]
    return res + " Set up again for the game (%s): %s" % (SETUP_WORDS, res2)


def start_settings_changed(before, after):
    """build 57b: the Players table changed in what only a new game takes: an airline's policy at start, its territory, or
    the type of an airline the game does not have"""
    def key(rows):
        out = []
        for k, r in enumerate(rows, start=1):
            x = "P%d" % k
            out.append((r.get("StartPolicy") or "", r.get("Territory") or "", r.get("Type") if x not in S.players else "",
                        bool(r.get("StrictCabotage"))))
        return out
    return key(before) != key(after)


def _remembered_cabotage(x):
    """build 59 (answer H): the Players table's Strict cabotage box for airline x"""
    k = int(x[1:]) if x[1:].isdigit() else 0
    ps = UI.get("players") or []
    return bool((ps[k - 1] if 0 < k <= len(ps) and isinstance(ps[k - 1], dict) else {}).get("StrictCabotage"))


def _remembered_start(x):
    """build 72: the Players table's Policy at start remembered for airline x"""
    k = int(x[1:]) if x[1:].isdigit() else 0
    ps = UI.get("players") or []
    return POL.preset_alias(str((ps[k - 1] if 0 < k <= len(ps) and isinstance(ps[k - 1], dict) else {}).get("StartPolicy") or ""))


def _remembered_territory(x):
    """the territory remembered in the Players table for airline x (P1, P2, ...): Global, a territory or Inactive, or ""
    (none chosen yet: Global)"""
    k = int(x[1:]) if x[1:].isdigit() else 0
    ps = UI.get("players") or []
    return str((ps[k - 1] if 0 < k <= len(ps) and isinstance(ps[k - 1], dict) else {}).get("Territory") or "")


def territory_mode():
    """build 59 (item 16, Richard 5 Nov): the Territory column's choice, Global (the default the first time) or Regional,
    remembered between runs; build 72: Global in Classic, which has no territories (a note says so when the table is Regional)"""
    return "Regional" if UI.get("territory_mode") == "Regional" and WY.shown("players.territory") else "Global"


def moded(players):
    """the Players table's rows as the next new game takes them: under Global every active airline is Global (the ticks
    are kept, hidden, for the next Regional game)"""
    if territory_mode() == "Regional":
        return players
    return [dict(r, Territory=RG.INACTIVE if (r.get("Territory") == RG.INACTIVE or r.get("Type") == "Inactive") else RG.GLOBAL)
            for r in players]


def regional_missing(players):
    """build 59 (item 16): under Regional every active row needs a territory ticked: the names of those that have none"""
    if territory_mode() != "Regional":
        return []
    return [r.get("Name") or "Airline %d" % k for k, r in enumerate(players, start=1)
            if r.get("Type") != "Inactive" and not RG.territory_q(r.get("Territory") or "")]


def new_game_players(players):
    """build 54b (to-do 141): (game type, the players for SIM.new_game) from the Players table: the territories decide
    (build 59: under Global, no territories). Build 72: Classic gives the human airlines no policy at start (they play by
    hand), and strict cabotage only where the way shows its box (the Analytical Tool)"""
    players = [dict(r) for r in players]
    for r in players:
        if not WY.shown("players.policy") and r.get("Type") == "Human":
            r["StartPolicy"] = ""
        if not WY.shown("players.strict"):
            r["StrictCabotage"] = False
    gt, rows, _ = RG.resolve(moded(players))
    return gt, rows


def test_seed():
    """build 72: a fixed seed for testing: run.py --seed N for this run, else TestSeed in data/config.json (null: none);
    (seed, where it comes from) or (None, "")"""
    if WY.test_seed():
        return WY.test_seed(), "the command line"
    v = D.default_config().get("TestSeed")
    return (max(1, int(v)), "data/config.json") if isinstance(v, int) and not isinstance(v, bool) and v > 0 else (None, "")


def unstarted_world_seed():
    """to-do 368 (naive bot D2, 14 Nov 2026): the world seed of the game in progress while it has not begun (no day played),
    when that world was dealt from the clock; else None. Start new game pressed again before day one (another home base,
    say) deals that same world, whose markets the Home base list shows, instead of a new one"""
    w = UI.get("unstarted_world_seed")
    if w and S.clock and not S.clock.get("Started") and S.config.get("WorldSeed") == w:
        return w
    return None


def new_game_seeds():
    """build 72: (seed, world seed) for SIM.new_game. A test seed overrides both in every way; Play this seed again gives
    the game's own two once; Classic and Enhanced take new ones from the clock for every game; the Analytical Tool (and no
    way chosen: the tests) as the seed boxes say"""
    ts, _ = test_seed()
    rp = UI.pop("replay_seeds", None)
    if rp:
        return "replay:%d" % rp[0], rp[1]
    if ts:
        return "test:%d" % ts, ts
    if not WY.shown("game.seeds"):
        if UI.get("way_seed"):          # to-do 249: the Way to play page's fixed seed
            # to-do 324 (13 Nov 2026, naive-bot tests): the world seed too, as a test seed does, so "always N" plays the same
            # shuffled world again (until build 74h the world seed came from the clock)
            return int(UI["way_seed"]), int(UI["way_seed"])
        # build 74h (to-do 317): the world seed drawn from the clock when the Game page showed its markets (next_world_seed)
        # to-do 341 (13 Nov 2026, naive-bot tests): read here, and given up only once a game has started with it (do_action
        # new_game), so a refused start or a set-up-again game (Players saved) does not use up the seed of the markets shown
        return "random", unstarted_world_seed() or UI.get("next_world_seed") or "random"
    return ("random" if UI.get("seed_mode") == "random" else UI.get("seed"),
            (unstarted_world_seed() or UI.get("next_world_seed") or "random") if UI.get("world_seed_mode") == "random"
            else UI.get("world_seed"))


def next_world_seed():
    """build 74h (to-do 317, Richard 13 Nov 2026: market size beside every home choice in a shuffled world): the world seed
    the next new game will take, as new_game_seeds gives it. One that comes from the clock is drawn now and kept until a
    game starts with it, so the markets the Game page shows are the ones the game is dealt"""
    ts, _ = test_seed()
    if ts:
        return int(ts)
    if not WY.shown("game.seeds"):
        if UI.get("way_seed"):
            return int(UI["way_seed"])
    elif UI.get("world_seed_mode") != "random":
        return int(UI.get("world_seed") or new_game_config().get("WorldSeed", 1))
    if unstarted_world_seed():
        return int(unstarted_world_seed())        # to-do 368
    if not UI.get("next_world_seed"):
        UI["next_world_seed"] = SIM.clock_seed()
    return int(UI["next_world_seed"])


def offered_types():
    """build 72: the aircraft types a new game offers: as ticked (Enhanced Game and Analytical Tool), or the standard set
    (Classic, which has no box for them)"""
    return UI.get("aircraft_offered") if WY.shown("game.types") else None


def start_plan(players, gt, end_year=None, start=None, position=None):
    """build 57 (to-do 162): the starting position a new game would have, checked (positions.plan): the position chosen
    (its date, or the Start date box's when it has none) or only the Start date box. ValueError says what is wrong."""
    from . import positions as POS
    c = new_game_config()
    c["GameType"] = gt
    if end_year:
        c["EndDate"] = [int(end_year), 12, 31]
    if offered_types() is not None:
        want = set(offered_types()) | set(D.required_types(c))      # build 57a: the starting types always
        c.setdefault("Aircraft", {})["Offered"] = [t for t in D.catalogue() if t in want]
    start = UI.get("start_date") if start is None else start
    position = UI.get("start_position", "") if position is None else position
    if not WY.shown("game.start_date"):
        start = None
    if not WY.shown("game.start"):
        # build 72: Classic has no starting positions; to-do 427 (Richard 19 Nov 2026): it has its own start date, and a
        # start after 1946 gives the Enhanced Game's start (five era aircraft's worth of cash, aircraft at start auto)
        position = ""
    if position:
        text = POS.read_text(position)
        if text is None:
            raise ValueError("no starting position named %s (choose one under Starting positions)" % position)
        pos = POS.parse(text)
        pos["Name"] = pos["Name"] or position
        if pos["Date"] is None and start:
            pos["Date"] = POS._date(start)
    else:
        pos = POS.standard(POS._date(start) if start else None)
    if pos.get("Count") is None and str(UI.get("start_fleet") or "auto") != "auto" and WY.shown("game.start"):
        pos["Count"] = int(UI.get("start_fleet"))     # build 58 (to-do 172): the Aircraft at start box
    return POS.plan(pos, c, players, RG._fill(players, gt == "Regional"))


def position_action(do, f):
    """build 57 (to-do 162): the Starting positions box's buttons"""
    from . import positions as POS
    name = f.get("name", "").strip()
    if do == "position_show":
        UI["position_edit"], UI["position_draft"] = name, None
        save_settings()
        return "Starting position %s shown." % name if name else "No starting position saved yet."
    if do == "position_delete":
        UI["position_draft"] = None
        if UI.get("start_position") == name:
            UI["start_position"] = ""
        save_settings()
        return "Starting position %s deleted." % name if POS.delete(name) else "Rejected: no starting position named %s." % name
    if do == "position_from_game":
        bad = POS.save_text(name, POS.from_game(name))
        if bad:
            return "Rejected: " + bad
        UI["position_edit"], UI["position_draft"] = name, None
        save_settings()
        return "Saved the game in progress as starting position %s (positions/%s.txt); choose it under Start a new game." % (name, name)
    text = f.get("text", "")
    UI["position_draft"] = text          # kept on the page, also when it has a mistake
    save_settings()
    try:
        pos = POS.parse(text)
        ps = remembered_players() or D.default_config()["Players"]
        gt, ps = new_game_players(ps)
        start = POS._date(UI.get("start_date")) if UI.get("start_date") else None
        if pos["Date"] is None and start:
            pos["Date"] = start
        c = new_game_config()
        c["GameType"] = gt
        if UI.get("aircraft_offered") is not None:
            want = set(UI.get("aircraft_offered")) | set(D.required_types(c))      # build 57a: the starting types always
            c.setdefault("Aircraft", {})["Offered"] = [t for t in D.catalogue() if t in want]
        pl = POS.plan(pos, c, ps, RG._fill(ps, gt == "Regional"))
    except ValueError as e:
        return "Rejected: starting position: %s." % e
    said = POS.describe(pl) or "the standard start"
    if do == "position_check":
        return "Starting position is fine (with today's Players table): %s." % said
    nm = pos["Name"] or name
    bad = POS.save_text(nm, text)
    if bad:
        return "Rejected: " + bad
    UI["position_edit"], UI["position_draft"] = nm, None
    save_settings()
    return "Saved starting position %s (positions/%s.txt): %s." % (nm, nm, said)


LAST_LEFT = {}     # road-trip test (Richard 19 Nov 2026): the game saved last before the program started, to go on with


def note_last_game():
    """at the program's start (run.py), before the default game is made: the save written last, by the wall clock (a
    monthly Auto_ save, a start save or one the player named), so the Way to play page can offer to go on with it"""
    LAST_LEFT.clear()
    names = SL.saved_games()
    if not names:
        return None
    name = max(names, key=lambda g: (SL._saved_at(None, g), g))
    try:
        with open(SL.save_file_name(None, name, "clock"), encoding="utf-8") as fh:
            date = json.load(fh).get("Date")
        LAST_LEFT.update(name=name, date=U.date_string(date) if date else "",
                         saved=time.strftime("%d %b %Y %H:%M", time.localtime(SL._saved_at(None, name))))
    except (OSError, ValueError, TypeError):
        LAST_LEFT.clear()
    return LAST_LEFT.get("name")


def start_default_game():
    """the game the program starts with: the remembered Players table, or data/config.json's players"""
    ps = remembered_players()
    gt, ps = new_game_players(ps) if ps else ("Classic", None)
    # build 57 (to-do 162): the remembered start date (a starting position only when Start new game is pressed)
    plan = None
    if UI.get("start_date"):
        try:
            plan = start_plan(ps or D.default_config()["Players"], gt, position="")
        except ValueError:
            plan = None
    seed, wseed = new_game_seeds()
    ey = UI.get("end_year")
    SIM.new_game(config=new_game_config(), players=ps, seed=seed, world=UI.get("world"), world_seed=wseed, game_type=gt, aircraft=offered_types(), position=plan,
                 end_date=[ey, 12, 31] if isinstance(ey, int) and ey > 1946 else None)
    if UI.get("analysis_new") is False:
        from . import analysis as AN
        AN.set_on(False)


def remembered_query(name, query):
    """a page opened without a query gets the one it had last time; a page opened with one keeps it for next time.
    Build 74v (to-do 379, multiplayer bots: Try a route and Reports opened on another human's last search): with two or
    more human airlines each airline keeps its own (name@P2)"""
    pages = UI.setdefault("pages", {})
    if sum(1 for p in S.players if U.human_q(p)) > 1 and UI.get("player"):
        name = "%s@%s" % (name, UI["player"])
    if query and "only" in dict(urllib.parse.parse_qsl(query)):
        # to-do 528: a part of a page shown on its own (the Route outlook window, a Dashboard panel) is not the page's
        # place: kept, it made the Routes page open as the bare outlook, without its Work it out again button
        return query
    if query:
        # to-do 520: the Combined page does not keep a route tried (its answer opens in a box, which would open again
        # every time the page is opened)
        drop = TRANSIENT_KEYS + (("try",) if name.split("@")[0] == "combined" else ())
        keep = urllib.parse.urlencode([(k, v) for k, v in urllib.parse.parse_qsl(query, keep_blank_values=True) if k not in drop])
        if pages.get(name) != keep:
            pages[name] = keep
            save_settings()
        return query
    kept = pages.get(name, "")
    # one kept by build 105 or 105a (to-do 528) is dropped
    return "" if "only" in dict(urllib.parse.parse_qsl(kept)) else kept


# ---------- small helpers ----------
def rgb(c, k=1.0):
    return "rgb(%d,%d,%d)" % tuple(int(round(255 * x * k)) for x in c)


def color_of(p):
    k = S.players[p].get("Color", 1)
    return PLAYER_COLORS[(k - 1) % len(PLAYER_COLORS)]


def symbol_of(p):
    k = S.players[p].get("Color", 1)
    return PLAYER_SYMBOLS[(k - 1) % len(PLAYER_SYMBOLS)]


def svg_symbol(kind, cx, cy, r, stroke, width=1.5):
    """an unfilled airline symbol (build 38): x, + , a triangle pointing up or down, about 2r across"""
    if kind == "x":
        d = "M%.1f,%.1fL%.1f,%.1fM%.1f,%.1fL%.1f,%.1f" % (cx - r, cy - r, cx + r, cy + r, cx - r, cy + r, cx + r, cy - r)
    elif kind == "plus":
        q = r * 1.2
        d = "M%.1f,%.1fL%.1f,%.1fM%.1f,%.1fL%.1f,%.1f" % (cx - q, cy, cx + q, cy, cx, cy - q, cx, cy + q)
    else:
        h = r * 1.15 * (1 if kind == "up" else -1)
        d = "M%.1f,%.1fL%.1f,%.1fL%.1f,%.1fZ" % (cx, cy - h, cx + abs(h), cy + h * 0.75, cx - abs(h), cy + h * 0.75)
    return '<path d="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-linejoin="round"/>' % (d, stroke, width)


def symbol_icon(p, stroke="currentColor", size=12):
    """airline p's symbol as a small inline picture, for legends and tables"""
    return '<svg width="%d" height="%d" class="legend-line" aria-label="%s">%s</svg>' % (
        size, size, esc(U.player_name(p)), svg_symbol(symbol_of(p), size / 2.0, size / 2.0, size * 0.32, stroke, 1.6))


def admin_q():
    """build 34 (to-do 22): the Game Admin looks at any airline (computers and bankrupt airlines too) and takes no turns"""
    return bool(UI.get("admin"))


WY.set_admin_check(admin_q)     # build 75g: the Game Admin sees the Log page in every way


def ensure_player():
    if admin_q():
        v = UI.get("view")
        if v not in S.players:
            UI["view"] = v = U.player_ids()[0]
        return v
    p = UI.get("player")
    # build 55 (to-do 152, Richard): a computer airline may be acted as too (to try its policy or step in by hand)
    if p not in S.players or not (U.human_q(p) or U.computer_q(p)):
        humans = [q for q in U.player_ids() if U.human_q(q)]
        UI["player"] = humans[0] if humans else U.player_ids()[0]
        save_settings()
    return UI["player"]


def opt(value, label, selected=False):
    return '<option value="%s"%s>%s</option>' % (esc(str(value)), " selected" if selected else "", esc(str(label)))


def select(name, options, current=None, attrs=""):
    """options: list of (value, label)"""
    return '<select name="%s" %s>%s</select>' % (name, attrs, "".join(opt(v, l, str(v) == str(current)) for v, l in options))


def buy_rights_both(p, first, second):
    """build 104c (to-do 519): the Airports page's two open choice lists in one form; either button queues what both
    lists hold, the first choice before the second. A refused first choice queues no second choice (it would be bought
    as the only one)"""
    if not first and not second:
        return "Choose an airport first."
    if not first:
        return A.buy_landing_rights(p, second, second=True)
    r1 = A.buy_landing_rights(p, first)
    if not second:
        return r1
    if r1.startswith("Rejected"):
        return r1 + " (so your second choice, %s, was not queued either)" % second
    r2 = A.buy_landing_rights(p, second, second=True)
    if r2.startswith("Rejected"):
        return r2 + " (your first choice was queued: %s)" % r1
    return r1 + ". " + r2


def hidden(name, value):
    return '<input type="hidden" name="%s" value="%s">' % (name, esc(str(value)))


def button(do, label, back, fields="", confirm=None, cls="", attrs=""):
    """a one-button form posting an action"""
    oc = ' onsubmit="return confirm(\'%s\')"' % esc(confirm) if confirm else ""
    return ('<form method="post" action="/action" class="inline"%s>%s%s%s<button class="%s" %s>%s</button></form>'
            % (oc, hidden("do", do), hidden("back", back), fields, cls, attrs, esc(label)))


def pop(href, label, window="details"):
    """a link that opens in a separate window, which stays until it is closed"""
    return '<a href="%s" class="pop" data-win="%s">%s</a>' % (esc(href), window, esc(label))


MONEY_KEYS = {"Refund if cancelled", "Projected profit per month", "Last month's profit", "Cash", "NetWorth", "Revenue", "Cost", "Profit", "SaleValue", "Amount", "Price", "Paid", "Rights price",
              "Flying cost", "Departure fees", "Handling", "Ownership", "Expenses", "Bank bid", "Mail pay",
              "Connecting revenue", "Profit with connecting", "Profit last month",
              # to-do 360: the net worth parts on the All airlines report
              "Aircraft at sale value", "Orders at refund value", "Landing rights at bank bid", "Income tax owed"}


def fmt_cell(key, v):
    """formatCell of Reports.wl"""
    if v is None:
        return "-"
    if isinstance(v, str):
        return v
    if isinstance(v, bool):
        return str(v)
    if key == "Date" and isinstance(v, list):
        return U.date_string(v)
    if not U.is_num(v):
        return str(v)
    if "LF" in key or key in ("LoadFactor", "PassengerShare", "AirportShare", "PeopleShare"):
        return U.fmt_pct(v)
    if key == "ServiceScore":
        return "%.2f" % v
    if key in MONEY_KEYS:
        return U.fmt_money(v)
    if key in ("First", "Economy", "Cargo", "Ref. economy") and not isinstance(v, int):
        return ("$%.2f" % v) if abs(v) < 100 else U.fmt_money(v)
    if key == "Hours":
        return U.fmt_num(v, 1)
    if key in ("Hours over nonstop",):
        return U.fmt_num(v, 1)
    return U.fmt_num(v)


# build 36 (to-do 44): hover tips on column headings, from the how-it-works manual (sections 8 to 10)
HEADER_TIPS = {
    # build 75k (Richard 17 Nov 2026)
    "One more aircraft adds per month": "what one more aircraft of the row's type would add to the route's projected profit per month, with the aircraft on it now; minus: it would lose that; the green row (\u25b2) of each type has the largest",
    # build 75g (Richard 15 Nov 2026): the Route outlook's sortable count
    "Aircraft to add (minus: too many)": "the most profitable number of aircraft less those on the route now: 2 = two more would earn more, -2 = two fewer would; click to sort, again to reverse",
    # build 74q (naive bot A2): the All airlines report
    "Market": "people (thousands) times their income to the power 1.5; 1,000 = a million people at the 1946 US income",
    "Pending": "airports whose landing rights the airline has bought but cannot use yet (the wait after buying)",
    # demand by trip (section 9)
    "Wanted": "travellers whose first choice was this trip at your fare",
    "Flew": "travellers it carried",
    "No seat": "of those who wanted it, the ones turned away because no seat was left for them",
    "No seat %": "No seat as a share of Wanted; high on a nonstop trip means more seats or flights would sell",
    "From full flights": "travellers carried here after finding their first choice full",
    "Other airline": "the market's travellers who chose another airline, shared among your offers on the market",
    "Stayed home": "the market's travellers put off by the fare and travel time, shared the same way",
    # comparing traced aircraft (section 8)
    "Departures": "how often it flew the leg while traced",
    "Days it left": "on which days it flew the leg",
    "Same day as another": "departures on a day when another compared aircraft also flew the leg; they split that day's travellers",
    "Already on board": "through passengers who stayed on from an earlier stop",
    "Changed planes here": "connecting passengers who came in on another aircraft",
    "LoadFactor": "share of seats filled",
    "Load factor": "share of seats filled",
    "Cargo": "cargo in 100 kg",
    # Regional game (build 54, to-do 128)
    "PassengerShare": "passengers the airline carried on trips starting in its territory, over the last 12 months, as a share of "
                      "the would-be travellers between its territory's airports",
    "AirportShare": "share of its territory's open airports that its routes call at",
    "PeopleServed": "thousands of people living at the airports where the airline has at least one scheduled departure, "
                    "each airport counted once (build 62, to-do 200)",
    "PeopleShare": "PeopleServed as a share of the population of the airline's territory (Regional game) or of the world",
    "ServiceScore": "PassengerShare in percent x AirportShare in percent / annual cost in millions (operating costs plus depreciation, last 12 months): "
                    "higher is better service for the money",
    # route outlook (section 10)
    "Aircraft now": "your aircraft on the route",
    "Competitors' aircraft": "other airlines' aircraft on routes that fly any of this route's city pairs",
    "Total": "your aircraft plus the competitors'",
    "Projected profit per month": "this month's demand at the route's fares now, with the aircraft on it now (or one aircraft of the best "
                                "type if it has none): revenue less handling, flying, departure fees and ownership; an upper estimate",
    "Last month's profit": "the route's result last month less one month's ownership of the aircraft on it now",
    "Best share of your fleet": "how many of your aircraft belong here: your fleet given out one at a time, each where it adds most "
                                "profit. It is relative: 0 means a better route exists for each of your aircraft, not that the route is full",
    "Most aircraft still in profit": "the most aircraft the route could have with its projected profit still above zero",
}


def table(rows, keys=None, raw=(), filters=False, paged=False):
    """rows: list of dicts -> HTML table; keys in `raw` hold HTML already. A long table sits in a box about two thirds of the
    window high with its own scroll bar and a heading row that stays in sight, with a filter box (page script); build 70
    (to-do 230): paged=True (very long lists: the decision log, connecting tickets) keeps pages of 15 rows with Back and Next
    instead, as every long table had until build 69. filters=True adds a pick list of values under each heading, as a
    spreadsheet's auto-filter."""
    if not rows:
        return '<p class="muted">(nothing to report yet)</p>'
    keys = keys or [k for k in rows[0].keys() if not k.startswith("_")]
    out = ['<div class="tw"><table class="pg%s%s"><tr>' % (" af" if filters else "", " pages" if paged else "") + "".join(
        ('<th title="%s">%s</th>' % (esc(HEADER_TIPS[k]), esc(k))) if k in HEADER_TIPS else "<th>%s</th>" % esc(k) for k in keys) + "</tr>"]
    for r in rows:
        cells = []
        for k in keys:
            v = r.get(k, "")
            s = v if k in raw else esc(fmt_cell(k, v))
            # build 38: a raw cell holding a number, or a number with a mark after it ("3 &#9650;"), is right-aligned too
            num = U.is_num(v) or (k in raw and isinstance(v, str) and v[:1].isdigit())
            cells.append('<td%s>%s</td>' % (' class="n"' if num else "", s))
        # build 37: a row may carry its own class and hover text ("_class", "_title"; not columns)
        cls = ' class="total"' if "TOTAL" in (r.get("Aircraft"), r.get("Trip")) else (' class="%s"' % r["_class"] if r.get("_class") else "")
        tip = ' title="%s"' % esc(r["_title"]) if r.get("_title") else ""
        # build 47: "_data" puts a key on the row (data-r), for a page script such as the map's filter
        tip += ' data-r="%s"' % esc(r["_data"]) if r.get("_data") else ""
        tip += ' id="%s"' % esc(r["_id"]) if r.get("_id") else ""      # to-do 272: a row the page scrolls to
        out.append("<tr%s%s>%s</tr>" % (cls, tip, "".join(cells)))
    out.append("</table></div>")
    return "".join(out)


def kv_table(d):
    return '<div class="tw"><table>' + "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), esc(fmt_cell(k, v))) for k, v in d.items()) + "</table></div>"


# ---------- layout ----------
CSS = """
/* build 67 (to-do 215): the Find box and its list; a found item is outlined and marked with an arrow (not by colour alone) */
.findwrap { position: relative; display: inline-block; }
#findbox { width: 13em; }
#findres { display: none; position: absolute; z-index: 60; top: 100%; left: 0; width: min(560px, 92vw); max-height: 70vh; overflow: auto;
  background: Canvas; color: CanvasText; border: 2px solid #666; border-radius: 6px; box-shadow: 0 4px 18px rgba(0,0,0,.3); }
#findres a { display: block; padding: 4px 8px; text-decoration: none; color: inherit; border-bottom: 1px solid rgba(128,128,128,.25); }
#findres a.on, #findres a:hover { background: rgba(70,130,220,.18); outline: 2px solid rgba(70,130,220,.6); }
#findres .fmuted { opacity: .7; font-size: 90%; }
#findres div.fmuted { padding: 6px 8px; }
#findres a.fmore { font-style: italic; }
.findhl { outline: 3px dashed #d08000 !important; outline-offset: 3px; scroll-margin: 40vh; }
.findhl::before { content: "\\25B6\\00a0 found: "; font-weight: 700; color: #d08000; }
:root { --bg:#fbfbfd; --fg:#1d1d22; --muted:#6b6b76; --line:#d5d5de; --head:#eceef4; --accent:#1f5fbf; --card:#ffffff;
        --ok:#1d7a3a; --warn:#a85b00; --bad:#b3261e; --map-bg:#eef4ff; --map-grid:#cfd6e3; --map-pt:#727280; --map-pend:#a3a3ad; --label-halo:#ffffff;
        --map-land:#fbf8ee; --map-coast:#a9b4c6; --map-border:#b8a993; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#16171b; --fg:#e6e6ea; --muted:#9a9aa6; --line:#3a3c45; --head:#24262d; --accent:#7fb0ff; --card:#1d1f24;
          --ok:#6fcf8f; --warn:#e0a050; --bad:#ff8a80; --map-bg:#1b2333; --map-grid:#2f3a4f; --map-pt:#9a9aa8; --map-pend:#6c7384; --label-halo:#1b2333;
          --map-land:#262d3b; --map-coast:#4a5871; --map-border:#6a6f7c; }
}
* { box-sizing: border-box; }
/* to-do 264 (Richard 13 Nov 2026: scroll bars that hide themselves hid one of his airports): wherever a box or the page
   scrolls, its scroll bar is drawn solid, with its track, and never fades; Chromium browsers (Chrome, Edge, CCleaner) draw
   these ::-webkit-scrollbar ones, Firefox the standard properties below */
::-webkit-scrollbar { width:14px; height:14px; background:var(--head); }
::-webkit-scrollbar-track { background:var(--head); }
::-webkit-scrollbar-thumb { background:var(--muted); border:3px solid var(--head); border-radius:7px; min-height:32px; min-width:32px; }
::-webkit-scrollbar-thumb:hover { background:var(--fg); }
::-webkit-scrollbar-corner { background:var(--head); }
@supports not selector(::-webkit-scrollbar) { * { scrollbar-width:auto; scrollbar-color:var(--muted) var(--head); } }
body { margin:0; background:var(--bg); color:var(--fg); font:14px/1.4 system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
header { position:sticky; top:0; z-index:5; background:var(--card); border-bottom:1px solid var(--line); padding:8px 16px; }
main { padding:12px 16px 40px; max-width:1400px; }
h1 { font-size:20px; margin:0 8px 0 0; display:inline; }
h2 { font-size:16px; margin:20px 0 6px; }
h3 { font-size:14px; margin:14px 0 4px; }
a { color:var(--accent); }
nav { margin-top:6px; }
nav a { margin-right:12px; text-decoration:none; }
nav a.cur { font-weight:bold; text-decoration:underline; }
nav a small.pk { font-size:0.7em; color:#888; margin-left:2px; vertical-align:super; }
details.umenu { display:inline-block; position:relative; }
details.umenu > summary { cursor:pointer; color:#0645ad; list-style:none; }
details.umenu > summary::-webkit-details-marker { display:none; }
details.umenu > summary.cur { font-weight:bold; text-decoration:underline; }
.umenu-list { position:absolute; z-index:20; background:#fff; border:1px solid #888; padding:6px 10px; min-width:12em;
  box-shadow:0 2px 6px rgba(0,0,0,0.25); }
.umenu-list a, .umenu-list form { display:block; margin:4px 0; }
button.linkish { background:none; border:none; padding:0; color:#0645ad; cursor:pointer; font:inherit; }
table.settings td { vertical-align:top; }
table.settings td.expl { max-width:34em; font-size:0.9em; }
table.settings tr.grp td { background:#eef; font-weight:bold; }
table.settings input.changed, table.settings span.changed { outline:2px solid #d55e00; }
.stopbox { position:fixed; top:30%; left:50%; transform:translateX(-50%); z-index:60; max-width:34em; padding:12px 16px;
           box-shadow:0 6px 24px rgba(0,0,0,.35); border:2px solid var(--fg); }
.keysbox { position:fixed; top:60px; right:16px; z-index:50; max-height:80vh; overflow:auto; box-shadow:0 4px 16px rgba(0,0,0,.25); }
#savepanel { position:fixed; top:90px; right:16px; z-index:30; width:300px; max-width:calc(100vw - 32px); padding:0;
  box-shadow:0 4px 16px rgba(0,0,0,.3); border:2px solid var(--accent); }
#savepanel .sptitle { cursor:move; background:var(--head); padding:6px 10px; font-weight:bold; border-radius:4px 4px 0 0;
  user-select:none; touch-action:none; }
#savepanel .spbody { padding:8px 10px; }
.keysbox td { padding:2px 8px; } kbd { border:1px solid #999; border-radius:3px; padding:0 4px; font-family:inherit; }
.row { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; }
.inline { display:inline; margin:0; }
.status { margin-top:6px; color:var(--accent); }
.hstatrow { display:flex; align-items:flex-start; column-gap:1.5em; }
.hstatrow .status { flex:1 1 auto; min-width:8em; }
.hstatrow #monthtime { flex:0 1 auto; min-width:12em; max-width:24em; margin-left:auto; margin-top:6px; text-align:right; }
.status.bad { color:var(--bad); }
.status.err { border:2px solid var(--bad); border-radius:4px; padding:4px 8px; font-weight:bold; background:rgba(198,40,40,0.08); }
.status.err .mute { font-weight:normal; }
.status.warnline { color:var(--warn); }
#aplookup { position:fixed; right:12px; bottom:12px; z-index:20; width:min(760px, calc(100vw - 24px)); max-height:60vh; overflow:auto;
             box-shadow:0 4px 18px rgba(0,0,0,0.3); border:2px solid var(--accent); }
#aplookup table { font-size:0.92em; }
.draftnote { margin:4px 0 8px; padding:4px 8px; border-left:4px solid var(--warn); }
[id] { scroll-margin-top:calc(var(--hdr, 0px) + 8px); }
.lnwrap { display:inline-flex; align-items:stretch; max-width:100%; border:1px solid var(--line); border-radius:3px; background:var(--card); }
.lnwrap textarea.lined { border:0; margin:0; overflow-y:hidden; resize:horizontal; min-width:0; max-width:100%; }
.lngut { flex:0 0 auto; margin:0; text-align:right; color:var(--muted); background:var(--head); border-right:1px solid var(--line);
         user-select:none; -webkit-user-select:none; white-space:pre; overflow:hidden; }
.lngut div.cur { color:var(--fg); font-weight:bold; }
.lngut div.picked { color:var(--bad); font-weight:bold; }
.lnpos { font-size:0.9em; flex-basis:100%; margin-top:-4px; }
.lntools { font-size:0.9em; flex-basis:100%; margin:2px 0 4px; }
.readsas { font-size:0.92em; margin:2px 0 4px; }
.muted { color:var(--muted); }
.warn { color:var(--warn); }
.nowrow td { font-weight:bold; }
.dipnote { margin:4px 0; border:1px solid var(--line, #bbb); border-radius:4px; padding:4px 8px; }
.dipline { margin:4px 0; border:2px solid var(--bad); border-radius:4px; padding:4px 8px; font-weight:bold; color:var(--bad); background:rgba(198,40,40,0.08); }
.alert { margin-top:4px; padding:3px 8px; border-left:4px solid var(--warn); color:var(--warn); font-weight:bold; }
.runbar { border-left-color:var(--accent); color:var(--accent); font-weight:normal; }
.alert a { color:inherit; }
/* build 74z (Richard 14 Nov 2026): a choice taken greys out its line's buttons; the pressed one is outlined (not by colour alone) */
button.chosen { opacity:0.45; cursor:default; } button.chosen.pressed { opacity:0.8; outline:2px solid var(--fg); }
button.chosen.pressed::after { content:" \2713"; }
tr.over td { background:#ffd83b; color:#1f1f1f; }
tr.toomany td { background:#c62828; color:#ffffff; }
tr.addhere td { background:#9be29b; color:#1f1f1f; }
tr.waitrow td { font-style:italic; }
.wayoff .off button, .wayoff .off input, .wayoff nav.off a { opacity:.45; cursor:not-allowed; }
.wayoff nav.off .wayok, .wayoff nav.off .wayok button { opacity:1; cursor:pointer; }
.wayoff .waynote { font-weight:bold; margin:0 0 .3em 0; }
tr.over td a, tr.toomany td a, tr.addhere td a { color:inherit; }
tr.once td { color:#6b6b6b; font-style:italic; }
.nd { display:inline-flex; flex-direction:column; align-items:center; line-height:1.1; }
.busy { font-size:11px; color:var(--muted); white-space:nowrap; margin-top:2px; }
.busy.on { color:var(--accent); font-weight:bold; }
.busy.on .bmark { animation: blink 0.9s steps(2, start) infinite; }
@keyframes blink { to { visibility:hidden; } }
@media (prefers-reduced-motion: reduce) { .busy.on .bmark { animation:none; } }
.tw { overflow-x:auto; max-width:100%; }
table { border-collapse:collapse; margin:4px 0 10px; }
th, td { border:1px solid var(--line); padding:3px 7px; text-align:left; vertical-align:top; }
th { background:var(--head); font-weight:600; }
td.n { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.nw { white-space:nowrap; }
/* build 74y (Richard 14 Nov 2026): the Fleet page's Route column only as wide as it needs (a route change or the route
   list opened in it wraps), the Note column takes the rest */
.rtcell { max-width:17em; } .rtcell select { max-width:17em; }
/* build 75g (Richard 15 Nov 2026): a long list opens on the page with its scroll bar shown (the page script) */
select.pickopen { position:fixed; z-index:80; height:auto; max-width:min(40em, 96vw) !important; box-shadow:0 4px 16px rgba(0,0,0,.3); overflow-y:scroll; }
.pickph { display:inline-block; vertical-align:middle; }
.notecell { min-width:16em; max-width:40em; }
.notesbeside { display:flex; flex-wrap:wrap; gap:6px 18px; align-items:flex-start; }
.notesbox { flex:1 1 18em; max-width:40em; border:1px solid var(--line); border-radius:6px; padding:4px 10px; font-size:92%; }
.notesbox p { margin:4px 0; }
.noteref { white-space:nowrap; color:var(--muted); cursor:help; border-bottom:1px dotted var(--muted); }
/* build 70 (to-do 230): a long table in a box two thirds of the window high, its own scroll bar, the heading row kept in sight */
.tw.scr { max-height:66vh; overflow:auto; width:fit-content; max-width:100%; border-bottom:1px solid var(--line); }
.tw.scr table { margin:0; }
.tw.scr tr:first-child th, .tw.scr tr.afrow th { position:sticky; top:0; z-index:2; box-shadow:0 1px 0 var(--line); }
/* build 70 (to-do 229): drag the right edge of a heading to resize its column; double click fits it to its contents */
th { position:relative; }
th .cwh { position:absolute; top:0; right:-4px; width:8px; height:100%; cursor:col-resize; z-index:3; user-select:none; }
th .cwh:hover, th .cwh.on { background:var(--accent); opacity:0.35; }
table.cw td, table.cw th { overflow:hidden; overflow-wrap:anywhere; }
table.cw td.n { text-overflow:ellipsis; }
.cwreset { font-size:12px; margin-left:8px; }
tr.total td { font-weight:bold; }
input, select, button { font:inherit; color:inherit; background:var(--card); border:1px solid var(--line); border-radius:4px; padding:2px 6px; }
button { cursor:pointer; background:var(--head); }
button:hover { border-color:var(--accent); }
input.num { width:6em; text-align:right; }
.card { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:8px 12px; margin:8px 0; }
.cash { font-weight:bold; }
.cash.neg, .cash .neg { color:var(--bad); }
/* to-do 329 (Richard 13 Nov 2026): the top bar keeps its width; the text that comes and goes goes under Cash available,
   in a line kept for it, and the amounts, the date and the word under Next day keep a steady width */
.cashbox { display:inline-flex; flex-direction:column; min-width:17em; line-height:1.15; }
.cashbox .cash { white-space:nowrap; font-variant-numeric:tabular-nums; }
.cashsub { font-size:11px; color:var(--muted); font-weight:normal; width:0; min-width:100%; min-height:1.2em; font-variant-numeric:tabular-nums; }
header h1 { display:inline-block; min-width:6.6em; font-variant-numeric:tabular-nums; }
.busy { display:inline-block; min-width:9em; text-align:center; }
/* to-do 330 (Richard 13 Nov 2026): the top bar in two boxes, the game's state and the clock with the pages */
.hboxes { display:flex; flex-wrap:wrap; gap:8px 12px; align-items:stretch; }
/* build 74w (Richard): the Game page's Players table with its explanation to the right; below it on a narrow window */
.playersbox { display:flex; flex-wrap:wrap; gap:4px 18px; align-items:flex-start; }
.playersbox > p { flex:1 1 16em; max-width:46em; margin-top:0; }
.playersbox input[name^="name_"] { width:11em; }
.hbox { flex:1 1 380px; min-width:0; border:1px solid var(--line); border-radius:6px; padding:5px 10px; display:flex; flex-direction:column; gap:5px; }
.hbox.hsteps { flex:1 1 520px; }
.hbox nav a { white-space:nowrap; display:inline-block; }
.hline { display:flex; flex-wrap:wrap; align-items:center; gap:4px 10px; }
.hline h1 { margin:0; }
.hsmall { font-size:13px; }
.hstop { margin-left:auto; }   /* to-do 540: Stop on the line under Play; the page script puts it straight under Play */
.hline.htop { align-items:baseline; }
.hline.hcmb .status { flex:1 1 12em; margin:0; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.hline.hcmb .status.err { border:0; padding:0; background:none; }   /* to-do 536: the whole error is in a box over the page */
.hgame:has(.hcmb) .cashbox { min-width:0; }   /* the Combined page: the status line right of the date */   /* build 74zb: the cash beside the airline picker, on the same baseline */
.hbox nav { margin-top:0; }
.hbox .status { margin-top:0; min-height:1.3em; }
svg text { font-family: system-ui, sans-serif; }
.legend-line { vertical-align:middle; }
.pager { margin:6px 0 0; }
.pager input { width:14em; }
.pager input.goto { width:16em; margin-left:10px; }
tr.gotorow { outline:2px solid var(--fg); outline-offset:-2px; font-weight:600; }
tr.gotorow td:first-child::before { content:"\\25B6\\00a0"; }
/* build 60 (Richard, 6 Nov 2026): rows you mark with a click; a star, bold and a dashed outline (not colour alone) */
tr.hlrow { outline:2px dashed var(--fg); outline-offset:-2px; font-weight:600; background:rgba(255, 196, 0, 0.22); }
tr.hlrow td:first-child::before { content:"\\2605\\00a0"; }
tr.afrow th { background:var(--card); font-weight:normal; }
tr.afrow select { max-width:11em; font-size:0.9em; }
button:disabled { opacity:0.45; cursor:default; }
.keys { font-size:0.85em; }
"""

# the page script: details in a separate window; long tables a page at a time (15 rows) with a filter box and,
# where asked for, a pick list per column; keys N / B (next / back page of the table last used) and D / W / M
# (next day / week / month), ignored while typing; on the Fleet page, the route list follows the chosen aircraft
JS = r"""
(function () {
  // to-do 478 (Richard 27 Nov 2026: "Pressing one of the other game page buttons when in the Dashboard should take the user
  // back to the original game page, not open a new one. Similarly, pressing [Dashboard] should only take the player to
  // existing Dashboard window, if there already is one"): the game's window is named asimMain; in the Dashboard's own
  // window (asimDashboard) a link to any other page goes to the game's window, and in the game's window the Dashboard
  // link goes to the Dashboard's window while it is open (it says so every 2 seconds)
  var DASHWIN = 'asimDashboard', MAINWIN = 'asimMain', top1 = window.top === window;
  var inDash = top1 && window.name === DASHWIN;
  if (top1 && !window.name && !window.opener) window.name = MAINWIN;
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {} return null; }
  function dashOpen() { return Date.now() - parseFloat(ls('asimDashAlive') || '0') < 6000; }
  if (inDash && location.pathname === '/dashboard') {
    var beat = function () { ls('asimDashAlive', String(Date.now())); };
    beat(); setInterval(beat, 2000);
    window.addEventListener('pagehide', function () { ls('asimDashAlive', '0'); });
  }
  function elsewhere(u) {
    return u.origin === location.origin && top1 && ((inDash && u.pathname !== '/dashboard') || (!inDash && u.pathname === '/dashboard' && dashOpen()));
  }
  window.asGo = function (href) {
    var u; try { u = new URL(href, location.href); } catch (e) { location.href = href; return; }
    if (elsewhere(u)) {
      var w = inDash ? window.open(u.href, MAINWIN) : window.open('', DASHWIN);
      if (w) { w.focus(); return; }
    }
    location.href = href;
  };
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest && e.target.closest('a[href]');
    if (!a || a.target || a.classList.contains('pop') || a.hasAttribute('onclick') || a.getAttribute('href').charAt(0) === '#') return;
    var u; try { u = new URL(a.href); } catch (x) { return; }
    if (elsewhere(u)) { e.preventDefault(); window.asGo(a.href); }
  });
})();
(function () {
  // to-do 540 (Richard 9 Dec 2026): Stop straight under Play (their left edges in line), whatever the window's width; left at
  // the end of its line when Play is not there (Take turns) or the two are not one line apart
  var stop = document.querySelector('.hstop'), play = document.getElementById('playbtn');
  function alignStop() {
    if (!stop || !play) return;
    stop.style.marginRight = '0px';
    var s = stop.getBoundingClientRect(), p = play.getBoundingClientRect(), d = s.left - p.left;
    if (s.top > p.top && s.top - p.bottom < 60 && d > 0) stop.style.marginRight = d + 'px';
  }
  alignStop();
  window.addEventListener('resize', alignStop);
})();
(function () {
  var PAGE = 15, pagers = [], cur = null;
  // build 39 (38.13): "* working" (blinking) while the game works on what was just pressed, "- waiting for you" when it is done
  var busyEl = document.getElementById('busy');
  function busy(on) {
    if (!busyEl) return;
    busyEl.classList.toggle('on', !!on);
    busyEl.querySelector('.bmark').textContent = on ? '\u2731' : '\u2013';
    busyEl.querySelector('.bword').textContent = on ? 'working' : 'waiting for you';
  }
  document.addEventListener('submit', function (e) {
    var f = e.target;
    setTimeout(function () { if (!e.defaultPrevented && !(f && f.target && f.target !== '_self')) busy(true); }, 0);
  });
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || e.defaultPrevented || a.classList.contains('pop') || a.target || a.hasAttribute('download') || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    var h = a.getAttribute('href');
    // Richard 19 Nov 2026: a link to a place on the page already shown (Start a new game..., /game#new on the Game page)
    // only scrolls: no page comes, so it must not say working
    var same = a.hash && a.pathname === location.pathname && a.search === location.search;
    if (h && h.charAt(0) !== '#' && h.indexOf('javascript:') !== 0 && !same) setTimeout(function () { if (!e.defaultPrevented) busy(true); }, 0);
  });
  window.addEventListener('pageshow', function () { busy(false); });
  // build 49 (to-do 108): while the clock runs in the background, the bar under the menu says how far it has got (asked
  // every second); when the run ends the page is drawn again, unless you are typing in a box or have changes not sent
  var runbar = document.getElementById('runbar');
  if (runbar) {
    var runBusy = function () {
      if (!busyEl) return;
      busyEl.classList.add('on');
      busyEl.querySelector('.bmark').textContent = '▶';
      busyEl.querySelector('.bword').textContent = 'clock running';
    };
    window.addEventListener('pageshow', runBusy);
    runBusy();
    var runSeq = runbar.getAttribute('data-seq'), runNow = document.getElementById('runnow');
    // build 70 (to-do 231, Richard): a button that changes the game, pressed while the clock runs past the day it is
    // playing, asks first: stop the clock after today and do it then, wait until the run ends (held, as before), or cancel.
    // A run that ends with today (Next day, the last day of a run) holds the button to the end of the day without asking
    var runSt = { on: true, k: +runbar.getAttribute('data-k') || 0, n: runbar.getAttribute('data-n') ? +runbar.getAttribute('data-n') : null, stop: false };
    var runFree = (runbar.getAttribute('data-free') || '').split(' ');
    var boxSend = null;
    function stopBox(f, sub, what) {
      var old = document.getElementById('stopbox'); if (old) old.remove();
      var bx = document.createElement('div');
      bx.id = 'stopbox'; bx.className = 'stopbox card'; bx.setAttribute('role', 'dialog'); bx.setAttribute('aria-modal', 'true');
      bx.setAttribute('aria-labelledby', 'stopboxhead');
      bx.innerHTML = '<p id="stopboxhead"><b>The clock must stop to do this</b> (<span></span>).</p>' +
        '<p class="muted">The clock is playing ' + (runSt.n ? 'day ' + (runSt.k + 1) + ' of ' + runSt.n : 'a run of more than one day') + '.</p>' +
        '<div class="row"><button type="button" class="sb-stop">Stop after today</button> ' +
        '<button type="button" class="sb-wait">Wait until the run ends</button> ' +
        '<button type="button" class="sb-cancel">Cancel</button></div>';
      bx.querySelector('span').textContent = what;
      document.body.appendChild(bx);
      function close() { bx.remove(); document.removeEventListener('keydown', esc, true); boxSend = null; }
      function esc(ev) { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); close(); } }
      document.addEventListener('keydown', esc, true);
      function send(stop) {
        close();
        if (stop) { var h = document.createElement('input'); h.type = 'hidden'; h.name = 'then_stop'; h.value = '1'; f.appendChild(h); }
        f.stopAsked = true;
        if (f.requestSubmit) f.requestSubmit(sub || undefined);
        else {
          if (sub && sub.name) { var s2 = document.createElement('input'); s2.type = 'hidden'; s2.name = sub.name; s2.value = sub.value; f.appendChild(s2); }
          f.submit();
        }
      }
      bx.querySelector('.sb-stop').onclick = function () { send(true); };
      bx.querySelector('.sb-wait').onclick = function () { send(false); };
      bx.querySelector('.sb-cancel').onclick = close;
      // Richard 19 Nov 2026: the clock stopped another way (Stop, an alert) while this box was open, and the page drew
      // itself again, losing his Start new game; now the button pressed goes through when the run ends
      boxSend = send;
      bx.querySelector('.sb-stop').focus();
    }
    document.addEventListener('submit', function (e) {
      var f = e.target;
      if (e.defaultPrevented || !f || f.stopAsked || (f.getAttribute('action') || '') !== '/action') return;
      var sub = e.submitter && e.submitter.form === f ? e.submitter : null;
      var d = sub && sub.name === 'do' ? sub.value : (f.elements['do'] && f.elements['do'].value) || '';
      // Richard 19 Nov 2026: Stop pressed while this box waits is its Stop after today (the page would draw itself again
      // and lose the button he pressed)
      if (d === 'stop' && boxSend) { e.preventDefault(); boxSend(true); return; }
      if (!d || runFree.indexOf(d) >= 0 || !runSt.on || runSt.stop) return;
      if (runSt.n && runSt.n - runSt.k <= 1) return;
      e.preventDefault();
      setTimeout(function () { busy(false); runBusy(); }, 0);
      stopBox(f, sub, (sub && sub.textContent.trim()) || d.replace(/_/g, ' '));
    });
    var poll = function () {
      fetch('/runstate', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (st) {
        runSt = st;
        if (st.on && String(st.seq) === runSeq) {
          runNow.textContent = 'The clock is at ' + st.date + ', day ' + st.k + (st.n ? ' of ' + st.n : '') +
            (st.stop ? ', stopping at the end of this day' : '') + '.';
          // to-do 490 (Richard 29 Nov 2026): the last month's wall-clock time, on the status line's row, follows the run
          var mt = document.getElementById('monthtime');
          if (mt && st.month_time && mt.textContent !== '\u23f1 ' + st.month_time) mt.textContent = '\u23f1 ' + st.month_time;
          // build 71b (to-do 243): while the half-yearly cabin layout studies run, say why the day takes longer
          var sn = document.getElementById('studynote');
          if (st.note) {
            if (!sn) {
              sn = document.createElement('span'); sn.id = 'studynote'; sn.className = 'warn'; sn.setAttribute('role', 'status');
              runNow.parentNode.insertBefore(sn, runNow.nextSibling);
            }
            sn.innerHTML = ' \u26a0 <span></span> You can turn them off: <a href="/routes#layoutstudies">Cabin layout studies</a>.';
            sn.querySelector('span').textContent = st.note;
          } else if (sn) sn.remove();
          setTimeout(poll, 1000);
          return;
        }
        if (boxSend) { boxSend(false); return; }
        var t = document.activeElement;
        var typing = (t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) && t.type !== 'button' && t.type !== 'submit') ||
          [].some.call(document.forms, function (f) { return f.isDirty && f.isDirty(); });
        if (!typing) { asReload(); return; }
        busy(false);
        runbar.innerHTML = '■ <b>The clock has stopped</b> on ' + st.date + '. ' +
          '<button type="button" data-key="g" title="key G" onclick="asReload()">Show it</button>';
      }).catch(function () { setTimeout(poll, 3000); });
    };
    setTimeout(poll, 1000);
  }
  // build 75a (naive bots in a network game: a page opened while waiting for the others never changed): with Take turns
  // on, the page asks every 5 seconds whether the turn has moved on (the date, or who has ended a turn) and shows it at
  // once, or, while something is being typed, says so with a button
  var turnSig = document.body.getAttribute('data-turn');
  if (turnSig && !runbar) {
    var turnPoll = function () {
      fetch('/runstate', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (st) {
        if (st.turn === turnSig && !st.on) { setTimeout(turnPoll, 5000); return; }
        var t = document.activeElement;
        var typing = (t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) && t.type !== 'button' && t.type !== 'submit') ||
          [].some.call(document.forms, function (f) { return f.isDirty && f.isDirty(); });
        if (!typing) { asReload(); return; }
        if (!document.getElementById('turnmoved')) {
          var d = document.createElement('div');
          d.id = 'turnmoved'; d.className = 'alert'; d.setAttribute('role', 'status');
          d.innerHTML = '\u25b6 <b>The turn has moved on</b> (the clock moved, or another airline ended its turn). ' +
            '<button type="button" data-key="g" title="key G" onclick="asReload()">Show it</button>';
          var hd = document.querySelector('header');
          if (hd) hd.parentNode.insertBefore(d, hd.nextSibling); else document.body.insertBefore(d, document.body.firstChild);
        }
        setTimeout(turnPoll, 5000);
      }).catch(function () { setTimeout(turnPoll, 10000); });
    };
    setTimeout(turnPoll, 5000);
  }
  // build 91 (Richard 27 Nov 2026: the clock, started in the Dashboard's window, reached 01 Oct 1949 while the game's
  // window still said 04 Sep 1949): a page drawn with the clock stopped asks every 3 seconds (the Dashboard every second) whether the game has moved
  // on in another window (the clock started there, or a day was played there); it is drawn again at once, keeping its
  // place, or, while something is being typed, says so with a button. Richard 27 Nov 2026: "it has to go both ways": the
  // Dashboard (whose top bar follows the date by itself) is drawn again when the clock starts in the game's window, so
  // that it says the clock is running and has its Stop button
  var dayDrawn = document.body.getAttribute('data-day'), onDash = location.pathname === '/dashboard';
  if (dayDrawn && !runbar && !turnSig && window.top === window) {
    // not while this page is going to another (a button pressed here, whose answer draws the page again)
    var leaving = false;
    window.addEventListener('beforeunload', function () { leaving = true; });
    window.addEventListener('pageshow', function () { leaving = false; });
    var dayPoll = function () {
      if (document.hidden || leaving) { setTimeout(dayPoll, 3000); return; }
      fetch('/runstate', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (st) {
        if (leaving || !(st.on || (!onDash && st.today !== dayDrawn))) { setTimeout(dayPoll, onDash ? 1000 : 3000); return; }
        var t = document.activeElement;
        var typing = (t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) && t.type !== 'button' && t.type !== 'submit') ||
          [].some.call(document.forms, function (f) { return f.isDirty && f.isDirty(); });
        if (!typing) { asReload(); return; }
        var d = document.getElementById('daymoved');
        if (!d) {
          d = document.createElement('div');
          d.id = 'daymoved'; d.className = 'alert'; d.setAttribute('role', 'status');
          var hd = document.querySelector('header');
          if (hd) hd.parentNode.insertBefore(d, hd.nextSibling); else document.body.insertBefore(d, document.body.firstChild);
        }
        d.innerHTML = '\u25b6 <b>The game has moved on in another window</b> (' + (st.on ? 'the clock is running, at ' + st.date
          : 'it is now ' + st.today) + '); this page still shows ' + dayDrawn + '. ' +
          '<button type="button" data-key="g" title="key G" onclick="asReload()">Show it</button>';
        setTimeout(dayPoll, 3000);
      }).catch(function () { setTimeout(dayPoll, 10000); });
    };
    setTimeout(dayPoll, 3000);
  }
  // forms that send themselves when a box changes (onchange="this.submit()") raise no submit event
  var formSubmit = HTMLFormElement.prototype.submit;
  HTMLFormElement.prototype.submit = function () { busy(true); return formSubmit.call(this); };
  function store(k, v) { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) {} return null; }
  function lstore(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {} return null; }
  var pageKey = location.pathname + (function () { try { var r = new URLSearchParams(location.search).get('report'); return r ? '?report=' + r : ''; } catch (e) { return ''; } })();
  function num(a) { var x = parseFloat(String(a).replace(/[$,%\s]/g, '')); return isNaN(x) ? null : x; }
  function cmp(a, b) { var x = num(a), y = num(b); return (x !== null && y !== null) ? x - y : a.localeCompare(b); }
  document.querySelectorAll('a.pop').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      // keep old windows (Tracking page switch, for comparing traces and travellers' stories): each link opens a new
      // window; otherwise, and always for the aircraft and route windows (build 34b), the one window of its kind is reused
      var win = a.getAttribute('data-win') || 'details';
      var keep = document.body.getAttribute('data-keepwin') === '1' && (win === 'details' || win === 'story');
      var name = win + (keep ? '_' + Date.now() : '');
      // build 34: a details window opens with the size and position it had when last used (saved by the window itself)
      var g = null; try { g = JSON.parse(localStorage.getItem('wingeo_' + (a.getAttribute('data-win') || 'details'))); } catch (e) {}
      var feat = g ? 'width=' + g.w + ',height=' + g.h + ',left=' + g.x + ',top=' + g.y : 'width=980,height=720';
      var w = window.open(a.href, name, feat + ',resizable=yes,scrollbars=yes');
      if (w) w.focus(); else location.href = a.href;
    });
  });
  // build 37 (to-do 64): a change in the Players table is kept at once (no button to press), in the background so the
  // page does not jump; the answer goes to the status line
  document.addEventListener('change', function (e) {
    var f = e.target && e.target.form;
    if (!f || f.id !== 'pf_all') return;
    busy(true);
    fetch('/action', { method: 'POST', body: new URLSearchParams(new FormData(f)) }).then(function (r) { return r.text(); })
      .then(function (t) {
        busy(false);
        var doc = new DOMParser().parseFromString(t, 'text/html');
        var st = doc.querySelector('.status'), here = document.querySelector('header .status');
        // build 75e (to-do 397): the Inactive warning follows the table
        var iw = doc.getElementById('inactivewarn'), iwHere = document.getElementById('inactivewarn');
        if (iw && iwHere) iwHere.innerHTML = iw.innerHTML;
        if (st && here) { here.innerHTML = st.innerHTML; here.className = st.className;
          if (st.hasAttribute('data-err')) here.setAttribute('data-err', st.getAttribute('data-err')); else here.removeAttribute('data-err');
          beepFor(here); }
      }).catch(function () { f.submit(); });
  });
  // a double click on a row with a details link opens it (build 33: the Routes report)
  document.querySelectorAll('tr').forEach(function (tr) {
    var a = tr.querySelector('a.pop');
    if (a) { tr.addEventListener('dblclick', function () { a.click(); }); tr.title = 'double-click for details'; }
  });
  // build 39 (38.9): any table sorts by any column: click a heading (again to reverse); numbers as numbers, dates as dates,
  // text A-Z ignoring capitals ("an" next to "AN"); rows that tie keep their order; empty cells go last; a total row stays
  // at the bottom; the choice is kept for the session, like the filters
  var MON = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
  function sortKey(txt) {
    var s = String(txt).replace(/\u00a0/g, ' ').trim();
    if (s === '' || s === '-') return { k: 3, v: 0 };
    var d = /^(\d{1,2}) ([A-Za-z]{3}) (\d{4})(?: (\d{1,2}):(\d{2}))?/.exec(s);
    if (d && MON[d[2].toLowerCase()] !== undefined)
      return { k: 0, v: Date.UTC(+d[3], MON[d[2].toLowerCase()], +d[1], +(d[4] || 0), +(d[5] || 0)) };
    var my = /^([A-Za-z]{3}) (\d{4})$/.exec(s);
    if (my && MON[my[1].toLowerCase()] !== undefined) return { k: 0, v: Date.UTC(+my[2], MON[my[1].toLowerCase()], 1) };
    var m = /^(-?)\$?(-?)([\d,]+(?:\.\d+)?)%?(?:\s|$)/.exec(s);
    if (m && /\d/.test(m[3])) return { k: 1, v: ((m[1] || m[2]) ? -1 : 1) * parseFloat(m[3].replace(/,/g, '')) };
    return { k: 2, v: s };
  }
  function sortCmp(a, b) {
    if (a.k !== b.k) return a.k - b.k;
    if (a.k === 2) return a.v.localeCompare(b.v, undefined, { sensitivity: 'base', numeric: true });
    return a.v - b.v;
  }
  document.querySelectorAll('table.pg').forEach(function (t, ti) {
    var data = [].slice.call(t.rows, 1).filter(function (r) { return !r.classList.contains('total'); });
    var af = t.classList.contains('af');
    // build 62 (to-do 197, Richard): each report keeps its own sort (all reports share the address /reports), and the
    // sort is kept in the browser's lasting storage, so it survives closing the browser
    // to-do 252 (Richard 11 Nov 2026): a table's sort is kept under its column headings, not its place on the page, so it
    // stays when another table or a message comes and goes above it (the old key by place is read once, then moved)
    var heads = [].slice.call(t.rows[0].cells), orig = data.slice();
    var hook = { draw: null }, skey = 'sort:' + pageKey + ':' + heads.map(function (h) { return h.textContent.trim(); }).join('|'), ss = null;
    try { ss = JSON.parse(lstore(skey) || lstore('sort:' + pageKey + ':' + ti) || 'null'); } catch (e) {}
    function sortBy(c, dir) {
      heads.forEach(function (h, i) {
        var mk = h.querySelector('.srt'); if (mk) mk.textContent = i === c ? (dir > 0 ? ' \u25b2' : ' \u25bc') : '';
        h.setAttribute('aria-sort', i === c ? (dir > 0 ? 'ascending' : 'descending') : 'none');
      });
      var keyed = orig.map(function (r, i) { return { r: r, i: i, s: sortKey(r.cells[c] ? r.cells[c].textContent : '') }; });
      // to-do 537 (Richard 8 Dec 2026): in a column of numbers or dates, a cell of words (no advice, not calculated) stays
      // at the bottom in either direction, as an empty one does, instead of topping the list when it is sorted downwards
      var hasNum = keyed.some(function (x) { return x.s.k < 2; });
      keyed.sort(function (x, y) {
        var e = x.s.k === 3 || y.s.k === 3 || (hasNum && x.s.k !== y.s.k && (x.s.k === 2 || y.s.k === 2));
        var v = e ? sortCmp(x.s, y.s) : dir * sortCmp(x.s, y.s);
        return v || x.i - y.i;
      });
      data.length = 0;
      keyed.forEach(function (x) { data.push(x.r); });
      var body = orig.length ? orig[0].parentNode : null, tot = [].slice.call(t.rows, 1).filter(function (r) { return r.classList.contains('total'); });
      if (body) { data.forEach(function (r) { body.appendChild(r); }); tot.forEach(function (r) { r.parentNode.appendChild(r); }); }
      if (hook.draw) hook.draw();
    }
    heads.forEach(function (h, c) {
      var mk = document.createElement('span'); mk.className = 'srt'; h.appendChild(mk);
      h.style.cursor = 'pointer';
      h.title = (h.title ? h.title + ' ' : '') + '(click to sort; again to reverse)';
      h.addEventListener('click', function (ev) {
        if (window.cwBusy || (ev.target.classList && ev.target.classList.contains('cwh'))) return;   // a column being resized (to-do 229)
        var dir = ss && ss.c === c ? -ss.dir : 1;
        ss = { c: c, dir: dir }; lstore(skey, JSON.stringify(ss)); sortBy(c, dir);
      });
    });
    if (ss && ss.c < heads.length) sortBy(ss.c, ss.dir);
    // build 60 (Richard, 6 Nov 2026): a click on a row marks it (again to unmark); several rows may be marked. A marked row
    // stays marked as the table is sorted, filtered and paged, and when the page is drawn again (kept for the session, by
    // the row's first two cells). A click on a link, button or box in the row does what it always did.
    var hkey = 'hl:' + pageKey + ':' + ti, marked = {};
    try { marked = JSON.parse(store(hkey) || '{}') || {}; } catch (e) {}
    function rowKey(r) { return [].slice.call(r.cells, 0, 2).map(function (c) { return c.textContent.trim(); }).join('|'); }
    data.forEach(function (r) {
      if (marked[rowKey(r)]) r.classList.add('hlrow');
      r.addEventListener('click', function (ev) {
        if (ev.target.closest && ev.target.closest('a, button, input, select, textarea, label, summary')) return;
        if (window.getSelection && String(window.getSelection()).length) return;
        var k = rowKey(r), on = !r.classList.contains('hlrow');
        r.classList.toggle('hlrow', on);
        if (on) marked[k] = 1; else delete marked[k];
        store(hkey, JSON.stringify(marked));
      });
      if (!r.title) r.title = 'click to mark this row (again to unmark)';
      else if (r.title.indexOf('click to mark') < 0) r.title += '; click to mark this row (again to unmark)';
    });
    if (data.length <= PAGE && !af) return;
    // build 70 (to-do 230, Richard): a long table shows all its rows in a box about two thirds of the window high, with its
    // own scroll bar and a heading row that stays in sight; Back and Next are gone, B and N scroll the box. Very long lists
    // (the decision log, connecting tickets: class "pages", or more than 1500 rows) keep pages of 15 rows with Back and Next
    var paged = t.classList.contains('pages') || data.length > 1500;
    var key = 'pg:' + location.pathname + ':' + ti, st = { page: 0, text: '', cols: {} };
    try { var o = JSON.parse(store(key) || 'null'); if (o) st = o; } catch (e) {}
    st.cols = st.cols || {};
    var bar = document.createElement('div');
    bar.className = 'row pager';
    bar.innerHTML = '<input type="search" placeholder="Filter rows (any text)"> <button type="button">&#9664; Back</button> ' +
                    '<span class="muted"></span> <button type="button">Next &#9654;</button> ' +
                    '<span class="muted keys" title="keys work when you are not typing in a box; they page the table in view">keys B / N back / next page</span> ' +
                    '<input type="text" class="goto" size="24" placeholder="Go to: row, route or airport" ' +
                    'title="a row number (12), a route (R12), an airport code or any word in a row (ATL); Enter again finds the next row"> ' +
                    '<span class="gomsg muted"></span>';
    var inp = bar.children[0], back = bar.children[1], info = bar.children[2], next = bar.children[3];
    var go = bar.children[5], gomsg = bar.children[6], shown = [], hit = null;
    inp.value = st.text || '';
    var box = t.parentNode.classList.contains('tw') ? t.parentNode : t;
    box.parentNode.insertBefore(bar, box);
    if (!paged) {
      back.style.display = 'none'; next.style.display = 'none';
      bar.children[4].textContent = 'keys B / N scroll up / down';
      bar.children[4].title = 'keys work when you are not typing in a box; they scroll the table in view';
      if (box !== t) box.classList.add('scr');
    }
    var sels = [], hr = null;
    if (af) {
      hr = t.insertRow(1); var n = t.rows[0].cells.length;
      hr.className = 'afrow';
      for (var c = 0; c < n; c++) {
        var vals = {};
        data.forEach(function (r) { vals[r.cells[c] ? r.cells[c].textContent : ''] = 1; });
        var th = document.createElement('th'), s = document.createElement('select');
        s.innerHTML = '<option value="">(all)</option>';
        Object.keys(vals).sort(cmp).forEach(function (v) {
          var op = document.createElement('option'); op.value = v; op.textContent = v === '' ? '(blank)' : v; s.appendChild(op);
        });
        s.value = st.cols[c] || '';
        if (s.selectedIndex < 0) s.value = '';
        s.onchange = function () { st.page = 0; draw(); };
        th.appendChild(s); hr.appendChild(th); sels.push(s);
      }
    }
    function draw() {
      cur = me;
      var q = inp.value.toLowerCase();
      st.text = inp.value; st.cols = {};
      sels.forEach(function (s, c) { if (s.value !== '') st.cols[c] = s.value; });
      shown = data.filter(function (r) {
        return (!q || r.textContent.toLowerCase().indexOf(q) >= 0) &&
               sels.every(function (s, c) { return s.value === '' || (r.cells[c] && r.cells[c].textContent === s.value); });
      });
      var np = Math.max(1, Math.ceil(shown.length / PAGE));
      st.page = Math.max(0, Math.min(st.page, np - 1));
      data.forEach(function (r) { r.style.display = 'none'; });
      if (paged) {
        shown.slice(st.page * PAGE, (st.page + 1) * PAGE).forEach(function (r) { r.style.display = ''; });
        info.textContent = shown.length ? 'rows ' + (st.page * PAGE + 1) + '-' + Math.min(shown.length, (st.page + 1) * PAGE) + ' of ' + shown.length +
                           (shown.length < data.length ? ' (filtered from ' + data.length + ')' : '') : 'no rows match';
      } else {
        shown.forEach(function (r) { r.style.display = ''; });
        info.textContent = shown.length ? shown.length + ' rows' + (shown.length < data.length ? ' (filtered from ' + data.length + ')' : '') : 'no rows match';
      }
      back.disabled = st.page <= 0; next.disabled = st.page >= np - 1;
      stick();
      store(key, JSON.stringify(st));
      if (window.onTableFilter) window.onTableFilter(t, shown, data.length);
    }
    // the pick lists under the headings stay in sight just under the heading row
    function stick() {
      if (!paged && hr) [].forEach.call(hr.cells, function (c) { c.style.top = t.rows[0].offsetHeight + 'px'; });
    }
    function scrollBox(d) { box.scrollBy({ top: d * Math.max(40, box.clientHeight - 60) }); }
    var me = paged ? { bar: bar, box: box, next: function () { if (!next.disabled) { st.page++; draw(); } }, back: function () { if (!back.disabled) { st.page--; draw(); } } }
                   : { bar: bar, box: box, next: function () { scrollBox(1); }, back: function () { scrollBox(-1); } };
    inp.oninput = function () { st.page = 0; draw(); };
    back.onclick = me.back; next.onclick = me.next;
    // build 47 (to-do 113): Go to a row by its number, a route (R12 finds R0012), an airport code or any word in it; Enter
    // again goes on to the next row that matches. The row is marked with a triangle and an outline (not colour alone)
    function words(txt) { return txt.toUpperCase().split(/[^A-Z0-9]+/).filter(function (w) { return w; }); }
    function sameWord(w, q) {
      if (w === q) return true;
      var a = /^([A-Z]+)0*(\d+)$/.exec(w), b = /^([A-Z]+)0*(\d+)$/.exec(q);
      return !!(a && b && a[1] === b[1] && a[2] === b[2]);
    }
    function goTo(again) {
      var q = go.value.trim().toUpperCase();
      if (hit) { hit.classList.remove('gotorow'); }
      if (!q) { hit = null; gomsg.textContent = ''; return; }
      var i = -1;
      if (/^\d+$/.test(q)) {
        i = parseInt(q, 10) - 1;
        if (i < 0 || i >= shown.length) { hit = null; gomsg.textContent = 'there are ' + shown.length + ' rows'; return; }
      } else {
        var qs = words(q), from = again && hit ? shown.indexOf(hit) + 1 : 0;
        for (var n = 0; n < shown.length && i < 0; n++) {
          var j = (from + n) % shown.length, ws = words(shown[j].textContent);
          if (qs.every(function (x) { return ws.some(function (w) { return sameWord(w, x); }); })) i = j;
        }
        if (i < 0) { hit = null; gomsg.textContent = 'no row has ' + go.value.trim() + (inp.value ? ' (the filter is on)' : ''); return; }
      }
      hit = shown[i];
      if (paged) { st.page = Math.floor(i / PAGE); draw(); }
      hit.classList.add('gotorow');
      gomsg.textContent = 'row ' + (i + 1) + ' of ' + shown.length;
      hit.scrollIntoView({ block: 'center' });
    }
    go.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); goTo(go.value === go.getAttribute('data-last')); go.setAttribute('data-last', go.value); }
    });
    pagers.push(me);
    hook.draw = draw;
    draw();
  });
  cur = pagers[0] || null;
  // build 70 (to-do 229, Richard): drag the right edge of any table heading to make its column wider or narrower; a double
  // click on the edge fits the column to its contents. The widths are kept in this browser for each table of each page
  // (lasting storage, as the sort is), and a "reset widths" link by the table puts the table back as the game draws it
  var canvas = null;
  function textWidth(el, txt) {
    canvas = canvas || document.createElement('canvas');
    var cx = canvas.getContext('2d'), cs = getComputedStyle(el);
    cx.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    return Math.max.apply(null, String(txt).split('\n').map(function (l) { return cx.measureText(l).width; }));
  }
  [].forEach.call(document.querySelectorAll('main table'), function (t, ti) {
    var row = t.rows[0];
    if (!row || row.cells.length < 2) return;
    var ths = [].slice.call(row.cells);
    if (ths.some(function (c) { return c.tagName !== 'TH' || c.colSpan > 1; })) return;
    var ckey = 'colw:' + pageKey + ':' + ti, link = null;
    function widths() { return ths.map(function (h) { return Math.round(h.getBoundingClientRect().width); }); }
    function apply(ws) {
      ths.forEach(function (h, i) { h.style.width = ws[i] + 'px'; });
      t.style.width = ws.reduce(function (a, b) { return a + b; }, 0) + 'px';
      t.style.tableLayout = 'fixed'; t.classList.add('cw');
    }
    function save() { lstore(ckey, JSON.stringify(widths())); showReset(); }
    function reset() {
      try { localStorage.removeItem(ckey); } catch (e) {}
      ths.forEach(function (h) { h.style.width = ''; });
      t.style.width = ''; t.style.tableLayout = ''; t.classList.remove('cw');
      if (link) { link.remove(); link = null; }
    }
    function showReset() {
      if (link) return;
      link = document.createElement('a'); link.href = '#'; link.className = 'cwreset'; link.textContent = 'reset widths';
      link.title = 'put this table\'s columns back to the widths the game gives them';
      link.onclick = function (e) { e.preventDefault(); reset(); };
      var box = t.parentNode.classList.contains('tw') ? t.parentNode : t;
      var bar = box.previousElementSibling;
      if (bar && bar.classList.contains('pager')) bar.appendChild(link);
      else { var d = document.createElement('div'); d.className = 'row'; d.appendChild(link); box.parentNode.insertBefore(d, box); link._wrap = d;
             var rm = link.remove.bind(link); link.remove = function () { rm(); d.remove(); }; }
    }
    function fit(i) {
      // the widest cell of the column (all its rows, also those filtered or scrolled out of sight), as one line
      var w = 0;
      [].forEach.call(t.rows, function (r) {
        var c = r.cells[i];
        if (!c || r.classList.contains('afrow')) return;
        var cs = getComputedStyle(c), pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + 2;
        var x = textWidth(c, c.innerText || c.textContent) + pad;
        if (c.querySelector('button, input, select') && c.offsetParent) x = Math.max(x, c.scrollWidth + 2);
        if (r === row) x += 14;                 // the sort mark
        w = Math.max(w, x);
      });
      var ws = widths();
      ws[i] = Math.min(Math.max(30, Math.ceil(w)), Math.round(window.innerWidth * 0.6));
      apply(ws); save();
    }
    try { var sv = JSON.parse(lstore(ckey) || 'null'); if (sv && sv.length === ths.length) { apply(sv); showReset(); } } catch (e) {}
    ths.forEach(function (h, i) {
      var g = document.createElement('div'); g.className = 'cwh';
      g.title = 'drag to resize this column; double click to fit it to its contents';
      h.appendChild(g);
      g.addEventListener('click', function (e) { e.stopPropagation(); });
      g.addEventListener('dblclick', function (e) { e.preventDefault(); e.stopPropagation(); fit(i); });
      g.addEventListener('pointerdown', function (e) {
        e.preventDefault(); e.stopPropagation();
        var ws = widths(), x0 = e.clientX, w0 = ws[i];
        apply(ws); window.cwBusy = true; g.classList.add('on');
        try { g.setPointerCapture(e.pointerId); } catch (er) {}
        function move(ev) { ws[i] = Math.max(30, w0 + ev.clientX - x0); apply(ws); }
        function up() {
          g.removeEventListener('pointermove', move); g.removeEventListener('pointerup', up); g.classList.remove('on');
          if (ws[i] !== w0) save();
          setTimeout(function () { window.cwBusy = false; }, 0);
        }
        g.addEventListener('pointermove', move); g.addEventListener('pointerup', up);
      });
    });
  });
  // build 47: N and B page the long table in view (until build 46 the first long table on the page, or the last one
  // touched, even when it was scrolled out of sight); their hint sits by each table's Back and Next buttons (Richard)
  function inView(pg) {
    var a = pg.bar.getBoundingClientRect(), b = pg.box.getBoundingClientRect(), h = window.innerHeight;
    return Math.min(a.top, b.top) < h && Math.max(a.bottom, b.bottom) > 0;
  }
  document.addEventListener('keydown', function (e) {
    var t = e.target;
    if (e.ctrlKey || e.metaKey || e.altKey || (t && (t.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName)))) return;
    var k = (e.key || '').toLowerCase();
    if (k === 'n' || k === 'b') {
      var pg = (cur && inView(cur)) ? cur : (pagers.filter(inView)[0] || null);
      if (pg) { e.preventDefault(); cur = pg; if (k === 'n') pg.next(); else pg.back(); return; }
    }
    // build 48 (to-do 102): a key for each page, / for the page's main box, ? for the list of keys
    var pk = document.querySelector('a[data-page-key="' + k + '"]');
    if (pk) { e.preventDefault(); window.asGo(pk.href); return; }
    // build 67 (to-do 215, Richard): / opens the Find box; J jumps to the page's main box (it was / until build 66)
    if (e.key === '/') {
      var fb = document.getElementById('findbox');
      if (fb) { e.preventDefault(); fb.focus(); fb.select(); }
      return;
    }
    if (k === 'j') {
      var box = document.querySelector('[data-main]') || [].filter.call(document.querySelectorAll(
        'main input[type=search], main input:not([type]), main input[type=text], main textarea, main select'),
        function (x) { return x.offsetParent !== null; })[0];
      if (box) { e.preventDefault(); box.focus(); if (box.select) box.select(); box.scrollIntoView({block: 'center'}); }
      return;
    }
    if (e.key === '?') { e.preventDefault(); window.asKeys(); return; }
    if (e.key === 'Escape') { var o = document.getElementById('keysbox'); if (o) o.remove(); return; }
    var b = [].filter.call(document.querySelectorAll('button[data-key="' + k + '"]'), function (x) { return x.offsetParent !== null; })[0];
    if (b) { e.preventDefault(); b.click(); }
  });
  // Esc leaves a box, so the keys work again
  document.addEventListener('keydown', function (e) {
    var t = e.target;
    if (e.key === 'Escape' && t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName)) t.blur();
  });
  window.asKeys = function () {
    var old = document.getElementById('keysbox');
    if (old) { old.remove(); return; }
    var rows = [['D, W, H, M', 'Next day, week, 1st/15th, month'], ['N, B', 'next / back page of the long table in view'],
                ['/', 'Find: a page, section, button, policy order, report or setting'], ['J', 'jump to the main box of this page'],
                ['?', 'show or hide this list'], ['Esc', 'leave a box, close this list']];
    [].forEach.call(document.querySelectorAll('a[data-page-key]'), function (a) {
      rows.push([a.getAttribute('data-page-key').toUpperCase(), a.textContent.replace(/^\u25b6\s*/, '').replace(/.$/, '') + ' page']); });
    var seen = {};
    [].forEach.call(document.querySelectorAll('button[data-key]'), function (x) {
      var kk = x.getAttribute('data-key');
      if ('dwhm'.indexOf(kk) >= 0 || seen[kk] || x.offsetParent === null) return;
      seen[kk] = 1; rows.push([kk.toUpperCase(), x.textContent + ' (this page)']); });
    var d = document.createElement('div');
    d.id = 'keysbox'; d.className = 'card keysbox'; d.setAttribute('role', 'dialog');
    d.innerHTML = '<b>Keys</b> (when you are not typing in a box) <button type="button" onclick="this.parentNode.remove()">Close</button>'
      + '<table>' + rows.map(function (r) { return '<tr><td><kbd>' + r[0] + '</kbd></td><td>' + r[1] + '</td></tr>'; }).join('') + '</table>';
    document.body.appendChild(d);
  };
  var ac = document.querySelector('select[data-role=aircraft]'), rt = document.querySelector('select[data-role=route]');
  if (ac && rt) {
    var note = document.getElementById('rtnote'), want = rt.value;
    rt.addEventListener('change', function () { want = rt.value; });
    var filter = function () {
      var o = ac.options[ac.selectedIndex], loc = o ? (o.getAttribute('data-loc') || '') : '', n = 0;
      [].forEach.call(rt.options, function (r) {
        if (!r.value) return;
        var aps = ' ' + r.getAttribute('data-airports') + ' ';
        var ok = !loc || loc.split(' ').some(function (x) { return aps.indexOf(' ' + x + ' ') >= 0; });
        r.hidden = !ok; r.disabled = !ok; if (ok) n++;
      });
      // the route chosen last stays the choice: it comes back when an aircraft at one of its airports is chosen
      var c = rt.options[rt.selectedIndex], w = want ? rt.querySelector('option[value="' + want + '"]') : null;
      if (c && c.disabled) rt.value = '';
      if (!rt.value && w && !w.disabled) rt.value = want;
      if (note) note.textContent = !loc ? '' : n ? '' : ' None of your routes includes ' + loc.split(' ').join(', ') + ': create one on the Routes page.';
    };
    ac.addEventListener('change', filter);
    filter();
    // an aircraft id in the list chooses that aircraft in the form without reloading, brings the form to the
    // top of the window and puts the cursor in the route field
    document.querySelectorAll('a[data-pick]').forEach(function (a) {
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        ac.value = a.getAttribute('data-pick');
        filter();
        document.querySelectorAll('a[data-pick]').forEach(function (b) { b.style.fontWeight = b === a ? 'bold' : ''; });
        var h = document.getElementById('assign');
        if (h) h.scrollIntoView({ block: 'start' });
        rt.focus({ preventScroll: true });
      });
    });
  }
  // build 34: a details window remembers its size and position (moves fire no event, so they are checked each second)
  if (window.opener && window.name) {
    var key = 'wingeo_' + window.name.replace(/_\d+$/, ''), last = '';
    var saveGeo = function () {
      var g = JSON.stringify({ w: window.innerWidth, h: window.innerHeight, x: window.screenX, y: window.screenY });
      if (g !== last) { last = g; try { localStorage.setItem(key, g); } catch (e) {} }
    };
    window.addEventListener('resize', saveGeo);
    window.addEventListener('beforeunload', saveGeo);
    setInterval(saveGeo, 1000);
  }
  // build 34b: a details window whose form was changed but not sent asks before the next aircraft or route replaces it
  if (window.opener && window.name) {
    var dirty = false;
    document.addEventListener('change', function (e) { if (e.target && e.target.form) dirty = true; });
    document.addEventListener('submit', function () { dirty = false; });
    window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
  }
  // build 44 (to-do 92): Find an airport on the Policy page: a panel that stays on screen; Insert puts the code (or
  // the name) at the cursor of the policy box last clicked in, with ", " before it after a name or a closing parenthesis
  var ap = document.getElementById('aplookup');
  if (ap) {
    var apRows = JSON.parse(document.getElementById('apdata').textContent), apBox = null, apq = document.getElementById('apq');
    document.addEventListener('focusin', function (e) {
      var t = e.target;
      if (t && t.form && t.form.classList.contains('keepdraft') && (t.tagName === 'TEXTAREA' || (t.tagName === 'INPUT' && (t.type === 'text' || !t.getAttribute('type'))))) {
        apBox = t;
        document.getElementById('apfor').textContent = 'Insert puts the airport into ' + (t.name === 'text' ? 'As text' : t.name === 'groups' ? 'Groups of airports' : t.name.replace(/^set_|^rules_/, '').replace('_', ' ')) + ', at its cursor.';
      }
    });
    var apShow = function () {
      var words = apq.value.toLowerCase().split(/[\s,.]+/).filter(Boolean), n = 0, h = [];
      apRows.forEach(function (r) {
        var hay = (r.c + ' ' + r.n + ' ' + r.k + ' ' + r.r + (r.sh ? ' shared' : '')).toLowerCase().replace(/[.()]/g, ' ');
        if (words.some(function (w) { return hay.indexOf(w) < 0; })) return;
        if (++n > 60) return;
        h.push('<tr><td><b>' + r.c + '</b></td><td>' + r.n + (r.sh ? ' ⇄ shared' : '') + '</td><td>' + r.k + '</td><td>' + r.r + '</td><td class="num">' + r.d.toLocaleString() +
               '</td><td>' + r.s + '</td><td>' + (r.h ? '✓ ' + r.h : '-') + (r.o ? ' (' + r.o + ')' : '') +
               '</td><td><button type="button" data-c="' + r.c + '" data-n="' + r.n.replace(/"/g, '&quot;') + '">Insert</button></td></tr>');
      });
      document.getElementById('aprows').innerHTML = n ? '<table><tr><th>Code</th><th>Name</th><th>Country</th><th>Region</th><th>Miles from ' + (document.getElementById('apdata').getAttribute('data-home') || 'home') + '</th>' +
        '<th>Slots taken</th><th>Yours</th><th></th></tr>' + h.join('') + '</table>' + (n > 60 ? '<p class="muted">' + (n - 60) + ' more: type more of the name.</p>' : '')
        : '<p class="muted">No airport matches.</p>';
    };
    apq.addEventListener('input', apShow);
    document.querySelectorAll('.findap').forEach(function (b) {
      b.addEventListener('click', function () { ap.hidden = false; apShow(); apq.focus(); });
    });
    document.getElementById('apclose').addEventListener('click', function () { ap.hidden = true; });
    ap.addEventListener('keydown', function (e) { if (e.key === 'Escape') ap.hidden = true; });
    document.getElementById('aprows').addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('button[data-c]') : null;
      if (!b) return;
      if (!apBox) { document.getElementById('apfor').textContent = '⚠ Click in a box of the policy first, where the airport should go.'; return; }
      var txt = document.querySelector('input[name=apwhat]:checked').value === 'name' ? b.getAttribute('data-n').replace(/ \(.*\)$/, '') : b.getAttribute('data-c');
      var v = apBox.value, a = apBox.selectionStart, z = apBox.selectionEnd;
      if (a == null) { a = z = v.length; }
      if (/[A-Za-z0-9)]$/.test(v.slice(0, a))) txt = ', ' + txt;
      apBox.value = v.slice(0, a) + txt + v.slice(z);
      apBox.selectionStart = apBox.selectionEnd = a + txt.length;
      apBox.dispatchEvent(new Event('input', { bubbles: true }));
      try { apBox.focus({ preventScroll: true }); } catch (e2) { apBox.focus(); }
    });
  }
  // build 44 (to-do 93): what is typed on the Policy page and not yet used is kept in this browser (for each airline)
  // and shown again with a note, Use / Save or Discard; text the game refused comes back too, to be fixed; leaving the
  // page with changes asks first
  var drafts = [].slice.call(document.querySelectorAll('form.keepdraft')), sending = false;
  if (drafts.length) {
    var errNow = !!document.querySelector('.status.err');
    var fields = function (f) {
      return [].slice.call(f.querySelectorAll('textarea[name], input[name], select[name]')).filter(function (el) {
        return ['hidden', 'submit', 'button', 'radio'].indexOf(el.type) < 0;
      });
    };
    var vals = function (f) { var o = {}; fields(f).forEach(function (el) { o[el.name] = el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value; }); return o; };
    var setVals = function (f, o) { fields(f).forEach(function (el) { if (el.name in o) { if (el.type === 'checkbox') el.checked = !!o[el.name]; else el.value = o[el.name]; } }); };
    var same = function (a, b) { return JSON.stringify(a) === JSON.stringify(b); };
    drafts.forEach(function (f) {
      var key = 'asDraft_' + f.getAttribute('data-draft'), base = vals(f), d = null;
      try { d = JSON.parse(localStorage.getItem(key)); } catch (e) {}
      // build 45: text the game sent back with a repeated line commented out: the policy in force is in data-inforce
      var back = f.querySelector('[data-inforce]');
      if (back) { base[back.name] = back.getAttribute('data-inforce'); d = { v: vals(f), b: base, retry: 1 }; }
      var keep = function () {
        var v = vals(f);
        try { if (same(v, base)) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify({ b: base, v: v })); } catch (e) {}
      };
      if (d && d.sent && !errNow) d = null;               // used without a problem: nothing to keep
      if (d && (d.retry || (d.sent && errNow))) f.setAttribute('data-sentback', '1');
      if (d && d.v && !same(d.v, base)) {
        setVals(f, d.v);
        var btn = f.querySelector('button:not([type=button])'), note = document.createElement('div');
        note.className = 'draftnote';
        var fixq = back && back.getAttribute('data-fix');
        note.innerHTML = '⚠ <b>Unsaved changes kept</b>' + (fixq ? ' (the game put in what was missing, each marked # added: check the values and change them if you like)' :
          d.retry ? ' (the game commented out the repeated line: it now starts with #)' : d.sent ? ' (the game refused them: see the red box at the top; fix them and try again)' :
          same(d.b, base) ? '' : ' (the policy in force has changed since you typed them)') + ': press <b>' + (btn ? btn.textContent : 'Save') +
          '</b>, or <button type="button">Discard</button> to see the policy in force.';
        note.querySelector('button').addEventListener('click', function () { f.discard(); });
        f.insertBefore(note, f.firstChild);
      }
      f.discard = function () {
        setVals(f, base); try { localStorage.removeItem(key); } catch (e) {}
        var n = f.querySelector('.draftnote'); if (n) n.remove();
        f.dispatchEvent(new Event('discarded'));
      };
      keep();
      f.addEventListener('input', keep);
      f.addEventListener('change', keep);
      f.addEventListener('submit', function () {
        sending = true;
        try { localStorage.setItem(key, JSON.stringify({ b: base, v: vals(f), sent: 1 })); } catch (e) {}
        // build 54 (to-do 132, Richard): the page comes back where it was, for more changes
        try { sessionStorage.setItem('asKeepScroll', JSON.stringify({ p: location.pathname, y: window.scrollY })); } catch (e) {}
      });
      f.isDirty = function () { return !same(vals(f), base); };
    });
    // build 52 (to-do 120, Richard): at the first change a panel floats over the page with Save changes and Cancel; it
    // can be dragged out of the way by its title bar and stays until one of its buttons is pressed. Save changes is the
    // form's own Use this policy for now (the order boxes, or As text; build 71, to-do 234: one name for the one action);
    // Cancel is Discard: back to the policy in force
    var panel = null, target = null;
    var formName = function (f) { return /_text$/.test(f.getAttribute('data-draft')) ? 'As text' : 'the order boxes'; };
    var showPanel = function (f) {
      target = f;
      if (!panel) {
        panel = document.createElement('div');
        panel.id = 'savepanel'; panel.className = 'card'; panel.setAttribute('role', 'dialog');
        panel.innerHTML = '<div class="sptitle" title="drag me out of the way">✎ Unsaved policy changes</div><div class="spbody">' +
          '<p class="spwhat" style="margin:0 0 8px"></p><button type="button" class="spsave"><b>Use this policy for now</b></button> ' +
          '<button type="button" class="spcancel">Cancel</button></div>';
        document.body.appendChild(panel);
        try { var pos = JSON.parse(localStorage.getItem('savepanelPos')); if (pos) { panel.style.left = pos.x + 'px'; panel.style.top = pos.y + 'px'; panel.style.right = 'auto'; } } catch (e) {}
        var bar = panel.querySelector('.sptitle'), drag = null;
        bar.addEventListener('pointerdown', function (e) {
          var r = panel.getBoundingClientRect(); drag = { dx: e.clientX - r.left, dy: e.clientY - r.top }; bar.setPointerCapture(e.pointerId); e.preventDefault();
        });
        bar.addEventListener('pointermove', function (e) {
          if (!drag) return;
          var x = Math.max(0, Math.min(window.innerWidth - 60, e.clientX - drag.dx)), y = Math.max(0, Math.min(window.innerHeight - 30, e.clientY - drag.dy));
          panel.style.left = x + 'px'; panel.style.top = y + 'px'; panel.style.right = 'auto';
        });
        bar.addEventListener('pointerup', function () {
          if (!drag) return; drag = null;
          try { localStorage.setItem('savepanelPos', JSON.stringify({ x: parseInt(panel.style.left, 10), y: parseInt(panel.style.top, 10) })); } catch (e) {}
        });
        panel.querySelector('.spsave').addEventListener('click', function () {
          var b = target.querySelector('button[data-save]');
          if (target.requestSubmit) target.requestSubmit(b); else b.click();
        });
        panel.querySelector('.spcancel').addEventListener('click', function () {
          target.discard();
          var other = drafts.filter(function (g) { return g !== target && g.isDirty(); })[0];
          if (other) showPanel(other); else { panel.remove(); panel = null; }
        });
      }
      var b = f.querySelector('button[data-save]');
      panel.querySelector('.spwhat').innerHTML = 'You have changed ' + formName(f) + '. <b>Use this policy for now</b> puts the changes in ' +
        'force; <b>Cancel</b> goes back to the policy in force.';
    };
    drafts.forEach(function (f) {
      var on = function () { if (f.isDirty()) showPanel(f); };
      f.addEventListener('input', on);
      f.addEventListener('change', on);
      if (f.isDirty()) showPanel(f);
    });
    document.querySelectorAll('form.cleardrafts').forEach(function (f) {
      f.addEventListener('submit', function () {
        sending = true;
        drafts.forEach(function (g) { try { localStorage.removeItem('asDraft_' + g.getAttribute('data-draft')); } catch (e) {} });
      });
    });
    document.addEventListener('submit', function () { sending = true; });
    window.addEventListener('beforeunload', function (e) {
      if (sending || !drafts.some(function (f) { return f.isDirty(); })) return;
      e.preventDefault(); e.returnValue = '';
      setTimeout(function () { busy(false); }, 1000);
    });
  }
  // build 44 (to-do 88): an error beeps once (questions are silent for now); "Beep on errors" on the Game page turns
  // it off. Each error has its own number (data-err), so a page shown again for the same error stays quiet.
  var actx = null;
  window.asBeep = function (force) {
    if (!force && document.body.getAttribute('data-beep') !== '1') return false;
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      if (actx.state === 'suspended') actx.resume();
      var o = actx.createOscillator(), g = actx.createGain(), t = actx.currentTime;
      o.type = 'square'; o.frequency.value = 880;
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.15, t + 0.02);
      g.gain.setValueAtTime(0.15, t + 0.33); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.38);
      o.connect(g); g.connect(actx.destination); o.start(t); o.stop(t + 0.4);
      return actx.state !== 'suspended';
    } catch (e) { return false; }
  };
  function beepFor(el) {
    if (!el || !el.classList.contains('err')) return;
    var n = el.getAttribute('data-err'), seen = null;
    try { seen = sessionStorage.getItem('asErrBeeped'); } catch (e) {}
    if (n === seen || document.body.getAttribute('data-beep') !== '1') return;
    try { sessionStorage.setItem('asErrBeeped', n); } catch (e) {}
    if (!window.asBeep()) {
      // the browser may block sound until the page is clicked once: say so, and beep on the first click
      var m = el.querySelector('.mute');
      if (m) m.textContent = '  (🔇 the browser held back the beep; it sounds when you click the page)';
      document.addEventListener('click', function once() { document.removeEventListener('click', once); window.asBeep(); if (m) m.textContent = ''; });
    }
  }
  window.asBeepFor = beepFor;
  beepFor(document.querySelector('.status.err'));
  // build 45 (to-do 96): the policy boxes show line numbers beside the text, grow to show every line, and say under
  // the box which line the cursor is on; when the game refuses text, the line it names is picked out and selected,
  // and the red box has a "Show line N" link
  var lined = [].slice.call(document.querySelectorAll('textarea.lined'));
  var lineStart = function (v, n) { var i = 0; for (var k = 1; k < n; k++) { i = v.indexOf('\n', i); if (i < 0) return v.length; i++; } return i; };
  lined.forEach(function (ta) {
    var wrap = document.createElement('div'), gut = document.createElement('div'), pos = document.createElement('div');
    var mirror = document.createElement('div');
    wrap.className = 'lnwrap'; gut.className = 'lngut'; gut.setAttribute('aria-hidden', 'true');
    pos.className = 'lnpos muted';
    ta.parentNode.insertBefore(wrap, ta);
    wrap.appendChild(gut); wrap.appendChild(ta);
    wrap.parentNode.insertBefore(pos, wrap.nextSibling);
    var cs = getComputedStyle(ta);
    ['fontFamily', 'fontSize', 'lineHeight', 'letterSpacing', 'paddingTop', 'paddingBottom'].forEach(function (k) { gut.style[k] = cs[k]; mirror.style[k] = cs[k]; });
    gut.style.paddingLeft = '6px'; gut.style.paddingRight = '6px';
    mirror.style.cssText += ';position:absolute;visibility:hidden;left:-9999px;top:0;white-space:pre-wrap;overflow-wrap:break-word;word-wrap:break-word;';
    document.body.appendChild(mirror);
    var picked = 0;
    var cur = function () { return ta.value.slice(0, ta.selectionStart || 0).split('\n').length; };
    var draw = function () {
      var lines = ta.value.split('\n'), w = ta.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      mirror.style.width = Math.max(10, w) + 'px';
      mirror.innerHTML = '';
      lines.forEach(function (l) { var dv = document.createElement('div'); dv.textContent = l || '​'; mirror.appendChild(dv); });
      ta.style.height = 'auto';
      ta.style.height = (ta.scrollHeight + 2) + 'px';
      var c = cur(), h = [];
      [].forEach.call(mirror.children, function (dv, i) {
        h.push('<div style="height:' + dv.getBoundingClientRect().height + 'px"' + (i + 1 === picked ? ' class="picked">▶' : i + 1 === c ? ' class="cur">' : '>') + (i + 1) + '</div>');
      });
      gut.innerHTML = h.join('');
      pos.textContent = 'Line ' + c + ' of ' + lines.length;
    };
    var moved = function () {
      var c = cur();
      pos.textContent = 'Line ' + c + ' of ' + ta.value.split('\n').length;
      [].forEach.call(gut.children, function (dv, i) { if (i + 1 !== picked) dv.className = i + 1 === c ? 'cur' : ''; });
    };
    var queued = false;
    var later = function () { if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; draw(); }); } };
    ta.addEventListener('input', later);
    ['keyup', 'click', 'select', 'focus'].forEach(function (ev) { ta.addEventListener(ev, moved); });
    window.addEventListener('resize', later);
    if (window.ResizeObserver) new ResizeObserver(later).observe(ta);
    // build 54 (to-do 136, Richard): a long line no longer wraps unless "Wrap long lines" is ticked (remembered in this
    // browser), so every row on screen is a real line; a wrapped row has no number of its own. "Comment out / Uncomment"
    // (or Ctrl+/) puts # in front of every line the selection touches, whole lines however they wrap, or takes it away
    var tools = document.createElement('div');
    tools.className = 'lntools';
    tools.innerHTML = '<label title="off: every row is one line of the policy"><input type="checkbox" class="lnwrapbox"> Wrap long lines</label> ' +
      '<button type="button" class="lncomment" title="Ctrl+/: # in front of each line the selection touches, or take it away">Comment out / Uncomment</button>';
    pos.parentNode.insertBefore(tools, pos.nextSibling);
    var wbox = tools.querySelector('.lnwrapbox');
    try { wbox.checked = localStorage.getItem('asWrapLines') === '1'; } catch (e) {}
    var setWrap = function () {
      var on = wbox.checked;
      ta.setAttribute('wrap', on ? 'soft' : 'off');
      ta.style.whiteSpace = on ? 'pre-wrap' : 'pre';
      ta.style.overflowX = on ? 'hidden' : 'auto';
      mirror.style.whiteSpace = on ? 'pre-wrap' : 'pre';
      later();
    };
    wbox.addEventListener('change', function () {
      try { localStorage.setItem('asWrapLines', wbox.checked ? '1' : '0'); } catch (e) {}
      lined.forEach(function (t) { if (t.setWrapBox) t.setWrapBox(wbox.checked); });
    });
    ta.setWrapBox = function (on) { wbox.checked = on; setWrap(); };
    var toggle = function () {
      var v = ta.value, a0 = ta.selectionStart || 0, z0 = ta.selectionEnd || a0;
      if (z0 > a0 && v[z0 - 1] === '\n') z0--;
      var a = v.lastIndexOf('\n', a0 - 1) + 1, z = v.indexOf('\n', z0);
      if (z < 0) z = v.length;
      var ls = v.slice(a, z).split('\n');
      var all = ls.every(function (l) { return !l.trim() || /^\s*#/.test(l); });
      ls = ls.map(function (l) { return all ? l.replace(/^(\s*)# ?/, '$1') : (l.trim() ? '# ' + l : l); });
      var mid = ls.join('\n');
      ta.value = v.slice(0, a) + mid + v.slice(z);
      ta.setSelectionRange(a, a + mid.length);
      ta.focus();
      ta.dispatchEvent(new Event('input', { bubbles: true }));
    };
    tools.querySelector('.lncomment').addEventListener('click', toggle);
    ta.addEventListener('keydown', function (e) { if ((e.ctrlKey || e.metaKey) && e.key === '/') { e.preventDefault(); toggle(); } });
    ta.showLine = function (n) {
      var v = ta.value, a = lineStart(v, n), z = v.indexOf('\n', a);
      picked = n;
      try { ta.focus({ preventScroll: true }); } catch (e) { ta.focus(); }
      ta.setSelectionRange(a, z < 0 ? v.length : z);
      draw();
      var g = gut.children[n - 1];
      (g || ta).scrollIntoView({ block: 'center' });
    };
    setWrap();
    draw();
  });
  var errBox = document.querySelector('.status.err');
  if (errBox && lined.length) {
    var msg = errBox.textContent, target = null, n = 0, m;
    lined.forEach(function (ta) {
      var t = ta.getAttribute('data-title');
      if (!target && t && (m = msg.match(new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ' rule (\\d+)')))) { target = ta; n = +m[1]; }
    });
    if (!target && (m = msg.match(/groups, line (\d+)/))) { target = document.querySelector('textarea.lined[name=groups]'); n = +m[1]; }
    if (!target && (m = msg.match(/\bline (\d+)\b/))) { target = document.querySelector('textarea.lined[name=text]'); n = +m[1]; }
    if (target && n) {
      var a = document.createElement('a');
      a.href = '#'; a.className = 'showline'; a.textContent = 'Show line ' + n;
      a.style.marginLeft = '10px';
      a.addEventListener('click', function (e) { e.preventDefault(); target.showLine(n); });
      errBox.insertBefore(a, errBox.querySelector('.mute'));
      if (target.form && target.form.getAttribute('data-sentback') === '1') setTimeout(function () { target.showLine(n); }, 0);
    }
  }
  // build 45 (to-do 97): an in-page link (#waiting, #why, #log, #assign ...) stops below the sticky top bar: every
  // element with an id keeps the bar's height clear above it (CSS scroll-margin-top), kept right when the bar changes
  // height (window size, A- / A+); the page is scrolled to the link's place again once the boxes above it have grown
  var hd = document.querySelector('header');
  var hdr = function () { if (hd) document.documentElement.style.setProperty('--hdr', hd.offsetHeight + 'px'); };
  hdr();
  window.addEventListener('resize', hdr);
  if (hd && window.ResizeObserver) new ResizeObserver(hdr).observe(hd);
  // build 75g (Richard 15 Nov 2026: "Please recall my desire never to hide scroll bars"): a list of more than 12 entries
  // opens as a list box on the page, 14 entries high, with the page's own scroll bar always shown, instead of the
  // browser's drop-down, whose scroll bar the system may hide. A choice is made as before: a click on an entry, or the
  // arrow keys and Enter; Esc or a click elsewhere closes it unchanged. The keyboard on a closed list works as always.
  (function () {
    var LONG = 12, open = null;
    function close(commit) {
      if (!open) return;
      var o = open; open = null;
      o.s.classList.remove('pickopen');
      o.s.removeAttribute('size');
      o.s.style.left = o.s.style.top = o.s.style.minWidth = '';
      if (o.ph.parentNode) o.ph.parentNode.removeChild(o.ph);
      if (!commit) { o.s.value = o.v; return; }
      if (o.s.value !== o.v) o.s.dispatchEvent(new Event('change', { bubbles: true }));
    }
    window.asCloseLongList = close;
    document.addEventListener('change', function (e) {
      if (open && e.target === open.s) e.stopImmediatePropagation();     // moving through the open list chooses nothing yet
    }, true);
    document.addEventListener('mousedown', function (e) {
      var s = e.target && e.target.closest ? e.target.closest('select') : null;
      if (open && s === open.s) return;
      if (open) close(false);
      if (!s || s.multiple || s.disabled || e.button !== 0 || (s.getAttribute('size') && +s.getAttribute('size') > 1) || s.options.length <= LONG) return;
      e.preventDefault();
      var r = s.getBoundingClientRect(), ph = document.createElement('span');
      ph.className = 'pickph';
      ph.style.width = r.width + 'px'; ph.style.height = r.height + 'px';
      s.parentNode.insertBefore(ph, s);
      open = { s: s, ph: ph, v: s.value, fresh: true, t: Date.now() };
      s.classList.add('pickopen');
      s.style.minWidth = r.width + 'px';
      s.size = Math.min(s.options.length, 14);
      var h = s.offsetHeight, top = r.top;
      if (top + h > window.innerHeight - 4) top = Math.max(4, window.innerHeight - h - 4);
      // Richard 21 Dec 2026 (To replace on the Combined page: the list was cut off with no scroll bar): an open list wider
      // than the room to its right moves left, so all of it, its scroll bar too, is inside the window
      var left = Math.max(0, r.left), w = s.offsetWidth;
      if (left + w > document.documentElement.clientWidth - 4) left = Math.max(4, document.documentElement.clientWidth - w - 4);
      s.style.left = left + 'px'; s.style.top = top + 'px';
      s.focus({ preventScroll: true });
      var cur = s.options[s.selectedIndex];
      if (cur) s.scrollTop = Math.max(0, cur.offsetTop - s.clientHeight / 2);
    }, true);
    document.addEventListener('click', function (e) {
      if (!open) return;
      var s = open.s;
      if (open.fresh) { open.fresh = false; if (e.target === s || (e.target.closest && e.target.closest('select') === s)) return; }   // the press that opened it
      if (e.target && e.target.tagName === 'OPTION' && e.target.parentNode && e.target.closest('select') === s) close(true);
      else if (e.target === s && e.offsetX < s.clientWidth) close(true);     // not on its scroll bar
    }, true);
    document.addEventListener('keydown', function (e) {
      if (!open) return;
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(false); }
      else if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); close(true); }
      else if (e.key === 'Tab') close(false);
    }, true);
    document.addEventListener('focusout', function (e) { if (open && e.target === open.s) setTimeout(function () { if (open && document.activeElement !== open.s) close(false); }, 0); });
    window.addEventListener('resize', function () { close(false); });
    window.addEventListener('scroll', function () { if (open && Date.now() - open.t > 400) close(false); });
  })();
  // build 55 (to-do 145) kept the place after a clock button or a Map button, build 54 (to-do 132) after Save changes;
  // build 74y (Richard 14 Nov 2026: "please do NOT jump the pages around after the user makes a selection ... the page
  // should remain focused where it was until the user changes it"): every form, on every page, brings the page back where
  // it was: the window's scroll, each table box's own scroll, and the box or button that had the focus. Not when the
  // answer is a refusal pointing at a line to fix, a form opening another window, or a form marked data-jump (its own
  // place on the page is the point)
  // Richard 21 Dec 2026 (Combined page: he scrolled Your airports to the part he wanted; after a choice was queued and
  // the day moved on, the list was back at its top. STANDING REQUEST: "Please don't change the focus of my lists. Please
  // restore them where I had them before."): every list box that scrolls on its own (table boxes, Your airports, boxes
  // open over the page) is kept by name (the nearest id around it and its class), not by its place in the page, so a
  // message that comes or goes above it cannot hand its place to another box; and the page itself is put back so the
  // first list box in view stands where it stood, even when something above it grew or shrank
  var boxList = function () {
    var seen = {};
    return [].slice.call(document.querySelectorAll('.tw.scr, .scrollbox, .cyours, .xbox, [data-keepscroll]')).map(function (b) {
      var a = b.parentNode && b.parentNode.closest ? b.parentNode.closest('[id]') : null;
      var k = (b.id || ((a ? a.id : '') + '|' + b.className.replace(/\s+/g, '.')));
      seen[k] = (seen[k] || 0) + 1;
      return { k: k + '#' + seen[k], b: b };
    });
  };
  var placeOf = function (f) {
    var el = document.activeElement, foc = null;
    if (el && el !== document.body && el.form === f && el.name) {
      var dv0 = (f.querySelector('input[name=do]') || {}).value || '';
      foc = { id: el.id || '', name: el.name, tag: el.tagName, val: el.tagName === 'BUTTON' || el.type === 'checkbox' || el.type === 'radio' ? el.value : '', fdo: dv0, fa: f.getAttribute('action') || '' };
    } else if (el && el.id) foc = { id: el.id };
    var bl = boxList(), boxes = {}, anc = null;
    bl.forEach(function (e) {
      boxes[e.k] = [e.b.scrollTop, e.b.scrollLeft];
      if (!anc && getComputedStyle(e.b).position !== 'fixed') {
        var r = e.b.getBoundingClientRect();
        if (r.bottom > 0 && r.top < window.innerHeight) anc = { k: e.k, top: r.top };
      }
    });
    return { p: location.pathname, h: location.hash, y: window.scrollY, x: window.scrollX, b: boxes, a: anc, f: foc, t: Date.now() };
  };
  // build 74z (Richard 14 Nov 2026: he pressed Buy a route study, could not tell it was taken, and pressed again): once a
  // button of an alert line (or of any form posting an action) is pressed, every button of that line or form greys out at
  // once, the pressed one marked, until the page comes back; a second press does nothing
  var greyChoice = function (f, e) {
    if (!f || !f.tagName || (f.getAttribute('method') || '').toLowerCase() !== 'post' || (f.getAttribute('action') || '') !== '/action') return;
    var tg = f.getAttribute('target');
    if (tg && tg !== '_self') return;
    var box = (f.closest && f.closest('.alert')) || f;
    var pressed = e.submitter || f.querySelector('button');
    // after every other handler: a press another script cancels (a confirm box, Stop the clock first?) greys nothing
    setTimeout(function () {
      if (e.defaultPrevented) return;
      box.setAttribute('data-sent', '1');
      var bs = [].slice.call(box.querySelectorAll('button, input[type=submit]'));
      bs.forEach(function (b) { b.disabled = true; b.classList.add('chosen'); if (b === pressed) b.classList.add('pressed'); });
      // an answer that leaves the page as it is (a file saved) gives the buttons back
      setTimeout(function () { box.removeAttribute('data-sent'); bs.forEach(function (b) { b.disabled = false; b.classList.remove('chosen', 'pressed'); }); }, 8000);
    }, 0);
  };
  // Richard 19 Nov 2026 (Map page, "a movie of the players acquiring airports and constructing routes"): Show the latest
  // day, key G and the redraw when a run ends keep the page's place too, as a button's form does
  window.asReload = function () {
    try { sessionStorage.setItem('asKeepScroll', JSON.stringify(placeOf(null))); } catch (e) {}
    location.reload();
  };
  var keepPlace = function (f) {
    if (!f || !f.tagName || f.hasAttribute('data-jump')) return;
    var tg = f.getAttribute('target');
    if (tg && tg !== '_self') return;
    if ((f.getAttribute('action') || '').indexOf('#') >= 0) return;
    try { sessionStorage.setItem('asKeepScroll', JSON.stringify(placeOf(f))); } catch (e) {}
  };
  // build 75r: a form whose back is "here" comes back to this very page (its address with its query, no #place)
  var fillHere = function (f) {
    var b = f && f.querySelector && f.querySelector('input[name=back]');
    if (b && (b.value === 'here' || b.getAttribute('data-here') === '1')) { b.setAttribute('data-here', '1'); b.value = location.pathname + location.search; }
  };
  document.addEventListener('submit', function (e) {
    fillHere(e.target);
    var f = e.target, box = f && f.closest && (f.closest('.alert') || f);
    if (box && box.getAttribute && box.getAttribute('data-sent') && (f.getAttribute('method') || '').toLowerCase() === 'post') {
      e.preventDefault(); return;      // build 74z: a second press of a choice already sent
    }
    keepPlace(f); greyChoice(f, e);
  }, true);
  var formSubmit2 = HTMLFormElement.prototype.submit;
  HTMLFormElement.prototype.submit = function () { fillHere(this); keepPlace(this); return formSubmit2.call(this); };
  // a refusal still goes to the line to fix
  var kept = null;
  try { kept = JSON.parse(sessionStorage.getItem('asKeepScroll')); sessionStorage.removeItem('asKeepScroll'); } catch (e) {}
  if (kept && kept.t && Date.now() - kept.t > 120000) kept = null;    // a place kept long ago (a form that never came back)
  // an answer that sends the page to a place of its own (an address ending #try, #log ...) goes there instead
  if (kept && kept.t && location.hash.length > 1 && location.hash !== kept.h && document.getElementById(decodeURIComponent(location.hash.slice(1)))) kept = null;
  if (kept && kept.p === location.pathname && !(errBox && document.querySelector('form[data-sentback]'))) {
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    var back2 = function () {
      window.scrollTo(kept.x || 0, kept.y);
      var kb = kept.b || {}, bl = boxList();
      bl.forEach(function (e) { var v = kb[e.k]; if (v) { e.b.scrollTop = v[0]; e.b.scrollLeft = v[1]; } });
      if (kept.a) bl.some(function (e) {
        if (e.k !== kept.a.k) return false;
        var d = e.b.getBoundingClientRect().top - kept.a.top;
        if (Math.abs(d) >= 1) window.scrollBy(0, d);
        return true;
      });
    };
    var refocus = function () {
      var k = kept.f, el = null;
      if (!k) return;
      if (k.id) el = document.getElementById(k.id);
      if (!el && k.name) {
        [].slice.call(document.querySelectorAll('form')).some(function (f) {
          if ((f.getAttribute('action') || '') !== k.fa || ((f.querySelector('input[name=do]') || {}).value || '') !== k.fdo) return false;
          el = [].slice.call(f.elements).filter(function (x) { return x.name === k.name && x.tagName === k.tag && (!k.val || x.value === k.val); })[0] || null;
          return !!el;
        });
      }
      if (el && el.focus) { try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); back2(); } }
    };
    back2(); setTimeout(function () { back2(); refocus(); }, 0); window.addEventListener('load', back2);
  } else if (location.hash.length > 1 && !(errBox && document.querySelector('form[data-sentback]'))) {
    var tgt = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (tgt) setTimeout(function () { tgt.scrollIntoView({ block: 'start' }); }, 0);
  } else if (!window.asEmbed && !(errBox && document.querySelector('form[data-sentback]'))) {
    // Richard 19 Nov 2026 ("Please leave pages where I put them and don't move them around"; the Aircraft details window
    // went back to the top for each aircraft he gave a route): a page opened by a link, a menu or the next aircraft opens
    // where that page was left last time in this browser tab or window, not at the top
    var pp = null;
    try { pp = JSON.parse(sessionStorage.getItem('asPlace:' + location.pathname)); } catch (e) {}
    if (pp && typeof pp.y === 'number' && (pp.y > 0 || pp.x > 0)) {
      if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
      var back3 = function () { window.scrollTo(pp.x || 0, pp.y); };
      back3(); setTimeout(back3, 0); window.addEventListener('load', back3);
    }
  }
  // every page remembers where it was left (above), per page whatever the aircraft, airport or route it shows
  var savePlace = function () {
    if (window.asEmbed) return;      // to-do 431: a Dashboard panel keeps its place through the Dashboard
    try { sessionStorage.setItem('asPlace:' + location.pathname, JSON.stringify({ x: window.scrollX, y: window.scrollY })); } catch (e) {}
  };
  window.addEventListener('pagehide', savePlace);
  var placeTimer = null;
  window.addEventListener('scroll', function () { clearTimeout(placeTimer); placeTimer = setTimeout(savePlace, 300); }, { passive: true });
  if (/[?&]saved=1/.test(location.search) && window.opener && !window.opener.closed) {
    try { window.opener.location.reload(); } catch (e) {}
  }
  // build 67 (to-do 215, Richard): the Find box. The index (every page's headings, buttons, Explanation boxes, the policy
  // orders and the settings) comes from /find_index the first time the box is used; every word typed must match
  var fb = document.getElementById('findbox'), fr = document.getElementById('findres'), idx = null, hits = [], sel = -1, syn = {};
  // build 68 (to-do 220, Richard): a typed word also matches its everyday synonyms and its singular (fares: fare)
  function alts(w) {
    var a = [w].concat(syn[w] || []);
    if (w.length > 3 && /s$/.test(w)) { var s = w.replace(/(ies)$/, 'y').replace(/(sses|xes|ches|shes)$/, function (m) { return m.slice(0, -2); }).replace(/([^s])s$/, '$1'); if (a.indexOf(s) < 0) a.push(s); (syn[s] || []).forEach(function (x) { if (a.indexOf(x) < 0) a.push(x); }); }
    return a;
  }
  function norm(t) { return (t || '').toLowerCase(); }
  function load(then) {
    if (idx) { then(); return; }
    fr.innerHTML = '<div class="fmuted">reading the pages&hellip;</div>'; fr.style.display = 'block';
    fetch('/find_index').then(function (r) { return r.json(); }).then(function (d) { idx = d.Items || d; syn = d.Synonyms || {}; then(); })
      .catch(function () { fr.innerHTML = '<div class="fmuted">the list could not be read</div>'; });
  }
  function esc2(t) { var d = document.createElement('div'); d.textContent = t; return d.innerHTML; }
  function show() {
    var q = norm(fb.value).split(/\s+/).filter(Boolean);
    if (!q.length) { fr.style.display = 'none'; return; }
    hits = [];
    idx.forEach(function (it) {
      var t = norm(it.Text), all = t + ' ' + norm(it.Desc) + ' ' + norm(it.Page) + ' ' + norm(it.Kind) + ' ' + norm(it.Words), sc = 0;
      for (var i = 0; i < q.length; i++) {
        var al = alts(q[i]), ok = false, best = 0;
        for (var k = 0; k < al.length; k++) {
          if (all.indexOf(al[k]) < 0) continue;
          ok = true;
          var s2 = (t.indexOf(al[k]) >= 0 ? 2 : 0) + (t.indexOf(al[k]) === 0 ? 1 : 0) - (k ? 0.5 : 0);
          if (s2 > best) best = s2;
        }
        if (!ok) return;
        sc += best;
      }
      if (it.Kind === 'page') sc += 1;
      if (it.Kind === 'setting') sc -= 2;      // a button or section before a setting of the same words
      hits.push([sc, it]);
    });
    hits.sort(function (a, b) { return b[0] - a[0] || a[1].Text.length - b[1].Text.length; });
    hits = hits.slice(0, 14).map(function (h) { return h[1]; });
    sel = hits.length ? 0 : -1;
    fr.innerHTML = hits.length ? hits.map(function (it, i) {
      return '<a href="' + esc2(it.Url || '#') + '" data-i="' + i + '"' + (i === sel ? ' class="on"' : '') + '><b>' + esc2(it.Text) +
        '</b> <span class="fmuted">' + esc2(it.Page) + ' &middot; ' + esc2(it.Kind) + '</span>' +
        (it.Desc ? '<br><span class="fmuted">' + esc2(it.Desc) + '</span>' : '') + '</a>'; }).join('') +
      '<a href="/sitemap" class="fmore">Site map: everything on one page</a>'
      : '<div class="fmuted">nothing found; try one word, or the <a href="/sitemap">Site map</a></div>';
    fr.style.display = 'block';
  }
  function mark() { [].forEach.call(fr.querySelectorAll('a[data-i]'), function (a) { a.className = (+a.getAttribute('data-i') === sel) ? 'on' : ''; }); }
  if (fb && fr) {
    fb.addEventListener('focus', function () { load(show); });
    fb.addEventListener('input', function () { load(show); });
    fb.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' && hits.length) { e.preventDefault(); sel = Math.min(hits.length - 1, sel + 1); mark(); }
      else if (e.key === 'ArrowUp' && hits.length) { e.preventDefault(); sel = Math.max(0, sel - 1); mark(); }
      else if (e.key === 'Enter') { e.preventDefault(); var it = hits[sel]; if (it && it.Url) window.asGo(it.Url); else if (!it) window.asGo('/sitemap'); }
      else if (e.key === 'Escape') { fr.style.display = 'none'; fb.blur(); }
    });
    document.addEventListener('click', function (e) { if (!fr.contains(e.target) && e.target !== fb) fr.style.display = 'none'; });
  }
  // a page opened from Find (#find=text): the first heading, button or label with that text is shown and marked
  function findTarget(text) {
    var t = norm(text).trim(), best = null;
    var els = document.querySelectorAll('main h2, main h3, main h4, main button, main summary, main label, main th, main td, main .xbar b, main a');
    for (var i = 0; i < els.length && !best; i++) { if (norm(els[i].textContent).replace(/\s+/g, ' ').trim().replace(/[\u25b8\u25be\u25b6:]+$/, '').trim() === t) best = els[i]; }
    for (var j = 0; j < els.length && !best; j++) { if (norm(els[j].textContent).indexOf(t) >= 0) best = els[j]; }
    return best;
  }
  function goFind() {
    if (location.hash === '#showkeys') {
      try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
      if (window.asKeys) window.asKeys();
      return;
    }
    var m = location.hash.match(/^#find=(.+)$/);
    if (!m) return;
    var el = findTarget(decodeURIComponent(m[1]));
    if (!el) return;
    var xb = el.closest && el.closest('.xbox');
    if (xb) { var btn = document.querySelector('.xbtn[data-x="' + xb.id + '"]'); if (btn) { el = btn; } }
    for (var d = el.parentNode; d; d = d.parentNode) { if (d.tagName === 'DETAILS') d.open = true; }
    el.scrollIntoView({block: 'center'});
    el.classList.add('findhl');
    setTimeout(function () { el.classList.remove('findhl'); }, 6000);
  }
  goFind();
  window.addEventListener('hashchange', goFind);
})();
"""


def page_html(title, head, body):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<meta name=\"color-scheme\" content=\"light dark\"><title>AirlineSim - %s</title><style>%s body { font-size:%dpx; }</style></head>"
            "<body data-keepwin=\"%d\" data-beep=\"%d\" data-turn=\"%s\" data-day=\"%s\">%s<main>%s</main><script>%s</script></body></html>" % (
                esc(title), CSS, font_size(), 1 if UI.get("keepwin", True) else 0, 1 if UI.get("beep", True) else 0,
                esc(turn_signature()), esc(day_drawn()), head, body, JS))


def day_drawn():
    """build 91: the game's date when the page is drawn, which a page drawn with the clock stopped compares every 3
    seconds with the game's (another window can start the clock or play a day); empty while the clock runs"""
    if RUN["on"]:
        return ""
    try:
        return U.date_string(SIM.game_date())
    except Exception:
        return ""


def font_size():
    try:
        return max(FONT_SIZES[0], min(FONT_SIZES[1], int(UI.get("font", 14))))
    except (TypeError, ValueError):
        return 14


# to-do 431 (Richard, 20 Nov 2026, the Dashboard): a page asked for with embed=1 is drawn for a Dashboard panel: no top
# bar or menu, only its date and its own content; links open in the whole window, its own settings (a GET form, such as
# the Map's) stay in the panel
EMBED = threading.local()

EMBED_JS = r"""<script>window.asEmbed = 1;
// in a panel the Map's settings fold away under one line (open or shut as last left), so the map itself is in view
document.addEventListener('DOMContentLoaded', function () {
  var f = document.querySelector('form[action="/map"]');
  if (!f) return;
  var d = document.createElement('details'), sm = document.createElement('summary');
  sm.textContent = 'Map settings (region, airlines, labels, flows)'; d.appendChild(sm);
  try { d.open = localStorage.getItem('asEmbMapSet') === '1'; } catch (e) {}
  d.addEventListener('toggle', function () { try { localStorage.setItem('asEmbMapSet', d.open ? '1' : ''); } catch (e) {} });
  f.parentNode.insertBefore(d, f); d.appendChild(f);
});
document.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('a[href]');
  // to-do 478: in the Dashboard's own window a panel's link opens the page in the game's window, as the page buttons do
  var dw = false; try { dw = window.top.name === 'asimDashboard'; } catch (x) {}
  if (a && !a.target && a.getAttribute('href').charAt(0) !== '#' && !a.hasAttribute('onclick')) {
    if (dw) { e.preventDefault(); var w = window.open(a.href, 'asimMain'); if (w) w.focus(); else window.top.location.href = a.href; }
    else a.target = '_top';
  }
});
document.addEventListener('submit', function (e) {
  var f = e.target;
  if ((f.method || 'get').toLowerCase() === 'get' && !f.querySelector('input[name=embed]')) {
    var h = document.createElement('input'); h.type = 'hidden'; h.name = 'embed'; h.value = '1'; f.appendChild(h);
  }
}, true);
</script>"""


def panel_ui():
    """the page state a panel is drawn with (this browser's seat in a network game), for the panel helper"""
    import pickle
    out = {}
    for k in list(dict.keys(UI)) + [k for k in UI.SEAT_KEYS if k not in dict.keys(UI)]:
        if k in ("status", "err_seq"):
            continue
        v = UI.get(k)
        try:
            pickle.dumps(v, 4)
        except Exception:
            continue
        out[k] = v
    return out


def embed_layout(title, body):
    """a page for a Dashboard panel (embed=1): its date (the Dashboard shows it above the panel) and the page's content"""
    head = ('<header class="embhead" hidden><span class="muted">%s as of <b id="embdate">%s</b></span></header>'
            '%s<style>main { padding:4px 8px 16px; max-width:none; }</style>' % (esc(title), esc(U.date_string(SIM.game_date())), EMBED_JS))
    return page_html(title, head, body)


def details_layout(title, body):
    """a details window (opened by a pop() link): no menus, a Close button; without a window to return to, a link back"""
    head = ('<header><div class="row"><h1>%s</h1> <button onclick="if (window.opener) window.close(); else location.href=\'/tracking\'">Close</button> '
            '<span class="muted">%s &nbsp; (this window stays open until you close it; the game window is still there behind it)</span></div></header>'
            % (esc(title), esc(U.date_string(SIM.game_date()))))
    return page_html(title, head, body)


START_STAMP = int(time.time())  # with err_seq, numbers each error so it beeps once, also after a restart


def error_q(status):
    """build 44 (to-do 88): a status that reports an error: something rejected, or a problem"""
    return str(status).startswith(("Rejected", "Problem"))


def status_html(status, bad, full=None):
    """the status line; an error (build 44) is a red box marked with a cross that beeps once (data-err: which error);
    full: the whole message as hover text when the line shows less (the Combined page, to-do 535)"""
    if error_q(status):
        return '<div class="status bad err" role="alert" data-err="%d-%d">\u2716 %s<span class="mute"></span></div>' % (
            START_STAMP, UI.get("err_seq", 0), esc(status))
    warn = not bad and "\u26a0" in status
    tip = (' title="%s"' % esc(full)) if status and full and full != status else ""      # a message left out has none
    return '<div class="status%s"%s>%s</div>' % (" bad" if bad else " warnline" if warn else "", tip, esc(status))


def home_choice():
    """to-do 255: the Home base box's value for setting the game up again: "largest" when the game was started that way"""
    return "largest" if S.config.get("HomeChoice") == "largest" else (S.config.get("HomeBase") or "")


def new_game_config():
    """build 57 (to-do 48): data/config.json with the Settings page's changes for new games; build 60: and the Game page's
    Other Airlines strength"""
    from . import settings as SET
    # build 72: the Settings page's changes for new games applied only where the page was shown (the Analytical Tool, or
    # the Game Admin); to-do 551 (Richard 21 Dec 2026: MaxFleetSize 200 for future games went back to 100 when he started a
    # new game as his airline in Classic): the Game Admin changes them in every way, so they apply in every way, whoever
    # presses Start new game. "Reset new games to defaults" on the Settings page forgets them.
    nxt = dict(UI.get("config_next") or {})
    if "MaxFleetSize" in nxt and "Regional.MaxFleetSize" not in nxt:
        # a Regional game takes its fleet limit from Regional.MaxFleetSize at its start: the one fleet limit set for new
        # games applies to Regional games too
        nxt["Regional.MaxFleetSize"] = nxt["MaxFleetSize"]
    c = SET.next_config(nxt)
    w = WY.chosen()
    if UI.get("oa_strength") is not None and WY.shown("game.seeds"):
        c.setdefault("OtherAirlines", {})["Strength"] = UI["oa_strength"]
    elif w:
        # build 72 (Richard 5 Nov 2026): Other Airlines at half strength in Classic, full in Enhanced Game and Analytical
        c.setdefault("OtherAirlines", {})["Strength"] = 0.5 if w == "classic" else 1.0
    if w == "classic":
        # build 104a (to-do 512, Richard 5 Dec 2026): Classic has no auctions, for computers as for people
        c.setdefault("Auction", {})["On"] = False
    # build 74 (Richard 10 Nov 2026): Flow mode and its period and policy choices carry over to the next game
    for key, ck, dflt in (("flow_mode", "PassengersBy", "day"), ("flow_period", "FlowPeriod", "week"),
                          ("flow_policies", "FlowPolicies", "weekly")):
        c[ck] = UI.get(key) or dflt
    # to-do 332 (Richard 13 Nov 2026): Route advice, off unless the Game page's switch was turned on
    c.setdefault("RouteAdvice", {})["On"] = bool(UI.get("route_advice", False))
    # to-do 488 (Richard 29 Nov 2026): the start of an airline switched on during the game, as last chosen
    if UI.get("join_start") in ("game", "year"):
        c["JoinStart"] = UI["join_start"]
    # build 92, to-do 483 (Richard 27 Nov 2026: "Default settings should reflect history. Therefore, income tax should
    # default to ON"): every way plays with income tax and depreciation, Classic too (Classic had them off since build 72)
    if w == "analytical":
        # build 72 (Richard 6 Nov 2026): a Regional game in the Analytical Tool has no fleet limit unless the Fleet limit
        # boxes per territory give one (an airline's limit is the sum of its territories'; one without makes it unlimited)
        tl = UI.get("terr_limits") if isinstance(UI.get("terr_limits"), dict) else {}
        c.setdefault("Regional", {})["TerritoryFleetLimits"] = {t: int(v) for t, v in tl.items() if isinstance(v, int) and v > 0}
    return c


def admin_words():
    """what the Game Admin does, in the way to play in force (build 75g: Classic has the Game Admin too, Richard 15 Nov 2026)"""
    if WY.at_least("enhanced"):
        return ("look at any airline's pages (choose it under Viewing), read the log and every airline's actions taken (Log page), "
                "and change a computer's policy" + (" or the settings" if WY.shown("settings.find") else ""))
    return ("look at any airline's pages (choose it under Viewing) and read the log and every airline's actions taken "
            "(Utilities, Log); the Game Admin takes no turns")


def engine_bar_label():
    """which engine plays the days, beside the build in the top bar, in every way to play (the Settings page's Engine card
    says why; Richard 25 Nov 2026: the card is not in the Enhanced Game's menu)"""
    try:
        from . import cppengine as ENG
        st = ENG.status()
    except Exception:
        return ""
    return ' · <span title="%s">%s</span>' % (esc(st["words"]), "C++ engine" if st["plays"] == "C++" else "Python")


def utilities_menu(page, back):
    """build 57 (to-do 149, Richard): Settings, Messages, Log, Export to Claude, Compare and Game Admin in one menu; the
    page keys still work (the links are in the page even while the menu is closed)"""
    items = []
    for key, label in UTILITY_PAGES:
        if not WY.page_shown(key):
            # build 88 (Richard 27 Nov 2026: Settings and Compare cores were there one time and gone the next): a page the
            # Game Admin sees in every way stays in the menu for a player too; choosing it switches to Game Admin and opens it
            if key in WY.ADMIN_PAGES and WY.shown("admin"):
                for href, text in ([("/settings", label), ("/settings#cores", "Compare cores")] if key == "settings" else [("/" + key, label)]):
                    # to-do 549: Settings works before a way to play is chosen, so it is not greyed out with the rest
                    items.append('<form method="post" action="/action" class="inline%s">%s%s%s<button class="linkish" title="the '
                                 'Game Admin\'s page: choosing it switches you to Game Admin (Utilities, Game Admin) and opens '
                                 'it">%s (as Game Admin)</button></form>' % (" wayok" if key == "settings" else "",
                                                                            hidden("do", "act_as"), hidden("back", href),
                                                                            hidden("p", "ADMIN"), esc(text)))
            continue        # build 72: only the way's own pages
        items.append('<a href="/%s" data-page-key="%s" title="key %s"%s>%s<small class="pk">%s</small></a>' % (
            key, PAGE_KEYS[key], PAGE_KEYS[key].upper(),
            ' class="%s"' % " ".join(c for c in ("cur" if key == page else "", "wayok" if key == "settings" else "") if c)
            if key == page or key == "settings" else "",
            ("&#9654; " if key == page else "") + esc(label), PAGE_KEYS[key].upper()))
        if key == "log":
            items.append('<a href="/game#claude" title="the Game page\'s box for a question to Claude">Export to Claude</a>')
        if key == "settings":
            # to-do 452: the timing of one core against all cores on this computer, on the Settings page
            items.append('<a href="/settings#cores" title="the Settings page\'s Engine cores box: time this computer on one '
                         'core and on all cores, then choose">Compare cores</a>')
    if WY.shown("admin"):
        items.append('<form method="post" action="/action" class="inline">%s%s%s<button class="linkish" title="%s">%s</button></form>' % (
                         hidden("do", "act_as"), hidden("back", back), hidden("p", "ADMIN"), admin_words(),
                         "Game Admin (on)" if admin_q() else "Game Admin"))
    # build 72: the way to play, changed at any time
    items.append('<a href="/way"%s title="Classic, Enhanced Game or Analytical Tool: what the pages show">%sWay to play: %s</a>' % (
        ' class="cur"' if page == "way" else "", "&#9654; " if page == "way" else "", esc(way_bar_label())))
    # road-trip test (Richard 19 Nov 2026): a way out of the car: started from a file manager there is no window to close
    if NP.seat_airline() is None:
        items.append('<form method="post" action="/action" class="inline" onsubmit="return confirm(\'Save the game and quit '
                     'AirlineSim? Start it again and press Go on with it to carry on.\')">%s%s<button class="linkish" title="saves '
                     'the game as Auto_Quit and stops the program">Save and quit</button></form>' % (
                         hidden("do", "quit"), hidden("back", "/quit")))
    cur = page in dict(UTILITY_PAGES) or page == "way"
    return ('<details class="umenu" id="umenu"><summary%s>%sUtilities &#9662;</summary><div class="umenu-list">%s</div></details>'
            """<script>(function(){var m=document.getElementById('umenu'); if(!m) return;
document.addEventListener('click',function(e){ if(m.open && !m.contains(e.target)) m.open=false; });
document.addEventListener('keydown',function(e){ if(e.key==='Escape') m.open=false; });})();</script>""" % (
                ' class="cur"' if cur else "", "&#9654; " if cur else "", "".join(items)))


# build 104b (to-do 513, Richard 7 Dec 2026): on one screen with Take turns, End my turn leaves a neutral hand-over page,
# with no airline's figures, until the next person says who they are (naive bots Ann and Bob, 5 Dec: the screen stayed on
# the last player's page, so the next one read their cash and queued picks before choosing)
HANDOVER = {"on": False, "ended": None}


def handover_q():
    """the hand-over page is up: one screen (not a network game), Take turns on, an airline has just ended its turn"""
    return bool(HANDOVER["on"]) and TT.on_q() and not NP.on_q() and SIM.game_loaded_q() and not admin_q()


def handover_layout(title=""):
    """the hand-over page: who has ended, whether the clock is playing the turn, who is still to move, and a button per
    human airline to say who is at the screen; no cash, routes, queue or other figures of any airline"""
    ended = HANDOVER.get("ended")
    left = TT.still_to_move()
    lines = []
    if ended in S.players:
        lines.append("<p><b>%s has ended its turn.</b></p>" % esc(U.player_name(ended)))
    if RUN["on"]:
        lines.append("<p>Every airline has ended its turn: the clock is playing the turn (this page looks again every few "
                     "seconds).</p>")
    elif left:
        lines.append("<p>Still to move: <b>%s</b>. Turn to %s.</p>" % (esc(TT.names(left)), esc(TT.state().get("plays_to", ""))))
    lines.append("<p><b>Who is at the screen?</b></p>")
    btns = []
    for x in TT.humans():
        tag = "to move" if x in left else "turn ended"
        btns.append('<form method="post" action="/action" class="inline">%s%s%s<button style="font-size:1.15em;min-width:10em"%s>'
                    'I am %s</button> <span class="muted">(%s)</span></form>' % (
                        hidden("do", "handover_pick"), hidden("p", x), hidden("back", "/game"),
                        " disabled" if RUN["on"] else "", esc(U.player_name(x)), tag))
    lines.append('<div class="row">%s</div>' % " &nbsp; ".join(btns))
    lines.append('<p class="muted">This page shows no airline\'s figures, so the next person does not see what the last '
                 'one did or queued. Each person picks their own airline here.</p>')
    head = ('<header><h1>%s</h1></header>%s' % (esc(U.date_string(SIM.game_date())),
                                                 '<meta http-equiv="refresh" content="3">' if RUN["on"] else ""))
    return page_html("Whose turn?", head, "".join(lines))


def layout(page, title, body):
    if getattr(EMBED, "on", False):
        return embed_layout(title, body)
    if handover_q():
        return handover_layout(title)
    p = ensure_player()
    humans = [(q, U.player_name(q)) for q in U.player_ids() if U.human_q(q)]
    # build 55 (to-do 152): the computer airlines can be acted as too, marked so
    actable = humans + [(q, U.player_name(q) + " (computer)") for q in U.player_ids() if U.computer_q(q)
                        and (WY.shown("act_computer") or q == p)]      # build 72: the computers only in the Analytical Tool
    seat_p = NP.seat_airline()
    if seat_p in S.players:
        actable = [(seat_p, U.player_name(seat_p))]     # build 75: a network game's seat plays its own airline only
    cash = S.players[p]["Cash"]
    # build 75r: the top bar's buttons (Next day, text size, acting as ...) come back to this very page, its query too
    # (Reports, Routes considered stayed Routes considered; before, "/reports" opened the first report)
    back = "here"
    status = U.with_route_airports(UI.get("status", ""))     # to-do 420: routes named with their airports
    bad = error_q(status)
    # build 43 (to-do 81): a stop with a question from the policy is shown like a warning, with a mark as well as colour
    if "your policy asks you" in status:
        bad, status = True, "\u26a0 " + status
    # to-do 330 (Richard 13 Nov 2026): the top bar is two boxes. The game's state: the date (and not started) and Acting as; the world,
    # the way to play, the build and Start a new game; Cash available with its notes (to-do 329); the status line. The clock and the
    # pages: the clock buttons; Find, the text size and the keys; the pages. Each box's width follows the window only, so
    # a message that comes and goes moves nothing.
    bar = ["<h1>%s%s</h1>" % (esc(U.date_string(SIM.game_date())), " &nbsp;GAME OVER" if SIM.game_over_q() else ""),
            '<form method="post" action="/action" class="inline">%s%s Acting as %s</form>' % (
                hidden("do", "act_as"), hidden("back", back),
                select("p", (actable or [(p, U.player_name(p))]) + ([("ADMIN", "Game Admin")] if (WY.shown("admin") or admin_q()) and not seat_p else []),
                       "ADMIN" if admin_q() else p,
                       'onchange="this.form.submit()" title="the airline you play (a computer airline too: it goes on playing by its '
                       'policy, and what you do for it is noted in its messages); Game Admin: %s"' % admin_words())),
            ('<form method="post" action="/action" class="inline">%s%s Viewing %s</form>' % (
                hidden("do", "admin_view"), hidden("back", back),
                select("p", [(x, U.player_name(x) + ((" (%s)" % U.gone_word(x)) if S.players[x].get("Bankrupt") else
                                                   " (%s)" % S.players[x]["Type"].lower())) for x in U.player_ids()], p,
                       'onchange="this.form.submit()"')) if admin_q() else ""),
            cash_banner(p, cash),
            # build 39 (38.13): under Next day, whether the game is working or waiting for you (the page script switches it)
            '<span class="nd">%s<span id="busy" class="busy" role="status" aria-live="polite">'
            '<span class="bmark">&ndash;</span> <span class="bword">waiting for you</span></span></span>' % button(
                "advance", "Next day", back, hidden("days", "1"), attrs='data-key="d" title="key D"'),
            button("advance", "Next week", back, hidden("days", "7"), attrs='data-key="w" title="key W"'),
            button("advance", "Next 1st/15th", back, hidden("days", "half"), attrs='data-key="h" title="to the next 1st or 15th of a month (key H)"'),
            button("advance", "Next month", back, hidden("days", "month"), attrs='data-key="m" title="key M"'),
            # build 74s (naive bot H2 started a 92-day run by mistake: the box had no name of its own for a screen reader or a
            # test driver, only its neighbour's): a labelled box and a button that says what it does. Build 75t (Richard 20 Nov
            # 2026): the box plays days, weeks, months or years (calendar months and years, to the same day of the month)
            '<form method="post" action="/action" class="inline" aria-label="Play a length of time">%s%s%s<input class="num" '
            'name="n" id="ndays" value="%d" size="4" aria-label="how many days, weeks, months or years to play" '
            'title="how many days, weeks, months or years to play"> %s '
            '<button id="playbtn" title="play the number of days, weeks, months or years in the box; months and years run to the same day '
            'of the month">Play</button></form>' % (
                hidden("do", "advance"), hidden("back", back), hidden("days", "n"), UI.get("ndays", 30),
                select("unit", [(x, x) for x in U.RUN_UNITS], UI.get("nunit", "days") if UI.get("nunit") in U.RUN_UNITS
                       else "days", 'id="nunit" aria-label="days, weeks, months or years"')),
            # build 67 (to-do 217, Richard): the game starts with the first progress button; until then it says so
            ('<b title="the Players table and the aircraft types set the game up again until you press Next day, Next week, '
             'Next 1st/15th, Next month or Play">&#9655; not started</b>' if SIM.game_loaded_q() and not SIM.started_q() else ""),
            # Richard 19 Nov 2026: a link, named so (it took him to the form; the form's button starts the game)
            '<a href="/game#new" title="goes to the Start a new game form on the Game page; its button Start new game with '
            'the players above starts the game">Link to Start new game</a>',
            # to-do 246 (Richard 11 Nov 2026): back to the way-to-play choice from every page, not only Utilities
            '<a href="/way" title="Classic, Enhanced Game or Analytical Tool: change how the game is shown (a game not '
            'started yet is set up again with the way\'s settings)">Way to play: %s</a>' % esc(way_bar_label()),
            # build 67 (to-do 215, Richard): Find (key /)
            # build 74h (to-do 323): no policy orders where the way to play has no Policy page
            ('<span class="findwrap"><input id="findbox" type="search" placeholder="Find (key /)" autocomplete="off" '
             'aria-label="Find a page, section, button, policy order, report or setting" title="type a word: pages, sections, '
             'buttons, policy orders, reports and settings (key /)"><div id="findres" role="listbox"></div></span>').replace(
                ", policy orders", "" if not WY.page_shown("policy") else ", policy orders").replace(
                ", policy order", "" if not WY.page_shown("policy") else ", policy order"),
            '<span class="muted">build %s%s</span>' % (esc(BUILD), engine_bar_label()) + (
                ' <b title="every airport keeps its place, but its population and income were dealt out at random (Game page)">'
                '⇄ %s</b>' % esc(D.world_label()) if D.world_mode() != "off" else ""),
            '<span>Text %s%s</span>' % (button("font", "A\u2212", back, hidden("d", "-1"), attrs='title="smaller text"'),
                                        button("font", "A+", back, hidden("d", "1"), attrs='title="larger text"')),
            '<span class="muted keys" title="keys work when you are not typing in a box">keys: D day, W week, M month, '
            '<a href="#" onclick="window.asKeys && window.asKeys(); return false;">? all keys</a></span>']
    assert len(bar) == 16
    if TT.on_q():
        # build 74x (to-do 381): with Take turns on, End my turn takes the place of the clock buttons
        bar[4:9] = [turn_bar_html(p, back), "", "", "", ""]
    line = lambda xs, cls="": '<div class="hline%s">%s</div>' % (cls, " ".join(x for x in xs if x))
    pend = way_pending()
    head = ['<header><div class="hboxes"><div class="hbox hgame" aria-label="the game">',
            # build 74zb (Richard 14 Nov 2026): Cash available on the top line, right of Acting as (it wraps under on a narrow window)
            ''.join(line([bar[0], status_html(short_status(page, status), bad, status), bar[9], bar[1], bar[2]], " htop hcmb")
                    + line([bar[3], net_seat_html(), '<span class="hsmall">%s</span>' % bar[13]], " htop")
                    + line([bar[11], bar[10]], " hsmall")
                    if page == "combined" else
                    # build 74zb (Richard 14 Nov 2026): Cash available on the top line, right of Acting as (it wraps under on a
                    # narrow window); build 75g: the month's wall-clock time on the status line's row, at its right end
                    line([bar[0], bar[9], bar[1], bar[2], bar[3], net_seat_html()], " htop") + line([bar[13], bar[11], bar[10]], " hsmall")
                    + '<div class="hstatrow">' + status_html(short_status(page, status), bad, status) + month_time_line(page) + '</div>'),
            # the Combined page (Richard 8 Dec 2026, his 14-inch laptop): two lines, the status line right of the date, the
            # build right of Cash available
            '</div><div class="hbox hsteps%s" aria-label="the clock and the pages">' % (" wayoff" if pend else ""),
            # to-do 415 (Richard 17 Nov 2026): until a way to play is pressed, the clock buttons, Find and the pages are greyed
            # out and say why in words (not by the grey alone); pressed anyway, they are refused with a message
            ('<div class="waynote" role="note">&#9208; Not yet: choose a way to play first (Classic, Enhanced Game or '
             'Analytical Tool, on this page). These buttons and pages work once you have.</div>' if pend else ""),
            line(bar[4:9], " off" if pend else ""),
            # to-do 540 (Richard 9 Dec 2026): Stop is with the clock buttons, under Play, always there (pressed while the
            # clock is stopped it does nothing); before, it was only in the line below the boxes while the clock ran
            line(['<span class="off">%s</span>' % bar[12] if pend else bar[12], bar[14], bar[15],
                  '<span class="hstop%s">%s</span>' % (" off" if pend else "", stop_button(back))], " hsmall"),
            '<nav class="off">' if pend else "<nav>"]
    for key, label in PAGES:
        if not WY.page_shown(key):
            continue        # build 72: the way to play shows only its own pages
        # build 48 (to-do 102): each page has a key, shown beside its name
        head.append('<a href="/%s" data-page-key="%s" title="key %s"%s>%s<small class="pk">%s</small></a>' % (
            key, PAGE_KEYS[key], PAGE_KEYS[key].upper(), ' class="cur"' if key == page else "",
            ("&#9654; " if key == page else "") + esc(label), PAGE_KEYS[key].upper()))
    head.append(utilities_menu(page, back))
    head.append('</nav></div></div>' + start_ask_html(back) + run_banner(back, page))
    # shown on every page for as long as it is true (build 32): aircraft that cannot fly, and this month's new aircraft types
    if UI.get("act_ask") in S.players and UI["act_ask"] != p:
        # build 74x (to-do 382): acting as another person's airline asks first
        q = UI["act_ask"]
        head.append('<div class="alert" role="alert">\u26a0 <b>%s</b> is another person\'s airline. Act as %s? Everything you do '
                    'then is done for %s, and its messages will say the screen was switched. %s %s</div>' % (
                        esc(U.player_name(q)), esc(U.player_name(q)), esc(U.player_name(q)),
                        button("act_as", "Act as %s" % U.player_name(q), back, hidden("p", q) + hidden("sure", "1")),
                        button("act_as_no", "Stay as %s" % U.player_name(p), back)))
    if admin_q():
        head.append('<div class="alert">Game Admin: you are looking at <b>%s</b> (%s) as its own players see it. You may change a '
                    'computer airline\'s policy on the Policy page; other buttons that play an airline are refused: choose the airline '
                    'under Acting as to play it.</div>' % (
                        esc(U.player_name(p)), U.gone_word(p) if S.players[p].get("Bankrupt") else esc(S.players[p]["Type"].lower())))
    pl = S.players[p]
    if "RedDeadline" in pl:
        left = pl["RedDeadline"] - U.current_day()
        head.append('<div class="alert"><b>Cash is below zero.</b> %s is bankrupt only if cash stays below zero until the end '
                    'of %s (%d days); back above zero at the end of any day, and the warning is over with no penalty. '
                    'Until then you can order no aircraft and buy no landing rights.</div>' % (
                        esc(U.player_name(p)), esc(U.date_string(U.civil_from_days(pl["RedDeadline"]))), max(0, left)))
    # build 58 (to-do 171, Richard): an airline that cannot earn anything, on every page for as long as it is true
    if pl.get("StrandedSince"):
        head.append(stranded_line(p))
    # build 61 (Richard): an airline over the fleet limit, on every page until it is back at the limit
    if FC.state(p):
        head.append(fleet_line(p))
    # build 43 (to-do 81): a question from the policy, as visible as a proposal
    if pl.get("PolicyAskOpen"):
        txt = pl.get("PolicyAskText", "")
        head.append('<div class="alert">\u26a0 <a href="/policy">Your policy asks you</a>: %s</div>' % esc(txt))
    waiting = POL.suggestions(p) if p in S.players else []
    if waiting:
        head.append('<div class="alert"><a href="/policy#waiting">Your policy proposes %d thing%s</a>: OK or Dismiss on the Policy page.</div>' % (
            len(waiting), "" if len(waiting) == 1 else "s"))
    # to-do 277 (13 Nov 2026, naive-bot tests): a queued landing-rights purchase that was not made, until the player presses OK
    if pl.get("RightsLost"):
        head.append('<div class="alert">&#9888; <a href="/airports">Landing rights not bought</a>: %s. '
                    '<form method="post" action="/action" style="display:inline">%s%s<button>OK</button></form></div>' % (
                        esc("; ".join("%s on %s (%s)" % (x["Airport"], U.date_string(x["Date"]), x["Why"]) for x in pl["RightsLost"])),
                        hidden("do", "rights_lost_seen"), hidden("back", "here")))
    if U.human_q(p) and A.idle_cash_alert_q(p):
        head.append(idle_cash_line(p))
    # to-do 481 (Richard 27 Nov 2026): a route made by hand that loses badly, which the policy cannot touch: a line on
    # every page that sends you to the warning above Your routes (on the Routes page that warning is in view already)
    for x in (hand_losses(p) if page != "routes" else []):
        head.append(hand_loss_line(x))
    lost = [a for a in no_route_aircraft(p) if not (POL.mode(p, "RouteIdle") == "act" and a["Id"] not in S.players[p].get("PolicyNothing", {}))]
    if lost:
        # build 74zb (Richard 14 Nov 2026): each aircraft's id opens its window, where it can be put on a route
        line_html = '<a href="/fleet">%d aircraft without a usable route</a>: %s' % (
            len(lost), ", ".join(aircraft_window_link(a["Id"]) + " at " + esc(a["Location"]) for a in lost))
        if page != "combined":
            head.append('<div class="alert">%s</div>' % line_html)
        elif idle_popup_due():
            # Richard 8 Dec 2026: the Combined page has no red line (the Fleet column says how many are without a route);
            # from the fourth month of the game it opens a box over the page instead, until closed for that day
            key = "%s|%s" % (U.date_string(U.current_date()), ",".join(a["Id"] for a in lost))
            head.append('<div class="alert idlebox" data-k="%s">%s</div>' % (esc(key), explanation_box(
                "cidle", "Aircraft without a usable route", '<p class="warn">%s</p><p class="muted">Give each a route in '
                '<i>Your aircraft</i> (Fleet column) or in its own window.</p>' % line_html, label="Without a route",
                open_=True, width="min(560px,94vw)")) + IDLE_POPUP_JS)
    if page == "combined" and error_q(status):
        head.append(error_popup(status))
    yr, mo = U.current_date()[:2]
    for kind, t in D.type_announcements(yr, mo):
        head.append('<div class="alert">%s</div>' % esc(D.type_announcement_text(kind, t)))
    head.append('</header>')
    return page_html(title, "".join(head), body)


HAND_LOSS_SHARE = 0.25      # to-do 481: "losing badly": last month's loss at least a quarter of the route's revenue
_HAND_LOSS_MEMO = {}


def hand_losses(p):
    """to-do 481 (Richard 27 Nov 2026: "when a handmade route is doing really badly, provide a warning to the user that the
    policy is unable to touch the handmade route that is losing badly (and say which route it is)"): the routes made by
    hand that the policy flagged as losing (TrimLosers, PolicyLosing) for 2 months or more in a row, whose loss last month
    was at least HAND_LOSS_SHARE of their revenue; [{"id", "stops", "months", "loss", "revenue"}], worst first. Read from
    last month's route report, once a day"""
    if p not in S.players or not U.human_q(p):
        return []
    rs = [r for r in A.routes_of(p) if (r.get("PolicyLosing") or {}).get("Months", 0) >= 2
          and U.current_day() - r["PolicyLosing"].get("Day", -10 ** 9) <= 40 and r.get("KeepLast")]
    if not rs:
        return []
    key = (id(S.data), p, U.current_day(), tuple(sorted(r["Id"] for r in rs)))
    if _HAND_LOSS_MEMO.get("key") != key:
        from . import reports as RPT
        rows = {x["Route"]: x for x in RPT.route_summary_report(p, "LastMonth")}
        out = []
        for r in rs:
            x = rows.get(r["Id"])
            if not x or x["Profit"] >= 0:
                continue
            rev, loss = max(0.0, x.get("Revenue") or 0.0), -x["Profit"]
            if loss >= HAND_LOSS_SHARE * rev:
                out.append({"id": r["Id"], "stops": list(r["Airports"]), "months": r["PolicyLosing"]["Months"], "loss": loss,
                            "revenue": rev, "aircraft": x.get("Aircraft", 0)})
        _HAND_LOSS_MEMO.clear()
        _HAND_LOSS_MEMO.update(key=key, out=sorted(out, key=lambda y: -y["loss"]))
    return [dict(y) for y in _HAND_LOSS_MEMO["out"]]


def hand_loss_line(x):
    return ('<div class="alert" role="alert">&#9888; <b>Route %s (%s) loses badly, and your policy keeps its last aircraft</b> (its '
            'Keep last switch is on): last month it lost %s on revenue of %s, %d months in a row. See <a href="/routes#handlosing">Your '
            'routes</a> on the Routes page.</div>' % (
                esc(x["id"]), esc("-".join(x["stops"])), esc(U.fmt_money(x["loss"])), esc(U.fmt_money(x["revenue"])), x["months"]))


def no_policy_note(p):
    """to-do 531 (Richard 8 Dec 2026): where policies are shown, the idle-cash warnings say when no policy is in force for
    the airline (its Policy at start only applies to new games), with a link to the Policy page's Load policy"""
    if not WY.page_shown("policy") or S.players[p].get("Policy") is not None:
        return ""
    return ('No policy is in force for %s: <a href="/policy#load">Load policy</a> on the Policy page puts one in force at once.'
            % esc(U.player_name(p)))


def idle_cash_line(p):
    """build 74s (to-do 372, naive bot H2: the cash box's note said idle 6 months, and the bot never bought the route study
    while its cash grew from $3.5M to $12.6M): a line on every page, as the rights alert, with the study's Buy button (with
    Route advice off) or a link to Best new routes (on); Not now hides it until next month"""
    from . import advice as ADV
    from . import market as MK
    idle = A.idle_cash_months(p)
    head = "&#9888; Cash %s idle %d months, nothing on order." % (esc(U.fmt_money(A.cash_available(p))), idle)
    if no_policy_note(p):
        head += " " + no_policy_note(p)
    if ADV.shown():
        what = (' <a href="/reports?report=Considered&amp;best=1#best">Best new routes</a> (Reports, Routes considered) ranks the '
                'new routes between your airports, for every type you can order.')
    else:
        rs = S.players[p].get("RouteStudy")
        what = (' A route study (%s) ranks the best new routes between your airports, for every type you can order, long '
                'routes for the bigger aircraft included%s. <form method="post" action="/action" style="display:inline">%s%s'
                '<button>Buy a route study</button></form>' % (
                    esc(U.fmt_money(MK.cost("detailed"))),
                    "; your last one, of %s, is on Reports, Routes considered" % esc(U.date_string(rs["Date"])) if rs else "",
                    hidden("do", "route_study"), hidden("back", "here")))
    return ('<div class="alert">%s%s <form method="post" action="/action" style="display:inline">%s%s<button>Not now</button>'
            '</form></div>' % (head, what, hidden("do", "idle_cash_seen"), hidden("back", "here")))


def way_bar_label():
    """to-do 292 (13 Nov 2026, naive-bot tests): before the first choice the bar said "Analytical Tool" (ways.way's default,
    every page shown) as though it had been chosen"""
    return WY.label() if WY.chosen() else "not chosen yet (every page shown)"


def cash_banner(p, cash, as_of=None):
    """build 62 (to-do 198, Richard): the banner shows Cash available, what may really be spent now (cash less today's
    queued purchases and the income tax kept back, fleet.cash_available); hovering shows the breakdown, with the cash in
    the bank. Bankruptcy and the below-zero lines go by the cash in the bank, which a payment draws on."""
    if p not in S.players:
        return '<span class="cash%s">Cash %s</span>' % (" neg" if cash < 0 else "", esc(U.fmt_money(cash)))
    avail = A.cash_available(p)
    q = A.committed_cash(p)
    tax = A.tax_held_text(p)
    tip = "Cash in the bank %s" % U.fmt_money(cash) + ("; less today's queued purchases %s" % U.fmt_money(q) if q > 0 else "") \
        + ("; less %s" % tax if tax else "") + ("; available to spend %s" % U.fmt_money(avail)) \
        + ". Bankruptcy goes by the cash in the bank."
    # to-do 291 (13 Nov 2026, naive-bot tests): the bar says why cash available fell when a purchase was queued, though it is
    # paid at the end of the day. to-do 329 (Richard 13 Nov 2026): that text, and the cash in the bank when it is below
    # zero, go in a line of their own under "Cash available", kept (empty) when there is nothing to say, so the bar keeps
    # its width and height
    sub = []
    if as_of:
        # to-do 539 (Richard 9 Dec 2026): while the clock runs, the figures are those of the latest monthly save
        sub.append("as of %s (monthly save, while the clock runs)" % as_of)
        tip += " While the clock runs, these figures are those of the monthly save of %s; they are exact again when the clock stops." % as_of
    elif q > 0:
        sub.append("already taken off: %s queued today, paid at end of day" % U.fmt_money(q))   # to-do 350 (naive-bot tests)
    # to-do 538 (Richard 8 Dec 2026): the cash in the bank is on the line itself now, beside Cash available
    # build 74s (to-do 373): sales asked for and not made yet; their money is not in Cash available until they are
    sales = A.sales_to_come(p)
    if sales:
        val = sum(x["Value"] for x in sales)
        sub.append("sale%s to come: about %s, when made" % ("" if len(sales) == 1 else "s", U.fmt_money(val)))
        tip += " Sales to come, not counted yet: " + "; ".join(
            "%s about %s, %s" % (x["Aircraft"], U.fmt_money(x["Value"]), ("when it lands at %s, about %s" % (x["At"], U.time_string(x["Lands"])))
                                 if x["Lands"] is not None else "at the end of today") for x in sales) + "."
    sub = [esc(x) for x in sub]
    from . import advice as ADV
    idle = A.idle_cash_months(p) if U.human_q(p) else 0
    if idle >= A.IDLE_CASH_MONTHS and not q:
        # build 74r (to-do 371, naive bot E2: with Route advice off it never found the route study and ended with 80% of
        # its net worth idle): say so, and where to find routes
        sub.append('idle %d months, nothing on order: %s' % (
            idle, '<a href="/reports?report=Considered#best">buy a route study</a>' if not ADV.shown()
            else '<a href="/reports?report=Considered&amp;best=1#best">see Best new routes</a>'))
        if no_policy_note(p):
            sub.append('no policy in force: <a href="/policy#load">Load policy</a>')
    # to-do 538 (Richard 8 Dec 2026, a report's cash differed from the bar's): both figures, the cash in the bank first
    return ('<span class="cashbox" title="%s"><span class="cash"><span class="cbank%s">Cash in bank %s</span>&ensp; '
            '<span class="cavail%s">Cash available %s</span></span><span class="cashsub">%s</span></span>' % (
                esc(tip), " neg" if cash < 0 else "", esc(U.fmt_money(cash)), " neg" if avail < 0 else "", esc(U.fmt_money(avail)),
                "; ".join(sub) if sub else "&nbsp;"))


def short_status(page, status):
    """the Combined page's status line: no message about choosing the way to play or setting the game up (the way is
    named on the line above it, and the other pages keep the whole message)"""
    if page != "combined" or not status:
        return status
    if status.startswith("Way to play:"):
        return ""
    # to-do 535 (Richard 8 Dec 2026): minimalist: a message shows its first sentence only on one line (the whole message
    # is the hover text), so "Players saved. ..." from the Game page is two words here; an error is shown whole in a
    # box over the page (to-do 536, error_popup)
    m = re.match(r"(.+?(?<!\bSt)(?<!\bMt)(?<!\bFt)(?<!\bU\.S)[.!?])(\s|$)", status)     # not "St. Louis"
    return m.group(1) if m else status


def error_popup(status):
    """to-do 536 (Richard 7-8 Dec 2026): on the Combined page an error opens in a box over the page, so the page keeps
    its layout; the status line keeps the first sentence, red, on its one line. The box can be moved and closed (Esc)"""
    title = "Refused" if str(status).startswith("Rejected") else "Problem"
    return '<div class="alert errpop">%s</div>' % explanation_box(
        "cerr", title, '<p class="err" style="color:var(--bad);font-weight:bold">&#10006; %s</p>' % esc(status), label=title, open_=True, width="min(560px,94vw)")


def idle_popup_due():
    """the Combined page's box about aircraft without a usable route opens from the fourth month of the game on (the
    first three months, aircraft wait for landing rights and routes as a matter of course)"""
    start = list((S.config or {}).get("StartDate") or U.current_date())
    y, m = U.current_date()[:2]
    return (y - start[0]) * 12 + (m - start[1]) >= 3


# the box opens with the page until it is closed; closed, it stays closed for the same day and the same aircraft
IDLE_POPUP_JS = r"""<script>(function () {
  var d = document.querySelector('.idlebox'); if (!d) return;
  var k = 'asIdle:' + d.getAttribute('data-k'), box = document.getElementById('cidle');
  try { if (sessionStorage.getItem(k)) { box.hidden = true; box.removeAttribute('data-open'); box.style.display = 'none'; } } catch (e) {}
  document.addEventListener('click', function (e) {
    var c = e.target.closest && e.target.closest('#cidle .xclose');
    if (c) { try { sessionStorage.setItem(k, '1'); } catch (x) {} }
  }, true);
})();</script>"""


def month_time_line(page=""):
    """build 61 (Richard, 7 Nov 2026): how long the last month took to play, wall clock, pauses counted. Build 74x
    (Richard 14 Nov 2026): at the bottom of the top bar's box of clock buttons, on every page (was above the Reports and
    Map pages). Build 75g (Richard 15 Nov 2026): on the row of the status line ("Now 15 Nov 1947"), at its right end"""
    if page == "combined":
        return ""       # the Combined page's top bar has no wall-clock time (the other pages keep it)
    return '<div class="hsmall muted" id="monthtime">&#9201; %s</div>' % esc(SIM.month_time_text())


def fleet_line(p):
    return '<div class="dipline">&#10006; Fleet check: %s.</div>' % esc(FC.red_line(p))


def stranded_line(p):
    pl = S.players[p]
    return ('<div class="dipline">&#10006; %s is stranded since %s: %s. %s</div>' % (
        esc(U.player_name(p)), esc(U.date_string(U.civil_from_days(pl["StrandedSince"]))), esc(pl.get("StrandedWhy", "")),
        esc(SIM.stranded_fix(p))))


def no_route_aircraft(p):
    """the airline's aircraft with no route, or taken off theirs by the game (stranded) (build 32, to-do 20); not one with
    a route already given and waiting to be made (to-do 268)"""
    return [a for a in A.aircraft_of(p) if (a["Route"] == "" or _stranded_q(a)) and not assign_waiting_q(a)]


def assign_waiting_q(a):
    """to-do 268 (Richard 13 Nov 2026): the last route change asked for aircraft a and not yet made is an Assign: queued
    today (made at the end of the day) or waiting for the aircraft to land. Until then it still has no route, but it is
    on its way to one, so the red line about aircraft without a usable route leaves it out (the Fleet page shows the
    route it waits for, to-do 265)"""
    last = None
    for x in a["Pending"]:
        if x["Action"] in ("AssignRoute", "UnassignRoute"):
            last = x["Action"]
    for x in S.queue:
        if x["Action"] in ("AssignRoute", "UnassignRoute") and x["Args"].get("Aircraft") == a["Id"]:
            last = x["Action"]
    return last == "AssignRoute"


def queue_panel(p, back):
    q = [x for x in S.queue if x["Player"] == p]
    if not q:
        return ""
    rows = []
    for x in q:
        args = ", ".join("%s: %s" % (k, v) for k, v in x["Args"].items() if k != "Draft")
        if x["Args"].get("Draft"):
            args += " (bought at your turn in today's draft)"
        rows.append({"Id": x["Id"], "Action": x["Action"], "Details": esc(args),
                     "": button("cancel", "Cancel", back, hidden("qid", x["Id"]))})
    return "<h3>Waiting for the end of today (%s)</h3>" % next_day_words() + table(rows, raw=("Details", ""))


def _territory_for(typ, t):
    """build 54b (to-do 141): a remembered territory made to agree with the airline's type: Inactive for an inactive
    airline (unless it has a territory, which makes it active), Global for an active one remembered as Inactive"""
    t = t if RG.valid_choice(t) else RG.GLOBAL
    if typ == "Inactive" and t == RG.GLOBAL:
        return RG.INACTIVE
    if typ != "Inactive" and t == RG.INACTIVE:
        return RG.GLOBAL
    return t


def table_territory(x):
    """build 54b (to-do 141): the Territory column's choice for airline x: as remembered (none yet: Global), agreeing
    with its type"""
    return _territory_for(S.players[x]["Type"], _remembered_territory(x))


# build 67a (to-do 218, Richard 9 Nov 2026): the clock button that would start a game with a human airline on policy Off
# waits here until the player chooses a policy or says to play it by hand
START_ASK = {"f": None}


def policy_off_airlines():
    """build 67a (to-do 218): the human airlines of a game not started yet whose policy is Off (every order off), unless
    the player already said to play them by hand (Started stays False until the clock runs, so this asks once)"""
    if not SIM.game_loaded_q() or SIM.started_q() or S.clock.get("PolicyOffOK") or not WY.page_shown("policy"):
        return []       # build 72: Classic has no Policy page, so it plays by hand without asking
    return [q for q in U.player_ids() if U.human_q(q) and not S.players[q].get("Bankrupt") and POL.all_off_q(q)]


def start_ask_html(back):
    """build 67a (to-do 218): the question under the status line, while a clock button waits for it"""
    if START_ASK["f"] is None:
        return ""
    off = policy_off_airlines()
    if not off:
        START_ASK["f"] = None
        return ""
    names = " and ".join(U.player_name(q) for q in off)
    return ('<div class="card warn" id="startask" role="alert"><b>&#9888; No policy chosen.</b> %s %s no policy (Off): nothing '
            'will buy landing rights, order aircraft or make routes for %s, so you would do all of that by hand (as in the '
            'guide\'s Walkthrough 1). The game has not started. <a href="/policy"><b>Choose a policy</b></a> <span class="muted">'
            '(Policy page: pick a policy such as Autopilot or Coverage and press Load policy; or Policy at start in the Game '
            'page\'s Players table)</span>, then press the clock button again, or %s</div>' % (
                esc(names), "has" if len(off) == 1 else "have", "it" if len(off) == 1 else "them",
                button("start_by_hand", "Play it by hand and start the game" if len(off) == 1 else
                       "Play them by hand and start the game", back)))


SPLIT_SUM_JS = ('<script>(function(){document.querySelectorAll(".splitbox").forEach(function(b){if(b.dataset.on)return;b.dataset.on=1;'
                'var o=b.querySelector(".splitsum");function sum(){var t=0;b.querySelectorAll("input[type=number]").forEach(function(i){'
                't+=parseInt(i.value||"0",10)||0;});o.textContent=t===100?"":"adds up to "+t+"%, must be 100%";o.style.display=t===100?"none":"";}'
                'b.addEventListener("input",sum);sum();});})();</script>')


def split_picker(split):
    # build 71a (to-do 236, Richard 9 Nov 2026): any whole percent, typed (the lists went in steps of 10, and a market study
    # can recommend 15/85/0); a note under the boxes says when the three do not add up to 100
    box = '<input type="number" name="%s" value="%d" min="0" max="100" step="1" style="width:4.2em" aria-label="%s percent">'
    return ('<span class="splitbox">First %s%% Economy %s%% Cargo %s%% <span class="warn splitsum" style="display:none"></span></span>'
            % (box % ("f", split[0], "First"), box % ("e", split[1], "Economy"), box % ("c", split[2], "Cargo")) + SPLIT_SUM_JS)


def aircraft_window_link(aid):
    """build 39 (38.3): an aircraft id that opens the aircraft window (assign a route, refit, sell) in front of the page,
    which stays where it is"""
    return pop("/aircraft_details?" + urllib.parse.urlencode({"aircraft": aid}), aid, "aircraftdetails")


def study_head(st):
    a, b = st["Pair"]
    return "%s \u2013 %s, %s miles: %s study of %s (cost %s, error about \u00b1%.0f%%)" % (
        D.name_and_code(a), D.name_and_code(b), "{:,}".format(st["Miles"]), st["Kind"], U.date_string(st["Date"]),
        U.fmt_money(st["Cost"]), 100 * st["Error"])


def study_file_name(st):
    """build 70 (to-do 232): study_NYC-LON_1950-10-08_detailed"""
    return "study_%s_%04d-%02d-%02d_%s" % ("-".join(st["Pair"]), st["Date"][0], st["Date"][1], st["Date"][2], st["Kind"])


def study_parts(st):
    """a market study's tables, as (title, note, columns, rows, note after): shown on the Routes page and saved as a file
    (to-do 232); plain text, escaped where drawn"""
    rows = []
    for w in st["Ways"]:
        r = {"Way": "%s to %s" % (w["From"], w["To"]),
             "First class": "{:,}".format(w["Travellers"][0]), "Economy": "{:,}".format(w["Travellers"][1]),
             "Cargo (100 kg)": "{:,}".format(w["Travellers"][2]),
             "Reference fares (first / economy / cargo)": " / ".join(U.fmt_money(x) for x in w["Fares"])}
        if "In12Months" in w:
            r["In 12 months (first / economy / cargo)"] = " / ".join("{:,}".format(x) for x in w["In12Months"])
        r["Airlines flying it now"] = "; ".join("%s: %s economy seats per month on %s departures, economy fare %s" % (
            x["Airline"], "{:,}".format(x["Seats"][1]), "{:,.0f}".format(x["Departures"]), U.fmt_money(x["Fares"][1]))
            for x in w["Airlines"]) or "none"
        rows.append(r)
    cols = ["Way", "First class", "Economy", "Cargo (100 kg)", "Reference fares (first / economy / cargo)"] + (
        ["In 12 months (first / economy / cargo)"] if "In12Months" in st["Ways"][0] else []) + ["Airlines flying it now"]
    parts = [("", "Travellers per month at the reference fares (the study's figures, with its error).", cols, rows, "")]
    if "AtFares" in st["Ways"][0]:
        fr = []
        for w in st["Ways"]:
            for m, v in w["AtFares"]:
                fr.append({"Way": "%s to %s" % (w["From"], w["To"]), "Fare": "%.0f%% of the reference fare" % (100 * m),
                           "First class": "{:,}".format(v[0]), "Economy": "{:,}".format(v[1]), "Cargo (100 kg)": "{:,}".format(v[2])})
        parts.append(("", "Travellers per month at other fares: the cheapest fare on offer sets how many travel, and the airlines "
                      "share them.", ["Way", "Fare", "First class", "Economy", "Cargo (100 kg)"], fr, ""))
    parts += pair_layout_parts(st.get("PairLayouts"), st.get("Layouts"))      # build 71 (to-do 233)
    parts += study_layout_parts(st.get("Layouts"), st.get("PairLayouts"))
    parts += competitor_layout_parts(st)                                       # to-do 244
    return parts


def competitor_layout_parts(st):
    """to-do 244 (Richard, 10 Nov 2026): one line per other airline: whether it has changed its cabin layout (an aircraft
    entering service, new or after a refit, with a layout it flew on no other aircraft then), when it last did, and whether
    that was after this airline's previous study; none for a study bought before"""
    C = st.get("Competitors")
    if C is None:
        return []
    first = st.get("PrevStudy") is None
    month = lambda d: "%s %d" % (U.MONTH_NAMES[d[1] - 1], d[0])
    rows = [{"Airline": x["Name"], "Changed its layout": "yes" if x["Changed"] else "no",
             "Latest change": month(x["Last"]) if x["Last"] else "–",
             "Since your last study": "first study" if first else ("yes" if x["Since"] else "no")} for x in C]
    note = ("Whether each other airline has put an aircraft into service, new or after a refit, with a cabin layout it was "
            "flying on no other aircraft at the time. Every airline's starting fleet counts as its original layout. The study "
            "tells whether and when, not the layout or what it earns.")
    if not first:
        note += " Your last study before this one: %s." % U.date_string(st["PrevStudy"])
    return [("Other airlines' cabin layouts", note, ["Airline", "Changed its layout", "Latest change", "Since your last study"],
             rows, "" if rows else "No other airline.")]


def study_file(p, q):
    """build 70 (to-do 232, Richard): one of the airline's market studies as a file: (file name, content type, bytes), or
    None when it has no such study"""
    from . import market as MK
    import csv
    import io
    st = next((x for x in MK.studies(p) if "-".join(x["Pair"]) == q.get("pair") and x["Kind"] == q.get("kind")
               and "%04d-%02d-%02d" % tuple(x["Date"]) == q.get("date")), None)
    if st is None:
        return None
    name, head, parts = study_file_name(st), study_head(st), study_parts(st)
    who = U.player_name(p)
    if q.get("format") == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(["AirlineSim market study for %s" % who])
        w.writerow([head])
        for title, note, cols, rows, tail in parts:
            w.writerow([])
            for x in (title, note):
                if x:
                    w.writerow([x])
            if rows:
                w.writerow(cols)
                for r in rows:
                    w.writerow([r.get(k, "") for k in cols])
            if tail:
                w.writerow([tail])
        # a byte order mark, so that Excel reads the dashes and the plus-minus sign right
        return name + ".csv", "text/csv; charset=utf-8", ("\ufeff" + buf.getvalue()).encode("utf-8")
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
           'initial-scale=1"><title>%s</title><style>body{font-family:system-ui,sans-serif;margin:16px;color:#1d1d22;background:#fff}'
           'table{border-collapse:collapse;margin:4px 0 12px}th,td{border:1px solid #bbb;padding:3px 7px;text-align:left;'
           'vertical-align:top}th{background:#eceef4}.muted{color:#555}</style></head><body>' % esc(name),
           "<h1>Market study</h1><p><b>%s</b></p><p class=\"muted\">For %s, AirlineSim build %s.</p>" % (esc(head), esc(who), esc(BUILD))]
    for title, note, cols, rows, tail in parts:
        out.append(("<h2>%s</h2>" % esc(title)) if title else "")
        out.append('<p class="muted">%s</p>' % esc(note) if note else "")
        if rows:
            out.append("<table><tr>%s</tr>%s</table>" % ("".join("<th>%s</th>" % esc(c) for c in cols), "".join(
                "<tr>%s</tr>" % "".join("<td>%s</td>" % esc(str(r.get(c, ""))) for c in cols) for r in rows)))
        out.append('<p class="muted">%s</p>' % esc(tail) if tail else "")
    out.append("</body></html>")
    return name + ".html", "text/html; charset=utf-8", "".join(out).encode("utf-8")


_pct = lambda v: "%d / %d / %d%%" % tuple(v)
_sts = lambda v: "%d / %d / %d" % tuple(v)


def pair_layout_parts(P, L=None):
    """build 71 (to-do 233, Richard): the cabin layouts for the pair the study names (market.pair_layout_study), as
    (title, note, columns, rows, note after): its busiest route flying the leg, or a new nonstop route; none when the
    pair's route is the busiest route (study_layout_parts says so) or the study was bought before build 71"""
    if not P or P.get("Same"):
        return []
    a, b = P["Pair"]
    title = "Cabin layouts on %s-%s" % (a, b)
    if P.get("Flown"):
        parts = study_layout_parts(P)
        return [(title, "You fly this leg; its busiest route is your route " + parts[0][1], parts[0][2], parts[0][3],
                 parts[0][4])] if parts else []
    rows = [{"Type": x["Type"], "Aircraft": x["Aircraft"], "Best layout (first / economy / cargo)": _pct(x["Best"]),
             "Its seats": _sts(x["Seats"]), "Profit per month": U.fmt_money(x["Profit"]),
             "Per aircraft": U.fmt_money(x["PerAircraft"]), "Your layout": "%s (%s seats)" % (_pct(x["Now"]), _sts(x["NowSeats"])),
             "Profit with your layout": U.fmt_money(x["NowProfit"]), "Gain": U.fmt_money(x["Gain"])} for x in P["Rows"]]
    cols = ["Type", "Aircraft", "Best layout (first / economy / cargo)", "Its seats", "Profit per month", "Per aircraft",
            "Your layout", "Profit with your layout", "Gain"]
    note = ("You do not fly %s-%s (%s miles), so these are for a new nonstop route between the two cities. For each type you "
            "fly or can order within six months, as many aircraft as Try a route picks (aircraft added while one more adds "
            "profit, in your layout), and the layout that earns most at a new route's starting fares (set from demand for "
            "those seats, as a new route starts), with the other airlines' aircraft on the pair as they are: first class "
            "and cargo each from 0 to 50%% of the units. Estimates run high, but alike for every layout, so the order is "
            "more reliable than the dollars." % (a, b, "{:,}".format(P["Miles"])))
    if not rows:
        note += " No type you may fly has the range."
    tail = ("Not listed, their range is short of %s miles: %s." % ("{:,}".format(P["Miles"]), ", ".join(P["CannotFly"]))
            if P.get("CannotFly") and rows else "")
    return [(title, note, cols, rows, tail)]


def study_layout_parts(L, P=None):
    """the cabin layouts of a study as (title, note, columns, rows, note after) (build 70: also saved in the study's file);
    build 71 (to-do 233): P, the pair's layouts, says when the busiest route is also the pair's route"""
    if not L:
        return []          # a study bought before build 65b
    if L.get("Note"):
        return [("", "Cabin layouts: %s." % L["Note"], [], [], "")]
    pct, sts = _pct, _sts
    rows = [{"Type": x["Type"] + (" (on the route now)" if x["OnRoute"] else ""),
             "Best layout (first / economy / cargo)": pct(x["Best"]), "Its seats": sts(x["Seats"]),
             "Profit per month": U.fmt_money(x["Profit"]), "Per aircraft": U.fmt_money(x["PerAircraft"]),
             "Your layout": "%s (%s seats)" % (pct(x["Now"]), sts(x["NowSeats"])),
             "Profit with your layout": U.fmt_money(x["NowProfit"]), "Gain": U.fmt_money(x["Gain"])} for x in L["Rows"]]
    cols = ["Type", "Best layout (first / economy / cargo)", "Its seats", "Profit per month", "Per aircraft", "Your layout",
            "Profit with your layout", "Gain"]
    note = ('%s (%s), which carried %s units last month '
            '(a first-class passenger counts 2, an economy passenger or 100 kg of cargo 1), flown by %d aircraft. For each type '
            'you fly or can order within six months, the layout that the Route outlook\'s projection says earns most with %d '
            'aircraft on the route, at its fares as they are: first class and cargo each from 0 to 50%% of the units. '
            'Your layout is the seats of the aircraft on the route now, or your default layout for a type not on it. '
            'Estimates run high, but alike for every layout, so the order is more reliable than the dollars.' % (
                L["Name"], "-".join(L["Airports"]), "{:,}".format(L["Units"]), L["Aircraft"], L["Aircraft"]))
    tail = ("Not listed, their range is short of the route's longest leg: %s." % ", ".join(L["CannotFly"])
            if L.get("CannotFly") else "")
    title = "Cabin layouts on your busiest route"
    if P and P.get("Same"):
        title += ", which flies %s-%s" % tuple(P["Pair"])     # build 71 (to-do 233): one table for both
    return [(title, note, cols, rows, tail)]


# build 59 (item 12, Richard): long explanations open in a box from an [Explanation] button. The box can be dragged by its
# title bar and stays open while you work on the page (also when a form on it reloads the page); it closes only with its
# own [Close] button, the [Explanation] button again, the Escape key, or leaving the page. A click outside does not close it.
POPUP_SCRIPT = """<style>.xbox{position:fixed;z-index:50;left:12%;top:18%;width:min(640px,86vw);max-height:70vh;overflow:auto;
background:var(--bg,#fff);color:inherit;border:2px solid #666;border-radius:6px;box-shadow:0 4px 18px rgba(0,0,0,.35);display:none}
.xbox.on{display:block}.xbar{cursor:move;background:#555;color:#fff;padding:4px 8px;display:flex;justify-content:space-between;
align-items:center;user-select:none;position:sticky;top:0}.xbody{padding:8px 12px}
.xbar .xclose{background:#fff;color:#111;border:1px solid #fff;border-radius:4px;padding:2px 10px;font-weight:600;cursor:pointer}</style>
<script>(function(){if(window.__xbox)return;window.__xbox=1;var P=location.pathname,K='airlinesim_xbox';
var st={};try{st=JSON.parse(sessionStorage.getItem(K)||'{}')||{};}catch(e){}
if(st._path!==P)st={};st._path=P;function save(){try{sessionStorage.setItem(K,JSON.stringify(st));}catch(e){}}
function box(id){return document.getElementById(id);}
function set(id,on){var b=box(id);if(!b)return;b.classList.toggle('on',on);var x=st[id]||{};x.on=on;st[id]=x;save();
 if(on&&b.getAttribute('data-near')&&x.l==null){var n=box(b.getAttribute('data-near'));if(n){var r=n.getBoundingClientRect();
 b.style.left=Math.max(0,Math.min(window.innerWidth-b.offsetWidth-8,r.right+24))+'px';b.style.top=Math.max(8,r.top)+'px';}}
 document.querySelectorAll('.xbtn[data-x="'+id+'"]').forEach(function(t){t.setAttribute('aria-pressed',on?'true':'false');
 if(t.classList.contains('qhelp'))return;t.innerHTML=(t.getAttribute('data-l')||'Explanation')+(on?' &#9662;':' &#9656;');});}
function init(){document.querySelectorAll('.xbox').forEach(function(b){var x=st[b.id]||{};if(x.l!=null){b.style.left=x.l+'px';b.style.top=x.t+'px';}
 set(b.id,!!x.on||b.getAttribute('data-open')==='1');});}
document.addEventListener('click',function(e){var t=e.target.closest&&e.target.closest('.xbtn');if(t){var id=t.getAttribute('data-x');
 set(id,!box(id).classList.contains('on'));return;}var c=e.target.closest&&e.target.closest('.xclose');if(c){set(c.getAttribute('data-x'),false);}});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){document.querySelectorAll('.xbox.on').forEach(function(b){set(b.id,false);});}});
var drag=null;document.addEventListener('mousedown',function(e){var bar=e.target.closest&&e.target.closest('.xbar');
 if(!bar||e.target.closest('.xclose'))return;var b=bar.parentNode,r=b.getBoundingClientRect();drag={b:b,dx:e.clientX-r.left,dy:e.clientY-r.top};e.preventDefault();});
document.addEventListener('mousemove',function(e){if(!drag)return;var l=Math.max(0,Math.min(window.innerWidth-60,e.clientX-drag.dx)),
 t=Math.max(0,Math.min(window.innerHeight-30,e.clientY-drag.dy));drag.b.style.left=l+'px';drag.b.style.top=t+'px';
 var x=st[drag.b.id]||{};x.l=l;x.t=t;st[drag.b.id]=x;});
document.addEventListener('mouseup',function(){if(drag){save();drag=null;}});
save();if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();})();</script>"""


SHOW_SCRIPT = """<script>(function(){var k="%s",K="airlinesim_show_"+k,on=false;try{on=localStorage.getItem(K)==="1";}catch(e){}
var d=document.querySelector('.showpart[data-k="'+k+'"]'),c=document.querySelector('.showtgl[data-k="'+k+'"]');
var force=d.getAttribute("data-force")==="1";if(force)on=true;
function set(v,keep){on=v;d.style.display=v?"":"none";if(c.type==="checkbox")c.checked=v;else{c.textContent=v?(c.getAttribute("data-on")||"Hide table"):(c.getAttribute("data-off")||"Show table");
c.setAttribute("aria-pressed",v?"true":"false");}if(!keep){try{localStorage.setItem(K,v?"1":"0");}catch(e){}}}
set(on,true);c.addEventListener(c.type==="checkbox"?"change":"click",function(){set(c.type==="checkbox"?c.checked:!on);});})();</script>"""


def shown_if(key, label, html, button=False, force=False, labels=None):
    """build 59 (items 13, 14, Richard): a part of a page shown only when its check box is ticked (or, button=True, after
    [Show table]), unticked at first; this browser remembers the choice (key). force: shown whatever was remembered.
    labels (build 74zb): the button's words (to show, to hide) instead of Show table and Hide table"""
    if button or labels:
        off, on = labels or ("Show table", "Hide table")
        ctl = ('<button type="button" class="showtgl" data-k="%s" data-off="%s" data-on="%s" aria-pressed="false">%s</button> %s' % (
            esc(key), esc(off), esc(on), esc(off), esc(label)))
    else:
        ctl = '<label><input type="checkbox" class="showtgl" data-k="%s"> <b>%s</b></label>' % (esc(key), esc(label))
    return ('<div class="row">%s</div><div class="showpart" data-k="%s" style="display:none" data-force="%s">%s</div>' % (
        ctl, esc(key), "1" if force else "0", html)) + SHOW_SCRIPT % esc(key)


def explanation_box(bid, title, html, label="Explanation", near=None, width=None, open_=False):
    """the [Explanation] button and its box (POPUP_SCRIPT); build 103 (Richard's manual comments, 1 Dec 2026): another
    label for the button (label), and a box that first opens to the right of the element with id `near`, `width` wide.
    open_ (to-do 520): the box is open when the page comes (an answer to show, such as Try a route's)"""
    return ('<button type="button" class="xbtn" data-x="%s" data-l="%s" aria-pressed="false">%s &#9656;</button>'
            '<div class="xbox" id="%s" role="dialog" aria-label="%s"%s%s%s><div class="xbar"><b>%s</b> '
            '<button type="button" class="xclose" data-x="%s">Close</button></div><div class="xbody">%s</div></div>%s' % (
                bid, esc(label), esc(label), bid, esc(title), (' data-near="%s"' % esc(near)) if near else "",
                (' style="width:%s"' % width) if width else "", ' data-open="1"' if open_ else "", esc(title), bid, html, POPUP_SCRIPT))


HELP_STYLE = ("<style>.qhelp{display:inline-flex;align-items:center;justify-content:center;width:1.5em;height:1.5em;padding:0;"
              "margin-left:.4em;border-radius:50%;border:1px solid #777;background:var(--bg,#fff);font-weight:700;font-size:.85em;"
              "line-height:1;cursor:pointer;vertical-align:middle}.qhelp[aria-pressed=true]{background:#555;color:#fff}"
              ".xbox .xbody{font-weight:400;font-size:1rem}</style>")


def help_icon(bid, title, text_html, hover):
    """build 104 (Richard 4 Dec 2026, manual comments 2): a [?] button for a page's explanatory lines. Resting the pointer
    on it shows `hover` (plain text); pressing it opens a box with `text_html` and a Close button, next to the button
    (explanation_box's box: it can be moved, and Esc closes it). The page's layout does not change when it opens."""
    return ('<button type="button" class="xbtn qhelp" id="q_%s" data-x="%s" title="%s" aria-label="%s: explanation" '
            'aria-pressed="false">?</button><div class="xbox" id="%s" role="dialog" aria-label="%s" data-near="q_%s" '
            'style="width:min(560px,86vw)"><div class="xbar"><b>%s</b> <button type="button" class="xclose" data-x="%s">Close'
            '</button></div><div class="xbody">%s</div></div>%s%s' % (
                bid, bid, esc(hover), esc(title), bid, esc(title), bid, esc(title), bid, text_html, POPUP_SCRIPT, HELP_STYLE))


def try_route_html(p, tried, action, hidden_fields=(("report", "Considered"),), flow=False):
    """build 54 (to-do 84, Richard): any possible route, with airports you hold or not, valued as the policy values one;
    build 56 (to-do 83): on Reports, Routes considered; build 57 (to-do 167): on the Routes page too. To-do 239 part 2: drawn
    from the facts (pages/routes.try_facts) by views/common.try_html"""
    from .pages.routes import try_facts
    from .views.common import try_html
    return try_html(try_facts(p, tried, flow=flow), tried, action, PR.connecting_in_estimates_q(), hidden_fields)


def ring(stroke, r=5, width=1.6):
    """a hollow circle as a small inline picture (map legend)"""
    return '<svg width="%d" height="%d" class="legend-line"><circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/></svg>' % (
        2 * r + 4, 2 * r + 4, r + 2, r + 2, r, stroke, width)


def _policy_from_form(p, f):
    from . import policytext as PT
    pol = POL._complete(POL.policy_base(p))
    pol["Name"] = (f.get("pname") or pol["Name"]).strip()
    inside = PT.orders_in_blocks(pol)
    for o in POL.ORDERS:
        if o["Key"] in inside:
            continue        # build 46: set in the if blocks only
        x = pol["Orders"][o["Key"]]
        if f.get("mode_" + o["Key"]) in POL.MODES:
            x["Mode"] = f["mode_" + o["Key"]]
        if o.get("Rules"):
            if "rules_" + o["Key"] in f:
                rules = []
                for n, line in enumerate(f["rules_" + o["Key"]].splitlines(), start=1):
                    line = line.split("#", 1)[0].strip()
                    if not line:
                        continue
                    first = line.split()[0].lower()
                    md = x["Mode"] if x["Mode"] != "off" else "act"
                    rp, probs = POL.parse_policy("%s %s" % (o["Key"], line if first in POL.MODES else md + " " + line))
                    probs = [q for q in probs if not q.startswith(o["Key"] + " rule") and not q.startswith(o["Key"] + " list")]
                    if probs:
                        return A.reject("%s rule %d: %s" % (o["Title"], n, "; ".join(q.split(": ", 1)[-1] for q in probs)))
                    rules += rp["Orders"][o["Key"]]["Rules"]
                if x["Mode"] == "off":
                    for r in rules:
                        r["Mode"] = "off"
                x["Rules"] = rules
                x["Mode"] = POL._rules_mode(rules)
            continue
        for k, d, _ in o["Settings"]:
            v = f.get("set_%s_%s" % (o["Key"], k))
            if isinstance(d, bool):
                if (o["Key"], k) == ("Reserve", "HoldTax") and v is None:
                    continue            # build 56 (to-do 157): not in the form: left as it is
                x["Settings"][k] = v == "1"
            elif v is not None and (o["Key"], k) == ("Replace", "MaxAge"):
                try:
                    x["Settings"][k] = POL.max_age_value(v)
                except ValueError:
                    return A.reject("Replace: max_age must be life or a whole number of years, such as life or 25")
            elif v is not None:
                try:
                    x["Settings"][k] = POL._value(v, d)
                except ValueError:
                    return A.reject("%s: %s must be %s, written without $ or commas, such as %s" % (
                        o["Key"], k, "a whole number" if isinstance(d, int) else "a number", "250000" if isinstance(d, int) else "0.5"))
    if "groups" in f:
        pol["Groups"] = {}
        for n, line in enumerate(f["groups"].splitlines(), start=1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            g = POL._GROUP.match(line)
            if not g:
                return A.reject("groups, line %d: write a group as Name = (A, B, C)" % n)
            if D.airport_exists_q(g.group(1).upper()):
                return A.reject("groups, line %d: %s is an airport code; give the group another name" % (n, g.group(1)))
            if D.airport_code_of(g.group(1)):
                return A.reject("groups, line %d: %s is the name of an airport (%s); give the group another name" % (
                    n, g.group(1), D.name_and_code(D.airport_code_of(g.group(1)))))
            pol["Groups"][g.group(1)] = " ".join(g.group(2).split())
    probs = POL.policy_problems(pol)
    if probs:
        return A.reject("policy not changed: " + "; ".join(probs))
    return pol


def _month_label(mi):
    return U.date_string(U.month_from_index(mi)[:2])


def sitemap_cached(what):
    """to-do 267: while the clock runs, the Site map page ("page") or the Find box's list ("index", JSON bytes) as last
    drawn for this way to play, or None (then it is drawn as any page, at the end of the game day)"""
    c = SITEMAP_CACHE
    if not RUN["on"] or c[what] is None or c["way"] != WY.label():
        return None
    if what == "index":
        return c["index"]
    note = ('<p class="muted">The clock is running, so this copy of the Site map was drawn on %s and its top bar shows that '
            'day. The pages, sections and buttons it lists are the same.</p>' % esc(c["date"]))
    return c["page"].replace("<h2>Site map</h2>", "<h2>Site map</h2>" + note, 1)


def keep_sitemap(items, data):
    """to-do 267: keeps the Find box's list and the Site map drawn from it (called with the game held)"""
    from . import findx as FX
    SITEMAP_CACHE.update({"way": WY.label(), "index": data, "date": U.date_string(SIM.game_date()),
                          "page": layout("sitemap", "Site map", "<h2>Site map</h2>" + FX.sitemap_html(items, esc))})


def find_index():
    """build 67 (to-do 215): the Find box's list (findx.py), drawn from every page; the player's choices and status line
    are left as they were"""
    from . import findx as FX
    keep = FX.snapshot_ui(UI)
    def windows():
        # build 68 (to-do 220): one aircraft's and one route's window of the airline played, for their buttons
        p = ensure_player()
        a = next((x for x in sorted(S.aircraft) if S.aircraft[x]["Owner"] == p), None)
        r = next((x for x in sorted(S.routes) if S.routes[x]["Owner"] == p), None)
        return [page_aircraft_details({"aircraft": a}) if a else None, page_routes({"route": r}) if r else None]
    try:
        return FX.build_index(lambda k: ROUTES[k]({}), windows)
    finally:
        UI.clear()
        UI.update(keep)


def hidden_notes():
    """build 72: one line for each thing the game in progress (or the next new game) uses that the way to play hides, so
    nothing changes silently"""
    if not SIM.game_loaded_q():
        return []
    out = []
    if not WY.page_shown("policy"):
        pol = [x for x in U.player_ids() if U.human_q(x) and not S.players[x].get("Bankrupt") and not POL.all_off_q(x)]
        if pol:
            # to-do 426 (Richard 19 Nov 2026): say it is the game in progress, not the next new game in this way
            out.append("The game in progress keeps its policy orders (%s); the Policy page is shown in %s. A new %s game "
                       "starts without them: you fly by hand." % (
                ", ".join("%s: %s" % (U.player_name(x), POL.policy_base(x).get("Name") or "unnamed") for x in pol),
                WY.shown_in(WY.PAGE_MIN["policy"]), WY.label()))
    if not WY.shown("players.territory"):
        if RG.on_q():
            out.append("This game is Regional (each airline has a territory); territories are shown in %s." %
                       WY.shown_in(WY.BOX_MIN["players.territory"]))
        elif UI.get("territory_mode") == "Regional":
            out.append("The Players table gives territories, so the next new game is Regional; territories are shown in %s." %
                       WY.shown_in(WY.BOX_MIN["players.territory"]))
    if not WY.shown("players.strict"):
        for x in U.player_ids():
            if S.players[x].get("StrictCabotage") and RG.on_q():
                out.append("%s plays under strict cabotage (it cannot sell trips inside a country outside its territory); "
                           "the box shows in the %s." % (U.player_name(x), WY.LABEL["analytical"]))
    # to-do 248 (Richard 11 Nov 2026): no note in Classic that taxes and depreciation are hidden (not needed, takes room)
    if not WY.shown("game.fleet_limits") and isinstance((S.config.get("Regional") or {}).get("TerritoryFleetLimits"), dict) and RG.on_q():
        out.append("This game has fleet limits per territory; they are shown in the %s." % WY.LABEL["analytical"])
    return out


def page_hidden(name):
    """build 72: a page the way to play does not show (opened from an old link or a typed address)"""
    w = WY.PAGE_MIN.get(name, "classic")
    label = dict(PAGES + UTILITY_PAGES).get(name, name)
    return layout(name, label, '<h2>%s</h2><p>The %s page is part of %s; your way to play is %s. Change it under '
                  '<a href="/way">Utilities, Way to play</a> to see it. A game in progress keeps its rules and settings.</p>' % (
                      esc(label), esc(label), esc(WY.shown_in(w)), esc(WY.label())))


# ---------- actions ----------
def _int(v, default=0):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _split(f):
    return [_int(f.get("f")), _int(f.get("e")), _int(f.get("c"))]


# ---------- stopping the clock: the rules are in the engine since build 35 (simulation.advance_with_stops) ----------
STOP_DEFAULTS = SIM.STOP_DEFAULTS
stop_settings = SIM.stop_settings
_stranded_q = SIM.stranded_q


def advance_with_stops(days):
    return SIM.advance_with_stops(days)


# ---------- build 49 (to-do 108): the clock runs in the background ----------
# A run (Next day, week, 1st/15th, month, n days) pressed on a page plays in a thread of its own. Between two days it
# lets go of the game whenever a page is waiting, so every page can be read while the clock runs; a page shows the game
# as it was at the end of the last finished day, with its date. Stop (key Q since build 105) ends the run at the end of the current day.
# Buttons that would change the game are held and done, in the order pressed, when the run stops; buttons that only
# change how the pages look, Save, and (build 53) the Policy page's changes are done at once (between two days).
# to-do 267 (Richard 13 Nov 2026): the Site map and the Find box's list as last drawn, so that while the clock runs they
# open at once instead of waiting for the end of the game day (they list the program's pages, which a day does not change)
SITEMAP_CACHE = {"way": None, "page": None, "index": None, "date": ""}

RUN = {"on": False, "stop": False, "label": "", "k": 0, "n": None, "date": None, "seq": 0, "text": "", "held": [], "turn": None}
RUN_LOCK = threading.Lock()            # guards RUN's on, stop and held
WANT = threading.Condition()           # pages waiting for the game
WAITING = [0]
RUN_WAIT = 1.5                         # seconds the button waits for a short run to end before the page comes back
WHILE_RUNNING = ("font", "beep", "keepwin", "act_as", "act_as_no", "admin_view", "set_way", "save", "export", "stop", "autosave", "outlook_type", "mini_region", "outlook_again",
                 # build 53 (Richard, 29 Oct): a policy change is not held either; it is put in force between two days of
                 # the run (between two weeks with the weekly split), and the clock goes on under the new policy
                 "policy_set", "policy_text", "policy_load", "policy_save_preset", "policy_hold_tax")


@contextlib.contextmanager
def game_lock():
    """the game for one request: while the clock runs, the request waits for the end of the current day"""
    with WANT:
        WAITING[0] += 1
    LOCK.acquire()
    with WANT:
        WAITING[0] -= 1
        WANT.notify_all()
    try:
        yield
    finally:
        LOCK.release()


# build 51b: while the weekly split's airline processes play a week, the main process only waits for them, and the pages
# may read the game then (as it was when the week began), one page at a time; the clock goes on once they have finished
PERIOD = threading.Condition()
PERIOD_STATE = {"open": False, "readers": 0}
PAGE = threading.Lock()


@contextlib.contextmanager
def airlines_playing():
    """the main process waits for the airlines' processes (weekly.WHILE_AIRLINES_PLAY): the pages may read the game"""
    with PERIOD:
        PERIOD_STATE["open"] = True
    try:
        yield
    finally:
        with PERIOD:
            PERIOD_STATE["open"] = False
            PERIOD.wait_for(lambda: PERIOD_STATE["readers"] == 0)


VIEW_PROBLEM = "Problem: this view could not be drawn; details are in the log (Log page)."


@contextlib.contextmanager
def page_lock():
    """the game for drawing a page: as game_lock, or at once while the airlines' processes play a week (build 51b;
    before, a page waited for the end of the week, which in a large game under PyPy could be most of a Next month)"""
    with WANT:
        WAITING[0] += 1
    how = None
    try:
        while how is None:
            with PERIOD:
                if PERIOD_STATE["open"]:
                    PERIOD_STATE["readers"] += 1
                    how = "week"
                    break
            if LOCK.acquire(timeout=0.1):
                how = "lock"
    finally:
        with WANT:
            WAITING[0] -= 1
            WANT.notify_all()
    # to-do 487: while the clock runs, the large parts a page reads are copies (state.PAGE_READ)
    copies = RUN["on"] and not getattr(S_STATE.PAGE_READ, "on", False)
    if copies:
        S_STATE.PAGE_READ.on = True
    try:
        if how == "week":
            with PAGE:
                yield
        else:
            yield
    finally:
        if copies:
            S_STATE.PAGE_READ.on = False
        if how == "week":
            with PERIOD:
                PERIOD_STATE["readers"] -= 1
                PERIOD.notify_all()
        else:
            LOCK.release()


def _between_days(k):
    """the clock's pause after each day of a run (it holds LOCK): pages waiting read the game, then it goes on"""
    RUN["k"] = k
    RUN["date"] = list(SIM.game_date())
    if WAITING[0]:
        LOCK.release()
        with WANT:
            WANT.wait_for(lambda: WAITING[0] == 0, timeout=60)
        LOCK.acquire()
    return RUN["stop"]


def run_days(f):
    """the days a clock button asks for: a number, "month" or "half". With days=n the box's n and unit (days, weeks,
    months or years; build 75t) are kept for the next time and turned into days from today's game date"""
    days = f.get("days", "1")
    if days in ("month", "half"):
        return days
    if days != "n":
        return max(1, _int(days, 1))
    nd = max(1, _int(f.get("n"), 1))
    unit = f.get("unit") if f.get("unit") in U.RUN_UNITS else "days"
    if UI.get("ndays") != nd or UI.get("nunit", "days") != unit:
        UI["ndays"], UI["nunit"] = nd, unit
        save_settings()
    return U.run_length_days(nd, unit, SIM.game_date()) if SIM.game_loaded_q() else nd


def run_words(f):
    """the run's name for the status line: '3 months (90 days)'; None for the clock buttons"""
    if f.get("days") != "n":
        return None
    nd = max(1, _int(f.get("n"), 1))
    unit = f.get("unit") if f.get("unit") in U.RUN_UNITS else "days"
    return U.run_length_words(nd, unit)


def run_label(days, words=None):
    lab = {1: "Next day", 7: "Next week", "half": "Next 1st/15th", "month": "Next month"}.get(days, "%s days" % days)
    if not words or words.split()[-1] in ("day", "days"):
        return lab
    return "%s (%s)" % (words, lab) if lab.endswith(" days") else words


def start_run(days, words=None):
    """starts a run in the background (the caller holds the game); False when one is running already. words: the box's
    own name for the run (build 75t), e.g. 3 months"""
    try:
        _month_cash(None)      # to-do 539: the top bar's cash as the run starts, until the first monthly save
    except Exception:
        RUN_CASH["html"] = None
    with RUN_LOCK:
        if RUN["on"]:
            return None
        RUN.update(on=True, stop=False, label=run_label(days, words), k=0, n=days if isinstance(days, int) else None,
                   date=list(SIM.game_date()), text="", held=[])
        RUN["seq"] += 1
    UI["status"] = "Clock started: %s." % RUN["label"]
    th = threading.Thread(target=_run, args=(days,), name="clock", daemon=True)
    th.start()
    return th


def _run(days):
    LOCK.acquire()
    try:
        SIM.BETWEEN_DAYS = _between_days
        WK.WHILE_AIRLINES_PLAY = airlines_playing
        SIM.month_clock_start()      # build 75k (to-do 413): a run that starts on the 1st starts the month's wall clock
        t0 = time.time()
        try:
            text = advance_with_stops(days)
            if RUN.get("turn") is not None:
                # build 74x (to-do 381): the next turn, for everyone or only for the airlines the clock stopped for
                owe = TT.after_run(RUN["turn"])
                text = text.rstrip(".") + ". Next turn: %s to move." % TT.names(owe)
            U.log_line("RESULT", "%s -> %s [%.2f s, in the background]" % (RUN["label"], text, time.time() - t0))
        except Exception:
            text = "Problem: \"%s\" failed; details are in the log (Log page)." % RUN["label"]
            U.log_line("PROBLEM", "%s -> %s" % (RUN["label"], traceback.format_exc()))
        finally:
            SIM.BETWEEN_DAYS = None
            WK.WHILE_AIRLINES_PLAY = None
            RUN["turn"] = None
        with RUN_LOCK:
            held, RUN["held"] = RUN["held"], []
            RUN["on"] = False
        # the buttons pressed while the clock ran, in order (no other request gets the game before they are done)
        done = [perform(f) for f in held]
        if done:
            text += " Then: " + " ".join(x if x.endswith(".") else x + "." for x in done)
        U.flush_log()
        UI["status"] = text
        if error_q(text) or any(error_q(x) for x in done):
            UI["err_seq"] = UI.get("err_seq", 0) + 1
        RUN["date"] = list(SIM.game_date())
        RUN["text"] = text
    finally:
        LOCK.release()


def next_day_words():
    """build 75a (naive bots): what moves today on: Next day, or with Take turns on, every airline's End my turn"""
    return "press End my turn; the day ends when every airline has" if TT.on_q() else "press Next day"


def turn_bar_html(p, back):
    """build 74x (to-do 381): the top bar's turn: End my turn (or Take back my turn) for the airline acted as, the
    date the turn plays to, the airlines still to move and this month's draft order"""
    st = TT.state(p)
    if p in TT.humans() and not TT.done_q(p):
        b = button("end_turn", "End my turn", back, attrs='data-key="x" title="key X: the clock moves when every human '
                   'airline has ended its turn"')
    elif p in TT.humans():
        b = '<b>&#10004; turn ended</b> ' + button("turn_back", "Take back my turn", back)
    else:
        b = ""
    left = st["still_to_move"]
    # build 75a (naive bots): who has ended a turn, and how long ago, so a player sees the others are there
    ago = lambda s: "just now" if s is None or s < 60 else "%d min ago" % (s // 60) if s < 3600 else "%.1f h ago" % (s / 3600)
    ended = "; ended: " + ", ".join("%s %s" % (e["airline"], ago(e["seconds_ago"]) if e["seconds_ago"] is not None else "")
                                    for e in st["ended"]) if st.get("ended") else ""
    return ('<span class="turnbar">%s <span title="Take turns (Game page)">Turn to %s; still to move: <b>%s</b>%s; draft '
            'order this month: %s</span></span>' % (b, esc(st["plays_to"]), esc(", ".join(left) or "nobody"),
                                                     esc(ended.replace(" ;", ";").rstrip()), esc(", ".join(st["draft_order"]))))


def run_banner(back, page=None):
    """shown on every page drawn while the clock runs"""
    if not RUN["on"]:
        return ""
    held = len(RUN["held"])
    # build 99 (Richard 30 Nov 2026): the Dashboard's panels are drawn again while the clock runs, each with its own date
    # (as of the 1st of the month when drawn from the monthly save), so the page's own drawing date said nothing true
    # about them: "the game on 30 May 1978" stayed while the map moved on month by month
    shows = ("The panels below are drawn again as the clock runs; each panel says the date it shows." if page == "dashboard"
             else "This page shows the game on <b>%s</b>, the last finished day when it was drawn." % esc(U.date_string(SIM.game_date())))
    # build 70 (to-do 231): the days done and asked for, and the buttons not held, for the page's "stop the clock?" box
    return ('<div class="alert runbar" id="runbar" role="status" data-seq="%d" data-k="%d" data-n="%s" data-free="%s">\u25b6 <b>The clock is running</b> (%s). %s <span id="runnow">%s</span>%s%s '
            '<button type="button" data-key="g" title="key G" onclick="asReload()">Show the latest day</button> %s</div>' % (
                RUN["seq"], RUN["k"], RUN["n"] if RUN["n"] else "", " ".join(WHILE_RUNNING + ("advance",)),
                esc(RUN["label"]), shows,
                # Richard 19 Nov 2026 (the Map as a movie): the line is there from the start, so the page does not move
                # down a line when the page script first fills it
                esc("The clock is at %s, day %d%s." % (U.date_string(RUN["date"] or SIM.game_date()), RUN["k"],
                                                       (" of %d" % RUN["n"]) if RUN["n"] else "")),
                (" %d button%s held until the clock stops." % (held, "" if held == 1 else "s")) if held else "",
                study_note_html(),
                ""))    # to-do 540: Stop is with the clock buttons in the top right box now (stop_button)


def stop_button(back):
    """to-do 540 (Richard 9 Dec 2026): the Stop button, always in the clock box under Play; while the clock runs it stops
    it at the end of the day being played, and while the clock is stopped it does nothing (it says so)"""
    return button("stop", "Stop", back, attrs='data-key="q" title="key Q: stops the clock at the end of the day it is playing; '
                  'does nothing when the clock is stopped"')


def study_note_html():
    """build 71b (to-do 243): while the half-yearly cabin layout studies run, why the day takes longer (the page script
    keeps it up to date)"""
    if not MK.STUDY_NOTE["text"]:
        return ""
    return (' <span id="studynote" class="warn" role="status">\u26a0 <span>%s</span> You can turn them off: '
            '<a href="/routes#layoutstudies">Cabin layout studies</a>.</span>' % esc(MK.STUDY_NOTE["text"]))


RUN_STATE_MEMO = {"turn": "", "ymd": None, "flow": False, "cash_html": None}


def run_state():
    """what the page script asks every second while the clock runs. Build 91: it reads the game itself only when no one
    else has it (with the C++ engine, a part of the game read here, beside the clock or a page, was a second copy that
    could take the place of theirs), else what it read last time; the clock's own state is read without a lock"""
    if LOCK.acquire(blocking=False):
        try:
            RUN_STATE_MEMO.update(turn=turn_signature(), ymd=list(SIM.game_date()), cash_html=_cash_now(),
                                  flow=(S.config or {}).get("PassengersBy") == "flow")
        except Exception:
            pass
        finally:
            LOCK.release()
    m = RUN_STATE_MEMO
    running = RUN["on"] and RUN["date"]
    ymd = list(RUN["date"]) if running else (m["ymd"] or list(RUN["date"] or [1946, 1, 1]))
    settled = last_settled(m["flow"], ymd)
    return {"on": RUN["on"], "seq": RUN["seq"], "k": RUN["k"], "n": RUN["n"], "held": len(RUN["held"]),
            "date": U.date_string(RUN["date"]) if RUN["date"] else "", "stop": RUN["stop"], "note": MK.STUDY_NOTE["text"],
            "turn": m["turn"], "ymd": ymd, "settled": settled, "today": U.date_string(ymd),
            "cash_html": RUN_CASH["html"] if RUN["on"] else m["cash_html"],
            # to-do 490 (Richard 29 Nov 2026): the last month's wall-clock time follows the clock during a run
            "month_time": SIM.month_time_text(),
            # Richard 29 Nov 2026: the panel helper (panelworker.py): the save it holds and the panels it drew or left
            "panels": PW.status()}


RUN_CASH = {"html": None}


def _month_cash(base):
    """to-do 539 (Richard 9 Dec 2026: the Dashboard's date box said about $70 million while the clock ran, $180 million
    once it stopped; it had kept the figure from when the clock started, more than a year before): at each monthly save
    the top bar's cash figures are drawn again from the game just saved, marked "as of" its date; run_state gives them
    while the clock runs"""
    p = UI.get("player")
    if p not in S.players:
        RUN_CASH["html"] = None
        return
    RUN_CASH["html"] = cash_banner(p, S.players[p]["Cash"], as_of=U.date_string(SIM.game_date()))


SL.AFTER_AUTOSAVE.append(_month_cash)


def _cash_now():
    """to-do 479 (Richard 27 Nov 2026: the Dashboard's own window said 01 Jul 1947 with the game at 15 Feb 1948): the top
    bar's Cash available, for the Dashboard's window, which is not drawn again as the game goes on; only while the clock is
    stopped, since run_state takes no lock (None otherwise, or when it cannot be read)"""
    if RUN["on"]:
        return None
    try:
        p = UI.get("player")
        return cash_banner(p, S.players[p]["Cash"]) if p in S.players else None
    except Exception:
        return None


def last_settled(flow=None, date=None):
    """to-do 431 (the Dashboard follows each settling): the last period Flow mode settled, as its first day and length;
    day by day, passengers are settled every day, so the date itself. Build 91: flow (Flow mode or not) and date can be
    given, so that the clock's state is told without reading the game"""
    from .flow import mode as FM
    if flow is None:
        flow = (S.config or {}).get("PassengersBy") == "flow"
    if date is None:
        date = RUN["date"] if RUN["on"] and RUN["date"] else SIM.game_date()
    if flow and FM.ENGINE_SETTLED[0]:
        # to-do 452, step 6: the C++ engine settled it; the period's paths are taken only when a page reads them
        return "settled before " + U.date_string(date)
    if flow and FM.LAST.get("From"):
        return "%s+%s" % (U.date_string(FM.LAST["From"]), FM.LAST.get("Days", ""))
    return U.date_string(date)


def turn_signature():
    """build 75a: with Take turns on, what the waiting page compares (the date and who has ended a turn); read without
    the lock, so a change in the middle of a day is simply read again next time"""
    try:
        return TT.signature()
    except Exception:
        return ""


# actions that play an airline: the Game Admin may not use them (build 34)
ADMIN_BLOCKED = ("buy_rights", "sell_slot", "cancel_order", "buy_aircraft", "default_split", "assign_route", "unassign", "refit",
                 "order_route", "assign_all_idle",
                 "sell_aircraft", "cancel", "create_route", "create_best_route", "route_spacing", "route_keep_last", "route_express", "route_timetable", "rename_route", "optimize_route", "delete_route",
                 "set_prices", "set_conn_prices", "optimize_all", "schedule", "bid", "pass",
                 "policy_set", "policy_text", "policy_load", "policy_ok", "policy_dismiss", "policy_undismiss", "policy_hold_tax",
                 "market_study", "layout_studies", "deal_offer", "deal_counter", "deal_accept", "deal_reject", "deal_withdraw",
                 "deal_sale", "deal_bid", "deal_award", "deal_banker")


def do_action(f):
    """f: dict of form fields (first value of each). Returns the status text."""
    p = ensure_player()
    do = f.get("do", "")
    # build 72: a box the way to play hides is refused, naming the way that shows it
    hidden_why = WY.refusal(do)
    if hidden_why:
        return hidden_why
    if do == "act_as" and f.get("p") == "ADMIN" and not WY.shown("admin"):
        return "Rejected: Game Admin is not part of %s; it is shown in %s (Utilities, Way to play)" % (
            WY.label(), WY.shown_in(WY.BOX_MIN["admin"]))
    if do == "act_as" and f.get("p") in S.players and U.computer_q(f["p"]) and not WY.shown("act_computer"):
        return "Rejected: acting as a computer airline is part of %s (Utilities, Way to play)" % WY.shown_in(WY.BOX_MIN["act_computer"])
    if do == "act_as":
        if f.get("p") == "ADMIN":
            UI["admin"] = True
            return "Game Admin: you can look at every airline (choose it under Viewing) but take no turns"
        if f.get("p") in S.players:
            new = f["p"]
            # build 74x (to-do 382): with two or more human airlines, acting as another person's airline asks first, and
            # the switch is noted in both airlines' messages
            humans = [x for x in S.players if U.human_q(x)]
            if (len(humans) > 1 and U.human_q(new) and new != p and not admin_q() and f.get("sure") != "1"
                    and SIM.game_loaded_q()):
                UI["act_ask"] = new
                return ("\u26a0 %s is another person's airline. Act as %s? Everything you do then is done for %s, and its "
                        "messages will say so (answer in the box under the top bar)." % (
                            U.player_name(new), U.player_name(new), U.player_name(new)))
            UI.pop("act_ask", None)
            if len(humans) > 1 and U.human_q(new) and new != p and not admin_q() and SIM.game_loaded_q():
                U.log_message(new, "The screen was switched from %s to act as %s on %s: what is done now is done for %s." % (
                    U.player_name(p), U.player_name(new), U.date_string(SIM.game_date()), U.player_name(new)))
                U.log_message(p, "The screen was switched from %s to act as %s on %s." % (
                    U.player_name(p), U.player_name(new), U.date_string(SIM.game_date())))
            UI["admin"] = False
            UI["player"] = new
            save_settings()
        return "Acting as " + U.player_name(ensure_player())
    if do == "handover_pick":
        # build 104b (to-do 513): the person at the screen says who they are on the hand-over page
        who = f.get("p", "")
        if who not in TT.humans():
            return "Rejected: choose one of the human airlines"
        HANDOVER.update(on=False, ended=None)
        UI.pop("act_ask", None)
        UI["admin"] = False
        UI["player"] = who
        save_settings()
        return "%s is at the screen.%s" % (U.player_name(who), "" if not TT.done_q(who) else
                                           " Its turn is ended: Take back my turn in the top bar reopens it.")
    if do == "act_as_no":
        UI.pop("act_ask", None)
        return "Still acting as " + U.player_name(p)
    if do == "take_turns":
        # build 74x (to-do 381): the Game page's Take turns setting (two or more human airlines)
        if f.get("on") == "1" and len(TT.humans()) < 2:
            return "Rejected: Take turns needs two or more human airlines in the game (Players table)"
        return TT.set_take_turns(f.get("on") == "1", f.get("length", "month"))
    if do == "net_new_code":
        # build 75 (network play): the host gives an airline a new join code; the old one stops working
        q = f.get("p", "")
        if not NP.on_q():
            return "Rejected: this is not a network game (run.py --network)"
        if q not in S.players or not U.human_q(q):
            return "Rejected: %s is not a human airline of this game" % (q or "no airline")
        NP.new_airline_code(q)
        return "%s has a new join code; a browser that joined with the old one must join again." % U.player_name(q)
    if TT.on_q() and do in ADMIN_BLOCKED and TT.done_q(p):
        left = TT.still_to_move()
        return "Rejected: %s has ended its turn; nothing more until the clock moves (waiting for %s), or press Take back my turn" % (
            U.player_name(p), TT.names(left))
    if do == "admin_view":
        if f.get("p") in S.players:
            UI["view"] = f["p"]
        return "Game Admin viewing " + U.player_name(ensure_player())
    # build 47 (to-do 105): the Game Admin may change a computer airline's policy (its rules are orders since this build)
    if do == "fleet_limits":
        # build 72: the Analytical Tool's fleet limit per territory, kept for new Regional games
        tl = {}
        for k, t in enumerate(RG.territories()):
            v = (f.get("lim_%d" % k) or "").strip()
            if v and (not v.isdigit()):
                return "Rejected: %s: a fleet limit is a whole number of aircraft, or empty for none (not \"%s\")" % (t, v)
            if v and int(v) > 0:
                tl[t] = int(v)
        UI["terr_limits"] = tl
        save_settings()
        return "Fleet limits per territory for new Regional games: %s." % (
            "; ".join("%s %d" % (t, n) for t, n in tl.items()) if tl else "none")
    if do == "replay_seed":
        # build 72: Play this seed again: the game's seed, world and start, with the Players table as it is now
        UI["replay_seeds"] = (int(S.config.get("RandomSeed", 1)), int(S.config.get("WorldSeed", 1)))
        UI["world"] = D.world_mode()
        sp = (S.config.get("StartPosition") or {}).get("Name") or ""
        res = do_action({"do": "new_game", "home": home_choice(), "end": str(S.config["EndDate"][0]),
                         "start": "%04d-%02d-%02d" % tuple(S.config["StartDate"][:3]), "position": sp,
                         "question_action": "keep", "question": UI.get("claude_question") or ""})
        UI.pop("replay_seeds", None)
        return res
    if do == "quit":
        if NP.seat_airline() is not None:
            return "Rejected: only the host can quit the program"
        res = SL.save_game("Auto_Quit", auto=True) if SIM.game_loaded_q() else "No game to save"
        if str(res).startswith("Rejected"):
            return res
        QUIT.update(text="%s. AirlineSim has stopped; start it again and press Go on with it "
                         "on the first page." % ("Your game of %s is saved as Auto_Quit" % U.date_string(SIM.game_date())
                                      if SIM.game_loaded_q() else "There was no game to save"))
        if SERVER:
            threading.Timer(1.5, SERVER[0].shutdown).start()
        return QUIT["text"]
    if do == "set_way":
        w = f.get("way", "")
        if w not in WY.WAYS:
            return "Rejected: the way to play is classic, enhanced or analytical"
        UI["way"] = w
        WY.set_way(w)
        WAY_ASKED["pressed"] = True        # to-do 415: the clock and the pages work from now on
        if admin_q() and not WY.shown("admin"):
            UI["admin"] = False
        if not WY.shown("act_computer") and UI.get("player") in S.players and U.computer_q(UI["player"]):
            UI["player"] = None
            ensure_player()
        save_settings()
        res = "Way to play: %s. %s" % (WY.label(), WY.LINE[w])
        if f.get("resume") and LAST_LEFT.get("name") and f.get("resume") in SL.saved_games() and game_not_begun_q():
            # round 160: the save left last, or any other save chosen in the same box
            # road-trip test (Richard 19 Nov 2026): back in the car: the way and the game left last, in one press
            got = do_action({"do": "load", "name": f["resume"]})
            LAST_LEFT.clear()
            return res + " " + got
        if game_not_begun_q():
            # to-do 248, 249 (Richard 11 Nov 2026): the game the program opened with (made before any way was chosen:
            # taxes on, the seed 12345) is set up again with the way's own settings, seed and Other Airlines strength
            res = setup_again(res + " The game, not started yet, is set up again with this way's settings.")
        notes = hidden_notes()
        return res + ((" " + " ".join(notes)) if notes else "")
    if do == "way_seed":
        # to-do 249 (Richard 11 Nov 2026): Classic and the Enhanced Game take a new seed from the clock for every game, or
        # the one number given on the Way to play page (the Analytical Tool has its own seed boxes on the Game page)
        if f.get("mode") == "fixed":
            n = _int(f.get("seed"), 0)
            if n < 1:
                return "Rejected: the seed is a whole number, 1 or more"
            UI["way_seed"] = n
        else:
            UI.pop("way_seed", None)
        save_settings()
        return "Seeds for new games: %s." % ("always %d (Classic and Enhanced Game)" % UI["way_seed"] if UI.get("way_seed")
                                             else "a new one from the clock for every game")
    if admin_q() and do in ADMIN_BLOCKED and not (do.startswith("policy_") and U.computer_q(p)):
        return "Rejected: the Game Admin only looks; choose an airline under Acting as to play it"
    if do == "font":
        UI["font"] = max(FONT_SIZES[0], min(FONT_SIZES[1], font_size() + 2 * _int(f.get("d"), 0)))
        save_settings()
        return "Text size %d" % UI["font"]
    if do == "beep":
        UI["beep"] = f.get("on") == "1"
        save_settings()
        return "Beep on errors: %s" % ("on" if UI["beep"] else "off")
    if do == "keepwin":
        UI["keepwin"] = f.get("keep") == "1"
        save_settings()
        return ("Details windows stay open until you close them." if UI["keepwin"]
                else "Each details window replaces the last one.")
    if do == "stop_on":
        A.remember_choice(p, "StopOn", {k: f.get(k) == "1" for k in STOP_DEFAULTS})
        st = stop_settings(p)
        on = [SIM.STOP_LABELS[k] for k in STOP_DEFAULTS if st[k]]
        return "The clock stops when " + (", or when ".join(on) if on else "the days asked for are done (no early stops)") + "."
    if do == "debug":
        return DBG.set_debug(f.get("on") == "1")
    if do == "deal_banker":
        # the Investment Banker's report on an airport where no slot is free (banker.py)
        from . import banker as BK
        years = _float(f.get("years")) if (f.get("years") or "").strip() else None
        if years is not None and years != int(years):
            return A.reject("the years are a whole number from 1 to %d" % BK.MOST_YEARS)
        rec = BK.report(p, f.get("airport", ""), None if years is None else int(years))
        if isinstance(rec, str):
            return rec
        return "Investment Banker's report on %s bought for %s: on the Deals page, under Ask the Investment Banker" % (
            rec["Airport"], U.fmt_money(rec["Cost"]))
    if do in ("deal_offer", "deal_counter", "deal_accept", "deal_reject", "deal_withdraw", "deal_sale", "deal_bid", "deal_award"):
        # federation stage F1: the Deals page's buttons
        from . import cases as CS
        if do == "deal_offer":
            swap = (f.get("swap") or "").strip().upper() or None
            price = _float(f.get("price")) if (f.get("price") or "").strip() or not swap else 0.0
            if price is None:
                return A.reject("type a price in dollars")
            res = CS.offer(p, f.get("with", ""), f.get("airport", ""), price, "sell" if f.get("side") == "sell" else "buy", swap=swap)
            return res if res.startswith("Rejected") else "Offer sent: case %s. It reaches the other airline tomorrow." % res
        if do == "deal_sale":
            # a sale by bids: of an airport of one's own, or (case given) as the answer to a first offer for it
            res = CS.open_sale(p, f.get("airport", ""), from_case=f.get("case") or None)
            return res if res.startswith("Rejected") else "Sale by bids opened: case %s. The notice reaches every airline tomorrow." % res
        if do == "deal_bid":
            price = _float(f.get("price"))
            if price is None:
                return A.reject("type your bid in dollars")
            return CS.bid(p, f.get("case", ""), price)
        if do == "deal_award":
            return CS.award(p, f.get("case", ""), f.get("bidder") or None)
        if do == "deal_counter":
            price = _float(f.get("price"))
            if price is None:
                return A.reject("type a price in dollars")
            return CS.counter(p, f.get("case", ""), price)
        if do == "deal_accept":
            return CS.accept(p, f.get("case", ""))
        if do == "deal_reject":
            return CS.reject(p, f.get("case", ""))
        return CS.withdraw(p, f.get("case", ""))
    if do == "mail_on":
        # federation stage F0: the Mail page's switch
        from . import postoffice as PO
        return PO.set_on(f.get("on") == "1")
    if do == "weekly":
        return WK.set_on(f.get("on") == "1")
    if do == "taxes":
        return TX.set_on(f.get("on") == "1")
    if do == "route_study":
        # to-do 332: with Route advice off, Best new routes is a route study bought at a detailed study's price
        from . import market as MKT
        # build 75k (to-do 414): one type, or every type; to-do 438: a type you can neither order nor own once confirmed
        res = MKT.route_study(p, f.get("type") or None, confirmed=f.get("confirm_type") == "1")
        if not res.startswith("Rejected"):
            A.dismiss_idle_cash(p)     # build 74z (Richard 14 Nov 2026): buying the study answers the idle-cash line, as Not now does
        return res
    if do == "route_advice":
        # to-do 332 (Richard 13 Nov 2026): Route advice, for this game at once and for new games
        from . import advice as ADV
        UI["route_advice"] = f.get("on") == "1"
        save_settings()
        return ADV.set_on(UI["route_advice"])
    if do == "flow_mode":
        # build 74 (flow-model phase F2): how passengers are settled, for this game and (remembered) new games
        from .flow import mode as FM
        res = FM.set_mode(mode=f.get("mode"), period=f.get("period"), policies=f.get("policies"), second=f.get("second"),
                          decisions=f.get("decisions"), factor=f.get("factor"))
        for k, key, allowed in (("mode", "flow_mode", FM.MODES), ("period", "flow_period", FM.PERIODS),
                                ("policies", "flow_policies", FM.POLICY_EVERY)):
            if f.get(k) in allowed:
                UI[key] = f.get(k)
        save_settings()
        return res
    if do == "autosave":
        UI["autosave"] = f.get("on") == "1"
        SIM.AUTOSAVE = UI["autosave"]
        save_settings()
        return "Automatic monthly saves: %s." % ("on: the game is saved on the 1st of every month, the latest %d kept" % SL.AUTO_KEPT
                                                  if UI["autosave"] else "off")
    if do == "connest":
        return PR.set_connecting_in_estimates(f.get("on") == "1")
    if do in ("used_on", "close_idle") and not (WY.admin_on() or WY.shown("game.weekly")):
        return "Rejected: only the Game Admin changes this rule of the game (Utilities, Game Admin)"
    if do == "used_on":
        from . import usedmarket as UM
        return UM.set_on(f.get("on") == "1")             # build 89 (to-do 472)
    if do == "join_start":
        # to-do 488 (Richard 29 Nov 2026): for this game, and remembered for new games
        res = A.set_join_start(f.get("start", ""))
        if not error_q(res):
            UI["join_start"] = S.config["JoinStart"]
            save_settings()
        return res
    if do == "close_idle":
        from . import auctions as AU
        return AU.set_close_idle(f.get("on") == "1")     # build 89 (to-do 473)
    if do == "advance":
        return advance_with_stops(run_days(f))
    if do == "stop":
        return "The clock is already stopped."
    if do == "analysis":
        # build 47 (to-do 110): the analysis record on or off, for this game and new ones
        from . import analysis as AN
        UI["analysis_new"] = f.get("on") == "1"
        save_settings()
        return AN.set_on(f.get("on") == "1")
    if do == "new_game":
        if "type1" in f:
            # the form's own player list (before build 33a; still accepted)
            players = []
            for k in range(1, 5):
                ty = f.get("type%d" % k, "Inactive")
                players.append({"Name": f.get("name%d" % k) or "Airline %d" % k, "Type": ty if ty in PLAYER_TYPES else "Inactive",
                                "OptimizeEvery": {"Computer": 3, "Human": 1}.get(ty, 0)})
        else:
            # build 33a: the Players table as saved (kept in the settings; the game in progress has the same players);
            # build 37: the form brings the table as shown, so a change not yet kept still counts
            if any(k.startswith("name_") for k in f):
                res = save_players(f)
                if res.startswith("Rejected"):
                    return res
            players = remembered_players() or [{"Name": S.players[x]["Name"], "Type": S.players[x]["Type"],
                                                "OptimizeEvery": S.players[x]["OptimizeEvery"],
                                                "StartPolicy": S.players[x].get("StartPolicy", "")} for x in U.player_ids()]
        # build 48 (to-dos 101, 115): the seed and the world, kept for the next new game too
        if "seed_mode" in f:
            UI["seed_mode"] = "random" if f.get("seed_mode") == "random" else "specified"
            UI["seed"] = max(1, _int(f.get("seed"), D.default_config()["RandomSeed"]))
            UI["world"] = f.get("world") if f.get("world") in D.WORLD_MODES else "off"
            UI["world_seed_mode"] = "random" if f.get("world_seed_mode") == "random" else "specified"
            UI["world_seed"] = max(1, _int(f.get("world_seed"), 1))
        elif "world" in f:
            UI["world"] = f.get("world") if f.get("world") in D.WORLD_MODES else "off"     # build 72: Classic, Enhanced
        if "oa_strength" in f:
            # build 60 (Richard, 6 Nov 2026): Other Airlines' strength, 0 (none) to 1 (history), kept for the next new game too
            v = f.get("oa_strength", "").strip()
            try:
                x = float(v)
            except ValueError:
                x = -1.0
            if not 0.0 <= x <= 1.0:
                return ("Rejected: Other Airlines strength is a number from 0 to 1, such as 0.5 (not \"%s\"). The game in "
                        "progress goes on." % v)
            UI["oa_strength"] = x
        if "ac_form" in f:
            # build 55 (to-do 56): the aircraft types offered, kept for the next new game too
            # build 57a (Richard 5 Nov 2026): the starting types' boxes are greyed (disabled), and a browser sends no
            # disabled box, so they are added here; without them build 57 refused every Start new game ("aircraft = DC-3:
            # the game does not offer that type")
            must = set(D.required_types(new_game_config()))
            UI["aircraft_offered"] = [t for t in D.catalogue() if f.get("ac_" + t) == "1" or t in must]
        if f.get("end") and not f.get("setup_again"):
            UI["end_year"] = _int(f.get("end"), 2010)       # Richard 19 Nov 2026: kept between runs
        if f.get("reshuffle"):
            # build 75g (Richard 15 Nov 2026: "I want to reshuffle the world until I get one I like. Please provide a
            # [Reshuffle] button next to the [Start new game ..] button. Keep the kind of shuffle already selected"): the
            # same as Start new game, with a world seed new from the clock
            if (UI.get("world") or "off") == "off":
                return ("Rejected: Reshuffle deals a new shuffled world, and the World box says real world: choose shuffled "
                        "within regions or shuffled worldwide first. The game in progress goes on.")
            ts, src = test_seed()
            if ts:
                return ("Rejected: test seed %d (from %s) fixes the world of every new game, so Reshuffle cannot deal another "
                        "one. The game in progress goes on." % (ts, src))
            if not WY.shown("game.seeds") and UI.get("way_seed"):
                return ("Rejected: the Way to play page fixes seed %d for every new game, the world too, so Reshuffle cannot "
                        "deal another one (set the seed back to new from the clock on Utilities, Way to play). The game in "
                        "progress goes on." % int(UI["way_seed"]))
            old = S.config.get("WorldSeed")
            fresh = SIM.clock_seed()
            while fresh == old:
                fresh += 1
            UI.pop("unstarted_world_seed", None)
            UI["next_world_seed"] = fresh
            if WY.shown("game.seeds"):
                UI["world_seed_mode"] = "random"
        seed, wseed = new_game_seeds()
        # to-do 368: a world dealt from the clock (not a fixed, test or replayed seed)
        clock_world = wseed == "random" or (wseed is not None and wseed in (UI.get("next_world_seed"), unstarted_world_seed()))
        miss = regional_missing(players)
        if miss:
            # build 59 (item 16, Richard): a Regional game needs a territory ticked on every active row
            return (REGIONAL_MISSING + "%s: tick one, make the airline Inactive, or choose Global above the Territory "
                    "column" % " and ".join(miss))
        gt, players = new_game_players(players)     # build 54b (to-do 141): the Territory column decides the game type
        # build 57 (to-do 162): the start date and starting position, kept for the next new game too, checked before the
        # game in progress is replaced
        if "start" in f:
            UI["start_date"] = f.get("start", "").strip()
        if "position" in f:
            UI["start_position"] = f.get("position", "")
        if "start_fleet" in f:
            # build 58 (to-do 172): the era aircraft each airline starts with
            v = f.get("start_fleet", "").strip().lower() or "auto"
            if v != "auto" and (not v.isdigit() or not 1 <= int(v) <= 20):
                return ("Rejected: Aircraft at start is auto or a whole number from 1 to 20, such as 3 (not \"%s\"). The "
                        "game in progress goes on." % v)
            UI["start_fleet"] = v if v == "auto" else int(v)
        save_settings()
        try:
            plan = start_plan(players, gt, end_year=_int(f.get("end"), 2010))
        except ValueError as e:
            return "Rejected: starting position: %s. The game in progress goes on." % e
        SIM.new_game(config=new_game_config(), home_base=f.get("home") or None, end_date=[_int(f.get("end"), 2010), 12, 31], players=players,
                     seed=seed, world=UI.get("world"), world_seed=wseed, game_type=gt, aircraft=offered_types(),
                     position=plan)
        if not f.get("setup_again"):
            # to-do 341: a game started with Start new game has used the world seed whose markets the Game page showed; a
            # game set up again (not started yet) keeps it, so the game Start new game makes later is dealt that world
            UI.pop("next_world_seed", None)
            # to-do 368: until its first day is played, pressing Start again deals this same world (unstarted_world_seed)
            UI["unstarted_world_seed"] = S.config.get("WorldSeed") if clock_world else None
        if UI.get("analysis_new") is False:
            from . import analysis as AN
            AN.set_on(False)
        remember_players()
        if f.get("question_action") == "clear":
            UI["claude_question"] = ""
        elif f.get("question_action") == "keep":
            UI["claude_question"] = f.get("question", "")
        save_settings()
        UI["player"] = None
        ensure_player()
        done = ("Reshuffled: the world is dealt again (%s); the game starts when you press a clock button. Players: " %
                D.world_label() if f.get("reshuffle") else "New game started: ") + ", ".join("%s (%s)" % (x["Name"], x["Type"]) for x in players) + "; seed %d, %s." % (
            int(S.config["RandomSeed"]), D.world_label())
        if SIM.START_PROBLEMS:
            # build 54c (Richard, 1 Nov 2026): a start policy that could not be used was told only in the terminal
            return "Problem: " + "; ".join(r for _, r in SIM.START_PROBLEMS) + ". " + done
        return done
    if do.startswith("position_"):
        return position_action(do, f)
    if do in ("save", "export", "load"):
        UI["savename"] = f.get("name", "")
        save_settings()
    if do == "save":
        return SL.save_game(f.get("name", ""))
    if do == "export":
        if not __import__("re").fullmatch(r"[\w-]+", f.get("name", "")):
            return SL.name_problem(f.get("name", ""))
        return "Written " + SL.export_game_json(f.get("name", ""))
    if do == "load":
        res = SL.load_game(f.get("name", ""), current_config=f.get("current_config") == "1")
        if not str(res).startswith("Rejected"):
            remember_players(reset_extra=True)      # the Players table now shows the loaded game's airlines (build 56b:
                                                    # and the rest of the rows, inactive)
        UI["player"] = None
        ensure_player()
        return res
    if do == "export_claude":
        from . import claude_export as CE
        UI["claude_question"] = UI["claude_exported"] = f.get("question", "")
        save_settings()
        fn = CE.export_for_claude(f.get("question", ""), p)
        how = CE.show_in_file_manager(fn)
        try:
            rel = os.path.relpath(fn, ROOT)
        except ValueError:      # Windows: the file on another drive or share than the game folder has no relative path
            rel = fn
        return ("Written %s%s. The question is copied. In the Claude app or claude.ai, drag the file into your message, "
                "paste the question and send." % (rel, (", shown in " + how) if how else " (open the exports folder to find it)"))
    if do == "territory_mode":
        # build 59 (item 16): Global or Regional above the Territory column, remembered; a game not begun starts again
        was = territory_mode()
        UI["territory_mode"] = "Regional" if f.get("mode") == "Regional" else "Global"
        save_settings()
        res = "Territory: %s (the next new game is %s)." % (territory_mode(), "Regional" if territory_mode() == "Regional" else "Global")
        if was == territory_mode() or not game_not_begun_q():
            return res
        return setup_again(res)
    if do == "save_players":
        before = copy.deepcopy(UI.get("players") or [])
        res = save_players(f)
        if res.startswith("Rejected") or not game_not_begun_q() or not start_settings_changed(before, UI.get("players") or []):
            return res
        # build 57b (Richard 5 Nov 2026): the game has not begun (no day played, nothing done), so a change that only a new
        # game can take (policy at start, territory, an airline added) starts it again with the table as it now is;
        # build 67 (to-do 217): not started (no progress button pressed); asks first when that would undo purchases
        return setup_again(res)
    if do == "setup_types":
        # build 67 (to-do 217, Richard): before the game starts, its aircraft types are ticked on the Game page and change
        # only with his ticks; each change sets the unstarted game up again with them (kept for new games too)
        if not game_not_begun_q():
            return "Rejected: the game has started; tick the types to add under Aircraft types for this game"
        must = set(D.required_types(new_game_config()))
        UI["aircraft_offered"] = [t for t in D.catalogue() if f.get("ac_" + t) == "1" or t in must]
        save_settings()
        res = setup_again("Aircraft types: %d offered." % len(UI["aircraft_offered"]))
        if "Rejected" in res or "not set up again yet" in res or "Still to do" in res:
            UI["types_unapplied"] = True
        return res
    if do == "setup_again":
        if not game_not_begun_q():
            UI.pop("setup_pending", None)
            return "Rejected: the game has started, so it is not set up again; use Start new game for a new one"
        return setup_again("Set up again as you asked.", confirmed=True)
    if do == "setup_keep":
        UI.pop("setup_pending", None)
        # build 68 (to-do 221, Richard): the Aircraft types ticks show the game's own types again; the changed ones are
        # named under them as waiting for the next new game
        UI.pop("types_unapplied", None)
        return "The game is kept as it is; the changes wait for the next new game."
    if do == "outlook_again":
        # to-do 477 (Richard 27 Nov 2026): the Route outlook worked out again; the press itself makes a new outlook key, and
        # the last one is dropped so the page says it is being worked out rather than showing it as before a change
        from .pages import routes as PRT
        PRT.OUTLOOK_KEPT.pop(UI.get("player"), None)
        return "The Route outlook is being worked out again from the game as it is now."
    if do == "mini_region":
        # to-do 532 (Richard 8 Dec 2026): the Combined page's small map shows the region chosen, kept between runs
        from .views.combined import MINI_REGIONS
        if f.get("region") not in MINI_REGIONS:
            return A.reject("no such region: choose one from the Small map's list")
        UI["mini_region"] = f["region"]
        save_settings()
        return "Small map: %s." % f["region"]
    if do == "outlook_type":
        # build 62 (to-do 189): Route outlook, Projected with; kept between runs
        UI["outlook_type"] = f.get("type") or "yours"
        save_settings()
        return "Route outlook: routes with no aircraft projected with %s." % (
            "the best type on sale" if UI["outlook_type"] == "best" else
            "the best of your own types (owned or on order)" if UI["outlook_type"] == "yours" else "one " + UI["outlook_type"])
    if do == "add_types":
        from . import settings as STG
        return STG.add_types_to_game([k[4:] for k, v in f.items() if k.startswith("add_") and v])
    if do == "set_end_year":
        res = SIM.set_end_year(f.get("year", ""))
        if not error_q(res):
            UI["end_year"] = S.config["EndDate"][0]     # Richard 19 Nov 2026: new games (and the next run) end then too
            save_settings()
        return res
    if do == "set_type":
        return A.set_player_type(f.get("p", ""), f.get("type", ""))
    if do == "schedule_other":
        return A.set_optimization_schedule(f.get("p", ""), _int(f.get("months"), -1))
    if do == "buy_rights" and "code2" in f:
        return buy_rights_both(p, f.get("code", ""), f.get("code2", ""))
    if do in ("buy_rights", "sell_slot") and not f.get("code"):
        return "Choose an airport first."
    if do == "buy_rights":
        # build 74r (to-do 370): second=1 queues a second choice for today's draft
        return A.buy_landing_rights(p, f.get("code", ""), second=f.get("second") == "1")
    if do == "sell_slot":
        return A.sell_landing_slot(p, f.get("code", ""))
    if do == "cancel_order":
        return A.cancel_order(p, f.get("order", ""))
    if do == "order_route":
        # build 74h (to-do 327): an order's route on delivery, changed in the On order list
        return A.set_order_route(p, f.get("order", ""), f.get("route", ""))
    if do == "buy_aircraft":
        A.remember_choice(p, "LastType", f.get("type", ""))
        A.remember_choice(p, "LastOrderRoute", f.get("route", ""))
        if f.get("trade_in"):
            # build 52 (to-do 118): an order that replaces one of the airline's aircraft, allowed over the fleet limit.
            # Build 75s (Richard 20 Nov 2026: "I need to be able to do both at once"): with a Route on delivery too, the new
            # aircraft joins that route (the old one's or another) and the old one is sold
            from . import policyfleet as POLF
            return POLF.order_hand_replacement(p, f["trade_in"], f.get("type", ""), _split(f), route=f.get("route", ""))
        return A.buy_aircraft(p, f.get("type", ""), _split(f), route=f.get("route", ""))
    if do == "buy_used":
        return A.buy_used(p, f.get("used", ""))         # build 89 (to-do 472)
    if do == "default_split":
        return A.set_default_split(p, _split(f))
    if do == "assign_all_idle":
        # build 74h (to-do 328): every aircraft without a route where the Fleet page advises, never where it would lose money
        from . import reports as RPT328
        return RPT328.assign_all_idle(p)
    if do in ("assign_route", "unassign", "refit", "sell_aircraft"):
        aid = f.get("aircraft", "")
        if not aid:
            return "Choose an aircraft first."
        if do == "assign_route":
            if not f.get("route"):
                return "Choose an aircraft and a route."
            A.remember_choice(p, "LastRoute", f["route"])
            # build 37 (to-do 67): an aircraft away from the route flies there empty first
            return POL.assign_by_hand(p, aid, f["route"])
        if do == "unassign":
            # build 37 (to-do 66): the policy will not put it straight back on the route
            POL.note_taken_off(p, aid)
            return A.unassign_route(p, aid)
        if do == "refit":
            return A.refit_aircraft(p, aid, _split(f))
        return A.sell_aircraft(p, aid)
    if do == "cancel":
        return A.cancel_queued_action(f.get("qid", ""))
    if do == "rights_lost_seen":
        from . import rights as RTS277
        return RTS277.dismiss_rights_lost(p)
    if do == "idle_cash_seen":
        return A.dismiss_idle_cash(p)       # build 74s (to-do 372)
    if do == "create_best_route":
        # to-do 270 (Richard 13 Nov 2026): Reports, Routes considered, a Best new routes row's Create button
        from . import reports as RPT
        return RPT.create_best_route(p, f.get("a", ""), f.get("b", ""), f.get("type", ""), f.get("n", "1"))
    if do == "create_route":
        stops = [f.get("stop%d" % k, "") for k in range(1, 9)]
        return A.create_route(p, [x for x in stops if x], f.get("type", "Periodic"), f.get("name", ""),
                              keep_last=f.get("keep_last") == "1")
    if do == "route_keep_last":
        return A.set_route_keep_last(p, f.get("route", ""), f.get("on") == "1")
    if do == "route_spacing":
        return A.set_route_spacing(p, f.get("route", ""), f.get("on") == "1")
    if do == "route_express":
        return A.set_route_express(p, f.get("route", ""), f.get("on") == "1")
    if do == "route_timetable":
        return A.set_route_timetable(p, f.get("route", ""), f.get("value", "all"))
    if do == "rename_route":
        return A.rename_route(p, f.get("route", ""), f.get("name", ""))
    if do == "optimize_route":
        return A.optimize_route_prices(p, f.get("route", ""))
    if do == "delete_route":
        if not f.get("route"):
            return "Choose a route first."
        return A.delete_route(p, f.get("route", ""))
    if do == "set_prices":
        rid = f.get("route", "")
        if rid not in S.routes:
            return A.reject("choose a route first")
        r = S.routes[rid]
        prices = [[_float(f.get("p_%d_%d" % (L, c))) for c in range(3)] for L in range(A.leg_count(r))]
        # to-do 280 (13 Nov 2026, naive-bot tests): say which box is wrong
        for L, (x, y) in enumerate(A.route_leg_pairs(r)):
            for c, cls in enumerate(("first", "economy", "cargo")):
                if prices[L][c] is None or prices[L][c] <= 0:
                    return A.reject("leg %s-%s, %s: give a price above 0 (got '%s')" % (x, y, cls, f.get("p_%d_%d" % (L, c), "")))
        through = {}
        for t in A.route_through_markets(r):
            key = A.through_key(t[0], t[1])
            vals = [_float(f.get("t_%s_%d" % (key, c))) for c in range(3)]
            if all(v is not None for v in vals):
                through[key] = vals
        if any(v is None for row in prices for v in row):
            return A.reject("give one {first, economy, cargo} list of positive prices per leg")
        return A.set_route_prices(p, rid, prices, through)
    if do == "set_conn_prices":
        tp = {}
        for x in A.connecting_tickets(p):
            key = x["From"] + "|" + x["To"]
            vals = [_float(f.get("cp_%s_%d" % (key, c))) for c in range(3)]
            if all(v is not None for v in vals):
                tp[key] = vals
        return A.set_connection_prices(p, tp)
    if do == "optimize_all":
        return A.optimize_all_now(p)
    if do == "schedule":
        res = A.set_optimization_schedule(p, _int(f.get("months"), -1))
        if not str(res).startswith("Rejected"):
            pl = S.players[p]
            remember_players((p, {"Name": pl["Name"], "Type": pl["Type"], "OptimizeEvery": _int(f.get("months"), 0),
                                  "StartPolicy": pl.get("StartPolicy", "")}))
        return res
    if do == "bid":
        amt = _float(f.get("amount"))
        if amt is None:
            return A.reject("type an amount")
        return A.place_bid(p, f.get("auction", ""), amt)
    if do == "pass":
        return A.pass_auction(p, f.get("auction", ""))
    if do == "policy_hold_tax":
        # build 56 (to-do 157, Richard): the answer to the hold_tax=off confirmation
        pend = UI.pop("hold_tax_pending", None)
        if not pend or pend.get("Player") != p:
            return "Nothing is waiting for that answer."
        if f.get("answer") != "off":
            if pend["Form"].get("do") == "policy_text":
                UI["policy_retry"] = {"Player": p, "Text": pend["Form"].get("text", ""), "Fix": False}
            return "Nothing saved: hold_tax stays on. Your text is still in the box, to change or discard."
        f2 = dict(pend["Form"])
        f2["confirm_hold_tax"] = "1"
        return do_action(f2)
    if do in ("policy_set", "policy_text", "policy_load") and f.get("confirm_hold_tax") != "1":
        # build 56 (to-do 157, Richard): turning the tax hold-back off is saved only after a confirmation
        if do == "policy_set":
            pol = _policy_from_form(p, f)
            new = POL.policy_to_text(pol) if not isinstance(pol, str) else ""
        else:
            new = f.get("text", "") if do == "policy_text" else (POL.preset_text(f.get("preset", "")) or "")
        if POL.hold_tax_off_q(new) and POL.hold_tax_on_now_q(p):
            UI["hold_tax_pending"] = {"Player": p, "Form": dict(f)}
            if do == "policy_text":
                UI["policy_retry"] = {"Player": p, "Text": f.get("text", ""), "Fix": False}
            return "Not saved yet: hold_tax=off needs your confirmation, in the box at the top of the Policy page."
    if do == "policy_set":
        pol = _policy_from_form(p, f)
        return pol if isinstance(pol, str) else POL.set_policy(p, pol)
    if do == "policy_text":
        # build 45: a repeated order line comes back commented out, for the player to pick which line to keep
        # build 46: every order accounted for (strict); what is missing comes back inserted and marked, to check and OK
        retry = {}
        res = POL.set_policy_text(p, f.get("text", ""), retry, strict=True)
        if retry:
            UI["policy_retry"] = {"Player": p, "Text": retry["text"], "Fix": bool(retry.get("fix"))}
        return res
    if do == "policy_load":
        txt = POL.preset_text(f.get("preset", ""))
        if txt is None:
            return A.reject("no such policy: choose one from the Policy list")
        UI["preset_last"] = f.get("preset", "")      # build 48 (to-do 104): the Preset list shows it next time
        save_settings()
        retry = {}
        res = POL.set_policy_text(p, txt, retry, strict=True)
        if retry:
            UI["policy_retry"] = {"Player": p, "Text": retry["text"], "Fix": bool(retry.get("fix"))}
        elif not str(res).startswith("Rejected") and SIM.game_loaded_q() and game_not_begun_q():
            # build 69 (to-do 225, Richard 9 Nov 2026): before play begins the policy chosen is this game's policy at
            # start, and is remembered for new games: the airline's Policy at start (Game page) follows it, so setting
            # the game up again (a territory ticked, a type changed) keeps it
            preset = f.get("preset", "")
            S.players[p]["StartPolicy"] = preset
            for k, r in enumerate(UI.get("players") or [], start=1):
                if "P%d" % k == p:
                    r["StartPolicy"] = preset
            save_settings()
            res += (" The game has not started, so %s is also %s's Policy at start (Game page), kept for new games." % (
                preset, U.player_name(p)))
        return res
    if do == "policy_save_preset":
        res = POL.save_preset(f.get("preset_name", f.get("pname", "")), POL.policy_to_text(POL.policy_base(p)))
        if not res.startswith("Rejected"):
            UI["preset_last"] = f.get("preset_name", f.get("pname", "")).strip()
            save_settings()
        return res
    if do == "policy_ok":
        return POL.accept_suggestion(p, f.get("sid", ""))
    if do == "policy_dismiss":
        return POL.dismiss_suggestion(p, f.get("sid", ""))
    if do == "policy_undismiss":
        return POL.bring_back(p, f.get("did", ""))
    if do in ("fuel_check", "fuel_update", "fuel_link", "labor_check", "labor_update", "labor_link", "rates_check", "rates_update",
              "rates_link"):
        # build 79 (to-do 459, Richard): historical fuel prices brought up to date from online sources, Game Admin only;
        # build 80 (to-do 460): airline pay the same way
        from . import datafeeds as DF
        if not admin_q():
            return ("Rejected: only the Game Admin updates the game's data: choose Game Admin in the Utilities menu (or "
                    "under Acting as) first.")
        which = "LaborCost" if do.startswith("labor") else "InterestRates" if do.startswith("rates") else "FuelPrices"
        if do.endswith("_link"):
            return DF.set_link(f.get("name", ""), f.get("url", ""), which)
        if do.endswith("_check"):
            rs = DF.check_links(which=which)
            return "Links checked: " + "; ".join(
                "%s %s" % (r["name"], ("works, %d years, %d to %d" % (r["years"], r["first"], r["last"])) if r["ok"]
                           else "does not work (%s)" % r["why"]) for r in rs) + "."
        msg = (DF.update_labor_cost() if which == "LaborCost" else DF.update_interest_rates() if which == "InterestRates"
               else DF.update_fuel_prices())
        if msg.startswith("OK"):
            U.log_message("ALL", "Game Admin updated the historical %s on %s." % (
                DF.SETS[which][0], U.date_string(U.current_date())))
        return msg
    if do == "engine_set":
        # to-do 452, step 6: the Settings page's engine choice (kept between runs; not part of the game)
        from . import cppengine as ENG
        if not admin_q():
            return ("Rejected: only the Game Admin chooses the engine: choose Game Admin in the Utilities menu (or under "
                    "Acting as) first.")
        if RUN["on"]:
            return "Rejected: the clock is running; press Stop first, then choose the engine."
        cpp = f.get("v") != "python"
        ENG.turn_on(cpp)
        UI["engine"] = "cpp" if cpp else "python"
        save_settings()
        return "Engine: " + ENG.status()["words"]
    if do in ("engine_cores", "engine_compare"):
        # to-do 452: the C++ engine's cores (all the computer offers, or one), and the timing of both on this computer
        from . import cppengine as ENG
        if not admin_q():
            return ("Rejected: only the Game Admin chooses the engine's cores: choose Game Admin in the Utilities menu (or "
                    "under Acting as) first.")
        if RUN["on"]:
            return "Rejected: the clock is running; press Stop first."
        if do == "engine_cores":
            one = f.get("v") == "one"
            ENG.set_cores(not one)
            UI["cores"] = "one" if one else "all"
            save_settings()
            return "Engine: " + ENG.cores_status()["words"]
        r = ENG.compare_cores(30)
        return ("OK: " if r["ok"] else "Rejected: ") + r["words"]
    if do in ("settings_game", "settings_next", "settings_reset_game", "settings_reset_next"):
        # build 57 (to-do 48): the Settings page, Game Admin only
        from . import settings as SET
        if not admin_q():
            return ("Rejected: only the Game Admin changes settings: choose Game Admin in the Utilities menu (or under Acting "
                    "as) first.")
        when = U.date_string(U.current_date())
        if do == "settings_game":
            done, probs = SET.change_game({k[2:]: v for k, v in f.items() if k.startswith("g:")})
            if probs:
                return "Rejected: " + "; ".join(probs) + ". Nothing was changed."
            if done:
                U.log_message("ALL", "Game Admin changed the settings of this game on %s: %s." % (when, "; ".join(done)))
            return "This game's settings: " + ("; ".join(done) if done else "nothing changed")
        if do == "settings_reset_game":
            done = SET.reset_game()
            if done:
                U.log_message("ALL", "Game Admin set this game's settings back to data/config.json on %s: %s." % (when, "; ".join(done)))
            return "This game's settings back to data/config.json: " + ("; ".join(done) if done else "they were already")
        if do == "settings_next":
            now, done, probs = SET.change_next(UI.get("config_next") or {}, {k[2:]: v for k, v in f.items() if k.startswith("n:")})
            if probs:
                return "Rejected: " + "; ".join(probs) + ". Nothing was changed."
            UI["config_next"] = now
            save_settings()
            return "Settings for new games: " + ("; ".join(done) if done else "nothing changed") + (
                " (they apply from the next Start new game)" if done else "")
        UI["config_next"] = {}
        save_settings()
        return "Settings for new games: back to data/config.json"
    if do == "market_study":
        # build 57 (to-do R7b, Richard)
        from . import market as MK
        UI["study_pair"] = f.get("pair", "").strip()
        rec = MK.study(p, f.get("pair", ""), f.get("kind", "quick"))
        if isinstance(rec, str):
            return rec
        a, b = rec["Pair"]
        return "Market study of %s-%s bought for %s: below, under Market study" % (a, b, U.fmt_money(rec["Cost"]))
    if do == "layout_studies":
        # build 71b (to-do 243, Richard): automatic cabin layout studies, on by default
        S.players[p]["LayoutStudies"] = f.get("on") == "1"
        return "Cabin layout studies (1 January and 1 July): %s for %s" % (
            "on" if S.players[p]["LayoutStudies"] else "off", U.player_name(p))
    if do == "clear_log":
        return U.clear_log()
    if do in ("tracking", "track_aircraft"):
        old = T.tracking_settings()
        aircraft = old["Aircraft"] if old["Flights"] else []
        routes = old["Routes"] if old["Flights"] else []
        # the Tracking page sets the routes (and travellers); the aircraft window sets the acting airline's single aircraft
        if do == "tracking":
            mine = {r["Id"] for r in A.routes_of(p)}
            routes = [r for r in routes if r not in mine] + [k[3:] for k in f if k.startswith("rt_") and f[k] == "1"]
            T.set_tracking(travellers=f.get("travellers") == "1", per_day=_int(f.get("per_day"), 3),
                           cargo=f.get("cargo") == "1", flyers_only=f.get("flyers") == "1")
        else:
            mine = {a["Id"] for a in A.aircraft_of(p)}
            aircraft = [a for a in aircraft if a not in mine] + [k[3:] for k in f if k.startswith("ac_") and f[k] == "1"]
        T.set_tracking(flights=bool(aircraft or routes), aircraft=aircraft, routes=routes)
        st = T.tracking_settings()
        traced = (["routes " + ", ".join(st["Routes"])] if st["Routes"] else []) + (["aircraft " + ", ".join(st["Aircraft"])] if st["Aircraft"] else [])
        return "Tracking: flight traces %s, travellers %s." % (
            ("on for " + "; ".join(traced)) if st["Flights"] and traced else "off",
            ("on, %d per day" % st["PerDay"]) if st["Travellers"] else "off")
    if do == "untrace_all":
        T.set_tracking(flights=False, aircraft=[], routes=[])
        return "Flight traces off: no route or aircraft ticked. Traces already recorded are kept (Clear tracking records deletes them)."
    if do == "clear_tracking":
        return T.clear_tracking()
    return "Unknown action " + do


def net_seat_html():
    """build 75 (network play): in the top bar, whose seat this browser holds, and a way to leave it"""
    if not NP.on_q() or NP.current() is None:
        return ""
    seat = NP.current()
    return ('<span class="hsmall muted" title="a network game: this browser joined with a code; Leave forgets it">'
            'network game, %s &middot; <a href="/leave">Leave</a></span>' % (
                "the host's seat" if seat == NP.HOST else "playing " + esc(U.player_name(seat))))


def join_page(error=""):
    """build 75 (network play): the page every request gets until its browser has joined with a code"""
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
            "<title>Join the game - AirlineSim</title><style>body{font:16px system-ui,sans-serif;max-width:34em;margin:3em auto;"
            "padding:0 1em;color:#1d1d22;background:#fbfbfd} input{font:inherit;padding:4px 8px;letter-spacing:.1em;"
            "text-transform:uppercase} button{font:inherit;padding:4px 12px} .err{color:#b00020}</style></head><body>"
            "<h1>AirlineSim: a network game</h1><p>This game is played by several people, each in a browser of their own. "
            "Enter the join code the host gave you for your airline (the host has a code of its own).</p>%s"
            "<form method=\"post\" action=\"/join\"><label>Join code <input name=\"code\" size=\"12\" autofocus "
            "autocomplete=\"off\" aria-label=\"join code\"></label> <button>Join</button></form>"
            "<p style=\"color:#6b6b76\">Your browser remembers the code, so you join once. A link the host sends, ending in "
            "?join= and the code, does the same.</p></body></html>" % (
                ('<p class="err" role="alert">&#10006; %s</p>' % esc(error)) if error else ""))


def safe_back(b, referer=None):
    """where the page goes after a button. Build 75r (Richard 20 Nov 2026: Create on a route study took him to the Routes
    page; "I'll decide when I want to leave it"): back "here" is the page the button was pressed on (the page script
    fills it in; else the browser's Referer), so a button that does something without opening another page leaves you
    where you were"""
    if b == "here" and referer:
        sp = urllib.parse.urlsplit(referer)
        b = sp.path + ("?" + sp.query if sp.query else "")
    return b if isinstance(b, str) and b.startswith("/") and not b.startswith("//") else "/game"


def embed_back(back, referer):
    """to-do 479: a button pressed in a Dashboard panel (a page drawn with embed=1) comes back drawn as a panel again"""
    try:
        ref = urllib.parse.parse_qs(urllib.parse.urlsplit(referer or "").query)
    except ValueError:
        return back
    if ref.get("embed") != ["1"]:
        return back
    path, _, rest = back.partition("#")
    if "embed=1" in urllib.parse.urlsplit(path).query.split("&"):
        return back
    return path + ("&" if "?" in path else "?") + "embed=1" + ("#" + rest if rest else "")


# build 88: buttons pressed (POST requests) since the program started, before and after each is done; a page kept between
# visits (the Route outlook) is kept only while no button has been pressed since
PRESSED = [0]


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "AirlineSim/1.0"

    def log_message(self, fmt, *args):     # keep the terminal quiet
        pass

    def send_html(self, body, status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # build 62 (to-do 182, Richard): the browser left (another page was asked for) before a big page was sent;
            # harmless, so one short log line instead of a traceback in the terminal
            U.log_line("PAGE", "the browser left before %s was sent (%d bytes)" % (self.path.split("?")[0], len(data)))

    # ---------- build 75 (network play, netplay.py): who is asking ----------
    def seat_code(self):
        return self.headers.get(NP.HEADER) or NP.cookie_code(self.headers.get("Cookie"))

    def send_join(self, error="", status=200, clear=False):
        """the page that asks for a join code (or says the code was wrong)"""
        body = join_page(error)
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if clear:
            self.send_header("Set-Cookie", "%s=; Path=/; Max-Age=0; SameSite=Lax" % NP.COOKIE)
        self.end_headers()
        self.wfile.write(data)

    def send_joined(self, code, where):
        self.send_response(303)
        self.send_header("Set-Cookie", "%s=%s; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax" % (NP.COOKIE, NP.canonical(code)))
        self.send_header("Location", safe_back(where))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def gate(self, name, q=None, f=None):
        """with network play on: True when this request was answered here (a join, the join page, a refusal); else the
        request's seat is set for this thread (UIState) and False"""
        NP.set_current(None)
        if not NP.on_q() or name in ("favicon.ico", "whoami"):
            return False
        if name == "leave":
            self.send_join("You left this seat. Enter a join code to play again.", clear=True)
            return True
        code = (q or {}).get("join") or (f.get("code") if f is not None and name == "join" else None)
        if code is not None:
            if NP.seat_of(code):
                if q is not None:
                    rest = {k: v for k, v in q.items() if k != "join"}
                    where = "/" + name + ("?" + urllib.parse.urlencode(rest) if rest else "")
                else:
                    where = "/game"
                self.send_joined(code, where)
            else:
                time.sleep(1.0)        # a wrong code costs a second, so codes are not guessed by trying many
                self.send_join("That code opens no seat in this game. Ask the host for your airline's code.", status=403)
            return True
        if name == "join":
            self.send_join()
            return True
        seat = NP.seat_of(self.seat_code())
        if seat is None:
            if name == "api" or name.startswith("api/"):
                self.send_api(401, {"error": "network game: send your airline's join code in the header %s" % NP.HEADER})
            else:
                self.send_join(status=200 if f is None else 403)
            return True
        NP.set_current(seat, name, ("http://" + self.headers["Host"]) if self.headers.get("Host") else None)
        return False

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
        try:
            if self.gate(u.path.strip("/"), q=q):
                return
            self.serve_get()
        finally:
            NP.set_current(None)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(n).decode("utf-8")
        name = urllib.parse.urlsplit(self.path).path.strip("/")
        PRESSED[0] += 1
        try:
            f = {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()} if name != "api/action" else {}
            if self.gate(name, f=f):
                return
            self.serve_post(raw)
        finally:
            PRESSED[0] += 1
            NP.set_current(None)

    def serve_get(self):
        u = urllib.parse.urlsplit(self.path)
        name = u.path.strip("/")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
        if name == "favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if name.startswith("clients/"):
            # to-do 239: screens made on the interface, from the clients folder (same address, so no browser objects)
            got = client_file(name[len("clients/"):])
            if got is None:
                self.send_html("<!doctype html><title>Not found</title><p>No such file in the clients folder.</p>", 404)
                return
            ctype, data = got
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if name == "api" or name.startswith("api/"):
            # to-do 239: the interface (api.py): a page's facts, a thing by name, the index, the clock
            self.send_api(*api_get(name, u.query))
            return
        if name == "keepquery":
            # build 55 (to-do 142, Richard): a Map option ticked or changed is kept at once (in the settings), so a redraw at
            # the end of a clock run, or a page opened from the menu later, shows it as last set, Draw map pressed or not
            page = q.get("page", "")
            if page in ROUTES and page:
                with page_lock():
                    remembered_query(page, q.get("q", ""))
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if name == "find_index":
            # build 67 (to-do 215): the Find box's list, read once a page
            data = sitemap_cached("index")
            if data is None:
                with page_lock():
                    if not SIM.game_loaded_q():
                        start_default_game()
                    try:
                        from . import findx as FX
                        items = find_index()
                        data = json.dumps({"Items": items, "Synonyms": FX.SYNONYMS}).encode("utf-8")
                        keep_sitemap(items, data)
                    except Exception:
                        U.log_line("PROBLEM", "the Find list could not be made: %s" % traceback.format_exc())
                        data = b"[]"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if name == "study":
            # build 70 (to-do 232, Richard): a market study saved as a file (the browser downloads it)
            with page_lock():
                if not SIM.game_loaded_q():
                    start_default_game()
                got = study_file(ensure_player(), q)
            if got is None:
                data = b"No such market study."
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
            else:
                fname, ctype, data = got
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % fname)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if name in ("runstate", "whoami"):
            # build 54 (to-do 131): whoami tells a second run.py which build runs here and from which folder
            data = json.dumps(run_state() if name == "runstate" else {"Build": BUILD, "Folder": ROOT}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if name == "quit" and QUIT.get("text"):
            self.send_html("<!doctype html><meta charset=\"utf-8\"><title>AirlineSim stopped</title><body style=\"font-family:"
                           "system-ui,sans-serif;max-width:40em;margin:3em auto\"><h1>&#9632; AirlineSim has stopped</h1><p>%s</p>"
                           "<p>You can close this tab.</p></body>" % esc(QUIT["text"]))
            return
        fn = ROUTES.get(name) or DETAILS.get(name)
        if fn is None:
            self.send_html("<!doctype html><title>Not found</title><p>No such page. <a href=\"/\">Back to the game</a></p>", 404)
            return
        if name == "sitemap":
            # to-do 267: while the clock runs, the Site map as last drawn, at once
            body = sitemap_cached("page")
            if body is not None:
                self.send_html(body)
                return
        if RUN["on"] and name in ROUTES and PW.wanted_q(name, q):
            # Richard 29 Nov 2026 ("the dashboard should subscribe to information published by the game engine"): while
            # the clock runs, a Map, Reports or Compare panel is drawn by the panel helper from the latest monthly save,
            # so it waits for no day and the clock waits for no panel (panelworker.py); None: the game draws it
            body = None
            try:
                if WY.page_shown(name):
                    body = PW.draw(name, q, panel_ui(), WY.chosen())
            except Exception:
                U.log_line("PROBLEM", "the panel helper could not draw %s: %s" % (name, traceback.format_exc()))
                body = None
            if body is not None:
                self.send_html(body)
                return
        with page_lock():
            try:
                if not SIM.game_loaded_q():
                    start_default_game()
                if name in ROUTES and name != "way" and q.get("embed") != "1":
                    # a page opened from the menu shows the choices made on it last time (kept between runs)
                    q = {k: v[0] for k, v in urllib.parse.parse_qs(remembered_query(name or "game", u.query), keep_blank_values=True).items()}
                # build 72: the first time, the start page asks the way to play; a page the way hides gets a note
                # to-do 549 (Richard 21 Dec 2026: "Settings are more fundamental than the game interface"): the Settings
                # page opens before a way to play is chosen
                if name in ROUTES and ASK_WAY and name != "settings" and (WY.chosen() is None or way_pending()):
                    # to-do 258 (Richard 12 Nov 2026): the start page asks the way to play at every start of the program,
                    # the way chosen last marked, not only the first time
                    # to-do 415 (Richard 17 Nov 2026): and goes on asking until a way is pressed; a page opened from the
                    # greyed-out menu meanwhile says why it did not open
                    if WAY_ASKED["run"] and name not in ("", "way"):
                        UI["status"] = WAY_FIRST
                        UI["err_seq"] = UI.get("err_seq", 0) + 1
                    WAY_ASKED["run"] = True
                    q, fn = {"start": "1"}, page_way
                elif name in ROUTES and not WY.page_shown(name or "game"):
                    fn = lambda q, name=name: page_hidden(name)
                EMBED.on = q.get("embed") == "1" and name in ROUTES
                # build 91 (Richard 27 Nov 2026: the problem line stayed in the game's window, and came back): a page
                # of the game's own window drawn without a problem takes the problem line away
                if not EMBED.on and UI.get("status") == VIEW_PROBLEM:
                    UI["status"] = ""
                # build 91 (Richard's log, 27 Nov 2026: the All airlines report in a Dashboard panel failed now and then
                # while the clock ran, an order delivered while the page read the orders): a page drawn while the clock
                # runs, which reads the game as the airlines play, is drawn again (at most twice) before it counts as a
                # problem
                for k in range(3):
                    try:
                        body = fn(q)
                        break
                    except Exception:
                        if k == 2 or not RUN["on"]:
                            raise
                        time.sleep(0.2)
            except Exception:
                tb = traceback.format_exc()
                U.log_line("PROBLEM", "view %s failed: %s" % (name, tb))
                U.flush_log()
                if EMBED.on:
                    # build 91: a Dashboard panel that cannot be drawn says so in the panel, not in the game's top bar
                    body = embed_layout("Problem", '<p class="err">\u2716 This panel could not be drawn; details are in the '
                                        'log (Log page). It is drawn again with the next update.</p>')
                else:
                    UI["status"] = VIEW_PROBLEM
                    UI["err_seq"] = UI.get("err_seq", 0) + 1
                    body = layout("log", "Problem", "<p>This view could not be drawn. Details are in the log.</p>") if SIM.game_loaded_q() else "Problem"
            finally:
                EMBED.on = False
        self.send_html(body)

    def send_api(self, code, answer):
        data = API.dumps(answer)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def serve_post(self, raw):
        if urllib.parse.urlsplit(self.path).path.strip("/") == "api/action":
            # to-do 239: a button pressed through the interface, as JSON (or as form fields)
            self.send_api(*api_post(raw, self.headers.get("Content-Type", "")))
            return
        f = {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}
        back = safe_back(f.get("back"), self.headers.get("Referer"))
        back = embed_back(back, self.headers.get("Referer"))
        if f.get("do") == "keep_question":
            # build 39 (38.4): the question for Claude is kept as it is typed (the page sends it in the background), so it
            # survives a visit to another page; it is cleared only as before (Start new game)
            with game_lock():
                UI["claude_question"] = f.get("question", "")
                save_settings()
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if f.get("do") in ("assign_route", "unassign", "refit") and f.get("aircraft") and back.split("?")[0] == "/fleet":
            # come back to the same aircraft with the route just chosen still in the form
            back = "/fleet?" + urllib.parse.urlencode([("aircraft", f["aircraft"])] + ([("route", f["route"])] if f.get("route") else [])) + "#assign"
        press(f)
        self.send_response(303)
        self.send_header("Location", back)
        self.send_header("Content-Length", "0")
        self.end_headers()


def press(f):
    """one button pressed, from a page's form (do_POST) or from the interface (/api/action, to-do 239): runs it, holds it
    while the clock runs, or starts the clock; returns what happened: {"held", "running"}; the answer is in UI["status"]"""
    held = running = False
    do = f.get("do", "")
    # build 75 (network play): an airline's seat presses only what plays its own airline
    why = NP.refusal(f)
    if why:
        UI["status"] = why
        UI["err_seq"] = UI.get("err_seq", 0) + 1
        U.log_line("PANEL", "%s refused (%s): %s" % (do, actor_text(), why))
        return {"held": False, "running": RUN["on"]}
    if do in ("advance", "start_by_hand", "end_turn", "turn_back") and way_pending():
        # to-do 415 (Richard 17 Nov 2026): the clock buttons are greyed out until a way to play is pressed; pressed anyway,
        # they say so (keys D, W, H and M too)
        UI["status"] = WAY_FIRST
        UI["err_seq"] = UI.get("err_seq", 0) + 1
        U.log_line("PANEL", "%s refused (%s): no way to play pressed yet" % (do, actor_text()))
        return {"held": False, "running": RUN["on"]}
    # build 49 (to-do 108): while the clock runs, Stop is done at once, another clock button is refused, and a
    # button that would change the game is held until the run stops
    with RUN_LOCK:
        running = RUN["on"]
        if running and do == "stop":
            RUN["stop"] = True
        held = running and do not in WHILE_RUNNING and do not in ("advance", "end_turn", "turn_back")
        if held:
            RUN["held"].append(f)
            # build 70 (to-do 231, Richard): "Stop after today" in the box the page shows for a long run
            if f.get("then_stop") == "1":
                RUN["stop"] = True
    if running and do == "stop":
        UI["status"] = "Stopping: the clock stops at the end of the day it is playing."
        U.log_line("PANEL", "stop (%s)" % actor_text())
    elif do in ("advance", "start_by_hand", "end_turn", "turn_back") and SIM.game_loaded_q() and (TT.on_q() or do in ("end_turn", "turn_back")):
        # build 74x (to-do 381): with Take turns on, the clock moves only when every human airline has ended its turn
        th = None
        with game_lock():
            p = ensure_player()
            if not TT.on_q():
                UI["status"] = "Rejected: Take turns is off (Game page); the clock buttons move the clock"
            elif running:
                UI["status"] = "Rejected: the clock is running (%s); wait for it to stop." % RUN["label"]
            elif do in ("advance", "start_by_hand"):
                left = TT.still_to_move()
                UI["status"] = "Rejected: Take turns is on: press End my turn; the clock moves when %s %s ended %s turn" % (
                    TT.names(left), "has" if len(left) == 1 else "have", "its" if len(left) == 1 else "their")
            elif do == "turn_back":
                UI["status"] = TT.take_back(p)
            else:
                # build 75a (naive bots asked for a host skip): the host may end the turn of an airline that is away
                who = f.get("for")
                if who and who != p:
                    if NP.seat_airline() is not None:
                        text, all_done = "Rejected: only the host may end another airline's turn", False
                    elif who not in TT.humans():
                        text, all_done = "Rejected: %s does not take turns" % (U.player_name(who) if who in S.players else who), False
                    else:
                        text, all_done = TT.end_turn(who)
                        if not error_q(text):
                            U.log_message(who, "The host ended %s's turn on %s." % (U.player_name(who), U.date_string(SIM.game_date())))
                            text = "For the host: " + text
                else:
                    text, all_done = TT.end_turn(p)
                    if not error_q(text) and not NP.on_q() and not admin_q():
                        HANDOVER.update(on=True, ended=p)      # to-do 513: one screen: the hand-over page
                U.log_line("PANEL", "end turn (%s%s): %s" % (actor_text(), ", for " + who if who else "", text))
                if all_done and not error_q(text):
                    snap = TT.before_run()
                    th = start_run(TT.days_to_play())
                    if th is not None:
                        RUN["turn"] = snap      # the run waits for the game (this lock) before it reads it
                        text += " " + UI.get("status", "")
                UI["status"] = text
            if error_q(UI["status"]):
                UI["err_seq"] = UI.get("err_seq", 0) + 1
        if th is not None:
            th.join(RUN_WAIT)
    elif running and do == "advance":
        # build 88 (Richard 27 Nov 2026: "Pressing [Play] while the game is already playing is not an error. Simply ignore
        # it."): a clock button while the clock runs changes nothing and says nothing; the run goes on as it was
        U.log_line("PANEL", "advance %s (%s) while the clock runs (%s): ignored" % (f.get("days", "1"), actor_text(), RUN["label"]))
    elif held and f.get("then_stop") == "1":
        UI["status"] = "Stopping the clock at the end of the day it is playing; then: %s." % do.replace("_", " ")
        U.log_line("PANEL", "stop for %s (%s)" % (do, actor_text()))
    elif held:
        UI["status"] = "Held until the clock stops: %s. It is done then, in the order pressed." % do.replace("_", " ")
    elif do == "advance" and SIM.game_loaded_q() and policy_off_airlines():
        # build 67a (to-do 218): the first clock button with a human airline on policy Off asks first
        with game_lock():
            START_ASK["f"] = {k: f[k] for k in ("days", "n", "unit") if k in f}
            off = policy_off_airlines()
            UI["status"] = ("\u26a0 The game has not started: %s %s no policy. Choose a policy, or play by hand (the box "
                            "below)." % (" and ".join(U.player_name(q) for q in off), "has" if len(off) == 1 else "have"))
            U.log_line("PANEL", "advance %s (%s): asks first, no policy for %s" % (
                f.get("days", "1"), actor_text(), ", ".join(off)))
    elif do == "start_by_hand" and SIM.game_loaded_q() and not SIM.started_q():
        with game_lock():
            off = policy_off_airlines()
            SIM.confirm_policy_off()
            g = START_ASK["f"] or {"days": "1"}
            START_ASK["f"] = None
            U.log_line("PANEL", "start by hand (%s): %s" % (actor_text(), ", ".join(off) or "-"))
            for q in off:
                U.log_message(q, "%s plays with no policy (Off), by hand, as you confirmed when the game started." %
                              U.player_name(q))
            th = start_run(run_days(g), run_words(g))
        if th is not None:
            th.join(RUN_WAIT)
    elif do == "advance" and SIM.game_loaded_q():
        with game_lock():
            U.log_line("PANEL", "advance %s (%s)" % (f.get("days", "1"), actor_text()))
            th = start_run(run_days(f), run_words(f))
        if th is not None:
            th.join(RUN_WAIT)          # a short run is over before the page comes back, as before build 49
    else:
        with game_lock():
            perform(f)
    return {"held": held, "running": running}


CLIENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg"}


def client_file(rel):
    """to-do 239: a file of the clients folder (its own folder and below only): (content type, bytes) or None"""
    rel = urllib.parse.unquote(rel)
    base = os.path.realpath(os.path.join(ROOT, "clients"))
    path = os.path.realpath(os.path.join(base, rel))
    ext = os.path.splitext(path)[1].lower()
    if not path.startswith(base + os.sep) or ext not in CLIENT_TYPES or not os.path.isfile(path):
        return None
    with open(path, "rb") as fh:
        return CLIENT_TYPES[ext], fh.read()


def api_get(name, query):
    """to-do 239: GET /api...: (code, answer); the game is read as for a page"""
    with page_lock():
        try:
            if not SIM.game_loaded_q():
                start_default_game()
            return API.get(name, query)
        except Exception:
            U.log_line("PROBLEM", "interface %s failed: %s" % (name, traceback.format_exc()))
            U.flush_log()
            return 500, {"ok": False, "error": "this answer could not be made; details are in the log (Log page)"}


def api_post(raw, ctype):
    """to-do 239: POST /api/action with JSON {"do": ..., fields} (or form fields): pressed as on a page (press)"""
    try:
        f = json.loads(raw) if "json" in ctype or raw.lstrip().startswith("{") else \
            {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}
    except ValueError:
        return 400, {"ok": False, "error": "the body is not JSON"}
    if not isinstance(f, dict):
        return 400, {"ok": False, "error": "send one JSON object: {\"do\": ..., fields}"}
    return API.action(f)


def actor_text():
    """build 55 (to-do 152): who pressed a button, for the log: "Game Admin viewing X" or "acting as X (computer)" """
    if admin_q():
        v = UI.get("view")
        return "Game Admin viewing %s" % (U.player_name(v) if v in S.players else "-")
    p = UI.get("player")
    if p not in S.players:
        return "acting as -"
    return "acting as %s%s" % (U.player_name(p), " (computer)" if U.computer_q(p) else "")


def perform(f):
    """does one button's action (the caller holds the game) and puts the answer in the status line"""
    t0 = time.time()
    label = f.get("do", "?")
    U.log_line("PANEL", "%s (%s)" % (label, actor_text()))
    try:
        if not SIM.game_loaded_q():
            start_default_game()
        # build 56 (to-do 159, Richard): every hand action goes into the decision log of the airline it was for: a
        # computer's as an intervention (build 55), a human airline's as By hand, and the Game Admin's change to a
        # computer's policy as an intervention by the Game Admin
        admin = admin_q()
        target = ensure_player() if SIM.game_loaded_q() else None
        res = do_action(f)
        text = res if isinstance(res, str) else label + ": done"
        if (target in S.players and label in ADMIN_BLOCKED and not error_q(text)
                and not text.startswith(("Not saved yet", "Nothing saved", "Nothing is waiting"))):
            POL.note_intervention(target, label, text, admin=admin)
        U.log_line("RESULT", "%s -> %s [%.2f s]" % (label, text, time.time() - t0))
    except Exception:
        tb = traceback.format_exc()
        text = "Problem: \"%s\" failed; details are in the log (Log page)." % label
        U.log_line("PROBLEM", "%s -> %s" % (label, tb))
    U.flush_log()
    UI["status"] = text
    if error_q(text):
        UI["err_seq"] = UI.get("err_seq", 0) + 1
    return text


class Server(http.server.HTTPServer):
    """build 51: the requests are served by a fixed set of threads started with the server. Until build 50 each request
    had a thread of its own (socketserver.ThreadingMixIn), and threads started and ended all the time, also while the
    weekly split forked the airlines' processes; under PyPy a fork at such a moment can leave the new process stuck
    (Richard's game, 28 Oct 2026)."""
    THREADS = 16
    # on Windows this option would let a second copy of the game share a port that is still in use, and the
    # browser would keep talking to the old copy; elsewhere it only allows a quick restart
    allow_reuse_address = not sys.platform.startswith("win")

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        WK.CLOSE_IN_CHILD.append(self.fileno())
        self.requests = queue.Queue()
        for i in range(self.THREADS):
            threading.Thread(target=self._serve, name="page %d" % (i + 1), daemon=True).start()

    def server_close(self):
        if self.fileno() in WK.CLOSE_IN_CHILD:
            WK.CLOSE_IN_CHILD.remove(self.fileno())
        super().server_close()

    def process_request(self, request, client_address):
        self.requests.put((request, client_address))

    def _serve(self):
        while True:
            request, client_address = self.requests.get()
            try:
                self.finish_request(request, client_address)
            except Exception:
                self.handle_error(request, client_address)
            finally:
                self.shutdown_request(request)

    def handle_error(self, request, client_address):
        """build 62 (to-do 182): a browser that closes the connection early is not an error worth a traceback"""
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            U.log_line("PAGE", "a browser connection closed early")
            return
        super().handle_error(request, client_address)


SERVER = []      # the running server, for Save and quit
QUIT = {}


def make_server(host="127.0.0.1", port=8000):
    load_settings()
    srv = Server((host, port), Handler)
    SERVER[:] = [srv]
    return srv


# to-do 239 part 2: each page's view is in airlinesim/views/ (imported last: the views use the pieces above)
from .views.airlines import (page_airlines)  # noqa: E402,F401
from .views.airports import (AIRPORT_SORTS, HELD_SORTS, growth_header, page_airports, sale_heading, sort_airports)  # noqa: E402,F401
from .views.auctions import (page_auctions)  # noqa: E402,F401
from .views.combined import (page_combined)  # noqa: E402,F401
from .views.compare import (BAND_SHORT, COMPARE_TOPICS, CV_text, LENGTH_BANDS, _HATCH, _add_counts, _counts_text, _short_num, band_charts, compare_chart, page_compare, symbol_svg_of)  # noqa: E402,F401
from .views.fleet import (market_research_link, page_fleet, page_route_menu, study_layouts_html)  # noqa: E402,F401
from .views.game import (GAME_FORM_RESET, aircraft_choices, analysis_switch, fleet_limits_html, game_type_line, page_game, policy_now_note, positions_html, regional_note, seed_choices, setup_pending_html, setup_types_html, simple_seed_row, start_line, start_rows, started_text, territory_cell)  # noqa: E402,F401
from .views.log import (page_log)  # noqa: E402,F401
from .views.mail import (page_mail)  # noqa: E402,F401
from .views.deals import (page_deals)  # noqa: E402,F401
from .views.map import (MAP_REGIONS, _map_box, dot_legend, gc_points, key_glyph, map_pos, map_zoom_bar, map_zoom_script, page_map, route_stops, wrap_lon, wrap_path)  # noqa: E402,F401
from .views.messages import (page_messages)  # noqa: E402,F401
from .views.policy import (AREA_TITLES, EXPL_SCRIPT, _expl, _expl_button, _reads_as, _rules_text, _setting_input, airport_lookup, find_button, page_policy)  # noqa: E402,F401
from .views.reports import (REPORT_LIST, REPORT_TIPS, considered_html, history_chart, other_airlines_html, page_reports, year_ticks)  # noqa: E402,F401
from .views.routes import (layout_studies_html, market_study_html, page_routes, price_str, route_card_link)  # noqa: E402,F401
from .views.settings import (page_settings)  # noqa: E402,F401
from .views.sitemap import (page_sitemap)  # noqa: E402,F401
from .views.dashboard import (page_dashboard)  # noqa: E402,F401
from .views.tracking import (TRACE_COLORS, TRACE_DASHES, _flow_label, flow_svg, keepwin_form, page_tracking)  # noqa: E402,F401
from .views.way import (page_way)  # noqa: E402,F401
from .views.windows import (DEMAND_NOTE, _loads_cells, page_aircraft_details, page_person, page_route_details, page_trace, page_track_aircraft, page_travellers, route_fare_rows)  # noqa: E402,F401

ROUTES = {"": page_game, "game": page_game, "combined": page_combined, "airports": page_airports, "fleet": page_fleet, "routes": page_routes,
          "airlines": page_airlines, "auctions": page_auctions, "reports": page_reports, "map": page_map, "tracking": page_tracking,
          "messages": page_messages, "log": page_log, "policy": page_policy, "compare": page_compare, "settings": page_settings,
          "sitemap": page_sitemap, "way": page_way, "dashboard": page_dashboard, "mail": page_mail, "deals": page_deals}
DETAILS = {"aircraft_details": page_aircraft_details, "route_details": page_route_details, "trace": page_trace, "person": page_person, "travellers": page_travellers, "track_aircraft": page_track_aircraft,
           "route_menu": page_route_menu}     # to-do 253: the Fleet page's route list
