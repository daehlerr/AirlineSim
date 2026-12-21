#!/usr/bin/env python3
"""policies.py -- the step 4 test bench (to-do 452): games whose airlines play by policy.

    python3 tests/policies.py setup GAME --seed N --save DIR --players "Autopilot,Coverage,computer,Route idle"
                                    [--until 1946-01-03] [--start 1960] [--flow week|month] [--cash N] [--suggest]

Each entry of --players is a preset for a human airline, or "computer". setup makes the new game, plays it in Python to
--until and saves it in DIR as bench_*.json; tests/handmade.py play and the C++ play tool then play it on.
--suggest turns every order that acts into one that proposes (Ask me first for all of them).
"""
import json
import os
import sys


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


os.environ["ASIM_ENGINE"] = "python"      # these tools are the Python side of a comparison: never the library in the game's lib folder
GAME = os.path.abspath(sys.argv[2])
sys.path.insert(0, GAME)
from airlinesim.state import S                                                                  # noqa: E402
from airlinesim import simulation as G, util as U, data as D, saveload as SL, policy as POL     # noqa: E402


def setup():
    seed = int(arg("--seed"))
    year = int(arg("--start", "1946"))
    until = [int(x) for x in arg("--until", "%d-01-03" % year).split("-")]
    U.LOG_FILE = os.devnull
    cfg0 = D.default_config()
    cfg0["AI"]["SelectionDelaySeconds"] = 0
    if year != 1946:
        cfg0["StartDate"] = [year, 1, 1]
    if arg("--end"):                 # the game's last day, "1949-12-31" (to-do 495: orders delivered after it)
        cfg0["EndDate"] = [int(x) for x in arg("--end").split("-")]
    if arg("--cash"):
        cfg0["StartingCash"] = int(arg("--cash"))
    cfg0["WeeklySplit"] = False
    if arg("--max-fleet"):
        cfg0["MaxFleetSize"] = int(arg("--max-fleet"))
    if arg("--flow"):
        cfg0["PassengersBy"], cfg0["FlowPeriod"] = "flow", arg("--flow")
    names = [x.strip() for x in arg("--players", "Autopilot,computer,computer,computer").split(",")]
    players = [{"Name": "Airline %d" % (k + 1), "Type": "Computer" if n == "computer" else "Human"} for k, n in enumerate(names)]
    G.new_game(config=cfg0, players=players, seed=seed, home_base=arg("--home", "NYC"))
    for k, n in enumerate(names):
        if n != "computer":
            if n.startswith("@"):        # a policy of the tests' own (tests/policies/NAME.txt)
                text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "policies", n[1:] + ".txt")).read()
                res = POL.set_policy_text("P%d" % (k + 1), text)
                res = "" if not str(res).startswith("Rejected") else res
            else:
                res = POL.start_with_preset("P%d" % (k + 1), n)
            if res:
                raise SystemExit("setup: " + str(res))
    if "--suggest" in sys.argv:
        for p in S.players:
            for o in S.players[p]["Policy"]["Orders"].values():
                if o.get("Mode") == "act":
                    o["Mode"] = "suggest"
    while U.current_date() < until:
        G.advance_days(1)
    if arg("--limit-at-save"):       # a fleet limit below what the airlines own: the fleet check sells down
        S.config["MaxFleetSize"] = int(arg("--limit-at-save"))
    if arg("--cash-at-save"):        # "P2=-50000,P3=-3000000": cash set by hand at the save, to bring on Rescue and bankruptcy
        for kv in arg("--cash-at-save").split(","):
            k, v = kv.split("=")
            S.players[k]["Cash"] = float(v)
    d = arg("--save")
    print(SL.save_game("bench", d))
    with open(os.path.join(d, "policy_text.json"), "w", encoding="utf-8") as f:
        json.dump({p: POL.policy_to_text(POL.policy_base(p)) for p in S.players}, f)
    print("seed %d, saved on %s; aircraft %d, routes %d" % (seed, U.date_string(U.current_date()), len(S.aircraft), len(S.routes)))


if __name__ == "__main__":
    {"setup": setup}[sys.argv[1]]()
