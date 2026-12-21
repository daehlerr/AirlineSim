"""Automated checks: a port of tests/RunTests.wl of the Wolfram version, plus a smoke game and a test of the
web server.  Run from the project folder:   python3 tests/run_tests.py   (add --quick to skip the long games)

Prints one line per check and a summary "Passed N, failed M."  Uses a scratch save folder and does not
touch your saves.  The game that was loaded (none, in a fresh process) does not matter: tests start their own.
"""
import copy
import glob
import contextlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
# build 78cpp (to-do 452, step 6): these checks reach inside the Python rules (they replace functions, edit tables, hold
# records across days), so every group plays in Python; todo457_checks turns the C++ engine on for its own games
os.environ["ASIM_ENGINE"] = "python"
# build 88: the Routes page draws the Route outlook only when asked; the tests draw it on every Routes page they check
os.environ["ASIM_OUTLOOK_ALWAYS"] = "1"
# build 90 (to-do 475): the Routes page's outlook is worked out here, as before, except in the checks of the helper
os.environ["ASIM_OUTLOOK_SYNC"] = "1"

import airlinesim as G                      # noqa: E402
from airlinesim.state import S              # noqa: E402
from airlinesim import util as U, data as D, demand as DM, actions as A, pricing as PR, reports as RP, simulation as SIM  # noqa: E402
from airlinesim import tracking as TR  # noqa: E402
from airlinesim import weekly as WK  # noqa: E402
from airlinesim import web as _web  # noqa: E402
# the settings the web pages keep between runs go to a scratch file, never the real saves/ui_settings.json
_web.SETTINGS_FILE = os.path.join(tempfile.mkdtemp(), "ui_settings.json")
_web.ASK_WAY = False       # build 72: no start page asking the way to play (no way chosen: everything is shown)
from airlinesim import debugcheck as DBG, saveload as SL  # noqa: E402
DEBUG_DIR = tempfile.mkdtemp()  # Debug saves from the tests go here, never to saves/
from airlinesim import fleetcheck as FC  # noqa: E402
# to-do 332 (build 74k): new games play with Route advice off by default (data/config.json RouteAdvice.On). The tests of
# the game's other rules, and their cash baselines, play with it on, as every build before 74k did; the tests of to-do 332
# turn it off themselves
_default_config_file = D.default_config


def _default_config_advice_on():
    c = _default_config_file()
    c.setdefault("RouteAdvice", {})["On"] = True
    c.setdefault("ComputerVariety", {})["On"] = False    # to-do 351 (build 74l): the baselines' computers play the preset as is
    c["WeeklySplit"] = True    # new games play day by day since the C++ engine came in; the tests' baselines keep the split
    c.setdefault("Aircraft", {}).setdefault("Aging", {})["Enabled"] = False    # to-do 179: the baselines are without aging (aging_checks turns it on)
    return c


D.default_config = _default_config_advice_on
_web.UI["route_advice"] = True
FC.ZIP_DIR = tempfile.mkdtemp()  # build 61: fleet-check diagnoses from the tests go here, never to saves/
U.LOG_FILE = os.path.join(tempfile.mkdtemp(), "AirlineSim_log.txt")  # build 62 (to-do 183): never the player's own log
# build 62 (to-do 188): a new Classic game starts at NYC by default now; the tests keep ATL, so every baseline stays
_default_config = D.default_config


def _atl_config():
    c = _default_config()
    c["HomeBase"] = "ATL"
    return c


D.default_config = _atl_config

PASS = 0
FAIL = 0


def check(name, cond):
    global PASS, FAIL
    try:
        ok = cond() if callable(cond) else cond
    except Exception:
        traceback.print_exc()
        ok = False
    if ok is True:
        PASS += 1
        print("  ok   " + name)
    else:
        FAIL += 1
        print("  FAIL " + name)
        U.log_line("TEST", "FAILED: " + name)


SKIP = 0
FORK = hasattr(os, "fork")


def check_fork(name, cond):
    """a check of the weekly split by airline, which plays each airline in a process of its own: only where Python can
    fork (Linux, macOS, WSL). On Windows the game plays one day at a time in one process, so the check is skipped"""
    global SKIP
    if FORK:
        return check(name, cond)
    SKIP += 1
    print("  skip " + name + " (needs the weekly split's separate processes: Linux, macOS or WSL)")


def starts(s, prefix):
    return isinstance(s, str) and s.startswith(prefix)


def snapshot(*parts):
    return json.dumps([S.get_part(p) if p != "date" else S.clock["Date"] for p in parts], sort_keys=True)


def wl_tests(quick=False):
    print("AirlineSim tests")

    # ---- calendar ----
    check("date round trip", all(U.days_from_civil(U.civil_from_days(z)) == z for z in range(-9000, 20001, 97)))
    check("Feb 1948 has 29 days", U.days_in_month(1948, 2) == 29)
    check("Feb 1900 has 28 days", U.days_in_month(1900, 2) == 28)

    # ---- a quiet game: one human, no computer players ----
    G.new_game(players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    check("starts 1 Jan 1946", G.game_date() == [1946, 1, 1])
    check("starting cash 500000", S.players["P1"]["Cash"] == 500000)
    check("one DC-3 each at ATL", len(S.aircraft) == 2 and all(a["Type"] == "DC-3" and a["Location"] == "ATL" for a in S.aircraft.values()))
    check("DC-3 seats {1, 27, 3}", list(S.aircraft.values())[0]["Seats"] == [1, 27, 3])
    check("New York rights $20,000 in 1946", D.landing_rights_price("NYC") == 20000)
    check("Atlanta rights about $740", 700 < D.landing_rights_price("ATL") < 780)
    # build 76 (to-do 442): UN WUP 2018 people (before: Atlanta about 6, Las Vegas over 20)
    check("growth 1950-2000: New York about 1.4, Atlanta about 7, Las Vegas over 30",
          1.3 < G.airport_growth("NYC") < 1.5 and 6.5 < G.airport_growth("ATL") < 7.2 and G.airport_growth("LAS") > 30)
    check("Brasilia growth measured from its 1960 opening", D.growth_start_year("BSB") == 1960)
    check("delay Jan-Mar 1946 = 1", [D.rights_delay_months(d) for d in ([1946, 1, 1], [1946, 2, 1], [1946, 3, 1])] == [1, 1, 1])
    check("delay Apr 1946 = 2", D.rights_delay_months([1946, 4, 1]) == 2)
    check("delay Feb 1947 = 12", D.rights_delay_months([1947, 2, 1]) == 12)
    check("delay 1960 = 12", D.rights_delay_months([1960, 6, 1]) == 12)
    check("DC-3 costs $100,000 in 1946", D.aircraft_price("DC-3") == 100000)
    check("DC-4 costs $400,000 in 1946", D.aircraft_price("DC-4") == 400000)
    check("sale value 29/30 in first year", D.aircraft_sale_value("AC0001") == round(100000 * 29 / 30))
    # build 30: the DC-6 from 1948, a 32-unit DC-3 and an 86-unit DC-4, and the Gander and Shemya fuel stops
    check("DC-6 costs $730,000 in 1948", D.aircraft_price("DC-6", 1948) == 730000)
    check("DC-6 sold from 1948, not before", not D.aircraft_available_q("DC-6", 1947) and D.aircraft_available_q("DC-6", 1948)
          and starts(G.buy_aircraft("P1", "DC-6"), "Rejected"))
    check("10/80/10 seats: DC-4 {4, 70, 8}, DC-6 {4, 72, 8}",
          D.seats_from_split("DC-4", [10, 80, 10]) == [4, 70, 8] and D.seats_from_split("DC-6", [10, 80, 10]) == [4, 72, 8])
    check("Gander to London 2,358 miles, Shemya to Tokyo 2,041",
          round(U.distance("YQX", "LON")) == 2358 and round(U.distance("SYA", "TYO")) == 2041)
    check("Gander open from 1946, Shemya from 1947",
          D.airport_open_q("YQX", 1946) and not D.airport_open_q("SYA", 1946) and D.airport_open_q("SYA", 1947))

    # ---- landing rights ----
    res = G.buy_landing_rights("P1", "MSY")
    check("buy MSY queued", starts(res, "Queued"))
    check("second purchase same month rejected", starts(G.buy_landing_rights("P1", "BNA"), "Rejected"))
    G.advance_days(1)
    check("MSY rights recorded, pending", A.rights_held_q("P1", "MSY") and not A.rights_effective_q("P1", "MSY"))
    check("MSY usable from 1 Feb 1946", A.rights_record("P1", "MSY")["Effective"] == [1946, 2, 1])
    check("cash reduced by the price", abs(S.players["P1"]["Cash"] - (500000 - D.landing_rights_price("MSY"))) < 1)
    check("route before rights are usable is rejected", starts(G.create_route("P1", ["ATL", "MSY"]), "Rejected"))

    # ---- routes and flying ----
    G.advance_to_next_month()
    check("now February 1946", G.game_date() == [1946, 2, 1])
    res = G.create_route("P1", ["ATL", "MSY"], "Periodic", "Gulf")
    check("create route queued", starts(res, "Queued"))
    check("queued route listed as starting at the end of today",
          "starts at the end of today" in [x["Status"] for x in G.public_route_info("P1")])
    rid = "R0001"
    check("assign queued", starts(G.assign_route("P1", "AC0001", rid), "Queued"))
    check("optimize queued", starts(G.optimize_route_prices("P1", rid), "Queued"))
    G.advance_days(1)
    check("route exists with 2 legs", rid in S.routes and len(S.routes[rid]["Prices"]) == 2)
    check("duplicate route name rejected", starts(G.create_route("P1", ["MSY", "ATL"], "Periodic", "Gulf"), "Rejected"))
    check("route renamed at once", starts(G.rename_route("P1", rid, "Gulf shuttle"), "Route") and S.routes[rid]["Name"] == "Gulf shuttle")
    check("rename to an empty name rejected", starts(G.rename_route("P1", rid, "  "), "Rejected"))
    check("aircraft on route", S.aircraft["AC0001"]["Route"] == rid)
    prices = S.routes[rid]["Prices"]
    check("optimized economy fare above handling cost", prices[0][1] > 2)
    before = S.players["P1"]["Cash"]
    G.advance_days(26)
    check("aircraft has flown", sum(x["Departures"] for x in G.route_report("P1", "ThisMonth")) > 50)
    rev = sum(x["Revenue"] for x in G.route_report("P1", "ThisMonth"))
    print("    ATL-MSY, one DC-3, 2-27 Feb 1946: revenue %s, cash change %s" % (U.fmt_money(rev), U.fmt_money(S.players["P1"]["Cash"] - before)))
    # since build 31 a 32-unit DC-3 costs half as much again to fly as the 21-unit one, and this route fills only
    # three quarters of its seats, so it loses a little money; the cash checks below test the bookkeeping
    check("flying earned revenue", rev > 0)
    check("load factors between 0 and 1", all(0 <= x[k] <= 1.0001 for x in G.route_report("P1", "ThisMonth")
                                                  for k in ("LF First", "LF Economy", "LF Cargo")))

    # ---- range and location checks (spec 3-h-2, 3-h-3) ----
    G.advance_to_next_month()

    # ---- monthly statement by aircraft (February 1946 is now complete) ----
    st = G.monthly_statement("P1")
    check("statement is for February 1946", st["Month"] == "Feb 1946")
    check("statement has a line per aircraft", "AC0001" in [x["Aircraft"] for x in st["Aircraft"]])
    check("AC0001 flew in February", [x for x in st["Aircraft"] if x["Aircraft"] == "AC0001"][0]["Flights"] > 50)
    t = st["Totals"]
    check("cost parts add up to flight expenses", abs(t["Flying cost"] + t["Departure fees"] + t["Handling"] + t["Ownership"] - t["Expenses"]) < 1)
    check("profit = revenue + mail pay - expenses (to-do 469)", abs(t["Revenue"] + t["Mail pay"] - t["Expenses"] - st["OperatingProfit"]) < 1
          and t["Mail pay"] > 0)
    check("cash movements reconcile", abs(st["CashStart"] + st["OperatingProfit"] + sum(st["CashItems"].values()) - st["CashEnd"]) < 1)
    G.buy_landing_rights("P1", "LON")
    G.advance_days(1)
    check("LON bought and still pending", A.rights_held_q("P1", "LON") and not A.rights_effective_q("P1", "LON"))

    # ---- regulated fares ----
    check("fares capped at 1.5x reference until 1978", D.fare_cap_factor(1946) == 1.5 and D.fare_cap_factor(1978) == math.inf)
    G.set_route_prices("P1", rid, [[500, 500, 500], [500, 500, 500]])
    G.advance_days(6)
    v = S.stats[str(U.current_month_index())]["P1|" + rid + "|AC0001|ATL|MSY"]
    pref = G.reference_fares("ATL", "MSY")[1]
    check("economy fare charged no more than 1.5x reference", v[5] > 0 and v[8] / v[5] <= 1.5 * pref * 1.001)
    G.optimize_route_prices("P1", rid)

    # ---- operating hours ----
    a = S.aircraft["AC0001"]
    check("no departure between midnight and 6 am", 24 * (a["DepartTime"] - math.floor(a["DepartTime"])) >= 6 - 1e-6)
    check("at most 10 block hours per day", a["BlockToday"] <= 10)

    # ---- aircraft orders, delivery, refit, sale ----
    check("order DC-3 queued", starts(G.buy_aircraft("P1", "DC-3", [0, 100, 0]), "Queued"))
    check("B707 not yet available", starts(G.buy_aircraft("P1", "B707"), "Rejected"))
    # since build 71a (to-do 236) any whole percent is allowed; the three must still add up to 100
    check("bad split rejected", starts(G.buy_aircraft("P1", "DC-3", [15, 80, 0]), "Rejected"))
    before = len(S.aircraft)
    G.advance_days(1)
    check("order recorded, not yet delivered", len(A.orders_of("P1")) == 1 and len(S.aircraft) == before)
    check("DC-3 delivery 3 months later", A.orders_of("P1")[0]["Delivery"] == U.current_month_index() + 3)
    q = 0
    while A.orders_of("P1") and q < 12:
        G.advance_to_next_month()
        q += 1
    check("DC-3 delivered on 1 Jun 1946", A.orders_of("P1") == [] and G.game_date() == [1946, 6, 1])
    ac = list(S.aircraft.keys())[-1]
    check("new DC-3 all economy", S.aircraft[ac]["Seats"] == [0, 32, 0])
    check("new aircraft at home base", S.aircraft[ac]["Location"] == "ATL")
    G.refit_aircraft("P1", ac, [20, 60, 20])
    G.advance_days(1)
    check("refit under way", S.aircraft[ac]["Status"] == "Refit")
    G.advance_days(32)
    check("refit finished", S.aircraft[ac]["Status"] != "Refit")
    before = S.players["P1"]["Cash"]
    G.sell_aircraft("P1", ac)
    G.advance_days(1)
    check("aircraft sold", ac not in S.aircraft and S.players["P1"]["Cash"] > before)

    # ---- finite route and location problem ----
    G.create_route("P1", ["MSY", "ATL"], "Finite", "Once")
    G.advance_days(1)
    check("finite route created", "R0002" in S.routes)

    # ---- save and load ----
    d = os.path.join(tempfile.gettempdir(), "AirlineSimPyTest")
    for f in glob.glob(os.path.join(d, "TestGame_*.json")):
        os.remove(f)
    before = snapshot("date", "players", "aircraft", "routes", "stats")
    check("save", starts(G.save_game("TestGame", d), "Saved"))
    G.advance_days(10)
    check("load", starts(G.load_game("TestGame", d), "Loaded"))
    after = snapshot("date", "players", "aircraft", "routes", "stats")
    check("state identical after load", before == after)
    check("files named TestGame_*", len(glob.glob(os.path.join(d, "TestGame_*.json"))) == 16)   # build 47: analysis
    G.advance_days(3)
    check("game continues after load", G.game_date()[2] > 1 or G.game_date()[1] > 1)

    # ---- computer players over several years ----
    if not quick:
        # tests/shared_save (tools/make_shared_save.py) is this game saved on 1 Jan 1947 by an earlier build, with traces
        # and travellers on, in the save format shared with the Wolfram version (frozen at build 29, whose RunTests.wl
        # plays it on to Python build 29's cash). Its DC-3s have 21 units; loading reseats them to 32 (build 30).
        print("    " + G.load_game("SharedTest", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_save")))
        check("an older save's aircraft take this build's seating and keep their split",
              all(a["Seats"] == D.seats_from_split(a["Type"], a["Split"]) and
                  D.capacity_units(a["Seats"]) == D.aircraft_type(a["Type"])["Capacity"] for a in S.aircraft.values())
              and any("this build's seating" in m["Text"] for m in S.messages))
        S.config.setdefault("MarketStudy", {})["LayoutStudies"] = False   # build 71b: the baseline is without the layout studies
        for _ in range(6):
            G.advance_to_next_month()
        shared_cash = [round(p["Cash"]) for p in S.players.values()]
        check("the shared test save plays on to the expected cash (got %s)" % shared_cash, G.game_date() == [1947, 7, 1] and
              shared_cash == [500000, 351623, 780550])   # build 101 (to-dos 496, 499, 500: estimates keep connecting seats, see rivals' connections); build 87: [500000, 367325, 821137], build 87 (aircraft costs set to history's 1965 figures, crew and maintenance following prices); build 76-86: [500000, 159238, 266654]; build 76 (to-do 442, city people and income from UN and Maddison data); 75p-75z: [500000, 170456, 335497], to-do 428 (every estimate tries several fares); 75l-75o: [500000, 182277, 421230], to-do 418 (only usable airports count toward the Computer preset's max_airports); build 74s-75k: [500000, 183776, 422729]; build 74s (to-do 374: re-priced when a rival opens a pair); build 74c-74r: [500000, 182081, 425920]; build 74c (to-dos 274, 275); 274 alone: [500000, 189771, 416523]; build 74b (to-do 273): [500000, 273718, 397754]; build 39-74a: [500000, 123940, 359041]
        check("travellers' classes count from 0 in the shared format",
              {v["Class"] for v in S.economy["Tracking"]["People"].values()} <= {0, 1, 2} and len(S.economy["Tracking"]["People"]) > 0)
        cfg0 = D.default_config()
        cfg0["AI"]["SelectionDelaySeconds"] = 0
        cfg0["Taxes"]["On"] = False     # build 53: the baselines are the game without taxes (build53_checks plays it with them)
        cfg0["Connections"]["InEstimates"] = False   # build 56 (to-do 55c): the baselines are without connecting passengers in estimates
        cfg0["MarketStudy"]["LayoutStudies"] = False   # build 71b (to-do 243): the baselines are without the half-yearly layout studies
        WK.FORCE = None             # build 50: the 3-year game plays with the weekly split, the default
        WK.CHECK = True
        G.new_game(config=cfg0, players=[{"Name": "Watcher", "Type": "Inactive"},
                                         {"Name": "AI One", "Type": "Computer", "OptimizeEvery": 3},
                                         {"Name": "AI Two", "Type": "Computer", "OptimizeEvery": 6}])
        # with the Debug checks on: they must find nothing in a sound game, and they change nothing
        S.config["Debug"] = True
        DBG.save_dir["dir"] = DEBUG_DIR
        DBG.pending["text"] = None
        for _ in range(6):
            t0 = time.time()
            for _ in range(6):
                G.advance_to_next_month()
            print("    %s: %.1f s for 6 months, aircraft %d, routes %d, cash %s" % (
                U.date_string(G.game_date()), time.time() - t0, len(S.aircraft), len(S.routes),
                [round(p["Cash"]) for p in S.players.values()]))
        check("three years pass", G.game_date() == [1949, 1, 1])
        # build 38 (to-do 59): the split of actions.py changed no result; update this when a build changes the game
        # build 50: with the weekly split by airline (on by default); build50_checks plays it with the split off
        # build 59: waiting travellers and the computers on Autopilot (build 50-58: [500000, 2454545, 1510035])
        # build 60: Other Airlines at half strength, Autopilot with Replace and Rescue (build 59: [500000, 5775649, 6525521])
        # build 72: re-priced when the types of aircraft on a route change, not only their number (build 60-71b: [500000, 5323754, 4348094])
        # to-do 257: landing rights priced by market, people times income (build 72-74: [500000, 5326287, 4348417])
        # to-do 269: an offer with no seats left (Other Airlines after giving way) no longer sets the market's fare in
        # estimates (build 74a: [500000, 5364891, 4357047])
        # to-do 273: even spacing over the round trip as flown, with the curfew and the daily block-hour limit
        # (to-do 269 alone: [500000, 5434020, 6288407])
        # to-do 274: travellers turned away by a full flight take another nonstop flight of the day (build 74b: [500000, 5192845, 6570361])
        # to-do 275: spacing gaps counted in operating time, so no slot falls in the curfew (274 alone: [500000, 5999096, 6339015])
        # to-do 374 (build 74s): a route is also re-priced when another airline begins flying one of its city pairs
        # (build 74e-74r: [500000, 6499255, 6770949])
        check("the 3-year game ends with cash [500000, 8402556, 8009424] (build 104, to-do 511 weaker demand for short trips; build 103: [500000, 7087865, 8816543], to-do 506 onward seat held at sale; build 101: [500000, 8649633, 7306069], to-dos 496, 499, 500 in estimates; build 87: [500000, 8110856, 8349045], build 87, aircraft costs from history; build 86: [500000, 4776280, 4008335], to-do 469, air mail pay; build 85: [500000, 4295167, 3519257], to-do 467, the income threshold; build 79-84: [500000, 6198318, 6725032]; build 79 (to-do 458, fuel prices from history); build 76-78: [500000, 6747923, 6163228]; build 76 (to-dos 442 and 446, city data and border factors); 442 alone: [500000, 6582208, 6043665]; 75p-75z: [500000, 8717434, 7887250], to-do 428 every estimate tries several fares; 75o: [500000, 6727604, 6972748], to-do 424 no airport twice on a trip; 75h-75n: [500000, 6686969, 6837438], as 74y; 75g: [500000, 6468185, 7132281], to-do 408 with the other kind bought; to-do 383, market = people x income^1.5; 74s: [500000, 6556097, 6835159], to-do 374; 74e: [500000, 6499255, 6770949]; 74c: [500000, 6499251, 6770936]) (got %s)" % ([round(p["Cash"]) for p in S.players.values()],),
              [round(p["Cash"]) for p in S.players.values()] == ([500000, 8402556, 8009424] if FORK else
              # Windows has no fork, so no weekly split: the game ends as build50_checks's game with the split off
              [500000, 6967983, 8170381]))
        check("Debug checks found nothing wrong in 3 years of a sound game", DBG.pending["text"] is None
              and not glob.glob(os.path.join(DEBUG_DIR, "Debug_*")))
        if DBG.pending["text"]:
            print("        " + DBG.pending["text"])
        S.config["Debug"] = False
        # an OptimizeRoute order re-prices only the connecting markets its route touches
        PR._conn_memo["date"] = None
        PR.optimize_connection_prices("P2")
        # (since build 34's detour limit a computer's out-and-back routes from one hub may offer no connection at all)
        fresh = copy.deepcopy(S.players["P2"].get("ConnectionPrices", {}))
        mk = A.connection_markets("P2")
        rids = [r["Id"] for r in A.routes_of("P2")]
        used = [PR.markets_using_route(mk, rid) for rid in rids]
        check("each connecting market uses one of the airline's routes", all(any(m in u for u in used) for m in mk))
        check("a route's connecting markets are some of the airline's", all(all(m in mk for m in u) for u in used))
        PR.optimize_connection_prices("P2", rids[0])
        check("re-pricing the connections of one route changes nothing on the same day", S.players["P2"].get("ConnectionPrices", {}) == fresh)
        check("computers bought landing rights", len(S.rights) >= 6)
        check("computers created routes", len(S.routes) >= 2)
        # build 30: a computer airline once bought an airport only a DC-4 it could no longer afford could reach,
        # and flew nothing for three years
        check("each computer airline flies a route", all(A.routes_of(p) for p in ("P2", "P3")))
        info = G.public_route_info("P2")
        check("public route list for a computer airline", info != [] and all("Types" in x and isinstance(x["Aircraft"], int) for x in info))
        check("aircraft counts on routes match the fleet",
              sum(x["Aircraft"] for x in info) == sum(1 for a in A.aircraft_of("P2") if a["Route"] != ""))
        check("airline profile available", "Fleet" in G.airline_profile("P3"))
        check("computers have flown", sum(x["Departures"] for x in G.airline_report("All")) > 1000)
        check("computers bought more aircraft", len(S.aircraft) > 3)
        check("history recorded", len(S.history) == 36 * 3)
        check("no airline over 100 aircraft", all(len(A.aircraft_of(p)) <= 100 for p in U.player_ids()))
        check("no airport over two slots", all(A.slots_used(c) <= 2 for c in D.airport_codes()))
        print("  airline summary: ", [{k: (round(x[k]) if isinstance(x[k], float) else x[k]) for k in ("Airline", "Cash", "Fleet", "Routes", "Airports", "Profit")}
                                       for x in G.airline_report("All")])

        # ---- batch 2: demand by trip (request 7a) ----
        dem = G.demand_report("P2", "Last12Months")
        check("demand report has rows for a computer airline", len(dem) > 10)
        print("    demand by trip, AI One, last 12 months: rows %d, wanted %d, flew %d, no seat %d, other airline %d, stayed home %d" % tuple(
            [len(dem)] + [round(sum(r[k] for r in dem)) for k in ("Wanted", "Flew", "No seat", "Other airline", "Stayed home")]))
        check("demand report: wanted - no seat + from full flights = flew, on every row",
              all(abs(r["Wanted"] - r["No seat"] + r["From full flights"] - r["Flew"]) < 1e-6 * (1 + r["Wanted"]) for r in dem))
        check("demand report: no negative figures",
              all(r[k] >= -1e-9 for r in dem for k in ("Wanted", "Flew", "No seat", "From full flights", "Other airline", "Stayed home")))
        check("demand report shows travellers turned away for lack of seats", sum(r["No seat"] for r in dem) > 1)
        check("demand report shows the other airline's share", sum(r["Other airline"] for r in dem) > 1)
        check("demand report names the kind of trip (nonstop, through, connecting at a hub)",
              "nonstop" in {r["Kind"] for r in dem} and any(r["Kind"].startswith("connecting at ") for r in dem)
              and all(r["Kind"] in ("nonstop", "through (stays on board)") or r["Kind"].startswith("connecting at ") for r in dem))
        check("demand table keeps at most 13 months", len(S.economy.get("Demand", {})) <= 13)
        # flew in the demand table = passengers who bought a ticket where they boarded, from the statistics
        mi = U.current_month_index() - 1
        flew = sum(v[3 * 1 + c] for k, v in S.economy["Demand"][str(mi)].items() if k.startswith("P2|") for c in range(2))
        sold = sum(v[4] + v[5] for k, v in S.stats[str(mi)].items() if k.startswith("P2|") and not k.startswith("P2|*"))
        check("passengers flown in the demand table are no more than the passengers carried", 0 < flew <= sold + 1e-6)

        # ---- bankruptcy ----
        U.adjust_cash("P3", -10 ** 9, "Test", "force bankruptcy")
        G.advance_days(1)
        check("cash below zero starts the grace period with a warning", "RedDeadline" in S.players["P3"] and not S.players["P3"].get("Bankrupt"))
        S.players["P3"]["RedDeadline"] = U.current_day()   # skip the three months of grace
        G.advance_days(1)
        check("bankrupt player has no aircraft", S.players["P3"]["Bankrupt"] is True and A.aircraft_of("P3") == [])
        WK.CHECK = False

    # ---- auction, in a quiet two-human game (build 50: with the weekly split) ----
    WK.FORCE = None
    G.new_game(players=[{"Name": "Seller", "Type": "Human"}, {"Name": "Buyer", "Type": "Human"}])
    G.buy_landing_rights("P1", "NYC")
    G.advance_days(1)
    before = S.players["P1"]["Cash"]
    res = G.sell_landing_slot("P1", "NYC")
    check("slot sale queued", starts(res, "Queued"))
    G.advance_days(1)
    check("auction open", len(G.open_auctions()) == 1)
    q = G.open_auctions()[0]["Id"]
    check("bank bids half the price paid", G.open_auctions()[0]["BankBid"] == 10000)
    check("bid below the bank rejected", starts(G.place_bid("P2", q, 9000), "Rejected"))
    check("bid queued", starts(G.place_bid("P2", q, 15000), "Queued"))
    G.advance_days(1)
    check("auction closed", G.open_auctions() == [])
    check("buyer holds the slot", A.rights_held_q("P2", "NYC") and not A.rights_held_q("P1", "NYC"))
    U.adjust_cash("P2", 10 ** 9, "Test", "cash for fleet-limit test")
    for _ in range(98):
        G.buy_aircraft("P2", "DC-3")
    check("orders up to a 99-aircraft fleet accepted", len(A.queued_actions("P2", "BuyAircraft")) == 98)
    check("100th aircraft accepted, 101st rejected", starts(G.buy_aircraft("P2", "DC-3"), "Queued") and starts(G.buy_aircraft("P2", "DC-3"), "Rejected"))
    G.advance_days(1)
    check("fleet plus orders is exactly 100", len(A.aircraft_of("P2")) + len(A.orders_of("P2")) == 100)
    counts = {}
    for o in A.orders_of("P2"):
        counts[o["Delivery"]] = counts.get(o["Delivery"], 0) + 1
    check("no more than 20 DC-3s delivered in any month", max(counts.values()) <= 20)
    check("seller paid the winning bid", abs(S.players["P1"]["Cash"] - (before + 15000)) < 1)
    WK.FORCE = False

    # ---- through passengers: New York-Nuuk-Paris carries New York-Paris travellers ----
    def through_game(enabled):
        c = D.default_config()
        c["Connections"]["Enabled"] = enabled
        # these checks are about the time limit, so the detour limit (build 34) is lifted here; it is checked below
        c["Connections"]["MaxCircuity"] = 1000.0
        # build 76 (to-do 446): this tests through passengers, not how many cross the Atlantic in 1946, so the demand is that of
        # builds before the border factors (with them New York-Paris has a thirtieth of the travellers, as in history)
        c["Demand"]["BorderFactors"] = False
        c["Demand"]["IncomeThreshold"] = False    # to-do 467: likewise the demand before the income threshold (a fifth as many in 1946)
        G.new_game(home_base="NYC", config=c, players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in ("GOH", "PAR", "LON"):
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "NYC")
        G.create_route("P1", ["NYC", "GOH", "PAR", "GOH", "LON", "GOH"], "Periodic", "Atlantic")
        G.advance_days(1)
        G.assign_route("P1", list(S.aircraft.keys())[-1], "R0001")
        G.optimize_route_prices("P1", "R0001")
        G.advance_to_next_month()
        return G.route_report("P1", "LastMonth")

    rep = through_game(True)
    # the rule is time, not distance: Paris-Nuuk-London is 20 times the direct miles but under 48 hours
    check("through markets NYC-PAR, LON-NYC and PAR-LON",
          sorted(x["From"] + "-" + x["To"] for x in G.route_through_markets_info("R0001")) == ["LON-NYC", "NYC-PAR", "PAR-LON"])
    saved = copy.deepcopy(S.config["Connections"])
    S.config["Connections"]["MaxCircuity"] = 1.5
    try:
        check("build 34: with the detour limit of 1.5 times the nonstop miles, PAR-LON by way of Nuuk is not sold",
              sorted(x["From"] + "-" + x["To"] for x in G.route_through_markets_info("R0001")) == ["LON-NYC", "NYC-PAR"])
    finally:
        S.config["Connections"] = copy.deepcopy(saved)
    # The Wolfram test uses a 20-hour limit, but by the formula NYC-GOH-PAR takes 22.5 h and LON-GOH-NYC 21.5 h
    # in a DC-4 (PAR-GOH-LON 23.2 h), so 20 h would drop all three; 23 h separates them as the test intends.
    S.config["Connections"]["MaxJourneyHours"] = 23
    try:
        check("with a 23-hour limit on the trip PAR-LON is not sold (Wolfram test: 20 hours, see comment)",
              sorted(x["From"] + "-" + x["To"] for x in G.route_through_markets_info("R0001")) == ["LON-NYC", "NYC-PAR"])
    finally:
        S.config["Connections"] = saved
    x = A.route_through_markets(S.routes["R0001"])
    check("the slow trip costs passengers more than the fast one",
          [t for t in x if t[0] == "PAR"][0][4] > 3 * [t for t in x if t[0] == "NYC"][0][4])
    check("through prices set by the optimizer", "NYC|PAR" in S.routes["R0001"]["ThroughPrices"])
    dem = [r for r in G.demand_report("P1", "LastMonth") if r["Trip"] == "NYC-PAR" and r["Class"] == "Economy"]
    check("demand report lists New York-Paris as a through trip, carried", len(dem) == 1 and dem[0]["Kind"] == "through (stays on board)"
          and dem[0]["Flew"] > 0)
    leg_rows = RP.vector_summary(RP.sum_vectors(RP.stat_rows("LastMonth",
        lambda k: k["Route"] == "R0001" and k["From"] == "GOH" and k["To"] == "PAR")))
    check("GOH to PAR full of New York passengers and earning their fare share",
          leg_rows["LF Economy"] > 0.8 and leg_rows["Revenue"] > 0)
    check("route report shows each leg once, both directions combined",
          sorted(r["Leg"] for r in rep if r["Route"] == "R0001") == sorted(["NYC-GOH", "GOH-PAR", "GOH-LON"]))
    prof = sum(r["Profit"] for r in rep)
    print("    NYC-GOH-PAR-GOH-LON-GOH, one DC-4, Feb 1946, with through passengers: profit %s" % U.fmt_money(prof))
    check("NYC-GOH-PAR-GOH-LON-GOH makes money with through passengers", prof > 0)
    check("nobody left on board for an airport behind them",
          all(all(o["Dest"] in ("PAR", "NYC", "GOH", "LON") for o in a.get("Onboard", [])) for a in S.aircraft.values()))
    route_change_checks()
    rep = through_game(False)
    print("    same route without through passengers: profit %s" % U.fmt_money(sum(r["Profit"] for r in rep)))
    check("without through passengers the same route loses money",
          sum(r["Profit"] for r in rep) < 0 and prof > sum(r["Profit"] for r in rep))

    # ---- connecting tickets: ATL-DFW on one aircraft, DFW-SFO on another ----
    def hub_game(change):
        c = D.default_config()
        c["Connections"]["ChangePlanes"] = change
        c["Connections"]["HoldOnwardSeat"] = False    # to-do 506: these test the overnight waiting rules games before it keep
        G.new_game(home_base="ATL", config=c, players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in ("DFW", "SFO", "NYC"):
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "ATL")
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "DFW")
        G.create_route("P1", ["ATL", "DFW"], "Periodic", "Dallas shuttle")
        G.create_route("P1", ["DFW", "SFO"], "Periodic", "California")
        G.advance_days(1)
        keys = list(S.aircraft.keys())
        G.assign_route("P1", keys[-2], "R0001")
        G.assign_route("P1", keys[-1], "R0002")
        G.set_optimization_schedule("P1", 1)
        G.advance_to_next_month()
        return G.route_report("P1", "LastMonth")

    rep = hub_game(True)
    mk = sorted([x["From"], x["To"]] for x in G.connecting_tickets("P1"))
    check("connecting tickets ATL-SFO and SFO-ATL via DFW", mk == [["ATL", "SFO"], ["SFO", "ATL"]])
    check("connecting fares set by the optimizer", "ATL|SFO" in S.players["P1"].get("ConnectionPrices", {}))
    print("    passengers who changed planes in January: %d" % sum(r["Changed planes here"] for r in rep))
    check("passengers changed planes at DFW", sum(r["Changed planes here"] for r in rep) > 0)
    check("load factors still between 0 and 1 with connections",
          all(0 <= r[k] <= 1.0001 for r in rep for k in ("LF First", "LF Economy", "LF Cargo")))
    check("passengers waiting at hubs have a deadline",
          all(isinstance(x["Expires"], float) and x["Ready"] < x["Expires"]
              for lst in S.economy.get("Transfers", {}).values() for x in lst))
    st = G.monthly_statement("P1")
    check("cash still reconciles with connecting passengers",
          abs(st["CashStart"] + st["OperatingProfit"] + sum(st["CashItems"].values()) - st["CashEnd"]) < 1)
    # ---- seat values (bid prices): a ticket that pays less than its seats would earn from single-leg passengers is not sold ----
    bid = PR.path_bid_price("P1", ["ATL", "DFW", "SFO"])
    print("    seat value of ATL-DFW-SFO, economy: %s" % U.fmt_money(bid[1]))
    check("seat values are positive and below the leg fares",
          0 < bid[1] <= sum(S.routes[r]["Prices"][0][1] for r in ("R0001", "R0002")))
    G.set_optimization_schedule("P1", 0)
    G.advance_days(1)
    S.players["P1"]["ConnectionPrices"] = {"ATL|SFO": [1.0, 1.0, 1.0], "SFO|ATL": [1.0, 1.0, 1.0]}
    G.advance_to_next_month()      # passengers sold earlier at the old fare may still be connecting this month
    G.advance_to_next_month()
    rep = G.route_report("P1", "LastMonth")
    # build 28: before deregulation seats go first come, first served, so a $1 connecting fare sells
    check("before 1978 a $1 connecting fare sells (first come, first served)", sum(r["Changed planes here"] for r in rep) > 1)
    rep = hub_game(True)
    G.set_optimization_schedule("P1", 0)
    S.config["Connections"]["SeatValuesFromYear"] = 1946
    G.advance_days(1)
    S.players["P1"]["ConnectionPrices"] = {"ATL|SFO": [1.0, 1.0, 1.0], "SFO|ATL": [1.0, 1.0, 1.0]}
    G.advance_to_next_month()
    G.advance_to_next_month()
    rep = G.route_report("P1", "LastMonth")
    check("with seat values (from 1978; here from 1946) a $1 connecting fare is refused (it would displace full-fare passengers)",
          sum(r["Changed planes here"] for r in rep) < 1)
    rep = hub_game(False)
    check("without changing planes nobody connects", sum(r["Changed planes here"] for r in rep) == 0 and G.connecting_tickets("P1") == [])

    # ---- to-do 506 (Richard 1 Dec 2026): a connecting ticket is sold only with a seat held on a same-day onward flight ----
    def hold_game(second, flow=False):
        c = D.default_config()
        G.new_game(home_base="ATL", config=c, players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in ("DFW", second):
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "ATL")
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "DFW")
        G.create_route("P1", ["ATL", "DFW"], "Periodic", "Dallas shuttle")
        G.create_route("P1", ["DFW", second], "Periodic", "Onward")
        G.advance_days(1)
        keys = list(S.aircraft.keys())
        G.assign_route("P1", keys[-2], "R0001")
        G.assign_route("P1", keys[-1], "R0002")
        G.set_optimization_schedule("P1", 1)
        for k in SIM.HOLD_STATS:
            SIM.HOLD_STATS[k] = 0.0
        if flow:
            from airlinesim.flow import mode as FM
            FM.set_mode("flow", "week")
            G.advance_to_next_month()
        G.advance_to_next_month()
        return sum(r["Changed planes here"] for r in G.route_report("P1", "LastMonth"))
    if True:   # the tests play in Python (ASIM_ENGINE=python above)
        n_sfo = hold_game("SFO")
        check("506: a new game holds an onward seat at sale (Connections HoldOnwardSeat)", A.connections_cfg()["HoldOnwardSeat"] is True)
        check("506: no connection Atlanta-San Francisco, since the San Francisco aircraft never leaves Dallas the day the "
              "Atlanta aircraft arrives (%d changed planes)" % n_sfo, n_sfo == 0)
        n_hou = hold_game("HOU")
        hs = dict(SIM.HOLD_STATS)
        check("506: Atlanta-Houston connects the same day at Dallas (%d changed planes)" % n_hou, n_hou > 0)
        check("506: every connecting passenger sold had a seat held, and every held seat was there at boarding (%s)" % hs,
              hs.get("held", 0) > 0 and hs.get("lost", 0) == 0 and hs.get("board", 0) == 0)
        st = G.monthly_statement("P1")
        check("506: cash still reconciles with held seats",
              abs(st["CashStart"] + st["OperatingProfit"] + sum(st["CashItems"].values()) - st["CashEnd"]) < 1)
        # to-do 507 (Richard 2 Dec 2026): Flow mode keeps to the same-day rule too
        n_sfo = hold_game("SFO", flow=True)
        n_hou = hold_game("HOU", flow=True)
        check("507: in Flow mode too, no connection Atlanta-San Francisco without a same-day flight on (%.0f), and "
              "Atlanta-Houston connects (%.0f changed planes)" % (n_sfo, n_hou), n_sfo == 0 and n_hou > 0)

    # ---- tracking: flight traces and travellers follow the groups without changing the game ----
    def tracked_hub_game(track):
        c = D.default_config()
        c["Connections"]["HoldOnwardSeat"] = False    # to-do 506: the overnight wait at DFW (the SFO aircraft flies one leg per day)
        G.new_game(home_base="ATL", config=c, players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in ("DFW", "SFO"):
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "ATL")
        A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "DFW")
        G.create_route("P1", ["ATL", "DFW"], "Periodic", "Dallas shuttle")
        G.create_route("P1", ["DFW", "SFO"], "Periodic", "California")
        G.advance_days(1)
        keys = list(S.aircraft.keys())
        G.assign_route("P1", keys[-2], "R0001")
        G.assign_route("P1", keys[-1], "R0002")
        G.set_optimization_schedule("P1", 1)
        if track:
            TR.set_tracking(flights=True, aircraft=[keys[-2]], travellers=True, per_day=4, flyers_only=True)
        G.advance_to_next_month()
        G.advance_days(10)
        return S.players["P1"]["Cash"], keys

    cash0, _ = tracked_hub_game(False)
    check("tracking is off in a new game", not TR.active())
    check("a new game's tracking starts with flyers only off", TR.state()["FlyersOnly"] is False)
    cash1, keys = tracked_hub_game(True)
    check("the game plays out the same with tracking on", abs(cash0 - cash1) < 1e-6)
    trs = TR.flight_traces()
    check("every departure of the traced aircraft has a trace", len(trs) > 20 and all(t["Aircraft"] == keys[-2] for t in trs))
    check("a trace's manifest adds up to the passengers on board",
          all(abs(sum(sum(w["Load"]) for w in t["Rows"]) - sum(t["Loads"])) < 1e-6 for t in trs if "Loads" in t))
    conn = [t for t in trs if any("changing planes" in w["Note"] for w in t["Rows"])]
    check("connecting passengers on a traced flight are followed onto the other aircraft",
          any(keys[-1] in e["Text"] for t in conn for e in t["Events"]))
    ppl = TR.travellers()
    check("travellers are created and most of them fly (flyers only)",
          len(ppl) > 50 and sum(p["Status"] == "Arrived" for p in ppl) > len(ppl) / 2)
    check("flyers only keeps nobody who stayed home", not any(p["Status"] == "Stayed home" for p in ppl))
    check("travellers remember the routes they flew", any(p.get("Flew") == ["R0001", "R0002"] for p in ppl))
    check("a traveller who changes planes waits at the hub, then arrives",
          any(p["Status"] == "Arrived" and any("Waited" in e["Text"] for e in p["Events"]) for p in ppl))
    legs = TR.traced_legs()
    check("traced legs are listed", "ATL-DFW" in legs and "DFW-ATL" in legs)
    out_trs = [t for t in trs if t["From"] == "ATL" and "Loads" in t]
    pax = sum(t["Loads"][0] + t["Loads"][1] for t in out_trs)
    cmp_rows = TR.compare_aircraft("ATL-DFW")
    check("comparison table: one row per traced aircraft, passengers are per departure",
          len(cmp_rows) == 1 and cmp_rows[0]["Departures"] == len(out_trs)
          and abs(cmp_rows[0]["Passengers"] * len(out_trs) - pax) < 1e-6)
    fl = TR.leg_flows("ATL-DFW")[keys[-2]]
    check("flow diagram: passengers in = passengers out = passengers on board",
          abs(sum(fl["In"].values()) - pax) < 1e-6 and abs(sum(fl["Out"].values()) - pax) < 1e-6 and abs(fl["OnBoard"] - pax) < 1e-6)
    check("flow diagram: connecting passengers leave the leg for SFO", fl["Out"].get(("connect", "SFO"), 0) > 1)
    from airlinesim import web as WB
    WB.UI["player"] = "P1"
    pg = WB.page_tracking({"leg": "ATL-DFW"})
    check("Tracking page compares traced aircraft with a table and a flow diagram",
          "Compare traced aircraft" in pg and "<svg" in pg and "changed planes for SFO" in pg)
    # tracking a whole route: the aircraft on it at each departure are traced
    TR.set_tracking(flights=True, aircraft=[], routes=["R0002"], flyers_only=False)
    check("a ticked route traces the aircraft on it", TR.traced_q(keys[-1]) and not TR.traced_q(keys[-2]))
    n0 = len(TR.flight_traces())
    G.advance_days(4)
    new = TR.flight_traces()[:len(TR.flight_traces()) - n0]
    check("route traces: new departures of that route only", len(new) > 2 and all(t["Route"] == "R0002" for t in new))
    ppl = TR.travellers()
    home = [p for p in ppl if p["Status"] == "Stayed home"]
    check("without flyers only, those who stayed home are kept, with the reason", len(home) > 0 and all(p.get("Why") for p in home))
    rows, cols = TR.traveller_summary()
    check("traveller summary: rows by trip, counts add up to the travellers kept",
          rows[-1]["Trip"] == "TOTAL" and rows[-1]["Total"] == len(ppl) and any(c.startswith("Stayed home: ") for c in cols))
    pg = WB.page_tracking({})
    check("Tracking page lists routes to trace and the traveller summary", 'name="rt_R0002" value="1" checked' in pg and "Flew on" in pg and "/travellers" in pg)
    tid = TR.flight_traces()[0]["Id"]
    check("a traced flight's details window", "What happened to them afterwards" in WB.page_trace({"id": tid}) and "Close" in WB.page_trace({"id": tid}))
    check("the travellers window has a filter under each heading", 'class="pg af"' in WB.page_travellers({}))
    pid = ppl[0]["Id"]
    check("a traveller's story window", ppl[0]["Name"] in WB.page_person({"id": pid}))
    G.advance_to_next_month()
    check("old records are pruned at the month start", len(TR.flight_traces()) < len(trs) + 40 and len(TR.travellers()) <= TR.MAX_TRAVELLERS + 4 * 31)

    # ---- flight frequency in passenger choice ----
    l = DM.share_travellers(100.0, 50.0, 0.1, [[50.0, 1000.0, DM.frequency_weight(10.0, 10.0)], [50.0, 1000.0, DM.frequency_weight(20.0, 20.0)]])
    check("twice the flights at the same fare wins 2^1.3 = 2.46 times the passengers", abs(l[1] / l[0] - 2.0 ** 1.3) < 0.01)
    l = DM.share_travellers(100.0, 50.0, 0.1, [[50.0, 1000.0], [50.0, 1000.0]])
    check("offers without a frequency weight still split evenly", abs(l[0] - l[1]) < 1e-9)
    l = DM.share_travellers(100.0, 50.0, 0.1, [[50.0, 1000.0, DM.frequency_weight(10.0, 10.0)], [50.0, 1000.0, DM.frequency_weight(20.0, 20.0)]])
    l0 = DM.share_travellers(100.0, 50.0, 0.1, [[50.0, 1000.0]])
    check("frequency moves passengers between airlines but does not change the total", abs(sum(l) - l0[0]) < 1e-6)
    S.players["P1"]["OptimizeEvery"] = 1
    check("optimizer looks ahead one month when prices are re-optimized monthly", PR.horizon_months("P1") == 1)


def formula_checks():
    """Port additions: a few computed values compared with the formulas of docs/DESIGN.md."""
    print("Formula checks (port)")
    G.new_game(players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    mp = DM.market_params("ATL", "NYC", [1946, 1])
    d = U.distance("ATL", "NYC")
    t = 1946.0
    w = math.sqrt(D.city_income("ATL", t) * D.city_income("NYC", t))
    a_e = 5.5 * math.sqrt(D.city_population("ATL", t) * D.city_population("NYC", t)) * w ** 1.5 * min(1, d / 250) * math.exp(-d / 4000)
    if D.income_threshold_on():
        # to-do 467: FlyerGravity x people x the flyers' share against the USA's of 1946 (1 for US cities in 1946)
        a_e = (D.cfg("Demand", "FlyerGravity") * math.sqrt(D.city_population("ATL", t) * D.city_population("NYC", t))
               * math.sqrt(D.income_term(D.city_income("ATL", t), t, "NorthAmerica") * D.income_term(D.city_income("NYC", t), t, "NorthAmerica"))
               * min(1, d / 250) * math.exp(-d / 4000))
    p_e = (5 + 0.04 * d) * w ** 0.3
    print("    ATL->NYC Jan 1946: %.0f miles, A = %s, Pref = %s" % (d, [round(x) for x in mp["A"]], [round(x, 2) for x in mp["Pref"]]))
    check("marketParams ATL->NYC Jan 1946: A economy = gravity formula", abs(mp["A"][1] - a_e) < 1e-6 * a_e)
    check("marketParams ATL->NYC Jan 1946: Pref economy = (5 + 0.04 d) W^0.3", abs(mp["Pref"][1] - p_e) < 1e-9 * p_e)
    check("first class 6% x sqrt(W) of economy, fare 2.2x; cargo 15%, fare 0.6x",
          abs(mp["A"][0] - 0.06 * math.sqrt(w) * a_e) < 1e-6 and abs(mp["Pref"][2] - 0.6 * p_e) < 1e-9)
    check("ATL-NYC about 745 miles", 740 < d < 750)
    check("DC-3 flies ATL-NYC 2 legs per day", D.legs_per_day(D.block_hours("DC-3", d)) == 2)
    check("DC-3 at 10/80/10 has 1 first, 27 economy and 3 cargo units", D.seats_from_split("DC-3", [10, 80, 10]) == [1, 27, 3])
    mp2 = DM.market_params("ATL", "MSY", [1946, 1])
    print("    ATL->MSY Jan 1946: economy demand at the reference fare %.0f per month, reference fare $%.2f" % (mp2["A"][1] / math.e, mp2["Pref"][1]))
    check("ATL-MSY about 1,000 economy passengers per month at a ~$22 reference fare (DESIGN.md 7); about 650 with the income "
          "threshold (to-do 467)",
          (450 if D.income_threshold_on() else 700) < mp2["A"][1] / math.e < 1400 and 18 < mp2["Pref"][1] < 26)
    check("New York rights in 1950 follow population ratio and CPI",
          D.landing_rights_price("NYC", 1950) == round(20000 * 24.1 / 19.5))
    U.S.economy["RNG"] = 1
    check("Park-Miller generator: 16807 after seed 1", U.rng_next() == 16807 / 2147483647 and S.economy["RNG"] == 16807)
    S.economy["RNG"] = 12345


def smoke_game(months=24):
    print("Smoke game: 1 human + 3 computer players, %d months" % months)
    G.new_game(players=[{"Name": "Human", "Type": "Human", "OptimizeEvery": 0},
                        {"Name": "Comp A", "Type": "Computer", "OptimizeEvery": 3},
                        {"Name": "Comp B", "Type": "Computer", "OptimizeEvery": 3},
                        {"Name": "Comp C", "Type": "Computer", "OptimizeEvery": 3}])
    # with the Debug checks on (they must find nothing in a sound game, and they change nothing)
    S.config["Debug"] = True
    DBG.save_dir["dir"] = DEBUG_DIR
    for f in glob.glob(os.path.join(DEBUG_DIR, "Debug_*")):
        os.remove(f)
    DBG.pending["text"] = None
    times = []
    err = None
    try:
        for _ in range(months):
            t0 = time.time()
            G.advance_to_next_month()
            times.append(time.time() - t0)
    except Exception:
        err = traceback.format_exc()
        print(err)
    check("24 months without exceptions", err is None and G.game_date() == U.add_months([1946, 1], months) + [1])
    print("    seconds per month: first %.2f, mean %.2f, max %.2f, last %.2f; aircraft %d, routes %d" % (
        times[0], sum(times) / len(times), max(times), times[-1], len(S.aircraft), len(S.routes)))
    check("one month of a 4-airline game takes seconds, not minutes", max(times) < 60)
    ok = True
    for p in U.player_ids():
        for m in range(1, U.current_month_index()):
            st = G.monthly_statement(p, m)
            if abs(st["CashStart"] + st["OperatingProfit"] + sum(st["CashItems"].values()) - st["CashEnd"]) >= 1:
                ok = False
                print("    cash does not reconcile: %s month %d" % (p, m))
    check("cash reconciles for every airline and month", ok)
    check("computer players act (rights, aircraft, routes)",
          all(len(A.rights_of(p)) > 0 and len(A.routes_of(p)) + len([q for q in S.queue if q["Player"] == p]) > 0 for p in ("P2", "P3", "P4")))
    check("computer players ordered aircraft",
          any(x["Category"] == "AircraftPurchase" for x in S.ledger if x["Player"] in ("P2", "P3", "P4")))
    check("statistics vectors have 20 entries (build 53: depreciation; to-do 469: mail pay)", all(len(v) == 20 for rows in S.stats.values() for v in rows.values()))
    # build 32 (to-do 24): new aircraft types are announced to everyone six months ahead and when they can be ordered
    check("DC-6 announced six months ahead (July 1947) and when it can be ordered (January 1948)",
          D.type_announcements(1947, 7) == [("soon", "DC-6")] and D.type_announcements(1948, 1) == [("now", "DC-6")]
          and D.type_announcements(1947, 8) == [] and D.type_announcements(1946, 7) == [])
    ann = [m for m in S.messages if m["Player"] == "ALL" and m["Text"].startswith("New aircraft")]
    check("the July 1947 announcement went to all airlines, with speed, range and capacity",
          [m["Date"] for m in ann] == [[1947, 7, 1]] and ann[0]["Text"].startswith(
              "New aircraft coming: the DC-6 can be ordered from January 1948 (315 mph, range 3,000 miles, capacity 88 units "
              "(88 economy seats); about $") and "delivered about 9 months after ordering" in ann[0]["Text"])
    check("Bermuda is listed under B (to-do 18)", D.airport("BDA")["Name"] == "Bermuda (Hamilton)")
    print("  summary:", [(x["Airline"], round(x["Cash"]), x["Fleet"], x["Routes"]) for x in G.airline_report("All")])
    check("Debug checks found nothing wrong in 24 months of a sound game", DBG.pending["text"] is None
          and not glob.glob(os.path.join(DEBUG_DIR, "Debug_*")))
    if DBG.pending["text"]:
        print("    " + DBG.pending["text"])
    debug_checks()
    return times


def spacing_checks():
    """build 28, to-do item 1: two DC-4s on New York-Dallas-San Francisco-Dallas leave each airport half a round trip apart"""
    print("Even spacing")

    def game(spacing):
        G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in ("DFW", "SFO"):
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        for _ in range(2):
            A.create_aircraft("P1", "DC-4", [10, 80, 10], G.game_date(), "NYC")
        G.create_route("P1", ["NYC", "DFW", "SFO", "DFW"], "Periodic", "Transcon")
        G.advance_days(1)
        check("build 34: a new route spaces its aircraft evenly by default", S.routes["R0001"].get("Spacing") is True)
        if spacing:
            check("spacing switched on for a route", starts(G.set_route_spacing("P1", "R0001", True), "Route R0001"))
        else:
            G.set_route_spacing("P1", "R0001", False)
        acs = [a["Id"] for a in S.aircraft.values() if a["Owner"] == "P1"]
        for aid in acs:
            G.assign_route("P1", aid, "R0001")
        G.optimize_route_prices("P1", "R0001")
        deps = []
        orig = A.note_departure

        def rec(a, t):
            deps.append((a["Id"], a["Location"], t))
            orig(a, t)
        A.note_departure = rec
        try:
            G.advance_to_next_month()
            G.advance_to_next_month()
        finally:
            A.note_departure = orig
        nyc = sorted(t for aid, loc, t in deps if loc == "NYC")
        gaps = [y - x for x, y in zip(nyc, nyc[1:])]
        lf = [round(r["LoadFactor"], 2) for r in G.aircraft_report("P1", "LastMonth")]
        return gaps[len(gaps) // 2:], A.route_cycle_days(S.routes["R0001"], "DC-4") / len(acs), lf

    gaps, want, lf = game(True)
    print("    2 DC-4s NYC-DFW-SFO-DFW, spaced: wanted gap %.2f days, gaps between New York departures %s, load factor by aircraft %s" % (
        want, [round(g, 2) for g in gaps], lf))
    check("with spacing, departures from New York are at least half a round trip apart", gaps and min(gaps) >= want - 1e-6)
    gaps0, _, lf0 = game(False)
    print("    same without spacing: gaps %s, load factor by aircraft %s" % ([round(g, 2) for g in gaps0], lf0))
    check("without spacing, aircraft that start together fly together", min(gaps0) < want / 4)


def spacing_order_checks():
    """build 29: the aircraft of a spaced route move through each day together, in time order, so spacing no longer
    depends on the order of the fleet. Three DC-3s on New York-Pittsburgh leave each airport about twice a day
    (in build 28 two of them never flew again after the first day); six DC-4s on New York-Los Angeles stay spaced."""
    print("Even spacing on a short route and a long one")

    def game(stops, typ, starts, days, spacing=True, reverse=False):
        G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
        for code in stops[1:]:
            S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                    "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
        acs = [A.create_aircraft("P1", typ, [10, 80, 10], G.game_date(), code) for code in starts]
        G.create_route("P1", stops, "Periodic", "Spaced")
        G.advance_days(1)
        G.set_route_spacing("P1", "R0001", spacing)
        for aid in acs:
            G.assign_route("P1", aid, "R0001")
        G.advance_days(1)
        if reverse:
            S.aircraft = dict(reversed(list(S.aircraft.items())))
        deps = []
        orig = A.note_departure

        def rec(a, t):
            deps.append((a["Id"], a["Location"], t))
            orig(a, t)
        A.note_departure = rec
        d0 = U.current_day()
        try:
            G.advance_days(days)
        finally:
            A.note_departure = orig
        days_flown = {aid: sorted({math.floor(t) - d0 for x, loc, t in deps if x == aid}) for aid in acs}
        return deps, A.route_cycle_days(S.routes["R0001"], typ) / len(acs), days_flown

    def times_at(deps, code):
        return sorted(t for aid, loc, t in deps if loc == code)

    def smallest_gap(deps, code):
        ts = times_at(deps, code)
        return min(y - x for x, y in zip(ts, ts[1:]))

    deps, want, flown = game(["NYC", "PIT"], "DC-3", ["NYC"] * 3, 14)
    print("    3 DC-3s NYC-PIT, spaced: wanted gap %.2f h; smallest gap New York %.2f h, Pittsburgh %.2f h; departures per day %.1f; days flown by aircraft %s" % (
        24 * want, 24 * smallest_gap(deps, "NYC"), 24 * smallest_gap(deps, "PIT"), len(deps) / 14.0, [len(d) for d in flown.values()]))
    check("with spacing, each of three DC-3s on New York-Pittsburgh flies every day", all(d == list(range(14)) for d in flown.values()))
    check("... and they leave each airport at least a third of a round trip apart",
          min(smallest_gap(deps, "NYC"), smallest_gap(deps, "PIT")) >= want - 1e-6)
    deps0 = game(["NYC", "PIT"], "DC-3", ["NYC"] * 3, 14, spacing=False)[0]
    print("    same without spacing: smallest gap New York %.2f h; departures per day %.1f" % (24 * smallest_gap(deps0, "NYC"), len(deps0) / 14.0))
    # two start in New York and one in Pittsburgh: the same departure times whichever aircraft the fleet lists first
    deps, want, flown = game(["NYC", "PIT"], "DC-3", ["NYC", "NYC", "PIT"], 14)
    deps_r = game(["NYC", "PIT"], "DC-3", ["NYC", "NYC", "PIT"], 14, reverse=True)[0]
    check("the order of the fleet makes no difference to when the spaced aircraft leave",
          all(len(times_at(deps, c)) == len(times_at(deps_r, c)) and
              all(abs(x - y) < 1e-9 for x, y in zip(times_at(deps, c), times_at(deps_r, c))) for c in ("NYC", "PIT")) and
          all(d == list(range(14)) for d in flown.values()))
    deps, want, flown = game(["NYC", "LAX"], "DC-4", ["NYC"] * 6, 20)
    print("    6 DC-4s NYC-LAX, spaced: wanted gap %.2f h; smallest gap New York %.2f h, Los Angeles %.2f h; days flown by aircraft %s" % (
        24 * want, 24 * smallest_gap(deps, "NYC"), 24 * smallest_gap(deps, "LAX"), [len(d) for d in flown.values()]))
    check("with spacing, six DC-4s on New York-Los Angeles leave each airport at least a sixth of a round trip apart",
          min(smallest_gap(deps, "NYC"), smallest_gap(deps, "LAX")) >= want - 1e-6)
    check("... and each of them flies every day after the first", all(set(range(1, 20)) <= set(d) for d in flown.values()))
    # build 33b: a route that calls at New York twice per trip; spaced per airport, New York let out only half the
    # departures it needed and the last aircraft in the queue there never left (Richard's game: 2 of 5 DC-3s idle)
    deps, want, flown = game(["NYC", "BOS", "NYC", "PIT"], "DC-3", ["NYC"] * 5, 14)
    print("    5 DC-3s NYC-BOS-NYC-PIT, spaced: departures by aircraft %s; days flown by aircraft %s" % (
        [sum(1 for x in deps if x[0] == aid) for aid in flown], [len(d) for d in flown.values()]))
    check("with spacing, each of five DC-3s on a route calling at New York twice flies every day after the first two",
          all(set(range(2, 14)) <= set(d) for d in flown.values()))
    deps0 = game(["NYC", "LAX"], "DC-4", ["NYC"] * 6, 20, spacing=False)[0]
    print("    same without spacing: smallest gap New York %.2f h" % (24 * smallest_gap(deps0, "NYC")))
    check("without spacing, the six DC-4s leave New York together", smallest_gap(deps0, "NYC") < want / 4)


# the order of each month's draft for the tests' seed (12345) and airlines P1-P4 (P4 inactive), January to December
# 1946; RunTests.wl checks the Wolfram version against the same list
DRAFT_ORDERS_12345 = ["P2 P3 P1", "P2 P3 P1", "P2 P3 P1", "P1 P3 P2", "P3 P2 P1", "P3 P2 P1",
                      "P2 P1 P3", "P1 P2 P3", "P2 P1 P3", "P3 P1 P2", "P3 P2 P1", "P2 P1 P3"]


def draft_checks():
    """build 29 (to-do 14): on the first day of each month the airlines take turns buying landing rights, in a new
    random order each month; a human's purchase queued on the 1st is made at its turn"""
    print("Landing-rights draft")
    from airlinesim import ai as AI
    G.new_game(players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Rival", "Type": "Human"},
                        {"Name": "Comp", "Type": "Computer"}, {"Name": "Idle", "Type": "Inactive"}])
    orders = [A.draft_order(m) for m in range(1, 25)]
    print("    draft orders Jan-Dec 1946: " + " | ".join(" ".join(o) for o in orders[:12]))
    check("each month's order lists every active airline once (not the inactive one)", all(sorted(o) == ["P1", "P2", "P3"] for o in orders))
    check("all six orders of three airlines turn up in two years", len(set(map(tuple, orders))) == 6)
    check("the orders for the tests' seed (the same in both versions)", [" ".join(o) for o in orders[:12]] == DRAFT_ORDERS_12345)
    S.config["RandomSeed"] = 777
    other = [A.draft_order(m) for m in range(1, 25)]
    S.config["RandomSeed"] = 12345
    check("another seed gives other orders, the same seed the same ones", other != orders and [A.draft_order(m) for m in range(1, 25)] == orders)

    def one_slot_left(code):
        # the inactive airline holds one of the two slots
        S.rights["X" + code] = {"Id": "X" + code, "Player": "P4", "Airport": code, "Price": 0.0,
                                "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}

    def told(p, text):
        return any(m["Player"] == p and text in m["Text"] for m in S.messages)

    # build 47 (to-do 105): the computer's pick comes from its policy's Expand by range (expand_pick)
    from airlinesim import policyrights as POLR
    choose = POLR.expand_pick
    try:
        POLR.expand_pick = lambda p: ("BOS", "test")      # the computer airline wants Boston
        # January: Rival, Comp, Tester. Both humans pick Boston, where one slot is left
        one_slot_left("BOS")
        r1, r2 = G.buy_landing_rights("P1", "BOS"), G.buy_landing_rights("P2", "BOS")
        check("on the 1st both humans may pick the last slot (a pick holds no slot until the draft)",
              starts(r1, "Queued") and starts(r2, "Queued") and "today's draft" in r1 and A.slots_used("BOS") == 1)
        G.advance_days(1)
        check("the airline first in the draft gets it", A.rights_held_q("P2", "BOS") and not A.rights_held_q("P1", "BOS")
              and not A.rights_held_q("P3", "BOS"))
        check("the human who missed out is told who took the slot", told("P1", "Landing rights at BOS not bought: the last slot went to Rival"))
        check("277: a purchase lost in the draft itself is kept for the alert on every page (naive-bot check of 74d)",
              [x["Airport"] for x in S.players["P1"].get("RightsLost", [])] == ["BOS"])
        check("every airline is told the order and the picks",
              told("ALL", "Landing-rights draft for Jan 1946: 1. Rival: BOS; 2. Comp: no purchase; 3. Tester: no purchase (BOS was full)."))
        r = G.buy_landing_rights("P1", "MSY")
        check("... and may buy elsewhere later in the month, at the end of that day", starts(r, "Queued") and "draft" not in r
              and A.slots_used("MSY") == 1)
        G.advance_days(1)
        check("... which it does", A.rights_held_q("P1", "MSY"))
        # May: Comp, Rival, Tester. The computer airline takes the last slot at Los Angeles before Tester's turn
        while G.game_date() != [1946, 5, 1]:
            G.advance_to_next_month()
        one_slot_left("LAX")
        POLR.expand_pick = lambda p: ("LAX", "test")
        G.buy_landing_rights("P1", "LAX")
        G.advance_days(1)
        check("a computer airline earlier in the draft takes the last slot", A.rights_held_q("P3", "LAX") and not A.rights_held_q("P1", "LAX")
              and told("P1", "Landing rights at LAX not bought: the last slot went to Comp"))
        # August: Tester, Rival, Comp. Tester's pick comes first; a selection left open does not hold up the draft
        while G.game_date() != [1946, 8, 1]:
            G.advance_to_next_month()
        one_slot_left("DFW")
        POLR.expand_pick = lambda p: ("DFW", "test")
        G.buy_landing_rights("P1", "DFW")
        G.begin_airport_selection("P2")
        G.advance_days(1)
        check("a human first in the draft gets the last slot before the computer airline",
              A.rights_held_q("P1", "DFW") and not A.rights_held_q("P3", "DFW"))
        check("a selection left open is closed by the draft", S.locks["Selection"] is None)
        # October: Comp, Tester, Rival. Rival queues before Tester, but the purchases are made in draft order
        while G.game_date() != [1946, 10, 1]:
            G.advance_to_next_month()
        POLR.expand_pick = lambda p: ("PIT", "test")
        G.buy_landing_rights("P2", "SEA")
        G.buy_landing_rights("P1", "DEN")
        n = len(S.rights)
        G.advance_days(1)
        new = [r for r in S.rights.values()][n:]
        check("purchases are made at the end of the day in draft order, not in the order they were queued",
              [(r["Player"], r["Airport"]) for r in new] == [("P3", "PIT"), ("P1", "DEN"), ("P2", "SEA")])
    finally:
        POLR.expand_pick = choose


def route_change_checks():
    """build 28: a new route takes effect where the old one meets it; no new tickets on the way; bumped passengers
    get their whole fare back; routes that do not meet send the aircraft to the start of its route"""
    ac = [a for a in S.aircraft.values() if a["Route"] == "R0001"][0]["Id"]
    for code in ("BOS",):
        S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    G.create_route("P1", ["LON", "PAR"], "Periodic", "Channel")
    G.create_route("P1", ["NYC", "BOS"], "Periodic", "Shuttle")
    G.advance_days(1)
    a = S.aircraft[ac]
    check("an aircraft on a route can join any route its route still reaches", "LON" in A.joinable_airports(a) and "PAR" in A.joinable_airports(a))
    # wait until it is on the ground away from London and Paris, so that it has to fly on to reach the new route
    for _ in range(10):
        if a["Status"] != "Flying" and a["Location"] not in ("LON", "PAR"):
            break
        G.advance_days(1)
    G.assign_route("P1", ac, "R0002")
    seen = []
    orig = SIM.depart_aircraft

    def watch(aid, t):
        dep = orig(aid, t)
        if aid == ac and isinstance(dep, dict) and S.aircraft[aid].get("NextRoute"):
            seen.append(len(dep["Markets"]) + len(SIM.with_connection_offers(dict(dep))["Conn"]))
        return dep
    SIM.depart_aircraft = watch
    try:
        G.advance_days(1)
        check("a route change away from the new route waits for the first airport of it",
              a["NextRoute"] == "R0002" and a["Route"] == "R0001" and "R0002" in a["Note"])
        for _ in range(6):
            if a["Route"] == "R0002":
                break
            G.advance_days(1)
    finally:
        SIM.depart_aircraft = orig
    check("... and switches there", a["Route"] == "R0002" and a["Location"] in ("LON", "PAR") and a["NextRoute"] == "")
    check("no new tickets are sold on the way", seen != [] and set(seen) == {0})
    check("passengers left on board are all bound for the new route", all(o["Dest"] in ("LON", "PAR") for o in a.get("Onboard", [])))
    cash = S.players["P1"]["Cash"]
    a["Onboard"] = a.get("Onboard", []) + [{"Dest": "NYC", "Load": [0.0, 3.0, 0.0], "Rev": [[0.0, 60.0, 0.0]], "Orig": "LON",
                                            "Booked": [0.0, 100.0, 0.0]}]
    refund = A.bump_passengers(ac, A.route_ahead(S.routes["R0002"], a["Pos"]), "test")
    check("bumped passengers get their whole fare back (what was booked; the rest is never booked)",
          refund == 100.0 and abs(S.players["P1"]["Cash"] - (cash - 100.0)) < 1e-6 and all(o["Dest"] != "NYC" for o in a["Onboard"]))
    st = G.monthly_statement("P1", U.current_month_index())
    check("cash still reconciles after a refund", abs(st["CashStart"] + st["OperatingProfit"] + sum(st["CashItems"].values()) - S.players["P1"]["Cash"]) < 1)
    G.assign_route("P1", ac, "R0003")
    G.advance_days(1)
    check("a route that does not meet the old one: the aircraft heads for the start of its route",
          a["StopAt"] == "LON" and a["Route"] == "R0002" or (a["Route"] == "" and a["Location"] == "LON")
          or any(x["Action"] == "AssignRoute" for x in a["Pending"]))
    for _ in range(6):
        if a["Route"] != "R0002":
            break
        G.advance_days(1)
    # build 75e (to-do 393): at the stop it takes a repositioning flight to the route chosen (before, it stood idle there)
    rep = S.routes.get(a["Route"], {})
    check("... stops there and takes a repositioning flight to the new route (%s %s)" % (a["Route"], a.get("Note")),
          a["Route"] != "R0002" and (a["Route"] == "R0003" or (rep.get("Reposition") and rep["Airports"][0] == "LON")
                                     or any(q["Action"] == "AssignRoute" and q["Args"].get("Route") == "R0003" for q in S.queue)))


def debug_checks():
    """each Debug check fires on a fault planted in the smoke game's final state, and a failure saves, logs and stops"""
    print("Debug checks")
    base = copy.deepcopy({k: S.get_part(k) for k in ("players", "aircraft", "routes", "counters", "clock")})

    def restore():
        for k, v in base.items():
            S.set_part(k, copy.deepcopy(v))

    def fires(name, check_kind, plant):
        restore()
        plant()
        found = DBG.run_checks()
        check("Debug check fires: " + name, any(x["Check"] == check_kind for x in found))
    check("Debug checks: nothing wrong before planting faults", DBG.run_checks() == [])
    ac = next(a for a in S.aircraft.values() if a["Owner"] == "P2")
    rid = next(r for r in S.routes if S.routes[r]["Owner"] == "P2")
    fires("cash that does not match the books", "cash", lambda: S.players["P2"].__setitem__("Cash", S.players["P2"]["Cash"] + 250.0))
    fires("more on board than the seats", "loads", lambda: S.aircraft[ac["Id"]].__setitem__(
        "Onboard", [{"Dest": "ATL", "Load": [0.0, ac["Seats"][1] + 5.0, 0.0], "Rev": [], "Orig": "ATL"}]))
    fires("a negative fare", "prices", lambda: S.routes[rid]["Prices"].__setitem__(0, [-1.0, 50.0, 20.0]))
    fires("a seat split that is not whole numbers", "whole numbers", lambda: S.aircraft[ac["Id"]].__setitem__("Split", [10.0, 80, 10]))
    fires("a day that is not a whole number", "whole numbers", lambda: S.clock.__setitem__("Day", float(S.clock["Day"])))
    fires("an aircraft of an unknown airline", "references", lambda: S.aircraft[ac["Id"]].__setitem__("Owner", "P9"))
    fires("a counter behind the ids in use", "ids", lambda: S.counters.__setitem__("Aircraft", 1))
    fires("an aircraft position off its route", "aircraft", lambda: S.aircraft[ac["Id"]].__setitem__("Pos", 99))
    # the whole path: a fault, one more day, a save, the log and the stop
    restore()
    S.players["P2"]["Cash"] += 250.0
    SIM.advance_one_day()
    saves = glob.glob(os.path.join(DEBUG_DIR, "Debug_*_clock.json"))
    check("a failed Debug check saves the game as Debug_YYYY_MM_DD", len(saves) == 1)
    U.flush_log()
    with open(U.log_file(), encoding="utf-8") as f:
        tail = f.read()[-20000:]
    check("... writes the problems and the latest log lines to the log", "| DEBUG |   cash | P2 |" in tail and "latest log lines" in tail)
    text = DBG.take_pending()
    check("... and asks for the clock to stop", text is not None and text.startswith("Debug: ") and "cash" in text)
    if saves:
        name = os.path.basename(saves[0])[:-len("_clock.json")]
        check("the Debug save loads", starts(SL.load_game(name, DEBUG_DIR), "Loaded"))
    S.config["Debug"] = False
    SIM.advance_one_day()
    check("with Debug off nothing is checked", DBG.pending["text"] is None)


def web_checks():
    print("Web server")
    from airlinesim import web
    web.RUN_WAIT = 600          # build 49: a clock button waits for its run here, so each step below sees the day it asked for
    srv = web.make_server("127.0.0.1", 0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = "http://127.0.0.1:%d" % port
    started = time.strftime("%Y-%m-%d %H:%M:%S")

    def get(path):
        with urllib.request.urlopen(base + path, timeout=120) as r:
            return r.status, r.read().decode("utf-8")

    def post(path, data):
        req = urllib.request.Request(base + path, data=urllib.parse.urlencode(data, doseq=True).encode())
        with urllib.request.urlopen(req, timeout=300) as r:   # follows the 303 redirect
            return r.status, r.read().decode("utf-8")

    def good(st_body):
        st, body = st_body
        return st == 200 and "Traceback" not in body and "Internal error" not in body and 'class="status bad"' not in body
    try:
        # to-do 258 (Richard 12 Nov 2026): the start page asks the way to play at every start of the program, the last
        # choice marked; once asked, the pages open as usual
        from airlinesim import ways as WY
        old_way, old_ui = WY.chosen(), web.UI.get("way")
        web.ASK_WAY, web.WAY_ASKED["run"], web.WAY_ASKED["pressed"] = True, False, False
        WY.set_way("classic")
        web.UI["way"] = "classic"
        try:
            a, b = get("/")[1], get("/routes")[1]
            # to-do 549 (Richard 21 Dec 2026): Settings opens before a way to play is chosen (as Game Admin), not greyed out
            adm0 = web.UI.get("admin")
            s549 = post("/action", {"do": "act_as", "p": "ADMIN", "back": "/settings"})[1]
            s549k = get("/settings")[1]
            # to-do 549: in Classic, the Game Admin's Save changes to this game works (it was refused as Analytical Tool only)
            web.WAY_ASKED["pressed"] = True
            web.UI["admin"] = True
            from airlinesim import fleet as A549
            mf0 = A549.max_fleet("P1")
            r549 = web.do_action({"do": "settings_game", "g:MaxFleetSize": str(mf0 + 7)})
            mf1 = A549.max_fleet("P1")
            web.do_action({"do": "settings_game", "g:MaxFleetSize": str(mf0)})
            web.WAY_ASKED["pressed"] = False
            web.UI["admin"] = adm0
            check("549: in Classic the Game Admin's Save changes to this game changes MaxFleetSize (not refused)",
                  mf1 == mf0 + 7 and A549.max_fleet("P1") == mf0)
            check("549: before a way to play is chosen, Settings (as Game Admin) is not greyed out and opens the Settings page",
                  "wayok" in a and "Save changes to this game" in s549 and "Which way do you want to play?" not in s549
                  and "Rejected: choose a way to play first" not in s549k and "MaxFleetSize" in s549k)
            d0 = SIM.game_date()
            st_adv = post("/action", {"do": "advance", "days": "1", "back": "/way"})
            refused = get("/way")[1]
            same_day = SIM.game_date() == d0
            post("/action", {"do": "set_way", "way": "classic", "back": "/game"})
            c = get("/")[1]
            check("258: a program started again with Classic chosen opens on Which way do you want to play?, Classic marked",
                  "Which way do you want to play?" in a and "Last time you chose Classic" in a)
            check("415: until a way is pressed the clock buttons, Find and the pages are greyed out with a written note",
                  'hsteps wayoff' in a and "choose a way to play first" in a and '<nav class="off">' in a)
            check("415: a page opened from the greyed menu keeps the question and says why",
                  "Which way do you want to play?" in b and "Rejected: choose a way to play first" in b)
            check("415: Next day before a way is pressed is refused with a message and plays no day",
                  same_day and "Rejected: choose a way to play first" in refused and st_adv[0] in (200, 303))
            check("258/415: once a way is pressed the next page is the Game page, not greyed out",
                  "Which way do you want to play?" not in c and 'id="way"' not in c and "hsteps wayoff" not in c)
        finally:
            web.WAY_ASKED["pressed"] = True
            web.ASK_WAY = False
            WY.set_way(old_way)
            web.UI["way"] = old_ui
        # build 88 (Richard 27 Nov 2026): Settings and Compare cores stay in the Utilities menu while acting as a player of
        # the Enhanced Game; choosing one switches to Game Admin and opens the page
        old_way, old_admin = WY.chosen(), web.UI.get("admin")
        WY.set_way("enhanced")
        web.UI["admin"] = False
        try:
            g = get("/game")[1]
            post("/action", {"do": "act_as", "p": "ADMIN", "back": "/settings#cores"})
            now_admin = bool(web.UI.get("admin"))
            st = get("/settings")[1]
            check("88: acting as a player of the Enhanced Game, the Utilities menu still lists Settings and Compare cores, "
                  "marked as Game Admin's; choosing one makes you Game Admin and the Settings page opens with its engine (and the "
                  "engine cores when the C++ engine plays)",
                  "Settings (as Game Admin)" in g and "Compare cores (as Game Admin)" in g and now_admin
                  and "<b>Engine: " in st and ('id="cores"' in st) == (__import__("airlinesim.cppengine", fromlist=["x"]).status()["plays"] == "C++"))
        finally:
            WY.set_way(old_way)
            web.UI["admin"] = old_admin
        check("new game via the form", good(post("/action", {"do": "new_game", "home": "ATL", "end": "2010",
                                                             "name1": "Me", "type1": "Human", "name2": "Comp", "type2": "Computer",
                                                             "name3": "C3", "type3": "Computer", "name4": "C4", "type4": "Inactive"})))
        # both computers may want the same airport in the first draft and take its two slots (in build 30 both want
        # New York): buy rights at one they don't want
        from airlinesim import policyrights as POLR
        want = {(POLR.expand_pick(p) or ("",))[0] for p in ("P2", "P3")}
        town = next(c for c in ("NYC", "WAS", "CHI", "MIA") if c not in want)
        check("buy landing rights", good(post("/action", {"do": "buy_rights", "code": town, "page": "airports"})))
        st, body = get("/airports")
        check("Airports page shows this month's draft order, and that a purchase queued on the 1st waits for its turn",
              "Draft: on the 1st of each month the airlines buy landing rights in a new random order. A purchase you queue today is made at your turn" in body
              and "%s</option></select>" % D.airport_label(town) in body)
        check("order an aircraft", good(post("/action", {"do": "buy_aircraft", "type": "DC-3", "f": "10", "e": "80", "c": "10", "page": "fleet"})))
        # build 67a (to-do 218): the first clock button with a human airline on policy Off asks first
        st, body = post("/action", {"do": "advance", "days": "month", "page": "game"})
        check("218: the first clock button with Me on policy Off does not start the game; it asks (Choose a policy / "
              "Play it by hand)", good((st, body)) and S.clock["Date"] == [1946, 1, 1] and not SIM.started_q()
              and 'id="startask"' in body and "Me has no policy (Off)" in body and 'href="/policy"' in body
              and 'value="start_by_hand"' in body)
        st, body = post("/action", {"do": "start_by_hand", "page": "game"})
        check("advance 1 month (218: Play it by hand starts the game with the month the button asked for, and asks no more)",
              good((st, body)) and S.clock["Date"] == [1946, 2, 1] and SIM.started_q() and 'id="startask"' not in body
              and S.clock.get("PolicyOffOK") is True)
        check("create a route", good(post("/action", {"do": "create_route", "type": "Periodic", "name": "Test",
                                                      "stop1": "ATL", "stop2": town, "page": "routes"})))
        check("advance 1 day", good(post("/action", {"do": "advance", "days": "1", "page": "game"})))
        rid = A.routes_of("P1")[0]["Id"] if A.routes_of("P1") else "R0001"
        check("assign route", good(post("/action", {"do": "assign_route", "aircraft": "AC0001", "route": rid, "page": "fleet"})))
        check("optimize prices", good(post("/action", {"do": "optimize_route", "route": rid, "page": "routes"})))
        check("advance 7 days", good(post("/action", {"do": "advance", "days": "7", "page": "game"})))
        check("set prices", good(post("/action", {"do": "set_prices", "route": rid, "p_0_0": "60", "p_0_1": "30", "p_0_2": "20",
                                                  "p_1_0": "60", "p_1_1": "30", "p_1_2": "20", "page": "routes"})))
        check("advance N days", good(post("/action", {"do": "advance", "days": "n", "n": "30", "page": "game"})))
        check("save game", good(post("/action", {"do": "save", "name": "WebTest", "page": "game"})))
        check("load game", good(post("/action", {"do": "load", "name": "WebTest", "page": "game"})))
        pages = ["/", "/game", "/airports", "/airports?all=1&sort=Growth", "/fleet", "/routes", "/routes?route=" + rid,
                 "/routes?route=" + rid + "&compare=1&connedit=1", "/map", "/map?region=Europe", "/map?region=around&center=ATL&radius=1000&who=me",
                 "/reports", "/reports?report=Statement", "/reports?report=Routes&period=All", "/reports?report=Airlines",
                 "/reports?report=Aircraft", "/reports?report=History", "/reports?report=Ledger", "/airlines", "/airlines?p=P2",
                 "/auctions", "/tracking", "/messages", "/log", "/nosuchpage"]
        for pg in pages:
            try:
                res = get(pg)
                check("GET %s" % pg, good(res) if pg != "/nosuchpage" else res[0] == 200)
            except urllib.error.HTTPError as e:
                check("GET %s (HTTP %d)" % (pg, e.code), pg == "/nosuchpage" and e.code == 404)
        st, body = get("/game")
        check("Game page shows the build number", "Program build" in body and G.BUILD in body)
        # to-do 543 (Richard 13 Dec 2026): the long notes on how passengers are settled behind an [Explanation] button
        fx = body[body.find('<h2 id="flow">'):body.find('<h2 id="beep">')]
        check("543: How passengers are settled keeps its long notes behind an [Explanation] button, without 'as the game always has'",
              'data-x="flow_expl"' in fx and fx.find("Day by day (the default)") > fx.find('id="flow_expl"') > 0
              and "as the game always has" not in body)
        st, body = get("/reports?report=Routes&period=ThisMonth")
        check("build 34: the Routes report no longer has the demand table (it is in each route's details window)",
              "<h3>Demand by trip</h3>" not in body and "details window" in body)
        rid0 = sorted(S.routes)[0]
        st, body = get("/route_details?route=%s&period=ThisMonth" % rid0)
        check("a route's details window shows its demand by trip, explained", "Demand by trip" in body and "Stayed home" in body)
        st, body = get("/map")
        check("map page has an SVG with route lines", "<svg" in body and "<polyline" in body)
        check("map page explains the airport dots", "landing rights usable" in body and "bought, not usable yet" in body)
        # build 32: one line per route in the Routes report, legs on request (to-do 19)
        st, body = get("/reports?report=Routes&period=All")
        check("Routes report shows one line per route by default", "<th>Airports</th>" in body and "<th>Leg</th>" not in body
              and len(G.route_summary_report("P1", "All")) == len(A.routes_of("P1")))
        check("each route line opens its details in one reused window, also by double click",
              'href="/route_details?route=%s&amp;period=All" class="pop" data-win="routedetails"' % rid in body and "addEventListener('dblclick'" in body)
        st, body = get("/route_details?route=%s&period=All" % rid)
        check("route details window shows that route's legs and demand", good((st, body)) and "<th>Leg</th>" in body
              and "Demand by trip" in body and "Close</button>" in body)
        check("route lines add up to the leg lines", abs(sum(x["Revenue"] for x in G.route_summary_report("P1", "All"))
                                                      - sum(x["Revenue"] for x in G.route_report("P1", "All"))) < 0.01)
        # aircraft without a usable route are shown on every page until there are none (to-do 20)
        ac = A.aircraft_of("P1")[0]
        st, body = get("/fleet")
        check("no warning while every aircraft has a route", "without a usable route" not in body)
        old = ac["Route"]
        ac["Route"] = ""
        st, body = get("/routes")
        al = body[body.find("1 aircraft without a usable route</a>: "):]
        al = al[:al.find("</div>")]
        check("warning on every page for an aircraft without a route; build 74zb (Richard): its id opens its window",
              al and ("aircraft_details?aircraft=" + ac["Id"]) in al and (">" + ac["Id"] + "</a> at ") in al)
        ac["Route"] = old
        # a route can be deleted only when no aircraft flies it (to-do 21)
        check("Routes page offers no delete for a route with aircraft", "A route can be deleted once no aircraft is assigned" in get("/routes")[1])
        # map: aircraft counts on and off (to-do 23)
        # build 52 (to-do 121): the count is the number alone, in a text mark carrying data-rc
        check("map shows aircraft counts by default", "data-rc=" in get("/map?region=World&who=me")[1])
        check("map hides aircraft counts when unticked", "data-rc=" not in get("/map?region=World&who=me&cf=1")[1])
        check("map shows aircraft counts when ticked", "data-rc=" in get("/map?region=World&who=me&cf=1&counts=1")[1])
        # batch A: sorting the Airports page, remembered Fleet defaults, click an aircraft to choose it
        for srt in ("Name", "Code", "Growth", "Distance"):
            for hs in ("Name", "Code", "Growth", "Distance", "Usable"):
                check("GET /airports sort=%s hsort=%s" % (srt, hs), good(get("/airports?all=1&sort=%s&hsort=%s&from=DFW" % (srt, hs))))
        from airlinesim import web as W
        codes = ["NYC", "ATL", "LAX", "DFW", "CHI"]
        check("sort airports by code", W.sort_airports(codes, "Code", "ATL") == sorted(codes))
        byd = W.sort_airports(codes, "Distance", "ATL")
        check("sort airports by distance from ATL", byd[0] == "ATL" and [U.distance("ATL", c) for c in byd] == sorted(U.distance("ATL", c) for c in codes))
        byg = W.sort_airports(codes, "Growth", "ATL")
        check("sort airports by growth, fastest first", [D.airport_growth(c) for c in byg] == sorted((D.airport_growth(c) for c in codes), reverse=True))
        check("sort airports by date usable (home base first)",
              W.sort_airports(["NYC", "ATL", "LAX"], "Usable", "ATL", {"NYC": [1950, 3, 1], "LAX": [1950, 2, 1]}) == ["ATL", "LAX", "NYC"])
        st, body = get("/airports?sort=Distance&from=DFW")
        # build 105 (to-do 520): the price first, the miles without "from DFW" (the Distances from box says it once)
        check("for-sale list sorted by distance shows the price, then the miles", " mi  market " in body and "mi from DFW" not in body)
        check("rights post returns to the same sorting", 'name="back" value="/airports?sort=Distance' in body)
        # remembered even if the order is refused (here perhaps for lack of cash): the choice is what the page keeps
        post("/action", {"do": "buy_aircraft", "type": "DC-4", "f": "10", "e": "80", "c": "10", "back": "/fleet"})
        check("ordering remembers the type", A.remembered_choice("P1", "LastType") == "DC-4")
        st, body = get("/fleet")
        check("fleet page defaults to the type last ordered", re.search(r'<option value="DC-4" data-warn="[^"]*"[^>]* selected>', body) is not None)
        # build 34 (to-do 26): the Fleet page has no assignment form; an aircraft's id opens its own window with its actions
        check("fleet page: aircraft ids open the aircraft's window, no assignment form",
              'href="/aircraft_details?aircraft=AC0001"' in body and 'data-role="route"' not in body and "Routes and seats" not in body)
        st, body = get("/aircraft_details?aircraft=AC0001")
        check("aircraft window: assign, take off route, refit and sell", all(x in body for x in (
            'value="assign_route"', 'value="unassign"', 'value="refit"', 'name="do" value="sell_aircraft"')))
        check("aircraft window: the route assigned last is the default", re.search(r'<option value="%s" selected>' % rid, body) is not None)
        check("aircraft window: only routes it can join are listed", all(
            ('<option value="%s"' % r["Id"]) not in body for r in A.routes_of("P1")
            if not set(A.joinable_airports(S.aircraft["AC0001"])) & set(r["Airports"])))
        check("the aircraft window's form is not refilled by the browser", 'class="card" autocomplete="off"' in body)
        st, body = post("/action", {"do": "assign_route", "aircraft": "AC0001", "route": rid, "back": "/aircraft_details?aircraft=AC0001&saved=1"})
        check("after Assign the window shows the result and reloads the game window", "window.opener" in body and
              ("Queued" in body or "already" in body.lower()) and A.remembered_choice("P1", "LastRoute") == rid)
        check("another airline's aircraft has no window", "is not one of" in get("/aircraft_details?aircraft=NOSUCH")[1])
        # build 34 (to-do 22): the Game Admin looks at any airline, computers and bankrupt ones too, and plays none
        post("/action", {"do": "act_as", "p": "ADMIN", "back": "/game"})
        others = [x for x in U.player_ids() if x != "P1"]
        post("/action", {"do": "admin_view", "p": others[0], "back": "/fleet"})
        ok_pages = all(good(get("/" + pg)) for pg, _ in W.PAGES if pg != "log")
        st, body = get("/fleet")
        check("Game Admin: every page shows the airline chosen under Viewing", ok_pages and "Game Admin: you are looking at" in body
              and U.player_name(others[0]) in body)
        check("Game Admin: buttons that play an airline are refused",
              "Game Admin only looks" in post("/action", {"do": "buy_aircraft", "type": "DC-3", "f": "0", "e": "100", "c": "0", "back": "/fleet"})[1])
        post("/action", {"do": "act_as", "p": "P1", "back": "/game"})
        check("choosing an airline under Acting as ends the Game Admin view", not W.admin_q() and W.ensure_player() == "P1")
        # build 34 (to-do 25): Export to Claude writes the summary inside the game folder (here a scratch folder)
        import airlinesim.claude_export as CE
        saved_dir, saved_show = CE.EXPORT_DIR, CE.show_in_file_manager
        CE.EXPORT_DIR = tempfile.mkdtemp()
        CE.show_in_file_manager = lambda path: ""
        try:
            st, body = get("/game")
            check("Game page has the Export to Claude panel", 'value="export_claude"' in body and "navigator.clipboard" in body)
            check("... with instructions for the app and the browser and no thread link box (build 37)",
                  "Claude app or in claude.ai in a browser" in body and 'name="link"' not in body)
            CE.show_in_file_manager = lambda path: ""      # no Explorer or file manager window opened by the tests
            st, body = post("/action", {"do": "export_claude", "question": "Why is my airline losing money?", "back": "/game#claude"})
            files = os.listdir(CE.EXPORT_DIR)
            text = open(os.path.join(CE.EXPORT_DIR, files[0]), encoding="utf-8").read() if files else ""
            check("Export to Claude writes one summary with the question and every airline", len(files) == 1 and
                  "Why is my airline losing money?" in text and all(U.player_name(x) in text for x in U.player_ids() if S.players[x]["Type"] != "Inactive"))
            check("the exported question is remembered and the status says where the file is",
                  W.UI.get("claude_exported") == "Why is my airline losing money?" and "Written " in body and "paste the question" in body)
            st, body = get("/game")
            check("the Game page knows the exported question (Start new game clears it without asking)",
                  'var exported="Why is my airline losing money?"' in body and "It hasn't been exported" in body)
        finally:
            CE.EXPORT_DIR, CE.show_in_file_manager = saved_dir, saved_show
        # ticking a route (or, in the details window, an aircraft) on the Tracking page is enough to trace it
        post("/action", {"do": "tracking", "rt_" + rid: "1", "per_day": "3", "back": "/tracking"})
        check("ticking a route switches flight traces on", TR.tracking_settings()["Flights"] and TR.tracking_settings()["Routes"] == [rid])
        post("/action", {"do": "track_aircraft", "ac_AC0001": "1", "back": "/track_aircraft?saved=1"})
        check("ticking an aircraft in its window traces it too, and keeps the route", TR.tracking_settings()["Aircraft"] == ["AC0001"]
              and TR.tracking_settings()["Routes"] == [rid])
        st, body = get("/tracking")
        check("tracking form saves itself on every change", 'onchange="this.submit()"' in body and 'name="rt_%s" value="1" checked' % rid in body)
        st, body = get("/track_aircraft?saved=1")
        check("the aircraft window shows the tick and reloads the game window", 'name="ac_AC0001" value="1" checked' in body and "window.opener" in body)
        post("/action", {"do": "tracking", "per_day": "3", "back": "/tracking"})
        check("unticking the route keeps the single aircraft", TR.tracking_settings()["Flights"] and TR.tracking_settings()["Routes"] == [])
        post("/action", {"do": "tracking", "rt_" + rid: "1", "per_day": "3", "back": "/tracking"})
        post("/action", {"do": "untrace_all", "back": "/tracking"})
        check("Clear all flights unticks every route and aircraft", not TR.tracking_settings()["Flights"] and TR.tracking_settings()["Aircraft"] == []
              and TR.tracking_settings()["Routes"] == [])
        for pg in ("/trace?id=nosuch", "/person?id=nosuch", "/travellers", "/track_aircraft"):
            check("GET %s (details window)" % pg, good(get(pg)))
        # landing rights, slots and routes to delete are never chosen in advance
        st, body = get("/airports")
        check("buying landing rights starts at 'choose an airport'", re.search(r'<select name="code" [^>]*><option value="">choose an airport</option>', body) is not None)
        st, body = get("/routes")
        # (build 32: the box lists only routes with no aircraft, so take the aircraft off for a moment)
        old = ac["Route"]
        ac["Route"] = ""
        st, body = get("/routes")
        ac["Route"] = old
        check("deleting a route starts at 'choose' and offers only routes with no aircraft",
              'Delete a route with no aircraft <select name="route" ><option value="">choose</option><option value="%s">' % old in body)
        check("an unchosen route is not deleted", "Choose a route first" in post("/action", {"do": "delete_route", "route": "", "back": "/routes"})[1])
        # text size and the settings kept between runs
        post("/action", {"do": "font", "d": "1", "back": "/game"})
        st, body = get("/game")
        check("A+ makes the text larger", "body { font-size:16px; }" in body and W.UI["font"] == 16)
        with open(W.SETTINGS_FILE, encoding="utf-8") as fh:
            kept = json.load(fh)
        check("settings kept between runs: player, text size, page choices", kept["player"] == "P1" and kept["font"] == 16 and "report=Routes" in kept["pages"].get("reports", ""))
        W.UI["font"] = 14
        W.load_settings()
        check("settings are read back at start", W.UI["font"] == 16)
        post("/action", {"do": "font", "d": "-1", "back": "/game"})
        # details windows: kept open by default (each link a new window), or one window reused
        st, body = get("/game")
        check("details windows stay open by default", W.UI["keepwin"] is True and 'data-keepwin="1"' in body)
        post("/action", {"do": "keepwin", "back": "/tracking"})
        st, body = get("/game")
        with open(W.SETTINGS_FILE, encoding="utf-8") as fh:
            kept = json.load(fh)
        check("unticking makes each details window replace the last, and is kept", 'data-keepwin="0"' in body and kept["keepwin"] is False)
        post("/action", {"do": "keepwin", "keep": "1", "back": "/tracking"})
        # stopping the clock
        check("stop switches default: stranded off, no route on, cash on", W.stop_settings("P1") == {"Stranded": False, "NoRoute": True, "IdleNoRoute": True, "NegativeCash": True, "Waiting": True, "RightsLost": True})
        post("/action", {"do": "stop_on", "Stranded": "1", "NoRoute": "1", "back": "/game"})
        check("stop switches are kept per airline", W.stop_settings("P1") == {"Stranded": True, "NoRoute": True, "IdleNoRoute": False, "NegativeCash": False, "Waiting": False, "RightsLost": False})
        cash = S.players["P1"]["Cash"]
        post("/action", {"do": "stop_on", "NegativeCash": "1", "back": "/game"})
        S.players["P1"]["Cash"] = 1e9
        d0 = U.current_day()
        orig = SIM.advance_one_day

        def dip():
            orig()
            if U.current_day() == d0 + 3:
                S.players["P1"]["Cash"] = -5.0
        SIM.advance_one_day = dip
        try:
            st, body = post("/action", {"do": "advance", "days": "7", "back": "/game"})
        finally:
            SIM.advance_one_day = orig
        check("Next week stops at the end of the day cash drops below zero", U.current_day() == d0 + 3 and "cash below zero" in body)
        S.players["P1"]["Cash"] = cash
        post("/action", {"do": "stop_on", "Stranded": "1", "NoRoute": "1", "NegativeCash": "1", "back": "/game"})
        before = SIM._watch()
        new_ac = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), U.home_base())
        why = SIM.stop_reasons(before)
        check("the clock stops for an aircraft delivered with no route", any("delivered with no route (%s)" % new_ac in x for x in why))
        before = SIM._watch()
        S.aircraft[new_ac]["Status"] = "Blocked"
        check("the clock stops for a stranded aircraft (switch on)", any("stranded" in x and new_ac in x for x in SIM.stop_reasons(before)))
        post("/action", {"do": "stop_on", "NoRoute": "1", "NegativeCash": "1", "back": "/game"})
        check("... and not when that switch is off", not any("stranded" in x for x in SIM.stop_reasons(before)))
        del S.aircraft[new_ac]
        # Debug switch on the Game page
        post("/action", {"do": "debug", "on": "1", "back": "/game"})
        st, body = get("/game")
        check("Debug tick box on the Game page switches the checks on", DBG.enabled() and 'name="on" value="1" checked' in body)
        DBG.save_dir["dir"] = DEBUG_DIR
        DBG.pending["text"] = None
        d0 = U.current_day()
        S.players["P1"]["Cash"] += 250
        st, body = post("/action", {"do": "advance", "days": "7", "back": "/game"})
        S.players["P1"]["Cash"] -= 250
        check("with Debug on, a failed check stops the clock after that day and says why",
              U.current_day() == d0 + 1 and "Clock stopped: Debug: " in body and "Debug_" in body)
        post("/action", {"do": "debug", "back": "/game"})
        st, body = get("/game")
        check("... and unticking switches them off", not DBG.enabled() and 'name="on" value="1">' in body)
        check("save game keeps the fleet defaults", good(post("/action", {"do": "save", "name": "WebTest", "page": "game"})))
        A.remember_choice("P1", "LastType", "DC-3")
        check("load game restores the fleet defaults", good(post("/action", {"do": "load", "name": "WebTest", "page": "game"}))
              and A.remembered_choice("P1", "LastType") == "DC-4" and A.remembered_choice("P1", "LastRoute") == rid)
        st, body = get("/routes?route=" + rid)
        check("routes page shows prices out / back", " / " in body)
        # build 33a: one Players table; Save changes applies to this game and is kept for new games and restarts
        st, body = get("/game")
        check("Game page has one Players table with no Save changes button (build 37: kept at once), no second type list",
              "savechange" not in body and ">Save changes</button>" not in body and "f.id !== 'pf_all') return;" in body and "new FormData(f)" in body
              and 'name="type3"' not in body and "Change</button>" not in body
              and all('name="type_%s" form="pf_all"' % x in body for x in U.player_ids()))
        form = {"do": "save_players", "back": "/game"}
        for x in U.player_ids():
            form.update({"name_" + x: S.players[x]["Name"], "type_" + x: S.players[x]["Type"], "months_" + x: str(S.players[x]["OptimizeEvery"])})
        form.update({"type_P4": "Computer", "months_P4": "3", "months_P2": "6"})
        check("a change in the table switches an inactive airline to Computer in this game",
              good(post("/action", form)) and S.players["P4"]["Type"] == "Computer")
        with open(W.SETTINGS_FILE, encoding="utf-8") as fh:
            kept = json.load(fh).get("players")
        check("... and keeps the Players table in the settings", isinstance(kept, list) and kept[3] == {"Name": "C4", "Type": "Computer", "OptimizeEvery": 3, "StartPolicy": "", "Territory": "Global", "StrictCabotage": False})
        st, body = get("/game")
        check("a months change waits for the end of today and the table says so", S.players["P2"]["OptimizeEvery"] != 6
              and 'name="months_P2" form="pf_all" value="6"> <span class="muted">(from the end of today)' in body)
        check("Start new game uses the Players table", good(post("/action", {"do": "new_game", "home": "ATL", "end": "2010", "back": "/game"}))
              and [S.players[x]["Type"] for x in U.player_ids()] == ["Human", "Computer", "Computer", "Computer"]
              and S.players["P2"]["OptimizeEvery"] == 6)
        # build 37 (to-do 64): the new-game form brings the table as shown, so a change not yet kept still counts
        ng = {"do": "new_game", "home": "ATL", "end": "2010", "back": "/game", "question_action": "clear"}
        for x in U.player_ids():
            ng.update({"name_" + x: S.players[x]["Name"], "type_" + x: S.players[x]["Type"], "months_" + x: str(S.players[x]["OptimizeEvery"])})
        ng["months_P1"] = "0"
        W.UI["claude_question"] = "old question"
        check("Start new game uses the values shown, an unkept months 0 included, and clears the question when told to",
              good(post("/action", ng)) and S.players["P1"]["OptimizeEvery"] == 0 and W.UI["players"][0]["OptimizeEvery"] == 0
              and W.UI["claude_question"] == "")
        ng.update({"question_action": "keep", "question": "not exported yet", "months_P1": "1"})
        check("... and keeps a question that was not exported when the user says so",
              good(post("/action", ng)) and W.UI["claude_question"] == "not exported yet" and S.players["P1"]["OptimizeEvery"] == 1)
        W.UI["players"] = None
        W.load_settings()
        W.start_default_game()
        check("the program starts its first game with the saved Players table",
              [S.players[x]["Name"] for x in U.player_ids()] == ["Me", "Comp", "C3", "C4"] and S.players["P4"]["Type"] == "Computer")
        # build 36a: a settings file with nulls (written by a run that never used Export to Claude) crashed the Game page on the next start
        with open(W.SETTINGS_FILE, encoding="utf-8") as fh:
            kept = json.load(fh)
        with open(W.SETTINGS_FILE, "w", encoding="utf-8") as fh:
            json.dump(dict(kept, claude_exported=None, claude_question=None), fh)
        W.UI.pop("claude_exported", None); W.UI.pop("claude_question", None)
        W.load_settings()
        check("a restart with null settings still draws the Game page", good(get("/game")) and W.UI.get("claude_question") is None)
        # build 35: the Policy page
        from airlinesim import policy as POL
        p1 = W.ensure_player()
        st, body = get("/policy")
        check("Policy page shows the orders, the presets, the text and the decision log", good((st, body)) and "Route every idle aircraft" in body
              and "Load policy" in body and "RouteIdle off" in body and "Decision log" in body)
        check("Policy page: the orders form sets modes and settings", good(post("/action", {
            "do": "policy_set", "back": "/policy", "pname": "Mine", "mode_RouteIdle": "act", "set_RouteIdle_FerryMargin": "0.3",
            "mode_Reprice": "suggest", "mode_Spacing": "off", "set_Spacing_MinAircraft": "3"}))
              and POL.mode(p1, "RouteIdle") == "act" and POL.settings(p1, "RouteIdle")["FerryMargin"] == 0.3
              and POL.settings(p1, "RouteIdle")["Ferry"] is False and POL.policy_of(p1)["Name"] == "Mine")
        st, body = post("/action", {"do": "policy_text", "back": "/policy", "text": "RouteIdle sometimes"})
        check("Policy page: a text with a mistake is refused with its line number", "line 1:" in body and POL.policy_of(p1)["Name"] == "Mine")
        check("Policy page: a preset can be chosen", good(post("/action", {"do": "policy_load", "back": "/policy", "preset": "Autopilot"}))
              and POL.policy_of(p1)["Name"] == "Autopilot")
        # build 36
        st, body = get("/game")
        check("build 36: the header has Next 1st/15th, and Load can use today's config.json",
              good((st, body)) and "Next 1st/15th" in body and 'name="current_config"' in body)
        st, body = get("/routes")
        check("build 36: the Routes page loads (Route outlook with competitors when there are routes)", good((st, body))
              and ("Competitors' aircraft" in body or not A.routes_of(p1)))
        post("/action", {"do": "advance", "days": "1", "back": "/game"})
        st, body = get("/messages")
        whys = [m["Why"] for m in S.messages if m.get("Why") and m["Player"] == p1]
        check("Messages page: a policy message has a Why? link to its decision", (not whys) or ("/policy?why=%s" % whys[-1]) in body)
        if whys:
            st, body = get("/policy?why=" + whys[-1])
            check("... which shows the decision with its reason", good((st, body)) and "Why? (decision %s" % whys[-1] in body)
        post("/action", {"do": "policy_load", "back": "/policy", "preset": "Off"})
        # build 49 (to-do 108): the clock in the background; each day is slowed down here so the run is still going
        web.RUN_WAIT = 0
        between = web._between_days
        def slow(k):
            time.sleep(0.05)
            return between(k)
        web._between_days = slow
        try:
            day0 = U.current_day()
            st, body = post("/action", {"do": "advance", "days": "n", "n": "300", "back": "/fleet"})
            check("build 49: a long run plays in the background; the page comes back at once with the clock's bar and Stop (key Q since build 105)",
                  good((st, body)) and 'id="runbar"' in body and "The clock is running" in body and 'data-key="q"' in body
                  and "the last finished day" in body)
            st, body = get("/reports?report=Statement")
            check("... every page can be read while it runs", good((st, body)) and 'id="runbar"' in body)
            rs = json.loads(get("/runstate")[1])
            check("... /runstate says how far it has got", rs["on"] and rs["n"] == 300 and rs["k"] >= 1 and rs["date"] != "")
            who = json.loads(get("/whoami")[1])
            check("131: /whoami tells a second run.py which build runs here and from which folder",
                  who["Build"] == G.BUILD and os.path.isdir(who["Folder"]))
            seq0 = web.UI.get("err_seq", 0)
            st, body = post("/action", {"do": "advance", "days": "7", "back": "/game"})
            rs2 = json.loads(get("/runstate")[1])
            check("88: another clock button (Play) while the clock runs is ignored: no error, the run goes on as it was",
                  good((st, body)) and "Rejected" not in body and web.UI.get("err_seq", 0) == seq0 and rs2["on"] and rs2["n"] == 300)
            st, body = post("/action", {"do": "font", "d": "1", "back": "/game"})
            check("... a button that only changes the look is done at once", "Text size" in body)
            post("/action", {"do": "font", "d": "-1", "back": "/game"})
            st, body = post("/action", {"do": "create_route", "type": "Periodic", "name": "HeldRoute", "stop1": "ATL", "stop2": town, "back": "/routes"})
            check("... a button that changes the game is held until the clock stops", "Held until the clock stops: create route" in body
                  and not any(r["Name"] == "HeldRoute" for r in S.routes.values()))
            st, body = get("/routes")
            check("231: the clock's bar carries the days done and asked for, and the buttons not held, for the page's "
                  "stop-the-clock box (Stop after today / Wait until the run ends / Cancel)",
                  re.search(r'id="runbar"[^>]*data-k="\d+" data-n="300" data-free="[^"]*\bfont\b[^"]*\bpolicy_set\b[^"]*\badvance\b', body)
                  is not None and "sb-stop" in body and "Stop after today" in body and "Wait until the run ends" in body)
            # build 70 (to-do 231): Stop after today in that box sends the button with then_stop=1 (instead of pressing Stop)
            st, body = post("/action", {"do": "create_route", "type": "Periodic", "name": "HeldRoute2", "stop1": town, "stop2": "ATL",
                                        "back": "/routes", "then_stop": "1"})
            check("231: ... Stop after today holds the button and stops the clock at the end of the day",
                  "Stopping the clock at the end of the day it is playing; then: create route" in body and web.RUN["stop"])
            for _ in range(200):
                if not web.RUN["on"]:
                    break
                time.sleep(0.05)
            st, body = get("/game")
            check("... Stop ends the run at the end of the day, and the held button is done then",
                  not web.RUN["on"] and 0 < U.current_day() - day0 < 300 and "Clock stopped: you pressed Stop" in body
                  and "Then:" in body and 'id="runbar"' not in body)
        finally:
            web._between_days = between
            web.RUN_WAIT = 600
        problems = [l for l in U.show_log(400) if "| PROBLEM |" in l and l[:19] >= started]
        check("no PROBLEM lines in the log from the web session", problems == [])
    finally:
        srv.shutdown()
        for f in glob.glob(os.path.join(os.path.dirname(HERE), "saves", "WebTest_*.json")):
            os.remove(f)


def build34_checks():
    """build 34: order cancellation, detour limit on connecting tickets, red-ink grace, projections, roles"""
    print("Build 34")
    G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    cash0 = S.players["P1"]["Cash"]
    r = G.buy_aircraft("P1", "DC-3")
    check("an aircraft can be ordered", starts(r, "Queued"))
    check("an order on a new game's first day raises no warning (build 34a)", "Warning" not in r)
    G.advance_days(1)
    oid = [o["Id"] for o in A.orders_of("P1")][0]
    life = U.cfg("Aircraft", "UsefulLifeYears")
    want = round(D.aircraft_price("DC-3") * (life - 1) / life)
    check("cancelling an order queues a refund of the sale value just after delivery", starts(A.cancel_order("P1", oid), "Queued: cancel order"))
    check("an order cannot be cancelled twice", starts(A.cancel_order("P1", oid), "Rejected"))
    paid = cash0 - S.players["P1"]["Cash"]
    G.advance_days(1)
    check("the cancelled order is gone and refunded", oid not in S.orders and
          abs(S.players["P1"]["Cash"] - (cash0 - paid + want)) < 1)
    check("the refund is in the ledger", any(x["Category"] == "OrderCancelled" and x["Amount"] == want for x in S.ledger))
    check("another airline's order cannot be cancelled", starts(A.cancel_order("P1", "OR9999"), "Rejected"))

    # 30b: the warning before an order, from projected earnings (build 34a)
    S.players["P1"]["Cash"] = D.aircraft_price("DC-3") + 100000.0
    c = A.order_cost_check("P1", "DC-3")
    from airlinesim import pricing as PR
    check("order check: the routes' projected profit plus the new aircraft's best pair",
          abs(c["Base"] - A.projected_airline_month("P1")) < 1e-6 and abs(c["Total"] - c["Base"] - c["New"]) < 1e-6
          and abs(A.projected_airline_month("P1") - sum(PR.project_route(r["Id"])["Profit"] for r in A.routes_of("P1"))
                  + sum(0.005 * D.aircraft_price(x["Type"]) for x in A.aircraft_of("P1") if x["Route"] == "")) < 1e-6)
    c = A.order_cost_check("P1", "DC-3", base=-200000.0)
    check("a projected loss the cash left cannot carry for three months gives a warning", c["Warn"] and c["Shortfall"] > 0)
    check("the order warning names the projected loss", "loss of" in A.order_warning("P1", "DC-3", base=-200000.0))
    from airlinesim import fleet as FL
    saved = FL.projected_airline_month           # build 38: the order check lives in fleet.py, so replace it there
    FL.projected_airline_month = lambda p: -200000.0
    try:
        check("an order with the warning is still accepted, and says so", "Warning:" in G.buy_aircraft("P1", "DC-3"))
    finally:
        FL.projected_airline_month = saved
    S.players["P1"]["Cash"] = 1e8
    check("with plenty of cash there is no warning", A.order_warning("P1", "DC-3", base=-200000.0) == "")
    S.queue = [x for x in S.queue if x["Action"] != "BuyAircraft"]

    # 30a: three months below zero before bankruptcy
    S.players["P1"]["Cash"] = -1000.0
    G.advance_days(1)
    pl = S.players["P1"]
    check("cash below zero: a warning and a deadline three months on, not bankrupt",
          not pl["Bankrupt"] and "RedDeadline" in pl and any("WARNING" in m["Text"] for m in S.messages))
    check("no aircraft orders while below zero", "below zero" in G.buy_aircraft("P1", "DC-3"))
    dl = pl["RedDeadline"]
    check("the deadline is three calendar months after the day cash went below zero",
          U.civil_from_days(dl)[1] == U.add_months(U.civil_from_days(pl["RedSince"]), 3)[1])
    S.players["P1"]["Cash"] = 10.0
    G.advance_days(1)
    check("back above zero ends the warning", "RedDeadline" not in pl)
    S.players["P1"]["Cash"] = -1000.0
    G.advance_days(1)
    check("a later spell below zero gets a fresh three months", pl.get("RedDeadline", 0) > dl)
    while not pl["Bankrupt"] and U.current_day() <= pl["RedDeadline"]:
        S.players["P1"]["Cash"] = min(S.players["P1"]["Cash"], -1000.0)
        G.advance_days(7)
    check("still below zero at the deadline: bankrupt", pl["Bankrupt"])

    # 32, 33: optimize all now; projected profit and aircraft advice
    G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    for code in ("BOS", "PIT"):
        S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    for _ in range(2):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    G.create_route("P1", ["NYC", "BOS"], "Periodic", "Shuttle")
    G.create_route("P1", ["NYC", "PIT"], "Periodic", "Steel")
    G.advance_days(1)
    acs = [a["Id"] for a in S.aircraft.values() if a["Owner"] == "P1"]
    G.assign_route("P1", acs[0], "R0001")
    G.assign_route("P1", acs[1], "R0002")
    check("Optimize all now is queued", starts(A.optimize_all_now("P1"), "Queued"))
    check("and only once a day", starts(A.optimize_all_now("P1"), "Rejected"))
    G.advance_days(1)
    check("Optimize all now optimized every route", any("Prices optimized on all routes" in m["Text"] for m in S.messages))
    G.advance_to_next_month()
    pj = PR.project_route("R0001")
    check("projected profit = revenue less flying, fees and ownership", pj["Aircraft"] == 1 and
          abs(pj["Profit"] - (pj["Revenue"] + pj["Mail"] - pj["Flying"] - pj["Fees"] - pj["Ownership"])) < 1e-6 and pj["Revenue"] > 0
          and pj["Mail"] > 0)
    check("two aircraft fly twice as much as one", abs(PR.project_route("R0001", 2)["Flying"] - 2 * pj["Flying"]) < 1e-6)
    adv = PR.route_aircraft_advice("P1")
    print("    advice %s; projected R0001 %.0f, R0002 %.0f" % (adv, pj["Profit"], PR.project_route("R0002")["Profit"]))
    check("the best share gives out no more aircraft than the airline has",
          sum(x["Best share"] for x in adv.values()) <= len(A.aircraft_of("P1")) and set(adv) == {"R0001", "R0002"})
    m = adv["R0001"]["Most aircraft"]
    check("most aircraft still in profit: profit above zero there, not one more",
          m == 0 or (PR.project_route("R0001", m)["Profit"] > 0 and PR.project_route("R0001", m + 1)["Profit"] <= 0) or m == 40)
    # 29: sold aircraft stay in the Aircraft report; a bankrupt airline's statement opens on its last active month
    sold = acs[0]
    G.sell_aircraft("P1", sold)
    for _ in range(5):
        if sold in S.aircraft:
            G.advance_days(1)
    rows = RP.aircraft_report("P1", "Last12Months", include_gone=True)
    check("Reports > Aircraft also lists an aircraft sold, with its type and when",
          any(r["Aircraft"] == sold and r["Type"] == "DC-3" and str(r["Status"]).startswith("sold") for r in rows))
    check("without include_gone it is left out, as before", all(r["Aircraft"] != sold for r in RP.aircraft_report("P1", "Last12Months")))
    flew = U.current_month_index() - 1
    G.advance_to_next_month()
    import airlinesim.auctions as AU
    AU.declare_bankrupt("P1")
    G.advance_to_next_month()
    G.advance_to_next_month()
    st = RP.monthly_statement("P1")
    check("a bankrupt airline's statement opens on the last month it flew",
          RP.last_active_month("P1") >= flew and st.get("Month") == U.date_string(U.month_from_index(RP.last_active_month("P1"))))
    check("the aircraft it lost are listed as seized",
          any("seized" in str(r["Status"]) for r in RP.aircraft_report("P1", "All", include_gone=True)))


def policy_checks():
    """build 35: policies (standing orders) -- text format, presets, the decision log, routing idle aircraft (with a ferry
    flight), suggestions, re-pricing, spacing, cash committed today, fuller net worth"""
    print("Policies (build 35)")
    from airlinesim import policy as POL
    # text format
    for name in POL.PRESETS:
        pol, probs = POL.parse_policy(POL.PRESETS[name])
        back, probs2 = POL.parse_policy(POL.policy_to_text(pol))
        check("preset %s reads without problems and survives a text round trip" % name, not probs and not probs2 and back == pol)
    pol, probs = POL.parse_policy("name = Mine\n# a note\nroute_idle ACT Ferry=off ferry-margin=0.5\nrebalance maybe\nSpacing act min_aircraft=x\nRouteFoo act\n")
    check("text: names ignore case and underscores; settings are read", pol["Name"] == "Mine" and pol["Orders"]["RouteIdle"]["Mode"] == "act"
          and pol["Orders"]["RouteIdle"]["Settings"]["Ferry"] is False and pol["Orders"]["RouteIdle"]["Settings"]["FerryMargin"] == 0.5)
    check("text: problems are reported with their line numbers",
          any(p.startswith("line 4:") and "mode" in p for p in probs) and any(p.startswith("line 5:") for p in probs)
          and any(p.startswith("line 6:") and "unknown order" in p for p in probs))
    check("an order left out of the text is off", POL.parse_policy("RouteIdle act")[0]["Orders"]["Spacing"]["Mode"] == "off")

    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"},
                                         {"Name": "Idle", "Type": "Inactive"}])
    check("a human airline starts with every order off, a computer airline with Autopilot (build 59; Computer from build 47, "
          "Classic before)",
          POL.policy_of("P1")["Name"] == "Off" and POL.mode("P1", "RouteIdle") == "off"
          and POL.policy_of("P2")["Name"] == "Autopilot" and POL.mode("P2", "RouteIdle") == "act")
    S.players["P2"]["Type"] = "Inactive"
    for c in ("BOS", "WAS", "CHI", "BDA"):
        S.rights["LRT" + c] = {"Id": "LRT" + c, "Player": "P1", "Airport": c, "Price": 1000.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    ac1 = A.aircraft_of("P1")[0]["Id"]
    G.advance_days(1)
    check("with the order off, an idle aircraft stays idle", S.aircraft[ac1]["Route"] == "")
    check("the policy text can be set", starts(POL.set_policy_text("P1", "name = Local\nRouteIdle act ferry=off\nReprice act\nSpacing act"), "Policy \"Local\" set"))
    G.advance_days(1)
    a = S.aircraft[ac1]
    log = POL.decision_log("P1")
    check("act: the idle aircraft is given a route from where it stands", a["Route"] in S.routes and a["Location"] in S.routes[a["Route"]]["Airports"])
    check("... and the decision log says what, why and the runners-up",
          log and log[-1]["Order"] == "RouteIdle" and log[-1]["Subject"] == ac1 and log[-1]["Result"] == "queued" and len(log[-1]["RunnersUp"]) >= 1)
    check("... and its game message links to the log entry", any(m.get("Why") == log[-1]["Id"] for m in S.messages))
    check("a new route made by the policy is re-priced", any("Prices optimized on route " + a["Route"] in m["Text"] for m in S.messages))
    # ferry: an aircraft at Bermuda that may not fly any pair from there flies empty to a better pair
    POL.set_policy_text("P1", POL.PRESETS["Autopilot"])
    opt0 = S.players["P1"].get("OptimizeEvery")
    S.players["P1"]["OptimizeEvery"] = 1     # build 72: re-pricing on a change of aircraft needs Months above 0
    ac2 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "BDA")
    from airlinesim import ai as AI
    S.players["P1"]["AIAvoid"] = {ac2: [AI.pair_key("BDA", c) for c in ("NYC", "BOS", "WAS", "CHI")]}
    plan, runners, why = POL.plan_for("P1", S.aircraft[ac2], POL._Day("P1"), POL.settings("P1", "RouteIdle"))
    check("ferry: the plan starts elsewhere and counts the empty flight's cost", plan is not None and plan["At"] != "BDA" and plan["FerryCost"] > 0
          and "BDA" not in plan["Stops"])
    G.advance_days(1)
    b = S.aircraft[ac2]
    ferries = list(S.players["P1"].get("PolicyFerries", []))
    check("ferry: the aircraft flies a one-way ferry route and changes to its new route on landing",
          len(ferries) == 1 and b["Route"] == ferries[0] and S.routes[ferries[0]]["Type"] == "Finite" and b["NextRoute"] in S.routes)
    target = b["NextRoute"]
    G.advance_days(3)
    check("ferry: after landing it flies the new route, and the ferry route is deleted", S.aircraft[ac2]["Route"] == target
          and ferries and ferries[0] not in S.routes and not S.players["P1"]["PolicyFerries"])
    check("re-price: the route the ferried aircraft joined was re-priced when its aircraft changed",
          any("re-priced at the end of today" in m["Text"] and target in m["Text"] for m in S.messages))
    S.players["P1"]["OptimizeEvery"] = opt0
    # suggest mode
    POL.set_policy_text("P1", POL.PRESETS["Ask me first"])
    ac3 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "NYC")
    before = SIM._watch()
    G.advance_days(1)
    sug = [x for x in POL.suggestions("P1") if x["Key"] == "RouteIdle|" + ac3]
    check("suggest: a proposal waits for OK and nothing is done", len(sug) == 1 and S.aircraft[ac3]["Route"] == "")
    check("suggest: the clock stops when the policy proposes something", any("proposes" in x for x in SIM.stop_reasons(before)))
    check("suggest: OK queues the proposal", starts(POL.accept_suggestion("P1", sug[0]["Id"]), "Queued"))
    G.advance_days(1)
    check("... and the aircraft gets its route", S.aircraft[ac3]["Route"] in S.routes)
    ac4 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "NYC")
    G.advance_days(1)
    sug = [x for x in POL.suggestions("P1") if x["Key"] == "RouteIdle|" + ac4]
    check("suggest: Dismiss drops the proposal and it is not made again for a week",
          len(sug) == 1 and starts(POL.dismiss_suggestion("P1", sug[0]["Id"]), "Dismissed") and (G.advance_days(1) or True)
          and not [x for x in POL.suggestions("P1") if x["Key"] == "RouteIdle|" + ac4])
    del S.aircraft[ac4]
    # spacing
    POL.set_policy_text("P1", "Spacing act min_aircraft=2")
    rid = S.aircraft[ac3]["Route"]
    A.set_route_spacing("P1", rid, False)
    A.assign_route("P1", ac1, rid)
    G.advance_days(2)
    check("spacing: a route with 2 aircraft is spaced evenly, once", S.routes[rid]["Spacing"] and S.routes[rid].get("PolicySpacingDone"))
    A.set_route_spacing("P1", rid, False)
    G.advance_days(1)
    check("spacing: a route the player unticks afterwards stays unticked", not S.routes[rid]["Spacing"])
    # saved with the game
    d = tempfile.mkdtemp()
    POL.set_policy_text("P1", POL.PRESETS["Autopilot"])
    n = len(POL.decision_log("P1"))
    SL.save_game("PolicyTest", d)
    S.players["P1"]["Policy"] = None
    S.players["P1"]["DecisionLog"] = []
    SL.load_game("PolicyTest", d)
    check("the policy and the decision log are saved and loaded with the game",
          POL.policy_of("P1")["Name"] == "Autopilot" and len(POL.decision_log("P1")) == n)
    # presets saved by a player go to the policies folder (a scratch folder here)
    keep = POL.policies_dir
    pd = tempfile.mkdtemp()
    POL.policies_dir = lambda: pd
    try:
        check("a built-in preset name cannot be overwritten", starts(POL.save_preset("Classic", POL.PRESETS["Off"]), "Rejected"))
        check("a preset is saved as a text file and listed", starts(POL.save_preset("My plan", "RouteIdle suggest"), "Policy saved")
              and os.path.isfile(os.path.join(pd, "My plan.txt")) and "My plan" in POL.preset_names()
              and POL.parse_policy(POL.preset_text("My plan"))[0]["Orders"]["RouteIdle"]["Mode"] == "suggest")
    finally:
        POL.policies_dir = keep
    # groundwork: cash committed today, net worth with orders and landing rights
    S.players["P1"]["Cash"] = 1e7
    G.buy_aircraft("P1", "DC-3")
    check("cash committed today counts a queued order", abs(A.committed_cash("P1") - D.aircraft_price("DC-3")) < 1e-6)
    G.advance_days(1)
    nw = SIM.net_worth("P1")
    check("net worth counts orders (refund value) and landing rights (bank's bid)",
          abs(nw - (S.players["P1"]["Cash"] + sum(D.aircraft_sale_value(x["Id"]) for x in A.aircraft_of("P1"))
                    + sum(A.order_cancel_value(o["Id"]) for o in A.orders_of("P1"))
                    + sum(U.cfg("Auction", "BankBidFraction") * r["Price"] for r in A.rights_of("P1")))) < 1e-6
          and len(A.orders_of("P1")) == 1)
    S.players["P2"]["Type"] = "Human"
    A.set_player_type("P2", "Computer")
    check("an airline switched to Computer plays Autopilot (build 59)", POL.policy_of("P2")["Name"] == "Autopilot")
    check("taking your own aircraft off a route does not count as stranded",
          not SIM.stranded_q(dict(S.aircraft[ac1], Status="Idle", Route="", Note="Taken off route by owner.")))


def build36_checks():
    """build 36: purchases counted against today's queued spending, bringing back a dismissed proposal, the policy text
    leaving out ferry_margin while ferry is off, Next 1st/15th, 4-leg through tickets, loading with today's config,
    competitors and the best type in the Route outlook"""
    print("Build 36")
    from airlinesim import policy as POL
    G.new_game()
    S.players["P1"]["Cash"] = 215000
    r1, r2, r3 = (G.buy_aircraft("P1", "DC-3") for _ in range(3))
    check("51: two DC-3 orders fit $215,000; the third is refused at once, counting today's queued orders",
          starts(r1, "Queued") and starts(r2, "Queued") and starts(r3, "Rejected") and "available after today's queued purchases" in r3)
    check("51: landing rights are refused too when today's orders leave too little", starts(G.buy_landing_rights("P1", "NYC"), "Rejected"))
    check("51: the order warning works from the cash left after today's orders",
          abs(A.order_cost_check("P1", "DC-3")["CashAfter"] - (215000 - 300000)) < 1)
    S.queue[:] = [q for q in S.queue if q["Player"] != "P1"]
    S.players["P1"]["Cash"] = 500000
    # G7
    POL.set_policy_text("P1", "RouteIdle act ferry=off ferry_margin=0.5\n")
    pol = dict(POL.policy_of("P1"))
    pol.pop("Text", None)        # build 54 (to-do 136): the player's own text is kept as written; the text the game writes
    txt = POL.policy_to_text(pol)
    check("G7: ferry_margin is left out of the text the game writes while ferry is off", "ferry=off" in txt and "ferry_margin" not in txt)
    POL.set_policy_text("P1", "RouteIdle act ferry=on ferry_margin=0.5\n")
    check("G7: ... and shown while ferry is on", "ferry_margin=0.5" in POL.policy_to_text(POL.policy_of("P1")))
    # G11: Next 1st/15th
    SIM.advance_with_stops("half")
    d1 = G.game_date()
    SIM.advance_with_stops("half")
    check("G11: Next 1st/15th goes from 1 Jan to 15 Jan, then to 1 Feb (or stops earlier for a reason)",
          d1 in ([1946, 1, 15],) and G.game_date() == [1946, 2, 1] or d1 < [1946, 1, 15])
    # G1: dismiss and bring back
    G.new_game()
    G.buy_landing_rights("P1", "NYC")
    SIM.advance_with_stops("month")
    while G.game_date() < [1946, 2, 1]:
        SIM.advance_one_day()
    res = G.create_route("P1", ["ATL", "NYC"])
    SIM.advance_one_day()
    rid = [r["Id"] for r in A.routes_of("P1")][0]
    POL._suggest("P1", "Reprice|" + rid, "Reprice", "re-price " + rid, {}, "")
    sid = POL.suggestions("P1")[-1]["Id"]
    POL.dismiss_suggestion("P1", sid)
    did = POL.decision_log("P1")[-1]["Id"]
    check("G1: a dismissed proposal leaves Waiting for you and is kept", sid not in [x["Id"] for x in POL.suggestions("P1")]
          and [x["Id"] for x in POL.dismissed("P1")] == [sid])
    res = POL.bring_back("P1", did)
    check("G1: Bring back puts it back in Waiting for you, with the same id", starts(res, "Back in Waiting")
          and [x["Id"] for x in POL.suggestions("P1")] == [sid] and not POL.dismissed("P1")
          and POL.decision_log("P1")[-1]["Result"] == "brought back")
    check("G1: it cannot be brought back twice", starts(POL.bring_back("P1", did), "Rejected"))
    # 52/53
    bt, bv = PR.best_type_for_route(rid)
    check("53: a route with no aircraft gets the best type on sale that can fly it", bt in PR.route_types(S.routes[rid]) and bv is not None)
    check("53: the advice gives an empty route the best type the airline owns (build 37), else the best on sale",
          PR.route_aircraft_advice("P1")[rid]["Type"] == "DC-3")
    n0 = PR.competitor_aircraft(rid)
    G.create_route("P2", ["ATL", "NYC"]) if A.rights_effective_q("P2", "NYC") else None
    check("52: competitors' aircraft on the route's city pairs are counted (none of P1's own)",
          n0 == sum(1 for a in S.aircraft.values() if a["Owner"] != "P1" and a["Route"] in S.routes
                    and frozenset(A.route_leg_pairs(S.routes[a["Route"]])[0]) == frozenset(("ATL", "NYC"))))
    print("    best type for %s: %s, %.0f per month; competitors' aircraft %d" % (rid, bt, bv, n0))
    # 46
    check("46: through tickets of up to 4 legs", A.connections_cfg()["MaxLegs"] == 4)
    fake = {"Id": "TEST", "Type": "Periodic", "Airports": ["BOS", "CHI", "DFW", "DEN", "LAX"], "Owner": "P1"}
    check("46: BOS-CHI-DFW-DEN-LAX sells Boston-Los Angeles end to end", any(t[0] == "BOS" and t[1] == "LAX" and t[2] == 4
                                                                             for t in A.route_through_markets(fake)))
    # 47
    d = tempfile.mkdtemp()
    SL.save_game("CfgTest", d)
    fn = SL.save_file_name(d, "CfgTest", "config")
    with open(fn, encoding="utf-8") as f:
        c = json.load(f)
    c["Connections"]["MaxLegs"] = 3
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(c, f)
    SL.load_game("CfgTest", d)
    check("47: a save keeps its own settings", A.connections_cfg()["MaxLegs"] == 3)
    res = SL.load_game("CfgTest", d, current_config=True)
    check("47: loading with today's config.json uses it and lists what changed", A.connections_cfg()["MaxLegs"] == 4
          and "Connections.MaxLegs 3 -> 4" in res and S.config["HomeBase"] == c["HomeBase"])
    shutil.rmtree(d, ignore_errors=True)


def _todo411_outlook(W, rn, body):
    """build 75k (to-do 411, Richard 17 Nov 2026): Route outlook rows with too many aircraft carry a downward arrowhead and
    the type; the best route for one more aircraft of each type is green with an upward arrowhead and the type"""
    adv = PR.route_aircraft_advice("P1", priced=True)
    greens = re.findall(r'<tr class="addhere" title="([^"]*)">(.*?)</tr>', body, re.S)
    cand = {rid: v["Add gain"] for rid, v in adv.items() if v["Type"] == "DC-3" and v["Add gain"] > 0
            and S.routes[rid]["Id"] != rn["CHI-BOS"]}
    best = max(cand, key=lambda r: (cand[r], r)) if cand else None
    check("411: one green row for the DC-3s, marked ▲ DC-3, on the route where one more adds most (%s, %d green)" % (
        best, len(greens)), best is not None and len(greens) == 1 and ">%s<" % U.route_tag(best) in greens[0][1]
          and "&#9650; DC-3</td>" in greens[0][1] and "one more of your DC-3s" in greens[0][0]
          and ("<td>%s</td>" % U.fmt_money(cand[best])) in greens[0][1])
    # a yellow row: CHI-BOS with as many aircraft as its best share plus one, the rest kept off routes
    on = [a for a in A.aircraft_of("P1") if a["Route"] == rn["CHI-BOS"]]
    bs = adv[rn["CHI-BOS"]]["Best share"]
    for a in on[bs + 1:]:
        a["Route"], a["Status"], a["Pos"] = "", "Idle", 0
    PR.invalidate_route_index()
    a2 = PR.route_aircraft_advice("P1", priced=True)[rn["CHI-BOS"]]
    b2 = W.ROUTES["routes"]({})
    row = re.search(r'<tr class="over"[^>]*>(.*?)</tr>', b2, re.S)
    check("411: a yellow row (more than its best share) carries ▼ and the type that could leave, not ▲ (%s of best share %s, most %s)" % (
        bs + 1, a2["Best share"], a2["Most aircraft"]),
          row is not None and "%d &#9660; DC-3</td>" % (bs + 1) in row.group(1) and "&#9650;" not in row.group(1))
    for a in on:
        a.update({"Route": rn["CHI-BOS"], "Status": "Ground", "Pos": 1})
    PR.invalidate_route_index()
    # to-do 416 (Richard 17 Nov 2026, his 1946 save: CHI-NYC projected with a DC-3 showed what one more DC-4 adds): one type
    # chosen, every advice column counts that type; a route flown by other types counts nothing and carries no mark
    one = PR.route_aircraft_advice("P1", priced=True, only_type="DC-4")
    flown = {rid for rid in one if any(a["Route"] == rid for a in A.aircraft_of("P1"))}
    dc3 = {rid for rid in flown if {a["Type"] for a in A.aircraft_of("P1") if a["Route"] == rid} == {"DC-3"}}
    empty = [rid for rid in one if rid not in flown and "DC-4" in PR.route_types(S.routes[rid])]
    check("416: with DC-4 chosen, routes flown only by DC-3s count nothing (%d) and empty routes count DC-4s (%d), "
          "one more DC-4 adding what 1 DC-4 projects" % (len(dc3), len(empty)),
          dc3 and all(one[r]["Type"] is None and one[r]["Other type"] and one[r]["Best share"] == 0 for r in dc3)
          and empty and all(one[r]["Type"] == "DC-4" and abs(one[r]["Add gain"] - PR.project_route_priced(r, 1, "DC-4")["Profit"]) < 1
                            for r in empty))
    W.UI["outlook_type"] = "DC-4"
    try:
        b3 = W.ROUTES["routes"]({})
    finally:
        W.UI["outlook_type"] = "yours"
    check("416: the page says every column counts DC-4s only, and the DC-3 routes are not worked out, unmarked",
          "every column counts DC-4s only" in b3 and "flown by DC-3s, not DC-4s" in b3 and '<tr class="over"' not in b3
          and '<tr class="toomany"' not in b3)
    # build 75k (to-do 413, Richard 17 Nov 2026): a clock run that starts on the 1st starts the month's wall clock afresh
    import time as _t
    real = SIM.current_date
    keep = (S.clock.get("MonthOpenedAt"), SIM._OPENED[0])
    try:
        S.clock["MonthOpenedAt"] = SIM._OPENED[0] = _t.time() - 100
        SIM.current_date = lambda: [1947, 9, 2]
        SIM.month_clock_start()
        mid = _t.time() - S.clock["MonthOpenedAt"]
        SIM.current_date = lambda: [1947, 9, 1]
        SIM.month_clock_start()
        first = _t.time() - S.clock["MonthOpenedAt"]
        check("413: a clock run started on the 1st starts the month's wall clock then (%.0f s kept on the 2nd, %.1f s on the 1st), "
              "and the month counts as whole" % (mid, first), mid > 99 and first < 5 and SIM._OPENED[0] == S.clock["MonthOpenedAt"])
    finally:
        SIM.current_date = real
        S.clock["MonthOpenedAt"], SIM._OPENED[0] = keep


def build37_checks():
    """build 37: the human airline's Months default, the policy keeping an aircraft off a route the player took it off,
    the policy judging two-airport routes by the outlook's projection, Assign route with an empty flight first, route ids
    in route lists, and the Route outlook's highlights and list of aircraft not on a route"""
    print("Build 37")
    from airlinesim import policy as POL
    from airlinesim import web as W
    G.new_game()
    check("61: the human airline's Months (price optimization) defaults to 1", S.players["P1"]["OptimizeEvery"] == 1)
    for c in ("NYC", "BOS", "CHI", "DTT"):
        S.rights["LRT" + c] = {"Id": "LRT" + c, "Player": "P1", "Airport": c, "Price": 1000.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    ac1 = A.aircraft_of("P1")[0]["Id"]
    ac2 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL")
    G.create_route("P1", ["ATL", "NYC"], "Periodic", "ATL-NYC")
    G.create_route("P1", ["CHI", "BOS"], "Periodic", "CHI-BOS")
    SIM.advance_one_day()
    rn = {r["Name"]: r["Id"] for r in A.routes_of("P1")}
    A.assign_route("P1", ac1, rn["ATL-NYC"])
    SIM.advance_one_day()
    check("68: route lists put the route id first", A.route_choice_label(rn["CHI-BOS"]) == rn["CHI-BOS"] + " (CHI-BOS), repeats")     # to-do 420
    # 66 part 2: a two-airport route is judged by what one more aircraft adds to its projection
    st = dict(POL.settings("P1", "RouteIdle"), Ferry=True, FerryMargin=0.2, MinProfit=-1e12)
    day = POL._Day("P1")
    plan, runners, why = POL.plan_for("P1", S.aircraft[ac2], day, st)
    n = sum(1 for a in A.aircraft_of("P1") if a["Route"] == rn["ATL-NYC"])
    want = PR.project_route(rn["ATL-NYC"], n + 1)["Profit"] - PR.project_route(rn["ATL-NYC"], n)["Profit"]
    local = [c for c in [plan] if c and c["Route"] == rn["ATL-NYC"]]
    check("66: the policy's gain for joining a two-airport route is the Route outlook's projection with one more aircraft",
          abs(day.gain(rn["ATL-NYC"], "DC-3") - want) < 1 and (not local or abs(local[0]["Gain"] - want) < 1))
    # 66 part 1: Take off route keeps the aircraft off that route for 30 days, and the decision log says so
    POL.note_taken_off("P1", ac1)
    A.unassign_route("P1", ac1)
    SIM.advance_one_day()
    plan, runners, why = POL.plan_for("P1", S.aircraft[ac1], POL._Day("P1"), st)
    check("66: the policy does not put an aircraft back on the route the player took it off",
          S.aircraft[ac1]["Route"] != rn["ATL-NYC"] and (plan is None or plan["Route"] != rn["ATL-NYC"])
          and "you took it off that route" in ((plan or {}).get("KeptOff", "") + why))
    S.clock["Day"] += POL.KEEP_OFF_DAYS
    check("66: ... for 30 days only", POL.kept_off("P1", ac1)[0] is None)
    S.clock["Day"] -= POL.KEEP_OFF_DAYS
    # 67: Assign route to a route that does not pass where the aircraft stands flies it there empty first
    S.queue[:] = [q for q in S.queue if q["Player"] != "P1"]
    fx = POL.hand_ferry("P1", S.aircraft[ac2], S.routes[rn["CHI-BOS"]]["Airports"])
    check("67: the empty flight goes to the route's nearest airport in range, with its cost", fx and fx[0] == "CHI" and fx[1] > 0)
    res = POL.assign_by_hand("P1", ac2, rn["CHI-BOS"])
    check("67: Assign route queues the empty flight and then the route", starts(res, "Queued: %s flies ATL-CHI (a repositioning flight" % ac2)
          and [q["Action"] for q in S.queue if q["Player"] == "P1"] == ["CreateRoute", "AssignRoute", "AssignRoute"])
    for _ in range(3):
        SIM.advance_one_day()
    a = S.aircraft[ac2]
    check("67: ... the aircraft reaches the route and the one-way route is deleted",
          a["Route"] == rn["CHI-BOS"] and a["Status"] != "Blocked" and not any(r["Name"].startswith(("Ferry", "Reposition")) for r in A.routes_of("P1")))
    check("67: on a route through where it stands, Assign route needs no empty flight",
          POL.hand_ferry("P1", S.aircraft[ac2], S.routes[rn["CHI-BOS"]]["Airports"]) is None)
    # 65 and 69 on the Routes page
    W.UI["player"] = "P1"
    for x in A.aircraft_of("P1"):
        if x["Id"] != ac2:
            x["Route"], x["Status"], x["Pos"] = "", "Idle", 0
    for _ in range(14):
        x = S.aircraft[A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "CHI")]
        x.update({"Route": rn["CHI-BOS"], "Status": "Ground", "Pos": 1})
    PR.invalidate_route_index()
    body = W.ROUTES["routes"]({})
    check("65: the Route outlook lists aircraft not on a route yet (38.3: each opens the aircraft window)",
          "Not on a route yet: " in body and ">%s</a> DC-3 at" % ac1 in body.split("Not on a route yet: ", 1)[1][:600])
    check("65: the Best share tip says it is relative", "0 means a better route exists" in body)
    adv = PR.route_aircraft_advice("P1")[rn["CHI-BOS"]]
    check("69: a route with more aircraft than the most still in profit is marked red", adv["Most aircraft"] < 15
          and body.count('<tr class="toomany"') == 1 and "the route itself would make more with fewer" in body)
    row = body[body.index('<tr class="toomany"'):]
    row = row[:row.index("</tr>")]
    check("37.3 (build 38): the red row also has a mark, 15 &#10006; in Aircraft now, right-aligned",
          '<td class="n">15 &#10006;</td>' in row)
    check("37.3 (build 38): the outlook's key names the marks (411: yellow ▼, green ▲)",
          "Yellow, &#9660; and a type" in body and "Red, &#10006;" in body and "Green, &#9650; and a type" in body)
    _todo411_outlook(W, rn, body)
    # build 88 (Richard 27 Nov 2026, page changes slow in his 1958 save): the Route outlook is kept between visits while the
    # game is as it was, and worked out again after a button or a change to the fleet
    from airlinesim.pages import routes as PRT
    PRT.OUTLOOK_KEPT.clear()
    o1 = PRT.data_routes({})[0]["outlook"]
    k1 = PRT.OUTLOOK_KEPT["P1"][0]
    o2 = PRT.data_routes({})[0]["outlook"]
    W.PRESSED[0] += 1
    PRT.data_routes({})
    k3 = PRT.OUTLOOK_KEPT["P1"][0]
    o3 = PRT.outlook_facts("P1", A.routes_of("P1"), {}, W)
    PRT.OUTLOOK_KEPT.clear()
    fresh = PRT._outlook_work("P1", A.routes_of("P1"), {}, W)
    moved = next(a for a in A.aircraft_of("P1") if a["Route"] == rn["CHI-BOS"])
    moved["Route"] = ""
    PR.invalidate_route_index()
    o4 = PRT.data_routes({})[0]["outlook"]
    moved["Route"] = rn["CHI-BOS"]
    PR.invalidate_route_index()
    PRT.OUTLOOK_KEPT.clear()
    # build 88 (Richard 27 Nov 2026: "please do NOT generate the Route outlook unless the player asks for it")
    os.environ["ASIM_OUTLOOK_ALWAYS"] = "0"
    try:
        calls = []
        real_work = PRT._outlook_work
        PRT._outlook_work = lambda *a: calls.append(1) or real_work(*a)
        plain = W.ROUTES["routes"]({})
        n_plain = len(calls)
        asked = W.ROUTES["routes"]({"outlook": "1"})
        card = W.ROUTES["routes"]({"route": rn["CHI-BOS"], "outlook": "1"})
    finally:
        PRT._outlook_work = real_work
        os.environ["ASIM_OUTLOOK_ALWAYS"] = "1"
        PRT.OUTLOOK_KEPT.clear()
    check("88: the Routes page works out the Route outlook only when asked (Show the Route outlook); shown, its buttons "
          "come back with it shown and Hide leaves it out", n_plain == 0 and "Show the Route outlook" in plain
          and "Best share of your fleet" not in plain and len(calls) == 1 and "Best share of your fleet" in asked
          and "Show the Route outlook" not in asked and 'value="/routes?outlook=1"' in asked and ">Hide</a>" in asked
          and 'value="/routes?route=%s&amp;outlook=1"' % rn["CHI-BOS"] in card)
    check("88: the Route outlook is kept between visits (the same figures as worked out afresh) and worked out again after "
          "a button is pressed or an aircraft leaves a route", o1 == o2 == o3 == fresh and k3 != k1 and o4 != o2
          and len(o4["not_on_a_route"]) == len(o2["not_on_a_route"]) + 1)
    _todo475_outlook_panel(W, PRT, fresh)
    # 37.3: the map draws airline symbols, rings for the airports and hover text naming holders
    page = W.ROUTES["map"]({"who": "all", "region": "World", "cf": "1"})
    check("37.3 (build 38): the map key shows the airport circles and each airline's symbol",
          "landing rights usable" in page and "bought, not usable yet" in page and page.count('aria-label="%s"' % U.player_name("P1")) >= 1)
    check("37.3 (build 38): an airport an airline holds says who holds it when pointed at",
          re.search(r"<title>[^<]*Chicago[^<]*usable", page) is not None)
    check("37.3 (build 38): no airport is told by colour slices any more", "A%.1f" not in page and " 0 1 1 " not in page)


def _todo475_outlook_panel(W, PRT, fresh):
    """to-do 475 (Richard 27 Nov 2026: "As long as the dashboard's route outlook does not interfere with or slow down the
    main game, please proceed"; "When I click [Create] for a new route, the game is *working* for about 20 seconds"): the
    Route outlook is worked out beside the game by a helper program, on Windows as anywhere, and nothing waits for it"""
    from airlinesim import outlookworker as OW
    from airlinesim.views import dashboard as VD

    def wait_ready(q):
        t0 = time.time()
        h = ""
        while time.time() - t0 < 180:
            h = W.ROUTES["routes"](q)
            if "embpending" not in h:
                return h
            time.sleep(0.3)
        return h

    PRT.OUTLOOK_KEPT.clear()
    OW.forget()
    os.environ.pop("ASIM_OUTLOOK_SYNC", None)
    calls = []
    real_work = PRT._outlook_work
    try:
        PRT._outlook_work = lambda *a: calls.append(1) or real_work(*a)
        t0 = time.time()
        first = W.ROUTES["routes"]({"only": "outlook"})
        took = time.time() - t0
        ready = wait_ready({"only": "outlook"})
        facts = PRT.data_routes({"only": "outlook"})[0]["outlook"]
        same = {k: v for k, v in facts.items() if k != "bg"} == fresh
        # the Routes page: the first Show the Route outlook, then a change (an aircraft off its route)
        t1 = time.time()
        page1 = W.ROUTES["routes"]({"outlook": "1"})
        took1 = time.time() - t1
        page1r = wait_ready({"outlook": "1"})
        moved = next(a for a in A.aircraft_of("P1") if a["Route"])
        rid = moved["Route"]
        moved["Route"] = ""
        PR.invalidate_route_index()
        W.PRESSED[0] += 1
        t2 = time.time()
        page2 = W.ROUTES["routes"]({"outlook": "1"})
        took2 = time.time() - t2
        page2r = wait_ready({"outlook": "1"})
        after = PRT.data_routes({"outlook": "1"})[0]["outlook"]
        here = real_work("P1", A.routes_of("P1"), {}, W)
        moved["Route"] = rid
        PR.invalidate_route_index()
    finally:
        PRT._outlook_work = real_work
        os.environ["ASIM_OUTLOOK_SYNC"] = "1"
    check("475: the Dashboard's Route outlook is worked out by the helper program, not while the page waits: the first "
          "answer says it is being worked out, then the outlook comes, the same figures as the Routes page's (%.2f s)" % took,
          calls == [] and took < 2.0 and "embpending" in first and "is being worked out beside the game" in first
          and "Best share of your fleet" in ready and "Worked out from the game as it was on" in ready and same
          and ">Hide</a>" not in ready and "Add flow model figures" not in ready and "Create a route" not in ready)
    check("475: on the Routes page the outlook is worked out beside the game too: Show the Route outlook answers at once and "
          "the outlook follows; after a change the page shows the last one at once, marked, and then the new one, the same "
          "figures as worked out in the game (%.2f s, %.2f s)" % (took1, took2),
          calls == [] and took1 < 2.0 and took2 < 2.0 and "embpending" in page1 and "Best share of your fleet" not in page1
          and "Best share of your fleet" in page1r and "embpending" in page2 and "from before your last change" in page2
          and "Best share of your fleet" in page2 and "embpending" not in page2r and "from before your last change" not in page2r
          and "bg" not in after and after == here and here != fresh)
    # a new month: the panel shows the last outlook with its date while the new one is worked out
    key = PRT._bg_key("P1", W)
    old = OW.result(key)
    OW._W["results"].pop(key, None)
    OW._W["latest"][("panel", "P1")] = (key[:1] + (key[1] - 1,) + key[2:], old[0], old[1])
    stale = W.ROUTES["routes"]({"only": "outlook"})
    wait_ready({"only": "outlook"})
    check("475: in a new month the panel shows the last outlook with its date while the new one is worked out",
          "embpending" in stale and "Best share of your fleet" in stale and "Worked out from the game as it was on" in stale)
    d = VD.page_dashboard({"add": "/routes?only=outlook"})
    plain_d = VD.page_dashboard({})
    os.environ["ASIM_OUTLOOK_ALWAYS"] = "0"
    try:
        rp = W.ROUTES["routes"]({})
    finally:
        os.environ["ASIM_OUTLOOK_ALWAYS"] = "1"
    check("475: the Dashboard offers the Route outlook as a panel (once a game month), a schedule for each panel and a "
          "button for a window of its own; the Routes page links to it",
          '"url": "/routes?only=outlook"' in d and '"by": "month"' in d and '"add": "/routes?only=outlook"' in d
          and '"add": null' in plain_d and 'id="dashwin"' in d and "as the dashboard" in d and "asimDashboard" in d
          and 'href="/dashboard?add=/routes%3Fonly%3Doutlook"' in rp and "the Route outlook on the Dashboard, in its own window" in rp)
    PRT.OUTLOOK_KEPT.clear()
    OW.forget()


def build38_checks():
    """build 38 (to-do 59): actions.py split into boxes, each the only writer of its part of the state"""
    import ownership as OW
    from airlinesim import state as ST
    print("Build 38: who writes what")
    for m in ("rights", "fleet", "routes", "tickets", "airlines"):
        check("59: actions.py still offers every name of %s.py" % m, all(
            getattr(A, n, None) is getattr(__import__("airlinesim." + m, fromlist=["x"]), n)
            for n in dir(__import__("airlinesim." + m, fromlist=["x"])) if not n.startswith("__") and callable(
                getattr(__import__("airlinesim." + m, fromlist=["x"]), n)) and getattr(
                getattr(__import__("airlinesim." + m, fromlist=["x"]), n), "__module__", "") == "airlinesim." + m))
    out = OW.play(tempfile.mkdtemp())
    check("59: the ownership game used every kind of action", sum(o.startswith("Queued") for o in out) >= 20
          and not [o for o in out if o.startswith("Rejected")])
    bad = OW.violations()
    for b in bad:
        print("       " + b)
    check("59: while a game is played, every part of the state is changed only by its owners (state.WRITERS)", not bad)
    seen = OW.writes()
    # the check itself: a change made from inside another module's code is caught and named
    OW.record()
    rid = next(iter(S.routes))
    exec("def f(rid):\n    r = S.routes[rid]\n    r['Prices'] = r['Prices']\n", g := {"__name__": "airlinesim.pricing", "S": S})
    g["f"](rid)
    caught = OW.violations()
    OW.stop()
    check("59: a change by a module that does not own the part is caught (a test write from 'pricing')",
          caught == ["routes.Prices written by pricing"])
    check("59: pricing.py changes prices only through routes.py and tickets.py", not any(
          "pricing" in mods for (part, f), mods in seen.items()) and ("routes", "Prices") in seen)
    allowed = {part: {m for mods in t.values() for m in mods} for part, t in ST.WRITERS.items()}
    direct = OW.direct_writes()
    stray = ["%s by %s" % (part, ", ".join(sorted(mods - allowed.get(part, set()))))
             for part, mods in sorted(direct.items()) if mods - allowed.get(part, set())]
    for x in stray:
        print("       direct write to S.%s" % x)
    check("59: no module's source writes a part of the state it does not own", not stray)
    why = [d["Reason"] for d in S.players["P1"].get("DecisionLog", []) if d["Order"] == "RouteIdle" and d["Result"] == "queued"]
    check("37.1: the policy's reason says maximum estimated monthly profit added (not best estimate)",
          why and all(w.startswith("maximum estimated monthly profit added") for w in why)
          and any("of the routes from ATL" in w for w in why))
    check("59: the game's state is plain dicts and lists again after the check", type(S.players) is dict
          and type(S.queue) is list and all(type(a) is dict for a in S.aircraft.values()))


def build39_checks():
    """build 39: policy phase 3 (rights orders, cash floor, aircraft orders, replacement, repositioning flights with
    tickets, lines, express routes, rebalancing, route improvement) and the build 38 test items 38.2-38.14"""
    from airlinesim import policy as POL, policyrights as POLR, policyfleet as POLF, routeplan as RPL, web as W
    from airlinesim import claude_export as CE
    print("Build 39: policy phase 3")

    def to_first():
        """plays on to the next 1st of a month (shown, not yet played: its draft happens when it is played)"""
        while True:
            G.advance_days(1)
            if U.current_date()[2] == 1:
                return
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    # ---- the text format: groups, airport lists, rules ----
    txt = ("name = Mine\nWestCoast = (LAX, SFO)\nPacific = (WestCoast, HNL)\n"
           "BuyFirst act list=(BOS, WAS), ((CHI, DEN)), (Pacific, Alert) ask_when_done=on\n"
           "Gateways act chains=((SFO, HNL)) from=1946-06\nReserve act amount=50000 months=1\n"
           "Spend act days=1,15 max_on_order=2\nMix suggest short=30 long=70\nChoose act types=DC-3, DC-4 min_profit=any\n")
    pol, probs = POL.parse_policy(txt)
    back, probs2 = POL.parse_policy(POL.policy_to_text(pol))
    check("54/107: a policy with groups, lists and the buying orders reads without problems and survives a text round trip",
          not probs and not probs2 and back == pol and pol["Orders"]["Mix"]["Mode"] == "suggest"
          and pol["Orders"]["Choose"]["Settings"]["Types"] == "DC-3, DC-4" and pol["Orders"]["Spend"]["Settings"]["MaxOnOrder"] == 2)
    ent = POL.list_entries(pol["Orders"]["BuyFirst"]["Settings"]["List"], pol["Groups"])
    check("54: entries: groups expand in order (nested too), (( )) buys every one, Alert is read",
          [e["Airports"] for e in ent] == [["BOS", "WAS"], ["CHI", "DEN"], ["LAX", "SFO", "HNL"]]
          and [e["All"] for e in ent] == [False, True, False] and [e["Alert"] for e in ent] == ["", "", "once"])
    _, probs = POL.parse_policy("A = (B)\nB = (A)\nBuyFirst act list=(XYZQ)\nGateways act from=June\nChoose act types=Concorde\n")
    check("54: mistakes are reported: a group inside itself, an unknown name, a bad month, an unknown type",
          any("includes itself" in x for x in probs) and any("XYZQ" in x for x in probs)
          and any("from=June" in x for x in probs) and any("Concorde" in x for x in probs))
    check("54: a policy with mistakes is not taken", starts(POL.set_policy_text("P1", "BuyFirst act list=(XYZQ)"), "Rejected"))
    # ---- rights orders at the draft ----
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"},
                                         {"Name": "Three", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 5e6
    for q in ("P2", "P3"):
        S.rights["LRTLAX" + q] = {"Id": "LRTLAX" + q, "Player": q, "Airport": "LAX", "Price": 1000.0,
                                  "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    check("54: the policy is set", starts(POL.set_policy_text("P1", txt), "Policy \"Mine\" set"))
    held = []
    asks = []
    for _ in range(4):
        before = SIM._watch()
        G.advance_days(1)
        held.append(sorted(set(A.held_airports("P1")) - {"NYC"}))
        asks.append([x for x in SIM.stop_reasons(before) if "asks you" in x])
        to_first()
    check("54: Buy these first buys one airport per month at the draft: BOS, then CHI and DEN (buy every one), then SFO "
          "(LAX is full)", held == [["BOS"], ["BOS", "CHI"], ["BOS", "CHI", "DEN"], ["BOS", "CHI", "DEN", "SFO"]])
    log = [e for e in POL.decision_log("P1") if e["Order"] == "BuyFirst" and e["Result"] == "queued"]
    check("54: each purchase is in the decision log with its entry", len(log) == 4 and "entry 3" in log[-1]["Reason"]
          and "LAX full" in log[-1]["Reason"])
    S.rights = {k: v for k, v in S.rights.items() if not (v["Player"] == "P1" and v["Airport"] == "SFO")}
    S.rights["LRTSFOP2"] = {"Id": "LRTSFOP2", "Player": "P2", "Airport": "SFO", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    S.rights["LRTSFOP3"] = {"Id": "LRTSFOP3", "Player": "P3", "Airport": "SFO", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    for q in ("P2", "P3"):
        S.rights["LRTHNL" + q] = {"Id": "LRTHNL" + q, "Player": q, "Airport": "HNL", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    ent3 = POL.list_entries(POL.settings("P1", "BuyFirst")["List"], POL.policy_of("P1").get("Groups"))[2]["Text"]
    S.players["P1"]["PolicyBuyFirst"]["Done"].pop(ent3, None)
    before = SIM._watch()
    G.advance_days(1)
    why = SIM.stop_reasons(before)
    check("54: an Alert entry that can buy nothing stops the clock and asks, and nothing else is bought that month",
          any("your policy asks you: Entry 3 of Buy these first" in x for x in why) and not A.queued_actions("P1", "BuyRights")
          and sorted(set(A.held_airports("P1")) - {"NYC"}) == ["BOS", "CHI", "DEN"])
    for q in ("P2", "P3"):
        del S.rights["LRTHNL" + q]
    # Gateways from a month; the cash floor makes a purchase wait
    POL.set_policy_text("P1", "Gateways act chains=((SFO, HNL)), ((GOH)) from=1946-07\n")
    to_first()
    G.advance_days(1)
    told = [e for e in POL.decision_log("P1") if e["Order"] == "Gateways"]
    check("54: Gateways waits for its month (June: nothing)", not told and not A.queued_actions("P1", "BuyRights"))
    to_first()
    G.advance_days(1)
    told = [e for e in POL.decision_log("P1") if e["Order"] == "Gateways"]
    check("54: from its month Gateways reports a full stepping stone once and buys the next one (HNL)",
          [e["Result"] for e in told] == ["full", "queued"] and "HNL" in told[-1]["Action"])
    POL.set_policy_text("P1", "Gateways act chains=((GOH))\nReserve act amount=1e9\n")
    to_first()
    G.advance_days(1)
    e = [x for x in POL.decision_log("P1") if x["Order"] == "Gateways"][-1]
    check("107: Reserve does not hold back landing rights: the gateway is bought though cash is far below the reserve",
          e["Result"] == "queued" and "GOH" in e["Action"] and abs(POLR.cash_floor("P1") - 1e9) < 1e9 * 0.5)
    # Expand by range, proposed and accepted
    POL.set_policy_text("P1", "ExpandByRange suggest max_share=0.5\n")
    to_first()
    before = SIM._watch()
    G.advance_days(1)
    sug = [x for x in POL.suggestions("P1") if x["Order"] == "ExpandByRange"]
    code = sug[0]["Plan"]["Airport"] if sug else ""
    rng = POLR.reach("P1")
    check("54: Expand by range (suggest) proposes an airport within half the reach of one held",
          len(sug) == 1 and min(U.distance(code, o) for o in A.held_airports("P1")) <= 0.5 * rng
          and any("proposes" in x for x in SIM.stop_reasons(before)))
    check("54: OK buys it", sug and starts(POL.accept_suggestion("P1", sug[0]["Id"]), "Queued: landing rights at " + code))
    # ---- 109: Expand by range values a pair only with a type that can get there from the home base ----
    from airlinesim import policyfleet as _POLF9
    S.rights["LRTLONP1"] = {"Id": "LRTLONP1", "Player": "P1", "Airport": "LON", "Price": 1.0, "Purchased": [1945, 1, 1],
                            "Effective": [1945, 1, 1]}
    _types = sorted({a["Type"] for a in A.aircraft_of("P1")} | {o["Type"] for o in A.orders_of("P1")})
    _legs = {t: _POLF9.reach_legs(A.held_airports("P1"), D.aircraft_type(t)["Range"]) for t in _types}
    _l3 = _POLF9.reach_legs(A.held_airports("P1"), D.aircraft_type("DC-3")["Range"])
    check("109: a DC-3 cannot get to London (held) from the home base, nor on to Paris, though Paris is within a DC-3's "
          "range of London", "LON" not in _l3 and not _POLF9.reaches_q(_l3, D.aircraft_type("DC-3")["Range"], "PAR")
          and U.distance("LON", "PAR") <= D.aircraft_type("DC-3")["Range"])
    _far = sorted(c for c in A.available_airports("P1") if not any(_POLF9.reaches_q(_legs[t], D.aircraft_type(t)["Range"], c)
                  for t in _types) and any(U.distance(c, o) <= D.aircraft_type(t)["Range"] for o in A.held_airports("P1") for t in _types))
    POL.set_policy_text("P1", "ExpandByRange suggest max_share=1 max_price=0\n")
    _ok = POLR.expand_by_range("P1")
    _e = [x for x in POL.decision_log("P1") if x["Order"] == "ExpandByRange"][-1]
    _code = re.search(r"at ([A-Z]{3})", _e["Action"]).group(1) if re.search(r"at ([A-Z]{3})", _e["Action"]) else ""
    check("109: Expand by range proposes an airport its aircraft can get to (%s), and names those in range of a held airport "
          "it passed over because none can get there (%s)" % (_code, ", ".join(_far[:6]) or "none"),
          bool(_code) and _code not in _far and any(_POLF9.reaches_q(_legs[t], D.aircraft_type(t)["Range"], _code) for t in _types)
          and (("passed over" in _e["Reason"] and _far[0] in _e["Reason"].split("passed over")[-1]) if _far else "passed over" not in _e["Reason"]))
    del S.rights["LRTLONP1"]
    # ---- Order aircraft ----
    POL.set_policy_text("P1", "Spend act days=1 max_on_order=2\nChoose act types=DC-3 min_profit=any\n")
    to_first()
    G.advance_days(1)
    n_new = sum(1 for o in A.orders_of("P1") if tuple(o["Ordered"]) == tuple(U.civil_from_days(U.current_day() - 1)))
    # build 104: max_on_order counts every order; with the short-trip demand change one DC-3 may be on order already
    check("107: Spend orders on its days, the type Choose allows, up to max_on_order: up to two on order, the new ones DC-3s (%d new today; %s)" % (n_new, [(o["Type"], o["Ordered"]) for o in A.orders_of("P1")]),
          n_new >= 1 and len(A.orders_of("P1")) == 2 and all(o["Type"] == "DC-3" for o in A.orders_of("P1")
                                                             if tuple(o["Ordered"]) == tuple(U.civil_from_days(U.current_day() - 1))))
    from airlinesim import policyfleet as _POLF
    _o = A.orders_of("P1")[0]
    _o["TradeIn"] = "AC9999"
    check("107: Spend's max_on_order does not count trade-ins (Replace, Mix), which have their own limits",
          _POLF._on_order("P1") == len(A.orders_of("P1")) - 1)
    del _o["TradeIn"]
    S.config["MaxFleetSize"] = len(A.aircraft_of("P1")) + len(A.orders_of("P1"))
    POL.set_policy_text("P1", "Spend act days=1\nChoose act types=DC-3 min_profit=any\n")
    to_first()
    k = len(A.orders_of("P1"))
    G.advance_days(1)
    check("54: the fleet limit counts orders: a full fleet orders nothing, and the log says why",
          len(A.orders_of("P1")) <= k and any("fleet limit" in e["Reason"] for e in POL.decision_log("P1")[-4:]))
    S.config["MaxFleetSize"] = 100
    # ---- Replace with a newer type: the new aircraft takes the old one's place, which is sold ----
    POL.set_policy_text("P1", "")
    old = A.aircraft_of("P1")[0]["Id"]
    A.queue_create_route("P1", ["NYC", "BOS"], "Periodic", "Shuttle")
    G.advance_days(1)
    rid = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Shuttle"][0]
    A.assign_route("P1", old, rid)
    G.advance_days(2)
    check("Replace: a replacement order is queued and remembered", starts(POLF.order_replacement("P1", old, "DC-4", rid), "Queued"))
    G.advance_days(1)
    tag = [o for o in A.orders_of("P1") if o["Type"] == "DC-4"][0].get("Tag", "")
    other = A.create_aircraft("P1", "DC-4", [10, 80, 10], U.current_date(), "NYC")     # build 40: another order's DC-4
    new = A.create_aircraft("P1", "DC-4", [10, 80, 10], U.current_date(), "NYC", tag)
    for oid in [o["Id"] for o in A.orders_of("P1") if o["Type"] == "DC-4"]:
        del S.orders[oid]
    G.advance_days(4)
    check("40.3: the replacement is the aircraft ordered for it, not another new aircraft of the type",
          tag == "Replace|" + old and S.aircraft[other]["Route"] != rid)
    check("Replace: ... on delivery the new aircraft joins the old one's route and the old one is sold",
          S.aircraft[new]["Route"] == rid and old not in S.aircraft and not S.players["P1"]["PolicyReplace"])
    # ---- 40.7: the replacement follows the old aircraft when it has moved to another route since the order ----
    old = [a["Id"] for a in A.aircraft_of("P1") if a["Route"] == rid][0]
    A.queue_create_route("P1", ["BOS", "NYC"], "Periodic", "Second")
    G.advance_days(1)
    rid2 = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Second"][0]
    S.players["P1"]["Cash"] = 5e6
    check("40.7: a second replacement order is queued", starts(POLF.order_replacement("P1", old, "DC-4", rid), "Queued"))
    G.advance_days(1)
    A.assign_route("P1", old, rid2)
    G.advance_days(2)
    tag = [o for o in A.orders_of("P1") if o["Type"] == "DC-4"][0].get("Tag", "")
    new = A.create_aircraft("P1", "DC-4", [10, 80, 10], U.current_date(), "NYC", tag)
    for oid in [o["Id"] for o in A.orders_of("P1") if o["Type"] == "DC-4"]:
        del S.orders[oid]
    G.advance_days(4)
    check("40.7: ... the new aircraft joins the route the old one flies now, and the old one is sold",
          S.aircraft[new]["Route"] == rid2 and old not in S.aircraft and not S.players["P1"]["PolicyReplace"])
    # ---- 71: repositioning flights of several legs, selling tickets ----
    for c in ("CHI", "DEN", "LAX", "LAS"):
        if not A.rights_held_q("P1", c):
            S.rights["LRT1" + c] = {"Id": "LRT1" + c, "Player": "P1", "Airport": c, "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    tr = RPL.Tree("P1", "DC-3", "NYC")
    path = tr.path("LAX")
    check("71: the cheapest repositioning flight NYC-LAX for a DC-3 takes several legs, each within its range",
          path and len(path) >= 3 and path[0] == "NYC" and path[-1] == "LAX"
          and all(U.distance(x, y) <= D.aircraft_type("DC-3")["Range"] for x, y in zip(path, path[1:])))
    A.queue_create_route("P1", ["LAX", "LAS"], "Periodic", "West")
    G.advance_days(1)
    west = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "West"][0]
    ac = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "NYC")
    res = POL.assign_by_hand("P1", ac, west)
    check("71: Assign route by hand flies it there first, on a repositioning flight selling tickets", starts(res, "Queued: %s flies NYC-" % ac)
          and "repositioning flight selling tickets" in res)
    G.advance_days(1)
    rep = S.aircraft[ac]["Route"]
    check("71: ... a one-way route marked as repositioning, with the route to join next", rep in S.routes and S.routes[rep].get("Reposition")
          and S.routes[rep]["Type"] == "Finite" and len(S.routes[rep]["Airports"]) >= 3)
    for _ in range(12):
        G.advance_days(1)
        if S.aircraft[ac]["Route"] == west:
            break
    mi = U.current_month_index()
    pax = sum(v[4] + v[5] for k, v in S.stats.get(str(mi), {}).items() if k.startswith("P1|%s|" % rep)) + \
        sum(v[4] + v[5] for k, v in S.stats.get(str(mi - 1), {}).items() if k.startswith("P1|%s|" % rep))
    check("71: ... it carried passengers on the way and then joined the route", S.aircraft[ac]["Route"] == west and pax > 0)
    # ---- 38.7: Assign route by hand while flying another route keeps the repositioning flight ----
    A.queue_create_route("P1", ["CHI", "DEN"], "Periodic", "Mid")
    G.advance_days(1)
    mid = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Mid"][0]
    for _ in range(5):
        if S.aircraft[ac]["Status"] == "Flying":
            break
        G.advance_days(1)
    POL.assign_by_hand("P1", ac, mid)
    for _ in range(12):
        G.advance_days(1)
        if S.aircraft[ac]["Route"] == mid:
            break
    check("38.7: assigning by hand in mid-route keeps the repositioning flight, and the aircraft reaches the new route",
          S.aircraft[ac]["Route"] == mid and S.aircraft[ac]["Status"] != "Blocked")
    # ---- 50: express routes ----
    A.queue_create_route("P1", ["NYC", "CHI", "DEN"], "Periodic", "Line")
    G.advance_days(1)
    line = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Line"][0]
    check("50: a route can be made express, and back", starts(A.set_route_express("P1", line, True), "Route %s is an express" % line)
          and S.routes[line]["Express"] and starts(A.set_route_express("P1", line, False), "Route") and not S.routes[line]["Express"])
    W.UI["player"] = "P1"
    body = W.ROUTES["routes"]({"route": line})
    check("50: the route card has the Express box (routes of 3 or more airports)", 'name="do" value="route_express"' in body)
    # ---- 49: lines ----
    day = POL._Day("P1")
    st = dict(POL.settings("P1", "RouteIdle"), MaxStops=4, Budget=400)
    lines = day.line_candidates("DC-3", st)
    check("49: the line search finds lines of 3 or more stops, each leg within range and not too roundabout", lines and all(
          len(ln) >= 3 and RPL.line_ok(ln, D.aircraft_type("DC-3")["Range"], A.connections_cfg()["MaxCircuity"]) for ln, v in lines))
    check("49: a line A-X-B is flown as the repeating route A-X-B-X", RPL.line_stops(["A", "X", "Y", "B"]) == ["A", "X", "Y", "B", "Y", "X"])
    # ---- 70 rebalance and 49b improve routes run on the 1st and log what they did ----
    POL.set_policy_text("P1", "Rebalance act min_stay_days=0 margin=0\nImproveRoutes act min_stay_days=0 all_routes=on\n")
    S.routes[rid]["MadeBy"] = "policy"      # build 58: the policy leaves aircraft on routes made by hand alone
    for _ in range(4):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "NYC"), rid)
    G.advance_days(1)
    to_first()
    G.advance_days(1)
    orders = {e["Order"] for e in POL.decision_log("P1") if e["Date"][2] == 1 and e["Date"][:2] == list(U.civil_from_days(U.current_day() - 1))[:2]}
    check("70: Rebalance moves an aircraft off a crowded route on the 1st", "Rebalance" in orders and any(
        e["Order"] == "Rebalance" and e["Result"] == "queued" and e["Action"].startswith("move DC-") for e in POL.decision_log("P1")))
    # ---- 38.14: a game played straight through equals one saved and loaded on the way ----
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}])
    G.advance_days(60)
    d = tempfile.mkdtemp()
    SL.save_game("Same", d)
    G.advance_days(45)
    straight = json.dumps([S.players, S.stats, S.economy.get("Demand")], sort_keys=True)
    SL.load_game("Same", d)
    G.advance_days(45)
    reloaded = json.dumps([S.players, S.stats, S.economy.get("Demand")], sort_keys=True)
    check("38.14: a game played straight through and the same game saved and loaded on the way end with identical cash, "
          "statistics and demand", straight == reloaded)
    check("38.14: statistics are kept to the cent", all(round(x, 2) == x for v in S.stats.get(str(U.current_month_index() - 1), {}).values() for x in v))
    # ---- 38.x screens ----
    W.UI["player"] = "P1"
    page = W.ROUTES["routes"]({})
    check("38.9: tables sort by any column (sortKey in the page script)", "sortKey" in page and "aria-sort" in page)
    check("38.13: the working / waiting mark sits under the Next day button", 'id="busy"' in page and "waiting for you" in page
          and page.index('class="nd"') < page.index('id="busy"'))
    m = W.ROUTES["map"]({"who": "all", "region": "World"})
    check("38.12: the map key has 'not open yet' and a not-open airport says when it opens", "not open yet" in m and "opens 19" in m)
    check("38.11: a delivery estimate is a month at or after the lead time", A.estimated_delivery_month("DC-3") >= U.current_month_index() + max(1, D.lead_months("DC-3")))
    # the Policy page: orders by area, text settings, rules a line each, groups
    pg = W.ROUTES["policy"]({})
    check("54: the Policy page groups the orders, and has the rules box and the groups box",
          "Landing rights (bought at your turn" in pg and 'name="rules_BuyAlso"' in pg and 'name="groups"' in pg
          and 'name="set_BuyFirst_List"' in pg)
    pol = W._policy_from_form("P1", {"pname": "Form", "mode_BuyFirst": "act", "set_BuyFirst_List": "(West, Alert)",
                                      "groups": "West = (LAX, LAS)", "mode_BuyAlso": "act",
                                      "rules_BuyAlso": "list=(DEN) ask_when_done=on\nsuggest list=(West)"})
    check("54: the form reads rules (a line without a mode takes the order's) and groups",
          isinstance(pol, dict) and [r["Mode"] for r in pol["Orders"]["BuyAlso"]["Rules"]] == ["act", "suggest"]
          and pol["Orders"]["BuyAlso"]["Rules"][0]["Settings"]["AskWhenDone"] is True and pol["Groups"] == {"West": "(LAX, LAS)"}
          and starts(POL.set_policy("P1", pol), "Policy \"Form\" set"))
    check("54: the form refuses a list naming an unknown group",
          starts(W._policy_from_form("P1", {"mode_BuyFirst": "act", "set_BuyFirst_List": "(Nowhere)", "groups": ""}), "Rejected"))
    check("38.6: a NAS (GVFS) folder becomes an smb:// address for the file manager, spaces encoded",
          CE.file_uri("/run/user/1000/gvfs/smb-share:server=nas,share=games/Air Sim/x.txt") == "smb://nas/games/Air%20Sim/x.txt")


def build40_checks():
    """build 40: Replace setting renamed, replacements may go over the fleet limit, Buy these first remembers its entries
    by their text"""
    print("Build 40")
    from airlinesim import policy as POL, policyrights as POLR
    # ---- 40.1: MaxPerMonth is now MaxAircraftReplacedPerMonth; the old name is still read ----
    pol, probs = POL.parse_policy("Replace act max_per_month=3\n")
    old = POL._complete({"Orders": {"Replace": {"Mode": "act", "Settings": {"MaxPerMonth": 4}}}})
    check("40.1: Replace's MaxAircraftReplacedPerMonth is read under its old name too, in text and in saved policies",
          not probs and pol["Orders"]["Replace"]["Settings"]["MaxAircraftReplacedPerMonth"] == 3
          and old["Orders"]["Replace"]["Settings"]["MaxAircraftReplacedPerMonth"] == 4
          and "max_aircraft_replaced_per_month=3" in POL.policy_to_text(pol))
    # ---- 40.4: a replacement may take the fleet over its limit until the old aircraft is sold ----
    G.new_game()
    S.players["P1"]["Cash"] = 5e6
    a0 = A.aircraft_of("P1")[0]["Id"]
    S.config["MaxFleetSize"] = 1
    r1 = A.buy_aircraft("P1", "DC-3")
    r2 = A.buy_aircraft("P1", "DC-4", trade_in=a0)
    r3 = A.buy_aircraft("P1", "DC-4", trade_in=a0)
    G.advance_days(1)
    o = [x for x in A.orders_of("P1")]
    check("40.4: at the fleet limit an ordinary order is refused, a replacement (trade-in) is placed, a second one for "
          "the same aircraft is not", starts(r1, "Rejected") and starts(r2, "Queued") and starts(r3, "Rejected")
          and len(o) == 1 and o[0].get("TradeIn") == a0 and A.fleet_count("P1") == 1)
    S.config["MaxFleetSize"] = 100
    # ---- 40.2: an entry stays done when an entry before it is deleted ----
    G.new_game()
    S.players["P1"]["Cash"] = 5e6
    POL.set_policy_text("P1", "BuyFirst act list=(JAX, MIA)\n")
    for q in ("P2", "P3"):
        S.rights["LRTJAX" + q] = {"Id": "LRTJAX" + q, "Player": q, "Airport": "JAX", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    S.rights["LRTMIAP1"] = {"Id": "LRTMIAP1", "Player": "P1", "Airport": "MIA", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    S.players["P1"]["PolicyBuyFirst"] = {"Done": {"2:(JAX, MIA)": "MIA"}, "Asked": False}     # saved by build 39 as entry 2
    n0 = len(POL.decision_log("P1"))
    POLR.buy_first("P1")
    new = POL.decision_log("P1")[n0:]
    check("40.2: Buy these first keeps an entry done after an entry before it is deleted (no new purchase, no pass)",
          not new and S.players["P1"]["PolicyBuyFirst"]["Done"] == {"(JAX, MIA)": "MIA"})
    keys = POLR._entry_keys(POL.list_entries("(NYC, WAS), (BOS), (NYC, WAS)", {}))
    check("40.2: an entry listed twice is remembered twice", keys == ["(NYC, WAS)", "(BOS)", "(NYC, WAS)#2"])


def build41_checks():
    """build 41 (to-do 72): if ... then ... else ... end if in policies, aircraft roles; since build 46 Mix in the
    blocks, Mix's trade-ins at the fleet limit, Replace with same_role and Mix"""
    print("Build 41")
    from airlinesim import policy as POL, policyfleet as POLF, web as W
    rich = ("name = Richard\nSpend act days=\nif (profit_12_months >= 600000) then\n    Mix act short=50 long=50\n"
            "else\n    Mix act short=100 long=0\nend if\n")
    # ---- roles ----
    check("72: every aircraft type has a role, DC-3 short haul and DC-4 / DC-6 long haul",
          D.aircraft_role("DC-3") == "short" and D.aircraft_role("DC-4") == "long" and D.aircraft_role("DC-6") == "long"
          and all(D.aircraft_role(t) in ("short", "long") and "Role" in D.aircraft_type(t) for t in D.aircraft_type_names()))
    # ---- parsing ----
    pol, probs = POL.parse_policy(rich)
    back, probs2 = POL.parse_policy(POL.policy_to_text(pol))
    check("72: Richard's if-then-else policy is read without problems, and written back and read again unchanged",
          not probs and not probs2 and len(pol["Blocks"]) == 1 and back == pol and "end if" in POL.policy_to_text(pol))
    bad = [
        ("if (cash > 1) then\nMix short=50 long=50\n", "line 1: if without end if"),
        ("else\nReprice act\nend if\n", "line 1: else without an if"),
        ("end if\n", "line 1: end if without an if"),
        ("if (profit > 1) then\nReprice act\nend if\n", "line 1: unknown name \"profit\""),
        ("if cash >= 1 then\nMix short=60 long=30\nend if\n", "line 2: Mix: short=60 long=30"),
        ("if cash >= 1 then\nRepriceX act\nend if\n", "line 2: unknown order"),
        ("if cash >= 1 then\nReprice act\nelse\nReprice off\nelse if cash < 0 then\nend if\n", "line 5: nothing may follow else"),
        ("if cash >= 1 then\nWest = (LAX, SFO)\nend if\n", "line 2: names and groups of airports go outside if blocks"),
        ("if date >= 5 then\nReprice act\nend if\n", "line 1: compare date only with a month or a day"),
    ]
    for txt, want in bad:
        _, pr = POL.parse_policy(txt)
        check("72: a mistake is refused with its line: %s" % want, any(x.startswith(want) for x in pr))
    nested = ("ImproveRoutes off\nif year >= 1950 then\n  if cash > $1,000,000 and not (fleet_size < 10) then\n    ImproveRoutes act\n  else if cash > 0 then\n"
              "    Spacing act\n  end if\nelse\n  Rebalance act\nend if\n")
    pol, probs = POL.parse_policy(nested)
    vals = {k: 0.0 for k, _ in POL.VARIABLES}
    def pick(**kw):
        return [s_ for _, s_ in POL.chosen_lines(pol, dict(vals, **kw))[0]]
    check("72: nested ifs choose the branch that holds (and, not, parentheses, $ and commas in numbers)",
          not probs and pick(year=1950, cash=2e6, fleet_size=10) == ["ImproveRoutes act"] and pick(year=1950, cash=2e6, fleet_size=9) == ["Spacing act"]
          and pick(year=1949, cash=2e6) == ["Rebalance act"] and pick(year=1951, cash=-1) == [])
    c = POL.parse_condition("date >= 1948-01 or short_haul_share <> 100")
    check("72: conditions compare dates with a month and read <> as not equal",
          POL.eval_condition(c, dict(vals, date=U.days_from_civil([1948, 1, 1]), short_haul_share=100))
          and not POL.eval_condition(c, dict(vals, date=U.days_from_civil([1947, 12, 31]), short_haul_share=100))
          and POL.eval_condition(c, dict(vals, date=0, short_haul_share=50)))
    # ---- the branch in force, chosen each day, logged when it changes ----
    G.new_game()
    S.players["P1"]["Cash"] = 9e6
    check("72: the policy is taken", starts(POL.set_policy_text("P1", rich), "Policy"))
    G.advance_days(1)
    eff = POL.policy_of("P1")["Orders"]["Mix"]
    br = S.players["P1"].get("PolicyBranches") or {}
    check("72: with no profit yet the else branch holds: Mix short=100 long=0 buys only short haul",
          br.get("Path") == ["else (of if (profit_12_months >= 600000))"] and eff["Mode"] == "act" and eff["Settings"]["Long"] == 0
          and POL.policy_base("P1")["Orders"]["Mix"]["Mode"] == "off" and POLF.mix_roles("P1") == ["short"])
    e = [x for x in POL.decision_log("P1") if x["Order"] == "Policy"]
    check("72: the branch taken is in the decision log with the values the condition looked at",
          e and e[-1]["Action"].startswith("follow else") and "profit_12_months = $0" in e[-1]["Reason"])
    n0 = len(e)
    while U.current_month_index() < 2:
        G.advance_days(1)
    S.stats.setdefault("1", {})["P1|*|*|*|*"] = [0.0] * 7 + [100000.0, 0.0, 0.0, 0.0]
    G.advance_days(1)
    br = S.players["P1"].get("PolicyBranches") or {}
    check("72: once profit_12_months reaches 600,000 the if branch holds: shares 50 / 50, long haul bought again",
          U.current_month_index() >= 1 and br.get("Path", [""])[0].startswith("if") and POL.settings("P1", "Mix")["Short"] == 50
          and POL.settings("P1", "Mix")["Long"] == 50 and len([x for x in POL.decision_log("P1") if x["Order"] == "Policy"]) == n0 + 1)
    # ---- Mix at the fleet limit: the weakest aircraft of the other kind is traded in, one for one, sold on delivery ----
    G.new_game()
    S.players["P1"]["Cash"] = 9e6
    for cd in ("CHI", "BOS", "WAS", "MIA", "LAX"):
        S.rights["LRT" + cd + "P1"] = {"Id": "LRT" + cd + "P1", "Player": "P1", "Airport": cd, "Price": 1.0,
                                       "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    for _ in range(3):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], [1945, 6, 1], U.home_base())
    check("107: (a route for the trade-in test)", starts(A.create_route("P1", [U.home_base(), "CHI"]), "Queued"))
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for aid in [a["Id"] for a in A.aircraft_of("P1")][:2]:
        A.assign_route("P1", aid, rid)
    G.advance_days(1)
    S.config["MaxFleetSize"] = 4
    lead = D.aircraft_type("DC-4").get("LeadMonths", 0)
    D.aircraft_type("DC-4")["LeadMonths"] = 1
    POL.set_policy_text("P1", "Spend act days=\nMix act short=50 long=50 max_traded_per_month=1\nChoose act types=DC-4 min_profit=any\n")
    G.advance_days(1)
    mix = S.players["P1"].get("PolicyMix") or []
    o = [x for x in A.orders_of("P1") if x.get("Tag", "").startswith("Mix|")]
    check("107: at the fleet limit Mix trades in one short-haul aircraft per month (max_traded_per_month=1), an idle one first, "
          "for a long-haul one", len(mix) == 1 and len(o) == 1 and o[0]["TradeIn"] == mix[0]["Old"] and not S.aircraft[mix[0]["Old"]]["Route"]
          and D.aircraft_role(o[0]["Type"]) == "long" and len(A.aircraft_of("P1")) == 4)
    POL.set_policy_text("P1", "Spend act days=\nMix act short=50 long=50\nChoose act types=DC-4 min_profit=any\n")
    G.advance_days(1)
    mix = S.players["P1"].get("PolicyMix") or []
    check("107: with no limit (max_traded_per_month=0) the next trade-in brings the fleet to its shares, 2 short and 2 long, "
          "and no further", len(mix) == 2 and POL.role_counts("P1") == {"short": 2, "long": 2})
    G.advance_days(1)
    check("107: ... once at its shares nothing more is traded in, and the log says so", len(S.players["P1"].get("PolicyMix") or []) == 2
          and any(x["Order"] == "Mix" and "at its shares" in x["Reason"] for x in POL.decision_log("P1")))
    old = mix[0]["Old"]
    for _ in range(70):
        if old not in S.aircraft or S.aircraft[old]["Owner"] != "P1":
            break
        G.advance_days(1)
    new = [a for a in A.aircraft_of("P1") if a.get("Tag") == "Mix|" + old]
    check("107: when the new aircraft arrives the old one is sold, and the new one is left to Route every idle aircraft",
          (old not in S.aircraft or S.aircraft[old]["Owner"] != "P1") and len(new) == 1
          and any(x["Order"] == "Mix" and x["Action"].endswith("is sold") for x in POL.decision_log("P1")))
    S.players["P1"]["PolicyMix"] = []
    cands = POLF._sell_down_candidates("P1", "short", {})
    flying = [a for a in A.aircraft_of("P1") if a["Route"]]
    check("72: the last aircraft on a route is never chosen to go", flying and (len(flying) > 1 or flying[0] not in cands))
    D.aircraft_type("DC-4")["LeadMonths"] = lead
    S.config["MaxFleetSize"] = 100
    # ---- Replace: same_role, and Mix ----
    G.new_game()
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTNYCP1"] = {"Id": "LRTNYCP1", "Player": "P1", "Airport": "NYC", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", [U.home_base(), "NYC"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for _ in range(1):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 1, 1], U.home_base()), rid)
    G.advance_days(1)
    while U.current_date()[2] != 1:
        G.advance_days(1)
    POL.set_policy_text("P1", "Replace act payback_months=100000 same_role=on\n")
    POLF.replace("P1")
    same = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Replace|")]
    POL.set_policy_text("P1", "Replace act payback_months=100000\nMix act short=100 long=0\n")
    POLF.replace("P1")
    banned = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Replace|")]
    POL.set_policy_text("P1", "Replace act payback_months=100000\n")
    POLF.replace("P1")
    free = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Replace|")]
    check("72: same_role=on keeps a DC-3 from being replaced by a long-haul DC-4; Mix long=0 too; with neither it is",
          not same and not banned and free and D.aircraft_role(free[0]["Args"]["Type"]) == "long")
    # ---- a game with an if policy played straight through equals one saved and loaded on the way ----
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}])
    POL.set_policy_text("P1", "name = Phased\nRouteIdle act\nReprice act\nSpend act days=1,15\nChoose act payback_months=24\n"
                              "if date >= 1946-03 then\n  Mix act short=50 long=50\nelse\n  Mix act short=100 long=0\nend if\n")
    G.advance_days(45)
    d = tempfile.mkdtemp()
    SL.save_game("Same41", d)
    G.advance_days(45)
    straight = json.dumps([S.players, S.stats], sort_keys=True)
    SL.load_game("Same41", d)
    G.advance_days(45)
    reloaded = json.dumps([S.players, S.stats], sort_keys=True)
    check("72: with an if policy (its branch switching on the way) a game played straight through equals one saved and loaded",
          straight == reloaded and S.players["P1"]["PolicyBranches"]["Path"] == ["if date >= 1946-03"])


def build42_checks():
    """build 42, rewritten in build 46 (to-do 107): Mix counts its split of the purchases Spend makes; Spend's share,
    days and max_on_order; Reserve"""
    print("Build 42 / 46: Mix, Spend, Reserve")
    from airlinesim import policy as POL, policyfleet as POLF

    def setup(cash):
        G.new_game()
        S.players["P1"]["Cash"] = cash
        for cd in ("CHI", "BOS", "WAS", "MIA", "LAX"):
            S.rights["LRT" + cd + "P1"] = {"Id": "LRT" + cd + "P1", "Player": "P1", "Airport": cd, "Price": 1.0,
                                           "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        for _ in range(3):
            A.create_aircraft("P1", "DC-3", [10, 80, 10], [1945, 6, 1], U.home_base())

    def roles_today():
        return "".join("S" if D.aircraft_role(q["Args"]["Type"]) == "short" else "L"
                       for q in A.queued_actions("P1", "BuyAircraft")) + \
            "".join("S" if D.aircraft_role(o["Type"]) == "short" else "L" for o in A.orders_of("P1"))

    def bought():
        return len(A.queued_actions("P1", "BuyAircraft")) + len(A.orders_of("P1"))

    _, pr = POL.parse_policy("Mix act short=60 long=30\n")
    check("107: Mix shares that do not add up to 100 are refused", any(x.startswith("Mix: short=60 long=30") for x in pr))
    # ---- 60/40: S L S L S, counting only purchases since the shares took effect ----
    setup(9e6)
    POL.set_policy_text("P1", "Mix act short=60 long=40\nSpend act days= max_on_order=5\nChoose act min_profit=any\n")
    G.advance_days(1)
    bm = S.players["P1"].get("PolicyBuyMix") or {}
    check("107: Mix 60/40: five purchases go S L S L S (the fleet's four DC-3s do not count), max_on_order=5 stops Spend",
          roles_today() == "SLSLS" and bm.get("short") == 3 and bm.get("long") == 2 and bm.get("Key") == "60/40")
    e = [x for x in POL.decision_log("P1") if x["Order"] == "Spend" and x["Result"] == "queued"]
    check("107: the decision log says which kind was due, and Choose's scores", e and "Mix 60/40: long haul due" in e[1]["Reason"]
          and "Choose payback_months=60" in e[1]["Reason"])
    # ---- 50/50 starts with the kind the fleet has fewer of, then alternates ----
    setup(9e6)
    POL.set_policy_text("P1", "Mix act short=50 long=50\nSpend act days= max_on_order=4\nChoose act min_profit=any\n")
    G.advance_days(1)
    check("107: Mix 50/50 alternates, starting with the kind the fleet has fewer of (long haul)", roles_today() == "LSLS")
    # ---- wait=on (the default): the kind due cannot be afforded, so nothing is bought ----
    # to-do 408: Spend saves up only for a type cash should reach within 3 months; these checks give it a pace that does
    real_reach = POLF.save_reach
    POLF.save_reach = lambda p, need, room=None: {"Soon": True, "Rate": 1e9, "Text": "soon"}
    setup(150000.0)
    POL.set_policy_text("P1", "Mix act short=50 long=50\nSpend act days=\nChoose act min_profit=any\n")
    G.advance_days(1)
    check("107: wait=on: with cash for a DC-3 but not a DC-4, long haul due, nothing is bought, and the log says it saves up",
          roles_today() == "" and any("saving up for a DC-4" in x["Reason"] for x in POL.decision_log("P1")))
    # ---- wait=off: the other kind is bought and the kind due is owed ----
    setup(150000.0)
    POL.set_policy_text("P1", "Mix act short=50 long=50 wait=off\nSpend act days= max_on_order=2\nChoose act min_profit=any\n")
    G.advance_days(1)
    e = [x for x in POL.decision_log("P1") if x["Order"] == "Spend" and x["Result"] == "queued"]
    check("107: wait=off: with cash for a DC-3 but not a DC-4, long haul due, a short-haul aircraft is bought and long haul is owed",
          roles_today() == "S" and e and "so short haul now, and long haul is owed the next turn" in e[-1]["Reason"])
    S.players["P1"]["Cash"] += 150000.0
    G.advance_days(1)
    check("... an owed turn waits for cash: with $300,000 nothing else is bought, and the log says it is saving up for a DC-4",
          roles_today() == "S" and any("saving up for a DC-4" in x["Reason"] for x in POL.decision_log("P1")))
    S.players["P1"]["Cash"] += 9e6
    G.advance_days(1)
    check("... and the next purchase is the long-haul one owed", roles_today() == "SL")
    POLF.save_reach = real_reach
    # ---- to-do 408: a type out of reach for months is not saved for ----
    setup(150000.0)
    POL.set_policy_text("P1", "Mix act short=50 long=50\nSpend act days= max_on_order=1\nChoose act min_profit=any\n")
    G.advance_days(1)
    check("408: wait=on, long haul due, no long-haul type affordable or within reach: nothing is bought (build 75h: no "
          "short-haul aircraft instead), and the log says it saves up",
          roles_today() == "" and any("saving up for a DC-4" in x["Reason"] for x in POL.decision_log("P1")))
    from airlinesim import reports as RPT
    real_mt = RPT.month_totals
    RPT.month_totals = lambda p, mi: dict(real_mt(p, mi), Departures=10, Profit=50000.0)
    try:
        S.players["P1"].pop("PolicySpendRoom", None)
        a, b = POLF.save_reach("P1", 120000.0, 100000.0), POLF.save_reach("P1", 200000.0, 100000.0)
        S.players["P1"]["PolicySpendRoom"] = {str(U.current_month_index() - 2): 160000}
        c = POLF.save_reach("P1", 120000.0, 100000.0)
    finally:
        RPT.month_totals = real_mt
    check("408: at $50,000 per month $120,000 more is within 3 months and $200,000 is not; when cash above the reserve fell "
          "over the last 2 months, saving would not reach it", a["Soon"] and not b["Soon"] and not c["Soon"]
          and "would not reach it" in c["Text"])
    # ---- new shares restart the count ----
    POL.set_policy_text("P1", "Mix act short=70 long=30\n")
    G.advance_days(1)
    bm = S.players["P1"].get("PolicyBuyMix") or {}
    check("107: new Mix shares start a new count", bm.get("Key") == "70/30" and bm.get("short") == 0 and bm.get("long") == 0)
    POL.set_policy_text("P1", "Mix off\n")
    G.advance_days(1)
    check("107: Mix turned off, its count is dropped", "PolicyBuyMix" not in S.players["P1"])
    # ---- Spend share=1: as many as cash allows; share=0.5: half the spare cash; Reserve kept back ----
    price = D.aircraft_price("DC-3")
    setup(350000.0)
    POL.set_policy_text("P1", "Spend act days=\nChoose act types=DC-3 min_profit=any\n")
    G.advance_days(1)
    check("107: Spend share=1 orders as many as cash allows in one day (%d DC-3s for $350,000)" % int(350000 // price),
          bought() == int(350000 // price))
    setup(1e6)
    POL.set_policy_text("P1", "Spend act days= share=0.5\nChoose act types=DC-3 min_profit=any\n")
    G.advance_days(1)
    check("107: Spend share=0.5 spends at most half the spare cash in a day (%d DC-3s of $1,000,000)" % int(500000 // price),
          bought() == int(500000 // price))
    setup(500000.0)
    POL.set_policy_text("P1", "Reserve act amount=300000 months=0\nSpend act days=\nChoose act types=DC-3 min_profit=any\n")
    G.advance_days(1)
    check("107: Reserve keeps its amount back from aircraft purchases (%d DC-3s with $500,000 and a reserve of $300,000)" % int(200000 // price),
          bought() == int(200000 // price) and S.players["P1"]["Cash"] - A.committed_cash("P1") >= 300000 - 1)
    setup(9e6)
    POL.set_policy_text("P1", "Spend act days=15\nChoose act types=DC-3 min_profit=any\n")
    G.advance_days(1)
    check("107: Spend orders only on its days (days=15: nothing on the 2nd)", bought() == 0)
    POL.set_policy_text("P1", "Spend act days= max_on_order=1 per_aircraft=0.5\nChoose act types=DC-3 min_profit=any\n")
    G.advance_days(1)
    check("107: max_on_order=1 per_aircraft=0.5 with 4 aircraft allows 3 on order", bought() == 3)


def build43_checks():
    """build 43: Alert once / AlertAlways (78.2), default policy per player (79), Order aircraft counts rights already
    bought and idle aircraft (80), the red banner for questions (81), the stops when no airport is bought (86), and the
    documents' generated tables and indexes (78.4, 78.7)"""
    print("Build 43")
    from airlinesim import policy as POL, policyfleet as POLF, web as W

    def to_first():
        while True:
            G.advance_days(1)
            if U.current_date()[2] == 1:
                return

    def full(code):
        for q in ("P2", "P3"):
            S.rights["LRT%s%s" % (code, q)] = {"Id": "LRT%s%s" % (code, q), "Player": q, "Airport": code, "Price": 1.0,
                                               "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}

    def fresh():
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"},
                                             {"Name": "Three", "Type": "Inactive"}])
        S.players["P1"]["Cash"] = 5e6
        full("NYC")

    def month(n=1):
        """plays the 1st (the draft) and on to the next 1st; gives the questions asked on the 1st"""
        out = []
        for _ in range(n):
            before = SIM._watch()
            G.advance_days(1)
            out.append([x for x in SIM.stop_reasons(before) if "asks you" in x])
            to_first()
        return out

    # ---- 78.2: Alert asks once per entry; AlertAlways every month ----
    fresh()
    POL.set_policy_text("P1", "BuyFirst act list=(NYC, Alert), (BOS), (CHI)\n")
    asks = month(3)
    check("78.2: plain Alert stops the clock the first month only; then the entry passes the month on (BOS, then CHI bought)",
          [len(a) for a in asks] == [1, 0, 0] and "BOS" in A.held_airports("P1") and "CHI" in A.held_airports("P1"))
    POL.set_policy_text("P1", "BuyFirst act list=(NYC, Alert), (BOS, WAS), (CHI)\n")
    check("78.2: editing another entry does not give the Alert back", month(1) == [[]])
    POL.set_policy_text("P1", "BuyFirst act list=(NYC, PHL, Alert), (BOS, WAS), (CHI)\n")
    full("PHL")
    check("78.2: changing the entry's own text gives it its Alert again", [len(a) for a in month(1)] == [1])
    fresh()
    POL.set_policy_text("P1", "BuyFirst act list=(NYC, AlertAlways), (BOS)\n")
    check("78.2: AlertAlways stops the clock every month the entry is stuck, and nothing is bought",
          [len(a) for a in month(2)] == [1, 1] and "BOS" not in A.held_airports("P1"))
    pol, pr = POL.parse_policy("BuyFirst act list=(NYC, AlertOnce), (BOS, AlertAlways), (CHI, Alert)\n")
    check("78.2: Alert, AlertOnce and AlertAlways are read", not pr and [e["Alert"] for e in POL.list_entries(
        pol["Orders"]["BuyFirst"]["Settings"]["List"], {})] == ["once", "always", "once"])
    # ---- 86a: ask_when_done also when every entry left is stuck on full airports ----
    fresh()
    full("DTT")
    POL.set_policy_text("P1", "BuyFirst act list=(NYC), ((CHI, DTT)) ask_when_done=on\n")
    asks = month(3)
    check("86a: ask_when_done asks once when the list can buy nothing more (CHI bought; NYC and DTT full)",
          [len(a) for a in asks] == [0, 1, 0] and "can buy nothing more" in asks[1][0] and "DTT full" in asks[1][0])
    # ---- 86b: a draft turn in which no rights order finds an airport stops the clock once ----
    fresh()
    POL.set_policy_text("P1", "BuyFirst act list=(NYC), (BOS)\n")
    asks = month(3)
    check("86b: when no rights order finds an airport, the clock stops once (BOS bought first, then nothing)",
          [len(a) for a in asks] == [0, 1, 0] and "none of your landing-rights orders" in asks[1][0].lower())
    R = __import__("airlinesim.rights", fromlist=["x"])
    R.buy_landing_rights("P1", "MIA")
    G.advance_days(1)
    to_first()
    nmsg = lambda: sum("none of your landing-rights orders" in m["Text"].lower() for m in S.messages if m["Player"] == "P1")
    n0 = nmsg()
    check("117: after a purchase (here by hand) it does not stop the clock again, but sends a message each month",
          [len(a) for a in month(2)] == [0, 0] and nmsg() == n0 + 2)
    fresh()
    POL.set_policy_text("P1", "BuyFirst act list=(NYC), (BOS)\nExpandByRange act max_price=1 ask_when_none=never\n")
    asks = month(3)
    check("117: ask_when_none=never never stops the clock for it, only sends the message",
          [len(a) for a in asks] == [0, 0, 0] and nmsg() == 2)
    pol, pr = POL.parse_policy("ExpandByRange act ask_when_none=sometimes\n")
    check("117: ask_when_none takes once or never", pr and "once or never" in pr[0])
    # ---- 81: the question is a red banner until the clock moves ----
    fresh()
    POL.set_policy_text("P1", "BuyFirst act list=(NYC, Alert)\n")
    st = SIM.advance_with_stops(1)
    W.UI["status"] = st
    page = W.layout("game", "Game", "")
    check("81: a question from the policy shows as a red banner with a mark, and the status line is a warning",
          "⚠ <a href=\"/policy\">Your policy asks you</a>" in page and 'class="status bad"' in page)
    SIM.advance_with_stops(1)
    W.UI["status"] = ""
    check("... until the clock moves on", "Your policy asks you" not in W.layout("game", "Game", ""))
    # ---- 80: buying counts landing rights already bought, by the delivery month ----
    def order_with(eff):
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        S.players["P1"]["Cash"] = 5e6
        a0 = A.aircraft_of("P1")[0]
        a0["Route"], a0["Status"] = "", "Idle"
        S.rights["LRTPHLP1"] = {"Id": "LRTPHLP1", "Player": "P1", "Airport": "PHL", "Price": 1.0, "Purchased": [1946, 1, 1],
                                "Effective": eff}
        S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1946, 1, 1],
                                "Effective": eff}
        POL.set_policy_text("P1", "Spend act days= max_on_order=1\nChoose act types=DC-3\n")
        G.advance_days(1)
        return [e for e in POL.decision_log("P1") if e["Order"] == "Spend"]
    log = order_with([1946, 3, 1])
    check("80: rights bought but usable only from March count for a DC-3 delivered in April: one is ordered",
          any(e["Result"] == "queued" for e in log))
    log = order_with([1947, 1, 1])
    check("... rights usable only after the delivery do not: nothing is ordered", log and all(e["Result"] == "nothing done" for e in log))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.rights["LRTPHLP1"] = {"Id": "LRTPHLP1", "Player": "P1", "Airport": "PHL", "Price": 1.0, "Purchased": [1946, 1, 1],
                            "Effective": [1946, 1, 1]}
    a0 = A.aircraft_of("P1")[0]
    a0["Route"], a0["Status"] = "", "Idle"
    day = POL._Day("P1")
    POLF.reserve_orders("P1", day)
    check("80: an idle aircraft is counted where it would fly before an order is judged (ATL-PHL planned)",
          day.memo.get(("planned", __import__("airlinesim.ai", fromlist=["x"]).pair_key("ATL", "PHL")), 0) == 1)
    # ---- 79: a default policy per player for new games ----
    G.new_game(players=[{"Name": "Me", "Type": "Human", "StartPolicy": "Classic"}, {"Name": "Two", "Type": "Computer"},
                        {"Name": "Three", "Type": "Human", "StartPolicy": "No such preset"}])
    # build 72: the Classic policy is called Route idle; an old StartPolicy Classic gets it
    check("79: a new game gives each airline its Policy at start (Route idle, named Classic, for a human); an unknown preset "
          "leaves the policy of its type", POL.policy_base("P1")["Name"] == "Route idle" and POL.policy_base("P3")["Name"] != "Route idle"
          and S.players["P1"].get("StartPolicy") == "Route idle")
    # ---- 78.4, 78.7: the documents' generated tables, examples and indexes match the code ----
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "doc_tables.py")], capture_output=True, text=True, cwd=root)
    check("documents: every example policy in HOW_IT_WORKS reads without problems, and section 12 and both indexes are up to "
          "date (tools/doc_tables.py)", r.returncode == 0 and r.stdout.strip().endswith(", 0 problems"))


def build44_checks():
    """build 44: errors in a red box that beeps once (88), wrapped lines and the turned-off warning (89), the range warning
    (90), airport names in policy lists (91), the airport lookup and the Airports list after a purchase (92), unsaved
    policy text kept (93), Buy also lists (94)"""
    print("Build 44")
    from airlinesim import policy as POL, web as W, saveload as SL

    def to_first():
        while True:
            G.advance_days(1)
            if U.current_date()[2] == 1:
                return

    def fresh():
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"},
                                             {"Name": "Three", "Type": "Inactive"}])
        S.players["P1"]["Cash"] = 5e6

    def full(code):
        for q in ("P2", "P3"):
            S.rights["LRT%s%s" % (code, q)] = {"Id": "LRT%s%s" % (code, q), "Player": q, "Airport": code, "Price": 1.0,
                                               "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}

    # ---- 91: airport names ----
    fresh()
    check("91: an airport by its full name, either part of a two-part name, any capitals, periods and spaces",
          [D.airport_code_of(x) for x in ("New Orleans", "azores", "Ponta Delgada", " new   orleans. ", "msy", "Fiji")]
          == ["MSY", "PDL", "PDL", "MSY", "MSY", "NAN"])
    pol, pr = POL.parse_policy("WestCoast = (Los Angeles, SFO)\nBuyFirst act list=(New Orleans, Azores), ((WestCoast))\n"
                               "Gateways act chains=((SFO, Honolulu, Wake Island))\n")
    check("91: names in lists, groups and gateway chains read as their codes; the text is kept as typed",
          not pr and [e["Airports"] for e in POL.list_entries(pol["Orders"]["BuyFirst"]["Settings"]["List"], pol["Groups"])]
          == [["MSY", "PDL"], ["LAX", "SFO"]] and "New Orleans" in POL.policy_to_text(pol)
          and POL.list_entries(pol["Orders"]["Gateways"]["Settings"]["Chains"], {})[0]["Airports"] == ["SFO", "HNL", "AWK"])
    st = POL.set_policy_text("P1", "BuyFirst act list=(Helsinky)\n")
    check("91: an unknown name is refused, with the closest airports", st.startswith("Rejected") and "did you mean Helsinki (HEL)" in st)
    st = POL.set_policy_text("P1", "Moscow = (HEL, LED)\nBuyFirst act list=((Moscow))\n")
    check("91: a group may not have an airport's name", st.startswith("Rejected") and "name of an airport" in st)
    check("91: the Policy page shows a list as the game reads it",
          POL.reads_as("(NYC, Azores), ((CHI, Detroit))", {}) == "New York (NYC) or Ponta Delgada, Azores (PDL); then all of "
          "Chicago (CHI), Detroit (DTT)")
    # ---- 89: wrapped lines; the orders a new text turns off ----
    pol, pr = POL.parse_policy("BuyFirst act list=(NYC,\n   BOS)\n    ask_when_done=on\nSpend act days=1\n")
    check("89a: a line that starts with a setting, or continues an open parenthesis, joins the line above",
          not pr and POL.list_entries(pol["Orders"]["BuyFirst"]["Settings"]["List"], {})[0]["Airports"] == ["NYC", "BOS"]
          and pol["Orders"]["BuyFirst"]["Settings"]["AskWhenDone"] is True and pol["Orders"]["Spend"]["Mode"] == "act")
    st = POL.set_policy_text("P1", "BuyFirst act list=(BOS)\n   ask_when_done=on\nSpend act days=1\n")
    check("89a: ... and the message says which line was joined", "joined to the line above" in st)
    st = POL.set_policy_text("P1", "BuyFirst act list=(BOS)\n")
    check("89b: the message warns which orders the new text turned off", "\u26a0 turned off: Spend" in st)
    # ---- 90: range warning ----
    st = POL.set_policy_text("P1", "BuyFirst act list=(Honolulu)\n")
    check("90: an airport out of reach of everything held or listed before it is warned about, with an airport that links it",
          not st.startswith("Rejected") and "Honolulu (HNL): nothing you hold or list before it is within" in st
          and "would link it to ATL" in st)
    st = POL.set_policy_text("P1", "BuyFirst act list=(Wake Island)\n")
    check("90: ... or, when no one airport does, says to list airports on the way", "no single airport links it" in st)
    st = POL.set_policy_text("P1", "BuyFirst act list=(SFO), (HNL), (AWK)\n")
    check("... not when the chain reaches it step by step", "nothing you hold" not in st)
    # ---- 94: Buy also ----
    pol, pr = POL.parse_policy("BuyFirst act list=(BOS)\nBuyAlso act list=(CHI)\nBuyAlso suggest list=(MIA, DTT)\n")
    check("94: any number of Buy also lines, each its own list and mode, written back in order",
          not pr and [(r["Mode"], r["Settings"]["List"]) for r in pol["Orders"]["BuyAlso"]["Rules"]] == [("act", "(CHI)"), ("suggest", "(MIA, DTT)")]
          and POL.policy_to_text(pol).count("BuyAlso") == 2)
    fresh()
    full("CHI")
    POL.set_policy_text("P1", "BuyFirst act list=(BOS)\nBuyAlso act list=(CHI), (PHL)\nBuyAlso act list=(MIA)\n")
    got = []
    for _ in range(3):
        G.advance_days(1)
        got.append(sorted(set(A.held_airports("P1"))))
        to_first()
    check("94: Buy these first first, then Buy also list 1 (CHI full, so PHL), then list 2: one airport per month",
          got == [["ATL", "BOS"], ["ATL", "BOS", "PHL"], ["ATL", "BOS", "MIA", "PHL"]])
    fresh()
    POL.set_policy_text("P1", "BuyAlso suggest list=(Houston)\n")
    G.advance_days(1)
    sug = [x for x in POL.suggestions("P1") if x["Order"] == "BuyAlso"]
    st = POL.accept_suggestion("P1", sug[0]["Id"]) if sug else ""
    G.advance_days(1)
    check("94: a Buy also list in suggest mode proposes, and OK buys it", sug and "HOU" in A.held_airports("P1"))
    # ---- 88: the error box and the beep switch ----
    W.UI["status"], W.UI["err_seq"] = "Rejected: test", 7
    page = W.layout("game", "Game", "")
    check("88: an error is a red box with a cross, numbered so it beeps once", 'class="status bad err"' in page and "\u2716 Rejected" in page
          and 'data-err="%d-7"' % W.START_STAMP in page and "window.asBeep" in page)
    W.UI["status"] = "Policy set; \u26a0 turned off: Titles"
    check("88: a warning is not an error (no box, no beep)", 'class="status warnline"' in W.layout("game", "Game", ""))
    W.do_action({"do": "beep", "on": ""})
    check("88: Beep on errors can be turned off on the Game page", W.UI["beep"] is False and 'data-beep="0"' in W.page_game({})
          and 'id="beep"' in W.page_game({}))
    W.do_action({"do": "beep", "on": "1"})
    W.UI["status"] = ""
    check("88: a save name with a bad character says which", "a space" in SL.name_problem("my game") and '"."' in SL.name_problem("a.b"))
    # ---- 92, 93: the Policy page ----
    page = W.page_policy({})
    check("92: the Policy page has Find an airport (every airport, with slots and distance) beside the lists, groups and text",
          page.count("class=\"findap\"") >= 3 and 'id="aplookup"' in page and '"c": "PDL"' in page and "Slots taken" in page)
    check("93: the policy forms keep unsaved text in the browser", page.count('class="keepdraft"') + page.count("keepdraft\"") >= 2
          and "asDraft_" in page and "Unsaved changes kept" in page and "cleardrafts" in page)
    fresh()
    W.UI["player"] = "P1"
    __import__("airlinesim.rights", fromlist=["x"]).buy_landing_rights("P1", "MIA")
    # build 104 (manual 2-d, 2-e): the box keeps the queued airport, fixed, its button Cancel; the table behind Show table
    pg = W.page_airports({})
    check("92: the Airports page keeps the airports for sale after the month's purchase (no Buy button)",
          'data-k="airports_for_sale"' in pg and "MIA Miami</option></select>" in pg
          and "Submit choices" not in pg and ">Buy</button>" not in pg)


def build45_checks():
    """build 45 (Richard, 25 Oct): an order line that repeats an earlier one is commented out and sent back to pick from"""
    print("Build 45")
    from airlinesim import policy as POL, policyfleet as POLF, web as W
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    POL.set_policy_text("P1", "RouteIdle act\nExpandByRange off\n")
    retry = {}
    st = POL.set_policy_text("P1", "RouteIdle act\nExpandByRange off\nExpandByRange act max_price=10000\n   min_share=0.5\n", retry)
    check("45: a repeated order is refused, and says the addition was commented out and to pick a line",
          st.startswith("Rejected") and "line 3: ExpandByRange appears twice. Your addition has been commented out. Pick which "
          "line you want to keep and press [Use this policy for now]." in st and POL.mode("P1", "ExpandByRange") == "off")
    check("45: the repeated line and the wrapped line joined to it come back as notes",
          retry.get("text", "").split("\n")[2:4] == ["# ExpandByRange act max_price=10000", "#    min_share=0.5"]
          and not POL.parse_policy(retry["text"])[1])
    W.UI["player"] = "P1"
    W.do_action({"do": "policy_text", "text": "RouteIdle act\nRouteIdle off\n"})
    page = W.page_policy({})
    check("45: the Policy page shows the text with the line commented out, once, with the policy in force kept aside",
          "# RouteIdle off" in page and "data-inforce=" in page and "# RouteIdle off" not in W.page_policy({}))
    W.UI["status"] = ""
    # ---- 96: line numbers beside the policy boxes; 97: in-page links stop below the top bar ----
    page = W.page_policy({})
    check("96: the policy text boxes are numbered (class lined), the rules boxes carry their order's title for the red box's link",
          page.count('class="lined"') >= 2 and 'data-title="Buy also"' in page and "Show line " in W.JS and "Line ' + c + ' of '" in W.JS)
    check("97: every element with an id keeps the top bar's height clear above it when a link jumps to it",
          "scroll-margin-top:calc(var(--hdr" in W.CSS and "setProperty('--hdr'" in W.JS)
    # ---- 98 / 107: Choose payback_months=999 (the old biggest_profit); 100: min_profit=any ----
    pol, probs = POL.parse_policy("Choose act payback_months=999 types=DC-4,DC-6 min_profit=any\n")
    txt = POL.policy_to_text(pol)
    check("107/100: Choose reads payback_months, a list of types and min_profit=any, and writes them back the same way",
          not probs and pol["Orders"]["Choose"]["Settings"]["Types"] == "DC-4, DC-6" and pol["Orders"]["Choose"]["Settings"]["MinProfit"] == "any"
          and "types=DC-4, DC-6" in txt and "min_profit=any" in txt and not POL.parse_policy(txt)[1])
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    for ap in ("NYC", "CHI", "LAX"):
        S.rights["LRT%sP1" % ap] = {"Id": "LRT%sP1" % ap, "Player": "P1", "Airport": ap, "Price": 1.0, "Purchased": [1945, 1, 1],
                                    "Effective": [1945, 1, 1]}
    for pb in (999, 6):
        S.queue[:] = [q for q in S.queue if not (q["Player"] == "P1" and q["Action"] == "BuyAircraft")]
        POL.set_policy_text("P1", "Spend act days= max_on_order=1\nChoose act payback_months=%d min_profit=any\n" % pb)
        day = POL._Day("P1")
        POLF.reserve_orders("P1", day)
        gains = {t: POLF.gain_somewhere("P1", t, day)[0] for t in D.available_types(U.current_year())}
        waits = {t: POLF.wait_months(t) for t in gains}
        want = max(gains, key=lambda t: ((gains[t] * max(0, pb - waits[t]) - D.aircraft_price(t)) / pb, -D.aircraft_price(t)))
        POLF.spend("P1")
        got = [x["Args"]["Type"] for x in A.queued_actions("P1", "BuyAircraft")]
        log = [x for x in POL.decision_log("P1") if x["Order"] == "Spend" and x["Result"] == "queued"]
        check("107/111: Choose payback_months=%d orders the type with the most profit over the months left after its wait for "
              "delivery, less price, / %d (%s), and the log shows the scores and the wait"
              % (pb, pb, want), got == [want] and log and ("Choose payback_months=%d" % pb) in log[-1]["Reason"]
              and "-month wait for delivery" in log[-1]["Reason"])
    # ---- 111: the months waiting for delivery earn nothing ----
    check("111: Choose's score counts the wait: $100,000 per month, $400,000, 6 months' wait, payback 24: (100,000 x 18 - 400,000) / 24",
          abs(POLF.choose_score(100000.0, 400000.0, 6, 24.0) - (100000.0 * 18 - 400000.0) / 24) < 1e-6
          and POLF.choose_score(100000.0, 400000.0, 30, 24.0) == -400000.0 / 24)
    S.queue[:] = [q for q in S.queue if not (q["Player"] == "P1" and q["Action"] == "BuyAircraft")]
    w0 = POLF.wait_months("DC-3")
    check("111: the wait is the lead time when the factory has room (DC-3: %d months)" % w0, w0 == max(1, D.lead_months("DC-3")))
    st = {"MinProfit": "any"}
    check("100: min_profit=any lets an estimated loss through, but not a type with nowhere to fly",
          POLF.min_profit_ok(-5000.0, st) and not POLF.min_profit_ok(-1e18, st) and not POLF.min_profit_ok(-5000.0, {"MinProfit": 0.0}))
    # ---- 99: Replace right-sizes a route moving to a bigger type, and may close the weakest routes at the fleet limit ----
    pol, probs = POL.parse_policy("Replace act right_size=off close_routes=on min_short_routes=12 min_long_routes=4\n")
    rs = pol["Orders"]["Replace"]["Settings"]
    t1 = POL.policy_to_text(pol)
    t2 = POL.policy_to_text(POL.parse_policy("Replace act\n")[0])
    check("99: Replace reads right_size, close_routes, min_short_routes=N1 and min_long_routes=N2; the minima show only with close_routes",
          not probs and rs["RightSize"] is False and rs["CloseRoutes"] is True and rs["MinShortRoutes"] == 12 and rs["MinLongRoutes"] == 4
          and "min_short_routes=12 min_long_routes=4" in t1 and "right_size=on" in t2 and "min_short_routes" not in t2)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTNYCP1"] = {"Id": "LRTNYCP1", "Player": "P1", "Airport": "NYC", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", [U.home_base(), "NYC"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for _ in range(6):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 1, 1], U.home_base()), rid)
    while U.current_date()[2] != 1:
        G.advance_days(1)
    day = POL._Day("P1")
    k = POLF._right_size("P1", day, rid, 6, "DC-4")
    POL.set_policy_text("P1", "Replace act payback_months=100000 max_aircraft_replaced_per_month=10\n")
    POLF.replace("P1")
    reps = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Replace|")]
    plan = S.players["P1"].get("PolicyRightSize", {}).get(rid)
    check("99: right_size: a route of 6 DC-3s moving to the bigger DC-4 gets only as many as carry its passengers, all ordered in one month",
          1 <= k < 6 and len(reps) == k and plan and plan["Keep"] == k and plan["From"] == 6
          and day.passengers(rid, k, "DC-4") >= day.passengers(rid, 6) - 0.5)
    POLF.replace("P1")
    again = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Replace|")]
    check("99: ... and no more are ordered for that route the next time", len(again) == k)
    # the new aircraft arrive (as if delivered): the route's other DC-3s are sold
    S.queue[:] = [q for q in S.queue if q["Action"] != "BuyAircraft"]
    S.players["P1"]["PolicyReplace"] = []
    POL.set_policy_text("P1", "Replace off\n")
    olds = [a["Id"] for a in A.aircraft_of("P1") if a["Route"] == rid]
    for _ in range(k):
        A.assign_route("P1", A.create_aircraft("P1", "DC-4", [10, 80, 10], list(U.current_date()), U.home_base()), rid)
    G.advance_days(3)
    check("99: ... once the new aircraft fly the route, its old ones are sold and the plan is done (whatever Replace's mode now)",
          not [a for a in olds if a in S.aircraft] and rid not in S.players["P1"]["PolicyRightSize"]
          and len([a for a in A.aircraft_of("P1") if a["Route"] == rid]) == k)
    # closing routes at the fleet limit
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.config["Demand"]["IncomeThreshold"] = False; S.market_cache = {}    # to-do 467: this checks which aircraft earns more where, so the demand before the income threshold
    S.players["P1"]["Cash"] = 9e6
    for ap in ("NYC", "CHI", "MIA", "WAS"):
        S.rights["LRT%sP1" % ap] = {"Id": "LRT%sP1" % ap, "Player": "P1", "Airport": ap, "Price": 1.0, "Purchased": [1945, 1, 1],
                                    "Effective": [1945, 1, 1]}
    for ap in ("NYC", "CHI", "MIA"):
        A.create_route("P1", [U.home_base(), ap])
    G.advance_days(1)
    for r in A.routes_of("P1"):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 1, 1], U.home_base()), r["Id"])
        r["Created"] = [1945, 1, 1]
    while U.current_date()[2] != 1:
        G.advance_days(1)
    S.config["MaxFleetSize"] = 3
    S.routes[A.routes_of("P1")[0]["Id"]]["Created"] = list(U.current_date())
    young = A.routes_of("P1")[0]["Id"]
    POL.set_policy_text("P1", "Replace act payback_months=100000 right_size=off close_routes=on min_short_routes=3\n")
    POLF.replace("P1")
    kept = not [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Close|")]
    POL.set_policy_text("P1", "Replace act payback_months=100000 right_size=off same_role=on close_routes=on min_short_routes=2 "
                              "max_aircraft_replaced_per_month=5\n")
    POLF.replace("P1")
    freed = [x["Args"]["Aircraft"] for x in A.queued_actions("P1", "UnassignRoute")]
    retired = S.players["P1"].get("PolicyRetire", [])
    check("99: close_routes: at the fleet limit no route is closed below min_short_routes; and with same_role, no newer "
          "short-haul type being on sale, no route is closed at all (moving DC-3s from route to route frees no place in the fleet)",
          kept and not freed and not retired
          and not [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Close|")])
    POL.set_policy_text("P1", "Replace act payback_months=100000 right_size=off close_routes=on min_short_routes=1 "
                              "max_aircraft_replaced_per_month=5\n")
    POLF.replace("P1")
    closes = [x for x in A.queued_actions("P1", "BuyAircraft") if x["Args"].get("Tag", "").startswith("Close|")]
    check("99: ... without same_role a newer long-haul DC-4 that earns more elsewhere is bought for the next route closed, "
          "its DC-3 traded in",
          len(closes) == 1 and closes[0]["Args"]["Type"] == "DC-4" and S.aircraft[closes[0]["Args"]["TradeIn"]]["Route"] in retired
          and young not in retired)
    S.config["MaxFleetSize"] = 100
    # an aircraft looking for a route is not sent to a route being closed (here the only route it could fly)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.rights["LRTNYCP1"] = {"Id": "LRTNYCP1", "Player": "P1", "Airport": "NYC", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", [U.home_base(), "NYC"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    S.players["P1"].setdefault("PolicyRetire", []).append(rid)
    a0 = A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 1, 1], U.home_base())
    plan, _, _ = POL.plan_for("P1", S.aircraft[a0], POL._Day("P1"), POL.settings("P1", "RouteIdle"))
    check("99: ... and Route every idle aircraft sends no aircraft to a route being closed", plan is None)
    S.config["MaxFleetSize"] = 100


def build46_checks():
    """build 46: to-do 107 (old policies converted, every order accounted for and the offered fix, Trim losers, Replace
    with no monthly limit) and to-do 106 (new aircraft only for routes they can reach from the home base)"""
    print("Build 46")
    from airlinesim import policy as POL, policyfleet as POLF, policytext as PT
    # ---- old policy text is converted once, in the same place ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    old = ("name = Old\nCashFloor act amount=100000 months=0.25\nOrderAircraft act type=best days=1,15 count=all cash_above=300000\n"
           "FleetMix act short=20 long=80\nReplace act payback_months=24 alternate=on\nRouteIdle act\n")
    check("107: old policy text is recognised", PT.has_old(old) and not PT.has_old(POL.PRESETS["Autopilot"]))
    res = POL.set_policy_text("P1", old)
    o = POL.policy_base("P1")["Orders"]
    check("107: an old policy is converted: Cash floor to Reserve, the rule to Spend and Choose (best: payback_months=24), "
          "Fleet mix to Mix; the message says so line by line",
          starts(res, "Policy \"Old\" set") and "written in today's orders" in res and "CashFloor became Reserve" in res
          and "cash_above" in res and "alternate is dropped" in res
          and o["Reserve"]["Mode"] == "act" and o["Reserve"]["Settings"]["Amount"] == 100000 and o["Reserve"]["Settings"]["Months"] == 0.25
          and o["Spend"]["Mode"] == "act" and o["Spend"]["Settings"]["Days"] == "1,15" and o["Choose"]["Settings"]["PaybackMonths"] == 24
          and o["Mix"]["Mode"] == "act" and (o["Mix"]["Settings"]["Short"], o["Mix"]["Settings"]["Long"]) == (20, 80)
          and o["Mix"]["Settings"]["Wait"] is True and o["Replace"]["Mode"] == "act" and o["TrimLosers"]["Mode"] == "off")
    staged = ("OrderAircraft act type=biggest_profit days=1\nif (fleet_with_orders < 12) then\n  FleetMix short=100 long=0\nelse\n"
              "  do_not_buy_short_haul\nend if\n")
    text, notes = PT.convert_old(staged)
    pol, probs = POL.parse_policy(text)
    check("107: old lines in if branches become Mix lines in the same branches; biggest_profit becomes payback_months=999",
          not probs and "  Mix act short=100 long=0" in text and "  Mix act short=0 long=100" in text and "payback_months=999" in text
          and PT.orders_in_blocks(pol) == {"Mix"})
    # ---- a saved game's old policy (a dict) is converted when it is first used ----
    blank = POL.blank_policy("Saved")
    for k in ("Reserve", "Spend", "Mix", "Choose", "TrimLosers"):
        del blank["Orders"][k]
    blank["Orders"]["CashFloor"] = {"Mode": "act", "Settings": {"Amount": 50000.0, "Months": 1.0}}
    blank["Orders"]["OrderAircraft"] = {"Mode": "act", "Settings": {}, "Rules": [{"Mode": "act", "Settings": {"Type": "DC-3", "Days": "1"}}]}
    S.players["P1"]["Policy"] = blank
    o = POL.policy_base("P1")["Orders"]
    check("107: an old policy kept in a saved game is converted on first use (Reserve 50000, Choose types=DC-3, Mix 100/0)",
          "CashFloor" not in o and o["Reserve"]["Settings"]["Amount"] == 50000 and o["Choose"]["Settings"]["Types"] == "DC-3"
          and o["Mix"]["Settings"]["Short"] == 100 and "OrderAircraft" not in S.players["P1"]["Policy"]["Orders"])
    # ---- every order accounted for: the Policy page refuses and offers the fix ----
    r = {}
    res = POL.set_policy_text("P1", "name = Short\nSpacing act\n", retry=r, strict=True)
    check("107: the Policy page refuses a policy that leaves orders out, and puts the fix in the box: each missing order, off, "
          "with its defaults, marked # added", starts(res, "Rejected") and "is missing" in res and r.get("fix")
          and r["text"].count("# added:") == len(POL.ORDERS) - 1 and "Spend off share=1" in r["text"])
    res = POL.set_policy_text("P1", r["text"], strict=True)
    check("... the fixed text is taken as it is", starts(res, "Policy \"Short\" set") and POL.mode("P1", "Spacing") == "act")
    full = PT.check(POL.PRESETS["Off"])[1]
    base = "\n".join(x for x in full.splitlines() if not x.startswith("Mix "))
    r = {}
    res = POL.set_policy_text("P1", base + "\nif (cash > 1000000) then\n  Mix act short=20 long=80\nend if\n", retry=r, strict=True)
    check("107: a block without an else is refused; the fix adds an else with the then branch's lines",
          starts(res, "Rejected") and "has no else" in res and "else\n" in r["text"] and r["text"].count("Mix act short=20 long=80") == 2)
    r = {}
    res = POL.set_policy_text("P1", base + "\nif (cash > 1000000) then\n  Mix act short=20 long=80\nelse\n  Spacing act\nend if\n",
                              retry=r, strict=True)
    check("107: an order set in one branch but not another is refused; the fix copies its line into that branch, and Spacing, set "
          "both outside and inside, is moved into the block", starts(res, "Rejected") and "not in its else branch" in res
          and "both outside the if blocks" in res and r["text"].count("Mix act short=20 long=80") == 2)
    res = POL.set_policy_text("P1", r["text"], strict=True)
    check("... and the fixed text is taken", starts(res, "Policy"), )
    check("107: every preset accounts for every order", all(not PT.check(POL.PRESETS[n])[0] for n in POL.PRESETS))
    from airlinesim import web as W
    W.UI["player"] = "P1"
    st = W.do_action({"do": "policy_text", "text": "name = Web\nReprice act\n"})
    page = W.page_policy({})
    check("107: on the Policy page the fix comes back in the text box, marked, with a Use this policy for now button (OK until build 71) and the policy in force kept aside",
          starts(st, "Rejected") and "# added:" in page and 'data-fix="1"' in page and '<button data-key="u" title="key U" data-save="1">Use this policy for now</button>' in page
          and "data-inforce=" in page and 'data-fix="1"' not in W.page_policy({}))
    pol = POL.policy_base("P1")
    page = W.page_policy({})
    W.UI["status"] = ""
    check("107: an order set in the if blocks shows on the orders form as set there, with no mode to choose",
          ("in the if blocks" in page) == bool(PT.orders_in_blocks(pol)) and ('name="mode_Mix"' in page) != ("Mix" in PT.orders_in_blocks(pol)))
    # ---- Replace: no monthly limit by default; alternate is gone ----
    check("107: Replace's max_aircraft_replaced_per_month defaults to 0 (no limit) and alternate is gone",
          POL.default_settings("Replace")["MaxAircraftReplacedPerMonth"] == 0 and "Alternate" not in POL.default_settings("Replace"))
    # ---- 106: only routes a new aircraft can reach from the home base ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    for ap in ("CHI", "LON", "PAR"):
        S.rights["LRT%sP1" % ap] = {"Id": "LRT%sP1" % ap, "Player": "P1", "Airport": ap, "Price": 1.0, "Purchased": [1945, 1, 1],
                                    "Effective": [1945, 1, 1]}
    A.create_route("P1", ["LON", "PAR"])
    G.advance_days(1)
    lp = [r_["Id"] for r_ in A.routes_of("P1") if set(r_["Airports"]) == {"LON", "PAR"}][0]
    aps = POLF.airports_by_delivery("P1", "DC-3")
    reach = POLF.reachable(aps, D.aircraft_type("DC-3")["Range"])
    day = POL._Day("P1")
    g, where, spot = POLF.gain_somewhere("P1", "DC-3", day)
    check("106: a DC-3 delivered at Atlanta cannot reach London or Paris, so neither the route LON-PAR nor a new pair there counts",
          "CHI" in reach and "LON" not in reach and "PAR" not in reach and spot is not None and spot != ("route", lp)
          and "LON" not in where and "PAR" not in where)
    # ---- Trim losers ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", ["ATL", "CHI"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    a1, a2 = [A.create_aircraft("P1", "DC-3", [10, 80, 10], [1945, 6, 1], "ATL") for _ in range(2)]
    A.assign_route("P1", a1, rid)
    A.assign_route("P1", a2, rid)
    while U.current_date()[2] != 1:
        G.advance_days(1)
    mi = U.current_month_index()

    def lose(aid, months, amount=-20000.0):
        for m in months:
            rows = S.stats.setdefault(str(m), {})
            for k in [k for k in rows if k.split("|")[2] == aid]:
                del rows[k]
            v = [0.0] * U.STAT_LENGTH
            v[0], v[7], v[10] = 40.0, 10000.0, 10000.0 - amount
            rows["P1|%s|%s|ATL|CHI" % (rid, aid)] = v
    for aid in (a1, a2):
        S.aircraft[aid]["RouteSince"] = U.days_from_civil([1945, 9, 10])
    lose(a1, [mi - 1, mi - 2])
    lose(a2, [mi - 1, mi - 2], 5000.0)
    POL.set_policy_text("P1", "TrimLosers act settle_months=2 move_after=1 sell_after=2 sell_when_short=off\n")
    st = POL.settings("P1", "TrimLosers")
    check("107: Trim losers counts the losing months in a row on the current route (2 for the loser, 0 for the other)",
          POLF.losing_streak("P1", S.aircraft[a1], st)[0] == 2 and POLF.losing_streak("P1", S.aircraft[a2], st)[0] == 0)
    S.aircraft[a2]["RouteSince"] = U.days_from_civil(U.month_from_index(mi - 1) + [3])
    lose(a2, [mi - 1])
    check("107: ... a month that began less than settle_months after it joined is not judged",
          POLF.losing_streak("P1", S.aircraft[a2], st)[0] == 0)
    # to-do 533 (Richard 8 Dec 2026): a route made by hand is judged as the policy's own; Keep last keeps its last aircraft
    keep_on = dict(S.aircraft[a2])
    S.aircraft[a2]["Route"] = ""            # a1 is the route's only aircraft for the moment
    A.set_route_keep_last("P1", rid, True)
    POLF.trim_losers("P1")
    check("533: Trim losers leaves the last aircraft of a route with Keep last on where it is, and flags the route as losing",
          not A.queued_actions("P1", "UnassignRoute") and not A.queued_actions("P1", "SellAircraft")
          and S.routes[rid].get("PolicyLosing", {}).get("Months") == 2
          and any("whose Keep last switch is on" in m.get("Text", "") for m in S.messages if m.get("Player") in ("P1", None)))
    W.UI["player"] = "P1"
    check("533: ... and the Routes page says so", "Keep last on and losing money" in W.ROUTES["routes"]({}))
    S.aircraft[a2]["Route"] = keep_on["Route"]
    A.set_route_keep_last("P1", rid, False)
    S.routes[rid].pop("PolicyLosing", None)
    POLF.trim_losers("P1")
    un = [q for q in A.queued_actions("P1", "UnassignRoute") if q["Args"]["Aircraft"] == a1]
    check("107/533: after move_after losing months the aircraft is taken off its route (made by hand: judged as any other) and "
          "kept off that city pair for a month",
          un and a1 in S.players["P1"]["PolicyTrimMoved"] and S.players["P1"]["AIAvoid"].get(a1)
          and not A.queued_actions("P1", "SellAircraft"))
    S.queue[:] = [q for q in S.queue if q["Action"] != "UnassignRoute"]
    S.players["P1"]["PolicyTrimMoved"][a1] = {"Route": "R9999", "Day": U.current_day() - 60}
    POLF.trim_losers("P1")
    check("107: ... and one moved already that loses sell_after months in a row on its next route is sold",
          [q["Args"]["Aircraft"] for q in A.queued_actions("P1", "SellAircraft")] == [a1])
    S.queue[:] = [q for q in S.queue if q["Action"] != "SellAircraft"]
    S.players["P1"]["PolicyTrimMoved"].pop(a1, None)
    keep = POLF._month_feed
    POLF._month_feed = lambda p, m: {rid: 100000.0}
    try:
        k = POLF.losing_streak("P1", S.aircraft[a1], st)[0]
    finally:
        POLF._month_feed = keep
    check("107: a feeder whose connecting passengers bring the airline more than its own legs lose is not a loser", k == 0)
    POL.set_policy_text("P1", "TrimLosers act sell_when_short=on\nReserve act amount=1e9 months=0\n")
    POLF.trim_losers("P1")
    sold = [q["Args"]["Aircraft"] for q in A.queued_actions("P1", "SellAircraft")]
    check("107: sell_when_short: with cash below the reserve the worst loser is sold (move_after=1 moves it otherwise)",
          a1 in sold or [q for q in A.queued_actions("P1", "UnassignRoute") if q["Args"]["Aircraft"] == a1])


def build48_checks():
    """build 48: to-dos 101 (seed choice), 102 (keys), 103 (how to fix), 104 (preset remembered), 114, 115 (shuffled
    world, map sizes), 116 (Expand by range rank and regions)"""
    print("Build 48")
    from airlinesim import policy as POL, policyrights as POLR, saveload as SL, web as W
    players = [{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}, {"Name": "Idle", "Type": "Inactive"}]
    # ---- 101: the seed ----
    G.new_game(home_base="ATL", players=players, seed=777)
    a = (S.config["RandomSeed"], S.config["SeedChoice"], S.economy["RNG"])
    G.new_game(home_base="ATL", players=players, seed="random")
    b = (S.config["RandomSeed"], S.config["SeedChoice"])
    check("101: a specified seed is used and kept in the game; from the clock gives a seed of its own, also kept",
          a == (777, "specified", 777) and b[1] == "random" and b[0] >= 1 and b[0] != 12345
          and "Seed %d (from the clock)" % b[0] in S.messages[-1]["Text"])
    G.new_game(home_base="ATL", players=players)
    check("101: with no choice the game plays the baseline seed of data/config.json", S.config["RandomSeed"] == 12345)
    # ---- 115: the shuffled world ----
    real = {c: (D.airport(c)["Pop"], D.airport(c)["Income"], D.airport(c)["Region"]) for c in D.airport_codes()}
    nyc_price = D.landing_rights_price("NYC")
    G.new_game(home_base="ATL", players=players, world="region", world_seed=7)
    sh = {c: (D.airport(c)["Pop"], D.airport(c)["Income"]) for c in D.airport_codes()}
    moved = [c for c in sh if sh[c] != real[c][:2]]
    same_regions = all(sorted(map(str, [sh[c] for c in sh if real[c][2] == r])) == sorted(map(str, [real[c][:2] for c in real if real[c][2] == r]))
                       for r in D.regions())
    fixed = all(sh[c] == real[c][:2] for c in S.config["WorldFixed"] + ["BSB", "BCV"])
    check("115: a world shuffled within regions deals each region's own numbers among its airports; fuel stops and later "
          "airports keep theirs", len(moved) > 80 and same_regions and fixed and bool(D.airport("NYC").get("DemandOf")))
    src = D.airport("NYC")["DemandOf"]
    check("115: landing-rights prices follow the numbers an airport was dealt, measured against the real New York",
          D.landing_rights_price("NYC") == round(max(500, 20000 * D.city_population("NYC", 1946.0) / D.interp_log(real["NYC"][0], 1946.0))
                                                 * D.price_level(1946)) and D.landing_rights_price("NYC") != nyc_price)
    for _ in range(2):
        G.advance_to_next_month()
    cash = [S.players[x]["Cash"] for x in U.player_ids()]
    SL.save_game("Test_b48_world")
    G.new_game(home_base="ATL", players=players)
    check("115: the real world comes back with a new game", not any(D.airport(c).get("DemandOf") for c in D.airport_codes()))
    SL.load_game("Test_b48_world", current_config=True)
    check("115: a saved shuffled world loads as it was (also with today's data/config.json), with its seeds",
          D.airport("NYC").get("DemandOf") == src and S.config["WorldSeed"] == 7 and S.config["WorldShuffle"] == "region"
          and [S.players[x]["Cash"] for x in U.player_ids()] == cash)
    G.new_game(home_base="ATL", players=players, world="world", world_seed=7)
    check("115: a world shuffled worldwide may give an airport another region's numbers",
          any(real[D.airport(c)["DemandOf"]][2] != D.airport(c)["Region"] for c in D.airport_codes() if D.airport(c).get("DemandOf")))
    html = W.page_map({"cf": "1", "region": "World", "who": "all", "size": "1"})
    check("115: Show size draws a grey circle for each open airport, its population in the hover text, no colour coding",
          html.count('class="popsize"') >= 100 and "numbers dealt from" in html and 'fill="var(--muted)"' in html
          and 'name="size" value="1" checked' in html)
    check("115: the header says the world is shuffled", "shuffled worldwide, world seed 7" in W.page_game({}))
    # ---- 116 and 114: Expand by range ----
    G.new_game(home_base="ATL", players=players)
    pol, probs = POL.parse_policy("ExpandByRange act rank=Market regions=northamerica, westerneurope prefer_usable=off")
    st = pol["Orders"]["ExpandByRange"]["Settings"]
    _, probs2 = POL.parse_policy("ExpandByRange act regions=Europe")
    check("116: rank and regions read as typed (capitals and spaces do not matter); an unknown region names the regions",
          not probs and st["Rank"] == "market" and st["Regions"] == "NorthAmerica, WesternEurope" and st["PreferUsable"] is False
          and any("no region Europe" in x and "WesternEurope" in x for x in probs2))
    POL.set_policy_text("P1", "ExpandByRange act rank=population regions=home")
    pick = POLR.expand_pick("P1")
    reach = POLR.reach("P1")
    cands = [c for c in A.available_airports("P1") if D.airport(c)["Region"] == "NorthAmerica"
             and min(U.distance(c, o) for o in A.held_airports("P1")) <= reach]
    big = max(cands, key=lambda c: D.city_population(c, float(U.current_year())))
    check("116: rank=population regions=home buys the largest airport of the home region within reach",
          pick and pick[0] == big and "rank=population" in pick[1] and "regions: NorthAmerica" in pick[1])
    # 114: an airport near only rights not yet usable comes after one near usable rights
    far = "SEA" if "SEA" in D.airport_codes() else "LAX"
    S.counters["Rights"] += 1
    rid = "LR%04d" % S.counters["Rights"]
    S.rights[rid] = {"Id": rid, "Player": "P1", "Airport": far, "Price": 0.0, "Purchased": list(U.current_date()),
                     "Effective": [2000, 12, 31]}
    POL.set_policy_text("P1", "ExpandByRange act rank=population")
    pick_on = POLR.expand_pick("P1")
    POL.set_policy_text("P1", "ExpandByRange act rank=population prefer_usable=off")
    pick_off = POLR.expand_pick("P1")
    usable = [o for o in A.held_airports("P1") if A.rights_effective_q("P1", o)]
    check("114: with rights bought but not yet usable, Expand by range buys first near the airports it can use now",
          pick_on and any(U.distance(pick_on[0], o) <= reach for o in usable)
          and (pick_off[0] == pick_on[0] or not any(U.distance(pick_off[0], o) <= reach for o in usable)))
    del S.rights[rid]
    check("114: the Computer preset keeps the computers' own choice (prefer_usable=off), so their cash stays the same",
          POL.parse_policy(POL.PRESETS["Simple"])[0]["Orders"]["ExpandByRange"]["Settings"]["PreferUsable"] is False)
    # ---- 103: how to fix ----
    _, pr = POL.parse_policy("Reserve act amount=0, months=0.5\nSpnd act\nSpend acts\nChoose act payback_months:24\nReserve2 off")
    joined = " | ".join(pr)
    check("103: refusals say how to fix the mistake where the game can tell",
          "remove the comma after amount=0" in joined and "did you mean Spend?" in joined and "did you mean act?" in joined
          and "write = instead of :, as payback_months=24" in joined)
    _, pr = POL.parse_policy("Reserve act cash_share=20%\nif cash > 1 then\nReprice act\n")
    check("103: a percentage becomes a share, and an if without end if says where end if goes",
          any("as cash_share=0.2" in x for x in pr) and any("add a line end if" in x for x in pr))
    # ---- 104: the preset last chosen ----
    W.do_action({"do": "policy_load", "preset": "Ask me first"})
    POL.set_policy_text("P1", POL.PRESETS["Off"])
    html = W.page_policy({})
    check("104: the Preset list shows the preset last loaded, and nothing is loaded until Load preset",
          W.UI.get("preset_last") == "Ask me first" and '<option value="Ask me first" selected>' in html
          and POL.policy_of("P1")["Name"] == "Off")
    # ---- 102: keys ----
    page = W.page_game({})
    check("102: every page has a key shown in the menu, and the main buttons have keys (? lists them)",
          all('data-page-key="%s"' % k in W.layout("game", "Game", "") for k in "1234567890tel")
          and 'data-key="p"' in html and 'data-key="u"' in html and "window.asKeys" in W.JS and "? all keys" in W.layout("game", "Game", ""))


def build47_checks():
    """build 47: to-do 105 (the computers' rules as orders, the Computer preset)"""
    print("Build 47")
    import copy
    from airlinesim import policy as POL, policyrights as POLR, reports as RP
    pol, probs = POL.parse_policy(POL.PRESETS["Simple"])
    o = pol["Orders"]
    check("105: the Computer preset reads without problems and sets the computers' rules as orders",
          not probs and o["Choose"]["Settings"]["Estimate"] == "quick" and o["TrimLosers"]["Settings"]["Judge"] == "aircraft"
          and o["Auctions"]["Mode"] == "act" and o["Reserve"]["Settings"]["Largest"] is True
          and o["ExpandByRange"]["Settings"]["Reach"] == "affordable" and o["Spend"]["Settings"]["Every"] == 7
          and o["Mix"]["Mode"] == "off" and o["Replace"]["Mode"] == "off")
    cl = POL.parse_policy(POL.PRESETS["Route idle"])[0]["Orders"]
    check("105: the Route idle preset (Classic until build 71b) routes and spaces (build 72: re-pricing is the Months column's)",
          [k for k, v in cl.items() if v["Mode"] != "off"] == ["RouteIdle", "Spacing"])
    _, probs = POL.parse_policy("Choose act estimate=fast\nTrimLosers act judge=Aircraft")
    check("105: a setting that takes a word says which words it takes; capitals do not matter",
          any("estimate=fast: use projected or quick" in p for p in probs) and len(probs) == 1)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"},
                                         {"Name": "Idle", "Type": "Inactive"}])
    POL.set_policy_text("P2", POL.PRESETS["Simple"])      # build 59: the computers start on Autopilot
    pl = S.players["P2"]
    pl["Cash"] = 300000.0
    cost = RP.month_totals("P2", U.current_month_index() - 1)["Cost"]
    check("105: the Computer preset's Reserve is the computers' reserve: the largest of $5,000 at today's prices, a fifth of "
          "cash and 0.15 of last month's costs",
          POLR.cash_floor("P2") == max(5000 * D.price_level(U.current_year()), 0.2 * pl["Cash"], 0.15 * cost) == 60000.0)
    # a computer saved by builds 35-46 (Classic preset, decision days in AILastDecision) is moved to the Computer preset
    pl["Policy"] = copy.deepcopy(POL.preset_policy("Route idle"))
    pl["Policy"]["Name"] = "Classic"        # as such a save has it
    pl.pop("PolicyTurns", None)
    pl["AILastDecision"], pl["AIReviewMonth"] = 3, 5
    up = POL.upgrade_computers()
    check("105: a saved computer on the Classic preset plays the Computer preset, keeping its decision days; a human is left alone",
          up == ["P2"] and POL.policy_of("P2")["Name"] == "Simple" and POL.policy_of("P1")["Name"] == "Off"
          and pl["PolicyTurns"] == {"TrimLosers": 3, "Spend": 3, "Auctions": 3} and pl["PolicyTrimMonth"] == 5
          and POL.upgrade_computers() == [])
    d = U.current_day()
    pl["PolicyTurns"]["Spend"] = d - 6
    first = POL.turn_due("P2", "Spend", 7)
    pl["PolicyTurns"]["Spend"] = d - 7
    second = POL.turn_due("P2", "Spend", 7)
    check("105: an order with every=7 has its turn 7 days after the last one", not first and second and pl["PolicyTurns"]["Spend"] == d
          and POL.turn_due("P2", "Auctions", 0))
    for _ in range(3):
        G.advance_to_next_month()
    orders = {e["Order"] for e in POL.decision_log("P2") if e["Result"].startswith("queued")}
    check("105: the computer's purchases come from its orders and are in its decision log (Expand by range, Spend)",
          {"ExpandByRange", "Spend"} <= orders and len(S.aircraft) > 0)
    # the Game Admin may change a computer's policy, not a human's
    from airlinesim import web as W
    W.UI["admin"], W.UI["view"] = True, "P2"
    text = POL.policy_to_text(POL.policy_base("P2")).replace("Spend act", "Spend off")
    res = W.do_action({"do": "policy_text", "text": text})
    W.UI["view"] = "P1"
    res2 = W.do_action({"do": "policy_text", "text": POL.policy_to_text(POL.policy_base("P1"))})
    W.UI["admin"] = False
    check("105: the Game Admin may change a computer airline's policy, and still not a human's",
          POL.mode("P2", "Spend") == "off" and not starts(res, "Rejected") and starts(res2, "Rejected"))
    # ---- the map names every route crossing it when zoomed in around an airport (Richard, 27 Oct) ----
    html = W.page_map({"cf": "1", "region": "around", "center": "ATL", "radius": "250", "names": "1", "who": "all"})
    crossing = [r for r in S.routes.values() if "ATL" in r["Airports"]]
    check("map: zoomed in around an airport, every route from it is named on the map (the middle of a long leg is off it)",
          crossing and all(">%s</text>" % r["Name"] in html for r in crossing))
    # ---- 113: Go to and the page keys by each long table ----
    check("113: each long table has a Go to box and its B / N hint by its Back and Next buttons; the header keeps D, W, M",
          "Go to: row, route or airport" in W.JS and "keys B / N back / next page" in W.JS
          and "keys: D day, W week, M month, " in open(W.__file__, encoding="utf-8").read())
    # ---- 112: a feeder earns connecting credit only for seats the onward flights would not have sold ----
    from airlinesim import policyfleet as POLF
    mi = U.current_month_index() - 1
    S.economy.setdefault("Demand", {})[str(mi)] = {}
    feed = [0.0] * 18
    feed[3 + 1] = 10.0                                  # 10 economy passengers BOS-LAX changing at CHI
    S.economy["Demand"][str(mi)]["P1|RF|BOS|LAX|C:CHI"] = feed
    full = POLF._month_feed("P1", mi)["RF"]
    local = [0.0] * 18
    local[6 + 1] = 4.0                                  # the CHI-LAX flights turned 4 local economy passengers away
    S.economy["Demand"][str(mi)]["P1|RL|CHI|LAX|"] = local
    cut = POLF._month_feed("P1", mi)["RF"]
    d1, d2 = U.distance("BOS", "CHI"), U.distance("CHI", "LAX")
    want = 10 * A.connection_price("P1", "BOS", "LAX")[1] * d2 / (d1 + d2)
    local[6 + 1] = 40.0
    none = POLF._month_feed("P1", mi)["RF"]
    check("112: connecting credit counts only seats the onward flights would not have sold: full with none turned away, "
          "6 of 10 when 4 were turned away, none when 10 or more were",
          abs(full - want) < 1e-6 and abs(cut - 0.6 * want) < 1e-6 and none == 0.0)
    # ---- 110: the analysis record and the Compare page ----
    from airlinesim import analysis as AN

    def short_game(on):
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C1", "Type": "Computer"},
                                             {"Name": "C2", "Type": "Computer"}])
        if not on:
            AN.set_on(False)
        for _ in range(8):
            G.advance_to_next_month()
        return [round(p["Cash"], 2) for p in S.players.values()], copy.deepcopy(S.analysis)
    cash_off, rec_off = short_game(False)
    cash_on, rec = short_game(True)
    check("110: the analysis record changes nothing in play: the same game with it off and on ends with the same cash",
          cash_off == cash_on and not rec_off["Months"])
    m = rec["Months"][str(U.current_month_index() - 1)]
    c1 = m["P2"]
    check("110: each month is recorded for every airline: money, fleet, buying, types, routes, and the policy as written",
          rec["On"] and rec["Since"] == 1 and AN.months() == list(range(1, U.current_month_index()))
          and set(m) == {"P1", "P2", "P3"} and c1["NetWorth"] > 0 and 1 <= sum(c1["Fleet"].values()) <= len(A.aircraft_of("P2"))   # build 59: Autopilot's deliveries on the 1st
          and c1["Types"] and all(len(v) == 6 for v in c1["Types"].values())
          and any(r["Aircraft"] and r["Miles"] > 0 for r in c1["Routes"].values())
          and sum(sum(x["P2"]["Ordered"].values()) for x in rec["Months"].values()) >= 1
          and rec["Policies"]["P2"][0][0] == 1 and "Choose act" in rec["Policies"]["P2"][0][1] and len(rec["Policies"]["P2"]) == 1)
    POL.set_policy_text("P1", POL.PRESETS["Autopilot"])
    G.advance_to_next_month()
    check("110: a changed policy is kept with the month it was in force from",
          len(S.analysis["Policies"]["P1"]) == 2 and S.analysis["Policies"]["P1"][1][0] == U.current_month_index() - 1
          and AN.policy_at(S.analysis, "P1", 1) != AN.policy_at(S.analysis, "P1", U.current_month_index() - 1))
    pages = {t: W.page_compare({"topic": t, "s_A_P1": "1", "s_A_P2": "1"}) for t, _ in W.COMPARE_TOPICS}
    check("110: the Compare page shows money, buying, types, routes and policies for the airlines chosen",
          all("Traceback" not in v and "Me" in v and "C1" in v for v in pages.values())
          and "Net worth at each month" in pages["money"] and "aircraft ordered and sold" in pages["buying"]
          and "Profit per aircraft-month" in pages["types"] and "routes by length" in pages["routes"]
          and "&#8800;" in pages["policies"] and "Turn it off" in W.analysis_switch())
    d = tempfile.mkdtemp()
    old_dir = SL.saves_directory
    SL.saves_directory = lambda dd=None: d
    try:
        G.save_game("Other")
        both = W.page_compare({"topic": "money", "game": "Other", "s_A_P2": "1", "s_B_P2": "1"})
        check("110: another saved game's airlines can be set beside this game's", "C1 (Other)" in both and AN.other_games() == ["Other"])
    finally:
        SL.saves_directory = old_dir
    W.do_action({"do": "analysis", "on": "0"})
    n = len(S.analysis["Months"])
    G.advance_to_next_month()
    off_ok = len(S.analysis["Months"]) == n and W.UI.get("analysis_new") is False
    W.do_action({"do": "analysis", "on": "1"})
    G.advance_to_next_month()
    check("110: the switch turns the record off and on mid-game (months recorded so far are kept) and is remembered for new games",
          off_ok and len(S.analysis["Months"]) == n + 1 and W.UI.get("analysis_new") is True)


def build49_checks():
    """build 49 (to-do 108): reading the pages while the clock runs leaves the game as it is"""
    print("Build 49")
    W = _web
    W.load_settings()

    def play(view):
        G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                   players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "C2", "Type": "Computer", "OptimizeEvery": 3},
                            {"Name": "C3", "Type": "Computer", "OptimizeEvery": 3}, {"Name": "C4", "Type": "Computer", "OptimizeEvery": 3}])
        W.UI["player"] = None
        W.ensure_player()
        W.do_action({"do": "policy_load", "preset": "Computer"})
        seen = []

        def hook(k):
            if k % 10 == 0:
                for fn in W.ROUTES.values():
                    fn({})
                seen.append(k)
            return False
        if view:
            SIM.BETWEEN_DAYS = hook
        try:
            for _ in range(3):
                SIM.advance_with_stops(100)
        finally:
            SIM.BETWEEN_DAYS = None
        return S.clock["Date"], [round(S.players[p]["Cash"], 2) for p in sorted(S.players)], len(seen)
    a, b = play(False), play(True)
    check("108: every page drawn every tenth day of a run leaves the game to the cent as it is without them (%s)" % (b[1],),
          a[:2] == b[:2] and b[2] > 0)


def build51_checks():
    """build 51: an airline's process that gets stuck under the weekly split is ended and its week played again; the
    pages are served by a fixed set of threads (Richard's game under PyPy hung on 8 Dec 1947, 28 Oct 2026)"""
    print("Build 51")
    WK.FORCE = None

    def week(stall):
        G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                   players=[{"Name": "C%d" % i, "Type": "Computer", "OptimizeEvery": 3} for i in range(1, 5)])
        G.advance_days(40)
        WK.STALL = dict(stall)
        G.advance_days(7)
        return json.dumps([S.players, S.aircraft, S.routes, S.rights, S.orders, S.clock["Date"]], sort_keys=True, default=str)
    old = (WK.STUCK_SECONDS, WK.TRIES)
    WK.STUCK_SECONDS, WK.TRIES = 2.0, 3
    try:
        plain = week({})
        seen = set(U.recent_log)
        stalled = week({"P2": 1})
        logs = [x for x in U.recent_log if "stopped working" in x and x not in seen]
        check_fork("build 51: a stuck airline's process is ended, logged with where it was, and its week played again to the same "
              "result", stalled == plain and len(logs) == 1 and " in work" in logs[0])
        WK.TRIES = 2
        # build 56 (Richard's Regional game stopped on 8 Oct 1952): an airline stuck every time no longer stops the game;
        # the period is played one day at a time in one process, to the same result as with the split off for that week
        def week_off():
            WK.STALL = {}
            G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                       players=[{"Name": "C%d" % i, "Type": "Computer", "OptimizeEvery": 3} for i in range(1, 5)])
            G.advance_days(40)
            WK.FORCE = False
            try:
                G.advance_days(7)
            finally:
                WK.FORCE = None
            return json.dumps([S.players, S.aircraft, S.routes, S.rights, S.orders, S.clock["Date"]], sort_keys=True,
                              default=str)
        seen = set(U.recent_log)
        try:
            got, msg = week({"P2": 99}), ""
        except RuntimeError as e:
            got, msg = "", str(e)
        logs = [x for x in U.recent_log if "one day at a time in one process" in x and x not in seen]
        told = any("weekly split could not play the week" in m.get("Text", "") for m in S.messages)
        check_fork("build 56: an airline stuck every time no longer stops the game: its periods are played in one process, logged, told in the messages, "
              "to the result of a week with the split off (%s)" % msg[:60], not msg and len(logs) >= 1 and told and got == week_off())
    finally:
        WK.STUCK_SECONDS, WK.TRIES = old
        WK.STALL = {}
        WK.FORCE = False
    from airlinesim.state import ROOT
    # a file of a process still running belongs to another game playing in this folder (build 60b)
    # build 99 (Richard's test run while a game was played, 30 Nov): the process is looked for first, then its file again.
    # A game removes the file before it reaps the process, so a file still there after its process has gone was left;
    # one removed in between (the other game's week ending while this check ran) is not
    left = [f for f in os.listdir(os.path.join(ROOT, "saves")) if f.startswith("weekly_stuck_")
            and not os.path.exists("/proc/%s" % f[len("weekly_stuck_"):-len(".txt")])
            and os.path.exists(os.path.join(ROOT, "saves", f))]
    check("build 51: no stack files are left in saves/", not left)
    srv = _web.make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = "http://127.0.0.1:%d/runstate" % srv.server_address[1]
        before = threading.active_count()
        got = []
        ts = [threading.Thread(target=lambda: got.append(json.loads(urllib.request.urlopen(url, timeout=30).read())))
              for _ in range(30)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(60)
        check("build 51: 30 requests at once are all answered by the server's fixed threads, none started for a request",
              len(got) == 30 and threading.active_count() == before)
    finally:
        srv.shutdown()
        srv.server_close()


def build51b_checks():
    """build 51b: with the weekly split on, the pages are drawn while the airlines' processes play the week (Richard,
    29 Oct 2026: the Fleet page did not open until his Next month was over)"""
    print("Build 51b")
    W = _web
    WK.FORCE = True

    def play(view):
        G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                   players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "C2", "Type": "Computer", "OptimizeEvery": 3},
                            {"Name": "C3", "Type": "Computer", "OptimizeEvery": 3}])
        W.UI["player"] = None
        W.ensure_player()
        W.do_action({"do": "policy_load", "preset": "Computer"})
        seen = []

        @contextlib.contextmanager
        def pages():
            for fn in W.ROUTES.values():
                fn({})
            seen.append(1)
            yield
        WK.WHILE_AIRLINES_PLAY = pages if view else None
        try:
            for _ in range(2):
                SIM.advance_with_stops(60)
        finally:
            WK.WHILE_AIRLINES_PLAY = None
        return S.clock["Date"], [round(S.players[p]["Cash"], 2) for p in sorted(S.players)], len(seen)
    try:
        a, b = play(False), play(True)
        check_fork("build 51b: every page drawn while the airlines' processes play each week leaves the game to the cent as it is "
              "without them (%s)" % (b[1],), a[:2] == b[:2] and b[2] > 0)
        G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                   players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "C2", "Type": "Computer", "OptimizeEvery": 3}])
        W.UI["player"] = None
        W.ensure_player()
        SIM.confirm_policy_off()        # build 67a: Me plays by hand, so the first clock button does not ask
        srv = W.make_server("127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        old = W.RUN_WAIT
        W.RUN_WAIT, WK.SLOW = 0, 3.0
        try:
            u = "http://127.0.0.1:%d" % srv.server_address[1]
            urllib.request.urlopen(urllib.request.Request(u + "/action", data=b"do=advance&days=7&back=/runstate"), timeout=60).read()
            time.sleep(0.5)
            t0 = time.time()
            urllib.request.urlopen(u + "/fleet", timeout=60).read()
            took = time.time() - t0
            # build 99: "at once" means before the week ends (each week takes at least WK.SLOW = 3 s here); the old limit of
            # 1.5 s failed on a computer busy with 16 test processes and a game (1.96 s, Richard 30 Nov)
            on = json.loads(urllib.request.urlopen(u + "/runstate", timeout=60).read())["on"]
            while json.loads(urllib.request.urlopen(u + "/runstate", timeout=60).read())["on"]:
                time.sleep(0.2)
            check_fork("build 51b: a page opened while the airlines' processes play the week comes back at once (%.2f s), before the "
                  "week ends" % took, took < WK.SLOW and on)
        finally:
            W.RUN_WAIT, WK.SLOW = old, 0.0
            srv.shutdown()
            srv.server_close()
    finally:
        WK.FORCE = False


TAXCASH = [500000, 5790354, 7591429]   # build 104, to-do 511; build 103: [500000, 5597360, 7775941], to-do 506; build 101: [500000, 5521777, 6757124], to-dos 496, 499, 500; build 87: [500000, 5989585, 6636164], build 87, aircraft costs from history; build 86: [500000, 4047671, 4168685], to-do 469, air mail pay; build 85: [500000, 3252822, 3132763], to-do 467, the income threshold; build 79-84: [500000, 5150729, 5911367]; build 79 (to-do 458, fuel prices from history); build 76-78: [500000, 5412949, 5507500]; build 76 (to-dos 442 and 446, city data and border factors); 442 alone: [500000, 5388620, 5428370]; build 75p-75z: [500000, 6006267, 6072744]; build 75p (to-do 428, every estimate tries several fares); build 75h-75o: [500000, 5215555, 4219517]; build 75h (to-do 408, Spend saves only for a type within reach); build 75g: [500000, 4504087, 4602055] (with the other kind bought); build 74y: [500000, 4980524, 4219517] (to-do 383, market = people x income^1.5); build 74c: [500000, 4979665, 4218658] (to-dos 274 and 275; 274 alone: [500000, 5246242, 4842249]); build 74b: [500000, 5189740, 4839850]; build 74b (to-dos 269 and 273: fares when Other Airlines give way, spacing over the round trip as flown; 269 alone: [500000, 5047984, 4786165]); build 74a: [500000, 4629055, 3256503] (to-do 257, rights by market); build 62-74: [500000, 5118401, 3251489]; build 62 (tax paid on the 15th: the 4th quarter of 1948 is paid on 15 Jan 1949, after the game ends); build 60: [500000, 3073193, 1924623] (Other Airlines, Autopilot with Replace and Rescue; build 59: [500000, 2602216, 2158095]; build 59 waiting travellers, computers on Autopilot; build 55-58: [500000, 777343, 981604]; build 53-54: [500000, 489635, 550529])


def build53_checks(quick=True):
    """build 53: to-dos 126 (airports in three rows), 127 (policy changes while the clock runs), 129 (the map redrawn in
    place) and 4 (depreciation and income tax)"""
    print("Build 53")
    from airlinesim import web as W, taxes as TX, reports as RP, fleet as FL
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    check("4: a new game has taxes and depreciation on", TX.on_q() and S.config["Taxes"]["On"] is True)
    check("4: the rate is the US corporate top rate of the year", TX.rate(1946) == 0.38 and TX.rate(1951) == 0.5075
          and TX.rate(1960) == 0.52 and TX.rate(1975) == 0.48 and TX.rate(2020) == 0.21)
    check("4: useful life per type with taxes on (DC-3 30, Electra 20, jets 25), 30 for all with them off",
          D.useful_life("DC-3") == 30 and D.useful_life("Electra") == 20 and D.useful_life("B707") == 25
          and D.useful_life("Viscount") == 20)
    S.players["P1"]["Cash"] = 9e6
    for c in ("CHI", "NYC"):
        S.rights["LRT%sP1" % c] = {"Id": "LRT%sP1" % c, "Player": "P1", "Airport": c, "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    S.rights["LRTBOSP1"] = {"Id": "LRTBOSP1", "Player": "P1", "Airport": "BOS", "Price": 1.0, "Purchased": [1946, 1, 1], "Effective": [1946, 6, 1]}
    A.create_route("P1", ["ATL", "CHI"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for _ in range(3):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [0, 100, 0], [1946, 1, 1], "ATL"), rid)
    pr = RP.airline_profile("P1")
    check("126: the Airlines page shows airports in use (on a route), usable but not in use, and not yet usable",
          pr["Airports in use"] == "ATL CHI" and pr["Airports not in use but usable"] == "NYC"
          and pr["Airports not yet usable"].startswith("BOS from"))
    check("127: Policy page changes are done while the clock runs, not held",
          all(d in W.WHILE_RUNNING for d in ("policy_set", "policy_text", "policy_load", "policy_save_preset")))
    html = W.page_map({"cf": "1", "who": "me"})
    check("129: zoom and pan redraw only the map, its heading and its form (no page load, no jump to the top)",
          'id="mapview"' in html and 'id="maphead"' in html and "replaceState" in html and "location.href = url" in html)
    # a month's depreciation and tax
    a = A.aircraft_of("P1")[0]
    check("4: depreciation is the price paid over the useful life, a month at a time",
          abs(TX.month_depreciation(a, U.current_month_index()) - round(TX.paid(a) / 360, 2)) < 0.01)
    G.advance_to_next_month()
    G.advance_to_next_month()        # the first month of a game charges no ownership, so no depreciation either
    m = U.current_month_index() - 1
    st = RP.monthly_statement("P1", m)
    tx = st["Tax"]
    check("4: the month's statement has depreciation and income tax: profit less depreciation, taxed at the year's rate",
          tx is not None and tx["Depreciation"] > 0 and abs(tx["Depreciation"] - sum(TX.month_depreciation(x, m) for x in A.aircraft_of("P1"))) < 0.05
          and abs(tx["Income"] - (tx["Operating"] - tx["Depreciation"] + tx["Rights"] + tx["Refits"] + tx["Gains"])) < 0.05
          and (tx["Tax"] == 0 or abs(tx["Tax"] - 0.38 * (tx["Income"] - tx["LossUsed"])) < 0.05))
    check("4: the depreciation is in the statement by aircraft, and no cash moves for it",
          abs(st["Totals"]["Depreciation"] - tx["Depreciation"]) < 0.05 and "Depreciation (no cash)" in W.page_reports({"report": "Statement"}))
    # losses carried forward, then used
    t = TX.record("P1")
    t.update({"Loss": 1000.0, "Owed": 0.0, "Gains": 0.0})
    S.stats.setdefault(str(m + 5), {})["P1|*|*|*|*"] = [0.0] * 7 + [0.0, 5000.0, 0.0, 1000.0] + [0.0] * 8
    TX.month_end(m + 5)
    x = t["Months"][str(m + 5)]
    check("4: a loss carried forward is set against a later profit before the tax",
          x["Income"] == 4000.0 and x["LossUsed"] == 1000.0 and x["Tax"] == round(0.38 * 3000, 2) and t["Loss"] == 0.0)
    S.stats.pop(str(m + 5))
    t["Months"].pop(str(m + 5))
    # the quarter's payment
    owed0 = TX.owed("P1")
    t["Owed"] = owed0 + 500.0
    from airlinesim import simulation as SIMU
    check("4: net worth counts the tax owed", abs(SIMU.net_worth("P1") - (S.players["P1"]["Cash"] - TX.owed("P1") + sum(
        D.aircraft_sale_value(x["Id"]) for x in A.aircraft_of("P1")) + sum(A.order_cancel_value(o["Id"]) for o in A.orders_of("P1"))
        + sum(U.cfg("Auction", "BankBidFraction") * r.get("Price", 0.0) for r in A.rights_of("P1")))) < 0.05)
    while G.game_date()[1] not in (1, 4, 7, 10):
        G.advance_to_next_month()
    G.advance_days(15)              # build 62 (to-do 194): paid on the 15th
    paid = [x for x in S.ledger if x["Player"] == "P1" and x["Category"] == "IncomeTax"]
    check("4/194: the tax owed is paid on the 15th of January, April, July or October, and the owed amount starts again",
          bool(paid) and paid[-1]["Date"][1] in (1, 4, 7, 10) and paid[-1]["Date"][2] == 15 and TX.owed("P1") == 0.0)
    # selling: the gain over book value is taxed
    a = A.aircraft_of("P1")[0]
    bv, sv = TX.book_value(a), D.aircraft_sale_value(a["Id"])
    t["Gains"] = 0.0
    FL.do_sell_aircraft("P1", a["Id"])
    check("4: an aircraft sold: its gain over book value counts in the month's taxable income", abs(t["Gains"] - (sv - bv)) < 0.05)
    # off: no tax; build 54a (to-do 140): each type keeps its own life
    TX.set_on(False)
    before = dict(t["Months"])
    G.advance_to_next_month()
    check("4/140: with taxes and depreciation off no tax is worked out, and each type keeps its own life (Electra 20)",
          t["Months"] == before and D.useful_life("Electra") == 20)
    check("4: the Game page has the switch", 'id="taxes"' in W.page_game({}))
    if not quick:
        # the 3-year computer game with taxes and depreciation on (the baselines above have them off)
        cfg0 = D.default_config()
        cfg0["AI"]["SelectionDelaySeconds"] = 0
        cfg0["Connections"]["InEstimates"] = False   # build 56: TAXCASH is without connecting passengers in estimates
        cfg0["MarketStudy"]["LayoutStudies"] = False   # build 71b: TAXCASH is without the half-yearly layout studies
        G.new_game(config=cfg0, players=[{"Name": "Watcher", "Type": "Inactive"},
                                         {"Name": "AI One", "Type": "Computer", "OptimizeEvery": 3},
                                         {"Name": "AI Two", "Type": "Computer", "OptimizeEvery": 6}])
        t0 = time.time()
        for _ in range(36):
            G.advance_to_next_month()
        cash = [round(p["Cash"]) for p in S.players.values()]
        taxes = [round(sum(-x["Amount"] for x in S.ledger if x["Player"] == p and x["Category"] == "IncomeTax")) for p in S.players]
        print("    3-year game with taxes: cash %s, income tax paid %s (%.0f s)" % (cash, taxes, time.time() - t0))
        check("4: the 3-year game with taxes and depreciation on ends with cash %s (got %s)" % (TAXCASH, cash), cash == TAXCASH)
    cfg_old = D.default_config()
    cfg_old.pop("Taxes")
    G.new_game(config=cfg_old, players=[{"Name": "Me", "Type": "Human"}])
    check("4: a game whose settings have no Taxes (saved before build 53) plays with them off", not TX.on_q())


def build54_checks():
    """build 54: to-dos 128 (Regional game type), 130 (max_age=life), 132 (Save changes keeps the place on the page),
    133 (Spacing act in the Classic and Computer presets), 134 (no stop for an aircraft that can fly nowhere), 135
    (Expand by range far and bridge), 136 (the policy text kept as written), 138 (the annual tax return) and 84 (Try a
    route); 131 (whoami) is in web_checks"""
    print("Build 54")
    from airlinesim import policy as POL, policyfleet as POLF, web as W, taxes as TX, reports as RP, regional as RG
    from airlinesim import auctions as AU
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    # 130
    rp = POL.parse_policy("Replace act")[0]["Orders"]["Replace"]["Settings"]
    check("130: Replace max_age is 'life' by default: a type's useful life less one year (DC-3 29)",
          rp["MaxAge"] == "life" and POLF.age_limit("DC-3", rp) == 29)
    for on in (True, False):
        TX.set_on(on)
        check("130/140: the life is per type, taxes %s (Electra 19, B707 24); max_age=25 is a fixed age" % ("on" if on else "off"),
              POLF.age_limit("Electra", rp) == 19 and POLF.age_limit("B707", rp) == 24
              and POLF.age_limit("DC-3", POL.parse_policy("Replace act max_age=25")[0]["Orders"]["Replace"]["Settings"]) == 25)
    check("130: max_age takes life or a whole number", any("max_age" in x for x in POL.parse_policy("Replace act max_age=old")[1]))
    # 133
    for name in ("Route idle", "Simple"):
        o = POL.parse_policy(POL.PRESETS[name])[0]["Orders"]["Spacing"]
        check("133: the %s preset spaces aircraft evenly (Spacing act min_aircraft=2)" % name,
              o["Mode"] == "act" and o["Settings"]["MinAircraft"] == 2)
    # 132
    check("132: Save changes on the Policy page keeps the place on the page", "asKeepScroll" in W.page_policy({}))
    # 134
    S.players["P1"]["PolicyStuck"] = 0
    POL.set_policy_text("P1", POL.PRESETS["Route idle"])
    G.advance_days(3)
    check("134: an aircraft with no pair of airports to fly between does not stop the clock at the start of a game",
          S.players["P1"].get("PolicyStuck", 0) == 0 and not A.routes_of("P1"))
    # 135
    e = POL.parse_policy("ExpandByRange act reach=any far=1 bridge=on")[0]["Orders"]["ExpandByRange"]["Settings"]
    e2 = POL.parse_policy("ExpandByRange act")[0]["Orders"]["ExpandByRange"]["Settings"]
    check("135: Expand by range far=n and bridge=on (default far=any, bridge=off)",
          e["Far"] == 1 and e["Bridge"] is True and e2["Far"] == "any" and e2["Bridge"] is False
          and POL.parse_policy("ExpandByRange act far=0")[0]["Orders"]["ExpandByRange"]["Settings"]["Far"] == 0
          and any("far" in x for x in POL.parse_policy("ExpandByRange act far=some")[1]))
    # 136
    txt = ("# Richard: my policy\nRouteIdle act\n# ExpandByRange act reach=any rank=population   # tried this first\n"
           "\n# a block of my own\nif (date < 1946-07) then\n  # early on\n  Spacing act   # keep aircraft apart\nend if\n")
    POL.set_policy_text("P1", txt)
    check("136: the policy text is kept as written: comments, commented-out orders, blank lines and blocks",
          POL.policy_to_text(POL.policy_base("P1")) == txt)
    pol = POL._complete(POL.policy_base("P1"))
    pol["Orders"]["RouteIdle"]["Settings"]["Ferry"] = False
    POL.set_policy("P1", pol)
    out = POL.policy_to_text(POL.policy_base("P1"))
    check("136: ... a change made in the order boxes changes only that order's line; every comment stays",
          "RouteIdle act ferry=off" in out and "# ExpandByRange act reach=any rank=population   # tried this first" in out
          and "# Richard: my policy" in out and "  Spacing act   # keep aircraft apart" in out and "# early on" in out)
    html = W.page_policy({})
    check("136: the policy box has Wrap long lines (off by default) and Comment out / Uncomment (Ctrl+/)",
          "Wrap long lines" in html and "asWrapLines" in html and "Comment out / Uncomment" in html)
    # 84
    tr = RP.try_route("P1", "ATL-CHI")
    check("84: Try a route values a route the airline could fly, type by type, with the best number of aircraft",
          tr["Stops"] == ["ATL", "CHI"] and tr["Rows"] and tr["Best"] is not None and not tr["Problems"])
    tr2 = RP.try_route("P1", "Atlanta, Nowhere")
    check("84: ... an unknown airport is named", tr2["Problems"] and not tr2["Rows"])
    rp = W.page_routes({"try": "ATL-CHI"})
    check("84/167: Try a route is on Reports, Routes considered (build 56) and back on the Routes page (build 57), which "
          "answers there and links to Routes considered", 'name="try"' in W.page_reports({"report": "Considered"})
          and 'name="try"' in rp and 'action="/routes"' in rp and "report=Considered" in rp and "Best:" in rp)
    TX.set_on(True)
    # 138: a loss carried back two years (1947's law) brings a refund; the rest is carried forward and expires
    t = TX.record("P1")
    t["Years"] = {"1946": {"Income": 100000, "LossUsed": 0, "Taxable": 100000, "Rate": 0.38, "Tax": 38000, "Estimates": 38000,
                           "CarriedBack": [], "Refund": 0, "Due": 0, "LossCarried": 0, "Expired": 0, "Settled": 15}}
    t["Months"] = {str(U.month_index([1947, m, 1])): {"Income": -15000.0, "Tax": 0.0} for m in range(1, 13)}
    t["NOL"], t["Loss"] = [], 0.0
    S.clock["Date"] = [1948, 4, 15]        # build 62 (to-do 194): the return is due on 15 April
    c0 = S.players["P1"]["Cash"]
    TX.annual_return()
    y = t["Years"]["1947"]
    check("138/194: the annual return on 15 April carries a loss back to earlier years' tax and refunds it",
          abs(S.players["P1"]["Cash"] - c0 - 38000) < 0.5 and y["Refund"] == 38000 and y["LossCarried"] == 80000
          and t["NOL"] and t["NOL"][0]["Expires"] == 1949)
    check("138: carryback and carryforward years follow the law of the loss year (1942: 2 back, 2 forward; 1981: 3, 15; "
          "2018: none back)", TX.carry_years(1947) == (2, 2) and TX.carry_years(1985) == (3, 15) and TX.carry_years(2020)[0] == 0)
    # 128: the Regional game type
    G.new_game(players=[{"Name": "NA", "Type": "Human"}, {"Name": "LA", "Type": "Human"},
                        {"Name": "EU", "Type": "Inactive"}, {"Name": "AS", "Type": "Inactive"}], game_type="Regional")
    check("128: a Regional game gives each airline a territory and its hub as home base, with a fleet limit of 100 (build "
          "64a, to-do 210; none until then) (and, build 54a, the weekly split as before; build 54b: an inactive airline gets "
          "no territory)",
          [S.players[p]["HomeBase"] for p in U.player_ids()] == ["ATL", "MEX", "ATL", "ATL"]
          and A.max_fleet() == 100 and S.config.get("WeeklySplit", True))
    gp = _web.regional_note()
    check("210: the Game page says a Regional game has a fleet limit of 100 per airline",
          "Fleet limit 100 aircraft per airline" in gp and "No fleet limit" not in gp)
    check("128: an airline buys landing rights only inside its territory and at the shared ports, which have more slots",
          RG.allowed_q("P2", "MIA") and RG.allowed_q("P2", "HAV") and not RG.allowed_q("P2", "CHI")
          and not A.purchasable_q("P2", "CHI") and RG.slots("MIA") == 4 and RG.slots("CHI") == 2)
    for p, c in (("P1", "MIA"), ("P2", "MIA"), ("P2", "HAV")):
        S.rights["LR%s%s" % (c, p)] = {"Id": "LR%s%s" % (c, p), "Player": p, "Airport": c, "Price": 1.0,
                                       "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", ["ATL", "MIA"])
    A.create_route("P2", ["MIA", "HAV"])
    G.advance_days(1)
    A.assign_route("P1", A.aircraft_of("P1")[0]["Id"], A.routes_of("P1")[0]["Id"])
    A.assign_route("P2", A.create_aircraft("P2", "DC-3", [10, 80, 10], [1940, 1, 1], "MIA"), A.routes_of("P2")[0]["Id"])
    G.advance_days(1)
    il = A.airline_interline("P1")
    check("128: passengers change airline at a shared port (interline: Atlanta to Havana over Miami, on the second airline)",
          any(x[0] == "HAV" and x[6] == "P2" for x in il.get("ATL|MIA", [])))
    S.config["Debug"] = True
    for _ in range(20):
        G.advance_days(1)
    mi = U.current_month_index()
    flew = sum(sum(v[3:6]) for k, v in S.economy["Demand"][str(mi)].items() if k.startswith("P1|") and "|HAV|" in k + "|")
    from airlinesim import debugcheck as DBG
    check("128: ... they fly, and the day's bookkeeping checks find nothing wrong", flew > 0 and not DBG.take_pending())
    S.config["Debug"] = False
    G.advance_to_next_month()
    G.advance_to_next_month()
    sc = RG.score("P1")
    rows = RP.airline_report("LastMonth")
    check("128: the service score: share of would-be travellers x share of airports served / annual cost",
          sc and sc["Score"] > 0 and sc["Served"] == 2 and "ServiceScore" in rows[0] and rows[0]["Territory"] == "North America"
          and "Service score" in RP.airline_profile("P1"))
    S.auctions["AUT"] = {"Id": "AUT", "Airport": "CHI", "Seller": "P3", "Status": "Open", "Bids": [], "Passed": []}
    check("128: only airlines whose territory holds the airport bid for it at auction", AU.eligible_bidders("AUT") == ["P1"])
    S.auctions.pop("AUT")
    check("128: the Game page says the next game's type and the Players table has a Territory column",
          'id="gtname"' in W.page_game({}) and "Territory" in W.page_game({}))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
    check("128: a Classic game is as before: no territory, every airport allowed", RG.territory_of("P1") is None
          and RG.allowed_q("P1", "LON") and RG.slots("MIA") == 2)


def build54a_checks():
    """build 54a: to-do 139 (interline tickets under the weekly split, by seat blocks)"""
    print("Build 54a")
    from airlinesim import debugcheck as DBG, weekly as WK

    def regional(force):
        WK.FORCE = force
        G.new_game(players=[{"Name": "NA", "Type": "Human"}, {"Name": "LA", "Type": "Human"},
                            {"Name": "EU", "Type": "Inactive"}, {"Name": "AS", "Type": "Inactive"}], game_type="Regional")
        S.config["Connections"]["HoldOnwardSeat"] = False   # to-do 506: the weekly blocks do not yet keep to same-day connections
        for p, c in (("P1", "MIA"), ("P2", "MIA"), ("P2", "HAV")):
            S.rights["LR%s%s" % (c, p)] = {"Id": "LR%s%s" % (c, p), "Player": p, "Airport": c, "Price": 1.0,
                                           "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        A.create_route("P1", ["ATL", "MIA"])
        A.create_route("P2", ["MIA", "HAV"])
        G.advance_days(1)
        A.assign_route("P1", A.aircraft_of("P1")[0]["Id"], A.routes_of("P1")[0]["Id"])
        A.assign_route("P2", A.create_aircraft("P2", "DC-3", [10, 80, 10], [1940, 1, 1], "MIA"), A.routes_of("P2")[0]["Id"])
        S.config["Debug"] = True
        G.advance_days(40)
        S.config["Debug"] = False
        n = 0.0
        for rows in S.stats.values():
            for k, v in rows.items():
                if k.startswith("P2|") and k.endswith("|MIA|HAV"):
                    v = U.pad_stat(v)
                    n += v[16] + v[17]
        return n, DBG.take_pending()
    n0, bad0 = regional(False)
    n1, bad1 = regional(True)
    il = S.economy.get("Weekly", {}).get("Interline", {}).get("P2|MIA|HAV")
    check_fork("139: with the weekly split on, the partner holds a block of seats Miami-Havana for the first airline's "
          "passengers, and they are sold into it", il is not None and 0 < sum(il["Sold"]) <= sum(il["Held"]) + 0.01)
    check("139: ... the passengers who changed airline count on the partner's Miami-Havana flights, about as many as day "
          "by day (%.0f and %.0f in 40 days)" % (n1, n0), n0 > 0 and 0.7 < n1 / n0 < 1.3)
    check("139: ... and the day's bookkeeping checks find nothing wrong, with the split on and off", not bad0 and not bad1)
    b, h = WK.interline_blocks(WK.share_table()[0])
    check("139: each period's blocks: what the first airline may sell, and what the partner holds",
          sum(b["P1"]["P2|MIA|HAV"]) > 0 and h["P2"]["MIA|HAV"] == b["P1"]["P2|MIA|HAV"])
    WK.FORCE = False


def build54b_checks():
    """build 54b: to-do 141 (no Game type switch: the Players table's Territory column decides)"""
    print("Build 54b")
    from airlinesim import web as W, regional as RG
    NA, LA, EU, AS = RG.territories()
    gt, rows, terr = RG.resolve([{"Type": "Human", "Territory": "Global"}, {"Type": "Computer", "Territory": "Global"},
                                 {"Type": "Inactive", "Territory": "Global"}, {"Type": "Computer", "Territory": ""}])
    check("141: every active airline on Global: a Classic game; an inactive airline's territory is Inactive",
          gt == "Classic" and rows[2]["Territory"] == "Inactive" and rows[3]["Territory"] == "Global" and terr == [None] * 4)
    gt, rows, terr = RG.resolve([{"Type": "Human", "Territory": "Global"}, {"Type": "Computer", "Territory": NA},
                                 {"Type": "Inactive", "Territory": "Global"}, {"Type": "Inactive", "Territory": AS}])
    check("141: a territory chosen makes the game Regional and the airline active (a Computer, not the first); the others "
          "on Global get the first territory nobody has", gt == "Regional" and rows[3]["Type"] == "Computer"
          and terr == [LA, NA, None, AS] and rows[2]["Type"] == "Inactive")
    gt, rows, terr = RG.resolve([{"Type": "Inactive", "Territory": EU}, {"Type": "Computer", "Territory": EU},
                                 {"Type": "Human", "Territory": "Inactive"}])
    check("141: two airlines may share a territory; the first airline made active is Human; Inactive makes an airline inactive",
          gt == "Regional" and terr == [EU, EU, None] and rows[0]["Type"] == "Human" and rows[2]["Type"] == "Inactive")
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Computer"},
                                         {"Name": "C", "Type": "Inactive"}, {"Name": "D", "Type": "Inactive"}])
    W.remember_players()
    keep_mode = W.UI.get("territory_mode")
    W.UI["territory_mode"] = "Regional"       # build 59 (item 16): Global or Regional above the Territory column
    form = {"do": "save_players"}
    for x, t in (("P1", NA), ("P2", LA), ("P3", EU), ("P4", "Global")):
        pl = S.players[x]
        form.update({"name_" + x: pl["Name"], "type_" + x: pl["Type"], "months_" + x: str(pl["OptimizeEvery"]),
                     "policy_" + x: "", "territory_" + x: t})
    W.save_players(form)
    page = W.page_game({})
    check("141: the Game page has no Game type list; the line under the Players table says the next game is Regional, and "
          "the airline given a territory is active", 'name="game_type"' not in page and 'id="gtname">Regional<' in page
          and S.players["P3"]["Type"] == "Computer" and S.players["P4"]["Type"] == "Inactive")
    form["territory_P2"] = "Global"
    W.save_players(form)
    st = W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("59.16: under Regional, Start new game refuses while an active airline has no territory, and names it",
          st.startswith("Rejected") and "B" in st)
    form["territory_P2"] = LA
    W.save_players(form)
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("141: Start new game plays Regional: each airline's territory as chosen, the inactive airline without one",
          RG.on_q() and [S.players[p].get("Territory") for p in U.player_ids()] == [NA, LA, EU, None]
          and [S.players[p].get("HomeBase") for p in U.player_ids()] == ["ATL", "MEX", "LON", "ATL"])
    check("141: the Players table keeps the choices for the next game",
          [W._remembered_territory(p) for p in U.player_ids()] == [NA, LA, EU, "Inactive"])
    W.UI["territory_mode"] = "Global"
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("141/59.16: Global: a Classic game, the ticks kept for the next Regional game",
          not RG.on_q() and S.config.get("GameType") == "Classic"
          and [W._remembered_territory(p) for p in U.player_ids()][:3] == [NA, LA, EU])
    W.UI["territory_mode"] = "Regional"
    # build 54c (Richard, 1 Nov 2026): the program starting with a remembered Regional table crashed before the first game
    import os as _os
    keep_cfg = S.config
    S.config = None
    W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "StartPolicy": "", "Territory": NA},
                       {"Name": "C", "Type": "Computer", "OptimizeEvery": 3, "StartPolicy": "", "Territory": LA}]
    try:
        W.start_default_game()
        # build 56b (to-do 161): the table is filled up to data/config.json's four rows with inactive airlines
        ok = RG.on_q() and [S.players[p].get("Territory") for p in U.player_ids()] == [NA, LA, None, None]
    except Exception as e:
        ok = False
        print("    ", type(e).__name__, e)
    check("54c: the program starts with a remembered Regional Players table (no game yet)", ok)
    if S.config is None:
        S.config = keep_cfg
    # 54c: a start policy that cannot be used is said on the status line and in the airline's messages, not only in the terminal
    from airlinesim import policy as POL
    fn = _os.path.join(POL.policies_dir(), "ZZBroken54c.txt")
    _os.makedirs(POL.policies_dir(), exist_ok=True)
    with open(fn, "w", encoding="utf-8") as fh:
        fh.write("name = ZZBroken54c\nNoSuchOrder act\n")
    logged, keep_log = [], SIM.log_line
    SIM.log_line = lambda kind, text: logged.append((kind, text))     # kept out of the real log (the web check counts PROBLEM lines)
    try:
        W.UI["players"][0]["StartPolicy"] = "ZZBroken54c"
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
        check("54c: a Policy at start that cannot be used: the status line is a Problem, the airline gets a message, the log "
              "a PROBLEM line", st.startswith("Problem: Me: policy ZZBroken54c not used") and W.error_q(st)
              and any("Policy at start" in m.get("Text", "") for m in S.messages if m.get("Player") == "P1")
              and any(k == "PROBLEM" for k, _ in logged))
    finally:
        SIM.log_line = keep_log
        _os.remove(fn)
    W.UI["players"] = []
    if keep_mode is None:
        W.UI.pop("territory_mode", None)
    else:
        W.UI["territory_mode"] = keep_mode
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build56b_checks():
    """build 56b: to-do 161 (the Players table always has data/config.json's number of rows)"""
    print("Build 56b")
    from airlinesim import web as W
    keep = W.UI.get("players")
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Computer"},
                                         {"Name": "C", "Type": "Computer"}])
    W.UI["players"] = [{"Name": "A", "Type": "Human", "OptimizeEvery": 1}, {"Name": "B", "Type": "Computer", "OptimizeEvery": 3},
                       {"Name": "C", "Type": "Computer", "OptimizeEvery": 3}, {"Name": "Old", "Type": "Computer", "OptimizeEvery": 3}]
    W.remember_players(reset_extra=True)
    r4 = W.UI["players"][3] if len(W.UI["players"]) == 4 else {}
    check("161: after loading a game with three airlines the Players table still has four rows, the fourth inactive "
          "(its name kept)", r4.get("Type") == "Inactive" and r4.get("Name") == "Old" and r4.get("Territory") == "Inactive")
    page = W.page_game({})
    check("161: the Game page shows the fourth row, marked as not in this game", 'name="name_P4"' in page
          and 'name="type_P4"' in page and "(not in this game)" in page)
    form = {"do": "save_players"}
    for x in ("P1", "P2", "P3"):
        pl = S.players[x]
        form.update({"name_" + x: pl["Name"], "type_" + x: pl["Type"], "months_" + x: str(pl["OptimizeEvery"]),
                     "policy_" + x: "", "territory_" + x: "Global"})
    form.update({"name_P4": "Fourth", "type_P4": "Computer", "months_P4": "3", "policy_P4": "", "territory_P4": "Inactive"})
    said = W.save_players(form)
    r4 = W.UI["players"][3]
    check("161: a change in the fourth row is kept for new games only (the type wins over the territory, as on the page)",
          "Fourth: kept for new games" in said and r4["Name"] == "Fourth" and r4["Type"] == "Computer"
          and r4["Territory"] == "Global" and "P4" not in S.players)
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("161: the next new game has four airlines, the fourth as set in the table",
          len(U.player_ids()) == 4 and S.players["P4"]["Name"] == "Fourth" and S.players["P4"]["Type"] == "Computer")
    W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}]
    rp = W.remembered_players()
    check("161: a table kept with fewer rows (an older build's settings) is filled up to four with inactive airlines",
          len(rp) == 4 and [r["Type"] for r in rp] == ["Human", "Inactive", "Inactive", "Inactive"])
    W.UI["players"] = keep
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build57_checks():
    """build 57: to-dos 162-169"""
    print("Build 57")
    from airlinesim import web as W, regional as RG, policy as POL
    keep = W.UI.get("players")
    keep_mode = W.UI.get("territory_mode")
    W.UI["territory_mode"] = "Regional"      # build 59 (item 16): Global or Regional above the Territory column
    NA, LA, EU, AS = RG.territories()
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
    # 165: the ocean stepping stones are shared ports (new games); a game saved before keeps its shared ports
    W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "Territory": NA},
                       {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "Territory": EU}]
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    stones = ["GUM", "NAN", "PPG", "ANC", "BDA", "PDL", "REK", "SNN", "DKR"]
    check("165: in a new Regional game the nine ocean stepping stones are shared ports with 4 slots, so North America may "
          "buy Guam, Ponta Delgada and Reykjavik", RG.on_q() and all(RG.shared_q(c) and RG.slots(c) == 4 for c in stones)
          and all(c in A.available_airports("P1") for c in ("GUM", "PDL", "REK")))
    keep_st = S.config["Regional"].pop("SteppingStones")
    check("165: a game saved before build 57 (no SteppingStones setting) keeps its shared ports",
          not RG.shared_q("GUM") and RG.shared_q("AWK") and "GUM" not in A.available_airports("P1"))
    S.config["Regional"]["SteppingStones"] = keep_st
    # 163: sort by rights price, a sort box over each list, no Sort button, the distance column named by its airport
    hi = W.sort_airports(["NYC", "ATL", "BOS", "MIA"], "PriceHigh", "ATL")
    lo = W.sort_airports(["NYC", "ATL", "BOS", "MIA"], "PriceLow", "ATL")
    prices = [D.landing_rights_price(c) for c in hi]
    page = W.page_airports({"sort": "PriceHigh"})
    check("163: airports sort by rights price, highest or lowest first; the Airports page has a sort box over each list, no "
          "Sort button, and Miles from ATL (not home)", prices == sorted(prices, reverse=True) and lo == hi[::-1]
          and "<button>Sort</button>" not in page and "Miles from ATL" in page and "Miles from home" not in page
          and 'name="hsort"' in page and "rights price (highest first)" in page)
    # 164: several territories, the first ticked is home
    two = NA + " + " + LA
    gt, rows, terr = RG.resolve([{"Type": "Human", "Territory": two}, {"Type": "Computer", "Territory": "Global"}])
    check("164: an airline may have several territories (A + B); the others on Global get the first territory nobody has",
          gt == "Regional" and terr == [two, EU])
    W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "Territory": LA + " + " + NA},
                       {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "Territory": NA}]
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    av = A.available_airports("P1")
    check("164: Latin America + North America: home is the hub of the first (Mexico City); rights in both territories and "
          "at the shared ports; the second airline shares North America", U.home_base("P1") == "MEX" and "HAV" in av
          and "CHI" in av and "LON" in av and "PAR" not in av and RG.regions_of("P1") == {"LatinAmerica", "NorthAmerica"}
          and S.players["P2"]["Territory"] == NA)
    v = POL.condition_values("P1")
    check("164: the policy condition territory is true for each of the airline's territories",
          POL.eval_condition(POL.parse_condition('territory = "North America"'), v)
          and POL.eval_condition(POL.parse_condition('territory = "Latin America"'), v)
          and not POL.eval_condition(POL.parse_condition('territory = "Europe"'), v))
    sc = RG.score("P1")
    page = W.page_game({})
    check("164: the Players table has a tick box for each territory, the home one marked with its hub",
          page.count('data-terr="P1"') == 4 and "home MEX" in page and 'name="territory_P1"' in page)
    form = {"do": "save_players"}
    for x in U.player_ids():
        pl = S.players[x]
        form.update({"name_" + x: pl["Name"], "type_" + x: pl["Type"], "months_" + x: str(pl["OptimizeEvery"]),
                     "policy_" + x: "", "territory_" + x: W.table_territory(x)})
    form["territory_P2"] = AS + " + " + EU
    said = W.save_players(form)
    check("164: the table keeps several territories in the order ticked", W.UI["players"][1]["Territory"] == AS + " + " + EU
          and not said.startswith("Rejected"))
    form["territory_P2"] = "Atlantis + " + EU
    check("164: a territory that does not exist is refused", W.save_players(form).startswith("Rejected"))
    # 57a (Richard 5 Nov 2026: rights at BUE and RIO for a North America + Europe airline): loading a Regional game with
    # today's data/config.json kept the airlines' territories but made the game Classic
    d57a = tempfile.mkdtemp()
    try:
        SL.save_game("R57a", d57a)
        said = SL.load_game("R57a", d57a, current_config=True)
        check("57a: a Regional game loaded with today's data/config.json stays Regional, with its own Regional settings and "
              "its fleet limit of 100 (%s)" % said, RG.on_q() and "GameType" not in said and S.config.get("MaxFleetSize") == 100
              and "PAR" not in A.available_airports("P1") and bool(S.config["Regional"].get("SteppingStones")))
        S.config["GameType"], S.config["MaxFleetSize"] = "Classic", 100        # as build 57 left such a game
        SL.save_game("R57a", d57a)
        said = SL.load_game("R57a", d57a)
        check("57a: a save that build 57 had made Classic becomes Regional again when loaded, and the log says so",
              RG.on_q() and S.config.get("MaxFleetSize") == 100 and "PAR" not in A.available_airports("P1")
              and any("Regional game again" in m["Text"] for m in S.messages[-5:]))
        S.config["MaxFleetSize"] = S.config["Regional"]["MaxFleetSize"] = 0     # as builds 54 to 64 started a Regional game
        SL.save_game("R57a", d57a)
        said = SL.load_game("R57a", d57a, current_config=True)
        check("210: a Regional game saved with no fleet limit (builds 54 to 64) keeps none when loaded, even with today's "
              "data/config.json", RG.on_q() and S.config.get("MaxFleetSize") == 0 and A.max_fleet() >= 10 ** 9)
    finally:
        shutil.rmtree(d57a, ignore_errors=True)
    # 57a (Richard 5 Nov 2026): the starting types' boxes are greyed, so the browser does not send them; Start new game
    # from the Game page was refused ("aircraft = DC-3: the game does not offer that type")
    keep_ac = W.UI.get("aircraft_offered")
    form = {"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep", "ac_form": "1"}
    form.update({"ac_" + t: "1" for t in D.CLASSIC_TYPES if t not in ("DC-3", "DC-4")})
    said = W.do_action(form)
    check("57a: Start new game from the Game page works with the greyed starting types not sent (%s)" % said[:120],
          said.startswith("New game started") and "DC-3" in W.UI["aircraft_offered"] and "DC-3" in D.offered_setting())
    W.UI["aircraft_offered"] = ["DC-6"]           # a table remembered by build 57 without them
    W.UI["start_date"] = "1946-01-01"
    said = W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("57a: ... and with a remembered choice that lacks them (%s)" % said[:120], said.startswith("New game started"))
    W.UI.pop("start_date", None)
    if keep_ac is None:
        W.UI.pop("aircraft_offered", None)
    else:
        W.UI["aircraft_offered"] = keep_ac
    # 57b (Richard 5 Nov 2026): a change in the Players table that only a new game takes (policy at start, territory)
    # starts a game that has not begun (no day played, nothing done) again, so the table is used without Start new game
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    form = {"do": "save_players"}
    for x in U.player_ids():
        pl = S.players[x]
        form.update({"name_" + x: pl["Name"], "type_" + x: pl["Type"], "months_" + x: str(pl["OptimizeEvery"]),
                     "policy_" + x: pl.get("StartPolicy", ""), "territory_" + x: W.table_territory(x)})
    form["policy_P1"] = "Route idle"
    said = W.do_action(form)
    check("57b: before the first day, choosing a policy at start starts the game again with it (%s)" % said[:160],
          W.game_not_begun_q() and "Set up again for the game" in said and (S.players["P1"].get("Policy") or {}).get("Name") == "Route idle")
    G.advance_days(1)
    form["policy_P1"] = ""
    said = W.do_action(form)
    check("57b: once a day is played the change is for new games only (%s)" % said[:120], "Set up again" not in said
          and not W.game_not_begun_q() and (S.players["P1"].get("Policy") or {}).get("Name") == "Route idle")
    # to-do 531 (Richard 8 Dec 2026): an airline with no policy in force takes the Policy at start set during a game now too,
    # and the idle-cash warnings say when no policy is in force
    keep_pol = S.players["P1"].pop("Policy")
    no_pol_line = W.idle_cash_line("P1")
    form["policy_P1"] = "Computer"
    said = W.do_action(form)
    check("531: during a game, Policy at start for an airline with no policy puts it in force now too (%s)" % said[:200],
          (S.players["P1"].get("Policy") or {}).get("Name") == "Simple" and "in force in this game now" in said
          and "No policy is in force for" in no_pol_line and 'href="/policy#load"' in no_pol_line
          and "No policy is in force" not in W.idle_cash_line("P1") and 'id="load"' in W.page_policy({}))
    S.players["P1"].pop("Policy")
    said = W.do_action(form)
    check("531: ... also when the table is saved again with the same Policy at start (%s)" % said[:160],
          (S.players["P1"].get("Policy") or {}).get("Name") == "Simple" and "in force in this game now" in said)
    form["policy_P1"] = "Route idle"
    said = W.do_action(form)
    check("531: an airline with a policy in force keeps it; Policy at start is for new games (%s)" % said[:120],
          S.players["P1"]["Policy"]["Name"] == "Simple" and "now too" not in said)
    S.players["P1"]["Policy"] = keep_pol
    form["policy_P1"] = ""
    W.do_action(form)
    page = W.page_game({})
    S.config["GameType"] = "Classic"
    page2 = W.page_game({})
    S.config["GameType"] = "Regional"
    check("57a: the Game page names the game in progress beside the next new game's type, and warns when the table's "
          "territories are not the game in progress's", "game in progress: <b>Regional</b>" in page and "gtdiff" not in page
          and "game in progress: <b>Global</b>" in page2 and "the game in progress is Global" in page2)       # build 72: Global
    W.UI["territory_mode"] = "Global"
    # 162: start date, era aircraft, buying-power cash, starting positions
    from airlinesim import positions as POS
    import tempfile as _tf
    keep_dir = POS.positions_dir
    pdir = _tf.mkdtemp()
    POS.positions_dir = lambda: pdir
    keep_ui = {k: W.UI.get(k) for k in ("start_date", "start_position", "position_edit", "position_draft")}
    try:
        check("162: the era's short-range type and the cash that buys five: DC-3 and $500,000 in 1946, Viscount 1955, "
              "Electra 1965", (POS.era_type(1946), POS.era_cash(1946)) == ("DC-3", 500000.0) and POS.era_type(1955) == "Viscount"
              and POS.era_type(1965) == "Electra" and POS.era_cash(1965) == round(5 * round(D.catalogue()["Electra"]["Price"]
              * D.cpi_value(1965) / D.cpi_value(1959)), -3))
        W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "Territory": "Global"},
                           {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "Territory": "Global"}]
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "1965-01-01", "position": "",
                          "question_action": "keep"})
        check("162/172: Start date 1965-01-01: the game starts on 1 Jan 1965, each airline (Aircraft at start auto) with five "
              "Electras and one Electra's price in cash, since build 59 at least the price of the cheapest type on sale "
              "($2,179,931)", S.config["StartDate"] == [1965, 1, 1] and U.current_date() == [1965, 1, 1]
              and [a["Type"] for a in S.aircraft.values() if a["Owner"] == "P1"] == ["Electra"] * 5
              and POS.era_cash(1965, count=5) == 1082000.0
              and round(S.players["P1"]["Cash"]) == 2179931
              and not st.startswith("Rejected"))
        S.config["Debug"], keep_dbg = True, DBG.save_dir["dir"]
        DBG.save_dir["dir"] = pdir
        G.advance_days(40)
        check("162: ... and plays on with clean books (Debug checks)", not DBG.pending["text"])
        txt = ("name = Test 1965\ndate = 1965-01-01\nMe: home CHI; rights BOS, NYC; fleet 2 Electra, 1 B707; cash 3000000\n"
               "C1: rights NYC, LON\npay = on\n")
        said = W.do_action({"do": "position_save", "text": txt, "name": ""})
        check("162: a starting position is checked and saved under its name", said.startswith("Saved starting position Test 1965")
              and POS.names() == ["Test 1965"])
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "", "position": "Test 1965",
                          "question_action": "keep"})
        fl = sorted(a["Type"] for a in S.aircraft.values() if a["Owner"] == "P1")
        rp = sorted(r["Airport"] for r in S.rights.values() if r["Player"] == "P1")
        paid = -sum(x["Amount"] for x in S.ledger if x["Player"] == "P1" and x["Category"] == "LandingRights")
        check("162: the position's own home base, fleet, landing rights (usable at once, paid with pay = on) and cash",
              U.home_base("P1") == "CHI" and fl == ["B707", "Electra", "Electra"] and rp == ["BOS", "NYC"]
              and A.rights_effective_q("P1", "NYC") and abs(S.players["P1"]["Cash"] - (3000000 - paid)) < 0.01 and paid > 0
              and U.start_cash("P1") == 3000000 and S.players["P2"]["Cash"] < POS.era_cash(1965))
        S.config["Debug"] = True
        G.advance_days(40)
        check("162: ... and plays on with clean books (Debug checks)", not DBG.pending["text"])
        DBG.save_dir["dir"] = keep_dbg
        bad = ("date = 1965-01-01\nMe: rights NYC, BOS\nC1: rights NYC\nP3: rights LON\n")
        n_before = U.current_date()
        W.do_action({"do": "position_save", "text": "name = Crowded\n" + bad.replace("P3: rights LON\n", "") , "name": ""})
        check("162: two airlines may share an airport's two slots", "Crowded" in POS.names())
        r = W.do_action({"do": "position_check", "text": bad + "Me: rights PRS", "name": ""})
        check("162: a position with a mistake is refused with the line and a hint (no airline P3; Paris?)",
              r.startswith("Rejected") and ("PAR" in r or "Paris" in r))
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "1965-02-15", "position": "",
                          "question_action": "keep"})
        check("162: a start date that is not the 1st of a month is refused, and the game in progress goes on",
              st.startswith("Rejected") and U.current_date() == n_before)
        W.do_action({"do": "position_from_game", "name": "From game"})
        t2 = POS.read_text("From game") or ""
        check("162: Save the game in progress as a starting position: date, each airline's cash, home, rights and fleet",
              "date = 1965-03-01" in t2 and "Me: home CHI" in t2 and "rights BOS, NYC" in t2 and "fleet " in t2
              and POS.parse(t2)["Date"] == [1965, 3, 1])
        # 498: routes (aircraft, year built, fares), orders (route on delivery), pending rights and policy; several lines add up
        t498 = ("name = Test 498\ndate = 1965-01-01\nMe: home CHI; cash 9000000; fleet 1 Electra built 1960\n"
                "Me: route CHI-NYC with 2 Electra built 1961 fares 300/90/60 310/95/61\n"
                "Me: route CHI-BOS-NYC finite express with 1 Electra\n"
                "Me: order 2 Electra 1965-03 for CHI-NYC; pending DEN 1965-04; policy Autopilot\n"
                "C1: route ATL-MIA with 1 Electra\n")
        W.UI["start_date"] = ""
        said = W.do_action({"do": "position_save", "text": t498, "name": ""})
        check("498: a position with routes, orders, pending rights and a policy is checked and saved (%s)" % said[:300],
              said.startswith("Saved starting position Test 498"))
        bad498 = W.do_action({"do": "position_check", "text": t498.replace("CHI-BOS-NYC finite express with 1 Electra",
                              "CHI-HNL with 1 Electra").replace("1965-03 for", "1964-12 for"), "name": ""})
        check("498: a route beyond the type's range and an order delivered before the start are refused, each said (%s)" % bad498[:400],
              bad498.startswith("Rejected") and "cannot fly" in bad498 and "after the start" in bad498)
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "", "position": "Test 498",
                          "question_action": "keep"})
        rts = {r["Name"]: r for r in A.routes_of("P1")}
        on = sorted((S.routes[a["Route"]]["Name"], a["Purchased"][0]) for a in S.aircraft.values() if a["Owner"] == "P1" and a["Route"])
        od = sorted((o["Type"], o["Delivery"], S.routes[o["Route"]]["Name"]) for o in S.orders.values() if o["Player"] == "P1")
        pend = [r for r in S.rights.values() if r["Player"] == "P1" and r["Airport"] == "DEN"]
        oids = [o["Id"] for o in S.orders.values() if o["Player"] == "P1"]
        check("498: the new game has the routes, their aircraft (built 1961 or new), the fares given, the orders for CHI-NYC, "
              "DEN rights usable on 1 Apr 1965, rights at the routes' stops, and Autopilot",
              set(rts) == {"CHI-NYC", "CHI-BOS-NYC"} and rts["CHI-NYC"]["Prices"] == [[300, 90, 60], [310, 95, 61]]
              and rts["CHI-BOS-NYC"].get("Express") and rts["CHI-BOS-NYC"]["Type"] == "Finite"
              and on == [("CHI-BOS-NYC", 1965), ("CHI-NYC", 1961), ("CHI-NYC", 1961)]
              and od == [("Electra", U.month_index([1965, 3, 1]), "CHI-NYC")] * 2
              and len(pend) == 1 and pend[0]["Effective"][:2] == [1965, 4] and not A.rights_effective_q("P1", "DEN")
              and A.rights_effective_q("P1", "BOS") and A.rights_effective_q("P1", "NYC")
              and S.players["P1"].get("StartPolicy") == "Autopilot" and S.players["P1"]["Cash"] == 9000000
              and [r["Name"] for r in A.routes_of("P2")] == ["ATL-MIA"])
        S.config["Debug"], keep_dbg = True, DBG.save_dir["dir"]
        DBG.save_dir["dir"] = pdir
        G.advance_days(65)
        DBG.save_dir["dir"] = keep_dbg
        check("498: ... it plays on with clean books, the orders delivered onto CHI-NYC in March (%s; %s; %s)" % (
              str(DBG.pending["text"])[:300], U.current_date(), sorted((a["Type"], a["Route"], a.get("NextRoute"), a["Status"])
              for a in S.aircraft.values() if a["Owner"] == "P1")),
              not DBG.pending["text"] and not any(o in S.orders for o in oids)
              and sum(1 for a in S.aircraft.values() if a["Owner"] == "P1" and a["Type"] == "Electra"
                      and (a["Route"] == rts["CHI-NYC"]["Id"] or a.get("NextRoute") == rts["CHI-NYC"]["Id"])) >= 3)
        S.config["OtherAirlines"] = dict(S.config.get("OtherAirlines") or {}, Strength=0.85)
        t3 = POS.from_game("Round")
        W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "Territory": "Global"},
                           {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "Territory": "Global"}]
        POS.save_text("Round", t3)
        W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "", "position": "Round", "question_action": "keep"})
        t4 = POS.from_game("Round")
        check("498: Save as a starting position writes routes, orders and pending rights, and a game started from it saves "
              "as the same position", "route CHI-NYC with" in t3 and " fares " in t3 and t3.splitlines()[1:] == t4.splitlines()[1:])
        check("501: ... with the game's settings beside it (settings = Round_settings.json), which the new game plays by "
              "(Other Airlines' strength 0.85)", "settings = Round_settings.json" in t3
              and os.path.exists(os.path.join(pdir, "Round_settings.json")) and S.config["OtherAirlines"]["Strength"] == 0.85)
        rb = W.do_action({"do": "position_check", "text": "date = 1965\nsettings = Nowhere.json\n", "name": ""})
        check("501: a settings file that cannot be read is refused, named", rb.startswith("Rejected") and "Nowhere.json" in rb)
        page = W.page_game({})
        check("162: the Game page has the Start date box, the Starting position list and the Starting positions box",
              'name="start"' in page and 'name="position"' in page and 'id="positions"' in page and "Test 1965" in page)
        # 169: the sensitivity tool starts its games from a starting position or a saved game
        import importlib.util as _iu
        from airlinesim import weekly as _WK, saveload as _SL
        spec = _iu.spec_from_file_location("sensitivity57", os.path.join(os.path.dirname(HERE), "tools", "sensitivity.py"))
        SEN = _iu.module_from_spec(spec)
        spec.loader.exec_module(SEN)
        keep_force = _WK.FORCE
        try:
            POS.save_text("Sens 1965", "date = 1965-01-01\nPlayer 1: rights BOS; fleet 2 Electra\nComputer 2: rights LON\n")
            r1 = SEN.play((12345, "as is", [], 1, 2, ("position", "Sens 1965")))
            check("169: sensitivity --position: every game starts from the position, all its airlines computers (P1 too, "
                  "and as many as the position names)", r1["start"] == [1965, 1, 1] and sorted(r1["airlines"]) == ["P1", "P2", "P3"]
                  and S.players["P1"]["Type"] == "Computer" and A.rights_effective_q("P3", "LON"))
            G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C1", "Type": "Computer"}])
            G.advance_to_next_month()
            _SL.save_game("Sens169", pdir)
            r2 = SEN.play((1001, "as is", [], 1, 2, ("save", os.path.join(pdir, "Sens169_config.json"))))
            check("169: sensitivity --save: the game goes on from the saved game with its own airlines, on the seed given",
                  r2["start"] == [1946, 2, 1] and sorted(r2["airlines"]) == ["P1", "P2"] and S.config["RandomSeed"] == 1001
                  and U.current_date() == [1946, 3, 1])
        finally:
            _WK.FORCE = keep_force
        W.UI["start_date"], W.UI["start_position"] = "", ""
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "2010", "start": "1946-01-01", "position": "",
                          "question_action": "keep"})
        check("162: the standard start (1946-01-01) is the game as before: $500,000 and a DC-3",
              S.config["StartDate"] == [1946, 1, 1] and S.players["P1"]["Cash"] == 500000.0 and "StartPosition" not in S.config)
        # 162: a game started later charges that year's fares and rights prices (1946 dollars grown with prices), as a
        # game started in 1946 does when it gets there
        from airlinesim import demand as DM
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}],
                   position=POS.plan(POS.standard([1965, 1, 1]), D.default_config(), [{"Name": "Me", "Type": "Human"}], [None]))
        late = (DM.market_params("ATL", "NYC", [1965, 1])["Pref"][1], D.landing_rights_price("NYC", 1965))
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
        early = (DM.market_params("ATL", "NYC", [1965, 1])["Pref"][1], D.landing_rights_price("NYC", 1965))
        check("162: fares, demand and rights prices of a year are the same whether the game started in 1946 or that year "
              "(economy fare ATL-NYC 1965 %s, NYC rights %s)" % (U.fmt_money(late[0]), U.fmt_money(late[1])),
              all(abs(x - y) < 0.01 * max(1.0, abs(y)) for x, y in zip(late, early)) and late[1] > 20000 * 1.5)
    finally:
        POS.positions_dir = keep_dir
        W.UI.update(keep_ui)
    # 48 + 149: the Settings page and the Utilities menu
    from airlinesim import settings as SET
    keep_next, keep_admin = W.UI.get("config_next"), W.UI.get("admin")
    try:
        W.UI["config_next"], W.UI["admin"] = {}, False
        page = W.page_settings({})
        flat = SET.flat(D.default_config())
        check("48: the Settings page lists every setting of data/config.json, each with an explanation from CONFIG.md",
              all(("<code>%s</code>" % k) in page for k in flat) and not [k for k in flat if not SET.documented_q(k)])
        check("48: only the Game Admin changes settings (a player is told how)",
              W.do_action({"do": "settings_game", "g:Connections.MaxLegs": "3"}).startswith("Rejected: only the Game Admin")
              and 'name="g:' not in page and S.config["Connections"]["MaxLegs"] == 4)
        W.UI["admin"] = True
        r = W.do_action({"do": "settings_game", "g:Connections.MaxLegs": "3", "g:StartingCash": "1", "g:MaxFleetSize": "100"})
        check("48: the Game Admin changes a setting of this game (only what changed; a start setting is not changed); "
              "every airline is told", r == "This game's settings: Connections.MaxLegs 4 -> 3"
              and S.config["Connections"]["MaxLegs"] == 3 and S.config["StartingCash"] == 500000
              and any("Connections.MaxLegs 4 -> 3" in m["Text"] for m in S.messages if m.get("Player") in ("ALL", "P1")))
        r = W.do_action({"do": "settings_game", "g:Connections.MaxLegs": "four"})
        check("48: a value of the wrong kind is refused, saying how to write it", r.startswith("Rejected: Connections.MaxLegs is a number"))
        r = W.do_action({"do": "settings_next", "n:StartingCash": "750,000", "n:Taxes.On": "false"})
        check("48: changes for new games are kept and used by the next new game (data/config.json is not written)",
              W.UI["config_next"] == {"StartingCash": 750000, "Taxes.On": False} and W.new_game_config()["StartingCash"] == 750000
              and D.default_config()["StartingCash"] == 500000)
        W.do_action({"do": "new_game", "home": "ATL", "end": "2010", "start": "", "position": "", "question_action": "keep"})
        check("48: ... a new game starts with them", S.players["P1"]["Cash"] == 750000 and not S.config["Taxes"]["On"])
        W.do_action({"do": "settings_game", "g:Connections.MaxLegs": "2"})
        r1 = W.do_action({"do": "settings_reset_game"})
        r2 = W.do_action({"do": "settings_reset_next"})
        check("48: Reset to defaults, for this game and for new games", S.config["Connections"]["MaxLegs"] == 4
              and W.UI["config_next"] == {} and "Connections.MaxLegs 2 -> 4" in r1 and "back to data/config.json" in r2)
        menu = W.page_game({})
        nav = menu[menu.index("<nav>"):menu.index("</nav>")]
        um = nav[nav.index('class="umenu"'):]
        check("149: one Utilities menu holds Settings, Messages, Log, Export to Claude, Compare and Game Admin (their keys work)",
              all(x in um for x in ('href="/settings"', 'href="/messages"', 'href="/log"', 'Export to Claude', 'href="/compare"',
                                    'value="ADMIN"')) and 'data-page-key="s"' in um and 'href="/log"' not in nav[:nav.index('class="umenu"')])
    finally:
        W.UI["config_next"], W.UI["admin"] = keep_next, keep_admin
    # R7b: market studies
    from airlinesim import market as MK
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C1", "Type": "Computer"}])
    G.advance_to_next_month()
    W.UI["player"], W.UI["admin"] = "P1", False
    c0, eco = S.players["P1"]["Cash"], copy.deepcopy(S.economy)
    r = W.do_action({"do": "market_study", "pair": "ATL-NYC", "kind": "quick"})
    st = MK.studies("P1")[0] if MK.studies("P1") else {}
    true = [DM.market_params("ATL", "NYC", U.current_ym())["A"][c] / math.e for c in range(3)]
    check("R7b: a quick market study costs its price, tells the travellers each way within its error, and the airlines flying it",
          r.startswith("Market study of ATL-NYC bought for $1,000") and abs(c0 - S.players["P1"]["Cash"] - 1000) < 0.01
          and st.get("Kind") == "quick" and len(st["Ways"]) == 2
          and all(math.exp(-2.6 * 0.25) * true[c] - 1 <= st["Ways"][0]["Travellers"][c] <= math.exp(2.6 * 0.25) * true[c] + 1 for c in range(3))
          and "In12Months" not in st["Ways"][0] and S.economy == eco
          and any(x["Category"] == "MarketStudy" and x["Amount"] == -1000 for x in S.ledger))
    r = W.do_action({"do": "market_study", "pair": "Atlanta, Chicago", "kind": "detailed"})
    st = MK.studies("P1")[0]
    check("R7b: a detailed study costs more, is closer, and adds next year's market and other fares",
          r.startswith("Market study of ATL-CHI bought for $5,000") and st["Error"] == 0.05 and "In12Months" in st["Ways"][0]
          and len(st["Ways"][0]["AtFares"]) == 4)
    again = MK.study("P1", "ATL-CHI", "detailed")
    check("R7b: the same study bought again in the month says the same", again["Ways"] == st["Ways"])
    check("R7b: a mistake in the pair is refused with a hint", W.do_action({"do": "market_study", "pair": "ATL-PRS",
                                                                            "kind": "quick"}).startswith("Rejected: market study: no airport"))
    pg = W.page_routes({})
    check("R7b: the Routes page has the Market study box and the airline's studies", 'id="study"' in pg
          and "Atlanta (ATL) \u2013 Chicago (CHI)" in pg and pg.count('<details class="card"') == 3)    # build 70: the dash itself
    W.UI["admin"] = True
    check("R7b: the Game Admin buys no study", W.do_action({"do": "market_study", "pair": "ATL-NYC", "kind": "quick"}).startswith("Rejected"))
    W.UI["admin"] = False
    W.UI["players"] = keep
    if keep_mode is None:
        W.UI.pop("territory_mode", None)
    else:
        W.UI["territory_mode"] = keep_mode
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build58_checks():
    """build 58: to-dos 170-174, Trim losers' two delete switches and routes made by hand"""
    print("Build 58")
    from airlinesim import web as W, simulation as SIM, positions as POS, policyfleet as POLF, policy as POL
    keep = W.UI.get("players")
    keep_sf, keep_sd = W.UI.get("start_fleet", "auto"), W.UI.get("start_date", "")
    try:
        # 170: the far setting's new words
        check("170: Expand by range far says 'how many airports you may hold that your aircraft cannot reach yet'",
              "how many airports you may hold that your aircraft cannot reach yet (any: as many as you like; 0: none)" in
              [h for k, v, h in [o for o in POL.ORDERS if o["Key"] == "ExpandByRange"][0]["Settings"] if k == "Far"][0])
        # 172: Aircraft at start
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
        W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "StartPolicy": "", "Territory": "Global"},
                           {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "StartPolicy": "", "Territory": "Global"}]
        W.UI["start_date"] = ""
        W.UI["start_fleet"] = 3
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
        check("172: Aircraft at start 3 in the standard 1946 start: three DC-3s each and $500,000 less two DC-3s' price",
              not st.startswith("Rejected") and [a["Type"] for a in A.aircraft_of("P1")] == ["DC-3"] * 3
              and len(A.aircraft_of("P2")) == 3 and S.players["P1"]["Cash"] == 300000.0)
        W.UI["start_fleet"] = "auto"
        check("172: Aircraft at start must be auto or a whole number from 1 to 20",
              W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "start_fleet": "abc",
                           "question_action": "keep"}).startswith("Rejected: Aircraft at start"))
        check("172: a starting position may say fleet_size", POS.parse("name = T\ndate = 1955-01-01\nfleet_size = 8\n")["Count"] == 8)
        # 171: stranded: an airline whose only aircraft has stood idle a month is told, and the clock stops
        W.UI["start_fleet"] = "auto"
        W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
        POL.set_policy_text("P1", "")
        for r in A.routes_of("P1"):
            A.delete_route("P1", r["Id"])
        G.advance_days(1)
        for a in A.aircraft_of("P1"):
            if a["Route"]:
                A.unassign_route("P1", a["Id"])
        S.players["P1"]["Cash"] = 1000.0
        said = SIM.advance_with_stops(40)
        check("171: an airline with no aircraft flying for 30 days and no cash for another is stranded: the clock stops, a "
              "message and the red line say so (%s)" % said[:60], S.players["P1"].get("StrandedSince") is not None
              and "stranded" in said and any("stranded" in m.get("Text", "") for m in S.messages if m.get("Player") == "P1")
              and "stranded" in W.stranded_line("P1"))
        # 173: last year of sale
        check("173: the DC-3 is on sale until 1950 and not after; a type with no LastSale is on sale for ever",
              D.aircraft_available_q("DC-3", 1950) and not D.aircraft_available_q("DC-3", 1951) and D.last_sale_year("DC-3") == 1950
              and "DC-3" not in D.available_types(1951) and D.last_sale_year("A320") is None)
        check("173: in January of its last year the type's end of sale is announced",
              ("last", "DC-3") in D.type_announcements(1950, 1))
        W.UI["start_date"] = "1955-01-01"
        W.do_action({"do": "new_game", "home": "ATL", "end": "1970", "question_action": "keep"})
        S.players["P1"]["Cash"] = 9e6
        check("173: a DC-3 cannot be ordered in 1955", "no longer built" in A.buy_aircraft("P1", "DC-3"))
        W.UI["start_date"] = ""
        # 174: Serve
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        S.players["P1"]["Cash"] = 9e6
        for c in ("CHI", "BOS", "YQX", "SNN", "LON"):
            S.rights["LRT%sP1" % c] = {"Id": "LRT%sP1" % c, "Player": "P1", "Airport": c, "Price": 1.0,
                                       "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        check("174: Serve reads its list of cities", not POL.set_policy_text("P1", "Serve act cities=(CHI, London)\n").startswith("Rejected")
              and POL.serve_cities("P1") == ["CHI", "LON"])
        G.advance_days(1)
        G.advance_days(1)
        log = [e for e in POL.decision_log("P1") if e["Order"] == "Serve"]
        check("174: the idle DC-3 is put on a route to Chicago, and a DC-4 is ordered for London, which no DC-3 can reach",
              any(e["Subject"] == "CHI" and e["Result"] == "queued" for e in log)
              and any(e["Subject"] == "LON" and e["Action"].startswith("order a DC-4") and e["Result"] == "queued" for e in log))
        for _ in range(5):
            G.advance_days(1)
        sv = POL.serving("P1", "CHI")
        check("174: ... Chicago is served, and its only aircraft is kept in place by Trim losers and Rebalance",
              len(sv) == 1 and bool(POL.kept_in_place("P1", sv[0])))
        check("174: a city that is not an airport is refused", POL.set_policy_text("P1", "Serve act cities=(XYZ)\n").startswith("Rejected"))
        # Trim losers: two delete switches (Richard 5 Nov)
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        S.rights["LRTBOSP1"] = {"Id": "LRTBOSP1", "Player": "P1", "Airport": "BOS", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        A.create_route("P1", ["ATL", "CHI"])
        A.create_route("P1", ["ATL", "BOS"])
        G.advance_days(1)
        hand, auto = [r["Id"] for r in A.routes_of("P1")][:2]
        S.routes[auto]["MadeBy"] = "policy"
        for a in A.aircraft_of("P1"):
            if a["Route"]:
                A.unassign_route("P1", a["Id"])
        G.advance_days(1)
        POL.set_policy_text("P1", "TrimLosers act delete_empty_routes=on\n")
        check("build 58: the old setting delete_empty_routes reads as delete_empty_auto_created_routes (to-do 533: "
              "delete_empty_hand_created_routes on by default)",
              POL.settings("P1", "TrimLosers")["DeleteEmptyAutoCreatedRoutes"] is True
              and POL.settings("P1", "TrimLosers")["DeleteEmptyHandCreatedRoutes"] is True)
        POL.set_policy_text("P1", "TrimLosers act delete_empty_hand_created_routes=off\n")
        while U.current_date()[2] != 1:
            G.advance_days(1)
        G.advance_days(1)
        check("build 58: Trim losers (either judge) deletes an empty route the policy made, and one made by hand only with "
              "delete_empty_hand_created_routes=on", auto not in S.routes and hand in S.routes)
        A.set_route_keep_last("P1", hand, True)
        POL.set_policy_text("P1", "TrimLosers act judge=aircraft\n")
        POLF._delete_empty("P1", POL.settings("P1", "TrimLosers"), "act")
        G.advance_days(1)
        check("533: an empty route with Keep last on is never deleted", hand in S.routes)
        said_ir = POL.set_policy_text("P1", "ImproveRoutes act all_routes=on\n")
        check("533: Improve routes has no all_routes any more (every route without Keep last may be changed); an old policy "
              "with it still reads (%s)" % said_ir[:60], not said_ir.startswith("Rejected")
              and "AllRoutes" not in POL.settings("P1", "ImproveRoutes") and "KeepLast" in __import__("inspect").getsource(POL.improve_routes))
        A.set_route_keep_last("P1", hand, False)
        POLF._delete_empty("P1", POL.settings("P1", "TrimLosers"), "act")
        G.advance_days(1)
        check("build 58/533: ... and with delete_empty_hand_created_routes on (the default) and Keep last off, the empty route "
              "made by hand goes too", hand not in S.routes)
    finally:
        W.UI["players"], W.UI["start_fleet"], W.UI["start_date"] = keep, keep_sf, keep_sd
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build59_checks():
    """build 59 (6 Nov 2026, the build 59 plan items 1-23 and answers D-H): waiting travellers, estimates, the timetable cap,
    Serve's pause, settle_months and types, policy text, small fixes, later-start cash, computers on Autopilot, pages,
    Global or Regional and strict cabotage"""
    print("Build 59")
    from airlinesim import policy as POL, web as W, regional as RG, routes as RT
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    # ---- 1, 2: travellers wait for the next flight; the estimates count them ----
    ww = [round(DM.wait_weights(d), 2) for d in (1, 2, 3, 4, 7, 10)]
    check("59.1: a departure carries the travellers of the days since the last one, fewer the longer they wait (%s)" % ww,
          ww == [1.0, 1.62, 2.0, 2.24, 2.53, 2.53])
    check("59.2: a daily service catches the whole month's demand, a weekly one about 36% of it",
          abs(DM.caught_fraction(30.4) - 1) < 1e-9 and abs(DM.caught_fraction(30.4 / 7) - 2.53 / 7) < 0.01
          and DM.caught_fraction(10) < DM.caught_fraction(20) < 1)
    S.economy["LastFlown"] = {"ATL|CHI": {"P1": 10, "P2": 12}}
    keep = SIM.WAIT_SELF
    try:
        one = SIM.wait_factor(("ATL", "CHI"), 15, [])
        SIM.WAIT_SELF = "P1"
        own = SIM.wait_factor(("ATL", "CHI"), 15, [])
    finally:
        SIM.WAIT_SELF = keep
    check("59.1: in one process travellers take any airline's next departure; under the weekly split each airline's own",
          abs(one - DM.wait_weights(3)) < 1e-9 and abs(own - DM.wait_weights(5)) < 1e-9
          and SIM.wait_factor(("ATL", "BOS"), 15, []) == 1.0)
    SIM.prune_last_flown(20)
    check("59.1: departures more than WaitingDays ago are forgotten at the month's start", "ATL|CHI" not in S.economy["LastFlown"])
    # ---- 3: Departures per week ----
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1945, 1, 1],
                            "Effective": [1945, 1, 1]}
    A.create_route("P1", ["ATL", "CHI"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for a in A.aircraft_of("P1"):
        A.assign_route("P1", a["Id"], rid)
    G.advance_days(1)
    r = S.routes[rid]
    res = [A.set_route_timetable("P1", rid, v) for v in ("3", "x", "0", "auto")]
    check("59.3: Departures per week takes all, a whole number of 1 or more, or auto; anything else is refused with what to give",
          not res[0].startswith("Rejected") and res[1].startswith("Rejected") and res[2].startswith("Rejected")
          and not res[3].startswith("Rejected") and RT.timetable_setting(r) == "auto")
    A.set_route_timetable("P1", rid, "2")
    starts_ = []
    for _ in range(14):
        G.advance_days(1)
        if r.get("LastTripStart") is not None and (not starts_ or starts_[-1] != r["LastTripStart"]):
            starts_.append(r["LastTripStart"])
    check("59.3: with 2 departures per week the route's trips start 3.5 days apart (%s)" % [round(x, 1) for x in starts_],
          len(starts_) >= 3 and all(b - a >= 3.5 - 1e-6 for a, b in zip(starts_, starts_[1:])))
    p_all, p_two = PR._project(dict(r, Timetable="all")), PR._project(dict(r, Timetable=2))
    check("59.3: the estimates fly the capped number of departures",
          p_two["Revenue"] < p_all["Revenue"] and RT.weekly_cap(dict(r, Timetable=2)) == 2 and RT.weekly_cap(dict(r, Timetable="all")) is None)
    A.set_route_timetable("P1", rid, "auto")
    RT.choose_timetable(r)
    check("59.3: auto picks the number with the best estimate and says so on the route card",
          "auto (" in RT.timetable_text(r) and "Departures per week" in W.page_routes({"route": rid}))
    W.UI["player"] = "P1"
    rp = W.page_routes({})
    check("59.12: Try a route and Route outlook open their explanations in a box that only its own buttons, Escape or "
          "leaving the page close", "xtry" in rp and "xoutlook" in rp and "Escape" in rp)
    A.set_route_timetable("P1", rid, "all")
    # ---- 5, D: Serve's settle_months and types; the pause ----
    POL.set_policy_text("P1", "Serve act cities=(CHI) types=DC-4, DC-6 max_loss = 20000\n")
    st = POL.settings("P1", "Serve")
    check("59.D/10: Serve types=DC-4, DC-6 and max_loss = 20000 (spaces around =) are read",
          POL.serve_types(st) == ["DC-4", "DC-6"] and st["MaxLoss"] == 20000.0 and st["SettleMonths"] == 1)
    r["Created"] = list(U.current_date())
    check("59.5: max_loss does not judge a route in its opening month", not POL._route_settled_q(rid, st))
    S.players["P1"]["PolicyServeGaveUp"] = {"CHI": U.current_day()}
    check("59.4: a save that gave a city up reads as paused", POL.serve_pauses("P1") == {"CHI": U.current_day()}
          and "PolicyServeGaveUp" not in S.players["P1"])
    # ---- 8-10, 23: policy text ----
    for txt in ("max_loss=20000", "max_loss = 20000", "max_loss= 20000", "max_loss =20000"):
        pol, probs = POL.parse_policy("Serve act cities=(LON) " + txt)
        if probs or pol["Orders"]["Serve"]["Settings"]["MaxLoss"] != 20000.0:
            break
    check("59.10: spaces around = do not matter", not probs and pol["Orders"]["Serve"]["Settings"]["MaxLoss"] == 20000.0)
    pol, probs = POL.parse_policy("Choose act types=DC\u20134, DC\u20146")
    check("59.23: a dash typed as \u2013 or \u2014 reads as a hyphen", not probs and pol["Orders"]["Choose"]["Settings"]["Types"]
          .replace(" ", "") == "DC-4,DC-6")
    res = POL.set_policy_text("P1", "BuyFirst act list=(NYC, LON, TYO)\nServe act cities=(NYC, LON, TYO)\n")
    check("59.9: a Buy these first entry in single parentheses holding Serve's cities is warned about, in Richard's words",
          "(NYC, LON, TYO) with only single parentheses buys only the first one available. Serve needs all three; write either "
          "NYC, LON, TYO with no parentheses or ((NYC, LON, TYO)) with double parentheses" in res)
    res = POL.set_policy_text("P1", "Gateways act chains=(SFO, HNL, AWK, GUM)\n")
    pol = POL.policy_of("P1")
    check("59.8: a Gateways chain in single parentheses is still a chain, and the double form is suggested",
          not res.startswith("Rejected") and "((SFO, HNL, AWK, GUM))" in res
          and not POL.set_policy_text("P1", "Gateways act chains=((SFO, HNL, AWK, GUM))\n").count("double parentheses"))
    POL.set_policy_text("P1", "RouteIdle off\n")
    # ---- 17: Try a route ----
    t1, t2 = RP.try_route("P1", "ATL\u2013CHI"), RP.try_route("P1", "ATL-ATL")
    t3 = RP.try_route("P1", "ATL-Chicgo")
    check("59.17: Try a route reads a typed dash, says when an airport is named twice, and its hint has no stray full stop",
          t1["Stops"] == ["ATL", "CHI"] and not t1["Problems"]
          and t2["Problems"] == ["ATL is named twice: give two different airports"]
          and t3["Problems"] and "?." not in W.try_route_html("P1", "ATL-Chicgo", "/routes"))
    # ---- 18: the Fleet page ----
    S.players["P1"]["Cash"] = 1000.0
    fp = W.page_fleet({})
    check("59.18: the Fleet page knows the cash is short before asking about a projected loss", "data-short" in fp)
    S.players["P1"]["Cash"] = 9e6
    # ---- 20: a later start's cash (checked with the 1965 start in build 57's checks); 22, E: computers on Autopilot ----
    check("59.22: Autopilot's Expand by range looks at the types the airline could buy",
          POL.parse_policy(POL.PRESETS["Autopilot"])[0]["Orders"]["ExpandByRange"]["Settings"]["Reach"] == "affordable")
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C1", "Type": "Computer"}])
    check("59.E: a new game's computers start on Autopilot, a human with every order off",
          POL.policy_of("P2")["Name"] == "Autopilot" and POL.policy_of("P1")["Name"] == "Off")
    S.players["P2"].pop("Policy")
    S.players["P2"]["PolicyTurns"] = {}
    POL.upgrade_computers()
    check("59.E: a computer saved before build 59 (no policy written) keeps the Computer preset",
          POL.policy_of("P2")["Name"] == "Simple")
    # ---- 11-15: pages ----
    W.UI["player"] = "P1"
    pp = W.page_policy({})
    check("59.11: the Policy page has an Explanation button for each order, closed at first, and All explanations",
          pp.count('class="explbtn"') >= len(POL.ORDERS) and 'id="explall"' in pp and 'class="expl"' in pp)
    G.advance_to_next_month()
    cp = W.page_compare({"topic": "routes"})
    check("59.15: the Compare page draws routes by length as four charts, the table under a tick box",
          cp.count("by route length\"") >= 4 and "Table" in cp)
    # ---- 16, H: Global or Regional; strict cabotage ----
    keep_mode = W.UI.get("territory_mode")
    try:
        W.UI["territory_mode"] = "Regional"
        rows = [{"Name": "Me", "Type": "Human", "Territory": "Europe, Africa and Middle East"},
                {"Name": "C1", "Type": "Computer", "Territory": "Global"}, {"Name": "C2", "Type": "Inactive"}]
        check("59.16: under Regional every active row needs a territory, and the rows without one are named",
              W.regional_missing(rows) == ["C1"])
        W.UI["territory_mode"] = "Global"
        check("59.16: under Global no row needs one, and the game is Classic", W.regional_missing(rows) == []
              and W.new_game_players(rows)[0] == "Classic")
    finally:
        if keep_mode is None:
            W.UI.pop("territory_mode", None)
        else:
            W.UI["territory_mode"] = keep_mode
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human", "Territory": "Latin America", "StrictCabotage": True},
                                         {"Name": "C1", "Type": "Computer", "Territory": "North America"}], game_type="Regional")
    check("59.H: with strict cabotage a route must touch the airline's own territory; without it, it need not",
          S.players["P1"].get("StrictCabotage") is True and RG.cabotage_problem("P1", ["NYC", "LON"]).startswith("strict cabotage")
          and RG.cabotage_problem("P1", ["MEX", "MIA"]) == "" and RG.cabotage_problem("P2", ["NYC", "LON"]) == "")
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build58a_checks():
    """build 58a (Richard 5 Nov): Serve's money guard (max_loss, stop_below_reserve), from=best, and the DC-9-10"""
    print("Build 58a")
    from airlinesim import policy as POL
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
    # the DC-9-10
    check("58a: the DC-9-10 is a short-haul type on sale from 1965 to 1968, offered in a new game",
          D.aircraft_type("DC-9-10")["Role"] == "short" and "DC-9-10" in D.available_types(1965)
          and "DC-9-10" in D.available_types(1968) and "DC-9-10" not in D.available_types(1969)
          and "DC-9-10" not in D.available_types(1964) and "DC-9-10" in D.aircraft_type_names())
    check("58a: with it a short-haul type is on sale every year 1946-1970",
          all(any(D.aircraft_type(t).get("Role") == "short" for t in D.available_types(y)) for y in range(1946, 1971)))

    def start():
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        S.players["P1"]["Cash"] = 9e6
        for c in ("CHI", "BOS", "YQX", "SNN", "LON"):
            S.rights["LRT%sP1" % c] = {"Id": "LRT%sP1" % c, "Player": "P1", "Airport": c, "Price": 1.0,
                                       "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    start()
    check("58a: Serve takes max_loss=any or an amount, 0 or more; a negative one is refused with how to fix it",
          not POL.set_policy_text("P1", "Serve act cities=(CHI) max_loss=any\n").startswith("Rejected")
          and POL.settings("P1", "Serve")["MaxLoss"] == "any"
          and not POL.set_policy_text("P1", "Serve act cities=(CHI) max_loss=20000\n").startswith("Rejected")
          and POL.settings("P1", "Serve")["MaxLoss"] == 20000.0
          and "use any or dollars per month" in POL.set_policy_text("P1", "Serve act cities=(CHI) max_loss=-5\n")
          and POL.settings("P1", "Serve")["From"] == "best" and POL.settings("P1", "Serve")["StopBelowReserve"] is True)
    # from=best: never worse than from=home
    POL.set_policy_text("P1", "Serve act cities=(CHI)\n")
    day = POL._Day("P1")
    st = dict(POL.settings("P1", "Serve"))
    a1, best, _ = POL._serve_plan("P1", "CHI", st, day)
    st["From"] = "home"
    a2, home, _ = POL._serve_plan("P1", "CHI", st, day)
    check("58a: from=best picks the line with the best estimate less the ferry cost, never worse than from=home (%s %.0f vs %s %.0f)" % (
        "-".join(best["Stops"]), best["Gain"] - best["FerryCost"], "-".join(home["Stops"]), home["Gain"] - home["FerryCost"]),
          best["Gain"] - best["FerryCost"] >= home["Gain"] - home["FerryCost"] - 0.01)
    # stop_below_reserve: below zero (Reserve off) nothing is placed or ordered, and it says so
    S.players["P1"]["Cash"] = -100.0
    POL.set_policy_text("P1", "Serve act cities=(CHI, LON)\n")
    G.advance_days(1)
    G.advance_days(1)
    log = [e for e in POL.decision_log("P1") if e["Order"] == "Serve"]
    check("58a: with cash below the reserve Serve puts no aircraft on a route and orders none, and the log says why",
          not POL.serving("P1", "CHI") and not A.orders_of("P1") and not A.queued_actions("P1", "BuyAircraft")
          and any(e["Subject"] == "CHI" and "below the reserve" in e["Reason"] for e in log))
    S.players["P1"]["Cash"] = 9e6
    G.advance_days(1)
    for _ in range(4):
        G.advance_days(1)
    sv = POL.serving("P1", "CHI")
    kept = bool(sv) and bool(POL.kept_in_place("P1", sv[0]))
    S.players["P1"]["Cash"] = -100.0
    check("58a: ... with cash back Chicago is served and its aircraft kept in place; below the reserve again it is not kept",
          kept and not POL.kept_in_place("P1", sv[0]))
    S.players["P1"]["Cash"] = 9e6
    S.players["P1"]["PolicyServeGaveUp"] = {"CHI": U.current_day()}
    check("58a: a city paused (its routes lost more than max_loss) is not kept for six months; a save of build 58a (PolicyServeGaveUp) is read",
          not POL.kept_in_place("P1", sv[0]) and POL._serve_paused("P1", "CHI"))
    S.players["P1"]["PolicyServePaused"] = {"CHI": U.current_day() - POL.SERVE_PAUSE_DAYS}
    check("58a: ... and is kept again after them", bool(POL.kept_in_place("P1", sv[0])))
    # max_loss: London's route from the nearest airport (SNN-LON) is estimated to lose, so with max_loss=0 no DC-4 is ordered
    start()
    POL.set_policy_text("P1", "Serve act cities=(LON) from=nearest max_loss=0\n")
    G.advance_days(1)
    G.advance_days(1)
    log = [e for e in POL.decision_log("P1") if e["Order"] == "Serve" and e["Subject"] == "LON"]
    check("58a: max_loss=0 orders no aircraft for a city whose route is estimated to lose, and says so (%s)" % (
        log[-1]["Reason"][-120:] if log else "no log"),
          not A.orders_of("P1") and not A.queued_actions("P1", "BuyAircraft") and log and "more than max_loss" in log[-1]["Reason"])
    _build75j_serve_losing(start)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build52_checks():
    """build 52: to-dos 118-125 (orders that replace an aircraft over the fleet limit, retiring at 29, the Policy page's
    Save changes panel, the map's numbers, zoom and aircraft filter, Expand by range reach=any and ask_when_none=always)"""
    print("Build 52")
    from airlinesim import policy as POL, policyfleet as POLF, policyrights as POLR, web as W
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", ["ATL", "CHI"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    a1, a2 = [A.create_aircraft("P1", "DC-3", [10, 80, 10], [1945, 6, 1], "ATL") for _ in range(2)]
    A.assign_route("P1", a1, rid)
    A.assign_route("P1", a2, rid)
    G.advance_days(1)
    W.UI["player"] = "P1"
    # ---- the map ----
    html = W.page_map({"cf": "1", "counts": "1", "who": "me", "region": "World"})
    check("121: the map's aircraft count on a leg is the number alone", re.search(r'data-rc="[^"]*"[^>]*>2</text>', html) is not None
          and " aircraft</text>" not in html)
    maps = {f: W.page_map({"cf": "1", "counts": "1", "who": "me", "fleet": f}) for f in ("DC-3", "short", "long", "DC-4")}
    check("125: the Aircraft filter draws only the routes flown by that type, or by the short- or long-haul types, and says so",
          all('<g data-r="%s">' % rid in maps[f] for f in ("DC-3", "short")) and all('<g data-r="%s">' % rid not in maps[f] for f in ("long", "DC-4"))
          and "short-haul aircraft" in maps["short"] and "DC-4 aircraft" in maps["DC-4"] and 'name="fleet"' in html)
    z = W.page_map({"cf": "1", "region": "custom", "box": "-90,-75,30,40", "who": "me"})
    check("122: a zoomed or panned view is drawn afresh for its own box, with the zoom and pan buttons",
          'data-box="-90.0000,-75.0000,30.0000,40.0000"' in z and "Zoomed view" in z and 'id="mapzoom"' in z and 'name="box"' in z)
    check("122: a box that makes no sense is refused (the world map is drawn); one past the date line is moved back",
          W._map_box("1,2,3") is None and W._map_box("0,1,0,10") is None and W._map_box("x,1,2,3") is None
          and W._map_box("170,200,0,10") == (-190.0, -160.0, 0.0, 10.0) and ">World" in W.page_map({"region": "custom", "box": "bad", "cf": "1"}))
    # ---- 118: an order that replaces an aircraft, over the fleet limit ----
    old_max = S.config.get("MaxFleetSize")
    n = len(A.aircraft_of("P1"))           # the two above and the one every new game starts with
    S.config["MaxFleetSize"] = n
    try:
        res0 = A.buy_aircraft("P1", "DC-3")
        res = W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": a1, "f": "10", "e": "80", "c": "10"})
        res2 = W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": a1, "f": "10", "e": "80", "c": "10"})
        page = W.page_fleet({})
        check("118: at the fleet limit a plain order is refused and points to To replace; an order replacing an aircraft is taken, once",
              starts(res0, "Rejected") and "To replace" in res0 and starts(res, "Queued") and "takes the place of DC-3 %s" % a1 in res
              and starts(res2, "Rejected") and 'name="trade_in"' in page and "Fleet %d of %d" % (n, n) in page)
        G.advance_days(1)
        o = A.orders_of("P1")[0]
        o["Delivery"] = U.current_month_index() + 1
        G.advance_to_next_month()
        G.advance_days(2)
        new = [a for a in A.aircraft_of("P1") if a.get("Tag") == "Hand|" + a1]
        check("118: on delivery the new aircraft takes the old one's route and the old one is sold",
              len(new) == 1 and new[0]["Route"] == rid and a1 not in {a["Id"] for a in A.aircraft_of("P1")} and len(A.aircraft_of("P1")) == n)
        # ---- 119: retiring at 29 ----
        # build 54 (to-do 130): the default is life, which is 29 for the DC-3
        check("119/130: Replace's max_age is life by default, for every preset, so 29 for the DC-3",
              POL.default_settings("Replace")["MaxAge"] == "life"
              and all(POL.parse_policy(POL.PRESETS[n])[0]["Orders"]["Replace"]["Settings"]["MaxAge"] == "life" for n in POL.PRESETS)
              and __import__("airlinesim.policyfleet", fromlist=["x"]).age_limit("DC-3", POL.settings("P1", "Replace")) == 29)
        y = U.current_year()
        S.aircraft[a2]["Purchased"] = [y - 29, 1, 1]
        G.advance_to_next_month()
        G.advance_days(1)
        ent = [e for e in S.players["P1"].get("PolicyReplace", []) if e["Old"] == a2]
        log = [e for e in POL.decision_log("P1") if e["Subject"] == a2 and e["Result"] == "queued"]
        check("119: an aircraft 29 years old gets a replacement on order even with Replace off and at the fleet limit, the old "
              "one still flying", POL.mode("P1", "Replace") == "off" and len(ent) == 1 and ent[0].get("Age") and ent[0]["Type"] in ("DC-3", "DC-4")
              and log and "replaced at 29 years" in log[0]["Reason"] and S.aircraft[a2]["Route"] == rid)
        o = [o for o in A.orders_of("P1") if o.get("TradeIn") == a2][0]
        o["Delivery"] = U.current_month_index() + 6
        S.aircraft[a2]["Purchased"] = [y - 31, 1, 1]
        for _ in range(2):
            G.advance_to_next_month()
            G.advance_days(1)
        notes = [e for e in POL.decision_log("P1") if e["Subject"] == a2 and e["Result"] == "noted"]
        check("119: a year past max_age with the replacement not yet delivered, it keeps flying and the decision log notes it once "
              "(no message)", len(notes) == 1 and "keeps flying" in notes[0]["Action"] and S.aircraft[a2]["Route"] == rid
              and not any("keeps flying" in m.get("Text", "") for m in S.messages))
    finally:
        S.config["MaxFleetSize"] = old_max
    # ---- 118: Choose at_limit=trade_in ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.config["Demand"]["IncomeThreshold"] = False; S.market_cache = {}    # to-do 467: this checks the weakest aircraft is traded in, so the demand before the income threshold
    S.players["P1"]["Cash"] = 9e6
    S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0, "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    A.create_route("P1", ["ATL", "CHI"])
    G.advance_days(1)
    rid = A.routes_of("P1")[0]["Id"]
    for _ in range(2):
        A.assign_route("P1", A.create_aircraft("P1", "DC-3", [10, 80, 10], [1945, 6, 1], "ATL"), rid)
    G.advance_days(1)
    idle = [a for a in A.aircraft_of("P1") if not a["Route"]][0]
    for a in A.aircraft_of("P1"):
        a["Purchased"] = [1945, 6, 1]
    S.config["MaxFleetSize"] = len(A.aircraft_of("P1"))
    try:
        text = "Spend act days=%d\nChoose act %%s\n" % U.current_date()[2]
        POL.set_policy_text("P1", text % "")
        POLF.spend("P1")
        before = len(A._trade_ins("P1"))
        POL.set_policy_text("P1", text % "at_limit=trade_in")
        POLF.spend("P1")
        POLF.spend("P1")
        log = [e for e in POL.decision_log("P1") if e["Order"] == "Choose" and e["Result"] == "queued"]
        check("118: Choose at_limit=trade_in trades in the weakest aircraft (the idle one) at the fleet limit, one per day; off buys nothing",
              before == 0 and A._trade_ins("P1") == {idle["Id"]} and len(log) == 1 and "at_limit=trade_in" in log[0]["Reason"])
    finally:
        S.config["MaxFleetSize"] = old_max
    # ---- 120: the Save changes panel ----
    page = W.page_policy({})
    check("120: the Policy page marks the two buttons the floating panel presses (build 71: both Use this policy for now)",
          page.count("data-save=") == 2 and "savepanel" in page and "Use this policy for now" in page)
    # ---- 123, 124: Expand by range reach=any and ask_when_none=always ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e7
    POL.set_policy_text("P1", "ExpandByRange act rank=population\n")
    near = POLR.expand_pick("P1")
    POL.set_policy_text("P1", "ExpandByRange act reach=any rank=population\n")
    pick = POLR.expand_pick("P1")
    t = float(U.current_year())
    best = max(A.available_airports("P1"), key=lambda c: D.city_population(c, t))
    check("123: reach=any rank=population buys the largest free airport anywhere, with the largest ones out of reach as runners-up "
          "(Tokyo, which reach=fleet leaves out)", pick is not None and pick[0] == best and "anywhere" in pick[1] and "reach=any" in pick[1]
          and "TYO" in pick[1] and "TYO" not in near[1])
    POL.set_policy_text("P1", "ExpandByRange act reach=any rank=population regions=Oceania max_price=1\n")
    pl = S.players["P1"]
    asks = []
    for _ in range(2):
        pl.pop("PolicyNoBuyMonth", None)
        POLR.draft_turn("P1")
        asks.append(pl.get("PolicyAsk", 0))
    POL.set_policy_text("P1", "ExpandByRange act reach=any rank=population regions=Oceania max_price=1 ask_when_none=always\n")
    for _ in range(2):
        pl.pop("PolicyNoBuyMonth", None)
        POLR.draft_turn("P1")
        asks.append(pl.get("PolicyAsk", 0))
    check("124: ask_when_none=always stops the clock and asks every month no landing-rights order finds an airport (once: only the "
          "first time)", asks == [1, 1, 2, 3])
    _, probs = POL.parse_policy("ExpandByRange act reach=anywhere\n")
    check("123: Reach takes fleet, affordable or any", any("use fleet or affordable or any" in p for p in probs))


def build50_checks(quick=False):
    """build 50 (to-do 108, second part): the weekly split by airline"""
    print("Build 50")
    WK.FORCE = None

    def game(n=4):
        G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345,
                   players=[{"Name": "C%d" % i, "Type": "Computer", "OptimizeEvery": 3} for i in range(1, n + 1)])

    def snapshot():
        return json.dumps([S.players, S.aircraft, S.routes, S.rights, S.orders, S.stats, S.economy, S.messages, S.ledger,
                           S.clock["Date"], S.counters, S.auctions], sort_keys=True, default=str)

    def play(procs, days=75):
        game()
        WK.PROCESSES = procs
        G.advance_days(days)
        return snapshot()
    WK.CHECK = True
    try:
        one, four = play(1), play(4)
    finally:
        WK.PROCESSES = 0
        WK.CHECK = False
    check("108: the weekly split plays to the same result to the cent in 1 process at a time and in 4 at once", one == four)
    check_fork("108: routes made in the airlines' own processes carry the airline's letter, so they never collide (%s)" % ", ".join(
          sorted(S.routes)[:4]), {k[-1] for k in S.routes} == {"a", "b", "c", "d"} and all(
          S.routes[k]["Owner"] == "P%d" % (" abcd".index(k[-1])) for k in S.routes))
    check("108: the game's messages stay in date order", all(
        U.days_from_civil(a["Date"]) <= U.days_from_civil(b["Date"]) for a, b in zip(S.messages, S.messages[1:])))
    check_fork("108: the turned-away travellers of the last week are kept for the next one (saved with the game)",
          isinstance(S.economy.get("Weekly", {}).get("Lost"), dict))
    # periods: days 1-7, 8-14, 15-21, 22-28, 29 to the end of the month
    check("108: the weeks of a month", [WK.period_length([1952, 2, d]) for d in (1, 5, 8, 15, 22, 29)] == [7, 3, 7, 7, 7, 1] and
          WK.period_length([1950, 1, 29]) == 3 and WK.period_length([1950, 2, 28]) == 1)
    game()
    S.clock["Date"], S.clock["Day"] = [1946, 1, 1], U.days_from_civil([1946, 1, 1])
    seen = []
    orig = WK.run_period
    WK.run_period = lambda limit: seen.append(orig(limit)) or seen[-1]
    try:
        G.advance_days(10)
    finally:
        WK.run_period = orig
    check_fork("108: ten days from the 1st are played as a week and then three days", seen == [7, 3] and S.clock["Date"] == [1946, 1, 11])
    # the switch: off plays one day at a time in one process, exactly as build 49
    game()
    WK.set_on(False)
    check("108: with the switch off the game plays one day at a time", not WK.on_q())
    WK.set_on(True)
    check_fork("108: the switch is on by default and saved with the game", WK.on_q() and S.config["WeeklySplit"] is True)
    # orders placed in the same week by several airlines that pass a type's monthly production: the later ones move on
    game()
    cap = D.monthly_production("DC-3")
    k = U.current_month_index() + 3
    for i in range(cap + 2):
        S.orders["OX%d" % i] = {"Id": "OX%d" % i, "Player": "P%d" % (1 + i % 2), "Type": "DC-3", "Split": [0, 32, 0],
                                "Price": 1.0, "Ordered": list(S.clock["Date"]), "Delivery": k}
    A.fit_deliveries()
    check("108: orders the same week beyond a month's production move to the next month, and their airlines are told",
          sum(o["Delivery"] == k for o in S.orders.values()) == cap and sum(o["Delivery"] == k + 1 for o in S.orders.values()) == 2
          and any("moved to" in m["Text"] for m in S.messages))
    # landing rights bought in the same week by several airlines beyond an airport's slots: the later ones are refunded
    game()
    code = "PIT"
    before = {p: S.players[p]["Cash"] for p in S.players}
    for i, p in enumerate(["P1", "P2", "P3"]):
        S.rights["LX%d" % i] = {"Id": "LX%d" % i, "Player": p, "Airport": code, "Price": 1000.0,
                                "Purchased": list(S.clock["Date"]), "Effective": list(S.clock["Date"])}
    A.fit_slots(U.current_day())
    left = [r["Player"] for r in S.rights.values() if r["Airport"] == code]
    check("108: rights bought the same week beyond an airport's slots are undone and refunded",
          left == ["P1", "P2"] and S.players["P3"]["Cash"] == before["P3"] + 1000.0)
    # the clock in the background (build 49) plays the weekly split from its own thread
    game()
    W = _web
    G.advance_days(20)
    ref = snapshot()
    game()
    th = threading.Thread(target=G.advance_days, args=(20,))
    th.start()
    th.join()
    check("108: the weekly split plays the same from the web page's clock thread", snapshot() == ref)
    # a game saved and loaded between two weeks goes on as one played straight through
    game()
    G.advance_days(40)
    ref = snapshot(), [m["Text"] for m in S.messages]
    game()
    G.advance_days(20)
    d = tempfile.mkdtemp()
    SL.save_game("Weekly50", d)
    SL.load_game("Weekly50", d)
    G.advance_days(20)
    # (the load adds its own message)
    after = [m["Text"] for m in S.messages]
    check("108: a game saved and loaded mid-month goes on to the same result as one played straight through",
          json.loads(snapshot())[:7] == json.loads(ref[0])[:7] and json.loads(snapshot())[8:] == json.loads(ref[0])[8:]
          and set(ref[1]) <= set(after))
    del W
    if not quick:
        # the switch off: the 3-year game of wl_tests ends exactly as up to build 49
        WK.FORCE = False
        cfg0 = D.default_config()
        cfg0["AI"]["SelectionDelaySeconds"] = 0
        cfg0["Taxes"]["On"] = False     # build 53: the baselines are the game without taxes (build53_checks plays it with them)
        cfg0["Connections"]["InEstimates"] = False   # build 56 (to-do 55c): the baselines are without connecting passengers in estimates
        cfg0["MarketStudy"]["LayoutStudies"] = False   # build 71b (to-do 243): the baselines are without the half-yearly layout studies
        G.new_game(config=cfg0, players=[{"Name": "Watcher", "Type": "Inactive"},
                                         {"Name": "AI One", "Type": "Computer", "OptimizeEvery": 3},
                                         {"Name": "AI Two", "Type": "Computer", "OptimizeEvery": 6}])
        t0 = time.time()
        for _ in range(36):
            G.advance_to_next_month()
        # build 59: waiting travellers and the computers on Autopilot (builds 49-58: [500000, 1622592, 1493133])
        # build 60: Other Airlines, Autopilot with Replace and Rescue (build 59: [500000, 5935478, 6024514]; build60_checks
        # shows strength 0 and the build 59 presets still give it)
        # to-do 257: landing rights priced by market (build 60-74: [500000, 5082912, 4463873])
        cash = [round(p["Cash"]) for p in S.players.values()]
        check("108: with the weekly split off the 3-year game ends with cash [500000, 6967983, 8170381] (build 104, to-do 511; build 103: [500000, 7175508, 10697815], to-do 506; build 101: [500000, 6383832, 7302924], to-dos 496, 499, 500; build 87: [500000, 5961512, 7960645], build 87, aircraft costs from history; build 86: [500000, 3482259, 4005277], to-do 469, air mail pay; build 85: [500000, 2986883, 4505215], to-do 467, the income threshold; build 79-84: [500000, 6574786, 6536359]; build 79, to-do 458; build 76-78: [500000, 6465573, 6234370]; build 76, to-dos 442 and 446; 442 alone: [500000, 6484410, 6159998]; build 75p-75z: [500000, 7513503, 8617031], to-do 428; build 75o: [500000, 6966182, 7322033], to-do 424; build 75h-75n: [500000, 7238040, 6725105] as 74y; build 75g: [500000, 7537689, 7647417], to-do 408; build 74y, to-do 383; build 74s: [500000, 7236654, 6723719], to-do 374; build 74e-74r: [500000, 7263612, 6695484]; build 74c: [500000, 7266577, 6694354]; 274 alone: [500000, 6133799, 6437723]; build 74b: [500000, 5939109, 5772971]; build 74a: [500000, 4124516, 5203871]; got %s; %.0f s)" % (
              cash, time.time() - t0), cash == [500000, 6967983, 8170381])   # to-do 269 alone: [500000, 6048162, 6370060]
    WK.FORCE = False


def build56_checks(quick):
    """build 56: to-dos 55c (connecting passengers in route estimates), 83 (Routes considered), 153 (conditions regional and
    territory), 154 (tools/sensitivity.py), 155 (starters and INSTALL), 156 (Expand by range says when the Reserve leaves no
    airport), 157 (hold_tax setting, confirmed to turn off), 158 (AI companion), 159 (every hand action in the decision log),
    160 (monthly automatic saves)"""
    print("Build 56")
    import subprocess
    from airlinesim import web as W, pricing as PR, policyrights as POLR, taxes as TX, reports as RP, policy as POL
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # 55c: the switch, new games on, old saves off
    cfg0 = D.default_config()
    check("55c: data/config.json has connecting passengers in estimates on for new games", cfg0["Connections"].get("InEstimates") is True)
    cfg_old = D.default_config()
    cfg_old["Connections"].pop("InEstimates")
    cfg_old["AI"]["SelectionDelaySeconds"] = 0
    cfg_old["OtherAirlines"]["Strength"] = 0     # build 60: this test wants routes with empty seats, as before Other Airlines
    # build 59: the computers start on Autopilot; this test wants the Computer preset's many thin routes
    # to-do 418: a seed of its own, so the game does not depend on the groups run before it in the same process
    G.new_game(config=cfg_old, seed=5656, players=[{"Name": "Watcher", "Type": "Inactive"},
                                        {"Name": "AI One", "Type": "Computer", "StartPolicy": "Computer"},
                                        {"Name": "AI Two", "Type": "Computer", "StartPolicy": "Computer"}])
    check("55c: settings without the key (games saved before build 56) leave it off", not PR.connecting_in_estimates_q())
    for _ in range(14):
        G.advance_to_next_month()

    def find_feed():
        """a new route to a stop of a route with empty seats: passengers change plane there"""
        for r in [r for q in ("P2", "P3") for r in A.routes_of(q) if r["Type"] == "Periodic" and PR.route_aircraft(r["Id"])]:
            if not any(x[1] > 1 for x in PR._project_core(r)[1]):
                continue
            for hub in r["Airports"]:
                for x in sorted(D.airport_codes()):
                    if x in r["Airports"] or not 150 < U.distance(x, hub) < 900:
                        continue
                    pr = PR.project_new_stops(r["Owner"], [x, hub], "DC-3", 3)
                    if pr["Connecting"] > 0:
                        return (x, hub, pr)
        return None
    # to-do 418: both computers' routes are searched (with only usable airports counting toward max_airports the computers
    # grew otherwise, and in March 1947 their routes could be full)
    PR.set_connecting_in_estimates(True)
    found = find_feed()
    if found is None:
        # every route was full: P2's aircraft all on its first route leave it empty seats (in a full run the groups before
        # this one leave the game a little different, and in March 1947 every route was full there)
        r0 = next(r for r in A.routes_of("P2") if r["Type"] == "Periodic")
        for a in A.aircraft_of("P2"):
            if a["Route"] != r0["Id"]:
                a.update({"Route": r0["Id"], "Status": "Ground", "Pos": 1, "Location": r0["Airports"][0]})
        PR.invalidate_route_index()
        found = find_feed()
    PR.set_connecting_in_estimates(False)
    rs = [r for q in ("P2", "P3") for r in A.routes_of(q) if r["Type"] == "Periodic" and PR.route_aircraft(r["Id"])]
    off = {r["Id"]: PR.project_route(r["Id"]) for r in rs}
    PR.set_connecting_in_estimates(True)
    on = {r["Id"]: PR.project_route(r["Id"]) for r in rs}
    check("55c: with it on, a new route feeding a route with empty seats counts connecting passengers (%s)" % (
        "%s-%s: %d per month, %s" % (found[0], found[1], found[2]["Connecting"], U.fmt_money(found[2]["ConnectingRevenue"])) if found else "none"),
          found is not None and found[2]["ConnectingRevenue"] > 0)
    check("55c: ... the connecting revenue is added to the profit, and nothing else changes",
          all(abs(on[r]["Profit"] - off[r]["Profit"] - on[r]["ConnectingRevenue"]) < 1e-6
              and abs(on[r]["Flying"] - off[r]["Flying"]) < 1e-9 for r in on))
    check("55c: ... its own share by miles is part of it", all(0 <= on[r]["ConnectingOwnShare"] <= on[r]["ConnectingRevenue"] + 1e-9 for r in on))
    check("55c: ... a connecting passenger takes only seats the route's own passengers leave", all(
        on[r]["Passengers"] <= off[r]["Passengers"] + on[r]["Connecting"] + 1e-6 for r in on))
    PR.set_connecting_in_estimates(False)
    check("55c: switched off again, the projections are as before", all(
        abs(PR.project_route(r)["Profit"] - off[r]["Profit"]) < 1e-9 for r in off))
    PR.set_connecting_in_estimates(True)
    check("55c: the Game page has the switch", 'id="connest"' in W.page_game({}))
    # 83: Routes considered
    W.UI["admin"] = False
    W.UI["player"] = "P2"
    page = W.page_reports({"report": "Considered", "best": "1"})
    best = RP.best_new_routes("P2", top=5)
    check("83: Reports has Routes considered, with Try a route, the best new routes and what the policy weighed",
          'name="try"' in page and 'id="best"' in page and 'id="policy"' in page)
    check("83: the best new routes are pairs the airline does not fly, valued with the full estimate (%d)" % len(best),
          all(x["Aircraft"] >= 1 and x["Type"] for x in best)
          and not any(set(x["Pair"].split("-")) == set(pr) for x in best for r in A.routes_of("P2") for pr in A.route_leg_pairs(r)))
    # build 75k (to-do 414, Richard 17 Nov 2026): Best new routes for one type
    one = RP.best_new_routes("P2", top=5, only_type="DC-3")
    p414 = W.page_reports({"report": "Considered", "best": "1", "type": "DC-3"})
    check("414: Best new routes for one type values every pair with that type alone, and the page says so (%d rows)" % len(one),
          one and all(x["Type"] == "DC-3" and x["QuickType"] == "DC-3" and not x["Others"] for x in one)
          and "for DC-3s only</h2>" in p414 and '<option value="DC-3" selected' in p414 and "DC-3" in RP.study_types("P2"))
    tr = RP.try_route("P2", "ATL-MIA")
    check("83: Try a route says how many passengers connect", tr["Rows"] and "Connecting a month" in tr["Rows"][0])
    # 153: conditions
    check("153: regional = 1 and territory = \"...\" read; a territory's name may be shortened; an unknown one is refused",
          POL.parse_condition('regional = 1 and territory = "Latin America"')[0] == "and"
          and POL.parse_condition("territory != 'europe'")[3] == ("str", "Europe, Africa and Middle East")
          and _raises(lambda: POL.parse_condition('territory = "Mars"')) and _raises(lambda: POL.parse_condition('territory > "Asia"')))
    vals = POL.condition_values("P2")
    check("153: in a Classic game regional is 0 and territory has no value, so territory = ... is false",
          vals["regional"] == 0.0 and vals["territory"] == ""
          and not POL.eval_condition(POL.parse_condition('territory = "North America"'), vals))
    txt = POL.policy_to_text(POL.policy_base("P2"))
    blk = 'if (regional = 1 and territory = "Asia and Pacific") then\n  Spacing act min_aircraft=3\nelse\n  Spacing act min_aircraft=2\nend if\n'
    lines = [x for x in txt.splitlines() if not x.lower().startswith("spacing")]
    res = POL.set_policy_text("P2", "\n".join(lines) + "\n" + blk, {}, strict=True)
    check("153: a policy with an if on regional and territory is accepted (%s)" % str(res)[:80], not str(res).startswith("Rejected"))
    # 156: within the Reserve
    S.players["P2"]["Cash"] = 1.0
    S.players["P2"].pop("PolicyOnce", None)
    # build 72: the airport cap (max_airports) must not stop it before the Reserve does
    _set156 = POL.settings
    POL.settings = lambda q, k: dict(_set156(q, k), MaxAirports=0) if k == "ExpandByRange" else _set156(q, k)
    try:
        n0 = len(POL.decision_log("P2"))
        POLR.expand_by_range("P2")
        new = POL.decision_log("P2")[n0:]
    finally:
        POL.settings = _set156
    check("156: when within_reserve leaves no airport, Expand by range says so in the decision log",
          any(e["Order"] == "ExpandByRange" and "no airport within the Reserve" in e["Reason"] for e in new))
    # to-do 418 (Richard 18 Nov 2026, goal-test rounds 149-150): only usable airports count toward max_airports
    code = next(c for c in D.airport_codes() if not A.rights_held_q("P2", c) and c not in A.held_airports("P1"))
    rid = A.grant_rights("P2", code, 1000.0, list(U.current_date()), [2100, 1, 1])
    usable, held = len(A.effective_airports("P2")), len(A.held_airports("P2"))
    logs = []
    try:
        for lim in (held, usable):
            S.players["P2"].pop("PolicyOnce", None)
            POL.settings = lambda q, k, lim=lim: dict(_set156(q, k), MaxAirports=lim, PerAircraft=0.0) if k == "ExpandByRange" else _set156(q, k)
            n0 = len(POL.decision_log("P2"))
            POLR.expand_pick("P2")
            logs.append(" ".join(e["Reason"] for e in POL.decision_log("P2")[n0:] if e["Order"] == "ExpandByRange"))
    finally:
        POL.settings = _set156
        del S.rights[rid]
    check("418: an airport bought and still waiting does not count toward max_airports (%d usable, %d held)" % (usable, held),
          held > usable and "the most allowed" not in logs[0] and "%d usable airports, the most allowed" % usable in logs[1]
          and "%d more bought and still waiting do not count" % (held - usable) in logs[1])
    # 157: hold_tax
    check("157: hold_tax is on by default (Computer preset and new policies)", POL.settings("P2", "Reserve")["HoldTax"] is True
          and POL.settings("P1", "Reserve")["HoldTax"] is True)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    TX.set_on(True)
    W.UI["admin"] = False
    W.UI["player"] = "P1"
    W.UI.pop("hold_tax_pending", None)
    POL.set_policy_text("P1", POL.preset_text("Simple"), {}, strict=True)
    acc = TX.accrued
    TX.accrued = lambda q: 1000.0
    try:
        held_on = POLR.tax_held("P1")
        text = POL.policy_to_text(POL.policy_base("P1")).replace("hold_tax=on", "hold_tax=off")
        r1 = W.perform({"do": "policy_text", "text": text})
        check("157: turning hold_tax off is not saved at once: it waits for a confirmation, with the reason (%s)" % r1,
              r1.startswith("Not saved yet") and POL.settings("P1", "Reserve")["HoldTax"] is True
              and "Turn the tax hold-back off?" in W.page_policy({}))
        r2 = W.perform({"do": "policy_hold_tax", "answer": "off"})
        check("157: ... confirmed, it is saved, and the tax building up is no longer kept back (%s)" % r2[:60],
              POL.settings("P1", "Reserve")["HoldTax"] is False and POLR.tax_held("P1") == held_on - 1000.0)
        r3 = W.perform({"do": "policy_text", "text": text.replace("hold_tax=off", "hold_tax=on")})
        check("157: turning it back on needs no confirmation", POL.settings("P1", "Reserve")["HoldTax"] is True)
        W.perform({"do": "policy_text", "text": text})
        r4 = W.perform({"do": "policy_hold_tax", "answer": "on"})
        check("157: answering Keep it on saves nothing", POL.settings("P1", "Reserve")["HoldTax"] is True and "Nothing saved" in r4)
    finally:
        TX.accrued = acc
    # 159: every hand action in the decision log
    n0 = len(POL.decision_log("P1"))
    t = W.perform({"do": "buy_aircraft", "type": "DC-3", "f": "0", "e": "100", "c": "0"})
    by = [e for e in POL.decision_log("P1")[n0:] if e["Order"] == "By hand"]
    check("159: a hand action on a human airline goes into its decision log as By hand (%s)" % t, by and by[0]["Subject"] == "buy aircraft")
    # 160: automatic saves
    d = tempfile.mkdtemp()
    try:
        for ym in ((1946, 2), (1946, 3), (1946, 4)):
            S.clock["Date"] = [ym[0], ym[1], 1]
            SL.autosave(d)
        SL.save_game("Mine", d)
        games = SL.saved_games(d)
        check("160: automatic saves keep only the latest two, and a save with the player's own name stays (%s)" % games,
              games == ["Auto_1946_03", "Auto_1946_04", "Mine"])
        check("160: a name starting with Auto_ is kept for the automatic saves", SL.save_game("Auto_mine", d).startswith("Rejected"))
        # road-trip test (Richard 19 Nov 2026): a new game's monthly saves (earlier dates) outlast the last game's
        S.clock["Date"] = [1947, 6, 1]
        SL.autosave(d)
        for part in [g for g in SL.saved_games(d) if g.startswith("Auto_")]:
            for st in SL.STATE_PARTS:
                os.utime(SL.save_file_name(d, part, st), (1e9, 1e9))
        for ym in ((1946, 2), (1946, 3)):
            S.clock["Date"] = [ym[0], ym[1], 1]
            SL.autosave(d)
        games = SL.saved_games(d)
        check("road trip: the latest two automatic saves by when they were made, not by the game's date (%s)" % games,
              games == ["Auto_1946_02", "Auto_1946_03", "Mine"])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    check("160: the Game page has the switch, on by default", 'name="do" value="autosave"' in W.page_game({})
          or 'value="autosave"' in W.page_game({}))
    # 154, 155, 158: files
    for f in ("Start AirlineSim (Windows).bat", "Start AirlineSim (Mac).command", "startAirlineSim.sh", "docs/INSTALL.md",
              "tools/sensitivity.py", "docs/AI_COMPANION.md", "docs/AI_COMPANION_CORE.md"):
        check("155/154/158: %s is there" % f, os.path.isfile(os.path.join(root, f)))
    # The zip marks the Linux and Mac starters as programs, but some ways of unpacking a zip drop the mark (a Windows
    # folder seen from WSL, a network folder, Python's own unzip). The game does not need it (sh startAirlineSim.sh), so
    # an unmarked starter in the folder is a note, not a failure; the mark itself is checked where the git record is.
    starters = ("startAirlineSim.sh", "Start AirlineSim (Mac).command")
    unmarked = [f for f in starters if not os.access(os.path.join(root, f), os.X_OK)]
    if unmarked:
        print("  note 155: in this folder %s %s not marked as %s (the tool that unpacked the zip dropped the mark). "
              "Nothing is wrong with the game: sh startAirlineSim.sh starts it, or chmod +x %s marks %s again."
              % (" and ".join(unmarked), "is" if len(unmarked) == 1 else "are", "a program" if len(unmarked) == 1 else "programs",
                 " ".join("'%s'" % f for f in unmarked), "it" if len(unmarked) == 1 else "them"))
    try:
        rec = subprocess.run(["git", "-C", root, "ls-files", "-s"] + list(starters), capture_output=True, text=True,
                             timeout=20).stdout.split("\n")
        rec = [x for x in rec if x.strip()]
    except (OSError, subprocess.SubprocessError):
        rec = []
    if len(rec) == len(starters):
        check("155: the Linux and Mac starters are marked as programs in the zip", all(x.startswith("100755") for x in rec))
    elif not unmarked:
        check("155: the Linux and Mac starters can be run", True)
    with open(os.path.join(root, "Start AirlineSim (Windows).bat"), "rb") as fh:
        check("155: the Windows starter has Windows line ends", b"\r\n" in fh.read())
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "companion.py"), "--check"], capture_output=True, text=True)
    check("158: docs/AI_COMPANION.md is up to date (tools/companion.py --check)", r.returncode == 0)
    if not quick:
        r = subprocess.run([sys.executable, os.path.join(root, "tools", "sensitivity.py"), "--seeds", "2", "--months", "2",
                            "--processes", "2", "--b", "no hold: policy Reserve hold_tax=off"], capture_output=True, text=True, timeout=900)
        check("154: tools/sensitivity.py plays paired games and reports health counts",
              r.returncode == 0 and "months with no rights bought" in r.stdout and "difference B - A" in r.stdout)


def _raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def build55_checks():
    """build 55: to-dos 56 (aircraft catalogue), 142 (Map options kept), 143 (dips below zero, tax building up in the
    reserve), 144 (bounced tax penalty), 145 (no page jump), 146 (the too-long leg named), 147 (shared ports ringed),
    150 (Regional starts and ports) and 152 (acting as a computer airline)"""
    print("Build 55")
    from airlinesim import web as W, taxes as TX, regional as RG, policyrights as POLR, claude_export as CE
    # 56: the catalogue
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    check("56: a game made as before offers the classic twelve types (build 58a: and the DC-9-10); the catalogue has %d" % len(D.catalogue()),
          D.aircraft_type_names() == list(D.DEFAULT_TYPES) and len(D.catalogue()) == 28)
    new = [t for t in D.catalogue() if t not in D.CLASSIC_TYPES]
    check("56: every new type has every field, a role and a useful life (props 20 years, jets 25)",
          all(set(D.catalogue()[t]) == set(D.catalogue()["DC-3"]) for t in new)
          and all(D.catalogue()[t]["UsefulLife"] == (25 if t.startswith(("B7", "DC-9")) else 20) for t in new))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}], aircraft=["B377", "B737-200"])
    check("56: a game offers the types chosen and the starting ones (DC-3, and DC-4 for the Regional territories)",
          D.aircraft_type_names() == ["DC-3", "DC-4", "B377", "B737-200"] and S.config["Aircraft"]["Offered"] == ["B377", "B737-200"])
    check("56: ... a type not offered cannot be ordered", str(A.buy_aircraft("P1", "DC-6")).startswith("Rejected"))
    d = tempfile.mkdtemp()
    try:
        SL.save_game("B55", d)
        G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
        SL.load_game("B55", d)
        check("56: a saved game keeps its own types", D.aircraft_type_names() == ["DC-3", "DC-4", "B377", "B737-200"])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    W.UI["aircraft_offered"] = None
    page = W.page_game({})
    check("56: the Game page offers a box for each type, with Classic twelve and All buttons; the starting types are fixed",
          all('name="ac_%s"' % t in page for t in D.catalogue()) and "Classic twelve" in page and "All 28" in page and "Standard (twelve + DC-9-10)" in page
          and 'name="ac_DC-3" value="1" checked disabled' in page)
    # 152: acting as a computer
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    W.UI["admin"] = False
    W.UI["player"] = "P2"
    check("152: a computer airline can be chosen under Acting as, marked (computer)",
          W.ensure_player() == "P2" and '(computer)</option>' in W.page_game({}))
    W.do_action({"do": "act_as", "p": "P2"})
    n0 = S.players["P2"].get("Interventions", 0)
    txt = W.perform({"do": "buy_aircraft", "type": "DC-3", "f": "0", "e": "100", "c": "0"})
    iv = [x for x in S.players["P2"].get("DecisionLog", []) if x["Order"] == "Intervention"]
    check("152: a hand action as a computer airline is done, told in its messages and kept in its decision log as an "
          "intervention (%s)" % txt, not W.error_q(txt) and S.players["P2"].get("Interventions", 0) == n0 + 1 and iv
          and any("Intervention by hand" in m["Text"] for m in S.messages if m["Player"] == "P2"))
    check("152: ... and the Export to Claude lists it", "Interventions by hand" in CE.summary_text("", "P2"))
    check("152: the log says who pressed: acting as Comp (computer)", any("(acting as Comp (computer))" in x for x in U.recent_log))
    W.do_action({"do": "act_as", "p": "ADMIN"})
    W.perform({"do": "admin_view", "p": "P2"})
    check("152: the Game Admin's buttons are logged as Game Admin viewing, not acting as Player 1",
          any("admin_view (Game Admin viewing" in x for x in U.recent_log) and not any("admin_view (acting as" in x for x in U.recent_log))
    W.UI["admin"] = False
    W.do_action({"do": "act_as", "p": "P1"})
    # 143a: a dip below zero, even within a day
    p = "P1"
    S.players[p]["Cash"] = 1000.0
    U.adjust_cash(p, -5000.0, "IncomeTax", "Income tax for the quarter")
    U.adjust_cash(p, 9000.0, "Refund", "made up the same day")
    dl = S.players[p].get("Dips") or []
    check("143: cash going below zero is recorded with the payment that did it, even when it comes back the same day",
          dl and dl[-1]["Cause"].startswith("income tax") and dl[-1]["Cash"] == -4000.0
          and any(m["Text"].startswith("Cash went below zero") for m in S.messages if m["Player"] == p))
    page = W.page_game({})
    check("143/196: ... the Game page shows a line for it, marked \u2714 (recovered: no penalty) since build 62, not by colour alone",
          'class="dipnote">&#10004; Me: cash went below zero on' in page and "recovered: no penalty" in page)
    # 143b: the reserve keeps back the tax building up this month
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    TX.set_on(True)
    G.advance_days(31 + 28 + 20)
    acc = TX.accrued("P2")
    pl = S.players["P2"]
    check("143: the tax building up during the month is counted (%s on %s) and kept back from what the policy may spend" % (
          U.fmt_money(acc), U.date_string(U.current_date())), acc > 0 and abs(
              pl["Cash"] - A.committed_cash("P2") - TX.owed("P2") - acc - POLR.free_cash("P2")) < 0.01)
    # 144: a bounced tax payment
    t = S.players["P1"].setdefault("Tax", {})
    t["Owed"] = 100000.0
    S.players["P1"]["Cash"] = 50000.0
    S.clock["Date"] = [S.clock["Date"][0], 4, 15]     # build 62 (to-do 194): paid on the 15th
    TX.quarter_payment()
    pens = [x for x in S.ledger if x["Player"] == "P1" and x["Category"] == "TaxPenalty"]
    check("144: a tax payment the cash does not cover costs 2% of the payment", pens and abs(pens[-1]["Amount"] + 2000.0) < 0.01)
    t["Owed"] = 1000.0
    S.players["P1"]["Cash"] = 10.0
    n = len(pens)
    TX.quarter_payment()
    check("144: ... none under $1,250", len([x for x in S.ledger if x["Player"] == "P1" and x["Category"] == "TaxPenalty"]) == n)
    TX.set_on(False)
    # 146: the too-long leg is named
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])
    note = RP.too_long_note([("NYC", "GOH"), ("GOH", "LON"), ("LON", "NYC")], 1946, ["NYC", "GOH", "LON"])
    check("146: a leg too long for every type is named with its miles, with the fix (%s)" % note,
          "LON-NYC (3,4" in note and "NYC-GOH-LON-GOH" in note and "2,900 miles" not in note)
    tr = RP.try_route("P1", "NYC-GOH-LON")
    check("146: ... Try a route says it", any("LON-NYC (3,461 miles)" in x for x in tr["Problems"] + tr["Notes"])
          and tr.get("LongestLeg") == "LON-NYC")
    # 145, 142
    html = W.page_map({})
    check("145: a clock button or a Map change keeps the place on the page (asKeepScroll)", "asKeepScroll" in W.page_game({}))
    check("142: a Map option is kept as soon as it changes (/keepquery)", "/keepquery" in html)
    # 147, 150: Regional
    NA, LA, EU, AS = RG.territories()
    G.new_game(home_base="ATL", players=[{"Name": "N", "Type": "Computer", "Territory": NA}, {"Name": "L", "Type": "Computer", "Territory": LA},
                                         {"Name": "E", "Type": "Computer", "Territory": EU}, {"Name": "A", "Type": "Computer", "Territory": AS}],
               game_type="Regional")
    types = {S.players[x].get("Territory"): [a["Type"] for a in A.aircraft_of(x)] for x in U.player_ids()}
    check("150: Latin America and Asia and Pacific start with a DC-4, the others with a DC-3",
          types == {NA: ["DC-3"], LA: ["DC-4"], EU: ["DC-3"], AS: ["DC-4"]})
    check("150: the Asia and Pacific hub is SYD; MSY and LAX are shared ports; BNE and AKL exist",
          RG.hub(AS) == "SYD" and RG.shared_q("MSY") and RG.shared_q("LAX") and D.airport_exists_q("BNE") and D.airport_exists_q("AKL"))
    html = W.page_map({})
    check("147: the Map rings the shared ports and its legend says so", "shared port (any airline)" in html)
    check("147: the airport lists mark a shared port", "\u21c4 shared" in W.page_airports({}) or "⇄ shared" in W.page_airports({}))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}])


def build61_checks():
    """build 61 (Richard, 6 Nov 2026): the fleet check: warning, diagnosis zip, one sale a month of the weakest aircraft"""
    import zipfile
    from airlinesim import policyfleet as POLF, policy as POL
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 5e6
    n0 = len(A.aircraft_of("P1"))          # the starting fleet (build 58, to-do 172)
    L = S.config["MaxFleetSize"] = n0 + 2
    try:
        today = list(U.current_date())
        a1 = A.create_aircraft("P1", "DC-3", [10, 80, 10], today, "ATL")
        a2 = A.create_aircraft("P1", "DC-3", [10, 80, 10], today, "ATL")
        G.advance_days(1)
        check("61: an airline at the fleet limit is not checked", not FC.state("P1") and not os.listdir(FC.ZIP_DIR))
        # a trade-in delivered: three aircraft for a moment, the old one sold the same day, before the check
        tag = "Hand|" + a1
        POLF._replacing("P1").append({"Old": a1, "Type": "DC-3", "Route": "", "Day": U.current_day(), "Tag": tag, "Hand": True})
        a3 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL", tag)
        G.advance_days(1)
        check("61: a normal replacement does not fire the check (the old one is sold before the end of the day)",
              a1 not in S.aircraft and len(A.aircraft_of("P1")) == L and not FC.state("P1") and not os.listdir(FC.ZIP_DIR))
        # build 61a: a replacement's old aircraft sold while in the air (its sale held until it lands) is not counted
        a4 = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL")
        S.aircraft[a4]["Pending"].append({"Player": "P1", "Action": "SellAircraft", "Args": {"Aircraft": a4}})
        G.advance_days(1)
        check("61a: an aircraft sold while in the air (sale held until it lands) does not count: no warning, no zip",
              not FC.state("P1") and not os.listdir(FC.ZIP_DIR) and FC.owned("P1") == L)
        if a4 in S.aircraft:
            del S.aircraft[a4]
        # two aircraft too many
        A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL")
        A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL")
        rk = FC.ranking("P1")
        G.advance_days(1)
        st = FC.state("P1")
        zips = os.listdir(FC.ZIP_DIR)
        check("61: over the limit: warned at the end of the day, the clock not stopped",
              st and st["High"] == L + 2 and any("owns %d aircraft, more than the fleet limit of %d" % (L + 2, L) in m["Text"] for m in S.messages[-6:]))
        names = zipfile.ZipFile(os.path.join(FC.ZIP_DIR, zips[0])).namelist() if zips else []
        rep = zipfile.ZipFile(os.path.join(FC.ZIP_DIR, zips[0])).read("fleet_report.txt").decode() if zips else ""
        check("61: ... a diagnosis zip for Claude: the game saved that day, the fleet report, the pending lists, decision log, "
              "messages (%s)" % (zips[:1],),
              len(zips) == 1 and zips[0].startswith("FleetCheck_") and zips[0].endswith("_P1.zip")
              and {"README.txt", "fleet_report.txt", "pending_lists.json", "decision_log.json", "messages.json"} <= set(names)
              and any(n.startswith("save/") and n.endswith("_clock.json") for n in names)
              and "%d aircraft owned, fleet limit %d, 2 over" % (L + 2, L) in rep and a3 in rep)
        sold = [q["Args"]["Aircraft"] for q in A.queued_actions("P1", "SellAircraft")]
        dl = [e for e in POL.decision_log("P1") if e["Order"] == "Fleet check"]
        check("61: ... and the weakest aircraft is sold, one this month, with a message and a decision-log entry",
              len(dl) == 1 and dl[0]["Subject"] == rk[0][0]["Id"] and st["Sold"] == 1
              and (sold == [rk[0][0]["Id"]] or rk[0][0]["Id"] not in S.aircraft))
        W = _web
        check("61: a red line on the Game page and at the top of the airline's pages",
              "Fleet check: Me owns" in W.page_game({}) and "Fleet check: Me owns" in W.page_fleet({}))
        G.advance_days(3)
        check("61: one sale a month: the next waits for next month, and no new warning or zip below the high",
              len(A.aircraft_of("P1")) == L + 1 and FC.state("P1")["Sold"] == 1 and len(os.listdir(FC.ZIP_DIR)) == 1)
        G.advance_to_next_month()
        G.advance_days(3)           # sold at the end of the first period (with the weekly split) or day of the month
        G.advance_days(1)
        check("61: next month the next weakest is sold, and once at the limit the check says so and the red line goes",
              len(A.aircraft_of("P1")) == L and not FC.state("P1")
              and any("back at the fleet limit of %d aircraft (2 sold by the fleet check)" % L in m["Text"] for m in S.messages[-30:])
              and "Fleet check: Me owns" not in W.page_game({}))
        S.config["MaxFleetSize"] = 0
        A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL")
        G.advance_days(1)
        check("61: no fleet limit (MaxFleetSize 0, a Regional game): never checked", not FC.state("P1"))
    finally:
        S.config["MaxFleetSize"] = 100
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    t0 = _web.page_reports({})
    G.advance_to_next_month()
    t1, mp = _web.page_reports({}), _web.page_map({})
    check("61 (Richard, 7 Nov): Reports and Map show the wall-clock time the last month took to play, logged too",
          "shown from the next 1st" in t0 and "Jan 1946 took " in t1 and "of wall-clock time to play" in mp
          and SIM.LAST_MONTH.get("Whole") is True
          and any("month Jan 1946 took" in x for x in U.recent_log))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 5e6
    mine = sorted(a["Id"] for a in A.aircraft_of("P1"))
    r1, r2 = A.buy_aircraft("P1", "DC-3", trade_in=mine[0]), A.buy_aircraft("P1", "DC-3")
    G.advance_days(1)
    fp = _web.page_fleet({})
    check("61 (Richard, 7 Nov): the On order list says which aircraft each order replaces, and the fleet once all are delivered",
          r1.startswith("Queued") and r2.startswith("Queued") and "Replaces" in fp and "%s DC-3 (sold when the new one arrives)" % mine[0] in fp
          and "nothing: adds to the fleet" in fp and "the fleet will be %d (limit 100)" % (len(mine) + 1) in fp)
    check("61: the weekly split checks at the end of each period, before the month's deliveries",
          "FC.check_day()" in open(os.path.join(os.path.dirname(SIM.__file__), "simulation.py"), encoding="utf-8").read().split("def finish_period")[1].split("month_start")[0])


def build66_checks():
    """build 66 (Richard's go 9 Nov 01:40Z): to-do 213 (Profit guard takes one aircraft off first; Expand by range
    rank=coverage does not wait for airports out of every reach) and 214 (Market research by Make default split)"""
    print("Build 66")
    from airlinesim import policy as POL, policyrights as PRR, market as MK, fleet as FL
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    POL.start_with_preset("P1", "Coverage")
    S.players["P1"]["Cash"] = 2000000
    for _ in range(2):
        G.advance_to_next_month()
    p = "P1"
    flown = [r for r in A.routes_of(p) if r["Type"] == "Periodic" and any(a["Route"] == r["Id"] for a in A.aircraft_of(p))]
    check("213: (test set-up) the test game has a route flown by the policy", bool(flown))
    if not flown:
        return
    rid = flown[0]["Id"]
    on = [a for a in A.aircraft_of(p) if a["Route"] == rid]
    if len(on) < 2:
        a0 = on[0]
        aid = FL.create_aircraft(p, a0["Type"], S.players[p]["DefaultSplit"], U.current_date(), a0["Location"])
        aid = aid if isinstance(aid, str) else aid["Id"]
        FL.do_assign_route(p, aid, rid, float(U.current_day()))
        S.aircraft[aid]["RouteSince"] = U.current_day() + 1
    on = [a for a in A.aircraft_of(p) if a["Route"] == rid]
    last = max(on, key=lambda a: (a.get("RouteSince", 0), a["Id"]))["Id"]
    mi = U.current_month_index()
    S.history[:] = [h for h in S.history if h["Player"] != p] + [{"Month": m, "Player": p, "Profit": -10000.0} for m in range(mi - 12, mi)]
    old = RP.route_summary_report
    try:
        RP.route_summary_report = lambda q, period="LastMonth": [{"Route": rid, "Profit with connecting": -5000.0}]
        for r in A.routes_of(p):
            r["Created"] = [1940, 1, 1]
        def unassigned():
            out = []
            for q in list(A.queued_actions(p, "UnassignRoute")):
                out.append(q["Args"]["Aircraft"])
                FL.execute_aircraft_action(q, float(U.current_day()))
                A.cancel_queued_action(q["Id"])
            return out
        POL.profit_guard(p)
        dl = [e for e in POL.decision_log(p) if e["Order"] == "ProfitGuard"]
        r_off, why = POL.kept_off(p, last)
        gone = unassigned()
        check("213: Profit guard takes one aircraft off a losing route flown by %d, the one that joined it last (%s), and keeps "
              "the route" % (len(on), dl[-1]["Action"] if dl else "-"),
              bool(dl) and dl[-1]["Action"].startswith("take %s off route %s" % (last, rid)) and gone == [last]
              and A.route_owned_q(p, rid) and len([a for a in A.aircraft_of(p) if a["Route"] == rid]) == len(on) - 1)
        check("213: ... and keeps that aircraft off the route for six months (%s)" % why,
              r_off == rid and "Profit guard took it off" in why and "182 days" in why)
        for _ in range(len(on)):
            if len([a for a in A.aircraft_of(p) if a["Route"] == rid]) <= 1:
                break
            POL.profit_guard(p)
            unassigned()
        POL.profit_guard(p)
        dl = [e for e in POL.decision_log(p) if e["Order"] == "ProfitGuard"]
        unassigned()
        check("213: a losing route flown by one aircraft is dropped as before", dl[-1]["Action"].startswith("drop route %s" % rid)
              and not [a for a in A.aircraft_of(p) if a["Route"] == rid])
    finally:
        RP.route_summary_report = old
    # 213 (b): a held airport no type owned, ordered or affordable can reach does not hold Expand by range back
    own = A.held_airports(p)
    far = [c for c in D.airport_codes() if c not in own and min(U.distance(c, o) for o in own) > 5000]
    S.players[p]["Cash"] = 0.0
    rng = max(D.aircraft_type(t)["Range"] for t in PRR.affordable_types(p, PRR.spendable(p)))
    for c in far[:3]:
        S.players[p].setdefault("Airports", {})
    check("213: (test set-up) three airports more than 5,000 miles from every airport held, beyond the %d-mile reach" % rng,
          len(far) >= 3 and rng < 5000)
    eff_old, own_old, served_old = A.effective_airports, A.held_airports, None
    from airlinesim import coverage as CV
    served_old = CV.served_airports
    try:
        A.held_airports = lambda q: list(own) + far[:3]
        A.effective_airports = lambda q: list(own) + far[:3]
        CV.served_airports = lambda q: set(own)
        PRR.expand_pick(p)
        dl = [e for e in POL.decision_log(p) if e["Order"] == "ExpandByRange"]
        check("213: Expand by range rank=coverage does not wait for 3 held airports out of every reach",
              not any("rank=coverage waits" in str(e.get("Reason")) and "3 airports" in str(e.get("Reason")) for e in dl[-3:]))
        CV.served_airports = lambda q: set(own) - set(own[:3])
        S.players[p].pop("PolicyOnce", None)
        PRR.expand_pick(p)
        dl = [e for e in POL.decision_log(p) if e["Order"] == "ExpandByRange"]
        check("213: ... but still waits while 3 airports in reach wait, and names the ones out of reach (%s)" % (
              str(dl[-1].get("Reason"))[:90] if dl else "-"),
              bool(dl) and "rank=coverage waits: 3 airports" in dl[-1]["Reason"] and "out of reach" in dl[-1]["Reason"]
              and all(c in dl[-1]["Reason"] for c in far[:3]))
    finally:
        A.held_airports, A.effective_airports, CV.served_airports = own_old, eff_old, served_old
    # 214
    html = _web.page_fleet({})
    i = html.find('value="default_split"')
    check("214: the Order an aircraft panel has a Market research link and Explanation box by Make default split",
          i > 0 and '<a href="/routes#study"' in html[i:i + 400] and 'data-x="xlayouts"' in html[i:i + 900]
          and "first / economy / cargo" in html)
    G.load_game("SharedTest", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_save"))
    MK.study("P2", "ATL-NYC", "quick")
    U_p = S.players  # noqa
    html = _web.market_research_link("P2")
    check("214: with a study bought, the box shows its cabin layouts", "From your latest study (ATL-NYC" in html
          and "Best layout (first / economy / cargo)" in html)


def build67_checks():
    """build 67 (Richard's go 9 Nov): to-do 217 (the Started state: the game starts with the first progress button; until
    then the aircraft types and the Players table set it up again, asking first when that undoes purchases; the start
    save Auto_Start_YYYY_MM_DD_HHMMSS) and 215 (the Find box, key /, and the Site map); 67.1 the export with a stranded
    airline"""
    print("Build 67")
    W = _web
    from airlinesim import saveload as SL, findx as FX, claude_export as CE
    # 217: Started
    G.new_game(home_base="ATL")
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    check("217: a new game is not started (Started false) and the Game page and top bar say so",
          S.clock.get("Started") is False and not SIM.started_q() and W.game_not_begun_q()
          and "not started (it starts when you press Next day" in W.page_game({}))
    del S.clock["Started"]
    old_rule = SIM.started_q()
    S.clock["Started"] = False
    check("217: a save from before build 67 (no Started) on its first day with nothing done counts as not started", not old_rule)
    # the aircraft types before the start: only his ticks change them
    page = W.page_game({})
    check("217: before the start the Game page has the types form, ticked as the game has them",
          'id="gtform"' in page and "not started yet" in page)
    have = list(S.data["AircraftTypes"])
    must = set(D.required_types(S.config))
    drop = [t for t in have if t not in must][0]
    form = {"do": "setup_types"}
    form.update({"ac_" + t: "1" for t in have if t != drop})
    said = W.do_action(form)
    check("217: unticking %s sets the unstarted game up again without it (%s)" % (drop, said[:100]),
          "Set up again for the game" in said and drop not in S.data["AircraftTypes"] and not SIM.started_q()
          and drop not in W.UI["aircraft_offered"])
    form["ac_" + drop] = "1"
    W.do_action(form)
    check("217: ticking it again puts it back, and the required types stay", drop in S.data["AircraftTypes"]
          and must <= set(S.data["AircraftTypes"]))
    # a purchase today: ask first
    S.queue.append({"Id": "Q9001", "Player": "P1", "Action": "BuyAircraft", "Args": {}})
    form.pop("ac_" + drop)
    said = W.do_action(form)
    box = W.setup_pending_html()
    check("217: with a purchase queued today the game is not set up again; the Game page asks (%s)" % said[-120:],
          "not set up again yet" in said and drop in S.data["AircraftTypes"] and W.UI.get("setup_pending")
          and "Set up again and undo your 1 purchase" in box and "Keep the game as it is" in box)
    said = W.do_action({"do": "setup_keep"})
    check("217: Keep the game as it is keeps the purchase", not W.UI.get("setup_pending") and len(S.queue) == 1)
    W.do_action(form)
    said = W.do_action({"do": "setup_again"})
    check("217: Set up again and undo sets it up with the ticks and the purchase is gone (%s)" % said[:90],
          "Set up again for the game" in said and drop not in S.data["AircraftTypes"] and not S.queue
          and not W.UI.get("setup_pending"))
    form["ac_" + drop] = "1"
    W.do_action(form)
    # the start and its save
    tmp = tempfile.mkdtemp()
    old_dir, old_auto = SL.saves_directory, SIM.AUTOSAVE
    try:
        SL.saves_directory = lambda d=None: tmp if d is None else d
        SIM.AUTOSAVE = True
        for i in range(6):          # six older start saves: the latest five are kept
            with open(os.path.join(tmp, "Auto_Start_2020_01_01_00000%d_clock.json" % i), "w") as f:
                f.write("{}")
        G.advance_days(1)
        names = SL.saved_games(tmp)
        starts = [n for n in names if n.startswith("Auto_Start_")]
        mine = [n for n in starts if not n.startswith("Auto_Start_2020")]
        with open(os.path.join(tmp, mine[0] + "_clock.json") if mine else os.devnull) as f:
            saved = json.loads(f.read() or "{}")
        check("217: the first Next day starts the game and first saves it as %s, not started when loaded, the latest five "
              "start saves kept (%d)" % (mine[0] if mine else "-", len(starts)),
              SIM.started_q() and len(mine) == 1 and re.fullmatch(r"Auto_Start_\d{4}_\d{2}_\d{2}_\d{6}", mine[0])
              and saved.get("Started") is False and len(starts) == 5)
        G.advance_days(1)
        check("217: no second start save on the next day", len([n for n in SL.saved_games(tmp) if n.startswith("Auto_Start_")
                                                               and not n.startswith("Auto_Start_2020")]) == 1)
    finally:
        SL.saves_directory, SIM.AUTOSAVE = old_dir, old_auto
        shutil.rmtree(tmp, ignore_errors=True)
    page = W.page_game({})
    said = W.do_action(form)
    check("217: once started, the types are listed ticked and greyed, the ticks form is gone and setup_types is refused",
          'id="gtform"' not in page and "This game offers:" in page and "started 01 Jan 1946" in page
          and said.startswith("Rejected"))
    # 215: Find and the Site map
    keep_ui = copy.deepcopy(W.UI)
    FX._CACHE.update(key=None, items=None)
    items = W.find_index()
    by = {(it["Kind"], it["Text"]): it for it in items}
    check("215: the Find list has %d entries drawn from the pages, the UI choices left as they were" % len(items),
          len(items) > 150 and W.UI == keep_ui)
    mds = by.get(("button", "Make default split"))
    check("215: it has the Make default split button on the Fleet page, opened at that button",
          bool(mds) and mds["Page"] == "Fleet" and mds["Url"] == "/fleet#find=Make%20default%20split")
    pg = by.get(("policy order", "Profit guard"))
    check("215: ... the policy orders with what they do (Profit guard: %s)" % (pg["Desc"][:60] if pg else "-"),
          bool(pg) and pg["Url"].startswith("/policy#find=") and "profit" in pg["Desc"].lower())
    check("215: ... the reports, the settings, the top bar and the pages",
          any(k == "report" for k, _ in by) and ("setting", "DefaultSplit") in by and ("top bar", "Next day") in by
          and ("page", "Site map") in by and all(("page", n + " page") in by for _, n in FX.PAGES))
    check("215: ... the sections of the pages (headings and Explanation boxes)",
          sum(1 for k, _ in by if k == "section") > 30 and any(k == "explanation" for k, _ in by))
    sm = W.page_sitemap({})
    check("215: the Site map lists every page with its sections and buttons",
          all('id="sm_%s"' % n.lower() in sm for _, n in FX.PAGES) and "Make default split" in sm and "Policy orders:" in sm
          and "Site map" in W.page_game({}))
    js = W.JS
    check("215: key / opens the Find box on every page and J jumps to the main box (it was / until build 66)",
          'id="findbox"' in W.page_fleet({}) and "fb.focus()" in js and "k === 'j'" in js and "['J', 'jump to the main box" in js)
    # 67.1 (Richard 9 Nov): the export of a game with a stranded airline failed (civil_from_days)
    S.players["P1"]["StrandedSince"] = U.current_day()
    S.players["P1"]["StrandedWhy"] = "no route it can fly"
    try:
        txt = CE.summary_text("why", "P1")
        ok = "Stranded since" in txt
    except Exception as e:
        ok, txt = False, repr(e)
    check("67.1: Export to Claude works with a stranded airline", ok)
    # 218 (build 67a): a policy chosen before the first clock button takes the question away
    W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
    hum = [q for q in U.player_ids() if U.human_q(q)]
    off = W.policy_off_airlines()
    W.START_ASK["f"] = {"days": "1"}
    box = W.start_ask_html("/game")
    from airlinesim import policy as POL
    POL.start_with_preset(hum[0], "Autopilot")
    check("218: a human airline on policy Off in a game not started is asked about (%s), and no more once it has a policy"
          % ", ".join(off), off == hum and "No policy chosen" in box and not W.policy_off_airlines()
          and W.start_ask_html("/game") == "" and W.START_ASK["f"] is None)
    S.players["P1"].pop("StrandedSince", None)
    S.players["P1"].pop("StrandedWhy", None)


def build65b_checks():
    """build 65b (Richard's go 9 Nov 01:17Z): to-do 212, cabin layouts on the busiest route in every market study"""
    print("Build 65b")
    from airlinesim import market as MK
    G.load_game("SharedTest", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_save"))
    p = "P2"
    rid, units = MK.busiest_route(p)
    rows = RP.stat_rows("LastMonth", lambda k: k["Player"] == p)
    by = {}
    for pk, v in rows:
        by[pk["Route"]] = by.get(pk["Route"], 0.0) + 2 * v[4] + v[5] + v[6]
    check("212: the busiest route is the one that carried most units last month (first class 2, economy and cargo 1)",
          rid is not None and abs(units - max(v for k, v in by.items() if any(a["Route"] == k for a in A.aircraft_of(p)))) < 1e-6)
    same = PR.project_route(rid) == PR.project_route(rid, split=None)
    c0 = S.players[p]["Cash"]
    t0 = time.time()
    rec = MK.study(p, "ATL-NYC", "quick")
    secs = time.time() - t0
    L = rec["Layouts"]
    on = {a["Type"] for a in A.aircraft_of(p) if a["Route"] == rid}
    check("212: a quick study lists, for each type flown or on sale within six months that can fly the route, the best layout "
          "of first class and cargo 0-50%% (%d types, %.1f s)" % (len(L["Rows"]), secs),
          L["Route"] == rid and L["Rows"] and all(0 <= x["Best"][0] <= 50 and 0 <= x["Best"][2] <= 50 and sum(x["Best"]) == 100
                                                  for x in L["Rows"]) and on <= {x["Type"] for x in L["Rows"]}
          and all(x["Type"] in MK.layout_types(p) for x in L["Rows"] + [{"Type": t} for t in L["CannotFly"]]))
    check("212: the best layout earns at least as much as the airline's own, and the study costs only its price (the "
          "projection without a layout is unchanged)",
          all(x["Profit"] >= x["NowProfit"] - 1 and x["Gain"] == x["Profit"] - x["NowProfit"] for x in L["Rows"])
          and abs(S.players[p]["Cash"] - (c0 - MK.cost("quick"))) < 0.01 and same)
    html = _web.market_study_html(p, {})
    check("212: the Routes page shows the layouts under the study", "Cabin layouts on your busiest route" in html
          and "Best layout (first / economy / cargo)" in html)


def build65a_checks():
    """build 65a (Richard's yes 9 Nov 00:56Z): to-do 211, round years on the Net worth history chart"""
    print("Build 65a")
    W = _web
    check("211: a 1946-2001 chart labels 1950, 1955, ... 2000 (every 5 years), a 1946-1949 chart every year",
          W.year_ticks(1946, 2001) == list(range(1950, 2001, 5)) and W.year_ticks(1946, 1949.5) == [1946, 1947, 1948, 1949]
          and W.year_ticks(1946, 1958) == list(range(1946, 1959, 2)) and len(W.year_ticks(1946, 2046)) <= 12)
    G.new_game(seed=1001)
    old = RP.history_report
    RP.history_report = lambda x: [{"Date": [y, 1, 1], "NetWorth": 1e6 * (y - 1945)} for y in range(1946, 2002)]
    try:
        svg = W.history_chart()
    finally:
        RP.history_report = old
    years = [int(t) for t in re.findall(r'text-anchor="middle" fill="currentColor">(\d{4})</text>', svg)]
    check("211: the Net worth history of a 55-year game shows 11 year labels (%s), each with a tick" % (years[:3],),
          years == list(range(1950, 2001, 5)) and svg.count('y2="%d" stroke' % (360 - 30 + 4)) == 11)


def build64_checks():
    """build 64 (Richard's yes 8 Nov 18:52Z): to-dos 203 and 204"""
    print("Build 64")
    from airlinesim import policy as POL
    t = POL.PRESETS["Coverage"]
    check("203: the Coverage preset's Expand by range uses reach=affordable",
          any(l.startswith("ExpandByRange") and "reach=affordable" in l and "rank=coverage" in l for l in t.splitlines()))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    POL.start_with_preset("P1", "Coverage")
    S.players["P1"]["Cash"] = 2000000
    for _ in range(2):
        G.advance_to_next_month()
    flown = [r for r in A.routes_of("P1") if r["Type"] == "Periodic" and any(a["Route"] == r["Id"] for a in A.aircraft_of("P1"))]
    check("204: the test game has a route flown by the policy", bool(flown))
    if not flown:
        return
    r = flown[0]
    rid = r["Id"]
    legs = A.route_leg_pairs(r)
    POL.drop_route("P1", rid, [])
    why = POL.dropped_leg("P1", legs)
    check("204: after Profit guard drops a route, its city pairs are kept off for six months (%s)" % why,
          "Profit guard dropped route %s" % rid in why and "six months" in why)
    ids = [x for x in A.aircraft_of("P1") if not x["Route"]] or A.aircraft_of("P1")
    a = ids[0]
    plan, _, _ = POL.plan_for("P1", a, POL._Day("P1"), POL.settings("P1", "RouteIdle"))
    bad = plan and any(POL.pair_key(*pr) in {POL.pair_key(*x) for x in legs} for pr in zip(plan["Stops"], plan["Stops"][1:] + plan["Stops"][:1]))
    check("204: ... so RouteIdle does not put an aircraft on any of them (%s)" % (plan and "-".join(plan["Stops"])), not bad)
    eff = A.effective_airports("P1")
    lines = [ln for c in eff for ln in POL._serve_lines("P1", c, 5000, eff, {"From": "best"})]
    check("204: ... nor does Serve plan a line over one",
          not any(POL.dropped_leg("P1", list(zip(ln, ln[1:]))) for ln in lines))
    S.players["P1"]["PolicyDroppedPairs"] = {k: dict(v, Until=U.current_day()) for k, v in POL.dropped_pairs("P1").items()}
    check("204: ... and after six months they may be flown again", POL.dropped_leg("P1", legs) == "" and not POL.dropped_pairs("P1"))


def build63_checks():
    """build 63 (Richard's yes 8 Nov 13:08Z): to-dos 201 and 202"""
    print("Build 63")
    from airlinesim import policy as POL, rights as RT
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    POL.start_with_preset("P1", "Coverage")
    S.players["P1"]["Cash"] = 2000000
    for _ in range(4):
        G.advance_to_next_month()
    alls = [e for e in POL.decision_log("P1") if e["Order"] == "Serve" and e["Subject"] == "all"]
    d = alls[-1]["Date"] if alls else None
    keep = [e for e in POL.decision_log("P1") if e["Order"] == "Serve" and e["Date"] == d and e["Action"].startswith("keep serving")]
    summ = [e for e in keep if e["Subject"] == "all"]
    check("202: with cities=all Serve writes one line a month for the airports it keeps served (%s)" % (summ[0]["Action"] if summ else keep[:1]),
          len(summ) == 1 and "scheduled departure" in summ[0]["Reason"])
    check("202: ... and a line of its own only for an airport whose routes lost money",
          all("made -$" in e["Reason"] for e in keep if e["Subject"] != "all"))
    # 201: at the fleet limit a city no aircraft can reach is added as an extra stop whenever a line can take it
    lines = [r for r in A.routes_of("P1") if r.get("MadeBy") == "policy" and r["Type"] == "Periodic"
             and any(a["Route"] == r["Id"] for a in A.aircraft_of("P1"))]
    held = set(A.held_airports("P1"))
    done = None
    old = A.fleet_full_q
    try:
        A.fleet_full_q = lambda p: True
        for r in lines:
            cands = sorted((U.distance(c, r["Airports"][0]), c) for c in D.airport_codes()
                           if c not in held and D.airport_open_q(c, 1946) and c not in r["Airports"])
            for _, c in cands[:6]:
                RT.grant_rights("P1", c, 1000.0, U.current_date(), U.current_date())
                if POL._serve_extend("P1", c, POL._Day("P1"), None, None, {}):
                    done = c
                    break
            if done:
                break
    finally:
        A.fleet_full_q = old
    dl = [e for e in POL.decision_log("P1") if "as an extra stop" in e["Action"]]
    check("201: at the fleet limit Serve adds a city as an extra stop of a line, saying why (%s)" % (dl[-1]["Action"] if dl else done),
          bool(done) and bool(dl) and "fleet is at its limit" in dl[-1]["Reason"])


def build62_checks():
    """build 62 (Richard, 7-8 Nov 2026): to-dos 181-200"""
    print("Build 62")
    from airlinesim import policy as POL, policyrights as POLR, coverage as CV, taxes as TX, settings as SET
    import json as _json
    cfg = _json.load(open(os.path.join(U.ROOT, "data", "config.json"), encoding="utf-8"))
    check("188: a new game's default home base is New York; the tests keep Atlanta", cfg["HomeBase"] == "NYC")
    check("183: the tests write their log to a scratch file, not the game's saves/AirlineSim_log.txt",
          U.log_file() != os.path.join(U.ROOT, "saves", "AirlineSim_log.txt"))
    names = [a["Type"] for a in D.catalogue()] if isinstance(D.catalogue(), list) else list(D.catalogue())
    check("186: the catalogue has the later 737s", all(t in names for t in ("B737-300", "B737-400", "B737-500", "B737-700", "B737-800", "B737-MAX8")))
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    res = SET.add_types_to_game(["B737-300", "B737-800"])
    check("186: types added to a game in progress are offered from then on and saved with the game (%s)" % res,
          "B737-300" in D.aircraft_type_names() and "B737-800" in S.config["Aircraft"]["Offered"])
    check("194: income tax is paid on the 15th of January, April, July and October",
          TX.next_payment_date([1951, 1, 20]) == [1951, 4, 15] and TX.next_payment_date([1951, 4, 15]) in ([1951, 4, 15], [1951, 7, 15]))
    S.players["P1"]["Cash"] = 300000
    check("193, 198: cash available = cash less today's queued purchases and the income tax kept back; the banner says so",
          abs(A.cash_available("P1") - (A.cash_free("P1") - A.tax_held("P1"))) < 1 and "Cash available" in _web.cash_banner("P1", 300000))
    r = SIM.set_end_year(1947)
    check("199: the end year can be changed in a game in progress (%s)" % r, S.config["EndDate"] == [1947, 12, 31])
    check("199: ... but not to a year already past", starts(SIM.set_end_year(1940), "Rejected"))
    SIM.set_end_year(1949)
    POL.start_with_preset("P1", "Coverage")
    S.players["P1"]["Cash"] = 500000
    G.advance_to_next_month()
    G.advance_to_next_month()
    check("181: the month's CLOCK line is followed by its factors in the log",
          any("factors:" in x and "departures" in x for x in U.recent_log))
    rid = next((a["Route"] for a in A.aircraft_of("P1") if a["Route"]), None)
    if rid:
        tr = RP.try_route("P1", rid.lower())
        check("195: Try a route takes one of your own route numbers, any case, and values the route as it flies now first",
              tr.get("Route") == rid and not tr.get("Problems"))
    tr2 = RP.try_route("P1", "ATL-BOS")
    check("190: Try a route no longer has a Profit per aircraft column",
          all("Profit per aircraft" not in row for row in tr2.get("Rows", [])))
    check("197: report sorting is remembered per report in the browser (localStorage)",
          "pageKey" in open(_web.__file__, encoding="utf-8").read() and "lstore(" in _web.page_reports({}))
    # ---- 200: coverage ----
    ps = CV.people_served("P1")
    served = CV.served_airports("P1")
    check("200: people served counts each airport with a scheduled departure once (%s at %d airports, %.1f%% of the world)" % (
          CV.people_text(ps["People"]), ps["Airports"], 100 * ps["Share"]),
          ps["Airports"] == len(served) and ps["Of"] == "world" and 0 < ps["Share"] < 1 and abs(ps["People"] - sum(D.city_population(c, float(U.current_year())) for c in served)) < 1e-6)
    rows = RP.airline_report()
    check("200: the All airlines report has PeopleServed and PeopleShare", "PeopleServed" in rows[0] and "PeopleShare" in rows[0])
    check("200: the Airlines page says how many people each airline serves", "People served" in RP.airline_profile("P1"))
    pol, probs = POL.parse_policy(POL.preset_text("Coverage"))
    check("200: the Coverage preset reads without problems (%s)" % probs[:2], not probs)
    o = POL.policy_of("P1")["Orders"]
    check("200: Coverage = rank=coverage, Serve cities=all extend=on, Profit guard on, Trim losers off",
          o["ExpandByRange"]["Settings"]["Rank"] == "coverage" and POL.serve_all_q(o["Serve"]["Settings"]["Cities"])
          and o["Serve"]["Settings"]["Extend"] and o["ProfitGuard"]["Mode"] == "act" and o["TrimLosers"]["Mode"] == "off")
    check("200: Serve cities=all serves every airport whose rights the airline can use, the largest first",
          sorted(POL.serve_cities("P1")) == sorted(A.effective_airports("P1"))
          and [D.city_population(c, 1946.0) for c in POL.serve_cities("P1")] == sorted([D.city_population(c, 1946.0) for c in POL.serve_cities("P1")], reverse=True))
    # Profit guard: a losing trailing year drops the losing route that costs most per person only it serves
    mi = U.current_month_index()
    S.history[:] = [h for h in S.history if h["Player"] != "P1"] + [
        {"Month": m, "Player": "P1", "Profit": -10000.0} for m in range(mi - 12, mi)]
    check("200: the trailing profit adds up the last months of the history", POL.trailing_profit("P1", 12) == (-120000.0, 12))
    fake = {x["Route"]: -5000.0 for x in RP.route_summary_report("P1")}
    old = RP.route_summary_report
    try:
        RP.route_summary_report = lambda p, period="LastMonth": [{"Route": k, "Profit with connecting": v} for k, v in fake.items()]
        for r in A.routes_of("P1"):
            r["Created"] = [1940, 1, 1]
        check("200: (test set-up) the 1st of a month, with a route flown", U.current_date()[2] == 1 and bool(fake))
        POL.profit_guard("P1")
        dl = [e for e in POL.decision_log("P1") if e["Order"] == "ProfitGuard"]
        check("200: Profit guard drops one losing route while the last 12 months lost money, and says why",
              bool(dl) and dl[-1]["Action"].startswith("drop route") and "below min_profit" in dl[-1]["Reason"])
        fake = {k: 5000.0 for k in fake}
        POL.profit_guard("P1")
        dl2 = [e for e in POL.decision_log("P1") if e["Order"] == "ProfitGuard"]
        check("200: ... and never drops a route that made money", dl2[-1]["Result"] == "nothing to do" and "no settled route lost" in dl2[-1]["Reason"])
    finally:
        RP.route_summary_report = old
    check("200: Expand by range takes rank=coverage", "coverage" in POL.CHOICES[("ExpandByRange", "Rank")])
    check("200: the Coverage preset orders aircraft for cities whose new route would pay (order_when_pays=on)",
          o["Serve"]["Settings"].get("OrderWhenPays") is True)
    cash0 = S.players["P1"]["Cash"]
    S.players["P1"]["Cash"] = 10 ** 7
    A.buy_aircraft("P1", "DC-3", tag="Serve BOS")
    qs = [q for q in A.queued_actions("P1", "BuyAircraft") if q["Args"].get("Tag") == "Serve BOS"]
    r = POL._serve_order_pays("P1", "BOS", POL.settings("P1", "Serve"), POL._Day("P1"), "act", "no aircraft to put there")
    check("200: order_when_pays orders one aircraft at a time for each city (%s)" % (r,),
          bool(qs) and r is not None and "waiting for the DC-3 ordered for BOS" in r[1])
    for q in qs:
        A.cancel_queued_action(q["Id"])
    S.players["P1"]["Cash"] = cash0


def build60_checks(quick=False):
    """build 60 (6 Nov 2026, Richard's go 19:35Z): Other Airlines, the Autopilot preset (Gateways block, Replace, Rescue),
    the Rescue order, the stop box for idle aircraft, the map legend"""
    print("Build 60")
    from airlinesim import policy as POL, policyfleet as POLF, policytext as PT, web as W, otherair as OAM
    cfg = D.default_config()
    check("60.1: data/config.json has Other Airlines at half strength for new games",
          cfg["OtherAirlines"]["Strength"] == 0.5 and cfg["OtherAirlines"]["LoadFactor"] == 0.6)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    # ---- 1: Other Airlines ----
    check("60.1: city pairs fall in the historic traffic flows",
          [OAM.flow_of(a, b) for a, b in (("NorthAmerica", "NorthAmerica"), ("NorthAmerica", "WesternEurope"),
                                          ("WesternEurope", "EasternEurope"), ("EastAsia", "Pacific"), ("Africa", "LatinAmerica"))]
          == ["NA", "NA-EU", "EU-EU", "AS", "OT"])
    check("60.1: the historic traffic grows, and stops growing in the deregulation year",
          OAM.hist_rpm("NA", 1946) < OAM.hist_rpm("NA", 1960) < OAM.hist_rpm("NA", 1978) == OAM.hist_rpm("NA", 1990)
          and OAM.hist_rpm("NA-EU", 1990) == OAM.hist_rpm("NA-EU", 1978))
    oa = OAM.offer("ATL", "NYC", [], [1950, 6])
    pref = DM.market_params("ATL", "NYC", [1950, 6])["Pref"]
    check("60.1: Other Airlines offers seats on ATL-NYC at the reference fare while fares are regulated",
          oa is not None and oa[0] == "OA" and oa[2][1] > 0 and oa[1] == list(pref) and oa[3] > 0)
    mine = ["P1", [100.0, 60.0, 1.0], [0.0, 2000.0, 0.0], 10.0]
    oa2 = OAM.offer("ATL", "NYC", [mine], [1950, 6])
    check("60.1: it gives way seat for seat to the airlines' seats on the pair",
          oa2 is not None and abs(oa2[2][1] - max(0.0, oa[2][1] - 2000.0)) < 1e-6 and oa2[2][0] == oa[2][0])
    big = ["P1", [100.0, 60.0, 1.0], [1e9, 1e9, 1e9], 10.0]
    check("60.1: ... down to none", OAM.offer("ATL", "NYC", [big], [1950, 6]) is None)
    # build 76 (to-do 444): Response "history" keeps this rule; "market" (the default) is checked in build76_checks
    S.config["OtherAirlines"]["Response"] = "history"
    late = OAM.offer("ATL", "NYC", [mine], [1985, 6])
    check("60.1: from 1978 its fare is the market's fare (the seat-weighted mean of the other offers), with Response history",
          late is not None and abs(late[1][1] - 60.0) < 1e-9)
    S.config["OtherAirlines"]["Response"] = "market"
    late = OAM.offer("ATL", "NYC", [mine], [1985, 6])
    check("444: with Response market (the default) its fare from 1983 is the fare that covers the cheapest seat's cost plus its margin",
          late is not None and abs(late[1][1] - OAM.competitive_fare("ATL", "NYC", [1985, 6])[1]) < 1e-9)
    g = PR.OAGroup([60.0, 5000.0, OAM.weight(10.0)], 10.0)
    gw = PR.give_way([[70.0, 300.0, 1.0], g], 1000.0)
    check("60.1: an estimate sees Other Airlines give way to the seats of the route being estimated",
          gw[0] == [70.0, 300.0, 1.0] and abs(gw[1][1] - 4000.0) < 1e-9 and gw[1][2] < g[2] and PR.give_way([g], 0) == [g])
    S.config["OtherAirlines"]["Strength"] = 0
    check("60.1: strength 0 is the game without Other Airlines", OAM.offer("ATL", "NYC", [], [1950, 6]) is None
          and "no Other Airlines" in W.page_reports({"report": "OtherAirlines"}))
    S.config["OtherAirlines"]["Strength"] = 0.5
    WK.FORCE = False
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human", "StartPolicy": "Autopilot"},
                                         {"Name": "C1", "Type": "Computer"}])
    for _ in range(4):
        G.advance_to_next_month()
    rows = OAM.month_rows()
    page = W.page_reports({"report": "OtherAirlines"})
    check("60.1: travellers who choose Other Airlines are counted by month and city pair, and shown in Reports (%d markets)" % len(rows),
          len(rows) > 0 and all(sum(v) > 0 for v in rows.values()) and "Other Airlines" in page and "<table" in page)
    # Game page box
    keep = W.UI.get("oa_strength")
    try:
        r1 = W.do_action({"do": "new_game", "oa_strength": "2"})
        r2 = W.do_action({"do": "new_game", "oa_strength": "x"})
        check("60.1: the Game page's Other Airlines strength must be 0 to 1 (%s)" % r1[:60],
              r1.startswith("Rejected: Other Airlines strength") and r2.startswith("Rejected: Other Airlines strength"))
        check("60.1: the Game page shows the strength box", 'name="oa_strength"' in W.page_game({}))
    finally:
        if keep is None:
            W.UI.pop("oa_strength", None)
        else:
            W.UI["oa_strength"] = keep
    # ---- 2, 3, 5: presets ----
    probs = {n: PT.check(t)[0] for n, t in POL.PRESETS.items()}
    check("60.2: every preset reads without problems (%s)" % {n: v for n, v in probs.items() if v}, not any(probs.values()))
    ap = POL.PRESETS["Autopilot"]
    check("60.2: the Autopilot preset opens the Asia and Pacific gateways in an if block, and Gateways is named once per branch",
          'if territory = "Asia and Pacific" then' in ap and "  Gateways act chains=((DRW, SIN)), ((POM, MNL))" in ap
          and "  Gateways off" in ap and not re.search(r"^Gateways ", ap, re.M))
    check("60.3/5: Autopilot has Replace and Rescue on; Computer has Rescue on; Off has it off",
          all(re.search(x, t, re.M) for x, t in ((r"^Replace act", ap), (r"^Rescue act", ap), (r"^Rescue act", POL.PRESETS["Simple"]),
                                                  (r"^Rescue off", POL.PRESETS["Off"]))))
    # ---- 3: Rescue ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human", "StartPolicy": "Autopilot"},
                                         {"Name": "Two", "Type": "Inactive"}])
    for i, d in enumerate([[1946, 1, 2], [1946, 1, 5], [1946, 1, 3]]):
        S.orders["RZ%d" % i] = {"Id": "RZ%d" % i, "Player": "P1", "Type": "DC-3", "Split": [0, 32, 0], "Price": 1.0,
                                "Ordered": d, "Delivery": U.current_month_index() + 6}
    S.players["P1"]["Cash"] = -1.0
    POLF.rescue("P1")
    canc = [q["Args"].get("Order") for q in A.queued_actions("P1", "CancelOrder")]
    check("60.3: Rescue cancels the newest order first, and only as many as cover the shortfall (%s)" % canc, canc == ["RZ1"])
    POLF.rescue("P1")
    check("60.3: ... a cancellation already queued counts (nothing more the next time)",
          len(A.queued_actions("P1", "CancelOrder")) == 1)
    S.players["P1"]["Cash"] = -1e9
    POLF.rescue("P1")
    sells = A.queued_actions("P1", "SellAircraft")
    check("60.3: when cancelling is not enough it sells aircraft too",
          len(A.queued_actions("P1", "CancelOrder")) == 3 and len(sells) == len(A.aircraft_of("P1")) > 0)
    # ---- 4: the stop box for idle aircraft ----
    before = SIM._watch()
    S.players["P1"]["PolicyStuck"] = S.players["P1"].get("PolicyStuck", 0) + 1
    w1 = SIM.stop_reasons(before)
    before = SIM._watch()
    S.players["P1"]["PolicyStuck"] += 1
    w2 = SIM.stop_reasons(before)
    check("60.4: the clock stops the first time the policy finds no route for an idle aircraft, and only then",
          any("no route that pays" in w for w in w1) and not any("no route that pays" in w for w in w2))
    st = W.page_game({})
    check("60.4: the Game page has the box, and says only airlines played by people stop the clock",
          SIM.STOP_LABELS["IdleNoRoute"].split(" (")[0] in st and "Only airlines played by people stop the clock" in st)
    # ---- 6: the map legend ----
    mp = W.page_map({"cf": "1", "region": "World", "size": "1", "who": "all"})
    check("60.6: the map legend draws the map's own circles in the map's units, scaled with the map",
          mp.count('class="legend-line mapkey"') >= 4 and "mapkeyScale" in mp and 'id="mapkey"' in mp)
    check("60.6: an airport with hardly any people has no population circle (CIS)",
          not re.search(r'class="popsize"[^>]*><title>CIS', mp) and not re.search(r'class="popsize"[^>]*><title>[^<]*Canton', mp))
    # (to-do 260: the airport's own hover text now gives its people and market, so only the grey circles are looked for)
    rp = W.page_reports({"report": "Routes"})
    check("60.7: a click marks a row of a long table, kept through sorting, paging and redrawing (star, bold, dashed outline)",
          "tr.hlrow" in rp and "'hl:' + pageKey" in rp and "click to mark this row" in rp)
    # ---- 60.8 (Richard 20:11Z): Reports > Routes shows what Trim losers sees; one LF column ----
    G.new_game(home_base="ATL", players=[{"Name": "AI", "Type": "Computer"}, {"Name": "Two", "Type": "Inactive"}])
    for _ in range(4):
        G.advance_to_next_month()
    rows = G.route_summary_report("P1", "Last3Months")
    feed = RP.route_feed("P1", "Last3Months")
    check("60.8: Reports > Routes has one LF column, the connecting revenue, the profit with it and Trim losers' verdict",
          len(rows) > 0 and all("LF" in x and "LF First" not in x and "LF Cargo" not in x and 0 <= x["LF"] <= 1.0001
                                and abs(x["Profit with connecting"] - x["Profit"] - x["Connecting revenue"]) < 1e-6
                                and isinstance(x["Trim losers"], str) for x in rows)
          and abs(sum(x["Connecting revenue"] for x in rows) - sum(v for k, v in feed.items() if k in {x["Route"] for x in rows})) < 1e-6)
    ts = RP.trim_status("P1")
    check("60.8: every route of the airline has a Trim losers verdict",
          set(ts) == {r["Id"] for r in A.routes_of("P1")} and all(v.startswith(("kept", "losing", "off", "no aircraft", "not judged", "judges"))
                                                                  for v in ts.values()))
    # ---- 60a (Richard 6 Nov 20:33Z): a replacement that cannot reach the old aircraft's route ----
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 5e6
    today = list(U.current_date())
    for c in ("LON", "PAR"):
        A.grant_rights("P1", c, 0, today, today)
    far = A.create_aircraft("P1", "DC-3", [10, 80, 10], today, "LON")
    A.queue_create_route("P1", ["LON", "PAR"], "Periodic", "Far")
    G.advance_days(1)
    frid = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Far"][0]
    A.assign_route("P1", far, frid)
    G.advance_days(1)
    reach = POLF._Reach("P1")
    check("60a: Replace sees that a new DC-3 delivered at Atlanta cannot fly out to a London-Paris route",
          reach("DC-3", frid) is False and S.aircraft[far]["Route"] == frid)
    cands = POLF._replace_candidates("P1", POL.settings("P1", "Replace"), POL._Day("P1"), set(), set())
    check("60a: ... so it orders no replacement there", not [c for c in cands if c[1] == frid])

    def deliver(old):
        tag = "Replace|" + old
        POLF._replacing("P1").append({"Old": old, "Type": "DC-3", "Route": frid, "Day": U.current_day(), "Tag": tag})
        return A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), "ATL", tag)
    new = deliver(far)
    POLF.replacements("P1")
    check("60a: a delivered replacement that cannot reach the route: the old one is kept within the limit, and not "
          "replaced again on that route", far in S.aircraft and not A.queued_actions("P1", "SellAircraft")
          and POLF._failed_q("P1", S.aircraft[far]) and not POLF._replacing("P1"))
    S.players["P1"]["PolicyReplaceFailed"] = {}
    S.config["MaxFleetSize"] = 1
    new2 = deliver(far)
    POLF.replacements("P1")
    check("60a: ... over the fleet limit the old one is sold anyway, and the new ones are free for other routes",
          [q["Args"]["Aircraft"] for q in A.queued_actions("P1", "SellAircraft")] == [far]
          and not S.aircraft[new]["Route"] and not S.aircraft[new2]["Route"]
          and any("over the limit" in e["Reason"] for e in POL.decision_log("P1")[-3:]))
    S.config["MaxFleetSize"] = 100
    G.new_game(home_base="ATL", players=[{"Name": "AI", "Type": "Computer"}, {"Name": "Two", "Type": "Inactive"}])
    for _ in range(4):
        G.advance_to_next_month()
    rp = W.page_reports({"report": "Routes", "period": "Last3Months"})
    check("60.8: the page explains the new columns", "Profit with connecting" in rp and "Trim losers</b> says" in rp)
    on = [x for x in rows if x["Aircraft"]]
    rid0 = on[0]["Route"] if on else ""
    rd = W.page_route_details({"route": rid0, "period": "LastMonth"})
    ra = RP.route_aircraft("P1", rid0)
    check("60b: Reports > Routes counts each route's aircraft, and its details window lists them, each id opening the "
          "aircraft's window (move, refit, sell)",
          on and sum(x["Aircraft"] for x in rows) <= len(A.aircraft_of("P1")) and len(ra) == on[0]["Aircraft"]
          and "Aircraft on this route now" in rd and all('aircraft_details?aircraft=%s' % x["Id"] in rd for x in ra))
    ra2 = W.page_reports({"report": "Aircraft", "period": "LastMonth"})
    check("60b: Reports > Aircraft: each id opens the aircraft's window, each route its details window",
          all('aircraft_details?aircraft=%s' % a["Id"] in ra2 for a in A.aircraft_of("P1"))
          and (not rid0 or "route_details?route=%s" % rid0 in ra2))
    leg = G.route_report("P1", "Last3Months")
    check("60.8: the details window keeps the first, economy and cargo load factors", len(leg) > 0 and all("LF Cargo" in x for x in leg))
    if not quick:
        # strength 0 and the build 59 presets play the 3-year game exactly as build 59 (weekly split off)
        specs = copy.deepcopy(POL.PRESET_SPECS)
        blocks = copy.deepcopy(POL.PRESET_BLOCKS)
        presets = dict(POL.PRESETS)
        try:
            for n, drop in (("Autopilot", ("Replace act", "Rescue act")), ("Simple", ("Rescue act",))):
                note, lines = POL.PRESET_SPECS[n]
                POL.PRESET_SPECS[n] = (note, [x for x in lines if x not in drop])
            POL.PRESET_BLOCKS.clear()
            POL.PRESETS.update({n: POL._preset_text(n, nt, ls) for n, (nt, ls) in POL.PRESET_SPECS.items()})
            cfg0 = D.default_config()
            cfg0["AI"]["SelectionDelaySeconds"] = 0
            cfg0["Taxes"]["On"] = False
            cfg0["Connections"]["InEstimates"] = False
            cfg0["OtherAirlines"]["Strength"] = 0
            cfg0["MarketStudy"]["LayoutStudies"] = False   # build 71b: as in build 59, no layout studies
            cfg0["LandingRights"]["PriceBy"] = "population"   # to-do 257: as in build 59, rights priced by population
            cfg0["Demand"]["IncomeThreshold"] = False        # to-do 467: as in build 59, demand without the income threshold
            cfg0["Economy"]["MailPay"] = dict(cfg0["Economy"]["MailPay"], Enabled=False)   # to-do 469: as in build 59, no mail pay
            WK.FORCE = False
            G.new_game(config=cfg0, players=[{"Name": "Watcher", "Type": "Inactive"},
                                             {"Name": "AI One", "Type": "Computer", "OptimizeEvery": 3},
                                             {"Name": "AI Two", "Type": "Computer", "OptimizeEvery": 6}])
            t0 = time.time()
            for _ in range(36):
                G.advance_to_next_month()
            cash = [round(p["Cash"]) for p in S.players.values()]
            # build 74b (to-do 273): even spacing now counts the curfew and the daily block-hour limit, so this
            # differs from build 59's [500000, 5935478, 6024514] by that rule alone
            # to-do 274: and the same-day rebooking (build 74b: [500000, 6446480, 6386908])
            check("60.1: with strength 0 and the build 59 presets the 3-year game ends as in build 59 but for to-dos 273-275, 306 and 374, %s (%.0f s)" % (cash, time.time() - t0),
                  cash == [500000, 24806114, 23531421])   # build 104 (to-do 511); build 103: [500000, 27426914, 22083336] (to-do 506); build 101: [500000, 25291516, 22070218], build 101 (to-dos 496, 499, 500); build 87: [500000, 29444738, 23598287], build 87 (aircraft costs set to history's 1965 figures, crew and maintenance following prices); build 79-86: [500000, 5858278, 6156179]; build 79 (to-do 458); build 76-78: [500000, 6489092, 6341045]; build 76 (to-dos 442 and 446); 442 alone: [500000, 6235485, 6224724]; 75p-75z: [500000, 7910219, 8254058]; 75p (to-do 428); 75o: [500000, 7030502, 7051097] (to-do 424); 75h-75n: [500000, 7628279, 6500814], as before 75g; 75g (to-do 408): [500000, 7387505, 7628439]; 74e-74r: [500000, 7659264, 6959753]; 74c: [500000, 7663407, 6958485]; 274 alone: [500000, 6810316, 6890887]
        finally:
            POL.PRESET_SPECS.clear()
            POL.PRESET_SPECS.update(specs)
            POL.PRESET_BLOCKS.clear()
            POL.PRESET_BLOCKS.update(blocks)
            POL.PRESETS.clear()
            POL.PRESETS.update(presets)
    WK.FORCE = False


def build70_checks():
    """build 70 (to-dos 227-230, Richard 9 Nov 2026): the Map page keeps each label on one line with its box; a short route
    (London-Paris, about 11 px at world view) is drawn again on top of the airport symbols; any table heading can be
    dragged to resize its column (double click fits it), the widths kept per table in the browser with a reset widths link;
    a long table sits in a scroll box with its heading row in sight instead of Back and Next, very long lists keep pages"""
    print("Build 70")
    W = _web
    import re
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    today = list(U.current_date())
    for c in ("LON", "PAR"):
        A.grant_rights("P1", c, 0, today, today)
    A.queue_create_route("P1", ["LON", "PAR"], "Periodic", "Channel")
    G.advance_days(1)
    rid = [r["Id"] for r in A.routes_of("P1") if r["Name"] == "Channel"][0]
    html = W.page_map({"cf": "1", "region": "World", "who": "all"})
    form = html[html.index('action="/map"'):html.index("</form>", html.index('action="/map"'))]
    pairs = ("Region", "Show", "Airport labels", "Highlight route", "Aircraft")
    check("227: on the Map page each label stays on one line with its box (Region, Show, Airport labels, Highlight route, "
          "Aircraft, route names, aircraft counts, show size)",
          ".nw { white-space:nowrap; }" in html
          and all(re.search(r'class="nw"[^>]*>%s <select' % re.escape(x), form) for x in pairs)
          and all(re.search(r'<label class="nw"[^>]*><input type="checkbox" name="%s"' % x, form) for x in ("names", "counts", "size"))
          and '<span class="nw">Airport <select' in form and '<span class="nw">radius <select' in form)
    svg = html[html.index('<svg id="routemap"'):html.index("</svg>", html.index('<svg id="routemap"'))]
    held = svg.find('fill="var(--map-bg)" stroke="var(--fg)"')
    top = svg.find('<g data-r="%s" class="short">' % rid)
    check("228: the London-Paris route, short at world view, is drawn again after (on top of) the airport symbols",
          svg.find('<g data-r="%s">' % rid) >= 0 and held >= 0 and top > held)
    big = W.page_map({"cf": "1", "region": "around", "center": "LON", "radius": "250", "who": "all"})
    check("228: ... but not when zoomed in around London, where it is long enough to see", '<g data-r="%s" class="short">' % rid not in big)
    js = W.JS
    check("229: every table heading gets a resize handle; double click fits the column; widths kept per table and page "
          "(lasting storage) with a reset widths link",
          "'cwh'" in js and "'colw:' + pageKey + ':' + ti" in js and "dblclick" in js and "'reset widths'" in js
          and "th .cwh {" in W.CSS and "window.cwBusy" in js)
    rows = [{"N": i, "Name": "row %d" % i} for i in range(40)]
    plain, paged = W.table(rows), W.table(rows, paged=True)
    check("230: a long table is a scroll box (no pages); paged=True keeps pages of 15 rows",
          '<table class="pg">' in plain and '<table class="pg pages">' in paged
          and ".tw.scr { max-height:66vh; overflow:auto;" in W.CSS and "position:sticky" in W.CSS
          and "var paged = t.classList.contains('pages') || data.length > 1500;" in js
          and "box.classList.add('scr')" in js and "'keys B / N scroll up / down'" in js)
    check("231: while a run goes past the day it plays, a button that changes the game asks first (Stop after today sends "
          "then_stop=1; a run ending today asks nothing)",
          "function stopBox(f, sub, what)" in js and "if (runSt.n && runSt.n - runSt.k <= 1) return;" in js
          and "h.name = 'then_stop'" in js and ".stopbox {" in W.CSS)
    from airlinesim import market as MK
    S.players["P1"]["Cash"] = 5e6
    rec = MK.study("P1", "ATL-NYC", "detailed")
    key = {"pair": "-".join(rec["Pair"]), "date": "%04d-%02d-%02d" % tuple(rec["Date"]), "kind": "detailed"}
    page = W.page_routes({})
    name, ctype, data = W.study_file("P1", dict(key, format="csv"))
    txt = data.decode("utf-8")
    check("232: each market study can be saved as a spreadsheet (.csv): its heading and every table, named after the study",
          "format=csv" in page and "format=html" in page and 'download="%s.csv"' % W.study_file_name(rec) in page
          and name == "study_%s_%s_detailed.csv" % (key["pair"], key["date"]) and ctype.startswith("text/csv")
          and txt.startswith("\ufeffAirlineSim market study for Me") and "Way,First class,Economy,Cargo (100 kg)" in txt
          and "Way,Fare,First class,Economy,Cargo (100 kg)" in txt and "% of the reference fare" in txt)
    name, ctype, data = W.study_file("P1", dict(key, format="html"))
    check("232: ... or as a page (.html) that opens in any browser", name.endswith(".html") and data.startswith(b"<!doctype html>")
          and b"<h1>Market study</h1>" in data and data.count(b"<table>") >= 2)
    check("232: ... and a study the airline does not have gives nothing", W.study_file("P1", dict(key, kind="quick")) is None)
    import inspect
    check("230: the decision log and the connecting tickets keep their pages",
          'table(rows, raw=("Result",), filters=True, paged=True)' in inspect.getsource(W.page_policy)
          and 'for x in ct], paged=True)' in inspect.getsource(W.page_routes))


def build69_checks():
    """build 69 (to-do 225, Richard 9 Nov 2026): before play begins, a preset loaded on the Policy page is also the
    airline's Policy at start (kept for new games and through a set-up again); after, the Game page names the policy the
    airline plays in this game beside its Policy at start"""
    print("Build 69")
    W = _web
    import re
    from airlinesim import policy as POL
    keep_ui = copy.deepcopy(W.UI)
    kept_settings = open(W.SETTINGS_FILE, encoding="utf-8").read() if os.path.isfile(W.SETTINGS_FILE) else None
    try:
        W.UI["territory_mode"] = "Global"
        G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Computer"},
                                             {"Name": "C", "Type": "Inactive"}, {"Name": "D", "Type": "Inactive"}])
        W.remember_players()
        st = W.do_action({"do": "policy_load", "preset": "Coverage", "player": "P1"})
        check("225: before play begins Load preset also sets the Policy at start and says so (%s)" % st[-90:],
              S.players["P1"].get("StartPolicy") == "Coverage" and W.UI["players"][0]["StartPolicy"] == "Coverage"
              and "also A's Policy at start" in st)
        page = W.page_game({})
        check("225: ... and the Game page shows Coverage as P1's Policy at start, with no second policy beside it",
              re.search(r'name="policy_P1"[^>]*>.*?<option value="Coverage" selected', page, re.S) is not None
              and "this game: " not in page)
        st = W.setup_again("Test.")
        check("225: ... and a set-up again keeps it (%s)" % st[-60:], POL.policy_base("P1").get("Name") == "Coverage")
        SIM.mark_started()
        st = W.do_action({"do": "policy_load", "preset": "Autopilot", "player": "P1"})
        page = W.page_game({})
        check("225: after play begins Load preset changes only this game; the Game page says this game: Autopilot",
              S.players["P1"].get("StartPolicy") == "Coverage" and "Policy at start" not in st
              and "this game: Autopilot" in page)
    finally:
        W.UI.clear()
        W.UI.update(keep_ui)
        if kept_settings is None:
            if os.path.isfile(W.SETTINGS_FILE):
                os.remove(W.SETTINGS_FILE)
        else:
            with open(W.SETTINGS_FILE, "w", encoding="utf-8") as fh:
                fh.write(kept_settings)


def build68_checks():
    """build 68 (Richard's yes 9 Nov 15:13Z): to-do 220 (the Find box also finds the presets, the aircraft window's and a
    chosen route's buttons, column headings, a few answers such as keys and loans, and everyday words: plane, ticket,
    delete, plurals) and 221 (a Regional game set up before its territories are ticked gets a plain note, not
    Rejected; after Keep the game as it is, the aircraft types ticks show the game's own types)"""
    print("Build 68")
    W = _web
    from airlinesim import findx as FX, policy as POL
    keep_ui = copy.deepcopy(W.UI)
    try:
        G.new_game(home_base="ATL")
        POL.start_with_preset("P1", "Autopilot")
        SIM.confirm_policy_off()
        for _ in range(5):
            G.advance_to_next_month()
        FX._CACHE.update(key=None, items=None)
        items = W.find_index()
        by = {(it["Kind"], it["Text"]): it for it in items}
        check("220: the built-in policies are in the Find list, opening the Policy page at Load policy (build 71)",
              all(("preset", n + " policy") in by for n in ("Autopilot", "Coverage", "Simple"))
              and by[("preset", "Coverage policy")]["Url"] == "/policy#find=Load%20policy")
        aw = {it["Text"] for it in items if it["Page"] == "Aircraft window"}
        cr = {it["Text"] for it in items if it["Page"] == "A chosen route"}
        check("220: ... the aircraft window's buttons (%s) and a chosen route's (%s), without amounts in their names" % (
              ", ".join(sorted(aw)), ", ".join(sorted(cr))),
              {"Sell", "Refit", "Assign route", "Take off route"} <= aw and "Rename" in cr and "Optimize prices now" in cr
              and not any("$" in x or "AC0" in x for x in aw))
        check("220: ... the column headings with their tooltips, and the answers for keys, help, loans, undo and deleting a route",
              ("column", "Load factor") in by and ("column", "No seat") in by
              and by[("help", "Keys (keyboard shortcuts)")]["Url"] == "#showkeys"
              and all(("help", x) in by for x in ("Help", "Loans", "Undo", "Delete a route")))
        rep = by.get(("policy order", "Replace with a newer type"))
        check("220: a policy order is found by the words of its whole help (Replace: aircraft)",
              bool(rep) and "aircraft" in rep.get("Words", "").lower())
        check("220: the synonyms send plane to aircraft, ticket to fare, delete to drop/sell, help to explanation and keys",
              "aircraft" in FX.SYNONYMS["plane"] and "fare" in FX.SYNONYMS["ticket"] and "sell" in FX.SYNONYMS["delete"]
              and "keys" in FX.SYNONYMS["help"])
        js = W.JS
        check("220: the Find box tries each word's synonyms and singular, and #showkeys opens the keys list",
              "function alts(w)" in js and "syn[w]" in js and "d.Synonyms" in js and "'#showkeys'" in js and "window.asKeys()" in js)
        sm = W.page_sitemap({})
        check("220: the Site map lists the aircraft window, the presets, the columns explained and the answers",
              "Aircraft window" in sm and "Built-in policies:" in sm and 'id="sm_columns"' in sm and "Loans" in sm)
        # 221 a: Regional chosen before the territories are ticked
        G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Computer"},
                                             {"Name": "C", "Type": "Inactive"}, {"Name": "D", "Type": "Inactive"}])
        # build 68a: the Players table takes this game's airlines first (in one process, the table an earlier group left
        # behind named Player 1 and Computer 1, so the note named them, and the check failed)
        W.remember_players()
        W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
        W.remember_players()
        for r in W.UI.get("players") or []:
            r["Territory"] = ""
        W.UI["territory_mode"] = "Global"
        st = W.do_action({"do": "territory_mode", "mode": "Regional"})
        check("221: Regional chosen before any territory is ticked: a plain note naming the airlines, not Rejected (%s)" % st[-90:],
              "Still to do for the Regional game: tick a territory for A and B" in st and "Rejected" not in st
              and not W.error_q(st))
        W.UI["territory_mode"] = "Global"
        W.do_action({"do": "territory_mode", "mode": "Global"})
        # 221 b: after Keep the game as it is, the ticks show the game's own types and the waiting change is named
        G.new_game(home_base="ATL")
        W.do_action({"do": "new_game", "home": "ATL", "end": "1960", "question_action": "keep"})
        have = list(S.data["AircraftTypes"])
        S.queue.append({"Player": "P1", "Action": "test purchase"})
        drop = next(x for x in have if x not in D.required_types(S.config))
        form = {"do": "setup_types"}
        form.update({"ac_" + x: "1" for x in have if x != drop})
        st = W.do_action(form)
        page = W.page_game({})
        check("221: unticking %s with a purchase today waits (the ticks show the change while the question is open)" % drop,
              "not set up again yet" in st and 'name="ac_%s" value="1" checked' not in page and 'id="typeswait"' not in page)
        st = W.do_action({"do": "setup_keep"})
        page = W.page_game({})
        check("221: after Keep the game as it is the ticks show the game's own types again, with %s waiting for the next "
              "new game named under them" % drop,
              'name="ac_%s" value="1" checked' % drop in page and 'id="typeswait"' in page and "without " + drop in page
              and set(S.data["AircraftTypes"]) == set(have))
        S.queue[:] = [q for q in S.queue if q.get("Action") != "test purchase"]
        # build 68a (to-do 223, Richard): the not-started game's box keeps the Classic twelve / Standard / All buttons
        G.new_game(home_base="ATL")
        page = W.page_game({})
        check("223: before the game starts the Aircraft types box has the Classic twelve, Standard and All buttons, one "
              "change event each",
              'id="gtsets"' in page and "gtSet(null)\">All %d</button>" % len(D.catalogue()) in page
              and 'f.dispatchEvent(new Event("change"))' in page)
        check("68a: before the game starts the Start new game form has no type ticks of its own (they were lost on the "
              "next set-up); it points to the game's own box",
              page.count('name="ac_DC-6"') == 1 and "as ticked under" in page)
        # build 68a (Richard 9 Nov 2026): a territory ticked in the Players table is named, not "nothing changed"
        # (the settings file is put back after: save_players writes it, and later groups read it in one process)
        kept_settings = open(W.SETTINGS_FILE, encoding="utf-8").read() if os.path.isfile(W.SETTINGS_FILE) else None
        W.UI["territory_mode"] = "Regional"
        W.remember_players()
        f = {"do": "players"}
        for k, x in enumerate(U.player_ids(), start=1):
            f.update({"name_" + x: S.players[x]["Name"], "type_" + x: S.players[x]["Type"], "months_" + x: str(W.months_of(x)),
                      "territory_" + x: W.table_territory(x)})
        f["territory_P1"] = "North America"
        st = W.save_players(f)
        check("68a: ticking a territory says so (%s)" % st[:80], "territory North America" in st and "nothing changed" not in st)
        W.UI["territory_mode"] = "Global"
        if kept_settings is None:
            os.remove(W.SETTINGS_FILE)
        else:
            with open(W.SETTINGS_FILE, "w", encoding="utf-8") as fh:
                fh.write(kept_settings)
    finally:
        W.UI.clear()
        W.UI.update(keep_ui)


def build71_checks():
    """build 71 (to-dos 233-235, Richard 9 Nov 2026): a market study also gives the cabin layouts for the pair it names (the
    airline's busiest route flying it, or a new nonstop route); the Policy page says Use this policy for now, Load policy
    and Save policy; the Game page keeps the browser from putting back old ticks and the log names every Strict cabotage
    change; 71.1: days spent waiting for the first landing rights do not count toward the stranded alert"""
    print("Build 71")
    W = _web
    from airlinesim import market as MK
    # ---- 233 ----
    G.load_game("SharedTest", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_save"))
    p = "P3"          # three routes: ATL-WAS, BOS-WAS (the busiest), ATL-BOS
    S.players[p]["Cash"] = 5e7
    busiest = MK.busiest_route(p)[0]
    units = MK.route_units(p)
    bl = {tuple(sorted(x)) for x in A.route_leg_pairs(S.routes[busiest])}
    pair_b = "-".join(A.route_leg_pairs(S.routes[busiest])[0])
    rec = MK.study(p, pair_b, "quick")
    P = rec["PairLayouts"]
    titles = [x[0] for x in W.study_parts(rec) if x[0].startswith("Cabin")]
    check("233: a study of a leg of the busiest route has one layout table, which says it flies the pair (%s)" % titles,
          P.get("Same") is True and P["Route"] == busiest and titles == ["Cabin layouts on your busiest route, which flies %s" % pair_b])
    other = next((k for k in sorted(units, key=lambda k: -units[k]) if k != busiest and any(
        tuple(sorted(x)) not in bl for x in A.route_leg_pairs(S.routes[k]))), None)
    leg = next(x for x in A.route_leg_pairs(S.routes[other]) if tuple(sorted(x)) not in bl)
    pair_o = "-".join(leg)
    rec = MK.study(p, pair_o, "quick")
    P = rec["PairLayouts"]
    titles = [x[0] for x in W.study_parts(rec) if x[0].startswith("Cabin")]
    on_o = [k for k in units if any(sorted(x) == sorted(leg) for x in A.route_leg_pairs(S.routes[k]))]
    check("233: a leg the airline flies on another route gets the layouts of its busiest route flying that leg (the whole route, "
          "its aircraft now), then the busiest route's (%s, %s)" % (pair_o, titles),
          P.get("Flown") is True and P["Route"] == max(on_o, key=lambda k: units[k]) and P["Aircraft"] == len(
              [a for a in A.aircraft_of(p) if a["Route"] == P["Route"]])
          and titles == ["Cabin layouts on %s" % pair_o, "Cabin layouts on your busiest route"]
          and P["Rows"] and all(x["Profit"] >= x["NowProfit"] for x in P["Rows"]))
    flown = {tuple(sorted(x)) for a in A.aircraft_of(p) if a.get("Route") in S.routes
             for x in A.route_leg_pairs(S.routes[a["Route"]])}
    yr = U.current_date()[0]
    new = next("%s-%s" % (a, b) for a, b in (("MIA", "NYC"), ("ATL", "MIA"), ("DEN", "LAX"), ("BOS", "WAS"), ("CHI", "DEN"))
               if tuple(sorted((a, b))) not in flown and D.airport_open_q(a, yr) and D.airport_open_q(b, yr))
    rec = MK.study(p, new, "quick")
    P = rec["PairLayouts"]
    part = [x for x in W.study_parts(rec) if x[0] == "Cabin layouts on " + new]
    check("233: a pair it does not fly (%s) gets a new nonstop route: per type the aircraft Try a route picks, the best "
          "layout at a new route's fares, never worse than the airline's own layout" % new,
          P.get("Flown") is False and P["Miles"] > 0 and P["Rows"] and all(
              x["Aircraft"] >= 1 and x["Profit"] >= x["NowProfit"] for x in P["Rows"])
          and part and "Aircraft" in part[0][2] and "new nonstop route" in part[0][1])
    tr = {x["Type"]: x["Aircraft"] for x in RP.try_route(p, new)["Rows"]}
    check("233: ... the same number of aircraft as Try a route",
          any(x["Type"] in tr for x in P["Rows"]) and all(tr[x["Type"]] == x["Aircraft"] for x in P["Rows"] if x["Type"] in tr))
    a, b = new.split("-")
    t = P["Rows"][0]["Type"]
    d = PR.project_new_stops(p, [a, b], t, 2)["Profit"]
    e = PR.project_new_stops(p, [a, b], t, 2, split=list(S.players[p]["DefaultSplit"]))["Profit"]
    f = PR.project_new_stops(p, [a, b], t, 2, split=[30, 50, 20])["Profit"]
    check("233: a new route's estimate takes a cabin layout (split=); the default layout gives the same as before", d == e and f != d)
    name, ctype, data = W.study_file(p, {"pair": new, "date": "%04d-%02d-%02d" % tuple(rec["Date"]), "kind": "quick", "format": "csv"})
    txt = data.decode("utf-8")
    check("233: ... and the study's saved file has both tables", "Cabin layouts on " + new in txt
          and "Cabin layouts on your busiest route" in txt)
    # ---- 234 ----
    page = W.page_policy({})
    check("234: the Policy page says Use this policy for now (both places and the floating panel), Load policy, Save policy, "
          "built-in policies; no Load preset, Save preset, Use this text or Save changes",
          page.count(">Use this policy for now</button>") >= 2 and ">Load policy</button>" in page and ">Save policy</button>" in page
          and "Use <b>Save policy</b> below to save it to a file." in page and "Built-in policies:" in page
          and not any(x in page for x in (">Load preset<", ">Save preset<", ">Use this text<", ">Save changes<", "<h2>Presets")))
    items = W.find_index()
    check("234: Find lists the built-in policies as policies, at Load policy",
          any(it["Text"] == "Coverage policy" and it["Url"].endswith("Load%20policy") for it in items)
          and not any(it["Text"].endswith(" preset") for it in items))
    # ---- 235 ----
    page = W.page_game({})
    check("235: the Game page's Players form asks the browser not to fill it in, and puts every box back to what the game "
          "sent (also when the page comes back from the browser's memory)",
          '<form id="pf_all" method="post" action="/action" autocomplete="off">' in page and W.GAME_FORM_RESET in page
          and "defaultChecked" in W.GAME_FORM_RESET and "persisted" in W.GAME_FORM_RESET)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human", "Territory": "North America"},
                                         {"Name": "C1", "Type": "Computer", "Territory": "Latin America"}], game_type="Regional")
    W.remember_players()
    seen = set(U.recent_log)
    form = {"do": "save_players"}
    for x in U.player_ids() + W.extra_ids():
        pl = S.players[x] if x in S.players else W.extra_row(x)
        form.update({"name_" + x: pl["Name"], "type_" + x: pl["Type"], "months_" + x: str(max(0, pl.get("OptimizeEvery") or 0)),
                     "policy_" + x: pl.get("StartPolicy", ""), "cabotage_" + x: "0"})
    said = [W.save_players(dict(form, cabotage_P1="1")), W.save_players(form)]
    logs = [x for x in U.recent_log if "strict cabotage" in x and x not in seen]
    check("235: every Strict cabotage tick and untick is written to the log (%d lines; %s)" % (len(logs), said),
          len(logs) == 2 and "Players table: Me strict cabotage on (was off)" in logs[0]
          and "Players table: Me strict cabotage off (was on)" in logs[1] and "| PANEL |" in logs[0])
    # ---- 71.1 ----
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    today = list(U.current_date())
    A.grant_rights("P1", "CHI", 0, today, [1946, 2, 1])
    G.advance_to_next_month()
    first = S.players["P1"].get("StrandedSince")
    G.advance_days(27)
    later = S.players["P1"].get("StrandedSince")
    G.advance_days(4)
    check("71.1: an airline whose first landing rights become usable on 1 Feb is not stranded on 1 Feb (the days it waited do "
          "not count); with no route it is stranded 30 days later (%s, %s, %s)" % (first, later, S.players["P1"].get("StrandedSince")),
          first is None and later is None and S.players["P1"].get("StrandedSince") is not None)

def build71a_checks():
    """build 71a (Richard 9 Nov 2026): to-do 236, a cabin split in any whole percent, typed in number boxes; to-do 238, in a
    Regional game the Airports page's list of airports for sale says what limits it"""
    print("Build 71a")
    W = _web
    from airlinesim import fleet as FL, data as D
    # ---- 236 ----
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    ok = G.set_default_split("P1", [15, 85, 0]) if hasattr(G, "set_default_split") else FL.set_default_split("P1", [15, 85, 0])
    bad = FL.set_default_split("P1", [15, 80, 0])
    check("236: a split of any whole percent is taken (15/85/0), and one that does not add up to 100 is refused, saying what "
          "was given (%s | %s)" % (ok, bad),
          not starts(ok, "Rejected") and S.players["P1"]["DefaultSplit"] == [15, 85, 0] and starts(bad, "Rejected")
          and "first 15, economy 80, cargo 0 = 95%" in bad and D.valid_split_q([33, 67, 0]) and not D.valid_split_q([50, 60, -10]))
    page = W.page_fleet({})
    check("236: the Fleet page's split is three number boxes (0 to 100, step 1) showing the default split, with a note when "
          "they do not add up to 100",
          '<input type="number" name="f" value="15" min="0" max="100" step="1"' in page and 'name="e" value="85"' in page
          and 'name="c" value="0"' in page and "splitsum" in page and '<select name="f"' not in page)
    res = W.do_action({"do": "buy_aircraft", "type": "DC-3", "f": "15", "e": "85", "c": "0", "back": "/fleet"})
    check("236: an aircraft ordered with 15/85/0 is queued with that split (%s)" % res,
          starts(res, "Queued") and any(x["Args"].get("Split") == [15, 85, 0] for x in A.queued_actions("P1", "BuyAircraft")))
    seats = D.seats_from_split("DC-3", [15, 85, 0])
    check("236: the seats of an odd split follow the same rule (first class 2 units per seat): DC-3 15/85/0 gives %s" % (seats,),
          isinstance(seats, (list, tuple)) and sum(seats) > 0)
    # ---- 238 ----
    page = W.page_airports({})
    check("238: in a Global game the list is headed plain Airports for sale",
          "Airports for sale, sorted by" in page and "Airports for sale (available to" not in page)
    G.new_game(home_base="ATL", players=[{"Name": "Me", "Type": "Human", "Territory": "North America"},
                                         {"Name": "C1", "Type": "Computer", "Territory": "Latin America"}], game_type="Regional")
    W.UI["player"] = "P1"
    page = W.page_airports({})
    want = "Airports for sale (available to Me in North America, plus the shared ports)"
    check("238: in a Regional game it says what limits it: %s" % want, want + ", sorted by" in page)
    check("238: ... and the heading after the month's purchase says the same", W.sale_heading("P1") == want)


def build71b_checks():
    """build 71b (Richard 10 Nov 2026): to-do 243, automatic cabin layout studies every 1 January and 1 July, optional per
    airline (on by default), charged as a detailed study and skipped when the airline cannot afford it; the layout that earns
    most over all the routes the newest type flies; a warning while they run"""
    print("Build 71b")
    W = _web
    from airlinesim import market as MK
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    # to-do 244 (Richard 10 Nov 2026): off by default since; the rest of 243's checks play with them on
    check("244: the studies are off by default (config MarketStudy.LayoutStudies false, no switch set)",
          not MK.layout_studies_on("P1") and S.config["MarketStudy"]["LayoutStudies"] is False and "LayoutStudies" not in S.players["P1"])
    S.config["MarketStudy"]["LayoutStudies"] = True
    for code in ("CHI", "BOS"):
        S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    had = set(S.aircraft)
    for _ in range(3):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    keys = sorted(set(S.aircraft) - had)
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Chicago")
    G.create_route("P1", ["NYC", "BOS"], "Periodic", "Boston")
    G.advance_days(1)
    G.assign_route("P1", keys[0], "R0001")
    G.assign_route("P1", keys[1], "R0001")
    G.assign_route("P1", keys[2], "R0002")
    G.advance_days(1)
    r = MK.network_layout("P1")
    check("243: the study is of the newest type, over every route it flies, with that route's aircraft (%s)" % (
        {k: v for k, v in r.items() if k != "Seats"},),
          r.get("Type") == "DC-3" and r.get("Routes") == {"R0001": 2, "R0002": 1} and sum(r["Best"]) == 100
          and r["Profit"] >= r["NowProfit"])
    each = [PR.project_route(rid, n=n, typ="DC-3", split=list(r["Best"]))["Profit"] for rid, n in sorted(r["Routes"].items())]
    check("243: ... its profit is the sum of the routes' estimates with that layout", round(sum(each)) == r["Profit"])
    # the warning shown while the studies run
    seen = {}
    real = MK.network_layout

    def spy(p):
        seen["note"] = W.run_state()["note"]
        seen["html"] = W.study_note_html()
        return real(p)
    cash0 = S.players["P1"]["Cash"]
    price = MK.cost("detailed")
    MK.network_layout = spy
    try:
        n = MK.auto_layout_studies()
    finally:
        MK.network_layout = real
    st = S.players["P1"].get("LayoutStudy") or {}
    check("243: the study is charged as a detailed market study (%s) and its best layout becomes the default split (%s)" % (
        U.fmt_money(price), S.players["P1"]["DefaultSplit"]),
          n == 1 and round(cash0 - S.players["P1"]["Cash"], 2) == price and S.players["P1"]["DefaultSplit"] == list(st.get("Best", []))
          and st.get("Was") == [10, 80, 10] and st.get("Cost") == price and st.get("Routes") == ["R0001", "R0002"])
    check("243: ... aircraft already flying keep their cabins", all(S.aircraft[k]["Split"] == [10, 80, 10] for k in keys))
    check("243: ... the airline is told, with where to turn the studies off",
          any(m["Text"].startswith("Cabin layout study: for the DC-3 on 2 routes") and "Routes page, under Market study" in m["Text"]
              for m in S.messages))
    check("243: while the studies run, the clock's state carries a warning (%r)" % seen.get("note"),
          "Cabin layout studies" in (seen.get("note") or "") and "take a while" in seen["note"])
    check("243: ... drawn with a warning sign and a link to the switch, and gone once they finish",
          "\u26a0" in seen.get("html", "") and 'href="/routes#layoutstudies"' in seen["html"] and 'class="warn"' in seen["html"]
          and W.run_state()["note"] == "" and W.study_note_html() == "")
    page = W.page_routes({})
    check("243: the Routes page, under Market study, has the switch (ticked) and the last study",
          'id="layoutstudies"' in page and 'name="on" value="1" checked' in page and "Last study, " in page
          and page.index('id="study"') < page.index('id="layoutstudies"'))
    check("243: the page script puts the warning on every page while the clock runs", "studynote" in page and "st.note" in page)
    res = W.do_action({"do": "layout_studies", "back": "/routes#layoutstudies"})
    cash1 = S.players["P1"]["Cash"]
    check("243: the switch turns them off for this airline (%s), and then none is made or paid" % res,
          S.players["P1"]["LayoutStudies"] is False and not MK.layout_studies_on("P1") and MK.auto_layout_studies() == 0
          and S.players["P1"]["Cash"] == cash1 and 'name="on" value="1" checked' not in W.page_routes({}))
    check("243: the Game Admin may not use it", "layout_studies" in W.ADMIN_BLOCKED)
    W.do_action({"do": "layout_studies", "on": "1", "back": "/routes#layoutstudies"})
    S.players["P1"]["Cash"] = 100.0
    seen_msgs = len(S.messages)
    check("243: an airline that cannot afford the study gets none and pays nothing",
          MK.layout_studies_on("P1") and MK.auto_layout_studies() == 0 and S.players["P1"]["Cash"] == 100.0
          and any(m["Text"].startswith("No cabin layout study this half-year") for m in S.messages[seen_msgs:]))
    S.players["P1"]["Cash"] = cash1
    S.players["P1"].pop("LayoutStudy", None)
    while G.game_date() < [1946, 7, 1]:
        G.advance_to_next_month()
    st = S.players["P1"].get("LayoutStudy") or {}
    check("243: the game makes the studies on 1 July (and 1 January), not on other months (%s)" % (st.get("Date"),),
          st.get("Date") == [1946, 7, 1])
    c = D.default_config()
    c["MarketStudy"]["LayoutStudies"] = False
    G.new_game(home_base="NYC", config=c, players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    off = MK.layout_studies_on("P1")
    S.players["P1"]["LayoutStudies"] = True
    check("243: config MarketStudy.LayoutStudies false turns them off for airlines that never set their switch",
          not off and MK.layout_studies_on("P1"))


def build72_checks():
    """build 72 (three ways to play, step 1; Richard's go 10 Nov 2026): the way to play decides what is shown and a new
    game's defaults; seeds from the clock, TestSeed and Play this seed again; the Reprice order dropped (the Months column
    re-prices on a change of aircraft); Classic policy renamed Route idle; fleet limits per territory (Analytical Tool)"""
    print("Build 72")
    W = _web
    from airlinesim import ways as WY, policy as POL, regional as RG
    keep = {k: copy.deepcopy(W.UI.get(k)) for k in ("way", "players", "territory_mode", "terr_limits", "player")}
    try:
        _build72_ways(W, WY, POL, RG)
    finally:
        for k, v in keep.items():
            if v is None:
                W.UI.pop(k, None)
            else:
                W.UI[k] = v
        WY.set_way(None)
        WY.set_test_seed(None)
        W.save_settings()           # the way written to the settings file must not reach the groups that follow (--jobs=1)


def _build72_ways(W, WY, POL, RG):
    check("72: with no way chosen (tests, tools) everything is shown", WY.chosen() is None and WY.way() == "analytical"
          and all(WY.page_shown(k) for k, _ in W.PAGES + W.UTILITY_PAGES))
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "Two", "Type": "Computer"}])
    W.UI["player"] = "P1"
    W.UI["way"] = "classic"
    WY.set_way("classic")
    nav = W.layout("game", "Game", "")
    h = W.page_game({})
    # build 75g (Richard 15 Nov 2026): Classic has the Game Admin too (it sees the Log page)
    check("72 Classic: no Policy, Log, Tracking, Compare or Settings in the menus; Way to play and Game Admin there",
          not any('href="/%s"' % k in nav for k in ("policy", "log", "tracking", "compare", "settings"))
          and 'href="/routes"' in nav and 'href="/way"' in nav and "Game Admin</button>" in nav)
    check("72 Classic: the Game page has Months but no Policy at start, Territory, seed boxes or switches",
          "<th>Months</th>" in h and "Policy at start" not in h and "Strict cabotage" not in h and 'name="seed_mode"' not in h
          and not any('id="%s"' % k in h for k in ("weekly", "taxes", "connest", "debug", "positions", "analysis"))
          and 'name="world"' in h and "Play this seed again" not in h)
    # to-do 426 (Richard 19 Nov 2026): the note names the game in progress, not the next new game
    POL.start_with_preset("P1", "Coverage")
    hn = " ".join(W.hidden_notes())
    check("426 Classic: a game in progress with policy orders says it keeps them and a new Classic game starts without them",
          "The game in progress keeps its policy orders (Me: Coverage)" in hn and "A new Classic game starts without them" in hn)
    POL.start_with_preset("P1", "Off")
    check("75p: the top bar's link to the new-game form is called Link to Start new game",
          ">Link to Start new game</a>" in W.layout("game", "Game", "") and "Start a new game&hellip;" not in W.layout("game", "Game", ""))
    # to-do 427 (Richard 19 Nov 2026): Classic has its own start date; a later start is the Enhanced Game's
    check("427 Classic: the new-game form has the Start date box, not Aircraft at start or Starting position",
          'name="start"' in h and 'name="start_fleet"' not in h and 'name="position"' not in h)
    keep427 = {k: W.UI.get(k) for k in ("start_date", "start_position", "start_fleet", "players")}
    try:
        W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "StartPolicy": "Coverage", "Territory": "Global"},
                           {"Name": "C1", "Type": "Computer", "OptimizeEvery": 3, "StartPolicy": "", "Territory": "Global"}]
        W.UI["start_position"], W.UI["start_fleet"] = "nonesuch", 3
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "1990", "start": "1960-01-01", "question_action": "keep"})
        era = [a["Type"] for a in A.aircraft_of("P1")]
        check("427 Classic: Start date 1960-01-01 starts on 1 January 1960 with the Enhanced Game's later "
              "start (five era aircraft each and their cash; Aircraft at start 3 and the starting position ignored), Classic's "
              "rules, and no policy for the human (%s)" % st[:80],
              not st.startswith("Rejected") and S.config["StartDate"] == [1960, 1, 1] and len(era) == 5 and len(set(era)) == 1
              and era[0] != "DC-3" and len(A.aircraft_of("P2")) == 5 and S.players["P1"]["Cash"] > 0 and POL.all_off_q("P1")
              and (S.config.get("Taxes") or {}).get("On") is True and S.config["OtherAirlines"]["Strength"] == 0.5)
        check("427 Classic: the Game page says when the next game starts and with what",
              "The next new game starts on" in W.page_game({}) and "1960" in W.page_game({}))
        st = W.do_action({"do": "new_game", "home": "ATL", "end": "2010", "start": "", "question_action": "keep"})
        check("427 Classic: an empty Start date is the standard start, 1 January 1946 with $500,000",
              S.config["StartDate"] == [1946, 1, 1] and S.players["P1"]["Cash"] == 500000.0)
    finally:
        for k, v in keep427.items():
            if v is None:
                W.UI.pop(k, None)
            else:
                W.UI[k] = v
        G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "Two", "Type": "Computer"}])
    r = W.do_action({"do": "taxes", "on": "0"})
    check("72 Classic: a hidden box's action is refused, naming the way that shows it (%s)" % r,
          r.startswith("Rejected") and "Analytical Tool" in r and __import__("airlinesim.taxes", fromlist=["x"]).on_q())
    r2 = W.do_action({"do": "policy_text", "text": "Spend act"})
    check("72 Classic: the Policy page's actions are refused", r2.startswith("Rejected") and "Enhanced Game" in r2 and not W.admin_q())
    check("72 Classic: a hidden page gets a note naming the ways that show it",
          "the Enhanced Game and the Analytical Tool" in W.page_hidden("policy"))
    # to-do 254 (Richard 11 Nov 2026): and net worth history
    check("72 Classic: the Reports list is the statement, all airlines, routes, aircraft, net worth history and routes considered",
          [k for k, _ in W.REPORT_LIST if WY.report_shown(k)] == ["Statement", "Airlines", "Routes", "Aircraft", "History", "Considered"]
          and "Net worth history" in W.page_reports({"report": "History"}))
    items = W.find_index()
    check("72 Classic: Find lists no policy order, setting or Policy page; it lists Way to play",
          not any(i["Kind"] in ("policy order", "setting", "preset") or i["Page"] == "Policy" for i in items)
          and any(i["Text"] == "Way to play" for i in items))
    # a new game in Classic: taxes on (build 92, to-do 483), Other Airlines half, a seed from the clock, no territories, no policy at start
    W.UI["players"] = [{"Name": "Me", "Type": "Human", "OptimizeEvery": 1, "StartPolicy": "Autopilot", "Territory": "Europe, Africa and Middle East",
                        "StrictCabotage": True},
                       {"Name": "Two", "Type": "Computer", "OptimizeEvery": 3, "StartPolicy": "", "Territory": "North America",
                        "StrictCabotage": True}]
    W.UI["territory_mode"] = "Regional"
    r = W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72/483 Classic new game: taxes on, Other Airlines 0.5, seed from the clock, Global, by hand (%s)" % r[:60],
          r.startswith("New game") and S.config["Taxes"]["On"] is True and S.config["OtherAirlines"]["Strength"] == 0.5
          and S.config["SeedChoice"] == "random" and not RG.on_q() and POL.all_off_q("P1"))
    check("72 Classic: the Game page says the Players table is Regional (shown in the other ways)",
          any("next new game is Regional" in n for n in W.hidden_notes()))
    seed1 = S.config["RandomSeed"]
    W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72 Classic: two games in a row take different seeds", S.config["RandomSeed"] != seed1)
    # Enhanced Game
    r = W.do_action({"do": "set_way", "way": "enhanced"})
    nav = W.layout("game", "Game", "")
    h = W.page_game({})
    check("72 Enhanced: Policy and Log shown, Tracking, Compare and Settings not (%s)" % r[:40],
          r.startswith("Way to play: Enhanced Game") and 'href="/policy"' in nav and 'href="/log"' in nav
          and not any('href="/%s"' % k in nav for k in ("tracking", "compare", "settings")))
    check("72 Enhanced: Policy at start and Territory shown, Strict cabotage and the switches not; Play this seed again shown",
          "Policy at start" in h and 'name="mode"' in h and "Strict cabotage" not in h and 'id="taxes"' not in h
          and "Play this seed again" in h)
    r = W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72 Enhanced new game: Other Airlines 1, taxes on, Regional, no strict cabotage, Autopilot at start (%s)" % ((
        r[:50], S.config["OtherAirlines"]["Strength"], S.config["Taxes"]["On"], RG.on_q(), [S.players[x].get("StrictCabotage") for x in S.players],
        S.players["P1"].get("StartPolicy"), S.config.get("MaxFleetSize")),),
          S.config["OtherAirlines"]["Strength"] == 1.0 and S.config["Taxes"]["On"] and RG.on_q()
          and not any(S.players[x].get("StrictCabotage") for x in S.players) and S.players["P1"].get("StartPolicy") == "Autopilot"
          and S.config["MaxFleetSize"] == 100)
    seed, wseed = S.config["RandomSeed"], S.config["WorldSeed"]
    r = W.do_action({"do": "replay_seed"})
    check("72 Enhanced: Play this seed again starts the game again with its seed (%s)" % r[:50],
          S.config["RandomSeed"] == seed and S.config["SeedChoice"] == "replay" and S.config["WorldSeed"] == wseed)
    WY.set_test_seed(777)
    W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72: a test seed (run.py --seed) overrides the clock", S.config["RandomSeed"] == 777 and S.config["SeedChoice"] == "test"
          and "Test seed 777" in W.page_game({}))
    WY.set_test_seed(None)
    # Analytical Tool: fleet limits per territory
    W.do_action({"do": "set_way", "way": "analytical"})
    r = W.do_action({"do": "fleet_limits", "lim_0": "50", "lim_2": "30", "lim_1": ""})
    W.UI["players"][0]["Territory"] = "Europe, Africa and Middle East + North America"
    W.UI["players"][1]["Territory"] = "Latin America"
    W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72 Analytical: a Regional airline's fleet limit is the sum of its territories' (%s); one with a territory without "
          "a limit has none" % r, A.max_fleet("P1") == 80 and A.max_fleet("P2") >= 10 ** 9
          and S.config["Regional"]["TerritoryFleetLimits"] == {"North America": 50, "Europe, Africa and Middle East": 30}
          and S.players["P1"].get("StrictCabotage"))
    W.UI["terr_limits"] = {}
    W.do_action({"do": "new_game", "home": "NYC", "end": "1950"})
    check("72 Analytical: no limits given, a Regional game has no fleet limit", A.max_fleet("P1") >= 10 ** 9)
    # the Reprice order dropped; Classic renamed Route idle
    check("72: Reprice is no longer an order, and no built-in policy names it",
          "Reprice" not in POL.ORDER_BY_KEY and not any("Reprice" in t for t in POL.PRESETS.values()))
    check("72: the Classic policy is called Route idle; an old StartPolicy Classic still loads it",
          "Route idle" in POL.PRESETS and "Classic" not in POL.PRESETS and POL.preset_text("Classic") == POL.PRESETS["Route idle"])
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "Two", "Type": "Inactive"}])
    res = POL.set_policy_text("P1", POL.PRESETS["Autopilot"] + "Reprice act\n")
    check("72: a policy with a Reprice line loads, the line made a note (%s)" % res[-120:],
          not res.startswith("Rejected") and "no longer needed" in res and "# Reprice act" in S.players["P1"]["Policy"]["Text"])
    POL.set_policy_text("P1", POL.PRESETS["Off"])
    S.rights["TCHI"] = {"Id": "TCHI", "Player": "P1", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    a1 = A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    a2 = A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Chicago")
    G.advance_days(1)
    G.assign_route("P1", a1, "R0001")
    G.advance_days(1)
    G.advance_days(1)
    q0 = [m["Text"] for m in S.messages if "re-priced at the end of today" in m.get("Text", "")]
    G.assign_route("P1", a2, "R0001")
    G.advance_days(2)
    q1 = [m["Text"] for m in S.messages if "re-priced at the end of today" in m.get("Text", "")]
    check("72: with Months 1 and the policy Off, a route is re-priced the day its aircraft change in number (%s)" % (q1[-1:],),
          len(q1) == len(q0) + 1 and "went from 1 to 2" in q1[-1])
    S.aircraft[a2]["Type"] = "DC-4"
    G.advance_days(2)
    q2 = [m["Text"] for m in S.messages if "re-priced at the end of today" in m.get("Text", "")]
    check("72: ... and the day they change type (%s)" % (q2[-1:],), len(q2) == len(q1) + 1 and "changed type" in q2[-1])
    S.players["P1"]["OptimizeEvery"] = 0
    G.unassign_route("P1", a2)
    G.advance_days(2)
    q3 = [m["Text"] for m in S.messages if "re-priced at the end of today" in m.get("Text", "")]
    check("72: Months 0: nothing re-prices the fares", len(q3) == len(q2))


def build73_checks():
    """build 73 (flow model phase F1, Richard's go 10 Nov 2026 21:59Z): the flow model as an estimator beside today's
    estimates (Try a route and the Route outlook: Network effect; Reports, Flow model against last month), changing nothing
    in the game; standard library only"""
    print("Build 73")
    W = _web
    from airlinesim import flow as FL, ways as WY
    from airlinesim.flow import network as NW, solve as SV
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    for code in ("CHI", "BOS", "WAS", "PIT"):
        S.rights["T" + code] = {"Id": "T" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    had = set(S.aircraft)
    for _ in range(4):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    keys = sorted(set(S.aircraft) - had)
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Chicago")
    G.create_route("P1", ["NYC", "BOS"], "Periodic", "Boston")
    G.create_route("P1", ["CHI", "PIT"], "Periodic", "Pittsburgh")
    G.advance_days(1)
    for k, rid in zip(keys, ("R0001", "R0001", "R0002", "R0003")):
        G.assign_route("P1", k, rid)
    G.advance_days(2)
    srcs = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(os.path.dirname(FL.__file__), "*.py")))
    check("73: the flow package uses the standard library only (no numpy or scipy)",
          not re.search(r"^\s*(import|from)\s+(numpy|scipy)", srcs, re.M))
    e = FL.estimate()
    check("73: the month's estimate has every route with aircraft (%s)" % sorted(e["Routes"]),
          set(e["Routes"]) == {r for r, acs in PR.route_index()["ByRoute"].items() if acs and r in S.routes} >= {"R0001", "R0002"}
          and e["Days"] == U.days_in_month(*U.current_ym()))
    a = e["Airlines"]["P1"]
    check("73: ... the airline's figures are the sum of its routes'",
          abs(a["Profit"] - sum(r["Profit"] for r in e["Routes"].values())) < 1e-6 * max(1.0, abs(a["Profit"]))
          and abs(a["Profit"] - (a["Revenue"] + a["Mail"] - a["Handling"] - a["Flying"] - a["Fees"] - a["Ownership"])) < 1e-6 * max(1.0, a["Revenue"]))
    ok = True
    for c in range(3):
        net, sol = e["nets"][c], e["sols"][c]
        ok = ok and all(ld <= cap * 1.001 + 1e-6 for ld, cap in zip(sol["Load"], net.C)) and all(0.0 <= f <= 1.0 + 1e-9 for f in sol["Phi"])
    check("73: no leg carries more than its seats, and every acceptance is between 0 and 1", ok)
    check("73: the estimate is kept until the day, routes, aircraft or fares change", FL.estimate() is e)
    snap = json.dumps([S.routes, S.aircraft, S.players, S.clock], sort_keys=True, default=str)
    x = FL.network_effect("P1", ["NYC", "WAS"], "DC-3", 2)
    check("73: a new route's network effect: the route carries travellers and the airline's change is worked out (%s)" % (
        {k: round(v) for k, v in x["Airline"].items()},),
          x["Route"]["Passengers"] > 0 and x["Airline"]["Passengers"] > 0 and x["Flown"] > 0)
    y = FL.route_effect("R0002")
    check("73: an existing route's own figures are the estimate's, and taking it out loses the airline what it adds",
          abs(y["Route"]["Profit"] - e["Routes"]["R0002"]["Profit"]) < 1e-6 and y["Airline"]["Passengers"] > 0)
    check("73: nothing in the game changed (routes, aircraft, airlines, clock), and the route index is as before",
          json.dumps([S.routes, S.aircraft, S.players, S.clock], sort_keys=True, default=str) == snap
          and "_FLOW" not in PR.route_index()["ByRoute"] and FL.estimate() is not None)
    G.set_route_prices("P1", "R0001", [[p * 1.2 for p in leg] for leg in S.routes["R0001"]["Prices"]])
    G.advance_days(1)
    check("73: a change of fares (and of day) works the estimate out again", FL.estimate() is not e)
    # the exact seat law: on a full leg, sales get the seats the priority riders leave
    net = NW.paths(NW.build(), 1)
    net.C = [c * 0.2 for c in net.C]
    sol = SV.solve(net, tol=1e-7)
    check("73: with seats cut to a fifth the legs fill to their seats and no further",
          all(abs(ld - c) <= 1e-3 * c + 1e-6 for ld, c in zip(sol["Load"][:net.nlegs], net.C[:net.nlegs]) if c > 0))
    # what each way shows
    keep = W.UI.get("way")
    try:
        WY.set_way("classic")
        h = W.try_route_html("P1", "NYC-PIT", "/routes#try", hidden_fields=())
        check("73 Classic: no Network effect button, no flow model report",
              "Network effect" not in h and "Add flow model figures" not in W.page_routes({})
              and "FlowModel" not in [k for k, _ in W.REPORT_LIST if WY.report_shown(k)])
        WY.set_way("enhanced")
        h = W.try_route_html("P1", "NYC-PIT", "/routes#try", hidden_fields=())
        h2 = W.try_route_html("P1", "NYC-PIT", "/routes#try", hidden_fields=(), flow=True)
        check("73 Enhanced: Try a route has the button, and pressed it shows the route, the other routes and the airline",
              "Network effect (flow model)" in h and "Your airline as a whole" in h2 and "Your other routes" in h2)
        h3 = W.page_routes({"flow": "1"})
        check("73 Enhanced: the Route outlook adds the flow model's profit on request, and a route's card its network effect",
              "Add flow model figures" in W.page_routes({}) and "Flow model profit per month" in h3
              and "What this route adds" in W.page_routes({"route": "R0001"})
              and "Your airline as a whole" in W.page_routes({"route": "R0001", "routeflow": "1"}))
        check("73 Enhanced: no flow model report", "FlowModel" not in [k for k, _ in W.REPORT_LIST if WY.report_shown(k)])
        WY.set_way("analytical")
        G.advance_days(U.days_in_month(*U.current_ym()) + 1 - S.clock["Date"][2])
        r = FL.against_last_month()
        row = [x for x in r["Airlines"] if x["Airline"] == "P1"][0]
        check("73 Analytical: Flow model against last month: passengers within 15%% of what flew (%s)" % (row["Passengers"],),
              row["Passengers"][1] > 0 and abs(row["Passengers"][0] / row["Passengers"][1] - 1.0) < 0.15)
        h = W.page_reports({"report": "FlowModel", "go": "1"})
        check("73 Analytical: the report page shows it", "flow model against the simulator" in h and "R squared" in h)
        from airlinesim import api as API
        c1, a1 = API.get("/api/page/routes", "try=NYC-PIT&flow=1")
        c2, a2 = API.get("/api/page/reports", "report=FlowModel&go=1")
        e1 = a1["data"]["try"]["flow"]["effect"]
        txt = API.dumps(a1).decode() + API.dumps(a2).decode()
        check("73 (239): the interface has the same figures, as numbers and references, with no HTML",
              c1 == 200 and c2 == 200 and isinstance(e1["airline"]["profit_a_month"], float)
              and e1["route_itself"]["passengers_a_month"] > 0 and a2["data"]["flow_model"]["airlines"][0]["ref"] == "airline"
              and "<p" not in txt and "<table" not in txt)
    finally:
        WY.set_way(keep)


def build74_checks():
    """build 74 (flow model phase F2, Richard's go 10 Nov 2026 23:56Z): Flow mode, passengers settled once a period by the
    flow model while the aircraft fly day by day; policies daily, weekly or monthly; traveller tracing from the flow"""
    print("Build 74")
    W = _web
    from airlinesim import policy as POL, saveload as SL
    from airlinesim.flow import mode as FM, trace as TRC, network as NW
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=7, players=[{"Name": "A%d" % i, "Type": "Computer", "OptimizeEvery": 3} for i in range(1, 4)])
    check("74: a new game settles passengers day by day unless asked", not FM.on_q() and FM.period_kind() == "week"
          and FM.policy_every() == "weekly")
    for _ in range(5):
        G.advance_to_next_month()
    res = W.do_action({"do": "flow_mode", "mode": "flow", "period": "week", "policies": "weekly"})
    check("74: the Game page switch turns Flow mode on, says so, logs it and remembers it for new games",
          FM.on_q() and "flow model once a week" in res and W.UI.get("flow_mode") == "flow"
          and W.new_game_config().get("PassengersBy") == "flow" and any("passengers settled by the flow model" in x for x in U.recent_log))
    S.config["Debug"] = True
    DBG.save_dir["dir"] = DEBUG_DIR
    DBG.pending["text"] = None
    ticks = []
    real = POL.daily_tick
    POL.daily_tick = lambda: (ticks.append(tuple(U.current_date())), real())[1]
    cash0 = {p: S.players[p]["Cash"] for p in S.players}
    try:
        G.advance_to_next_month()
    finally:
        POL.daily_tick = real
    check("74: in Flow mode the Debug checks find nothing wrong (cash reconciles with the statement to the cent) (%s)" % (
        str(DBG.pending["text"])[:200],), DBG.pending["text"] is None)
    check("74: weekly policies run on the 1st, 8th, 15th, 22nd and 29th only (%s)" % ([d[2] for d in ticks],),
          sorted({d[2] for d in ticks}) == [x for x in (1, 8, 15, 22, 29) if x <= U.days_in_month(*ticks[0][:2])])
    mi = U.current_month_index() - 1
    st = S.stats[str(mi)]
    rows = [v for k, v in st.items() if not k.endswith("|*|*|*|*")]
    pax = sum(v[4] + v[5] for v in rows)
    seats = sum(v[1] + v[2] for v in rows)
    check("74: the month's flights carried passengers and earned revenue, within their seats (%d of %d seats)" % (pax, seats),
          pax > 0 and pax <= seats * 1.0001 and sum(v[7] + v[8] + v[9] for v in rows) > 0)
    check("74: departures stay whole numbers in the statistics", all(v[0] == int(v[0]) for v in rows))
    nw = FM.LAST["nw"]
    tot = sum(sum(c) for c in nw["cap"])
    flown = sum(sum(d["Seats"]) for ds in FM.LAST["ByLeg"].values() for d in ds)
    check("74: the period's network has the seats that flew, and the period's share of the month's demand",
          abs(tot - flown) < 1e-6 * max(1.0, flown) and abs(nw["Scale"] - FM.LAST["Days"] / float(U.days_in_month(*nw["ym"]))) < 1e-12)
    # tracing
    LS = TRC.src()      # to-do 425: the last full week when the month ended with a short period
    net, sol = LS["nets"][1], LS["sols"][1]
    code = max({net.mk[P["m"]]["Key"][0] for P in net.P if P["Kind"] != "OA"},
               key=lambda o: sum(x for P, x in zip(net.P, sol["X"]) if net.mk[P["m"]]["Key"][0] == o))
    want = sum(x for c in (0, 1) for P, x in zip(LS["nets"][c].P, LS["sols"][c]["X"])
               if LS["nets"][c].mk[P["m"]]["Key"][0] == code and x > 1e-9)
    got = sum(r["Travellers"] for r in TRC.sums_from(code))
    check("74 tracing: the exact sums from %s add up to the flow model's travellers from there" % code, abs(got - want) < 1e-6 * max(1, want) and got > 0)
    a, b = TRC.sample(10, 3), TRC.sample(10, 3)
    check("74 tracing: sampled travellers ride actual departures of the period, in order, and the same seed gives the same ones",
          a == b and len(a) == 10 and all(h["Departs"] <= h2["Departs"] for t in a for h, h2 in zip(t["Hops"], t["Hops"][1:]))
          and all(t["Hops"] for t in a))
    h = W.page_reports({"report": "FlowTraces", "from": code, "sample": "5"})
    check("74 tracing: the Reports page shows the sums and the sampled travellers", "Where the travellers from" in h
          and "sampled travellers" in h)
    # to-do 423 (Richard 19 Nov 2026): the Map draws the paths of the travellers on a leg, from start to destination
    rid, L0, la, lb = max(TRC.leg_choices(), key=lambda t: sum(r["Travellers"] for r in TRC.sums_on_leg(t[0], t[1])))
    paths = TRC.paths_on_leg(rid, L0)
    sums = TRC.sums_on_leg(rid, L0)
    check("423: the paths on a leg hold the same travellers as the leg's sums, each from its start to its destination "
          "through the leg (%s leg %d, %d paths)" % (rid, L0 + 1, len(paths)),
          paths and abs(sum(r["Travellers"] for r in paths) - sum(r["Travellers"] for r in sums)) < 1e-6 * max(1.0, sum(r["Travellers"] for r in sums))
          and all(r["Stops"][0] == r["From"] and r["Stops"][-1] == r["To"] and [rid, L0] in r["Hops"]
                  and any(a == la and b == lb for a, b in zip(r["Stops"], r["Stops"][1:])) for r in paths))
    h = W.page_reports({"report": "FlowTraces", "route": rid, "leg": str(L0 + 1)})
    m = re.search(r'href="(/map\?[^"]*trace=[^"]+)"', h)
    check("423: Reports, Traveller traces links the leg's travellers to the Map", m is not None and "Draw their paths on the Map" in h)
    q = dict(urllib.parse.parse_qsl(m.group(1).replace("&amp;", "&").split("?", 1)[1])) if m else {}
    hm = W.page_map(q)
    from airlinesim.pages.map import data_map
    f, _b = data_map(q)
    tr = f["traces"]
    check("423: the Map draws one line per itinerary with an arrowhead, the traced leg, the words above and the table "
          "under it, zoomed to the airports (%d lines)" % hm.count('class="trace"'),
          'id="tracelayer"' in hm and hm.count('class="trace"') == len(tr["paths"]) > 0 and 'marker-end="url(#trarrow)"' in hm
          and 'class="traceleg"' in hm and "Traveller paths on " in hm and 'id="maptraces"' in hm and q.get("region") == "custom"
          and abs(sum(t["travellers"] for t in tr["paths"]) + tr["left_out"]["travellers"] - tr["total_travellers"]) < 1e-6 * max(1.0, tr["total_travellers"]))
    check("423: the map form offers every leg of the period, and a map without a chosen leg draws no paths",
          'name="trace"' in hm and "%s:%d" % (rid, L0 + 1) in hm and 'id="tracelayer"' not in W.page_map({"region": "World"}))
    # saves keep the mode
    d = tempfile.mkdtemp()
    SL.save_game("FlowTest", d)
    S.config["PassengersBy"] = "day"
    G.load_game("FlowTest", d)
    check("74: a save keeps Flow mode and its choices", FM.on_q() and FM.policy_every() == "weekly")
    # monthly policies and periods
    W.do_action({"do": "flow_mode", "period": "month", "policies": "monthly"})
    ticks = []
    POL.daily_tick = lambda: (ticks.append(tuple(U.current_date())), real())[1]
    try:
        n = G.advance_days(1) and SIM.advance_step(40)
    finally:
        POL.daily_tick = real
    check("74: a month period plays to the month's end in one step, the policies only on the 1st (%s)" % ([t[2] for t in ticks],),
          S.clock["Date"][2] == 1 and {t[2] for t in ticks} <= {1} and DBG.pending["text"] is None)
    # to-do 424 (Richard 19 Nov 2026): "No one-way trip by a passenger should ever visit the same airport more than once"
    rep_paths = [(c, P) for c in (0, 1) if LS["nets"][c] is not None for P in LS["nets"][c].P if P["Kind"] != "OA"]
    def _stops(P):
        ls = TRC._legs(P)
        return [LS["nw"]["legs"][ls[0]]["From"]] + [LS["nw"]["legs"][l]["To"] for l in ls] if ls else []
    check("424: no itinerary of the flow model visits an airport twice (%d itineraries)" % len(rep_paths),
          rep_paths and all(len(set(_stops(P))) == len(_stops(P)) for c, P in rep_paths))
    fake = [{"Id": "RX1", "Owner": "P1", "Type": "Periodic", "Airports": ["PHL", "NYC"]},
            {"Id": "RX2", "Owner": "P1", "Type": "Periodic", "Airports": ["NYC", "PHL", "LAX"]}]
    c2 = A.compute_connections(fake)
    c3 = A.compute_connections(fake + [{"Id": "RX3", "Owner": "P1", "Type": "Periodic", "Airports": ["NYC", "LAX"]}])
    check("424: a connection Philadelphia-New York-Los Angeles is not sold on a flight back through Philadelphia, but is on "
          "a nonstop from New York (%s; %s)" % ([x[0] for x in c2.get("PHL|NYC", [])], [x[0] for x in c3.get("PHL|NYC", [])]),
          "LAX" not in [x[0] for x in c2.get("PHL|NYC", [])] and "LAX" in [x[0] for x in c3.get("PHL|NYC", [])]
          and not A.onward_ok("PHL", "LAX", PR.distance("PHL", "NYC"), ["NYC", "PHL", "LAX"], 2400.0)
          and A.onward_ok("PHL", "LAX", PR.distance("PHL", "NYC"), ["NYC", "LAX"], PR.distance("NYC", "LAX")))
    # to-do 425 (Richard 19 Nov 2026): a period shorter than a week (a month's end) traces the last full week instead
    if FM.LAST_FULL.get("nets"):
        keep = FM.LAST["Days"]
        FM.LAST["Days"] = 3
        try:
            h3 = W.page_reports({"report": "FlowTraces", "from": code})
            check("425: after a period of 3 days the traces are the last full week's, and the page says so",
                  TRC.src() is FM.LAST_FULL and "Last full week settled" in h3 and "shorter than a week" in h3)
        finally:
            FM.LAST["Days"] = keep
    check("425: a period of a week or more is traced itself", FM.LAST["Days"] < 7 or TRC.src() is FM.LAST)
    hn = W.page_map({"trace": "NOPE:1"})
    check("423: a leg that is not there says so in words and draws nothing",
          'id="tracelayer"' not in hn and ("No traveller paths" in hn or "Nobody rode" in hn))
    # to-do 428 (Richard 19 Nov 2026): every estimate tries several fares and keeps the best
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    from airlinesim import ai as AI
    pc = AI.ai_pair_counts()
    r0 = {"Id": "_new", "Owner": "P1", "Name": "_new", "Type": "Periodic", "Airports": ["NYC", "CHI"], "ThroughPrices": {}, "Spacing": True}
    seat_only = PR._project(dict(r0, Prices=PR.demand_fares(r0, "DC-3", D.seats_from_split("DC-3", S.players["P1"]["DefaultSplit"]), 1, pc)), 1, "DC-3")
    prices, best = PR.estimate_fares(r0, "DC-3", 1, pc)
    tries = [PR._project(dict(r0, Prices=[[mp["Pref"][c] * m for c in range(3)] for mp in [DM.market_params("NYC", "CHI", U.current_ym())] * 2]), 1, "DC-3")["Profit"]
             for m in PR.FARE_TRIES]
    check("428: the estimate keeps the most profitable of the seats fare and the reference-fare multiples (%.0f; seats fare %.0f)" % (
              best["Profit"], seat_only["Profit"]),
          best["Profit"] >= seat_only["Profit"] - 1e-6 and best["Profit"] >= max(tries) - 1e-6 and best["Fares"] == prices
          and (best["FareFactor"] is None or best["FareFactor"] in PR.FARE_TRIES))
    check("428: Try a route and the policies' estimate (project_new_stops) use those fares",
          abs(PR.project_new_stops("P1", ["NYC", "CHI"], "DC-3", 1, pc)["Profit"] - best["Profit"]) < 1e-6)
    tr = RP.try_route("P1", "NYC-CHI")
    h428 = W.page_routes({"try": "NYC-CHI"})
    check("428: each Try a route row says the economy fare it used and how it was chosen",
          tr["Rows"] and all(x["Fare"]["Fare"] is not None for x in tr["Rows"]) and "<th>Fare</th>" in h428
          and ("the usual)" in h428 or "set for its seats)" in h428))
    # Richard 19 Nov 2026: resting the pointer on an aircraft type on the Game page in mid-game gives its performance and costs
    G.advance_days(1)
    hg = W.page_game({})
    import re as _re
    tips = _re.findall(r'title="(Viscount: [^"]*)"', hg)
    check("75q: in mid-game each aircraft type on the Game page tells its performance and its costs at this year's prices",
          tips and "Range 1,725 miles" in tips[0] and "a flying hour $" in tips[0] and "new $" in tips[0]
          and "ownership $" in tips[0] and "rest the pointer on a type" in hg)
    # Richard 19 Nov 2026: a page opened again (the next aircraft's Aircraft details) opens where it was left
    lay = W.layout("fleet", "Fleet", "")
    check("75p: every page remembers where it was left and opens there again (not at the top)",
          "'asPlace:' + location.pathname" in lay and "pagehide" in lay)
    # Richard 20 Nov 2026: Create on a route study took him to the Routes page; a button that opens no other page leaves
    # you on the page where you pressed it (its query kept, no jump to a #place)
    import re as _re2
    from airlinesim.views import reports as VR
    cc = VR.create_cell({"A": "NYC", "B": "CHI", "Type": "Viscount", "Aircraft": 1, "Pair": "NYC-CHI"})
    backs = _re2.findall(r'name="back" value="([^"]*)"', lay + W.page_game({}) + W.page_routes({}))
    check("75r: Create on a route study, the top bar's buttons and the page's own buttons come back to the same page",
          'name="back" value="here"' in cc and W.safe_back("here", "http://localhost:8000/reports?report=Considered")
          == "/reports?report=Considered" and W.safe_back("here") == "/game" and "fillHere" in lay
          and not [b for b in backs if "#" in b] and 'name="back" value="/reports"' not in lay)
    W.do_action({"do": "flow_mode", "mode": "day"})
    check("74: back to day by day: the remembered choice for new games follows",
          not FM.on_q() and W.new_game_config().get("PassengersBy") == "day")
    S.config["Debug"] = False
    W.UI["flow_mode"] = None
    W.UI["flow_period"] = None
    W.UI["flow_policies"] = None
    W.save_settings()


def todo244_254_checks():
    """to-do 244 (Richard 10 Nov 2026: layout studies off by default, the Fleet page's invitation, other airlines' layout
    changes in market studies) and 246-254 (Richard 11 Nov 2026, comments from testing Classic)"""
    print("To-dos 244, 246-254")
    W = _web
    from airlinesim import ways as WY, market as MK, fleet as F
    keep = {k: copy.deepcopy(W.UI.get(k)) for k in ("way", "player", "way_seed", "pages")}
    try:
        _todo244(W, MK, F)
        _todo246_254(W, WY, MK)
        _todo255(W)
        _todo256()
        _todo257(W)
        _todo276_297(W)
    finally:
        for k, v in keep.items():
            if v is None:
                W.UI.pop(k, None)
            else:
                W.UI[k] = v
        WY.set_way(None)
        W.save_settings()


def _todo244(W, MK, F):
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"},
                                         {"Name": "Three", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    check("244: cabin layout studies are off by default, for every airline", not any(MK.layout_studies_on(x) for x in ("P1", "P2")))
    check("244: the starting fleet is the original layout, not a change", not any(S.players[x].get("LayoutChanges") for x in S.players))
    a1 = A.create_aircraft("P2", "DC-3", list(S.players["P2"]["DefaultSplit"]), G.game_date(), "NYC")
    F.note_layout("P2", a1)
    check("244: an aircraft delivered with a layout the airline already flies is no change", not S.players["P2"].get("LayoutChanges"))
    st1 = MK.study("P1", "NYC-BOS", "quick")
    row = next(x for x in st1["Competitors"] if x["Airline"] == "P2")
    parts = W.study_parts(st1)
    check("244: a first study lists every other airline that plays, not changed, as a first study",
          st1["PrevStudy"] is None and [x["Airline"] for x in st1["Competitors"]] == ["P2"] and not row["Changed"]
          and row["Since"] is None and parts[-1][0] == "Other airlines' cabin layouts"
          and parts[-1][3][0]["Since your last study"] == "first study" and parts[-1][3][0]["Changed its layout"] == "no")
    G.advance_to_next_month()
    a2 = A.create_aircraft("P2", "DC-3", [20, 80, 0], G.game_date(), "NYC")
    F.note_layout("P2", a2)
    ch = S.players["P2"].get("LayoutChanges") or []
    check("244: a delivery with a layout the airline flies on no other aircraft is a change, dated",
          len(ch) == 1 and ch[0]["Date"] == G.game_date() and ch[0]["Split"] == [20, 80, 0] and ch[0]["Aircraft"] == a2)
    st2 = MK.study("P1", "NYC-CHI", "quick")
    row = next(x for x in st2["Competitors"] if x["Airline"] == "P2")
    cells = W.study_parts(st2)[-1][3][0]
    check("244: the next study says it changed, when, and that it was after the last study; no layout, no profit (%s)" % (cells,),
          st2["PrevStudy"] == st1["Date"] and row["Changed"] and row["Since"] is True and cells["Changed its layout"] == "yes"
          and cells["Since your last study"] == "yes" and cells["Latest change"] == "%s %d" % (U.MONTH_NAMES[ch[0]["Date"][1] - 1], ch[0]["Date"][0])
          and set(cells) == {"Airline", "Changed its layout", "Latest change", "Since your last study"})
    st3 = MK.study("P1", "NYC-WAS", "quick")
    check("244: a study after that change says not since the last study", next(
        x for x in st3["Competitors"] if x["Airline"] == "P2")["Since"] is False)
    S.aircraft[a1]["Status"] = "Refit"
    S.aircraft[a1]["Split"] = [0, 90, 10]
    F.finish_refit(a1)
    ch = S.players["P2"]["LayoutChanges"]
    check("244: an aircraft back from a refit with a new layout is a change too", ch[0]["Aircraft"] == a1 and ch[0]["Split"] == [0, 90, 10])
    real = MK.newest_type_routes
    try:
        MK.newest_type_routes = lambda p: ("DC-3", {"R%d" % i: 1 for i in range(MK.INVITE_ROUTES - 1)})
        few = MK.layout_invite("P1")
        MK.newest_type_routes = lambda p: ("DC-3", {"R%d" % i: 1 for i in range(MK.INVITE_ROUTES)})
        inv = MK.layout_invite("P1")
        from airlinesim.views.fleet import layout_invite_html
        html = layout_invite_html(inv)
        S.players["P1"]["LayoutStudies"] = True
        on = MK.layout_invite("P1")
    finally:
        MK.newest_type_routes = real
        S.players["P1"].pop("LayoutStudies", None)
    check("244: the Fleet page invites to the layout studies only from %d routes of the newest type, and only while they are "
          "off" % MK.INVITE_ROUTES, few is None and inv and inv["routes"] == MK.INVITE_ROUTES and on is None
          and 'href="/routes#layoutstudies"' in html and "Off by default" in html)


def _todo246_254(W, WY, MK):
    from airlinesim.views.game import page_game
    from airlinesim.views.way import page_way
    from airlinesim.views.map import page_map
    from airlinesim.views.fleet import page_fleet, page_route_menu
    from airlinesim.pages.way import data_way
    from airlinesim.pages.game import data_game
    WY.set_way(None)
    W.UI.pop("way", None)
    W.UI.pop("way_seed", None)
    W.start_default_game()
    before = (S.config["Taxes"]["On"], S.config.get("SeedChoice"))
    res = W.do_action({"do": "set_way", "way": "classic"})
    check("248, 249: choosing Classic sets the game not started yet up again with Classic's settings: taxes on, half-strength "
          "Other Airlines, a seed from the clock (%s; was %s)" % (res[:90], before),
          "set up again" in res and S.config["Taxes"]["On"] is True and S.config["OtherAirlines"]["Strength"] == 0.5
          and S.config.get("SeedChoice") == "random" and W.game_not_begun_q())
    check("248: no note in Classic that taxes and depreciation are hidden", not any("axes" in n for n in W.hidden_notes()))
    W.UI["player"] = "P1"
    h = page_game({})
    check("246: every page has the Way to play link in its top bar", 'href="/way"' in h and "Way to play: Classic" in h)
    f = data_game({})[0]
    check("250: Classic shows no stop-the-clock boxes for policy events", {x["stop"] for x in f["stops"]}.isdisjoint(SIM.POLICY_STOPS)
          and "policy routes idle" not in h)
    w = {x["way"]: x["new_game"] for x in data_way({})[0]["ways"]}
    check("247: the Way to play page lists what a new game takes in each way (%s)" % (w["classic"],),
          w["classic"]["other_airlines_strength"] == 0.5 and w["classic"]["taxes"] and w["enhanced"]["taxes"]
          and w["enhanced"]["other_airlines_strength"] == 1.0 and w["classic"]["seed"] == "clock"
          and "A new game started now" in page_way({}))
    res = W.do_action({"do": "way_seed", "mode": "fixed", "seed": "4242"})
    fixed = W.new_game_seeds()
    bad = W.do_action({"do": "way_seed", "mode": "fixed", "seed": "x"})
    W.do_action({"do": "way_seed", "mode": "clock"})
    # to-do 324 (build 74h): the fixed seed sets the world seed too
    check("249: the Way to play page's seed: always one number, or a new one from the clock (%s)" % (res,),
          fixed == (4242, 4242) and bad.startswith("Rejected") and W.new_game_seeds()[0] == "random"
          and data_way({})[0]["seed"]["mode"] == "clock")
    check("251: the map shows sizes until the map form leaves the box unticked",
          'name="size" value="1" checked' in page_map({}) and 'name="size" value="1" checked' not in page_map({"cf": "1"}))
    check("252: a table keeps its sort under its column headings", "heads.map(function (h) { return h.textContent.trim(); })" in h)
    check("254: Classic lists Net worth history among the reports", WY.report_shown("History"))
    S.rights["TBOS"] = {"Id": "TBOS", "Player": "P1", "Airport": "BOS", "Price": 0.0, "Purchased": [1946, 1, 1],
                        "Effective": [1946, 1, 1]}
    hb = U.home_base("P1")
    rid = re.search(r"R\d+", A.create_route("P1", [hb, "BOS"])).group(0)      # queued: a route that starts at the end of today
    aid = A.aircraft_of("P1")[0]["Id"]
    fl, menu = page_fleet({}), page_route_menu({"aircraft": aid})
    check("253: the Fleet page's Route cell opens a list of the routes the aircraft may join, in the table (%s)" % (menu[:120],),
          'class="rtpick" data-ac="%s"' % aid in fl and '<option value="%s"' % rid in menu and 'value="assign_route"' in menu
          and 'name="back" value="here"' in menu)      # build 105: back to the page it was opened on (Fleet or Combined)


def _todo255(W):
    """to-do 255 (Richard 12 Nov 2026): Home base "Largest market in the player's region", named only once the game starts,
    and a warning on the Game page that a shuffled world can leave the home base without a market"""
    from airlinesim.views.game import page_game
    pl = [{"Name": "Me", "Type": "Human"}] + [{"Name": "C%d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    SIM.new_game(home_base="largest", players=pl, seed=5, world="world", world_seed=261289)
    hb = [U.home_base(p) for p in sorted(S.players)]
    msg = [m["Text"] for m in S.messages if m.get("Player") == "P1"]
    check("255: Home base largest on a world shuffled worldwide (seed 261289): every airline starts at Boston, which holds Los "
          "Angeles' numbers, not at New York (Manila's), and is told so (%s; %s)" % (hb, msg[:1]),
          hb == ["BOS"] * 4 and S.config.get("HomeChoice") == "largest" and msg and msg[0].startswith("Your home base is BOS")
          and D.airport("BOS").get("DemandOf") == "LAX")
    # Richard (12 Nov 2026): never an unreachable spot. World seeds 535771 and 739805 give the largest markets to Anchorage
    # and Honolulu, with no airport in a DC-3's reach; the home is then the largest market the DC-3 can fly from
    got = []
    for ws in (535771, 739805):
        SIM.new_game(home_base="largest", players=pl, seed=5, world="world", world_seed=ws)
        h = U.home_base("P1")
        rng = D.aircraft_type(S.config["StartingAircraft"])["Range"]
        got.append((h, any(o != h and D.airport(o)["Region"] == "NorthAmerica" and DM.distance(h, o) <= rng
                           for o in D.airport_codes())))
    check("255: Home base largest never puts an airline where its starting aircraft cannot fly: world seeds 535771 and "
          "739805 start at Memphis and Houston, not Anchorage or Honolulu (%s)" % (got,),
          got == [("MEM", True), ("HOU", True)])
    tr = [dict(x, Territory=t) for x, t in zip(pl, ("North America", "Latin America", "Europe, Africa and Middle East",
                                                    "Asia and Pacific"))]
    SIM.new_game(home_base="largest", players=tr, seed=5, game_type="Regional")
    hb = [U.home_base(p) for p in sorted(S.players)]
    check("255: Home base largest in a Regional game: each airline at its territory's largest market (%s)" % (hb,),
          hb == ["NYC", "BUE", "LON", "SYD"])   # build 74y (to-do 383): Sydney, richer, outranks Tokyo of 1946 (before: TYO)
    W.UI["player"] = "P1"
    h = page_game({})
    check("255: the Game page offers Largest market in the player's region, keeps it chosen, and warns about shuffled worlds",
          re.search(r'<option value="largest" selected[^>]*>Largest market in the player', h) is not None
          and "a shuffled world can give the home base a poor city" in h)
    W.start_default_game()
    check("255: a game started with an airport as its home base forgets the largest choice", S.config.get("HomeChoice") is None)


def _todo256():
    """to-do 256 (Richard 12 Nov 2026): the function reference docs/FUNCTIONS.md lists every public function with each
    argument's type and meaning and what it returns; it must say what the code and the notes give now"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("function_ref", os.path.join(os.path.dirname(HERE), "tools", "function_ref.py"))
    fr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fr)
    text, missing = fr.build(fr.load_notes())
    old = open(fr.OUT, encoding="utf-8").read() if os.path.exists(fr.OUT) else ""
    check("256: every argument of every public function has a type and a meaning in docs/function_ref_args.json (%d missing: %s)"
          % (len(missing), ", ".join("%s.%s %s" % m for m in missing[:5])), not missing)
    check("256: docs/FUNCTIONS.md is up to date (run python3 tools/function_ref.py after changing a function or the notes)",
          old == text)


def _todo257(W):
    """to-do 257 (Richard 12 Nov 2026): landing-rights prices and the map's circles follow the market, people times income,
    not the people alone"""
    from airlinesim.views.map import page_map
    from airlinesim.views.airports import page_airports
    SIM.new_game(seed=1710145823, world="world", world_seed=1710145837)

    def both(c):
        S.config["LandingRights"]["PriceBy"] = "population"
        a = D.landing_rights_price(c)
        S.config["LandingRights"]["PriceBy"] = "market"
        return a, D.landing_rights_price(c)
    orl, nyc, las = both("ORL"), both("NYC"), both("LAS")
    # build 74y (to-do 383, Richard 14 Nov 2026): the market is people times income to the power 1.5 (before: income; Orlando
    # cost $2,000 by market, its market about 1,200)
    check("257, 383: in Richard's shuffled world (world seed 1710145837) Orlando, with Osaka's 5.9 million people at an income "
          "of 0.19, costs $822 by market, not $10,161 by population; Las Vegas, with New York's numbers, $20,000 either way (%s %s %s)"
          % (orl, nyc, las), orl == (10161.0, 822.0) and las == (20000.0, 20000.0) and D.airport("ORL").get("DemandOf") == "OSA")
    check("383: the market is people (thousands) times income to the power 1.5: Orlando about 480, Las Vegas about 11,700 in "
          "1946 (%.0f, %.0f)" % (D.market_size("ORL", 1946.0), D.market_size("LAS", 1946.0)),
          470 < D.market_size("ORL", 1946.0) < 490 and 11600 < D.market_size("LAS", 1946.0) < 11750)
    h = page_map({"size": "1", "region": "world"})
    check("257: the map's grey circles are sized by market and say so, in the circle's text and in the key",
          "ORL" in h and re.search(r"<title>[^<]*Orlando[^<]*market 4\d\d \(5\.\d million people, income 0\.1\d", h) is not None
          and "a market of 1,000: one million people at the 1946 US income;" in h)
    # build 74y (to-do 383): the circles by market (the default) or by people, as the map form's Show size by chooses
    hp = page_map({"size": "1", "region": "world", "sizeby": "population", "cf": "1"})
    check("383: Show size by population sizes the circles by people alone and says so in the key; the form offers both",
          "one million people; airports with hardly any people" in hp and 'name="sizeby"' in hp and "show size by" in hp
          and re.search(r'<option value="population" selected', hp) is not None
          and re.search(r'<option value="market" selected', h) is not None)
    rad = lambda html, code: float(re.search(r'<circle class="popsize" [^>]*r="([\d.]+)"[^>]*><title>%s ' % code, html).group(1))
    check("383: Orlando's circle (5.9 million people at income 0.19) is far bigger by people than by market (%.1f, %.1f)"
          % (rad(hp, "ORL"), rad(h, "ORL")), rad(hp, "ORL") > 1.5 * rad(h, "ORL"))
    tips = re.findall(r"<title>([^<]*)</title>", h)
    held = [x for x in tips if " usable" in x and "numbers dealt from" in x and "market" in x]
    check("260: an airport where an airline holds rights (the home base) still says where its numbers came from and its "
          "market (%s)" % (held[:1],), len(held) > 0)
    # to-do 261 (Richard 13 Nov 2026): Within N miles of a city draws a dashed circle at that distance and says so in the key
    h = page_map({"region": "around", "center": "NYC", "radius": "1000"})
    m = re.search(r'<polyline class="radius"[^>]*points="([^"]+)"', h)
    check("261: the map within 1,000 miles of New York draws a dashed circle of 91 points and names it in the key",
          m is not None and 'stroke-dasharray="6,4"' in m.group(0) and len(m.group(1).split()) == 91
          and "1,000 miles from" in h and "outside the dashed line are farther" in h)
    check("261: no dashed circle on the world map", 'class="radius"' not in page_map({"region": "world"}))
    # to-do 262 (Richard 13 Nov 2026): the Route outlook prices a route without aircraft as Try a route does, gives the most
    # profitable number of aircraft, and says in words what it did not work out (never a default 0)
    from airlinesim.views.routes import page_routes
    from airlinesim import routes as RT
    W.UI["player"] = "P1"
    it262 = S.config["Demand"].get("IncomeThreshold")
    S.config["Demand"]["IncomeThreshold"] = False; S.market_cache = {}    # to-do 467: this checks how a route without aircraft is valued, so the demand before the income threshold
    rx = {"Id": "RX262", "Owner": "P1", "Name": "RX262", "Type": "Periodic", "Airports": ["BNA", "NYC"], "ThroughPrices": {},
          "Spacing": True}
    rx["Prices"] = RT.default_route_prices(rx)
    S.routes["RX262"] = rx
    PR.invalidate_route_index()
    tr = RP.try_route("P1", "BNA-NYC")["Rows"]
    one = [x["With 1 aircraft"] for x in tr if x["Type"] == "DC-3"]
    plain, priced = PR.project_route("RX262", 1, "DC-3")["Profit"], PR.project_route_priced("RX262", 1, "DC-3")["Profit"]
    check("262: a route without aircraft (BNA-NYC, reference fares) is valued with 1 DC-3 as Try a route values it: $%s, not "
          "$%s at its reference fares (Try a route %s)" % (round(priced), round(plain), one), one and abs(priced - one[0]) < 1 and plain < priced - 10000)
    h = page_routes({})
    t = re.sub(r"<[^>]+>", "|", h[h.find('id="outlook"'):])
    check("266: the outlook names the type each row counts, and its box is 'Type for routes with no aircraft', not a filter",
          "|Type|" in t.replace(" ", "") and "Type for routes with no aircraft" in h and "not a filter" in h)
    check("262: the outlook shows the priced profit, the most profitable number of aircraft, and says why there is no "
          "optimized figure", ("%s with 1 DC-3" % U.fmt_money(priced)) in t and "Most profitable number of aircraft" in t
          and ("1 DC-3: %s" % U.fmt_money(priced)) in t and "not worked out |(see note" in t
          and "the route has no aircraft on it, so it has no fares to optimize" in h)
    del S.routes["RX262"]
    S.config["Demand"]["IncomeThreshold"] = it262
    S.market_cache = {}
    PR.invalidate_route_index()
    # to-dos 263 and 264 (Richard 13 Nov 2026): words for what is not worked out or rounds to nothing; scroll bars that stay
    h = page_airports({"all": "1"})
    check("263: the home base's rights read 'free (home base)', and a fuel stop's market 'under 1', not 0",
          "free (home base)" in h and "under 1" in h)
    from airlinesim.views.game import page_game
    seed = S.config.pop("RandomSeed")
    hg = page_game({})
    S.config["RandomSeed"] = seed
    check("263: a game without a seed says so on the Game page instead of 0",
          "none: this save does not record one" in hg and "Play this seed again" not in hg)
    # to-do 265 (Richard 13 Nov 2026): an Assign waiting for the end of the day shows on the Fleet page and in the window
    from airlinesim.views.fleet import page_fleet
    from airlinesim.views.windows import page_aircraft_details
    from airlinesim import fleet as FL
    r9 = {"Id": "R265", "Owner": "P1", "Name": "R265", "Type": "Periodic", "Airports": ["BOS", "NYC"], "ThroughPrices": {},
          "Spacing": True}
    r9["Prices"] = RT.default_route_prices(r9)
    S.routes["R265"] = r9
    aid = next(a["Id"] for a in S.aircraft.values() if a["Owner"] == "P1" and not a["Route"])
    n0 = len(S.queue)
    lost0 = aid in [a["Id"] for a in _web.no_route_aircraft("P1")]
    FL.assign_route("P1", aid, "R265")
    hf, hw = page_fleet({}), page_aircraft_details({"aircraft": aid})
    # to-do 268 (Richard 13 Nov 2026): an aircraft with an Assign waiting is not counted as one without a usable route
    check("268: an aircraft assigned today is left out of the 'aircraft without a usable route' line (it was in it before)",
          lost0 and aid not in [a["Id"] for a in _web.no_route_aircraft("P1")])
    want = "to R265 (BOS-NYC), repeats at the end of today"     # to-do 420: routes named with their airports
    check("265: an aircraft assigned today shows the route it will join at the end of today, with Cancel, on the Fleet "
          "page and in its window", want in hf and want in hw and 'name="do" value="cancel"' in hf)
    del S.queue[n0:]
    del S.routes["R265"]
    # to-do 267 (Richard 13 Nov 2026): while the clock runs, the Site map and the Find list as last drawn, at once
    was_on, keep = _web.RUN["on"], dict(_web.SITEMAP_CACHE)
    _web.keep_sitemap([], b"[1]")
    off = _web.sitemap_cached("page")
    _web.RUN["on"] = True
    on, idx = _web.sitemap_cached("page"), _web.sitemap_cached("index")
    _web.RUN["on"] = was_on
    _web.SITEMAP_CACHE.clear()
    _web.SITEMAP_CACHE.update(keep)
    check("267: while the clock runs the Site map opens at once as last drawn, saying the day it was drawn; when it is "
          "stopped it is drawn afresh", off is None and on is not None and "this copy of the Site map was drawn on" in on
          and idx == b"[1]")
    # to-do 270 (Richard 13 Nov 2026): a Best new routes row's Create button queues the route at its estimate's fares
    from airlinesim import routes as RTS
    from airlinesim.views.reports import create_cell
    for code in ("BOS", "WAS"):         # landing rights for a pair the table can hold
        S.rights["T270" + code] = {"Id": "T270" + code, "Player": "P1", "Airport": code, "Price": 0.0,
                                   "Purchased": list(G.game_date()), "Effective": list(G.game_date())}
    aps = sorted(A.effective_airports("P1"))
    flown = {tuple(sorted(pr)) for r in A.routes_of("P1") for pr in A.route_leg_pairs(r)}
    pair = next((tuple(sorted((x, y))) for x in aps for y in D.airport_codes() if y != x and tuple(sorted((x, y))) not in flown
                 and PR.distance(x, y) < D.aircraft_type("DC-3")["Range"]
                 and not isinstance(RTS.route_problems("P1", [x, y], "Periodic"), str)), None)
    n0 = len(S.queue)
    msg = RP.create_best_route("P1", pair[0], pair[1], "DC-3", 2) if pair else "no pair"
    qa = S.queue[-1] if len(S.queue) > n0 else None
    ok = qa is not None and qa["Action"] == "CreateRoute" and bool(qa["Args"].get("Prices"))
    cell = create_cell({"A": pair[0], "B": pair[1], "Pair": "-".join(pair), "Type": "DC-3", "Aircraft": 2,
                        "Queued": RP.queued_pairs("P1").get(pair)}) if pair else ""
    if ok:
        RTS.do_create_route("P1", qa["Args"])
        made = S.routes.get(qa["Args"]["Route"])
        ok = made is not None and made["Prices"] == [[RTS.round_price(v) for v in leg] for leg in qa["Args"]["Prices"]]
        S.routes.pop(qa["Args"]["Route"], None)
    del S.queue[n0:]
    check("270: Create on a Best new routes row queues the route at the fares of its estimate, and the row then says it was "
          "created (%s; %s)" % (pair, msg), ok and "created: " in cell and "Queued: create route" in msg)
    # to-do 272 (Richard 13 Nov 2026): Try a route and Best new routes together, the tried route set against the table
    from airlinesim.views.reports import considered_html
    from airlinesim.pages.routes import try_facts
    ok272, why272 = False, "no pair"
    if pair:
        tq = "-".join(pair)
        tf = try_facts("P1", tq)
        tv = RP.tried_against_best("P1", list(pair), [])
        hc = considered_html({"try": tf, "best_new_routes": [], "tried_vs_best": tv, "considered_this_month": []},
                             {"try": tq, "best": "1"})
        why272 = tv["why"]
        ok272 = (not tv["in_table"] and bool(tv["why"]) and "tried</b>: would be 1st of 1" in hc
                 and 'name="best" value="1"' in hc and ('name="try" value="%s"' % tq) in hc and "is not one of the table" in hc)
    check("272: a route tried with the table shown is a marked row of the table, with why it is not one of its routes, and "
          "each form keeps the other's question (%s)" % why272, ok272)
    for code in ("BOS", "WAS"):
        S.rights.pop("T270" + code, None)
    # to-do 273 (Richard 13 Nov 2026): even spacing over the round trip as flown, nights and the block-hour limit counted
    from airlinesim import routes as RT273
    r273 = {"Id": "R273", "Owner": "P1", "Name": "R273", "Type": "Periodic", "Airports": ["NYC", "SJU"], "ThroughPrices": {}}
    keep_ops = S.config.get("Operations")
    S.config["Operations"] = {"CurfewStartHour": 0, "CurfewEndHour": 6, "MaxBlockHoursPerDay": 10}
    RT273._CYCLE_CACHE.clear()
    c_real, c_bare = RT273.spacing_cycle_days(r273, "DC-4"), RT273.route_cycle_days(r273, "DC-4")
    S.config["Operations"] = {"CurfewStartHour": 0, "CurfewEndHour": 0, "MaxBlockHoursPerDay": 24}
    c_free = RT273.spacing_cycle_days(r273, "DC-4")
    # to-do 275 (13 Nov 2026, naive-bot finding N1): the gap is counted in operating time, so n departures a cycle all fall
    # outside the curfew (with 4 aircraft and a 1-day cycle clock-time spacing put the fourth at midnight, and it never flew)
    S.config["Operations"] = {"CurfewStartHour": 0, "CurfewEndHour": 6, "MaxBlockHoursPerDay": 10}
    ok275, bad275 = True, []
    for cyc in (1.0, 2.0):
        for n275 in range(2, 9):
            t, slots = 10.25, [10.25]
            for _ in range(n275):
                t = RT273.operating_add(t, cyc * RT273.operating_fraction() / n275)
                slots.append(t)
            hours = [round((x % 1) * 24, 6) for x in slots[:-1]]
            if any(h < 6 - 1e-6 for h in hours) or abs(slots[-1] - (10.25 + cyc)) > 1e-6:
                ok275 = False
                bad275.append((cyc, n275, hours, slots[-1]))
    nyc_sju = [RT273.operating_add(10.25, k * 0.375) for k in range(4)]
    check("275: even spacing counts the gap in operating time: n departures a cycle all leave between 06:00 and 24:00 and the "
          "next cycle starts at 06:00; 4 DC-4s on a 2-day cycle leave at 06:00 and 15:00 each day %s" % (bad275 or ""),
          ok275 and [round((x % 1) * 24, 6) for x in nyc_sju] == [6.0, 15.0, 6.0, 15.0])
    if keep_ops is None:
        S.config.pop("Operations", None)
    else:
        S.config["Operations"] = keep_ops
    RT273._CYCLE_CACHE.clear()
    check("273: with a curfew 0-6 and 10 block hours per day a DC-4's round trip New York-San Juan is spaced as 2 days, not "
          "%.2f; with no curfew or limit as the bare trip (%.2f, %.2f, %.2f)" % (c_bare, c_real, c_bare, c_free),
          abs(c_real - 2.0) < 1e-6 and c_bare < 1.0 and abs(c_free - c_bare) < 1e-6)
    # to-do 274 (Richard 13 Nov 2026): travellers turned away by a full flight take a free seat on another nonstop flight of
    # the same day on the pair: two departures NYC-BOS with free economy seats, 100 travellers (demand units) turned away
    keep274 = (copy.deepcopy(S.stats), copy.deepcopy(S.economy.get("Demand", {})), S.players["P1"]["Cash"])
    mi274 = SIM.current_month_index()
    d1 = {"Owner": "P1", "Route": "R274A", "Aircraft": "AC274A", "From": "NYC", "To": "BOS"}
    d2 = {"Owner": "P1", "Route": "R274B", "Aircraft": "AC274B", "From": "NYC", "To": "BOS"}
    mk = {"Dest": "BOS", "Legs": 1}
    SIM._spill = {(("NYC", "BOS"), 1): 100.0}
    SIM._nonstop = {("NYC", "BOS"): [[d1, [20.0, 10.0, 8.0], mk, [0.0, 5.0, 0.0]], [d2, [20.0, 10.0, 8.0], mk, [0.0, 50.0, 0.0]]]}
    pref274 = DM.market_params("NYC", "BOS", U.current_ym())["Pref"][1]
    want274 = DM.share_travellers(100.0, pref274, D.cfg("Demand", "PriceSensitivity"), [[10.0, 5.0, 1.0], [10.0, 50.0, 1.0]])
    SIM.rebook_turned_away(U.current_ym(), mi274, D.cfg("Demand", "PriceSensitivity"))
    st1 = S.stats[str(mi274)].get("P1|R274A|AC274A|NYC|BOS")
    st2 = S.stats[str(mi274)].get("P1|R274B|AC274B|NYC|BOS")
    dem = [v for k, v in S.economy.get("Demand", {}).get(str(mi274), {}).items() if "R274" in k]
    ok274 = (st1 is not None and st2 is not None and st1[0] == 0.0 and abs(st1[5] - round(want274[0], 2)) < 0.011
             and abs(st2[5] - round(want274[1], 2)) < 0.011 and st1[5] <= 5.0 and abs(st2[8] - round(want274[1] * 10.0, 2)) < 0.011
             and len(dem) == 2 and all(abs(v[4] - v[10]) < 0.011 and v[1] == 0.0 for v in dem))
    SIM._spill, SIM._nonstop = {}, {}
    S.stats, S.players["P1"]["Cash"] = keep274[0], keep274[2]
    S.economy["Demand"] = keep274[1]
    check("274: travellers turned away take the free seats of the day's other nonstop flights on the pair, by fare, booked "
          "as passengers from full flights with no extra departure (%s)" % ([round(x, 1) for x in want274],), ok274)
    # to-do 271 (Richard 13 Nov 2026): the Fleet page's route list assigns on picking, with no Assign button
    from airlinesim.views.fleet import page_route_menu
    am = next(a["Id"] for a in S.aircraft.values() if a["Owner"] == "P1")
    hm = page_route_menu({"aircraft": am})
    check("271: the Fleet page's route list has no Assign button and opens at 'choose a route'",
          ">Assign</button>" not in hm and 'value="assign_route"' in hm and "choose a route" in hm
          and 'selected' not in hm.split("choose a route")[1].split("</select>")[0])
    # to-do 269 (Richard 13 Nov 2026): an offer with no seats (Other Airlines after giving way) does not set the market's fare
    import math as _m
    got = DM.share_travellers(1000.0, 77.0, 0.1, [[116.0, 5000.0, 1.0], [77.0, 0.0, 0.0]])
    check("269: an offer with no seats left takes no travellers and does not set the market's lowest fare (%s)" % (got,),
          abs(got[0] - 1000.0 * _m.exp(-116.0 / 77.0)) < 1e-6 and got[1] == 0.0)
    check("264: every page draws its scroll bars solid, with their track (they never fade)",
          "::-webkit-scrollbar-thumb" in _web.page_html("t", "", "") and "scrollbar-color" in _web.page_html("t", "", ""))
    h = page_airports({"all": "1"})
    check("257: Show all airports gives each airport's income and market", "Market (k)" in h and "Income" in h)
    SIM.new_game(seed=12345)
    got = {c: both(c) for c in ("NYC", "ATL", "LON", "TYO")}
    check("257: in the real world New York still costs $20,000 and Atlanta $745 (build 76 UN data; before $739); London and Tokyo, poorer than New York in 1946, "
          "cost less by market (%s)" % (got,),
          got["NYC"] == (20000.0, 20000.0) and got["ATL"] == (745.0, 745.0) and got["LON"][1] < got["LON"][0]
          and got["TYO"][1] < got["TYO"][0])
    S.config["LandingRights"]["PriceBy"] = "population"
    check("257: PriceBy population keeps the rule before to-do 257 (Tokyo $16,514 with the UN's 1946 people; before build 76 $17,343)",
          D.landing_rights_price("TYO") == 16514.0)
    S.config["LandingRights"]["PriceBy"] = "market"
    # to-do 259 (Richard 12 Nov 2026): Other Airlines carry the same share of a shuffled world's travellers as of the real
    # world's: their seats per traveller at the reference fare on North American pairs, in April 1946
    from airlinesim import otherair as OAM

    def oa_ratio():
        na = [c for c in D.airport_codes() if D.airport(c)["Region"] == "NorthAmerica" and D.airport_open_q(c, 1946)]
        seats = trav = 0.0
        for i in na:
            for j in na:
                if i != j:
                    mp = DM.compute_market(i, j, [1946, 4], plain=True)
                    pot = OAM.potential(i, j, [1946, 4])
                    seats += pot[0] + pot[1]
                    trav += (mp["A"][0] + mp["A"][1]) / math.e
        return seats / trav
    real = oa_ratio()
    SIM.new_game(seed=1710145823, world="world", world_seed=1710145837)
    shuf = oa_ratio()
    check("259: Other Airlines offer as many seats per North American traveller in Richard's worldwide shuffle as in the "
          "real world (%.2f and %.2f; 1.11 before to-do 259; 0.25 to 0.4 before to-do 467's income threshold, about 0.55 with it)" % (shuf, real),
          (0.45 < real < 0.7 if D.income_threshold_on() else 0.25 < real < 0.4) and abs(shuf / real - 1) < 0.15)
    SIM.new_game(seed=12345)


def _todo276_297(W):
    """build 74d: clear bugs found by the naive-bot tests (13 Nov 2026): 276, 277, 279, 280, 284, 291, 292, 296, 297; build 74e: 305, 306"""
    from airlinesim import rights as RTS, routes as RTE, fleet as F, ways as WY
    from airlinesim.views.game import page_game
    from airlinesim.views.routes import page_routes
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    before = page_game({})
    G.advance_days(1)
    after = page_game({})
    check("276: Start new game asks first once the game in progress has begun (not before day one)",
          "started=false" in before and "started=true" in after and "The game in progress is replaced" in after)
    # 277: a queued purchase lost in the draft shows on every page until OK
    S.players["P1"]["BoughtThisMonth"] = True
    RTS.do_buy_rights("P1", "BOS")
    S.players["P1"]["BoughtThisMonth"] = False
    h = W.layout("fleet", "Fleet", "")
    seen = "Landing rights not bought" in h and "BOS" in h and 'value="rights_lost_seen"' in h
    msg = W.do_action({"do": "rights_lost_seen"})
    h2 = W.layout("fleet", "Fleet", "")
    check("277: a landing-rights purchase not made shows on every page until OK, and is still in the messages (%s)" % msg,
          seen and "Landing rights not bought" not in h2 and any("BOS not bought" in m["Text"] for m in S.messages))
    # 279: an order's refund is never more than was paid
    S.players["P1"]["Cash"] = 10_000_000
    F.do_buy_aircraft("P1", "DC-3", [10, 80, 10], "")
    oid = sorted(S.orders)[-1]
    S.orders[oid]["Price"] = 50_000.0
    life = D.useful_life("DC-3")
    check("279, 302: an order's refund is the lower of the price paid and today's, times (life - 1) / life (%s)"
          % F.order_cancel_value(oid), F.order_cancel_value(oid) == float(round(50_000.0 * (life - 1) / life)))
    del S.orders[oid]
    # 302: an aircraft's sale value counts the price paid when it is lower than today's
    aid = next(x for x, a_ in S.aircraft.items() if a_["Owner"] == "P1")
    keep = S.aircraft[aid].get("Paid")
    S.aircraft[aid]["Paid"] = 40_000.0
    v = D.aircraft_sale_value(aid)
    S.aircraft[aid]["Paid"] = 10 ** 9
    v2 = D.aircraft_sale_value(aid)
    S.aircraft[aid]["Paid"] = keep
    typ = S.aircraft[aid]["Type"]
    check("302: an aircraft's sale value never counts more than the price paid (%s, %s)" % (v, v2),
          v <= 40_000.0 * (D.useful_life(typ) - 1) / D.useful_life(typ) + 0.5 and v2 > v)
    # 284: no income tax named with taxes off
    from airlinesim.pages.fleet import data_fleet
    S.config["Taxes"]["On"] = False
    S.players["P1"]["Cash"] = 150_000.0
    A.buy_aircraft("P1", "DC-3", [10, 80, 10])
    shorts = [t["short"] for t in data_fleet({})[0]["types_on_sale"] if t.get("short")]
    check("284: with taxes off, Not enough cash names no income tax (%s)" % (shorts[:1],),
          shorts and not any("income tax" in x for x in shorts) and any("orders queued today" in x for x in shorts))
    # 291: the bar says the purchases queued today
    check("291: the cash on the bar says the purchases queued today", "queued today, paid at end of day" in W.cash_banner("P1", 150_000.0))
    # 329 (Richard 13 Nov 2026): that text is in the line under Cash available, which is there (empty) without it too
    cb = W.cash_banner("P1", 150_000.0)
    check("329: the queued-today text is under Cash available, not beside it",
          '<span class="cashsub">' in cb and cb.index("queued today") > cb.index('class="cashsub"'))
    S.queue[:] = [q for q in S.queue if q["Player"] != "P1"]
    cb0 = W.cash_banner("P1", 150_000.0)
    check("329: with nothing queued the line under Cash available is kept, empty, so the bar keeps its size",
          '<span class="cashsub">&nbsp;</span>' in cb0 and "queued" not in cb0)
    # 330 (Richard 13 Nov 2026): the top bar is two boxes, the game's state and the clock with the pages
    from airlinesim import ways as WY0
    way0 = WY0.chosen()
    WY0.set_way("enhanced")         # build 105 (to-do 520): Classic's top bar has no wall-clock time
    hp = W.layout("fleet", "Fleet", "")
    WY0.set_way(way0)
    g0, s0 = hp.find('class="hbox hgame"'), hp.find('class="hbox hsteps"')
    check("330: the top bar has the game box (date, Acting as, cash, status line) then the clock-and-pages box",
          0 < g0 < hp.find("<h1>") < hp.find("Acting as") < hp.find('class="cashbox"') < hp.find('class="hstatrow"')
          < hp.find('class="status') < hp.find('id="monthtime"') < s0
          < hp.find(">Next day<") < hp.find('id="findbox"') < hp.find("<nav>"))
    cbn = W.cash_banner("P1", -5_000.0)
    check("329/538: the bar shows Cash in bank then Cash available on one line, the bank below zero in red; the hover text keeps "
          "the breakdown",
          '<span class="cbank neg">Cash in bank -$5,000</span>' in cbn and cbn.find("Cash in bank") < cbn.find("Cash available")
          < cbn.index('class="cashsub"') and 'title="Cash in the bank -$5,000' in cbn and "in the bank" not in cbn[cbn.index('class="cashsub"'):])
    S.queue[:] = [q for q in S.queue if q["Player"] != "P1"]
    # 292: before any choice the bar says the way is not chosen
    keepw = WY.chosen()
    WY.set_way(None)
    check("292: before the way to play is chosen the bar says so", W.way_bar_label().startswith("not chosen yet"))
    WY.set_way(keepw)
    # 280: the fare boxes show queued fares, mark a fare over the cap and name a wrong box
    S.players["P1"]["Cash"] = 10_000_000
    A.grant_rights("P1", "BOS", 0, U.current_date(), U.current_date())
    RTE.create_route("P1", ["NYC", "BOS"])
    A.process_queue()
    rid = sorted(S.routes)[-1]
    A.set_route_prices("P1", rid, [[50.0, 999.0, 10.0]] * A.leg_count(S.routes[rid]))
    hr = page_routes({"route": rid})
    bad = W.do_action({"do": "set_prices", "route": rid, "p_0_0": "50", "p_0_1": "-3", "p_0_2": "10"})
    check("280: the fare boxes show the fares queued today, a fare over the cap says what is charged, and a wrong box is named "
          "(%s)" % bad, 'value="999"' in hr and "(cap)" in hr and "queued for the end of today" in hr
          and "leg NYC-BOS, economy" in bad)
    S.queue[:] = [q for q in S.queue if q["Player"] != "P1"]
    # 296: an aircraft leaving its route is not held by the spacing
    a = {"Route": rid, "Pos": 1, "Id": "X", "NextRoute": "R9"}
    S.routes[rid]["Spacing"] = True
    S.routes[rid]["LastDepartures"] = {"1": [100.0, "Y"]}
    check("296: an aircraft leaving its route is not held back by the route's spacing", RTE.spacing_wait_until(a, 100.1) == 100.1)
    # 297: a mixed fleet is projected with each aircraft's own type
    S.routes[rid]["Spacing"] = False
    for a_ in S.aircraft.values():
        if a_["Route"] == rid:
            a_["Route"] = None
    tpl = next(iter(S.aircraft.values()))
    for i, t in enumerate(["DC-3", "DC-3", "DC-4"]):
        a_ = copy.deepcopy(tpl)
        a_.update({"Id": "MIX%d" % i, "Owner": "P1", "Type": t, "Route": rid, "Seats": D.seats_from_split(t, [10, 80, 10])})
        S.aircraft[a_["Id"]] = a_
    PR.invalidate_route_index()
    mixed = PR.project_route(rid)
    S.aircraft["MIX2"].update({"Type": "DC-3", "Seats": D.seats_from_split("DC-3", [10, 80, 10])})
    PR.invalidate_route_index()
    plain = PR.project_route(rid)
    own = U.cfg("Aircraft", "MonthlyFixedCostFraction") * (2 * D.aircraft_price("DC-3") + D.aircraft_price("DC-4"))
    check("297: a route flown by 2 DC-3s and a DC-4 is projected with the DC-4's seats and costs (ownership %.0f vs %.0f, "
          "revenue %.0f vs %.0f with 3 DC-3s)" % (mixed["Ownership"], own, mixed["Revenue"], plain["Revenue"]),
          abs(mixed["Ownership"] - own) < 1 and mixed["Revenue"] > plain["Revenue"] and mixed["Flying"] > plain["Flying"])
    # 305: on a mixed route each type is spaced among its own aircraft
    S.aircraft["MIX2"].update({"Type": "DC-4", "Seats": D.seats_from_split("DC-4", [10, 80, 10])})
    for i in range(3):
        S.aircraft["MIX%d" % i].update({"Pos": 1, "NextRoute": None, "StopAt": None})
    S.routes[rid]["Spacing"] = True
    S.routes[rid]["LastDepartures"] = {"1": [100.0, "MIX2"], "1|DC-4": [100.0, "MIX2"]}
    free = RTE.spacing_wait_until(S.aircraft["MIX0"], 100.1)
    S.routes[rid]["LastDepartures"]["1|DC-3"] = [100.05, "MIX1"]
    held = RTE.spacing_wait_until(S.aircraft["MIX0"], 100.1)
    check("305: on a route of DC-3s and a DC-4 a DC-3 is not held back by the DC-4's departure, only by the other DC-3's "
          "(%s, %s)" % (free, held), free == 100.1 and held > 100.1)
    # 306: of two aircraft ready at the same moment, the one that has flown less today goes first
    S.routes[rid]["Spacing"] = False
    d0 = 100
    for i, blk in ((0, 4.2), (1, 0.0)):
        S.aircraft["MIX%d" % i].update({"Status": "Ground", "BlockDay": d0, "BlockToday": blk})
    S.aircraft["MIX2"].update({"Status": "Ground", "BlockDay": d0 - 1, "BlockToday": 8.4})
    check("306: of aircraft ready to leave at the same moment, the one that has flown fewer block hours today goes first",
          SIM._flown_less_q("MIX1", "MIX0", d0) and not SIM._flown_less_q("MIX0", "MIX1", d0)
          and SIM._flown_less_q("MIX2", "MIX0", d0) and not SIM._flown_less_q("MIX1", "MIX2", d0))
    for i in range(3):
        del S.aircraft["MIX%d" % i]
    _todo307(W)
    _todo320()
    _todo327_328(W)
    _build74h_more(W)
    _todo332(W)
    _todo333(W)
    _todo351(W)
    _round118(W)
    _build74n(W)
    _build74o(W)
    _build74p(W)
    _build74q(W)
    _todo368(W)
    _build74r(W)
    _build74s(W)
    _build74t(W)
    _build74v(W)
    _build74w(W)
    _build74x(W)
    _build74y(W)
    _build74z(W)
    _build75(W)
    _build75b(W)
    _build75d(W)
    _build75e(W)
    _build75g(W)
    G.new_game(seed=12345)


def _todo307(W):
    """to-do 307 (Richard 13 Nov 2026): aircraft without a route first on the Fleet page, each with the best place for it,
    or the plain word that no route would earn a profit"""
    from airlinesim.views.fleet import page_fleet
    from airlinesim import reports as RPT
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    h0 = page_fleet({})
    for c in ("BOS", "CHI", "WAS"):
        A.grant_rights("P1", c, 0, U.current_date(), U.current_date())
    h1 = page_fleet({})
    keep = RPT.idle_route_suggestion
    try:
        RPT.idle_route_suggestion = lambda p, typ, top=8, planned=None, aircraft=None: {"Kind": "new", "Route": None, "Pair": "BOS-WAS", "Profit": -500.0,
                                                           "Ownership": 1000.0, "Tried": 5}
        h2 = page_fleet({})
        RPT.idle_route_suggestion = lambda p, typ, top=8, planned=None, aircraft=None: {"Kind": "new", "Route": None, "Pair": "BOS-WAS", "Profit": -5000.0,
                                                           "Ownership": 1000.0, "Tried": 5}
        h3 = page_fleet({})
        # build 74g (bot K): a second idle aircraft's advice counts the first one's
        seen = []
        def stub(p, typ, top=8, planned=None, aircraft=None):
            seen.append({k: list(v) for k, v in (planned or {}).items()})
            return {"Kind": "new", "Route": None, "Pair": "BOS-WAS", "Profit": 500.0, "Ownership": 1000.0, "Tried": 5}
        RPT.idle_route_suggestion = stub
        A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC")
        page_fleet({})
    finally:
        RPT.idle_route_suggestion = keep
    check("307: an aircraft without a route comes first on the Fleet page with the best place for it (a profit), and says so "
          "when no airport pair is in range, when the best loses less than standing idle, and when selling is better",
          "aircraft without a route is listed first" in h1 and "Best place for it now: a new route" in h1
          and "None of your routes, and no pair of your airports" in h0
          and "No route would earn a profit with it now" in h2 and "still beats leaving it on the" in h2
          and "Selling it would bring" in h3 and "Assign all idle aircraft" in h1)
    check("74g (bot K): with two aircraft idle, the second one's advice counts the first one sent to the same place",
          len(seen) == 2 and seen[0] == {} and seen[1] == {"BOS-WAS": ["DC-3"]})


def _todo320():
    """to-do 320 (13 Nov 2026, naive-bot bot J): when no route to an airport the airline holds pays, Expand by range looks
    at pairs of two new airports and buys the first of the best"""
    from airlinesim import policyrights as POLR, ai as AI, policy as POL
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    POL.set_policy_text("P1", "name = T\nExpandByRange act estimate=quick reach=affordable")
    keep = AI.ai_route_profit
    try:
        AI.ai_route_profit = lambda a, b, t, seats, n=0: 200000.0 if {a, b} == {"BOS", "PHL"} else -50000.0
        got = POLR.expand_pick("P1")
        S.players["P1"].pop("PolicyPairPick", None)
        AI.ai_route_profit = lambda a, b, t, seats, n=0: 200000.0 if {a, b} == {"BOS", "NYC"} else -50000.0
        plain = POLR.expand_pick("P1")
    finally:
        AI.ai_route_profit = keep
    # to-do 326: a purchase lost in the draft stops the clock that evening
    from airlinesim import simulation as _sim, rights as _rt
    before = _sim._watch()
    _rt.note_rights_lost("P1", "BOS", "no slot left")
    why = _sim.stop_reasons(before)
    check("326: landing rights lost in the draft stop the clock", any("landing rights not bought (BOS: no slot left)" in x for x in why))
    check("320: with every route to its airports losing, Expand by range buys the first airport of a paying pair of new "
          "airports, and still buys the ordinary way when a route to its airports pays",
          got is not None and got[0] in ("BOS", "PHL") and "to-do 320" in got[1] and "BOS-PHL" in got[1].replace("PHL-BOS", "BOS-PHL")
          and plain is not None and plain[0] == "BOS" and "to-do 320" not in plain[1])


def _todo327_328(W):
    """build 74h, to-dos 327 and 328 (Richard 13 Nov 2026): an order may name the route its aircraft joins on delivery
    (changeable in the On order list), and Assign all idle aircraft puts each where its note advises, never onto a route
    where it would lose money"""
    from airlinesim.views.fleet import page_fleet
    from airlinesim import reports as RPT
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    for c in ("BOS", "CHI", "WAS"):
        A.grant_rights("P1", c, 0, U.current_date(), U.current_date())
    rid = A.queue_create_route("P1", ["NYC", "BOS"], "Periodic", "")[0]
    A.process_queue()
    while len(W.no_route_aircraft("P1")) < 3:
        A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC")
    idle = sorted(W.no_route_aircraft("P1"), key=lambda a: a["Id"])
    answers = [{"Kind": "route", "Route": rid, "Pair": None, "Profit": 500.0, "Ownership": 1000.0, "Tried": 5},
               {"Kind": "new", "Route": None, "Pair": "BOS-WAS", "Profit": 300.0, "Ownership": 1000.0, "Tried": 5},
               {"Kind": "route", "Route": rid, "Pair": None, "Profit": -100.0, "Ownership": 1000.0, "Tried": 5}]
    calls = []
    keep = RPT.idle_route_suggestion
    try:
        def stub(p, typ, top=8, planned=None, aircraft=None):
            calls.append(1)
            k = len(calls) - 1
            return answers[k] if k < 3 else {"Kind": None, "Route": None, "Pair": None, "Profit": None, "Ownership": 1000.0, "Tried": 0}
        RPT.idle_route_suggestion = stub
        h = page_fleet({})
        # to-do 331 (Richard 13 Nov 2026): the Route cell's list opens on the recommended route, first and chosen, with an
        # Assign button; a recommended new route is named under the list
        from airlinesim.views.fleet import page_route_menu as _prm
        calls.clear()
        m0 = _prm({"aircraft": idle[0]["Id"]})
        calls.clear()
        m1 = _prm({"aircraft": idle[1]["Id"]})
        calls.clear()
        msg = RPT.assign_all_idle("P1")
    finally:
        RPT.idle_route_suggestion = keep
    made = [q["Args"] for q in A.queued_actions("P1", "CreateRoute") if q["Args"]["Airports"] in (["BOS", "WAS"], ["WAS", "BOS"])]
    on = {q["Args"]["Aircraft"]: q["Args"]["Route"] for q in A.queued_actions("P1", "AssignRoute")}
    check("328: Assign all idle aircraft puts each where its note advises (a route of yours, or a new route made for it) and "
          "leaves one whose best place loses money where it is, naming it",
          "Assign all idle aircraft" in h and on.get(idle[0]["Id"]) == rid and len(made) == 1
          and on.get(idle[1]["Id"]) == made[0]["Route"] and idle[2]["Id"] not in on
          and "Left without a route" in msg and idle[2]["Id"] in msg and "lose about $100" in msg)
    sel0 = m0[m0.index("<select"):m0.index("</select>")]
    check("331: an idle aircraft's list of routes opens on the recommended route, first and chosen, with an Assign button",
          sel0.index("<option") == sel0.index('<option value="%s" selected' % rid) and "recommended" in sel0
          and "choose a route" not in sel0 and ">Assign</button>" in m0)
    check("331: a recommended new route is named under the list, with the way to make it",
          "recommended: a new route BOS-WAS" in m1 and "choose a route" in m1 and ">Assign</button>" not in m1)
    S.queue = []
    # 327: the route on delivery
    res = A.buy_aircraft("P1", "DC-3", route=rid)
    bad = A.buy_aircraft("P1", "DC-3", route="R999")
    A.process_queue()
    oid = max(o["Id"] for o in A.orders_of("P1"))
    o = S.orders[oid]
    first = o.get("Route")
    cleared = A.set_order_route("P1", oid, "")
    gone = o.get("Route")
    A.set_order_route("P1", oid, rid)
    h2 = page_fleet({})
    from airlinesim import simulation as _sim327
    w0 = _sim327._watch()
    before = set(S.aircraft)
    A.deliver_orders(o["Delivery"])
    new = [x for x in S.aircraft if x not in before]
    on2 = [q["Args"]["Route"] for q in A.queued_actions("P1", "AssignRoute") if new and q["Args"]["Aircraft"] == new[0]]
    quiet = not any("delivered with no route" in x for x in _sim327.stop_reasons(w0))
    check("327: an order names the route its aircraft joins on delivery; the On order list changes it; on delivery it is put "
          "on that route",
          "then it joins route %s" % rid in res and bad.startswith("Rejected") and first == rid and gone is None
          and "no route on delivery" in cleared and "Route on delivery" in h2 and len(new) == 1 and on2 == [rid] and quiet)
    k = h2.find('name="order" value="%s"' % oid)
    frm = h2[k:h2.find("</form>", k)] if k > 0 else ""
    check("75c: the On order list's route on delivery is set as soon as it is chosen, with no Set button (Richard)",
          'onchange="this.form.submit()"' in frm and "<noscript><button>Set</button></noscript>" in frm
          and frm.replace("<noscript><button>Set</button></noscript>", "").count("<button") == 0)
    S.queue = []
    A.buy_aircraft("P1", "DC-3", route=rid)
    A.process_queue()
    oid = max(o["Id"] for o in A.orders_of("P1"))
    o = S.orders[oid]
    del S.routes[rid]
    before = set(S.aircraft)
    A.deliver_orders(o["Delivery"])
    new = [x for x in S.aircraft if x not in before]
    check("327: when the route an order named is gone, the aircraft waits at home and the airline is told",
          len(new) == 1 and not any(q["Args"]["Aircraft"] == new[0] for q in A.queued_actions("P1", "AssignRoute"))
          and S.aircraft[new[0]]["Route"] == "")


def _todo332(W):
    """build 74k: to-do 332, the Route advice switch (Richard 13 Nov 2026), off by default for new games"""
    from airlinesim import reports as RPT, advice as ADV, ai as _AI, market as _MK, routeplan as _RPL
    from airlinesim.views.fleet import page_fleet
    from airlinesim.views.reports import page_reports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    check("332: a game saved before build 74k (no switch) plays on with Route advice",
          ADV.on() and (S.config.pop("RouteAdvice", None) or True) and ADV.on())
    W.UI["route_advice"] = False
    off_new = W.new_game_config()["RouteAdvice"]["On"]
    W.UI["route_advice"] = True
    check("332: new games take the Game page's switch, off unless turned on (data/config.json RouteAdvice.On false)",
          off_new is False and W.new_game_config()["RouteAdvice"]["On"] is True
          and _default_config_file()["RouteAdvice"]["On"] is False)
    for c in ("BOS", "WAS", "CHI", "PHL"):
        A.grant_rights("P1", c, 0, U.current_date(), U.current_date())
    seats = D.seats_from_split("DC-3", S.players["P1"]["DefaultSplit"])
    on_q = _AI.ai_pair_value("NYC", "BOS")
    res = W.do_action({"do": "route_advice", "back": "/game"})
    W.UI["route_advice"] = True
    off_q = _AI.ai_pair_value("NYC", "BOS")
    check("332: the Game page's switch turns Route advice off for the game in progress (%s)" % res[:40],
          not ADV.on() and "Route advice is off" in res and "Route advice" in page_game_html())
    check("332: with advice off the quick estimate that ranks pairs works on the rule of thumb's market, not the game's "
          "(NYC-BOS a month: %s against %s)" % (U.fmt_money(off_q), U.fmt_money(on_q)), abs(off_q - on_q) > 1.0)
    pairs = [(a, b) for a in D.airport_codes()[:12] for b in D.airport_codes()[12:24]]
    sl = ADV.shortlist(pairs)
    check("332: with advice off a search tries only the Shortlist pairs, best by the market sizes and the distance",
          len(sl) == 8 and ADV.pair_score(*sl[0]) >= ADV.pair_score(*sl[-1]) >= max(ADV.pair_score(*x) for x in pairs if x not in sl))
    acs = [A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC") for _ in range(2)]
    h = page_fleet({})
    check("332: with advice off the Fleet page gives an idle aircraft no route to fly and has no Assign all idle aircraft",
          "standing on the ground" in h and "Assign all idle aircraft" not in h and "Best place for it" not in h
          and RPT.assign_all_idle("P1").startswith("Rejected"))
    t = RPT.try_route("P1", "NYC-WAS")
    check("332: Try a route keeps all its figures with advice off (Richard: choosing the routes to look at is the fun part)",
          any(isinstance(x.get("Profit"), (int, float)) for x in t.get("Rows", [])) or "Profit" in str(t)[:4000])
    r0 = page_reports({"report": "Considered", "best": "1"})
    cash0 = S.players["P1"]["Cash"]
    price = _MK.cost("detailed")
    msg = W.do_action({"do": "route_study", "back": "/reports"})
    r1 = page_reports({"report": "Considered"})
    check("332: with advice off Best new routes is a route study bought at a detailed study's price (%s)" % msg[:60],
          "Buy a route study" in r0 and "Work them out" not in r0 and abs(cash0 - price - S.players["P1"]["Cash"]) < 0.01
          and S.players["P1"].get("RouteStudy") and "Profit per month" in r1 and "was bought on" in r1)
    # build 74z (Richard 14 Nov 2026: a second press bought it again): one route study a day, and buying it answers the
    # idle-cash line as Not now does
    cash1 = S.players["P1"]["Cash"]
    msg2 = W.do_action({"do": "route_study", "back": "/reports"})
    check("74z: a second route study the same day is not bought again (%s)" % msg2[:70],
          msg2.startswith("Already bought") and abs(S.players["P1"]["Cash"] - cash1) < 0.01)
    check("74z: buying the route study closes the idle-cash line until next month",
          S.players["P1"].get("IdleCashSeen") == U.current_month_index())
    # build 75k (to-do 414): a route study for one type is another study, bought the same day
    cash2 = S.players["P1"]["Cash"]
    msg3 = W.do_action({"do": "route_study", "type": "DC-3", "back": "/reports"})
    r3 = page_reports({"report": "Considered"})
    rs3 = S.players["P1"].get("RouteStudy") or {}
    check("414: a route study for DC-3s only ranks DC-3 routes alone, and the page says so (%s)" % msg3[:80],
          "for DC-3s" in msg3 and rs3.get("Type") == "DC-3" and all(x["Type"] == "DC-3" for x in rs3.get("Rows", []))
          and abs(cash2 - price - S.players["P1"]["Cash"]) < 0.01 and "route study for DC-3s only</h2>" in r3
          and W.do_action({"do": "route_study", "type": "Concorde", "back": "/reports"}).startswith("Rejected"))
    # to-do 417 (Richard 18 Nov 2026): every route study bought is kept and listed, with its date and filter; Show opens one
    sts = S.players["P1"].get("RouteStudies") or []
    r4 = page_reports({"report": "Considered", "study": "1"})
    check("417: both studies are kept and listed newest first, with date and filter; study 1 opens the every-type one (%d kept)" % len(sts),
          [x["No"] for x in sts] == [1, 2] and sts[0]["Type"] is None and sts[1]["Type"] == "DC-3"
          and "Your route studies (2)" in r3 and r3.index("DC-3 only") < r3.index("none (every type)")
          and 'study=1#best">Show</a>' in r3 and "shown below" in r3
          and 'study=2#best">Show</a>' in r4 and "for DC-3s only</h2>" not in r4 and "Profit per month" in r4)
    # to-do 419 (Richard 18 Nov 2026, his 1948 save): a route asked for today is listed in Your routes, marked waiting, with
    # Cancel; asking again for its name says where it is
    e2 = A.effective_airports("P1")[:2]
    W.do_action({"do": "create_route", "stop1": e2[0], "stop2": e2[1], "name": "Test419", "back": "/routes"})
    rp = W.ROUTES["routes"]({})
    again = W.do_action({"do": "create_route", "stop1": e2[0], "stop2": e2[1], "name": "Test419", "back": "/routes"})
    wait = re.search(r'<tr class="waitrow"[^>]*>(.*?)</tr>', rp, re.S)
    check("419: a route asked for today is a row of Your routes, marked waiting, with Cancel; the same name again says where (%s)" % again[:90],
          wait is not None and "&#9203; waiting" in wait.group(1) and "Test419" in wait.group(1) and ">Cancel<" in wait.group(1)
          and again.startswith("Rejected") and "marked \u23f3 waiting" in again and "made at the end of today" in again)
    # to-do 420 (Richard 18 Nov 2026: "name routes with their airport codes ... Perhaps: R0117 (BOS-LAX)"): pages and
    # messages name a route with its airports; a name that is its airports is not repeated
    q420 = next(x for x in S.queue if x["Action"] == "CreateRoute" and x["Args"]["Name"] == "Test419")["Args"]["Route"]
    tag420 = "%s Test419 (%s-%s)" % (q420, e2[0], e2[1])
    S.routes["R9420"] = {"Id": "R9420", "Owner": "P1", "Name": "Windy", "Type": "Periodic", "Airports": ["ATL", "CHI"]}
    own = S.routes["R9420"]
    otag = U.route_tag(own["Id"])
    n0 = len(S.messages)
    U.log_message("P1", "route %s and route %s %s." % (own["Id"], q420, "-".join(e2)))
    # goal-test round 153: a name ending with the airports (the computers' "Computer 1 ATL-CHI") does not give them twice,
    # and an id written with its name is named in their place
    S.routes["R9421"] = dict(own, Id="R9421", Name="Computer 1 ATL-CHI")
    t421 = U.with_route_airports("Prices optimized on route R9421 Computer 1 ATL-CHI.")
    check("420: a computer's route name gives its airports once (%s)" % t421,
          U.route_tag("R9421") == "R9421 Computer 1 (ATL-CHI)" and t421 == "Prices optimized on route R9421 Computer 1 (ATL-CHI).")
    del S.routes["R9420"], S.routes["R9421"]
    check("420: routes named with their airports in the waiting row, the refusal and messages (%s; %s)" % (otag, S.messages[-1]["Text"]),
          otag == "R9420 Windy (ATL-CHI)" and tag420 in wait.group(1) and tag420 in again
          and len(S.messages) == n0 + 1 and S.messages[-1]["Text"] == "route %s and route %s." % (otag, tag420)
          and U.with_route_airports("/routes?route=%s (%s)" % (own["Id"], q420)) == "/routes?route=%s (%s)" % (own["Id"], q420)
          and U.route_tag("R99999") == "R99999")
    for qx in [x for x in S.queue if x["Action"] == "CreateRoute" and x["Args"]["Name"] == "Test419"]:
        W.do_action({"do": "cancel", "qid": qx["Id"], "back": "/routes"})
    tried = []
    _RPL.seed_pairs("P1", "DC-3", D.airport_codes()[:30], 1500, lambda a, b: tried.append((a, b)) or 0.0)
    check("332: with advice off a policy tries only the Shortlist pairs when it seeds its lines (%d tried)" % len(tried),
          0 < len(tried) <= ADV.shortlist_size())
    G.new_game(seed=332, players=[{"Name": "C1", "Type": "Computer"}, {"Name": "C2", "Type": "Computer"}])
    ADV.set_on(False)
    SIM.advance_days(45)
    nr = [len(A.routes_of(x)) for x in ("P1", "P2")]
    check("332: computers play with advice off, picking their routes from a shortlist (routes after 45 days: %s)" % nr,
          all(n > 0 for n in nr))


def _build74n(W):
    """build 74n: small fixes from the naive-bot tests of build 74l (14 Nov 2026)"""
    from airlinesim.views.airports import page_airports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"},
                                         {"Name": "Three", "Type": "Human"}])
    _web.UI["player"] = "P1"
    for k, pl in enumerate(("P2", "P3")):
        S.rights["F%d" % k] = {"Id": "F%d" % k, "Player": pl, "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1],
                               "Effective": [1946, 1, 1]}
    h = page_airports({})
    check("353: the Airports page names an airport left out of the list because every slot is taken, and who holds them",
          "Not for sale: 1 airport where every landing-right slot is taken" in h and (
              "Chicago (CHI): Two, Three" in h or "Chicago (CHI): 2 other airlines" in h))     # build 104b: 518
    i = h.find('data-k="airports_not_for_sale"')
    check("74zb: the not-for-sale list is behind a List airports not for sale button (Richard), hidden at first",
          i > 0 and ">List airports not for sale</button>" in h and 'data-on="Hide airports not for sale"' in h
          and h.find('class="showpart" data-k="airports_not_for_sale" style="display:none"') < h.find("Chicago (CHI): "))
    # 342: the statement ends with the next month's ownership charge, so its cash meets the top bar's
    from airlinesim.views.reports import page_reports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    _web.UI["player"] = "P1"
    SIM.advance_to_next_month()
    SIM.advance_to_next_month()
    st = RP.monthly_statement("P1")
    nx = st.get("NextOwnership") or {}
    h = page_reports({"report": "Statement"})
    check("342: the statement gives next month's ownership charge and the cash after it, which is the cash now (%s)" % nx,
          nx.get("Ownership") == 500.0 and abs(nx.get("CashAfter", 0) - S.players["P1"]["Cash"]) < 0.01
          and "Ownership charge for Mar 1946, taken on its 1st" in h)
    # 350: the small line under Cash available says the queued purchases are already taken off
    S.players["P1"]["Cash"] = 150_000.0
    A.buy_aircraft("P1", "DC-3", [10, 80, 10])
    check("350: the cash box's small line says the queued purchases are already taken off",
          "already taken off: $" in W.cash_banner("P1", 150_000.0))
    # 356: with a fixed seed on the Way to play page, the Game page names it
    from airlinesim import ways as WY
    from airlinesim.views.game import page_game
    was = WY.way()
    WY.set_way("classic")
    _web.UI["way_seed"] = 777
    try:
        h = page_game({})
    finally:
        _web.UI.pop("way_seed", None)
        WY.set_way(was)
    check("356: in Classic with a fixed seed set on Way to play, the Game page says every new game takes that seed",
          "Every new game takes seed 777" in h and "a new seed from the clock" not in h.split("Every new game")[1][:60])


def _build74o(W):
    """build 74o: fixes from the naive-bot tests of build 74n (14 Nov 2026)"""
    from airlinesim import weekly as WK, rights as RT
    from airlinesim.views import game as VG
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    _web.UI["player"] = "P1"
    h = VG.page_game({})
    check("357: the Game page keeps the Start a new game form's unused choices when a switch on the page is ticked",
          "sessionStorage" in h and "ngdraft" in h)
    check("358: before the game starts the Home base list shows plain markets", "next game&#x27;s market" not in h
          and "next game's market" not in h)
    SIM.advance_to_next_month()
    h = VG.page_game({})
    check("358: once the game has begun, the Home base list and its note say the markets are the next new game's",
          ("next game&#x27;s market" in h or "next game's market" in h) and "not this game" in h)
    # 359: with the weekly split, a lost landing-rights purchase in the draft on the 1st stops the clock that evening
    was_on = WK.on_q()
    real = SIM.AI.landing_rights_draft
    WK.set_on(True)
    try:
        SIM.AI.landing_rights_draft = lambda: RT.note_rights_lost("P1", "CHI", "test: another airline took the last slot")
        txt = SIM.advance_with_stops("month")
        d1 = list(S.clock["Date"])
        SIM.AI.landing_rights_draft = real
        txt2 = SIM.advance_with_stops("month")
        d2 = list(S.clock["Date"])
    finally:
        SIM.AI.landing_rights_draft = real
        WK.set_on(was_on)
    check("359: with the weekly split, landing rights lost in the draft on 1 Feb stop the clock after that day (%s; %s)" % (d1, txt),
          d1 == [1946, 2, 2] and "landing rights not bought" in txt and "happened between" not in txt)
    check("359: with nothing to stop for, the split plays on to the month's end (%s)" % d2, d2 == [1946, 3, 1])
    st = SIM.draft_watch()
    S.players["P1"]["Cash"] = -1.0
    check("359: the draft check also stops for cash going below zero", SIM.draft_stop_q(
        {"rights_lost": st["rights_lost"], "cash": {"P1": 10.0}}))
    # 360: the All airlines report breaks each net worth into its parts
    from airlinesim.views.reports import page_reports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"}])
    _web.UI["player"] = "P1"
    A.buy_aircraft("P2", "DC-3", [10, 80, 10])
    SIM.advance_days(2)
    rows = RP.net_worth_report()
    check("360: the net worth parts add up to each airline's net worth, orders counted (%s)" % rows[1],
          all(abs(r["NetWorth"] - SIM.net_worth(p)) < 0.01 for r, p in zip(rows, ("P1", "P2")))
          and rows[1]["Orders at refund value"] > 0)
    h = page_reports({"report": "Airlines"})
    check("360: the All airlines report shows the net worth part by part", "Net worth, part by part" in h
          and "Orders at refund value" in h)
    # 361: landing rights that would become usable after the game's last day: the Airports page and the purchase say so
    from airlinesim.views.airports import page_airports
    h = page_airports({})
    check("361: no warning while bought rights become usable within the game", "after this game ends" not in h)
    S.config["EndDate"] = [1946, 1, 31]
    h = page_airports({})
    msg = A.buy_landing_rights("P1", "CHI")
    check("361: when bought rights would become usable after the game ends, the Airports page and the purchase say so (%s)" % msg,
          "after this game ends on 31 Jan 1946" in h and "after this game ends" in msg)


def _build74p(W):
    """build 74p: from the naive-bot tests of build 74n (14 Nov 2026)"""
    from airlinesim.views.reports import page_reports
    from airlinesim.views import game as VG
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"}])
    _web.UI["player"] = "P1"
    S.rights["F9"] = {"Id": "F9", "Player": "P1", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    S.rights["F8"] = {"Id": "F8", "Player": "P2", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    A.create_route("P2", ["CHI", "NYC"])
    SIM.advance_days(1)
    rid = A.routes_of("P2")[0]["Id"]
    A.assign_route("P2", A.aircraft_of("P2")[0]["Id"], rid)
    SIM.advance_days(1)
    tr = RP.try_route("P1", "CHI-NYC")
    n = [x for x in tr["Notes"] if "would arrive about" in x]
    check("363: Try a route says when the best type ordered today would arrive and how many rival aircraft fly the pairs (%s)" % n,
          len(n) == 1 and "fly 1 aircraft on this route's pairs today (Two: 1)" in n[0] and "Computer airlines often open busy pairs" in n[0])
    SIM.advance_to_next_month()
    h = page_reports({"report": "Statement"})
    check("74p: the statement's starting cash is the cash before the month's ownership charge, and says so",
          "Cash at start of month, before its ownership charge (taken on the 1st, in Ownership above)" in h)
    h = VG.page_game({})
    check("364: the Players table says what Months does and that the computers' 3 is no edge", "the computers&#x27; 3 is no edge" in h
          or "the computers' 3 is no edge" in h)


def _build74q(W):
    """build 74q: from the naive-bot tests of build 74o (14 Nov 2026)"""
    from airlinesim.views.airports import page_airports
    from airlinesim.views.reports import page_reports
    from airlinesim import policyrights as POLR
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    _web.UI["player"] = "P1"
    h = page_airports({})
    # build 104 (manual 2-a): behind the Landing rights [?] button, without the months of play
    check("365: the Airports page says when rights bought today become usable",
          "Rights bought today: usable from 01 Feb 1946 (a wait of 1 month," in h and "months of play" not in h)
    check("367: a new type's message gives its price, lead time and monthly output",
          "delivered about 9 months after ordering, 4 per month built for all airlines" in D.type_announcement_text("soon", "DC-6"))
    h = page_reports({"report": "Airlines"})
    ha = page_airports({})
    check("369: the airports for sale give each airport's market, as the Home base list does",
          "market " in ha and ("Market: the airport&#x27;s people" in ha or "Market: the airport's people" in ha))
    check("74q: the All airlines report explains the Pending column", "<b>Pending</b>: airports whose rights it has bought" in h)
    # a computer's policy buys no rights that would become usable only after the game ends
    POLR.draft_turn("P2")
    bought = bool(A.queued_actions("P2", "BuyRights"))
    for q in list(S.queue):
        if q["Action"] == "BuyRights":
            S.queue.remove(q)
    S.players["P2"].pop("BoughtThisMonth", None)
    S.config["EndDate"] = [1946, 1, 31]
    POLR.draft_turn("P2")
    check("74q/497: a computer's policy buys landing rights without regard to the game's end (with time left: %s)" % bought,
          bought and bool(A.queued_actions("P2", "BuyRights")))


def _build74r(W):
    """build 74r: from the naive-bot tests of build 74q (14 Nov 2026)"""
    from airlinesim.views.airports import page_airports
    from airlinesim import ai as AI, rights as RT, regional as RG, fleet as FL, pricing as PR, advice as ADV
    G.new_game(home_base="NYC", players=[{"Name": "Ann", "Type": "Human"}, {"Name": "Ben", "Type": "Human"},
                                         {"Name": "Cy", "Type": "Human"}])
    order = A.draft_order()
    a, b, c = order[0], order[1], order[2]
    x, y = "BOS", "PHL"
    for _ in range(RG.slots(x) - 1):
        RT.grant_rights(c, x, 1.0, [1945, 12, 1], [1946, 1, 1])
    W.UI["player"] = b
    h = page_airports({})
    # build 104 (manual 2-a, 2-d): the draft's order is no longer on the page; a second choice may come first
    check("370: the Airports page marks an airport with one slot left", "1 slot left" in h and "you are 2nd of 3" not in h)
    r0 = A.buy_landing_rights(b, y, second=True)
    check("370: a second choice may be queued before the first (%s)" % r0, r0.startswith("Queued as your second choice")
          and "with no first choice" in r0)
    A.cancel_queued_action([q for q in A.queued_actions(b, "BuyRights")][0]["Id"])
    A.buy_landing_rights(a, x)
    A.buy_landing_rights(b, x)
    cash0 = A.committed_cash(b)
    r1 = A.buy_landing_rights(b, y, second=True)
    check("370: a pick and a second choice are queued (%s)" % r1, r1.startswith("Queued as your second choice"))
    check("370: the second choice counts in queued cash only for what it costs above the pick",
          abs(A.committed_cash(b) - cash0 - max(0.0, D.landing_rights_price(y) - D.landing_rights_price(x))) < 0.01)
    h = page_airports({})
    check("370: the page shows the second choice in its box, queued, beside the pick",
          "PHL Philadelphia</option></select>" in h and "BOS Boston</option></select>" in h and "Bought only if your first choice is full" in h)
    r2 = A.buy_landing_rights(b, "WAS", second=True)
    check("370: only one second choice (%s)" % r2, r2.startswith("Rejected"))
    A.buy_landing_rights(c, y)
    A.buy_landing_rights(c, "WAS", second=True)
    AI.landing_rights_draft()
    got = {p: [q["Args"] for q in A.queued_actions(p, "BuyRights")] for p in (a, b, c)}
    check("370: the first airline gets the last slot, the second gets its second choice, the third its pick (%s)" % got,
          got[a] == [{"Airport": x}] and got[b] == [{"Airport": y}] and got[c] == [{"Airport": y}])
    check("370: the second airline is told its pick was full and its second choice tried",
          any("Your second choice is tried next" in e["Why"] for e in S.players[b].get("RightsLost", [])))
    check("370: the third airline's unneeded second choice is only a message",
          not S.players[c].get("RightsLost") and any("Second choice WAS not needed" in m.get("Text", "") for m in S.messages if m.get("Player") == c))
    n = A.rights_lost_count(b)
    for e in S.players[b]["RightsLost"]:
        e["Date"] = [1945, 12, 1]
    A.expire_rights_lost()
    check("74r: the rights-lost alert clears itself at the next draft; the count the clock watches stays",
          not S.players[b].get("RightsLost") and A.rights_lost_count(b) == n == 1)
    # 371: idle cash
    W.UI["player"] = a
    S.queue = [q for q in S.queue if q["Player"] != a]
    S.config["RouteAdvice"] = dict(S.config.get("RouteAdvice") or {}, On=False)
    for _ in range(3):
        FL.note_idle_cash()
    bar = W.cash_banner(a, S.players[a]["Cash"])
    check("371: with Route advice off, cash idle 3 months with nothing on order points to the route study (%s)" % bar[-160:],
          "idle 3 months, nothing on order" in bar and "buy a route study" in bar)
    S.config["RouteAdvice"]["On"] = True
    check("371: with Route advice on it points to Best new routes", "see Best new routes" in W.cash_banner(a, S.players[a]["Cash"]))
    A.buy_aircraft(a, "DC-3")
    check("371: an order clears it", "idle" not in W.cash_banner(a, S.players[a]["Cash"]))
    # the Route outlook's counts on a route with aircraft
    # the Route outlook on a new route's first day (naive bot F2): its fares are still the reference ones
    G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Idle", "Type": "Inactive"}])
    S.rights["TCHI"] = {"Id": "TCHI", "Player": "P1", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    for _ in range(4):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Lake")
    G.advance_days(1)
    for aid in list(S.aircraft):
        G.assign_route("P1", aid, "R0001")
    G.advance_days(1)
    # fares far below what the route can charge (F2's were the reference ones, before the first optimization)
    S.routes["R0001"]["Prices"] = [[5.0, 2.0, 1.0], [5.0, 2.0, 1.0]]
    ok, seen = True, 0
    for rid, r in list(S.routes.items()):
        acs = [ac for ac in S.aircraft.values() if ac["Route"] == rid]
        if r["Type"] != "Periodic" or not acs:
            continue
        typ = PR._route_seats_type(r)[0]
        bn = PR.best_count_priced(rid, typ)
        seen += 1
        ok = ok and bn[1] >= PR.project_route(rid, 1)["Profit"] - 0.01
        adv = PR.route_aircraft_advice(r["Owner"], priced=True)[rid]
        ok = ok and (adv["Most aircraft"] >= 1 or bn[1] <= 0)
        print("      74r outlook: %s now %d, best %s, most %d, projected %.0f" % (rid, len(acs), bn, adv["Most aircraft"],
                                                                                PR.project_route(rid)["Profit"]))
    check("74r: on a route with aircraft the outlook's best count is never below one aircraft at today's fares, and Most "
          "aircraft is not none beside a count that earns a profit (%d routes)" % seen, ok and seen > 0)


def _build74s(W):
    """build 74s: from the naive-bot tests of build 74r (14 Nov 2026)"""
    from airlinesim.views.airports import page_airports
    from airlinesim import fleet as FL, policy as POL
    G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Rival", "Type": "Human"}])
    W.UI["player"] = "P1"
    S.config["RouteAdvice"] = dict(S.config.get("RouteAdvice") or {}, On=False)
    for _ in range(3):
        FL.note_idle_cash()
    h = page_airports({})
    check("372: after 3 idle months a line on every page offers the route study",
          "idle 3 months, nothing on order." in h and "<button>Buy a route study</button>" in h)
    W.do_action({"do": "idle_cash_seen"})
    h = page_airports({})
    check("372: Not now hides the line until next month; the cash box still says so",
          "<button>Buy a route study</button>" not in h and "idle 3 months, nothing on order" in h)
    # 373: a sale of an aircraft in the air
    S.rights["TCHI"] = {"Id": "TCHI", "Player": "P1", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    S.rights["UCHI"] = {"Id": "UCHI", "Player": "P2", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    for _ in range(2):
        A.create_aircraft("P1", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Lake")
    G.advance_days(1)
    mine = [a for a in S.aircraft if S.aircraft[a]["Owner"] == "P1"]
    for aid in mine:
        G.assign_route("P1", aid, "R0001")
    G.advance_days(1)
    a = S.aircraft[mine[0]]
    keep = (a["Status"], a.get("ArriveTime"), a.get("To"))
    a["Status"], a["ArriveTime"], a["To"] = "Flying", U.current_day() + 1.5, "CHI"
    msg = A.sell_aircraft("P1", mine[0])
    check("373: selling an aircraft in the air says it is sold when it lands, and about when (%s)" % msg,
          "it is in the air: sold when it lands at CHI, about " in msg)
    bar = W.cash_banner("P1", S.players["P1"]["Cash"])
    check("373: the cash box gives the sale still to come", "sale to come: about " in bar and "when it lands at CHI" in bar)
    S.queue = [q for q in S.queue if q["Action"] != "SellAircraft"]
    a["Status"], a["ArriveTime"], a["To"] = keep
    # 374: a rival opens one of the route's pairs
    S.players["P1"]["OptimizeEvery"] = 1
    POL.reprice_on_change("P1")
    S.queue = [q for q in S.queue if q["Action"] not in ("OptimizeRoute", "OptimizeAll")]     # as at the end of the day
    S.routes["R0901"] = dict(S.routes["R0001"], Id="R0901", Owner="P2", Name="Copy")
    S.routes["R0901"].pop("PolicyRivals", None)
    rid_ac = A.create_aircraft("P2", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    S.aircraft[rid_ac if isinstance(rid_ac, str) else list(S.aircraft)[-1]]["Route"] = "R0901"
    n0 = len(S.messages)
    POL.reprice_on_change("P1")
    check("374: a route is re-priced when another airline begins flying one of its city pairs",
          any("Rival began flying one of its city pairs" in m["Text"] for m in S.messages[n0:]))
    n1 = len(S.messages)
    S.queue = [q for q in S.queue if q["Action"] not in ("OptimizeRoute", "OptimizeAll")]
    POL.reprice_on_change("P1")
    check("374: only once", not any("began flying" in m["Text"] for m in S.messages[n1:]))
    check("74s: the days box has a name of its own", 'aria-label="how many days, weeks, months or years to play"' in page_airports({}))


def _build74x(W):
    """build 74x: Richard 14 Nov 2026: 381 Take turns, 382 acting as another person's airline asks first; the Show button
    beside Show all airports dropped"""
    import time as _t
    from airlinesim import turns as TT
    from airlinesim.views.airports import page_airports
    from airlinesim.views.game import page_game
    G.new_game(home_base="NYC", players=[{"Name": "Ann", "Type": "Human"}, {"Name": "Bob", "Type": "Human"}])
    keep = W.UI.get("player"), W.UI.get("status"), W.UI.get("act_ask")
    try:
        W.UI["player"] = "P1"
        h = page_airports({})
        check("74x: Show all airports is a tick box with no Show button beside it",
              "Show all airports" in h and "<button>Show</button>" not in h)
        from airlinesim.views.map import page_map
        from airlinesim import ways as WY0
        way0 = WY0.chosen()
        WY0.set_way("enhanced")         # build 105 (to-do 520): Classic's top bar has no wall-clock time
        h = page_map({})
        WY0.set_way(way0)
        z, b, n = h.find('id="mapzoom"'), h.find('id="mapnotebtn"'), h.find("Each airline has its own colour")
        # build 75g (Richard 15 Nov 2026): on the status line's row, at its right end (was at the bottom of the clock box)
        i_row = h.find('class="hstatrow"')
        check("75g: the wall-clock time of a month is on the status line's row, right of it, on every page",
              h.count('id="monthtime"') == 1 and 0 < i_row < h.find('class="status', i_row + 20) < h.find('id="monthtime"')
              < h.find('class="hbox hsteps"') < h.find("</header>"))
        check("74x: the Map's key is behind a Legend button to the right of the zoom buttons, closed at first",
              0 <= z < b < n and '<div id="mapnote" hidden>' in h)
        h = page_game({})
        check("381: with two human airlines the Game page offers Take turns", 'id="taketurns"' in h and "Take turns" in h)
        W.press({"do": "take_turns", "on": "1", "length": "week"})
        check("381: Take turns is set on, a week a turn (%s)" % W.UI["status"], TT.on_q() and TT.length() == "week")
        d0 = list(U.current_date())
        W.press({"do": "advance", "days": "1"})
        check("381: with Take turns on a clock button is refused (%s)" % W.UI["status"],
              W.UI["status"].startswith("Rejected: Take turns is on") and list(U.current_date()) == d0)
        h = page_game({})
        check("381: the top bar has End my turn in place of the clock buttons, and who is still to move",
              "End my turn" in h and ">Next day<" not in h and "still to move: <b>Ann, Bob</b>" in h)
        W.press({"do": "end_turn"})
        check("381: Ann ends its turn; the clock waits for Bob (%s)" % W.UI["status"],
              "waiting for Bob" in W.UI["status"] and list(U.current_date()) == d0 and TT.done_q("P1"))
        W.press({"do": "buy_aircraft", "type": "DC-3"})
        check("381: an airline that has ended its turn is told so when it tries to play (%s)" % W.UI["status"],
              W.UI["status"].startswith("Rejected: Ann has ended its turn"))
        # build 104b (to-do 513, Richard 7 Dec 2026): one screen: after End my turn, a neutral hand-over page
        h = page_game({})
        main = h[h.find("<main>"):h.find("</main>")] if "<main>" in h else h
        flags = ["Ann has ended its turn" in h, "Still to move: <b>Bob</b>" in h, "I am Ann</button>" in h,
                 "I am Bob</button>" in h, 'class="cashbox"' not in h, "Acting as" not in main, "$" not in main]
        check("513: after Ann ends its turn the screen shows the hand-over page: who has ended, who is still to move, "
              "I am Ann / I am Bob, and no airline's cash or page %s" % ("" if all(flags) else flags), all(flags))
        W.press({"do": "handover_pick", "p": "P1"})
        check("513: I am Ann closes the hand-over page and the screen is Ann's again (%s)" % W.UI["status"],
              W.UI["player"] == "P1" and not W.handover_q() and "Acting as" in page_game({}))
        # 382: acting as the other person's airline asks first
        W.press({"do": "act_as", "p": "P2"})
        check("382: acting as another person's airline asks first (%s)" % W.UI["status"],
              W.UI["player"] == "P1" and W.UI.get("act_ask") == "P2" and "another person's airline" in W.UI["status"])
        h = page_game({})
        check("382: the question has Act as Bob and Stay as Ann buttons", "Act as Bob" in h and "Stay as Ann" in h)
        W.press({"do": "act_as", "p": "P2", "sure": "1"})
        msgs = [m["Text"] for m in S.messages if m["Player"] == "P2"]
        check("382: after the answer the screen acts as Bob, and Bob's messages say the screen was switched",
              W.UI["player"] == "P2" and any("switched from Ann to act as Bob" in t for t in msgs))
        W.press({"do": "end_turn"})
        for _ in range(600):
            if not W.RUN["on"]:
                break
            _t.sleep(0.05)
        check("381: when the last human airline ends its turn the clock plays a week (%s, %s)" % (
            U.date_string(U.current_date()), W.UI["status"]),
              U.days_from_civil(list(U.current_date())) == U.days_from_civil(d0) + 7 and not TT.done_q("P1") and not TT.done_q("P2"))
        st = TT.state("P1")
        check("381: the interface's header says whose turn it is and the draft order",
              st["on"] and st["you_owe_turn"] and st["still_to_move"] == ["Ann", "Bob"] and len(st["draft_order"]) == 2)
        # a turn the clock stopped short of: only the airline that lost a pick owes a turn
        snap = TT.before_run()
        S.players["P1"]["RightsLostN"] = S.players["P1"].get("RightsLostN", 0) + 1
        owe = TT.after_run(snap)
        check("381: when the clock stops short for a lost pick, only that airline owes a turn (%s)" % owe,
              owe == ["P1"] and TT.done_q("P2") and not TT.done_q("P1") and TT.days_to_play() == 7)
        W.press({"do": "take_turns", "on": "", "length": "week"})
        check("381: Take turns off again", not TT.on_q())
    finally:
        W.RUN["on"] = False
        W.UI["player"], W.UI["status"] = keep[0], keep[1]
        W.UI.pop("act_ask", None)


def _build74z(W):
    """build 74z (to-do 384, Richard 14 Nov 2026): the Map previews the next new game's world before it starts"""
    import re as _re
    from airlinesim.views.map import page_map
    from airlinesim.views.game import page_game
    G.new_game(seed=12345)
    keep = W.UI.get("player"), dict(W.UI.get("pages") or {})
    try:
        W.UI["player"] = "P1"
        h = page_map({"preview": "next", "world": "world", "world_seed": "2132216178"})
        tip = lambda k: (_re.search(r"<title>(%s [^<]*)</title>" % k, h) or _re.search("x^", "")) and \
            _re.search(r"<title>(%s [^<]*)</title>" % k, h).group(1)
        check("384: the preview of shuffled worldwide, world seed 2132216178 (Richard's game) deals Houston Moscow's numbers "
              "(income 0.21, market 472) and Memphis Pittsburgh's (market 1,442) (%s; %s)" % (tip("HOU"), tip("MEM")),
              "market 472 (5.1 million people, income 0.21" in (tip("HOU") or "") and "numbers dealt from MOW" in (tip("HOU") or "")
              and "market 1,442 (1.4 million people, income 1.00" in (tip("MEM") or ""))
        check("384: the preview draws no routes or rights of the game in progress, says it is not this game, and lists the "
              "twelve largest markets", "data-r=" not in h and "<b>not</b> the game in progress" in h
              and "The twelve largest markets" in h and h.count('class="popsize"') > 50)
        hp = page_map({"preview": "next", "world": "off", "sizeby": "population"})
        check("384: the real world's preview, circles by people: New York 11.7 million, market 11,676 (UN data from build 76)",
              "NYC New York: market 11,676 (11.7 million people, income 1.00" in hp and 'value="population" selected' in hp)
        W.remembered_query("map", "preview=next&world=world&world_seed=5&region=Europe")
        rq = W.remembered_query("map", "")
        check("384: a preview is not remembered as the Map page's own view (%r)" % rq, "preview" not in rq and "world_seed" not in rq)
        g = page_game({})
        check("384: the Game page's World box has See it on the Map, built from the form's World box and world seed",
              'href="/map?preview=next"' in g and "See it on the Map" in g and "select[name=world]" in g)
        check("74z: a press of an action's button greys out its form's buttons (or its alert line's), and a second press is "
              "not sent", "var greyChoice" in g and "box.closest" not in g and "f.closest('.alert')" in g
              and "data-sent" in g and "e.defaultPrevented" in g and "button.chosen" in W.CSS)
        # to-do 385 (Richard 14 Nov 2026): the route study (Best new routes) also takes airports whose rights are still
        # waiting, and says from when each such route is possible
        from airlinesim import reports as _RP
        from airlinesim.views.reports import page_reports
        G.new_game(seed=12345)
        today = U.current_date()
        later = U.civil_from_days(U.days_from_civil(today) + 40)
        A.grant_rights("P1", "CHI", 0, today, today)
        A.grant_rights("P1", "NYC", 0, today, later)
        rows = _RP.best_new_routes("P1")
        pend = [x for x in rows if "NYC" in (x["A"], x["B"])]
        now = [x for x in rows if "NYC" not in (x["A"], x["B"])]
        check("385: Best new routes takes the airport whose rights are still waiting (New York, usable in 40 days) and gives "
              "the day each of its routes is possible (%s; %s)" % ([(x["Pair"], x["UsableFrom"]) for x in pend][:2], len(now)),
              pend and all(x["UsableFrom"] == later for x in pend) and now and all(x["UsableFrom"] is None for x in now))
        W.UI["player"] = "P1"
        S.config.setdefault("Advice", {})
        hr = page_reports({"report": "Considered", "best": "1"})
        check("385: the table has a Possible column (now, or from the day) and no Create button for a route not possible yet",
              ">Possible<" in hr and ("from %s" % U.date_string(later)) in hr and "can be created from" in hr) if ">Pair<" in hr else \
            check("385: the Considered page (route study with advice off) still draws", "Routes considered" in hr or "route study" in hr)
        # Richard 14 Nov 2026 (his 1947 save): an empty route no type can fly (NYC-PDL, 2,563 miles) took the airline's only
        # DC-4 in the Route outlook's best share, so every DC-4 route showed 0
        from airlinesim import pricing as _PR, routes as _RT
        G.new_game(seed=12345)
        today = U.current_date()
        for c in ("NYC", "LON"):
            A.grant_rights("P1", c, 0, today, today)
        for rid, stops in (("RX1", ["ATL", "NYC"]), ("RX2", ["ATL", "LON"])):
            rx = {"Id": rid, "Owner": "P1", "Name": rid, "Type": "Periodic", "Airports": stops, "ThroughPrices": {}, "Spacing": True}
            rx["Prices"] = _RT.default_route_prices(rx)
            S.routes[rid] = rx
        _PR.invalidate_route_index()
        for a in [a for a in S.aircraft.values() if a["Owner"] == "P1"]:
            a["Route"] = ""
        adv = _PR.route_aircraft_advice("P1", priced=True)
        check("74za: a route no type can fly (Atlanta-London, %d miles) takes no aircraft in the best share, and the flyable "
              "route keeps its share (%s)" % (U.distance("ATL", "LON"), {k: (v["Type"], v["Best share"], v["Most aircraft"])
                                                                      for k, v in adv.items() if k in ("RX1", "RX2")}),
              adv["RX2"]["Type"] is None and adv["RX2"]["Best share"] == 0 and adv["RX2"]["Most aircraft"] == 0
              and adv["RX1"]["Best share"] >= 1)
        _build74zb(W)
        for rid in ("RX1", "RX2"):
            S.routes.pop(rid, None)
        _PR.invalidate_route_index()
    finally:
        W.UI["player"] = keep[0]
        W.UI["pages"] = keep[1]


def _build75(W):
    """build 75 (to-do 386, Richard 14 Nov 2026): network play: join codes, seats, each seat its own airline and pages"""
    import html
    import http.client as _hc
    from airlinesim import netplay as NP, turns as TT
    G.new_game(home_base="NYC", players=[{"Name": "Ann", "Type": "Human"}, {"Name": "Bob", "Type": "Human"},
                                         {"Name": "Cy", "Type": "Computer"}])
    SIM.confirm_policy_off()
    keep_file, keep_ui = NP.FILE, (W.UI.get("player"), W.UI.get("status"))
    NP.FILE = os.path.join(tempfile.mkdtemp(), "netplay.json")
    host = NP.start("HOSTCODE1", keep_file=False)
    srv = W.make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    old_wait = W.RUN_WAIT

    def req(method, path, body=None, cookie=None, header=None):
        c = _hc.HTTPConnection("127.0.0.1", port, timeout=60)
        hd = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            hd["Cookie"] = "%s=%s" % (NP.COOKIE, cookie)
        if header:
            hd[NP.HEADER] = header
        c.request(method, path, body=urllib.parse.urlencode(body) if body else None, headers=hd)
        r = c.getresponse()
        out = (r.status, dict(r.getheaders()), r.read().decode("utf-8"))
        c.close()
        return out

    def status_of(h):
        m = re.search(r'class="status[^"]*"[^>]*>([^<]*)', h)
        return html.unescape(m.group(1)).replace("\u2716 ", "") if m else ""
    try:
        W.RUN_WAIT = 0
        a, b = NP.STATE["codes"]["P1"], NP.STATE["codes"]["P2"]
        st, hd, h = req("GET", "/fleet")
        st2, _, h2 = req("GET", "/api/state")
        check("75: in a network game a browser without a code gets the join page, and the interface an error 401 (%d, %d)" % (st, st2),
              st == 200 and 'action="/join"' in h and "Join code" in h and "<nav>" not in h and st2 == 401
              and NP.HEADER in h2 and "P1" not in NP.STATE["host"] and a != b and "P3" not in NP.STATE["codes"])
        st, hd, h = req("POST", "/join", {"code": "WRONGCODE"})
        check("75: a wrong code opens nothing (%d)" % st, st == 403 and "opens no seat" in h)
        st, hd, h = req("GET", "/routes?join=" + b.lower()[:4] + "-" + b.lower()[4:] + "&route=")
        check("75: a join link sets the seat's cookie and opens the page without the code (%d %s)" % (st, hd.get("Location")),
              st == 303 and (NP.COOKIE + "=" + b) in hd.get("Set-Cookie", "") and "join" not in hd.get("Location", "")
              and hd.get("Location", "").startswith("/routes"))
        st, _, h = req("GET", "/fleet", cookie=b)
        sel = h[h.find('name="p"'):h.find("</select>", h.find('name="p"'))]
        check("75: Bob's seat plays Bob only: Acting as offers Bob alone, no Game Admin, and the bar says so",
              st == 200 and ">Bob</option>" in sel and ">Ann" not in sel and 'value="ADMIN"' not in sel and "playing Bob" in h
              and 'href="/leave"' in h)
        st, hd, _ = req("POST", "/action", {"do": "act_as", "p": "P1", "back": "/fleet"}, cookie=b)
        _, _, h = req("GET", "/fleet", cookie=b)
        _, _, ha = req("GET", "/fleet", cookie=a)
        check("75: Bob's seat cannot act as Ann; the refusal is in Bob's status line only (%s)" % status_of(h),
              status_of(h).startswith("Rejected: in a network game you play only your own airline")
              and "Rejected" not in status_of(ha) and "playing Ann" in ha)
        n0 = len(S.players)
        for do in ("new_game", "advance", "take_turns", "save_players"):
            req("POST", "/action", {"do": do, "on": "1", "days": "1", "back": "/game"}, cookie=b)
            _, _, h = req("GET", "/game", cookie=b)
            check("75: an airline's seat may not press %s (%s)" % (do, status_of(h)), status_of(h).startswith("Rejected: in a network game")
                  and not TT.on_q() and len(S.players) == n0)
        _, _, h = req("GET", "/game", cookie=b)
        check("75: Bob's Game page says the setup is the host's", "is the host's" in h and "Network play</h2>" not in h)
        ja = json.loads(req("GET", "/api/state", header=a)[2])
        jb = json.loads(req("GET", "/api/state", header=b)[2])
        check("75: the interface takes the code in a header, and each seat sees its own airline (%s, %s)" % (
            ja["viewer"]["airline"], jb["viewer"]["airline"]), ja["viewer"]["airline"] == "P1" and jb["viewer"]["airline"] == "P2")
        st, _, h = req("GET", "/game", cookie=host)
        check("75: the host's Game page lists each human airline's code and join link, not the computer's",
              "Network play</h2>" in h and a in h and b in h and ("?join=" + a) in h and "Cy</td>" not in h)
        req("POST", "/action", {"do": "take_turns", "on": "1", "length": "day", "back": "/game"}, cookie=host)
        check("75: the host may set Take turns", TT.on_q())
        d0 = list(U.current_date())
        _, _, h0 = req("GET", "/fleet", cookie=b)
        sig0 = json.loads(req("GET", "/runstate", cookie=b)[2])["turn"]
        req("POST", "/action", {"do": "end_turn", "back": "/game"}, cookie=a)
        sig1 = json.loads(req("GET", "/runstate", cookie=b)[2])["turn"]
        check("75a: with Take turns on a page carries the turn's mark and asks every 5 s whether it has moved on; Ann's End "
              "my turn changes the mark (%s, %s)" % (sig0, sig1),
              ('data-turn="%s"' % sig0) in h0 and "turnPoll" in h0 and sig0 and sig1 != sig0)
        req("POST", "/action", {"do": "end_turn", "for": "P1", "back": "/game"}, cookie=b)
        _, _, h = req("GET", "/game", cookie=b)
        check("75a: Bob's seat may not end another airline's turn (%s)" % status_of(h),
              status_of(h).startswith("Rejected: only the host may end another airline's turn"))
        check("75a: Bob's top bar says Ann has ended her turn, and when, and the queue says End my turn ends the day",
              "ended: Ann just now" in h and "press End my turn" in W.next_day_words())
        check("75: Ann ends her turn; Bob's page says who is still to move, and the clock has not moved",
              list(U.current_date()) == d0 and TT.done_q("P1") and not TT.done_q("P2"))
        req("POST", "/action", {"do": "end_turn", "back": "/game"}, cookie=b)
        t0 = time.time()
        while W.RUN["on"] and time.time() - t0 < 60:
            time.sleep(0.1)
        check("75: when Bob ends his turn too the clock plays the turn (a day: %s to %s)" % (d0, list(U.current_date())),
              list(U.current_date()) != d0 and not TT.done_q("P1") and not TT.done_q("P2"))
        d1 = list(U.current_date())
        req("POST", "/action", {"do": "end_turn", "back": "/game"}, cookie=a)
        _, _, h = req("GET", "/game", cookie=host)
        req("POST", "/action", {"do": "end_turn", "for": "P2", "back": "/game"}, cookie=host)
        t0 = time.time()
        while W.RUN["on"] and time.time() - t0 < 60:
            time.sleep(0.1)
        check("75a: the host's box has End its turn for an airline still to move, and the host ends Bob's turn for him: the "
              "clock moves (%s to %s) and Bob's messages say so" % (d1, list(U.current_date())),
              'name="for" value="P2"' in h and 'name="for" value="P1"' not in h and list(U.current_date()) != d1
              and any(m["Player"] == "P2" and "The host ended Bob's turn" in m["Text"] for m in S.messages[-60:]))
        for th in threading.enumerate():
            if th.name == "clock":
                th.join(60)      # the run writes its own last status line after RUN["on"] goes off
        W.UI["status"] = "Clock stopped: a test line for every seat."
        _, _, h = req("GET", "/fleet", cookie=a)
        _, _, h2 = req("GET", "/fleet", cookie=a)
        check("75: a status line set by the clock reaches each seat once (%s)" % status_of(h),
              status_of(h) == "Clock stopped: a test line for every seat." and status_of(h2) == status_of(h))
        req("POST", "/action", {"do": "net_new_code", "p": "P2", "back": "/game"}, cookie=host)
        st, _, h = req("GET", "/fleet", cookie=b)
        b2 = NP.STATE["codes"]["P2"]
        st2, _, h2 = req("GET", "/fleet", cookie=b2)
        check("75: the host gives Bob a new code: the old one opens nothing, the new one opens his seat",
              b2 != b and 'action="/join"' in h and "playing Bob" in h2)
        st, hd, h = req("GET", "/leave", cookie=a)
        check("75: Leave forgets the browser's code", NP.COOKIE + "=;" in hd.get("Set-Cookie", "") and 'action="/join"' in h)
    finally:
        W.RUN_WAIT = old_wait
        NP.stop()
        NP.FILE = keep_file
        TT.set_take_turns(False, "month")
        srv.shutdown()
        srv.server_close()
        W.UI["player"], W.UI["status"] = keep_ui


def _cell_repeats(h):
    """build 74zb: sentences of 45 characters or more that repeat in more than one table cell of page h (not those with a
    figure in them: an aircraft's or route's own numbers)"""
    import re as _re
    seen, rep = {}, set()
    for c in _re.findall(r"<td[^>]*>(.*?)</td>", h, _re.S):
        txt = _re.sub(r"<[^>]+>", " ", c)
        for sen in set(x.strip() for x in _re.split(r"[.;:(]", txt) if len(x.strip()) >= 45 and not _re.search(r"\d", x)):
            seen[sen] = seen.get(sen, 0) + 1
            if seen[sen] > 1:
                rep.add(sen)
    return sorted(rep)



def _build75b(W):
    """build 75b (Richard 15 Nov 2026): after the first choice of the month's draft, the Airports page kept no sort box and
    the second-choice list read in alphabetical order; a Market sort too"""
    from airlinesim.views.airports import page_airports
    from airlinesim import actions as A
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"},
                                         {"Name": "Three", "Type": "Human"}])
    _web.UI["player"] = "P1"
    order = W.sort_airports(["NYC", "ATL", "BOS", "MIA", "LON"], "Market", "NYC")
    t = U.year_fraction(U.current_date())
    check("75b: sort by market puts the largest market first (%s)" % order,
          [D.market_size(c, t) for c in order] == sorted([D.market_size(c, t) for c in order], reverse=True))
    h0 = page_airports({"sort": "PriceHigh"})
    W.press({"do": "buy_rights", "code": "LON", "back": "/airports?sort=PriceHigh"})
    h = page_airports({"sort": "PriceHigh"})
    picked = "LON London</option></select>" in h       # build 104: the first-choice box keeps it
    i = h.find("sorted by")
    check("75b: once a first choice is queued, the Airports page still has its sort box, with the market sort (Richard)",
          picked and i > 0 and 'value="Market"' in h and 'value="PriceHigh" selected' in h)
    j = h.find("Queue second choice")
    if j > 0:
        sel = h[h.rfind("<form", 0, j):j]
        codes = [c for c in __import__("re").findall(r'option value="([A-Z]{3})"', sel)]
        prices = [D.landing_rights_price(c) for c in codes]
        check("75b: the second-choice list follows the sort (highest rights price first) and shows the market (%s)" % codes[:4],
              codes and prices == sorted(prices, reverse=True) and "market " in sel and "LON" not in codes and i < j)
    check("75b: the table of airports for sale has no second sort box while a pick is queued",
          h.count('sorted by <select name="sort"') + h.count('Sorted by <select name="sort"') == 1
          and h0.count('sorted by <select name="sort"') == 1)


def _build75d(W):
    """build 75d (15 Nov 2026): fixes from the careful-player check of build 75c and Richard's Route 19 question"""
    from airlinesim.views.fleet import page_fleet
    from airlinesim.views.routes import page_routes
    from airlinesim.views.game import page_game
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    _web.UI["player"] = "P1"
    S.rights["T75d"] = {"Id": "T75d", "Player": "P1", "Airport": "BOS", "Price": 0.0, "Purchased": [1946, 1, 1],
                        "Effective": [1946, 1, 1]}
    r = A.create_route("P1", ["NYC", "BOS"], "Periodic")
    A.process_queue()
    rid = max(x for x in S.routes if S.routes[x]["Owner"] == "P1")
    res = W.do_action({"do": "buy_aircraft", "type": "DC-3", "route": rid, "f": "10", "e": "80", "c": "10", "back": "/fleet"})
    h = page_fleet({})
    i = h.find('id="orderform"')
    form = h[i:h.find("</form>", i)]
    check("75d: the Fleet page's order form keeps the route on delivery of the last order (%s)" % res,
          'value="%s" selected' % rid in form)
    A.process_queue()
    oid = max(o["Id"] for o in A.orders_of("P1"))
    q = A.delete_route("P1", rid)
    n = len(S.messages)
    A.process_queue()
    msg = " ".join(m["Text"] for m in S.messages[n:] if m["Player"] == "P1")
    check("75d: deleting a route that an aircraft on order names says the aircraft will wait at home (%s)" % q,
          oid in q and "waits at home" in q and ("Route %s (NYC-BOS) deleted; %s" % (rid, oid)) in msg)     # to-do 420: named with its airports
    r2 = A.create_route("P1", ["NYC", "BOS"], "Periodic")
    A.process_queue()
    rid2 = max(x for x in S.routes if S.routes[x]["Owner"] == "P1")
    hr = page_routes({"route": rid2})
    hg = page_game({})
    check("75d: the route card's buttons, the outlook's type and Set the last year come back without an anchor (no jump)",
          "#route-card" not in hr.split('id="route-card"')[1] if 'id="route-card"' in hr else False)
    check("75d: the outlook type and Set the last year return to their page without an anchor",
          'value="/routes#outlook"' not in hr and 'value="/game#end"' not in hg)

def _build75e(W):
    """build 75e (15 Nov 2026): naive-bot to-dos 393 (a route change through a stop) and 395 (no policy orders that
    arrive after the game ends)"""
    from airlinesim import fleet as FL
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    for k, c in (("T75e1", "BOS"), ("T75e2", "CHI"), ("T75e3", "WAS")):
        S.rights[k] = {"Id": k, "Player": "P1", "Airport": c, "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    A.create_route("P1", ["NYC", "BOS"], "Periodic")
    A.create_route("P1", ["CHI", "WAS"], "Periodic")
    A.process_queue()
    mine = sorted(x for x in S.routes if S.routes[x]["Owner"] == "P1")
    r1, r2 = mine[-2], mine[-1]
    a = A.aircraft_of("P1")[0]["Id"]
    ac = S.aircraft[a]
    FL.switch_route(a, r1, 0.0)
    ac["Location"], ac["Pos"] = "BOS", 2
    FL.do_assign_route("P1", a, r2, 0.0)
    ok1 = ac.get("StopAt") == "NYC" and ac.get("AfterStop") == r2
    ac["Location"], ac["Status"] = "NYC", "Ground"
    n = len(S.queue)
    A.on_landing(a, 0.0)
    acts = [q["Action"] for q in S.queue[n:] if q["Player"] == "P1"]
    check("75e: a route change that cannot be reached along the old route flies on to the stop, then takes a repositioning "
          "flight to the chosen route (%s)" % acts, ok1 and "CreateRoute" in acts and "AssignRoute" in acts)
    S.config["EndDate"] = [1946, 6, 30]
    late = FL.after_game_end_q("DC-4")
    FL.POLICY_ORDERING["on"] = True
    try:
        res = A.buy_aircraft("P2", "DC-4")
    finally:
        FL.POLICY_ORDERING["on"] = False
    hand = A.buy_aircraft("P1", "DC-4", [10, 80, 10])
    check("75e/495: a policy may order an aircraft delivered after the game ends, as the game may be carried on (%s)" % res,
          late and res.startswith("Queued"))
    check("75e: a player ordering an aircraft delivered after the game ends is told so (%s)" % hand,
          hand.startswith("Queued") and "after this game ends" in hand)
    from airlinesim import policyfleet as POLF
    from airlinesim import policy as _POL
    import inspect
    chx = POLF.choose("P2", _POL._Day("P2"))
    ch = [x[1] for x in chx]
    check("75f/495: near the end Choose still offers types delivered after the game ends, each paying its price within its "
          "useful life (%s; DC-4 late: %s)" % (ch, late),
          all(POLF.pays_in_life(x[2], x[4], x[1]) for x in chx) and "after_game_end_q" not in inspect.getsource(POLF.choose))
    from airlinesim.views.game import page_game
    import inspect
    check("75e: the Game page's Inactive warning sits in a box the Players table's background save redraws (to-do 397)",
          'id="inactivewarn"' in page_game({}) and "getElementById('inactivewarn')" in inspect.getsource(W))


def _build75g(W):
    """build 75g (Richard 15 Nov 2026): every airport on the Map keeps its code; Reshuffle beside Start new game"""
    import re as _re
    from airlinesim.views.map import page_map, place_labels
    from airlinesim.views.game import page_game
    pl = place_labels([("YOW", 100, 100, 4), ("YMQ", 104, 100, 4), ("NYC", 102, 102, 4)], 9, 400, 300)
    boxes = []
    for txt, x, y, a in pl:
        w = 0.72 * 9 * 3 + 2
        x0 = x if a == "start" else (x - w if a == "end" else x - w / 2)
        boxes.append((x0, y - 7.2, x0 + w, y + 1.8))
    clash = any(b[0] < c[2] and c[0] < b[2] and b[1] < c[3] and c[1] < b[3] for i, b in enumerate(boxes) for c in boxes[i + 1:])
    check("75g: map labels of airports close together go to different sides and do not overlap (%s)" % pl, not clash and len(pl) == 3)
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    _web.UI["player"] = "P1"
    _web.UI["world"] = "world"
    res = W.do_action({"do": "new_game", "home": "NYC", "end": "1960"})
    ws0 = S.config.get("WorldSeed")
    hp = page_map({"region": "North America", "preview": "next"})
    svg = hp[hp.find('<svg id="routemap"'):hp.find("</svg>", hp.find('<svg id="routemap"'))]
    n_lbl, n_ap = len(_re.findall(r'<text class="lbl"', svg)), svg.count('stroke="var(--map-pt)"')
    check("75g: the Map's preview of a shuffled world labels every airport it shows, not only the biggest markets (%d of %d)" % (
        n_lbl, n_ap), n_ap > 25 and n_lbl == n_ap)
    hg = page_game({})
    r2 = W.do_action({"do": "new_game", "reshuffle": "1", "home": "NYC", "end": "1960"})
    check("75g: Reshuffle sits beside Start new game and deals the same kind of shuffle again with a new world seed (%s)" % r2,
          'id="reshufflebtn"' in hg and r2.startswith("Reshuffled") and S.config.get("WorldSeed") != ws0
          and S.config.get("WorldShuffle") == "world" and not S.clock.get("Started"))
    _web.UI["world"] = "off"
    r3 = W.do_action({"do": "new_game", "reshuffle": "1", "home": "NYC", "end": "1960"})
    check("75g: with the real world chosen, Reshuffle says to choose a shuffle first (%s)" % r3, r3.startswith("Rejected") and "World box" in r3)
    hoff = page_game({})
    _web.UI["world"] = "world"
    hon = page_game({})
    _web.UI["world"] = "off"
    m_on = _re.search(r'<p class="warnline" id="worldwarn"([^>]*)>', hon)
    m_off = _re.search(r'<p class="warnline" id="worldwarn"([^>]*)>', hoff)
    check("409: a shuffled World box (kept from the last game) is said beside Start new game, hidden for the real world",
          m_on and "display:none" not in m_on.group(1) and "shuffled worldwide</b>" in hon
          and m_off and "display:none" in m_off.group(1))
    _build75g_admin(W)
    _build75g_routes(W)
    _build75g_coverage_wait(W)


def _build75j_serve_losing(start):
    """build 75j (to-do 410, Richard 16 Nov 2026): while the airline lost money over its last three months, Serve makes no
    route estimated to lose, even with max_loss=any"""
    from airlinesim import policy as POL

    def month(k, dep, rev, cost):
        v = [0.0] * U.STAT_LENGTH
        v[0], v[7], v[10] = dep, rev, cost
        S.stats.setdefault(str(U.current_month_index() - k), {})["P1|*|*|*|*"] = v

    def losing():
        month(1, 30, 100000.0, 160000.0)
        month(2, 30, 120000.0, 110000.0)
        month(3, 30, 90000.0, 100000.0)
    start()
    losing()
    lost = POL.airline_lost("P1")
    month(3, 0, 0.0, 0.0)
    two = POL.airline_lost("P1")
    month(3, 30, 200000.0, 100000.0)
    gain = POL.airline_lost("P1")
    check("410: the airline counts as losing when its last three months, all with flights, add up to a loss "
          "(%s, %s, %s)" % (lost, two, gain), lost is not None and abs(lost - 60000.0) < 1e-6 and two is None and gain is None)
    for off in (False, True):
        start()
        POL.set_policy_text("P1", "Serve act cities=(LON) from=nearest%s\n" % (" stop_while_losing=off" if off else ""))
        losing()
        G.advance_days(1)
        G.advance_days(1)
        log = [e for e in POL.decision_log("P1") if e["Order"] == "Serve" and e["Subject"] == "LON"]
        ordered = bool(A.orders_of("P1") or A.queued_actions("P1", "BuyAircraft"))
        if not off:
            check("410: with max_loss=any, an airline that lost money over its last three months orders no aircraft for a "
                  "city whose route is estimated to lose, and says why (%s)" % (log[-1]["Reason"][-140:] if log else "no log"),
                  not ordered and log and "over its last three months Serve makes no route that loses money" in log[-1]["Reason"])
        else:
            check("410: ... and with stop_while_losing=off it orders one as before", ordered)


def _build75g_coverage_wait(W):
    """build 75g (Richard 16 Nov 2026): with rank=coverage waiting for aircraft to serve held airports, the month's message
    says Expand by range waits, not that it found no airport to buy, and the clock does not stop for it"""
    from airlinesim import policyrights as PRR, policy as POL
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    POL.start_with_preset("P1", "Coverage")
    for k, ap in enumerate(("BOS", "WAS", "PHL")):
        S.rights["T75gw%d" % k] = {"Id": "T75gw%d" % k, "Player": "P1", "Airport": ap, "Price": 0.0, "Purchased": [1946, 1, 1],
                                   "Effective": [1946, 1, 1]}
    n = len(S.messages)
    asks = S.players["P1"].get("PolicyAsk", 0)
    PRR.draft_turn("P1")
    txt = " ".join(m["Text"] for m in S.messages[n:] if m["Player"] == "P1")
    check("75g: Coverage waiting for aircraft at held airports says so (%s)" % txt[:160],
          "is waiting, not out of airports" in txt and "BOS" in txt and "found an airport" not in txt
          and S.players["P1"].get("PolicyAsk", 0) == asks)


def _build75g_routes(W):
    """build 75g (Richard 15 Nov 2026): routes made by hand named by their stops, no new-route row for a pair flown,
    the Route outlook's Aircraft to add, and long lists opening on the page with their scroll bar"""
    from airlinesim.views.routes import page_routes
    from airlinesim import reports as RPT
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Computer"}])
    _web.UI["player"] = "P1"
    for k, ap in enumerate(("BOS", "WAS")):
        S.rights["T75g%d" % k] = {"Id": "T75g%d" % k, "Player": "P1", "Airport": ap, "Price": 0.0, "Purchased": [1946, 1, 1],
                                  "Effective": [1946, 1, 1]}
    r1 = A.create_route("P1", ["BOS", "NYC"], "Periodic")
    A.process_queue()
    names = sorted(r["Name"] for r in A.routes_of("P1"))
    r2 = A.create_route("P1", ["NYC", "BOS"], "Periodic")
    A.process_queue()
    names2 = sorted(r["Name"] for r in A.routes_of("P1"))
    check("75g: a route made by hand without a name is named by its stops (BOS-NYC, then NYC-BOS), and the "
          "answer notes the route with the same airports (%s)" % r2,
          names == ["BOS-NYC"] and names2 == ["BOS-NYC", "NYC-BOS"] and "already flies these airports" in r2 and "already" not in r1)
    rows = [{"Pair": "NYC-BOS", "A": "BOS", "B": "NYC", "Queued": None}, {"Pair": "BOS-WAS", "A": "BOS", "B": "WAS", "Queued": "R9"}]
    kept, gone = RPT.drop_flown_rows("P1", rows)
    rb = W.do_action({"do": "create_best_route", "a": "NYC", "b": "BOS", "type": "DC-3", "n": "1"})
    rw = W.do_action({"do": "create_best_route", "a": "WAS", "b": "BOS", "type": "DC-3", "n": "1"})
    rw2 = W.do_action({"do": "create_best_route", "a": "BOS", "b": "WAS", "type": "DC-3", "n": "1"})
    check("75g: a pair flown now is left off the new-route list (a study bought earlier too), and Create makes no second "
          "route for it; a created route is named WAS-BOS (%s; %s; %s)" % (rb, rw, rw2),
          [x["Pair"] for x in kept] == ["BOS-WAS"] and kept[0]["Queued"] is None and gone and gone[0][0] == "NYC-BOS"
          and rb.startswith("Rejected") and "already" in rb and rw.startswith("Queued") and rw2.startswith("Rejected")
          and any(x["Args"]["Name"] == "WAS-BOS" for x in S.queue if x["Action"] == "CreateRoute"))
    A.process_queue()
    h = page_routes({})
    check("75g: the Route outlook has Aircraft to add (minus: too many), a plain number the table sorts by",
          "<th title=\"the most profitable number" in h and "Aircraft to add (minus: too many)" in h)
    from airlinesim.views.windows import page_route_details
    rid = min(r["Id"] for r in A.routes_of("P1"))
    hc = page_routes({"route": rid})
    head = hc[hc.find('id="route-card"'):hc.find("</h3>", hc.find('id="route-card"'))]
    hw = page_route_details({"route": rid})
    check("75g: the route card's top row and the route's window name its cities: Route %s BOS-NYC (Boston-New York) (%s)" % (rid, head[-80:]),
          "BOS-NYC (%s-%s)" % (D.airport("BOS")["Name"], D.airport("NYC")["Name"]) in head and "BOS-NYC (" in hw)
    check("75g: a list of more than 12 entries opens on the page as a list box with its scroll bar shown",
          "select.pickopen" in W.CSS and "classList.add('pickopen')" in W.JS and "LONG = 12" in W.JS)


def _build75g_admin(W):
    """build 75g (Richard 15 Nov 2026): the Game Admin in the Classic game, with the log and every airline's actions taken"""
    from airlinesim import ways as WY
    from airlinesim.views.log import page_log
    from airlinesim.views.messages import page_messages
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Bob", "Type": "Human"},
                                         {"Name": "Two", "Type": "Computer"}])
    keep_way = W.UI.get("way")
    try:
        W.UI["player"] = "P1"
        W.UI["admin"] = False
        W.UI["way"] = "classic"
        WY.set_way("classic")
        W.perform({"do": "buy_aircraft", "type": "DC-3", "f": "0", "e": "100", "c": "0"})
        U.log_message("P2", "Bob own news")
        nav = W.layout("game", "Game", "")
        check("75g: in Classic a player sees no Log page, and Game Admin is in the Utilities menu and under Acting as",
              not WY.page_shown("log") and 'href="/log"' not in nav and "Game Admin</button>" in nav and 'value="ADMIN"' in nav)
        r = W.do_action({"do": "act_as", "p": "ADMIN"})
        nav = W.layout("game", "Game", "")
        h = page_log({})
        vis = h[h.find('id="actions"'):h.find('id="file"')]
        check("75g: in Classic the Game Admin opens the Log page, with every airline's actions taken (Me's purchase by hand) (%s)" % r,
              W.admin_q() and WY.page_shown("log") and 'href="/log"' in nav and "Actions taken" in h and "buy aircraft" in vis
              and "By hand" in vis and "the Policy page" not in WY.refusal("admin_view"))
        h2 = page_log({"kind": "PANEL", "lines": "500", "find": "buy_aircraft"})
        body = h2[h2.find("<pre"):]
        check("75g: the log file's lines can be narrowed to one kind and some words, and more lines shown",
              "buy_aircraft" in body and " | GAME | " not in body and 'value="500" selected' in h2)
        hm = page_messages({})
        hb = page_messages({"airline": "P1"})
        check("75g: the Game Admin's Messages page has every airline's messages, a human rival's too, or one airline's",
              "Bob own news" in hm and "Bob own news" not in hb and 'name="airline"' in hm)
        W.do_action({"do": "act_as", "p": "P1"})
        check("75g: back to playing, the Log page is hidden again in Classic", not W.admin_q() and not WY.page_shown("log"))
    finally:
        W.UI["admin"] = False
        W.UI["way"] = keep_way
        WY.set_way(keep_way)


def _build74zb(W):
    """build 74zb (Richard 14 Nov 2026): notes that repeated in a table's cells are numbered, once, in a notes box"""
    import re as _re
    from airlinesim.views.routes import page_routes
    from airlinesim.views.fleet import page_fleet
    from airlinesim import reports as RPT
    h = page_routes({})
    i_box, i_yours, i_out = h.find('class="notesbox"'), h.find("<h2>Your routes</h2>"), h.find('id="outlook"')
    vis = _re.sub(r"<[^>]+>", " ", h)
    refs = sorted(set(int(n) for n in _re.findall(r"\(see note (\d+)\)", h)))
    listed = _re.findall(r"<p><b>(\d+)\.</b>", h[i_box:i_out])
    check("74zb: the Route outlook's notes are numbered once in a box beside Your routes, just above the outlook; cells say "
          "(see note N) and every N is listed (%s; listed %s)" % (refs, listed),
          i_yours < i_box < i_out and 'class="notesbeside"' in h and refs and [str(n) for n in refs] == listed
          and vis.count("so it has no fares to optimize") == 1 and "you have no None" not in vis)
    rep = _cell_repeats(h)
    check("74zb: no sentence of 45 characters or more repeats in the Routes page's table cells (%s)" % rep[:3], not rep)
    for _ in range(3):
        A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC")
    h = page_fleet({})
    rep = _cell_repeats(h)
    idle = h.count("&#9888; Idle.")
    refs = sorted(set(_re.findall(r"\(see note (\d+)\)", h)))
    i_box = h.find("Notes on the Note column")
    check("74zb: the Fleet page's idle notes (%d) repeat no sentence of 45 characters or more; shared advice, when any, "
          "is in a numbered box above the table (%s; notes %s)" % (idle, rep[:3], refs), idle >= 3 and not rep and (
              (not refs and i_box < 0) or (h.find("<h2>Your aircraft</h2>") < i_box < h.find("<th", h.find("<h2>Your aircraft</h2>")) and
                                           refs == sorted(_re.findall(r"<p><b>(\d+)\.</b>", h[i_box:])))))
    keep = RPT.idle_route_suggestion
    try:
        RPT.idle_route_suggestion = lambda p, typ, top=8, planned=None, aircraft=None: {
            "Kind": "new", "Route": None, "Pair": "BOS-WAS", "Profit": -500.0, "Ownership": 1000.0, "Tried": 5}
        h = page_fleet({})
    finally:
        RPT.idle_route_suggestion = keep
    top = h[h.find('<div class="hline htop">'):]
    top = top[:top.find('<div class="hline')+1 + top[1:].find('<div class="hline')]
    check("74zb: Cash available is on the top bar's first line, right of Acting as (Richard)",
          "Acting as" in top and "Cash available" in top and top.find("Acting as") < top.find("Cash available"))
    vis = _re.sub(r"<[^>]+>", " ", h)
    check("74zb: idle aircraft that would each lose less flying than standing idle share one note, said once (%d idle)" % idle,
          vis.count("still beats leaving it on the ground") == 1 and vis.count("then put the aircraft on it here") == 1
          and "(see note 2)" in h and not _cell_repeats(h))


def _build74y(W):
    """build 74y: Richard 14 Nov 2026: no page jumps after a selection (every form keeps the place), the Fleet page's Route
    column narrow and its Note column wide; the market (to-do 383) is checked in _todo257"""
    from airlinesim.views.fleet import page_fleet
    G.new_game(seed=12345)
    keep = W.UI.get("player")
    try:
        W.UI["player"] = "P1"
        h = page_fleet({})
        js = h[h.find("var boxList"):h.find("if (/[?&]saved=1/")]
        check("74y: every form on every page keeps the page's place: the window's scroll, each table box's scroll and the "
              "focused box, not only the clock and Map buttons",
              "var placeOf" in h and "dv === 'advance'" not in h and "keepPlace(f)" in js and "preventScroll" in js
              and ".tw.scr" in js and "kept.h" in js and "data-jump" in js)
        check("74y: the same page script is on every page (Game, Routes, Airports, Policy)",
              all("var placeOf" in W.layout(pg, pg.title(), "") for pg in ("game", "routes", "airports", "policy", "reports")))
        check("74y: the Fleet table's Route cell is capped and its Note cell takes the rest",
              'class="rtcell"' in h and 'class="notecell"' in h and ".rtcell { max-width:17em; }" in W.CSS
              and ".notecell { min-width:16em;" in W.CSS)
    finally:
        W.UI["player"] = keep


def _build74w(W):
    """build 74w: Richard 14 Nov 2026, the Game page's Players explanation to the right of the table"""
    from airlinesim.views.game import page_game
    G.new_game(home_base="NYC")
    W.UI["player"] = "P1"
    h = page_game({})
    i, t, e = h.find('class="playersbox"'), h.find("<table", h.find('class="playersbox"')), h.find("Change a name, type or months")
    check("74w: the Players explanation stands beside the table, after it in the same box", 0 <= i < t < e)
    check("74w: the explanation no longer reads 'a change a change'", "a change a change" not in h and "a change a type" not in h)


def _build74v(W):
    """build 74v: from the naive bots' multiplayer test of build 74u (14 Nov 2026)"""
    from airlinesim import fleet as FL
    G.new_game(home_base="NYC", players=[{"Name": "Ann", "Type": "Human"}, {"Name": "Bob", "Type": "Human"}])
    keep = W.UI.get("player"), copy.deepcopy(W.UI.get("pages"))
    try:
        W.UI["player"] = "P1"
        W.remembered_query("tryroute", "from=NYC&to=CHI")
        W.UI["player"] = "P2"
        other = W.remembered_query("tryroute", "")
        W.UI["player"] = "P1"
        own = W.remembered_query("tryroute", "")
        check("379: with two humans each airline's pages keep its own last search (P2 sees %r, P1 %r)" % (other, own),
              other == "" and "to=CHI" in own)
    finally:
        W.UI["player"], W.UI["pages"] = keep
    # 380: a same-day factory tie goes to the order queued first, not to Player 1
    typ = "DC-3"
    cap = D.monthly_production(typ)
    k = U.current_month_index() + 3
    S.orders.clear()
    for i in range(cap):
        S.orders["OX%d" % i] = {"Id": "OX%d" % i, "Player": "P1", "Type": typ, "Split": [10, 80, 10], "Price": 0.0,
                                "Ordered": list(U.current_date()), "Delivery": k, "Seq": 100 + i}
    S.orders["OY"] = {"Id": "OY", "Player": "P2", "Type": typ, "Split": [10, 80, 10], "Price": 0.0,
                      "Ordered": list(U.current_date()), "Delivery": k, "Seq": 5}
    FL.fit_deliveries()
    moved = sorted(o["Player"] for o in S.orders.values() if o["Delivery"] != k)
    check("380: a same-day factory tie goes to the order queued first (moved: %s)" % moved,
          S.orders["OY"]["Delivery"] == k and moved == ["P1"])
    A.buy_aircraft("P2", typ)
    G.advance_days(1)
    check("380: an order placed through the queue keeps its queue number",
          any(o["Player"] == "P2" and isinstance(o.get("Seq"), int) for o in S.orders.values()))


def _build74t(W):
    """build 74t: from the naive-bot tests of build 74s (14 Nov 2026)"""
    from airlinesim.views.game import page_game
    from airlinesim import fleet as FL, policyrights as POLR, reports as RP
    G.new_game(home_base="NYC", players=[{"Name": "Tester", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"},
                                         {"Name": "Sleepy", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    h = page_game({})
    check("375: before day one the Game page says its table is the game set up now, not the Start form's choices",
          "This game (set up now, not started)" in h and "apply only when you press its Start" in h)
    check("376: the Game page warns that an airline in the Players table is Inactive", "Sleepy and Computer 3 are Inactive in the Players table above" in h)
    # 376: a computer's first airport is one its own aircraft can reach
    rng = max([D.aircraft_type(a["Type"])["Range"] for a in A.aircraft_of("P2")] + [0])
    first = POLR.expand_pick("P2")
    check("74u: in the game's first month a computer's first airport is not limited to its own aircraft's range (%s)" % (first and first[0]),
          first is not None and U.distance(first[0], U.home_base("P2")) > rng)
    sd = S.config["StartDate"]
    S.config["StartDate"] = [sd[0] - 1, sd[1], sd[2]]      # as if the computer were made active a year into the game
    try:
        pick = POLR.expand_pick("P2")
    finally:
        S.config["StartDate"] = sd
    check("376: a computer made active later picks a first airport within its own aircraft's range of its home (%s)" % (pick and pick[0]),
          pick is None or U.distance(pick[0], U.home_base("P2")) <= rng)
    # 377: an order's route on delivery gets a rival
    S.rights["TCHI"] = {"Id": "TCHI", "Player": "P1", "Airport": "CHI", "Price": 0.0, "Purchased": [1946, 1, 1], "Effective": [1946, 1, 1]}
    G.create_route("P1", ["NYC", "CHI"], "Periodic", "Lake")
    A.buy_aircraft("P1", "DC-4")
    G.advance_days(1)
    oid = [o["Id"] for o in A.orders_of("P1")][0]
    A.set_order_route("P1", oid, "R0001")
    A.note_order_rivals("P1")
    S.routes["R0901"] = dict(S.routes["R0001"], Id="R0901", Owner="P2", Name="Copy")
    A.create_aircraft("P2", "DC-3", [10, 80, 10], G.game_date(), "NYC")
    S.aircraft[list(S.aircraft)[-1]]["Route"] = "R0901"
    n0 = len(S.messages)
    A.note_order_rivals("P1")
    check("377: when a rival begins flying a pair of an order's route on delivery, the day's messages say so",
          any("Comp began flying CHI-NYC" in m["Text"] and oid in m["Text"] for m in S.messages[n0:]))
    from airlinesim.views.fleet import page_fleet
    check("377: and the On order row keeps the note", "Comp began flying CHI-NYC" in page_fleet({}))
    # 378: near the end, only types that arrive in time; no idle-cash line once no order could pay
    S.config["EndDate"] = [1946, 6, 30]
    t_in = RP.types_in_time("P1")
    check("378: the route study ranks only types an order today would bring in time (%s)" % t_in,
          "DC-6" not in t_in and all(A.estimated_delivery_month(t) <= U.month_index([1946, 6, 30]) or
                                    t in {a["Type"] for a in A.aircraft_of("P1")} for t in t_in))
    S.config["EndDate"] = [1946, 2, 28]
    S.players["P1"]["IdleCashMonths"] = 5
    S.orders.clear()
    check("378: no idle-cash note when no aircraft ordered now would arrive with 3 months left",
          not FL.time_to_use_order_q() and FL.idle_cash_months("P1") == 0)


def _todo368(W):
    """to-do 368 (naive bot D2, 14 Nov 2026): Start new game pressed again before day one deals the same shuffled world"""
    from airlinesim import ways as WY
    was_way, was_world = WY.way(), W.UI.get("world")
    keep = {k: W.UI.get(k) for k in ("next_world_seed", "unstarted_world_seed", "way_seed")}
    WY.set_way("classic")
    W.UI["world"] = "world"
    W.UI.pop("way_seed", None)
    W.UI.pop("next_world_seed", None)
    try:
        W.do_action({"do": "new_game", "home": "NYC", "end": "1950", "question_action": "clear"})
        w1 = S.config.get("WorldSeed")
        shown = W.next_world_seed()
        W.do_action({"do": "new_game", "home": "CHI", "end": "1950", "question_action": "clear"})
        w2 = S.config.get("WorldSeed")
        SIM.mark_started()
        W.do_action({"do": "new_game", "home": "CHI", "end": "1950", "question_action": "clear"})
        w3 = S.config.get("WorldSeed")
    finally:
        WY.set_way(was_way)
        W.UI["world"] = was_world
        for k, v in keep.items():
            if v is None:
                W.UI.pop(k, None)
            else:
                W.UI[k] = v
    check("368: before day one the Home base list shows the game's own world and Start again deals it (%s, %s, %s)" % (w1, shown, w2),
          w1 == shown == w2)
    check("368: once the game has begun, Start new game deals a new world (%s)" % w3, w3 != w1)


def _round118(W):
    """goal tests round 118 (build 74m): with Route advice off, Expand by range values its shortlisted pairs with the game's
    estimate. Valued by the rule of thumb alone, Asia and Pacific bought no airport in five years of a Regional game"""
    from airlinesim import simulation as G, policy as POL
    cfg = D.default_config()
    cfg["AI"]["SelectionDelaySeconds"] = 0
    cfg["RouteAdvice"]["On"] = False
    cfg["Demand"]["BorderFactors"] = False    # build 76 (to-do 446): the round's demand, before the border factors
    cfg["Demand"]["IncomeThreshold"] = False  # to-do 467: and before the income threshold
    pl = [{"Name": "Me", "Type": "Human"}] + [{"Name": "C%d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    for r, t in zip(pl, ("North America", "Latin America", "Europe, Africa and Middle East", "Asia and Pacific")):
        r["Territory"] = t
    G.new_game(config=cfg, players=pl, seed=17763, game_type="Regional")
    for _ in range(5):
        G.advance_to_next_month()
    held = sorted(r["Airport"] for r in S.rights.values() if r["Player"] == "P4")
    chains = {"DRW", "SIN", "POM", "MNL"}
    check("goal-test round 118: with Route advice off, Asia and Pacific buys an airport beyond its gateway chains by June 1946 (%s)" % held,
          any(c not in chains for c in held))


def _todo351(W):
    """to-do 351 (Richard 13 Nov 2026): each computer of a new game gets its own few settings of the preset, from the
    game's seed and its number; off (as in the tests' baselines), every computer plays the preset as is"""
    from airlinesim import simulation as G, policy as POL
    pl = [{"Name": "Me", "Type": "Human"}] + [{"Name": "C%d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    cfg = D.default_config()
    cfg["ComputerVariety"] = {"On": True, "Spread": 0.25}
    G.new_game(config=cfg, players=pl, seed=4242)
    vs = [S.players[p].get("Variety") or {} for p in ("P2", "P3", "P4")]
    pols = [S.players[p]["Policy"]["Orders"] for p in ("P2", "P3", "P4")]
    ok_range = all(37 <= o["Mix"]["Settings"]["Short"] <= 63 and o["Mix"]["Settings"]["Short"] + o["Mix"]["Settings"]["Long"] == 100
                   and 18 <= o["Choose"]["Settings"]["PaybackMonths"] <= 30 and 18000 <= o["Reserve"]["Settings"]["Amount"] <= 32000
                   and 0.15 <= o["RouteIdle"]["Settings"]["FerryMargin"] <= 0.25 for o in pols)
    check("351: with ComputerVariety on, the three computers' settings differ from each other and stay within 25%% of the "
          "preset's (%s)" % vs, len(set(tuple(sorted(v.items())) for v in vs)) == 3 and ok_range and all(len(v) == 5 for v in vs))
    G.new_game(config=cfg, players=pl, seed=4242)
    again = [S.players[p].get("Variety") for p in ("P2", "P3", "P4")]
    check("351: the same seed gives the same settings", again == vs)
    human = S.players["P1"].get("Variety")
    cfg["ComputerVariety"]["On"] = False
    G.new_game(config=cfg, players=pl, seed=4242)
    plain = POL._complete(POL.preset_policy(POL.COMPUTER_PRESET))["Orders"]
    check("351: off, every computer plays the preset as is, and a human airline is never varied",
          human is None and all(S.players[p]["Policy"]["Orders"]["Mix"] == plain["Mix"] and
                                S.players[p]["Policy"]["Orders"]["Reserve"] == plain["Reserve"] and not S.players[p].get("Variety")
                                for p in ("P2", "P3", "P4")))


def _todo333(W):
    """build 74k: to-do 333 (Richard 13 Nov 2026): an idle aircraft is advised only a route it can reach from where it is"""
    from airlinesim import reports as RPT
    from airlinesim.pages.fleet import idle_advice
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    for c in ("LON", "PAR"):
        A.grant_rights("P1", c, 0, U.current_date(), U.current_date())
    rid = A.queue_create_route("P1", ["LON", "PAR"], "Periodic", "")[0]
    A.process_queue()
    ac = A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC")
    aid = ac["Id"] if isinstance(ac, dict) else ac
    b = idle_advice("P1").get(aid)
    free = RPT.idle_route_suggestion("P1", "DC-3")
    check("333: an idle DC-3 at New York is not advised London-Paris, which it cannot reach (advised %s %s; any DC-3: %s %s)"
          % (b and b["Kind"], b and (b["Route"] or b["Pair"]), free["Kind"], free["Route"] or free["Pair"]),
          b is not None and b["Route"] != rid and (b["Pair"] or "") not in ("LON-PAR", "PAR-LON")
          and (free["Route"] == rid or free["Pair"] in ("LON-PAR", "PAR-LON") or free["Kind"] is None))


def page_game_html():
    from airlinesim.views.game import page_game
    return page_game({})


def _build74h_more(W):
    """build 74h: to-dos 316, 317, 318, 322 and 323 (Richard 13 Nov 2026)"""
    from airlinesim import reports as RPT, data as _D, simulation as _SIM, ways as _WY
    from airlinesim.pages.routes import data_routes
    from airlinesim.views.game import page_game
    from airlinesim.views.reports import page_reports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    A.grant_rights("P1", "BOS", 0, U.current_date(), U.current_date())
    keep = RPT.RG.slots
    try:
        RPT.RG.slots = lambda c: 0 if c == "PHL" else keep(c)
        t316 = RPT.try_route("P1", "NYC-PHL")
    finally:
        RPT.RG.slots = keep
    check("316: Try a route says when an airport of the route has no landing-right slot left",
          any("cannot get landing rights at" in n and "PHL" in n for n in t316["Notes"]))
    fx = W.new_game_config().get("WorldFixed", [])
    pv = _D.preview_markets("world", 777, 1946, fx)
    _SIM.new_game(seed=5, world="world", world_seed=777)
    same = all(abs(_D.market_size(c, 1946.0) - pv[c]) <= 1e-6 * max(1.0, pv[c]) for c in _D.airport_codes())
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    W.UI["player"] = "P1"
    h = page_game({})
    check("317: the Home base list shows each airport's market in the world the World box gives, as the game deals it",
          same and "Market beside each airport" in h and 'data-world="' in h)
    # to-do 341 (naive-bot tests): reading the seeds for a game does not use up the world seed of the markets shown; only a
    # started game (not one set up again, nor a refused start) gives it up
    import inspect as _insp
    keepui = {k: W.UI.get(k) for k in ("next_world_seed", "world_seed_mode", "replay_seeds")}
    W.UI.update({"next_world_seed": 424242, "world_seed_mode": "random"})
    W.UI.pop("replay_seeds", None)
    ts341 = W.test_seed()[0]
    s1, s2 = W.new_game_seeds(), W.new_game_seeds()
    src = _insp.getsource(W.do_action) + _insp.getsource(W.setup_again)
    check("341: the world seed whose markets the Game page shows is kept until a game starts with Start new game (%s %s)" % (s1, s2),
          (ts341 or (s1[1] == s2[1] == 424242 and W.UI.get("next_world_seed") == 424242))
          and 'if not f.get("setup_again"):' in src and '"setup_again": "1"' in src)
    for k, v in keepui.items():
        if v is None:
            W.UI.pop(k, None)
        else:
            W.UI[k] = v
    A.grant_rights("P1", "BOS", 0, U.current_date(), U.current_date())
    rid = A.queue_create_route("P1", ["NYC", "BOS"], "Periodic", "")[0]
    empty = A.queue_create_route("P1", ["BOS", "NYC"], "Periodic", "")
    A.process_queue()
    for _k in range(5):
        A.create_aircraft("P1", "DC-3", S.players["P1"]["DefaultSplit"], U.current_date(), "NYC")
    for a in A.aircraft_of("P1"):
        A.assign_route("P1", a["Id"], rid)
    A.process_queue()
    n_routes, n_ac = len(S.routes), len(S.aircraft)
    t318 = RPT.try_route("P1", "BOS-NYC")
    check("318: Try a route says what a new route would take from your own routes, and leaves the game as it was",
          t318["OwnRoutes"] and t318["OwnRoutes"][0]["Route"] == rid and t318["OwnRoutes"][0]["Profit"] < 0
          and any("would take about" in n for n in t318["Notes"]) and (len(S.routes), len(S.aircraft)) == (n_routes, n_ac))
    W.UI.pop("outlook_type", None)
    facts, _b = data_routes({})
    row = next((x for x in facts["outlook"]["rows"] if x["route"]["id"] == empty[0]), None) if isinstance(empty, list) else None
    check("322: a route with no aircraft is projected with the best of your own types by default",
          facts["outlook"]["type"] == "yours" and row is not None and (row.get("projected_with") or {}).get("id") == "DC-3")
    old = _WY.way()
    try:
        _WY.set_way("classic")
        hc = page_reports({"report": "Considered"})
    finally:
        _WY.set_way(old)
    check("323: Classic's Routes considered has no policy section and calls the estimate the computer airlines'",
          "What your policy weighed" not in hc and "the computer airlines use" in hc and "your policy" not in hc)


def build75i_checks():
    """build 75i flow (Richard's choices of 11-12 Nov 2026): in Flow mode a traveller whose flight is full tries the other flights of
    the same departure round, as the game's settlement does (demand.share_travellers), then under the weekly split the
    pair's other airlines"""
    print("Build 75i (flow)")
    from airlinesim.flow import mode as FM, network as NW, solve as SV
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=9, players=[{"Name": "A%d" % i, "Type": "Computer", "OptimizeEvery": 3} for i in range(1, 4)])
    for _ in range(8):
        G.advance_to_next_month()
    S.config["PassengersBy"] = "flow"
    check("75i: Flow mode's rule is second choices within the departure round", FM.spill_kind() == "rounds")
    from airlinesim import weekly as WK
    force0 = WK.FORCE
    WK.FORCE = True if hasattr(os, "fork") else None
    split_here = WK.on_q()
    S.config["FlowDecisions"] = "split"     # build 75z: one process is the default by the week too; these checks are the split's
    check("75i: under the weekly split Flow mode decides as the split, with the fitted round factor %g (one process: 1)" %
          FM.ROUND_FACTOR, FM.decisions_kind() == "split" and FM.split_decisions_q() == split_here and
          FM.round_factor() == (FM.ROUND_FACTOR if split_here else 1.0))
    S.config["FlowDecisions"] = "one"
    one_ok = (not FM.split_decisions_q()) and FM.round_factor() == 1.0
    S.config["FlowDecisions"] = "split"
    check("75i: decisions in one process use no round factor", one_ok)
    routes0 = set(S.routes)
    S.config["Debug"] = True
    DBG.save_dir["dir"] = DEBUG_DIR
    DBG.pending["text"] = None
    G.advance_to_next_month()
    check("75i: a month in Flow mode passes the Debug checks", DBG.pending["text"] is None)
    S.config["Debug"] = False
    if split_here:
        new = [r for r in S.routes if r not in routes0]
        check("75i: the orders ran in each airline's own process (%d new routes carry the airline's letter) and the turned-away "
              "travellers are kept for next week's hand-over" % len(new),
              all(r[-1:].isalpha() for r in new) and "Lost" in S.economy.get("Weekly", {}))
    S.config.pop("FlowDecisions", None)
    WK.FORCE = force0
    net, sol = FM.LAST["nets"][1], FM.LAST["sols"][1]
    got = [0.0] * len(net.P)
    for row in net.cells:
        for i, d, w, sp in row:
            got[i] += d
    check("75i: each airline itinerary's first choices are the sum of its departure rounds' (Other Airlines take theirs first)",
          all(abs(g - d) <= 1e-9 * max(1.0, d) for g, d, P in zip(got, net.D0, net.P) if P["Kind"] != "OA"))
    check("75i: no round hands on more second choices than it turned away, and the period settled (%d sweeps)" % sol["Sweeps"],
          sum(sol["Dhat"]) <= sum(net.D0) * 1.0 + sum(d * (1 - f) for d, f in zip(net.D0, sol["Phi"])) + 1e-6 and sol["Sweeps"] < 1000)
    # a round of two offers on two legs; one leg has no seats: its travellers try the other
    tiny = NW.Net()
    tiny.P = [{"Kind": "", "Owner": "P1", "m": 0}, {"Kind": "", "Owner": "P1", "m": 0}]
    tiny.mk = [{"Key": ("AAA", "BBB"), "PrefE": 1.0, "OwnerW": {"P1": 1.0}}]
    tiny.C, tiny.K, tiny.nlegs = [1e-9, 100.0], [], 2
    tiny.D0, tiny.W, tiny.sp, tiny.m_of, tiny.pool = [50.0, 50.0], [1.0, 1.0], [1.0, 1.0], [0, 0], [-1, -1]
    tiny.F, tiny.L = [[(0, 1.0)], [(1, 1.0)]], [[], []]
    tiny.cells = [[(0, 50.0, 1.0, 1.0), (1, 50.0, 1.0, 1.0)]]
    r = SV.solve(tiny, tol=1e-6, spill="rounds")
    tiny.cells = [[(0, 50.0, 1.0, 1.0)], [(1, 50.0, 1.0, 1.0)]]
    r2 = SV.solve(tiny, tol=1e-6, spill="rounds")
    check("75i: travellers of a full flight fly on the other flight of their round (%.1f), not on one of another round (%.1f)" % (
        r["X"][1], r2["X"][1]), abs(r["X"][1] - 100.0) < 0.5 and abs(r2["X"][1] - 50.0) < 0.5)
    r3 = SV.solve(tiny, tol=1e-6, spill="rounds", round_factor=0.5)
    tiny.cells = [[(0, 50.0, 1.0, 1.0), (1, 50.0, 1.0, 1.0)]]
    r3 = SV.solve(tiny, tol=1e-6, spill="rounds", round_factor=0.5)
    check("75i: the round factor keeps that share of the second choices (%.1f with 0.5)" % r3["X"][1], abs(r3["X"][1] - 75.0) < 0.5)
    q = {"Kind": "", "First": {0: 1.0}, "Later": {}}
    check("75i: an offer with no seats in a class is not shown in that class (the travellers are not counted as turned away)",
          NW._seats_q(q, [[0.0, 10.0, 0.0]], {}, 1) and not NW._seats_q(q, [[0.0, 10.0, 0.0]], {}, 2))


def gas_stop_checks():
    """Richard 19 Nov 2026: Expand by range gas_stops=N buys the stop that lets the type that would serve a held airport
    outside the home region best reach it (Gander for a DC-4 from New York to London); the Coverage policy writes
    gas_stops=2"""
    print("Gas stops")
    from airlinesim import policy as POL, policyrights as POLR, rights as RT, ai as AI
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    # build 76 (to-do 446): the mechanism, with the transatlantic demand of builds before the border factors (with them a
    # 1946 airline holding London finds the Atlantic not worth a stop yet, as in history)
    S.config["Demand"]["BorderFactors"] = False
    e = POL.parse_policy("ExpandByRange act gas_stops=2")[0]["Orders"]["ExpandByRange"]["Settings"]
    check("gas stops: gas_stops=N (default 0: off) takes a whole number",
          e["GasStops"] == 2 and POL.parse_policy("ExpandByRange act")[0]["Orders"]["ExpandByRange"]["Settings"]["GasStops"] == 0
          and any("gas_stops" in x for x in POL.parse_policy("ExpandByRange act gas_stops=some")[1]))
    POL.set_policy_text("P1", POL.PRESETS["Coverage"])
    st = POL.settings("P1", "ExpandByRange")
    check("gas stops: the Coverage policy writes gas_stops=2", st["GasStops"] == 2)
    S.players["P1"]["Cash"] = 5e6
    d = U.current_date()
    RT.grant_rights("P1", "SFO", 3000, d, d)
    got = POLR._gas_stop("P1", st, A.held_airports("P1"))
    check("gas stops: none for an airport in the home region (%s)" % (got,), got is None)
    RT.grant_rights("P1", "LON", 8406, d, d)
    got = POLR._gas_stop("P1", st, A.held_airports("P1"))
    check("gas stops: London held, DC-3s owned, a DC-4 affordable: the stop is Gander or another on the way, for a DC-4 (%s)"
          % (got,), got is not None and got[0] in ("YQX", "GOH", "REK", "SNN", "PDL", "BDA") and "DC-4" in got[1]
          and "LON" in got[1])
    pick = POLR.expand_pick("P1")[0]
    keep = POLR.COVERAGE_LOSS_MONTHS
    try:
        POLR.COVERAGE_LOSS_MONTHS = 0     # no airport within reach pays back its rights in time
        pick2 = POLR.expand_pick("P1")[0]
    finally:
        POLR.COVERAGE_LOSS_MONTHS = keep
    check("gas stops: the stop waits while an airport within reach pays back its rights within 24 months (Richard: not before "
          "Los Angeles), and is bought when none does (%s, then %s)" % (pick, pick2), pick != got[0] and pick2 == got[0])
    seats = D.seats_from_split("DC-4", S.players["P1"]["DefaultSplit"])
    check("gas stops: the quick estimate values a line through stops (each leg within range) and refuses a leg too long",
          AI.ai_route_profit("NYC", "LON", "DC-4", seats, 0) == -1e12
          and AI.ai_route_profit("NYC", "LON", "DC-4", seats, 0, via=["YQX"]) > -1e12
          and AI.ai_route_profit("NYC", "BOS", "DC-4", seats, 0, via=()) == AI.ai_route_profit("NYC", "BOS", "DC-4", seats, 0))
    RT.grant_rights("P1", got[0], 1000, d, d)
    S.players["P1"]["PolicyGasStop"] = None
    got2 = POLR._gas_stop("P1", st, A.held_airports("P1"))
    check("gas stops: with that stop held, a DC-4 reaches London: no further stop for it (%s)" % (got2,),
          got2 is None or "DC-4" not in got2[1])


def todo435_checks():
    """to-do 435 (Richard 22 Nov 2026): Flow mode rebooks the travellers it turns away onto the free seats of the pair's
    nonstop flights of any airline, as day by day does (simulation.rebook_turned_away, Demand.SameDayRebooking)"""
    print("To-do 435")
    from airlinesim.flow import mode as FM

    class _Net(object):
        pass
    net = _Net()
    # one market NYC-BOS: airline A's nonstop is full (10 seats, 30 want it), B's has 90 seats free, Other Airlines too
    net.mk = [{"Key": ("NYC", "BOS"), "Pref": 100.0, "Sens": 0.3,
               "Offers": [(1, "P1", "", 60.0, 1.0, 1.0), (2, "P2", "", 60.0, 1.0, 1.0), (3, "OA", "OA", 50.0, 1.0, 50.0)]}]
    net.P = [{"m": 0, "qi": 0, "Kind": "", "First": [(0, 1.0)], "Later": []},
             {"m": 0, "qi": 1, "Kind": "", "First": [(1, 1.0)], "Later": []},
             {"m": 0, "qi": 2, "Kind": "OA", "First": [(2, 1.0)], "Later": []}]
    net.C, net.nlegs = [10.0, 100.0, 50.0], 2
    net.D0, net.W, net.m_of = [30.0, 10.0, 5.0], [1.0, 1.0, 1.0], [0, 0, 0]
    sol = {"X": [10.0, 10.0, 5.0], "Phi": [1 / 3.0, 1.0, 1.0], "Sold": [10.0, 10.0, 5.0], "Load": [10.0, 10.0, 5.0],
           "Turned": [20.0]}
    got = FM.rebook(net, sol)
    check("435: travellers the full flight turned away fly on the other airline's nonstop with seats (%.1f of 20 rebooked; "
          "%.1f on board it now), never on the full one or Other Airlines'" % (got, sol["X"][1]),
          0 < got <= 20.0 and abs(sol["X"][1] - 10.0 - got) < 1e-9 and sol["X"][0] == 10.0 and sol["X"][2] == 5.0
          and abs(sol["Turned"][0] - (20.0 - got)) < 1e-9 and sol["Load"][1] <= net.C[1] and sol["Rebooked"][1] == got)
    sol2 = {"X": [10.0, 98.0, 5.0], "Phi": [1 / 3.0, 1.0, 1.0], "Sold": [10.0, 98.0, 5.0], "Load": [10.0, 98.0, 5.0],
            "Turned": [20.0]}
    got2 = FM.rebook(net, sol2)
    check("435: ... no more than the seats left free (%.2f rebooked into 2 free seats)" % got2,
          abs(got2 - 2.0) < 1e-6 and sol2["Load"][1] <= net.C[1] + 1e-9)
    # two airlines on NYC-CHI: P1 cheap with one DC-3 (full), P2 60% dearer with twelve (room to spare)
    out = {}
    for on in (True, False):
        G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"}])
        FM.set_mode(mode="flow", period="month")
        S.config["Demand"]["SameDayRebooking"] = on
        for p in ("P1", "P2"):
            S.players[p]["Cash"] = 9e6
            for ap in ("NYC", "CHI"):
                S.rights["LRT%s%s" % (ap, p)] = {"Id": "LRT%s%s" % (ap, p), "Player": p, "Airport": ap, "Price": 1.0,
                                                 "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
            A.create_route(p, ["NYC", "CHI"])
        G.advance_days(1)
        for p, n in (("P1", 1), ("P2", 12)):
            rid = A.routes_of(p)[0]["Id"]
            for _ in range(n):
                A.assign_route(p, A.create_aircraft(p, "DC-3", [0, 28, 0], [1940, 1, 1], "NYC"), rid)
        r2 = A.routes_of("P2")[0]
        r2["Prices"] = [[x * 1.6 for x in leg] for leg in r2["Prices"]]
        for _ in range(3):
            G.advance_to_next_month()
        net, sol = FM.LAST_FULL["nets"][1], FM.LAST_FULL["sols"][1]
        out[on] = (sum(sol.get("Rebooked") or [0.0]), sum(sol["Turned"]), sol["Load"][2], sol["Load"][2] <= net.C[2] + 1e-6)
    check("435: in a Flow month the travellers the cheap full flight turns away fill the dearer airline's empty seats "
          "(%.0f rebooked, %.0f in its seats against %.0f without; %.0f turned away against %.0f), never past its seats" % (out[True][0], out[True][2], out[False][2], out[True][1], out[False][1]),
          out[True][0] > 0 and out[True][2] > out[False][2] and out[True][1] < out[False][1] and out[True][3] and out[False][3]
          and out[False][0] == 0)


def todo452_checks():
    """to-do 452 (choice D2): the flow solve by the optional C++ library gives the numbers of the Python code to the last
    digit, and without the library the game runs the Python code"""
    print("To-do 452")
    from airlinesim.flow import mode as FM, solve as SV, fastsolve as FS, network as NW
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Human"}])
    FM.set_mode(mode="flow", period="month")
    for p in ("P1", "P2"):
        S.players[p]["Cash"] = 9e6
        for ap in ("NYC", "CHI", "BOS"):
            S.rights["LRT%s%s" % (ap, p)] = {"Id": "LRT%s%s" % (ap, p), "Player": p, "Airport": ap, "Price": 1.0,
                                             "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        A.create_route(p, ["NYC", "CHI"])
        A.create_route(p, ["BOS", "NYC", "CHI"])
    G.advance_days(1)
    for p, n in (("P1", 2), ("P2", 5)):
        for r in A.routes_of(p):
            for _ in range(n):
                A.assign_route(p, A.create_aircraft(p, "DC-3", [4, 20, 4], [1940, 1, 1], "NYC"), r["Id"])
    for _ in range(2):
        G.advance_to_next_month()
    nets = FM.LAST_FULL["nets"]
    same, n = True, 0
    for net in nets:
        for kw in ({"spill": "rounds", "open_power": 1, "tol": 3e-4, "maxit": 1000}, {"spill": "all"}, {"spill": "none"},
                   {"spill": "rounds", "values": True}, {"spill": "others"}, {"spill": "rounds+others", "round_factor": 0.5}):
            a = SV.solve_py(net, **kw)
            b = SV.solve_py(net, start=a, **kw)
            if FS.ready():
                same = same and FS.solve(SV, net, **kw) == a and FS.solve(SV, net, start=a, **kw) == b
            n += 1
    if FS.ready():
        check("452: the C++ library of the flow solve gives the Python code's numbers to the last digit (%d solves of a "
              "played Flow month, every kind of second choice)" % (2 * n), same and n == 18)
    else:
        check("452: the C++ library of the flow solve is not in use (%s); the game runs its Python code" % FS.why(),
              FS.why() != "" and SV.solve(nets[1], spill="rounds") == SV.solve_py(nets[1], spill="rounds"))
    keep = os.environ.get("ASIM_NATIVE")
    os.environ["ASIM_NATIVE"] = "0"
    FS.reset()
    off = not FS.ready() and "ASIM_NATIVE" in FS.why()
    if keep is None:
        del os.environ["ASIM_NATIVE"]
    else:
        os.environ["ASIM_NATIVE"] = keep
    FS.reset()
    check("452: ASIM_NATIVE=0 keeps the Python code even when the library is there", off)
    # to-do 454: Other Airlines' cost per seat no longer depends on which city pair asks first within a band of 25 miles
    from airlinesim import otherair as OA
    y = U.current_year()

    def asked_first(first, then):
        OA._CACHE["cost"].clear()
        OA.seat_cost(first, y)
        return OA.seat_cost(then, y)
    check("454: the cost per seat of a 25-mile band is the same whichever distance asks first (712 then 705 miles, 705 "
          "then 712), and is the cost at the band's middle (700 miles)",
          asked_first(712.0, 705.0) == asked_first(705.0, 712.0) == asked_first(700.0, 700.0))
    check("454: the next band has its own cost (700 and 725 miles)", asked_first(700.0, 700.0) != asked_first(725.0, 725.0))
    OA._CACHE["cost"].clear()


def todo458_checks():
    """to-dos 458 and 459 (Richard 24 Nov 2026: vary costs by history from the start of the game, announced to the player;
    a way for the Game Admin to update them from online sources, with the links checked and changeable)"""
    print("To-dos 458 and 459")
    from airlinesim import datafeeds as DF
    from airlinesim import web as W
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}])
    fu = S.data["Fuel"]
    check("458: the fuel price table runs from 1946 to at least 2024, in cents per gallon (1974 about twice 1973, 1981 "
          "the peak of its decade, 1986 about half 1985)",
          min(fu) == 1946 and max(fu) >= 2024 and 1.6 < fu[1974] / fu[1973] < 2.0 and fu[1981] == max(fu[y] for y in range(1975, 1990))
          and 0.55 < fu[1986] / fu[1985] < 0.7)
    check("458: every type in the catalogue has its fuel burn per block hour and its fuel (avgas for pistons, jet for "
          "turbines)", all(t.get("FuelGPH", 0) > 0 and t.get("Fuel") in ("avgas", "jet") for t in D.catalogue().values())
          and D.catalogue()["DC-3"]["Fuel"] == "avgas" and D.catalogue()["B707"]["Fuel"] == "jet")
    x = D.catalogue()["B747"]
    keep = S.config["Economy"].get("FuelPrices")
    try:
        S.config["Economy"]["FuelPrices"] = "cpi"
        old = [D.hourly_cost_of(x, y) for y in (1973, 1975, 1981, 1987)]
        S.config["Economy"]["FuelPrices"] = "history"
        new = [D.hourly_cost_of(x, y) for y in (1973, 1975, 1981, 1987)]
    finally:
        S.config["Economy"]["FuelPrices"] = keep
    check("458: in its price year a type's hourly cost is the same under both rules ($%.0f)" % D.hourly_cost_of(x, 1970),
          abs(D.hourly_cost_of(x, 1970) - x["HourlyCost"] * (1 + U.cfg("Aircraft", "IndirectCostFactor"))) < 0.01)
    check("458: with fuel following history the 747's hour costs more than the price index alone in 1975 and 1981 and "
          "less in 1987 (%s against %s)" % ([round(v) for v in new], [round(v) for v in old]),
          new[1] > old[1] and new[2] > 1.2 * old[2] and new[3] < new[2])
    check("458: fuel's share of the 747's hourly cost is about a quarter in 1973 and about half in 1981 (%.0f%%, %.0f%%)" % (
          100 * D.fuel_share(x, 1973), 100 * D.fuel_share(x, 1981)),
          0.15 < D.fuel_share(x, 1973) < 0.35 and 0.4 < D.fuel_share(x, 1981) < 0.65)
    check("458: after the table fuel follows the consumer price index",
          abs(D.fuel_price(max(fu) + 3) / D.fuel_price(max(fu)) - D.cpi_value(max(fu) + 3) / D.cpi_value(max(fu))) < 1e-9)
    cfg = D.default_config()
    cfg["StartDate"] = [1974, 12, 1]
    G.new_game(config=cfg, home_base="NYC", players=[{"Name": "Me", "Type": "Human"}])
    n0 = len(S.messages)
    SIM.advance_days(31)
    told = [m["Text"] for m in S.messages[n0:] if "fuel now costs" in m["Text"]]
    check("458: every airline is told each new year what fuel costs and how much it changed (%s)" % (told[:1],),
          len(told) == 1 and "1975" in told[0] and "more than last year" in told[0])
    # 459: the EIA yearly page, read without the network
    page = ("<table><tr><th>Decade</th></tr><tr><td class='B4'>&nbsp;&nbsp;1970's</td>" + "<td class='B3'></td>" * 8 +
            "<td class='B3'>0.386</td><td class='B3'>0.660</td></tr><tr><td>&nbsp;&nbsp;1980's</td>" +
            "".join("<td>%.3f</td>" % (0.8 + i / 100) for i in range(10)) + "</tr></table>")
    tbl = DF.parse_eia_annual(page)
    check("459: an EIA yearly page is read decade by decade, empty cells left out (%d years)" % len(tbl),
          len(tbl) == 12 and tbl[1978] == 0.386 and tbl[1989] == 0.89)
    built = DF.build_fuel_table({1978: 0.386, 1979: 0.66}, {1946: 1.41, 1978: 9.0, 1979: 12.64}, {1979: 0.6, 1980: 0.8})
    check("459: the table joins the series: crude oil before, scaled to jet fuel at the first year; spot after, times "
          "1.03 (%s)" % built, built == {1946: 6.0, 1978: 38.6, 1979: 66.0, 1980: 82.4})
    keep_admin = W.UI.get("admin")
    try:
        W.UI["admin"] = False
        r = W.do_action({"do": "fuel_update"})
        page = W.page_settings({})
        check("459: the Settings page shows the fuel table and its sources; only the Game Admin updates them",
              r.startswith("Rejected: only the Game Admin") and "Historical data: fuel prices" in page
              and 'value="fuel_update"' not in page and "eia.gov" in page)
        W.UI["admin"] = True
        page = W.page_settings({})
        check("459: the Game Admin sees Check links, Update fuel prices and a box for each link",
              'value="fuel_check"' in page and 'value="fuel_update"' in page and page.count('name="url"') == 11)      # three for fuel, three for airline pay, five for interest rates (federation stage F1)
        r = W.do_action({"do": "fuel_link", "name": "crude", "url": "not a link"})
        check("459: a link that is not a web address is refused", r.startswith("Rejected:") and "web address" in r)
        keep_fetch, d = DF.fetch, DF._data_dir()
        p = _own_sources_copy()
        try:
            DF.fetch = lambda url, timeout=30: (None, "no network in the tests")
            r = W.do_action({"do": "fuel_update"})
            check("459: when a source cannot be read nothing is written, and the reason is given", r.startswith("Not updated:")
                  and "no network in the tests" in r and S.data["Fuel"] == fu)
            r = W.do_action({"do": "fuel_check"})
            check("459: Check links says which links work", r.startswith("Links checked:") and r.count("does not work") == 3)
        finally:
            DF.fetch = keep_fetch
            _drop_sources_copy(p)
    finally:
        W.UI["admin"] = keep_admin


def build101_checks():
    """build 101 (Richard 30 Nov 2026, goal-test rounds 244-247): route estimates on big networks. 496: a route that has
    flown keeps last month's connecting passengers' seats and revenue in its estimates; 499: estimates meet the other
    airlines' connecting tickets; 500: seat values from the airline's own legs (502, an experiment, went in build 102). Set up
    from a starting position (to-do 498)"""
    print("Build 101: route estimates on big networks (from a starting position)")
    from airlinesim import positions as POS, pricing as PR, saveload as SL
    players = [{"Name": "Hub", "Type": "Human", "OptimizeEvery": 1}, {"Name": "Rival", "Type": "Human", "OptimizeEvery": 1}]
    c = D.default_config()
    c["Aircraft"] = dict(c["Aircraft"], Offered=list(D.catalogue()))
    c["Players"] = players
    txt = ("date = 1990-01\nHub: home CHI; cash 20000000; route CHI-NYC with 2 B737-300; route CHI-PHL with 2 B737-300\n"
           "Hub: route CHI-DEN with 2 B737-300; route CHI-BOS with 2 B737-300\n"
           "Rival: home NYC; cash 20000000; route NYC-DEN with 2 B757\n")
    pl = POS.plan(POS.parse(txt), c, players, [None, None])
    G.new_game(players=players, position=dict(pl, Name="b101"), config=c, seed=101001)
    rid = {r["Name"]: r["Id"] for r in S.routes.values()}
    check("496: a route that has not flown yet has no connecting passengers kept", PR.network_load(rid["CHI-PHL"]) is None)
    G.advance_to_next_month()
    check("496: the game's first month is not used (every aircraft started at its route's first stop)",
          PR.network_load(rid["CHI-PHL"]) is None)
    G.advance_to_next_month()
    net = PR.network_load(rid["CHI-PHL"])
    conn = sum(net[0][L][1] for L in range(2)) if net else 0
    check("496: after its second month, CHI-PHL's legs carried connecting passengers, kept for its estimate with what they paid "
          "(%.0f economy)" % conn, net is not None and conn > 0 and all(net[1][L][c] >= 0 for L in range(2) for c in range(3)))
    on = PR.project_route(rid["CHI-PHL"])
    S.config["Connections"] = dict(S.config["Connections"], NetworkInEstimates=False)
    PR.invalidate_route_index()
    off = PR.project_route(rid["CHI-PHL"])
    S.config["Connections"] = dict(S.config["Connections"], NetworkInEstimates=True)
    PR.invalidate_route_index()
    check("496: with the connecting passengers kept, the estimate of CHI-PHL changes (revenue %.0f against %.0f without; "
          "switch Connections NetworkInEstimates)" % (on["Revenue"], off["Revenue"]), abs(on["Revenue"] - off["Revenue"]) > 1)
    rc = PR.rival_connections("NYC", "DEN", "P2")
    check("499: the Rival's New York-Denver estimate meets the Hub's connecting tickets through Chicago (%s)" % rc,
          any(x[0] == "P1" and sum(x[2]) > 0 and x[3] > 0 for x in rc) and PR.rival_connections("NYC", "DEN", "P1") == [])
    S.config["Connections"] = dict(S.config["Connections"], SeatValueRule="average")
    PR.clear_bid_prices()
    old = PR.pair_bid_price("P1", "PHL", "CHI")
    S.config["Connections"] = dict(S.config["Connections"], SeatValueRule="local")
    PR.clear_bid_prices()
    new = PR.pair_bid_price("P1", "PHL", "CHI")
    check("500: seat values from the airline's own legs (local) and by the old rule (average) are both worked out "
          "(PHL-CHI economy %.2f, before %.2f)" % (new[1], old[1]), len(new) == 3 and len(old) == 3 and min(new) >= 0)
    before = PR.project_route(rid["CHI-NYC"])["Profit"]
    SL.save_game("Test_b101")
    SL.load_game("Test_b101")
    PR.invalidate_route_index()
    after = PR.project_route(rid["CHI-NYC"])["Profit"]
    check("496: a saved and loaded game gives the same estimate (%.0f, %.0f)" % (before, after), abs(before - after) < 1e-6 * max(1.0, abs(before)))
    G.advance_days(20)
    check("build 101: ... and plays on", U.current_date()[2] == 21)


def build104_checks():
    """build 104 (Richard 4-5 Dec 2026, comments on the build 103 manual): 508 the Airports page's [?] buttons and choice
    boxes, 509 Routes before Fleet, 510 Classic without Auctions and used aircraft, 511 weaker demand for very short trips"""
    print("Build 104: the manual's comments")
    from airlinesim import web as W, ways as WY, demand as DM
    from airlinesim.views.airports import page_airports
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    W.UI["player"] = "P1"
    check("509: the page keys follow the order of play: 2 Airports, 3 Routes, 4 Fleet",
          W.PAGE_KEYS["airports"] == "2" and W.PAGE_KEYS["routes"] == "3" and W.PAGE_KEYS["fleet"] == "4"
          and [k for k, _ in W.PAGES].index("routes") < [k for k, _ in W.PAGES].index("fleet"))
    old = WY.chosen()
    try:
        WY.set_way("classic")
        nav = W.layout("game", "Game", "")
        check("510: Classic has no Auctions page, no Used aircraft from the bank, and no Sell a slot by auction",
              not WY.page_shown("auctions") and "/auctions" not in nav and "Used aircraft from the bank" not in W.page_fleet({})
              and WY.action_min("bid") == "enhanced" and WY.action_min("buy_used") == "enhanced" and WY.action_min("sell_slot") == "enhanced")
        WY.set_way("enhanced")
        check("510: the Enhanced Game keeps them", WY.page_shown("auctions") and WY.shown("fleet.used") and WY.shown("airports.sell_slot"))
    finally:
        WY.set_way(old)
    W.UI["airport_sorts"] = {}      # a sort chosen by an earlier group (to-do 530 keeps it) would change the default
    h = page_airports({})
    check("508: the Airports page's heading is Landing rights with a [?] button; its lines are in the button's box and its hover text",
          "Landing rights<button" in h and 'id="q_rights_help"' in h and "One airport per airline per month; delay if bought now: 1 month." in h
          and "Landing rights (one airport" not in h and 'title="One airport per airline per month' in h and ", now;" not in h)
    check("508: the airports for sale are sorted nearest first, their table behind Show table, and both choice boxes are there",
          '<option value="Distance" selected>' in h and 'data-k="airports_for_sale"' in h and "First choice" in h and "Second choice" in h)
    r1 = A.buy_landing_rights("P1", "PHL", second=True)
    r2 = A.buy_landing_rights("P1", "PHL")
    r3 = A.buy_landing_rights("P1", "BOS")
    h = page_airports({})
    check("508: a second choice may come first, the same airport is refused as first choice, and both boxes keep their airport "
          "with Cancel (%s; %s)" % (r1[:40], r2[:60]), r1.startswith("Queued as your second choice") and r2.startswith("Rejected")
          and r3.startswith("Queued") and h.count('</option></select> <button form="cxl_') == 2 and h.count(">Cancel</button>") >= 4)
    A.cancel_queued_action([q for q in A.queued_actions("P1", "BuyRights") if not q["Args"].get("Backup")][0]["Id"])
    check("508: cancelling the first choice empties its box and keeps the second",
          "BOS Boston</option></select>" not in page_airports({}) and A.second_pick("P1") == "PHL" and not A.bought_rights_this_month_q("P1"))
    ym = list(U.current_date())[:2]
    a = DM.compute_market("MIA", "PBI", ym)["A"][1]
    S.config["Demand"] = dict(S.config["Demand"], ShortHaulPower=1)
    b = DM.compute_market("MIA", "PBI", ym)["A"][1]
    del S.config["Demand"]["ShortHaulPower"]
    c = DM.compute_market("MIA", "PBI", ym)["A"][1]
    d = U.distance("MIA", "PBI")
    check("511: Miami-Palm Beach (%.0f miles) has (d/250)^2 of the 250-mile level in a new game, (d/250) in a game saved "
          "without ShortHaulPower (%.0f, %.0f)" % (d, a, b), D.default_config()["Demand"]["ShortHaulPower"] == 2
          and abs(a / b - d / 250.0) < 1e-9 and c == b)
    # build 104a, to-do 512 (Richard 5 Dec 2026): Classic has no auctions for the computers either
    import airlinesim.auctions as AU
    old = WY.chosen()
    try:
        WY.set_way("classic")
        cc = W.new_game_config()
        WY.set_way("enhanced")
        ce = W.new_game_config()
    finally:
        WY.set_way(old)
    check("512: a new Classic game has Auction On false, the Enhanced Game keeps auctions",
          cc["Auction"]["On"] is False and ce.get("Auction", {}).get("On", True) is True and D.default_config()["Auction"]["On"] is True)
    for on in (False, True):
        G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
        S.config["Auction"] = dict(S.config["Auction"], On=on)
        dt = list(U.current_date())
        A.grant_rights("P2", "ATL", 50000.0, dt, dt)
        A.grant_rights("P1", "DEN", 50000.0, dt, dt)
        n0 = len(AU.open_auctions())
        AU.declare_bankrupt("P2")
        AU.do_sell_slot("P1", "DEN")
        opened = len(AU.open_auctions()) - n0
        if not on:
            check("512: with auctions off a bankrupt computer's slots are free again at once, no auction opens, and no slot can "
                  "be sold (%d opened)" % opened, opened == 0 and not A.rights_held_q("P2", "ATL") and A.rights_held_q("P1", "DEN"))
        else:
            check("512: with auctions on (Enhanced, Analytical, old saves) its slot and a sold slot go to auction as before",
                  opened == 2 and not A.rights_held_q("P1", "DEN"))
    # build 104b, to-do 518 (Richard 7 Dec 2026): rivals see only what an airline actually flies
    from airlinesim import reports as RP
    from airlinesim.pages.airlines import data_airlines
    from airlinesim.pages.airports import holders_shown
    G.new_game(home_base="NYC", players=[{"Name": "Ann", "Type": "Human"}, {"Name": "Bob", "Type": "Human"},
                                         {"Name": "C", "Type": "Computer"}])
    dt = list(U.current_date())
    A.grant_rights("P2", "BOS", 50000.0, dt, dt)
    A.grant_rights("P2", "CHI", 50000.0, dt, dt)
    if not A.aircraft_of("P2"):
        A.grant_rights("P2", "PHL", 1.0, dt, dt)
    G.create_route("P2", ["NYC", "BOS"], "Periodic", "Shuttle")
    G.advance_days(1)
    rid = [r["Id"] for r in A.routes_of("P2")][0]
    ac = A.aircraft_of("P2")
    if ac:
        G.assign_route("P2", ac[0]["Id"], rid)
    G.buy_aircraft("P2", "DC-3")
    G.create_route("P2", ["NYC", "CHI"], "Periodic", "Later")
    G.advance_days(1)
    old = WY.chosen()
    try:
        WY.set_way("classic")
        W.UI["player"], W.UI["admin"] = "P1", False
        prof = RP.airline_profile("P2", rival=True)
        fa, _ = data_airlines({"p": "P2"})
        html = W.page_airlines({"p": "P2"}) if hasattr(W, "page_airlines") else ""
        rows = {r["Airline"]: r for r in RP.airline_report("LastMonth", viewer="P1")}
        nw = {r["Airline"]: r for r in RP.net_worth_report(viewer="P1")}
        flown = [r["Id"] for r in RP.flown_routes("P2")]
        check("518: Ann sees Bob's profile as what it flies: aircraft on routes, the routes flown and their airports; no "
              "orders, idle aircraft or unused rights (%s)" % prof, fa["rival"] and "On order" not in prof
              and "Airports not yet usable" not in prof and "CHI" not in str(prof) and "CHI" not in str(fa["routes"])
              and prof["Airports it flies to"] == ("BOS NYC" if flown else "none"))
        check("518: in All airlines Bob's cash, orders and waiting rights show -, its net worth shows; Ann's own row is whole",
              rows["Bob"]["Cash"] == "-" and rows["Bob"]["OnOrder"] == "-" and rows["Bob"]["Pending"] == "-"
              and isinstance(rows["Bob"]["Fleet"], int) and isinstance(rows["Ann"]["Cash"], float)
              and nw["Bob"]["Orders at refund value"] == "-" and isinstance(nw["Bob"]["NetWorth"], float))
        check("518: on the Airports page Bob's unused rights at Chicago show as another airline",
              [h["name"] for h in holders_shown("P1", "CHI")] == ["another airline"]
              and ("Bob" in [h["name"] for h in holders_shown("P1", "BOS")]) == bool(flown))
        W.UI["admin"] = True
        check("518: the Game Admin sees everything", not WY.rival_view("P1", "P2") and "On order" in RP.airline_profile("P2"))
        W.UI["admin"] = False
        WY.set_way("analytical")
        check("518: the Analytical Tool sees everything", not WY.rival_view("P1", "P2"))
    finally:
        W.UI["admin"] = False
        WY.set_way(old)
    # build 104c, to-do 519 (Richard 7 Dec 2026, his 15 July 1946 save): DFW chosen in the First choice list, then Queue
    # second choice pressed for MEM; only MEM was sent and bought as the only choice
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    W.UI["player"], W.UI["admin"] = "P1", False
    h = page_airports({})
    one = h.count('id="rights_choices"') == 1 and "Queue second choice" not in h and 'name="second"' not in h
    m = re.search(r'<form method="post" action="/action" id="rights_choices".*?</form>', h, re.S)
    check("519: with both choice lists open they are one form: First choice is list code, Second choice list code2, and "
          "one button, Submit choices, sends both", one and m and 'name="code"' in m.group(0) and 'name="code2"' in m.group(0)
          and "<form" not in m.group(0)[5:] and m.group(0).count("<button") - m.group(0).count("<button type=\"button\"") == 1 and "Submit choices</button>" in m.group(0))
    r = W.do_action({"do": "buy_rights", "code": "DFW", "code2": "MEM", "back": "/airports"})
    qs = [(q["Args"]["Airport"], bool(q["Args"].get("Backup"))) for q in A.queued_actions("P1", "BuyRights")]
    check("519: Submit choices with DFW first and MEM second queues DFW first and MEM second (%s)" % r[:80],
          sorted(qs) == [("DFW", False), ("MEM", True)] and A.first_pick("P1") == "DFW" and A.second_pick("P1") == "MEM")
    h = page_airports({})
    check("519/529: both rows then show their airport with Cancel, and no button or message row is left",
          h.count('</option></select> <button form="cxl_') == 2 and h.count('<form method="post" action="/action" id="cxl_') == 2
          and "Submit choices" not in h and ">Buy</button>" not in h)
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    r1 = W.do_action({"do": "buy_rights", "code": "", "code2": "MEM", "second": "0", "back": "/airports"})
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    r2 = W.do_action({"do": "buy_rights", "code": "MEM", "code2": "MEM", "second": "0", "back": "/airports"})
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    r3 = W.do_action({"do": "buy_rights", "code": "", "code2": "", "second": "0", "back": "/airports"})
    r4 = W.do_action({"do": "buy_rights", "code": "DFW", "back": "/airports"})
    check("519: only a second choice is queued as one; the same airport twice queues the first and refuses the second; "
          "nothing chosen says so; the one-list form still works (%s | %s)" % (r1[:50], r2[:90]),
          r1.startswith("Queued as your second choice") and r2.startswith("Rejected") and "first choice was queued" in r2
          and r3 == "Choose an airport first." and r4.startswith("Queued"))


def aging_checks():
    """to-do 179 (Richard 10 Dec 2026): maintenance rises with the aircraft's age (Aircraft.Aging): RAND's rates by year of
    age, the types' costs those of a 6-year-old aircraft; old saves without the setting play without it"""
    print("To-do 179: maintenance rising with aircraft age")
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}], seed=4242)
    S.config["Aircraft"]["Aging"]["Enabled"] = True
    typ = "DC-6"
    f = [D.age_cost_factor(a, typ) for a in range(31)]
    check("179: each type's cost is its 1965 fleet's age (DC-3 22, DC-6 12, B707 3, types first delivered after 1965 3); a "
          "DC-6 of 12 costs the type's figure, a new one 0.69 of its crew and maintenance part, one of 30 1.06; never "
          "cheaper as it ages",
          [D.reference_age(x) for x in ("DC-3", "DC-6", "B707", "B747")] == [22, 12, 3, 3]
          and f[12] == 1.0 and abs(f[0] - 0.688) < 0.001 and abs(f[30] - 1.060) < 0.001
          and all(f[k] <= f[k + 1] for k in range(30)) and D.age_cost_factor(None, typ) == 1.0)
    S.config["Aircraft"]["Aging"]["ReferenceAge"] = 6
    check("179: a number for ReferenceAge sets every type's reference age", D.reference_age("DC-3") == 6 and D.age_cost_factor(6, "B707") == 1.0)
    S.config["Aircraft"]["Aging"]["ReferenceAge"] = "by_type"
    t = D.aircraft_type(typ)
    fuel = D.fuel_cost_hour(t, 1960) * (1 + D.cfg("Aircraft", "IndirectCostFactor")) if t.get("FuelGPH") else 0.0
    h = D.hourly_cost(typ, 1960)
    check("179: only the crew and maintenance part grows with age, not fuel",
          D.hourly_cost(typ, 1960, 12) == h and abs(D.hourly_cost(typ, 1960, 0) - (fuel + (h - fuel) * f[0])) < 1e-9)
    aid = next(iter(S.aircraft))
    S.aircraft[aid]["Purchased"] = [1940, 3, 15]
    check("179: an aircraft's age counts whole years from its purchase",
          D.aircraft_age_years(aid, [1946, 3, 14]) == 5 and D.aircraft_age_years(aid, [1946, 3, 15]) == 6
          and D.aircraft_age_years("nope", [1946, 1, 1]) is None)
    del S.config["Aircraft"]["Aging"]
    check("179: a game saved without the setting (before the rule) plays without it", D.age_cost_factor(25, "DC-3") == 1.0)

    def cash_after(aging, back):
        G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}], seed=4242)
        S.config["Aircraft"]["Aging"]["Enabled"] = aging
        for a in S.aircraft.values():
            y, m, d = a["Purchased"][:3]
            a["Purchased"] = [y - back, m, d]
        G.advance_days(40)
        return sum(S.players[p]["Cash"] for p in S.players)
    c_off, c_off_old, c_new, c_old = cash_after(False, 0), cash_after(False, 15), cash_after(True, 0), cash_after(True, 15)
    check("179: with aging on new aircraft fly cheaper than 15-year-old ones, and cheaper than the type's cost; off, age changes nothing "
          "(cash after 40 days: off %.0f, off old %.0f, new %.0f, old %.0f)" % (c_off, c_off_old, c_new, c_old),
          c_off == c_off_old and c_new > c_old and c_new > c_off)

    # to-do 544 (Richard 13 Dec 2026): Replace and Choose weigh the aircraft's age
    from airlinesim import policyfleet as PF, policy as POL
    G.new_game(home_base="ATL", players=[{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}], seed=4242)
    S.config["Aircraft"]["Aging"]["Enabled"] = True
    G.advance_days(45)
    for a in S.aircraft.values():
        y, m, d = a["Purchased"][:3]
        a["Purchased"] = [y - 20, m, d]
    st = dict(POL.settings("P1", "Replace"))
    plain = PF._replace_candidates("P1", st, POL._Day("P1"), set(), set())
    S.config["Aircraft"]["Aging"]["RenewSameType"] = True
    on = PF._replace_candidates("P1", st, POL._Day("P1"), set(), set())
    sav = (D.age_saving("DC-3", 1946, 0, 1000.0), D.age_saving("DC-3", 1946, 30, 1000.0))
    S.config["Aircraft"]["Aging"]["PoliciesWeighAge"] = False
    off = PF._replace_candidates("P1", st, POL._Day("P1"), set(), set())
    check("544: with aging weighed, Replace renews a 20-year-old DC-3 with a new DC-3 for its lower crew and maintenance "
          "(paid back in %s months); a new DC-3 saves against the type's figure and a 30-year-old one costs more; with "
          "PoliciesWeighAge off, no renewal and no saving; renewal only with RenewSameType on (off by default)" % ("%.0f" % on[0][0] if on else "no"),
          plain == [] and len(on) == 1 and on[0][2]["Type"] == "DC-3" and on[0][3] == "DC-3" and on[0][0] <= st["PaybackMonths"]
          and sav[0] > 0 > sav[1] and off == [] and D.age_saving("DC-3", 1946, 0, 1000.0) == 0.0)


def build106e_checks():
    """build 106e (Richard 21 Dec 2026, to-do 546): lists keep where they were scrolled after a button or the next day
    (Your airports on the Combined page among them, kept by name, not by place); the landing-rights choices keep one
    height whether a choice is queued or not"""
    print("Build 106e: lists keep their place")
    import re as _re
    from airlinesim import web as W, ways as WY
    from airlinesim.views.combined import page_combined
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    W.UI["player"], W.UI["admin"] = "P1", False
    js = W.JS
    check("546: every list box that scrolls on its own is kept, Your airports (.cyours) and boxes over the page among them, "
          "by name (nearest id and class), not by its place on the page",
          "var boxList = function ()" in js and "'.tw.scr, .scrollbox, .cyours, .xbox, [data-keepscroll]'" in js
          and "boxes[e.k] = [e.b.scrollTop, e.b.scrollLeft];" in js and "var v = kb[e.k];" in js
          and "querySelectorAll('.tw.scr, .scrollbox')" not in js)
    check("546: the page is put back so the first list box in view stands where it stood, even when something above it "
          "grew or shrank", "anc = { k: e.k, top: r.top }" in js and "window.scrollBy(0, d);" in js)
    old = WY.chosen()
    try:
        WY.set_way("classic")
        h0 = page_combined({})
        form0 = h0[h0.find('id="rights_choices"'):h0.find("</form>", h0.find('id="rights_choices"'))]
        code = _re.search(r'<select name="code"[^>]*>.*?<option value="([A-Z]{3})"', h0, _re.S).group(1)
        r = W.do_action({"do": "buy_rights", "code": code, "back": "/combined"})
        h1 = page_combined({})
        form1 = h1[h1.find('id="rights_choices"'):h1.find("</form>", h1.find('id="rights_choices"'))]
        check("546: with a choice queued (%s) the choices keep their button row (an unseen button keeps its height), "
              "as they have it before" % r[:40],
              "queued</span>" in form1 and form0.count('<div class="row" style="padding:2px 12px 6px">') == 1
              and form1.count('<div class="row" style="padding:2px 12px 6px">') == 1
              and 'aria-hidden="true" tabindex="-1" style="visibility:hidden;width:0' in form1)
        check("546: on the Combined page a queued choice (its list, Cancel and queued) stays on its one line",
              ".cmb #rights_choices .row.card{flex-wrap:nowrap;white-space:nowrap}" in h1)
        check("547: a long list opened as a box moves left when it is wider than the room to its right, so its scroll bar "
              "is inside the window (To replace on the Combined page went past the right edge)",
              "if (left + w > document.documentElement.clientWidth - 4) left = Math.max(4, document.documentElement.clientWidth - w - 4);" in W.JS
              and "s.style.left = left + 'px';" in W.JS)
        # to-do 548 (Richard 21 Dec 2026): land, coasts and lakes under the maps; country borders when ticked
        from airlinesim import geo as GEO
        from airlinesim.views.map import page_map
        hm = page_map({"region": "World", "cf": "1"})
        hb = page_map({"region": "North America", "cf": "1", "borders": "1"})
        check("548: the Map draws the land (with coasts and lakes) under everything else, and a country borders box, off at first",
              'id="maplandlayer"' in hm and hm.find('id="maplandlayer"') < hm.find('stroke="var(--map-grid)"')
              and 'fill="var(--map-land)"' in hm and 'name="borders" value="1">' in hm and 'id="mapborders"' not in hm
              and 'id="mapborders"' in hb and 'name="borders" value="1" checked' in hb)
        W.UI.setdefault("pages", {})["map"] = "region=World&cf=1&borders=1"
        hc = page_combined({})
        W.UI["pages"]["map"] = "region=World&cf=1"
        hc0 = page_combined({})
        check("548: the Combined page's small map draws the land and follows the Map page's country borders",
              'id="maplandlayer"' in hc and 'id="mapborders"' in hc and 'id="maplandlayer"' in hc0 and 'id="mapborders"' not in hc0)
        X = lambda lon: (lon - 130.0) / 105.0 * 1100.0
        Y = lambda lat: (65.0 - lat) / 90.0 * 900.0
        pac = GEO.map_layer(130.0, 235.0, -25.0, 65.0, X, Y, 1100.0, 900.0)
        hawaii = any(760 < float(xy.split()[0]) < 800 and 430 < float(xy.split()[1]) < 480
                     for xy in pac.split('<path d="')[1].split('"')[0].replace("M", "L").replace("Z", "").split("L") if xy.strip())
        check("548: a view past 180 degrees east (the Pacific) draws the land there too (Hawaii at about 155 W)", hawaii)
        sizes = sum(os.path.getsize(os.path.join(D.data_directory(), "geo", f)) for f in os.listdir(os.path.join(D.data_directory(), "geo")))
        check("548: the land and border shapes stay small (%d bytes)" % sizes, 100000 < sizes < 500000)
        # to-do 551 (Richard 21 Dec 2026): the Settings page's changes for new games apply in every way, whoever starts the
        # game, and the one fleet limit reaches Regional games too
        kept551 = (W.UI.get("config_next"), W.UI.get("admin"))
        try:
            WY.set_way("classic")
            W.UI["config_next"], W.UI["admin"] = {"MaxFleetSize": 200}, False
            c551 = W.new_game_config()
            check("551: a fleet limit set for new games applies in Classic when the airline's player starts the game, Regional too",
                  c551["MaxFleetSize"] == 200 and c551["Regional"]["MaxFleetSize"] == 200)
        finally:
            W.UI["config_next"], W.UI["admin"] = kept551
        # to-do 550 (Richard 21 Dec 2026): the World box chosen on the Game page stays after See it on the Map
        from airlinesim.views.game import map_preview_link
        kept = {k: W.UI.get(k) for k in ("world", "world_seed", "world_seed_mode")}
        try:
            W.UI["world"], W.UI["world_seed"], W.UI["world_seed_mode"] = "off", 5, "specified"
            page_map({"preview": "next", "world": "world", "world_seed": "9"})
            same = (W.UI["world"], W.UI["world_seed"]) == ("off", 5)
            page_map({"preview": "next", "world": "region", "world_seed": "77", "world_seed_mode": "specified", "keep": "1"})
            got = (W.UI["world"], W.UI["world_seed"], W.UI["world_seed_mode"])
            check("550: See it on the Map keeps the Game page's World box and world seed for the next game (the Map's own "
                  "preview form does not)", same and got == ("region", 77, "specified") and "keep=1" in map_preview_link()
                  and "keep" in W.TRANSIENT_KEYS)
        finally:
            W.UI.update(kept)
            W.save_settings()
    finally:
        WY.set_way(old)


def build106a_checks():
    """build 106a (Richard 8 Dec 2026, to-do 534): the Computer policy is called Simple; the Policy page says the computers
    play Autopilot, varied; the Game page's Players notes are right about Policy at start"""
    print("Build 106a: the computers' policy named plainly")
    import tempfile
    from airlinesim import web as W, policy as POL, saveload as SL
    check("534: the built-in policies are Off, Route idle, Simple, Ask me first, Autopilot and Coverage; Computer names Simple",
          list(POL.PRESETS) == ["Off", "Route idle", "Simple", "Ask me first", "Autopilot", "Coverage"]
          and POL.preset_text("Computer") == POL.PRESETS["Simple"] and POL.preset_policy("Computer")["Name"] == "Simple"
          and "name = Simple" in POL.PRESETS["Simple"] and POL.COMPUTER_PRESET == "Autopilot")
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    W.UI["player"], W.UI["admin"] = "P1", False
    h0 = W.page_policy({})      # the tests' games have no ComputerVariety (the baselines' computers play the preset as is)
    S.config.setdefault("ComputerVariety", {})["On"] = True
    h = W.page_policy({})
    S.config["ComputerVariety"]["On"] = False
    check("534: the Policy page says the computers play Autopilot (with a few settings varied when they are), and to load it to play as they do",
          "The computer airlines play Autopilot, each with a few settings varied at random" in h and "load Autopilot to play as they do" in h
          and "The computer airlines play Autopilot; load it to play as they do." in h0
          and "Built-in policies: Off, Route idle, Simple, Ask me first, Autopilot, Coverage." in h)
    g = W.page_game({})
    check("534: the Game page says what a computer left at by type plays, and that Policy at start reaches an airline with none",
          "by type (Off, or Autopilot varied a little for a computer)" in g and "plays Autopilot with a few settings varied" in g
          and "takes it at once when you save the table" in g and "does not change a game already started" not in g)
    check("535: the Combined page's status line shows a message's first sentence, the whole of it in the hover text",
          W.short_status("combined", "Players saved. Computer 3: Computer. Set up again for the game") == "Players saved."
          and W.short_status("combined", "Queued: landing rights at St. Louis. Usable from 1 Feb 1946.") == "Queued: landing rights at St. Louis."
          and W.short_status("airports", "Players saved. Computer 3: Computer.") == "Players saved. Computer 3: Computer."
          and 'title="Players saved. Computer 3: Computer."' in W.status_html("Players saved.", False, "Players saved. Computer 3: Computer.")
          and W.short_status("combined", "Rejected: PHL is your pick already. Choose another.") == "Rejected: PHL is your pick already.")
    from airlinesim.views.combined import page_combined
    W.UI["status"] = "Rejected: PHL is your second choice already: choose another airport. Then try again."
    hc = page_combined({})
    W.UI["status"] = "Players saved. Computer 3: Computer."
    hk = page_combined({})
    W.UI["status"] = ""
    check("536: on the Combined page an error opens whole in a box over the page (open, movable, with Close) and the status line "
          "keeps its first sentence on one line; a message that is not an error opens no box",
          'class="alert errpop"' in hc and 'id="cerr"' in hc and 'data-open="1"' in hc.split('id="cerr"')[1][:200]
          and "choose another airport. Then try again." in hc and 'class="alert errpop"' not in hk
          and ".errpop{margin:0!important" in hc and "text-overflow:ellipsis" in hc)
    check("537: a table sorted by a column of numbers keeps cells of words (no advice) at the bottom either way; the outlook "
          "column reads One more aircraft adds per month",
          "var hasNum = keyed.some(function (x) { return x.s.k < 2; });" in W.page_reports({})
          and "(x.s.k === 2 || y.s.k === 2)" in W.page_reports({}) and "One more aircraft adds per month" in W.HEADER_TIPS
          and "One more aircraft adds a month" not in W.HEADER_TIPS)
    r = W.do_action({"do": "policy_load", "preset": "Computer"})
    check("534: loading the old name Computer loads Simple", POL.policy_of("P1")["Name"] == "Simple")
    S.players["P1"]["Policy"]["Name"] = "Computer"      # as a save made before build 106a has it
    d = tempfile.mkdtemp()
    SL.save_game("Old534", d)
    SL.load_game("Old534", d)
    check("534: a saved game whose airline plays the policy named Computer loads with it named Simple, its orders the same",
          POL.policy_of("P1")["Name"] == "Simple" and POL.policy_of("P1")["Orders"]["Spend"]["Settings"]["MaxOnOrder"] == 1)
    # to-do 539 (Richard 9 Dec 2026): while the clock runs, the top bar's cash follows the monthly saves, marked as of
    W.UI["player"] = "P1"
    S.players["P1"]["Cash"] = 1234567.0
    W._month_cash(None)
    first = W.RUN_CASH["html"]
    S.players["P1"]["Cash"] = 7654321.0
    SL.autosave(d)
    was = dict(W.RUN)
    W.RUN["on"], W.RUN["date"] = True, list(SIM.game_date())
    try:
        st = W.run_state()
    finally:
        W.RUN["on"], W.RUN["date"] = was["on"], was["date"]
    check("539: while the clock runs, the top bar's Cash in bank and Cash available are those of the latest monthly save, "
          "marked as of its date (they were those of when the clock started)",
          "Cash in bank $1,234,567" in first and "Cash in bank $7,654,321" in (st["cash_html"] or "")
          and "as of %s (monthly save, while the clock runs)" % U.date_string(SIM.game_date()) in st["cash_html"]
          and "as of" not in W.cash_banner("P1", 7654321.0))
    # to-do 540 (Richard 9 Dec 2026): Stop is always in the clock box, under Play; with the clock stopped it does nothing
    hc, hf, hd = W.page_combined({}), W.page_fleet({}), W.page_dashboard({})
    box = lambda h: h[h.find('class="hbox hsteps'):h.find('<nav')]
    check("540: Stop (key Q) is in the clock box on every page, the Dashboard's too, while the clock is stopped; the blue "
          "line of a run has none of its own",
          all('class="hstop"' in box(h) and 'value="stop"' in box(h) and 'data-key="q"' in box(h) for h in (hc, hf, hd))
          and box(hc).find('>Play</button>') < box(hc).find('class="hstop"') and 'value="stop"' not in W.run_banner("/fleet", "fleet")
          and 'id="playbtn"' in box(hc) and "function alignStop()" in W.JS)
    r = W.do_action({"do": "stop", "back": "/fleet"})
    check("540: Stop pressed while the clock is stopped changes nothing and says so, without an error (%s)" % r,
          not W.RUN["on"] and not W.RUN["stop"] and r == "The clock is already stopped." and not W.error_q(r))


def build105_checks():
    """build 105 (Richard 7 Dec 2026): 520 the Combined page for Classic (Airports, Routes and Fleet in three columns), C
    Combined, S Settings, Q Stop, Classic's shorter top bar; 521 the Route outlook's Explanation, one entry per column"""
    print("Build 105: the Combined page")
    from airlinesim import web as W, ways as WY
    from airlinesim.views.combined import page_combined
    from airlinesim.views import combined as VCMB
    from airlinesim.views import routes as VR
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
    W.UI["player"], W.UI["admin"] = "P1", False
    check("520: the keys are C Combined, S Settings and Q Stop; Combined is between Game and Airports",
          W.PAGE_KEYS["combined"] == "c" and W.PAGE_KEYS["settings"] == "s" and "s" not in [v for k, v in W.PAGE_KEYS.items() if k != "settings"]
          and [k for k, _ in W.PAGES][:3] == ["game", "combined", "airports"] and "combined" in W.ROUTES)
    old = WY.chosen()
    try:
        WY.set_way("classic")
        h = page_combined({})
        i_a, i_r, i_f = h.find('id="col_airports"'), h.find('id="col_routes"'), h.find('id="col_fleet"')
        check("520: three columns, Airports, Routes and Fleet, side by side (never stacked: a smallest width, then sideways scrolling)",
              0 < i_a < i_r < i_f and "grid-template-columns:repeat(3,minmax(410px,1fr))" in h and "overflow-x:auto" in h)
        check("520: Airports holds the choice boxes, Your airports in a scrolling box, and a small map that opens the Map page",
              i_a < h.find("First choice") < h.find("Second choice") < h.find('class="cyours"') < h.find('id="minimap"') < i_r
              and 'class="cmini" id="cmapmap" href="/map?region=custom' in h and 'data-x="cmap"' in h and 'id="cmap"' in h)
        check("520: Routes holds Try a route, the Route outlook window button, Create a route, and Your routes in a box",
              i_r < h.find('id="try"') < h.find("Route outlook</button>") < h.find("Create a route") < h.find('data-x="croutes"') < i_f
              and "only=outlook&amp;win=1" in h and "Last try" in h)
        check("520: Fleet holds Order an aircraft, then Your aircraft and On order in boxes over the page",
              i_f < h.find('id="orderform"') < h.find('data-x="caircraft"') < h.find('data-x="corders"'))
        check("520: the buttons come back to the Combined page", 'name="back" value="/combined' in h and 'value="/airports' not in h
              and 'value="/fleet"' not in h)
        ht = page_combined({"try": "NYC-DFW"})
        check("520: a route tried opens its answer in a box over the page, open when the page comes",
              'id="ctry"' in ht and 'data-open="1"' in ht and "Best:" in ht)
        said = W.do_action({"do": "set_way", "way": "classic"})
        old_status = W.UI.get("status")
        W.UI["status"] = said
        hc, hf = W.layout("combined", "Combined", ""), W.layout("fleet", "Fleet", "")
        W.UI["status"] = old_status
        check("520/529: only the Combined page's top bar leaves out the wall-clock time and the message about the way to play",
              said.startswith("Way to play: Classic. Run an airline by hand") and 'id="monthtime"' not in hc
              and "Way to play: Classic." not in hc.split('class="status', 1)[1][:400] and "Run an airline by hand" not in hc
              and 'id="monthtime"' in hf and "Run an airline by hand" in hf)
        from airlinesim.views.airports import page_airports
        ha = page_airports({"sort": "Distance"})
        check("525: the airports for sale start with the city name (a typed first letter picks it in any sort), then the price, and do not repeat the airport distances are measured from",
              " mi from " not in ha and bool(re.search(r'<option value="MIA">Miami \(MIA\)  \$[0-9,]+  [0-9,]+ mi  market ', ha)))
        from airlinesim.views.map import page_map
        m = page_map({"region": "custom", "box": "-128,-62,17,56", "mini": "1"})
        check("520: the small map is the drawing alone, the acting airline's routes only", m.startswith("<svg") and m.endswith("</svg>")
              and 'id="minimap"' in m)
        check("523: the small map shows every airport's code, not only where rights are held", ">BOS</text>" in m and ">MIA</text>" in m)
        hy = page_combined({}).split('class="cyours"', 1)[1].split("</table>", 1)[0]
        check("527: Your airports on the Combined page gives every airport its usable date, the home base too, so the Usable from "
              "heading sorts by date", "<th" in hy and "Usable from" in hy and ">yes<" not in hy
              and bool(re.search(r"<td>New York \(home\)</td><td>01 Jan 1946</td>", hy)))
        cy = VCMB.STYLE.split(".cyours{", 1)[1].split("}", 1)[0]
        W.UI["status"] = "Now 02 Apr 1946"
        hh = W.layout("combined", "Combined", "")
        tops = re.findall(r'<div class="hline htop[^"]*">(.*?)</div>\s*(?=<div class="hline htop|</div><div class="hbox hsteps)', hh, re.S)
        check("529: the Combined page's top bar has two lines: the date then the status line; Cash available then the build",
              len(tops) == 2 and "<h1>" in tops[0] and tops[0].find("Now 02 Apr 1946") > tops[0].find("<h1>")
              and "Cash available" in tops[1] and tops[1].find("build ") > tops[1].find("Cash available") and 'class="hstatrow"' not in hh
              and 'class="hstatrow"' in W.layout("fleet", "Fleet", ""))
        check("526: Your airports on the Combined page keeps a fixed height (nothing moves) with a vertical scroll bar always shown",
              "height:11.6em" in cy and "max-height" not in cy and "overflow-y:scroll" in cy and ".cyours::-webkit-scrollbar{width:14px}" in VCMB.STYLE)
        r_buy = W.do_action({"do": "buy_aircraft", "type": "DC-3", "f": "10", "e": "80", "c": "10", "back": "/combined"})
        r_rights = W.do_action({"do": "buy_rights", "code": "BOS", "back": "/combined"})
        hq = page_combined({})
        ia, ir, i_f = hq.find('id="col_airports"'), hq.find('id="col_routes"'), hq.find('id="col_fleet"')
        col_a, col_f = hq[ia:ir], hq[i_f:]
        check("524: each queued order waits at the bottom of its own column: BuyRights under Airports, BuyAircraft under Fleet (%s; %s)"
              % (r_buy[:40], r_rights[:40]), ">BuyRights<" in col_a and ">BuyAircraft<" not in col_a and ">BuyAircraft<" in col_f
              and ">BuyRights<" not in col_f and "Waiting for the end of today" not in hq[ir:i_f]
              and col_f.rfind("Waiting for the end of today") > col_f.find('data-x="corders"'))
        W.do_action({"do": "advance", "days": "1", "back": "/combined"})
        hp = page_combined({}).split('class="cyours"', 1)[1].split("</table>", 1)[0]
        check("527: a pending airport has (p) after its usable date", bool(re.search(r"<td>Boston</td><td>\d\d [A-Z][a-z]{2} \d{4} \(p\)</td>", hp)))
        # to-do 528 (Richard 7 Dec 2026): the Combined page's outlook window follows every change (as the Routes page does),
        # not the Dashboard panel's once-a-month outlook
        from airlinesim.pages import routes as PRT
        from airlinesim.state import S as _S
        _S.rights["LRTCHIP1"] = {"Id": "LRTCHIP1", "Player": "P1", "Airport": "CHI", "Price": 1.0,
                                 "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
        A.create_route("P1", ["NYC", "CHI"])
        G.advance_days(1)
        called = []
        old_bg, old_of = PRT.background_outlook, PRT.outlook_facts
        PRT.background_outlook = lambda *a: called.append("month") or old_bg(*a)
        PRT.outlook_facts = lambda *a: called.append("change") or old_of(*a)
        try:
            ow = VR.page_routes({"only": "outlook", "win": "1"})
            VR.page_routes({"only": "outlook"})
        finally:
            PRT.background_outlook, PRT.outlook_facts = old_bg, old_of
        W.remembered_query("routes", "outlook=1")
        W.remembered_query("routes", "only=outlook&win=1")
        check("528: the outlook window's address is not kept as the Routes page's (the menu's Routes opens the whole page)",
              W.remembered_query("routes", "") == "outlook=1")
        W.UI.setdefault("pages", {})["routes"] = "only=outlook&win=1"
        check("528: an outlook-window address kept by an earlier build is dropped", W.remembered_query("routes", "") == "")
        check("528: the Combined page's Route outlook window is worked out after every change and has Work it out again; the "
              "Dashboard panel stays monthly (%s)" % called, called == ["change", "month"] and "Work it out again" in ow)
        G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "C", "Type": "Computer"}])
        W.UI["player"] = "P1"
        WY.set_way("classic")
        hb = page_combined({})
        f3 = hb.split('id="rights_choices"', 1)[1].split("</form>", 1)[0]
        W.do_action({"do": "buy_rights", "code": "PHL", "back": "/combined"})
        G.advance_days(1)
        hb2 = page_combined({})
        f4 = hb2.split('id="rights_choices"', 1)[1].split("</form>", 1)[0]
        check("529: the landing-rights pane is three rows: First choice, Second choice, then one button (Submit choices on the "
              "1st) or, once bought, Bought this month without 'you may buy again'", f3.count('class="row card') == 2
              and "Submit choices</button>" in f3 and f4.count('class="row card') == 2 and "Bought this month: PHL" in f4
              and "<button" not in f4.replace('<button type="button"', "") and "you may buy again" not in hb2)
        hc5 = page_combined({})
        check("529: on the Combined page the route advice note is behind a ? button, the Fleet heading is short, labels stay "
              "on their lists' line and the new-route airport boxes are narrow",
              'id="q_advice_help"' in hc5 and '<p class="muted">Route advice is off' not in hc5
              and "Order an aircraft (paid now" not in hc5 and 'id="q_order_help"' in hc5
              and ".cmb form.row{flex-wrap:nowrap" in hc5 and ".cmb select[name^=stop]{width:4.1em" in hc5)
        W.UI["airport_sorts"] = {}
        page_combined({"sort": "PriceHigh"})
        after_try = page_combined({"try": "NYC-BOS"})
        on_airports = W.page_airports({})
        check("530: the sort of airports for sale stays where it was put: a Try a route form (no sort) and the Airports page keep it",
              'value="PriceHigh" selected' in after_try and 'value="PriceHigh" selected' in on_airports
              and "airport_sorts" in W.SETTINGS_KEYS)
        W.UI["airport_sorts"] = {}
        # to-do 532 (Richard 8 Dec 2026): the small map's region is chosen in its box and kept
        keep_mr = W.UI.pop("mini_region", None)
        h_na = page_combined({})
        said_mr = W.do_action({"do": "mini_region", "region": "Asia and Pacific", "back": "/combined"})
        h_ap = page_combined({})
        bad_mr = W.do_action({"do": "mini_region", "region": "Mars", "back": "/combined"})
        check("532: the Combined page's small map has a Region list (North America first, then Europe, Asia and Pacific, World); "
              "the region chosen is drawn and kept (%s; %s)" % (said_mr, bad_mr[:60]),
              'value="North America" selected' in h_na and "-128,-62,17,56" in h_na
              and list(VCMB.MINI_REGIONS)[:4] == ["North America", "Europe", "Asia and Pacific", "World"]
              and 'value="Asia and Pacific" selected' in h_ap and "box=65,205,-48,55" in h_ap and 'id="cmapmap"' in h_ap
              and bad_mr.startswith("Rejected") and W.UI["mini_region"] == "Asia and Pacific" and "mini_region" in W.SETTINGS_KEYS)
        if keep_mr is None:
            W.UI.pop("mini_region", None)
        else:
            W.UI["mini_region"] = keep_mr
        h_early = W.layout("combined", "Combined", "")
        G.advance_days(95)
        h_late, h_fleet = W.layout("combined", "Combined", ""), W.layout("fleet", "Fleet", "")
        check("529: on the Combined page aircraft without a usable route show in a box that opens over the page from the fourth "
              "month on (never a red line there); the other pages keep the red line",
              "without a usable route" not in h_early and 'class="alert idlebox"' in h_late and 'id="cidle"' in h_late
              and 'data-open="1"' in h_late.split('id="cidle"', 1)[1][:200] + h_late.split('id="cidle"', 1)[0][-200:]
              and '<div class="alert"><a href="/fleet">' not in h_late and '<div class="alert"><a href="/fleet">' in h_fleet
              and "without a usable route" in h_fleet)
        WY.set_way("enhanced")
        check("520: other ways keep the wall-clock time", 'id="monthtime"' in W.layout("fleet", "Fleet", ""))
    finally:
        WY.set_way(old)
    check("521: the Route outlook's Explanation has one entry per column, the heading in bold, then the row colours",
          VR.OUTLOOK_HELP.count("<dt>") == len(VR.OUTLOOK_COLUMNS) == 12 and "Row colours" in VR.OUTLOOK_HELP
          and "to-do" not in VR.OUTLOOK_HELP and "a head" not in VR.OUTLOOK_HELP)


def build102_checks():
    """build 102 (Richard 1 Dec 2026, goal-test rounds 248-252): 503, once the market rule is complete estimates follow Other
    Airlines' own give-way rule and count the travellers its full flights turn away, as same-day rebooking does; 504, while it
    phases in, Other Airlines' fare in an estimate counts the route's own fares, as in the settlement"""
    print("Build 102: Other Airlines in route estimates")
    from airlinesim import positions as POS, pricing as PR, otherair as OAM, demand as DM
    players = [{"Name": "One", "Type": "Human", "OptimizeEvery": 1}, {"Name": "Two", "Type": "Human", "OptimizeEvery": 1}]

    def start(year):
        c = D.default_config()
        c["Aircraft"] = dict(c["Aircraft"], Offered=list(D.catalogue()))
        c["Players"] = players
        txt = ("date = %d-01\nOne: home CHI; cash 20000000; route CHI-PHL with 2 B737-200\n"
               "Two: home ATL; cash 20000000; route ATL-MIA with 1 B737-200\n" % year)
        pl = POS.plan(POS.parse(txt), c, players, [None, None])
        G.new_game(players=players, position=dict(pl, Name="b102"), config=c, seed=102001)
        PR.invalidate_route_index()
        return {r["Name"]: r["Id"] for r in S.routes.values()}
    rid = start(1990)
    ov = PR.overflow_q()
    S.config["Connections"] = dict(S.config["Connections"], OverflowInEstimates=False)
    off_q = PR.overflow_q()
    off = PR.project_route(rid["CHI-PHL"])
    S.config["Connections"] = dict(S.config["Connections"], OverflowInEstimates=True)
    on = PR.project_route(rid["CHI-PHL"])
    check("503: in 1990 (the market rule complete) estimates count the overflow, and Connections OverflowInEstimates false turns "
          "it off: the estimate changes (passengers %.0f, %.0f off)" % (on["Passengers"], off["Passengers"]),
          ov and not off_q and abs(on["Passengers"] - off["Passengers"]) > 1)
    g = [PR.OAGroup([100.0, 50.0, 1.0], 10.0), [150.0, 30.0, 1.0]]
    check("503: Other Airlines makes no room in an estimate when the game's GiveWay is 0 (the default)",
          OAM.settings().get("GiveWay") == 0 and PR.give_way(g, 40.0) == g)
    grp = [[150.0, 200.0, 1.0], PR.OAGroup([100.0, 50.0, 1.0], 10.0)]
    plain = DM.share_travellers(1000.0, 100.0, 0.1, grp)[0]
    check("503: travellers Other Airlines turns away (it is full) take the route's seats left; none when the overflow is off "
          "(%.1f against %.1f)" % (PR.own_load(1000.0, 100.0, 0.1, grp, True), plain),
          PR.own_load(1000.0, 100.0, 0.1, grp, True) > plain + 1 and PR.own_load(1000.0, 100.0, 0.1, grp, False) == plain)
    rid = start(1979)
    ym = U.current_ym()
    w = OAM.market_weight(ym[0] + (ym[1] - 0.5) / 12.0)
    oa = [o for o in PR.pair_offers("CHI", "PHL", rid["CHI-PHL"], 0) if o[0] == OAM.OA]
    without = OAM.fare("CHI", "PHL", ym, PR._pair_offers("CHI", "PHL", rid["CHI-PHL"], 0))
    r = S.routes[rid["CHI-PHL"]]
    check("504: in 1979 (the market rule phasing in, weight %.2f) no overflow, and Other Airlines' fare in the estimate counts "
          "the route's own fares (economy %.0f; %.0f without them)" % (w, oa[0][1][1] if oa else -1, without[1]),
          not PR.overflow_q() and 0 < w < 1 and oa and abs(oa[0][1][1] - without[1]) > 1
          and min(without[1], r["Prices"][0][1]) - 1e-6 <= oa[0][1][1] <= max(without[1], r["Prices"][0][1]) + 1e-6)
    G.advance_days(20)
    check("build 102: ... and plays on", U.current_date()[2] == 21)


def build99_checks():
    """build 99 (Richard 30 Nov 2026): the Dashboard's clock line no longer gives the date the page was drawn, which stayed
    while its panels moved on month by month; other pages keep it"""
    print("Build 99: the Dashboard's clock line")
    from airlinesim import web as W
    G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=12345)
    keep = dict(W.RUN)
    try:
        W.RUN.update({"on": True, "label": "a test run", "k": 3, "n": 30, "date": None, "held": []})
        dash, other = W.run_banner("/dashboard", "dashboard"), W.run_banner("/map", "map")
        check("build 99: while the clock runs the Dashboard says its panels are drawn again, each with its date, and gives no "
              "drawing date of its own; another page still gives the day it shows",
              "each panel says the date it shows" in dash and "last finished day" not in dash
              and "last finished day when it was drawn" in other and 'id="runnow"' in dash)
    finally:
        W.RUN.clear()
        W.RUN.update(keep)


def build98_checks():
    """build 98 (Richard 29 Nov 2026: "the dashboard should subscribe to information published by the game engine"; "Why
    can't the dashboard ... read the last month's save while the game proceeds?"): while the clock runs, the Dashboard's
    Map, Reports and Compare panels are drawn by a helper program from the latest monthly save; a changed map setting
    draws the map at once"""
    print("Build 98: Dashboard panels drawn from the monthly save")
    from airlinesim import panelworker as PW, saveload as SL, web as W, ways as WY
    from airlinesim.views import map as VMAP
    import tempfile
    players = [{"Name": "C1", "Type": "Computer"}, {"Name": "C2", "Type": "Computer"}]
    run_was = W.RUN["on"]
    d = tempfile.mkdtemp()
    try:
        G.new_game(players=players, seed=491001)
        check("491: a new game has no save for the panels", PW.latest() is None)
        SIM.advance_with_stops(3)
        base = SL.autosave(d)
        check("491: the monthly save is the one the panels are drawn from (%s)" % (PW.latest() or ("",))[1:2],
              PW.latest() is not None and PW.latest()[1] == base)
        check("491: the helper draws the Map, the Reports and Compare panels, not Route studies, other pages or the page "
              "itself", PW.wanted_q("map", {"embed": "1"}) and PW.wanted_q("reports", {"embed": "1", "report": "History"})
              and PW.wanted_q("compare", {"embed": "1"}) and not PW.wanted_q("reports", {"embed": "1", "report": "Considered"})
              and not PW.wanted_q("policy", {"embed": "1"}) and not PW.wanted_q("map", {}))
        saved = U.date_string(SIM.game_date())
        ui = W.panel_ui()
        first = PW.draw("map", {"embed": "1"}, ui, WY.chosen())
        check("491: before the helper has read the save, the game itself draws the panel", first is None)
        t0 = time.time()
        while PW.status()["loaded"] != base and time.time() - t0 < 120:
            time.sleep(0.2)
        SIM.advance_with_stops(4)
        body = PW.draw("map", {"embed": "1"}, ui, WY.chosen())
        check("491: then the helper draws it from the save, as of the save's date (%s) with the game at %s (%s)" % (
              saved, U.date_string(SIM.game_date()), PW.status()),
              isinstance(body, str) and ('id="embdate">%s<' % saved) in body and 'id="routemap"' in body)
        rep = PW.draw("reports", {"embed": "1", "report": "Airlines"}, ui, WY.chosen())
        check("491: a report panel too", isinstance(rep, str) and ('id="embdate">%s<' % saved) in rep)
        # the web server: while the clock runs such a panel is answered from the helper, without the game's lock
        got = []
        h = W.Handler.__new__(W.Handler)
        h.path = "/map?embed=1"
        h.send_html = lambda b, code=200: got.append(b)
        W.RUN["on"] = True
        with W.LOCK:
            th = threading.Thread(target=h.serve_get, daemon=True)
            th.start()
            th.join(30)
        check("491: while the clock runs, the server answers a map panel while the game is busy (it waits for no day)",
              len(got) == 1 and ('id="embdate">%s<' % saved) in got[0])
        W.RUN["on"] = False
        G.new_game(players=players, seed=491002)
        check("491: another game: the save of the game before is not shown",
              PW.latest() is None and PW.draw("map", {"embed": "1"}, ui, WY.chosen()) is None)
    finally:
        W.RUN["on"] = run_was
        PW.stop()
        PW.forget()
    js = VMAP.map_zoom_script()
    check("491: a changed map setting draws the map at once (also in a Dashboard panel), keeping the page's place",
          "requestSubmit" in js and "bx.remove()" in js)


def build97_checks():
    """build 97: to-do 488 (Richard 29 Nov 2026, his 1967 game: Computer 2, Inactive from 1946, joined in 1955 with $500,000
    and one DC-3): a choice for an airline switched on during the game, what it was given at the start (the default) or
    the starting position of the year it joins"""
    print("Build 97: an airline switched on during the game")
    from airlinesim import airlines as AL, positions as POS
    players = [{"Name": "C1", "Type": "Computer"}, {"Name": "C2", "Type": "Computer"}, {"Name": "Late", "Type": "Inactive"}]
    for mode in ("game", "year"):
        G.new_game(players=players, seed=488001)
        check("488: the choice is what it was given at the start by default (%s)" % AL.join_start(), AL.join_start() == "game") if mode == "game" else None
        SIM.advance_with_stops(5)
        if mode == "year":
            A.set_join_start("year")
        kit = [(a["Type"], a["Purchased"]) for a in S.aircraft.values() if a["Owner"] == "P3"]
        S.clock["Date"] = [1955, 8, 1]      # the day it is switched on (no day is played between)
        S.clock["Day"] = U.days_from_civil(S.clock["Date"])
        A.set_player_type("P3", "Computer")
        now = sorted((a["Type"], tuple(a["Purchased"])) for a in S.aircraft.values() if a["Owner"] == "P3")
        cash = S.players["P3"]["Cash"]
        if mode == "game":
            check("488: game: it keeps what it was given in 1946 (%s, %s)" % (now, U.fmt_money(cash)),
                  now == [("DC-3", (1946, 1, 1))] and cash == 500000 and len(kit) == 1)
        else:
            typ = POS.era_type(1955, D.offered_setting(S.config))
            want = POS.era_cash(1955, "auto", typ, D.offered_setting(S.config), count=1)
            check("488: year: one new %s of 1955 and the cash that buys five more (%s, %s)" % (typ, now, U.fmt_money(cash)),
                  now == [(typ, (1955, 8, 1))] and cash == want and bool(S.players["P3"].get("GoneAircraft")))
            A.set_player_type("P3", "Inactive")
            A.set_player_type("P3", "Computer")
            check("488: switched off and on again, it gets the year's position only once",
                  S.players["P3"]["Cash"] == want and len([a for a in S.aircraft.values() if a["Owner"] == "P3"]) == 1)
            A.set_player_type("P2", "Inactive")
            A.set_player_type("P2", "Computer")
            check("488: an airline that played from the start keeps what it has when switched off and on",
                  "Joined" not in S.players["P2"])
    # to-do 490 (Richard 29 Nov 2026): the Dashboard's line "Aug 1955 took 9.3 s ..." follows the clock while it runs
    from airlinesim.views import dashboard as VDASH
    st = _web.run_state()
    check("490: the clock's state gives the last month's wall-clock time, and the Dashboard and the pages show it as the "
          "clock runs (%s)" % st.get("month_time"), st.get("month_time") == SIM.month_time_text()
          and "getElementById('monthtime')" in VDASH.DASH_JS and "getElementById('monthtime')" in _web.JS)


def build96_checks():
    """build 96: to-do 489 (Richard's 1967 game played to 1980 with the Dashboard open): a save made while the C++ engine
    holds the game writes the engine's own text of the parts Python does not hold; it reads back as the same values as a
    save through Python, and Python does not take the parts from the engine"""
    print("Build 96: saves while the engine holds the game")
    from airlinesim import cppengine as ENG, saveload as SL
    import tempfile
    was, force_was = ENG.WANTED[0], WK.FORCE
    players = [{"Name": "C1", "Type": "Computer"}, {"Name": "C2", "Type": "Computer"}]
    try:
        WK.FORCE = False
        ENG.turn_on(False)
        G.new_game(players=players, seed=489001)
        SIM.advance_with_stops(3)
        check("489: with Python playing, a save goes through Python as before",
              all(SL._engine_text(q) is None for q in SL.STATE_PARTS))
        if not os.path.exists(ENG.lib_file()):
            check("489: no library for this computer in lib: the engine checks are left out", True)
            return
        ENG.turn_on(True)
        G.new_game(players=players, seed=489002)
        SIM.advance_with_stops(40)
        d = tempfile.mkdtemp()
        SL.save_game("NewWay", d, auto=True)
        held = [q for q in ("stats", "economy", "analysis", "ledger") if S.holds(q)]
        check("489: a save while the engine holds the game leaves the large parts in the engine (Python holds %s)" % (held or "none of them"),
              not held)
        for q in SL.STATE_PARTS:
            with open(SL.save_file_name(d, "OldWay", q), "w", encoding="utf-8") as f:
                json.dump(S.get_part(q), f, ensure_ascii=False, separators=(",", ":"))
        diff = []
        for q in SL.STATE_PARTS:
            a = json.load(open(SL.save_file_name(d, "NewWay", q), encoding="utf-8"))
            b = json.load(open(SL.save_file_name(d, "OldWay", q), encoding="utf-8"))
            if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
                diff.append(q)
        check("489: the engine's text reads back as the same values as a save through Python (%s)" % (", ".join(diff) or "every part"),
              not diff)
        r = SL.load_game("NewWay", d=d)
        check("489: the game loads from that save (%s)" % str(r)[:60], S.clock is not None and "Rejected" not in str(r))
    finally:
        WK.FORCE = force_was
        ENG.turn_on(was)


def build95_checks():
    """build 95: to-do 487 (Richard 29 Nov 2026, his 1967 game at 8 minutes per month): a page drawn while the clock runs
    reads the large parts as copies; nothing it read is handed back to the C++ engine, and the game is the same"""
    print("Build 95: pages read while the clock runs")
    from airlinesim import cppengine as ENG, web as W, state as ST
    from airlinesim.pages import map as PM
    was, force_was, run_was = ENG.WANTED[0], WK.FORCE, W.RUN["on"]
    players = [{"Name": "C1", "Type": "Computer"}, {"Name": "C2", "Type": "Computer"}]
    try:
        WK.FORCE = False
        # with Python playing, a page reads the game as before
        ENG.turn_on(False)
        G.new_game(players=players, seed=487001)
        SIM.advance_with_stops(3)
        W.RUN["on"] = True
        with W.page_lock():
            n = len(S.stats)
        W.RUN["on"] = False
        check("487: with Python playing, a page reads the statistics as before (%d months)" % n,
              S.holds("stats") and not ST.PAGE_COPIES)
        if not os.path.exists(ENG.lib_file()):
            check("487: no library for this computer in lib: the engine checks are left out", True)
            return
        marks = []
        for pages in (False, True):
            ENG.turn_on(True)
            G.new_game(players=players, seed=487002)
            held, copies = [], []
            for k in range(40):
                SIM.advance_with_stops(1)
                if pages:
                    W.RUN["on"] = True
                    with W.page_lock():
                        PM.data_map({"flows": "off"})
                        x = (len(S.stats), len(S.ledger), len(S.economy))
                        held.append([q for q in ST.PAGE_COPY_PARTS if S.holds(q)])
                        copies.append(sorted(ST.PAGE_COPIES))
                    W.RUN["on"] = False
            if pages:
                check("487: the large parts a page reads while the clock runs are copies Python does not hold (%s)" % copies[-1],
                      not any(held) and "stats" in copies[-1] and "ledger" in copies[-1])
            SIM.advance_with_stops(1)
            if pages:
                check("487: the copies are dropped when the engine plays the next day", not ST.PAGE_COPIES)
            marks.append(_parts_mark())
        diff = [q for q in marks[0] if marks[0][q] != marks[1][q]]
        check("487: a game whose pages read it between days comes out the same as one nobody looked at (%s)" % (", ".join(diff) or "every part"),
              not diff)
    finally:
        W.RUN["on"] = run_was
        WK.FORCE = force_was
        ENG.turn_on(was)


def build94_checks():
    """build 94: to-do 486 (Richard 28 Nov 2026): hand down. An order that would buy a new aircraft of a type another
    order is trading in keeps that aircraft instead, and on its replacement's delivery it takes the new one's place"""
    print("Build 94: hand down")
    from airlinesim import policyfleet as POLF, rights as RT, fleet as FL, policy as POL
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    p = "P1"
    S.players[p]["Cash"] = 5e6
    a1 = A.aircraft_of(p)[0]["Id"]
    a2 = FL.create_aircraft(p, "DC-3", [0, 100, 0], U.current_date(), "NYC", "")
    for c in ("BOS", "WAS"):
        RT.grant_rights(p, c, 0.0, U.current_date(), U.current_date())
    r1 = A.create_route(p, ["NYC", "BOS"], "Periodic", "")
    r2 = A.create_route(p, ["NYC", "WAS"], "Periodic", "")
    A.process_queue()
    r1, r2 = [r["Id"] for r in A.routes_of(p)][:2]
    A.assign_route(p, a1, r1)
    A.assign_route(p, a2, r2)
    A.process_queue()
    res1 = POLF.order_replacement(p, a1, "DC-4", r1)
    A.process_queue()
    n0, c0 = A.fleet_count(p), POL.role_counts(p)
    cash0 = S.players[p]["Cash"]
    res2 = POLF.order_replacement(p, a2, "DC-3", r2)
    q = A.queued_actions(p, "BuyAircraft")
    hd = S.players[p].get("PolicyHandDown", [])
    check("486: Replace wanting a new DC-3 while another order trades a DC-3 in buys none: that DC-3 is kept for it, the "
          "saving said (%s)" % res2,
          res1.startswith("Queued") and res2.startswith("Queued: no new DC-3: DC-3 %s, which a new DC-4 replaces" % a1)
          and "saves about" in res2 and not q and len(hd) == 1 and hd[0]["Donor"] == a1 and hd[0]["Sell"] == a2
          and S.players[p]["Cash"] == cash0)
    check("486: the fleet is counted as it will be (the kept one stays, the one it is for goes)",
          A.fleet_count(p) == n0 and POL.role_counts(p) == c0 and a2 in A._trade_ins(p) and a1 not in A._trade_ins(p))
    check("486: neither is offered again: the kept one is no donor twice, the one it is for no trade-in twice",
          POLF.hand_down_donor(p, "DC-3") is None and not FL._trade_in_ok(p, a2))
    oid = next(o["Id"] for o in A.orders_of(p) if o.get("TradeIn") == a1)
    S.orders[oid]["Delivery"] = U.current_month_index()
    A.deliver_orders(U.current_month_index())
    POLF.replacements(p)
    POLF.tidy_hand_downs(p)
    A.process_queue()
    new = next((a for a in A.aircraft_of(p) if a["Type"] == "DC-4"), None)
    k1 = S.aircraft.get(a1)
    check("486: when the new DC-4 arrives it takes the kept DC-3's route, the kept one goes to the route of the one it was "
          "for, and that one is sold",
          new is not None and new["Route"] == r1 and k1 is not None and k1["Owner"] == p and
          (k1["Route"] == r2 or any(x["Args"].get("Route") == r2 for x in A.queued_actions(p, "AssignRoute")))
          and (a2 not in S.aircraft or S.aircraft[a2]["Owner"] != p) and not S.players[p].get("PolicyHandDown"))
    # an aircraft with less than MinYearsLeft of its life left is not handed down; a cancelled replacement forgets it
    a3 = FL.create_aircraft(p, "DC-3", [0, 100, 0], U.current_date(), "NYC", "")
    a4 = FL.create_aircraft(p, "DC-3", [0, 100, 0], U.current_date(), "NYC", "")
    POLF.order_replacement(p, a3, "DC-4", r1)
    A.process_queue()
    S.aircraft[a3]["Purchased"] = [U.current_date()[0] - D.useful_life("DC-3") + 4, 1, 1]
    old_none = POLF.hand_down_donor(p, "DC-3") is None
    S.aircraft[a3]["Purchased"] = list(U.current_date())
    res4 = POLF.order_mix(p, a4, "DC-3")
    mix_words = "flies where it adds most, and DC-3 %s is sold then" % a4 in res4
    oid3 = next(o["Id"] for o in A.orders_of(p) if o.get("TradeIn") == a3)
    A.cancel_order(p, oid3)
    A.process_queue()
    POLF.replacements(p)
    POLF.tidy_hand_downs(p)
    check("486: none with fewer than MinYearsLeft (5) years of life left; for Mix the kept one flies where it adds most; "
          "a hand-down whose replacement is cancelled is forgotten",
          old_none and mix_words and not S.players[p].get("PolicyHandDown") and a4 not in A._trade_ins(p))
    S.config["HandDown"] = {"On": False, "MinYearsLeft": 5}
    POLF.order_replacement(p, a3, "DC-4", r1)
    A.process_queue()
    check("486: HandDown.On false buys as before", POLF.hand_down("P1", "Spend", "DC-3") is None)
    S.config["HandDown"] = {"On": True, "MinYearsLeft": 5}


def build93_checks():
    """build 93: to-do 484 (Richard 27 Nov 2026): every policy tries the pairs of its airline's route studies first,
    in places on the shortlist (never a longer one); the order Buy route studies (RouteStudy) buys them"""
    print("Build 93: policies use route studies")
    from airlinesim import advice as ADV, market as MK, rights as RT, policy as POL
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    ADV.set_on(False)   # the tests play with Route advice on (above); this group with it off, as a new game
    check("484: the computers' Autopilot and the Computer policy buy route studies",
          POL.mode("P2", "RouteStudy") == "act"
          and "RouteStudy act" in POL.PRESET_SPECS["Simple"][1] and "RouteStudy act" in POL.PRESET_SPECS["Autopilot"][1])
    pairs = [(a, b) for a in ("NYC", "BOS", "CHI", "WAS", "PHL", "DTT") for b in ("MIA", "ATL", "NOR", "PIT", "CLE")
             if a in D.airport_codes() and b in D.airport_codes()]
    plain = ADV.shortlist(pairs, 4, p="P1")
    last = [x for x in pairs if x not in plain][-1]
    pl = S.players["P1"]
    pl["RouteStudies"] = [{"No": 1, "Date": list(U.current_date()), "Cost": 5000.0, "Type": None,
                           "Rows": [{"Pair": "%s-%s" % (last[1], last[0]), "Profit": 1000.0},
                                    {"Pair": "%s-%s" % plain[0], "Profit": -5.0}]}]
    with_study = ADV.shortlist(pairs, 4, p="P1")
    check("484: a pair a route study found profitable takes the first place on the shortlist, which stays as long; one "
          "it found losing gets no place for that",
          len(with_study) == 4 and with_study[0] == last and with_study[1:] == plain[:3] and ADV.shortlist(pairs, 4) == plain)
    pl["RouteStudies"][0]["Date"] = [U.current_date()[0] - 2, U.current_date()[1], 1]
    check("484: a route study older than StudyMonths (24) no longer counts", ADV.shortlist(pairs, 4, p="P1") == plain)
    pl["RouteStudies"] = []
    check("484: the order is in the Policy page's list, with its three settings",
          [o["Key"] for o in POL.ORDERS].count("RouteStudy") == 1
          and [x[0] for x in next(o for o in POL.ORDERS if o["Key"] == "RouteStudy")["Settings"]] ==
          ["EveryMonths", "MinAirports", "MaxShare"])
    check("484: the policy text takes it", starts(POL.set_policy_text("P1", "RouteStudy act every_months=6 min_airports=2"),
                                                  "Policy"))
    POL.route_study("P1")
    none_yet = MK.route_studies("P1") == []
    for c in ("BOS", "WAS"):
        RT.grant_rights("P1", c, 0.0, U.current_date(), U.current_date())
    cash0 = pl["Cash"]
    POL.route_study("P1")
    one = MK.route_studies("P1")
    check("484: Buy route studies buys one on the 1st of a month once the airline holds min_airports airports, at a "
          "detailed study's price, and logs why",
          none_yet and U.current_date()[2] == 1 and len(one) == 1 and abs(cash0 - pl["Cash"] - MK.cost("detailed")) < 1
          and any(d["Order"] == "RouteStudy" for d in pl.get("DecisionLog", [])))
    POL.route_study("P1")
    check("484: not a second one before every_months", len(MK.route_studies("P1")) == len(one))
    ADV.set_on(True)
    POL.set_policy_text("P1", "RouteStudy act every_months=1 min_airports=2")
    pl["RouteStudies"] = []
    pl.pop("RouteStudy", None)
    POL.route_study("P1")
    check("484: none with Route advice on", MK.route_studies("P1") == [])
    ADV.set_on(False)
    POL.set_policy_text("P1", "RouteStudy suggest every_months=1 min_airports=2")
    POL.route_study("P1")
    sug = [x for x in POL.suggestions("P1") if x["Order"] == "RouteStudy"]
    res = POL.accept_suggestion("P1", sug[0]["Id"]) if sug else ""
    check("484: suggest proposes it and OK buys it", len(sug) == 1 and res.startswith("Route study bought")
          and len(MK.route_studies("P1")) == 1)
    ADV.set_on(True)


def build91_checks():
    """build 91: to-do 476 (Richard 27 Nov 2026): when a route is being created, the first name suggested is its airports in
    order (NYC-GOH-LON-GOH), and the browser's list of names typed before is off"""
    print("Build 91: route name suggestion")
    from airlinesim import web as W
    from airlinesim.views import routes as VR
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    W.UI["player"] = "P1"
    page = W.page_routes({})
    check("476: the Create a route form suggests the airports in order as the name, and only that",
          'list="rtnames" autocomplete="off"' in page and '<datalist id="rtnames"></datalist>' in page
          and VR.ROUTE_NAME_JS in page and "s.join('-')" in VR.ROUTE_NAME_JS)
    # to-do 477 (Richard 27 Nov 2026: "I want to regenerate the route outlook ... [Hide] seems to have no effect")
    from airlinesim.pages import routes as PRT
    from airlinesim import rights as RT
    two = [c for c in ("BOS", "CHI", "WAS") if c in D.airport_codes()][0]
    RT.grant_rights("P1", two, 0.0, U.current_date(), U.current_date())
    A.create_route("P1", ["NYC", two], "Periodic", "")
    A.process_queue()
    os.environ["ASIM_OUTLOOK_ALWAYS"] = "0"
    try:
        W.remembered_query("routes", "outlook=1")
        shown = W.page_routes({"outlook": "1"})
        hide = VR.hide_href("")
        back = W.page_routes({k: v[0] for k, v in __import__("urllib.parse", fromlist=["x"]).parse_qs(
            W.remembered_query("routes", hide.split("?", 1)[1])).items()})
        again_back = W.page_routes({k: v[0] for k, v in __import__("urllib.parse", fromlist=["x"]).parse_qs(
            W.remembered_query("routes", "")).items()})
    finally:
        os.environ["ASIM_OUTLOOK_ALWAYS"] = "1"
    check("477: Hide shows the Routes page without the Route outlook, also when the page is opened again with no address "
          "after it", 'href="/routes?outlook=0"' in shown and "Show the Route outlook" in back and "Show the Route outlook" in again_back)
    W.UI["player"] = "P1"
    PRT.OUTLOOK_KEPT["P1"] = ("old", {}, [1946, 1, 1])
    msg = W.do_action({"do": "outlook_again"})
    check("477: Work it out again is under the Route outlook and works it out afresh (%s)" % msg,
          'value="outlook_again"' in shown and "Work it out again" in shown and "P1" not in PRT.OUTLOOK_KEPT
          and "worked out again" in msg)
    # to-do 478 (Richard 27 Nov 2026): the Dashboard's own window sends page buttons to the game's window
    js = W.JS
    check("478: in the Dashboard's window, page links, page keys and Find go to the game's window; the game's Dashboard "
          "link goes to the Dashboard's window while it is open",
          "MAINWIN = 'asimMain'" in js and "window.open(u.href, MAINWIN)" in js and "window.open('', DASHWIN)" in js
          and "window.asGo(pk.href)" in js and "window.asGo(it.Url)" in js and "asimDashAlive" in js
          and "DASHWIN = '%s'" % __import__("airlinesim.pages.dashboard", fromlist=["x"]).WINDOW_NAME in js
          and "location.href = pk.href" not in js and W.JS in W.page_routes({})
          and "window.top.name === 'asimDashboard'" in W.EMBED_JS and "window.open(a.href, 'asimMain')" in W.EMBED_JS)
    _todo481_hand_loss(check)
    # to-do 479 (Richard 27 Nov 2026: the Dashboard's own window kept the date it was opened on)
    st = W.run_state()
    from airlinesim.views import dashboard as VD
    check("479: the clock's state gives the game's date and Cash available, and the Dashboard keeps its top bar by them",
          st["today"] == U.date_string(SIM.game_date()) and 'class="cashbox"' in (st["cash_html"] or "")
          and "topbar(st)" in VD.DASH_JS and "header .cashbox" in VD.DASH_JS)
    check("479: a button pressed in a Dashboard panel comes back to the panel",
          W.embed_back("/routes?outlook=1", "http://x/routes?embed=1") == "/routes?outlook=1&embed=1"
          and W.embed_back("/fleet#assign", "http://x/fleet?embed=1") == "/fleet?embed=1#assign"
          and W.embed_back("/routes", "http://x/routes") == "/routes"
          and W.embed_back("/routes?embed=1", "http://x/routes?embed=1") == "/routes?embed=1")
    # to-do 482 (Richard 27 Nov 2026: the clock started in the Dashboard's window; the game's window still showed the
    # day before, and the other way round)
    pg = W.page_routes({})
    on0 = W.RUN["on"]
    try:
        W.RUN["on"] = True
        drawn_running = W.day_drawn()
    finally:
        W.RUN["on"] = on0
    # Richard's log (27 Nov 2026): the All airlines report failed while the clock ran (an order delivered as it read them)
    import inspect
    o = {"Id": "ORX", "Type": next(iter(S.orders.values()))["Type"] if S.orders else "DC-3", "Player": "P1", "Price": 1000.0}
    check("a page that reads the orders while the airlines play does not need the order still to be there, and a page "
          "drawn while the clock runs is drawn again before it counts as a problem",
          A.order_cancel_value(o) <= 1000.0 and "ORX" not in S.orders
          and "order_cancel_value(o) for o in A.orders_of(p)" in inspect.getsource(SIM.net_worth_parts)
          and "if k == 2 or not RUN[\"on\"]:" in inspect.getsource(W.Handler.serve_get)
          and 'UI.get("status") == VIEW_PROBLEM' in inspect.getsource(W.Handler.serve_get)
          and "This panel could not be drawn" in inspect.getsource(W.Handler.serve_get))
    # the clock's state is told without reading the game while the clock or a page has it (the C++ engine's parts)
    held = threading.Event(); done = threading.Event()
    def _hold():
        with W.LOCK:
            held.set(); done.wait(10)
    th = threading.Thread(target=_hold, daemon=True); th.start(); held.wait(5)
    got = {}
    def _ask():
        got["st"] = W.run_state()
    th2 = threading.Thread(target=_ask, daemon=True); th2.start(); th2.join(5)
    done.set(); th.join(5)
    check("the clock's state answers at once, without reading the game, while someone else has the game",
          "st" in got and got["st"]["today"] and "LOCK.acquire(blocking=False)" in inspect.getsource(W.run_state))
    check("482: every page drawn with the clock stopped carries its date and is drawn again when the game moves on in "
          "another window; the Dashboard when the clock starts there",
          'data-day="%s"' % U.date_string(SIM.game_date()) in pg and drawn_running == ""
          and "var dayPoll" in W.JS and "The game has moved on in another window" in W.JS
          and "onDash = location.pathname === '/dashboard'" in W.JS and "!(st.on || (!onDash && st.today !== dayDrawn))" in W.JS)


def _todo481_hand_loss(check):
    """to-do 481 (Richard 27 Nov 2026): a route made by hand that loses badly is named on every page, with why the policy
    leaves it"""
    from airlinesim import web as W
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    W.UI["player"] = "P1"
    from airlinesim import rights as RT
    two = [c for c in ("BOS", "CHI", "WAS") if c in D.airport_codes()][0]
    RT.grant_rights("P1", two, 0.0, U.current_date(), U.current_date())
    A.create_route("P1", ["NYC", two], "Periodic", "")
    A.process_queue()
    rid = [r["Id"] for r in A.routes_of("P1")][0]
    S.routes[rid]["PolicyLosing"] = {"Months": 3, "Last": -50000.0, "Day": U.current_day()}
    S.routes[rid]["KeepLast"] = True        # to-do 533: the policy keeps it only while Keep last is on
    old = RP.route_summary_report
    try:
        RP.route_summary_report = lambda p, period="LastMonth": [{"Route": rid, "Profit": -40000.0, "Revenue": 100000.0, "Aircraft": 2}]
        W._HAND_LOSS_MEMO.clear()
        bad = W.page_game({})
        RP.route_summary_report = lambda p, period="LastMonth": [{"Route": rid, "Profit": -10000.0, "Revenue": 100000.0, "Aircraft": 2}]
        W._HAND_LOSS_MEMO.clear()
        mild = W.page_game({})
    finally:
        RP.route_summary_report = old
        W._HAND_LOSS_MEMO.clear()
    check("481/533: a route with Keep last on losing a quarter of its revenue or more, 2 months or more in a row, is named on "
          "every page with why the policy keeps it; a smaller loss is not",
          ("Route %s (NYC-%s) loses badly, and your policy keeps its last aircraft" % (rid, two)) in bad and "$40,000" in bad
          and 'href="/routes#handlosing"' in bad and "loses badly" not in mild)


def build89_checks():
    """build 89 (Richard 27 Nov 2026, his 1958 and 1973 saves: two computer airlines with no aircraft sat in the game for
    twenty years): to-do 472 used aircraft from the bank, to-do 473 closing a stopped airline"""
    print("Build 89: used aircraft and stopped airlines")
    from airlinesim import usedmarket as UM, auctions as AU, web as W, taxes as TX
    from airlinesim.pages import fleet as PF
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "You", "Type": "Human"},
                                          {"Name": "Comp", "Type": "Computer"}])
    check("472/473: new games have used aircraft and the closing of stopped airlines on, and the C++ engine plays them",
          UM.on_q() and AU.close_idle_on_q() and __import__("airlinesim.cppengine", fromlist=["x"]).python_rules() == "")
    S.players["P1"]["Cash"] = S.players["P2"]["Cash"] = 5e6
    aid = A.create_aircraft("P1", "DC-3", [0, 100, 0], [1945, 1, 1], "NYC")
    S.aircraft[aid]["Paid"] = 120000.0
    v = D.aircraft_sale_value(aid)
    A.do_sell_aircraft("P1", aid)
    x = UM.offer(aid)
    check("472: an aircraft an airline sells is offered by the bank at the price it paid, with its age and layout, for 12 "
          "months", x is not None and x["Price"] == v and x["Purchased"] == [1945, 1, 1] and x["Split"] == [0, 100, 0]
          and x["Until"] == U.current_month_index() + 12)
    W.UI["player"] = "P2"
    facts = PF.data_fleet({})[0]
    page = W.page_fleet({})
    check("472: the Fleet page lists it with Buy", facts["used"]["offers"][0]["id"] == aid and "Used aircraft from the bank (1)"
          in page and 'name="used" value="%s"' % aid in page)
    cash2 = S.players["P2"]["Cash"]
    r1 = A.buy_used("P2", aid)
    r0 = A.buy_used("P3", aid)
    A.process_queue()
    mine = [a for a in A.aircraft_of("P2") if a.get("UsedPrice")]
    a2 = mine[0] if mine else {}
    check("472: the first airline to ask gets it: paid at the end of the day, idle at its home base, its age and price when "
          "new kept, the offer gone (%s)" % r1, r1.startswith("Queued") and r0.startswith("Queued") and len(mine) == 1
          and a2.get("Purchased") == [1945, 1, 1] and a2.get("Paid") == 120000.0 and a2.get("UsedPrice") == v
          and a2["Status"] == "Idle" and a2["Location"] == U.home_base("P2") and S.players["P2"]["Cash"] == cash2 - v
          and UM.offer(aid) is None and not [a for a in A.aircraft_of("P3") if a.get("UsedPrice")]
          and any("another airline bought it first" in m["Text"] for m in S.messages if m.get("Player") == "P3"))
    check("472: its sale value goes by its age, as any aircraft's; for taxes it is written off from what was paid over the "
          "life it has left", D.aircraft_sale_value(a2["Id"]) == v and TX.book_value(a2, U.current_month_index()) == v
          and abs(TX.month_depreciation(a2, U.current_month_index() + 1) * TX._span(a2)[1] - v) < 1.0)
    W.UI["player"] = "P1"
    UM.list_sold({"Id": "ACX", "Owner": "P1", "Type": "DC-3", "Split": [0, 100, 0], "Seats": [0, 21, 0],
                  "Purchased": [1945, 1, 1], "Paid": 100000.0}, 30000.0)
    UM.expire(U.current_month_index() + 12)
    check("472: an offer not taken in its 12 months is scrapped", UM.offer("ACX") is None)
    # the policy: an airline with no aircraft buys a used one when it pays
    UM.list_sold({"Id": "ACY", "Owner": "P1", "Type": "DC-3", "Split": [0, 100, 0], "Seats": [0, 21, 0],
                  "Purchased": [1945, 1, 1], "Paid": 100000.0}, 30000.0)
    from airlinesim import policyfleet as POLF
    for q in list(A.aircraft_of("P3")):
        del S.aircraft[q["Id"]]
    S.orders = {k: o for k, o in S.orders.items() if o["Player"] != "P3"}
    from airlinesim import policy as POL
    from airlinesim import rights as RT
    for c in ("CHI", "BOS", "WAS"):
        if c in D.airport_codes():
            RT.grant_rights("P3", c, 0.0, U.current_date(), U.current_date())
    day = POL._Day("P3")
    u = POLF._pick_used("P3", day, 40000.0)
    check("472: a policy that cannot pay for any new type, or has no aircraft, picks a used aircraft that adds profit",
          u is not None and u[0]["Id"] == "ACY" and u[1] > 0 and POLF._pick_used("P3", day, 20000.0) is None)
    S.economy["UsedAircraft"]["ACY"]["Seller"] = "P3"
    own = POLF._pick_used("P3", day, 40000.0)
    S.economy["UsedAircraft"]["ACY"]["Seller"] = "P1"
    keep = A.create_aircraft("P3", "DC-3", [0, 100, 0], U.current_date(), "NYC")
    has = POLF._pick_used("P3", day, 40000.0)
    del S.aircraft[keep]
    check("472: a policy buys no used aircraft its own airline sold, and none while its airline has an aircraft",
          own is None and has is None)
    S.economy["UsedAircraft"] = {}
    old = UM.on_q()
    UM.set_on(False)
    aid3 = A.create_aircraft("P1", "DC-3", [0, 100, 0], U.current_date(), "NYC")
    A.do_sell_aircraft("P1", aid3)
    check("472: with the rule off a sold aircraft leaves the game, as before build 89", UM.offer(aid3) is None)
    UM.set_on(old)
    # to-do 473: a computer airline with no aircraft for 12 months and no growth is closed; a player is told
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Comp", "Type": "Computer"}])
    for p in ("P1", "P2"):
        for q in list(A.aircraft_of(p)):
            del S.aircraft[q["Id"]]
    S.orders = {}
    S.queue = []
    mi = U.current_month_index()
    for k in range(13):
        for p in ("P1", "P2"):
            S.history.append({"Month": mi - 13 + k, "Player": p, "NetWorth": 100000.0, "Fleet": 0, "Cash": 100000.0})
    stopped = (AU.stopped_q("P2", mi), AU.stopped_q("P1", mi))
    last1 = next(h for h in reversed(S.history) if h["Player"] == "P1")
    last1["NetWorth"] = 100001.0
    grew = AU.stopped_q("P1", mi)
    last1["NetWorth"] = 100000.0
    held = list(A.held_airports("P2"))
    n0 = len(S.messages)
    AU.check_stopped_airlines(mi)
    pl = S.players["P2"]
    check("473: a computer airline with no aircraft for 12 months, none on order and no growth is closed: its cash is paid "
          "out and its landing slots go to auction; a player is told instead",
          stopped == (True, True) and grew is False and pl.get("Closed") and not U.active_player_q("P2") and pl["Cash"] == 0
          and all(any(a["Airport"] == c for a in AU.open_auctions()) for c in held if c != U.home_base("P2"))
          and U.active_player_q("P1") and any("has had no aircraft for 12 months" in m["Text"] for m in S.messages[n0:])
          and U.gone_word("P2") == "closed")
    AU.set_close_idle(False)
    check("473: with the rule off nothing is closed", not AU.close_idle_on_q())


def todo460_checks():
    """to-do 460 (Richard 24 Nov 2026: crew and maintenance costs follow history too, and the Game Admin can update the
    data, as for fuel)"""
    print("To-do 460")
    from airlinesim import datafeeds as DF
    from airlinesim import web as W
    G.new_game(home_base="NYC", players=[{"Name": "Me", "Type": "Human"}])
    pay = S.data["Labor"]
    real = {y: pay[y] / D.cpi_value(y) for y in (1948, 1978, 1995)}
    check("460: airline pay runs from 1948 to at least 2024; in real terms it rose to 1978 and fell after deregulation "
          "(1948 %.0f, 1978 %.0f, 1995 %.0f, per CPI point)" % (real[1948], real[1978], real[1995]),
          min(pay) == 1948 and max(pay) >= 2024 and real[1978] > 1.8 * real[1948] and real[1995] < 0.8 * real[1978])
    check("460: new games' crew and maintenance follow the consumer price index (Economy.LaborCosts cpi, build 87); "
          "with history, LaborShare 0.7 follows airline pay",
          not D.labor_history_q() and S.config["Economy"]["LaborCosts"] == "cpi" and S.config["Economy"]["LaborShare"] == 0.7)
    dc3, b747 = D.catalogue()["DC-3"], D.catalogue()["B747"]
    keep = S.config["Economy"].get("LaborCosts")
    try:
        S.config["Economy"]["LaborCosts"] = "cpi"
        old = (D.hourly_cost_of(dc3, 1970), D.hourly_cost_of(b747, 1990), D.hourly_cost_of(b747, 1970))
        del S.config["Economy"]["LaborCosts"]
        gone = (D.hourly_cost_of(dc3, 1970), D.labor_history_q())
        S.config["Economy"]["LaborCosts"] = "history"
        new = (D.hourly_cost_of(dc3, 1970), D.hourly_cost_of(b747, 1990), D.hourly_cost_of(b747, 1970))
    finally:
        S.config["Economy"]["LaborCosts"] = keep
    check("460: a DC-3's hour in 1970 costs more than prices alone say, as airline pay outran them ($%.0f against $%.0f); "
          "a 747's in 1990 less, as pay fell behind ($%.0f against $%.0f); the same in its price year" % (
              new[0], old[0], new[1], old[1]), new[0] > 1.3 * old[0] and new[1] < old[1] and abs(new[2] - old[2]) < 0.01)
    check("460: a game saved before build 80 (no LaborCosts) keeps the consumer price index", gone == (old[0], False))
    cfg = D.default_config()
    cfg["StartDate"] = [1987, 12, 1]
    cfg["Economy"]["LaborCosts"] = "history"
    G.new_game(config=cfg, home_base="NYC", players=[{"Name": "Me", "Type": "Human"}])
    n0 = len(S.messages)
    SIM.advance_days(31)
    told = [m["Text"] for m in S.messages[n0:] if "airline pay is" in m["Text"]]
    check("460: with airline pay followed, every airline is told each new year how it moved (%s)" % (told[:1],),
          len(told) == 1 and "1988" in told[0] and "lower than last year" in told[0])
    csv = "observation_date,X\n1987-01-01,32546\n1988-01-01,30817\n1989-01-01,.\n"
    check("460: a FRED CSV is read year by year, missing values left out",
          DF.parse_fred_csv(csv) == {1987: 32546.0, 1988: 30817.0})
    t = DF.build_labor_table({"pay_1948": {1986: 30.0, 1987: 32.0}, "pay_1987": {1987: 32.0, 1998: 40.0},
                              "pay_1998": {1998: 50.0, 1999: 55.0}})
    check("460: the three series are joined at the years they share (%s)" % t, t == {1986: 30.0, 1987: 32.0, 1998: 40.0, 1999: 44.0})
    keep_admin = W.UI.get("admin")
    keep_fetch = DF.fetch
    p = _own_sources_copy()
    try:
        W.UI["admin"] = False
        page = W.page_settings({})
        check("460: the Settings page shows airline pay and its sources; only the Game Admin updates it",
              "Historical data: airline pay" in page and 'value="labor_update"' not in page and "fred.stlouisfed.org" in page
              and W.do_action({"do": "labor_update"}).startswith("Rejected: only the Game Admin"))
        W.UI["admin"] = True
        page = W.page_settings({})
        check("460: the Game Admin sees Check links and Update airline pay for it",
              'value="labor_check"' in page and 'value="labor_update"' in page)
        r = W.do_action({"do": "labor_link", "name": "pay_1998", "url": "https://example.org/pay.csv"})
        moved = DF.sources()["LaborCost"]["Links"]["pay_1998"]
        r2 = W.do_action({"do": "labor_link", "name": "pay_1998", "url": ""})
        check("460: the Game Admin changes a link, and an empty box puts the original back",
              r.startswith("OK") and moved == "https://example.org/pay.csv"
              and DF.sources()["LaborCost"]["Links"]["pay_1998"] == DF.LABOR_LINKS["pay_1998"] and "original" in r2)
        DF.fetch = lambda url, timeout=30: (None, "no network in the tests")
        r = W.do_action({"do": "labor_update"})
        check("460: when a series cannot be read nothing is written, and the reason is given",
              r.startswith("Not updated:") and S.data["Labor"] == pay)
    finally:
        DF.fetch = keep_fetch
        W.UI["admin"] = keep_admin
        _drop_sources_copy(p)
    d = tempfile.mkdtemp(prefix="asim_json_")
    q = os.path.join(d, "x.json")
    DF.write_json(q, {"A": 1})
    DF.write_json(q, {"A": 2})
    open(os.path.join(d, "bad.json"), "w").close()
    try:
        DF._read_sources(os.path.join(d, "bad.json"))
        said = ""
    except ValueError as e:
        said = str(e)
    check("data files are written in one step (no half-written file to read), and an unreadable sources file is named",
          json.load(open(q)) == {"A": 2} and sorted(os.listdir(d)) == ["bad.json", "x.json"] and "bad.json cannot be read" in said and DF._read_sources(os.path.join(d, "none.json")) == {})
    shutil.rmtree(d, ignore_errors=True)


def _own_sources_copy():
    """a copy of data/data_sources.json for this test process alone (Richard 26 Nov 2026: with four processes on a
    network share, one process read the file while another was rewriting it), which the game then reads and writes"""
    import tempfile
    from airlinesim import datafeeds as DF
    fd, p = tempfile.mkstemp(prefix="asim_sources_", suffix=".json")
    os.close(fd)
    real = os.path.join(DF._data_dir(), DF.SOURCES_FILE)
    if os.path.exists(real):
        shutil.copyfile(real, p)
    else:
        os.remove(p)
    DF.SOURCES_PATH[0] = p
    return p


def _drop_sources_copy(p):
    from airlinesim import datafeeds as DF
    DF.SOURCES_PATH[0] = None
    if os.path.exists(p):
        os.remove(p)


def todo456_checks():
    """to-do 456 (Richard 24 Nov 2026: Other Airlines faces realistic costs and charges realistic prices, like actual market
    competition): the realistic cost rule and no giving way"""
    print("To-do 456")
    from airlinesim import otherair as OA
    cfg = D.default_config()
    cfg["StartDate"] = [1985, 1, 1]
    cfg["OtherAirlines"] = dict(cfg["OtherAirlines"], Strength=1.0)
    G.new_game(config=cfg, home_base="NYC", players=[{"Name": "Me", "Type": "Human"}])
    st = OA.settings()
    check("456: new games cost Other Airlines realistically and it does not give way (CostRule realistic, GiveWay 0, "
          "7 hours a day, at least one flight a week)",
          st["CostRule"] == "realistic" and float(st["GiveWay"]) == 0.0 and float(st["BlockHoursPerDay"]) == 7.0
          and float(st["MinFlightsPerWeek"]) == 1.0)
    ym = [1985, 6]
    tr = OA.pair_traffic("NYC", "CHI", ym)
    miles = U.distance("NYC", "CHI")
    real = OA.seat_cost(miles, 1985.4, tr)
    ideal = OA.seat_cost(miles, 1985.4)
    check("456: the realistic rule chooses a type this game has on sale (%s; on sale %s)" % (real[1], D.available_types(1985)),
          real[1] in D.available_types(1985))
    check("456: a seat costs more under the realistic rule than under the ideal one (7 hours a day, not 10): $%.2f > $%.2f"
          % (real[0], ideal[0]), real[0] > ideal[0])
    thin = OA.seat_cost(miles, 1985.4, (50.0, tr[1]))
    check("456: on a pair too thin to fill a flight a week the cost per traveller is far higher ($%.0f against $%.0f)"
          % (thin[0], real[0]), thin[0] > 3 * real[0])
    st0 = S.config["OtherAirlines"]
    rival = [["P1", [400.0, 150.0, 50.0], [0.0, 5000.0, 0.0], 40.0]]
    alone = OA.offer("NYC", "CHI", [], ym)
    beside = OA.offer("NYC", "CHI", rival, ym)
    check("456: with GiveWay 0 its seats on a pair do not fall when a game airline offers 5,000 seats there (%.0f, %.0f)"
          % (alone[2][1], beside[2][1]), abs(alone[2][1] - beside[2][1]) < 1e-6)
    st0["GiveWay"] = 1.0
    beside1 = OA.offer("NYC", "CHI", rival, ym)
    check("456: with GiveWay 1 (builds 76-77) they fall by the game airline's 5,000 (%.0f)" % beside1[2][1],
          abs(alone[2][1] - 5000.0 - beside1[2][1]) < 1e-6)
    st0["GiveWay"] = 0.0
    st0["CostRule"] = "ideal"
    OA._CACHE["cost"].clear()
    check("456: CostRule ideal gives the builds 76-77 cost whatever the traffic",
          OA.seat_cost(miles, 1985.4, tr) == OA.seat_cost(miles, 1985.4))
    st0["CostRule"] = "realistic"
    OA._CACHE["cost"].clear()


def todo436_checks():
    """to-do 436 (Richard 22 Nov 2026): the Map's circles take 1946's largest market as their standard whatever year the game
    starts in, and Map.CircleSize (Settings page) makes them all wider or narrower"""
    print("To-do 436")
    from airlinesim import settings as SET
    pat = r'class="popsize" cx="[\d.]+" cy="[\d.]+" r="([\d.]+)"'
    big = {}
    for y in (1946, 1970):
        cfg0 = D.default_config()
        cfg0["StartDate"] = [y, 1, 1]
        G.new_game(config=cfg0, players=[{"Name": "Me", "Type": "Human"}])
        big[y] = max(float(x) for x in re.findall(pat, _web.page_map({})))
    check("436: a game started in 1970 draws its largest circle wider than one started in 1946 (%.1f against %.1f px), the "
          "standard being 1946's largest market (%.0f) in both" % (big[1970], big[1946], D.circle_reference()),
          big[1970] > big[1946] * 1.3 and abs(big[1946] - 15.0) < 0.05)
    done, probs = SET.change_game({"Map.CircleSize": "2"})
    two = max(float(x) for x in re.findall(pat, _web.page_map({})))
    SET.change_game({"Map.CircleSize": "9"})
    capped = D.circle_size()
    check("436: Map.CircleSize on the Settings page makes every circle that many times as wide (%.1f px at 2), from 0.25 to 4 "
          "(9 counts as %.0f) %s" % (two, capped, done),
          abs(two - 2 * big[1970]) < 0.15 and capped == 4.0 and not probs and "Map.CircleSize" in SET.explanations())
    S.config.pop("Map", None)
    d = tempfile.mkdtemp()
    G.save_game("t436", d)
    G.load_game("t436", d)
    check("436: a game saved without the setting gets it when loaded (%s)" % S.config.get("Map"),
          S.config.get("Map") == {"CircleSize": 1.0})


def todo437_checks():
    """to-do 437 (Richard 22 Nov 2026, his 1970 save): the Route outlook counts a type that can fly the route even when it is
    no longer on sale (five B737-100s, sold 1968-1969, on NYC-CHI read "B737-100 cannot fly every leg")"""
    print("To-do 437")
    cfg0 = D.default_config()
    cfg0["StartDate"] = [1970, 1, 1]
    cfg0["Aircraft"]["Offered"] = list(cfg0["Aircraft"].get("Offered") or []) + ["B737-100", "B737-200"]
    G.new_game(config=cfg0, home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    S.players["P1"]["Cash"] = 9e6
    for ap in ("NYC", "CHI"):
        S.rights["LRT%sP1" % ap] = {"Id": "LRT%sP1" % ap, "Player": "P1", "Airport": ap, "Price": 1.0,
                                    "Purchased": [1969, 1, 1], "Effective": [1969, 1, 1]}
    A.create_route("P1", ["NYC", "CHI"])
    G.advance_days(1)
    rid = [r for r in A.routes_of("P1") if r["Airports"] == ["NYC", "CHI"]][0]["Id"]
    for _ in range(5):
        A.assign_route("P1", A.create_aircraft("P1", "B737-100", [5, 97, 11], [1969, 1, 1], "NYC"), rid)
    G.advance_days(20)
    txt = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", _web.page_routes({})))
    check("437: a route flown by B737-100s, no longer on sale in 1970, gets its most profitable number and aircraft to add, "
          "with a note that no more can be ordered (%s)" % ("B737-100 not on sale" if "B737-100" not in D.available_types(1970) else "on sale"),
          "cannot fly every leg" not in txt and re.search(r"\d+ B737-100: \$", txt) is not None
          and ("No longer on sale: the B737-100 was last on sale in 1969" in txt or "B737-100: $" in txt)
          and "B737-100" not in D.available_types(1970) and PR.can_fly_route(S.routes[rid], "B737-100")
          and not PR.can_fly_route({"Airports": ["NYC", "LAX"], "Type": "Periodic"}, "B737-100"))


def todo438_checks():
    """to-do 438 (Richard 22 Nov 2026: "Make route studies available for all types. If a type specified is no longer on sale
    AND the user has no aircraft of that type, then warn the user and ask for confirmation. However, if the user owns
    aircraft of that type, then provide the study whether or not the type is still on sale.")"""
    print("To-do 438")
    from airlinesim import market as MKT, advice as ADV
    cfg0 = D.default_config()
    cfg0["StartDate"] = [1970, 1, 1]
    cfg0["Aircraft"]["Offered"] = list(cfg0["Aircraft"].get("Offered") or []) + ["B737-100", "B737-200"]
    G.new_game(config=cfg0, home_base="NYC", players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    ADV.set_on(False)
    S.players["P1"]["Cash"] = 9e6
    for ap in ("NYC", "CHI", "BOS"):
        S.rights["LRT%sP1" % ap] = {"Id": "LRT%sP1" % ap, "Player": "P1", "Airport": ap, "Price": 1.0,
                                    "Purchased": [1969, 1, 1], "Effective": [1969, 1, 1]}
    A.create_route("P1", ["NYC", "CHI"])
    G.advance_days(1)
    rid = [r for r in A.routes_of("P1") if r["Airports"] == ["NYC", "CHI"]][0]["Id"]
    for _ in range(3):
        A.assign_route("P1", A.create_aircraft("P1", "B737-100", [5, 97, 11], [1969, 1, 1], "NYC"), rid)
    old = next(t for t in D.aircraft_type_names() if D.aircraft_type(t)["Release"] < 1970 and not D.aircraft_available_q(t, 1970)
               and t not in {a["Type"] for a in A.aircraft_of("P1")})
    check("438: every type of the game can be chosen for a route study; only a type neither on sale nor owned has a warning "
          "(%s: %s)" % (old, RP.study_type_warning("P1", old)),
          RP.study_types("P1") == D.aircraft_type_names() and "B737-100" not in D.available_types(1970)
          and RP.study_type_warning("P1", "B737-100") is None and "no longer on sale" in (RP.study_type_warning("P1", old) or ""))
    c0 = S.players["P1"]["Cash"]
    res = MKT.route_study("P1", "B737-100")
    check("438: a route study for the airline's own B737-100s is bought though the type is no longer on sale (%s)" % res,
          res.startswith("Route study bought") and S.players["P1"]["Cash"] < c0 and S.players["P1"]["RouteStudy"]["Type"] == "B737-100")
    c1 = S.players["P1"]["Cash"]
    res2 = MKT.route_study("P1", old)
    res3 = MKT.route_study("P1", old, confirmed=True)
    check("438: for a type neither on sale nor owned the study waits for a confirmation, then is bought (%s | %s)" % (res2, res3),
          res2.startswith("Rejected: not bought yet") and "no longer on sale" in res2 and res3.startswith("Route study bought")
          and S.players["P1"]["Cash"] < c1 and S.players["P1"]["RouteStudy"]["Type"] == old)
    page = _web.page_reports({"report": "Considered"})
    check("438: the page marks that type, carries its warning for the confirmation box, and asks before buying",
          'name="confirm_type"' in page and "confirm(w+" in page and re.search(r'<option value="%s"( selected)? data-warn="The %s is no longer on sale'
                                                                       % (old, old), page) is not None
          and '<option value="B737-100">B737-100 only</option>' in page)
    ok = RP.create_best_route("P1", "BOS", "CHI", "B737-100", 2)
    no = RP.create_best_route("P1", "BOS", "NYC", old, 2)
    check("438: Create on a study row makes the route for a type the airline owns, not for one it can neither order nor owns "
          "(%s | %s)" % (ok, no), ok.startswith("Queued") and no.startswith("Rejected") and "no route is made" in no)


def todo421_checks():
    """to-dos 421 and 422 (Richard 19 Nov 2026): the aircraft window shows the price paid beside the sale value, the dates
    ordered and delivered beside the age, and how the type performs with the aircraft's own results"""
    print("To-do 421")
    from airlinesim.views import windows as VW
    from airlinesim.pages import windows as PG_W
    G.new_game(players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
    A.buy_aircraft("P1", "DC-4", [0, 100, 0])
    for _ in range(7):
        SIM.advance_to_next_month()
    mine = sorted(x for x in S.aircraft if S.aircraft[x]["Owner"] == "P1")

    def facts(aid):
        return dict(re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", VW.page_aircraft_details({"aircraft": aid})))
    f0, f1 = facts(mine[0]), facts(mine[-1])
    check("421: a starting aircraft says it was not ordered and nothing was paid, with its delivery day, age and sale value (%s)" % f0,
          f0["Ordered"].startswith("not ordered") and f0["Price paid"].startswith("nothing") and f0["Delivered"] == "01 Jan 1946"
          and f0["Age"] == "7 months" and f0["Sale value now"].startswith("$"))
    check("421: an ordered aircraft shows the day ordered, the day delivered and the price paid (%s)" % f1,
          f1["Ordered"] == "01 Jan 1946" and f1["Delivered"] == "01 Jul 1946" and f1["Price paid"] == "$400,000"
          and f1["Age"] == "1 month")
    S.aircraft[mine[-1]].pop("Ordered")
    check("421: an aircraft from an older save says its order day was not recorded",
          facts(mine[-1])["Ordered"].startswith("not recorded"))
    h = VW.page_aircraft_details({"aircraft": mine[0]})
    check("422: the window shows how the type performs (role, range, speed, costs, sample legs) and the aircraft's results",
          all(x in h for x in ("How a DC-3 performs", "short haul", "1,000 miles", "180 mph", "A flying hour", "A departure",
                               "Ownership", "Legs per day at most", "This aircraft's results", "Last 12 months")))
    pf = PG_W.aircraft_performance("P1", S.aircraft[mine[0]])
    check("422: ... a leg's cost is block hours times the hourly cost plus the departure (%s)" % pf["sample_legs"],
          abs(pf["sample_legs"][0]["cost"] - (D.block_hours("DC-3", 500) * pf["hourly_cost"] + pf["departure_cost"])) < 0.02
          and pf["sample_legs"][-1]["miles"] == 1000 and pf["last_month"]["departures"] == 0)
    check("421: whole months between two days", U.whole_months_between([1946, 1, 15], [1946, 3, 14]) == 1
          and U.whole_months_between([1946, 1, 15], [1947, 3, 15]) == 14)


def roadtrip_checks():
    """road trips (Richard 19 Nov 2026; goal-test round 160): after a restart the Way to play page offers the game saved
    last, and any other save in the same box, newest first"""
    print("Road trips")
    from airlinesim import saveload as SL, web as W
    from airlinesim.views import way as VWY
    names = ("RoadTrip_old", "RoadTrip_new")
    try:
        G.new_game(players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        SIM.advance_to_next_month()
        SL.save_game(names[0])
        SIM.advance_to_next_month()
        SL.save_game(names[1])
        for part in SL.STATE_PARTS:
            os.utime(SL.save_file_name(None, names[0], part), (1e9, 1e9))
        W.note_last_game()
        check("road trip: the game saved last is the one offered (%s)" % W.LAST_LEFT.get("name"), W.LAST_LEFT.get("name") == names[1])
        G.new_game(players=[{"Name": "Me", "Type": "Human"}, {"Name": "Two", "Type": "Inactive"}])
        W.do_action({"do": "set_way", "way": "enhanced"})
        h = VWY.page_way({"start": "1"})
        check("road trip: the offer lists every save, the newest first (round 160)",
              'name="resume"' in h and h.index('value="%s"' % names[1]) < h.index('value="%s"' % names[0]))
        r = W.do_action({"do": "set_way", "way": "enhanced", "resume": names[0]})
        check("road trip: Go on with another save chosen in the box loads it (%s)" % r[-60:],
              "Loaded " + names[0] in r and U.current_date()[:2] == [1946, 2])
    finally:
        for n in names:
            for part in SL.STATE_PARTS:
                try:
                    os.remove(SL.save_file_name(None, n, part))
                except OSError:
                    pass
        W.LAST_LEFT.clear()
        W.do_action({"do": "set_way", "way": "analytical"})   # as before this group: later groups use every page


def build75s_checks():
    """build 75s (Richard 20 Nov 2026): an order on the Fleet page names the aircraft it replaces and the route the new one
    joins, both at once; the replacement takes its place the day it is delivered, so the clock does not stop for it"""
    print("Build 75s")
    W = _web
    G.new_game()
    S.players["P1"]["Cash"] = 9e6
    for cd in ("CHI", "BOS", "WAS"):
        S.rights["LRT" + cd + "P1"] = {"Id": "LRT" + cd + "P1", "Player": "P1", "Airport": cd, "Price": 1.0,
                                       "Purchased": [1945, 1, 1], "Effective": [1945, 1, 1]}
    olds = [A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 6, 1], U.home_base()) for _ in range(3)]
    A.create_route("P1", [U.home_base(), "CHI"])
    A.create_route("P1", [U.home_base(), "BOS"])
    G.advance_days(1)
    r1, r2 = sorted(r["Id"] for r in A.routes_of("P1"))
    for aid in olds:
        A.assign_route("P1", aid, r1)
    G.advance_days(1)
    lead = D.aircraft_type("DC-3").get("LeadMonths", 0)
    D.aircraft_type("DC-3")["LeadMonths"] = 1
    try:
        both = W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": olds[0], "route": r2, "f": "10", "e": "80", "c": "10"})
        same = W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": olds[1], "route": r1, "f": "10", "e": "80", "c": "10"})
        plain = W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": olds[2], "f": "10", "e": "80", "c": "10"})
        check("75s: an order may name both the aircraft it replaces and the route the new one joins (another route, or the "
              "old one's)", both.startswith("Queued") and "joins route %s" % r2 in both and "takes the place of DC-3 %s" % olds[0] in both
              and same.startswith("Queued") and "takes the place of DC-3 %s on route %s" % (olds[1], r1) in same
              and plain.startswith("Queued"))
        G.advance_days(1)
        os = {o["TradeIn"]: o for o in A.orders_of("P1")}
        check("75s: the On order list shows the chosen route, and for an order with none the old one's route",
              os[olds[0]].get("Route") == r2 and not os[olds[2]].get("Route")
              and "the route of %s then" % olds[2] in W.page_fleet({}))
        msgs = []
        for _ in range(3):
            msgs.append(SIM.advance_with_stops("month"))
            if not any(o.get("TradeIn") for o in A.orders_of("P1")):
                break
        G.advance_days(1)
        new = {a["Tag"]: a for a in A.aircraft_of("P1") if str(a.get("Tag", "")).startswith("Hand|")}
        check("75s: on delivery each replacement joins its route at once (the chosen one, else the old one's), the old ones are "
              "sold, and the clock does not stop for an aircraft with no route",
              len(new) == 3 and new["Hand|" + olds[0]]["Route"] == r2 and new["Hand|" + olds[1]]["Route"] == r1
              and new["Hand|" + olds[2]]["Route"] == r1 and not any(A.owns_aircraft_q("P1", x) for x in olds)
              and not any("delivered with no route" in m for m in msgs) and not S.players["P1"].get("PolicyReplace"))
        # a replacement the player puts on a route by hand before it is settled keeps that route, and the old one is sold
        x = A.create_aircraft("P1", "DC-3", [10, 80, 10], [1940, 6, 1], U.home_base())
        A.assign_route("P1", x, r1)
        G.advance_days(1)
        W.do_action({"do": "buy_aircraft", "type": "DC-3", "trade_in": x, "f": "10", "e": "80", "c": "10"})
        G.advance_days(1)
        e = S.players["P1"]["PolicyReplace"][0]
        y = A.create_aircraft("P1", "DC-3", [10, 80, 10], U.current_date(), U.home_base(), e["Tag"])
        for o in [o for o in A.orders_of("P1") if o.get("TradeIn") == x]:
            del S.orders[o["Id"]]
        A.assign_route("P1", y, r2)
        G.advance_days(1)
        check("75s: a replacement put on a route by hand keeps it, and the aircraft it replaces is sold",
              S.aircraft[y]["Route"] == r2 and not A.owns_aircraft_q("P1", x) and not S.players["P1"].get("PolicyReplace"))
    finally:
        D.aircraft_type("DC-3")["LeadMonths"] = lead


def build75t_checks():
    """build 75t (Richard 20 Nov 2026, a game to share): the box beside the clock buttons plays days, weeks, months or
    years; months and years are calendar ones, to the same day of the month"""
    print("Build 75t")
    W = _web
    check("75t: weeks are 7 days, months and years run to the same day of the month (or the month's last day)",
          U.run_length_days(2, "weeks", [1946, 1, 1]) == 14 and U.run_length_days(3, "months", [1946, 1, 15]) == 90
          and U.run_length_days(1, "months", [1948, 1, 31]) == 29 and U.run_length_days(1, "years", [1948, 2, 29]) == 365
          and U.run_length_days(5, "days", [1946, 1, 1]) == 5)
    G.new_game()
    keep = (W.UI.get("ndays"), W.UI.get("nunit"))
    try:
        d0 = list(SIM.game_date())
        W.do_action({"do": "advance", "days": "n", "n": "1", "unit": "months"})
        d1 = list(SIM.game_date())
        html = W.page_fleet({})
        check("75t: Play with 1 month plays to the same day next month, and the box keeps 1 and months for the next time",
              U.days_from_civil(d1) - U.days_from_civil(d0) == U.run_length_days(1, "months", d0)
              and W.UI.get("ndays") == 1 and W.UI.get("nunit") == "months"
              and 'name="unit"' in html and '<option value="months" selected' in html and ">Play</button>" in html)
        check("75t: the run's name says the length asked and the days it is; the API lists the unit field",
              W.run_label(92, W.run_words({"days": "n", "n": "3", "unit": "months"})) == "3 months (92 days)"
              and W.run_label(30, W.run_words({"days": "n", "n": "30"})) == "30 days"
              and "unit" in __import__("airlinesim.api", fromlist=["ACTIONS"]).ACTIONS["advance"]["fields"])
    finally:
        W.UI["ndays"], W.UI["nunit"] = keep[0] or 30, keep[1] or "days"


def build75u_checks():
    """build 75u (speed, Richard 20 Nov 2026): Flow mode settling a month at once pays fares as the departures fly and takes
    them back when the month is settled, so cash does not fall below zero for weeks (Rescue sold aircraft)"""
    print("Build 75u")
    from airlinesim.flow import mode as FM
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=11, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    for _ in range(3):
        G.advance_to_next_month()
    S.config["PassengersBy"] = "flow"
    S.config["FlowPeriod"] = "month"
    S.config["FlowDecisions"] = "one"
    S.config["Debug"] = True
    DBG.save_dir["dir"] = DEBUG_DIR
    DBG.pending["text"] = None
    try:
        G.advance_to_next_month()
        n0 = len(S.ledger)
        flying = {a["Owner"] for a in S.aircraft.values() if a["Route"]}
        SIM.advance_with_stops(10)
        mid = [x for x in S.ledger[n0:] if x["Category"] == "FareAdvance" and x["Amount"] > 0]
        paid = {p: sum(x["Amount"] for x in mid if x["Player"] == p) for p in flying}
        check("75u: in a month settled at once, each flying airline is paid fares as its departures fly (%s)" % ", ".join(
              "%s $%.0f" % (p, v) for p, v in sorted(paid.items())), flying and all(v > 0 for v in paid.values()))
        G.advance_to_next_month()
        m = U.current_month_index() - 1
        net = {}
        for x in S.ledger:
            if x["Category"] == "FareAdvance" and U.month_index(x["Date"]) == m:
                net[x["Player"]] = net.get(x["Player"], 0.0) + x["Amount"]
        check("75u: the advances are taken back when the month is settled, and the month passes the Debug checks",
              net and all(abs(v) < 0.005 for v in net.values()) and DBG.pending["text"] is None)
        st = RP.monthly_statement(sorted(flying)[0], m)
        check("75u: a month's advances, netted to nothing, are not a line of the monthly statement",
              "Fares paid as flown, not yet settled" not in str(st))
        check("75u: a Flow month tries two fares in each estimate, a Flow week five", PR.fare_tries() == PR.FARE_TRIES_MONTHLY)
        if hasattr(os, "fork"):
            force0 = WK.FORCE
            WK.FORCE = True
            S.config["FlowDecisions"] = "split"      # build 75w: by the month the default is one process
            try:
                G.advance_to_next_month()
                ss = FM.LAST["nw"]["StartShares"]
                check("75u: under the weekly split a month settled at once takes each week's shares, weighted by their days",
                      isinstance(ss, list) and len(ss) >= 4 and abs(sum(w for w, _ in ss) - 1.0) < 1e-9)
            finally:
                WK.FORCE = force0
                S.config["FlowDecisions"] = "one"
    finally:
        S.config["Debug"] = False
        S.config["PassengersBy"] = "day"
        S.config["FlowPeriod"] = "week"
        del S.config["FlowDecisions"]


def build75v_checks():
    """build 75v (Richard's 2-c, 20 Nov 2026): the Map as a two-way network graph: an arrow for each direction of each leg,
    as wide as its travellers per week, from last month as flown, the coming month as the flow model solves it, or Flow
    mode's last period settled; the same facts on /api/page/map"""
    print("Build 75v")
    from airlinesim import flow as FL
    from airlinesim.pages.map import data_map
    from airlinesim.views.map import page_map
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=12, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    for _ in range(2):
        G.advance_to_next_month()
    v = FL.leg_flows("flown")
    legs = [g for g in v["Legs"] if g["Travellers"] > 0] if v else []
    check("75v: last month as flown gives travellers and seats on each leg (%d legs, %.0f travellers)" % (
          len(legs), sum(g["Travellers"] for g in legs)),
          legs and all(g["Seats"] >= g["Travellers"] - 0.01 and g["Leg"] is not None for g in legs) and v["Days"] in (28, 29, 30, 31))
    f, _ = data_map({"flows": "flown", "flowsby": "pair", "cf": "1"})
    fl = f["flows"]
    want = sum(g["Travellers"] for g in v["Legs"]) * 7.0 / v["Days"]
    pairs = {(a["from"], a["to"]) for a in fl["arrows"]}
    check("75v: by airport pair one arrow each way, the travellers per week adding up to the month's (%.0f)" % want,
          fl["arrows"] and len(pairs) == len(fl["arrows"]) and abs(fl["total_travellers"] - want) < 0.01 * want + 1
          and all((b, a) in pairs for a, b in pairs))
    fr, _ = data_map({"flows": "flown", "flowsby": "route", "cf": "1"})
    ar = fr["flows"]["arrows"]
    same = all(a["other_way"] is None or any(b["from"] == a["to"] and b["to"] == a["from"] and b["routes"][0]["id"] == a["routes"][0]["id"]
                                             and abs(b["travellers"] - a["other_way"]) < 1e-6 for b in ar) for a in ar)
    check("75v: by route each route's legs are their own arrows, the other way being the same route's",
          len(ar) >= len(fl["arrows"]) and all(len(a["routes"]) == 1 for a in ar) and same)
    fc, _ = data_map({"flows": "coming", "cf": "1"})
    check("75v: the coming month as the flow model solves it now, in a game settled day by day (%.0f travellers per week)" % (
          fc["flows"].get("total_travellers", 0)), fc["flows"]["arrows"] and fc["flows"]["note"] is None)
    fs, _ = data_map({"flows": "settled", "cf": "1"})
    check("75v: Flow mode's last period, asked for outside Flow mode, says why there is nothing to draw",
          not fs["flows"]["arrows"] and "Flow mode" in (fs["flows"]["note"] or ""))
    S.config["PassengersBy"] = "flow"
    S.config["FlowDecisions"] = "one"
    try:
        SIM.advance_with_stops(8)
        ft, _ = data_map({"flows": "settled", "cf": "1"})
        n = len(ft["flows"]["arrows"])
        hp = page_map({"flows": "settled", "flowsby": "pair", "cf": "1"})
        check("75v: in Flow mode the last period settled is drawn: one arrow and arrowhead for each direction of each leg (%d), "
              "the line above the map and the table under it" % n,
              n > 0 and hp.count('<g class="flow">') == n and 'id="flowlayer"' in hp and 'id="mapflowhead"' in hp
              and 'id="mapflows"' in hp and 'name="flows"' in hp and 'name="flowsby"' in hp and "travellers per week" in hp)
        off = page_map({"cf": "1"})
        check("75v: with Flows off the map draws no arrows", 'id="flowlayer"' not in off and '<p id="mapflowhead" hidden>' in off)
    finally:
        S.config["PassengersBy"] = "day"
        del S.config["FlowDecisions"]


def build75w_checks():
    """build 75w (Richard's choice 2, 20 Nov 2026): Flow mode settled by the month decides in one process by default; by
    the week it stays as the weekly split; a choice made on the Game page holds"""
    print("Build 75w")
    from airlinesim.flow import mode as FM
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=13, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    try:
        # build 75x: the Game page sends every switch at once; "auto" (the default) is a choice of its own
        FM.set_mode(mode="flow", period="week", decisions="auto")
        week = FM.decisions_kind()
        FM.set_mode(mode="flow", period="month", decisions="auto")
        month = FM.decisions_kind()
        check("75w/75z: Flow mode decides in one process by the week (%s) and by the month (%s), switching "
              "the period on the Game page" % (week, month), week == "one" and month == "one" and "FlowDecisions" not in S.config)
        FM.set_mode(mode="flow", period="month", decisions="split")
        kept = FM.decisions_kind()
        FM.set_mode(mode="flow", period="week", decisions="split")
        FM.set_mode(mode="flow", period="month", decisions="split")
        held = FM.decisions_kind()
        FM.set_mode(mode="flow", period="month", decisions="auto")
        check("75w/75x: a choice of decisions made on the Game page holds whatever the period, and 'the default' drops it",
              kept == "split" and held == "split" and FM.decisions_kind() == "one" and "FlowDecisions" not in S.config)
        hp = _web.page_game({})
        check("75w: the Game page says what the decisions are unless chosen, and that the month is a little faster",
              "the default (in one process; now" in hp and "month (a little faster, coarser)" in hp
              and 'value="auto"' in hp)
    finally:
        S.config["PassengersBy"] = "day"
        S.config["FlowPeriod"] = "week"
        S.config.pop("FlowDecisions", None)
    # Richard 20 Nov 2026: the two arrowheads of a leg apart, facing each other; filters against clutter
    from airlinesim.pages.map import data_map
    from airlinesim.views import map as VM
    (px, py), (ux, uy) = VM.flow_point([(0.0, 0.0), (50.0, 0.0), (100.0, 0.0)], VM.FLOW_HEAD_AT)
    check("75w: a flow arrow's head is a third of the way along from where it starts, pointing on (%.0f, %.0f)" % (px, py),
          abs(px - 30.0) < 1e-9 and py == 0.0 and ux == 1.0)
    G.new_game(config=cfg0, seed=14, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 4)])
    for _ in range(2):
        G.advance_to_next_month()
    f, _ = data_map({"flows": "flown", "cf": "1"})
    every = f["flows"]["arrows"]
    f1, _ = data_map({"flows": "flown", "flowtop": "1", "cf": "1"})
    hub = every[0]["from"] if every else "NYC"
    fa, _ = data_map({"flows": "flown", "flowat": hub, "cf": "1"})
    lo = f1["flows"]["left_out"]
    check("75w: Flows shows the busiest arrows only (%d of %d, the rest counted) or the legs at one airport (%s, %d)" % (
          len(f1["flows"]["arrows"]), len(every), hub, len(fa["flows"]["arrows"])),
          len(every) > 1 and f1["flows"]["arrows"] == every[:1] and lo and lo["arrows"] == len(every) - 1
          and fa["flows"]["arrows"] and all(hub in (a["from"], a["to"]) for a in fa["flows"]["arrows"])
          and len(fa["flows"]["arrows"]) == sum(1 for a in every if hub in (a["from"], a["to"])))
    hp = VM.page_map({"flows": "flown", "flowtop": "1", "cf": "1"})
    check("75w: the map's form has the Flows filters and the line above the map says what was left out",
          'name="flowtop"' in hp and 'name="flowat"' in hp and "the busiest arrow only" in hp)


def build75x_checks():
    """build 75x (goal-test round 167): Flow mode settled by the month pays each departure, as it flies, its leg's fares
    less handling; before, the whole cost was taken off (flying and fees again), so the advances came to about 40% of the
    fares and cash fell below zero late in the month"""
    print("Build 75x")
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=11, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    for _ in range(3):
        G.advance_to_next_month()
    S.config["PassengersBy"] = "flow"
    S.config["FlowPeriod"] = "month"
    try:
        G.advance_to_next_month()
        G.advance_to_next_month()
        m = U.current_month_index() - 1
        ratios = {}
        for p in sorted(S.players):
            adv = sum(x["Amount"] for x in S.ledger if x["Player"] == p and x["Category"] == "FareAdvance" and x["Amount"] > 0
                      and U.month_index(x["Date"]) == m)
            v = U.pad_stat(S.stats.get(str(m), {}).get(p + "|*|*|*|*", [0.0] * U.STAT_LENGTH))
            net = sum(v[7:10]) - v[15]
            if net > 0:
                ratios[p] = adv / net
        check("75x: a month's fare advances come close to its fares less handling (%s)" % ", ".join(
              "%s %.0f%%" % (p, 100 * r) for p, r in sorted(ratios.items())),
              ratios and all(0.75 <= r <= 1.25 for r in ratios.values()))
    finally:
        S.config["PassengersBy"] = "day"
        S.config["FlowPeriod"] = "week"


def build75y_checks():
    """build 75y (goal-test round 168, speed): the route index is frozen while a route estimate counts its connecting
    passengers, so its key is worked out once per estimate, not once per market tried (same results, faster)"""
    print("Build 75y")
    from airlinesim import pricing as PR
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=12, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 4)])
    for _ in range(12):
        G.advance_to_next_month()
    calls, inside = [0], [0]
    real_key, real_conn = PR._index_key, PR._add_connecting

    def counted():
        if inside[0]:
            calls[0] += 1
        return real_key()

    def conn(*a, **k):
        inside[0] += 1
        try:
            return real_conn(*a, **k)
        finally:
            inside[0] -= 1
    PR._index_key, PR._add_connecting = counted, conn
    n = 0
    try:
        for r in list(S.routes.values()):
            if r.get("Type") == "Periodic":
                PR.invalidate_route_index()
                PR._project(r)
                n += 1
    finally:
        PR._index_key, PR._add_connecting = real_key, real_conn
    check("75y: estimating %d routes works out the route index's key %d times while counting connections (at most once each)"
          % (n, calls[0]), n > 0 and calls[0] <= n)

def build75z_checks():
    """build 75z (Richard, 20 Nov 2026: "I would like to be able to resize the Map view for larger or smaller screens"):
    the Map page has Smaller, Larger, Fit window and Standard buttons, kept in the browser and applied to every view drawn"""
    print("Build 75z")
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=15, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    html = _web.page_map({})
    check("75z: the Map page has the map-size buttons (Smaller, Larger, Fit window, Standard) and says the size now",
          all('data-msize="%s"' % k in html for k in ("smaller", "larger", "fit", "standard")) and 'id="mapsizenow"' in html
          and "Map size on the screen:" in html)
    check("75z: the size is kept in the browser and applied again after each zoom or pan redraw",
          "localStorage.setItem(SIZEKEY" in html and "'asMapSize'" in html and "'asDashMapSize'" in html and html.count("mapSize();") >= 2 and "'mapview'" in html)
    # to-do 431 (Richard, 20 Nov 2026): the Dashboard
    d = _web.page_dashboard({})
    facts = json.loads(d.split('id="dashfacts">', 1)[1].split("</script>", 1)[0])
    urls = [c["url"] for c in facts["choices"]]
    check("431: the Dashboard starts with the Map, Net worth history and All airlines, and offers every page and report",
          [x["url"] for x in facts["defaults"]] == ["/map", "/reports?report=History", "/reports?report=Airlines"]
          and "/fleet" in urls and "/reports?report=Statement" in urls and "/dashboard" not in urls and 'id="dash"' in d)
    check("431: the panels are drawn again every N seconds or every game day, week, month, year or settling, or paused",
          all('<option value="%s">' % k in d for k in ("seconds", "day", "week", "month", "year", "settle"))
          and 'id="dashpause"' in d and facts["default_update"] == 2)
    _web.EMBED.on = True
    try:
        e = _web.page_map({"embed": "1"})
    finally:
        _web.EMBED.on = False
    check("431: a page drawn for a panel (embed=1) has its content and date but no top bar, menu or clock buttons",
          'id="routemap"' in e and 'id="embdate"' in e and "<nav" not in e and 'data-key="d"' not in e and "window.asEmbed = 1" in e)
    st = _web.run_state()
    check("431: the clock's state gives the game date as numbers and the last settling (for game-time updates)",
          st["ymd"] == list(SIM.game_date()) and isinstance(st["settled"], str) and len(st["settled"]) > 0)
    # Richard 21 Nov 2026 (goal-test rounds 170-177): one process by the week too; Improve routes every 3 months once full
    from airlinesim.flow import mode as FM
    S.config.pop("FlowDecisions", None)
    FM.set_mode(mode="flow", period="week")
    week = FM.decisions_kind()
    S.config["PassengersBy"] = "day"
    check("75z: by the week, as by the month, Flow mode decides in one process unless the Game page chooses the split (%s)"
          % week, week == "one")
    from airlinesim import fleet as FLT, policy as POL
    POL.start_with_preset("P1", "Autopilot")
    ran, real = [], (POL.current_date, FLT.fleet_full_q, A.routes_of)
    def seen(p):
        ran.append(p)
        return []
    try:
        POL.mode, mode0 = (lambda p, k: "on"), POL.mode
        A.routes_of = seen
        out = {}
        for full in (False, True):
            FLT.fleet_full_q = lambda p, f=full: f
            for mo in (2, 4):
                POL.current_date = lambda m=mo: (1955, m, 1)
                del ran[:]
                POL.improve_routes("P1")
                out[(full, mo)] = bool(ran)
    finally:
        POL.current_date, FLT.fleet_full_q, A.routes_of = real
        POL.mode = mode0
    check("75z: Improve routes acts on the 1st of every month, and once the fleet is full on the 1st of January, April, July "
          "and October only (%s)" % out, out == {(False, 2): True, (False, 4): True, (True, 2): False, (True, 4): True})
    # to-do 433 (Richard 21 Nov 2026): important tasks are swappable methods, compared by changing one name
    from airlinesim import methods as MT
    check("433: the swappable slots and their methods are listed (%s)" % ", ".join(
          "%s: %s" % (x["slot"], "/".join(m["name"] for m in x["methods"])) for x in MT.catalogue()),
          {x["slot"] for x in MT.catalogue()} >= {"airport_rank", "line_search", "path"}
          and MT.chosen("line_search") == "local" and MT.chosen("path") == "fewest_stops")
    calls = []
    @MT.method("path", "_test", "a test method that counts its calls")
    def _test_path(a, b, nodes, rng, max_stops):
        calls.append((a, b))
        return MT.get("path", "fewest_stops")(a, b, nodes, rng, max_stops)
    try:
        S.config["Methods"] = {"path": "_test"}
        line = MT.call("path", "NYC", "LAX", list(D.airport_codes()), 1000, 4)
        picked = MT.chosen("path")
        S.config["Methods"] = {"path": "no such method"}
        fallback = MT.chosen("path")
    finally:
        S.config.pop("Methods", None)
        del MT.SLOTS["path"]["Methods"]["_test"]
    check("433: a method named in the game's config is the one called, and an unknown name falls back to the default "
          "(%s, %s, %s)" % (picked, fallback, "-".join(line or [])),
          picked == "_test" and calls == [("NYC", "LAX")] and fallback == "fewest_stops" and line and line[0] == "NYC")
    # to-do 432: Expand by range rank=hub, the connectivity matrix's leading eigenvector weighted by markets
    h = MT.hub_scores(1000, 1946)
    top = sorted(h, key=lambda c: -h[c])[:3]
    check("432: at 1,000 miles in 1946 the best-connected airports are big markets near other big markets (%s)" % ", ".join(
          "%s %.2f" % (c, h[c]) for c in top), top[0] == "NYC" and max(h.values()) == 1.0 and all(v >= 0 for v in h.values()))
    G.new_game(config=cfg0, seed=16, players=[{"Name": "Me", "Type": "Human"}], home_base="NYC")
    POL.set_policy_text("P1", POL.PRESETS["Autopilot"].replace("rank=profit", "rank=hub"))
    for _ in range(2):
        G.advance_to_next_month()
    log = [x for x in S.players["P1"].get("DecisionLog", []) if x.get("Order") == "ExpandByRange"]
    why = " ".join(str(x.get("Reason", "")) for x in log)
    check("432: Expand by range with rank=hub buys the best-connected airport it can reach and says so (%d decisions)" % len(log),
          log and "best-connected airport" in why and "rank=hub" in why)
    POL.set_policy_text("P1", POL.PRESETS["Autopilot"].replace("rank=profit", "rank=hub_profit"))
    G.advance_to_next_month()
    log2 = [x for x in S.players["P1"].get("DecisionLog", []) if x.get("Order") == "ExpandByRange" and "hub_profit" in str(x.get("Reason"))]
    check("432: rank=hub_profit buys only where the best new route pays, scored by its profit times 0.5 to 1 for how well "
          "connected the airport is (%d decisions)" % len(log2),
          "hub_profit" in MT.PAYS_FIRST and "hub" not in MT.PAYS_FIRST and 0.5 <= MT.hub_factor(1000, 1946, "NYC") <= 1.0
          and all("times" in str(x["Reason"]) for x in log2))



def build76_checks():
    """build 76 (to-dos 442-444, 23 Nov 2026): the net worth charts on a logarithmic scale and in fixed 1946 dollars (443);
    city people and income from history, growth fading after the data (442); Other Airlines follows the market after
    deregulation (444)"""
    print("Build 76")
    from airlinesim.views import scales as SC
    from airlinesim.views import compare as VC
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    G.new_game(config=cfg0, seed=15, players=[{"Name": "A%d" % i, "Type": "Computer"} for i in range(1, 3)])
    for _ in range(3):
        G.advance_to_next_month()
    lin = _web.page_reports({"report": "History"})
    log = _web.page_reports({"report": "History", "scale": "log", "dollars": "1946"})
    check("443: the History report offers Scale (linear, logarithmic) and Dollars (each year's, 1946); linear and each year's by default",
          all(x in lin for x in ('name="scale"', 'name="dollars"', '<option value="log"', '<option value="1946"'))
          and SC.choice({}) == ("linear", "year") and SC.choice({"scale": "log", "dollars": "1946"}) == ("log", "1946")
          and "Drawn " not in lin.split("Net worth history", 1)[-1].split("<table", 1)[0])
    check("443: logarithmic and 1946 dollars say so under the chart and draw faint lines at each round value",
          "in 1946 dollars" in log and "on a logarithmic scale" in log and 'stroke-opacity="0.15"' in log
          and ">$100K<" in log.replace("&#36;", "$") or ">$1M<" in log.replace("&#36;", "$"))
    check("443: 1946 dollars divide by the price level of the month (1946 = 1; later years above 1)",
          abs(SC.level(1946.0) - 1.0) < 1e-9 and SC.level(1960.5) > SC.level(1950.0) > 1.0
          and SC.deflate([(1950.0, 100.0)], "1946")[0][1] < 100.0 and SC.deflate([(1950.0, 100.0)], "year") == [(1950.0, 100.0)])
    check("443: the logarithmic scale labels round values (1, 2 and 5 times powers of ten over a short range; powers alone over a long one)",
          SC.log_ticks(1e5, 1e6) == [1e5, 2e5, 5e5, 1e6] and SC.log_ticks(1e5, 1e12) == [10.0 ** e for e in range(5, 13)])
    ser = [{"Label": "A", "Color": "#000", "Symbol": "circle", "Points": [(m, v) for m, v in enumerate([100.0, -50.0, 200.0, 400.0])]}]
    html = VC.compare_chart(ser, "Net worth at each month's end", sc="log", dl="year")
    check("443: on a logarithmic scale a month at or below $0 is left out, the line broken there, and the note says how many",
          html.count("<polyline") == 2 and "1 month at or below $0 is not drawn" in html
          and SC.runs([(0, 1.0), (1, -1.0), (2, 2.0)], lambda y: y > 0) == [[(0, 1.0)], [(2, 2.0)]])
    # to-do 445: Other Airlines in the reports, labelled as estimates
    from airlinesim import otherair as OAM
    oa_rows = OAM.history_rows()
    oa_page = _web.page_reports({"report": "OtherAirlines"})
    check("445: every month that ends keeps Other Airlines' totals for the whole game (travellers counted; seats, revenue and cost estimated)",
          OAM.on_q() and len(oa_rows) == 3 and all(set(t) >= {"Passengers", "PassengerMiles", "Seats", "Revenue", "Cost"} for _, t in oa_rows)
          and all(t["Seats"] >= t["Passengers"] for _, t in oa_rows))
    check("445: the Other Airlines report shows it year by year beside the airlines in the game, each estimate labelled as one",
          "Other Airlines year by year (estimates)" in oa_page and "Its margin (estimate)" in oa_page
          and "Game airlines&#x27; margin" in oa_page.replace("&#39;", "&#x27;"))
    # to-do 442: city data from history (UN WUP 2018 people every 5 years 1950-2035; Maddison 2023 income every year
    # 1946-2022); growth fades after the data ends
    nyc, tyo = D.airport("NYC"), D.airport("TYO")
    check("442: people every 5 years 1950-2035 and income every year 1946-2022 for the cities the sources cover, each saying where it came from",
          [p[0] for p in tyo["Pop"]] == list(range(1950, 2036, 5)) and [p[0] for p in nyc["Income"]] == list(range(1946, 2023))
          and tyo["PopSource"].startswith("UN WUP 2018") and nyc["IncomeSource"].startswith("Maddison 2023")
          and all(a.get("PopSource") and a.get("IncomeSource") for a in (D.airport(c) for c in D.airport_codes())))
    pts = [[2030, 100.0], [2035, 110.0]]
    g = math.log(1.1) / 5
    check("442: after the last point a city's growth fades (half each 15 years), so it levels off instead of growing for ever",
          abs(D.pop_at(pts, 2035) - 110.0) < 1e-9 and D.pop_at(pts, 2050) < 110.0 * math.exp(g * 15)
          and D.pop_at(pts, 3000) < 110.0 * math.exp(g * 15 / math.log(2.0)) + 1e-6 and D.pop_at(pts, 2050) > D.pop_at(pts, 2040) > 110.0)
    check("442: income relative to the USA is held at its first and last years (no country overtakes the USA beyond the data)",
          D.ratio_at([[1946, 0.2], [2022, 0.8]], 2040) == 0.8 and D.ratio_at([[1946, 0.2], [2022, 0.8]], 1940) == 0.2
          and abs(D.ratio_at([[1946, 0.2], [2022, 0.8]], 1984) - 0.4) < 1e-9)
    gr = 1 + D.cfg("Economy", "USRealGrowth")
    check("442: the USA's own income follows Maddison to 2022 (1946 = 1, with its dips such as 1949), then USRealGrowth per year",
          abs(D.us_growth(1946) - 1.0) < 1e-9 and D.us_growth(1949) < D.us_growth(1948)
          and abs(D.us_growth(2032) / D.us_growth(2022) - gr ** 10) < 1e-9)
    # to-do 446: demand between regions scaled to history, by flow (data/border_factors.json)
    bf = OA_446 = __import__("airlinesim.otherair", fromlist=["x"])
    it467 = S.config["Demand"].get("IncomeThreshold")
    S.config["Demand"]["IncomeThreshold"] = False      # to-do 467: the factors of the formula before it (data/border_factors.json)
    check("446: demand between continents is scaled by its flow's border factor, fitted to history (New York-London 1950 and 2018 "
          "about 0.03 and 0.2; New York-Chicago 1)",
          0.02 < bf.border_factor("NYC", "LON", 1950.0) < 0.05 and 0.15 < bf.border_factor("NYC", "LON", 2018.0) < 0.25
          and bf.border_factor("NYC", "CHI", 1990.0) == 1.0
          and bf.border_factor("NYC", "LON", 1900.0) == bf.border_factor("NYC", "LON", 1950.0)
          and bf.border_factor("NYC", "LON", 2100.0) == bf.border_factor("NYC", "LON", 2018.0))
    S.config["Demand"]["BorderFactors"] = False
    off = DM.compute_market("NYC", "LON", [1960, 7], plain=True)["A"][1]
    S.config["Demand"]["BorderFactors"] = True
    on = DM.compute_market("NYC", "LON", [1960, 7], plain=True)["A"][1]
    check("446: Demand BorderFactors false gives the demand of builds before 76", abs(on / off - bf.border_factor("NYC", "LON", 1960.5)) < 0.01)
    S.config["Demand"]["IncomeThreshold"] = it467
    # to-do 467: people fly once their income is above Demand FlyerIncome (Demand IncomeThreshold, on by default)
    dcfg = D.default_config()["Demand"]
    check("467: the income threshold is on by default (Demand IncomeThreshold), with FlyerIncome, FlyerGravity, FlyerShare and Gini",
          dcfg.get("IncomeThreshold") is True and dcfg.get("FlyerIncome") > 0 and dcfg.get("FlyerGravity") > 0
          and "NorthAmerica" in dcfg.get("FlyerShare", {}) and "Africa" in dcfg.get("Gini", {}))
    sv467 = S.config["Demand"]
    S.config["Demand"] = dict(dcfg)
    check("467: a lognormal's spread from its Gini (erf(s/2) = Gini): Gini 0.40 gives s 0.74",
          abs(D.gini_sigma(0.40) - 0.7416) < 0.001 and D.gini_sigma(0.5) > D.gini_sigma(0.3))
    check("467: North America's share of people above the flyers' income is the Census table at the US income (25% in 1977, "
          "3.3% in 1947, read straight between its years)",
          abs(D.flyer_share(D.us_growth(1977.0), 1977.0, "NorthAmerica") - 0.25) < 1e-9
          and abs(D.flyer_share(D.us_growth(1947.0), 1947.0, "NorthAmerica") - 0.0328) < 1e-9
          and abs(D.flyer_share(D.us_growth(1976.0), 1976.0, "NorthAmerica") - (0.2237 + 0.25) / 2) < 1e-9)
    check("467: a city with half the US income has far fewer flyers than half (the share above a threshold), and more as incomes rise",
          D.flyer_share(0.5 * D.us_growth(1960.0), 1960.0, "NorthAmerica") < 0.25 * D.flyer_share(D.us_growth(1960.0), 1960.0, "NorthAmerica")
          and D.flyer_share(1.0, 1970.0, "Africa") > D.flyer_share(0.5, 1970.0, "Africa") > 0.0)
    check("467: income_term counts a city at the 1946 US income as 1, as income^1.5 did",
          abs(D.income_term(1.0, 1946.0, "NorthAmerica") - 1.0) < 1e-9)
    S.market_cache = {}
    a_on = DM.compute_market("NYC", "CHI", [1960, 7], plain=True)["A"][1]
    fl = D.income_term(D.city_income("NYC", 1960.5), 1960.5, "NorthAmerica")
    S.config["Demand"]["IncomeThreshold"] = False
    S.market_cache = {}
    a_off = DM.compute_market("NYC", "CHI", [1960, 7], plain=True)["A"][1]
    check("467: with the threshold, New York-Chicago's demand is FlyerGravity x people x the flyers' share (no TravelTrend); off, "
          "the formula before to-do 467",
          a_on > 0 and a_off > 0 and abs(a_on / a_off - dcfg["FlyerGravity"] * fl / (dcfg["GravityConstant"]
          * D.city_income("NYC", 1960.5) ** 1.5 * 1.025 ** (1960.5 - 1946))) < 0.01 * a_on / a_off)
    S.config["Demand"] = sv467
    S.market_cache = {}
    # to-do 468: demand varies by month (Demand Seasons, off by default)
    sv468 = S.config["Demand"]
    S.config["Demand"] = dict(sv468)
    check("468: seasons are off by default, with twelve month factors averaging 1",
          D.default_config()["Demand"].get("Seasons") is False and len(dcfg["SeasonFactors"]) == 12
          and abs(sum(dcfg["SeasonFactors"]) / 12 - 1.0) < 0.005 and DM.season_factor("NYC", 2, "CHI") == 1.0)
    S.config["Demand"]["Seasons"] = False
    a_flat = DM.compute_market("NYC", "CHI", [1960, 8], plain=True)["A"][1]
    S.config["Demand"]["Seasons"] = True
    a_aug = DM.compute_market("NYC", "CHI", [1960, 8], plain=True)["A"][1]
    a_feb = DM.compute_market("NYC", "CHI", [1960, 2], plain=True)["A"][1]
    S.config["Demand"]["Seasons"] = False
    f_feb = DM.compute_market("NYC", "CHI", [1960, 2], plain=True)["A"][1]
    S.config["Demand"]["Seasons"] = True
    check("468: with Seasons on, New York-Chicago's August demand is 1.18 times the same month's without seasons and February's 0.82 times",
          abs(a_aug / a_flat - 1.18) < 1e-6 and abs(a_feb / f_feb - 0.82) < 1e-6)
    check("468: south of 10 degrees South the seasons are six months on (Buenos Aires' busiest month is February), and a "
          "pair across the equator takes the square root of its two months",
          abs(DM.season_factor("BUE", 2, "JNB") - 1.18) < 1e-9 and abs(DM.season_factor("NYC", 8, "BUE") - (1.18 * 0.82) ** 0.5) < 1e-9)
    S.config["Demand"] = sv468
    S.market_cache = {}
    # to-do 469: air mail pay per aircraft-mile (Economy MailPay, the CAB's 1946-1960 figures, the ATA's 1961-2004, the BTS's 2005-2025, FedEx's USPS pay estimated 2001-2024)
    check("469: mail pay is on by default: 17.5 cents per aircraft-mile in 1948, 13.2 in 1975, 24.4 in 2010, 21.7 from 2025 on, halfway between "
          "two years in a straight line, nothing for no miles",
          abs(D.mail_pay(1000, 1948) - 175.0) < 1e-9 and abs(D.mail_pay(1000, 1975) - 132.0) < 1e-9
          and abs(D.mail_pay(1000, 2010) - 244.0) < 1e-9 and abs(D.mail_pay(1000, 2030) - 217.0) < 1e-9
          and abs(D.mail_pay(1000, 1946.5) - 79.5) < 1e-9 and D.mail_pay(0, 1950) == 0.0)
    svm = S.config["Economy"].get("MailPay")
    S.config["Economy"]["MailPay"] = dict(svm, Enabled=False)
    check("469: with MailPay off a flight earns no mail pay", D.mail_pay(1000, 1950) == 0.0)
    S.config["Economy"]["MailPay"] = svm
    # to-do 444: Other Airlines follows the market after deregulation
    from airlinesim import otherair as OA
    check("444: Other Airlines follows the market from deregulation, phased in over 5 years (history before; Response history keeps it)",
          OA.market_weight(1970) == 0.0 and 0.0 < OA.market_weight(1980) < 1.0 and OA.market_weight(1990) == 1.0)
    c50, t50 = OA.seat_cost(1000, 1950)
    c90, t90 = OA.seat_cost(1000, 1990)
    check("444: a seat's cost comes from the cheapest type on sale that year with the range (its costs at the market load factor)",
          c50 > 0 and c90 > 0 and t50 != t90 and OA.seat_cost(6000, 1950)[1] != t50)
    # to-do 447: its seats follow its own sales (travellers last month / MarketLoadFactor, at least SalesFloor of its room)
    mi0 = U.month_index([1990, 6, 1]) - 1
    S.economy.setdefault("OtherAirlines", {})[str(mi0)] = {"NYC|LON": [70.0, 700.0, 7.0]}
    got = OA.follow_sales("NYC", "LON", [1990, 6], [10000.0, 10000.0, 10000.0], 1.0)
    check("447: Other Airlines' seats follow what it sold the month before (sold / 0.7), not below a tenth of its room; a pair it "
          "carried no one on keeps its room (%s)" % [round(x) for x in got],
          [round(x) for x in got] == [1000, 1000, 1000] and OA.follow_sales("NYC", "PAR", [1990, 6], [500.0] * 3, 1.0) == [500.0] * 3)
    S.economy["OtherAirlines"].pop(str(mi0), None)


def _parts_mark():
    """a fingerprint of the whole game, the wall-clock entries left out"""
    import hashlib
    from airlinesim.state import STATE_PARTS
    parts = {p: copy.deepcopy(S.get_part(p)) for p in STATE_PARTS}
    parts["clock"].pop("MonthOpenedAt", None)
    parts["analysis"].pop("Seconds", None)
    for m in (parts["analysis"].get("Months") or {}).values():
        if isinstance(m, dict):
            m.pop("Seconds", None)
    return {p: hashlib.sha256(json.dumps(v, sort_keys=True).encode("utf-8")).hexdigest()[:12] for p, v in parts.items()}


def federation_checks():
    """federation stage F0: the airport seam and the bank seam with their classic stand-ins, the Post Office (boxes, topics,
    delivery, the log), the monthly accounts and the books, the mail saved with the game, and the Mail page"""
    print("Federation stage F0: the two seams, the Post Office, and the books")
    import tempfile
    from airlinesim import seams as SEAMS, postoffice as PO, regional as RG, auctions as AU, web as W, ways as WY
    from airlinesim import settings as SET
    from airlinesim import cppengine as ENG, weekly as WK
    players = [{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}, {"Name": "C", "Type": "Computer"}]

    def game(on, months=8, seed=760001, late=False):
        cfg = copy.deepcopy(D.default_config())
        # Trade off: these checks are of stage F0 alone (no deals between airlines, which do change a game)
        cfg["Federation"] = {"On": bool(on) and not late, "Airports": "classic", "Bank": "classic", "Trade": False}
        G.new_game(players=players, config=cfg, seed=seed)
        for _ in range(months):
            SIM.advance_to_next_month()
        if late:
            PO.set_on(True)
        return [S.players[p]["Cash"] for p in S.players]

    # ----- the seams -----
    G.new_game(players=players, seed=760001)
    check("F0: a new game plays with the classic airports and the classic bank behind the two seams",
          SEAMS.classic_q() and SEAMS.names() == ("classic", "classic") and S.config["Federation"]["On"] is False)
    codes = [c for c in D.airport_codes() if D.airport_open_q(c, 1946)][:40]
    types = D.available_types(1960)
    check("F0: through the airport seam the classic airports give the rules as they were: slots, the price of access, the "
          "delay, the departure cost",
          all(RG.slots(c) == RG._classic_slots(c) and D.landing_rights_price(c, y) == D._classic_landing_rights_price(c, y)
              for c in codes for y in (1946, 1960, 1975))
          and all(D.rights_delay_months([y, 6, 1]) == D._classic_rights_delay_months([y, 6, 1]) for y in (1946, 1958, 1975))
          and all(D.departure_cost(t, 1960) == D._classic_departure_cost(t, 1960) for t in types))
    aid = next(iter(S.aircraft))
    check("F0: through the bank seam the classic bank buys an aircraft back at its sale value, bids its share of the price "
          "paid in an auction, lends nothing, charges no interest, and gives the months of grace",
          D.aircraft_sale_value(aid) == D._classic_aircraft_sale_value(aid) and SEAMS.bank().auction_bid(5711.0) == 2856.0
          and SEAMS.bank().rights_share() == 0.5 and AU.grace_months() == 3 and SEAMS.bank().interest_rate("P1", -5.0) == 0.0
          and SEAMS.bank().credit_limit("P1") == 0.0)

    class Dear(SEAMS.ClassicAirports):
        name = "dear"

        def access_price(self, code, yr=None):
            return 2.0 * SEAMS.ClassicAirports.access_price(self, code, yr)

        def slots(self, code):
            return 7
    SEAMS.AIRPORT_STAND_INS["dear"] = Dear
    try:
        S.config["Federation"]["Airports"] = "dear"
        note = SEAMS.select()
        check("F0: another stand-in behind the airport seam answers every caller (the price of access doubles, the slots are its own)",
              note is None and not SEAMS.classic_q() and D.landing_rights_price(codes[0], 1946) == 2.0 * D._classic_landing_rights_price(codes[0], 1946)
              and RG.slots(codes[0]) == 7)
    finally:
        del SEAMS.AIRPORT_STAND_INS["dear"]
    note = SEAMS.select()
    check("F0: a stand-in this build does not have plays as classic and says so (%s)" % note,
          SEAMS.classic_q() and "classic airports are used" in (note or ""))
    S.config["Federation"]["Airports"] = "classic"
    check("F0: the Settings page takes only a stand-in this build has",
          bool(SET.change_game({"Federation.Bank": "lending"})[1]) and SEAMS.select() is None)

    # ----- the Post Office changes no result -----
    off = game(False)
    check("F0: with the Post Office off nothing is posted", PO.summary()["messages"] == 0 and PO.to_save() is None)
    on = game(True)
    log_on = copy.deepcopy(S.mail["Log"])
    books = copy.deepcopy(S.mail["Books"])
    check("F0: a game with the Post Office on is the game with it off, to the cent (%s)" % [round(x) for x in on], on == off)
    check("F0: every month's accounts are published by every federate, with the year's calendar, fee table, and bank terms "
          "(%d messages in 8 months)" % len(log_on),
          sum(1 for x in log_on if x["Kind"] == "Accounts") == 8 * (len(players) + 3)
          and [x["Kind"] for x in log_on[:3]].count("Calendar") == 1
          and sum(1 for x in log_on if x["Kind"] in ("Calendar", "FeeTable", "BankTerms")) == 3)
    check("F0: the books balance every month: each airline's cash changed by its flying and its recorded payments, and the "
          "accounts of all federates and the world sum to nothing",
          len(books) == 8 and all(r["Balanced"] and abs(r["Sum"]) < 0.01 for r in books) and not PO.books_problems())
    last = {x["Body"]["Federate"]: x["Body"] for x in log_on if x["Kind"] == "Accounts" and x["Body"]["Month"] == [1946, 8]}
    hist = {h["Player"]: h for h in S.history if h["Month"] == 8}
    check("F0: an airline's published accounts are its month as the game recorded it; debt is nothing under the classic bank",
          all(last[p]["Cash"] == hist[p]["Cash"] and last[p]["Profit"] == hist[p]["Profit"] and last[p]["Debt"] == 0.0 for p in S.players))
    rights = [x for x in log_on if x["Kind"] == "Notice" and x["Body"]["What"] == "AccessGranted"]
    paid = sum(-e["Amount"] for e in S.ledger if e["Category"] == "LandingRights" and U.month_index(e["Date"]) <= 8)
    check("F0: the airports' account holds what the airlines paid for landing rights, each purchase a notice (%d notices, $%d)" % (
        len(rights), paid), bool(rights) and abs(sum(r["Change"]["AIRPORTS"] for r in books) - paid) < 0.01
          and abs(S.mail["Balances"]["AIRPORTS"] - paid) < 0.01)
    check("F0: every message keeps the next-day rule and carries its sender's own count",
          all(x["Effective"] >= x["Sent"] + 1 and x["Id"].startswith(x["Sender"] + "-") for x in log_on)
          and len({x["Id"] for x in log_on}) == len(log_on))
    check("F0: a published message is in the box of every other federate; a federate's own messages are not in its box",
          all(x["Sender"] != "P1" for x in PO.box("P1")) and len(PO.box("P1")) == sum(1 for x in log_on if x["Sender"] != "P1"))
    game(True)
    check("F0: the same game played again gives the same log, message for message", S.mail["Log"] == log_on)
    game(True, late=True)
    check("F0: a Post Office switched on after eight months publishes the game's past from its records: the same log",
          S.mail["Log"] == log_on and S.mail["Books"] == books)

    # ----- posting and delivery -----
    today = U.current_day()
    n0 = len(S.mail["Log"])
    check("F0: a message cannot take effect on the day it is posted, needs one address or one topic, a known kind, and plain data",
          PO.post("P1", "Offer", {"Price": 1.0}, to="P2", effective=today).startswith("Rejected")
          and PO.post("P1", "Offer", {"Price": 1.0}).startswith("Rejected")
          and PO.post("P1", "Offer", {"Price": 1.0}, to="P2", topic="Notices").startswith("Rejected")
          and PO.post("P1", "Chat", {"Price": 1.0}, to="P2").startswith("Rejected")
          and PO.post("P1", "Offer", {"Price": float("nan")}, to="P2").startswith("Rejected")
          and PO.post("P9", "Offer", {"Price": 1.0}, to="P2").startswith("Rejected"))
    ids = [PO.post("P3", "Offer", {"Price": 3.0}, to="P2"), PO.post("P1", "Offer", {"Price": 1.0}, to="P2"),
           PO.post("P1", "Notice", {"What": "Test"}, topic="Notices"), PO.post("P2", "Offer", {"Price": 2.0}, to="P1", effective=today + 3)]
    check("F0: a message posted today waits; nothing is delivered before its day",
          PO.deliver(today) == 0 and len(S.mail["Pending"]) == 4 and len(S.mail["Log"]) == n0)
    k = PO.deliver(today + 1)
    order = PO.sender_order(today)
    got = [x["Id"] for x in S.mail["Log"][n0:]]
    want = sorted(ids[:3], key=lambda i: (order.index(i.split("-")[0]), int(i.split("-")[1])))
    check("F0: the next day's delivery is in the order of the day's senders, drawn from the seed, then each sender's own count, "
          "not the order of posting (%s)" % ", ".join(got), k == 3 and got == want)
    check("F0: an addressed message is in the one box it names; a later message waits for its day",
          [x["Id"] for x in PO.box("P2")[-3:] if "To" in x] == [i for i in got if i != ids[2]]
          and ids[2] in [x["Id"] for x in PO.box("P3")] and ids[0] not in [x["Id"] for x in PO.box("P1")]
          and len(S.mail["Pending"]) == 1 and PO.deliver(today + 3) == 1 and PO.box("P1")[-1]["Id"] == ids[3])
    PO.box("P2", mark=True)
    r = PO.post("P2", "Answer", {"Answer": "reject"}, to="P3", reply_to=ids[0])
    check("F0: a federate reads what is new in its box once, and an answer names the message it answers",
          PO.box("P2", unread_only=True) == [] and not r.startswith("Rejected")
          and PO.post("P2", "Answer", {"Answer": "accept"}, to="P3", reply_to="P3-999999").startswith("Rejected"))
    orders = [tuple(PO.sender_order(today + d)) for d in range(40)]
    check("F0: the order of senders is drawn afresh each day, the same whenever it is asked, and puts no federate first for long "
          "(%d different first senders in 40 days)" % len({o[0] for o in orders}),
          orders[3] == tuple(PO.sender_order(today + 3)) and len(set(orders)) > 30 and len({o[0] for o in orders}) == len(PO.federates())
          and all(sorted(o) == sorted(PO.federates()) for o in orders))
    PO.subscribe("P3", ["Notices"])
    PO.post("P1", "Notice", {"What": "Test"}, topic="Notices")
    PO.post("P1", "Accounts", {"Federate": "P1"}, topic="Accounts")
    b3, b2 = len(PO.box("P3")), len(PO.box("P2"))
    PO.deliver(today + 9)
    check("F0: a federate that chooses its own topics gets those only",
          len(PO.box("P3")) == b3 + 2 and len(PO.box("P2")) == b2 + 2 and PO.subscribe("P3", ["Gossip"]).startswith("Rejected")
          and PO.box("P3")[-1]["Kind"] in ("Notice", "Answer"))

    # ----- saved with the game -----
    d = tempfile.mkdtemp()
    game(True, months=3)
    mail0 = copy.deepcopy(S.mail)
    SL.save_game("Fed", d)
    check("F0: the mail is saved beside the game as its own file", os.path.exists(os.path.join(d, "Fed_mail.json")))
    G.new_game(players=players, seed=5)
    check("F0: a new game starts with an empty Post Office", PO.summary()["messages"] == 0 and not PO.on_q())
    SL.load_game("Fed", d)
    check("F0: a loaded game has its mail and its switch back, and plays on publishing the months that follow",
          S.mail == mail0 and PO.on_q() and SIM.advance_to_next_month() and len(S.mail["Books"]) == 4 and S.mail["Books"][-1]["Balanced"])
    G.new_game(players=players, seed=760001)
    for _ in range(3):
        SIM.advance_to_next_month()
    SL.save_game("Fed", d)
    check("F0: a game with no mail saves no mail file (an older one of that name is removed), and loads with an empty Post Office",
          not os.path.exists(os.path.join(d, "Fed_mail.json")) and SL.load_game("Fed", d).startswith("Loaded")
          and PO.summary()["messages"] == 0)
    S.config.pop("Federation", None)
    SEAMS.select()
    PO.refresh()
    check("F0: a game saved before the federation (no Federation setting) plays with the classic stand-ins and no Post Office",
          SEAMS.classic_q() and not PO.on_q())
    r = PO.set_on(True)
    check("F0: its Post Office can be switched on all the same (%s)" % r[:40],
          PO.on_q() and S.config["Federation"]["On"] is True and len(S.mail["Books"]) == 3)

    # ----- the Mail page -----
    W.UI["player"], W.UI["admin"] = "P1", True
    h = W.ROUTES["mail"]({})
    check("F0: the Mail page shows the switch, the federates and their boxes, the log, the books, and the topics",
          "Post Office on" in h and "Federates and their boxes" in h and "the world and market" in h and "The books" in h
          and "all balanced" in h and "AIRPORTS-000001" in h and "not yet (a later stage of the federation)" in h)
    W.UI["admin"] = False
    h1 = W.ROUTES["mail"]({"box": "P2"})
    check("F0: a player sees only their own airline's box, and not the books",
          "The box of " in h1 and "The books" not in h1 and 'name="box"' not in h1)
    r = W.do_action({"do": "mail_on"})
    check("F0: the page's switch turns the Post Office off, the log kept (%s)" % r[:30],
          not PO.on_q() and PO.summary()["messages"] > 0 and S.config["Federation"]["On"] is False)
    check("F0: the Mail page is a page of the Analytical Tool, with a key of its own and a place in Find",
          WY.PAGE_MIN.get("mail") == "analytical" and WY.action_min("mail_on") == "analytical" and W.PAGE_KEYS["mail"] == "o"
          and len(set(W.PAGE_KEYS.values())) == len(W.PAGE_KEYS))
    facts, _ = __import__("airlinesim.pages.mail", fromlist=["data_mail"]).data_mail({})
    check("F0: the page's facts are plain data for the interface", json.loads(json.dumps(facts)) == facts and facts["on"] is False)

    # ----- the C++ engine -----
    was, force_was = ENG.WANTED[0], WK.FORCE
    try:
        if not os.path.exists(ENG.lib_file()):
            check("F0: no engine library for this computer in lib: the engine's mail is not compared", True)
            return
        WK.FORCE = False
        logs = []
        for eng in (False, True):
            ENG.turn_on(eng)
            cfg = copy.deepcopy(D.default_config())
            cfg["Federation"]["On"] = True
            cfg["Federation"]["Helper"] = False     # these checks value on the day itself; the helper has its own group
            cfg["Federation"]["DealsPerYear"] = 0     # as these checks were written: any number of deals started,
            cfg["Federation"]["Advantage"] = 0.0      # and any advantage will do; the two limits have their own group
            cfg["Federation"]["AircraftYardstick"] = False
            G.new_game(players=players, config=cfg, seed=760002)
            SIM.advance_with_stops(200)
            if eng:
                check("F0: the C++ engine plays a game whose Post Office is on (%s)" % ENG.status()["plays"],
                      ENG.status()["plays"] == "C++" and ENG.TIMES["steps"] > 0)
            logs.append((copy.deepcopy(S.mail["Log"]), copy.deepcopy(S.mail["Books"]), _parts_mark()))
        check("F0: the mail and the books of a game are the same whether Python or the C++ engine played it (%d messages)" % len(logs[0][0]),
              logs[0][0] == logs[1][0] and logs[0][1] == logs[1][1] and len(logs[0][1]) == 6)
        check("F0: and so is every part of the game", logs[0][2] == logs[1][2])
    finally:
        ENG.turn_on(was)
        WK.FORCE = force_was


def _trade_order(p, mode, **settings):
    """sets airline p's order Trade_rights (its mode, and settings by their names)"""
    from airlinesim import policy as POL
    pol = copy.deepcopy(POL.policy_base(p))
    pol["Orders"]["TradeRights"]["Mode"] = mode
    pol["Orders"]["TradeRights"]["Settings"].update(settings)
    POL.set_policy(p, pol)


def federation_f1_checks():
    """federation stage F1: interest rates from history, the quick valuation, the business case and its history, the
    negotiation by computer-run airlines, the trade of landing rights carried out, and the Deals page"""
    print("Federation stage F1: rates, valuation, business cases, and the trade of landing rights")
    import tempfile
    from airlinesim import postoffice as PO, cases as CS, valuation as VAL, rates as RT, datafeeds as DF, rights as RI
    from airlinesim import web as W, ways as WY, cppengine as ENG, weekly as WK, routes as RO

    def days(n):
        for _ in range(n):
            SIM.advance_step(1)

    def fed_cfg():
        cfg = copy.deepcopy(D.default_config())
        cfg["Federation"]["On"] = True
        cfg["Federation"]["Helper"] = False     # these checks value on the day itself; the helper has its own group
        cfg["Federation"]["DealsPerYear"] = 0     # as these checks were written: any number of deals started,
        cfg["Federation"]["Advantage"] = 0.0      # and any advantage will do; the two limits have their own group
        cfg["Federation"]["AircraftYardstick"] = False
        return cfg

    # ----- rates -----
    t = RT.tables()
    check("F1: the game holds five interest rate series by year (short from 1934, prime from 1949, Aaa and Baa from 1919, "
          "municipal 1953 to 2016)",
          all(len(t[k]) > 50 for k in RT.KINDS) and min(t["short"]) == 1934 and min(t["prime"]) == 1949
          and min(t["corporate_baa"]) == 1919 and (min(t["municipal"]), max(t["municipal"])) == (1953, 2016))
    check("F1: the yearly averages are history's: Baa 3.2%% in 1950, 5.2%% in 1960, 9.1%% in 1970, 16.0%% in 1981 (%.2f, %.2f, %.2f, %.2f)" % tuple(
        t["corporate_baa"][y] for y in (1950, 1960, 1970, 1981)),
          [round(t["corporate_baa"][y], 1) for y in (1950, 1960, 1970, 1981)] == [3.2, 5.2, 9.1, 16.0]
          and [round(t["prime"][y], 1) for y in (1950, 1981)] == [2.1, 18.9] and round(t["short"][1960], 1) == 2.9)
    none, why = RT.rate("prime", 1947)
    held, why2 = RT.rate("municipal", 2020)
    check("F1: a rate before its series begins is not calculated, in words; after its last year the last figure is held, and said (%s)" % why,
          none is None and "begins in 1949" in why and held == t["municipal"][2016] and "last figure" in why2)
    check("F1: FRED's monthly figures become yearly averages",
          DF.parse_fred_mean("observation_date,X\n1950-01-01,2.0\n1950-02-01,4.0\n1951-01-01,.\n1951-02-01,5.0\n") == {1950: 3.0, 1951: 5.0})
    check("F1: the interest rates are a data set of the Settings page with five links",
          set(DF.sources()["InterestRates"]["Links"]) == set(RT.KINDS) and DF.SETS["InterestRates"][3] == "interest_rates.json")

    # ----- the valuation's arithmetic -----
    check("F1: one dollar per month for ten years at 5.2%% per year is worth $93.42 today (%.2f)" % VAL.annuity(5.2, 0.0, 120),
          abs(VAL.annuity(5.2, 0.0, 120) - 93.42) < 0.005 and VAL.annuity(5.2, 0.03, 120) > VAL.annuity(5.2, 0.0, 120))
    players = [{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Human"}, {"Name": "C", "Type": "Computer"}]
    G.new_game(players=players, config=fed_cfg(), seed=770001)
    _trade_order("P3", "off")      # the cases of this part are made by hand; the order Trade_rights has its own tests
    f0 = VAL.forecast([("NYC", "CHI")])
    r0, w0 = VAL.rate_now()
    check("F1: in a game's first year nothing is forecast from the past: no growth is assumed, and it says so; the rate is the "
          "Baa yield of the last full year (%s)" % w0,
          f0["Years"] == 0 and f0["Growth"] == 0.0 and "first year" in f0["Words"]
          and r0 == t["corporate_baa"][S.config["StartDate"][0] - 1])
    cal = [x for x in S.mail["Log"] + S.mail["Pending"] if x["Kind"] == "Calendar"][0]["Body"]
    check("F1: the year's calendar publishes the rates of the year before, the latest anyone can know",
          cal["InterestRatesYear"] == cal["Year"] - 1 and cal["InterestRates"]["corporate_baa"] == t["corporate_baa"][cal["Year"] - 1]
          and cal["InterestRates"]["prime"] is None and any("prime" in x for x in cal["NotCalculated"]))
    keep = dict(S.clock)
    S.clock["Date"] = [S.config["StartDate"][0] + 7, 3, 1]
    f7 = VAL.forecast([("NYC", "CHI")])
    y = S.clock["Date"][0]
    pg = (D.price_level(y - 1) / D.price_level(y - 6)) ** 0.2 - 1.0
    S.clock["Date"] = keep["Date"]
    check("F1: later, the stream grows as the markets and the price level did over the last five years, and no year to come is "
          "read (%s)" % f7["Words"],
          f7["Years"] == 5 and abs(f7["PriceGrowth"] - pg) < 1e-12 and f7["MarketGrowth"] is not None
          and abs(f7["Growth"] - ((1 + f7["MarketGrowth"]) * (1 + pg) - 1)) < 1e-12)

    # ----- the negotiation rule: the worked example of the design -----
    def fake(offers):
        h = [{"Step": i + 1, "Day": i, "Phase": "Negotiation", "Action": "Offer" if i == 0 else "Counter-offer", "By": by,
              "To": "PA" if by == "PB" else "PB", "Terms": {"Price": pr}, "AnswerDue": None, "Message": None}
             for i, (by, pr) in enumerate(offers)]
        return {"Id": "BC-X", "Offeror": "PB", "Receiver": "PA", "Terms": {"Holder": "PA", "Buyer": "PB", "Airport": "X", "Price": 0.0},
                "History": h, "Status": "Countered"}
    ra, rb, ea, eb = 186836.0, 523141.0, 242887.0, 560508.0
    o1 = CS.figure(fake([]), "PB", rb, ea, rb - ea)
    o2 = CS.figure(fake([("PB", o1)]), "PA", ra, eb, eb - ra)
    o3 = CS.figure(fake([("PB", o1), ("PA", o2)]), "PB", rb, ea, rb - ea)
    o4 = CS.figure(fake([("PB", o1), ("PA", o2), ("PB", o3)]), "PA", ra, eb, eb - ra)
    check("F1: a computer-run buyer opens at its estimate of the holder's reserve plus a quarter of the room as it sees it, the "
          "holder at its own reserve plus three quarters, and each then concedes half the gap (%d, %d, %d, %d)" % (o1, o2, o3, o4),
          (o1, o2, o3, o4) == (312950.0, 467090.0, 390020.0, 428555.0))
    check("F1: a party that sees no room sends no figure, and none concedes past its own reserve",
          CS.figure(fake([]), "PB", 100.0, 200.0, -100.0) is None
          and CS.figure(fake([("PB", 10.0), ("PA", 1000.0)]), "PB", 300.0, 0.0, 300.0) == 300.0
          and CS.figure(fake([("PB", 10.0), ("PA", 1000.0), ("PB", 20.0)]), "PA", 900.0, 0.0, 0.0) == 900.0)

    # ----- a case by hand, between two people -----
    date = list(U.current_date())
    RI.grant_rights("P1", "CHI", 4000.0, date, date)
    cash0 = [S.players[p]["Cash"] for p in ("P1", "P2")]
    PO.set_on(False)
    r = CS.offer("P2", "P1", "CHI", 5000.0)
    PO.set_on(True)
    check("F1: with the Post Office off no case can be opened (%s)" % r[:60], r.startswith("Rejected") and "Post Office" in r)
    bad = [CS.offer("P2", "P1", U.home_base("P1"), 5000.0), CS.offer("P2", "P1", "LAX", 5000.0), CS.offer("P1", "P2", "CHI", 5000.0),
           CS.offer("P2", "P1", "CHI", -3.0), CS.offer("P2", "P2", "CHI", 5.0), CS.offer("P2", "P1", "QQQ", 5.0)]
    check("F1: no offer for a home base, for rights the holder does not hold, with a price that is not above zero, to oneself, or "
          "at an airport there is none", all(x.startswith("Rejected") for x in bad) and not CS.cases())
    cid = CS.offer("P2", "P1", "CHI", 5000.0)
    c = CS.case(cid)
    check("F1: an offer opens a case named after its offeror and its own count, with an answer due in ten days (%s)" % cid,
          cid == "BC-P2-000001" and c["Status"] == "Offered" and c["AnswerDue"] == U.current_day() + 10
          and c["History"][0]["Action"] == "Offer" and c["History"][0]["Phase"] == "Negotiation" and CS.awaiting(c) == "P1")
    check("F1: a second case for the same rights between the same two is refused while the first is open",
          CS.offer("P2", "P1", "CHI", 6000.0).startswith("Rejected") and CS.offer("P1", "P2", "CHI", 6000.0, "sell").startswith("Rejected"))
    r = CS.accept("P1", cid)
    check("F1: the offer reaches the other side the next day: it cannot be answered on the day it is sent (%s)" % r[:50],
          r.startswith("Rejected") and "day after" in r and not CS.seen_q(c, "P1") and not CS.visible_history(c, "P1"))
    check("F1: while a case waits for a person the clock may play on to the due date; when it waits for a computer-run airline or a "
          "transfer day it stops there", PO.limit_days(30) == 11 and PO.limit_days(3) == 3)
    days(1)
    check("F1: only the airline whose answer is awaited may answer, and only the offeror may withdraw",
          CS.accept("P2", cid).startswith("Rejected") and CS.withdraw("P1", cid).startswith("Rejected") and CS.seen_q(c, "P1"))
    r1 = CS.counter("P1", cid, 9000.0)
    days(1)
    r2 = CS.counter("P2", cid, 6000.0)
    days(1)
    r3 = CS.counter("P1", cid, 8000.0)
    days(1)
    r4 = CS.counter("P2", cid, 7000.0)
    check("F1: a case has at most three counter-offers; then the answer is accept or reject (%s)" % r4[:60],
          not r1.startswith("Rejected") and not r3.startswith("Rejected") and r4.startswith("Rejected") and "last counter-offer" in r4
          and CS.offers_made(c) == 4 and c["Status"] == "Countered" and c["Terms"]["Price"] == 8000.0)
    r = CS.accept("P2", cid)
    first = U.days_from_civil(U.add_months(U.current_date(), 1) + [1])
    check("F1: on acceptance the rights are to pass on the 1st of the next month, and a notice is published (%s)" % r[:40],
          c["Status"] == "Accepted" and c["TransferDay"] == first
          and any(x["Kind"] == "Notice" and x["Body"].get("What") == "RightsToPass" for x in S.mail["Pending"]))
    check("F1: nothing changes hands before the transfer day",
          RI.rights_held_q("P1", "CHI") and not RI.rights_held_q("P2", "CHI")
          and [S.players[p]["Cash"] for p in ("P1", "P2")] == cash0)
    while U.current_day() < first:
        days(1)
    check("F1: on the transfer day the buyer pays the holder the price agreed, the rights change holder and can be used at once",
          c["Status"] == "Completed" and not RI.rights_held_q("P1", "CHI") and RI.rights_effective_q("P2", "CHI")
          and RI.rights_record("P2", "CHI")["Price"] == 8000.0
          and [(e["Player"], e["Category"], e["Amount"]) for e in S.ledger if "deal " + cid in e["Detail"]]
          == [("P2", "SlotPurchase", -8000.0), ("P1", "SlotSale", 8000.0)])
    acts = [(h["Step"], h["Phase"], h["Action"]) for h in c["History"]]
    check("F1: the history is a numbered list of steps, each with its phase and action (%d steps)" % len(acts),
          [a[0] for a in acts] == list(range(1, len(acts) + 1))
          and [a[2] for a in acts] == ["Offer", "Counter-offer", "Counter-offer", "Counter-offer", "Accept", "Payment", "Transfer", "Complete"]
          and [a[1] for a in acts][:5] == ["Negotiation"] * 5 and [a[1] for a in acts][5:] == ["Carrying out"] * 3
          and all(set(h) == {"Step", "Day", "Phase", "Action", "By", "To", "Terms", "AnswerDue", "Message"} for h in c["History"]))
    SIM.advance_to_next_month()
    check("F1: the books still balance in the month of the trade, and every step travelled as mail under the case",
          not PO.books_problems() and len([x for x in S.mail["Log"] if x.get("Case") == cid]) >= 7
          and [x["Kind"] for x in S.mail["Log"] if x.get("Case") == cid][0] == "Offer")
    # lapse, reject, withdraw, and a buyer who cannot pay
    date = list(U.current_date())
    for code in ("DTT", "BOS", "PHL", "MIA"):
        RI.grant_rights("P1", code, 100.0, date, date)
    c1 = CS.offer("P2", "P1", "DTT", 500.0)
    c2 = CS.offer("P2", "P1", "BOS", 500.0)
    c3 = CS.offer("P1", "P2", "PHL", 500.0, "sell")
    c4 = CS.offer("P2", "P1", "MIA", 500.0)
    days(1)
    w = CS.withdraw("P2", c2)
    rj = CS.reject("P2", c3)
    CS.accept("P1", c4)
    S.players["P2"]["Cash"], keep_cash = 10.0, S.players["P2"]["Cash"]
    while CS.case(c1)["Status"] == "Offered" or CS.case(c4)["Status"] == "Accepted":
        days(1)
    S.players["P2"]["Cash"] = keep_cash
    check("F1: an offer not answered by its due date lapses; an offer can be withdrawn or rejected; a trade whose buyer cannot pay "
          "on the day lapses and nothing changes hands (%s)" % CS.case(c4).get("LapsedBecause", "")[:50],
          [CS.case(x)["Status"] for x in (c1, c2, c3, c4)] == ["Lapsed", "Withdrawn", "Rejected", "Lapsed"]
          and not w.startswith("Rejected") and not rj.startswith("Rejected:") and RI.rights_held_q("P1", "MIA")
          and CS.case(c4)["History"][-1]["Phase"] == "Carrying out" and "cash" in CS.case(c4)["LapsedBecause"]
          and not CS.open_cases() and (days(1) or True) and not CS.busy_q())     # the last notices are delivered the next day

    # ----- the Deals page -----
    W.UI["admin"] = False
    W.do_action({"do": "act_as", "p": "P2", "sure": "1"})
    r = W.do_action({"do": "deal_offer", "side": "buy", "with": "P1", "airport": "DTT", "price": "750"})
    h = W.ROUTES["deals"]({"valueit": "buy", "pick": "P1|BOS"})
    check("F1: the Deals page lists the airline's cases with their history, offers what it could buy or sell, and values rights for "
          "it on request (%s)" % r[:40],
          "Offer sent" in r and "BC-P2-" in h and "Offer to buy landing rights" in h and "Your valuation" in h
          and "Withdraw my offer" in h and "Carrying out" in h and "Private notes of" not in h)
    W.UI["admin"] = True
    ha = W.ROUTES["deals"]({})
    ra = W.do_action({"do": "deal_withdraw", "case": [x for x in CS.cases() if CS.case(x)["Status"] == "Offered"][0]})
    check("F1: the Game Admin sees every case and makes no offers", "Game Admin: every case" in ha and ra.startswith("Rejected"))
    W.UI["admin"] = False
    facts, _ = __import__("airlinesim.pages.deals", fromlist=["data_deals"]).data_deals({})
    check("F1: the Deals page is a page of the Analytical Tool, with a key of its own, and its facts are plain data",
          WY.PAGE_MIN.get("deals") == "analytical" and WY.action_min("deal_offer") == "analytical"
          and len(set(W.PAGE_KEYS.values())) == len(W.PAGE_KEYS) and json.loads(json.dumps(facts)) == facts
          and facts["cases"][0]["history"][0]["action"] == "Offer")
    # saved and loaded
    with tempfile.TemporaryDirectory() as tmp:
        saved = SL.save_game("f1", tmp)
        before = copy.deepcopy(S.mail["Cases"])
        S.mail["Cases"] = {}
        SL.load_game("f1", tmp)
        check("F1: the cases and each side's private notes are saved with the game's mail and come back on a load",
              not str(saved).startswith("Rejected") and
              S.mail["Cases"] == before and len(before) == 6 and CS.busy_q())

    # ----- computer-run airlines, rights in use, and the C++ engine -----
    # four airlines and 400 days: with holders valuing their rights from their books and not counting on other work
    # for their aircraft, the airlines open few cases of their own, and this game has some (swaps)
    comp = [{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}, {"Name": "C", "Type": "Computer"},
            {"Name": "E", "Type": "Computer"}]
    was, force_was = ENG.WANTED[0], WK.FORCE
    try:
        WK.FORCE = False
        runs = []
        engines = (False, True) if os.path.exists(ENG.lib_file()) else (False,)
        for eng in engines:
            ENG.turn_on(eng)
            G.new_game(players=comp, config=fed_cfg(), seed=760002)
            for q in ("P1", "P2", "P3", "P4"):
                _trade_order(q, "act", Every=90)     # a search per quarter, so that the test has cases of the airlines' own
            SIM.advance_with_stops(400)
            used = [(q, a) for q, a in CS.tradable("P2")["buy"] if any(a in rt["Airports"] for rt in RO.routes_of(q))]
            # the rights whose routes carry most aircraft: surely still flown on the transfer day
            used.sort(key=lambda u: (-sum(1 for a in S.aircraft.values() if a["Route"] and u[1] in S.routes[a["Route"]]["Airports"]
                                          and a["Owner"] == u[0]), u))
            q, code = used[0]
            n_routes = len([rt for rt in RO.routes_of(q) if code in rt["Airports"]])
            # the holder values rights in use from its books; the buyer offers ten times the holder's reserve and is given
            # the cash on the eve of the transfer, so that the trade is agreed and carried out
            _trade_order(q, "act", Every=90, Bids=False)
            price = 10.0 * VAL.value_rights_now(q, code, "holder")["Reserve"]
            cid = CS.offer("P2", q, code, price)
            for _ in range(12):
                if CS.case(cid)["Status"] != "Offered":
                    break
                SIM.advance_step(1)
            if CS.case(cid)["Status"] == "Accepted":
                while U.current_day() < CS.case(cid)["TransferDay"] - 1:
                    SIM.advance_step(1)
                U.adjust_cash("P2", price, "SlotSale", "Test: cash for the trade")     # on the eve, before its policy spends it
            SIM.advance_with_stops(75)
            c = CS.case(cid)
            runs.append({"case": copy.deepcopy(c), "notes": copy.deepcopy(S.mail["Notes"]), "log": copy.deepcopy(S.mail["Log"]),
                         "books": copy.deepcopy(S.mail["Books"]), "mark": _parts_mark(), "q": q, "code": code, "n": n_routes,
                         "left": [rt["Id"] for rt in RO.routes_of(q) if code in rt["Airports"]],
                         "on_them": [a["Id"] for a in S.aircraft.values() if a["Route"] and a["Route"] not in S.routes],
                         "holders": RI.holders_of(code), "problems": PO.books_problems(),
                         "busy": any(w["Case"] == cid for w in S.mail["WindDown"]),
                         "all": copy.deepcopy(S.mail["Cases"]), "record": copy.deepcopy(S.mail["Record"]),
                         "estimates": copy.deepcopy(S.mail["Estimates"]),
                         "own": [k for k, v in S.mail["Cases"].items() if any(
                             d["Text"].startswith("Trade_rights offers") for d in (CS.notes_of(v["Offeror"], k) or {"Decisions": []})["Decisions"])],
                         "topics": sorted({m.get("Topic") for m in S.mail["Log"] if m.get("Topic")}),
                         "engine": ENG.status()["plays"] if eng else "Python"})
        x = runs[0]
        c = x["case"]
        acts = [h["Action"] for h in c["History"]]
        check("F1: two computer-run airlines negotiate by their rule to an end (%s, %s: %s; %s)" % (
            x["q"], x["code"], c["Status"], ", ".join(acts)),
              c["Status"] in ("Completed", "Rejected") and acts[0] == "Offer" and len(acts) >= 2 and "Timetables" in x["topics"]
              and len(x["notes"][x["q"]][c["Id"]]["Decisions"]) >= 1 and x["notes"][x["q"]][c["Id"]]["Reserve"] is not None)
        if c["Status"] == "Completed":
            check("F1: when rights in use are traded, the holder's routes through the airport end (%d), their aircraft are taken off, "
                  "and the routes are deleted; the books balance (left %s, aircraft %s, holders %s, %s, busy %s)" % (
                      x["n"], x["left"], x["on_them"], x["holders"], x["problems"], x["busy"]),
                  x["n"] >= 1 and not x["left"] and not x["on_them"] and x["q"] not in x["holders"] and "P2" in x["holders"]
                  and not x["problems"] and not x["busy"]
                  and len([h for h in c["History"] if h["Action"] == "Transfer"][0]["Terms"]["RoutesEnded"]) >= 1)
        if len(runs) == 2:
            y = runs[1]
            check("F1: the C++ engine plays a game with a trade (%s), and the case, both sides' notes, the mail, and the books are the "
                  "same as in Python" % y["engine"],
                  y["engine"] == "C++" and x["case"] == y["case"] and x["notes"] == y["notes"] and x["log"] == y["log"]
                  and x["books"] == y["books"])
            check("F1: and so is every part of the game", x["mark"] == y["mark"])
            check("F1: the computer-run airlines' own cases (the order Trade_rights: %d opened, %d cases in all), their records of "
                  "estimates, and the projections noted this month are the same in the engine as in Python" % (len(x["own"]), len(x["all"])),
                  x["all"] == y["all"] and x["record"] == y["record"] and x["estimates"] == y["estimates"] and len(x["own"]) >= 1
                  and len(x["record"]) >= 1)
        else:
            check("F1: no engine library for this computer in lib: the engine's trade is not compared", True)
    finally:
        ENG.turn_on(was)
        WK.FORCE = force_was


def federation_helper_checks():
    """federation stage F1: the analysis behind the deals worked out beside the clock by a helper program
    (dealworker.py): the same game on a fast and on a slow machine, in Python and in the C++ engine, and when the helper
    stops"""
    print("Federation stage F1: the deals' analysis beside the clock (the helper program)")
    from airlinesim import postoffice as PO, cases as CS, valuation as VAL, dealworker as DW, cppengine as ENG
    from airlinesim import weekly as WK
    comp = [{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}, {"Name": "C", "Type": "Computer"}]
    comp4 = comp + [{"Name": "E", "Type": "Computer"}]

    def cfg(helper=True):
        c = copy.deepcopy(D.default_config())
        c["Federation"]["On"] = True
        c["Federation"]["Helper"] = helper
        # so that the airlines open cases of their own in a short game: any number of deals started, any advantage
        # will do, and no comparison with aircraft (those limits have their own group)
        c["Federation"]["DealsPerYear"] = 0
        c["Federation"]["Advantage"] = 0.0
        c["Federation"]["AircraftYardstick"] = False
        return c

    def game(helper=True, eng=False, days=330, delay=None, kill_at=None, save_at=None):
        """a game of four computer airlines that look for an airport every 30 days; gives its fingerprint and the
        helper's figures"""
        DW.stop()
        if delay is None:
            os.environ.pop("ASIM_DEALS_DELAY", None)
        else:
            os.environ["ASIM_DEALS_DELAY"] = str(delay)
        ENG.turn_on(eng)
        G.new_game(players=comp4, config=cfg(helper), seed=760002)
        for q in ("P1", "P2", "P3", "P4"):
            _trade_order(q, "act", Every=30)
        before = dict(DW.status())
        k = 0
        while k < days:
            n = SIM.advance_step(days - k)
            k += n
            if kill_at is not None and k >= kill_at and DW._W["proc"] is not None:
                DW._W["proc"].kill()          # the helper program stops in the middle of the game
                kill_at = None
            if save_at is not None and k >= save_at and DW._W["jobs"]:
                # saved while the helper still owes figures, and played on from the save
                with tempfile.TemporaryDirectory() as tmp:
                    r = SL.save_game("helper", tmp)
                    saved.append(0 if str(r).startswith("Rejected") else len(S.mail.get("Figures") or {}))
                    G.new_game(players=comp4, config=cfg(helper), seed=5)
                    SL.load_game("helper", tmp)
                save_at = None
        after = DW.status()
        out = {"mark": _parts_mark(), "cases": copy.deepcopy(S.mail["Cases"]), "notes": copy.deepcopy(S.mail["Notes"]),
               "log": copy.deepcopy(S.mail["Log"]), "record": copy.deepcopy(S.mail["Record"]),
               "st": {x: after[x] - before[x] for x in after if x != "failed"}, "failed": after["failed"],
               "engine": ENG.status()["plays"] if eng else "Python", "problems": PO.books_problems()}
        return out

    def same(x, y):
        return all(x[k] == y[k] for k in ("mark", "cases", "notes", "log", "record"))

    def answer_days(g):
        """the days between an offer and the receiver's answer, over the game's cases"""
        out = set()
        for c in g["cases"].values():
            h = c["History"]
            if len(h) >= 2 and h[0]["Action"] == "Offer" and h[1]["By"] == c["Receiver"]:
                out.add(h[1]["Day"] - h[0]["Day"])
        return sorted(out)

    import tempfile
    saved = []

    was, force_was = ENG.WANTED[0], WK.FORCE
    try:
        WK.FORCE = False
        a = game()
        st = a["st"]
        check("helper: five days before a day whose step values something the game goes to the helper program, and that day's "
              "step takes its figures (%d copies handed over, %d figures used, %d worked out by the step "
              "itself, %d errors; %d cases)" % (st["jobs"], st["used"], st["worked_here"], st["errors"], len(a["cases"])),
              st["jobs"] >= 5 and st["used"] >= 10 and st["errors"] == 0 and not a["failed"] and len(a["cases"]) >= 2
              and st["worked_here"] * 5 <= st["used"] and not a["problems"])
        b = game(delay=0.4)
        check("helper: a slow helper (0.4 seconds more per copy) gives the same game: the clock waits for it (%.1f seconds "
              "waited, against %.1f)" % (b["st"]["waited_seconds"], a["st"]["waited_seconds"]),
              same(a, b) and b["st"]["waited_seconds"] >= 0.3 * st["jobs"] and b["st"]["jobs"] == st["jobs"])
        check("helper: an airline that answers by itself takes five days over an offer (answers after %s days)" % answer_days(a),
              answer_days(a) == [5] and CS.lead() == 5)
        c = game(kill_at=150)
        check("helper: a helper program that stops in the middle of a game is started again, and the game is the same "
              "(%d errors)" % c["st"]["errors"], same(a, c) and not c["failed"])
        v = game(save_at=100)
        check("helper: a game saved while the helper still owes figures waits for them and keeps them with its mail (%s kept); "
              "played on from the save it is the same game (but for the message that a game was loaded)" % saved,
              all(a[k] == v[k] for k in ("cases", "notes", "log", "record")) and saved and saved[0] >= 1
              and [k for k in a["mark"] if a["mark"][k] != v["mark"][k]] in ([], ["messages"]))
        if os.path.exists(ENG.lib_file()):
            e = game(eng=True)
            check("helper: the C++ engine plays the same game with the helper as Python does (%s; the copy goes as the "
                  "engine's own text)" % e["engine"], e["engine"] == "C++" and same(a, e) and e["st"]["jobs"] == st["jobs"])
        else:
            print("  (no C++ engine library here: its comparison is left out)")
        n = game(helper=False)
        check("helper: with Federation Helper false the step values everything itself on the day (no copies handed over, %d "
              "figures worked out); that is another game than with the helper" % n["st"]["worked_here"],
              n["st"]["jobs"] == 0 and n["st"]["used"] == 0 and n["st"]["worked_here"] >= 10 and len(n["cases"]) >= 2
              and not n["problems"] and answer_days(n) == [1] and not same(a, n))
        # the clock's stops
        DW.stop()
        ENG.turn_on(False)
        G.new_game(players=comp, config=cfg(), seed=760001)
        for q in ("P1", "P2", "P3"):
            _trade_order(q, "off")
        _trade_order("P2", "act", Every=30)
        start = U.current_day()
        due = CS.next_seek("P2", start) - start
        jobs = DW.status()["jobs"]
        lim = PO.limit_days(30)
        check("helper: the clock stops five days before an airline's search day (%d days away: it plays %d), and hands "
              "nothing over until then" % (due, lim),
              due >= 7 and lim == due - 5 and DW.status()["jobs"] == jobs and start + due in CS.valuing_days(start))
        for _ in range(due - 5):
            SIM.advance_step(1)
        lim = PO.limit_days(30)
        check("helper: on that day the game is handed over, once, and the clock may play up to the search day (%d days)" % lim,
              lim == 5 and DW.status()["jobs"] == jobs + 1 and PO.limit_days(30) == 5 and DW.status()["jobs"] == jobs + 1)
        check("helper: the step works on the days with business alone (the day of handing over is not one)",
              not CS.business_q(U.current_day()) and CS.business_q(start + due))
        G.new_game(players=comp, config=cfg(), seed=760001)
        check("helper: a new game drops the copy handed over for the last one", not DW._W["jobs"] and DW.collect(start + due) is None)
        S.config["Federation"]["Helper"] = False
        check("helper: Federation Helper false is read at once", not DW.wanted_q())
    finally:
        DW.stop()
        os.environ.pop("ASIM_DEALS_DELAY", None)
        ENG.turn_on(was)
        WK.FORCE = force_was


def federation_limits_checks():
    """the deal-making settings: all on the Settings page; an airline starts at most DealsPerYear deals per calendar
    year; reserves ask for a significant advantage (Advantage); a holder counts an aircraft freed at its least
    profitable other route"""
    print("Federation stage F1: the deal-making settings, one deal started per year, and deals only for a significant advantage")
    from airlinesim import postoffice as PO, cases as CS, valuation as VAL, rights as RI, settings as ST, auctions as AU
    from airlinesim import seams as SEAMS, routes as RO
    from airlinesim.pages import deals as PD
    from airlinesim.views import deals as VD

    def days(n):
        for _ in range(n):
            SIM.advance_step(1)

    base = D.default_config()["Federation"]
    flat = ST.flat(D.default_config())
    check("limits: every deal-making setting is a value of the game's settings (Federation), with the value the code falls "
          "back on, and the Settings page explains each (%d settings)" % len(VAL.DEFAULTS),
          all(k in base and base[k] == v and type(base[k]) is type(v) for k, v in VAL.DEFAULTS.items())
          and all("Federation." + k in flat and ST.explain("Federation." + k)[0] for k in VAL.DEFAULTS)
          and base["DealsPerYear"] == 1 and base["Advantage"] == 0.25)
    cfg = copy.deepcopy(D.default_config())
    cfg["Federation"]["On"] = True
    cfg["Federation"]["Helper"] = False
    players = [{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Human"}, {"Name": "C", "Type": "Computer"},
               {"Name": "E", "Type": "Computer"}]
    G.new_game(players=players, config=cfg, seed=770011)
    for p in ("P3", "P4"):
        _trade_order(p, "off")
    date = list(U.current_date())
    for code in ("CHI", "DTT"):
        RI.grant_rights("P1", code, 4000.0, date, date)
    RI.grant_rights("P2", "PIT", 4000.0, date, date)
    # ----- one deal started per year -----
    c1 = CS.offer("P2", "P1", "CHI", 5000.0)
    r2 = CS.offer("P2", "P1", "DTT", 5000.0)
    r3 = CS.open_sale("P2", "PIT")
    r4 = CS.offer("P2", "P1", "PIT", 5000.0, "sell")
    check("limits: an airline that has started a deal this year cannot start another: no offer to buy, no offer to sell, no "
          "sale by bids (%s)" % r2[:110],
          not c1.startswith("Rejected") and all(x.startswith("Rejected") and "at most 1 per year" in x for x in (r2, r3, r4))
          and len(CS.started("P2")) == 1 and CS.start_problem("P2") and not CS.start_problem("P1"))
    days(1)
    r5 = CS.counter("P1", c1, 9000.0)
    days(1)
    r6 = CS.reject("P2", c1)
    check("limits: answering is not starting: the other side may counter, and the airline may answer; a deal that fails "
          "still counts as started",
          not r5.startswith("Rejected") and not r6.startswith("Rejected") and CS.case(c1)["Status"] == "Rejected"
          and CS.offer("P2", "P1", "DTT", 5000.0).startswith("Rejected"))
    c2 = CS.offer("P1", "P2", "PIT", 5000.0)
    days(1)
    s1 = CS.open_sale("P2", "PIT", from_case=c2)
    check("limits: a holder that has started its deal this year may still answer a first offer by opening a sale by bids, "
          "which is an answer and is not counted (%s)" % str(s1)[:40],
          not str(s1).startswith("Rejected") and CS.case(s1)["Status"] == "ForSale" and len(CS.started("P2")) == 1
          and len(CS.started("P1")) == 1)
    f, _b = PD.data_deals({})
    html = VD.page_deals({})
    check("limits: the Deals page says how many deals the airline has started this year, and states both limits",
          "started_this_year" in f and "at most one deal per calendar year" in html and "significant advantage" in html
          and "25%" in html)
    S.config["Federation"]["DealsPerYear"] = 2
    c3 = CS.offer("P2", "P1", "DTT", 5000.0)
    check("limits: the limit is the setting Federation DealsPerYear; with 2, a second deal may be started, and not a third",
          not c3.startswith("Rejected") and bool(CS.start_problem("P2")))
    S.config["Federation"]["DealsPerYear"] = 0
    check("limits: with DealsPerYear 0 there is no limit", not CS.start_problem("P2"))
    S.config["Federation"]["DealsPerYear"] = 1
    for cid in (c3,):
        CS.withdraw("P2", cid)
    year = U.current_year()
    while U.current_year() == year:
        SIM.advance_to_next_month()
    check("limits: the count begins again on the 1st of January (%d started in %d, none yet in %d)" % (
        len(CS.started("P2", year)), year, year + 1),
        len(CS.started("P2", year)) == 2 and not CS.started("P2") and not CS.start_problem("P2"))
    # ----- a significant advantage -----
    ok = n = 0
    said = 0
    for p in ("P3", "P4"):
        for r in RI.rights_of(p):
            code = r["Airport"]
            if code == U.home_base(p):
                continue
            v = VAL.value_rights_now(p, code, "holder")
            if v["Value"] is None:
                continue
            n += 1
            floor = SEAMS.bank().auction_bid(r["Price"]) if AU.auctions_on_q() else 0.0
            ok += v["Reserve"] == float(round(1.25 * max(v["Value"], floor, 0.0)))
            said += any("significant advantage" in a for a in v["Assumptions"])
    check("limits: a holder's reserve is a quarter above what the rights are worth to it (its valuation, or the bank's bid if "
          "that is more), and its assumptions say so (%d holdings)" % n, n >= 4 and ok == n and said == n)
    held = sorted({r["Airport"] for r in RI.rights_of("P4")} - {r["Airport"] for r in RI.rights_of("P3")} - {U.home_base("P4")})
    vb = [VAL.value_rights_now("P3", code, "buyer", cash_cap=False) for code in held]
    vb = [v for v in vb if v["Value"] is not None and v["Value"] > 0]
    check("limits: a buyer's reserve is at most its valuation less the advantage: the rights must be worth a quarter more to "
          "it than they cost (%d airports)" % len(vb),
          len(vb) >= 1 and all(v["Reserve"] <= round(v["Value"] / 1.25) + 1 and any("significant advantage" in a for a in v["Assumptions"])
                               for v in vb))
    capped = [v for v in vb if "AircraftCap" in v]
    check("limits: while a buyer can still add aircraft, the rights are worth no more to it than the aircraft that would earn "
          "the same per month on its other routes cost (%d airports; %s)" % (
              len(capped), U.fmt_money(capped[0]["AircraftCap"]) if capped else "none"),
          len(capped) >= 1 and all(v["Reserve"] <= round(v["AircraftCap"] / 1.25) + 1 for v in capped)
          and all(abs(v["AircraftCap"] - v["PerMonth"] / v["Detail"]["Elsewhere"] * D.aircraft_price(v["Detail"]["Type"])) < 1e-6 for v in capped)
          and any(any("cash not spent on them" in a for a in v["Assumptions"]) for v in capped))
    was_limit = S.config.get("MaxFleetSize", 100)
    S.config["MaxFleetSize"] = 1
    full = [VAL.value_rights_now("P3", v["Airport"], "buyer", cash_cap=False) for v in capped]
    S.config["MaxFleetSize"] = was_limit
    check("limits: an airline whose fleet is at its limit cannot add aircraft, so that does not hold its valuation down",
          len(full) >= 1 and all("AircraftCap" not in v for v in full))
    probs = ST.change_game({"Federation.Advantage": "0"})[1]
    v0 = [VAL.value_rights_now("P3", v["Airport"], "buyer", cash_cap=False) for v in vb]
    check("limits: Advantage is changed on the Settings page for the game in progress; with 0 any advantage will do, and the "
          "reserves are the valuations", not probs and VAL.advantage() == 0.0
          and all(a["Reserve"] >= b["Reserve"] and not any("significant advantage" in x for x in a["Assumptions"]) for a, b in zip(v0, vb)))
    ST.change_game({"Federation.Advantage": "0.25"})
    # ----- an offer between worth and reserve is not accepted -----
    hs = []
    for r in RI.rights_of("P3"):
        code = r["Airport"]
        if code != U.home_base("P3") and not CS.trade_problem("P1", "P3", code):
            v = VAL.value_rights_now("P3", code, "holder")
            if v["Reserve"] and v["Reserve"] > 1000:
                hs.append((code, v))
    code, v = hs[0]
    worth = v["Reserve"] / 1.25
    S.players["P1"]["Cash"] += 100 * v["Reserve"]
    ca = CS.offer("P1", "P3", code, float(round(worth * 1.1)))
    days(2)
    a1 = CS.case(ca)["Status"]
    check("limits: a computer-run holder does not accept a price above what the rights are worth to it but below its reserve "
          "(offered %s, worth %s, reserve %s: %s)" % (U.fmt_money(worth * 1.1), U.fmt_money(worth), U.fmt_money(v["Reserve"]), a1),
          a1 in ("Countered", "Rejected") and "Rejected" not in ca)
    # ----- what a holder gives up -----
    tried = good = unflown = 0
    for p in ("P3", "P4"):
        for r in RI.rights_of(p):
            code = r["Airport"]
            st = VAL.holder_stream(p, code)
            if st["Aircraft"]:
                tried += 1
                good += (st["PerMonth"] == st["Through"] and st["Elsewhere"] is None
                         and any("aircraft freed" in x for x in st["LeftOut"]))
            elif st["Routes"]:
                unflown += 1
    check("limits: a holder counts the whole profit of its routes through the airport as what a sale would cost it; "
          "what the aircraft freed would earn elsewhere is not taken off, and is listed as left out (%d airports)" % tried,
          tried >= 4 and good == tried)
    from airlinesim import reports as RP
    books = both = 0
    for p in ("P3", "P4"):
        rows = {x["Route"]: x["Profit"] for x in RP.route_summary_report(p, "LastMonth")}
        for r in RI.rights_of(p):
            code = r["Airport"]
            mine, seen = VAL.holder_stream(p, code), VAL.holder_stream(p, code, own=False)
            if not mine["Aircraft"]:
                continue
            rids = [x["Id"] for x in VAL._routes_through(p, code) if VAL._flown(x) and x["Id"] in rows]
            if not rids:
                continue
            both += 1
            books += (abs(mine["Actual"] - sum(rows[x] for x in rids)) < 1e-6 and seen["Actual"] == 0.0
                      and abs(seen["Through"] - sum(VAL._profit(x["Id"]) for x in VAL._routes_through(p, code) if VAL._flown(x))) < 1e-6
                      and any("by its books" in x for x in mine["Assumptions"]) and any("projected" in x for x in seen["Assumptions"]))
    code = [r["Airport"] for r in RI.rights_of("P3") if r["Airport"] != U.home_base("P3") and VAL.holder_stream("P3", r["Airport"])["Aircraft"]][0]
    t = {"Airport": code, "Holder": "P3", "Buyer": "P4", "Price": None}
    hv, bv = CS.view("P3", t), CS.view("P4", t)
    check("limits: a holder values its own routes from its books (what each earned last month); another airline's estimate "
          "of it is made from projections, without its books (%d airports; %s: the holder's reserve %s, the buyer's estimate "
          "of it %s)" % (both, code, U.fmt_money(hv[0]), U.fmt_money(bv[1])),
          both >= 4 and books == both and hv[0] == VAL.value_rights_now("P3", code, "holder")["Reserve"]
          and bv[1] == VAL.value_rights_now("P3", code, "holder", own=False)["Reserve"])


def federation_banker_checks():
    """the Investment Banker's report on an airport where no slot is free (banker.py): what the airline is likely to
    gain over the years it chooses, what each holder is likely to ask, its price, and the Deals page"""
    print("Federation stage F1: the Investment Banker's report on an airport")
    from airlinesim import postoffice as PO, cases as CS, valuation as VAL, rights as RI, banker as BK, market as MK, web as W
    from airlinesim import settings as ST
    cfg = copy.deepcopy(D.default_config())
    cfg["Federation"]["On"] = True
    cfg["Federation"]["Helper"] = False
    players = [{"Name": "Me", "Type": "Human"}, {"Name": "B", "Type": "Computer"}, {"Name": "C", "Type": "Computer"},
               {"Name": "E", "Type": "Computer"}]
    G.new_game(players=players, config=cfg, seed=770021)
    for _ in range(14):
        SIM.advance_to_next_month()
    aps = BK.airports("P1")
    check("banker: an airline may ask about the airports where it holds no rights, other airlines do, and no slot is free "
          "for it (%d airports)" % len(aps),
          len(aps) >= 3 and all(not RI.rights_held_q("P1", c) and not RI.purchasable_q("P1", c) for c in aps))
    free = [c for c in D.airport_codes() if RI.purchasable_q("P1", c)]
    bad = [BK.report("P1", "QQQ", 5), BK.report("P1", U.home_base("P1"), 5), BK.report("P1", aps[0], 0),
           BK.report("P1", aps[0], 31)] + ([BK.report("P1", free[0], 5)] if free else [])
    check("banker: no report on an airport there is none, on one the airline holds, over years outside 1 to 30, or on an "
          "airport where a slot is still free (it says the airport sells it) (%s)" % str(bad[-1])[:80],
          all(isinstance(x, str) and x.startswith("Rejected") for x in bad) and (not free or "slot is still free" in bad[-1])
          and not BK.reports("P1"))
    check("banker: the report costs more than a detailed market study, and its price grows with prices (%s against %s)" % (
        U.fmt_money(BK.cost()), U.fmt_money(MK.cost("detailed"))),
        BK.cost() > MK.cost("detailed") and BK.cost() == float(round(25000 * D.price_level(U.current_year())))
        and BK.cost(1960) > BK.cost(1946))
    # an airport whose rights would gain the airline something
    code = [c for c in aps if (VAL.buyer_stream("P1", c)["PerMonth"] or 0.0) > 0][0]
    cash, n_cases, mail_n = S.players["P1"]["Cash"], len(CS.cases()), len(S.mail["Log"]) + len(S.mail["Pending"])
    seed_state = copy.deepcopy(S.clock)
    r = BK.report("P1", code, 5)
    g = r["Gain"]
    check("banker: buying a report takes its price from the airline's cash as a study, starts no deal, sends no mail, and "
          "leaves the game's clock and random numbers as they were",
          abs(cash - S.players["P1"]["Cash"] - r["Cost"]) < 0.005 and r["Cost"] == BK.cost() and len(CS.cases()) == n_cases
          and len(S.mail["Log"]) + len(S.mail["Pending"]) == mail_n and S.clock == seed_state and not CS.started("P1")
          )
    st = VAL.buyer_stream("P1", code)
    f = VAL.forecast(st["Pairs"])
    k = VAL.track_record("P1")["Factor"] or 1.0
    rate = VAL.rate_now()[0]
    check("banker: (a) the gain is the best new route's gain per month, extended by the growth of the past over the years "
          "asked for: added up in the dollars of each year, and brought back to today (%s per month, %s over 5 years, worth %s today)" % (
              U.fmt_money(g["PerMonth"]), U.fmt_money(g["Total"]), U.fmt_money(g["Value"])),
          g["PerMonth"] == st["PerMonth"] and g["Years"] == 5 and g["Route"] == st["Route"]
          and abs(g["Value"] - k * st["PerMonth"] * VAL.annuity(rate, f["Growth"], 60)) < 1.0
          and g["Total"] > g["Value"] > 0 and len(g["Assumptions"]) >= 3)
    r10 = BK.gain("P1", code, 10)
    check("banker: over more years the gain is more", r10["Value"] > g["Value"] and r10["Total"] > 2 * g["Total"] * 0.99)
    hs = r["Holders"]
    sellers = [h for h in hs if h["CanSell"] and h["Asks"] is not None]
    true = {h["Airline"]: VAL.value_rights_now(h["Airline"], code, "holder")["Reserve"] for h in sellers}
    check("banker: (b) every airline with rights there is listed; for each that could sell, the least it is likely to accept "
          "is the banker's estimate of the holder's own reserve, off by its error (within 2.5 standard deviations), with a "
          "range of one standard deviation either way (%d holders, %d could sell)" % (len(hs), len(sellers)),
          len(sellers) >= 1 and {h["Airline"] for h in hs} >= set(RI.holders_of(code)) - {"P1"}
          and all(true[h["Airline"]] * math.exp(-0.26) <= h["Asks"] <= true[h["Airline"]] * math.exp(0.26)
                  and h["Low"] < h["Asks"] < h["High"] and abs(h["Left"] - (g["Value"] - h["Asks"])) < 1.0 and h["Words"]
                  for h in sellers)
          and any(h["Asks"] != true[h["Airline"]] for h in sellers))
    r2 = BK.report("P1", code, 5)
    check("banker: the same report bought again in the same month says the same thing, and is charged again",
          r2["Holders"] == r["Holders"] and r2["Gain"] == r["Gain"] and abs(cash - S.players["P1"]["Cash"] - 2 * r["Cost"]) < 0.005)
    homes = [(q, U.home_base(q)) for q in ("P2", "P3", "P4") if U.home_base(q) in aps]
    if homes:
        q, hb = homes[0]
        rh = BK.report("P1", hb, 5)
        row = [h for h in rh["Holders"] if h["Airline"] == q][0]
        check("banker: an airline whose home base the airport is cannot sell, and the report says so (%s at %s)" % (q, hb),
              not row["CanSell"] and row["Asks"] is None and "home base" in row["Why"])
    S.config["Federation"]["BankerKept"] = 2
    BK.report("P1", aps[1], 3)
    check("banker: the last BankerKept reports are kept with the game's mail, the latest first",
          len(BK.reports("P1")) == 2 and BK.reports("P1")[0]["Airport"] == aps[1] and BK.reports("P1")[0]["Years"] == 3)
    poor = S.players["P1"]["Cash"]
    S.players["P1"]["Cash"] = 10.0
    rp = BK.report("P1", code, 5)
    S.players["P1"]["Cash"] = poor
    check("banker: an airline without the price in cash gets no report (%s)" % str(rp)[:70],
          isinstance(rp, str) and rp.startswith("Rejected") and "costs" in rp)
    W.UI["player"] = "P1"
    W.UI["admin"] = False
    res = W.do_action({"do": "deal_banker", "airport": code, "years": "7"})
    html = W.ROUTES["deals"]({})
    facts, buttons = __import__("airlinesim.pages.deals", fromlist=["data_deals"]).data_deals({})
    check("banker: the Deals page has Ask the Investment Banker with its price, and shows the reports: the gain, and a row "
          "for each holder (%s)" % res[:60],
          "Investment Banker's report on %s bought" % code in res and "Ask the Investment Banker about an airport" in html
          and "Least it is likely to accept" in html and "over 7 years" in html and "deal_banker" in buttons
          and facts["banker"]["reports"][0]["years"] == 7 and json.loads(json.dumps(facts)) == facts)
    bad_years = W.do_action({"do": "deal_banker", "airport": code, "years": "2.5"})
    W.UI["admin"] = True
    adm = W.do_action({"do": "deal_banker", "airport": code, "years": "5"})
    W.UI["admin"] = False
    check("banker: the years are a whole number, and the Game Admin buys no report",
          bad_years.startswith("Rejected") and adm.startswith("Rejected"))
    with tempfile.TemporaryDirectory() as tmp:
        SL.save_game("banker", tmp)
        before = copy.deepcopy(S.mail["BankerReports"])
        S.mail["BankerReports"] = {}
        SL.load_game("banker", tmp)
        check("banker: the reports are saved with the game and come back on a load", S.mail["BankerReports"] == before and len(before["P1"]) == 2)
    ST.change_game({"Federation.Trade": "false"})
    off = BK.report("P1", code, 5)
    ST.change_game({"Federation.Trade": "true"})
    check("banker: with deals switched off there is no report to buy", isinstance(off, str) and off.startswith("Rejected"))
    check("banker: its three figures are settings of the game, explained on the Settings page",
          all(ST.explain("Federation." + k)[0] for k in ("BankerReportCost", "BankerError", "BankerKept")))


def federation_f1b_checks():
    """federation stage F1, second part: the order Trade_rights, swaps, sales by bids, the record of estimates, the
    Timetables and ForSale topics, and the Deals page's new buttons"""
    print("Federation stage F1, second part: Trade_rights, swaps, sales by bids, and the record of estimates")
    import tempfile
    from airlinesim import postoffice as PO, cases as CS, valuation as VAL, rights as RI, policy as POL, web as W

    def days(n):
        for _ in range(n):
            SIM.advance_step(1)

    def to_day(d):
        while U.current_day() < d:
            SIM.advance_step(1)

    def told(p, text):
        return any(m["Player"] == p and text in m["Text"] for m in S.messages)

    cfg = copy.deepcopy(D.default_config())
    cfg["Federation"]["On"] = True
    cfg["Federation"]["Helper"] = False     # these checks value on the day itself; the helper has its own group
    cfg["Federation"]["DealsPerYear"] = 0     # as these checks were written: any number of deals started,
    cfg["Federation"]["Advantage"] = 0.0      # and any advantage will do; the two limits have their own group
    cfg["Federation"]["AircraftYardstick"] = False
    players = [{"Name": "A", "Type": "Human"}, {"Name": "B", "Type": "Human"}, {"Name": "C", "Type": "Human"},
               {"Name": "D", "Type": "Computer"}]
    G.new_game(players=players, config=cfg, seed=770002)

    # ----- the order -----
    o = POL.ORDER_BY_KEY["TradeRights"]
    check("F1b: Trade_rights is a policy order of the Rights area, off unless a policy turns it on; Autopilot and Coverage turn it on",
          o["Title"] == "Trade_rights" and o["Area"] == "Rights" and CS.order_of("P1")[0] == "off" and CS.order_of("P4")[0] == "act"
          and "TradeRights act" in POL.PRESETS["Autopilot"] and "TradeRights act" in POL.PRESETS["Coverage"]
          and "TradeRights off" in POL.PRESETS["Simple"])
    text = POL.PRESETS["Off"].replace("TradeRights off every=365", "Trade_rights suggest every=30")
    r = POL.set_policy_text("P3", text)
    check("F1b: the order is written Trade_rights in a policy's text, with its settings (%s)" % str(r)[:50],
          CS.order_of("P3") == ("suggest", {"Every": 30, "Consider": 3, "MaxOpen": 1, "RetryMonths": 12, "Bids": True, "Swap": True}))
    _trade_order("P3", "off")
    pol = S.players["P4"]["Policy"]
    kept = pol["Orders"].pop("TradeRights")
    old = CS.order_of("P4")
    pol["Orders"]["TradeRights"] = kept
    check("F1b: a policy saved before the order existed has it off", old[0] == "off" and old[1]["Every"] == 365)
    start = U.current_day()
    due = [d for d in range(start, start + 800) if CS.seek_due_q("P4", d)]
    check("F1b: an airline's search days come every Every days counted from the game's first day, each airline on a day of its own, "
          "and the clock never plays past one (%s)" % [d - start for d in due],
          [d - start for d in due] == [273, 638] and CS.next_seek("P4", start) == start + 273
          and CS.next_seek("P4", start + 273) == start + 638 and CS.next_seek("P2", start) == start + 91
          and PO.limit_days(30) == 30 and PO.limit_days(300) == 31 and CS.busy_q() and not CS.seek_due_q("P1", start))
    S.config["Federation"]["Trade"] = False
    off = (CS.busy_q(), PO.limit_days(30), CS.offer("P2", "P1", "CHI", 5.0), CS.open_sale("P1", "CHI"))
    S.config["Federation"]["Trade"] = True
    check("F1b: with Federation Trade false no airline deals in landing rights: no searches, no offers, no sales (%s)" % off[2][:40],
          off[:2] == (False, 30) and off[2].startswith("Rejected") and "switched off" in off[2] and off[3].startswith("Rejected") and CS.busy_q())
    _trade_order("P4", "off")
    check("F1b: with no case open and every airline's order off, the federation does not hold the clock", not CS.busy_q() and PO.limit_days(30) == 30)

    # ----- a swap by hand -----
    date = list(U.current_date())
    RI.grant_rights("P1", "CHI", 4000.0, date, date)
    RI.grant_rights("P1", "BOS", 900.0, date, date)
    RI.grant_rights("P1", "PHL", 800.0, date, date)
    RI.grant_rights("P2", "DTT", 3000.0, date, date)
    bad = [CS.offer("P2", "P1", "CHI", 0.0), CS.offer("P2", "P1", "CHI", 10.0, swap="CHI"), CS.offer("P2", "P1", "CHI", 10.0, swap="MIA"),
           CS.offer("P2", "P1", "CHI", 10.0, swap=U.home_base("P2")), CS.offer("P2", "P1", "CHI", "x", swap="DTT")]
    check("F1b: a swap is refused for an airport the buyer does not hold, for its home base, for the same airport, or with cash that "
          "is not a number; without a swap the price must be above zero", all(x.startswith("Rejected") for x in bad) and not CS.cases())
    sw = CS.offer("P2", "P1", "CHI", -2000.0, swap="DTT")
    c = CS.case(sw)
    check("F1b: a swap is one case with two things given: the buyer's airport passes to the holder, and the cash may go either way "
          "(%s)" % CS.terms_text(c["Terms"])[:90],
          c["Kind"] == "RightsSwap" and c["Terms"] == {"Airport": "CHI", "Holder": "P1", "Buyer": "P2", "Price": -2000.0, "Swap": "DTT"}
          and "A pays B $2,000" in CS.terms_text(c["Terms"]))
    days(1)
    r1 = CS.counter("P1", sw, -500.0)
    days(1)
    r2 = CS.accept("P2", sw)
    to_day(c["TransferDay"])
    acts = [(h["Action"], h["By"], h["To"]) for h in c["History"]]
    check("F1b: on the transfer day both rights change holder, each keeps the price it was booked at, and the cash is paid "
          "(%s; %s)" % (r1[:30], r2[:40]),
          c["Status"] == "Completed" and RI.rights_effective_q("P2", "CHI") and RI.rights_effective_q("P1", "DTT")
          and not RI.rights_held_q("P1", "CHI") and not RI.rights_held_q("P2", "DTT")
          and RI.rights_record("P2", "CHI")["Price"] == 4000.0 and RI.rights_record("P1", "DTT")["Price"] == 3000.0
          and [(e["Player"], e["Category"], e["Amount"]) for e in S.ledger if "deal " + sw in e["Detail"]]
          == [("P1", "SlotPurchase", -500.0), ("P2", "SlotSale", 500.0)]
          and acts[-4:] == [("Payment", "P1", "P2"), ("Transfer", "P1", "P2"), ("Transfer", "P2", "P1"), ("Complete", None, None)])
    sw2 = CS.offer("P1", "P2", "CHI", 0.0, "buy", swap="DTT")
    days(1)
    CS.accept("P2", sw2)
    to_day(CS.case(sw2)["TransferDay"])
    check("F1b: a swap with no cash has no payment step, and nobody's cash changes",
          CS.case(sw2)["Status"] == "Completed" and RI.rights_held_q("P1", "CHI") and RI.rights_held_q("P2", "DTT")
          and "Payment" not in [h["Action"] for h in CS.case(sw2)["History"]]
          and not [e for e in S.ledger if "deal " + sw2 in e["Detail"]])

    # ----- a sale by bids, by hand -----
    bad = [CS.open_sale("P2", "CHI"), CS.open_sale("P1", U.home_base("P1")), CS.open_sale("P1", "QQQ")]
    sale = CS.open_sale("P1", "BOS")
    c = CS.case(sale)
    today = U.current_day()
    check("F1b: a holder offers its rights to every airline in a sale by sealed bids: bids due in ten days, the seller's choice "
          "ten days after; not rights it does not hold, not its home base, not twice (%s)" % sale,
          all(x.startswith("Rejected") for x in bad) and c["Kind"] == "RightsSale" and c["Status"] == "ForSale"
          and c["BidsDue"] == today + 10 and c["AnswerDue"] == today + 20 and CS.open_sale("P1", "BOS").startswith("Rejected")
          and c["History"][0]["Action"] == "Open sale" and CS.awaiting(c) is None
          and any(x["Kind"] == "ForSale" and x.get("Topic") == "ForSale" and x["Body"]["Airport"] == "BOS" for x in S.mail["Pending"]))
    early = CS.bid("P2", sale, 700.0)
    check("F1b: the notice reaches the other airlines the next day: no bid on the day the sale opens; and the clock stops for the "
          "bids' due date (%s)" % early[:40], early.startswith("Rejected") and "tomorrow" in early and PO.limit_days(30) == 1)
    days(1)
    check("F1b: every airline is subscribed to the topic ForSale and finds the notice in its box",
          all(any(x["Kind"] == "ForSale" and x["Body"]["Case"] == sale for x in PO.box(p)) for p in ("P2", "P3", "P4"))
          and "Timetables" not in PO.subscriptions("P2") and PO.limit_days(30) == 10)
    b1 = CS.bid("P2", sale, 700.0)
    b2 = CS.bid("P3", sale, 950.0)
    b3 = CS.bid("P2", sale, 800.0)
    bad = [CS.bid("P1", sale, 5.0), CS.bid("P2", sale, 0.0), CS.award("P1", sale), CS.award("P2", sale)]
    check("F1b: bids are sealed: an airline sees its own bid, never another's, and the seller sees a bid from the day after it was "
          "sent; a later bid takes the place of an earlier one; the seller cannot bid, nor choose before the due date (%s)" % b3[:30],
          not b1.startswith("Rejected") and not b2.startswith("Rejected") and c["Bids"]["P2"]["Price"] == 800.0
          and all(x.startswith("Rejected") for x in bad)
          and [h["By"] for h in CS.visible_history(c, "P2") if h["Action"] == "Bid"] == ["P2", "P2"]
          and [h["By"] for h in CS.visible_history(c, "P3") if h["Action"] == "Bid"] == ["P3"]
          and not [h for h in CS.visible_history(c, "P1") if h["Action"] == "Bid"])
    days(1)
    check("F1b: the next day the seller sees the bids", len([h for h in CS.visible_history(c, "P1") if h["Action"] == "Bid"]) == 3)
    to_day(c["BidsDue"] + 1)
    late = CS.bid("P3", sale, 2000.0)
    aw = CS.award("P1", sale)
    check("F1b: after the due date no bid is taken; the seller takes the best bid, the rights are to pass to its bidder on the 1st of "
          "the next month, and the others are told they were not chosen (%s)" % aw[:60],
          late.startswith("Rejected") and c["Status"] == "Accepted" and c["Terms"]["Buyer"] == "P3" and c["Terms"]["Price"] == 950.0
          and c["Receiver"] == "P3" and c["History"][-1]["Action"] == "Award"
          and any(x["Kind"] == "Answer" and x["Body"].get("Answer") == "NotChosen" and x["To"] == "P2" for x in S.mail["Pending"]))
    to_day(c["TransferDay"])
    check("F1b: and the sale is carried out as any trade", c["Status"] == "Completed" and RI.rights_effective_q("P3", "BOS")
          and RI.rights_record("P3", "BOS")["Price"] == 950.0 and not PO.books_problems())
    # rights already agreed to pass are not dealt in twice
    date = list(U.current_date())
    RI.grant_rights("P1", "SFO", 700.0, date, date)
    d1 = CS.offer("P2", "P1", "SFO", 900.0)
    d2 = CS.offer("P3", "P1", "SFO", 950.0)
    days(1)
    a1 = CS.accept("P1", d1)
    a2 = CS.accept("P1", d2)
    check("F1b: rights already agreed to pass to one airline cannot be agreed, offered, or put up for sale again (%s)" % a2[:70],
          not a1.startswith("Rejected") and a2.startswith("Rejected") and "already agreed to pass" in a2
          and CS.open_sale("P1", "SFO").startswith("Rejected") and CS.offer("P4", "P1", "SFO", 5.0).startswith("Rejected"))
    CS.reject("P1", d2)
    to_day(CS.case(d1)["TransferDay"])
    check("F1b: and the first agreement is carried out", CS.case(d1)["Status"] == "Completed" and RI.rights_held_q("P2", "SFO"))
        # the answer to a first offer; a seller who does not choose; a sale ended
    of = CS.offer("P2", "P1", "PHL", 600.0)
    days(1)
    s2 = CS.open_sale("P1", "PHL", from_case=of)
    c2 = CS.case(s2)
    check("F1b: a holder may answer a first offer by opening a sale by bids: the offer stands as a bid there, and its own case is "
          "closed (%s from %s)" % (s2, of),
          CS.case(of)["Status"] == "Rejected" and CS.case(of)["Sale"] == s2 and CS.case(of)["History"][-1]["Action"] == "To sale by bids"
          and c2["From"] == of and c2["Bids"]["P2"]["Price"] == 600.0 and told("P2", "stands as a bid"))
    to_day(c2["AnswerDue"] + 1)
    s3 = CS.open_sale("P1", "PHL")
    r3 = CS.withdraw("P1", s3)
    check("F1b: a sale whose seller chooses no bid by the due date lapses; a seller may end its sale without selling (%s)" % c2.get("LapsedBecause"),
          c2["Status"] == "Lapsed" and "chose no bid" in c2["LapsedBecause"] and RI.rights_held_q("P1", "PHL")
          and CS.case(s3)["Status"] == "Withdrawn" and not r3.startswith("Rejected")
          and not CS.open_cases() and (days(1) or True) and not CS.busy_q())     # the last notices are delivered the next day

    # ----- the record of estimates -----
    S.mail["Record"] = {}
    v0 = VAL.value_rights("P1", "PHL", "holder")
    S.mail["Record"]["P1"] = [{"Month": i, "Estimated": 100.0, "Earned": 80.0, "Routes": 2} for i in (1, 2, 3)]
    tr = VAL.track_record("P1")
    pooled = VAL.track_record("P2")
    S.mail["Record"]["P2"] = [{"Month": i, "Estimated": 100.0, "Earned": 900.0, "Routes": 2} for i in (1, 2, 3)]
    high = VAL.track_record("P2")
    S.mail["Record"]["P2"] = [{"Month": i, "Estimated": 100.0, "Earned": -50.0, "Routes": 2} for i in (1, 2, 3)]
    low = VAL.track_record("P2")
    S.mail["Record"] = {"P1": [{"Month": 1, "Estimated": 100.0, "Earned": 80.0, "Routes": 2}]}
    few = VAL.track_record("P1")
    S.mail["Record"] = {}
    check("F1b: an airline scales a new estimate by its own record: what its routes earned over what it had estimated (%s)" % tr["Words"][:60],
          tr["Factor"] == 0.8 and tr["Own"] and tr["Months"] == 3 and "0.80" in tr["Words"])
    check("F1b: an airline without three months of its own uses every airline's record; the scaling is never below 0 or above 2; "
          "with no record the estimate is used as it is, and the valuation says so (%s)" % few["Words"][:50],
          pooled["Factor"] == 0.8 and not pooled["Own"] and high["Factor"] == 2.0 and low["Factor"] == 0.0 and few["Factor"] is None
          and any("fewer than 3 months" in x for x in v0["LeftOut"]) and "TrackRecord" in v0)

    # ----- Trade_rights for a person's airline: suggest and act -----
    _trade_order("P2", "suggest")
    c5 = CS.offer("P1", "P2", "PHL", 700.0, "sell")
    lim = PO.limit_days(30)
    days(1)
    check("F1b: with Trade_rights on suggest the person is told what the order would answer on the day the offer arrives, and the "
          "answer stays theirs", lim == 1 and told("P2", "Trade_rights suggests") and CS.case(c5)["Status"] == "Offered"
          and CS.notes_of("P2", c5)["Decisions"][0]["Text"].startswith("Trade_rights suggests"))
    _trade_order("P2", "act")
    days(1)
    check("F1b: with Trade_rights on act the person's airline answers by itself (%s)" % CS.case(c5)["Status"],
          CS.case(c5)["Status"] in ("Countered", "Accepted", "Rejected") and len(CS.notes_of("P2", c5)["Decisions"]) == 2)
    _trade_order("P2", "off")
    if CS.case(c5)["Status"] == "Countered":
        CS.reject("P1", c5)
    for k in [k for k, v in CS.cases().items() if v["Status"] == "Accepted"]:
        to_day(CS.case(k)["TransferDay"])

    # ----- the Deals page -----
    W.UI["admin"] = False
    date = list(U.current_date())
    homes = [U.home_base(p) for p in S.players]
    m1, m2 = [x for x in ("MIA", "ATL", "DEN", "SEA", "MSY") if x not in homes and not RI.holders_of(x)][:2]
    for code in (m1, m2):
        RI.grant_rights("P1", code, 500.0, date, date)
    W.do_action({"do": "act_as", "p": "P1", "sure": "1"})
    r = W.do_action({"do": "deal_sale", "airport": m1})
    sid = [k for k, v in CS.cases().items() if v["Status"] == "ForSale"][0]
    hs = W.ROUTES["deals"]({"valueit": "sell", "pick": m2})
    days(1)
    W.do_action({"do": "act_as", "p": "P2", "sure": "1"})
    hb = W.ROUTES["deals"]({"valueit": "buy", "pick": "P1|" + m2})
    rb = W.do_action({"do": "deal_bid", "case": sid, "price": "640"})
    ro = W.do_action({"do": "deal_offer", "side": "buy", "with": "P1", "airport": m2, "swap": "DTT", "price": ""})
    check("F1b: the Deals page opens a sale by bids, shows it to the airlines that could bid, takes a sealed bid, and offers a swap "
          "(%s; %s; %s)" % (r[:30], rb[:20], ro[:20]),
          "Sale by bids opened" in r and "Or open a sale by bids" in hs and "End the sale without selling" in hs
          and "Send sealed bid" in hb and "Or a swap" in hb and "Your record of your own estimates" in hb
          and "Bid sent" in rb and "Offer sent" in ro and "Your order Trade_rights is" in hb)
    facts, _ = __import__("airlinesim.pages.deals", fromlist=["data_deals"]).data_deals({})
    mine = [x for x in facts["cases"] if x["id"] == sid][0]
    check("F1b: its facts are plain data; a bidder's facts hold its own bid alone",
          json.loads(json.dumps(facts)) == facts and [b["airline"] for b in mine["bids"]] == ["P2"] and mine["can_bid"]
          and not mine["can_award"])
    with tempfile.TemporaryDirectory() as tmp:
        S.mail["Record"]["P1"] = [{"Month": 1, "Estimated": 10.0, "Earned": 8.0, "Routes": 1}]
        saved = SL.save_game("f1b", tmp)
        before = copy.deepcopy(S.mail)
        S.mail["Cases"], S.mail["Record"] = {}, {}
        SL.load_game("f1b", tmp)
        check("F1b: sales, bids, swaps, and the records of estimates are saved with the game's mail and come back on a load",
              not str(saved).startswith("Rejected") and
              S.mail["Cases"] == before["Cases"] and S.mail["Record"] == before["Record"] and S.mail["Trade"] == before["Trade"]
              and S.mail["Cases"][sid]["Bids"]["P2"]["Price"] == 640.0)
    to_day(CS.case(sid)["BidsDue"] + 1)
    W.do_action({"do": "act_as", "p": "P1", "sure": "1"})
    ha = W.ROUTES["deals"]({})
    ra = W.do_action({"do": "deal_award", "case": sid, "bidder": "P2"})
    check("F1b: after the due date the seller's page offers each bid, and one press sells (%s)" % ra[:40],
          "Sell to B for $640" in ha and ra.startswith("Sold in") and CS.case(sid)["Status"] == "Accepted")
    W.UI["admin"] = True

    # ----- computer-run airlines: the order at work -----
    comp = [{"Name": n, "Type": "Computer"} for n in "ABCD"]
    G.new_game(players=comp, config=cfg, seed=760001)
    SIM.advance_with_stops(400)
    cs = list(CS.cases().values())
    kinds = {k: len([c for c in cs if c["Kind"] == k]) for k in ("RightsTrade", "RightsSwap", "RightsSale")}
    opened = [c for c in cs if any(d["Text"].startswith("Trade_rights offers") for d in (CS.notes_of(c["Offeror"], c["Id"]) or {"Decisions": []})["Decisions"])]
    check("F1b: computer-run airlines with Trade_rights on open cases themselves, for airports where every slot is taken (%d cases: %s)" % (
        len(cs), kinds), len(opened) >= 1 and all(RI.slots_used(c["Terms"]["Airport"]) >= 2 or c["Status"] != "Offered" for c in opened))
    sales = [c for c in cs if c["Kind"] == "RightsSale"]
    check("F1b: a computer-run holder answers a first offer within its reserve by a sale by bids when another airline could buy, "
          "the others bid or pass by their own valuations, and the seller takes the best bid within its reserve (%d sales, %s)" % (
              len(sales), sorted({c["Status"] for c in sales})),
          len(sales) >= 1 and all(c["From"] and CS.case(c["From"])["Sale"] == c["Id"] for c in sales)
          and all(len(c["Bids"]) >= 1 for c in sales))
    done = [c for c in cs if c["Status"] == "Completed"]
    check("F1b: the trades are carried out and the books balance (%d completed)" % len(done), len(done) >= 1 and not PO.books_problems())
    rec = S.mail["Record"]
    mi = U.current_month_index()
    check("F1b: on the 1st of each quarter every airline notes the projected profit of up to six of its routes, and a month later "
          "sets what they earned against it (%s)" % {p: len(v) for p, v in rec.items()},
          len(rec) >= 2 and all(r["Routes"] <= VAL.par_int("RecordRoutes") and r["Month"] < mi for v in rec.values() for r in v)
          and all(mi - 3 < e["Month"] <= mi and e["Month"] % 3 == 1 and len(e["Routes"]) <= VAL.par_int("RecordRoutes")
                  for e in S.mail["Estimates"].values())
          and all(r["Month"] % 3 == 1 for v in rec.values() for r in v)
          and any(VAL.track_record(p)["Factor"] is not None for p in S.players))
    tts = [m for m in S.mail["Log"] if m["Kind"] == "Timetables"]
    check("F1b: an airline's timetable is published when its routes or their aircraft change: first all, then what is new, changed, "
          "or ended; flights per week are said not to be calculated (%d messages)" % len(tts),
          len(tts) >= 4 and tts[0]["Body"]["Routes"] == len(tts[0]["Body"]["NewOrChanged"])
          and all("FlightsPerWeek" in m["Body"]["NotCalculated"][0] for m in tts)
          and all(set(x) == {"Route", "Airports", "Aircraft", "Fares"} for m in tts for x in m["Body"]["NewOrChanged"]))
    idle = [(p, r["Airport"]) for p in S.players for r in RI.rights_of(p)
            if r["Airport"] != U.home_base(p) and not VAL._routes_through(p, r["Airport"])]
    if idle:
        p, code = idle[0]
        h, b = VAL.holder_stream(p, code), VAL.buyer_stream(p, code)
        check("F1b: a holder that flies nothing from an airport gives up the use it could make of the rights: what "
              "the best new route it could fly there would earn (%s at %s: %s per month)" % (p, code, h["PerMonth"]),
              h["PerMonth"] == (b["New"] if b["New"] and b["New"] > 0 else 0.0))


def todo457_checks():
    """build 78cpp: the C++ engine behind the game (to-do 452, step 6) and the empty-seats memory (to-do 457)"""
    from airlinesim import cppengine as ENG, settings as SET, web as W
    from airlinesim.views import settings as VS
    print("The C++ engine, day by day, and the empty-seats memory")
    players = [{"Name": "A", "Type": "Computer"}, {"Name": "B", "Type": "Computer"}, {"Name": "C", "Type": "Computer"}]
    # day by day everywhere: the game's own config has the weekly split off; a save without the key keeps it on
    cfg_file = _default_config_file()
    G.new_game(config=cfg_file, players=players, seed=457)
    force0, WK.FORCE = WK.FORCE, None
    day_by_day = cfg_file.get("WeeklySplit") is False and S.config["WeeklySplit"] is False and not WK.on_q()
    del S.config["WeeklySplit"]
    kept = WK.on_q() or not hasattr(os, "fork")
    WK.FORCE = force0
    check("452: a new game plays day by day (WeeklySplit false in config.json); a game saved without the key keeps the split",
          day_by_day and kept)
    # to-do 457
    G.new_game(players=players, seed=457)
    check("457: a new game works out empty seats afresh each month (Pricing.EmptySeatsMemory month)",
          S.config["Pricing"].get("EmptySeatsMemory") == "month" and PR.empty_seats_memory() == "month")
    PR.pair_freq_cache()["FREE|R9999"] = [[1.0, 2.0, 3.0]]
    PR.pair_freq_cache()["CX|P9"] = "kept"
    PR.forget_empty_seats("day")
    kept_day = "FREE|R9999" in PR.pair_freq_cache()
    PR.forget_empty_seats("month")
    check("457: the month's start drops the remembered empty seats and nothing else; a day's start does not",
          kept_day and "FREE|R9999" not in PR.pair_freq_cache() and PR.pair_freq_cache().get("CX|P9") == "kept")
    PR.pair_freq_cache().pop("CX|P9", None)
    _done, probs = SET.change_game({"Pricing.EmptySeatsMemory": "weekly"})
    done, probs2 = SET.change_game({"Pricing.EmptySeatsMemory": "day"})
    check("457: the Settings page takes month, day or routes and nothing else (%s)" % "; ".join(probs),
          bool(probs) and "one of month, day, routes" in probs[0] and not probs2 and PR.empty_seats_memory() == "day")
    del S.config["Pricing"]["EmptySeatsMemory"]
    check("457: a game saved without the setting keeps the memory until routes or aircraft change, as before",
          PR.empty_seats_memory() == "routes")
    check("457: the setting is explained on the Settings page", "afresh" in SET.explain("Pricing.EmptySeatsMemory")[0])
    # the Settings page's Engine line
    was = ENG.WANTED[0]
    force_was = WK.FORCE          # the one-process run plays day by day (WK.FORCE False); give it back as it was
    try:
        ENG.turn_on(False)
        W.UI["admin"] = True
        h = VS.page_settings({})
        check("452: with Python chosen, the Settings page says Python plays and offers the C++ engine",
              "Engine: Python" in h and "Play with the C++ engine" in h)
        there = os.path.exists(ENG.lib_file())
        ENG.turn_on(True)
        st = ENG.status()
        check("452: the Settings page says which engine plays, and why when it is Python (%s)" % st["words"][:70],
              (st["plays"] == "C++") == there and (there or "not here" in st["words"]))
        r = W.do_action({"do": "engine_set", "v": "python"})
        check("452: the Game Admin's choice of engine is kept between runs (%s)" % r[:40],
              W.UI.get("engine") == "python" and not ENG.WANTED[0] and "Python plays" in r)
        W.UI["admin"] = False
        r = W.do_action({"do": "engine_set", "v": "cpp"})
        check("452: only the Game Admin chooses the engine", r.startswith("Rejected") and not ENG.WANTED[0])
        if not there:
            check("452: no library for this computer in lib (%s): the game plays in Python" % os.path.basename(ENG.lib_file()), True)
            return
        # the same game in Python and with the engine, pressed as a player presses the clock. The engine plays one day at
        # a time in one process, as Python does with the weekly split off (and on Windows, which cannot split)
        WK.FORCE = False
        marks, texts = [], []
        for eng in (False, True):
            ENG.turn_on(eng)
            G.new_game(players=players, seed=452457)
            t = [SIM.advance_with_stops(10), SIM.advance_with_stops("month"), SIM.advance_with_stops(45)]
            if eng:
                check("452: with the library there, the C++ engine plays the days (%s)" % ENG.status()["plays"],
                      ENG.status()["plays"] == "C++" and ENG.TIMES["steps"] > 0)
            marks.append(_parts_mark())
            texts.append(t)
        diff = [p for p in marks[0] if marks[0][p] != marks[1][p]]
        check("452: a game of three computer airlines comes out the same with the C++ engine as in Python, every part of it, "
              "and the clock says the same (%s)" % (", ".join(diff) or texts[1][-1][:30]), not diff and texts[0] == texts[1])
        # a Flow game: the last period's flows come from the engine
        from airlinesim import flow as FL
        flows = []
        for eng in (False, True):
            ENG.turn_on(eng)
            cfg = copy.deepcopy(D.default_config())
            cfg["PassengersBy"], cfg["FlowPeriod"], cfg["StartDate"] = "flow", "week", [1960, 1, 1]
            G.new_game(players=players, config=cfg, seed=452458)
            SIM.advance_with_stops(120)
            flows.append((FL.leg_flows("settled"), _parts_mark()))
        check("452: in Flow mode the Map's flows of the last period settled are the same from the C++ engine as from Python "
              "(%d legs)" % len((flows[0][0] or {}).get("Legs", [])),
              flows[0][0] is not None and bool(flows[0][0]["Legs"]) and flows[0] == flows[1])
        # the engine's own check of the library
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "tools", "engine_check.py")],
                           capture_output=True, text=True)
        check("452: tools/engine_check.py: the library plays the kept games exactly as Python did",
              r.returncode == 0 and "exactly as the Python game does" in r.stdout)
        # the engine's cores: all the computer offers unless the Settings page chose one; the game is the same either way
        if os.environ.get("ASIM_THREADS") is None:
            ENG.turn_on(True)
            W.UI["admin"] = True
            marks = []
            for one in (False, True):
                ENG.set_cores(not one)
                G.new_game(players=players, seed=452459)
                SIM.advance_with_stops(75)
                marks.append(_parts_mark())
                if not one:
                    co = ENG.cores_status()
                    h = VS.page_settings({})
                    check("452: a new run uses all the cores the computer offers (%s threads), and the Settings page says so "
                          "and offers one core and the comparison" % co["threads"],
                          co["choice"] == "all" and co["threads"] >= 1 and "Engine cores: all" in h and "Use one core" in h
                          and "Compare one core with all cores" in h)
            diff = [p for p in marks[0] if marks[0][p] != marks[1][p]]
            check("452: the same game on all cores and on one core, every part of it (%s)" % (", ".join(diff) or "the same"),
                  not diff and ENG.cores_status()["threads"] == 1)
            before = _parts_mark()
            r = W.do_action({"do": "engine_compare"})
            cmp_ = ENG.COMPARED[0] or {}
            check("452: the comparison times one core and all cores on a copy and leaves the game untouched (%s)" % r[:90],
                  r.startswith("OK: ") and cmp_.get("days") == 30 and cmp_.get("one", 0) > 0 and cmp_.get("all", 0) > 0
                  and _parts_mark() == before and "Last comparison." in VS.page_settings({}))
            r = W.do_action({"do": "engine_cores", "v": "one"})
            check("452: the Game Admin's choice of one core is kept between runs (%s)" % r[:60],
                  W.UI.get("cores") == "one" and ENG.CORES[0] == "one" and "one core" in r
                  and "Use all cores" in VS.page_settings({}))
            W.UI["admin"] = False
            r = W.do_action({"do": "engine_cores", "v": "all"})
            check("452: only the Game Admin chooses the cores", r.startswith("Rejected") and ENG.CORES[0] == "one")
    finally:
        WK.FORCE = force_was
        W.UI["admin"] = False
        W.UI.pop("engine", None)
        W.UI.pop("cores", None)
        ENG.set_cores(True)
        ENG.COMPARED[0] = None
        ENG.turn_on(False)
        ENG.WANTED[0] = False if os.environ.get("ASIM_ENGINE") == "python" else was


def groups(quick):
    """the check groups of a run, in the order they are printed: (name, function)"""
    gs = [("wl_tests", lambda: wl_tests(quick)), ("spacing_checks", spacing_checks),
          ("spacing_order_checks", spacing_order_checks), ("draft_checks", draft_checks),
          ("formula_checks", formula_checks), ("build34_checks", build34_checks), ("policy_checks", policy_checks)]
    for b in ("36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50", "51", "51b", "52",
              "53", "54", "54a", "54b", "55", "56", "56b", "57", "58", "58a", "59", "60", "61", "62", "63", "64", "65a", "65b", "66",
              "67", "68", "69", "70", "71", "71a", "71b", "72", "73", "74", "75i", "75s", "75t", "75u", "75v", "75w", "75x", "75y", "75z", "76"):
        fn = globals()["build%s_checks" % b]
        takes_quick = fn.__code__.co_argcount > 0
        gs.append(("build%s_checks" % b, (lambda f=fn: f(quick)) if takes_quick else fn))
    gs.append(("todo244_254_checks", todo244_254_checks))
    gs.append(("gas_stop_checks", gas_stop_checks))
    gs.append(("todo421_checks", todo421_checks))
    gs.append(("todo435_checks", todo435_checks))
    gs.append(("todo436_checks", todo436_checks))
    gs.append(("todo437_checks", todo437_checks))
    gs.append(("todo438_checks", todo438_checks))
    gs.append(("todo452_checks", todo452_checks))
    gs.append(("todo456_checks", todo456_checks))
    gs.append(("todo458_checks", todo458_checks))
    gs.append(("todo460_checks", todo460_checks))
    gs.append(("build89_checks", build89_checks))
    gs.append(("build91_checks", build91_checks))
    gs.append(("build93_checks", build93_checks))
    gs.append(("build94_checks", build94_checks))
    gs.append(("build95_checks", build95_checks))
    gs.append(("build96_checks", build96_checks))
    gs.append(("build97_checks", build97_checks))
    gs.append(("build98_checks", build98_checks))
    gs.append(("build99_checks", build99_checks))
    gs.append(("build101_checks", build101_checks))
    gs.append(("build102_checks", build102_checks))
    gs.append(("build104_checks", build104_checks))
    gs.append(("build105_checks", build105_checks))
    gs.append(("build106a_checks", build106a_checks))
    gs.append(("build106e_checks", build106e_checks))
    gs.append(("aging_checks", aging_checks))
    gs.append(("federation_checks", federation_checks))
    gs.append(("federation_f1_checks", federation_f1_checks))
    gs.append(("federation_f1b_checks", federation_f1b_checks))
    gs.append(("federation_helper_checks", federation_helper_checks))
    gs.append(("federation_limits_checks", federation_limits_checks))
    gs.append(("federation_banker_checks", federation_banker_checks))
    gs.append(("todo457_checks", todo457_checks))
    gs.append(("roadtrip_checks", roadtrip_checks))
    if not quick:
        gs.append(("smoke_game", lambda: smoke_game(24)))
    gs.append(("web_checks", web_checks))
    gs.append(("api_checks", lambda: __import__("api_checks").api_checks(check)))    # to-do 239: the UI interface
    return gs


# build 65 (to-do 209, Richard 8 Nov 2026): --jobs=N plays the groups in N processes at once. Each group runs in a fresh
# process forked before any game starts, with its own scratch folders and log, so no group sees what another left behind
# (each one passes on its own). The output of each group is held until the groups before it have been printed, so the
# run reads as before. The longest groups start first. --jobs=auto uses one process per core.
LONG_FIRST = ["smoke_game", "wl_tests", "build50_checks", "build60_checks", "build53_checks", "build56_checks"]


def _fresh_scratch():
    global DEBUG_DIR
    DEBUG_DIR = tempfile.mkdtemp()
    FC.ZIP_DIR = tempfile.mkdtemp()
    U.LOG_FILE = os.path.join(tempfile.mkdtemp(), "AirlineSim_log.txt")
    _web.SETTINGS_FILE = os.path.join(tempfile.mkdtemp(), "ui_settings.json")


def run_parallel(gs, jobs):
    """plays the groups in up to jobs processes at once; prints each group's output in order; gives the summed
    (passed, failed) and each group's seconds"""
    out_dir = tempfile.mkdtemp()
    order = sorted(range(len(gs)), key=lambda k: (LONG_FIRST.index(gs[k][0]) if gs[k][0] in LONG_FIRST else len(LONG_FIRST), k))
    running, done, secs = {}, {}, {}
    nxt = 0
    passed = failed = 0
    while order or running:
        while order and len(running) < jobs:
            k = order.pop(0)
            name, fn = gs[k]
            path = os.path.join(out_dir, "%03d.txt" % k)
            sys.stdout.flush()
            sys.stderr.flush()
            pid = os.fork()
            if pid == 0:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
                os.dup2(fd, 1)
                os.dup2(fd, 2)
                code = 0
                try:
                    _fresh_scratch()
                    WK.FORCE = False
                    # a group run alone still finds a game in memory, as it would after the groups before it (two
                    # of them read the airports and aircraft types without starting a game of their own)
                    with contextlib.redirect_stdout(open(os.devnull, "w")):
                        G.new_game(seed=1001)
                    fn()
                except BaseException:
                    traceback.print_exc()
                    global FAIL
                    FAIL += 1
                    code = 1
                sys.stdout.flush()
                sys.stderr.flush()
                with open(path + ".n", "w") as f:
                    f.write("%d %d" % (PASS, FAIL))
                os._exit(code)
            running[pid] = (k, time.time())
        pid, _ = os.wait()
        if pid not in running:
            continue
        k, t1 = running.pop(pid)
        secs[gs[k][0]] = time.time() - t1
        path = os.path.join(out_dir, "%03d.txt" % k)
        try:
            p, f = (int(x) for x in open(path + ".n").read().split())
        except (OSError, ValueError):
            p, f = 0, 1
            with open(path, "a") as fh:
                fh.write("FAIL: the %s process ended without its result\n" % gs[k][0])
        done[k] = (p, f)
        while nxt in done:
            sys.stdout.write(open(os.path.join(out_dir, "%03d.txt" % nxt), encoding="utf-8", errors="replace").read())
            sys.stdout.flush()
            passed += done[nxt][0]
            failed += done[nxt][1]
            nxt += 1
    shutil.rmtree(out_dir, ignore_errors=True)
    return passed, failed, secs


def main():
    quick = "--quick" in sys.argv
    # build 69 (to-do 226, Richard 9 Nov 2026): one process per core unless told otherwise; --jobs=1 is the old run in
    # one process, which also finds a group that leaves something behind for the next one
    jobs = os.cpu_count() or 1
    for a in sys.argv[1:]:
        if a.startswith("--jobs="):
            v = a.split("=", 1)[1]
            jobs = (os.cpu_count() or 1) if v == "auto" else max(1, int(v))
    if not hasattr(os, "fork"):
        jobs = 1
    t0 = time.time()
    # Richard, 19 Oct 2026: every test run starts by saying which build it tests and when
    print("Testing AirlineSim build %s (%s tests%s) on %s, Python %s" % (
        G.BUILD, "quick" if quick else "full", (", %d processes" % jobs) if jobs > 1 else "",
        time.strftime("%d %b %Y %H:%M:%S %Z"), sys.version.split()[0]))
    U.log_line("TEST", "automated tests of build %s started" % G.BUILD)
    gs = groups(quick)
    # --only=a,b runs only the named groups (re-running the ones that failed)
    only = [a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")]
    if only:
        gs = [g for g in gs if g[0] in only[0]]
    if jobs > 1:
        U.flush_log()
        passed, failed, secs = run_parallel(gs, jobs)
        slow = sorted(secs.items(), key=lambda x: -x[1])[:3]
        print("Longest groups: " + ", ".join("%s %.0f s" % x for x in slow))
    else:
        # build 50: the checks of the game's day-by-day workings play one day at a time in one process (the weekly split
        # off); the 3-year game, the auction and build50_checks play with it on
        WK.FORCE = False
        for name, fn in gs:
            fn()
        passed, failed = PASS, FAIL
    print("Passed %d, failed %d%s.  (%.0f s)" % (passed, failed, (", skipped %d (they need the weekly split's separate processes, "
          "which Windows cannot start; run them under Linux, macOS or WSL)" % SKIP) if SKIP else "", time.time() - t0))
    U.log_line("TEST", "automated tests finished: passed %d, failed %d" % (passed, failed))
    U.flush_log()
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
