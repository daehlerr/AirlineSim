"""the C++ xmath gives bit for bit what airlinesim/xmath.py gives: python3 xmath_same.py GAMEFOLDER ./xmath_check [n]"""
import sys, struct, random, subprocess, time
sys.path.insert(0, sys.argv[1])
from airlinesim import xmath as X
n = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
seed = int(time.time()) % 1000000; R = random.Random(seed)
F = [X.xexp, X.xlog, None, X.xsin, X.xcos, X.xasin, X.xerf, X.xerfc]
recs = []
for _ in range(n):
    f = R.randrange(8)
    if f == 0: x, y = R.choice([R.uniform(-60, 30), R.uniform(-1, 1), R.uniform(-750, 710), R.uniform(-1e-8, 1e-8)]), 0.0
    elif f == 1: x, y = R.choice([X.xexp(R.uniform(-700, 700)), R.uniform(0.5, 2.0), R.uniform(1e-9, 1e9)]), 0.0
    elif f == 2: x, y = R.choice([R.uniform(0.001, 100), R.uniform(0.9, 1.2), -R.uniform(0.1, 3)]), R.choice([R.uniform(-5, 5), float(R.randint(-70, 70)), 0.5, R.uniform(-200, 200)])
    elif f in (3, 4): x, y = R.choice([R.uniform(-7, 7), R.uniform(-1000, 1000), R.uniform(-0.8, 0.8)]), 0.0
    elif f == 5: x, y = R.choice([R.uniform(-1, 1), R.uniform(0.97, 1.0), R.uniform(-1e-7, 1e-7), 1.0, -1.0]), 0.0
    else: x, y = R.choice([R.uniform(-7, 7), R.uniform(-1.3, 1.3), R.uniform(-30, 30), R.uniform(-1e-8, 1e-8), 0.84375, 1.25, 6.0, -6.0, 28.0]), 0.0
    if f == 2 and x < 0 and y != int(y): y = float(int(y)) or 1.0
    recs.append((f, x, y))
out = subprocess.run([sys.argv[2]], input=b"".join(struct.pack("<qdd", *r) for r in recs), stdout=subprocess.PIPE, check=True).stdout
got = struct.unpack("<%dQ" % n, out)
bad = 0
for (f, x, y), g in zip(recs, got):
    v = X.xpow(x, y) if f == 2 else F[f](x)
    if struct.unpack("<Q", struct.pack("<d", v))[0] != g:
        bad += 1
        if bad <= 5: print("DIFFERENT", f, repr(x), repr(y), repr(v), repr(struct.unpack("<d", struct.pack("<Q", g))[0]))
print("xmath: seed %d, %d values, %d different" % (seed, n, bad))
sys.exit(1 if bad else 0)
