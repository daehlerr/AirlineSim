"""simulation.py -- new game, the daily clock, flights, month and year turnover (Simulation.wl).

Time is measured in day numbers (days since 1970-01-01); a fractional part is the time of day.
Each call of advance_one_day() simulates the current day:
  1. aircraft move along their routes (phase 1: collect departures),
  2. the day's demand on every city pair is shared among that day's departures (phase 2),
  3. each airline's policy (standing orders, policy.py) and the computer airlines decide; then the day's queued
     player actions are carried out (spec 3-f-1),
  4. auctions and bankruptcies are settled,
  5. the calendar moves to the next day (and a new month opens if needed).
"""
import gc
import copy
import math
import time

from .state import S
from .util import gone_word
from .util import (cfg, current_day, current_date, current_month_index, month_index, month_from_index, days_from_civil,
                   civil_from_days, days_in_month, date_string, log_message, log_line, flush_log, add_cash, add_stat,
                   fmt_money, fmt_pct, player_ids, player_name, active_player_q, home_base, adjust_cash)
from . import regional as RG
from . import data as D
from . import seams as SEAMS
from . import postoffice as PO
from . import demand as DM
from . import actions as A
from . import pricing as PR
from . import auctions as AU
from . import usedmarket as UM
from . import market as MK
from . import taxes as TX
from . import ai as AI
from . import analysis as AN
from . import reports as RP
from . import tracking as T
from . import debugcheck as DBG
from . import policy as POL
from . import otherair as OAM
from . import fleetcheck as FC
from . import positions as POS
from .xmath import xexp, psum as sum    # to-do 452: the game's own mathematics and adding up


# ---------- new game ----------
SEED_CHOICES = {"random": "from the clock", "specified": "specified", "test": "test seed", "replay": "played again"}


def clock_seed():
    """build 48 (to-do 101): a seed from the clock, for a game that should not repeat"""
    return 1 + time.time_ns() // 1000 % 2147483645


def new_game(home_base=None, end_date=None, players=None, config=None, seed=None, world=None, world_seed=None, game_type=None,
             aircraft=None, position=None):
    """NewGame[]: starts a new game from data/config.json. Options: home_base (code), end_date [y, m, d],
    players [{"Name": ..., "Type": "Human"|"Computer"|"Inactive", "OptimizeEvery": k}, ...], config (dict).
    Build 48: seed (a whole number, or "random": from the clock; to-do 101) drives the economic cycles and the draft
    order; world ("off", "region" or "world") and world_seed shuffle the airports' numbers (to-do 115).
    Build 57 (to-do 162): position, a starting position as positions.plan gives it (checked), sets the start date, the
    era's aircraft and cash, and each airline's cash, home base, landing rights and fleet."""
    from . import cppengine as ENG
    ENG.fresh()              # to-do 452, step 6: a new game starts in Python
    engine_forget()
    D.load_static_data()
    PR.invalidate_route_index()
    c = copy.deepcopy(config) if isinstance(config, dict) else D.default_config()
    if home_base is not None:
        # to-do 255 (Richard, 12 Nov 2026): Home base "largest": the largest market in the airline's region, found after
        # the world is dealt out (a shuffled world moves the markets) and not named before the game starts
        if str(home_base).strip().lower() == HOME_LARGEST:
            c["HomeChoice"] = HOME_LARGEST
        else:
            c.pop("HomeChoice", None)
            c["HomeBase"] = home_base
    if end_date is not None:
        c["EndDate"] = list(end_date)
    if players is not None:
        c["Players"] = copy.deepcopy(players)
    if game_type is not None:
        # build 54 (to-do 128): Classic (the game as it was) or Regional; build 54a (to-do 139): a Regional game plays with the
        # weekly split too (tickets changing airline at a shared port then use seat blocks, weekly.py)
        c["GameType"] = "Regional" if game_type == "Regional" else "Classic"
    if not D.airport_exists_q(c["HomeBase"]):
        print("NewGame::home: Unknown home base %s; using ATL." % c["HomeBase"])
        c["HomeBase"] = "ATL"
    if seed is not None:
        # build 72: "test:N" (TestSeed in config.json, or run.py --seed) and "replay:N" (Play this seed again) say why
        choice = "specified"
        if isinstance(seed, str) and ":" in seed:
            choice, seed = seed.split(":", 1)
        c["SeedChoice"] = "random" if seed == "random" else choice
        c["RandomSeed"] = clock_seed() if seed == "random" else max(1, int(seed))
    if world is not None:
        c["WorldShuffle"] = world if world in D.WORLD_MODES else "off"
    if world_seed is not None:
        c["WorldSeed"] = clock_seed() if world_seed == "random" else max(1, int(world_seed))
    if aircraft is not None:
        # build 55 (to-do 56): the aircraft types this game offers (a list of names from data/aircraft.json)
        c.setdefault("Aircraft", {})["Offered"] = [t for t in D.catalogue() if t in set(aircraft)]
    pos = position if position and not position.get("Standard") else None
    if pos and pos.get("Settings"):
        c = POS.with_settings(c, pos)         # to-do 501: the position's own settings file
    if pos:
        # build 57 (to-do 162): another start date, the era's aircraft for every airline (a Regional territory's own
        # start type is for 1946) and the cash that buys five of them, unless the position says otherwise
        c["StartDate"] = list(pos["Date"])
        c["StartingCash"] = float(pos["Cash"])
        c["StartingAircraft"] = pos["Aircraft"]
        if pos["Aircraft"] != "DC-3" or pos["Date"][0] != 1946:
            c.setdefault("Regional", {})["StartingAircraft"] = {}
        c["StartPosition"] = {"Name": position.get("Name", ""), "Pay": pos["Pay"]}
    S.config = c
    SEAMS.select()           # federation stage F0: the stand-ins behind the airport seam and the bank seam
    PO.reset()
    D.apply_world()
    start = list(c["StartDate"])
    if c.get("HomeChoice") == HOME_LARGEST:
        c["HomeBase"] = largest_market(home_region(), start[0], c["StartingAircraft"])
    S.clock = {"Date": start, "Day": days_from_civil(start), "MonthOpenedAt": time.time(), "GameOver": False,
               "Started": False}
    _OPENED[0] = S.clock["MonthOpenedAt"]
    LAST_MONTH.clear()
    S.economy = {"RNG": max(1, c["RandomSeed"] % 2147483646), "Cycle": {r: 0.0 for r in D.regions()},
                 "Activity": {}, "ActivityThisMonth": {}}
    S.counters = {"Aircraft": 0, "Route": 0, "Rights": 0, "Auction": 0, "Queue": 0, "Order": 0}
    S.players = {}
    for k, pc in enumerate(c["Players"], start=1):
        pid = "P%d" % k
        oe = pc.get("OptimizeEvery", 0)
        own = ((pos or {}).get("Airlines") or {}).get(pid) or {}
        S.players[pid] = {"Id": pid, "Name": pc["Name"], "Type": pc["Type"], "Cash": float(own.get("Cash", c["StartingCash"])),
                          "Bankrupt": False, "DefaultSplit": list(c["DefaultSplit"]), "OptimizeEvery": oe,
                          "NextOptimize": 1 + oe, "BoughtThisMonth": False, "AIMonth": 0,
                          "AILastDecision": -10 ** 9, "Color": k}
        if "Cash" in own:
            S.players[pid]["StartCash"] = float(own["Cash"])     # build 57 (to-do 162): the position's own cash
    # build 43 (to-do 79): an airline may start with a preset of the player's choice (Players table, Policy at start)
    START_PROBLEMS[:] = []
    for k, pc in enumerate(c["Players"], start=1):
        if pc.get("Type") == "Computer":
            # build 59 (Richard's answer E): the computers start on Autopilot, as a human player is told to
            POL.start_computer("P%d" % k)
        name = POL.preset_alias(pc.get("StartPolicy") or "")     # build 72: Classic is now Route idle
        if name:
            S.players["P%d" % k]["StartPolicy"] = name
            res = POL.start_with_preset("P%d" % k, name)
            if res:
                print("NewGame: %s" % res)
                START_PROBLEMS.append(("P%d" % k, res))
    S.rights, S.aircraft, S.routes, S.auctions, S.orders = {}, {}, {}, {}, {}
    D.apply_catalogue()
    S.queue, S.messages, S.ledger, S.stats, S.history = [], [], [], {}, []
    # build 54c (Richard, 1 Nov 2026): a start policy that could not be used is no longer told only in the terminal: the
    # airline gets a message, the log a PROBLEM line, and the Game page's status line says it (web)
    for p, res in START_PROBLEMS:
        log_message(p, "Policy at start: " + res + ". Fix the policy file (Policy page, Load policy shows what is wrong) "
                    "and start a new game, or load it on the Policy page now.")
        log_line("PROBLEM", "new game: " + res)
    S.analysis = AN.blank(c.get("Analysis", True))     # build 47 (to-do 110)
    S.locks = {"Selection": None}
    # build 54 (to-do 128): a Regional game gives each airline its territory and its own home base, the territory's hub
    RG.setup_new_game(c, c["Players"])
    if c.get("HomeChoice") == HOME_LARGEST and RG.on_q():
        for p in player_ids():
            t = RG.home_territory(S.players[p].get("Territory"))
            if t:
                S.players[p]["HomeBase"] = largest_market(RG.settings()["Territories"][t], start[0], RG.starting_type(p, c))
    # spec 3-d-1: every airline starts with one DC-3 at the home base (build 55, to-do 150: a Regional territory may start
    # with another type)
    own_of = lambda p: ((pos or {}).get("Airlines") or {}).get(p) or {}
    for p in player_ids():
        if own_of(p).get("Home"):
            S.players[p]["HomeBase"] = own_of(p)["Home"]     # build 57 (to-do 162): the position's home base
    for p in player_ids():
        at = S.players[p].get("HomeBase") or c["HomeBase"]
        if (own_of(p).get("Fleet") or any(r["Fleet"] for r in own_of(p).get("Routes", []))) and S.players[p]["Type"] != "Inactive":
            for x in own_of(p).get("Fleet", []):
                for _ in range(x[0]):
                    POS.new_aircraft(p, x, start, at)
        else:
            # build 58 (to-do 172): the starting position's (or the Aircraft at start box's) number of aircraft
            for _ in range(int((pos or {}).get("Count") or 1)):
                A.create_aircraft(p, RG.starting_type(p, c), c["DefaultSplit"], start, at)
        # build 57 (to-do 162): the position's landing rights, usable from the first day; free (at that year's price as
        # their book value) or, with pay = on, paid out of the airline's cash
        for code in own_of(p).get("Rights", []):
            if code == at:
                continue
            price = D.landing_rights_price(code)
            A.grant_rights(p, code, price, start, start)
            if pos["Pay"]:
                adjust_cash(p, -price, "LandingRights", "Starting position: landing rights at " + code)
    reprice = []
    for p in player_ids():
        if own_of(p) and S.players[p]["Type"] != "Inactive":
            reprice += POS.apply_airline(p, own_of(p), start, pos["Pay"])     # to-do 498: routes, orders, pending rights, policy
    month_start(True)
    for rid in reprice:
        PR.apply_optimized_prices(rid)      # to-do 498: a position's route without fares gets Optimize prices' fares
    if pos:
        log_message("ALL", "Starting position%s: %s. Each airline starts with %s and %s%s." % (
            (" " + position["Name"]) if position.get("Name") else "", date_string(start), fmt_money(c["StartingCash"]),
            ("one " if (pos.get("Count") or 1) == 1 else "%d " % pos["Count"]) + c["StartingAircraft"] +
            (" (the era's short-range type)" if c["StartingAircraft"] == pos["Era"] else ""),
            "; the airlines listed in the position have their own cash, home base, landing rights and fleet (and any routes, orders, pending rights and policy it gives them)" if pos["Airlines"] else ""))
    if c.get("HomeChoice") == HOME_LARGEST:
        for p in player_ids():
            if S.players[p]["Type"] != "Inactive":
                h = _home_of(p)
                log_message(p, "Your home base is %s: at the start of the game it is the largest market (people times income^1.5) in "
                            "%s that your starting aircraft can fly from." % (D.airport_label(h), home_region_text(p)))
    log_message("ALL", "New game%s: %s to %s, home base %s. Players: %s. Seed %d (%s); %s." % (
        " (Regional)" if RG.on_q() else "", date_string(start), date_string(c["EndDate"]),
        "of each airline its territory's hub" if RG.on_q() else D.airport_label(c["HomeBase"]),
        ", ".join("%s (%s%s)" % (player_name(p), S.players[p]["Type"], (", %s, home %s" % (RG.territory_of(p), S.players[p].get("HomeBase")))
                                if RG.on_q() else "") for p in player_ids()),
        int(c["RandomSeed"]), SEED_CHOICES.get(c.get("SeedChoice"), "specified"), D.world_label()))
    PO.refresh()             # federation stage F0: with the Post Office on, the first year's calendar and terms are published
    return S.clock["Date"]


HOME_LARGEST = "largest"     # to-do 255: the Home base box's "Largest market in the player's region"


def home_region():
    """to-do 255: a Global game's region for Home base "largest": the region of data/config.json's home base (North
    America unless that file says otherwise), so the choice does not drift with the last game's home"""
    h = D.default_config().get("HomeBase") or "NYC"
    return [D.airport(h)["Region"] if D.airport_exists_q(h) else "NorthAmerica"]


def largest_market(regions, year, typ=None):
    """to-do 255: the airport of these regions, open by the start, with the largest market (data.market_size) at the start (after
    the world is dealt out); ties go to the code first in order. Richard (12 Nov 2026): never an unreachable spot, so with
    typ (the starting aircraft) only an airport that has another open airport of these regions within that type's range
    counts (a shuffled world can give Anchorage or Honolulu the biggest market, with nothing in a DC-3's reach)"""
    regions = set(regions)
    t = float(year)
    rng = D.aircraft_type(typ)["Range"] if typ and typ in S.data["AircraftTypes"] else None
    open_codes = [code for code in sorted(D.airport_codes())
                  if D.airport(code)["Region"] in regions and D.airport_open_q(code, year)]
    ranked = sorted(open_codes, key=lambda code: (-D.market_size(code, t), code))
    for code in ranked:
        if rng is None or any(o != code and DM.distance(code, o) <= rng for o in open_codes):
            return code
    return ranked[0] if ranked else S.config["HomeBase"]


def home_region_text(p):
    t = RG.home_territory(S.players[p].get("Territory")) if RG.on_q() else None
    if t:
        return "your territory, %s" % t
    return " and ".join(REGION_WORDS.get(r, r) for r in home_region())


REGION_WORDS = {"NorthAmerica": "North America", "LatinAmerica": "Latin America", "WesternEurope": "Western Europe",
                "EasternEurope": "Eastern Europe", "MiddleEast": "the Middle East", "EastAsia": "East Asia",
                "SouthAsia": "South Asia", "SoutheastAsia": "Southeast Asia"}


def _home_of(p):
    return S.players[p].get("HomeBase") or S.config["HomeBase"]


START_PROBLEMS = []     # build 54c: (airline, why) for each start policy (Players table) that could not be used


def game_loaded_q():
    return isinstance(S.clock, dict) and "Date" in S.clock


def game_over_q():
    from . import cppengine as ENG
    if ENG.live_q() and not S.holds("clock") and ENG.date() is not None:
        return ENG.over_q()          # the engine holds the clock: no need to take it back for this
    return bool(S.clock.get("GameOver"))


def game_date():
    return S.clock["Date"]


# ---------- clock ----------
def started_q():
    """build 67 (to-do 217, Richard): the game has started once a day has been played (Next day, Next week, Next 1st/15th,
    Next month or days); until then the Players table and the aircraft types set the game up again. A save from before
    build 67 has no Started: it counts as started unless it is still on its first day with nothing done"""
    if not game_loaded_q():
        return False
    if "Started" in S.clock:
        return bool(S.clock["Started"])
    return not (list(S.clock.get("Date") or [])[:3] == list((S.config or {}).get("StartDate") or [])[:3]
                and S.counters.get("Queue", 0) == 0 and not S.queue and not S.auctions)


def confirm_policy_off():
    """build 67a (to-do 218): the player said to play the human airlines on policy Off by hand; asked no more this game"""
    S.clock["PolicyOffOK"] = True


def mark_started():
    """build 67 (to-do 217): the first day is about to be played. With the automatic saves on (the web app), the game is
    saved first as Auto_Start_YYYY_MM_DD_HHMMSS by the wall clock (Richard: to look into a start or undo an unintended change); gives its name"""
    if started_q() and "Started" in S.clock:
        return None
    name = None
    if AUTOSAVE:
        from . import saveload as SL
        S.clock["Started"] = False          # the save is the game as set up: loaded, it is not started
        try:
            name = SL.autosave(start=True)
            if name:
                log_line("SAVE", "the game starts: saved as %s" % name)
        except OSError as e:
            log_line("PROBLEM", "the save at the start of the game failed: %s" % e)
    S.clock["Started"] = True
    return name


ENGINE_WHY = [None]      # the engine's reasons to stop after the step just played (None: Python played it)
_ENGINE = {"started": False, "opened": None, "whole": False}


def engine_forget():
    """a new game or a load: nothing known about the game the engine played before"""
    _ENGINE.update(started=False, opened=None, whole=False)
    from . import panelworker as PW
    PW.forget()             # nor a save of it for the Dashboard's panels
    from . import dealworker as DW
    DW.forget()             # nor a copy of it with the helper program for the deals
    from . import cases as CS
    CS.forget()


def _engine_step(limit):
    """the next day (Flow mode: the rest of the period) played by the C++ engine, with what Python does around a day:
    the save at the start of the game, the month's wall-clock time, the fleet check's diagnosis zip, an open selection
    closed by the draft. Gives the days played, or None when the engine does not play this game"""
    from . import cppengine as ENG
    from .flow import mode as FM
    if not _ENGINE["started"]:
        if not S.clock.get("Started"):
            mark_started()
        _ENGINE["started"] = True
    d0 = ENG.date() if (ENG.live_q() and ENG.date() is not None and not S.holds("clock")) else list(S.clock["Date"])
    if _ENGINE["opened"] is None:
        _ENGINE["opened"], _ENGINE["whole"] = time.time(), d0[2] == 1
    r = ENG.step(limit)
    if r is None:
        return None
    ENGINE_WHY[0] = r["why"]
    d1 = r["date"]
    # Flow mode's last period (the Map's Flows, traces): taken from the engine when a page reads it (flow.mode.refresh_last)
    FM.ENGINE_SETTLED[0] = True
    if S.locks["Selection"] is not None:
        # the draft on the 1st closes a selection left open; so does the bankruptcy of the airline choosing
        if d0[2] == 1 or d0[:2] != d1[:2] or S.players.get(S.locks["Selection"], {}).get("Bankrupt"):
            S.locks["Selection"] = None
    for p, name, n, lim in r.get("zips", []):
        from . import fleetcheck as FC
        FC.diagnose(p, n, lim, base=name[:-4])
    if d1[2] == 1 and r["days"] > 0:
        secs = time.time() - _ENGINE["opened"]
        month = date_string([d1[0] - 1, 12] if d1[1] == 1 else [d1[0], d1[1] - 1])
        LAST_MONTH.clear()
        LAST_MONTH.update({"Month": month, "Seconds": secs, "Whole": _ENGINE["whole"]})
        log_line("CLOCK", "month %s took %.1f s of wall-clock time to play%s" % (
            month, secs, "" if _ENGINE["whole"] else " (from when the game was loaded)"))
        log_line("CLOCK", "month %s factors: not worked out while the C++ engine plays" % month)
        _ENGINE["opened"], _ENGINE["whole"] = time.time(), True
    return r["days"]


def advance_step(limit):
    """plays the next day; with the weekly split on (build 50, weekly.py) the rest of the week instead, at most limit
    days. Gives the number of days played."""
    from . import weekly as WK
    from .flow import mode as FM
    from . import cppengine as ENG
    ENGINE_WHY[0] = None
    limit = PO.limit_days(limit)     # federation stage F1: never past the next day a business case has something due
    if ENG.on_q():
        # to-do 452, step 6 (trial): the C++ engine plays the day and says why the clock should stop
        k = _engine_step(limit)
        if k is not None:
            PO.after_step()      # federation stage F0: a month that has turned is published (off: reads the switch only)
            return k
    if not S.clock.get("Started"):
        mark_started()
    if FM.on_q():
        # build 74 (flow-model phase F2): Flow mode, the aircraft day by day and the period's passengers by the flow model
        k = FM.run_period(limit)
    elif WK.on_q():
        k = WK.run_period(limit)
    else:
        advance_one_day()
        k = 1
    note_stranded()
    PO.after_step()              # federation stage F0: a month that has turned is published (off: reads the switch only)
    return k


# ---------- build 58 (to-do 171, Richard): an airline that cannot earn anything ----------
# The goal-test pilot found a Pacific airline that sat for three years with nothing to fly and nobody told. An airline is
# stranded when (a) it has no aircraft, none on order, and less cash than the cheapest aircraft on sale, or (b) it has
# aircraft but none of them has flown a route for STRANDED_DAYS days running, and no landing rights it bought are still
# waiting to become usable. The clock stops once each time a person's
# airline becomes stranded, and a red line stays on every page for as long as it is.
STRANDED_DAYS = 30


def cheapest_on_sale():
    """(type, price) of the cheapest aircraft type the game offers for sale this year, or None"""
    yr = current_date()[0]
    best = None
    for t in D.available_types(yr):
        pr = D.aircraft_price(t, yr)
        if best is None or pr < best[1]:
            best = (t, pr)
    return best


def stranded_text(p):
    """why airline p is stranded (to-do 171), or None when it is not"""
    from . import fleet as FL
    pl = S.players[p]
    if pl.get("Bankrupt") or pl.get("Type") == "Inactive":
        return None
    mine = [a for a in S.aircraft.values() if a["Owner"] == p]
    if not mine:
        if FL.orders_of(p) or A.queued_actions(p, "BuyAircraft"):
            return None
        low = cheapest_on_sale()
        if low is None or pl["Cash"] >= low[1]:
            return None
        return ("it has no aircraft, none on order, and its cash (%s) is less than the cheapest aircraft on sale "
                "(%s, %s)" % (fmt_money(pl["Cash"]), low[0], fmt_money(low[1])))
    since = pl.get("StrandedIdleSince")
    from . import rights as RR
    if set(RR.held_airports(p)) - set(RR.effective_airports(p)):
        return None              # landing rights bought and not usable yet: it is waiting for them, not stranded
    if since is not None and current_day() - since >= STRANDED_DAYS:
        return "none of its %d aircraft has flown a route for %d days" % (len(mine), current_day() - since)
    return None


def stranded_fix(p):
    """how to get out of it, for the red line"""
    if any(a["Owner"] == p for a in S.aircraft.values()):
        return ("Put an aircraft on a route that its range allows (Routes page; Try a route shows what pays), or buy "
                "landing rights within its range (Airports page).")
    return "It can earn nothing until it has an aircraft: it can only wait, or sell landing rights it holds."


def note_stranded():
    """after each day (week) played: keeps each airline's StrandedIdleSince (first day none of its aircraft flew a route)
    and StrandedSince / StrandedWhy (the day it became stranded, and why), with a message when either changes"""
    day = current_day()
    for p in player_ids():
        pl = S.players[p]
        mine = [a for a in S.aircraft.values() if a["Owner"] == p]
        flying = any(a["Route"] != "" and not stranded_q(a) for a in mine)
        # build 71 (Richard 9 Nov 2026: four stranded alerts on 1 Feb 1946 of a new game): days spent waiting for
        # landing rights to become usable do not count; the 30 days start on the day they become usable
        from . import rights as RR
        waiting = bool(set(RR.held_airports(p)) - set(RR.effective_airports(p)))
        if mine and not flying:
            if pl.get("StrandedIdleSince") is None or waiting:
                pl["StrandedIdleSince"] = day
        elif "StrandedIdleSince" in pl:
            del pl["StrandedIdleSince"]
        why = stranded_text(p)
        if why and not pl.get("StrandedSince"):
            pl["StrandedSince"] = day
            pl["StrandedWhy"] = why
            log_message(p, "%s is stranded: %s. %s" % (player_name(p), why, stranded_fix(p)))
            log_line("STRANDED", "%s: %s" % (player_name(p), why))
        elif why:
            pl["StrandedWhy"] = why
        elif pl.get("StrandedSince"):
            log_message(p, "%s is no longer stranded (since %s)." % (
                player_name(p), date_string(civil_from_days(pl["StrandedSince"]))))
            del pl["StrandedSince"]
            pl.pop("StrandedWhy", None)


def days_to(target, date=None):
    """days from today to the next 1st ("month") or the next 1st or 15th ("half")"""
    date = date or S.clock["Date"]
    dim = days_in_month(date[0], date[1])
    if target == "half" and date[2] < 15:
        return 15 - date[2]
    return dim + 1 - date[2]


def advance_days(n=1):
    k = 0
    t0 = time.time()
    while k < n and not game_over_q():
        k += advance_step(n - k)
        if DBG.pending["text"]:     # a Debug check failed: stop at the end of that day
            break
    log_line("CLOCK", "advanced %d day(s) in %.2f s" % (k, time.time() - t0))
    flush_log()
    return S.clock["Date"]


def advance_to_next_month():
    m = S.clock["Date"][1]
    guard = 0
    t0 = time.time()
    while S.clock["Date"][1] == m and not game_over_q() and guard < 40:
        guard += advance_step(days_to("month"))
        if DBG.pending["text"]:
            break
    log_line("CLOCK", "advanced to next month (%d days) in %.2f s" % (guard, time.time() - t0))
    flush_log()
    return S.clock["Date"]


def advance_one_day(period_started=False):
    """plays one day for every airline; period_started (build 56): the weekly split already did the draft and the news
    of this day (start_period) before it fell back to playing the period here"""
    day = current_day()
    date = list(current_date())
    if not period_started:
        PR.forget_empty_seats("day")     # to-do 457
        AI.landing_rights_draft()  # on the first day of each month (build 29)
        tax_day(date)
    if date[2] == 1 and not period_started:
        # new aircraft types: told to everyone six months ahead and again when they can be ordered (build 32)
        for kind, t in D.type_announcements(date[0], date[1]):
            log_message("ALL", D.type_announcement_text(kind, t))
    ids = list(S.aircraft.keys())
    # even spacing (build 29): the aircraft that fly a route with spacing on, or may join one today, move through
    # the day together, in time order; every other aircraft flies its whole day at once, as before
    spaced = [aid for aid in ids if A.spacing_applies_q(S.aircraft[aid])]
    sd = process_in_time_order(spaced, day) if spaced else {}
    deps = []
    for aid in ids:
        deps.extend(sd[aid] if aid in sd else process_aircraft_day(aid, day))
    from .flow import mode as FM
    fp = FM.CURRENT[0]
    if fp is None:
        settle_departures(deps, date)
    else:
        # build 74 (Flow mode): the departures are recorded and their flying costs paid; on the period's last day the flow
        # model settles the period's passengers
        fp.record(deps, date)
        FM.end_of_day(date)
    if fp is not None and FM.policies_today(date) and FM.split_decisions_q():
        # build 75 (Richard, 12 Nov 2026): Flow mode under the weekly split decides like the split: each airline's orders
        # run in a process of their own and see the other airlines as they were before today's orders
        from . import weekly as WK
        WK.decide()
    elif fp is None or FM.policies_today(date):
        POL.daily_tick()           # every airline's standing orders (build 35)
        POL.turn_tick()            # build 47 (to-do 105): orders that act at the airline's turn (the computers' decisions)
    else:
        FM.guards()                # build 74: Flow mode with weekly or monthly policies: Rescue still every day
    A.process_queue()
    AU.process_auctions()
    AU.check_bankruptcies()
    FC.check_day()                 # build 61 (Richard): fleets over the limit, after the day's sales, before deliveries
    new_date = civil_from_days(day + 1)
    S.clock["Day"] = day + 1
    S.clock["Date"] = new_date
    if days_from_civil(new_date) > days_from_civil(S.config["EndDate"]):
        end_game()
    elif new_date[1] != date[1]:
        month_start(False)
    # Debug switch (Game page): check the game's own bookkeeping; with it off this only reads the switch
    if S.config.get("Debug"):
        DBG.after_day()
    return new_date


def advance_airline_day(p):
    """build 50 (to-do 108), the weekly split: one day of airline p alone, in its own process (weekly.py). As
    advance_one_day, without what belongs to every airline (the draft, auctions, bankruptcy, the month's turn): its
    aircraft fly, its passengers board from its share of the demand, its policy orders run, its actions are done."""
    day = current_day()
    date = list(current_date())
    ids = [aid for aid in S.aircraft if S.aircraft[aid]["Owner"] == p]
    spaced = [aid for aid in ids if A.spacing_applies_q(S.aircraft[aid])]
    sd = process_in_time_order(spaced, day) if spaced else {}
    deps = []
    for aid in ids:
        deps.extend(sd[aid] if aid in sd else process_aircraft_day(aid, day))
    settle_departures(deps, date)
    POL.daily_tick()
    POL.turn_tick()
    A.process_queue()
    S.clock["Day"] = day + 1
    S.clock["Date"] = civil_from_days(day + 1)


def start_period():
    """build 50, the weekly split: what belongs to every airline at the start of a period's first day (the draft on the
    1st and the new aircraft types)"""
    date = list(current_date())
    PR.forget_empty_seats("day")        # to-do 457
    AI.landing_rights_draft()
    tax_day(date)
    if date[2] == 1:
        for kind, t in D.type_announcements(date[0], date[1]):
            log_message("ALL", D.type_announcement_text(kind, t))


def tax_day(date):
    """build 62 (to-do 194, Richard): on the 15th of January, April, July and October, before the day is played, the
    income tax owed for the quarter just ended is paid; on 15 April also the return for the year before (until build 61
    both were on the 1st). The 15th always starts a period of the weekly split, so every airline is in step."""
    if date[2] == 15:
        TX.quarter_payment()
        TX.annual_return()


def finish_period(ndays):
    """build 50, the weekly split: after the airlines' own processes are merged, what belongs to every airline at the end
    of the period's last day (auctions, bankruptcy), then the clock moves to the day after it (and the month turns)"""
    date = list(current_date())
    last = current_day() + ndays - 1
    S.clock["Day"] = last
    S.clock["Date"] = civil_from_days(last)
    AU.process_auctions()
    AU.check_bankruptcies()
    FC.check_day()                 # build 61: the fleet check, at the end of the period's last day
    new_date = civil_from_days(last + 1)
    S.clock["Day"] = last + 1
    S.clock["Date"] = new_date
    if days_from_civil(new_date) > days_from_civil(S.config["EndDate"]):
        end_game()
    elif new_date[1] != date[1]:
        month_start(False)
    if S.config.get("Debug"):
        DBG.after_day()


# ---------- the clock with stops (build 35: moved here from the web page, so autoplay and tests can use it) ----------
# For each human airline the clock stops at the end of a day on which something it asked to be told about happened
# (Game page, Stop the clock; kept in the player record as "StopOn"). Its own bankruptcy always stops the clock.
STOP_DEFAULTS = {"Stranded": False, "NoRoute": True, "IdleNoRoute": True, "NegativeCash": True, "Waiting": True,
                 "RightsLost": True}
STOP_LABELS = {"Stranded": "an aircraft is stranded (it cannot fly its route)",
               "NoRoute": "an aircraft is delivered with no route to fly",
               # build 60 (Richard, 6 Nov 2026, his wording): its own box; until then the NoRoute box stopped every time
               "IdleNoRoute": "the first time your policy finds no route for an idle aircraft (stops once a game; only log "
                              "entries if unticked)",
               "NegativeCash": "cash drops below zero",
               "Waiting": "your policy proposes something (the Waiting for you list on the Policy page)",
               # to-do 326 (13 Nov 2026, naive-bot tests): five bots learned of a lost draft purchase only a month later
               "RightsLost": "landing rights you asked for are not bought (lost in the monthly draft)"}


POLICY_STOPS = ("IdleNoRoute", "Waiting")      # to-do 250: the boxes for policy events, not shown in Classic


def stop_settings(p):
    st = dict(STOP_DEFAULTS)
    st.update(A.remembered_choice(p, "StopOn", {}) or {})
    return st


def stranded_q(a):
    """an aircraft that cannot fly its route: not at an airport of it, or taken off it by the game (range, route gone,
    finite route done). Since build 35 an aircraft its owner took off a route is not stranded."""
    return a["Status"] == "Blocked" or (a["Status"] == "Idle" and a["Route"] == "" and a["Note"] != ""
                                        and not a["Note"].startswith("Taken off route by owner"))


def _watch():
    return {"stranded": {k for k, a in S.aircraft.items() if stranded_q(a)}, "aircraft": set(S.aircraft),
            "cash": {p: S.players[p]["Cash"] for p in player_ids()},
            "bankrupt": {p for p in player_ids() if S.players[p].get("Bankrupt")},
            "stranded_airlines": {p for p in player_ids() if S.players[p].get("StrandedSince")},
            "policy": {p: POL.counts(p) for p in player_ids()},
            "rights_lost": {p: A.rights_lost_count(p) for p in player_ids()}}


def draft_watch():
    """to-do 359 (naive-bot X, 14 Nov 2026): what the weekly split looks at before the draft that starts a period"""
    return {"rights_lost": {p: A.rights_lost_count(p) for p in player_ids()},
            "cash": {p: S.players[p]["Cash"] for p in player_ids()}}


def draft_stop_q(before):
    """to-do 359: True when the start of the period (the draft on the 1st) did something a person's airline asked the
    clock to stop for (landing rights not bought, cash below zero). The weekly split then plays only that one day, so the
    clock stops at its end, as without the split, instead of a week later. Only reads."""
    for p in player_ids():
        pl = S.players[p]
        if pl["Type"] != "Human" or pl.get("Bankrupt"):
            continue
        st = stop_settings(p)
        if st.get("RightsLost", True) and A.rights_lost_count(p) > before["rights_lost"].get(p, 0):
            return True
        if st["NegativeCash"] and pl["Cash"] < 0 <= before["cash"].get(p, 0):
            return True
    return False


def stop_reasons(before):
    """why the clock should stop after the day just played (empty: it need not)"""
    why = []
    for p in player_ids():
        if not S.players[p]["Type"] == "Human":
            continue
        if S.players[p].get("Bankrupt"):
            if p not in before["bankrupt"]:
                why.append("%s is bankrupt" % player_name(p))
            continue
        st = stop_settings(p)
        # build 58 (to-do 171): once each time the airline becomes stranded; the red line on every page stays
        if S.players[p].get("StrandedSince") and p not in before.get("stranded_airlines", set()):
            why.append("%s is stranded: %s" % (player_name(p), S.players[p].get("StrandedWhy", "")))
        mine = [a for a in S.aircraft.values() if a["Owner"] == p]
        # aircraft the policy routes are its business: it says so (below) when it finds nothing for one
        routed = POL.mode(p, "RouteIdle") != "off"
        if st["Stranded"] and not routed:
            new = [a["Id"] + " at " + a["Location"] for a in mine if stranded_q(a) and a["Id"] not in before["stranded"]]
            if new:
                why.append("%s: aircraft stranded (%s)" % (player_name(p), ", ".join(new)))
        if st["NoRoute"] and not routed:
            # build 74h (to-do 327): not one delivered for the route its order named (its Assign is queued)
            new = [a["Id"] for a in mine if a["Id"] not in before["aircraft"] and a["Route"] == ""
                   and not any(q["Action"] == "AssignRoute" and q["Args"].get("Aircraft") == a["Id"] for q in S.queue)]
            if new:
                why.append("%s: delivered with no route (%s)" % (player_name(p), ", ".join(new)))
        pc = POL.counts(p)
        pb = before.get("policy", {}).get(p, pc)
        if routed and st["IdleNoRoute"] and pc[1] > pb[1] and not S.players[p].get("IdleStopDone"):
            S.players[p]["IdleStopDone"] = True
            why.append("%s: the policy found no route that pays for an idle aircraft (Policy page). The clock stops for this only "
                       "this once; from now on it is in the log and the decision log" % player_name(p))
        lost = S.players[p].get("RightsLost", [])
        n_lost = A.rights_lost_count(p)     # build 74r: a count, since the list now also clears itself at the next draft
        n_new = n_lost - before.get("rights_lost", {}).get(p, n_lost)
        if st.get("RightsLost", True) and n_new > 0:
            why.append("%s: landing rights not bought (%s)" % (player_name(p), "; ".join(
                "%s: %s" % (x["Airport"], x["Why"]) for x in lost[-n_new:])))
        if st["NegativeCash"] and S.players[p]["Cash"] < 0 <= before["cash"].get(p, 0):
            why.append("%s: cash below zero (%s)" % (player_name(p), fmt_money(S.players[p]["Cash"])))
        if st["Waiting"] and pc[0] > pb[0]:
            why.append("%s: your policy proposes something (Policy page, Waiting for you)" % player_name(p))
        if len(pc) > 2 and pc[2] > (pb[2] if len(pb) > 2 else 0):
            why.append("%s: your policy asks you: %s" % (player_name(p), S.players[p].get("PolicyAskText", "").rstrip(".")))
    return why


# build 49 (to-do 108): set by the web page while the clock runs in the background; called with the number of days
# played after each day that does not stop the clock anyway, it lets the pages read the game between days and says
# True when the player pressed Stop
BETWEEN_DAYS = None
# build 56 (to-do 160, Richard): the web app sets it (Game page switch, on by default); the game is then saved on the 1st
# of every month the clock reaches, as Auto_YYYY_MM, the latest two kept (saveload.autosave)
AUTOSAVE = False
_AUTOSAVED = [None]


def advance_with_stops(days):
    from . import cppengine as ENG
    try:
        return _advance_with_stops(days)
    except ENG.Replay as e:
        # to-do 452, step 6 (trial): the C++ engine failed inside a day; the game is as it was when the run started
        log_line("PROBLEM", "the C++ engine stopped inside a day (%s); the run is played again in Python" % e)
        return _advance_with_stops(days)


def _advance_with_stops(days):
    """Next week / Next month / n days, one day at a time (with the weekly split, build 50: a week at a time), stopping at
    the end of a day (week) on which something a human airline asked to be told about happened. days: a number of days, "month" (to the next 1st) or "half" (build 36: to
    the next 1st or 15th). Returns the status text."""
    from . import cppengine as ENG
    t0 = time.time()
    m = S.clock["Date"][1]
    k, why = 0, []
    # build 43 (to-do 81): a question the policy asked is answered by moving on: its banner goes
    for pl in S.players.values():
        pl.pop("PolicyAskOpen", None)
    # to-do 452, step 6 (trial): with the C++ engine on, the game is handed over here and stays there for the run
    eng = ENG.run_start()

    def today():
        return ENG.date() if (eng and ENG.live_q() and ENG.date() is not None and not S.holds("clock")) else S.clock["Date"]
    while not game_over_q():
        if days == "month":
            if today()[1] != m or k >= 40:
                break
        elif days == "half":
            if (k > 0 and today()[2] in (1, 15)) or k >= 40:
                break
        elif k >= days:
            break
        before = None if (eng and ENG.on_q()) else _watch()
        d0 = list(today())
        step = advance_step(days_to(days, d0) if days in ("month", "half") else days - k)
        k += step
        if AUTOSAVE and today()[2] == 1 and _AUTOSAVED[0] != tuple(today()):
            _AUTOSAVED[0] = tuple(S.clock["Date"])
            from . import saveload as SL
            try:
                name = SL.autosave()
                if name:
                    log_line("SAVE", "automatic save %s" % name)
            except OSError as e:
                log_line("PROBLEM", "automatic save failed: %s" % e)
        if ENGINE_WHY[0] is not None:
            why = list(ENGINE_WHY[0])
        else:
            why = stop_reasons(before if before is not None else _watch())
        bad = DBG.take_pending()
        if bad:
            why.append(bad)
        if why:
            if step > 1:
                # to-do 359 (naive-bot X, 14 Nov 2026): say when it happened, not only when the clock stopped
                from . import weekly as WK
                why.append("it happened between %s and %s: %s plays %d days at a time, and the clock stops at the end of "
                           "them" % (date_string(d0), date_string(civil_from_days(days_from_civil(d0) + step - 1)),
                                     "the weekly split" if WK.on_q() else "Flow mode", step))
            break
        if BETWEEN_DAYS is not None and BETWEEN_DAYS(k):
            why.append("you pressed Stop")
            break
    log_line("CLOCK", "advanced %d day(s) in %.2f s%s" % (k, time.time() - t0, ("; stopped: " + "; ".join(why)) if why else ""))
    flush_log()
    text = "Now " + date_string(game_date())
    return text + (". Clock stopped: " + "; ".join(why) + "." if why else "")


# ---------- phase 1: move aircraft through the day ----------
def process_aircraft_day(aid, day):
    """the aircraft's whole day at once; gives its departures"""
    deps = []
    guard = 0
    while guard < 100 and aid in S.aircraft:
        guard += 1
        r = aircraft_step(aid, day)
        if r is False:
            break
        if isinstance(r, dict):
            deps.append(r)
    return deps


def aircraft_step(aid, day):
    """the aircraft's next move today: it lands, finishes a refit, waits or leaves. Gives the departure record when
    it leaves, False when it has nothing more to do today, and True otherwise."""
    a = S.aircraft[aid]
    st = a["Status"]
    if st == "Flying":
        if a["ArriveTime"] < day + 1:
            land_aircraft(aid)
            return True
        return False
    if st == "Refit":
        if a["RefitUntil"] < day + 1:
            A.finish_refit(aid)
            return True
        return False
    if st != "Ground" or a["ReadyTime"] >= day + 1:
        return False
    # operating hours: no departures during the curfew, and at most MaxBlockHoursPerDay a day
    t = D.curfew_adjust(float(max(a["ReadyTime"], day)))
    if t >= day + 1:
        a["ReadyTime"] = t
        return False
    # even spacing (build 28): wait for this aircraft's turn to leave
    w = max(A.spacing_wait_until(a, t), A.timetable_wait_until(a, t))     # build 59: and the timetable cap
    if w > t + 1e-9:
        a["ReadyTime"] = w
        return True
    hrs = next_leg_hours(aid)
    used = a.get("BlockToday", 0.0) if a.get("BlockDay", -10 ** 9) == math.floor(t) else 0.0
    if hrs is not None and used > 0 and used + hrs > D.ops_cfg()["MaxBlockHoursPerDay"]:
        a["ReadyTime"] = D.curfew_adjust(float(math.floor(t) + 1))
        return True
    dep = depart_aircraft(aid, t)
    if not isinstance(dep, dict):
        return False
    a = S.aircraft[aid]
    a["BlockDay"] = math.floor(t)
    a["BlockToday"] = used + dep["Hours"]
    return dep


def step_time(aid, day):
    """when the aircraft makes its next move today (aircraft_step)"""
    a = S.aircraft[aid]
    st = a["Status"]
    if st == "Flying":
        return a["ArriveTime"]
    if st == "Refit":
        return a["RefitUntil"]
    if st == "Ground":
        return D.curfew_adjust(float(max(a["ReadyTime"], day)))
    return float(day)


def process_in_time_order(ids, day):
    """Even spacing (build 29): the aircraft in ids make their moves of the day one at a time, always the one whose
    next move comes first (moves less than 1e-9 days apart go in fleet order). So an aircraft about to leave sees
    every departure from its airport that comes before its own, whatever the order of the fleet. A move changes
    only the aircraft that makes it, so the others keep their times. Gives each aircraft's departures."""
    deps = {aid: [] for aid in ids}
    steps = {aid: 0 for aid in ids}
    when = {aid: step_time(aid, day) for aid in ids}
    active = list(ids)
    while active:
        best = active[0]
        for aid in active[1:]:
            if when[aid] < when[best] - 1e-9 or (when[aid] < when[best] + 1e-9 and _flown_less_q(aid, best, day)):
                best = aid
        steps[best] += 1
        r = aircraft_step(best, day) if steps[best] <= 100 else False
        if isinstance(r, dict):
            deps[best].append(r)
        if r is False or best not in S.aircraft:
            active.remove(best)
        else:
            when[best] = step_time(best, day)
    return deps


def _flown_less_q(x, y, day):
    """to-do 306 (13 Nov 2026, naive-bot D3): of two aircraft on the ground ready to leave at the same moment, x goes first
    when it has flown fewer block hours today. In fleet order the eleventh DC-3 on a bot's NYC-CHI, ready at 06:00 with the
    others, lost every slot of the morning to an aircraft with a lower number, then every slot of the afternoon to the
    aircraft coming back from their first leg, and left only at 22:22: one leg per day for fifteen months, while the other
    ten flew two"""
    a, b = S.aircraft[x], S.aircraft[y]
    if a["Status"] != "Ground" or b["Status"] != "Ground":
        return False
    return _block_today(a, day) < _block_today(b, day) - 1e-9


def _block_today(a, day):
    return a.get("BlockToday", 0.0) if a.get("BlockDay", -10 ** 9) == day else 0.0


def land_aircraft(aid):
    a = S.aircraft[aid]
    t = a["ArriveTime"]
    a["Location"] = a["To"]
    a["Status"] = "Ground"
    a["ReadyTime"] = float(t + cfg("Aircraft", "TurnaroundHours") / 24.0)
    if a.get("NextRoute") or a.get("StopAt"):
        A.on_landing(aid, t)
    if a["Pending"]:
        A.apply_pending_actions(aid, t)


def next_leg_hours(aid):
    """block hours of the aircraft's next leg, or None if it has no next leg"""
    a = S.aircraft[aid]
    if a["Route"] == "" or a["Route"] not in S.routes:
        return None
    r = S.routes[a["Route"]]
    stops = r["Airports"]
    n = len(stops)
    k = a["Pos"]
    if k < 1 or k > n or (r["Type"] == "Finite" and k == n):
        return None
    return D.block_hours(a["Type"], DM.distance(stops[k - 1], stops[0 if k == n else k]))


def depart_aircraft(aid, t):
    """returns a departure record, or None when the aircraft does not leave"""
    a = S.aircraft[aid]
    if a["Route"] == "" or a["Route"] not in S.routes:
        A.set_idle(aid, "" if a["Route"] == "" else "Route " + a["Route"] + " no longer exists.")
        return None
    r = S.routes[a["Route"]]
    stops = r["Airports"]
    n = len(stops)
    k = a["Pos"]
    if k < 1 or k > n or stops[k - 1] != a["Location"]:
        # should not happen; re-synchronise with the route
        if a["Location"] in stops:
            a["Pos"] = stops.index(a["Location"]) + 1
            return depart_aircraft(aid, t)
        a["Status"] = "Blocked"
        return None
    if r["Type"] == "Finite" and k == n:
        # spec 3-h-5
        A.set_idle(aid, "completed finite route " + r["Id"] + " and waits at " + a["Location"] + " for a new route.")
        return None
    nxt = 1 if k == n else k + 1
    frm, to = stops[k - 1], stops[nxt - 1]
    miles = DM.distance(frm, to)
    hrs = D.block_hours(a["Type"], miles)
    A.note_departure(a, t)
    A.note_trip_start(a, t)
    a["Status"] = "Flying"
    a["From"] = frm
    a["To"] = to
    a["DepartTime"] = t
    a["ArriveTime"] = float(t + hrs / 24.0)
    a["Pos"] = nxt
    leg = k - 1
    # an aircraft on its way to a new route (or to the end of its old one) sells no new tickets (build 28), except on a
    # repositioning flight (build 39, to-do 71), whose stops all lie at or before the airport where it joins its new route
    no_sales = bool(a.get("StopAt")) or (bool(a.get("NextRoute")) and not r.get("Reposition"))
    markets = [] if no_sales else [{"Dest": m[0], "Legs": m[1], "LegMiles": m[2], "Extra": m[3],
                "Path": [stops[(leg + i) % n] for i in range(m[1] + 1)],
                "Prices": r["Prices"][leg] if m[1] == 1 else A.through_price(r, frm, m[0])}
               for m in A.route_markets_from(r, leg, a["Type"])]
    ahead = [stops[(k + i - 1) % n] for i in range(1, (n - 1 if r["Type"] == "Periodic" else n - k) + 1)]
    return {"Aircraft": aid, "Owner": a["Owner"], "Type": a["Type"], "Route": r["Id"], "Leg": k,
            "From": frm, "To": to, "Time": t, "Hours": hrs, "Miles": miles,
            "Seats": a["Seats"], "Prices": r["Prices"][leg],
            # tickets sold at this stop: the leg itself and any through itineraries (see route_markets_from)
            "Markets": markets,
            # airports the aircraft reaches next on this route; passengers bound elsewhere cannot stay on board
            "Ahead": ahead, "NoSales": no_sales,
            # build 39 (to-do 50): an express route's longest trips get seats first
            "Express": bool(r.get("Express"))}


# ---------- phase 2: share the day's demand among the day's departures ----------
# Passengers buy a ticket from where they board to where they leave the aircraft. Besides the leg's
# own city pair, a departure sells through itineraries (New York to Paris on New York-Nuuk-Paris);
# through passengers stay on board and take a seat on every leg they ride (key "Onboard" of the aircraft).
# Revenue of a through ticket is split over its legs in proportion to their miles and booked as each leg
# is flown; handling is charged once, at boarding.
# Connecting tickets (one change of plane on the same airline, actions.compute_connections) are sold on
# the first leg O-H, but only up to the seats the airline offers onward from H to the destination that day
# (less those already waiting at H). At H the passengers wait in S.economy["Transfers"] and board the
# airline's first departure from H to their destination that leaves between MinConnectHours and
# MaxConnectHours after they land, before any new passengers are sold seats. Passengers still waiting after
# MaxConnectHours are lost and the fare of their first flight is refunded (connections are sold only where the
# airline flies on from the hub at least once per MaxConnectHours on average, so this is the exception). The
# fare is split by miles: the first leg's share is booked on the first flight, the rest on the onward flight(s).
# An aircraft can fly several legs in one day, and the seats free on a later leg depend on who boarded
# on the earlier one. Departures are therefore settled in rounds: round r holds each aircraft's r-th
# departure of the day. Each round gets the share of a market's daily demand that matches its share of
# the day's departures offering that market (to-do 274: travellers a round turns away take a free seat on another of the
# day's nonstop departures on the pair, rebook_turned_away). Within a round, until deregulation every trip type shares the seats
# first come, first served (in proportion to demand); from deregulation (Connections "SeatValuesFromYear") markets
# are filled from the highest reference fare down (long through journeys first, as an airline's seat inventory
# control would), and a ticket riding several legs must cover the seat values of its legs.
# build 50 (to-do 108), the weekly split: in an airline's own process a function (from, dest, class) -> the factor on the
# market's demand that gives the airline its share of the travellers, worked out at the start of the period (weekly.py)
DEMAND_SCALE = None


DEMAND_REPORT = None    # and (from, dest, class) -> [share, exp(-Pmin / pref)] for the demand report, or None


def _demand(mp, key, c):
    a = mp["A"][c]
    return a if DEMAND_SCALE is None else a * DEMAND_SCALE(key[0], key[1], c)


def _whole_market(key, c, a):
    """the weekly split: [a, travellers who fly, the airline's share] of the whole market, for the demand report"""
    x = None if DEMAND_REPORT is None else DEMAND_REPORT(key[0], key[1], c)
    return None if x is None else [a, a * x[1], x[0]]


# build 59 (Richard's choice (a), 5 Nov): travellers wait for the next flight. A market's travellers of a day with no
# departure on it wait for the next one, for up to Demand "WaitingDays" days (the day of the flight counted), fewer of
# them the longer they would wait: a day's wait costs them 24 x Demand "WaitCostPerHour" of the reference fare, as the
# extra hours of a slower trip do (Connections "TimeCostPerHour"), so of those who would wait w days exp(-24 w cost)
# still fly. A departure therefore sells to the day's travellers and those of the days since the last departure on the
# pair (economy "LastFlown": "from|dest" -> {owner: day}); a daily service sells as before. One process (split off): the
# last departure of any airline on the pair; under the weekly split each airline's travellers wait for its own flights,
# since the split has already shared the travellers among the airlines.
_wait = {}          # during settlement: (from, dest) -> wait factor of the day
WAIT_SELF = None    # under the weekly split, the airline whose process this is
# to-do 274 (Richard, 13 Nov 2026): travellers turned away by a full flight take another flight of the same day on the
# pair, if one has free seats. A day's travellers are shared among its departure rounds by the number of departures, so
# a lone flight beside a rival's many full ones was offered few of them while the rival turned many away. After the
# day's rounds the travellers turned away on each pair are offered the free seats of that day's nonstop departures on it.
_spill = {}         # during settlement: ((from, dest), class) -> travellers turned away today (demand-scale units)
_nonstop = {}       # during settlement: (from, dest) -> [[departure, price vector, market, free seats [F, E, C]], ...]


def rebooking_on_q():
    return bool(cfg("Demand").get("SameDayRebooking", True))


def wait_factor(key, today, deps):
    """the day's travellers on pair key plus those who waited for this day's departures (1: none waited)"""
    seen = S.economy.get("LastFlown", {}).get(key[0] + "|" + key[1])
    if not seen:
        return 1.0
    if WAIT_SELF is not None:
        last = seen.get(WAIT_SELF)
    else:
        last = max(seen.values())
    if last is None or today - last <= 1:
        return 1.0
    return DM.wait_weights(today - last)


def note_flown(deps, today):
    """the day each airline last sold seats on each pair (for the travellers who wait)"""
    lf = S.economy.setdefault("LastFlown", {})
    for d in deps:
        for m in d["Markets"] + d["Conn"]:
            lf.setdefault(d["From"] + "|" + m["Dest"], {})[d["Owner"]] = today


def prune_last_flown(today):
    lf = S.economy.get("LastFlown", {})
    keep = int(cfg("Demand").get("WaitingDays", 7))
    for k in list(lf):
        lf[k] = {o: t for o, t in lf[k].items() if today - t < keep}
        if not lf[k]:
            del lf[k]


_transfers = {}     # during settlement: "owner|hub" -> passengers waiting to change planes
_conn_room = {}     # during settlement: "owner|hub|dest" -> onward seats [F,E,C] still free today
# build 54a (to-do 139): interline tickets under the weekly split, by seat blocks. In airline p's own process (weekly.work):
IL_SELF = None      # p
IL_BLOCK = None     # {"partner|hub|dest": [F, E, C]} seats per day the partner holds for p's passengers (None: day by day)
IL_HOLD = None      # {"hub|dest": [F, E, C]} seats per day p holds on its flights from hub to dest for its partners
IL_SOLD = []        # interline passengers p sold this period, booked on the partner's flights when the period ends
IL_HELD = []        # the seats p held, leg by leg


def with_connection_offers(d):
    """connecting tickets sold on departure d (an O-H leg), excluding destinations the same aircraft reaches"""
    if not A.change_planes_q() or d.get("NoSales"):
        d["Conn"] = []
        return d
    dests = {m["Dest"] for m in d["Markets"]}
    conn, seen = [], set()
    for x in A.airline_connections(d["Owner"]).get(A.through_key(d["From"], d["To"]), []):
        if x[0] not in dests and x[0] not in seen:
            seen.add(x[0])
            conn.append({"Dest": x[0], "Hub": d["To"], "Miles1": x[1], "Miles2": x[2], "Extra": x[6], "Conn": True,
                         "Hours": x[4], "Nonstop": x[5], "Path": [d["From"], d["To"], x[0]],
                         "Legs": 1, "Prices": A.connection_price(d["Owner"], d["From"], x[0])})
    # build 54 (to-do 128): interline tickets, changing to another airline at a shared port (Regional games)
    for x in A.airline_interline(d["Owner"]).get(A.through_key(d["From"], d["To"]), []):
        if x[0] not in dests and (x[0], x[6]) not in seen:
            seen.add((x[0], x[6]))
            conn.append({"Dest": x[0], "Hub": d["To"], "Miles1": x[1], "Miles2": x[2], "Extra": x[7], "Conn": True,
                         "Hours": x[4], "Nonstop": x[5], "Partner": x[6], "Path": [d["From"], d["To"], x[0]],
                         "Legs": 1, "Prices": A.connection_price(d["Owner"], d["From"], x[0])})
    d["Conn"] = conn
    return d


def conn_room(owner, h, dd):
    key = owner + "|" + h + "|" + dd
    if key not in _conn_room and IL_BLOCK is not None and owner != IL_SELF:
        # build 54a: under the weekly split an interline ticket sells only into the partner's block, a day at a time
        _conn_room[key] = list(IL_BLOCK.get(key, [0.0, 0.0, 0.0]))
    if key not in _conn_room:
        cap = PR.own_pair_capacity(owner, h, dd)
        waiting = [0.0, 0.0, 0.0]
        for x in _transfers.get(owner + "|" + h, []):
            if x["Dest"] == dd:
                for c in range(3):
                    waiting[c] += x["Load"][c]
        _conn_room[key] = [max(0.0, cap[c] / 30.4 - waiting[c]) for c in range(3)]
    return _conn_room[key]


def hold_block_seats(lst, rem, new_onboard, mi):
    """build 54a (to-do 139): on its departures from a shared port the airline holds its partners' seat blocks: each
    departure that sells the hub-destination pair holds the day's block in proportion to its seats, as far as seats
    are free once the airline's own connecting passengers have boarded; on a trip of several legs the held seats ride
    on to the destination (an on-board group with "Hold")"""
    for k, d in enumerate(lst):
        for m in d["Markets"]:
            key = d["From"] + "|" + m["Dest"]
            blk = IL_HOLD.get(key)
            if blk is None or sum(rem[k]) <= 1e-9:
                continue
            day = [x / 30.4 for x in PR.own_pair_capacity(d["Owner"], d["From"], m["Dest"])]
            h = [min(rem[k][c], blk[c] * d["Seats"][c] / day[c]) if day[c] > 0 else 0.0 for c in range(3)]
            if sum(h) <= 1e-9:
                continue
            rem[k] = [rem[k][c] - h[c] for c in range(3)]
            link = d["Owner"] + "|" + key
            tot = sum(m["LegMiles"]) if m["Legs"] > 1 else 1.0
            IL_HELD.append({"Link": link, "Route": d["Route"], "Aircraft": d["Aircraft"], "From": d["From"], "To": d["To"],
                            "Month": mi, "Seats": h, "Share": m["LegMiles"][0] / tot if m["Legs"] > 1 else 1.0, "First": True})
            if m["Legs"] > 1:
                new_onboard[k].append({"Dest": m["Dest"], "Load": h, "Rev": [[0.0, 0.0, 0.0]] * (m["Legs"] - 1),
                                       "Orig": d["From"], "Booked": [0.0, 0.0, 0.0], "Hold": link,
                                       "Shares": [lm / tot for lm in m["LegMiles"][1:]]})


def rebook_turned_away(ym, mi, sens):
    """to-do 274 (Richard, 13 Nov 2026): after a day's rounds, the travellers turned away on a pair (no seat at a fare they
    would pay on the departure their round offered them) are offered the free seats of the day's nonstop departures on
    the pair, by fare as in any choice (each departure one offer). Those who fly are booked on that departure: fare less
    handling to the airline, and in the statistics and the demand report (as passengers from full flights). The rest
    are lost, as before."""
    vc = D.variable_costs(ym[0])
    extra = {}      # id(departure) -> [departure, loads, revenue, {(dest, market id): [market, [F, E, C]]}]
    for (key, c), left in sorted(_spill.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        offers = [o for o in _nonstop.get(key, []) if o[3][c] > 1e-9]
        if left <= 1e-9 or not offers:
            continue
        pref = DM.market_params(key[0], key[1], ym)["Pref"][c]
        groups = [[float(o[1][c]), o[3][c], 1.0] for o in offers]
        got = DM.share_travellers(left, pref, sens, groups)
        for o, x in zip(offers, got):
            if x <= 1e-9:
                continue
            o[3][c] -= x
            d = o[0]
            ex = extra.setdefault(id(d), [d, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], {}])
            ex[1][c] += x
            ex[2][c] += x * float(o[1][c])
            mk = ex[3].setdefault(key[1], [o[2], [0.0, 0.0, 0.0]])
            mk[1][c] += x
    for d, loads, rev, mk in extra.values():
        rev_vec = [round(x, 2) for x in rev]
        handling = round(sum(loads[c] * vc[c] for c in range(3)), 2)
        add_cash(d["Owner"], sum(rev_vec) - handling)
        add_stat(mi, d["Owner"], d["Route"], d["Aircraft"], d["From"], d["To"],
                 [0.0, 0.0, 0.0, 0.0] + loads + rev_vec + [handling, 0.0, 0.0] + [0.0, 0.0, handling] + [0.0, 0.0])
        for dest, (m, x) in mk.items():
            for c in range(3):
                if x[c] > 0:
                    _add_demand(mi, d["Owner"], d["Route"], d["From"], dest, m, c, [0.0, x[c], 0.0, x[c], 0.0, 0.0])


# ---------- to-do 506 (Richard, 1 Dec 2026): a connecting ticket holds a seat on a particular onward flight, the same day ----------
# Richard 1 Dec 2026 21:28Z: "Real airlines avoid booking connections that are too tight"; 21:32Z: sell a connecting ticket only
# with a seat on a particular onward connecting flight, held at the sale; 23:07Z: same-day connections only. With Connections
# "HoldOnwardSeat" on, a connecting ticket O-H-D is offered on a departure O-H only if a later departure of the same day from H
# that sells D (the same airline, or the partner of an interline ticket) leaves at least MinConnectHours after it lands; it is
# sold only as far as such flights have seats free, and each passenger's seat is held on the earliest of them with room. The
# traveller's choice counts the actual wait at the hub (the earliest onward flight with a seat), not the average wait. There
# are no overnight connections and no missed ones. The seats of the day's departures are kept in a ledger (_hold): a
# departure not yet settled has its seats less those already promised (passengers riding on from earlier legs, held seats); a
# settled one has the seats it left free. A through ticket riding several legs is sold only as far as every leg it rides has
# a seat not promised. Off (games saved before build 103 have no such key): connections as before.
_hold = None
HOLD_DEBUG = None   # measurement only (a list collects ledger checks)
HOLD_STATS = {"held": 0.0, "late": 0.0, "after": 0.0, "lost": 0.0}     # measurement only: seats held, by kind, and none found


def hold_on_q():
    return bool(A.connections_cfg().get("HoldOnwardSeat")) and IL_BLOCK is None


def _hold_setup(srt, rounds):
    """the day's seat ledger, and each connecting offer's onward flights (dropped when there is none)"""
    global _hold
    cc = A.connections_cfg()
    n = len(srt)
    chain, by_from = {}, {}
    for j, d in enumerate(srt):
        chain.setdefault(d["Aircraft"], []).append(j)
        if not d.get("NoSales"):
            by_from.setdefault(d["Owner"] + "|" + d["From"], []).append(j)
    pos = {}
    for lst in chain.values():
        for i, j in enumerate(lst):
            pos[j] = i
    used = [[0.0, 0.0, 0.0] for _ in range(n)]
    # passengers already on board who ride on into today's departures
    for aid, lst in chain.items():
        riders = S.aircraft[aid].get("Onboard", []) if aid in S.aircraft else []
        for j in lst:
            d = srt[j]
            riders = [x for x in riders if x["Dest"] != d["From"] and x["Dest"] in d["Ahead"] and x["Rev"] != []]
            for x in riders:
                for c in range(3):
                    used[j][c] += x["Load"][c]
            riders = [dict(x, Rev=x["Rev"][1:]) for x in riders]
    _hold = {"deps": srt, "round": rounds, "chain": chain, "pos": pos, "used": used, "settled": [False] * n,
             "left": [None] * n, "holds": [[] for _ in range(n)], "cur": 0, "kmap": {}, "rem": None}
    for d in srt:
        if not d["Conn"]:
            continue
        arr = d["Time"] + d["Hours"] / 24.0
        keep = []
        for m in d["Conn"]:
            own = m.get("Partner") or d["Owner"]
            m1 = PR.distance(d["From"], m["Hub"])
            cand = []
            for j in by_from.get(own + "|" + m["Hub"], []):
                o = srt[j]
                if o["Time"] < arr + cc["MinConnectHours"] / 24.0 - 1e-9:
                    continue
                m2 = next((x for x in o["Markets"] if x["Dest"] == m["Dest"]), None)
                if m2 is None or not A.onward_ok(d["From"], m["Dest"], m1, m2["Path"], sum(m2["LegMiles"])):
                    continue
                cand.append((j, m2, (o["Time"] - arr) * 24.0))
            if cand:
                cand.sort(key=lambda t: (srt[t[0]]["Time"], t[0]))
                m["Onward"] = cand
                keep.append(m)
        d["Conn"] = keep


def _legs(j, m2):
    """the departures (ledger indexes) a passenger boarding departure j for market m2 rides: j and the aircraft's next ones"""
    if m2["Legs"] == 1:
        return [j]
    lst = _hold["chain"][_hold["deps"][j]["Aircraft"]]
    i = _hold["pos"][j]
    return lst[i:i + m2["Legs"]]


def _free(j, c):
    """seats of class c on departure j not yet sold or promised"""
    h = _hold
    if h["settled"][j]:
        return max(0.0, h["left"][j][c])
    k = h["kmap"].get(j)
    if k is not None:
        return max(0.0, h["rem"][k][c])
    return max(0.0, float(h["deps"][j]["Seats"][c]) - h["used"][j][c])


def _cand_free(j, m2, c):
    h = _hold
    if h["settled"][j] and m2["Legs"] > 1:
        return 0.0          # a flight already flown takes held passengers only to its next stop
    return min(_free(l, c) for l in _legs(j, m2))


def hold_room(m, c):
    """onward seats of class c a connecting offer can still hold"""
    return sum(_cand_free(j, m2, c) for j, m2, _w in m["Onward"])


def hold_extra(m, c):
    """the extra hours over a nonstop with the actual wait at the hub (the earliest onward flight with a seat)"""
    turn = cfg("Aircraft", "TurnaroundHours")
    for j, m2, w in m["Onward"]:
        if _cand_free(j, m2, c) > 1e-9:
            return max(0.0, m["Hours"] - turn + w - m["Nonstop"])
    return m["Extra"]


def through_room(k, m, c):
    """from to-do 506: a through ticket riding several legs is sold only as far as every later leg has a seat not promised"""
    j = _hold["kmap_inv"][k]
    return min([_free(l, c) for l in _legs(j, m)[1:]] + [float("inf")])


def _promise(legs, load, sign=1.0, why=""):
    for l in legs:
        if not _hold["settled"][l] and _hold["kmap"].get(l) is None:
            for c in range(3):
                _hold["used"][l][c] += sign * load[c]
                if HOLD_DEBUG is not None and _hold["used"][l][c] > float(_hold["deps"][l]["Seats"][c]) + 1e-6 and load[c] > 0:
                    HOLD_DEBUG.append(("PROM", why, c, round(_hold["used"][l][c] - float(_hold["deps"][l]["Seats"][c]), 3)))


def hold_place(m, c, amount, alloc):
    """hold seats of class c for `amount` connecting passengers sold on offer m: the earliest onward flights with room first.
    Adds the placements to alloc {ledger index: [onward market, [F, E, C]]} and returns the amount no flight could take"""
    h = _hold
    left = amount
    for j, m2, _w in m["Onward"]:
        if left <= 1e-9:
            break
        take = min(left, _cand_free(j, m2, c))
        if take <= 1e-9:
            continue
        left -= take
        v = [take if cl == c else 0.0 for cl in range(3)]
        legs = _legs(j, m2)
        if h["settled"][j]:
            h["left"][j][c] -= take
            HOLD_STATS["after"] += take
        elif h["kmap"].get(j) is not None:
            h["rem"][h["kmap"][j]][c] -= take
            _promise(legs[1:], v, why="late")
            HOLD_STATS["late"] += take
        else:
            _promise(legs, v, why="held")
            HOLD_STATS["held"] += take
        a = alloc.setdefault(j, [m2, [0.0, 0.0, 0.0]])
        a[1][c] += take
    if left > 1e-9 and m["Onward"]:
        # only a rounding difference is left here (the sale was limited to the seats free onward): it rides the first flight
        j, m2, _w = m["Onward"][0]
        a = alloc.setdefault(j, [m2, [0.0, 0.0, 0.0]])
        a[1][c] += left
        if h["settled"][j]:
            h["left"][j][c] -= left
        elif h["kmap"].get(j) is not None:
            h["rem"][h["kmap"][j]][c] -= left
        else:
            _promise(_legs(j, m2), [left if cl == c else 0.0 for cl in range(3)], why="over")
        HOLD_STATS["lost"] += left
        left = 0.0
    return max(0.0, left)


def settle_departures(deps, date):
    global _transfers, _conn_room, _wait, _spill, _nonstop, _hold
    if not deps:
        return
    with PR.frozen_index():
        ym = date[:2]
        mi = month_index(date)
        today = days_from_civil(date)
        dim = days_in_month(date[0], date[1])
        sens = cfg("Demand", "PriceSensitivity")
        srt = [with_connection_offers(d) for d in sorted(deps, key=lambda d: d["Time"])]
        rounds, seen = [], {}
        for d in srt:
            seen[d["Aircraft"]] = seen.get(d["Aircraft"], 0) + 1
            rounds.append(seen[d["Aircraft"]])
        _hold = None
        if hold_on_q() and A.change_planes_q():
            _hold_setup(srt, rounds)
        counts = {}
        for d in srt:
            for m in d["Markets"] + d["Conn"]:
                key = (d["From"], m["Dest"])
                counts[key] = counts.get(key, 0) + 1
        # passengers who could not make their connection in time are lost, and the fare of their first flight is refunded
        tracking = T.active()
        if tracking:
            T.day_start(srt, counts, ym, today)
        _transfers = {k: list(v) for k, v in S.economy.get("Transfers", {}).items()}
        for lst in _transfers.values():
            for x in lst:
                if x["Expires"] < today:
                    refund_missed_connection(x, mi)
                    if tracking:
                        T.missed(x)
        _transfers = {k: [x for x in v if x["Expires"] >= today] for k, v in _transfers.items()}
        _transfers = {k: v for k, v in _transfers.items() if v}
        _conn_room = {}
        _wait = {key: wait_factor(key, today, srt) for key in counts}
        _spill, _nonstop = {}, {}
        for r in range(1, max(rounds) + 1):
            if _hold is not None:
                _hold["cur"] = r
                _hold["idx"] = [j for j, rr in enumerate(rounds) if rr == r]
            settle_round([d for d, rr in zip(srt, rounds) if rr == r], counts, ym, mi, dim, sens)
        if rebooking_on_q():
            rebook_turned_away(ym, mi, sens)
        _spill, _nonstop = {}, {}
        note_flown(srt, today)
        if tracking:
            T.day_end(today)
        S.economy["Transfers"] = {k: v for k, v in _transfers.items() if v}
        _transfers = {}
        _conn_room = {}
        _wait = {}
        _hold = None


DEMAND_MONTHS_KEPT = 13   # the demand report keeps this month and the 12 before (enough for "Last 12 months")


def demand_key(owner, route, frm, dest, m):
    """owner|route|from|dest|kind: kind "" for the leg's own pair, "T" for a through trip (stays on board),
    "C:HUB" for a connecting trip changing planes at HUB"""
    kind = ("C:" + m["Hub"]) if m.get("Conn") is True else ("T" if m["Legs"] > 1 else "")
    return "|".join([owner, route, frm, dest, kind])


def _add_demand(mi, owner, route, frm, dest, m, c, vals):
    """adds one class's [wanted, flew, no seat, from full, other airline, stayed home] to the month's demand
    table S.economy["Demand"][month][key], a list of 18 numbers: entry 3*i + c is figure i for class c"""
    month = S.economy.setdefault("Demand", {}).setdefault(str(mi), {})
    k = demand_key(owner, route, frm, dest, m)
    row = month.get(k)
    if row is None:
        row = month[k] = [0.0] * 18
    # build 39 (38.14): to the hundredth, as the stats; flew is worked out from the rounded figures, so that wanted - no
    # seat + from full flights = flew stays exact on every row
    vals = [round(v, 2) for v in vals]
    vals[1] = round(vals[0] - vals[2] + vals[3], 2)
    for i, v in enumerate(vals):
        row[3 * i + c] = round(row[3 * i + c] + v, 2)


def prune_demand(mi):
    d = S.economy.get("Demand", {})
    for m in [m for m in d if int(m) <= mi - DEMAND_MONTHS_KEPT]:
        del d[m]


def refund_missed_connection(x, mi):
    rf = [round(v, 2) for v in x.get("Rev1", [0.0, 0.0, 0.0])]
    if sum(rf) > 0:
        add_cash(x["Owner"], -sum(rf))
        add_stat(mi, x["Owner"], x["Route"], x["Aircraft"], x["From"], x["Hub"],
                 [0.0] * 7 + [-v for v in rf] + [0.0] * 6)


def _vadd(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def _vscale(v, s):
    return [v[0] * s, v[1] * s, v[2] * s]


def _offer_groups(es, owners, prices, pref, c, tcost, key):
    """the offers of a market grouped by airline and perceived price, with each group's frequency weight"""
    # passengers compare perceived prices: the fare plus a cost for each hour the trip takes beyond a nonstop
    ne = len(es)
    perc = [prices[e][c] + tcost * pref[c] * es[e][1].get("Extra", 0.0) for e in range(ne)]
    gkeys, members = [], []
    for e in range(ne):
        gk = (owners[e], perc[e])
        if gk in gkeys:
            members[gkeys.index(gk)].append(e)
        else:
            gkeys.append(gk)
            members.append([e])
    # flight frequency: each airline's groups share its weight F^FrequencyExponent (F = its departures a
    # month on this pair, demand.frequency_weight) in proportion to their departures in this round
    gw = []
    for g, gk in enumerate(gkeys):
        own = gk[0]
        n_own = owners.count(own)
        big_f = max(1.0, PR.market_frequency(own, key[0], key[1]))
        gw.append(DM.frequency_weight(len(members[g]) * big_f / n_own, big_f))
    return gkeys, members, gw


def _hold_entry(d, m, take, frac, rev_vec, s1, arr, cc, tags, m2):
    """to-do 506: the passengers of one connecting sale held on one onward flight"""
    return T.with_tags({"Dest": m["Dest"], "Load": list(take), "Rev2": [rev_vec[c] * (1 - s1) * frac[c] for c in range(3)],
                        "Rev1": [rev_vec[c] * s1 * frac[c] for c in range(3)], "Owner": d["Owner"], "Route": d["Route"],
                        "Aircraft": d["Aircraft"], "From": d["From"], "Hub": m["Hub"],
                        "Ready": arr + cc["MinConnectHours"] / 24.0, "Expires": arr + cc["MaxConnectHours"] / 24.0, "M2": m2,
                        **({"Partner": m["Partner"]} if m.get("Partner") else {})}, tags)


def _board_held(k, d, x, take, board_rev, new_onboard, xfer, tid, tracking):
    """to-do 506: held passengers board onward departure d (the k-th of its round): the rest of their fare is booked as with
    any connection; on a trip of several legs they stay on board"""
    frac = [take[c] / x["Load"][c] if x["Load"][c] > 1e-12 else 0.0 for c in range(3)]
    rv = [x["Rev2"][c] * frac[c] for c in range(3)]
    mk = x["M2"]
    xfer[k] = _vadd(xfer[k], take)
    went = T.transfer_board(d, tid, x, take)[0] if tracking else []
    if mk["Legs"] == 1:
        board_rev[k] = _vadd(board_rev[k], rv)
    else:
        tot = sum(mk["LegMiles"])
        rev_legs = [_vscale(rv, lm / tot) for lm in mk["LegMiles"]]
        board_rev[k] = _vadd(board_rev[k], rev_legs[0])
        r1 = x["Rev1"]
        new_onboard[k].append(T.with_tags({"Dest": x["Dest"], "Load": list(take), "Rev": rev_legs[1:], "Orig": x["From"],
                                           "Booked": [r1[c] * frac[c] + rev_legs[0][c] for c in range(3)]}, went))


def _book_after(j, x, mi, tracking):
    """to-do 506: held passengers put on a departure of today already settled (a later flight of an aircraft whose earlier
    flights came first): booked on it now, as a same-day rebooking is (rebook_turned_away)"""
    d = _hold["deps"][j]
    take = x["Load"]
    rev = [round(v, 2) for v in x["Rev2"]]
    add_cash(d["Owner"], sum(rev))
    add_stat(mi, d["Owner"], d["Route"], d["Aircraft"], d["From"], d["To"],
             [0.0, 0.0, 0.0, 0.0] + list(take) + rev + [0.0] * 6 + [take[0] + take[1], take[2], 0.0, 0.0])
    if tracking:
        T.transfer_board(d, None, x, take)


def settle_round(lst, counts, ym, mi, dim, sens):
    n = len(lst)
    _rebook = rebooking_on_q()
    yr = ym[0]
    cc = A.connections_cfg()
    tcost = cc["TimeCostPerHour"]
    vc = D.variable_costs(yr)
    cap_factor = D.fare_cap_factor(yr)
    cont = [[0.0, 0.0, 0.0] for _ in range(n)]
    cont_rev = [[0.0, 0.0, 0.0] for _ in range(n)]
    keep = [[] for _ in range(n)]
    board_load = [[0.0, 0.0, 0.0] for _ in range(n)]
    board_rev = [[0.0, 0.0, 0.0] for _ in range(n)]
    new_onboard = [[] for _ in range(n)]
    xfer = [[0.0, 0.0, 0.0] for _ in range(n)]
    held = [[0.0, 0.0, 0.0] for _ in range(n)]
    # optional tracers (tracking.py): flight traces of chosen aircraft and sample travellers
    tracking = T.active()
    tid = [T.start_trace(d) for d in lst] if tracking else [None] * n
    # passengers already on board who stay on for this leg
    for k, d in enumerate(lst):
        onb = S.aircraft[d["Aircraft"]].get("Onboard", []) if d["Aircraft"] in S.aircraft else []
        onb = [x for x in onb if x["Dest"] != d["From"]]                    # arrived: they left the aircraft here
        stay = [x for x in onb if x["Dest"] in d["Ahead"] and x["Rev"] != []]
        gone = [x for x in onb if not (x["Dest"] in d["Ahead"] and x["Rev"] != [])]   # route changed under them
        for x in stay:
            if x.get("Hold"):
                # build 54a: seats held on to the end of a partner's block (no passengers in them until the week is booked)
                held[k] = _vadd(held[k], x["Load"])
                if IL_HOLD is not None:
                    sh = x["Shares"][len(x["Shares"]) - len(x["Rev"])]
                    IL_HELD.append({"Link": x["Hold"], "Route": d["Route"], "Aircraft": d["Aircraft"], "From": d["From"],
                                    "To": d["To"], "Month": mi, "Seats": list(x["Load"]), "Share": sh, "First": False})
            else:
                cont[k] = _vadd(cont[k], x["Load"])
        # this leg's share of the through fares; passengers who had to leave (their route changed under them) get
        # their whole fare back (build 28): what was booked is refunded, the rest is never booked
        cr = [0.0, 0.0, 0.0]
        for x in stay:
            cr = _vadd(cr, x["Rev"][0])
        for x in gone:
            cr = _vadd(cr, _vscale(x.get("Booked") or [0.0, 0.0, 0.0], -1.0))
        cont_rev[k] = cr
        keep[k] = [dict(x, Rev=x["Rev"][1:], Booked=_vadd(x.get("Booked") or [0.0, 0.0, 0.0], x["Rev"][0])) for x in stay]
        if tracking:
            T.onboard(d, tid[k], stay, gone)
            keep[k] = [T.with_tags(x, [tid[k]] if tid[k] else []) for x in keep[k]]
    rem = [[max(0.0, float(d["Seats"][c]) - cont[k][c] - held[k][c]) for c in range(3)] for k, d in enumerate(lst)]
    hold = _hold is not None
    late = {}
    if hold:
        # to-do 506: the seats held on these departures are taken first by the passengers they were held for
        _hold["rem"], _hold["kmap_inv"] = rem, _hold["idx"]
        _hold["kmap"] = {j: k for k, j in enumerate(_hold["idx"])}
        for k, d in enumerate(lst):
            if HOLD_DEBUG is not None:
                jj = _hold["idx"][k]
                hv = [sum(x["Load"][c] for x in _hold["holds"][jj]) for c in range(3)]
                for c in range(3):
                    gap = cont[k][c] + held[k][c] - (_hold["used"][jj][c] - hv[c])
                    if abs(gap) > 1e-6:
                        HOLD_DEBUG.append((d["Aircraft"], d["From"], d["To"], c, round(gap, 3), _hold["pos"][jj], round(d["Time"], 3)))
            for x in _hold["holds"][_hold["idx"][k]]:
                # every held passenger boards (the ledger kept their seats; any excess is a rounding difference)
                take = list(x["Load"])
                HOLD_STATS["board"] = HOLD_STATS.get("board", 0.0) + sum(max(0.0, take[c] - rem[k][c]) for c in range(3))
                rem[k] = [max(0.0, rem[k][c] - take[c]) for c in range(3)]
                _hold["rem"][k] = rem[k]
                _board_held(k, d, x, take, board_rev, new_onboard, xfer, tid[k], tracking)
    # passengers waiting here to change planes board first
    for k, d in enumerate(lst):
        tkey = d["Owner"] + "|" + d["From"]
        pool = _transfers.get(tkey, [])
        if pool:
            by_dest = {}
            for m in d["Markets"]:
                by_dest.setdefault(m["Dest"], m)
            new_pool = []
            for x in sorted(pool, key=lambda x: x["Expires"]):
                # to-do 424 (Richard 19 Nov 2026): never an onward flight that passes through the traveller's own airport
                # again, nor one that makes the trip longer than MaxCircuity allows
                if (x["Dest"] in by_dest and x["Ready"] <= d["Time"] <= x["Expires"] and sum(rem[k]) > 1e-9
                        and A.onward_ok(x["From"], x["Dest"], PR.distance(x["From"], x["Hub"]), by_dest[x["Dest"]]["Path"],
                                        sum(by_dest[x["Dest"]]["LegMiles"]))):
                    take = [min(x["Load"][c], rem[k][c]) for c in range(3)]
                    rem[k] = [rem[k][c] - take[c] for c in range(3)]
                    xfer[k] = _vadd(xfer[k], take)
                    frac = [take[c] / x["Load"][c] if x["Load"][c] > 1e-12 else 0.0 for c in range(3)]
                    rv = [x["Rev2"][c] * frac[c] for c in range(3)]
                    mk = by_dest[x["Dest"]]
                    went, left = T.transfer_board(d, tid[k], x, take) if tracking else ([], [])
                    if mk["Legs"] == 1:
                        board_rev[k] = _vadd(board_rev[k], rv)
                    else:
                        tot = sum(mk["LegMiles"])
                        rev_legs = [_vscale(rv, lm / tot) for lm in mk["LegMiles"]]
                        board_rev[k] = _vadd(board_rev[k], rev_legs[0])
                        r1 = x.get("Rev1", [0.0, 0.0, 0.0])
                        new_onboard[k].append(T.with_tags({"Dest": x["Dest"], "Load": take, "Rev": rev_legs[1:], "Orig": x["From"],
                                                           "Booked": [r1[c] * frac[c] + rev_legs[0][c] for c in range(3)]}, went))
                        if hold:
                            _promise(_legs(_hold["idx"][k], mk)[1:], take, why="pool")     # to-do 506: a seat on each later leg
                    r1 = x.get("Rev1", [0.0, 0.0, 0.0])
                    if tracking:
                        x = dict(x, Tags=left)
                    x = dict(x, Load=[x["Load"][c] - take[c] for c in range(3)],
                             Rev2=[x["Rev2"][c] - rv[c] for c in range(3)],
                             Rev1=[r1[c] * (1 - frac[c]) for c in range(3)])
                if sum(x["Load"]) > 1e-6:
                    new_pool.append(x)
            _transfers[tkey] = new_pool
    if IL_HOLD:
        hold_block_seats(lst, rem, new_onboard, mi)
    # offers: (departure, origin, destination, market); connecting tickets carry "Conn": True
    by_market = {}
    for k, d in enumerate(lst):
        for m in d["Markets"] + d["Conn"]:
            by_market.setdefault((d["From"], m["Dest"]), []).append((k, m))
    mkeys = sorted(by_market.keys(), key=lambda key: -DM.market_params(key[0], key[1], ym)["Pref"][1])
    # How seats are shared among trips (build 28, Richard's choice of 12 Oct 2026; review it at every new batch):
    # until deregulation (Connections "SeatValuesFromYear", 1978) first come, first served: local, through and
    # connecting buyers share a departure's seats in proportion to how many of them want those seats, whatever the
    # trip. Pass 1 works out what every offer would sell if it had the departure's free seats (and, for a connecting
    # ticket, the onward seats at the hub) to itself; pass 2 gives each offer a share of the seats in proportion to
    # that, and the passengers choose. From deregulation on, airlines manage their seats with seat values (below).
    seat_values = yr >= cc.get("SeatValuesFromYear", 1978)
    setup = {}
    oa_offer = {}

    def with_oa(key, c, share, groups):
        """build 60: the groups and Other Airlines' group (the round's part of its month's seats), if it sells here"""
        x = oa_offer.get(key)
        if x is None or not groups or x[2][c] <= 1e-9:
            return groups, False
        return groups + [[x[1][c], x[2][c] * share / dim, OAM.weight(x[3])]], True
    for key in mkeys:
        es = by_market[key]
        mp = DM.market_params(key[0], key[1], ym)
        pref = mp["Pref"]
        # regulated fares: nothing above the cap is charged
        if cap_factor < math.inf:
            prices = [[min(float(m["Prices"][c]), cap_factor * pref[c]) for c in range(3)] for _, m in es]
        else:
            prices = [[float(m["Prices"][c]) for c in range(3)] for _, m in es]
        # build 59: the departures of the day also carry the travellers who waited for them (wait_factor)
        setup[key] = (es, mp, pref, len(es) / counts[key] * _wait.get(key, 1.0), prices, [lst[k]["Owner"] for k, _ in es])
        # build 60: Other Airlines, one more offer (under the weekly split it is in each airline's share already)
        if DEMAND_SCALE is None and OAM.on_q():
            x = OAM.offer(key[0], key[1], PR.pair_offers(key[0], key[1], other_airlines=False), ym)
            if x is not None:
                oa_offer[key] = x
    # build 39 (to-do 50): on an express route's departure, the trips of the most legs it sells (end to end on a line) come
    # first; the other trips share what they leave, first come, first served
    pri = {}
    for k, d in enumerate(lst):
        if d.get("Express"):
            most = max([m["Legs"] for m in d["Markets"]] + [0])
            if most > 1:
                pri[k] = {m["Dest"] for m in d["Markets"] if m["Legs"] == most}

    def first_q(k, m):
        return k in pri and m.get("Conn") is not True and m["Dest"] in pri[k]
    def onward_cap(k, m, c):
        # to-do 506: with held onward seats, the seats free on the onward flights of the same day
        return hold_room(m, c) if hold else conn_room(m.get("Partner") or lst[k]["Owner"], m["Hub"], m["Dest"])[c]

    def leg_cap(k, m, c):
        if hold and m["Legs"] > 1:
            return min(rem[k][c], through_room(k, m, c))
        return rem[k][c]

    def set_waits(es, c):
        # to-do 506: the traveller's choice counts the actual wait at the hub
        if hold:
            for _k, m in es:
                if m.get("Conn") is True:
                    m["Extra"] = hold_extra(m, c)
    want_pri = {}       # (departure, class) -> seats wanted on it in pass 1 by an express route's first trips
    want_seat = {}      # (departure, class) -> seats wanted on it in pass 1
    want_room = {}      # (owner|hub|dest, class) -> onward seats wanted at the hub in pass 1
    want = {}           # (key, offer, class) -> what the offer would sell with the seats to itself
    rem0 = [list(x) for x in rem]       # the free seats being shared
    room0 = {}                          # the onward seats being shared
    for key in ([] if seat_values else mkeys):
        es, mp, pref, share, prices, owners = setup[key]
        for c in range(3):
            cap0 = [min(rem[k][c], onward_cap(k, m, c)) if m.get("Conn") is True else leg_cap(k, m, c)
                    for k, m in es]
            set_waits(es, c)
            gkeys, members, gw = _offer_groups(es, owners, prices, pref, c, tcost, key)
            caps = [sum(cap0[e] for e in mem) for mem in members]
            live = [g for g in range(len(gkeys)) if caps[g] > 1e-9]
            grp, oa = with_oa(key, c, share, [[gkeys[g][1], caps[g], gw[g]] for g in live])
            gl = DM.share_travellers(share * _demand(mp, key, c) / dim, pref[c], sens, grp)
            if oa:
                gl = gl[:-1]
            for i, g in enumerate(live):
                for e in members[g]:
                    x = gl[i] * cap0[e] / caps[g]
                    k, m = es[e]
                    want[(key, e, c)] = x
                    want_seat[(k, c)] = want_seat.get((k, c), 0.0) + x
                    if first_q(k, m):
                        want_pri[(k, c)] = want_pri.get((k, c), 0.0) + x
                    if m.get("Conn") is True:
                        rk = (m.get("Partner") or lst[k]["Owner"]) + "|" + m["Hub"] + "|" + m["Dest"]
                        want_room[(rk, c)] = want_room.get((rk, c), 0.0) + x
                        room0.setdefault(rk, [onward_cap(k, m, cl) for cl in range(3)])

    def fair_share(free, total, mine):
        """an offer's part of seats that several offers want: in proportion when they want more than there is,
        otherwise what is left after the others have what they want"""
        if total <= 1e-12:
            return free
        return max(free * mine / total, free - total + mine)
    for key in mkeys:
        es, mp, pref, share, prices, owners = setup[key]
        ne = len(es)
        ld = [[0.0, 0.0, 0.0] for _ in range(ne)]
        picks = {}
        alloc, lostv = {}, {}      # to-do 506: per offer, its seats held onward and those not found
        for c in range(3):
            # seats each offer can sell: its share of what is left on the aircraft, and for connecting tickets also of
            # what is left onward
            entry_cap = []
            for e, (k, m) in enumerate(es):
                x = want.get((key, e, c), 0.0)
                if seat_values:
                    # from deregulation: markets one after another, longest first, and a ticket riding several legs is
                    # sold only if its fare less handling covers what its seats would earn from passengers flying
                    # single legs (pricing.path_bid_price, "seat values" or "bid prices")
                    if (m.get("Conn") is True or m["Legs"] > 1) and \
                            prices[e][c] - vc[c] < PR.path_bid_price(lst[k]["Owner"], m["Path"])[c] - 1e-9:
                        cap = 0.0
                    elif m.get("Conn") is True:
                        cap = min(rem[k][c], onward_cap(k, m, c))
                    else:
                        cap = leg_cap(k, m, c)
                elif first_q(k, m):
                    cap = leg_cap(k, m, c)
                elif (k, c) in want_pri:
                    wp = min(rem0[k][c], want_pri[(k, c)])
                    cap = min(leg_cap(k, m, c), fair_share(rem0[k][c] - wp, want_seat.get((k, c), 0.0) - want_pri[(k, c)], x))
                    if m.get("Conn") is True:
                        rk = (m.get("Partner") or lst[k]["Owner"]) + "|" + m["Hub"] + "|" + m["Dest"]
                        free = onward_cap(k, m, c)
                        cap = min(cap, free, fair_share(room0.get(rk, [free] * 3)[c], want_room.get((rk, c), 0.0), x))
                else:
                    cap = min(leg_cap(k, m, c), fair_share(rem0[k][c], want_seat.get((k, c), 0.0), x))
                    if m.get("Conn") is True:
                        rk = (m.get("Partner") or lst[k]["Owner"]) + "|" + m["Hub"] + "|" + m["Dest"]
                        free = onward_cap(k, m, c)
                        cap = min(cap, free, fair_share(room0.get(rk, [free] * 3)[c], want_room.get((rk, c), 0.0), x))
                entry_cap.append(max(0.0, cap))
            if hold:
                # to-do 506: offers may count the same seats on a later flight (a through ticket's later legs, a connecting
                # ticket's onward flights): through tickets first, then connecting ones with the fewest onward flights, each
                # sells at most what the offers before it leave, onward the earliest flights first (as hold_place holds them)
                tr = [e for e, (_k, m) in enumerate(es) if m.get("Conn") is not True and m["Legs"] > 1 and entry_cap[e] > 1e-12]
                ce = sorted([e for e, (_k, m) in enumerate(es) if m.get("Conn") is True and entry_cap[e] > 1e-12],
                            key=lambda e: (len(es[e][1]["Onward"]), e))
                if len(tr) + len(ce) > 1:
                    resv = {}

                    def room_left(legs):
                        return min(max(0.0, _free(l, c) - resv.get(l, 0.0)) for l in legs)
                    for e in tr:
                        legs = _legs(_hold["idx"][es[e][0]], es[e][1])[1:]
                        if legs:
                            entry_cap[e] = min(entry_cap[e], room_left(legs))
                            for l in legs:
                                resv[l] = resv.get(l, 0.0) + entry_cap[e]
                    for e in ce:
                        need, got = entry_cap[e], 0.0
                        for j, m2, _w in es[e][1]["Onward"]:
                            if need - got <= 1e-12:
                                break
                            if _hold["settled"][j] and m2["Legs"] > 1:
                                continue
                            legs = _legs(j, m2)
                            t = min(need - got, room_left(legs))
                            for l in legs:
                                resv[l] = resv.get(l, 0.0) + t
                            got += t
                        entry_cap[e] = got
            set_waits(es, c)
            gkeys, members, gw = _offer_groups(es, owners, prices, pref, c, tcost, key)
            caps = [sum(entry_cap[e] for e in mem) for mem in members]
            # passengers choose only among offers with seats to sell: an offer that is full is not shown, as in a real
            # booking system (build 27)
            live = [g for g in range(len(gkeys)) if caps[g] > 1e-9]
            groups, oa = with_oa(key, c, share, [[gkeys[g][1], caps[g], gw[g]] for g in live])
            gl_live = DM.share_travellers(share * _demand(mp, key, c) / dim, pref[c], sens, groups)
            # demand report: what happened to this market's travellers, per entry (report only, no effect on the game)
            split_live = DM.demand_split(share * _demand(mp, key, c) / dim, pref[c], sens, groups, gl_live,
                                         [gkeys[g][0] for g in live] + ([OAM.OA] if oa else []),
                                         _whole_market(key, c, share * mp["A"][c] / dim))
            if groups and _rebook:
                # to-do 274: the travellers of this round who found no seat at a fare they would pay
                aa = share * _demand(mp, key, c) / dim
                q0 = aa * xexp(-min(float(g[0]) for g in groups) / pref[c])
                if q0 > 1e-12 and sum(gl_live) < q0 - 1e-9:
                    _spill[(key, c)] = _spill.get((key, c), 0.0) + aa * (1.0 - sum(gl_live) / q0)
            elif _rebook and share * _demand(mp, key, c) > 0:
                _spill[(key, c)] = _spill.get((key, c), 0.0) + share * _demand(mp, key, c) / dim
            if oa:
                OAM.record(mi, key[0], key[1], c, gl_live[-1])
                groups, gl_live, split_live = groups[:-1], gl_live[:-1], split_live[:-1]
            gl = [0.0] * len(gkeys)
            split = [[0.0] * 6 for _ in gkeys]
            for i, g in enumerate(live):
                gl[g] = gl_live[i]
                split[g] = split_live[i]
            for g in range(len(gkeys)):
                for e in members[g]:
                    frac = entry_cap[e] / caps[g] if caps[g] > 0 else 1.0 / len(members[g])
                    k, m = es[e]
                    _add_demand(mi, lst[k]["Owner"], lst[k]["Route"], key[0], key[1], m, c, [v * frac for v in split[g]])
            for g in range(len(gkeys)):
                cap_g = caps[g]
                if cap_g > 0:
                    for e in members[g]:
                        ld[e][c] = gl[g] * entry_cap[e] / cap_g
            if tracking:
                for e, ids in T.choose(key, c, es, lst, ld, prices, share * _demand(mp, key, c) / dim, share,
                                       sum(caps) - sum(gl)).items():
                    picks.setdefault(e, []).extend(ids)
            for e, (k, m) in enumerate(es):
                rem[k][c] = max(0.0, rem[k][c] - ld[e][c])
                if hold and m.get("Conn") is not True and m["Legs"] > 1 and ld[e][c] > 0:
                    # to-do 506: through passengers take a seat on every later leg they ride
                    _promise(_legs(_hold["idx"][k], m)[1:], [ld[e][c] if cl == c else 0.0 for cl in range(3)], why="through")
                if m.get("Conn") is True and ld[e][c] > 0 and not hold:
                    room = _conn_room[(m.get("Partner") or lst[k]["Owner"]) + "|" + m["Hub"] + "|" + m["Dest"]]
                    room[c] = max(0.0, room[c] - ld[e][c])
            if hold:
                # to-do 506: the seats are held at the sale (after the through tickets' seats), fewest onward flights first
                for e in sorted([e for e, (_k, m) in enumerate(es) if m.get("Conn") is True and ld[e][c] > 1e-12],
                                key=lambda e: (len(es[e][1]["Onward"]), e)):
                    lostv.setdefault(e, [0.0, 0.0, 0.0])[c] = hold_place(es[e][1], c, ld[e][c], alloc.setdefault(e, {}))
        for e, (k, m) in enumerate(es):
            rev_vec = [ld[e][c] * prices[e][c] for c in range(3)]
            board_load[k] = _vadd(board_load[k], ld[e])
            tags = []
            if tracking:
                tags = ([tid[k]] if tid[k] else []) + picks.get(e, [])
                T.add_row(tid[k], "Bought here", key[0], key[1], ld[e], prices[e], T._offer_text(lst[k], m))
            if m.get("Conn") is True:
                # first leg's share now; the rest when the passengers fly on from the hub
                s1 = m["Miles1"] / (m["Miles1"] + m["Miles2"])
                board_rev[k] = _vadd(board_rev[k], _vscale(rev_vec, s1))
                if sum(ld[e]) > 0:
                    d = lst[k]
                    arr = d["Time"] + d["Hours"] / 24.0
                    if IL_BLOCK is not None and m.get("Partner"):
                        # build 54a: under the weekly split they fly on in the partner's block, booked when the week ends
                        IL_SOLD.append({"Link": m["Partner"] + "|" + m["Hub"] + "|" + m["Dest"], "Load": list(ld[e]),
                                        "Rev2": _vscale(rev_vec, 1 - s1), "Rev1": _vscale(rev_vec, s1), "Owner": d["Owner"],
                                        "Route": d["Route"], "Aircraft": d["Aircraft"], "From": d["From"], "Hub": m["Hub"],
                                        "Month": mi})
                        continue
                    if hold:
                        # to-do 506: each passenger's seat is held on a particular onward flight of the same day
                        lost = lostv.get(e, [0.0, 0.0, 0.0])
                        for j, (m2, take) in sorted(alloc.get(e, {}).items()):
                            frac = [take[c] / ld[e][c] if ld[e][c] > 1e-12 else 0.0 for c in range(3)]
                            x = _hold_entry(d, m, take, frac, rev_vec, s1, arr, cc, tags, m2)
                            if _hold["settled"][j]:
                                _book_after(j, x, mi, tracking)
                            elif _hold["kmap"].get(j) is not None:
                                late.setdefault(_hold["kmap"][j], []).append(x)
                            else:
                                _hold["holds"][j].append(x)
                        if sum(lost) > 1e-9:
                            frac = [lost[c] / ld[e][c] if ld[e][c] > 1e-12 else 0.0 for c in range(3)]
                            refund_missed_connection(_hold_entry(d, m, lost, frac, rev_vec, s1, arr, cc, [], None), mi)
                        if tags:
                            T.waiting(tags, d, m, ld[e])
                        continue
                    # build 54: an interline passenger waits for the partner's flight (the first airline keeps "Owner")
                    tkey = (m.get("Partner") or d["Owner"]) + "|" + m["Hub"]
                    _transfers.setdefault(tkey, []).append(T.with_tags({
                        "Dest": m["Dest"], "Load": list(ld[e]), "Rev2": _vscale(rev_vec, 1 - s1), "Rev1": _vscale(rev_vec, s1),
                        "Owner": d["Owner"], "Route": d["Route"], "Aircraft": d["Aircraft"], "From": d["From"], "Hub": m["Hub"],
                        "Ready": arr + cc["MinConnectHours"] / 24.0, "Expires": arr + cc["MaxConnectHours"] / 24.0,
                        **({"Partner": m["Partner"]} if m.get("Partner") else {})}, tags))
                    if tags:
                        T.waiting(tags, d, m, ld[e])
            elif m["Legs"] == 1:
                board_rev[k] = _vadd(board_rev[k], rev_vec)
                if tags:
                    T.arrived(tags, lst[k], "%s-%s group" % key, ld[e])
            else:
                tot = sum(m["LegMiles"])
                rev_legs = [_vscale(rev_vec, lm / tot) for lm in m["LegMiles"]]
                board_rev[k] = _vadd(board_rev[k], rev_legs[0])
                if sum(ld[e]) > 0:
                    new_onboard[k].append(T.with_tags({"Dest": m["Dest"], "Load": list(ld[e]), "Rev": rev_legs[1:], "Orig": lst[k]["From"],
                                                       "Booked": list(rev_legs[0])}, tags))
    if _rebook:
        # to-do 274: the free seats each nonstop departure of this round has left, for travellers turned away later today
        for key in mkeys:
            es, prices = setup[key][0], setup[key][4]
            for e, (k, m) in enumerate(es):
                if m.get("Conn") is not True and m["Legs"] == 1 and m["Dest"] == lst[k]["To"] and not lst[k].get("NoSales"):
                    _nonstop.setdefault(key, []).append([lst[k], prices[e], m, rem[k] if hold else list(rem[k])])
    if hold:
        # to-do 506: passengers held today on departures of this round, their seats already taken off; then the round is settled
        for k, xs in late.items():
            for x in xs:
                _board_held(k, lst[k], x, x["Load"], board_rev, new_onboard, xfer, tid[k], tracking)
        for k in range(n):
            j = _hold["idx"][k]
            _hold["settled"][j] = True
            _hold["left"][j] = rem[k]
        _hold["kmap"] = {}
    act = S.economy["ActivityThisMonth"]
    for k, d in enumerate(lst):
        loads = [cont[k][c] + xfer[k][c] + board_load[k][c] for c in range(3)]
        # build 39 (38.14): money moves in whole cents, so cash and the statistics (kept to the cent) agree exactly
        rev_vec = [round(x, 2) for x in _vadd(cont_rev[k], board_rev[k])]
        # to-do 179: crew and maintenance of an aircraft of its age (Aircraft Aging)
        fly = round(d["Hours"] * D.hourly_cost(d["Type"], yr, D.aircraft_age_years(d["Aircraft"], S.clock["Date"])), 2)
        depc = round(D.departure_cost(d["Type"], yr), 2)
        handling = round(sum(board_load[k][c] * vc[c] for c in range(3)), 2)
        mail = 0.0 if d.get("NoSales") else round(D.mail_pay(d["Miles"], yr), 2)     # to-do 469
        cost = fly + depc + handling - mail
        if tracking:
            T.finish_trace(tid[k], loads, sum(rev_vec), cost)
        add_cash(d["Owner"], sum(rev_vec) - cost)
        # entries 17-18: passengers and cargo that changed planes onto this flight
        add_stat(mi, d["Owner"], d["Route"], d["Aircraft"], d["From"], d["To"],
                 [1.0] + [float(x) for x in d["Seats"]] + loads + rev_vec + [cost, d["Miles"], d["Hours"]]
                 + [fly, depc, handling] + [xfer[k][0] + xfer[k][1], xfer[k][2], 0.0, mail])
        if d["Aircraft"] in S.aircraft:
            S.aircraft[d["Aircraft"]]["Onboard"] = keep[k] + new_onboard[k]
        act[d["From"]] = act.get(d["From"], 0) + 1


# ---------- month and year turnover ----------
# build 61 (Richard, 7 Nov 2026): the wall-clock time the last month took to play, shown on the Reports and Map pages and
# logged each month; not saved with the game. Pauses count (the time runs from one 1st to the next); build 75k (to-do 413,
# Richard 17 Nov 2026): from the first clock button pressed on the 1st (month_clock_start), so the time the clock sat
# stopped on the 1st is not counted.
LAST_MONTH = {}
_OPENED = [None]        # the MonthOpenedAt this module set (a load sets another: then the month was played only in part)


def month_clock_start():
    """build 75k (to-do 413, Richard 17 Nov 2026: 31.4 s shown for a month that played in 4-5 s): a clock run that starts
    on the 1st starts the month's wall clock afresh, so the time the game sat stopped on the 1st is not counted. A month
    whose clock this module started (or a game loaded on the 1st) counts as played whole"""
    if current_date()[2] == 1:
        S.clock["MonthOpenedAt"] = time.time()
        _OPENED[0] = S.clock["MonthOpenedAt"]
        _ENGINE["opened"], _ENGINE["whole"] = time.time(), True


def _note_month_time(first):
    opened = S.clock.get("MonthOpenedAt")
    if first or not opened:
        return
    secs = time.time() - opened
    y, m = current_date()[:2]
    month = date_string([y - 1, 12] if m == 1 else [y, m - 1])
    LAST_MONTH.clear()
    LAST_MONTH.update({"Month": month, "Seconds": secs, "Whole": opened == _OPENED[0]})
    log_line("CLOCK", "month %s took %.1f s of wall-clock time to play%s" % (
        month, secs, "" if LAST_MONTH["Whole"] else " (from when the game was loaded)"))
    try:
        log_line("CLOCK", "month %s factors: %s" % (month, month_factors_text(current_month_index() - 1)))
    except Exception as e:          # the factors are for analysis only: never stop the game over them
        log_line("CLOCK", "month %s factors: not available (%s)" % (month, e))


def month_factors(mi):
    """build 62 (to-do 181, Richard): what drives the time a month takes to play, logged beside it each month so the
    effect of each can be analysed later (tools/month_factors.py): the work done, the world's size, the settings and
    the machine. Counts are of the month mi just played (work done) or as it ended (sizes)."""
    import os
    import platform
    from . import weekly as WK, tracking as TR, debugcheck as DBG, otherair as OA, policy as POL
    from .util import log_file
    ps = [p for p in player_ids() if active_player_q(p)]
    tot = {"Departures": 0, "Passengers": 0, "Connecting": 0}
    for p in ps:
        s = RP.month_totals(p, mi)
        for k in tot:
            tot[k] += s[k]
    acs = list(S.aircraft.values())
    orders = 0
    for p in ps:
        try:
            orders += sum(1 for o in POL.ORDERS if POL.mode(p, o["Key"]) != "off")
        except Exception:
            pass
    rss = 0
    try:
        with open("/proc/self/status") as fh:
            for ln in fh:
                if ln.startswith("VmRSS:"):
                    rss = int(ln.split()[1]) // 1024
    except OSError:
        pass
    try:
        log_mb = os.path.getsize(log_file()) / 1e6
    except OSError:
        log_mb = 0.0
    return {"departures": tot["Departures"], "passengers": tot["Passengers"], "connecting": tot["Connecting"],
            "aircraft": len(acs), "flying": sum(1 for a in acs if a.get("Status") == "Flying"),
            "routes": len(S.routes), "legs": sum(len(r.get("Airports", [])) for r in S.routes.values()),
            "airlines": len(ps), "rights": sum(len(A.held_airports(p)) for p in ps),
            "pairs": len({tuple(sorted(pr)) for r in S.routes.values() for pr in A.route_leg_pairs(r)}),
            "split": ("on/%d" % WK.processes()) if WK.on_q() else "off",
            "oa": round(OA.strength(), 2), "orders": orders, "tracing": "on" if TR.active() else "off",
            "debug": "on" if DBG.enabled() else "off",
            "python": "%s %s" % (platform.python_implementation(), platform.python_version()),
            "cpus": os.cpu_count() or 1, "rss_mb": rss, "log_mb": round(log_mb, 1)}


def month_factors_text(mi):
    return ", ".join("%s=%s" % kv for kv in month_factors(mi).items())


def month_time_text():
    """the line on the Reports and Map pages"""
    if not LAST_MONTH:
        return "Wall-clock time to play a month: shown from the next 1st."
    s = LAST_MONTH["Seconds"]
    t = "%d min %02d s" % (s // 60, s % 60) if s >= 60 else "%.1f s" % s
    return "%s took %s of wall-clock time to play%s." % (
        LAST_MONTH["Month"], t, "" if LAST_MONTH["Whole"] else " (from when the game was loaded)")


def month_start(first=False):
    date = current_date()
    mi = current_month_index()
    if not first:
        # build 62 (to-do 199): a game that ended and goes on had its last month recorded already by end_game
        if not any(h["Month"] == mi - 1 for h in S.history):
            record_history(mi - 1)
        if str(mi - 1) not in AN.ensure()["Months"]:
            AN.record(mi - 1)      # build 47 (to-do 110): the analysis record, when it is on
    PR.forget_empty_seats("month")       # to-do 457: empty seats for route estimates are worked out afresh each month
    S.economy["Activity"] = S.economy["ActivityThisMonth"]
    S.economy["ActivityThisMonth"] = {}
    prune_demand(mi)
    prune_last_flown(days_from_civil(date))
    T.prune()
    if not first:
        D.step_business_cycle()
    S.market_cache = {}
    gc.collect()                   # build 56: PyPy let a long game grow by tens of MB a week before it collected
    A.new_month_rights()
    _note_month_time(first)
    S.clock["MonthOpenedAt"] = time.time()
    _OPENED[0] = S.clock["MonthOpenedAt"]
    if not first:
        TX.month_end(mi - 1)       # build 53 (to-do 4): last month's income tax, owed at once
        # build 62 (to-do 194, Richard): the quarter's tax is paid, and the year's return settled, on the 15th (tax_day)
        A.deliver_orders(mi)       # aircraft delivered today pay this month's ownership cost too
        charge_fixed_costs(mi)
        A.note_idle_cash()         # build 74r (to-do 371): months of idle cash, for the cash box
        UM.expire(mi)              # build 89 (to-do 472): used aircraft offered too long are scrapped
        AU.check_stopped_airlines(mi)      # build 89 (to-do 473): an airline that has stopped is closed
    A.auto_timetables()                     # build 59: Departures per week "auto" (routes.py)
    A.run_scheduled_optimization(mi)        # spec 3-k (routes.py)
    if date[1] in MK.LAYOUT_MONTHS and not first:
        MK.auto_layout_studies()            # build 71b (to-do 243, Richard): cabin layout studies on 1 Jan and 1 Jul
    if date[1] == 1 and not first:
        log_message("ALL", "New year %d: prices of aircraft and landing rights adjusted for inflation (%s)." % (
            date[0], fmt_pct(D.price_level(date[0]) / D.price_level(date[0] - 1) - 1)))
        if D.fuel_history_q():          # build 79 (to-do 458): fuel follows its historical price; told each new year
            f0, f1 = D.fuel_price(date[0] - 1), D.fuel_price(date[0])
            if f0 and f1:
                log_message("ALL", "New year %d: fuel now costs %s per gallon, %s %s than last year; flying costs %s." % (
                    date[0], "%.0f cents" % (100 * f1) if f1 < 1 else "$%.2f" % f1,
                    fmt_pct(abs(f1 / f0 - 1)), "more" if f1 >= f0 else "less",
                    "rise with it" if f1 > f0 * 1.005 else ("fall with it" if f1 < f0 * 0.995 else "hold")))
        if D.labor_history_q():         # build 80 (to-do 460): crew and maintenance follow airline pay in history
            l0, l1 = D.labor_level(date[0] - 1), D.labor_level(date[0])
            pc = D.price_level(date[0]) / D.price_level(date[0] - 1) - 1
            log_message("ALL", "New year %d: airline pay is %s %s than last year, while prices %s %s; crew and "
                        "maintenance costs follow it." % (date[0], fmt_pct(abs(l1 / l0 - 1)), "higher" if l1 >= l0 else
                                                          "lower", "rose" if pc >= 0 else "fell", fmt_pct(abs(pc))))
    log_message("ALL", date_string(date[:2]) + ": landing rights may be bought (one airport per airline this month).")


def charge_fixed_costs(mi):
    f = cfg("Aircraft", "MonthlyFixedCostFraction")
    for a in list(S.aircraft.values()):
        if active_player_q(a["Owner"]):
            cost = round(f * D.aircraft_price(a["Type"]), 2)
            add_cash(a["Owner"], -cost)
            add_stat(mi, a["Owner"], "FIXED", a["Id"], "-", "-", [0.0] * 10 + [cost, 0.0, 0.0, 0.0, 0.0, 0.0])
            TX.depreciate(mi, a)


def net_worth_parts(p):
    """to-do 360 (naive-bot tests, 14 Nov 2026): net worth part by part, for the All airlines report: cash, what the
    airline's aircraft would sell for, (build 35) what its orders would be refunded if cancelled, its landing rights at the
    bank's bid (BankBidFraction of the price paid; the home base counts nothing) and (build 53) the income tax it owes"""
    return {"Cash": S.players[p]["Cash"],
            "Aircraft": sum(D.aircraft_sale_value(a["Id"]) for a in A.aircraft_of(p)),
            "Orders": sum(A.order_cancel_value(o) for o in A.orders_of(p)),
            "Rights": sum(SEAMS.bank().rights_share() * r.get("Price", 0.0) for r in A.rights_of(p)),
            "TaxOwed": TX.owed(p)}


def net_worth(p):
    """cash + aircraft at sale value + orders at refund value + landing rights at the bank's bid - income tax owed
    (net_worth_parts)"""
    x = net_worth_parts(p)
    return x["Cash"] - x["TaxOwed"] + x["Aircraft"] + x["Orders"] + x["Rights"]


def record_history(mi):
    rows = []
    for p in player_ids():
        s = RP.month_totals(p, mi)
        rows.append({"Month": mi, "Date": month_from_index(mi), "Player": p, "Cash": S.players[p]["Cash"],
                     "NetWorth": net_worth(p), "Fleet": len(A.aircraft_of(p)), "Routes": len(A.routes_of(p)),
                     "Airports": len(A.held_airports(p)), "Revenue": s["Revenue"], "Cost": s["Cost"],
                     "Profit": s["Revenue"] - s["Cost"], "LoadFactor": s["LoadFactor"]})
    S.history.extend(rows)
    OAM.close_month(mi)         # build 76 (to-do 445): Other Airlines' month, estimated, for the reports


def set_end_year(y):
    """build 62 (to-do 199, Richard): the game in progress ends on 31 December of year y instead; any year whose end is
    still to come. A game already over is played on: the GAME OVER is lifted, and the final ranking comes again at the new
    end. Gives the status text."""
    try:
        y = int(str(y).strip())
    except ValueError:
        return "Rejected: give the last year as a number, such as 1975"
    today = current_date()
    if y < today[0]:
        return "Rejected: %d is already past; give %d or later" % (y, today[0])
    if days_from_civil([y, 12, 31]) < days_from_civil(today):
        return "Rejected: the game is already past the end of %d; give %d or later" % (y, today[0] + 1)
    old = S.config["EndDate"][0]
    was_over = game_over_q()
    S.config["EndDate"] = [y, 12, 31]
    if was_over:
        S.clock.pop("GameOver", None)
        if today[2] == 1:
            # the game ended at midnight on 31 December, so the new month was never begun: begin it now
            month_start(False)
        log_message("ALL", "The game goes on: it now ends on 31 Dec %d (it had ended on 31 Dec %d)." % (y, old))
        return "The game goes on: it now ends on 31 Dec %d. Press Next day (or any clock button) to play on." % y
    log_message("ALL", "The game now ends on 31 Dec %d (was 31 Dec %d)." % (y, old))
    return "The game now ends on 31 Dec %d (was 31 Dec %d)." % (y, old)


def end_game():
    S.clock["GameOver"] = True
    # build 35: the game's last month goes into the history too (before, only months that ended before the last day did)
    last = month_index(S.config["EndDate"])
    if not any(h["Month"] == last for h in S.history):
        record_history(last)
    if str(last) not in AN.ensure()["Months"]:
        AN.record(last)
    ranking = sorted([p for p in player_ids() if S.players[p]["Type"] in ("Human", "Computer")], key=lambda p: -net_worth(p))
    log_message("ALL", "GAME OVER on %s. Final net worth: %s." % (
        date_string(S.config["EndDate"]),
        "; ".join(player_name(p) + " " + fmt_money(net_worth(p)) + ((" (%s)" % gone_word(p)) if S.players[p].get("Bankrupt") else "")
                  for p in ranking)))
