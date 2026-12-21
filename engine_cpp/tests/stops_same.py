#!/usr/bin/env python3
"""stops_same.py -- step 6 check (to-do 452): the library stops the clock on the same days and for the same reasons as
Python, and the game stays in the library from the first day to the last.

    python3 tests/stops_same.py GAME --save DIR --days N [--lib libasim.so]

DIR holds a save bench_*.json and policy_text.json (tests/policy_same.py --keep DIR). Python plays the game a step at a
time as simulation.advance_with_stops does (what it looks at before the step, the step, the reasons to stop) and keeps
the day's fingerprints; the library does the same through one call a step, and gives its own fingerprints.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv.insert(1, "play")
sys.path.insert(0, HERE)
import handmade as H                  # noqa: E402
from cpplib import Engine             # noqa: E402
S, STATE_PARTS, G = H.S, H.STATE_PARTS, H.G


def main():
    arg = H.arg
    d, days = arg("--save"), int(arg("--days", "30"))
    lib = arg("--lib", os.path.join(os.path.dirname(HERE), "libasim.so"))
    H.WK.FORCE = False
    res = H.SL.load_game("bench", d)
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    if arg("--stop-on"):               # "Stranded,NoRoute": boxes ticked for every airline a person plays, besides the defaults
        for pl in S.players.values():
            if pl["Type"] == "Human":
                pl["StopOn"] = dict(pl.get("StopOn", {}), **{k: True for k in arg("--stop-on").split(",")})
    from airlinesim.flow import mode as FM
    eng = Engine(lib, os.path.join(H.GAME, "data"))
    pt = os.path.join(d, "policy_text.json")
    if os.path.exists(pt):
        eng.policy_text(json.load(open(pt, encoding="utf-8")))
    eng.adopt({p: S.get_part(p) for p in STATE_PARTS})
    eng.run_start()
    for pl in S.players.values():
        pl.pop("PolicyAskOpen", None)
    played = stops = 0
    t_py = t_cpp = 0.0
    bad = []
    kinds = {}
    while played < days and not G.game_over_q():
        limit = days - played
        t0 = time.time()
        before = G._watch()
        k = G.advance_step(limit)
        why = G.stop_reasons(before)
        t1 = time.time()
        r = eng.step_stops(limit)
        t_cpp += time.time() - t1
        t_py += t1 - t0
        played += k
        line, theirs = H.digest_line(), eng.digest()
        if why:
            stops += 1
            for w in why:
                key = w.split(": ", 1)[1].split(" (")[0][:40] if ": " in w else w.split(" is ", 1)[-1][:40]
                kinds[key] = kinds.get(key, 0) + 1
        if (r["days"] != k or r["why"] != why or line != theirs or r["date"] != list(S.clock["Date"])) and len(bad) < 3:
            bad.append("%s: python %d day(s) %r; library %d day(s) %r%s" % (line.split(" ", 1)[0], k, why, r["days"], r["why"],
                       "" if line == theirs else "; the game differs in " + ", ".join(a.split("=")[0] for a, b in zip(line.split(" "), theirs.split(" ")) if a != b)))
    print("python %d days in %.2f s; library %.2f s (stops and fingerprints included); %d days with a reason to stop" % (played, t_py, t_cpp, stops))
    for k2, n in sorted(kinds.items(), key=lambda x: -x[1]):
        print("   %4d  %s" % (n, k2))
    if bad:
        print("DIFFERENT: " + "\n  ".join(bad))
        return 1
    print("the same on all %d days: the days played, the reasons to stop and the game" % played)
    return 0


if __name__ == "__main__":
    sys.exit(main())
