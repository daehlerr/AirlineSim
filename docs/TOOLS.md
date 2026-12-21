# AirlineSim tools

The `tools` folder holds programs that are not part of the game: one for studying the game (the sensitivity tool) and five for keeping the program and its documents in order. Run each one from the game folder (the folder with `run.py`) in a terminal: Command Prompt or PowerShell on Windows, Terminal on Linux and the Mac. Where this page writes `python3`, use the command your computer starts Python with (`py` or `python` on Windows; `pypy3` is faster if you have it). Every tool prints a short help with `--help` where it takes options.

None of them changes a game you are playing. The sensitivity tool plays its own games in memory and writes nothing unless you give it `--out`.

## 1. The sensitivity tool: tools/sensitivity.py

### What it answers

A game's results depend on its random seed: the seed sets the economic cycles and the order of the monthly landing-rights draft. So when you change a setting or a policy and the results move, the question is whether the change did it or the seed would have moved them as much anyway. The sensitivity tool answers that. It plays the same game once for each of many seeds, so you see how much the results spread from seed to seed, and it can play two versions of the game (variant A and variant B) on the same seeds and report the difference seed by seed. A difference much bigger than the spread, with the same sign for nearly every seed, is a real effect; a difference inside the spread is noise.

It is not part of the build tests: it plays many games and takes a while. Run it on your own computer.

### The game it plays

Unless you say otherwise, every game is the standard start of `data/config.json` (1 January 1946) with one inactive watcher as P1 and two computer airlines (P2 and P3) playing Autopilot, as every new game gives the computers (each with a few settings varied), for 36 months. The options below change the number of airlines, the months, the seeds, and the starting point.

### Options

| Option | What it does | Default |
|---|---|---|
| `--seeds N` | how many seeds, so how many games per variant | 10 |
| `--first S` | the first seed. With the default 12345 (the tests' seed) the next seeds are 1001, 1002, ...; with any other first seed they count up from it | 12345 |
| `--months M` | months each game plays | 36 |
| `--airlines K` | computer airlines in each game | 2 |
| `--a "label: change; change"` | variant A | `as is: none` (the game as it is) |
| `--b "label: change; change"` | variant B, compared with A seed by seed | none (only A is played) |
| `--position NAME` | every game starts from that starting position (section 1.5) | the standard start |
| `--save NAME` | every game goes on from that saved game (section 1.5) | the standard start |
| `--processes P` | games played side by side | the number of processor cores |
| `--out FILE` | also write every game's figures to FILE, one JSON line per game | nothing written |

### Writing a variant

A variant is a label, a colon, and one or more changes separated by semicolons. A change is one of:

| Change | Meaning | Example |
|---|---|---|
| `none` | the game as it is | `--a "as is: none"` |
| `config Path.To.Key=value` | a setting of `data/config.json` (the Configuration document lists them); the value is written as JSON: `true`, `0.25`, `"text"`, `[1, 2]` | `--b "taxes off: config Taxes.On=false"` |
| `policy Order setting=value ...` | a policy line's settings, for every computer airline, written as in the policy text | `--b "no reserve: policy Reserve months=0"` |
| `policy P2 Order setting=value ...` | the same for one airline only | `--b "P3 bolder: policy P3 Spend share=0.9"` |

Several changes go in one variant: `--b "lean: policy Reserve months=0; config Taxes.On=false"`. Give the two variants different labels.

### Examples

```
python3 tools/sensitivity.py --seeds 10
python3 tools/sensitivity.py --seeds 10 --b "no hold-back: policy Reserve hold_tax=off"
python3 tools/sensitivity.py --seeds 20 --months 48 --airlines 4 --b "taxes off: config Taxes.On=false"
pypy3 tools/sensitivity.py --seeds 10 --processes 4 --a "DC-3s only: policy Choose types=DC-3" --b "any type: none"
python3 tools/sensitivity.py --seeds 10 --months 24 --position "Jets 1965"
python3 tools/sensitivity.py --seeds 10 --months 24 --save Build_56_MixedType_1947_01_02 --b "no reserve: policy Reserve months=0"
```

### 1.5 Starting points: a starting position or a saved game (build 57)

**`--position NAME`** starts every game from a starting position (How the game works 10.9): the file `positions/NAME.txt` that the Game page's Starting positions box writes, or a path to any `.txt` position file. In these games every airline is a computer airline playing Autopilot (a few settings varied), P1 included (there is no watcher), named as in the Players table of `data/config.json` (Player 1, Computer 1, Computer 2, ...), so the position's lines find them by number or by name. There are `--airlines` of them, or more if the position names a later airline.

**`--save NAME`** lets every game go on from a saved game: a name in the `saves` folder, or a path to any of the save's files. Its airlines play as the save has them: a computer airline by its policy, a human airline by the policy it has (a human airline with no policy only flies its routes, as it would if you stopped playing). The seed replaces the save's own random numbers, so the spread shows how much the months after the save vary. A `config` change applies to the save's own settings. The counts (rights bought, aircraft sold, times below zero, tax) cover only the months the tool plays.

### Reading the report

While it works the tool prints a line for each game finished. Then, for each airline, one row per result:

| Row | Meaning |
|---|---|
| cash, net worth | at the end of the game |
| fleet + orders | aircraft owned and on order at the end |
| operating profit, all months | revenue less operating expenses over the months played |
| income tax paid | over the months played |
| landing rights bought | rights bought, at the draft or at auction |
| months with no rights bought | a long run of these can mean an airline is starved of cash or of airports |
| aircraft sold, times cash went below zero, tax penalties | signs of trouble even when the money looks fine |

Each variant's column shows the mean over the seeds and, in parentheses, the spread: the standard deviation across seeds. With two variants, the last column shows the difference B - A seed by seed: its mean, its spread, and **t**, the mean difference divided by its standard error (the spread divided by the square root of the number of seeds). The verdict after t is **real** when |t| is at least 3 and at least 80% of the seeds agree in sign, **maybe** when |t| is at least 2, and **noise** otherwise. With only one variant there is no t: the report says how to add `--b`.

A shortened example (4 seeds, 12 months, taxes on against taxes off). The tool prints it as plain columns on one line per row; here it is set as a table:

**Airline P2**

| Result | as is: mean (spread) | taxes off: mean (spread) | difference B - A: mean (spread) | t | verdict |
|---|---|---|---|---|---|
| cash | $126,202 ($5,050) | $220,960 ($8,053) | $94,758 ($3,005) | 63.1 | real |
| operating profit, all months | $731,055 ($8,145) | $767,928 ($8,053) | $36,873 ($173) | 426.6 | real |
| income tax paid | $257,885 ($3,095) | $0 ($0) | -$257,885 ($3,095) | -166.7 | real |
| landing rights bought | 10.0 (0.0) | 10.0 (0.0) | 0.0 (0.0) | 0.0 | |

Here the airline's cash at the end differs by about $95,000 while the seeds move it by only about $3,000 either way, so turning taxes off is a real effect, as one would expect. A bankrupt airline is listed under its table with the number of games it went bankrupt in.

### How many seeds, how long

Ten seeds find effects of moderate size; twenty or more find small ones. Each game of 36 months with two computer airlines takes from several seconds to about a minute, depending on the computer and on how big the airlines grow; games with more airlines, more months or later starts take longer. The games run side by side, one per processor core unless `--processes` says otherwise. PyPy (`pypy3`) is two to three times faster than ordinary Python.

## 2. Tools for keeping the program and the documents in order

These are for whoever changes the program or the documents. A player never needs them.

### tools/companion.py: the AI companion

Writes `docs/AI_COMPANION.md`, the file a player gives an AI assistant so it can answer questions about AirlineSim. It is put together from the hand-kept briefing `docs/AI_COMPANION_CORE.md`, the latest entries of `docs/BUILD_HISTORY.md` and the whole of `docs/HOW_IT_WORKS.md`.

```
python3 tools/companion.py            write docs/AI_COMPANION.md
python3 tools/companion.py --check    exit 1 if the file is not what it would write (the tests run this)
```

### tools/function_ref.py: the function reference

Writes `docs/FUNCTIONS.md`: every public function and method of the `airlinesim` package, module by module, with its signature, what it does (the first paragraph of its docstring), a table of its arguments (name in words, type, meaning, values allowed, default) and what it returns. The code has no type hints, so types and meanings come from `docs/function_ref_args.json` (per function, per module, or a glossary for names used everywhere). A function added or changed needs its notes there; the tests fail while an argument has none or the file is out of date.

```
python3 tools/function_ref.py            write docs/FUNCTIONS.md
python3 tools/function_ref.py --check    exit 1 if docs/FUNCTIONS.md is not what the code and the notes give now
python3 tools/function_ref.py --missing  list the arguments that have no description yet, by module
```

### tools/doc_tables.py: generated tables and index checks

Keeps the policy tables and the indexes of the documents in step with the code. Without options it only checks: every policy line shown in How the game works and the First years guide is read by the game's own policy reader without a problem, and every index entry names a section that exists. With `--write` it also rewrites the generated parts: the settings table of each order in section 11 of How the game works, section 12 (every policy order and setting from A to Z), and the indexes.

```
python3 tools/doc_tables.py            check only: exit 1 on a problem
python3 tools/doc_tables.py --write    also rewrite the generated parts
```

### tools/arch_diagrams.py: architecture diagrams

Draws the architecture diagrams of `docs/ARCHITECTURE.md` and `docs/DODAF.md` as SVG pictures and writes the same diagrams as PlantUML text in `docs/architecture/*.puml`. It needs nothing beyond Python. Anyone with PlantUML (on Ubuntu: `sudo apt install plantuml`) can draw the `.puml` files too. The diagrams are black, white and grey, with words and shapes carrying the meaning.

```
python3 tools/arch_diagrams.py
```

### tools/make_shared_save.py: the shared test save

Writes `tests/shared_save/SharedTest_*.json`: the tests' computer-airline game played to 1 July 1947 with flight traces and sample travellers on, in the save format once shared with the Wolfram version. The tests load it and play on; the cash must come out the same. Run it only when a change of rules is meant to change that game, and then say so in the build history.

```
python3 tools/make_shared_save.py
```

### tests/run_tests.py: the tests, several at once

The tests are not in `tools/`, but whoever changes the program runs them after every change. They print one line per check and end with *Passed N, failed M.* and the time taken.

```
python3 tests/run_tests.py                 all checks, one process per processor core (since build 69)
python3 tests/run_tests.py --quick         leave out the long games
python3 tests/run_tests.py --jobs=1        all checks, one after another in one process
python3 tests/run_tests.py --jobs=4        all checks, four processes at once
```

Since build 69 the run uses every core unless told otherwise; until build 68a one process was the default and `--jobs=auto` asked for one per core (it still does). The run in one process (`--jobs=1`) is still worth doing before a build is sent out: there every group starts from what the groups before it left behind, which finds a check that depends on, or leaves behind, something it should not (two such checks of build 68 failed only that way).

The checks come in about 45 groups: the Wolfram port's checks with the 3-year test game (`wl_tests`), the formula checks, one group for each build's checks, the 24-month smoke game and the web server. With `--jobs` each group starts in a fresh copy of the program, made with the operating system's *fork*, with its own scratch folders for the log, Debug files and exports, so no group sees what another left behind, and each starts from the same new game. The longest groups start first. Each group's output is held until all are done and then printed in the usual order, so the run reads as it does in one process, and the last lines name the three longest groups.

*Fork* exists on Linux and the Mac (and in WSL on Windows). Where it does not, as in Windows itself, the tests run in one process, and the 9 checks of the weekly split by airline, which plays each airline in a process of its own, are skipped: each prints *skip* with the reason, and the last line says how many were skipped. There the 3-year test game plays one day at a time and must end with the cash of the game with the weekly split off. The tests and the documentation tools read and write every file as UTF-8, so Windows' own text encoding changes nothing.

The run can never be shorter than its longest group, the 3-year test game, which is a single game played day after day and cannot be split. On a four-core computer (with PyPy) the full run took 562 seconds in one process and 231 seconds with `--jobs=auto`, which is the 3-year game's own time, so more cores would gain nothing more.

### tools/month_factors.py: what makes a month slow

Since build 62 each month's CLOCK line in the log (how long the month took to play) is followed by a *factors* line: departures, passengers, connecting passengers, aircraft and those flying, routes, legs, airlines, landing rights, city pairs flown, whether the weekly split, Other Airlines, tracing and Debug were on, the policy orders in use, the Python used, the processor cores, the memory used and the log's size. The tool reads them, prints a table of the months, and fits the seconds to the factors you name by least squares, so you can see which ones the time grows with. Months loaded part-way (after a load) are left out of the fit. Standard library only.

```
python3 tools/month_factors.py                                   # saves/AirlineSim_log.txt, table only
python3 tools/month_factors.py saves/AirlineSim_log.txt --fit=departures,passengers,aircraft
```

A fit needs more months than factors; logs from builds before 62 have the times but no factors.

### tools/coverage_trial.py: Coverage against Autopilot

Plays the same game twice from the same seed, once with your airline on the Coverage policy and once on Autopilot (the computer airlines on Autopilot in both), and prints, every six months, each airline's cash, fleet, airports held, people served and its share, and the profit of the last 12 months; at the end, how often Profit guard dropped a route, the milk runs made, and the save files to load and look at on the Map. Run it on your PC; a long run takes a while.

```
pypy3 tools/coverage_trial.py --seed=random --until=1965 --game=Classic
pypy3 tools/coverage_trial.py --seed=751980 --until=1955 --game=Regional
```

### tools/city_data_442.py: city people and income from history (build 76)

Rebuilds each airport's people (`Pop`, from the UN's *World Urbanization Prospects*) and income (`Income`, from the *Maddison Project Database*, relative to the USA) in data/airports.json, and the USA's own income in data/us_income.json, from two CSV files in a data folder (one row per city or country, one column per year). It reports the airports and countries the sources do not cover; those keep their earlier numbers and say so in `PopSource` and `IncomeSource`.

    python3 tools/city_data_442.py DATA_DIR

### tools/border_factors_446.py: border factors per flow (build 76)

Fits data/border_factors.json: for each flow between regions and each year with history, the factor that makes the game's demand on the flow stand to history as North American domestic demand does. History is data/other_airlines.json to 1978 and, for later years, DATA_DIR/flows_later.csv, which the tool writes from the World Bank's passengers carried by region (DATA_DIR/raw/wb_IS.AIR.PSGR_1970-2019.json) unless `WB_LATER` is False. It prints each flow's factors.

    python3 tools/border_factors_446.py DATA_DIR

How it works, section 18, says step by step how to bring the data up to date with both tools.

### tools/build_native.py: the optional fast library (build 77)

`python3 tools/build_native.py` compiles `airlinesim/native/flowsolve.cpp` into a library for this computer with g++ (or clang++): `sudo apt install g++` first on Linux or WSL. The Flow mode solve then runs in C++, with the same results to the last digit (How It Works 19). `--status` says whether the game is using it, and `--remove` deletes it. The game checks the library each time it starts and leaves it unused if any digit differs. `ASIM_NATIVE=0` switches it off for one run. The library is never in the zip.

### tools/day_digest.py: a fingerprint of every day (build 77)

Plays a game and writes a short fingerprint of the whole game state after every day. `--compare A B` names the first day, and the part of the state, where two runs differ. It checks that CPython, PyPy, the fast library and the C++ version of the game play the same game.

### tools/update_fuel_prices.py: historical fuel prices (build 79)

```
python3 tools/update_fuel_prices.py            check the three EIA links, then update data/fuel_price.json if all work
python3 tools/update_fuel_prices.py --check    only check the links
```

Does what the Settings page's *Update fuel prices* button does (HOW_IT_WORKS section 20). The links are in data/data_sources.json; the old table is kept as data/fuel_price.previous.json.

### tools/update_airline_pay.py: historical airline pay (build 80)

```
python3 tools/update_airline_pay.py            check the three FRED links, then update data/labor_cost.json if all work
python3 tools/update_airline_pay.py --check    only check the links
```

Does what the Settings page's *Update airline pay* button does (HOW_IT_WORKS section 20). The links are in data/data_sources.json; the old table is kept as data/labor_cost.previous.json.

### tools/wl2json.py: the old data converter

A one-off converter from the Wolfram version's data files (`aircraft.wl`, `airports.wl`, `config.wl`, `cpi.wl`) to the JSON files in `data`. The Wolfram version stopped at build 29, and the JSON files and `docs/CONFIG.md` have been kept by hand since, so **do not run it**: it would replace them with the build 29 data. It is kept for the record.

```
python3 tools/wl2json.py <folder with the .wl files> [output folder]
```
