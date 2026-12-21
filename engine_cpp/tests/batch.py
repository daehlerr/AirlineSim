#!/usr/bin/env python3
"""batch.py -- a batch of whole games played by both engines, several at a time (to-do 452, step 4).

    python3 tests/batch.py GAME [--games 32] [--jobs 8] [--days 1200] [--out batch_results.txt]

GAME is the AirlineSimPy folder of build 76. Each game draws a fresh seed, is set up with a mix of presets, test policies
and computer airlines, is played by Python and by the C++ engine (./play, built by make), and the fingerprint of the whole
game is compared after every day. One line per game goes to the results file, with the times of both engines.
"""
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SETUPS = [
    ["--players", "Autopilot,computer,computer,computer"],
    ["--players", "Coverage,Computer,Autopilot,computer"],
    ["--players", "Autopilot,Coverage,Route idle,computer"],
    ["--players", "Autopilot,Coverage,Computer,computer", "--start", "1960"],
    ["--players", "Coverage,Autopilot,computer,computer", "--start", "1975"],
    ["--players", "@stress1,@stress2,@stress3,computer", "--max-fleet", "10"],
    ["--players", "@stress2,@stress1,Coverage,@stress3", "--start", "1960", "--max-fleet", "8"],
    ["--players", "Autopilot,computer,Coverage,Computer", "--flow", "week"],
    ["--players", "Coverage,computer,Autopilot,Computer", "--start", "1960", "--flow", "month"],
    ["--players", "Autopilot,Coverage,Computer,Route idle,computer,computer", "--home", "LON"],
    ["--players", "Autopilot,Coverage,Computer,computer", "--suggest"],
    ["--players", "@stress3,@stress1,@stress2,Computer", "--start", "1955", "--cash", "40000"],
    ["--players", "Computer,Autopilot,Coverage,computer", "--start", "1950", "--home", "CHI"],
    ["--players", "@stress1,Coverage,@stress2,Autopilot", "--start", "1968", "--home", "LAX"],
    ["--players", "Coverage,Coverage,Autopilot,Autopilot", "--start", "1946", "--home", "PAR"],
    ["--players", "@stress2,@stress3,computer,computer", "--start", "1946", "--home", "TYO"],
]


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def one(k, game, days, seed):
    opts = SETUPS[k % len(SETUPS)]
    d = os.path.join(ROOT, "batch_games", "g%03d" % k)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, "policy_same.py"), game, os.path.join(ROOT, "play"), "--days", str(days),
                        "--seed", str(seed), "--keep", d] + opts, capture_output=True, text=True)
    out = [x for x in (r.stdout + r.stderr).strip().splitlines() if x.strip()]
    py = next((x.split(" days in ")[1].split(" s")[0] for x in out if x.startswith("python") and " days in " in x), "?")
    cpp = next((x.split(" days in ")[1].split(" s")[0] for x in out if x.startswith("c++") and " days in " in x), "?")
    # the verdict is the comparison's own line, wherever it stands in the output (a batch of 24 Nov 2026 reported every
    # game as failed because, with Python's output buffered, the comparison's line came before the last line)
    verdict = next((x for x in out if x.startswith("the same") or x.startswith("DIFFERENT") or "differ" in x.lower()), out[-1] if out else "no output")
    ok = verdict.startswith("the same") and r.returncode == 0
    line = "game %3d  seed %d  %-4s  python %8s s  c++ %8s s  %s  | %s" % (k, seed, "SAME" if ok else "DIFF", py, cpp, " ".join(opts), verdict[:300])
    print(line, flush=True)
    return ok, line, time.time() - t0


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    game = os.path.abspath(sys.argv[1])
    n, jobs, days = int(arg("--games", "32")), int(arg("--jobs", "8")), int(arg("--days", "1200"))
    out = arg("--out", os.path.join(ROOT, "batch_results.txt"))
    if not os.path.exists(os.path.join(ROOT, "play")):
        print("The engine is not built yet: run make first.")
        return 2
    base = int(time.time() * 1000) % 800000 + 100000
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        res = list(ex.map(lambda k: one(k, game, days, base + 1111 * k), range(n)))
    same = sum(1 for r in res if r[0])
    cc = subprocess.run(["g++", "--version"], capture_output=True, text=True).stdout.splitlines()[:1]
    head = ["AirlineSim C++ engine, step 4 batch: %d games of %d days, %d at a time, %.0f s in all" % (n, days, jobs, time.time() - t0),
            "machine: %s, %s, Python %s, %s" % (platform.platform(), platform.processor() or platform.machine(), platform.python_version(), cc[0] if cc else "g++ ?"),
            "RESULT: %d of %d games the same on every day" % (same, n), ""]
    with open(out, "w") as f:
        f.write("\n".join(head + [r[1] for r in res]) + "\n")
    print("\n" + head[2] + "\nResults file: " + out)
    return 0 if same == n else 1


if __name__ == "__main__":
    sys.exit(main())
