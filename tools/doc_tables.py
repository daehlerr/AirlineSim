#!/usr/bin/env python3
"""doc_tables.py -- keeps the policy tables and the indexes of the documents honest by the code (to-do 78.4 and 78.7).

    python3 tools/doc_tables.py            # check only: exit 1 on a problem
    python3 tools/doc_tables.py --write    # also rewrite the generated parts of the documents

Generated parts: in docs/HOW_IT_WORKS.md each order's settings table in section 11 (every value of every setting, from
policy.ORDERS and policy.VALUES, build 50a), section 12 (every policy order and setting from A to Z) and the Index; in docs/FIRST_YEARS_GUIDE.md the Index. Checks: every policy line shown in the two documents (in code blocks,
and in tables headed "Line as typed" or "Condition as typed") is accepted by the game's own policy reader with no
problem, and every index entry names a section that exists.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import airlinesim as G  # noqa: E402
from airlinesim import policy as POL  # noqa: E402

HIW = os.path.join(HERE, "docs", "HOW_IT_WORKS.md")
GUIDE = os.path.join(HERE, "docs", "FIRST_YEARS_GUIDE.md")
CONTEXT = "WestCoast = (LAX, SFO)\n"   # groups the example lines may use

# index entries: (term, the start of the heading text in HOW_IT_WORKS after its number)
TERMS = [
    # the federation, stage F0
    ("Federation (federates, seams, the Post Office)", "The federation: two seams and the Post Office"),
    ("Airport seam and bank seam (classic stand-ins)", "The two seams"),
    ("Seams (airport seam, bank seam)", "The two seams"),
    ("Post Office (boxes, topics, the next-day rule, the log)", "The Post Office"),
    ("Books, the federation's (each month's change in every account)", "The books"),
    ("Mail page (the Post Office: boxes, messages, the books)", "The Mail page"),
    ("Interest rates from history (Treasury bill, prime, Aaa, Baa, municipal)", "Interest rates from history"),
    ("Business case (the record of a deal; its history of steps)", "Business cases: a trade of landing rights"),
    ("Landing rights, bought from another airline (a trade)", "Business cases: a trade of landing rights"),
    ("Reserve, room, and gap (how a deal is valued and bargained)", "What a deal is worth, and how a computer-run airline bargains"),
    ("Deals page (offers, counter-offers, valuations)", "The Deals page"),
    ("Swap of landing rights (an airport for an airport, with cash either way)", "Business cases: a trade of landing rights"),
    ("Sale by bids (landing rights offered to every airline; sealed bids)", "Business cases: a trade of landing rights"),
    ("Helper program for the deals (analysis beside the clock, five days)", "Business cases: a trade of landing rights"),
    ("One deal started per year (Federation.DealsPerYear)", "Business cases: a trade of landing rights"),
    ("Significant advantage (Federation.Advantage: deals only when worth a quarter more)", "What a deal is worth, and how a computer-run airline bargains"),
    ("Investment Banker's report on an airport (likely gain, and what each holder would ask)", "The Investment Banker's report on an airport"),
    ("Record of estimates (what an airline's routes earned against its estimates)", "What a deal is worth, and how a computer-run airline bargains"),
    # build 80
    ("Airline pay in history (LaborCosts)", "Costs that follow history"),
    ("Updating airline pay (Settings page)", "Costs that follow history"),
    # build 79
    ("Fuel prices in history (FuelPrices)", "Costs that follow history"),
    ("Updating fuel prices (Settings page)", "Costs that follow history"),
    ("Fuel burn per hour (FuelGPH)", "Costs that follow history"),
    # build 78
    ("Realistic cost of Other Airlines (CostRule)", "Other Airlines"),
    ("Giving way (Other Airlines, GiveWay)", "Other Airlines"),
    # build 77
    ("Own mathematics (same result on every computer)", "The game's own mathematics"),
    ("Fast library for Flow mode (optional, C++)", "The fast library for Flow mode"),
    ("C++ engine (the days played by a library; Settings, Engine)", "The C++ engine"),
    ("Engine check (tools/engine_check.py)", "The C++ engine"),
    ("Empty seats in route estimates (EmptySeatsMemory)", "The C++ engine"),
    ("Kept answers of route estimates (C++ engine)", "The C++ engine"),
    ("Day by day in one process (new games)", "The C++ engine"),
    ("Same game to the cent (CPython, PyPy, every run)", "The game's own mathematics"),
    # build 76
    ("Border factors (demand between regions)", "What the game does with the data"),
    ("City people and income from history", "The data, part by part"),
    ("Market rule (Other Airlines after 1978)", "Other Airlines"),
    ("Other Airlines year by year (estimates)", "Other Airlines"),
    ("Real-world data and its sources", "Real-world data"),
    ("Updating the data (for keepers of the game)", "How to bring the data up to date"),
    # build 75a
    ("End its turn (the host, for an airline that is away)", "Network play"),
    ("Airports page sort by market", "Landing rights on the Airports page"),
    ("On order list: route on delivery set when chosen", "Idle aircraft, routes on delivery"),
    ("Route idle: only reachable pairs; order form keeps route", "Idle aircraft, routes on delivery"),
    ("No orders that arrive after the game ends", "The end of the game"),
    ("Choose near the end of a game", "The end of the game"),
    ("Reshuffle", "A new game: seed, world and home base"),
    ("Game Admin in Classic; Actions taken (Log page)", "Game Admin and acting as another airline"),
    ("Route names by stops; no duplicate new routes", "Routes: names, waiting routes and repeats"),
    ("Aircraft to add (Route outlook)", "Route outlook"),
    ("Long lists show their scroll bar", "Pages that keep their place"),
    ("City names on the route card", "Routes: names, waiting routes and repeats"),
    ("Coverage waiting message", "Expand by range"),
    ("Spend saves only for what it can reach", "Mix (Mix)"),
    ("Spend: no other kind when the kind due is out of reach", "Mix (Mix)"),
    ("Shuffled world said beside Start new game", "A new game: seed, world and home base"),
    # build 75k (to-do 411)
    ("Best new routes for one type (Type box)", "Where to see this in the reports"),
    ("Route outlook: green row for one more aircraft (▲), yellow ▼", "Route outlook"),
    # build 75j (to-do 410)
    ("Serve stops losing routes while the airline loses (stop_while_losing)", "Serve these cities (Serve)"),
    # build 75
    ("Network play (join codes, seats, run.py --network)", "Network play"),
    # build 74zb
    ("Notes said once (see note N)", "Pages that keep their place"),
    # build 74za
    ("Best share and a route no type can fly", "Route outlook"),
    # build 74z
    ("Preview of the next game's world (See it on the Map)", "A new game: seed, world and home base"),
    ("Route study: routes possible later (rights still waiting)", "Route advice"),
    # build 74y
    ("Market: people times income to the power 1.5", "A new game: seed, world and home base"),
    ("Pages keep their place after a button", "Pages that keep their place"),
    # build 74x
    ("Take turns: End my turn", "Two or more people on one screen"),
    ("Acting as another person's airline", "Two or more people on one screen"),
    # build 74v
    ("Several human players: own searches, same-day factory ties", "Two or more people on one screen"),
    # build 74u
    ("A computer's first airport: only for late starters", "Expand by range"),
    # build 74t
    ("This game (set up now, not started)", "Not started and started"),
    ("Inactive airlines: warning before Start", "Players table"),
    ("Rival on an order's route on delivery", "Idle aircraft, routes on delivery"),
    ("Last months: route study types and the idle-cash note", "The end of the game"),
    # build 74s
    ("Idle cash: line on every page with the route study", "Route advice"),
    ("Selling an aircraft in the air: when the sale is made", "Cash, net worth and the monthly statement"),
    ("Re-pricing when a rival begins flying a pair", "Re-pricing (not an order)"),
    # build 74r
    ("Second choice in the landing-rights draft", "Landing rights on the Airports page"),
    ("One slot left, and your turn in the draft", "Landing rights on the Airports page"),
    ("Idle cash in the cash box", "Cash, net worth and the monthly statement"),
    ("Rights not bought: the alert clears at the next draft", "Landing rights on the Airports page"),
    ("Route outlook: counts on a route that flies", "Route outlook"),
    # build 74q
    ("Wait for landing rights, on the Airports page", "Landing rights on the Airports page"),
    ("Market of each airport for sale", "Landing rights on the Airports page"),
    ("Seeds before day one (Start again keeps the world)", "Not started and started"),
    ("New aircraft type message: price, delivery, factory output", "New aircraft types and aircraft without a route"),
    # build 74p
    ("Arrival date and rival aircraft in Try a route", "Idle aircraft, routes on delivery"),
    ("Cash at start of month (before its ownership charge)", "Cash, net worth and the monthly statement"),
    ("Months (how often fares are optimized): 1 or 3", "Players table"),
    # build 74o
    ("Start a new game keeps unused choices when a switch is ticked", "Pages that keep their place"),
    ("Home base list: the next game's markets", "A new game: seed, world and home base"),
    ("Stops during the weekly split", "The weekly split by airline"),
    ("Net worth, part by part (All airlines)", "Cash, net worth and the monthly statement"),
    ("Landing rights usable only after the game ends", "The end of the game"),
    # build 74n
    ("Airports with no slot left (not for sale)", "Landing rights on the Airports page"),
    ("Ownership charge for next month on the statement", "Cash, net worth and the monthly statement"),
    # build 74l
    ("Computers vary a little (ComputerVariety)", "Computer airlines"),
    # build 74k
    ("Route advice (Game page switch)", "Route advice"),
    ("Route study (Best new routes, bought)", "Route advice"),
    ("Rule of thumb (the computers' guess of a market)", "Route advice"),
    ("Shortlist (pairs tried with Route advice off)", "Route advice"),
    ("Idle aircraft advised only where it can get to", "Idle aircraft, routes on delivery"),
    # build 74h
    ("Assign all idle aircraft (never to a losing route)", "Idle aircraft, routes on delivery"),
    ("Home base list: market beside each airport", "A new game: seed, world and home base"),
    ("Route on delivery (order an aircraft for a route)", "Idle aircraft, routes on delivery"),
    ("Try a route: an airport that cannot be had", "Idle aircraft, routes on delivery"),
    ("Try a route: what your own routes would lose", "Idle aircraft, routes on delivery"),
    # build 74
    ("Flow mode (passengers settled by the flow model)", "Flow mode"),
    ("Period (Flow mode: week or month)", "Flow mode"),
    ("Policies daily, weekly or monthly (Flow mode)", "Flow mode"),
    ("Traveller paths on the Map (Flow mode)", "Flow mode"),
    ("Estimates try several fares", "Route outlook"),
    ("Best share of the fleet in groups", "Route outlook"),
    ("Pages reopen where you left them", "Pages that keep their place"),
    ("Buttons stay on their page", "Pages that keep their place"),
    ("Replace and route in one order", "Idle aircraft, routes on delivery"),
    ("Play days, weeks, months or years", "Playing days, weeks, months or years"),
    ("Flow mode by the month: fares paid as flown", "Flow mode"),
    ("Flows on the Map (two-way arrows by travellers)", "Map"),
    ("Month in Flow mode (a little faster, coarser)", "Flow mode"),
    ("Flows on the Map: filters (busiest arrows, one airport)", "Map"),
    ("Decisions in Flow mode: as the period suggests", "Flow mode"),
    ("Map size on the screen (Smaller, Larger, Fit window)", "Map"),
    ("Dashboard (panels that follow the clock)", "Dashboard"),
    ("Decisions in Flow mode: one process by the week too", "Flow mode"),
    ("Improve routes every 3 months once the fleet is full", "Improve routes"),
    ("Swappable methods (compare techniques by one name)", "Swappable methods"),
    ("Expand by range: rank=hub (connectivity matrix)", "Expand by range"),
    ("Same-day rebooking in Flow mode", "Flow mode"),
    ("Map circles on 1946's scale; Map.CircleSize", "Map"),
    ("Route outlook: types no longer on sale", "Route outlook"),
    ("Route study: every type, a warning for a type you cannot order", "Route advice"),
    ("Classic's start date", "Starting positions"),
    ("Traveller traces (Flow mode report)", "Flow mode"),
    ("Second choices (flow model)", "The flow model (estimates)"),
    # build 73
    ("Flow model (estimates of the whole month)", "The flow model (estimates)"),
    ("Network effect (flow model)", "The flow model (estimates)"),
    ("Flow model against last month (report)", "The flow model (estimates)"),
    # build 72
    ("Way to play (Classic, Enhanced Game, Analytical Tool)", "Three ways to play"),
    ("Classic (way to play)", "Three ways to play"),
    ("Enhanced Game (way to play)", "Three ways to play"),
    ("Analytical Tool (way to play)", "Three ways to play"),
    ("Hidden by the way to play (notes, refusals)", "Three ways to play"),
    ("Play this seed again", "A new game: seed, world and home base"),
    ("Test seed (TestSeed, run.py --seed)", "A new game: seed, world and home base"),
    ("Fleet limit per territory (Analytical Tool)", "The Regional game"),
    ("run.py --play", "Three ways to play"),
    # build 71b
    ("Cabin layout studies twice a year (switch, cost, warning)", "Market studies"),
    # build 70
    ("Column widths (drag a heading's edge)", "Long tables"),
    ("Scroll boxes (long tables)", "Long tables"),
    ("Short routes on the map", "Where to see this in the reports"),
    ("Saving a market study as a file (.csv, .html)", "Market studies"),
    ("Stop the clock first? (a button pressed during a long run)", "Reading the pages while the clock runs"),
    # build 67
    ("Find box (key /)", "Find and the Site map"),
    ("Site map", "Find and the Site map"),
    ("Built-in policies in Find", "Find and the Site map"),
    ("Synonyms (Find box)", "Find and the Site map"),
    ("Not started, started", "Not started and started; the start save"),
    ("Start save (Auto_Start_)", "Not started and started; the start save"),
    ("Set up again (a game not started)", "Not started and started; the start save"),
    # build 62
    ("Cash available (banner)", "Cash below zero"),
    ("Coverage (built-in policy)", "The Coverage policy and people served"),
    ("Coverage (Expand by range, rank=coverage)", "Expand by range (ExpandByRange)"),
    ("People served", "The Coverage policy and people served"),
    ("Profit guard (ProfitGuard)", "Profit guard (ProfitGuard)"),
    ("Milk runs (Serve, extend=on)", "Serve these cities (Serve)"),
    ("Serve every airport (cities=all)", "Serve these cities (Serve)"),
    ("End of this game (change the last year)", "The end of the game"),
    ("Your routes (one row per route)", "Routes: names, waiting routes and repeats"),
    ("Type for routes with no aircraft (Route outlook; was Projected with)", "Route outlook"),
    ("B737-300, -400, -500, -700, -800, MAX 8", "A new game: the aircraft types offered"),
    ("Aircraft types added to a game in progress", "A new game: the aircraft types offered"),
    ("Month factors (log, tools/month_factors.py)", "Reading the pages while the clock runs"),
    # build 60
    ("Other Airlines (every airline not in the game)", "Other Airlines"),
    ("Give way, seat for seat (Other Airlines)", "Other Airlines"),
    ("Strength (Other Airlines)", "Other Airlines"),
    ("Rescue (cash below zero)", "Rescue when cash is below zero"),
    ("Marking rows (long tables)", "Long tables"),
    ("Why a losing route is kept (Reports, Routes)", "Trim losers (TrimLosers)"),
    ("Idle aircraft with no route (stop box)", "The clock"),
    # build 59
    ("Waiting travellers (wait for the next flight)", "The day's travellers"),
    ("Departures per week (timetable cap)", "Departures per week"),
    ("Timetable cap (auto, a number, all)", "Departures per week"),
    ("Global or Regional (Players table)", "Players table"),
    ("Strict cabotage", "The Regional game"),
    ("Cabotage, strict", "The Regional game"),
    ("Explanation buttons (Policy page)", "The Policy page, part by part"),
    ("Explanation boxes (Try a route, Route outlook)", "Where to see this in the reports"),
    ("Connecting tickets table (Routes page)", "Where to see this in the reports"),
    ("Charts of routes by length (Compare page)", "The analysis record"),
    ("Pause (Serve), settle_months, types", "Serve these cities"),
    ("Double parentheses (Gateways chains)", "Gateways"),
    ("Spaces around = (policy text)", "Modes and policy lines"),
    ("Dashes typed between airports", "Modes and policy lines"),
    ("Cash at start, at least the cheapest type", "Starting positions"),
    ("Every route loses (Expand by range message)", "Expand by range"),
    ("Computers start on Autopilot", "Computer airlines"),
    # build 58
    ("Serve these cities (Serve)", "Serve these cities"),
    ("Cities an airline must serve", "Serve these cities"),
    ("Stranded airline", "A stranded airline"),
    ("Fleet check (an airline over the fleet limit)", "The fleet check"),
    ("FleetCheck zip (diagnosis to send to Claude)", "The fleet check"),
    ("Aircraft at start (new game)", "Starting positions"),
    ("fleet_size (starting position)", "Starting positions"),
    ("Last year of sale (aircraft types)", "A new game: the aircraft types offered"),
    ("No longer built (aircraft types)", "A new game: the aircraft types offered"),
    ("Routes made by hand (left alone by the policy)", "Trim losers"),
    ("Empty routes, deleting", "Trim losers"),
    # build 57
    ("Starting positions", "Starting positions"),
    ("Start date (a game that starts later)", "Starting positions"),
    ("Era aircraft and cash (later starts)", "Starting positions"),
    ("Save as a starting position", "Starting positions"),
    ("Settings page", "Settings and the Utilities menu"),
    ("Utilities menu", "Settings and the Utilities menu"),
    ("Reset to defaults (Settings page)", "Settings and the Utilities menu"),
    ("Market study", "Market studies"),
    ("Several territories (Regional game)", "The Regional game"),
    ("Stepping stones (shared ports)", "The Regional game"),
    ("Airports page: sorting and Miles from", "Where to see this in the reports"),
    ("Try a route (Routes page)", "Where to see this in the reports"),
    # build 56
    ("Auto saves (every month, Auto_)", "Saving, loading and going on later"),
    ("By hand (decision log)", "Game Admin"),
    ("Connecting passengers in route estimates", "Route outlook"),
    ("Feeder routes, value of", "Route outlook"),
    ("HoldTax (tax hold-back)", "Reserve"),
    ("Memory (weekly split)", "The weekly split by airline"),
    ("Regional and territory (policy conditions)", "If, then, else"),
    ("Routes considered (Reports)", "Where to see this in the reports"),
    ("Best new routes between your airports", "Where to see this in the reports"),
    ("Within the Reserve, no airport", "Expand by range"),
    # build 55
    ("Accounting, how faithful", "How faithful the accounting is"),
    ("Acting as a computer airline (interventions)", "Game Admin"),
    ("Intervention (decision log)", "Game Admin"),
    ("Aircraft types offered (new game)", "A new game: the aircraft types offered"),
    ("Constellation, Stratocruiser, DC-7, 727, 737-100/-200", "A new game: the aircraft types offered"),
    ("Bounced tax payment (2% penalty)", "The tax building up"),
    ("Tax building up this month (kept back)", "The tax building up"),
    ("Cash below zero for part of a day", "Cash below zero"),
    # build 54
    ("Annual tax return", "Depreciation and income tax"),
    ("Loss carryback and carryforward", "Depreciation and income tax"),
    ("Try a route (Reports, Routes considered)", "Where to see this in the reports"),
    ("Far (Expand by range, far=)", "Expand by range"),
    ("Bridge (Expand by range, bridge=on)", "Expand by range"),
    ("Max age = life (Replace)", "Replace with a newer type"),
    ("Comments kept in the policy text", "Writing policy text"),
    ("Wrap long lines (Policy page)", "Writing policy text"),
    ("Comment out / Uncomment (Policy page)", "Writing policy text"),
    ("Regional game", "The Regional game"),
    ("Territory (Regional game)", "The Regional game"),
    ("Shared ports (Regional game)", "The Regional game"),
    ("Interline tickets", "The Regional game"),
    ("Service score", "The Regional game"),
    ("Seat blocks (interline tickets with the weekly split)", "The Regional game"),
    ("Game type (Classic or Regional)", "The Regional game"),
    # build 52
    ("Aircraft filter (Map page)", "Where to see this in the reports"),
    ("Depreciation", "Depreciation and income tax"),
    ("Income tax", "Depreciation and income tax"),
    ("Taxes and depreciation (Game page)", "Depreciation and income tax"),
    ("Useful life of an aircraft", "Depreciation and income tax"),
    ("Losses carried forward", "Depreciation and income tax"),
    ("Book value of an aircraft", "Depreciation and income tax"),
    ("Airports in use (Airlines page)", "Where to see this in the reports"),
    ("Policy changes while the clock runs", "Reading the pages while the clock runs"),
    ("Zoom and pan (Map page)", "Where to see this in the reports"),
    ("To replace (Fleet page)", "Where to see this in the reports"),
    ("Retiring at the end of its life (Replace, max_age)", "Replace with a newer type"),
    ("Trade-ins at the fleet limit (Choose, at_limit)", "Choose"),
    ("Anywhere (Expand by range, reach=any)", "Expand by range"),
    ("Unsaved policy changes panel (Policy page)", "The Policy page, part by part"),
    # build 51a
    ("Policy page, part by part", "The Policy page, part by part"),
    ("Save policy (to a file)", "Built-in policies and policy text"),
    ("Load policy", "Built-in policies and policy text"),
    ("Use this policy for now (Policy page)", "The Policy page, part by part"),
    ("Presets (now built-in policies)", "Built-in policies and policy text"),
    ("Cabin layouts on the pair named (market study)", "Market studies"),
    ("Ticks put back by the browser (Game page)", "Players table"),
    ("Strict cabotage changes in the log", "Players table"),
    ("Boxes of the Policy page (Orders table)", "The Policy page, part by part"),
    ("Choose (Choose)", "Choose"),
    # build 47
    ("Analysis record (on/off switch)", "The analysis record"),
    ("Auctions (Auctions)", "Auctions"),
    ("Compare page", "The analysis record"),
    ("Simple (built-in policy)", "Computer airlines"),
    ("Delivery wait (Choose)", "Choose"),
    ("Feeder credit (seats otherwise unsold)", "Trim losers"),
    ("Go to (long tables)", "Long tables"),
    ("Page keys B and N", "Long tables"),
    # build 48
    ("Keys for pages and buttons", "Keys"),
    ("Seed (new game)", "A new game: seed, world and home base"),
    ("Shuffled world", "A new game: seed, world and home base"),
    ("Show size (Map page)", "Map"),
    # build 49
    ("Clock running in the background", "Reading the pages while the clock runs"),
    ("Held buttons (while the clock runs)", "Reading the pages while the clock runs"),
    ("Reading pages while the clock runs", "Reading the pages while the clock runs"),
    ("Stop button (key Q)", "Reading the pages while the clock runs"),
    # build 50
    ("Weekly split by airline", "The weekly split by airline"),
    ("Processor cores (weekly split)", "The weekly split by airline"),
    ("Week (weekly split)", "The weekly split by airline"),
    ("Rank (Expand by range)", "Expand by range"),
    ("Regions (Expand by range)", "Expand by range"),
    ("PreferUsable (Expand by range)", "Expand by range"),
    ("How to fix a refusal", "The policy boxes"),
    ("Every order listed (a valid policy)", "A policy that accounts"),
    ("Fix offered (# added)", "A policy that accounts"),
    ("Min profit, any (Choose)", "Choose"),
    ("Mix (Mix)", "Mix"),
    ("Old policies converted (Cash floor, Fleet mix, Buy mix, Order aircraft)", "A policy that accounts"),
    ("Payback months (Choose)", "Choose"),
    ("Reach of a new aircraft from the home base", "Choose"),
    ("Reserve (Reserve)", "Reserve"),
    ("Spend (Spend)", "Spend"),
    ("Trade-ins at the fleet limit (Mix)", "Mix"),
    ("Trim losers (TrimLosers)", "Trim losers"),
    ("Wait: saving up for the kind due (Mix)", "Mix"),
    ("Act, Suggest, Off (modes)", "Modes and policy lines"),
    ("Actions on aircraft (assign, refit, sell)", "Actions on aircraft"),
    ("Aircraft types, new", "New aircraft types"),
    ("Airport names in policy lists", "Writing policy text"),
    ("Airports for sale after the month's purchase", "Landing rights: the monthly draft"),
    ("Alert (Buy these first)", "Buy these first"),
    ("Ask Claude about this game", "Ask Claude"),
    ("Ask me first (built-in policy)", "Built-in policies and policy text"),
    ("AskWhenDone (Buy these first)", "Buy these first"),
    ("Autopilot (built-in policy)", "Built-in policies and policy text"),
    ("Bankruptcy", "Cash below zero"),
    ("Beep on errors", "Errors: the red box"),
    ("Block time", "Block time"),
    ("Buy also (BuyAlso)", "Buy also"),
    ("Buy these first (BuyFirst)", "Buy these first"),
    ("Buy-all entry ((...))", "Buy these first"),
    ("Cargo", "Cargo"),
    ("Cash below zero", "Cash below zero"),
    ("Changing an aircraft's route", "Changing an aircraft's route"),
    ("Route idle (built-in policy)", "Built-in policies and policy text"),
    ("Clock stops", "The clock"),
    ("Computer airlines", "Computer airlines"),
    ("Conditions (if blocks)", "If, then, else"),
    ("Connecting tickets (change planes)", "Connecting"),
    ("Crew limit, 10 block hours per day", "When an aircraft leaves"),
    ("Curfew", "When an aircraft leaves"),
    ("Decision log", "The decision log"),
    ("Demand by trip (who was turned away)", "Demand by trip"),
    ("Departure fee, handling, flying cost", "Money on each flight"),
    ("Draft, landing rights", "Landing rights: the monthly draft"),
    ("Errors (red box)", "Errors: the red box"),
    ("Even spacing", "Even spacing"),
    ("Expand by range (ExpandByRange)", "Expand by range"),
    ("Express routes", "Express routes"),
    ("Ferry (repositioning flights)", "Repositioning flights"),
    ("Find an airport (Policy page)", "Writing policy text"),
    ("Finite (once) route", "Routes"),
    ("First come, first served (until 1978)", "Who gets the seats"),
    ("Fleet limit (100 aircraft, orders count)", "Spend"),
    ("Flight traces", "Flight traces"),
    ("Game Admin", "Game Admin"),
    ("Gateways", "Gateways"),
    ("Groups of airports, named", "Built-in policies and policy text"),
    ("Groups of travellers", "Groups, not individuals"),
    ("If, then, else", "If, then, else"),
    ("Improve routes (ImproveRoutes)", "Improve routes"),
    ("Landing rights", "Landing rights: the monthly draft"),
    ("Lines (routes of 3 or more stops built by the policy)", "Route every idle aircraft"),
    ("Load factor, where to see it", "Where to see this in the reports"),
    ("Loading with today's settings", "Saving, loading and going on later"),
    ("Local tickets", "Local"),
    ("Net worth", "Net worth"),
    ("Ownership cost", "Money on each flight"),
    ("Periodic (repeating) route", "Routes"),
    ("Players table", "Players table"),
    ("Policy, playing by", "Playing by policy"),
    ("Policy reference, A to Z", "Policy reference, A to Z"),
    ("Policy text", "Modes and policy lines"),
    ("Built-in policies", "Built-in policies and policy text"),
    ("Rebalance aircraft (Rebalance)", "Rebalance aircraft"),
    ("Refunds", "Changing an aircraft's route"),
    ("Replace with a newer type (Replace)", "Replace with a newer type"),
    ("Range warning (landing-rights lists)", "Writing policy text"),
    ("Re-price when aircraft change (Months, Players table)", "Re-pricing (not an order)"),
    ("Reports", "Where to see this in the reports"),
    ("Repositioning flights", "Repositioning flights"),
    ("Role: short haul, long haul", "Mix"),
    ("Rounds within a day", "Rounds within a day"),
    ("Route every idle aircraft (RouteIdle)", "Route every idle aircraft"),
    ("Route outlook", "Route outlook"),
    ("Routes", "Routes"),
    ("Seat values (from 1978)", "Who gets the seats"),
    ("Seats and cargo units", "Seats and cargo space"),
    ("Space aircraft evenly (Spacing)", "Space aircraft evenly"),
    ("Through tickets (stay on board)", "Through"),
    ("Tracking", "Tracking"),
    ("Travellers (sample)", "Travellers"),
    ("Turnaround (3 hours)", "When an aircraft leaves"),
    ("Turned off (warning)", "Writing policy text"),
    ("Unsaved policy text", "Writing policy text"),
    ("Whole cents", "Whole cents"),
    ("Wrapped lines (policy text)", "Writing policy text"),
]

# build 46: the statements do_not_buy_short_haul / do_not_buy_long_haul are read only in old policies (11.26)
STATEMENT_TEXT = {}
CONDITIONS = [
    ("profit_12_months", "the last three months' profit times four (fewer months at the start of the game)"),
    ("profit_last_month", "last month's profit"),
    ("cash", "cash now"),
    ("net_worth", "net worth now (11.21)"),
    ("fleet_size", "aircraft owned"),
    ("fleet_with_orders", "aircraft owned plus aircraft on order"),
    ("short_haul_share", "short-haul aircraft as a percent of the fleet, orders counted"),
    ("long_haul_share", "long-haul aircraft as a percent of the fleet, orders counted"),
    ("year", "the year, as 1948"),
    ("date", "today, compared with a month (1948-01) or a day (1948-01-15)"),
    ("regional", "1 in a Regional game (13), 0 in a Classic one"),
    ("territory", "the airline's territory in a Regional game, compared with = or != and a name in quotes, such as "
                  "\"Latin America\"; empty in a game without territories. An airline may have several "
                  "territories: = holds when the name is one of them, != when it is none of them"),
]


def slug(head):
    """the link id pandoc and the docs give a heading (GitHub style)"""
    return re.sub(r"[^\w\- ]", "", head.strip().lower()).replace(" ", "-")


def headings(text):
    """{number: heading text} for headings "## 4. Who flies..." and "### 4.5 Express routes" """
    out = {}
    for m in re.finditer(r"(?m)^#{2,3} ((\d+)(?:\.(\d+))?\.? (.+))$", text):
        num = m.group(2) + ("." + m.group(3) if m.group(3) else "")
        out[num] = (m.group(4).strip(), m.group(1).strip())
    return out


def section_of(heads, key, probs):
    hits = [n for n, (h, _) in heads.items() if h.startswith(key)]
    if not hits:
        probs.append("index: no section of HOW_IT_WORKS starts with \"%s\"" % key)
        return None
    # the most specific: a subsection before its section
    return sorted(hits, key=lambda n: (-n.count("."), [int(x) for x in n.split(".")]))[0]


def order_section(heads, o):
    for n, (h, _) in heads.items():
        if n.count(".") == 1 and n.startswith("11.") and (h.startswith(o["Title"]) or h == o["Key"]):
            return n
    return None


def reference(heads):
    """section 12 of HOW_IT_WORKS: every order and setting, A to Z, and the other lines policy text may hold"""
    L = ["## 12. Policy reference, A to Z", "",
         "This section is made from the game's own list of orders (airlinesim/policy.py) by tools/doc_tables.py, which also "
         "checks that every example line in this document and in the guide is accepted by the Policy page. Every order takes the "
         "mode off, suggest or act (11.1); a setting left out keeps its default. Each order's subsection of section 11 has a "
         "*Settings* table that gives every value each setting takes.", "",
         "### 12.1 Orders and settings", "",
         "| Order as typed | On the Policy page | Setting as typed | Default | Meaning |", "| --- | --- | --- | --- | --- |"]
    for o in sorted(POL.ORDERS, key=lambda o: o["Key"].lower()):
        n = order_section(heads, o)
        first = "`%s`%s" % (o["Key"], " (%s)" % n if n else "")
        rows = o["Settings"] or [("", None, "no settings")]
        for i, (k, d, h) in enumerate(rows):
            dflt = "–" if d is None else ("(empty)" if d == "" else POL._setting_text(d))
            name = "`%s`" % POL._snake(k) if k else "–"
            L.append("| %s | %s | %s | %s | %s |" % (first if i == 0 else "", o["Title"] if i == 0 else "", name, dflt,
                                                       h.replace("|", "/")))
    olds = ["%s's `%s` is still read as `%s`" % (k, POL._snake(a), POL._snake(b)) for k, m in POL.RENAMED.items() for a, b in m.items()
            if k in POL.ORDER_BY_KEY]
    olds += ["%s's `%s` is read and ignored" % (k, POL._snake(a)) for k, v in POL.OBSOLETE.items() for a in v if k in POL.ORDER_BY_KEY]
    L += ["", "Several BuyAlso lines make several lists. Older names: " + "; ".join(olds) + ". The buying orders of older policy files "
          "(CashFloor, FleetMix, BuyMix, OrderAircraft and the statements do_not_buy_short_haul and do_not_buy_long_haul) are "
          "converted to today's orders when a policy is loaded (11.26).", "",
          "### 12.2 Other lines", "", "| Line as typed | What it is |", "| --- | --- |",
          "| `name = My plan` | the policy's name |",
          "| `WestCoast = (LAX, SFO)` | a named group of airports (11.17); it may hold other groups, not itself |",
          "| `# a note` | a note: everything after # is ignored |"]
    for s, txt in STATEMENT_TEXT.items():
        L.append("| `%s` | a statement: %s |" % (s, txt))
    L += ["| `if (condition) then` | starts a block (11.18); blocks nest as deep as you like |",
          "| `else if (condition) then` | the next branch, tried when the ones before it did not hold |",
          "| `else` | the branch taken when none before it held |",
          "| `end if` | closes the block (also `end` or `endif`) |", "",
          "### 12.3 Condition values", "",
          "A condition compares these with numbers, using >=, <=, >, <, = and != (or <>), joined by and, or, not and parentheses. "
          "Numbers may have $ and commas.", "", "| Value | Meaning |", "| --- | --- |"]
    for k, txt in CONDITIONS:
        L.append("| `%s` | %s |" % (k, txt))
    return "\n".join(L) + "\n"


SETTINGS_HEAD = "| Setting as typed | Values | Default | What it does |"
SETTINGS_LEAD = "**Settings.** Every setting of the order, every value it takes and its default:"


def settings_table(o, probs):
    """build 50a (Richard, 28 Oct): an order's settings in its subsection of section 11, with every value each takes"""
    L = [SETTINGS_HEAD, "| --- | --- | --- | --- |"]
    for k, d, h in o["Settings"]:
        vals = POL.values_text(o["Key"], k)
        if vals is None:
            probs.append("policy.VALUES has no entry for %s's %s" % (o["Key"], k))
            vals = "?"
        L.append("| `%s` | %s | %s | %s |" % (POL._snake(k), vals.replace("|", "/"),
                                            "(empty)" if d == "" else POL._setting_text(d), h.replace("|", "/")))
    return L


def settings_tables(text, heads, probs):
    """puts each order's settings table in its subsection of section 11: in place of the one there, or else just before
    the subsection's first table of example lines"""
    lines = text.split("\n")
    for o in POL.ORDERS:
        n = order_section(heads, o)
        if n is None or not o["Settings"]:
            continue
        start = next(i for i, x in enumerate(lines) if x.startswith("### %s " % n))
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
        new = settings_table(o, probs)
        at = next((i for i in range(start, end) if lines[i] == SETTINGS_HEAD), None)
        if at is not None:
            stop = at
            while stop < end and lines[stop].startswith("|"):
                stop += 1
            lines[at:stop] = new
            continue
        ex = next((i for i in range(start, end) if lines[i].startswith("| Line as typed")), None)
        if ex is None:
            probs.append("HOW_IT_WORKS %s: no table of example lines to put the settings table before" % n)
            continue
        lines[ex:ex] = [SETTINGS_LEAD, ""] + new + [""]
    return "\n".join(lines)


def index(heads, probs, linked):
    rows = []
    for term, key in sorted(TERMS, key=lambda t: re.sub(r"[^a-z0-9 ]", "", t[0].lower())):
        n = section_of(heads, key, probs)
        if n is None:
            continue
        h, full = heads[n]
        rows.append("| %s | %s |" % (term, ("[%s](#%s) %s" % (n, slug(full), h)) if linked else "%s %s" % (n, h)))
    return rows


def replace_section(text, title, new, probs, where):
    m = re.search(r"(?m)^## %s\n" % re.escape(title), text)
    if not m:
        probs.append("%s: no \"## %s\" heading" % (where, title))
        return text
    nxt = re.search(r"(?m)^## ", text[m.end():])
    end = m.end() + nxt.start() if nxt else len(text)
    return text[:m.start()] + new + ("\n" if nxt else "") + text[end:]


def example_lines(text):
    """(what, policy text) for every policy shown: code blocks with an order line, and table rows of examples"""
    out = []
    # build 57: a block marked with a language (```text: a starting position, say) is not a policy
    for m in re.finditer(r"```(\w*)\n(.*?)\n```", text, re.S):
        if not m.group(1):
            out.append(("code block: " + m.group(2).split("\n")[0], m.group(2)))
    kind = None
    for line in text.split("\n"):
        if line.startswith("| Line as typed") or line.startswith("| Condition as typed"):
            kind = line.split("|")[1].strip()
            continue
        if not line.startswith("|"):
            kind = None
            continue
        if kind is None or line.startswith("| ---"):
            continue
        cell = line.split("|")[1].strip()
        m = re.fullmatch(r"`(.*)`", cell)
        if not m:
            continue
        s = m.group(1)
        if kind == "Condition as typed":
            s = re.sub(r"(?i)^else\s*if", "if", s)
            s = s + "\nSpacing act\nend if"
        out.append((cell, s))
    return out


def check_examples(text, where, probs):
    n = 0
    for what, s in example_lines(text):
        if not any(k in s.lower() for k in [o["Key"].lower() for o in POL.ORDERS] + ["do_not_buy", "name =", " = ("]):
            continue
        _, pp = POL.parse_policy(CONTEXT + s)
        n += 1
        for p in pp:
            probs.append("%s: %s: %s" % (where, what, p))
        # build 46: an example in the orders of builds 39-45 would be converted, not read as written
        from airlinesim import policytext as PT
        if PT.has_old(s) and "(old)" not in what:
            probs.append("%s: %s: uses a buying order of builds 39-45 (CashFloor, FleetMix, BuyMix, OrderAircraft or a statement)" % (where, what))
    return n


def main(write):
    G.new_game(players=[{"Name": "A", "Type": "Human"}])   # loads the game's data (airports, aircraft types)
    probs = []
    have = set(POL.condition_values("P1"))
    if have != {k for k, _ in CONDITIONS}:
        probs.append("condition values in the code %s differ from the table %s" % (sorted(have), [k for k, _ in CONDITIONS]))
    for s in STATEMENT_TEXT:
        if POL._norm(s) not in POL.STATEMENTS:
            probs.append("statement %s is not in policy.STATEMENTS" % s)
    hiw, guide = open(HIW, encoding="utf-8").read(), open(GUIDE, encoding="utf-8").read()
    heads = headings(hiw)
    hiw = settings_tables(hiw, heads, probs)
    hiw = replace_section(hiw, "12. Policy reference, A to Z", reference(heads), probs, "HOW_IT_WORKS")
    heads = headings(hiw)
    for o in POL.ORDERS:
        if not order_section(heads, o):
            probs.append("HOW_IT_WORKS: no subsection of section 11 for the order %s (%s)" % (o["Key"], o["Title"]))
    hiw = replace_section(hiw, "Index", "\n".join(
        ["## Index", "", "Each entry gives the section that explains it (in the PDF, the number is a link).", "", "| Term | Section |", "| --- | --- |"] + index(heads, probs, True)) + "\n",
        probs, "HOW_IT_WORKS")
    guide = replace_section(guide, "Index", "\n".join(
        ["## Index", "",
         "Where *How the game works* (HOW\\_IT\\_WORKS) explains each part of the game. The numbers are its sections and "
         "subsections.", "", "| Term | How the game works (HOW\\_IT\\_WORKS) |", "| --- | --- |"] + index(heads, probs, False)) + "\n",
        probs, "FIRST_YEARS_GUIDE")
    n = check_examples(hiw, "HOW_IT_WORKS", probs) + check_examples(guide, "FIRST_YEARS_GUIDE", probs)
    if not write:
        # the test suite runs this without --write: the documents must already hold what it generates
        for fn, txt in ((HIW, hiw), (GUIDE, guide)):
            if open(fn, encoding="utf-8").read() != txt:
                probs.append("%s: a settings table, section 12 or the Index is out of date; run python3 tools/doc_tables.py --write" % os.path.basename(fn))
    if write and not probs:
        open(HIW, "w", encoding="utf-8", newline="\n").write(hiw)
        open(GUIDE, "w", encoding="utf-8", newline="\n").write(guide)
    for p in probs:
        print("PROBLEM", p)
    print("%d example policies checked, %d index entries, %d problems%s" % (
        n, len(TERMS), len(probs), " (documents written)" if write and not probs else ""))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main("--write" in sys.argv[1:]))
