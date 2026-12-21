#!/usr/bin/env python3
"""rekeep.py -- writes the kept games' fingerprints again from the Python game (to-do 452).

    python3 tests/rekeep.py GAME [--games DIR]

When a build changes what every game holds (a longer statistics row, a new policy setting in the policy's text), the kept
games in GAME/lib/selfcheck no longer match. For each kept game this loads its save in GAME's Python, writes the airlines'
policies as text again (policy_text.json), plays as many days as expected.txt has lines, in Python alone, and writes
expected.txt again (date and the first 16 digits of the sha256 of the day's line). The saves themselves are not changed.
Run tools/engine_check.py afterwards: the library must match the new lines.
"""
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTS = r'''
import json, os, sys
os.environ["ASIM_ENGINE"] = "python"
sys.path.insert(0, sys.argv[1])
from airlinesim import saveload as SL, policy as POL
from airlinesim.state import S
res = SL.load_game("bench", sys.argv[2])
if not res.startswith("Loaded"):
    raise SystemExit(res)
with open(os.path.join(sys.argv[2], "policy_text.json"), "w", encoding="utf-8") as f:
    json.dump({p: POL.policy_to_text(POL.policy_base(p)) for p in S.players}, f)
'''


def main():
    game = os.path.abspath(sys.argv[1])
    games = sys.argv[sys.argv.index("--games") + 1] if "--games" in sys.argv else os.path.join(game, "lib", "selfcheck")
    for g in sorted(os.listdir(games)):
        d = os.path.join(games, g)
        exp = os.path.join(d, "expected.txt")
        if not os.path.exists(exp):
            continue
        old = [x.split()[0] for x in open(exp, encoding="utf-8") if x.strip()]
        n = len(old)
        import datetime
        span = (datetime.date.fromisoformat(old[-1]) - datetime.date.fromisoformat(old[0])).days + 1    # a Flow game has a line per period
        subprocess.run([sys.executable, "-c", TEXTS, game, d], check=True)
        out = os.path.join(tempfile.mkdtemp(prefix="asim_keep_"), "py.txt")
        subprocess.run([sys.executable, os.path.join(HERE, "handmade.py"), "play", game, "--save", d, "--days", str(span + (0 if span == n else 40)), "--out", out],
                       check=True, stdout=subprocess.DEVNULL)
        lines = [x.strip() for x in open(out, encoding="utf-8") if x.strip()][:n]
        with open(exp, "w", encoding="utf-8") as f:
            for x in lines:
                f.write("%s %s\n" % (x.split(" ", 1)[0], hashlib.sha256(x.encode("utf-8")).hexdigest()[:16]))
        print("%s: %d lines written (%s to %s); it had %d" % (g, len(lines), lines[0].split(" ", 1)[0], lines[-1].split(" ", 1)[0], n))


if __name__ == "__main__":
    main()
