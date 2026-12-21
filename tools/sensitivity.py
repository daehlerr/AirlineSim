"""tools/sensitivity.py -- how much results vary with the random seed, and whether a change beats that variation
(build 56, to-do 154, Richard). Not part of the build tests: it plays many games and takes a while, so run it on your own
computer after a build.

It plays the same computer-airline game once for each seed and each variant (a paired test: variant A and variant B see
the same seeds), then reports for every airline the spread across seeds of each result and, when there are two variants,
the difference B - A seed by seed. A difference far bigger than the seed-to-seed spread, and with the same sign for
(nearly) every seed, is a real effect worth looking into; one inside the spread is noise.

Health counts for every airline show an airline that is starved or in trouble even when its money looks fine: landing
rights bought, months in which it bought none, aircraft sold, times its cash went below zero, and tax penalties.

Examples (from the game folder):
    python3 tools/sensitivity.py --seeds 10
    python3 tools/sensitivity.py --seeds 10 --b "no hold-back: policy Reserve hold_tax=off"
    python3 tools/sensitivity.py --seeds 20 --months 48 --airlines 4 --b "taxes off: config Taxes.On=false"
    pypy3 tools/sensitivity.py --seeds 10 --processes 4 --a "DC-3s only: policy Choose types=DC-3" --b "any type: none"
    python3 tools/sensitivity.py --seeds 10 --months 24 --position "Jets 1965"
    python3 tools/sensitivity.py --seeds 10 --months 24 --save Build_56_MixedType_1947_01_02 --b "no reserve: policy Reserve months=0"

A variant is "label: change; change; ...". A change is one of
    none                                   the game as it is
    config Path.To.Key=value               a setting of data/config.json (value as JSON: true, 0.25, "text", [1,2])
    policy Order setting=value ...         a policy line's settings for every computer airline, as in the policy text
    policy P2 Order setting=value ...      the same for one airline (P2, P3, ...)
The game: one inactive watcher (P1) and --airlines computer airlines (P2, P3, ...) playing Autopilot (a few settings varied) from the
start date of data/config.json for --months months, with the weekly split off inside each game (the tool runs games side
by side instead: --processes, by default the number of processor cores). Results go to the screen and, with --out, every
game's figures as JSON lines.

Starting points (build 57, to-do 169):
    --position NAME   every game starts from that starting position (positions/NAME.txt, or a path to a .txt file). All
                      its airlines are computer airlines playing Autopilot, named as in data/config.json's
                      Players table (Player 1, Computer 1, ...) so the position's lines find them: --airlines of them, or
                      more if the position names a later airline. P1 plays too; there is no watcher.
    --save NAME       every game goes on from that saved game (the saves folder, or a path to any of its files). Its
                      airlines play as the save has them: computers their policies, a human airline the policy it has
                      (one with no policy only flies its routes). The seed replaces the save's own random numbers, so
                      the spread shows how much the months after the save vary; a config change applies to the save's
                      settings. Counts (rights bought, aircraft sold, ...) cover only the months played.
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

METRICS = [("cash", "cash", "$"), ("net_worth", "net worth", "$"), ("fleet", "fleet + orders", "n"),
           ("profit", "operating profit, all months", "$"), ("tax", "income tax paid", "$"),
           # health counts (Richard, 3 Nov 2026)
           ("airports_bought", "landing rights bought", "n"), ("months_no_airport", "months with no rights bought", "n"),
           ("aircraft_sold", "aircraft sold", "n"), ("dips", "times cash went below zero", "n"),
           ("tax_penalty", "tax penalties", "$")]


def parse_variant(text):
    """"label: change; change" -> (label, [change, ...])"""
    if ":" in text:
        label, rest = text.split(":", 1)
    else:
        label, rest = text, text
    changes = [c.strip() for c in rest.split(";") if c.strip()]
    for c in changes:
        w = c.split()[0].lower()
        if w not in ("none", "config", "policy"):
            raise SystemExit("cannot read the change \"%s\": start it with none, config or policy" % c)
    return label.strip(), changes


def apply_config(cfg0, change):
    path, _, value = change[len("config"):].strip().partition("=")
    keys = [k for k in path.strip().split(".") if k]
    if not keys or not value.strip():
        raise SystemExit("write a config change as config Path.To.Key=value, not \"%s\"" % change)
    try:
        v = json.loads(value.strip())
    except ValueError:
        v = value.strip()
    d = cfg0
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = v


def apply_policy(change, airlines):
    from airlinesim import policy as POL
    words = change.split()[1:]
    who = airlines
    if words and words[0].upper().startswith("P") and words[0][1:].isdigit():
        who, words = [words[0].upper()], words[1:]
    if not words:
        raise SystemExit("write a policy change as policy [P2] Order setting=value, not \"%s\"" % change)
    for p in who:
        text = POL.policy_to_text(POL.policy_base(p))
        key = POL._norm(words[0])
        lines, done = [], False
        for line in text.splitlines():
            body = line.split("#", 1)[0].strip()
            if body and POL._norm(body.split()[0]) == key:
                new_keys = {POL._norm(w.split("=", 1)[0]) for w in words[1:] if "=" in w}
                kept = [w for w in body.split() if "=" not in w or POL._norm(w.split("=", 1)[0]) not in new_keys]
                line = " ".join(kept + words[1:])
                done = True
            lines.append(line)
        if not done:
            lines.append(" ".join(words))
        res = POL.set_policy_text(p, "\n".join(lines), {}, strict=False)
        if str(res).startswith("Rejected"):
            raise SystemExit("policy change \"%s\" for %s: %s" % (change, p, res))


def position_players(name, airlines):
    """build 57 (to-do 169): the players of a game started from a starting position: every airline is a computer airline
    named as in data/config.json's Players table (Player 1, Computer 1, ...), P1 included, so a position's lines find
    their airline by number or by name; --airlines of them, or more if the position names a later one"""
    from airlinesim import data as D, positions as POS
    D.load_static_data()
    text = None
    if name.endswith(".txt") and os.path.isfile(name):     # a position file anywhere, or one in the positions folder
        with open(name, encoding="utf-8") as f:
            text = f.read()
        name = os.path.basename(name)[:-4]
    else:
        text = POS.read_text(name)
    if text is None:
        raise SystemExit("no starting position named %s in %s (positions: %s)" % (
            name, POS.positions_dir(), ", ".join(POS.names()) or "none yet"))
    try:
        pos = POS.parse(text)
    except ValueError as e:
        raise SystemExit("starting position %s: %s" % (name, e))
    pos["Name"] = pos["Name"] or name
    rows = D.default_config()["Players"]
    names = [r["Name"] for r in rows] + ["Computer %d" % k for k in range(len(rows), 27)]
    names = names[:26]
    every = [{"Name": n, "Type": "Computer"} for n in names]
    n = max(1, airlines)
    for who, _ in pos["Airlines"]:
        try:
            n = max(n, int(POS._who(who, every)[1:]))
        except ValueError as e:
            raise SystemExit("starting position %s: %s" % (name, e))
    players = []
    for k in range(n):
        r = dict(rows[k]) if k < len(rows) else {}
        r.update({"Name": names[k], "Type": "Computer", "OptimizeEvery": 3 if k % 2 == 0 else 6})
        players.append(r)
    return pos, players


def load_save(name):
    """build 57 (to-do 169): load a saved game by its name (saves folder) or by a path to any of its files"""
    from airlinesim import saveload as SL
    d, base = os.path.split(name)
    if base.endswith(".json"):
        base = base[:-5].rsplit("_", 1)[0]
    res = SL.load_game(base, d or None)
    if str(res).startswith("Rejected"):
        raise SystemExit("saved game %s: %s (the saves folder has: %s)" % (
            name, res[len("Rejected: "):], ", ".join(SL.saved_games(d or None)[:12]) or "none"))


def play(job):
    seed, label, changes, months, airlines, start = job
    from airlinesim import simulation as G, data as D, weekly as WK
    from airlinesim import regional as RG, positions as POS
    from airlinesim.state import S
    from airlinesim.util import current_month_index, current_day, current_date
    from airlinesim import reports as RP
    WK.FORCE = False
    kind, name = start if start else (None, None)
    if kind == "save":
        # build 57 (to-do 169): the game goes on from a saved game; the seed replaces the save's own random numbers
        # (economic cycles from here on, the draft order), so the seeds show how much the years after the save vary
        load_save(name)
        S.config["AI"]["SelectionDelaySeconds"] = 0
        S.config["RandomSeed"] = seed
        S.economy["RNG"] = max(1, seed % 2147483646)
        for c in changes:
            if c.lower().startswith("config"):
                apply_config(S.config, c)
        ids = [p for p in sorted(S.players, key=lambda x: int(x[1:])) if S.players[p].get("Type") != "Inactive"]
    else:
        cfg0 = D.default_config()
        cfg0["AI"]["SelectionDelaySeconds"] = 0
        cfg0["RandomSeed"] = seed
        for c in changes:
            if c.lower().startswith("config"):
                apply_config(cfg0, c)
        plan = None
        if kind == "position":
            # build 57 (to-do 169): every game starts from the same starting position (positions folder, to-do 162)
            pos, players = position_players(name, airlines)
            cfg0["Players"] = players
            regional = any(RG.territory_q(r.get("Territory")) for r in players)
            cfg0["GameType"] = "Regional" if regional else "Classic"
            try:
                plan = POS.plan(pos, cfg0, players, RG._fill(players, regional))
            except ValueError as e:
                raise SystemExit("starting position %s: %s" % (name, e))
            ids = ["P%d" % (k + 1) for k in range(len(players))]
        else:
            players = [{"Name": "Watcher", "Type": "Inactive"}] + [
                {"Name": "AI %d" % (k + 1), "Type": "Computer", "OptimizeEvery": 3 if k % 2 == 0 else 6} for k in range(airlines)]
            ids = ["P%d" % (k + 2) for k in range(airlines)]
        G.new_game(config=cfg0, players=players, position=plan)
    for c in changes:
        if c.lower().startswith("policy"):
            apply_policy(c, ids)
    t0 = time.time()
    first_month = current_month_index()
    first_day = current_day()
    n0 = len(S.ledger)
    start_date = list(current_date())
    for _ in range(months):
        G.advance_to_next_month()
    out = {"seed": seed, "variant": label, "seconds": round(time.time() - t0, 1), "airlines": {}, "start": start_date}
    last_month = current_month_index()
    for p in ids:
        led = [x for x in S.ledger[n0:] if x["Player"] == p]
        bought = [x for x in led if x["Category"] == "LandingRights" and x["Amount"] < 0]
        months_with = {current_month_index_of(x["Date"]) for x in bought}
        out["airlines"][p] = {
            "cash": round(S.players[p]["Cash"]), "net_worth": round(G.net_worth(p)),
            "fleet": sum(1 for a in S.aircraft.values() if a["Owner"] == p) + sum(1 for o in S.orders.values() if o["Player"] == p),
            "profit": round(sum(RP.month_totals(p, m)["Profit"] for m in range(first_month, last_month))),
            "tax": round(-sum(x["Amount"] for x in led if x["Category"] == "IncomeTax")),
            "airports_bought": len(bought),
            "months_no_airport": max(0, (last_month - first_month) - len(months_with)),
            "aircraft_sold": sum(1 for x in led if x["Category"] == "AircraftSale"),
            "dips": sum(1 for x in S.players[p].get("Dips", []) if x.get("Day", 0) >= first_day),
            "tax_penalty": round(-sum(x["Amount"] for x in led if x["Category"] == "TaxPenalty")),
            "bankrupt": bool(S.players[p].get("Bankrupt")) or S.players[p].get("Type") == "Inactive"}
    return out


def current_month_index_of(date):
    from airlinesim.util import month_index
    return month_index(date)


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def sd(xs):
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def show(v, unit):
    if unit == "$":
        return ("-$" if v < 0 else "$") + "{:,.0f}".format(abs(v))
    return "{:,.1f}".format(v)


def report(results, labels):
    lines = []
    ids = sorted(results[0]["airlines"].keys())
    by = {(r["variant"], r["seed"]): r for r in results}
    seeds = sorted({r["seed"] for r in results})
    for p in ids:
        lines.append("")
        lines.append("Airline %s" % p)
        head = "  %-30s" % "" + "".join("  %-26s" % ("%s: mean (spread)" % l)[:26] for l in labels)
        if len(labels) == 2:
            head += "  %-34s" % "difference B - A: mean (spread), t"
        lines.append(head)
        for key, name, unit in METRICS:
            row = "  %-30s" % name
            vals = {}
            for l in labels:
                xs = [by[(l, s)]["airlines"][p][key] for s in seeds if (l, s) in by]
                vals[l] = xs
                row += "  %-26s" % ("%s (%s)" % (show(mean(xs), unit), show(sd(xs), unit)))
            if len(labels) == 2:
                d = [by[(labels[1], s)]["airlines"][p][key] - by[(labels[0], s)]["airlines"][p][key]
                     for s in seeds if (labels[0], s) in by and (labels[1], s) in by]
                m, sdd = mean(d), sd(d)
                t = m / (sdd / math.sqrt(len(d))) if sdd > 0 and d else (0.0 if m == 0 else float("inf"))
                same = max(sum(1 for x in d if x > 0), sum(1 for x in d if x < 0))
                verdict = ""
                if d and m != 0:
                    verdict = "real" if abs(t) >= 3 and same >= 0.8 * len(d) else ("maybe" if abs(t) >= 2 else "noise")
                row += "  %-34s" % ("%s (%s), t %s %s" % (show(m, unit), show(sdd, unit),
                                                          "inf" if t == float("inf") else "%.1f" % t, verdict))
            lines.append(row)
        gone = {l: sum(1 for s in seeds if (l, s) in by and by[(l, s)]["airlines"][p]["bankrupt"]) for l in labels}
        if any(gone.values()):
            lines.append("  bankrupt in: " + ", ".join("%s %d of %d games" % (l, n, len(seeds)) for l, n in gone.items()))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="seed sensitivity (fuzz) test of AirlineSim: paired variants over many seeds")
    ap.add_argument("--seeds", type=int, default=10, help="how many seeds (default 10)")
    ap.add_argument("--first", type=int, default=12345, help="first seed; the next ones count up from 1001 (default 12345, the tests' seed)")
    ap.add_argument("--months", type=int, default=36, help="months to play (default 36)")
    ap.add_argument("--airlines", type=int, default=2, help="computer airlines (default 2)")
    ap.add_argument("--a", default="as is: none", help="variant A (default: the game as it is)")
    ap.add_argument("--b", default="", help="variant B, compared with A seed by seed")
    ap.add_argument("--processes", type=int, default=0, help="games played side by side (default: the number of processor cores)")
    ap.add_argument("--position", default="", help="start every game from this starting position (positions folder; build 57)")
    ap.add_argument("--save", default="", help="start every game from this saved game (saves folder, or a path to one of its files; build 57)")
    ap.add_argument("--out", default="", help="also write every game's figures here, one JSON line each")
    a = ap.parse_args()
    seeds = [a.first] + [1001 + k for k in range(max(0, a.seeds - 1))] if a.first == 12345 else [a.first + k for k in range(a.seeds)]
    variants = [parse_variant(a.a)] + ([parse_variant(a.b)] if a.b else [])
    labels = [v[0] for v in variants]
    if len(set(labels)) != len(labels):
        raise SystemExit("give the two variants different labels")
    if a.position and a.save:
        raise SystemExit("give --position or --save, not both")
    start = ("position", a.position) if a.position else (("save", a.save) if a.save else None)
    where = "from the start date of data/config.json"
    if a.position:
        from airlinesim import positions as POS
        pos, players = position_players(a.position, a.airlines)
        where = "from starting position %s (%s), all %d airlines computers" % (
            a.position, "%04d-%02d" % tuple(pos["Date"][:2]) if pos["Date"] else "the standard date", len(players))
    elif a.save:
        load_save(a.save)     # checks the name here, before the games start
        from airlinesim.state import S
        from airlinesim.util import current_date, date_string
        act = [p for p in S.players if S.players[p].get("Type") != "Inactive"]
        where = "from saved game %s (%s), its %d airlines as the save has them" % (os.path.basename(a.save), date_string(current_date()), len(act))
    jobs = [(s, l, ch, a.months, a.airlines, start) for s in seeds for l, ch in variants]
    n = a.processes or os.cpu_count() or 1
    print("AirlineSim sensitivity test: %d seeds x %d variant%s = %d games of %d months, %d at a time, %s" % (
        len(seeds), len(variants), "s" if len(variants) > 1 else "", len(jobs), a.months, n,
        where if start else "%d computer airlines %s" % (a.airlines, where)), flush=True)
    t0 = time.time()
    results = []
    method = "fork" if "fork" in mp.get_all_start_methods() else "spawn"
    out = open(a.out, "w") if a.out else None
    with mp.get_context(method).Pool(n, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(play, jobs):
            results.append(r)
            print("  game %d of %d done: seed %d, %s (%.0f s)" % (len(results), len(jobs), r["seed"], r["variant"], r["seconds"]), flush=True)
            if out:
                out.write(json.dumps(r) + "\n")
                out.flush()
    if out:
        out.close()
    print(report(results, labels))
    print("\nVariants: " + "; ".join("%s = %s" % (l, " + ".join(ch)) for l, ch in variants))
    # build 57 (Richard, 4 Nov 2026): t and the verdict exist only when two variants are compared, so the note says so
    if len(labels) == 2:
        print("Spread = standard deviation across seeds. t = mean difference / its standard error, shown after each "
              "difference; \"real\" when |t| >= 3 and at least 80%% of the seeds agree in sign, \"maybe\" when |t| >= 2, "
              "else noise. Wall clock %.0f s." % (time.time() - t0))
    else:
        print("Spread = standard deviation across seeds. To test a change, add --b \"label: change\": the report then "
              "shows the difference B - A seed by seed, its t and a verdict (real, maybe, noise). Wall clock %.0f s." % (time.time() - t0))


if __name__ == "__main__":
    main()
