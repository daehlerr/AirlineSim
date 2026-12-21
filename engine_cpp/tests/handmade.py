#!/usr/bin/env python3
"""handmade.py -- the step 2 test bench (to-do 452): a game with routes made by hand and no policies.

    python3 tests/handmade.py setup GAME --seed N --save DIR [--until 1946-04-10] [--flow week|month] [--start 1977]
                                    [--world region|world --world-seed N]
    python3 tests/handmade.py play  GAME --save DIR --days N --out FILE [--dump YYYY-MM-DD --dump-dir DIR2] [--no-digest]

GAME is the folder of the Python game (AirlineSimPy). setup makes a new game of four airlines played by hand (no policy
order on), gives them landing rights and aircraft, makes their routes and assigns the aircraft through the game's own
actions, plays it in Python to --until and saves it in DIR as bench_*.json. play, in a fresh Python, loads that save and
plays N days, one process (the weekly split off), and writes tools/day_digest.py's line after every day. The C++ engine's
play tool loads the same save and must write the same lines.
"""
import hashlib
import json
import os
import sys
import time


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


os.environ["ASIM_ENGINE"] = "python"      # these tools are the Python side of a comparison: never the library in the game's lib folder
GAME = os.path.abspath(sys.argv[2])
sys.path.insert(0, GAME)
from airlinesim.state import S, STATE_PARTS                                                    # noqa: E402
from airlinesim import (simulation as G, util as U, data as D, weekly as WK, saveload as SL,    # noqa: E402
                        actions as A, policy as POL)
WALL_CLOCK = {"clock": ("MonthOpenedAt",), "analysis": ("Seconds",)}

# airline -> (rights, [(type, split, route name)], [(name, stops, type, options)])
PLAN = {
    "P1": (["CHI", "BOS", "WAS", "ATL", "MIA", "DEN", "PIT"],
           [("DC-3", [10, 80, 10], "NYC-CHI", "NYC")] * 3 + [("DC-3", [10, 80, 10], "Coast", "NYC")] * 2 +
           [("DC-3", [0, 90, 10], "CHI-DEN", "CHI"), ("DC-3", [10, 80, 10], "Shuttle", "NYC"),
            ("DC-3", [20, 70, 10], "Once", "NYC"), ("DC-3", [10, 80, 10], "CHI-DEN", "NYC")],
           [("NYC-CHI", ["NYC", "CHI"], "Periodic", {}),
            ("Coast", ["NYC", "WAS", "ATL", "MIA", "ATL", "WAS"], "Periodic", {}),
            ("CHI-DEN", ["CHI", "DEN"], "Periodic", {}),
            ("Shuttle", ["NYC", "BOS"], "Periodic", {"timetable": 5}),
            ("Once", ["NYC", "PIT", "CHI"], "Finite", {})]),
    "P2": (["CHI", "BOS", "PIT", "DTT", "MEM", "DFW"],
           [("DC-4", [10, 80, 10], "NYC-CHI", "NYC")] * 2 + [("DC-3", [10, 80, 10], "Lakes", "NYC")] * 2 +
           [("DC-3", [10, 80, 10], "South", "CHI"), ("DC-3", [10, 80, 10], "NYC-BOS", "NYC"),
            ("DC-4", [0, 80, 20], "South", "CHI")],
           [("NYC-CHI", ["NYC", "CHI"], "Periodic", {}),
            ("Lakes", ["NYC", "PIT", "DTT", "CHI"], "Periodic", {"express": True}),
            ("South", ["CHI", "MEM", "DFW"], "Periodic", {}),
            ("NYC-BOS", ["NYC", "BOS"], "Periodic", {"spacing": False})]),
    "P3": (["YQX", "SNN", "LON", "PAR", "BOS", "YMQ"],
           [("DC-4", [20, 60, 20], "Atlantic", "NYC")] * 3 + [("DC-3", [10, 80, 10], "LON-PAR", "LON")] * 2 +
           [("DC-3", [10, 80, 10], "North", "NYC")],
           [("Atlantic", ["NYC", "YQX", "SNN", "LON", "SNN", "YQX"], "Periodic", {}),
            ("LON-PAR", ["LON", "PAR"], "Periodic", {}),
            ("North", ["NYC", "BOS", "YMQ"], "Periodic", {})]),
    "P4": (["PHL", "WAS", "MIA", "HOU", "MSY"],
           [("DC-3", [10, 80, 10], "Corridor", "NYC")] * 2 + [("DC-4", [10, 80, 10], "Gulf", "NYC"),
                                                               ("DC-3", [10, 80, 10], "", "NYC")],
           [("Corridor", ["PHL", "NYC", "WAS"], "Periodic", {}),
            ("Gulf", ["NYC", "MIA", "MSY", "HOU"], "Periodic", {})]),
}


def part_text(part):
    v = S.get_part(part)
    drop = WALL_CLOCK.get(part)
    if drop and isinstance(v, dict):
        v = {k: x for k, x in v.items() if k not in drop}
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def digest_line():
    d = U.current_date()
    row = ["%04d-%02d-%02d" % tuple(d), "cash=" + "|".join(repr(p["Cash"]) for p in S.players.values())]
    for part in STATE_PARTS:
        row.append("%s=%s" % (part, hashlib.sha256(part_text(part).encode("utf-8")).hexdigest()[:16]))
    return " ".join(row)


def ok(res):
    if isinstance(res, str) and res.startswith("Rejected"):
        raise SystemExit("setup: " + res)
    return res


def setup():
    seed = int(arg("--seed"))
    year = int(arg("--start", "1946"))
    until = [int(x) for x in arg("--until", "%d-04-10" % year).split("-")]
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    cfg0["StartingCash"] = 3000000 if year < 1960 else 400000000
    if year != 1946:
        # a later start (--start 1977: seat values and Other Airlines' market rule from 1978): the jets of the day
        cfg0["StartDate"] = [year, 1, 1]
        jets = {"DC-3": "B737", "DC-4": "B747"}
        for p in PLAN:
            PLAN[p] = (PLAN[p][0], [(jets[t], sp, rn, at) for t, sp, rn, at in PLAN[p][1]], PLAN[p][2])
    cfg0["WeeklySplit"] = False
    if "--layout" in sys.argv:           # cabin layout studies on 1 January and 1 July, every airline
        cfg0["MarketStudy"] = dict(cfg0.get("MarketStudy") or {}, LayoutStudies=True)
    if arg("--flow"):
        cfg0["PassengersBy"] = "flow"
        cfg0["FlowPeriod"] = arg("--flow")
    if "--one-process" in sys.argv:      # the weekly split off: Flow mode's travellers shared in one process
        cfg0["WeeklySplit"] = False
    # --optimize: each airline searches its fares on a schedule (every 1, 2, 3 and 4 months), as the Set-up page allows
    players = [{"Name": "Hand %d" % k, "Type": "Human", "OptimizeEvery": k if "--optimize" in sys.argv else 0} for k in (1, 2, 3, 4)]
    G.new_game(config=cfg0, players=players, seed=seed, home_base="NYC", world=arg("--world"),
               world_seed=int(arg("--world-seed", "1")))
    start = list(S.clock["Date"])
    for p, (rights, fleet, routes) in PLAN.items():
        for code in rights:
            A.grant_rights(p, code, D.landing_rights_price(code), start, start)
        ids = {}
        for name, stops, typ, opt in routes:
            ok(A.create_route(p, stops, typ, name))
        for typ, split, rname, at in fleet:
            aid = A.create_aircraft(p, typ, split, start, at)
            ids.setdefault(rname, []).append(aid)
        S.players[p]["_ids"] = ids
    G.advance_days(1)
    for p, (rights, fleet, routes) in PLAN.items():
        ids = S.players[p].pop("_ids")
        by_name = {r["Name"]: r["Id"] for r in A.routes_of(p)}
        for name, stops, typ, opt in routes:
            rid = by_name[name]
            if "timetable" in opt:
                ok(A.set_route_timetable(p, rid, opt["timetable"]))
            if opt.get("express"):
                ok(A.set_route_express(p, rid, True))
            if opt.get("spacing") is False:
                ok(A.set_route_spacing(p, rid, False))
            for aid in ids.get(name, []):
                ok(A.assign_route(p, aid, rid))
    while U.current_date() < until:
        G.advance_days(1)
    if S.queue or S.orders or any(a["Pending"] for a in S.aircraft.values()):
        raise SystemExit("setup: something is still queued or on order")
    for p in S.players:
        assert all(POL.mode(p, o["Key"]) == "off" for o in POL.ORDERS), "a policy order is on"
    d = arg("--save")
    print(SL.save_game("bench", d))
    # until the policies are in C++ (step 3): each airline's policy as text, for the analysis record's first month
    with open(os.path.join(d, "policy_text.json"), "w", encoding="utf-8") as f:
        json.dump({p: POL.policy_to_text(POL.policy_base(p)) for p in S.players}, f)
    print("seed %d, saved on %s; aircraft %d, routes %d, flying %d, cash %s" % (
        seed, U.date_string(U.current_date()), len(S.aircraft), len(S.routes),
        sum(1 for a in S.aircraft.values() if a["Route"]), [round(p["Cash"]) for p in S.players.values()]))


def play():
    WK.FORCE = False
    res = SL.load_game("bench", arg("--save"))
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    days = int(arg("--days", "30"))
    dump = arg("--dump")
    out = open(arg("--out"), "w")
    t0 = time.time()
    from airlinesim.flow import mode as FM
    played = 0
    while played < days and not G.game_over_q():
        # Flow mode settles a period (a week or a month) at a time: one line per period
        n = min(FM.period_days(list(U.current_date())), days - played) if FM.on_q() else 1
        if arg("--step"):      # stop every so many days: a Flow period cut short is settled at the stop
            n = min(n, int(arg("--step")))
        G.advance_days(n)
        played += n
        if "--no-digest" in sys.argv:
            continue
        line = digest_line()
        out.write(line + "\n")
        if dump and line.startswith(dump):
            dd = arg("--dump-dir", "dump")
            os.makedirs(dd, exist_ok=True)
            for part in STATE_PARTS:
                with open(os.path.join(dd, part + ".json"), "w", encoding="utf-8") as f:
                    f.write(part_text(part))
    out.close()
    print("python %s: %d days in %.2f s, cash %s" % (sys.implementation.name, days, time.time() - t0,
                                                      [repr(p["Cash"]) for p in S.players.values()]))


if __name__ == "__main__":
    U.LOG_FILE = os.devnull
    {"setup": setup, "play": play}[sys.argv[1]]()
