"""the C++ engine's market model and saves against Python's: python3 market_same.py GAMEFOLDER ./market_check [n]
Plays a short game (fresh seed), writes its state as a save, has the C++ engine read it, write it again and compute n
random city pairs' markets at random months from 1946 to 2060; every byte of the save and every bit of every number
must be the same."""
import sys, os, json, random, struct, subprocess, tempfile, time
sys.path.insert(0, sys.argv[1])
from airlinesim.state import S, STATE_PARTS
from airlinesim import simulation as G, policy as POL, util as U, data as D, demand as DM, weekly as WK
n = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
seed = int(time.time()) % 1000000
U.LOG_FILE = os.devnull
cfg0 = D.default_config(); cfg0["AI"]["SelectionDelaySeconds"] = 0
G.new_game(config=cfg0, players=[{"Name": "Me", "Type": "Human"}] + [{"Name": "C%d" % k, "Type": "Computer"} for k in (1, 2, 3)], seed=seed, home_base="NYC")
WK.FORCE = False
POL.start_with_preset("P1", "Autopilot")
G.advance_days(200)
a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
for part in STATE_PARTS:
    with open(os.path.join(a, part + ".json"), "w", encoding="utf-8") as f:
        json.dump(S.get_part(part), f, ensure_ascii=False, separators=(",", ":"))
R = random.Random(seed); codes = D.airport_codes()
qs = [(R.choice(codes), R.choice(codes), R.randint(1946, 2060), R.randint(1, 12), R.random() < 0.3) for _ in range(n)]
out = subprocess.run([sys.argv[2], os.path.join(sys.argv[1], "data"), a, b], input="".join("%s %s %d %d %d\n" % (i, j, y, m, p) for i, j, y, m, p in qs).encode(),
                     stdout=subprocess.PIPE, check=True).stdout.decode().split("\n")
bad_files = [p for p in STATE_PARTS if open(os.path.join(a, p + ".json"), "rb").read() != open(os.path.join(b, p + ".json"), "rb").read()]
bad = 0
for (i, j, y, m, p), line in zip(qs, out):
    mk = DM.compute_market(i, j, [y, m], plain=p)
    want = [mk["Distance"]] + mk["A"] + mk["Pref"]
    got = [struct.unpack("<d", struct.pack("<Q", int(h, 16)))[0] for h in line.split()]
    if [struct.pack("<d", float(x)) for x in want] != [struct.pack("<d", x) for x in got]:
        bad += 1
        if bad <= 3: print("DIFFERENT", i, j, y, m, p, want, got)
print("market: seed %d, state of %s; save parts different %d of %d; markets different %d of %d" % (seed, U.date_string(U.current_date()), len(bad_files), len(STATE_PARTS), bad, n))
sys.exit(1 if bad or bad_files else 0)
