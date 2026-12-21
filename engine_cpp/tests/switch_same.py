#!/usr/bin/env python3
"""switch_same.py -- step 6 check (to-do 452): the Python game with the C++ engine switched on plays as it does alone.

    python3 tests/switch_same.py GAME --save DIR --runs N --by month|half|7|1 [--engine cpp] --out FILE [--no-digest]

GAME is the Python game with the switch (airlinesim/cppengine.py and lib/libasim.so). It loads DIR's save and presses
the clock N times through simulation.advance_with_stops, as the pages do (Next month, 1st/15th, n days). After every
press it writes the clock's own answer (the date and why it stopped) and the game's fingerprints. Run it once with
--engine cpp and once without, and compare the two files.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv.insert(1, "play")
sys.path.insert(0, HERE)
os.environ["ASIM_ENGINE"] = sys.argv[sys.argv.index("--engine") + 1] if "--engine" in sys.argv else "python"
import handmade as H                  # noqa: E402


def main():
    arg = H.arg
    from airlinesim import cppengine as ENG
    H.WK.FORCE = False
    res = H.SL.load_game("bench", arg("--save"))
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    by = arg("--by", "month")
    by = by if by in ("month", "half") else int(by)
    out = open(arg("--out"), "w", encoding="utf-8")
    t0 = time.time()
    n = 0
    for _ in range(int(arg("--runs", "12"))):
        if H.G.game_over_q():
            break
        text = H.G.advance_with_stops(by)
        n += 1
        out.write(text + "\n")
        if "--no-digest" not in sys.argv:
            out.write(H.digest_line() + "\n")
    t = time.time() - t0
    if "--no-digest" in sys.argv:
        out.write(H.digest_line() + "\n")
    out.close()
    T = ENG.TIMES
    print("%s: %d presses in %.2f s%s" % ("C++ engine" if ENG.on_q() and ENG.live_q() else "Python", n, t,
          "" if not T["steps"] else " (engine play %.2f s in %d steps; handing out %.2f s in %d times; taking back %.2f s, %d parts)"
          % (T["play"], T["steps"], T["out"], T["outs"], T["back"], T["backs"])))
    if os.environ.get("ASIM_ENGINE") != "python" and ENG.WHY[0]:
        print("NOTE: " + ENG.WHY[0])


if __name__ == "__main__":
    main()
