#!/usr/bin/env python3
"""play_same.py -- step 2 check (to-do 452): the C++ engine plays a hand-made game exactly as Python does.

    python3 tests/play_same.py /path/to/AirlineSimPy ./play [--days 400] [--flow week|month] [--start 1977]
                               [--one-process] [--world region|world] [--seed N] [--keep DIR]

Draws a fresh seed from the clock and prints it (or takes --seed), has Python set up and save a game of four airlines
with hand-made routes (tests/handmade.py), plays it on in a fresh Python and in the C++ engine, and compares the
fingerprint of the whole state after every day (in Flow mode after every period). Exit code 0: the same.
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
    d = arg("--keep") or tempfile.mkdtemp(prefix="asim_play_")
    os.makedirs(d, exist_ok=True)
    extra = []
    for o in ("--flow", "--start", "--world"):
        if arg(o):
            extra += [o, arg(o)]
    for o in ("--one-process", "--optimize", "--layout"):
        if o in sys.argv:
            extra.append(o)
    if arg("--world"):
        extra += ["--world-seed", str(seed % 65521 + 1)]
    print("seed %d, %s days, options: %s" % (seed, days, " ".join(extra) or "none"))
    hm = os.path.join(HERE, "handmade.py")
    subprocess.run([sys.executable, hm, "setup", game, "--seed", str(seed), "--save", d] + extra, check=True,
                   stdout=subprocess.DEVNULL)
    r = subprocess.run([sys.executable, hm, "play", game, "--save", d, "--days", days, "--out", os.path.join(d, "py.txt")],
                       check=True, capture_output=True, text=True)
    print(r.stdout.strip().split(", cash")[0])
    r = subprocess.run([play, os.path.join(game, "data"), d, "bench", days, os.path.join(d, "cpp.txt"),
                        "--policy-text", os.path.join(d, "policy_text.json")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip())
        return r.returncode
    print(r.stdout.strip().split("; cash")[0])
    return subprocess.run([sys.executable, os.path.join(game, "tools", "day_digest.py"), "--compare",
                           os.path.join(d, "py.txt"), os.path.join(d, "cpp.txt")]).returncode


if __name__ == "__main__":
    sys.exit(main())
