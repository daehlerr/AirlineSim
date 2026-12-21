#!/usr/bin/env python3
"""policy_same.py -- step 4 check (to-do 452): the C++ engine plays a game of airlines on policies exactly as Python does.

    python3 tests/policy_same.py GAME ./play [--days 400] [--players "Autopilot,computer,..."] [--seed N] [--keep DIR]
                                 [--start 1960] [--flow week|month] [--cash N] [--suggest] [--until Y-M-D]
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    game, play = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    seed = int(arg("--seed", str(int(time.time() * 1000) % 900000 + 100000)))
    days = arg("--days", "400")
    d = arg("--keep") or tempfile.mkdtemp(prefix="asim_pol_")
    os.makedirs(d, exist_ok=True)
    extra = []
    for o in ("--players", "--start", "--flow", "--cash", "--until", "--home", "--limit-at-save", "--max-fleet", "--cash-at-save", "--end"):
        if arg(o):
            extra += [o, arg(o)]
    if "--suggest" in sys.argv:
        extra.append("--suggest")
    print("seed %d, %s days, options: %s" % (seed, days, " ".join(extra) or "none"), flush=True)
    subprocess.run([sys.executable, os.path.join(HERE, "policies.py"), "setup", game, "--seed", str(seed), "--save", d] + extra,
                   check=True, stdout=subprocess.DEVNULL)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, "handmade.py"), "play", game, "--save", d, "--days", days,
                        "--out", os.path.join(d, "py.txt")], check=True, capture_output=True, text=True)
    print(r.stdout.strip().split(", cash")[0], "(%.1f s in all)" % (time.time() - t0), flush=True)
    r = subprocess.run([play, os.path.join(game, "data"), d, "bench", days, os.path.join(d, "cpp.txt"),
                        "--policy-text", os.path.join(d, "policy_text.json")], capture_output=True, text=True)
    if r.stderr.strip():
        print(r.stderr.strip())
    if r.stdout.strip():
        print(r.stdout.strip().split("; cash")[0])
    sys.stdout.flush()       # our lines first: the comparison below writes to the same output, and its verdict must come last
    return subprocess.run([sys.executable, os.path.join(game, "tools", "day_digest.py"), "--compare",
                           os.path.join(d, "py.txt"), os.path.join(d, "cpp.txt")]).returncode


if __name__ == "__main__":
    sys.exit(main())
