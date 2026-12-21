# AirlineSim C++ engine (to-do 452)

The rules of AirlineSim in C++17, standard library only, built beside the Python game and checked against it to the
last bit. This is step 6 of the port plan (AirlineSim_todo452_cpp_port_plan_build_75z.pdf): it plays whole games of
build 78, by the day or in Flow mode, with airlines run by hand, by policy orders (every order, in act and suggest modes)
or by the computer, exactly as Python plays them, and it is built as a library that the Python game loads to play its
days (the game's airlinesim/cppengine.py; How the game works, section 20). The engine stops and names the rule when a
game needs one it does not have yet: Regional games and territories, traveller traces, the Debug switch, Flow mode's
second choices and split decisions, connecting prices set by hand, policies saved by builds 39 to 45, computer airlines
without a policy.

## The library, and building it on another kind of computer

    make libasim.so        Linux and WSL (g++ 11 or newer)
    make asim.dll          Windows, cross-built on Linux (sudo apt install g++-mingw-w64-x86-64-posix); needs no other file
    make libasim.dylib     Mac, on the Mac itself (xcode-select --install); never built or tested by us

Copy the library into the game's lib folder. Then check it, from the game folder:

    python3 tools/engine_check.py          (the same file as tests/selfcheck.py here; or: make selfcheck GAME=/path/to/AirlineSimPy)

It plays the four kept games of selfcheck/ in the library and compares the fingerprint of the whole game after every
day with what Python wrote for the same games. A library that passes plays as Python does; one that fails must not be
used, and the first differing day it names is where to look (tests/diffday.sh shows which part of the game differs).

Notes for a build on a Mac or with another compiler:
- Keep -ffp-contract=off. Without it a compiler may fuse a multiply and an add into one step (always possible on Apple
  silicon), and results differ in the last digit.
- All mathematics is the engine's own (src/xmath.hpp); nothing depends on the computer's exp, log or pow.
- Numbers are read from text with std::from_chars. Where the C++ library has none for decimals (Apple's libc++ before
  version 20), src/json.cpp uses strtod in the "C" locale instead, by itself; -DASIM_STRTOD forces that way anywhere
  (checked on Linux: four games the same).
- Numbers are written with std::to_chars, which on a Mac needs macOS 13.3 or newer as the deployment target.
- The C calls are in src/capi.cpp (asim_new, asim_adopt, asim_put, asim_run_start, asim_step_stops, asim_part, ...);
  tests/cpplib.py shows them used from Python.

## What is here

| File | What it holds | Python counterpart |
| --- | --- | --- |
| src/json.hpp, json.cpp | JSON values that keep whole and decimal numbers apart and keys in the order added; reading; writing exactly as Python's json.dump writes a save | json, saveload.py |
| src/xmath.hpp | the game's own exp, log, power, sine, cosine, arcsine and plain sum | airlinesim/xmath.py |
| src/calendar.hpp | day numbers, dates, month arithmetic | util.py (calendar) |
| src/game.hpp, game.cpp | one game as an object: the data tables, the sixteen parts of a save, people, incomes, price level, distance, border factors, a city pair's demand and reference fares | data.py, demand.py, otherair.border_factor |
| src/py.hpp | Python's round(x, n), round(x), text formats, dict reading | built-ins |
| src/rules.cpp | calendar and ledger helpers, aircraft types and costs, landing rights, fleet, routes, spacing, timetable cap, tickets (through and connecting markets) | util.py, data.py, rights.py, fleet.py, routes.py, tickets.py |
| src/market.cpp | the route index, offers on a city pair, frequency and waiting, seat values, Other Airlines | pricing.py, demand.py, otherair.py |
| src/day.cpp | the clock, a day of flying, the day's seat sales (rounds, fair shares, spill, connections, same-day rebooking) | simulation.py |
| src/game.hpp (AirportSeam, BankSeam) | federation stage F0: the two seams through which every question about airports and the bank passes, with the classic stand-ins (in actions2.cpp and rules.cpp) that answer with the rules as they were; a game that names another stand-in is refused and plays in Python | airlinesim/seams.py |
| src/month.cpp | month start, fixed costs, taxes, auctions, bankruptcy, history, the analysis record, loading a game, the day's fingerprint | simulation.py, taxes.py, auctions.py, reports.py, analysis.py, saveload.py |
| src/flow.cpp | Flow mode: the period's network, departure rounds, the solve, rebooking, booking, fares paid as flown | flow/mode.py, network.py, solve.py |
| src/fares.cpp | fare searches, the estimates behind every route decision | pricing.py, estimates |
| src/actions.cpp, actions2.cpp | every request a player or a policy can make (buy, sell, order, routes, rights, bids, proposals) | actions.py and the modules it calls |
| src/policy.cpp | policy settings, if blocks, the decision log, the daily and monthly tick | policy.py |
| src/policy_routes.cpp | Route idle, Serve, Profit guard, Rebalance, Improve routes, the route search | policyroutes.py, routeplan.py |
| src/policy_rights.cpp | Buy first, Gateways, Buy also, Expand by range, gas stops, Auctions | policyrights.py |
| src/policy_fleet.cpp | Spend, Mix, Choose, Trim losers, Replace, Rescue, proposals, the route summary report | policyfleet.py |
| src/stops.cpp | when the clock stops (stranded, cash below zero, policy questions, ...), a run's start and going back to it | simulation._watch, stop_reasons |
| src/capi.cpp | the library's C calls | airlinesim/cppengine.py |
| selfcheck/ | four kept games of build 80 (day by day, month memory) with Python's fingerprints | |
| tools/play.cpp | loads a save, plays it on, writes the fingerprint after every day (Flow mode: every period) | tests/handmade.py play |
| tools/ | small programs the checks run | |
| tests/ | the checks, in Python, comparing with the Python game | |

## Build and check

    sudo apt install g++ make        (once)
    make
    python3 tests/xmath_same.py  /path/to/AirlineSimPy ./xmath_check 1000000
    python3 tests/market_same.py /path/to/AirlineSimPy ./market_check 50000
    ./roundtrip /path/to/AirlineSimPy/saves/*.json
    python3 tests/play_same.py   /path/to/AirlineSimPy ./play --days 400
    python3 tests/play_same.py   /path/to/AirlineSimPy ./play --days 400 --flow week
    python3 tests/play_same.py   /path/to/AirlineSimPy ./play --days 400 --flow month --start 1977
    python3 tests/policy_same.py /path/to/AirlineSimPy ./play --days 400 --players "Autopilot,Coverage,Computer,computer"
    python3 tests/batch.py       /path/to/AirlineSimPy --games 32 --jobs 8 --days 1200

Each check draws a fresh seed from the clock and prints it. xmath_same compares a million values of the six functions
bit for bit. market_same plays a 200-day game in Python, has the engine read the state, write it again (every byte must
be the same) and compute 50,000 random city-pair markets between 1946 and 2060 (every bit must be the same). roundtrip
reads and writes any save files and reports the first byte that differs.

play_same has Python make and save a game of four airlines with hand-made routes (tests/handmade.py: a through route,
an express route, a timetable cap, a one-way trip, an Atlantic route with gas stops, connections), plays it on in a fresh
Python and in the engine, and compares the fingerprint of the whole state (every airline's cash in full and a SHA-256 of
each of the sixteen parts of a save) after every day; in Flow mode after every period. Options: --flow week|month,
--start 1977 (jets; seat values from 1978), --one-process (the weekly split off), --world region|world (shuffled world),
--seed N, --keep DIR.

The AirlineSimPy folder must be build 76 with the step 0 change (airlinesim/xmath.py, and flow/network.py numbering
its offers).

## Rules of the code

* Compiled with -ffp-contract=off and never with -ffast-math: the compiler may not merge or reorder arithmetic.
* No system exp, log, pow, sin, cos or asin in the rules of the game: only xmath.hpp. Square root, floor and + - * / are
  exact by the IEEE standard and are used directly.
* Where Python adds up a list, the engine adds in the same order (psum).
* Nothing is global: a Game object holds a whole game.
* A shuffled world is dealt out as Python deals it (its random numbers, the Mersenne Twister, are reproduced).
* Not yet calculated: see the list at the top. The engine refuses such a game and names the rule; it never guesses.
