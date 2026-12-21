#!/usr/bin/env python3
"""day_digest.py -- a game's fingerprint after every day, to prove two engines play the same game (to-do 452).

    python3 tools/day_digest.py --seed 12345 --until 1947-01-01 --out a.txt [--mode day|week|flowweek|flowmonth]
                                [--world off|region|world] [--dump 1946-03-07 --dump-dir DIR]
    python3 tools/day_digest.py --compare a.txt b.txt

Plays a new game (four airlines: one on the Autopilot preset, three computers, New York) and after every game day writes
one line: the date, every airline's cash as Python prints it in full, and a fingerprint (SHA-256, first 16 digits) of
each part of the state exactly as a save writes it. Two engines, two Pythons or two machines that play the same game
write the same file. --compare names the first day and the first parts that differ; --dump writes the whole state of one
day as a save in DIR, to find the field (compare the two folders' files).

Modes: day = day by day in one process; week = the weekly split by airline (the default game); flowweek, flowmonth =
Flow mode by the week or by the month. Parts left out of the fingerprint: none; the fields left out are the wall-clock
times the game notes for itself (clock MonthOpenedAt, analysis Seconds), which differ from run to run by design.
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
WALL_CLOCK = {"clock": ("MonthOpenedAt",), "analysis": ("Seconds",)}


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def part_text(S, part):
    v = S.get_part(part)
    drop = WALL_CLOCK.get(part)
    if drop and isinstance(v, dict):
        v = {k: x for k, x in v.items() if k not in drop}
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def compare(a, b):
    la, lb = open(a).read().split("\n"), open(b).read().split("\n")
    head = [x for x in la if x.startswith("#")]
    da, db = [x for x in la if x and not x.startswith("#")], [x for x in lb if x and not x.startswith("#")]
    for x, y in zip(da, db):
        if x != y:
            fa, fb = x.split(" "), y.split(" ")
            parts = [p.split("=")[0] for p, q in zip(fa[1:], fb[1:]) if p != q]
            print("DIFFERENT from %s: %s" % (fa[0], ", ".join(parts)))
            for p, q in zip(fa[1:], fb[1:]):
                if p != q and p.startswith("cash="):
                    print("  cash %s\n       %s" % (p[5:], q[5:]))
            return 1
    n = min(len(da), len(db))
    print("the same for %d days (%s to %s)%s" % (n, da[0].split(" ")[0] if n else "-", da[n - 1].split(" ")[0] if n else "-",
                                                  "" if len(da) == len(db) else "; one file is longer"))
    return 0 if len(da) == len(db) else 1


def main():
    if "--compare" in sys.argv:
        k = sys.argv.index("--compare")
        sys.exit(compare(sys.argv[k + 1], sys.argv[k + 2]))
    from airlinesim.state import S, STATE_PARTS
    from airlinesim import simulation as G, policy as POL, util as U, data as D, weekly as WK, saveload as SL
    import airlinesim
    seed = int(arg("--seed", "12345"))
    until = [int(x) for x in arg("--until", "1947-01-01").split("-")]
    mode = arg("--mode", "day")
    world = arg("--world", "off")
    dump = arg("--dump")
    U.LOG_FILE = os.devnull
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    players = [{"Name": "Me", "Type": "Human"}] + [{"Name": "Computer %d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    kw = {"world": world, "world_seed": seed} if world != "off" else {}
    G.new_game(config=cfg0, players=players, seed=seed, home_base="NYC", **kw)
    if mode == "day":
        WK.FORCE = False
    if mode.startswith("flow"):
        S.config["PassengersBy"] = "flow"
        S.config["FlowPeriod"] = "month" if mode == "flowmonth" else "week"
    POL.start_with_preset("P1", "Autopilot")
    out = open(arg("--out", "digest.txt"), "w")
    out.write("# AirlineSim %s, %s, seed %d, mode %s, world %s\n" % (airlinesim.BUILD, sys.implementation.name, seed, mode, world))
    t0 = time.time()
    while U.current_date() < until:
        G.advance_days(1)
        d = U.current_date()
        row = ["%04d-%02d-%02d" % tuple(d), "cash=" + "|".join(repr(p["Cash"]) for p in S.players.values())]
        for part in STATE_PARTS:
            row.append("%s=%s" % (part, hashlib.sha256(part_text(S, part).encode("utf-8")).hexdigest()[:16]))
        out.write(" ".join(row) + "\n")
        if dump and "%04d-%02d-%02d" % tuple(d) == dump:
            dd = arg("--dump-dir", "dump")
            os.makedirs(dd, exist_ok=True)
            for part in STATE_PARTS:
                with open(os.path.join(dd, part + ".json"), "w", encoding="utf-8") as f:
                    f.write(part_text(S, part))
        if d[2] == 1:
            out.flush()
            if d[1] in (1, 7):
                print("%s  %.0f s  aircraft %d" % (row[0], time.time() - t0, len(S.aircraft)), flush=True)
    out.close()
    print("done %s seed %d mode %s: %.0f s, cash %s" % (sys.implementation.name, seed, mode, time.time() - t0,
                                                         [repr(p["Cash"]) for p in S.players.values()]))


if __name__ == "__main__":
    main()
