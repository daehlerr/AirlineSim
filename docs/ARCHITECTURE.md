# AirlineSim architecture (UML)

As of 3 Nov 2026, build 55. This document describes how the Python version of AirlineSim is built, in four standard UML diagrams: a component diagram, a class diagram of the data model, a sequence diagram of one simulated day and a state machine of an aircraft. A second document, `DODAF.md`, gives the same system in a subset of DoDAF views for readers who know that framework.

Each diagram exists in two forms:

* **The picture** in `docs/images/arch_*.svg`, used by this document and its PDF. The pictures are drawn by `tools/arch_diagrams.py`, a script of our own that uses only the Python standard library (`python3 tools/arch_diagrams.py` writes them again).
* **The text** in `docs/architecture/*.puml`, in PlantUML notation, the usual text form of UML. The same script writes these files. They can be turned into pictures on your own machine with `sudo apt install plantuml` and then `plantuml docs/architecture/*.puml`. PlantUML lays a diagram out by itself, so its pictures look different from ours but say the same thing.

The diagrams use black, white and grey only. Where the kind of a line matters, its pattern (solid or dashed) and its arrowhead carry it, never a colour. No XMI (the exchange format of UML modelling tools) is made for now.

## 1. Components

![UML component diagram](images/arch_component.svg)

AirlineSim is one Python 3 program, `run.py`, using only the standard library. It starts a small web server (`web.py`) on `localhost:8000`; the player plays in a web browser. The program is a package of 28 modules (16,037 lines at build 50), grouped here into seven parts:

| Part | Modules | What it does |
|---|---|---|
| Front end | web.py (3,642 lines), claude_export.py; api.py, pages/ and views/ | web.py serves every page and form, takes the buttons' POSTs (`web.press`) and holds the pieces the pages share (layout, tables, menus); claude_export.py writes the game summary file for Ask Claude. There is also the UI interface: each page's facts as JSON (`/api/page/<page>`, from pages/), things by name, buttons by `POST /api/action` through the same `web.press` as a page's form (docs/UI_API.md). Since part 2 each page's HTML is in views/ (one file a page), drawn from the same facts the interface sends |
| Game API | `__init__.py`, actions.py | The public functions a page or a test calls; actions.py puts every change an airline asks for on the day's action queue and carries it out at the end of the day |
| Simulation engine | simulation.py, demand.py, pricing.py, tickets.py, tracking.py, weekly.py | The clock, aircraft movements, the market (demand, sharing travellers among offers, boarding), fares, connecting and through tickets, traced flights; since build 50 the weekly split by airline |
| Flow model | flow/ (network.py, solve.py, money.py, mode.py, trace.py) | Since build 73: the whole month's passenger flow solved at once from the game's state, for estimates beside the one-route ones (Network effect, Flow model against last month); standard library only. Since build 74 also Flow mode (mode.py: the aircraft fly day by day, each week's or month's passengers are settled by the flow model and booked to the departures) and traveller traces from the flow (trace.py) |
| Policy engine | policy.py (2,593 lines), policytext.py, policyrights.py, policyfleet.py, routeplan.py | Policy orders, presets, the policy as text, the decision log, the landing-rights and fleet orders, lines and repositioning |
| Airline operations | fleet.py, routes.py, rights.py, auctions.py, airlines.py, ai.py, taxes.py, regional.py, market.py | Aircraft orders, delivery, refits, sales, route assignment; since build 53 depreciation and income tax (taxes.py; since build 54 with the annual return); since build 54 the Regional game type (regional.py: territories, shared ports, the service score); routes and their prices; landing rights and the monthly draft; auctions and bankruptcy; airline names; the computers' draft turn and quick estimate; since build 57 market studies (market.py) |
| Federation | seams.py, postoffice.py, rates.py, valuation.py, cases.py | The airport seam and the bank seam, through which every question about airports and the bank passes, with their classic stand-ins (today's rules); the Post Office: a box per federate, topics, delivery in a repeatable order, the log, the monthly accounts, and the books. The mail is a part of its own (`S.mail`), saved as `<name>_mail.json` and never held by the C++ engine. Stage F1: interest rates from history (rates.py), what a deal is worth to an airline (valuation.py: route estimates, a forecast from the past, the Baa yield), and business cases (cases.py: the record of a deal and its numbered history, the negotiation, and the trade of landing rights carried out between days through the doors of rights.py, fleet.py and routes.py, the same way whichever engine plays the days) (HOW_IT_WORKS 21) |
| Reports and analysis | reports.py, analysis.py, debugcheck.py | Statements, outlook, demand reports; the analysis record behind the Compare page; the Debug switch's bookkeeping checks |
| State and data | state.py, util.py, data.py, saveload.py, positions.py, settings.py | The game state S and its ownership table; cash, ledger and messages; the static data (airports, aircraft types, CPI, config) and the shuffled world; save and load; since build 57 starting positions (positions.py) and the Settings page's changes to the configuration (settings.py) |

The arrows show who calls whom. Solid arrows are data flows to the browser and to files; dashed arrows are UML dependencies (calls). Five facts shape the design:

1. **One game state.** Everything that changes during a game lives in one object, `state.S`, in 16 parts: config, clock, players, rights, aircraft, routes, queue, auctions, economy, counters, messages, ledger, stats, history, orders and analysis. A save file is these parts written as JSON.
2. **Ownership of the state.** `state.WRITERS` names, for each part and field, the modules allowed to change it. For example only `util.adjust_cash` changes an airline's cash, and only `simulation.py` moves an aircraft. `tests/ownership.py` reads the source of every module and fails if a module writes a field it does not own. This is what keeps the modules separate.
3. **Every airline change goes through the action queue.** A button, a policy order and a computer all ask for the same actions (buy, sell, assign, set prices ...) through `actions.queue_action`. The queue is carried out in order at the end of the day, so a human and a computer are treated alike. Since build 57 two changes do not: a market study (market.py) is bought at once, since it changes only the airline's cash and its own list of studies, and the Game Admin's changes to the settings (settings.py) apply at once to the game's configuration.
4. **One lock.** The web server answers requests with a fixed set of 16 threads started with it (until build 50 each request had a thread of its own; build 51 changed this so that no thread starts or ends while the weekly split forks the airlines' processes), and every request holds one lock, `web.LOCK`, while it runs, which keeps the state consistent. Until build 48 a clock button ran inside its request, so while the clock ran a long stretch every other page waited until it ended. Since build 49 a run plays in a thread of its own and lets go of the lock between two days whenever a page is waiting, so pages can be read while it runs (see SV-10c in DODAF.md and section 1.4 of HOW_IT_WORKS.md). Since build 51b, with the weekly split, a page is also drawn while the main process only waits for the airlines' processes (`web.page_lock`, `weekly.WHILE_AIRLINES_PLAY`): one page at a time, without the lock, reading the state as it was when the week began; the run puts the week's results together once that page is done.
5. **One process per airline, a week at a time**. `weekly.py` shares each city pair's travellers among the airlines at the start of a week, forks one process per airline (`os.fork`), lets each play the week alone (`simulation.advance_airline_day`) and merges each airline's records back by owner. The main process keeps what belongs to everyone: the draft, auctions, bankruptcy, the month's turn. The result is the same whatever the number of processes; with the switch off the game plays one day at a time in one process, as before (HOW_IT_WORKS 1.5, DESIGN 9p).

## 2. Data model

![UML class diagram of the data model](images/arch_data_model.svg)

The class diagram shows the records inside `S` and how they refer to each other. The records are Python dictionaries (saved as JSON), not Python classes; the diagram gives them class names so that their structure can be read. Attributes are listed by their key in the record. The diagram shows no methods, because a dictionary has none: no getters or setters either. Code reads a field directly (`S.players[p]["Cash"]`), and only the module that `state.WRITERS` names for a field may change it, through that module's functions (`tests/ownership.py` checks this). The table after the list names, for each record, the functions that create it, change it and read it for others. Every function, with each argument's type and meaning and what it returns, is in the function reference, `FUNCTIONS.md`, generated from the code.

* **GameState S** (a singleton) holds up to four **Players**: one human or more, computers, or inactive seats.
* Each player has one **Policy**: its orders with their mode (off, propose, act) and settings, and the if-blocks that choose among them. Each decision a policy takes is a **DecisionLogEntry**.
* A player **queues actions** (QueuedAction, carried out at the end of the day), has **cash moves** in the ledger (LedgerEntry, one per category and day), is **told** things by **Messages**, **owns Aircraft**, has aircraft **on Order**, **flies Routes** and **holds Landing rights**.
* An **Order** becomes an **Aircraft** in its delivery month. Both are of one **AircraftType** (static data from `data/aircraft.json`: role short or long, range, speed, cabin units, price, years available).
* A **Route** stops at 2 to 8 **Airports** in order, Periodic (back and forth) or Finite (once through). An aircraft is assigned to at most one route.
* **Landing rights** give a slot at an airport. An airport has two usable slots. An **Auction** sells a slot that an airline gave up or lost at bankruptcy.
* **Airport** is static data (`data/airports.json`): place, region, opening year and the population and income series behind its demand. In a shuffled world (build 48), `DemandOf` names the airport whose series it was dealt.

The airport and aircraft-type records are the same in every game and are not saved with the game; everything else is.

| Record | Created by | Changed by | Read through |
|---|---|---|---|
| GameState `S` | `simulation.new_game`, `saveload.load_game` | `state.GameState.set_part` (whole parts, on a new game or load) | `state.GameState.get_part` |
| Player | `simulation.new_game` | `util.adjust_cash` (Cash), `airlines.set_player_type`, `airlines.set_player_name`, `fleet.set_default_split`, `routes.set_optimization_schedule`, `auctions.declare_bankrupt`; other fields as `state.WRITERS` lists | `util.player_name`, `util.active_player_q`, `util.home_base`, `simulation.net_worth` |
| Policy | `policy.parse_policy`, `policy.preset_policy`, `policy.blank_policy` | `policy.set_policy`, `policy.set_policy_text`, `policy.start_with_preset`, `policy.choose_branches` | `policy.policy_of`, `policy.policy_base`, `policy.mode`, `policy.settings` |
| DecisionLogEntry | `policy.log_decision`, `policy.note_intervention` | (not changed) | `policy.decision_log` |
| QueuedAction | `actions.queue_action` (called by `fleet.buy_aircraft`, `routes.create_route`, `rights.buy_landing_rights` and the other player actions) | `actions.requeue`; removed by `actions.process_queue`, `actions.take_queued`, `actions.cancel_queued_action` | `actions.queued_actions`, `actions.queued_for` |
| LedgerEntry | `util.adjust_cash` | (not changed) | `reports.ledger_report` |
| Message | `util.log_message`, `policy.tell` | (not changed) | `pages.messages.data_messages` |
| Aircraft | `fleet.create_aircraft` (from `fleet.deliver_orders`) | `fleet.do_assign_route`, `fleet.switch_route`, `fleet.do_refit`, `fleet.set_idle`, `simulation.depart_aircraft`, `simulation.aircraft_step`; removed by `fleet.do_sell_aircraft`, `fleet.drop_fleet_of` | `fleet.aircraft_of`, `fleet.aircraft_at`, `data.aircraft_sale_value` |
| Order | `fleet.do_buy_aircraft` | removed by `fleet.deliver_orders`, `fleet.do_cancel_order` | `fleet.orders_of`, `fleet.order_cancel_value` |
| AircraftType | `data.load_static_data`, `data.apply_catalogue` | (not changed) | `data.aircraft_type`, `data.aircraft_price`, `data.available_types` |
| Route | `routes.do_create_route` (queued by `routes.create_route`) | `routes.rename_route`, `routes.store_prices`, `routes.set_route_spacing`, `routes.set_route_timetable`, `routes.set_route_express`; removed by `routes.do_delete_route` | `routes.routes_of`, `routes.route_leg_pairs`, `pricing.project_route` |
| Landing rights | `rights.grant_rights` (from `rights.buy_landing_rights` and `auctions.resolve_auction`) | `rights.fit_slots`; removed by `rights.remove_rights` (a slot sold through `auctions.do_sell_slot`, or at bankruptcy) | `rights.rights_of`, `rights.rights_held_q`, `rights.effective_airports` |
| Auction | `auctions.open_auction` | `auctions.do_bid`, `auctions.do_pass`, `auctions.resolve_auction` | `auctions.open_auctions`, `auctions.eligible_bidders` |
| Airport | `data.load_static_data` | `data.apply_world` (a shuffled world deals out the population and income series) | `data.airport`, `data.city_population`, `data.city_income`, `data.airport_open_q` |

## 3. One simulated day

![UML sequence diagram of one simulated day](images/arch_day_sequence.svg)

`simulation.advance_one_day` moves the game one day forward. The Next day button calls it once; Next month, 1st/15th and the Run buttons call it in a loop through `advance_with_stops`, which stops early when something needs the player (a question from the policy, a warning the player chose to stop on, the end of the game). In order:

1. **On the first day of a month**, the monthly landing-rights draft: every airline, in an order drawn from the game's seed, gets one turn to buy rights at one airport. A policy's rights orders (Buy these first, Gateways, Buy also, Expand by range) take the turn for a player whose policy has them on. New aircraft types are announced.
2. **Each aircraft** takes its step: it lands, ends a refit, waits or departs. Aircraft on spaced routes go in time order so that their departures stay apart.
3. **The market settles the day's departures** (`settle_departures`): demand for each city pair is shared among the offers by price, frequency and time, in rounds, and travellers board. Revenue, handling and flying costs go to cash.
4. **The policies run** (`policy.daily_tick`, then `turn_tick` for orders that act every few days). Their changes go onto the action queue like a player's.
5. **The action queue is carried out** (`actions.process_queue`): purchases, sales, assignments and price changes, in the order they were asked for.
6. **Auctions close, and bankruptcies are checked.**
7. **The clock moves on a day.** If a new month begins: history and the analysis record, the business cycle, new month's rights, deliveries of aircraft ordered, the month's fixed costs, scheduled re-pricing.
8. **With the Debug switch on,** the bookkeeping checks run.

With the weekly split on (build 50, the default) the diagram shows one airline's day: steps 2 to 5 run in each airline's own process for every day of the week (`simulation.advance_airline_day`, with that airline's aircraft, departures, orders and queue only), and step 1, step 6, step 7 and step 8 run once in the main process at the start and the end of the week (`simulation.start_period`, `finish_period`).

The day's random numbers all come from the game's seed, so the same game with the same seed and the same actions always ends with the same cash to the cent. The test games rely on this (the baselines in `tests/run_tests.py`).

## 4. An aircraft's states

![UML state machine of an aircraft](images/arch_aircraft_states.svg)

An aircraft is first **on order**: ordered on the Fleet page or by a Spend order, it can be cancelled with a refund. In its delivery month it arrives at the home base, **owned** and **idle**.

* Assigned to a route at one of the route's airports, it is on the **ground** there, ready to fly. Assigned to a route elsewhere with nothing to fly it there, it is **blocked** until it is assigned to a route at one of whose airports it stands.
* On the ground it **departs** when it is ready, outside the curfew, with block hours left for the day and, on a spaced route, at its turn; it is **flying** until its arrival time, and then on the ground again at the next stop.
* Taken off its route, its route deleted, a finite route ended or a stop reached, it is **idle** again.
* A **refit** (a new cabin split) takes it out of service for a month and costs money; afterwards it goes back to its route if it has one (the diamond is a UML choice), otherwise it is idle.
* It leaves the game when it is **sold** at its sale value or **seized** at bankruptcy.

The statuses in the game are Idle, Ground, Flying, Blocked and Refit (the `Status` field of an aircraft record).

## 5. Where to read more

* `FUNCTIONS.md`: every public function and method, with its arguments (type, meaning, values allowed, default) and what it returns.
* `DESIGN.md`: how each rule was built, with its formulas and decisions, build by build.
* `HOW_IT_WORKS.md` and `BUSINESS_RULES.md`: the rules as a player sees them.
* `POLICY_DESIGN.md`: the policy engine's design.
* `DODAF.md`: the operational and systems views of the same game.
