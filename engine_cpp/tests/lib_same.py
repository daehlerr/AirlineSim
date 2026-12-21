#!/usr/bin/env python3
"""lib_same.py -- step 6 check (to-do 452): Python hands the game to the C++ library, the library plays, Python takes
the game back, and the game is the same on every day as the game Python played alone.

    python3 tests/lib_same.py GAME --save DIR --days N [--every K] [--lib libasim.so] [--out FILE]

DIR holds a save bench_*.json, policy_text.json and py.txt (the lines Python wrote playing alone; tests/policy_same.py
--keep DIR makes all three). --every K: the game crosses to the library and back every K days (1 = every day, the
costliest; 0 = once at the start and once at the end). Lines are compared on the days the game is back in Python.
--fresh: the engine forgets what it remembers between days at every crossing, as a load does; such a game is the same as
Python's only when Python is loaded afresh on the same days (Python remembers each route's empty seats between days).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv.insert(1, "play")            # handmade.py reads the game folder from argv[2]
sys.path.insert(0, HERE)
import handmade as H                  # noqa: E402
from cpplib import Engine             # noqa: E402
S, STATE_PARTS, U, SL, PR = H.S, H.STATE_PARTS, H.U, H.SL, None


def main():
    arg = H.arg
    d, days, every = arg("--save"), int(arg("--days", "30")), int(arg("--every", "1"))
    lib = arg("--lib", os.path.join(os.path.dirname(HERE), "libasim.so"))
    H.WK.FORCE = False
    res = SL.load_game("bench", d)
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    from airlinesim import pricing as PRC
    from airlinesim.flow import mode as FM
    want = {x.split(" ", 1)[0]: x.strip() for x in open(os.path.join(d, "py.txt"))}
    eng = Engine(lib, os.path.join(H.GAME, "data"))
    eng.threads(int(arg("--threads", "1")))
    eng.policy_text(json.load(open(os.path.join(d, "policy_text.json"), encoding="utf-8")))
    t = {"out": 0.0, "play": 0.0, "back": 0.0}
    size = 0
    played = crossings = checked = 0
    bad = []
    out = open(arg("--out", os.path.join(d, "lib.txt")), "w")
    t_all = time.time()
    while played < days and not H.G.game_over_q():
        chunk = days - played if every == 0 else min(every, days - played)
        if FM.on_q() and every:           # Flow mode: the game crosses at the end of a period, never inside one
            chunk = min(FM.period_days(list(U.current_date())), days - played)
        t0 = time.time()
        text = json.dumps({p: S.get_part(p) for p in STATE_PARTS}, ensure_ascii=False, separators=(",", ":"))
        eng.adopt_text(text, keep="--fresh" not in sys.argv)
        t1 = time.time()
        got = 0
        while got < chunk:
            # Flow mode settles a period at a time, as the Python game played alone did
            date = eng.part("clock")["Date"] if FM.on_q() else None
            n = min(FM.period_days(list(date)), chunk - got) if date else chunk - got
            k = eng.days(n)
            got += k
            if k < n:
                break
        t2 = time.time()
        back = eng.state_text()
        size = max(size, len(back))
        for p, v in json.loads(back).items():
            S.set_part(p, v)
        t3 = time.time()
        t["out"] += t1 - t0
        t["play"] += t2 - t1
        t["back"] += t3 - t2
        played += got
        crossings += 1
        line = H.digest_line()
        out.write(line + "\n")
        day = line.split(" ", 1)[0]
        if day in want:
            checked += 1
            if want[day] != line and len(bad) < 3:
                bad.append(day + ": " + ", ".join(a.split("=")[0] for a, b in zip(line.split(" "), want[day].split(" ")) if a != b))
        if got < chunk:
            break
    out.close()
    print("library: %d days in %.2f s, %d crossings; handing out %.2f s, playing %.2f s, taking back %.2f s; the game is %.1f MB of text"
          % (played, time.time() - t_all, crossings, t["out"], t["play"], t["back"], size / 1e6))
    if bad or not checked:
        print("DIFFERENT" + (": " + "; ".join(bad) if bad else ": no day to compare"))
        return 1
    print("the same on all %d days compared" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
