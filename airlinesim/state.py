"""Game state: the Python counterpart of the Wolfram version's global symbols
($GameConfig, $GameClock, $GamePlayers, $GameRights, $GameAircraft, $GameRoutes, $GameQueue,
$GameAuctions, $GameEconomy, $GameCounters, $GameMessages, $GameLedger, $GameStats, $GameHistory,
$GameOrders, $GameLocks, $GameData).

Everything lives on the single object `S`; all keys are strings and all values are JSON types
(dicts, lists, str, int, float, bool, None), so each part converts directly to JSON (saveload.py).
Dicts keep insertion order, as Wolfram Language associations do. Dates are lists [y, m, d].
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # folder with airlinesim/, data/, saves/

# names of the parts that are saved (SaveLoad.wl $stateParts) and the attribute of S holding each
STATE_PARTS = ["config", "clock", "players", "rights", "aircraft", "routes", "queue", "auctions",
               "economy", "counters", "messages", "ledger", "stats", "history", "orders", "analysis"]
OPTIONAL_PARTS = ["orders", "analysis"]   # may be missing in games saved by older versions (analysis: build 47)


# Who may change each part (build 38, to-do 59). Every other module reads a part and changes it only by calling one of
# these modules' functions. tests/ownership.py plays a game and fails on any change made by a module not listed here;
# run_tests.py also scans the source for direct writes. Keys: "(whole part)" = the part replaced as a whole (a new game,
# a load, a filter); "(record)" = a record added or removed; a field name = that field of a record (or that entry of
# clock, economy, counters, locks); "Policy*" = every field starting with Policy; "*" = anything else in the part.
SETUP = ["simulation", "saveload", "state"]          # new_game and load_game build every part from scratch
WRITERS = {
    # build 57 (to-do 48): the Settings page changes any setting of the game in progress through settings.py
    "config": {"(whole part)": SETUP, "Debug": ["debugcheck", "settings"], "WeeklySplit": ["weekly", "settings"],
               "Taxes": ["taxes", "settings"], "Connections": ["pricing", "settings"],
               "RouteAdvice": ["advice", "settings"],         # to-do 332: the Game page's Route advice switch
               "EndDate": ["simulation", "settings"],          # build 62 (to-do 199): the end year changed mid-game
               "TakeTurns": ["turns"],                         # build 74x (to-do 381): turns.set_take_turns, before_run, after_run
               "UsedAircraft": ["usedmarket", "settings"],     # build 89 (to-do 472): the Game page's Used aircraft switch
               "CloseIdle": ["auctions", "settings"],          # build 89 (to-do 473): the Game page's Close stopped airlines switch
               "JoinStart": ["airlines", "settings"],          # to-do 488: the Game page's choice for an airline switched on
               "Federation": ["postoffice", "settings"],       # federation stage F0: the Mail page's switch (postoffice.set_on)
               "*": ["settings"]},
    "clock": {"(whole part)": SETUP, "*": ["simulation"], "MonthOpenedAt": ["simulation", "saveload"]},
    # build 50, the weekly split: weekly.py takes each airline's records back from the airline's own process (merge)
    "players": {"(whole part)": SETUP, "(record)": ["simulation", "weekly"],
                "Cash": ["util"],                                    # util.adjust_cash, the one door to cash
                "Name": ["airlines"], "Type": ["airlines"], "Joined": ["airlines"],   # to-do 488: when it was switched on
                "Territory": ["regional"], "HomeBase": ["regional", "simulation"],   # build 54 (to-do 128): set once, at game
                                                                     # start (build 57, to-do 162: or by a starting position)
                "StartCash": ["simulation"],                         # build 57 (to-do 162): a starting position's own cash
                "StartPolicy": ["simulation", "web", "positions"],                # the Players table's Policy at start; build 69
                                                                     # (to-do 225): also Load preset before day one
                "BoughtThisMonth": ["rights"],
                "TurnDone": ["turns"],                               # build 74x (to-do 381): turns.end_turn, after_run
                "RightsLostN": ["rights"],                           # build 74r: rights.count_rights_lost
                "RightsLost": ["rights"],                            # to-do 277: rights.note_rights_lost, dismiss_rights_lost
                "DefaultSplit": ["fleet", "market"], "GoneAircraft": ["fleet"],
                "StopOn": ["fleet"], "LastType": ["fleet"],
                "IdleCashMonths": ["fleet"], "IdleCashSeen": ["fleet"],                         # build 74r (to-do 371): fleet.note_idle_cash
                "LayoutChanges": ["fleet"],                          # to-do 244: fleet.note_layout
                "LastRoute": ["fleet"],                              # fleet.remember_choice
                "RouteStudy": ["market"],                            # to-do 332: the route study bought (Route advice off)
                "RouteStudies": ["market"],                          # to-do 417: every route study bought
                "LayoutStudy": ["market"], "LayoutStudies": ["web"],  # build 71b (to-do 243): the half-yearly layout study, its switch
                "OptimizeEvery": ["routes"], "NextOptimize": ["routes"],
                "ConnectionPrices": ["tickets"],
                "Bankrupt": ["auctions"], "RedSince": ["auctions"], "RedDeadline": ["auctions"],
                "Closed": ["auctions"], "StoppedTold": ["auctions"],    # build 89 (to-do 473): auctions.close_airline
                "AI*": ["ai"], "AIAvoid": ["policyfleet"],     # build 47: Trim losers keeps an aircraft off a route's pairs
                "Policy*": ["policy", "policyrights", "policyfleet"], "DecisionLog": ["policy"],
                "Tax": ["taxes"],                                    # build 53 (to-do 4): taxes.py's own record
                "Dips": ["util"],                                    # build 55 (to-do 143): util.note_dip
                "Interventions": ["policy"],                         # build 55 (to-do 152): policy.note_intervention
                "MarketStudies": ["market"],                         # build 57 (to-do R7b): market.study
                "IdleStopDone": ["simulation"],                      # build 60: the idle-aircraft stop, once a game
                "FleetCheck*": ["fleetcheck"],                       # build 61 (Richard): fleetcheck.check_day
                "Stranded*": ["simulation"]},                        # build 58 (to-do 171): simulation.note_stranded                        # build 57 (to-do R7b): market.study                        # build 55 (to-do 152): policy.note_intervention
    "rights": {"(whole part)": SETUP + ["rights", "weekly"], "*": ["rights"]},
    "aircraft": {"(whole part)": SETUP + ["fleet", "weekly"], "*": ["fleet"],
                 "Purchased": ["fleet", "positions"],          # to-do 498: a position's aircraft built in an earlier year
                 # the flight engine moves the aircraft: these fields are simulation.py's
                 "ArriveTime": ["simulation"], "BlockDay": ["simulation"], "BlockToday": ["simulation"],
                 "DepartTime": ["simulation"], "From": ["simulation"], "To": ["simulation"], "Location": ["simulation"],
                 "Onboard": ["simulation"],
                 # shared: fleet.py sets them when an aircraft joins, leaves or waits; simulation.py as it flies
                 "Pos": ["fleet", "simulation"], "ReadyTime": ["fleet", "simulation"], "Status": ["fleet", "simulation"]},
                 # "Paid" (build 53), "UsedPrice" and "UsedSince" (build 89): fleet.py, under "*"
    "routes": {"(whole part)": SETUP + ["routes", "weekly"], "*": ["routes"],
               "Policy*": ["policy", "policyfleet"]},          # build 58: PolicyLosing (policyfleet._left_alone)
    "queue": {"(whole part)": SETUP + ["actions", "weekly"], "*": ["actions"]},
    "auctions": {"(whole part)": SETUP, "*": ["auctions"]},
    "economy": {"(whole part)": SETUP, "Activity": ["simulation"], "ActivityThisMonth": ["simulation", "weekly"],
                "Demand": ["simulation", "weekly"], "Transfers": ["simulation", "weekly"], "LastFlown": ["simulation", "weekly"], "Cycle": ["data"], "RNG": ["util"],
                "Tracking": ["tracking"], "Weekly": ["weekly"],
                "OtherAirlines": ["otherair"],                   # build 60: travellers who chose Other Airlines
                "OtherAirlinesHistory": ["otherair"],            # build 76 (to-do 445): its monthly totals, estimated
                "UsedAircraft": ["usedmarket", "weekly"]},       # build 89 (to-do 472): the bank's used aircraft
    "counters": {"(whole part)": SETUP, "*": ["util"]},       # util.next_number / next_id
    "messages": {"(whole part)": SETUP + ["util", "weekly"], "*": ["util"]},
    "ledger": {"(whole part)": SETUP + ["util"], "*": ["util"]},
    "stats": {"(whole part)": SETUP + ["util"], "*": ["util"]},
    "history": {"(whole part)": SETUP, "*": ["simulation"]},
    "orders": {"(whole part)": SETUP + ["fleet", "weekly"], "*": ["fleet", "positions"]},   # to-do 498: a position's orders
    "analysis": {"(whole part)": SETUP + ["analysis"], "*": ["analysis"]},     # build 47 (to-do 110): the Compare page's record
    "locks": {"(whole part)": SETUP, "*": ["rights"]},
    # federation stage F0: the Post Office's boxes, log and books are its own (not in STATE_PARTS: the engine never holds them)
    "mail": {"(whole part)": SETUP + ["postoffice"], "*": ["postoffice", "cases", "banker"]},
}


def writers_of(part, field):
    """the modules WRITERS allows to change `field` of `part`"""
    t = WRITERS.get(part, {})
    if field in t:
        return t[field]
    for k, mods in t.items():
        if k.endswith("*") and len(k) > 1 and field.startswith(k[:-1]):
            return mods
    return t.get("*", [])

import threading

# to-do 487 (29 Nov 2026, Richard's 1967 game at 8 minutes per month): while the C++ engine holds the game, a page that
# read a part took it back from the engine, and the next morning Python handed it back. The statistics part alone is
# 56 MB by 1967 and grows every month; read every day it made a 28-second month take 137 seconds. The parts below are only
# read by pages (the engine writes them), so a page drawn while the clock runs (web.page_lock sets PAGE_READ.on) gets a
# copy kept until the engine plays the next day (cppengine clears PAGE_COPIES), and nothing is handed back
PAGE_COPY_PARTS = ("stats", "economy", "analysis", "history", "ledger")
PAGE_READ = threading.local()
PAGE_COPIES = {}


class GameState:
    def __init__(self):
        self.data = None          # $GameData: {"Airports": {code: rec}, "AircraftTypes": {type: rec}, "CPI": {year(int): value}}
        self.config = None        # $GameConfig
        self.clock = None         # $GameClock
        self.players = {}         # $GamePlayers
        self.rights = {}          # $GameRights
        self.aircraft = {}        # $GameAircraft
        self.routes = {}          # $GameRoutes
        self.queue = []           # $GameQueue
        self.auctions = {}        # $GameAuctions
        self.economy = {}         # $GameEconomy
        self.counters = {}        # $GameCounters
        self.messages = []        # $GameMessages
        self.ledger = []          # $GameLedger
        self.stats = {}           # $GameStats
        self.history = []         # $GameHistory
        self.orders = {}          # $GameOrders
        self.analysis = {}        # build 47 (to-do 110): the analysis record (analysis.py)
        self.locks = {"Selection": None}   # $GameLocks
        self.mail = {}            # the federation's Post Office (postoffice.py): not one of STATE_PARTS, saved as its own file
        # caches (not saved)
        self.distance_cache = {}
        self.market_cache = {}

    # to-do 452, step 6 (trial): while the C++ engine holds the game (cppengine.py), a part Python does not hold is
    # taken back from the engine the moment something reads it. Python only comes here for a name it does not hold.
    engine_fetch = None

    def __getattr__(self, name):
        if name in STATE_PARTS:
            f = self.engine_fetch
            if f is not None:
                if name in PAGE_COPY_PARTS and getattr(PAGE_READ, "on", False):
                    # to-do 487: a page drawn while the clock runs reads a large part as a copy for this game day; Python
                    # does not hold it, so the engine is not handed it back the next morning
                    v = PAGE_COPIES.get(name)
                    if v is None:
                        if name == "stats":
                            from . import cppengine as ENG
                            v = PAGE_COPIES[name] = ENG.page_stats()
                        else:
                            v = PAGE_COPIES[name] = f(name)
                    return v
                v = f(name)
                self.keep(name, v)
                return v
        raise AttributeError(name)

    # Which parts Python holds while the engine holds the game. Everything asks these three, never S.__dict__ itself:
    # under PyPy the parts live in self._held behind properties (below), because PyPy's JIT kept reading an old part
    # once an attribute had been deleted and set again (12 Dec 2026: a game crashed in 1947-48 with a KeyError for an
    # aircraft bought after the old part was read).
    def holds(self, name):
        return name in self.__dict__

    def keep(self, name, v):
        self.__dict__[name] = v

    def drop(self, name):
        self.__dict__.pop(name, None)

    def get_part(self, name):
        return getattr(self, name)

    def set_part(self, name, value):
        setattr(self, name, value)


import platform as _platform
if _platform.python_implementation() == "PyPy":
    def _part_property(name):
        def get(self):
            try:
                return self._held[name]
            except KeyError:
                return self.__getattr__(name)

        def put(self, v):
            self._held[name] = v

        def drop(self):
            self._held.pop(name, None)
        return property(get, put, drop)

    _init = GameState.__init__

    def _pypy_init(self):
        object.__setattr__(self, "_held", {})
        _init(self)
    GameState.__init__ = _pypy_init
    GameState.holds = lambda self, name: name in self._held
    GameState.keep = lambda self, name, v: self._held.__setitem__(name, v)
    GameState.drop = lambda self, name: self._held.pop(name, None)
    for _n in STATE_PARTS:
        setattr(GameState, _n, _part_property(_n))


S = GameState()
