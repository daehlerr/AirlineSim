"""Writes tests/shared_save/SharedTest_*.json: the tests' computer-player game, played to 1 Jul 1947 with
flight traces and sample travellers on, saved in the save format shared with the Wolfram version.
The Wolfram tests (RunTests.wl) load it and play on to 1 Jan 1948; the cash must match the Python run.

    python3 tools/make_shared_save.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from airlinesim import data as D, simulation as G, saveload as SL, tracking as T  # noqa: E402
from airlinesim.state import S, ROOT  # noqa: E402

folder = os.path.join(ROOT, "tests", "shared_save")
cfg0 = D.default_config()
cfg0["AI"]["SelectionDelaySeconds"] = 0
G.new_game(config=cfg0, players=[{"Name": "Watcher", "Type": "Inactive"},
                                 {"Name": "AI One", "Type": "Computer", "OptimizeEvery": 3},
                                 {"Name": "AI Two", "Type": "Computer", "OptimizeEvery": 6}])
T.set_tracking(flights=True, travellers=True, per_day=3, routes=[])
for _ in range(12):
    G.advance_to_next_month()
for f in os.listdir(folder) if os.path.isdir(folder) else []:
    if f.startswith("SharedTest_"):
        os.remove(os.path.join(folder, f))
print(SL.save_game("SharedTest", folder))
for _ in range(6):
    G.advance_to_next_month()
cash = [round(p["Cash"]) for p in S.players.values()]
print("played on to", G.game_date(), "cash", cash, "travellers", len(S.economy["Tracking"]["People"]))
