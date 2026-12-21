"""documents of the C++ engine for the main line (build 80 onward; to-do 452 step 6, to-do 457): applied to the tree
given. Usage: docs80.py TREE LABEL, LABEL the build's number as the documents say it (for example 81). The build
history entry is not written here: its text is in MERGE_NOTES.md."""
import sys, os
T = sys.argv[1]
B = sys.argv[2]
D = os.path.join(T, "docs")


def edit(fn, old, new, count=1):
    p = os.path.join(D, fn) if not os.path.isabs(fn) else fn
    s = open(p, encoding="utf-8").read()
    assert s.count(old) == count, (fn, old[:50], s.count(old))
    open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))


HIW = '''## 21. The C++ engine

*Since build @B@ (to-do 452, step 6).* The rules that play a day (flights, seat sales, fares, policies, the month's books, Flow mode) exist twice: in Python, as always, and in C++. The C++ engine is a library file in the game's `lib` folder. When the library for your kind of computer is there, the engine plays the days and Python draws the pages. When it is not there, Python plays the days as before. Both play the same game: the same seed gives the same result to the cent in either.

**What you see.** Nothing changes on the pages, except that the clock runs faster. The Settings page has a line at the top, **Engine**, that says in words which engine plays this game and, when it is Python, why. The Game Admin can change the engine there; the choice is kept between runs and is not part of a save.

**How the two work together.** While the clock runs, the game lives in the engine. Python hands it over when a run starts and takes back only the parts a page reads, at the moment the page reads them. Before the next day Python hands back the parts it took, since a page may have changed them. The engine decides when the clock stops (an aircraft stranded, cash below zero, a policy question and the other stops of section 3). Estimates asked from a page (Route outlook, Network effect, the Flow model report, market studies) are worked out in Python as before.

**One day at a time.** The engine plays one day at a time in one process: every airline sees the other airlines' moves of the day before. Python plays new games the same way since build @B@, so a new game goes exactly alike in either. The weekly split by airline (1.5), which let Python use several processor cores, is still on the Game page but is off in new games: under it each airline decides its week without seeing the other airlines' moves of that week, which is a slightly different and less realistic game, and the engine is faster without it. A game saved by an older build keeps the split on while Python plays it; when the engine plays such a game it goes on day by day, and the Game page says so.

**When Python plays although the library is there.** The engine does not play every rule yet: the Regional game, traveller traces of single departures, the Debug switch, Flow mode's second choices and split decisions, connecting prices set by hand and policies saved by builds 39 to 45 are Python's. A game that uses one of these plays in Python, and the Engine line says which rule it was. If the engine fails inside a day, the game goes back to the start of that run and Python plays the run; nothing is lost.

**Speed.** Measured on four games of build 78 from fresh seeds, pressed month by month and week by week as a player would: the days took 10 to 16 times less time with the engine (for example 132 s in Python, 14 s with the engine, for 200 weeks of a 1975 game). A large game of 2,200 days (build 76) took 96 s against about 15 minutes. Pages take as long as before. No speed is promised for your game: it depends on how much of the time goes to pages.

**Kept answers (to-do 455).** The engine keeps the answer of a route estimate (the fare search) while nothing it rests on has changed: the routes, the aircraft on them, the fares, the month. The same question asked again then costs nothing. The answers are exactly those of the full search; games that search many routes run up to 1.9 times faster. Python does not do this.

**The library files.** `lib/libasim.so` is for Linux and WSL, `lib/asim.dll` for Windows, `lib/libasim.dylib` for a Mac. The zip holds the first two; a Mac library is not in the zip, because it has to be built on a Mac (`make libasim.dylib` in the engine's source, which comes as its own zip). The Windows library was built on Linux and could not be run there, so check it once on your computer:

```
python3 tools/engine_check.py
```

(on Windows: `python tools\\engine_check.py`). It plays four kept games in the library and compares every day with what Python wrote for the same games. It takes under a minute, writes nothing, and ends with one line: the library plays the kept games exactly as Python does, or it does not and should not be used. To play in Python whatever is in `lib`, choose Python on the Settings page, or start the game with the environment variable `ASIM_ENGINE=python`.

**Empty seats in route estimates (to-do 457).** A route estimate counts connecting travellers only into seats the other route leaves empty. Until build 78 the game remembered each route's empty seats until a route or an aircraft assignment changed, however fares and demand moved meanwhile, and a save did not hold that memory. So a game that was saved and loaded could go on slightly differently from the same game played straight through. Since build @B@ the setting `Pricing.EmptySeatsMemory` chooses:

| Value | Empty seats are worked out afresh | A loaded game repeats straight play | Speed |
|---|---|---|---|
| `month` (new games) | on the first of each month | when loaded on the first of a month; a game loaded in mid-month can still differ slightly until the next first | as before |
| `day` | every day | always | route searches about 1.5 times slower in the engine, since kept answers last only a day |
| `routes` | when a route or an aircraft assignment changes (every build before) | not always | as before |

A game saved by an older build has no such setting and plays as `routes`, so it goes on exactly as it did. A new game can differ slightly from build 78, since estimates now use the month's own figures; the test games end with the same cash as before.

'''

edit("HOW_IT_WORKS.md", "## Index\n", HIW.replace("@B@", B) + "## Index\n")
edit("HOW_IT_WORKS.md",
     "| Fast library for Flow mode (optional, C++) |",
     "| C++ engine (the days played by a library; Settings, Engine) | [21](#21-the-c-engine) The C++ engine |\n"
     "| Empty seats in route estimates (EmptySeatsMemory) | [21](#21-the-c-engine) The C++ engine |\n"
     "| Fast library for Flow mode (optional, C++) |")
edit("BUSINESS_RULES.md",
     "| MinFactor, MaxFactor | Pricing | 0.2, 6.0 | Optimizer's price range, × Pref |\n",
     "| MinFactor, MaxFactor | Pricing | 0.2, 6.0 | Optimizer's price range, × Pref |\n"
     "| EmptySeatsMemory | Pricing | month | How long a route estimate remembers each route's empty seats: month, day, or routes (until routes or aircraft change; games saved before build @B@) |\n")
edit("INSTALL.md", "## 4. Updates\n",
     "## 3a. The faster engine (C++)\n\n"
     "The `lib` folder holds a library that plays the game's days 10 to 16 times faster than Python: `libasim.so` for Linux and WSL, "
     "`asim.dll` for Windows. Nothing has to be installed; the game uses the library when it is there, and the Settings page says "
     "at the top which engine plays. On Windows, check the library once: open a terminal in the game folder and type "
     "`python tools\\engine_check.py` (Linux and WSL: `python3 tools/engine_check.py`). It takes under a minute and ends with one "
     "line saying whether the library plays exactly as Python does. There is no library for a Mac in the zip; on a Mac the game "
     "plays in Python. How it works: HOW_IT_WORKS, section 21.\n\n## 4. Updates\n")
edit("CONFIG.md", "| `Pricing.MinFactor` |",
     "| `WeeklySplit` | `false` | The weekly split by airline (Game page; HOW_IT_WORKS 1.5). `false`: every airline together, one day at a time in one process, as the C++ engine plays. `true`: each airline plays the week in a process of its own. A game saved without this setting has it on. |\n"
     "| `Pricing.EmptySeatsMemory` | `\"month\"` | To-do 457: how long a route estimate remembers the seats each route leaves empty. `month`: worked out afresh on the first of each month. `day`: afresh each day, so a game that is saved and loaded always goes on exactly as the game played straight through, at the price of slower route searches. `routes`: until a route or an aircraft assignment changes, as in every build before; a game saved without this setting plays this way. With `month` or `routes`, a game loaded in the middle of a month can differ slightly from the same game played straight through. |\n"
     "| `Pricing.MinFactor` |")
edit(os.path.join(T, "README.md"), "**Faster Flow mode (since build 77, optional):**",
     "**Faster engine (since build @B@):** the `lib` folder holds a C++ library that plays the days 10 to 16 times faster "
     "(Linux, WSL and Windows; on a Mac the game plays in Python). The Settings page says which engine plays. Check the library "
     "once with `python3 tools/engine_check.py` (Windows: `python tools\\engine_check.py`). Details: docs/HOW_IT_WORKS, section 21.\n\n"
     "**Faster Flow mode (since build 77, optional):**")
# new games play day by day: the weekly split is no longer the default
edit("HOW_IT_WORKS.md", "With the weekly split on (1.5, the default since build 50), steps",
     "With the weekly split on (1.5; off in new games since build @B@), steps")
edit("HOW_IT_WORKS.md", "*Since build 50, to-do 108; on by default.* To play faster",
     "*Since build 50, to-do 108; on by default until build 80, off in new games since build @B@, when the C++ engine "
     "(section 21) made the game faster without it. A game saved by an older build keeps it on.* To play faster")
edit("FIRST_YEARS_GUIDE.md", "(*Weekly split* on the Game page, on by default), which is",
     "(*Weekly split* on the Game page; off in new games since build @B@, which play day by day and faster with the C++ engine, HOW_IT_WORKS 21), which is")
edit("BUSINESS_RULES.md", "**The weekly split (since build 50, on by default).**",
     "**The weekly split (since build 50; off in new games since build @B@).**")
edit(os.path.join(T, "README.md"), "(*Weekly split* on the Game page, on by default): about",
     "(*Weekly split* on the Game page; off in new games since build @B@, which play day by day with the faster engine above): about")
edit("DESIGN.md", '`S.config["WeeklySplit"]`, default true;', '`S.config["WeeklySplit"]`, false in new games since build @B@, true when a save has no such key;')
for fn in ("HOW_IT_WORKS.md", "BUSINESS_RULES.md", "INSTALL.md", "FIRST_YEARS_GUIDE.md", "DESIGN.md", "CONFIG.md", os.path.join(T, "README.md")):
    p = os.path.join(D, fn) if not os.path.isabs(fn) else fn
    t = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8", newline="\n").write(t.replace("@B@", B))
print("documents edited")
