"""Build 62 (to-do 181, Richard): what makes a month slow to play.

Reads the CLOCK lines of a log file (saves/AirlineSim_log.txt by default): each month's wall-clock time and, from
build 62 on, its factors (departures, passengers, aircraft, routes, weekly split, ...). Prints a table of the months
and a least-squares fit of the seconds on the numeric factors you name.

    python3 tools/month_factors.py [LOG] [--fit departures,passengers,aircraft]

Standard library only. Months loaded part-way (after a load) are left out of the fit.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read(log):
    secs, facts, part = {}, {}, set()
    for ln in open(log, encoding="utf-8", errors="replace"):
        m = re.search(r"\| CLOCK \| month (\w{3} \d{4}) took ([\d.]+) s of wall-clock time to play( \(from when)?", ln)
        if m:
            secs[m.group(1)] = float(m.group(2))
            if m.group(3):
                part.add(m.group(1))
            continue
        m = re.search(r"\| CLOCK \| month (\w{3} \d{4}) factors: (.*)$", ln)
        if m and "not available" not in m.group(2):
            facts[m.group(1)] = dict(kv.split("=", 1) for kv in m.group(2).strip().split(", ") if "=" in kv)
    return [(mo, secs[mo], facts[mo], mo in part) for mo in secs if mo in facts]


def solve(X, y):
    """ordinary least squares by the normal equations (Gauss-Jordan with partial pivoting)"""
    n = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) for j in range(n)] + [sum(r[i] * v for r, v in zip(X, y))] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(A[r][c]))
        if abs(A[piv][c]) < 1e-12:
            return None
        A[c], A[piv] = A[piv], A[c]
        for r in range(n):
            if r != c:
                f = A[r][c] / A[c][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return [A[i][n] / A[i][i] for i in range(n)]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    log = args[0] if args else os.path.join(os.path.dirname(HERE), "saves", "AirlineSim_log.txt")
    fit = "departures,passengers,aircraft"
    for a in sys.argv[1:]:
        if a.startswith("--fit="):
            fit = a.split("=", 1)[1]
    names = [x for x in fit.split(",") if x]
    rows = read(log)
    if not rows:
        print("No months with factors in %s (the factors are logged from build 62 on)." % log)
        return
    print("%-9s %8s  %s" % ("Month", "seconds", "  ".join(names)))
    for mo, s, f, part in rows:
        print("%-9s %8.1f  %s%s" % (mo, s, "  ".join(str(f.get(n, "-")) for n in names), "  (part)" if part else ""))
    data = []
    for mo, s, f, part in rows:
        try:
            if not part:
                data.append(([1.0] + [float(f[n]) for n in names], s))
        except (KeyError, ValueError):
            pass
    if len(data) <= len(names) + 1:
        print("\nToo few whole months (%d) to fit %d factors." % (len(data), len(names)))
        return
    b = solve([d[0] for d in data], [d[1] for d in data])
    if b is None:
        print("\nThe factors move together too closely to tell apart; fit fewer of them.")
        return
    y = [d[1] for d in data]
    pred = [sum(c * x for c, x in zip(b, d[0])) for d in data]
    mean = sum(y) / len(y)
    ss = sum((a - p) ** 2 for a, p in zip(y, pred))
    st = sum((a - mean) ** 2 for a in y) or 1.0
    print("\nseconds = %.2f%s   (R squared %.2f, %d months)" % (
        b[0], "".join(" %+.6f x %s" % (c, n) for c, n in zip(b[1:], names)), 1 - ss / st, len(data)))


if __name__ == "__main__":
    main()
