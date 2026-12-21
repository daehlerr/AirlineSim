#!/usr/bin/env python3
"""fares_ref.py -- the step 3 check (to-do 452): fares and estimates, Python's figures to compare the C++ engine's with.

    python3 tests/fares_ref.py setup GAME --seed N --save DIR [--until 1948-03-01] [--start 1960] [--mode day|week|flowmonth]
    python3 tests/fares_ref.py ref   GAME --save DIR --out FILE

setup plays a new game (one airline on the Autopilot preset, three computers) to --until, saves it in DIR as bench_*.json
and writes DIR/queries.json: new routes drawn at random (airline, stops, type, aircraft, aircraft of others). ref, in a
fresh Python, loads the save and writes every figure in full, one per line: for every route its optimized fares, its
projection now, at optimized fares and priced for 2 aircraft, the best count and the best type; for every airline the
best share of its aircraft; the new routes of queries.json; then every airline's fares optimized and stored, and each
route's projection after that. tools/fares_check.cpp writes the same lines from the same save.
"""
import json
import os
import random
import sys
import time


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


GAME = os.path.abspath(sys.argv[2])
sys.path.insert(0, GAME)
from airlinesim.state import S                                                                   # noqa: E402
from airlinesim import (simulation as G, util as U, data as D, weekly as WK, saveload as SL,     # noqa: E402
                        actions as A, policy as POL, pricing as PR)


def write_queries(seed, d):
    rng = random.Random(seed)
    yr = U.current_year()
    types = D.available_types(yr)
    codes = [c for c in S.data["Airports"] if D.airport_open_q(c, yr)] if hasattr(D, "airport_open_q") else list(S.data["Airports"])
    qs = []
    for p in S.players:
        if not U.active_player_q(p):
            continue
        held = A.held_airports(p)
        for k in range(8):
            typ = rng.choice(types)
            rng_miles = D.aircraft_type(typ)["Range"]
            a = rng.choice(held)
            near = [c for c in codes if c != a and U.distance(a, c) <= rng_miles]
            if not near:
                continue
            b = rng.choice(near if k % 2 else [c for c in held if c in near] or near)
            stops = [a, b]
            if k >= 6:
                more = [c for c in near if c != b and U.distance(b, c) <= rng_miles]
                if more:
                    x = rng.choice(more)
                    stops = [a, b, x, b]
            others = {PR.pair_key(stops[i], stops[(i + 1) % len(stops)]): rng.randint(0, 2) for i in range(len(stops))}
            qs.append({"p": p, "stops": stops, "typ": typ, "n": rng.randint(1, 4), "others": others})
    with open(os.path.join(d, "queries.json"), "w") as f:
        json.dump(qs, f)
    return qs


def queries():
    # new-route questions for a save made elsewhere (tests/handmade.py: routes with several stops, express, timetable caps)
    d = arg("--save")
    res = SL.load_game("bench", d)
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    print("queries %d" % len(write_queries(int(arg("--seed")), d)))


def setup():
    seed = int(arg("--seed"))
    year = int(arg("--start", "1946"))
    until = [int(x) for x in arg("--until", "%d-03-01" % (year + 2)).split("-")]
    mode = arg("--mode", "day")
    U.LOG_FILE = os.devnull
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    if year != 1946:
        cfg0["StartDate"] = [year, 1, 1]
    cfg0["WeeklySplit"] = mode == "week"
    if mode == "flowmonth":
        cfg0["PassengersBy"], cfg0["FlowPeriod"] = "flow", "month"
    players = [{"Name": "Me", "Type": "Human"}] + [{"Name": "Computer %d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    G.new_game(config=cfg0, players=players, seed=seed, home_base="NYC")
    POL.start_with_preset("P1", "Autopilot")
    while U.current_date() < until:
        G.advance_days(1)
    d = arg("--save")
    print(SL.save_game("bench", d))
    qs = write_queries(seed, d)
    print("seed %d, saved on %s; aircraft %d, routes %d, queries %d" % (seed, U.date_string(U.current_date()), len(S.aircraft),
                                                                        len(S.routes), len(qs)))


def fl(x):
    return repr(float(x))


def proj(pr):
    row = [str(int(pr["Aircraft"]))] + [fl(pr[k]) for k in ("Revenue", "Flying", "Fees", "Ownership", "Profit", "Passengers",
                                                           "Connecting", "ConnectingRevenue", "ConnectingOwnShare")]
    if "Fares" in pr:
        row.append("factor=" + ("none" if pr["FareFactor"] is None else fl(pr["FareFactor"])))
        row.append("fares=" + ",".join(fl(x) for leg in pr["Fares"] for x in leg))
    return " ".join(row)


def ref():
    d = arg("--save")
    res = SL.load_game("bench", d)
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    WK.FORCE = bool(S.config.get("WeeklySplit", True))
    out = open(arg("--out"), "w")
    t0 = time.time()

    def w(*a):
        out.write(" ".join(a) + "\n")
    for rid, r in list(S.routes.items()):
        o = PR.optimize_route_all(rid)
        for L, row in enumerate(o["Prices"]):
            w("opt", rid, str(L), " ".join(fl(x) for x in row))
        for k, row in o["ThroughPrices"].items():
            w("thr", rid, k, " ".join(fl(x) for x in row))
        w("now", rid, proj(PR.project_route(rid)))
        w("optimized", rid, proj(PR.project_route_optimized(rid)))
        typ = PR._route_seats_type(r)[0]
        w("priced2", rid, typ, proj(PR.project_route_priced(rid, 2, typ)))
        if r["Type"] == "Periodic":
            b = PR.best_count_priced(rid, typ, 12)
            w("count", rid, typ, str(b[0]), fl(b[1]))
        for priced in (False, True):
            t, v = PR.best_type_for_route(rid, priced)
            w("type", rid, str(int(priced)), str(t), "none" if v is None else fl(v))
    for p in S.players:
        if not U.active_player_q(p):
            continue
        for priced in (False, True):
            adv = PR.route_aircraft_advice(p, 12, priced)
            for rid, a in adv.items():
                w("advice", p, str(int(priced)), rid, str(a["Best share"]), str(a["Most aircraft"]), str(a["Type"]),
                  str(int(a["Empty"])), str(int(a["Other type"])), fl(a["Next gain"]), fl(a["Add gain"]), str(a["Owned of type"]))
    with open(os.path.join(d, "queries.json")) as f:
        qs = json.load(f)
    for i, q in enumerate(qs):
        w("new", str(i), proj(PR.project_new_stops(q["p"], q["stops"], q["typ"], q["n"], q["others"])))
    for p in S.players:
        if U.active_player_q(p):
            PR.optimize_all_routes(p)
    for rid, r in S.routes.items():
        w("stored", rid, json.dumps(r["Prices"], separators=(",", ":")), json.dumps(r.get("ThroughPrices", {}), separators=(",", ":")))
        w("after", rid, proj(PR.project_route(rid)))
    for p, pl in S.players.items():
        w("conn", p, json.dumps(pl.get("ConnectionPrices", {}), separators=(",", ":")))
    out.close()
    print("python %s: %.2f s" % (sys.implementation.name, time.time() - t0))


if __name__ == "__main__":
    {"setup": setup, "ref": ref, "queries": queries}[sys.argv[1]]()
