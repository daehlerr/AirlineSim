"""documents of the build 78 C++ switch package (to-do 452 step 6, to-do 457): applied to the tree given"""
import sys, os
T = sys.argv[1]
D = os.path.join(T, "docs")


def edit(fn, old, new, count=1):
    p = os.path.join(D, fn) if not os.path.isabs(fn) else fn
    s = open(p, encoding="utf-8").read()
    assert s.count(old) == count, (fn, old[:50], s.count(old))
    open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))


HIW = '''## 20. The C++ engine

*Since build 78cpp (to-do 452, step 6).* The rules that play a day (flights, seat sales, fares, policies, the month's books, Flow mode) exist twice: in Python, as always, and in C++. The C++ engine is a library file in the game's `lib` folder. When the library for your kind of computer is there, the engine plays the days and Python draws the pages. When it is not there, Python plays the days as before. Both play the same game: the same seed gives the same result to the cent in either.

**What you see.** Nothing changes on the pages, except that the clock runs faster. The Settings page has a line at the top, **Engine**, that says in words which engine plays this game and, when it is Python, why. The Game Admin can change the engine there; the choice is kept between runs and is not part of a save.

**How the two work together.** While the clock runs, the game lives in the engine. Python hands it over when a run starts and takes back only the parts a page reads, at the moment the page reads them. Before the next day Python hands back the parts it took, since a page may have changed them. The engine decides when the clock stops (an aircraft stranded, cash below zero, a policy question and the other stops of section 3). Estimates asked from a page (Route outlook, Network effect, the Flow model report, market studies) are worked out in Python as before.

**One day at a time.** The engine plays one day at a time in one process, as Python does with the weekly split by airline switched off (Game page) and as Python always does on Windows, which cannot split. So with the engine a game goes exactly as the Python game with the split off. The Python game with the split on, the default on Linux, WSL and Mac, is a slightly different game from its first week: there each airline decides its week without seeing the other airlines' moves of that week, and records made in the airlines' own processes carry a letter in their names. The Game page says so while the engine plays.

**When Python plays although the library is there.** The engine does not play every rule yet: the Regional game, traveller traces of single departures, the Debug switch, Flow mode's second choices and split decisions, connecting prices set by hand and policies saved by builds 39 to 45 are Python's. A game that uses one of these plays in Python, and the Engine line says which rule it was. If the engine fails inside a day, the game goes back to the start of that run and Python plays the run; nothing is lost.

**Speed.** Measured on four games of build 78 from fresh seeds, pressed month by month and week by week as a player would: the days took 10 to 16 times less time with the engine (for example 132 s in Python, 14 s with the engine, for 200 weeks of a 1975 game). A large game of 2,200 days (build 76) took 96 s against about 15 minutes. Pages take as long as before. No speed is promised for your game: it depends on how much of the time goes to pages.

**Kept answers (to-do 455).** The engine keeps the answer of a route estimate (the fare search) while nothing it rests on has changed: the routes, the aircraft on them, the fares, the month. The same question asked again then costs nothing. The answers are exactly those of the full search; games that search many routes run up to 1.9 times faster. Python does not do this.

**The library files.** `lib/libasim.so` is for Linux and WSL, `lib/asim.dll` for Windows, `lib/libasim.dylib` for a Mac. The zip holds the first two; a Mac library is not in the zip, because it has to be built on a Mac (`make libasim.dylib` in the engine's source, which comes as its own zip). The Windows library was built on Linux and could not be run there, so check it once on your computer:

```
python3 tools/engine_check.py
```

(on Windows: `python tools\\engine_check.py`). It plays four kept games in the library and compares every day with what Python wrote for the same games. It takes under a minute, writes nothing, and ends with one line: the library plays the kept games exactly as Python does, or it does not and should not be used. To play in Python whatever is in `lib`, choose Python on the Settings page, or start the game with the environment variable `ASIM_ENGINE=python`.

**Empty seats in route estimates (to-do 457).** A route estimate counts connecting travellers only into seats the other route leaves empty. Until build 78 the game remembered each route's empty seats until a route or an aircraft assignment changed, however fares and demand moved meanwhile, and a save did not hold that memory. So a game that was saved and loaded could go on slightly differently from the same game played straight through. Since build 78cpp the setting `Pricing.EmptySeatsMemory` chooses:

| Value | Empty seats are worked out afresh | A loaded game repeats straight play | Speed |
|---|---|---|---|
| `month` (new games) | on the first of each month | when loaded on the first of a month; a game loaded in mid-month can still differ slightly until the next first | as before |
| `day` | every day | always | route searches about 1.5 times slower in the engine, since kept answers last only a day |
| `routes` | when a route or an aircraft assignment changes (every build before) | not always | as before |

A game saved by an older build has no such setting and plays as `routes`, so it goes on exactly as it did. A new game can differ slightly from build 78, since estimates now use the month's own figures; the test games end with the same cash as before.

'''

edit("HOW_IT_WORKS.md", "## Index\n", HIW + "## Index\n")
edit("HOW_IT_WORKS.md",
     "| Fast library for Flow mode (optional, C++) |",
     "| C++ engine (the days played by a library; Settings, Engine) | [20](#20-the-c-engine) The C++ engine |\n"
     "| Empty seats in route estimates (EmptySeatsMemory) | [20](#20-the-c-engine) The C++ engine |\n"
     "| Fast library for Flow mode (optional, C++) |")
edit("BUSINESS_RULES.md",
     "| MinFactor, MaxFactor | Pricing | 0.2, 6.0 | Optimizer's price range, × Pref |\n",
     "| MinFactor, MaxFactor | Pricing | 0.2, 6.0 | Optimizer's price range, × Pref |\n"
     "| EmptySeatsMemory | Pricing | month | How long a route estimate remembers each route's empty seats: month, day, or routes (until routes or aircraft change; games saved before build 78cpp) |\n")
edit("INSTALL.md", "## 4. Updates\n",
     "## 3a. The faster engine (C++)\n\n"
     "The `lib` folder holds a library that plays the game's days 10 to 16 times faster than Python: `libasim.so` for Linux and WSL, "
     "`asim.dll` for Windows. Nothing has to be installed; the game uses the library when it is there, and the Settings page says "
     "at the top which engine plays. On Windows, check the library once: open a terminal in the game folder and type "
     "`python tools\\engine_check.py` (Linux and WSL: `python3 tools/engine_check.py`). It takes under a minute and ends with one "
     "line saying whether the library plays exactly as Python does. There is no library for a Mac in the zip; on a Mac the game "
     "plays in Python. How it works: HOW_IT_WORKS, section 20.\n\n## 4. Updates\n")
edit("BUILD_HISTORY.md", "24 Nov 2026, build 78\n", "24 Nov 2026, build 78cpp\n")
edit("BUILD_HISTORY.md", "## Build 78 (24 Nov 2026)\n",
     "## Build 78cpp (24 Nov 2026)\n\n"
     "Built on build 78. To-dos 452 (step 6), 455 and 457.\n\n"
     "* **The C++ engine plays the days (to-do 452, step 6).** With the library for your computer in the `lib` folder "
     "(`libasim.so` for Linux and WSL, `asim.dll` for Windows), the days are played by the C++ engine and the pages are drawn by "
     "Python as before; four fresh-seed games came out the same as in Python alone with the weekly split off, 10 to 16 times faster. The engine plays one day at a time in one process, so on Linux, WSL and Mac a game no longer goes as with the weekly split on. Settings page, "
     "**Engine**: which engine plays and why, and a button to change it. A game with a rule the engine does not play (Regional, "
     "Debug and a few others) plays in Python. `tools/engine_check.py` checks a library against four kept games. HIW 20.\n"
     "* **Kept answers (to-do 455).** The engine keeps a route estimate's answer while nothing it rests on has changed; the "
     "answers are exactly the same, and games that search many routes run up to 1.9 times faster. HIW 20.\n"
     "* **Empty seats in route estimates (to-do 457).** New setting `Pricing.EmptySeatsMemory`: `month` (new games: worked out "
     "afresh on the first of each month), `day` or `routes` (as before; games saved by older builds). With `month` a new game "
     "can differ slightly from build 78; the test games' cash figures are unchanged. HIW 20, Configuration.\n"
     "* **Map, Flows and traveller paths** in Flow mode show the last period also when the engine settled it.\n"
     "* **The engine's Flow mode** now runs the daily money guard (Rescue) on the days policies do not run, as Python does; a "
     "month-by-month game found the gap.\n\n"
     "## Build 78 (24 Nov 2026)\n")
edit(os.path.join(T, "README.md"), "**Faster Flow mode (since build 77, optional):**",
     "**Faster engine (build 78cpp):** the `lib` folder holds a C++ library that plays the days 10 to 16 times faster "
     "(Linux, WSL and Windows; on a Mac the game plays in Python). The Settings page says which engine plays. Check the library "
     "once with `python3 tools/engine_check.py` (Windows: `python tools\\engine_check.py`). Details: docs/HOW_IT_WORKS, section 20.\n\n"
     "**Faster Flow mode (since build 77, optional):**")
print("documents edited")
