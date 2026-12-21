# The C++ engine on the main line: merge notes (on build 80)

The person's decisions of 24 Nov 2026: day by day everywhere (the weekly split is not ported and is off in new games),
tests rerun on the engine, and one build line: the engine ships inside the main builds under ordinary numbers.

## What is here

| File | What it is |
|---|---|
| `AirlineSimPy_build80_with_engine_tree.zip` | Build 80 with the engine merged in, ready to play and test. BUILD still says build 80: the main thread gives it the next number. |
| `engine_on_build80.patch` | The same as a patch against build 80's zip (code, tests, tools, data/config.json, documents; no PDFs, no lib). `patch -p1` in the game folder. |
| `lib/` | `libasim.so` (Linux, WSL), `asim.dll` (Windows, cross-built with MinGW, static), `selfcheck/` (four kept games of this tree). |
| `AirlineSim_cpp_engine_build_80.zip` | The engine's source with its tests (`make play libasim.so asim.dll`). |
| `docs80.py` | Applies the document changes to a build 80 tree: `python3 docs80.py TREE LABEL`. In the tree here it was run with label 81; if the build gets another number, replace "build 81" in the engine texts. |

## What changed in the game (beyond build 78cpp, which the person has)

1. The engine plays builds 79 and 80 (fuel prices and airline pay by year, Other Airlines' costs by year, the new-year messages).
2. `data/config.json` has `"WeeklySplit": false`: new games play day by day in Python too, so Python and the engine play the same
   new game. A save without the key keeps the split on. `tests/run_tests.py` sets it true in the tests' default config, so
   every baseline is unchanged.
3. Flow mode reads the same key (flow/mode.py open_power, flow/network.py rounds or split). New Flow games therefore model
   day-by-day sharing rather than the split's. The engine does the same; a Flow game by the week was the same in both.
   If the Flow thread wants the old sharing for Flow, give Flow a key of its own; the person has not been asked.
4. Documents: HOW_IT_WORKS section 21 "The C++ engine" (20 is fuel and pay), 1.5 and the day's steps say the split is off
   in new games, CONFIG rows (WeeklySplit, Pricing.EmptySeatsMemory), BUSINESS_RULES row, INSTALL 3a, README, DESIGN,
   function notes, UI_API, FUNCTIONS and AI_COMPANION regenerated.

## Still to do in the main thread's build process

* BUILD number and the BUILD_HISTORY entry (draft below), AI_COMPANION_CORE line, both Claude Docs (HIW section 21, the
  1.5 wording, BR rows), the official PDFs, the pypy single-process test run.
* The 3-year baselines in the documents are split-on figures; the tests keep them. Say so where they are quoted, or add
  day-by-day figures.

## Rule from now on

A Python rule change that touches a day's play must be ported to the engine in the same build and checked:

    cd engine && make play libasim.so asim.dll
    python3 tests/policy_same.py GAME ./play --days 800 --players "Autopilot,Coverage,Computer,computer" --keep DIR
    (a few fresh seeds and start years, one with --flow week; the last line says "the same for N days")

then copy the libraries to GAME/lib (strip them), make new kept games for lib/selfcheck when a rule changed (see
README), and run `python3 tools/engine_check.py`. Until a rule is ported, name it in `cppengine` so the game falls back
to Python for games that use it. The engine thread (to-do 452) does this port on request.

## Checks made on this tree (24 Nov 2026)

* Engine against build 80 Python, fresh seeds 838001 (1946, 800 days), 839189 (1970, 1,500 days), 840399 (1980, 1,100
  days), 841602 (1972, Flow by the week, 1,100 days): the same on every day.
* Engine against the merged tree's Python (EmptySeatsMemory month, WeeklySplit false), fresh seeds 255737 (1946, 700
  days), 256947 (1960, 600), and the 1975 and 1972 Flow games kept in lib/selfcheck: the same on every day.
* `tools/engine_check.py`: all four kept games the same.
* The game's tests: see the end of this file.

## Draft BUILD_HISTORY entry

* **The C++ engine plays the days (to-do 452).** With the library for your computer in the `lib` folder (`libasim.so`
  for Linux and WSL, `asim.dll` for Windows), the days are played by the C++ engine and the pages are drawn by Python as
  before, 10 to 16 times faster on the clock in four test games. Settings page, **Engine**: which engine plays and why,
  and a button to change it. A game with a rule the engine does not play (Regional, Debug and a few others) plays in
  Python. `tools/engine_check.py` checks a library against four kept games. HIW 21.
* **Day by day everywhere.** New games play one day at a time in one process, in Python as in the engine; the weekly
  split by airline stays on the Game page, off in new games. Games saved by older builds keep it on in Python. HIW 1.5, 21.
* **Kept answers (to-do 455)** and **empty seats in route estimates (to-do 457, `Pricing.EmptySeatsMemory`)**: as in
  build 78cpp. HIW 21.
