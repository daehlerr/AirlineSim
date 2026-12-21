"""tools/coverage_trial.py -- the Coverage preset against Autopilot (build 62, to-do 200, Richard).

One game, played twice from the same seed: your airline (P1) on the Coverage preset, then on Autopilot; three computer
airlines on Autopilot in both. Every six months it prints each airline's cash, fleet, airports held, people served (and
their share of the world or the territory) and the profit of the last 12 months, and at the end how often Profit guard
dropped a route and the milk runs Serve made. On 1 January of each --maps year it saves the game
(saves/CovTrial_<variant>_<seed>_<year>), to load and look at on the Map page. Not part of the build tests: run it on
your own computer.

    pypy3 tools/coverage_trial.py --seed=random --until=1965 --game=Classic
    pypy3 tools/coverage_trial.py --seed=751980 --until=1955 --game=Regional --maps=1950,1955
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from airlinesim.state import S                                    # noqa: E402
from airlinesim import simulation as G, policy as POL, coverage as CV, actions as A, util as U, saveload as SL  # noqa: E402
from airlinesim import data as D                                   # noqa: E402


def arg(name, default):
    for a in sys.argv[1:]:
        if a.startswith("--%s=" % name):
            return a.split("=", 1)[1]
    return default


def play(variant, seed, until, game, maps):
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    players = [{"Name": variant, "Type": "Human"}] + [{"Name": "AP %d" % k, "Type": "Computer"} for k in (1, 2, 3)]
    G.new_game(config=cfg0, players=players, seed=seed, game_type=game)
    POL.start_with_preset("P1", variant)
    ids = sorted(S.players, key=lambda x: int(x[1:]))
    t0 = time.time()
    print("\n=== %s, seed %d, %s game, until the end of %d ===" % (variant, seed, game, until), flush=True)
    while U.current_date()[0] <= until:
        G.advance_to_next_month()
        y, m, _ = U.current_date()
        if y in maps and m == 1:
            print("  saved %s" % SL.save_game("CovTrial_%s_%d_%d" % (variant, seed, y)), flush=True)
        if m in (1, 7):
            print("%s (%.0f s)" % (U.date_string(U.current_date()), time.time() - t0), flush=True)
            for p in ids:
                ps = CV.people_served(p)
                print("  %-10s cash %14s  fleet %3d  airports %3d  served %s at %d (%.1f%% of the %s)  12-month profit %s" % (
                    S.players[p]["Name"], U.fmt_money(S.players[p]["Cash"]), len(A.aircraft_of(p)), len(A.held_airports(p)),
                    CV.people_text(ps["People"]), ps["Airports"], 100 * ps["Share"], ps["Of"],
                    U.fmt_money(POL.trailing_profit(p, 12)[0])), flush=True)
        if G.game_over_q():
            break
    log = POL.decision_log("P1")
    drops = [e for e in log if e["Order"] == "ProfitGuard" and e["Action"].startswith("drop route")]
    milk = [e for e in log if "as an extra stop" in e["Action"]]
    print("  Profit guard dropped %d route(s); %d milk run(s) in the last %d decision-log entries" % (len(drops), len(milk), len(log)))
    for e in (drops + milk)[-10:]:
        print("   ", U.date_string(e["Date"]), e["Action"])
    return {p: CV.people_served(p)["People"] for p in ids}


def main():
    seed = arg("seed", "random")
    seed = int(time.time() * 1000) % 900000 + 100000 if seed == "random" else int(seed)
    until = int(arg("until", "1965"))
    game = arg("game", "Classic")
    maps = {int(x) for x in arg("maps", "1955,1965").split(",") if x}
    print("seed %d (write it down: the same seed plays the same game)" % seed)
    for variant in ("Coverage", "Autopilot"):
        play(variant, seed, until, game, maps)


if __name__ == "__main__":
    main()
