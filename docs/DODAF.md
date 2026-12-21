# AirlineSim in DoDAF views

As of 3 Nov 2026, build 55. This document describes AirlineSim in a subset of the views of DoDAF 2.02, the US Department of Defense Architecture Framework, for readers who know that framework. It covers:

| View | Name | Section |
|---|---|---|
| AV-1 | Overview and Summary Information | 1 |
| AV-2 | Integrated Dictionary | 2 |
| OV-1 | High-Level Operational Concept Graphic | 3 |
| OV-5a | Operational Activity Decomposition Tree | 4 |
| OV-5b | Operational Activity Model | 5 |
| OV-6c | Event-Trace Description | 6 |
| DIV-2 | Logical Data Model | 7 |
| SV-1 | Systems Interface Description | 8 |
| SV-4 | Systems Functionality Description | 9 |
| SV-10b | Systems State Transition Description | 10 |
| SV-10c | Systems Event-Trace Description | 11 |

The UML diagrams the views reuse are explained in `ARCHITECTURE.md`. Every picture is drawn by `tools/arch_diagrams.py` (our own script, standard library only), and each also exists as PlantUML text in `docs/architecture/` (render it with `sudo apt install plantuml`, then `plantuml docs/architecture/*.puml`). The pictures use black, white and grey only; built parts are drawn solid, planned ones dashed.

## 1. AV-1 Overview and Summary Information

| Item | |
|---|---|
| Architecture | AirlineSim, Python version, build 50 (28 Oct 2026) |
| Architect | Richard (owner and game designer), with Claude writing the code and documents |
| Scope | The game program: its pages, simulation engine, policy engine, data and files, as of build 50. Planned parts that already shape the design are shown dashed: the airport interface and Airport Simulator and a batch runner for many headless games |
| Purpose | To show how the game is built and where its next changes fit, so that the design can be reviewed and kept clean as the game grows |
| Context | A business game of airlines from 1946 onward, played day by day: up to four airlines, human or computer, buy landing rights and aircraft, fly routes and set fares; travellers choose among the offers. The program runs on the player's PC (Windows with WSL, or Ubuntu) and is played in a web browser |
| Viewpoints | Operational (what the players and the game do), data, and systems (how the program does it) |
| Tools and formats | Markdown documents with PDFs; pictures as SVG drawn by our own script; diagrams as PlantUML text. No XMI for now |
| Assumptions | Python 3 standard library only; one main process, and since build 50 one process per airline for each week; one lock around the game state; the same seed and the same actions give the same game to the cent |

**Findings.** Writing these views brought out five points about the design as it stands:

1. **The lock made pages wait.** Every web request holds one lock (`web.LOCK`) while it runs, so until build 48, while the clock ran 366 days, no page could be read. This was the first part of, done in build 49: the clock runs in the background and lets go of the lock between days for pages, which show the last finished day (SV-10c).
2. **The market is the hot loop.** Most of a day's time is spent sharing travellers among offers (`simulation.settle_departures` and `settle_round`). Split by airport it would not divide (connecting tickets share onward seats at the hubs); since build 50 it is split by airline instead, a week at a time, each airline in a process of its own (I7).
3. **Two modules are large.** `web.py` (3,465 lines) holds every page; `policy.py` (2,590 lines) holds the policy engine's core. Both work, but a split by page or by order family would make them easier to change.
4. **The simulation calls the policy engine directly.** `simulation.py` runs `policy.daily_tick` and `turn_tick` each day; the policy's changes come back only through the action queue. That direction (engine to policy, changes back by queue) keeps a policy from changing the state in the middle of a day.
5. **The ownership table holds the parts apart.** `state.WRITERS` and `tests/ownership.py` make sure each field of the state is changed only by the module that owns it. It is the main reason the modules could be split (build 38) without changing a cent of the test games.

## 2. AV-2 Integrated Dictionary

| Term | Kind | Meaning | In the code |
|---|---|---|---|
| Airline, player | Performer | One of up to four players: human, computer or inactive | `S.players[P1..P4]` |
| Computer | Performer | An airline played by the program through its policy (Autopilot, a few settings varied) | `Type: Computer` |
| Game Admin | Performer | The person who sets up the game and may edit the computers' policies | Game page |
| The bank | Performer (external) | Sells landing rights and aircraft, charges the month's costs, bids half the price in auctions | rights.py, fleet.py, auctions.py |
| Travellers | Performer (external) | Demand between city pairs; they choose offers by price, frequency and time | demand.py, simulation.py |
| Landing rights | Resource | The right to use one of an airport's two slots, usable from its effective date | `S.rights` |
| Draft | Event | The monthly round in which each airline, in an order drawn from the seed, may buy rights at one airport | `ai.landing_rights_draft` |
| Aircraft | Resource | One aircraft of a type, with a cabin split, owned by an airline | `S.aircraft` |
| Order | Resource | An aircraft bought and not yet delivered | `S.orders` |
| Route | Resource | 2 to 8 airports flown in order, Periodic (back and forth) or Finite | `S.routes` |
| Line | Resource | Routes a policy plans together (a long-haul route with its feeders) | routeplan.py |
| Policy | Rule set | An airline's standing orders with modes (off, propose, act) and settings | `Policy` in a player record, policy*.py |
| Preset | Rule set | A named policy kept as text | `policies/*.txt` |
| Action queue | Mechanism | The day's changes asked for by players, policies and computers, carried out in order at the end of the day | `S.queue`, actions.py |
| Ledger | Record | Every cash move by category and day | `S.ledger`, `util.adjust_cash` |
| Decision log | Record | Every decision a policy took, with its reason | `DecisionLog` |
| Analysis record | Record | Monthly figures kept for the Compare page | `S.analysis`, analysis.py |
| Seed | Parameter | The number all the game's random draws come from (business cycles, draft order) | `RandomSeed`, Game page |
| Game type | Parameter | Classic, or Regional (each airline a territory, shared ports, interline tickets, a service score; build 54; set by the Players table's Territory column since build 54b) | `GameType`, `Regional`, regional.py |
| Territory | Resource | The regions where a Regional game's airline may buy landing rights, with its hub as home base | `Territory`, `HomeBase` in a player record |
| Shuffled world | Parameter | A world where airports' population and income are dealt at random | `WorldShuffle`, `WorldSeed` |
| In the red | State | Cash below zero at the end of a day; bankrupt if still below zero after three months | `RedSince`, `RedDeadline` |
| Auction | Event | The sale of a slot given up or lost at bankruptcy; the bank bids half the price paid | `S.auctions` |
| A0 to A9 | Diagram element | Operational activities (OV-5a) | this document |
| I1 to I9 | Diagram element | System interfaces (SV-1) | this document |
| Solid / dashed | Diagram element | Built / planned (OV-1, SV-1); call / return in sequence diagrams | all diagrams |

## 3. OV-1 High-Level Operational Concept Graphic

![OV-1 operational concept](images/arch_ov1.svg)

Up to four airlines compete for travellers between the world's cities from 1946 on. Each month the bank holds a draft of landing rights; airlines buy aircraft from the bank, fly them on routes between airports where they hold rights, and set fares. Every day, travellers between each pair of cities choose among the airlines' offers by price, frequency and time; what they pay is the airlines' revenue, and the bank charges each airline its costs. An airline whose cash stays below zero for three months goes bankrupt; its aircraft are seized and its slots auctioned. Each airline is run by a person, by a policy (standing orders the person writes), or by the computer. The Game Admin sets the game up. Planned (dashed): an Airport Simulator whose players own the airports, and a batch runner that plays many games without pages to compare policies.

## 4. OV-5a Operational Activity Decomposition Tree

![OV-5a activity decomposition](images/arch_ov5a.svg)

The game's one top activity, A0 Run an airline business game, breaks down into nine activities, each with three sub-activities:

| Activity | Sub-activities |
|---|---|
| A1 Set up a game | players, home base, years; seed, world (build 48); save, load, export |
| A2 Acquire airports | buy rights at the monthly draft; bid in auctions; sell a slot by auction |
| A3 Manage the fleet | order, take delivery; refit, sell, cancel; replace with newer types |
| A4 Plan the network | create routes, lines; assign aircraft, space them; reposition aircraft |
| A5 Set prices | set fares per leg; optimize, on a schedule; connecting prices |
| A6 Carry travellers | make demand by city pair; share it by price, frequency; board, refund, settle money |
| A7 Govern by policy | write the policy; run orders daily, propose; ask, log every decision |
| A8 Monitor and analyse | reports, map, tracking; Compare, analysis record; messages, Ask Claude |
| A9 Enforce the rules | costs at month end; cash below zero, bankruptcy; fleet limit, fare caps |

## 5. OV-5b Operational Activity Model

![OV-5b activity model](images/arch_ov5b.svg)

The arrows are the flows between activities. A1 starts all the others and is not connected to keep the picture clear.

| From | To | Flow |
|---|---|---|
| The bank | A2 Acquire airports | landing rights at the draft price |
| The bank | A3 Manage the fleet | aircraft, delivery month |
| A7 Govern by policy | A2 | rights orders |
| A7 | A3 | fleet orders |
| A7 | A5 Set prices | re-price |
| A8 Monitor and analyse | A7 | outlook, reports, decision log |
| A2 | A4 Plan the network | usable airports |
| A3 | A4 | aircraft |
| A4 | A6 Carry travellers | departures with seats |
| A5 | A6 | fares |
| Travellers | A6 | demand |
| A6 | A9 Enforce the rules | cash (revenue, costs) |
| A6 | A8 | loads, revenue, travellers turned away |

Two flows are not drawn, to keep the picture without crossings: A9 to A2 (slots of a bankrupt airline go to auction) and the bank to A9 (the month's ownership costs).

## 6. OV-6c Event-Trace Description

![OV-6c event trace](images/arch_ov6c.svg)

A month of the game as events between the performers. On the 1st the game clock has the bank draw the month's draft order from the seed; each airline in turn buys rights at one airport (a human by hand, from a list or by policy; a computer by its Expand by range order). Aircraft due this month are delivered at the home base and the month's ownership costs are charged. Every day the airlines offer departures with seats and fares, travellers buy tickets, and the day's queued actions are carried out at its end. At the month's end each airline gets its statement and scheduled re-pricing runs. If an airline's cash has been below zero for three months it goes bankrupt; its aircraft are seized and its slots auctioned to the others.

## 7. DIV-2 Logical Data Model

![DIV-2 logical data model (UML class diagram)](images/arch_data_model.svg)

The logical data model is the UML class diagram of `ARCHITECTURE.md`, section 2. Its entities:

| Entity | Key | Saved | Main relations |
|---|---|---|---|
| GameState S | (one) | yes, as 16 parts | holds everything below except the static data |
| Player | P1 to P4 | players | has one Policy; owns Aircraft, Orders, Routes, Landing rights |
| Policy | (in Player) | players | orders with modes and settings; DecisionLogEntry per decision |
| QueuedAction | Id | queue | asked for by a Player, carried out at the end of the day |
| LedgerEntry | Day, Category | ledger | one cash move of a Player |
| Message | Date | messages | to a Player or to all |
| Aircraft | AC.. | aircraft | of one AircraftType; on at most one Route |
| Order | Id | orders | of one AircraftType; becomes an Aircraft at delivery |
| Route | R.. | routes | 2 to 8 Airports in order |
| LandingRights | Id | rights | a slot at one Airport (two usable per airport) |
| Auction | AU.. | auctions | a slot at one Airport; Seller is a Player |
| AircraftType | Type | no (data/aircraft.json) | static |
| Airport | Code | no (data/airports.json) | static; DemandOf in a shuffled world |

## 8. SV-1 Systems Interface Description

![SV-1 systems interfaces](images/arch_sv1.svg)

| Interface | Between | Carries | Status |
|---|---|---|---|
| I1 | Web browser and web server | HTTP on localhost:8000: GET for pages, POST /action for buttons, a redirect back to the page | built |
| I2 | Web server and game engine | Python calls: the public API (`__init__.py`), the clock buttons | built |
| I3 | Web server and reports | Python calls: statements, outlook, demand, map, Compare | built |
| I4 | Game engine and policy engine | daily orders (`daily_tick`, `turn_tick`); the policy's changes come back as queued actions | built |
| I5 | Persistence and the file system | JSON (data, saves, ui settings) and text (policies, the log) | built |
| I6 | File system and the Claude app or claude.ai | the game summary file in `exports/`, which the player drags into a message | built |
| I7 | Main process and the airline processes | each airline's share of every city pair's travellers out at the start of a week; the airline's records (player, aircraft, routes, rights, orders, queue, bids, demand and statistics rows, messages, ledger) back at its end | built |
| I8 | Game engine and an airport simulator | airport rules behind one interface whose default reproduces today's rules | planned |
| I9 | Batch runner and game engine | headless games for policy sweeps | planned |

## 9. SV-4 Systems Functionality Description

The system functions, the modules that carry them out and the activities (OV-5a) they support:

| Function | Modules | Inputs | Outputs | Activities |
|---|---|---|---|---|
| Serve pages and buttons | web.py | HTTP requests, the state | pages, queued actions, clock runs | all |
| Start and save a game | simulation.new_game, saveload.py, data.py | players, home base, years, seed, world | the state, save files | A1 |
| Run the clock | simulation.advance_one_day, advance_with_stops | the state | the next day; reasons to stop | A6, A9 |
| Monthly rights draft | ai.landing_rights_draft, rights.py, policyrights.py | draft order, rights orders | rights bought (pending) | A2 |
| Auctions and bankruptcy | auctions.py | slots put up, bids, cash | slots sold, airlines bankrupt | A2, A9 |
| Buy, deliver, refit, sell aircraft | fleet.py | orders, cash | aircraft, cash moves | A3 |
| Routes and assignment | routes.py, fleet.assign_route, routeplan.py | stops, aircraft | routes, aircraft on routes, repositioning | A4 |
| Fares | pricing.py, routes.py, tickets.py | demand, competitors' fares | fares per leg, connecting prices | A5 |
| Market | demand.py, simulation.settle_departures, tickets.py | departures, fares, demand | boardings, revenue, turned away | A6 |
| Aircraft movement | simulation.aircraft_step, tracking.py | routes, schedules | departures, landings, traced flights | A4, A6 |
| Policy orders | policy.py, policytext.py, policyrights.py, policyfleet.py | the policy, the state | queued actions, questions, decision log | A7 |
| Action queue | actions.py | actions asked for | changes carried out in order | A2 to A5 |
| Cash, ledger, messages | util.py | cash moves, texts | balances, ledger, messages | A9, A8 |
| Month's costs | simulation.charge_fixed_costs | fleet, rights | cash moves | A9 |
| Depreciation and income tax (build 53; annual return, build 54) | taxes.py | profit, fleet, the year's rate | depreciation, tax owed, payments and refunds | A9 |
| Regional game (build 54) | regional.py, rights.purchasable_q, tickets.compute_interline | territories, shared ports | rights allowed, interline offers, service score | A2, A6, A8 |
| Reports and analysis | reports.py, analysis.py | the state | statements, outlook, analysis record | A8 |
| Ask Claude export | claude_export.py | the state, a question | the game summary file | A8 |
| Bookkeeping checks | debugcheck.py | the state (with Debug on) | errors found | A9 |

## 10. SV-10b Systems State Transition Description

The aircraft's state machine is in `ARCHITECTURE.md`, section 4:

![SV-10b aircraft states](images/arch_aircraft_states.svg)

Three more objects change state in the game:

![SV-10b landing rights, cash and auction](images/arch_sv10b.svg)

* **Landing rights** are asked for at the draft turn (queued), refused if the slot is taken or the cash is short, or bought (pending until the effective date, then usable). The holder may put usable rights up for auction; they end when the auction sells them, or when the holder goes bankrupt.
* **An airline's cash**: below zero at the end of a day, the airline is in the red; every player is warned and it has three months (`GraceMonths`) to get back above zero. If it does not, it is bankrupt: its aircraft are seized and its rights freed.
* **An auction** is open for ten days (`DurationDays`) or until every eligible airline has bid or passed. The highest bid above the bank's wins; the bank bids half the price first paid (`BankBidFraction`) and buys the slot if nobody beats it.

## 11. SV-10c Systems Event-Trace Description

Two traces. The first is one simulated day, explained in `ARCHITECTURE.md`, section 3:

![SV-10c one simulated day](images/arch_day_sequence.svg)

The second follows a purchase from the click to its effect:

![SV-10c a purchase from the click to its effect](images/arch_sv10c.svg)

The player clicks Order (or presses R) on the Fleet page. The browser posts the action; `web.py` calls `buy_aircraft`, which checks the cash after the day's queue, the fleet limit and the order warning, and either queues the purchase or refuses it with a message that says how to fix the problem. The page shows the order as queued. When the day ends (Next day, or D), the queue is carried out: the price leaves the airline's cash and the order is recorded for delivery.

Every request holds the one lock while it runs. Until build 48 the clock ran inside its button's request, so while it ran no other request was answered. Since build 49 a run plays in a thread of its own: between two days it lets go of the lock whenever a page is waiting, so pages show the last finished day with its date; a Stop button ends the run at the end of the current day; and buttons that change the game are held until the run stops, then done in order (since build 53 changes to the policy are done at once, between two days).
