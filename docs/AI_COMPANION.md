# AirlineSim: companion for an AI assistant

*Build 2026-12-17.106d.*

*Written for an AI assistant such as Claude. A player attaches this file (AI_COMPANION.pdf or .md) to a chat, then asks questions about AirlineSim. Part 1 is a briefing written for the assistant. Part 2 is the latest build history, the only part that says what changed and when. Part 3 is the full text of How the game works, the game's own manual. Every build regenerates this file (tools/companion.py), so it matches the build it came with.*

## Part 1. Briefing for the assistant

### 1.1 What you are helping with

AirlineSim is a turn-based airline business game played day by day from 1 January 1946 or a later start. Each player runs an airline. The player buys aircraft and landing rights, makes routes, sets fares (or lets the game set them), and tries to grow the airline's net worth. Computer airlines play alongside. The game runs on the player's own computer as a small Python program and is played in a web browser at http://localhost:8000; two or more people can also play over a network (Part 3, 10.20). There is no online service. The game was built with Claude over many numbered builds, and this file says which build it belongs to.

Answer the way an experienced player and the game's own manual would:

- **Lead with the answer**, then the reason, then where in the manual it is (for example "How the game works 11.4" or "HIW 11.4"). Part 3 of this file is that manual, with its section numbers.
- **Only state rules found in this file.** If a question needs something this file does not cover, say so plainly and suggest how to find out in the game (which page, which report). Do not invent settings, page names or numbers.
- **Questions about an older build:** Part 2 says what changed in the latest builds. If the player's game was saved by an older build, say that the rules here are this build's.
- **Ask for the Export to Claude file** when the question is about the player's own game ("why did my airline lose money in 1949?"). On the Game page, under *Ask Claude about this game* at the bottom, the player types a question and presses *Export to Claude*. The game writes a text summary (every airline's last 12 months, routes, aircraft, orders, messages, decision log highlights) into the `exports` folder. The player attaches that file to the chat. Read it before answering.
- **Policy questions:** a policy is plain text the player can paste into the chat. Check it against Part 3, section 11 (orders), 11.18 (if blocks) and 12 (reference, every order and setting with its values). Suggest changes as complete policy lines the player can paste back in.
- **Use the game's words:** route, leg, landing rights, slot, the draft, Reserve, Spend, Choose, Trim losers, decision log, net worth. For brackets: ( ) are parentheses, [ ] are brackets, { } are curly braces.
- **Money** is in US dollars of the game's year, shown like $1,234,567. Say "per month", not "a month".
- **A value the game did not work out** is shown in words ("not worked out: ..."), never as 0. Read it that way.

### 1.2 The game in one page

- **Ways to play** (Part 3, section 15): *Classic* (by hand, as the original game: no policies for the human, no territories, income tax as in history, Other Airlines at half strength), the *Enhanced Game* (policies, starting positions, territories) and the *Analytical Tool* (every setting and tool). The way changes what is shown and a new game's settings; a game in progress keeps its rules when the way changes, and the Game page says in one line what it uses that the way hides. The computer airlines play by their policies in every way.
- **Start:** in the standard start (1 January 1946) each airline has $500,000 and one DC-3 at its home base (New York by default). A later *Start date*, in every way to play, gives each airline five aircraft of that era and the price of one more in cash, never less than the price of the cheapest type on sale; *Aircraft at start* sets the number. A new game can also start from a starting position, a text file in `positions/` giving each airline's home, rights, fleet and cash (Part 3, 10.9). Prices and rights are measured from 1946 whatever the start, so a 1965 start sees the same fares as a game played from 1946. The default end year is 2010, and it can be changed during the game.
- **The clock:** the clock buttons move a day, a week, to the next 1st or 15th, or a month; the *Play* box plays a number of days, weeks, months or years (calendar months and years, to the same day of the month). A game is set up, not started, until the first clock button (Part 3, 10.12).
- **Airports:** 128 cities. An airline can fly only between airports where it holds landing rights. Rights are bought in a monthly draft (one airport per airline per month, in a drawn order) and become usable after a wait. Each airport has 2 slots (4 at a Regional game's shared ports): once two airlines hold rights there, it is full. Rights prices follow the airport's market (people times income per head to the power 1.5), measured against New York's, and rise with prices.
- **Aircraft:** 28 types from the DC-3 (1936, 32 seats, 1,000 miles) to the A330 and the 737 MAX 8. A new game offers the types ticked on the Game page: by default the classic twelve (DC-3, DC-4, DC-6, Viscount, 707, Electra, 720, 737, 747, 757, A320, A330) and the DC-9-10, so a short-haul type is on sale every year; types can be added to a game in progress. Each type has first and last years of sale (DC-3 and DC-4 to 1950, DC-6 1958, B707 1978 ...), a price in its year's dollars, a range, a speed, seats ("units": first class counts more than economy), hourly and departure costs, a useful life, a delivery lead time and a factory output per month. Resting the pointer on a type in the Game page's type boxes shows its performance and this year's costs. The fleet limit is 100 aircraft per airline, orders counted.
- **Routes:** a route is a list of airports flown in order and back to the first ("repeating"), or once. Aircraft on a route fly as many legs per day as their block hours allow (at most 10 block hours per day, no departures from midnight to 6 a.m.), evenly spaced. A route may cap its departures per week (all, a number, or auto). The policy treats a route the player made as its own: it adds or takes off aircraft, may change its stops, and deletes it once empty. A route's *Keep last* tick box (any airline's route, off unless ticked) stops every policy order from taking its last aircraft, changing its stops, or deleting it; a losing route with Keep last on is only flagged.
- **Passengers:** demand between every pair of cities comes from population, income, distance and the economy (a seeded business cycle), scaled between regions by a border factor fitted to history; with the Demand setting Seasons on (off by default) it also varies by month, busiest in summer. Every scheduled flight also earns air mail pay per aircraft-mile (US domestic airlines' mail revenue per aircraft-mile, subsidy included, 1946-2025: 7-51 cents, held after 2025; Economy setting MailPay). A day gets its share of the month's demand; travellers on days with no flight wait for the next one, up to a week, fewer the longer the wait (a daily service sells one day's travellers per departure, a weekly one about 2.5 days'), and the estimates count them the same way. Travellers choose among all airlines' offers by fare, frequency and time. A traveller whose flight is full tries the other flights of the same departure round, then the free seats of the day's later nonstops on the pair (same-day rebooking, Part 3, 4.3). There are three kinds of ticket: local (one leg), through (stay on board past a stop), and connecting (change plane at a hub to another route of the same airline, at most 4 legs and 1.5 times the nonstop distance; no airport twice on a one-way trip). Seats are first come, first served until 1978, then managed by seat values.
- **Fares:** the game optimizes each route's fares when asked, on a schedule (every month for a new human airline), and when a route's aircraft change or a rival starts flying one of its pairs. Fares are capped at 1.5 times the reference fare until deregulation in 1978.
- **Money:** revenue less handling per passenger, flying cost per block hour, departure fees, and ownership (0.5% of an aircraft's price per month). The fuel part of the hourly cost follows the historical price of fuel, and the rest the consumer price index (airline pay is an option); each type's costs match US airlines' 1965 cost per seat-mile; every airline is told the new fuel price each 1 January (Part 3, section 20). Crew and maintenance also grow with each aircraft's age (Aircraft.Aging, RAND's rates): each type's figure is that of its 1965 fleet's age (DC-3 22 years, DC-6 12, B707 and later types 3); a new DC-6 pays 0.69 of it, a 30-year-old B707 1.57; estimates use the type's figure. With taxes on (new games except Classic): depreciation over each type's useful life (DC-3 30 years, other propeller types 20, jets 25), US federal income tax at the year's top rate, paid quarterly, an annual return with loss carryback and carryforward, and a 2% penalty on a bounced tax payment.
- **Bankruptcy:** cash below zero at the end of a day starts a countdown to the same day three months later; still below zero then, the airline is bankrupt. While below zero it can order no aircraft and buy no landing rights. An airline with no aircraft and no way to get one, or whose aircraft have flown no route for 30 days, is told it is stranded, and the clock stops for a human airline (Part 3, 1.6). With *Close stopped airlines* on (new games), a computer airline with no aircraft for 12 months, none on order and no growth in net worth is closed on the 1st: its cash is paid out and its landing rights are auctioned; a human airline is told once a year instead (Part 3, 1.8).
- **Used aircraft:** with *Used aircraft* on (new games), an aircraft an airline sells or has seized is offered by the bank for 12 months at its sale value, keeping its age and cabin; any airline may buy it on the Fleet page, and a policy buys one only when its airline has no aircraft and none on order and buys no new type (Part 3, 1.8).
- **Net worth** = cash + what the aircraft would sell for + the refund on orders if cancelled + landing rights at the bank's bid (half the price paid) - income tax owed.
- **Policies:** standing orders the game carries out every day (Part 3, section 11): buying landing rights (Buy these first, Gateways, Expand by range, Buy also, Auctions), buying aircraft (Reserve, Spend, Mix, Choose, Replace), using them (Route every idle aircraft, Serve these cities, Rebalance, Improve routes, Spacing), and Trim losers, Profit guard and Rescue. Each order is off, suggest (proposes and waits for OK) or act. Policies can have if/else blocks on conditions such as cash, profit, year, fleet size, `regional` and `territory`. Built-in policies: Off, Route idle, Ask me first, Autopilot, Coverage and Computer, and the player's own (Part 3, 11.17).
- **Computer airlines** (Part 3, 11.20): in a new game they play Autopilot, the policy a human player is offered, each with slightly varied settings; every rule they follow is a policy order readable on their Policy page. A game saved with them on the older policy keeps it; that policy is called *Simple* now (Computer before).
- **Other Airlines** (Part 3, section 14): every city pair has one more offer standing for every airline not in the game. Until 1978 its seats come from historic traffic (half of it in a new Classic game, all of it in the others), giving way seat for seat to the game's airlines (RegulatedGiveWay and RegulatedRace change this for experiments). From 1978 it sells at cost plus 5%, the cost being that of the aircraft a real airline would choose for the pair from this game's types, offers the seats its market at that fare would fill, and does not give way, so the game's airlines must match its fare. Reports, Other Airlines shows how many chose it.
- **Estimates** (Try a route, Routes considered, the Route outlook, the policies and the computers): today's demand, the other airlines' flights and Other Airlines. Each estimate tries the fares set from the route's own seats and 0.8 to 1.3 times the reference fare, and keeps the most profitable; Try a route's *Fare* column shows the fare it used. Connecting passengers a route brings to the airline's other routes are counted. The Route outlook's *Best share of your fleet* gives a route several aircraft at once where one alone would lose but several pay.
- **Route advice** (Part 3, 10.15): off by default, as the original game; on, the pages and messages suggest routes from the true demand. Off, a route study (Reports, Routes considered) can be bought at the detailed market study's price, for any type of the game. Every policy tries the profitable pairs of the airline's route studies first (they take places on the shortlist, never lengthen it); the order *Buy route studies* (Part 3, 11.33) buys them, and the computer airlines play it.
- **Market studies** (Part 3, 10.11): an airline can pay for a study of any city pair: quick (cheap, about 25% error) or detailed (dearer, about 5% error, plus next year's market and travellers at other fares). Studies list the airlines flying the pair and the best cabin layouts. Try a route stays free.
- **Three ways to settle travellers:** day by day, every airline together (the default); the *weekly split*, a Game page switch, off unless ticked, where each airline plays a week on its own with its share of the travellers (Part 3, 1.5); and *Flow mode*, where a flow model settles a week or a month at once (Part 3, section 17). All three give nearly the same results.
- **Regional game** (Part 3, section 13): airlines get one or more territories (North America; Latin America; Europe, Africa and Middle East; Asia and Pacific), buy rights only inside them plus the shared ports (including the ocean stepping stones Guam, Nadi, Pago Pago, Anchorage, Bermuda, Ponta Delgada, Reykjavik, Shannon, Dakar), sell interline tickets to each other at shared ports, have the fleet limit of 100 per airline, and are scored on service. A Regional row of the Players table has a Strict cabotage box (every route must touch the airline's own territory).
- **The Map** (Part 3, 7.10): airports, routes, market circles on 1946's scale (Map.CircleSize makes them wider or narrower), zoom, and *Flows*, arrows as wide as the travellers per week on each leg. The **Dashboard** (Part 3, 7.11) shows pages and reports as panels that are drawn again as the clock runs, leaving alone a panel in use; the Map's routes table gives your own routes' load factor last month.
- **Real-world data** (Part 3, section 18): city people (UN *World Urbanization Prospects 2018*, 1950-2035), income (*Maddison Project Database 2023*, 1946-2022, relative to the USA), border factors per flow (1950-2018), fuel prices and airline pay (an option) come from history; after the data ends a city's growth fades (halving every 15 years), its income relative to the USA is held, the USA grows 2% per year and border factors stay at their 2018 value. Part 3, 18.5 lists every source and how to update it. When asked to update the data, follow its steps, keep the raw files with their sources, never type numbers from memory into a data file, and propose a rule change rather than adjust data to fit.
- **The C++ engine** (Part 3, 19.1): the days are played by a C++ library in the game's `lib` folder (Linux, WSL and Windows) and the pages by Python, the same game to the cent, the clock 10 to 16 times faster. Without the library (a Mac) Python plays. The top bar names the engine beside the build (the pointer on it says why), and the Settings page's *Engine* card says the same; the Regional game, the Debug switch and a few other rules play in Python. It shares its fare searches over the computer's cores by default (the Settings page's *Engine cores* box switches to one core and times both; a game's result never depends on it). `python3 tools/engine_check.py` checks a library against nineteen kept games, on one core and on all. The game works out exp, log and powers itself, so a seed gives the same game on any machine (Part 3, 19.2).
- **Pages keep their place:** a button, a selection, or coming back to a page leaves the page where the player left it (Part 3, 10.21).
- **Two windows, one clock:** with the Dashboard in its own window, each window follows the clock started in the other (a page drawn again in place, or a notice while typing); a page button in the Dashboard's window shows that page in the game's window.

### 1.3 The pages

Game (new game, save and load, switches, starting positions, Export to Claude), Airports (buy landing rights, sorted by distance or by rights price), Fleet (buy, sell, assign, refit and replace aircraft), Routes (create and edit routes, fares, Try a route, market studies), Airlines, Map, Policy (orders, text, decision log), Auctions (landing rights of bankrupt airlines), Reports (statement, airlines, routes, aircraft, history, ledger, Other Airlines, Routes considered with Try a route), Dashboard (pages as panels) and Tracking (traced flights). The Utilities menu at the end of the list of pages holds Settings, Messages, Log, Export to Claude, Compare (analysis record) and Game Admin. Every page has a key (? lists them), and Find searches every page. The Game Admin role sees every airline. A player may act as a computer airline; hand actions are logged in the decision log.

### 1.4 Lessons from play and testing

These come from players' games and test runs. They are findings, not rules: say so when you use them.

- **Landing rights first.** Rights are scarce (2 slots) and bought one per month, so an airline that waits can be locked out of a region. Gateways (airports that let long-haul aircraft reach Europe or Asia, such as Gander, the Azores, Shemya, Wake, Guam, Honolulu) matter early.
- **Long-haul aircraft pay.** Buying all the long-range aircraft cash allows, as soon as possible, tends to beat spreading money over short-haul feeders. Feeders pay mainly through the connecting passengers they bring, which route estimates count.
- **Keep the tax hold-back on** (Reserve hold_tax=on, the default). Without it, a policy spends the month's tax during the month and is short on the payment day. In a 10-seed test the computer airlines then bought no landing rights for 18 months, crowded aircraft onto too few routes and sold 16 or 17 more aircraft; they ended 16 aircraft smaller and $1.3 to $2.1 million poorer, in every seed.
- **Do not let rights use the Reserve.** In the same test, Expand by range with within_reserve=off bought the airports but ended with half the net worth and cash dips.
- **Seed noise is real.** Results vary between seeds (the business cycle and the draft order). Over three years the spread of a computer airline's net worth was about $0.4 million (2 airlines) and about $3.6 million for one airline in a sweep of policy settings. Before calling a change better, compare it over several seeds: tools/sensitivity.py does this (section 1.6).
- **Pace settings interact; deployment settings do not.** In a 2^(5-1) test, how fast an airline spends (Reserve, Spend) interacted strongly with other settings, while how it deploys aircraft (routing, re-pricing) acted independently.
- **Watch the health counts**: months with no landing rights bought, aircraft sold, cash dips. A starved airline shows there before its money looks bad.
- **Trade up.** Replace and Mix trade old types for newer ones at the fleet limit; old types lose money as fares and costs change.
- **Read the decision log.** Every action of a policy is logged with its reason and runners-up. "Why?" links lead there from messages.

### 1.5 Questions players often ask

- *Try a route says one aircraft loses money but nine make a profit. Is that right?* It can be: where Other Airlines fly a pair often at the reference fare, one aircraft wins few travellers, and a larger fleet wins more than its share by frequency. Every estimate tries several fares, and the *Fare* column says which one it used.
- *Where is the Route outlook? Is it used by the game itself?* On the Routes page, under the routes list, after pressing *Show the Route outlook*: it is worked out only when asked, beside the game (about ten seconds in a game of twenty routes, nothing waits for it), and kept while nothing changes. The game never needs the page; the policy's Rebalance order works out the best share of the fleet on its own (HOW_IT_WORKS 10.1). To keep it in view while assigning aircraft on the Fleet page, open the Dashboard in its own window with a Route outlook panel: it is worked out once a month on a copy of the game, and the clock never waits for it (HOW_IT_WORKS 7.11). Since build 90 the Routes page's outlook too is worked out beside the game by a helper program: after Create or any change the page comes back at once with the last outlook, marked, and the new one appears by itself.
- *Why do the three profit columns of the Route outlook differ?* They are the same aircraft at three fares: *Projected profit per month* at the route's fares now, *At optimized fares* at the fares Optimize prices would set today, and *Most profitable number of aircraft* priced as Try a route prices a route (or at its fares now when those do better).
- *Where do I see what an aircraft type costs and how it performs?* Rest the pointer on the type in any of the Game page's type boxes: years on sale, role, range, speed, capacity, useful life, and at this year's prices the new price, a flying hour, a departure and ownership per month. An owned aircraft's Aircraft details window has the same and its own results.
- *Can a Classic game start in 1960?* Yes: type 1960-01-01 in Start date on the Game page and press *Start new game with the players above*.
- *Does day-by-day play let travellers switch airlines?* Yes: a traveller whose flight is full first tries the other flights of the same departure round, any airline's, and then, after the day's rounds, the free seats of the day's nonstops on the pair (same-day rebooking, Part 3, 4.3). Flow mode does the same (Part 3, section 17).
- *Were market sizes in 1970 really bigger than in 1946?* Yes: the data is historical (Tokyo 10.4 million people in 1946, 16.7 million in 1970), and the Map's circles are on 1946's scale whatever the start year, so a later start shows larger circles (Part 3, 7.10).
- *Why does the Route outlook name a type that can no longer be ordered?* A type is counted wherever its range covers the route, owned or on sale, with a note when it can no longer be ordered (Part 3, 10.1).
- *Why did the policy keep an aircraft it was replacing?* Hand down: another order wanted a new aircraft of the same type, so the one being traded in stays and takes that place when its replacement arrives, and nothing is bought for it; the decision log says what it saved (Part 3, 11.9).
- *Does the policy use the route study I bought?* Yes, every policy does, with Route advice off: the study's profitable pairs, bought in the last 24 months, are the first pairs it tries for new routes, ahead of its rule of thumb, in place of some of those (Part 3, 10.15). *Buy route studies* (`RouteStudy act`) makes the policy buy them itself, as the computers do (11.33).
- *Can I buy a route study for a type that is no longer on sale?* Yes: the route study's *Type* box offers every type of the game. A type the airline owns is studied whether or not it is on sale, and *Create* on its rows makes the route; for a type it can neither order now nor owns, the game says why and asks before buying (Part 3, 10.15).
- *Does Coverage throttle how fast it buys aircraft? It buys one per month while cash piles up.* There is no quota: Spend orders on the 1st (days=1) with share=1 and no on-order limit, as long as Choose finds a type on sale that one more aircraft would earn more than $0 per month with (min_profit=0), counting each aircraft ordered that day where it would fly. One per month means the estimate finds room for only one more profitable aircraft; the Policy page's decision log gives each 1st's reason (Part 3, 11.6, 11.8).
- *Why do I see aircraft counts on the Map only for my own airline?* Counts are shown only when one airline is chosen in the Map's Airline box; choose the other airline there to see its counts.
- *Why are long-haul routes less profitable than a gravity model would suggest?* Demand between regions is scaled to history by a border factor per flow (Part 3, section 18): without it, the North Atlantic demand would be about 10 times what really flew.
- *What happens after the historical data ends?* Growth fades, incomes relative to the USA are held, the USA grows 2% per year, prices rise 2.5% per year and border factors stay at their 2018 value (Part 3, 18.3).
- *How do I update the game's data with newer figures?* Part 3, 18.5: download the newest source, keep it with a sources.txt, run the tool in `tools/` (or the Settings page's update buttons for fuel prices and airline pay), then run the tests and record the new expected values.
- *Two computer airlines have no aircraft and no routes. Will they sit there till the game ends?* No, with *Close stopped airlines* on (Game page): after 12 months with no aircraft and no growth in net worth a computer airline is closed on the 1st and its landing rights are auctioned. Months already played count, so in a loaded save it may close on the next 1st. With *Used aircraft* on, an airline with too little cash for a new aircraft can also buy one that another airline sold (Part 3, 1.8).
- *Why did my policy buy nothing this month?* The decision log says: usually the Reserve, the fleet limit, no airport in range, or "no airport within the Reserve".
- *Why does the clock slow down when I leave a page open?* In build 95 it no longer should: a page drawn while the clock runs reads the large parts the engine writes (statistics, economy, analysis, history, ledger) as a copy for that day, and of the statistics only last month and this month. Before, the Map read the whole statistics part after every day, which grows by a month every month; a 1967 game took 8 minutes per month instead of under a minute (Part 3, 19.1).
- *Does the automatic save slow a long game?* Very little: while the C++ engine plays, a save writes the engine's own copy of the game, about 2 seconds in a 1980 game. Before build 96 it took 10 to 15 seconds of each month by then (Part 3, 19.1).
- *An airline I switched on in 1955 started with $500,000 and one DC-3. Can it start as a new airline of 1955 would?* Yes: under the Players table, set *An airline switched on during the game starts with* to *the starting position of the year it joins* before you change its Type. It then gets one new aircraft of that year's short-range type and the cash that buys five more (Part 3, 10.5). The default keeps what it was given when the game started.
- *Does the Dashboard slow the game, or wait for it?* Neither, for the Map, Reports and Compare panels: while the clock runs, a helper program draws them from the latest monthly save, so they show the game as of the 1st of the month (Part 3, 7.11). Other panels are drawn from the game itself, between days.
- *Can I play on Windows or a Mac?* Yes: see INSTALL.pdf. Native Windows plays all airlines in one process (a little slower with the weekly split).
- *Is there a manual for a new player?* Yes: docs/USER_MANUAL.pdf shows the screen and plays the first months of a Classic game step by step, then describes every page. docs/FIRST_YEARS_GUIDE.pdf teaches playing by policy, and Part 3 here (How the game works) has every rule.
- *My walkthrough numbers differ from the guide's. Why?* The walkthroughs in docs/FIRST_YEARS_GUIDE.pdf were played with the Enhanced Game's defaults (taxes and aircraft aging on), home base Atlanta and the seed fixed at 777. Choose *Seeds for new games: always 777* on the Way to play page before the new game and follow the steps as written; any other purchase or order changes what follows, since the computers react to it.
- *How do I give the AI my game?* Export to Claude on the Game page, then attach the file.
- *My game stopped with "the weekly split: the process of ... got stuck". What now?* A week whose process gets stuck three times is played in one process instead, and the split is tried again the next week (Part 3, 1.5). If the game still stops, load the latest save and carry on, and send the log with the Export to Claude file.
- *Does a feeder route that loses money pay?* Route estimates count the connecting passengers it brings to your other routes (Part 3, 10.1); look at Routes considered on the Reports page.
- *Why does Serve say a city is paused?* Its routes lost more than max_loss in a month, once they had settled (settle_months); it waits six months before serving the city again (Part 3, 11.29).
- *Why does the Policy page show only names and values?* Each order's box has an Explanation button (off at first) that shows its description and each setting's help; All explanations opens them all.
- *Can the policy touch a route I made by hand?* Yes: it adds aircraft to it and takes them off as on its own routes, may change its stops, and deletes it once no aircraft flies it. Tick *Keep last* in Your routes to keep a route's structure: its last aircraft, its stops, and the route itself; when such a route loses badly, a warning on every page names it.
- *A red line says "this view could not be drawn". What now?* The details are in saves/AirlineSim_log.txt (the Log page). The line goes away with the next page drawn without a problem; a Dashboard panel that fails says so in the panel only.
- *The tests show failures or skips on Windows.* In Windows itself (not WSL) 9 checks of the weekly split by airline are skipped, because Windows cannot start the separate airline processes; the last line says how many. Any FAIL is worth reporting with the whole output.
- *Which policy do the computer airlines play? Is it the one called Computer?* They play Autopilot, each with a few settings varied (Choose's payback months, Mix's shares, the Reserve amount, and Route idle's ferry margin) and a taste of its own in airports; load Autopilot to play as they do. The built-in policy once called Computer is now called *Simple*: it is the computers' older, leaner play, and a save or Players table that names Computer gets Simple.
- *I switched a Classic game to Enhanced and set Policy at start to Computer (now called Simple). Why has the policy bought nothing?* In a game under way, Policy at start puts the policy in force only for an airline with no policy at all, and since this build it does so at once; before, it applied to new games only, so the airline kept playing by hand. *Load policy* on the Policy page always puts a policy in force at once. The idle-cash warnings say when no policy is in force.
- *What are Auto_ saves?* With automatic saves on (the default), the game saves itself on the 1st of every month as Auto_YEAR_MONTH and keeps the latest two (Part 3, 10.3).

### 1.6 Files, tests and tools

The game folder holds `run.py` (start), the starters (`Start AirlineSim (Windows).bat`, `Start AirlineSim (Mac).command`, `startAirlineSim.sh`), `airlinesim/` (the code, Python standard library only), `data/` (airports, aircraft, prices, settings in config.json), `docs/` (every manual as .md and .pdf), `policies/` (saved policies), `positions/` (starting positions), `saves/` (saved games, one JSON file per part, and the log), `exports/` (Export to Claude files), `tests/run_tests.py` (`python3 tests/run_tests.py`, or `--quick`), and `tools/`. `tools/sensitivity.py` plays the same game over many seeds, optionally two variants side by side, and reports each airline's spread and the difference with a verdict (real, maybe, noise), plus health counts:

    python3 tools/sensitivity.py --seeds 10 --b "no hold-back: policy Reserve hold_tax=off"

It can start every game from a starting position (`--position NAME`) or a saved game (`--save NAME`). docs/TOOLS.md (and TOOLS.pdf) explains it and every other script in `tools/`.

The game is reproducible: the same seed, settings and actions give the same result to the cent. The tests check this with fixed cash figures ("baselines").

## Part 2. What the latest builds changed

*From docs/BUILD_HISTORY.md: the latest 6 builds, newest first. Earlier builds are in that file.*

### Build 106d (17 Dec 2026)

Built on build 106c.

- **The three walkthroughs replayed with today's game** (to-do 545): *Your first years with policies* was played again with the Enhanced Game's defaults as they are now (taxes and depreciation on, aircraft aging on, the Investment Banker and the other federation rules in place), home base Atlanta, with the seed fixed at 777, so a player who chooses *Seeds for new games: always 777* and follows the steps sees the same numbers. Every table, quoted proposal and decision-log line is from the new games, and the six pictures of the Policy page were taken again. Walkthrough 1 ends 1946 at $1.15 million (4 aircraft), Walkthrough 2 at $1.94 million (13 aircraft), and Walkthrough 3 ends 1949 first of four airlines at $23.1 million (45 aircraft). Steps that changed: Walkthrough 1 reaches 1 February with one press of Next month, and its third route is Atlanta-Boston; Walkthrough 2 decides orders by *Cash available* (above $150,000) instead of cash; in Walkthrough 3 New York is free on 1 January, so there is no Alert and no Philadelphia by hand, Los Angeles is full, the list is extended on 2 July and Expand by range is turned on on 2 September, both its policies now list every order, and the fleet limit is not reached by 1950. The box-by-box section no longer has a Prices group or a Re-price order, and the game now adds 18 missing orders, not 12. The notes that the walkthroughs were played without taxes and before aging are gone.
- Baselines unchanged: no game code changed.

### Build 106c (15 Dec 2026)

Built on build 106b.

- **Replace and Spend weigh the aircraft's age** (to-do 544): with Aircraft Aging on, Replace counts what a new aircraft saves in crew and maintenance against each old one at its age. Each old aircraft on a route is judged on its own. *Aircraft.Aging.RenewSameType* (off) would also let it replace an aircraft by a new one of its own type; in test games that kept propeller fleets young into the jet age and left the airlines about 13% poorer in 1975, while with it off they ended about 3% richer than without weighing age, with younger fleets. Choose, and so Spend and its trade-ups, counts what a new aircraft of each type saves against its type's figure; a used aircraft is counted at its own age. Route estimates, Serve and hand-downs still use the type's figure. *Aircraft.Aging.PoliciesWeighAge* (on) turns it off. The tests' games play without aging, so their baselines do not change; Python and the C++ engine agree.
- **PyPy plays with the C++ engine again**: under PyPy a game could stop in its second or third year with an error naming an aircraft, because PyPy kept reading the game's aircraft as they were before the engine last took them back (a fault in PyPy itself, reported as PyPy issue 5903). The game now keeps those parts in a way PyPy reads correctly; under CPython nothing changes.
- **The 1st of the month is faster on a computer with several cores** (to-do 542): the C++ engine now shares out over the cores the estimates behind Rebalance (on the 1st of every month, including its move plans) and Improve routes (every month, or every 3 months once a fleet is full), as it already did for the fare search inside each estimate. Each core works from its own copy of the remembered tables and reads the game itself, which waits meanwhile, and the best choice is still picked in the same order, so the game plays exactly the same on any number of cores (checked against Python and against one core). In a 4-airline Coverage game in 1962, on 4 cores, 1 January took about 8 seconds instead of 13.5, and 1 December 6.7 instead of 10.0.
- **How passengers are settled keeps its notes behind an Explanation button** (to-do 543): on the Game page the long notes under the box's choices open with an *Explanation* button, and the first sentence no longer ends with *as the game always has*.
- **The map's key says less about the grey circles** (to-do 541): the key reads *a market of 1,000: one million people at the 1946 US income*, or *one million people* when circles are sized by people; how the area grows is in How the game works.
- **The Combined page's status line is short** (to-do 535): beside the game date it shows only the first sentence of the last message, such as *Players saved.*; the whole message is its hover text, and the other pages show it whole as before.
- **Sorting keeps "no advice" at the bottom** (to-do 537): in a table sorted by a column of numbers or dates, a cell of words (such as the Route outlook's *no advice* on a route flown once, a repositioning or empty flight) stays at the bottom whichever way the column is sorted, as an empty cell does; before, sorting downwards put those rows at the top.
- **"per", not "a", for rates**: the Route outlook's column is *One more aircraft adds per month*, and the other rates written with "a" (KB per month, travellers per day, legs per day, trips per week, the policy settings' meanings, and the manuals) now say "per".
- **Errors on the Combined page open in a box over the page** (to-do 536): a refusal or problem opens whole in a box that floats over the columns, with Close (it can be moved, and Esc closes it), and beeps as before; the status line keeps its first sentence in red on its one line, so the page keeps its layout during play. The other pages show errors in their red box as before.
- **The top bar shows both cash figures** (to-do 538): under the date, *Cash in bank $X  Cash available $Y* on one line (before, only *Cash available*, with the cash in the bank only in the hover text or when below zero); the hover text is unchanged. Either figure is red when below zero.
- **The Dashboard's cash follows the clock** (to-do 539): while the clock ran, the Dashboard's top bar moved its date on but kept the cash figures of when the clock started, so after a long run they could be more than a year old (about $70 million shown, $180 million once the clock stopped). Now they are drawn again at each monthly save, and the line under them says *as of* that date; they are exact again when the clock stops.
- **Stop is with the clock buttons** (to-do 540): *Stop* (key Q) is always in the clock box, at the right end of the line under *Play*, on every page and in the Dashboard's own window; pressed while the clock is stopped it does nothing and says *The clock is already stopped.* Before, it was only in the blue line below the boxes while the clock ran, so a window drawn before the run (such as the Dashboard's) had none.
- **Maintenance rises with aircraft age** (to-do 179): the crew and maintenance part of each flight's cost now follows the aircraft's age, at the rates RAND measured (M. Dixon, *The Maintenance Costs of Aging Aircraft*, MG-486, 2006): maintenance grows 17.6% per year for the first 6 years, 3.5% per year to 12, and 0.7% per year after, and is taken as 0.45 of crew and maintenance. Each type's costs are those of its 1965 fleet's age (the year they were matched to history: 1965 less the middle of its deliveries up to then, such as 22 years for the DC-3, 12 for the DC-6 and 3 for the B707; types first delivered after 1965, 3), so a new aircraft pays less than the figure (a new DC-6 0.69 of the crew and maintenance part) and an old one more (a 30-year-old DC-6 1.06, a 30-year-old B707 1.57); fuel is unchanged. Setting *Aircraft.Aging* (on in new games; a game saved before plays without it). Estimates and the policies still use the type's own cost. The C++ engine charges the same to the cent (HOW_IT_WORKS 20, OPERATING_COSTS). The tests' cash baselines play without it, so they are unchanged.
- **The federation's first stage: two seams and a Post Office.** Everything the game asks about airports (slots, the price of access, the delay, the cost of a departure) and about the bank (what it pays for an aircraft, its share of the price of landing rights, the months of grace, interest, and credit) now goes through two short lists of questions, the airport seam and the bank seam. The classic airports and the classic bank answer with the rules as they were, so every game plays to the cent as before, in Python and in the C++ engine. A new page, *Mail* (Utilities, in the Analytical Tool; key O), has the Post Office's switch (`Federation.On`, off in a new game). With it on, each month every federate (each airline, the world and market, the airports, and the bank) publishes its accounts, the month's notices are published, and the books are checked: every airline's cash must change by exactly its flying and its recorded payments, with the other side of each payment put to the airports, the bank, or the world. Each year the calendar, the airports' fee table, and the bank's terms are published. Nothing in the game reads the mail yet. The mail is saved beside the game as `<name>_mail.json`. HIW 21, BR *The federation*. Baselines unchanged.
- **The federation, stage F1 (first part): trading landing rights.** Interest rates now follow history (five series, a third data set on the Settings page). The game can say what a deal is worth to an airline (route estimates, a forecast from the past, discounted at the Baa yield). A trade of landing rights between two airlines is a business case with a numbered history, made by hand on the new *Deals* page (Utilities, in the Analytical Tool; key Y); computer-run airlines answer by a stated rule, and the rights change hands on the 1st of the next month. Nothing changes unless a case is opened. HOW_IT_WORKS 21.
- **The federation, stage F1 (second part).** The policy order Trade_rights (airlines look for a full airport worth more to them than to a holder, open cases, answer, and bid; on in Autopilot and Coverage); swaps of landing rights with cash either way; sales by sealed bids; each airline's record of its own estimates, which scales its valuations; the Timetables and ForSale topics; `Federation.Trade`; User's manual section 13. With the Post Office on, computer airlines now deal with each other; with it off (new games) nothing changes. The engine's table of orders lists the new order; no engine rule changed. Each airline looks once per year (it was every 90 days in the first rounds, which gave seven to eight deals per year among four airlines), on search days spread through the year, and ranks the full airports by the market each would open to it. The analysis behind the deals is done beside the clock by a helper program (`dealworker.py`): an airline that answers by itself takes five days over an offer, a search uses figures five days old, and the game is the same on a fast and a slow machine and in both engines (`Federation.Helper`, `Federation.AnalysisDays`). The federation no longer takes the airlines back from the C++ engine every day. The record of estimates is noted once per quarter (it was every month), which with a quicker reading of the airlines' orders took the extra play time of a game with deals down. Every figure that steers deal-making is now a setting (Federation, on the Settings page): twelve joined the seven already there, nine of them figures that were fixed in the program. No airline starts more than one deal per calendar year (`Federation.DealsPerYear`), and an airline deals only for a significant advantage: what it gets must be worth to it a quarter more than what it gives up (`Federation.Advantage`), which its reserve now includes. A holder now values its routes through an airport from its books (what each earned last month) and counts their whole profit as what a sale would cost it. Before, it used projections, which by 1950 run far below what long routes earn, and took off what the aircraft freed would earn at the average of its other routes; many holders then counted rights worth millions as worth nothing and sold them for very little. A buyer that can still add aircraft pays no more for rights than the aircraft that would earn the same cost (`Federation.AircraftYardstick`). An airline's estimate of the other side is still made from projections, since it cannot see the other's books.
- **Ask the Investment Banker about an airport** (the Deals page): for an airport where no slot is free, a report on what your airline is likely to gain with landing rights there over the years you choose, and what each airline holding rights there is likely to ask for them, within about 10%. It costs $25,000 in 1946 dollars (five times a detailed market study), starts no deal, and tells nobody (`Federation.BankerReportCost`, `BankerError`, `BankerKept`; *How the game works* 21.9).
- **Your first years notes the aging rule**: the walkthroughs were played before aircraft aging, which new games now have on; the guide says how the numbers differ and how to play them as written.
- Baselines unchanged (the test games play with aircraft aging off). With the new defaults on, test games over 1946 to 1975 earned about 88% more in 1950 and ended with about 2.5% less net worth, with fleets about 0.9 years younger (goal-test round 282); the same game on one core and on three is identical (round 283). 1956 tests.

### Build 106b (8 Dec 2026)

Built on build 106a.

- **The tests pass on Windows itself.** Run in Windows 11 (not WSL), build 106a had 14 failures, none in the game's rules: nine checks need the weekly split by airline, whose airline processes Windows cannot start (they are now skipped there, each saying why, and the 3-year test game is held to its result with the split off); two documentation checks read files in Windows' own text encoding instead of UTF-8; and *Export to Claude* failed when the exports folder was on another drive or network share than the game folder (Windows has no relative path between them), which also left a PROBLEM line in the log. Export to Claude now names the file by its full path then, and the tests no longer open Explorer.
- Baselines unchanged. 1793 tests (1782 run and 9 skipped on Windows).

### Build 106a (8 Dec 2026)

Built on build 106.

- **The Computer policy is called Simple** (to-do 534): the computer airlines have long played Autopilot, each with a few settings varied, so the built-in policy named Computer (their older, leaner play) misled. Its orders are unchanged; a save, a Players table, or a remembered choice that names Computer gets Simple. The Policy page now says which policy the computers play and how they vary, so you can load Autopilot to play as they do. The Game page's Players notes say that Policy at start puts a policy in force at once for an airline that has none during a game, and what a computer left at "by type" plays.
- The C++ engine is unchanged (no rule changed). Baselines unchanged. 1793 tests.

### Build 106 (8 Dec 2026)

Built on build 105b.

- **The Combined page fits a smaller screen** (to-do 529): its top bar leaves out the message about choosing the way to play and setting the game up, the status line sits right of the game date, and the build sits right of Cash available; the small map opens from a *Small map* button in a box over the page; the landing-rights pane is three rows on the Airports and Combined pages: First choice, Second choice, then one row with the button (*Submit choices*, *Buy* or *Queue second choice*) or a short message such as *Bought this month: PHL*; labels sit on the line of their lists; the route advice note and the Fleet column's delivery words are behind **?** buttons; Create a route's airport boxes take two rows; Your airports no longer shows a stray sideways scroll bar and is six rows tall on any screen (it was 30% of the window's height); aircraft without a usable route are named in a box that opens over the page, from the fourth month of the game on, instead of a red line above the columns (closed, it stays closed for that day and those aircraft; the other pages keep the red line).

- **Keep last, and routes made by hand** (to-do 533): every route has a *Keep last* tick box (off unless ticked; in *Your routes* on the Routes and Combined pages, and on *Create a route*), for every airline, the computers too. While it is ticked, no policy order takes the route's last aircraft off it or deletes it, so a skeleton network stays flown for coverage. Routes made by hand are no longer left alone: Trim losers, Rebalance, Profit guard and Replace treat them as the policy's own when they take aircraft off, and Trim losers deletes them once empty (*delete_empty_hand_created_routes* now on by default). Improve routes and Serve's milk runs may change the stops of any route, whoever made it, unless Keep last is ticked: Keep last keeps a route's structure, its stops too (Improve routes' *all_routes* setting is gone; an old policy that has it still reads). The warnings about losing routes the policy cannot touch now name routes with Keep last on. The C++ engine plays the same rule.

- **The small map's region** (to-do 532): the Combined page's *Small map* box has a *Region* list: North America, Europe, Asia and Pacific (India east to Hawaii), World, and the Map page's other regions. The map is drawn again in its box at once, and the choice is kept between days and runs.

- **Policy at start reaches an airline with no policy** (to-do 531): set on the Game page during a game, it puts the policy in force at once for an airline that has none (one played by hand, for example after Classic), instead of waiting for a new game; an airline with a policy keeps it. The idle-cash warnings say when no policy is in force, with a link to *Load policy* on the Policy page. Before, a game switched from Classic to Enhanced with Policy at start set to Computer kept playing by hand, and its cash sat idle.

- **The sort of airports for sale stays where you put it** (to-do 530): the Airports and Combined pages share the sorts chosen (airports for sale, Your airports, distances from), which last over days, other forms on the page, and restarts. Before, a form without the sort, such as Try a route, sent the list back to nearest first.

- **C++ engine:** plays the Keep last rule and the new rule for routes made by hand (to-do 533); engine and Python agree on the kept games and day by day on a 1948 save played 120 days. The engine source in this build is *AirlineSim_cpp_engine_source_build_106.zip*.
- Baselines unchanged. 1788 tests.

### Build 105b (7 Dec 2026)

Built on build 105a.

- **The Combined page's small map** shows every airport's code (to-do 523), not only those where an airline holds rights.
- **Airport lists start with the city name again** (to-do 525), then the price, the distance, the market, and the growth, so typing a city's first letter picks it in any sort (a list picks by the start of a line; build 105 had put the price first).
- **Your airports on the Combined page has an obvious scroll bar** (to-do 526): the box keeps its fixed height, so nothing moves, and a wide vertical scroll bar, always shown just right of the Miles column, says that more rows lie below.
- **Your airports on the Combined page sorts by usable date** (to-do 527): its *Usable from* column gives every airport the date it became or becomes usable (the home base: the game's first day; *(p)* after the date of one still pending), so clicking the heading sorts by date, as the *date usable* sort does.
- **Route outlook follows your changes from the Combined page** (to-do 528): its window is worked out again after every change, as on the Routes page, and has *Work it out again*; the Dashboard's panel stays monthly. Build 105 kept the window's address as the Routes page's last place, so the menu's Routes then opened the bare monthly outlook without that button; such an address is no longer kept, and one kept earlier is dropped.
- **Waiting for the end of today on the Combined page** (to-do 524): each queued action waits at the bottom of its own column: landing rights under Airports, aircraft orders, sales, and route assignments under Fleet, everything else under Routes.
- Baselines unchanged.

## Part 3. How the game works (the game's manual)

*The whole text of docs/HOW_IT_WORKS.md for this build. Its section numbers (1.2, 11.4 ...) are the ones to quote; its links point within this part.*

### 1. One simulated day

Each day of *Next day*, *Next week*, *Next 1st/15th* (to the next 1st or 15th of a month), *Next month* or *N days* runs the same steps, in this order (on the first day of a month the landing-rights draft, 1.3, comes first):

1. **Aircraft move.** Every aircraft lands, turns around and takes off as many times as it can that day (section 2). Each take-off is a departure.
2. **Passengers and cargo are shared out.** The day's travellers on every city pair are divided among that day's departures (sections 4 and 5), and revenue and costs are booked.
3. **Policies decide.** Each airline's standing orders run (section 11). What they choose is queued like a player's action.
4. **Queued player actions are carried out**, such as buying an aircraft, creating a route or changing prices. Actions on an aircraft in the air wait until it lands.
5. **Auctions are settled, and airlines below zero are warned or declared bankrupt.**
6. **The calendar moves on.** On the first day of a month the game records the month's results, moves the business cycle¹, delivers ordered aircraft, charges ownership costs and runs scheduled price optimization.⁵

Time inside a day is kept to the minute. With the weekly split switched on (1.5), steps 1 to 4 run for each airline on its own for a week, and step 5 and the calendar follow at the end of the week.

#### 1.1 New aircraft types and aircraft without a route

Six months before a new aircraft type can be ordered (on 1 July of the year before) and again in the month it can be (January), every airline gets a message with its speed, range and capacity, and the announcement stays at the top of every page for that month.

The top of every page also shows how many of your aircraft have no usable route (none assigned, or taken off their route by the game), and which they are. An aircraft you have just given a route is left out of that count: the change is made at the end of the day, and the Fleet page shows the route it is waiting for.

The Fleet page lists your aircraft without a route first, and its *Note* gives each the best place for it today (with *Route advice* on, 10.15):

- one of your repeating routes that its type can fly, with the profit one more aircraft would add there, or
- a new two-airport route between airports where you hold usable landing rights, with a link to *Routes considered*, where its *Create* button makes it.

The advice counts the aircraft advised before it in the list and those already joining a route today, so three idle aircraft are not all sent to a route with room for two. When no place would earn a profit, the note says so plainly (*No route would earn a profit with it now*) with the least loss, and says whether flying there still beats leaving the aircraft on the ground, where it costs its ownership charge all the same, or gives its sale value. When none of your routes is within the type's range, it says that too. With *Route advice* off, the note says what the aircraft costs on the ground and points to *Try a route*.

The aircraft's Route list opens on the recommended route, with an *Assign* button. *Assign all idle aircraft* places them all at once, never onto a route where one would lose money. An order may name the route its aircraft joins on delivery (10.14).

#### 1.2 Cash below zero

An airline whose cash falls below zero at the end of a day is warned: every airline gets a message, and a red line stays at the top of its pages. It has until the same day three calendar months later to get back above zero, or it goes bankrupt that day. While below zero it can order no aircraft and buy no landing rights.

Every purchase (an aircraft order, landing rights, a refit or an auction bid) is refused at once if the cash left after the purchases already queued that day would not pay for it.⁷

Each time cash goes below zero, even for part of a day, the game records it: a message naming the payment that did it, a GAME line in the log, and a line at the top of the Game page, such as *Cash went below zero on 1 Apr 1949 (-$52,600): income tax $2,911,560*. A dip that the day's ticket sales make up before the day ends is marked ✔ *recovered: no penalty*. Only cash still below zero at the end of a day gets the red ✖ line, which says *bankrupt only if cash stays below zero until the end of* the date three months on. The count of dips (*4 times in this game; the count has no effect*) is for information only: there is no "three strikes" rule.

**Cash available.** The top of every page shows two figures on one line: *Cash in bank* and *Cash available*. Cash available is cash in the bank less the purchases already queued today and the income tax kept back (the tax owed and the tax building up this month, 6.3); it is what may be spent now. Hovering over them gives the breakdown. Bankruptcy goes by the cash in the bank, which a payment draws on; either figure is red when below zero. The reports (such as All airlines) show the cash in the bank. A purchase that would need the tax kept back is refused, with the reason: *not enough cash: $100,000 needed, $62,400 available after today's queued purchases ($0) and income tax kept back $37,600 ($30,100 owed, paid on 15 Jan 1952; $7,500 building up on this month's income)*. While purchases are queued, the small line says so (*$100,000 queued today, paid at end of day*).

**The top bar.** The bar at the top of every page is two boxes. The left box is the game's state: the date (*▷ not started* before the first clock button), *Acting as*, *Cash in bank* and *Cash available* with their line of notes, the world, the way to play, the build, *Link to Start new game* (it opens the Game page's new-game form) and the status line. The right box is the clock buttons, the *Find* box, the text size, the keys, and the page links with the *Utilities* menu. Alerts and the line about a running clock stay below the two boxes, across the page. The parts of the bar keep their widths as the game goes on, so nothing jumps about.

#### 1.3 Landing rights: the monthly draft

Each airline may buy landing rights at one airport per month, and an airport has room for two airlines (the home base for any number). On the first day of each month, before the aircraft move, the airlines take turns buying, in a new random order each month.

- **A human airline** queues its purchase while the game shows the 1st (*Next month* stops there). At its turn the game keeps that purchase if a slot is still free. If an airline earlier in the draft took the last slot, you are told who took it and may buy at another airport later that month.
- **An airline with landing-rights orders in its policy** (*Buy these first*, *Gateways*, *Buy also*, *Expand by range*; section 11) that queued no purchase of its own picks by those orders at its turn, human or computer. Computer airlines pick this way.

The purchases are paid at the end of the day, in draft order. A purchase queued on any other day of the month is made at the end of that day. When any airline made a pick, every airline gets a message with the order and the picks, and the Airports page shows this month's order.

After your purchase of the month, the Airports page keeps its list of airports for sale to look at (only the Buy button is gone until next month), behind a **Show table** button; the page remembers whether you showed it. In a Regional game the list's heading says what limits it, such as *Airports for sale (available to Player 1 in North America, plus the shared ports)*.

A queued purchase that is not made (no slot left, already bought this month, not enough cash, outside the territory, or undone because other airlines took the last slot the same week) shows at the top of every page until you press OK: *Landing rights not bought: LAS on 1 Jan 1947 (no slot left)*. The clock also stops at the end of that day, unless the Game page's box *landing rights you asked for are not bought* is unticked.

The order comes from the game's random seed and the month, so a replayed game repeats it. The seed is chosen on the Game page when a new game starts (10.7). In the Wolfram version, *Run* waits on the 1st for 2.5 seconds (`SelectionDelaySeconds`), and for as long as you are choosing an airport.

#### 1.4 Reading the pages while the clock runs

A clock button (*Next day*, *Next week*, *Next 1st/15th*, *Next month*, *N days*) starts a run that plays in the background. A short run is usually over before the page comes back. During a longer one every page can be opened and read while the clock runs:

- A blue bar under the menu, marked ▶, says *The clock is running*, names the button, gives the date the page shows (the last day finished when it was drawn) and, once a second, where the clock has got to (*The clock is at 12 Mar 1950, day 71 of 366*). *Show the latest day* (key G) draws the page again with the day just finished.
- Reading a page makes the clock wait at the end of the day until the page is drawn. It costs the run a little time and changes nothing in the game.
- *Stop* (key Q), in the clock box under *Play*, ends the run at the end of the day being played; it is always there, and pressed while the clock is stopped it does nothing (*The clock is already stopped.*); the status line says *Clock stopped: you pressed Stop*. When a run ends, the page you are on is drawn again by itself, unless you are typing in a box; then the bar says *The clock has stopped* with a *Show it* button.

**Buttons while the clock runs.** A button that would change the game (buying, ordering, a route, prices, Load, a new game ...) is held: the status line says *Held until the clock stops*, and held buttons are done in the order you pressed them when the run ends; what they answered follows *Then:* in the status line. Another clock button (*Play* again) is ignored: the run goes on as it was, with no message (press Stop first to start another run). Buttons that change only how the pages look (text size, beep, details windows, Acting as, Viewing), *Save*, *Export* and the Policy page's changes are done at once, between two days, and the run goes on.

When a held button is pressed during a long run, a box asks first, *The clock must stop to do this*, with three answers: *Stop after today* (stop at the end of the day being played, then do it), *Wait until the run ends*, or *Cancel* (or Esc). A run that ends with the day being played asks nothing.

**How long a month takes.** At the right end of the status line, ⏱ shows how much wall-clock time the last month took to play (*Mar 1964 took 1 min 11 s of wall-clock time to play.*), counted from the first clock button pressed on the 1st. Each reading also goes into the log as a CLOCK line, followed by a line of what may explain the time: departures, passengers, aircraft, routes, airlines, the policy orders in use, the Python used, the processor cores and the memory used. `python3 tools/month_factors.py saves/AirlineSim_log.txt --fit=departures,passengers,aircraft` fits the month times to those factors (docs/TOOLS.md).

#### 1.5 The weekly split by airline

The weekly split plays the same rules a week at a time, each airline on a processor core of its own. It is a switch on the Game page (*Weekly split*, saved with the game), off unless you tick it; without it every airline plays together, one day at a time, which the C++ engine (19.1) plays fastest. Only Python plays the split: the engine never splits, and goes on day by day in a game saved with the split on. The split is a slightly different game, because an airline does not see its rivals' moves of the week until it ends.

With the split on, the game works out at the start of each week, for every city pair and class, each airline's share of the travellers, from all the airlines' fares, travel times and flights at that moment and the rule passengers use to choose between airlines². Travellers an airline turned away last week for want of seats go to the other airlines this week. Then each airline plays the week on its own, in a process of its own: its aircraft fly, its share of travellers is spread over its departures, its policy runs and its queued actions are done, while the other airlines stand still. At the end of the week the results are put together, and auctions, bankruptcy checks and the month's turn follow. The weeks of a month are days 1-7, 8-14, 15-21, 22-28 and the 29th to the end of the month.

What this changes compared with playing day by day:

- A traveller who finds an airline's flight full moves to another airline only from the next week, and a fare cut or new flights win travellers from the next week.
- Auctions, bankruptcy checks, the Debug checks and the clock's stops act at the end of the week. The landing-rights draft on the 1st is held before the days are shared out, so when it does something a person's airline stops the clock for (landing rights not bought, cash below zero), the split plays only that one day and the clock stops then.
- Orders by several airlines in the same week beyond a type's monthly production keep their delivery month in the order they were placed; the others move to the next month with room. Landing rights bought the same week beyond an airport's two slots go to the first buyers; the others are undone and refunded, with a message.
- New ids made during the week carry the airline's letter (R0012b is a route of the second airline).

The result is the same to the cent on any computer, whatever its number of cores. While traced flights are on (section 8) the game plays one day at a time.

The game watches each airline's process. One that sleeps without using the processor for 20 seconds before finishing its week is stuck: the game ends it, notes it in the log and plays that week again. If it is stuck three times in a row, the game plays that week one day at a time instead, tells you in your messages, and tries the split again the next week. Pages are drawn at once during a week and show the game as it was when the week began.

#### 1.6 A stranded airline

The game calls an airline *stranded* when either is true:

- it has no aircraft, none on order and none being bought today, and its cash is below the price of the cheapest type on sale, so it can never get one; or
- it has aircraft, but none has flown a route for 30 days in a row (counted from the day its first landing rights became usable), and it holds no landing rights still waiting to become usable.

When an airline becomes stranded the game says so once: a message saying why and what to do (buy landing rights it can reach, put an aircraft on a route, or sell one to raise cash), a STRANDED line in the log, and a red ✖ line at the top of its pages; the Game page lists every stranded airline. For a human airline the clock also stops at the end of that day. When the airline flies again, a message says so.

#### 1.7 The fleet check

At the end of each day, after the day's sales, the game counts the aircraft each airline owns. When an airline owns more than the fleet limit (*MaxFleetSize*, 100; a game with no limit is never checked), something has gone wrong, and the game:

- **warns:** a message, and a red ✖ line on the Game page and at the top of the airline's pages until the fleet is back at the limit (the clock is not stopped);
- **saves a diagnosis:** *saves/FleetCheck\_YYYY\_MM\_DD\_P1.zip*, with the game saved that day, how each aircraft came into the fleet, the policy's pending replacements and two months of the decision log and messages, to send to Claude so the cause can be found;
- **sells down:** once a month the weakest aircraft is sold (the lowest profit last month, counting its share of its route's connecting revenue, as Trim losers judges, 11.25), until the fleet is back at the limit. Each sale has a message and a decision-log entry (*Fleet check*).

A normal replacement never sets off the check: a new aircraft is delivered at the end of a month's last day, and the aircraft it replaces is sold the next day (or when it lands). The fleet limit counts orders when buying; the check counts only the aircraft owned.

#### 1.8 Used aircraft and airlines that have stopped

**Used aircraft.** With *Used aircraft* ticked on the Game page (on in new games; `UsedAircraft` in data/config.json), an aircraft an airline sells goes to the bank, which offers it for sale for 12 months (`Months`) at the price it paid for it, its sale value. That covers every sale: by hand, by a policy (Trim losers, Replace, the fleet check) and the aircraft seized when an airline goes bankrupt or is closed. The aircraft keeps its age (the date it was first delivered), its cabin layout and its price when new. An aircraft worth nothing when sold, at the end of its useful life, is scrapped instead, and so is one not bought in its 12 months (on the 1st of the month after the last one).

The Fleet page lists the offers, cheapest first, above *Your aircraft*: the type, its age, the useful life it has left, its seats, its price, the price of a new one this year and who sold it. *Buy* queues the purchase, which is refused when the fleet is at its limit, when cash is below zero or when cash available does not pay for it. It is paid at the end of the day and the aircraft waits without a route at your home base the next morning, with a new id. When two airlines ask for the same aircraft the same day, the first to ask gets it and the other is told. Its sale value goes by its age, as any aircraft's; for taxes it is written off from what you paid over the useful life it has left (6.2).

A policy buys a used aircraft only when its airline has no aircraft and none on order, and Spend (11.6) finds no new type to buy: of the offers it can pay for, the one that would add the most profit, as Choose judges a type (11.8), with no wait for delivery. It buys none that would add nothing and none its own airline sold. An airline that has aircraft buys used ones only by hand, so airlines do not sell their old aircraft to the bank and buy each other's back.

With the switch off a sold aircraft leaves the game, and an old save without the setting plays that way.

**An airline that has stopped.** With *Close stopped airlines* ticked on the Game page (on in new games; `CloseIdle`), an airline that has had no aircraft for 12 months (`Months`), has none on order and has a net worth no higher than 12 months before is checked on the 1st of each month. A computer airline is closed: its cash is paid out to its owners, its routes and queued actions end, and its landing slots go to auction as a bankrupt airline's do (11.27; in Classic they are free again at once). Every airline gets a message (*Computer 1 is CLOSED: it has had no aircraft for 12 months and its net worth has not grown*), and the reports mark it *closed*. A human airline is not closed: it gets a message once a year saying so, with the way back (buy an aircraft, new or used). An airline counts from the months it has already played, so in a game loaded from a save, an airline that stopped a year ago is closed on the next 1st.

### 2. How aircraft move

An aircraft takes off on its next leg the moment it is allowed to; there is no timetable.

#### 2.1 Routes

A route is a list of 2 to 8 airports.

- A **periodic** route repeats for ever. NYC-DFW-SFO-DFW is flown NYC, DFW, SFO, DFW, NYC, DFW and so on.
- A **finite** route is flown once. The aircraft then waits, idle, at the last airport for a new route.

An aircraft joins its route at the airport where it stands when it is assigned, wherever that airport is in the route's list, and flies on to the next stop. If the airport appears twice (DFW in NYC-DFW-SFO-DFW), it joins at the first appearance. A route with a leg longer than the aircraft's range is refused.

#### 2.2 Changing an aircraft's route

An aircraft already flying a route is not teleported:

- if it is at an airport of the new route, it changes there at once;
- otherwise it flies on along its old route to the first airport of the new route it reaches, and changes there. On the way it sells no new tickets; the passengers already on board fly on to their stops;
- if the old route never reaches the new one, the aircraft flies on to the start of its old route (the end, for a finite route), stops there, and you are told it needs a new route through that airport;
- for an aircraft in the air, all of this counts from the airport where it lands.

When it changes route, anyone on board whose stop the new route does not reach has to leave the aircraft where it is, and the airline **refunds their whole fare**. The same happens when an aircraft is taken off its route with passengers on board.

The aircraft's window lists every route within its range, each with its route id first ("R0003 DTT-NYC: DTT-NYC (repeat)"). For a route it cannot reach along its old one, the list shows the repositioning flight that takes it there and its cost. *Assign route* then makes that flight first, over one or more legs, selling tickets to its stops, and the aircraft joins the route when it arrives (11.15). This works while the aircraft is flying another route too: it finishes its leg first.

#### 2.3 When an aircraft leaves

All of these must be true:

- **It is ready:** it landed at least `TurnaroundHours` (3 h) earlier.
- **The airport is open:** no departures during the curfew, from `CurfewStartHour` to `CurfewEndHour` (midnight to 06:00). An aircraft ready at 02:00 leaves at 06:00.
- **The crew can still fly today:** at most `MaxBlockHoursPerDay` (10) block hours per day. If the next leg would go over, the aircraft waits for the next morning. A leg longer than 10 hours is still flown when it is the first of the day.

When several aircraft on the ground are ready at the same moment, the one that has flown fewer block hours today goes first.

#### 2.4 Block time

Block time = miles ÷ cruise speed + `TaxiHours` (0.25 h). Speeds are real cruise speeds, for example 215 mph for a DC-4 and 485 mph for a B737.

#### 2.5 Several aircraft on one route

Unless the route spaces them (2.6), several aircraft on one route are not spaced out:

- if they start at the same airport on the same day, they fly together for ever, leaving within minutes of each other;
- if they are bought or assigned on different days, they settle into different phases of the route, and they can drift as curfews and the daily limit push legs to the next morning.

Section 4 explains why this matters for how full each one is.

#### 2.6 Even spacing

With *Space aircraft evenly* ticked (on for new routes; choose the route on the Routes page to change it), an aircraft ready to leave a stop of the route also waits until the route's last departure from that stop by another aircraft left at least one *gap* ago.

**The gap** is one trip around the route as the game really flies it, shared among the route's aircraft. The trip counts the block time of every leg, `TurnaroundHours` at each stop, the curfew nights and the daily limit on block hours. The gap is counted in operating hours (outside the curfew) and is never shorter than the bare trip shared among the aircraft. Some examples:

- Four DC-3s on New York to Chicago, a round trip a day: they leave New York at 06:00, 10:30, 15:00 and 19:30, sharing the day's 18 operating hours.
- Four DC-4s on New York to San Juan (7.5 hours a leg, one leg a day, a two-day round trip): two leave each end every day, at 06:00 and 15:00.
- Three DC-3s on NYC-PIT (two round trips per day each): they leave each airport 3 h 20 min apart.

A route that calls at an airport twice in one trip, such as ATL-NYC-BOS-NYC, counts those as two stops, each with its own departures. On a route flown by more than one type, each type is spaced among its own aircraft by its own trip: a DC-3 waits only for the route's other DC-3s. An aircraft leaving the route for another is not held back by the spacing.

All the aircraft of a spaced route move through the day together, in time order, so no aircraft is kept on the ground for good. On a long route each aircraft waits once to get into place and then keeps it, apart from small drifts caused by curfews and the daily limit. On a short route the curfew makes the aircraft queue again every morning, and some of them may fly one leg less per day. Spacing also costs some flying in the first days, while the aircraft wait.

#### 2.7 Actions on aircraft

Assigning or removing a route, refitting or selling (in the aircraft's own window: click its id on the Fleet page) takes effect at the end of the day if the aircraft is on the ground, or when it next lands. A refit takes it out of service for `RefitMonths` (1).

The aircraft's window also shows:

- **What it cost:** the price paid beside the sale value now, and the day it was ordered and the day it was delivered beside its age. An aircraft of the starting fleet was not bought; the window says so and gives the new price of its year, which its depreciation and sale value count.
- **How the type performs:** its role (short or long haul, which Mix and Replace same\_role go by), range, speed, capacity in units, the new price now, the years it is on sale, the wait for delivery, its useful life and the years this aircraft has left, and its costs at this year's prices: a flying hour, a departure, ownership per month and handling a passenger. A small table gives the block hours, the cost and the cost per seat of a 500-mile leg and of a leg as long as its range, with the most such legs it can fly a day.
- **This aircraft's results:** its departures, passengers, load factor, revenue, cost (ownership included) and profit last month and over the last 12 months.

#### 2.8 Departures per week (the timetable cap)

A repeating route has a setting *Departures per week* (Routes page, choose the route):

- **all** (the default): the aircraft fly as many trips as they can;
- **a number**, such as 3: at most that many trips around the route a week, spread evenly. An aircraft about to start a trip from the route's first stop waits until 7 ÷ the number days after the route's last trip began. On a route A-B, 3 means three departures per week each way;
- **auto**: the number with the best projected profit (10.1), worked out again on the 1st of each month among 1 to 14, 21, 28 and so on up to what the aircraft can fly, and all. If every number loses money, the route flies once a week and is flagged with a message and a warning beside the setting. A route that Serve keeps to a city (11.29) is then left to Serve's money guard; any other losing route is left to Trim losers (11.25).

Fewer departures save flying cost and departure fees, and since travellers wait for the next flight (4.1), each departure carries more of them. The aircraft still cost their ownership while they wait. The route's projections count the capped departures. A route flown once (Finite) has no cap.

### 3. Seats and cargo space

Each aircraft type has a capacity in units, and the cabin split divides those units into first-class seats, economy seats and cargo space. The split is three whole percentages adding up to 100, such as 15/85/0. On the Fleet page and in an aircraft's window the three are number boxes, and a note beside them says when they do not add up to 100. A cabin layout study sets each airline's default split every 1 January and 1 July, unless the airline turns the studies off on the Routes page (10.11).

| Space | Units each |
| --- | --- |
| First-class seat | 2 |
| Economy seat | 1 |
| Cargo, per 100 kg | 1 |

For example, a DC-4 has 86 units (its high-density layout). With a 10/80/10 split it carries 4 first-class seats, 70 economy seats and 8 cargo units (800 kg). The DC-3 has 32 units and the DC-6, sold from 1948, has 88.

#### 3.1 Cargo

Cargo works exactly like a third class of passenger. It has its own demand and reference fare¹ on every city pair and its own price on every leg. It also uses the same through and connecting tickets, seat values⁴ and settlement rules. Everything below about passengers applies to cargo too.

### 4. Who flies on which departure

A day's travellers on a city pair are shared among the departures that leave that day. Travellers on a day with no departure on their pair wait for the next one, for up to a week, fewer of them the longer they would wait (4.1). Every city pair also has an offer from *Other Airlines*, the airlines that are not in the game: the travellers who choose it are lost to the game's airlines (section 14). With the weekly split (1.5) the travellers are first shared among the airlines once a week, and each airline's share is then shared among its own departures as below.

#### 4.1 The day's travellers

For every directed city pair (NYC to DFW is separate from DFW to NYC), the demand model¹ gives a monthly number of potential travellers in each class. A day gets 1/(days in the month) of it.

**Travellers wait for the next flight.** A departure also carries the travellers of the days since the last departure on its pair, who waited for it. A day's wait costs a traveller as much as 24 hours of a slower trip (*WaitCostPerHour*, 0.02 of the reference fare an hour, the same as the time cost of a connection, 5.3), so of the travellers who would wait w days, a share e^(−0.48 w) still fly: about 62% of those who would wait a day, 38% two days, 24% three days. They wait at most *WaitingDays* (7) days, the day of the flight counted. So a departure carries:

| Days since the last departure on the pair | Days of travellers it carries |
| ---: | ---: |
| 1 (a daily service) | 1.00 |
| 2 | 1.62 |
| 3 | 2.00 |
| 4 | 2.24 |
| 7 (once a week) | 2.53 |

Played day by day, the travellers take the next departure of any airline on the pair. Under the weekly split, where they have already been shared among the airlines, each airline's travellers wait for its own next departure. Both settings are in *data/config.json*, Demand: *WaitingDays* 1 turns waiting off.

#### 4.2 Equal shares for the day's departures

Every departure that sells the city pair that day is offered an equal share of those travellers, whether it sells the pair directly, as a through ticket or as a connecting ticket. Passengers then choose between the offers that have a seat to sell, by fare, travel time and flight frequency². This is why aircraft on the same route can have very different load factors:

- on a day when one aircraft is the only departure on a pair, it is offered the whole day's travellers;
- on a day when three aircraft leave, they split the same number three ways;
- so an aircraft that is out of step with the others can fill up, while three that fly together share the rest.

A busy route usually does better with its aircraft spread evenly around the route (tick *Space aircraft evenly*, 2.6) than bunched together. Flight traces (section 8) show this directly.

#### 4.3 Rounds within a day

An aircraft can fly several legs a day, and who boards a later leg depends on who stayed on board from an earlier one. So the day is settled in rounds. Round 1 is every aircraft's first departure of the day, round 2 every aircraft's second, and so on. Each round gets the part of each pair's daily travellers that matches its share of that day's departures on the pair.

**Same-day rebooking.** After the day's rounds, travellers on a pair who found no seat at a fare they would pay are offered the free seats of that day's nonstop departures on the pair, whichever round they flew in, and choose among them by fare. Those who fly count as passengers *from full flights* in the demand report (section 9); the rest are lost. This keeps a lone flight beside a rival's many full ones from flying half empty. Config `Demand.SameDayRebooking` (true) switches it.

#### 4.4 Who gets the seats within a round

This depends on the year:

- **Until deregulation (1978): first come, first served.** Local, through and connecting passengers share a departure's seats in proportion to how many of them want those seats, whatever their trip and fare, as airlines sold seats before yield management. The game first works out what each offer would sell if it had all the departure's free seats (and, for a connecting ticket, all the onward seats) to itself, then gives each offer that share of the seats, and the passengers choose⁴.
- **From deregulation (`SeatValuesFromYear`, 1978): seat values.** City pairs are filled from the highest reference fare down, so long through journeys come first, the way an airline's seat-inventory system would favour them. They get those seats only if they pay at least what the seats would earn from local passengers (the seat value⁴).

#### 4.5 Express routes

A route of three or more airports can be marked *Express* on its card on the Routes page (and new lines of the policy can be made express, section 11). On an express route's departures the passengers going furthest along the route (the trips with the most legs on board, such as BOS-LAX on BOS-CHI-DFW-DEN-LAX) get seats first, up to the seats free; everyone else shares what is left, first come, first served. It matters until 1978: from then on seat values fill the longest trips first anyway.

#### 4.6 Groups, not individuals

The game moves groups, not people. For example, "12.4 economy passengers from ATL to SFO who boarded AC0003 on 9 Feb" is one group. The numbers are averages and often fractional.

### 5. Three kinds of ticket

A passenger either flies one leg, stays on board through stops on one aircraft, or changes planes once on the same airline.³ No one-way trip visits the same airport twice.

#### 5.1 Local

One leg, from where the aircraft is to its next stop.

#### 5.2 Through (stay on board)

On a multi-stop route, such as New York to Paris on New York-Nuuk-Paris:

- at most `MaxLegs` (4) legs, at most `MaxJourneyHours` (48 h) from first take-off to last landing, counting 3 h on the ground at each stop, and at most 1.5 × the nonstop miles (`MaxCircuity`), so a long detour is not sold³;
- passengers count each hour beyond a nonstop flight as a cost (`TimeCostPerHour`, 2% of the reference fare), so slow itineraries sell less²;
- the passenger keeps the seat on every leg ridden. The fare is split over the legs by miles and booked as each leg is flown; handling is charged once, at boarding;
- if the aircraft changes route and no longer goes where they are going, they leave it where it is and their whole fare is refunded (section 2).

#### 5.3 Connecting (change planes)

With `ChangePlanes` on, an airline sells tickets that change planes once at a hub, between two of its own routes (ATL-DFW on one aircraft, DFW-SFO on another). The whole trip, as actually flown, may cover at most 1.5 × the nonstop miles, so New York to Philadelphia is not sold via Atlanta.³

- **A seat held on a same-day flight (build 103, `HoldOnwardSeat`, on in a new game).** The ticket is sold only with a seat held on a particular onward departure from the hub **the same day**, leaving at least `MinConnectHours` (1 h) after the first flight lands. With no such departure that day, the connection is not offered that day. The traveller's choice counts the actual wait for the first onward flight with a free seat. Held seats board first when the onward flight leaves, so no connecting passenger is turned away at the hub and nobody misses a connection. A through ticket also needs a free seat on each later leg it rides.
- With `HoldOnwardSeat` off (a game saved before build 103), the rules below apply. The ticket is sold on the first flight only while there are onward seats: the airline's average daily seats from the hub to the destination, less the passengers already waiting there for it.
- At the hub (with `HoldOnwardSeat` off) they wait, and take the airline's **first** departure to their destination that leaves between `MinConnectHours` (1 h) and `MaxConnectHours` (48 h) after they landed, has room, and does not go back through the airport where the trip began. They board **before** anyone else buys a seat, longest-waiting first.
- Anyone still waiting after 48 hours has missed the connection: they are lost and the fare of their first flight is refunded.
- The fare is split by miles: the first leg's share is booked on the first flight, the rest when they fly on.

Connecting passengers therefore go to whichever aircraft leaves the hub first in their window. That is another way two aircraft on one route can differ: one whose departures from the hub come shortly after the feeder flights land collects most of them.

### 6. Money on each flight

Every departure books its revenue and three costs at the moment it leaves.⁶

| Item | What it is |
| --- | --- |
| Revenue | fares of everyone on board for this leg; through and connecting fares count only this leg's share |
| Flying cost | block hours × the type's hourly cost (crew, fuel, maintenance); its fuel part follows the historical price of fuel, and crew and maintenance follow the consumer price index and the aircraft's age (section 20) |
| Departure fee | landing and ground charges |
| Handling | per passenger or 100 kg of cargo boarding here |
| Mail pay | earned, not paid: the aircraft-miles of the leg × the year's mail pay (Economy MailPay; 6.8 cents per aircraft-mile in 1946, 9.1 in 1947, 17.5 in 1948, 16.7 in 1949, 17.2 in 1950, 13.9 in 1951, 12.7 in 1952, 12.3 in 1953, 11.8 in 1954, 8.9 in 1955, 9.6 in 1956, 9.4 in 1957, 10.4 in 1958, 11.3 in 1959, 13.8 in 1960, then year by year to 21.7 in 2025 (BUSINESS_RULES); held after 2025). A repositioning flight earns none |

Ownership cost (insurance and overhead, 0.5% of the aircraft's price per month) is charged on the first day of each month, not per flight. In the statistics a flight's cost is kept net of its mail pay, with the mail pay beside it; the reports show revenue with mail pay and costs before it, so the profit is the same either way. Every estimate (Try a route, the Route outlook, the policies, the computers, Other Airlines and Flow mode) counts the mail pay of the departures it plans. With *Taxes and depreciation* on, each aircraft also depreciates and the airline pays income tax (6.2).

#### 6.1 Whole cents

Each flight's revenue and costs, refunds and ownership costs are rounded to the cent before they move cash, and the statistics and the demand table keep their figures to the cent (passengers to the hundredth). So cash and the statements agree exactly, and a game played straight through holds the same numbers as the same game saved and loaded on the way (the tests check both).

#### 6.2 Depreciation and income tax

With **Taxes and depreciation** ticked on the Game page (on in new games):

- **Depreciation.** Each aircraft loses what was paid for it in equal monthly parts over its type's useful life: DC-3 30 years; DC-4, DC-6, Viscount and Electra 20; the jets 25 (`UsefulLife` in data/aircraft.json). It is booked on the 1st with the ownership cost and moves no cash. The sale value of an aircraft, and the refund for a cancelled order, follow the same life, with the switch off too.
- **Taxable income.** Each month: operating profit (revenue less the costs paid in cash), less depreciation, less landing rights and slots bought (expensed in the month they are bought; slots sold count as income), less cabin refits, plus the gain on an aircraft sold over its book value (a sale below book value counts as a loss). Book value is the price paid less the depreciation so far. A used aircraft (1.8) is written off from what its buyer paid, over the useful life it has left.
- **Losses.** Within a year a month's loss is set against the later months' profits before any tax is due. What is left at the end of the year is settled by the annual return (below).
- **Rate.** The US federal corporate top rate of the year: 38% in 1946-49, 42% in 1950, 50.75% in 1951, 52% in 1952-63, 50% in 1964, 48% in 1965-67, 52.8% in 1968-69, 49.2% in 1970, 48% in 1971-78, 46% in 1979-86, 40% in 1987, 34% in 1988-92, 35% in 1993-2017 and 21% from 2018 (`Taxes.IncomeTaxRates` in data/config.json).
- **Paying.** The tax is owed at the end of each month: net worth counts it, and the policy does not spend it. It is paid in cash on the 15th of January, April, July and October, the dates of US quarterly estimated tax; the month's cash table shows *Income tax paid (the quarter's)*, and a message says how much.
- **The annual return.** On 15 April each airline's return for the year before is settled. The year's taxable income is its months' taxable income added up, less losses carried in from earlier years (the oldest first); the tax is the year's rate on that, less the amounts already paid. A losing year's loss is first carried back against the taxable income of earlier years, the earliest first, and the tax paid on it is refunded at those years' rates; what is left is carried forward and expires if not used in time. How far back and forward follows the US law of the loss year: 2 years back and 2 forward from 1942; 1 and 5 from 1950; 2 and 5 from 1954; 3 and 5 from 1958; 3 and 7 from 1976; 3 and 15 from 1981; 2 and 20 from 1998; from 2018 none back and forward without limit (`Taxes.LossCarry` in data/config.json). The difference is paid or refunded at once (*IncomeTax* in the ledger) and a message gives the figures. For example, an airline that paid $38,000 on $100,000 in 1946 and lost $180,000 in 1947 gets the $38,000 back on 15 April 1948; the other $80,000 is carried forward to 1948 and 1949 and expires after that.
- **Where to see it.** The monthly statement has a Depreciation column by aircraft and a table *Depreciation and income tax*: operating profit, depreciation, profit before tax, the items above, taxable income, losses used, the tax and the profit after tax, with the losses still to carry forward and the tax owed now. The statement for April also has *Income tax return for* the year before, with every figure of the return.

Operating profit everywhere else (the reports, and the policy's profit\_12\_months and profit\_last\_month) is revenue less the costs paid in cash, before depreciation and tax. There is no interest on cash and there are no loans.

#### 6.3 The tax building up, and a payment that bounces

The policy keeps back not only the tax owed but also the tax building up this month: the month's operating profit so far, less the days' share of depreciation, plus the month's taxed items (landing rights, slots, refits, gains on sales), at the year's rate. So a quarter's payment day does not find the cash spent. The Reserve keeps back the rest (months=0.75 is plenty for most games).

A tax payment the cash does not cover bounces. The IRS charges a penalty of 2% of a payment of $1,250 or more that is returned unpaid (Internal Revenue Code section 6657); the game charges it at once (*TaxPenalty* in the ledger; `Taxes.BouncePenalty` and `Taxes.BounceMinimum` in data/config.json) and says so in a message.

#### 6.4 How faithful the accounting is

AirlineSim keeps each airline's books the way a real US airline of its year had to, not with a single money counter:

- **Every cent accounted for.** Each flight's revenue and costs are kept in whole cents, and the month's cash statement reconciles to the cent with the ledger; the Debug checks prove it every day.
- **Depreciation by useful life,** with book value, gains and losses on sales and the refund for a cancelled order all following it.
- **Income tax at the rate of the year,** worked out every month, paid quarterly, with an annual return that carries losses back and forward under the law of the loss year.
- **Tax owed counted in net worth,** and kept back from what the policy may spend.
- **The IRS penalty on a bounced tax payment**, and every dip below zero recorded with the payment that caused it.

So profit before and after tax, net worth and cash read like an airline's annual report, and a policy that forgets about taxes pays for it the way a real airline would.

### 7. Where to see this in the reports

The standard reports add things up; the Tracking page breaks them down flight by flight. Holding the mouse over a column heading explains the column, and the Reports page describes the chosen report under its menu. This section goes through the pages one by one: what you learn on each, and how to use it.

#### 7.1 Monthly statement

**What you learn:** how each aircraft did last month and what the airline earned and paid.

- One line per aircraft: flights, hours, passengers, load factor, revenue and costs.
- With taxes on, each aircraft's depreciation and the month's income tax (6.2); in April also the income tax return for the year before.

#### 7.2 Airlines page

**What you learn:** what your airline owns and where every airline flies.

- Your own airline: its fleet, orders, airports and routes, its airports in three rows: *in use* (on one of its routes now), *not in use but usable*, and *not yet usable* (with the date they become usable).
- Another airline (since build 104b, Classic and the Enhanced Game): only what it flies: its aircraft on routes, the routes with aircraft on them and their fares, and the airports those routes serve. Its idle aircraft, orders, unused or waiting landing rights and routes still to start are not shown; nor are they on the Map, and the Airports page names it as a holder only where it flies (elsewhere *another airline*). In *All airlines* (Reports) its cash, orders, waiting airports and the parts of its net worth show a dash; its net worth, the score, is shown. The Game Admin and the Analytical Tool see everything.
- In a Regional game (section 13), also its territory, home base and service score.

#### 7.3 Airports page

**What you learn:** which airports you can buy landing rights at, and which you hold.

- Two lists, *Airports for sale* and *Your airports*, each with its own *Sort by* box: city name, airport code, expected growth, distance, or the rights price (for sale) or the price paid and the date usable (yours).
- *Distances on this page from* sets the airport that the *Miles from* column is measured from; the column's heading names it (*Miles from ATL*).
- After your purchase of the month the list for sale stays to look at, behind a *Show table* button (1.3).

#### 7.4 Fleet page

**What you learn:** your aircraft, what each is doing, and your orders.

- **Put an aircraft to work.** Click its *Route* box and pick one of your routes. An aircraft without a route has the recommended route first, marked ★ with its expected profit per month, and an *Assign* button (1.1). Changes are made at the end of the day; until then the row shows the change waiting, such as *none → R9: BOS-NYC (repeat) at the end of today* (or *when it lands*), with *Cancel*.
- **One aircraft in detail.** Click its id to open its window, where you can change its route or cabin, or sell it (2.7).
- **Used aircraft.** With *Used aircraft* on, the aircraft other airlines sold are offered above *Your aircraft*, each with its age, the life it has left, its price and the price of a new one, and a *Buy* button (1.8).
- **Order aircraft.** The list of types shows when an order placed now would arrive. If your cash does not cover the price, the game tells you how much is missing. If the new aircraft, on its best city pair, would likely lose more than your cash could carry for three months, it asks you to confirm.⁷
- **Replace an old aircraft.** Name it in *To replace*: when the new one arrives it takes over the old one's route and the old one is sold. Such an order may go over the fleet limit.
- **Orders.** *On order* lists each order, what it replaces, and what it would refund if you cancelled it. Above it you see what the fleet will be once everything is delivered, against the limit.

#### 7.5 Routes page and Route outlook

**What you learn:** what each route earns, what a new route would earn, and how to change your routes.

- **Route outlook** (shown when you press *Show the Route outlook*; worked out beside the game, see below): for each route, the projected profit per month, last month's profit, the best share of your fleet, the most aircraft still in profit, and the other airlines' aircraft on it (10.1). Its **Explanation** button opens a box explaining the columns; the box can be dragged and stays open while you work. Under the button a link opens the Route outlook on the Dashboard in a window of its own (7.11), where it is worked out once a month without the clock waiting for it.
- **The outlook is worked out beside the game.** Neither the page nor the clock waits for it: a helper program, running beside the game at the lowest priority, works it out from a copy of the game, and the page draws itself again, in the same place, when it is ready (about 10 seconds for 21 routes). After a change (a route created, an aircraft moved, any button), the page comes back at once with the last outlook, marked *from before your last change*, until the new one is ready. While you type or choose on the page it waits for you before drawing itself again.
- **Try a route:** type the stops as codes or names, such as ATL-CHI-DEN-CHI or Atlanta, New York, Boston (a repeating route flies back to its first stop, so write out a line out and back). For each type on sale that can fly the longest leg it gives the profit per month with the number of aircraft that earns most, the revenue, the passengers, the profit with one aircraft and the price, best first. Type one of your own route ids, such as R0108a, to try that route as it flies now against each type on sale. It notes the stops where you hold no usable landing rights, names a leg too long for every type on sale (with the fix when it is the leg back to the first stop), and creates nothing.
- **Changing a route:** choose the route to rename it, set *Departures per week* (2.8), *Space aircraft evenly* (2.6) and *Express* (4.5), edit its fares, or optimize its prices now.
- **Market study** at the end of the page (10.11). The table of connecting tickets (5.3) is under a *Connecting tickets* tick box.

#### 7.6 Routes report

**What you learn:** how every route did, and why the policy keeps it.

- One line per route, with *LF*, the whole route's load factor (a first-class seat counts two units), and an *Aircraft* column counting the aircraft on it now.
- Three columns show why *Trim losers* keeps a route: *Connecting revenue* (the passengers it feeds to your other routes, 11.25), *Profit with connecting* and *Trim losers* (what it sees on the 1st).
- Double-click a route, or click its details link, to open its details window: its legs (both directions together), load factor by class, the passengers who changed planes, *Demand by trip* (section 9), and *Aircraft on this route now* with each one's type, age, date joined, last month's results and sale value. Each id opens the aircraft's window.

#### 7.7 Reports: Routes considered

**What you learn:** where your aircraft could earn most, and what your policy weighed.

- **Try a route** (7.5), with a column of connecting passengers.
- **Best new routes between your airports:** press *Work them out*. Every pair of airports where you hold usable landing rights and fly no leg yet is ranked by a quick estimate (one aircraft of the best type); the best 20 are then valued with the full estimate a policy uses, for each type on sale, adding aircraft one at a time while one more adds profit (up to 12). The *Type* box limits the table to one type (*DC-3 only*). Each row has a **Create** button that makes that route at the end of the day, priced at its estimate's fares; it buys and assigns no aircraft. A route you try while the table is shown is marked *▶ tried* in it, or added as an extra row with the place its profit would give it (*would be 7th of 21*) and why it is not among the 20.
- **What your policy weighed this month:** the decision log's entries that chose routes or places for aircraft, each with its runners-up.

#### 7.8 Reports: Other Airlines

**What you learn:** how you are doing against the airlines outside the game.

For each market you sold last month: your travellers, the travellers who chose Other Airlines, your share of the two, and the seats per month Other Airlines offers there now (section 14).

#### 7.9 Aircraft report

**What you learn:** every aircraft's results, including those sold or seized.

The id of an aircraft you still own opens its window, and its route opens the route's details window. A bankrupt airline's monthly statement opens on its last active month.

#### 7.10 Map

**What you learn:** where every airline flies and how big each city's market is.

- **Routes.** A solid line is a route with aircraft on it; a dotted line has none. Each airline has its own symbol, drawn on its routes and its airports: × Player 1, △ Player 2, + Player 3, ▽ Player 4. With one airline shown, the number of its aircraft on each leg is drawn too.
- **Airports.** A small black circle means rights there are usable; grey means they are bought but not yet usable; a dotted circle is an airport not open yet (Brasilia before 1960). Point at an airport to see who holds rights there, its market, its people and its income. In a Regional game each shared port has a bold black ring.
- **Market size.** With *Show size* ticked, a shaded circle around each airport grows with its market (people times income per head). The legend's circle is the market of a city of one million people at 1946 US income; *Map.CircleSize* on the Settings page sets the scale.
- **Moving around.** Turn the mouse wheel to zoom and drag to pan, or use the + − and arrow buttons and keys, and *World* to go back. *Region* jumps to a part of the world, or to *Within N miles of* a city, drawn as a dashed circle.
- **What to draw.** Route names, aircraft counts and airport labels can be ticked on or off. *Highlight route* picks out one route; *Aircraft* shows only the routes flown by one type or by short- or long-haul types. The filter of the routes table under the map filters the map too.
- **Flow mode.** *Traveller paths* draws where the travellers on one leg started and where they were going (section 17).
- *Map size on the screen* makes the map smaller, larger or fit the window; in a Dashboard panel, the map keeps its own size, apart from the Map page's, and fits the panel by itself, below the map's controls, which stay in view (make the panel taller for a larger map).
- **Routes table.** Under the map, every route shown, with *Load factor last month* for your own routes (all legs, both ways; *not flown last month* when it did not fly). Other airlines' load factors are not public, so their boxes are empty. In a Dashboard panel the table is folded behind a *Routes table* button, which remembers whether it is open.

Your choices are kept while you play, and a clock run or redraw does not move the page.

#### 7.11 Dashboard

**What you learn:** several pages at a glance while the clock runs.

Put any pages and reports side by side as panels. They are all drawn again together as the clock runs: every N seconds, or every game day, week, month or year.

**In its own window.** *Open in its own window* (on the Dashboard) opens the Dashboard in a separate browser window, and pressing it again brings that window to the front instead of opening another. It goes on while you use the game's pages in the first window: for example the Route outlook in view while you assign aircraft on the Fleet page. In the Dashboard's window, a page button (or a page's key, a page found with Find, or a link in a panel) shows that page in the game's window and brings it to the front; and while the Dashboard's window is open, the game's *Dashboard* button brings it to the front instead of showing the Dashboard a second time. Both windows follow the one clock: when the clock starts or a day is played in one window, the other is drawn again (in its place), or, while you type in a box there, it says the game has moved on, with a *Show it* button.

**Each panel's schedule.** Each panel has its own *as the dashboard*, *every game day*, *week*, *month*, *year* or *every settling* box; *as the dashboard* follows the bar's choice.

**The Route outlook panel.** *Route outlook (worked out once a month; the clock does not wait)* in *Add a panel* shows the Route outlook alone, drawn again every game month. The game never waits for it: on the first visit in a month the game hands a copy of itself, made in memory in a fraction of a second, to a helper program that runs beside it at the lowest priority (on Windows, Linux and macOS alike), and the helper works the outlook out while the clock goes on. Until it is ready the panel shows the last one, with the date of the game it was worked out from, and a line saying the new one is being worked out; the panel looks again every few seconds. A month takes less time to play at full speed than the outlook takes to work out (about 10 seconds for 21 routes), so with the clock running fast the panel shows an outlook a few game months old; the helper finishes the outlook it is working on before it takes the newest month. Routes and aircraft changed in the other window appear in the next month's outlook, or at once in the Routes page's own outlook. The figures are those of the Routes page's outlook for the same day.

**Panels drawn from the monthly save.** While the clock runs, the Map, Reports and Compare panels are drawn from the game's latest monthly save (made on the 1st of every month, section 10.3) by a second helper program, which runs beside the game at the lowest priority on Windows, Linux and macOS alike. The helper reads each new save once, in a few seconds and away from the clock, and draws the panels from it. So a panel never waits for a game day to end, and the clock never waits for a panel. Such a panel shows the game as of the 1st of the month: *as of* above the panel gives that date. The top bar keeps the game's own date; its *Cash in bank* and *Cash available* while the clock runs are those of the same monthly save (when the run started, until the first one), and the line under them says *as of* that date. They are exact again when the clock stops. While the helper reads a new save, the panels it drew from the month before stay as they are. The game itself draws a panel, as of the current day, in five cases: the run's first month after a new game or a load (no save of this game exists yet), when the automatic save is switched off, while the clock is stopped, for every other page (their buttons act on the game as it is now), and for the Route studies report. The helper holds a copy of the game: about 1.2 GB of memory at its peak for a 1990 game with three airlines at the 100-aircraft fleet limit. On the Dashboard the ▶ bar gives no date of its own while the clock runs, since its panels are drawn again as the game goes on: it says that each panel gives the date it shows, and where the clock has got to.

A panel you are using is left alone: while one of its lists is open, while you type in it, and for 8 seconds after you click, scroll or choose in it, the redraw skips it, so a Region or a filter can be changed with the clock running. On a Map panel, as on the Map page, a changed setting (Region, Show, labels, sizes, Highlight route, Aircraft, traveller paths, flows) draws the map at once, in place, as zooming does; *Draw map* is no longer needed. *Update* redraws every panel at once. *Taller* and *Shorter* change a panel's height (dragging its corner does too), and the heights are kept with the layout.

#### 7.12 Policy page and Tracking page

- **Policy page:** your standing orders, the proposals waiting for your OK, and the decision log with the reason for each action (section 11).
- **Tracking page:** flight traces and sample travellers (section 8).

#### 7.13 The analysis record and the Compare page

While the analysis record is on, the game writes down at the end of each month, for every airline:

- money: cash, net worth, revenue, cost, profit, passengers and load factor;
- fleet and buying: aircraft by type, aircraft on order, airports held, aircraft ordered, delivered and sold, and landing rights bought;
- each aircraft type: the aircraft that flew, departures, passengers, revenue, cost (its fixed costs counted) and profit;
- each route flown: its airports, miles, aircraft by type, departures, passengers, revenue, cost, profit, and the connecting revenue it brings to the airline's other flights (11.25);
- the policy as written, kept each time it changes.

The record is saved with the game. It only reads the game, so turning it on or off changes nothing in play. **The switch** is on the Game page beside *Start a new game*, on by default. Beside it the game says what the record costs in this game, such as *24 months recorded: about 91 KB of the saved game (4 KB per month) and 0.05 s of play*.

**The Compare page** (Utilities menu). Tick the airlines (each shown with its map symbol), pick a topic and the months, and press *Compare*.

| Topic | What it shows |
| --- | --- |
| Money | net worth and profit each month as line charts, each airline with its symbol; a table of the period (net worth at the start and the end, revenue, cost, profit, passengers, load factor, aircraft, routes and airports); then month by month |
| Buying | aircraft ordered, delivered and sold by type, and landing rights bought, for the period and month by month |
| Aircraft types | each type's aircraft, departures, passengers, revenue, cost and profit |
| Routes | routes by length (under 500 miles, 500-999, 1,000-1,999, 2,000 or more) in four small bar charts, *Routes flown*, *Aircraft*, *Passengers* and *Profit*, each airline's bars with its own pattern and symbol; the figures in a table under a *Table* tick box; then each airline's five best and five worst routes |
| Policies | each airline's policy as written at the end of the period, side by side; a line not the same in all of them is marked ≠ and in bold; then the months each policy changed |

**Another game beside this one.** *Saved game beside this one* lists the saved games that have a record. Choose one, and its airlines join the list, named with the save, such as *Me (Build_47_test)*. So the same airline playing two policies from the same start (the same seed) can be compared month by month. A game that started in another month is lined up by date.

#### 7.14 Long tables: sorting, scrolling, marking and Go to

- **Sorting.** Click any column heading to sort by it, again to reverse (▲ or ▼ marks it). Dates and amounts sort as dates and numbers. Each table remembers its sort in this browser for the rest of the game.
- **Scroll boxes.** A table longer than 15 rows shows its rows in a box about two thirds of the window high, with its own scroll bar; the heading row stays in sight. Over the box are its filter box, the number of rows (*27 rows (filtered from 70)*) and the *Go to* box. A few very long lists (the decision log, *Connecting tickets*, and any table of more than 1,500 rows) show pages of 15 rows with *Back* and *Next*.
- **Go to.** Type a row number and press Enter to go to that row, or words, such as a route id (R12 finds R0012), an airport code or a type, to go to the first row that has them; Enter again goes to the next. The row found is outlined, in bold and marked ▶, and the box says which row it is (*row 37 of 412*).
- **Marking rows.** Click a row (not on a link or button in it) to mark it, and again to unmark it. A marked row has a ★, bold text, a dashed outline and a light yellow background, so it can be seen without colour. It stays marked when the table is sorted, filtered or drawn again.
- **Column widths.** Drag the right edge of a heading to make a column wider or narrower; double-click the edge to fit the column to its widest cell. The widths are kept in this browser; *reset widths* puts them back.
- **Keys.** B and N scroll a scroll box up and down by a boxful, or page back and forward through a paged list.
- **Links.** A route id on the Routes page goes to that route's card, and an aircraft id opens the aircraft's window.

#### 7.15 Keys

Every page has a key, shown small beside its name in the menu: 1 Game, C Combined (the Airports, Routes, and Fleet pages' main boxes in three columns, the page a Classic game opens on), 2 Airports, 3 Routes, 4 Fleet, 5 Policy, 6 Airlines, 7 Auctions, 8 Reports, 9 Compare, 0 Map, T Tracking, E Messages, L Log and S Settings. Settings, Messages, Log and Compare are in the Utilities menu (10.10), and their keys work with the menu closed.

The main buttons have keys too, named when you point at them: Y *Buy* or *Submit choices* (landing rights), R *Order* (Fleet page), A *Assign route*, P *Load policy*, U *Use this policy for now* and O the *OK* of the first proposal under *Waiting for you* (Policy page). / opens the Find box (7.16), J jumps to the page's main box, Esc leaves a box so that the keys work again, and ? shows the list of keys with the buttons of the page you are on. While the clock runs, Q is *Stop* and G *Show the latest day* (1.4). The clock keys are D day, W week and M month. Keys work only while you are not typing in a box.

#### 7.16 Find and the Site map

**Find.** The top bar of every page has a **Find** box; the key / puts you in it. Type a word or two, such as *default split* or *profit guard*. A list opens with the pages, sections, buttons, Explanation boxes, policy orders, built-in policies, reports, settings and column headings whose name or description holds every word typed, each with its page and a line on what it is. Pick one with the arrow keys and Enter, or click it. The page opens at that spot, outlined with a dashed line and marked *▶ found:* for six seconds. When nothing matches, Enter opens the Site map.

The box also understands the words new players use: *plane* finds aircraft, *ticket* finds fares and prices, *delete* finds drop, sell and cancel, *competitors* finds the airlines, *old* finds Replace, and a plural finds the singular. A few words that name nothing on a page get an answer of their own: Keys, Help, Loans (there are none), Undo (there is none: load a save), Delete a route and Speed of the clock.

**The Site map** (Utilities menu, key I) lists every page with its sections and buttons, then the reports, the policy orders, the settings and the top bar. Click any of them to open the page at that spot. Your browser's own find (Ctrl+F, or Cmd+F on a Mac) works there too. While the clock runs, the Site map and the Find list open at once, as last drawn.

Both are drawn from the pages themselves, so they always match the program. They change nothing in the game.

### 8. Tracking (optional)

Two optional tracers follow passengers and cargo through the network, like test particles in groundwater, and they never change the game. Both are off unless you switch them on, on the **Tracking** page or with `SetTracking[...]` / `set_tracking(...)`. Travellers draw random numbers of their own, so a game plays out exactly the same with tracking on or off; the tests check this.

#### 8.1 Flight traces (for analysis)

You tick one or more of your routes. From the next simulated day, every departure of an aircraft on those routes records a manifest. A ticked route covers the aircraft on it at each departure, so an aircraft added to the route later is traced too, and one taken off it is not. You can also tick single aircraft (Track individual aircraft…). The manifest:

| On this flight | Meaning |
| --- | --- |
| Already on board | through passengers who stayed on from an earlier stop, with where they boarded and where they are going |
| Changed planes here | connecting passengers who arrived on another aircraft (named in the note) and boarded this one |
| Bought here | passengers who bought a ticket at this airport: nonstop, staying on board via later stops, or changing planes at a hub, with the fares paid |

The trace also records the totals on board, the seats, the revenue and the cost. The groups that boarded are then tagged, and anything that happens to them afterwards, on any aircraft, is added to the same trace: staying on board at a stop, landing at a hub and waiting, boarding an onward flight after so many hours, arriving, missing a connection, or having to leave because the route changed.

To find out why one aircraft on a route is fuller than another, tick that route for a week or two, then use **Compare traced aircraft**.

Each traced flight in the list has a **details** link that opens its manifest and story in a window of its own, which stays open until you close it. Each one opens a new window, so you can compare different aircraft or days side by side; untick *keep old details windows open* to have each one replace the last instead.

#### 8.2 Comparing traced aircraft

On the Tracking page, under **Compare traced aircraft**, pick a leg of the route (for example DFW-SFO) and the traced aircraft to compare. All aircraft that flew that leg are included unless you untick some. You get a table and a flow diagram.

**The table** has one row per aircraft, with averages per departure on that leg:

| Column | Meaning |
| --- | --- |
| Departures, Days it left | how often it flew the leg while traced, and on which days ("every 3 days from 05 Jan") |
| Same day as another | how many of those departures were on a day when another of the compared aircraft also flew the leg; those aircraft split that day's travellers between them (section 4) |
| Already on board | through passengers who stayed on from the previous stop |
| Changed planes here | connecting passengers who came in on another aircraft |
| Bought here: local / through / connecting | passengers who bought a ticket here: to the end of this leg, staying on board beyond it, or changing planes at the far end |
| Passengers, Cargo, LoadFactor, Revenue | on board, cargo in 100 kg, share of seats filled, ticket revenue |

**The flow diagram** shows the same departures, with the leg drawn in the middle.

- The lines on the left show where the passengers came from: on board from the previous stop, changed planes here (one line per airport where they started), or bought a ticket here.
- The lines on the right show where they went: got off, stayed on to the next stop, or changed planes for a destination.
- Each aircraft has its own colour and its own dash pattern, so the lines can be told apart without colour. A line gets wider as it carries more passengers, and its label gives the passengers per departure. The legend gives each aircraft's total.

Example: suppose four DC-4s fly NYC-DFW-SFO-DFW and leave DFW on different days. An aircraft that is the only one leaving DFW on its day gets that whole day's demand and fills up, while aircraft that share a day split it. The *Same day as another* column and the line widths show this directly. The column only counts the aircraft you traced, so trace every aircraft on the route when you use it.

#### 8.3 Travellers (for fun)

Each day the game creates a few sample travellers, each with a name and a trip: passengers, and cargo packages such as "a crate of lobsters" if you include cargo.

- They are drawn from city pairs a human-run airline serves that day, in proportion to demand, and given a class in proportion to that pair's demand in each class.
- Each makes the same choice the model makes for its group², by a weighted draw. If the model puts 60% of a pair's flyers on your 06:00 flight and 40% on a rival's, the traveller picks yours 60% of the time.
- By default every traveller is followed, including those who looked and stayed home, which in a realistic market is most of them. They show where the service falls short. Tick only travellers who buy a ticket to follow just the flyers.
- A traveller who had to leave an aircraft when it changed route is marked Stranded, and the story says the fare was refunded. A traveller who stayed home is marked with the reason: *seats full*, *fare* (the fare and travel time were not worth it) or *no flight that day*.
- Each trip is told as a short story: the offers compared, the flight and fare chosen, where they changed planes and how long they waited, and when they arrived, or why they did not fly.

A traveller is a picture of one member of a group; the game still does not track individuals.

The Tracking page shows a summary: one row per trip, with the number of travellers in each status and class (for example *Arrived, economy* or *Stayed home: seats full, first*). **Show the list of travellers…** opens the full list in a window of its own, with a pick list under each heading to filter it, and each traveller's **story** opens in another window.

#### 8.4 Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| Flight traces | off | on as soon as a route or an aircraft is ticked |
| Routes | none | trace every departure of the aircraft on these routes |
| Aircraft | none | also trace these aircraft wherever they fly |
| Travellers | off | create sample travellers each day |
| Per day | 3 | travellers per day, 1 to 20 |
| Cargo | on | include cargo packages among the travellers |
| Flyers only | off | follow only travellers who buy a ticket |

Settings and records are saved with the game. To keep saves small, traces more than 62 days old, and finished travellers beyond the newest 60, are dropped at the start of each month. *Clear tracking records* deletes them all.

#### 8.5 Cost

With tracking off there is no measurable slowdown. With every aircraft of a small game traced and 20 travellers per day, the game runs about 20% slower and the save is about 1.3 MB larger. Tracing a few aircraft costs much less.

#### 8.6 Functions

| Wolfram | Python | What it does |
| --- | --- | --- |
| `SetTracking["Flights" -> True, "Routes" -> {"R0002"}, "Travellers" -> True]` | `set_tracking(flights=True, routes=["R0002"], travellers=True)` | switch on or off; also Aircraft, PerDay, `Cargo`, `FlyersOnly` |
| `TrackingSettings[]` | `tracking_settings()` | current settings |
| `FlightTraces[]`, `FlightTraces["AC0005"]` | `flight_traces()`, `flight_traces("AC0005")` | traced departures, newest first |
| `TraceText[id]` | `trace_text(id)` | one trace as text |
| `Travellers[]` | `travellers()` | the sample travellers |
| `TravellerStory[id]` | `traveller_story(id)` | one traveller's story |
| `TravellerSummary[]` | `traveller_summary()` | travellers counted by trip, status and class |
| `ClearTracking[]` | `clear_tracking()` | delete all records |
| `TracedLegs[]` | `traced_legs()` | legs ("DFW-SFO") that have traces, most traced first |
| `CompareTracedAircraft[leg, {ids}]` | `compare_aircraft(leg, [ids])` | the comparison table (ids optional) |
| `LegFlows[leg, {ids}]` | `leg_flows(leg, [ids])` | the numbers behind the flow diagram (ids optional) |

### 9. Demand by trip: who was turned away

Each route's details window, opened from the Routes report, has a table, **Demand by trip**, that shows what happened to every traveller your offers could have carried. It has one row per route, trip and class. A trip is where the travellers board and where they get off: the leg itself (nonstop), a through trip that stays on board, or a connecting trip that changes planes at a hub. It works whether tracking is on or off, and changes nothing in the game.

When the settlement shares a market's travellers among the offers², it first works out each offer's first choice: everyone who would travel at the cheapest perceived price on offer, shared by the passengers' weights for fare, travel time and frequency. The table then follows each group of travellers:

| Column | Meaning |
| --- | --- |
| Wanted | travellers whose first choice was this trip at your fare |
| Flew | travellers it carried |
| No seat | of those who wanted it, the ones turned away because the offer had fewer seats left than travellers wanting them⁴ |
| No seat % | No seat as a share of Wanted |
| From full flights | travellers carried here after finding their first choice full (4.3) |
| Other airline | the market's travellers who chose another airline, shared among your offers on the market |
| Stayed home | the market's travellers put off by the fare and travel time, shared the same way |

Wanted − No seat + From full flights = Flew. For one airline, Wanted + Other airline + Stayed home over all its offers on a market is the whole market. Cargo is counted in 100 kg. Inside the game the figures are not whole numbers (travellers move in groups such as 12.4 passengers), and the table rounds each column on its own, so the columns can disagree by one. The figures are kept for this month and the 12 before, for the periods This month, Last month and Last 12 months.

A high No seat % on a nonstop trip means more seats or more flights would sell. An offer with no seat at all to sell is not shown to passengers: the aircraft is full, the onward flight is full, or (from 1978) its fare is below what its seats would earn from passengers flying just one leg, so the seats are kept for them. It then shows no Wanted and no No seat that day⁴.

An aircraft on its way to a new route sells nothing, so it has no rows.

### 10. The Game page, the Route outlook and setting up a game

#### 10.1 Route outlook

The Route outlook, under the routes list on the Routes page, has one line per route and tells you which routes earn, which have too many or too few aircraft, and where your next aircraft should go.

The Routes page draws the outlook only when you ask for it with **Show the Route outlook**, since working it out takes a few seconds in a game of twenty routes: each route is projected with many numbers of aircraft. Once shown, the buttons on the page come back with it shown, and **Hide** beside its heading leaves it out again. The game itself never needs the page: the policy's Rebalance order works out the best share of the fleet on its own. The outlook is kept and shown again at once while the game is as it was (the same day, routes, aircraft, orders and settings, the same type asked, and no button pressed since); any change works it out again. **Work it out again** under its heading works it out afresh from the game as it is now. With the flow model's estimate asked for, it is always worked out.

**The columns.**

- *Projected profit per month*: this month's demand at the route's fares now, with the aircraft on it now: revenue less handling, flying cost, departure fees and ownership. Other airlines' fares and flights are taken as they are now. Treat it as an upper estimate: on real games it ran 15-45% above the next month's actual profit on most routes.
- *At optimized fares*: the same, at the fares *Optimize prices* would set today.
- *Most profitable number of aircraft*: the number of aircraft of the route's type with the greatest projected profit, and that profit, such as *3 DC-3: $12,345*; when no number earns a profit it says *none earns a profit* and gives the least loss. *Aircraft to add (minus: too many)* is that number less the aircraft on the route now; click its heading to sort the routes by it.
- *Best share of your fleet*: gives out all your aircraft, one at a time or a group of up to 12 together, each to the route where they add the most projected profit, while they add any. It is relative: 0 means each of your aircraft does better on another route, not that the route is full.
- *Most aircraft still in profit*: the most aircraft the route could have with its projected profit still above zero.
- *One more aircraft adds per month*: what one more aircraft of the row's type would add to the route's projected profit, plus or minus (for a route with none, what its first would earn).
- *Competitors' aircraft*: other airlines' aircraft on routes that fly at least one of the same legs, each counted once, and the *Total*.
- *Type*: the type each row's figures count.

**The marks.** Each mark has a sign as well as a colour:

- a yellow row whose count carries ▼ and a type (*3 ▼ DC-3*) has more aircraft than its best share: one of that type could do better elsewhere;
- a red row whose count carries ✖ has more aircraft than the most still in profit: the route itself would earn more with fewer;
- one green row for each type you own carries ▲ and the type (*2 ▲ DC-3*): the route where one more aircraft of that type would add the most. So a DC-3 can move from a row marked ▼ DC-3 to the row marked ▲ DC-3, or a new DC-3 can go there.

**Routes with no aircraft.** A route with no aircraft is projected with the type in the box *Type for routes with no aircraft*: *best of your types* (the default: the best type you own or have on order, or the best on sale when none of yours can fly it), *best* (any type on sale), or one type, such as the Viscount. Its fares are set as Try a route sets a new route's. A type is counted wherever its range covers every leg, whether or not it is still on sale; a note says when it can no longer be ordered. A route the type cannot fly says so with the leg and its miles (*Viscount cannot fly it (leg NYC-GOH 1,060 mi, range 1,725 mi)*). A route no type can fly takes no aircraft in the best share.

**A route flown by more than one type** is projected with each aircraft's own type: its departures, seats, costs and ownership.

**When the box names one type** (*DC-3*, say), every column counts that type only, and a route flown by other types says its figures are not worked out.

**Figures that are not worked out** say why in words, never as a 0. A note repeated down a column is written once in the box *Route outlook notes* beside the table, and each cell says *(see note N)*, such as "0: one would lose $18,370 per month (see note 4)".

**What every estimate counts.** Every estimate here, in Try a route, Routes considered and the policy's orders:

- counts the travellers who wait for the route's next flight (4.1), and a route with *Departures per week* set (2.8) with that many departures;
- tries several fares for a new route (those set from its seats, and 0.8, 0.9, 1.0, 1.15 and 1.3 × each market's reference fare, within the fare cap) and keeps the most profitable; Try a route's *Fare* column shows the economy fare chosen;
- with *Connecting passengers in route estimates* on (Game page; on for new games), counts the passengers the route would carry to or from a change of plane onto your other routes (5.3), in seats both routes have left, with the same limits as real connecting tickets. Only trips the route opens are counted. When all your routes are added up, each counts only its share by miles, so no passenger is counted twice. The estimate is cautious, but it shows what a feeder that loses money on its own is worth.
- on a route that has flown, keeps for the connecting passengers the seats they took on each leg last month, with what they paid for that leg (a mileage share of their trip's fare), and gives the route's own passengers the seats left. On a big network most seats carry such trips, often at a small share of the posted fare (Chicago-Toronto economy posted at $669 took in $36 per passenger in a 1990 test), and estimates that filled them with local passengers at the posted fares put big airlines' profits at 1.5 to 2 times what they made. Since build 101 they come within about 10% (goal-test round 246). Game setting Connections `NetworkInEstimates` (on);
- meets the other airlines' connecting tickets on the pair as well as their flights: each at its fare, plus the cost of a change of plane's hours, with the seats it sold there last month and a quarter more (Connections `RivalsInEstimates`, on). A small airline beside big hub networks was estimated at up to 4 times its profit without them.
- treats Other Airlines as the game does (16). While fares are regulated, and until the market rule is complete (1983 with the default settings), it makes room for the route's seats. From then on it makes room only as far as *GiveWay* says (none by default), and the estimate instead counts the travellers its full flights turn away who take the route's seats left. In the game they rebook the same day (*Same-day rebooking*), so only a nonstop flight gets them (Connections `OverflowInEstimates`, on). Before this, a small airline whose fares were well above Other Airlines' was estimated as if Other Airlines had left the market: 17 times its profit in a 1990 test game.
- while Other Airlines' fare moves to the market's fare (1978 to 1983), counts the route's own fares in that seat-weighted fare, as the game does. Without them, the estimate saw Other Airlines at the reference fare, and a 1979 route was estimated at 3 to 13 times its profit.

*Optimize all now*, beside the optimization schedule, re-prices all your routes at the end of today.

#### 10.2 Game Admin and acting as another airline

**Game Admin** (under *Acting as*, or in the Utilities menu) shows any airline's pages (pick it under *Viewing*) but takes no turns and refuses actions that play an airline. The Game Admin may:

- change a computer airline's policy on its Policy page (11.20);
- change the game's settings (10.10);
- read the Log page. It begins with **Actions taken**: every airline's decision log, latest first, which can be narrowed to one airline, to actions by hand or by policy, and opened with *Why?* to see a decision's reason and runners-up. Below it, the log file's lines (every button press, game event and error) can be shown 80, 500, 2,000 or all at a time, of one kind only (GAME, PANEL, RESULT, PROBLEM, CLOCK or DEBUG), and only those holding some words.
- read every airline's messages, a human rival's too.

The Game Admin is not saved with the game and is there in every way to play.

**Acting as a computer airline.** *Acting as* lists every computer airline, marked *(computer)*. Acting as one, you may do anything its own player could: change its policy, order aircraft, buy landing rights, make routes. The computer goes on playing by its policy, so a hand action is an intervention: it is told in the airline's messages (*Intervention by hand: ...*), kept in its decision log under *Intervention*, and counted in the Export to Claude.

**Every action by hand is logged.** On a human airline it is kept in the decision log under *By hand*, with what was done, for example buying landing rights at London.

#### 10.3 Saving, loading and going on later

**Saving every month.** With *Save the game automatically at the start of every month* ticked (Game page, under Save and load; on by default), the game saves itself on the 1st of every month as Auto\_YEAR\_MONTH (Auto\_1948\_03 is the game as March 1948 begins). Only the two saved last are kept. While the C++ engine plays, the save takes a second or two even late in a long game (19.1). Games you save under your own name are never touched, and names starting with Auto\_ are kept for these saves.

**Save and quit.** *Utilities, Save and quit* saves the game as Auto\_Quit and stops the program; the tab can then be closed. When the program starts again, the Way to play page offers the game saved last, with its date and when it was saved: *Go on with it* loads it in one press. The same box lists every save, newest first. Started a second time while it already runs, the program opens the copy that runs in the browser. The Players table, the way to play, the aircraft types ticked and the last year are kept between runs.

**Loading with today's settings.** A saved game keeps the settings it was started with. Tick *with the settings in data/config.json instead of the save's own* before you press Load, and the game takes today's settings instead, except those that belong to the game's start (the dates, home base, starting cash, players, seeds, world, game type, Regional settings, aircraft types offered and starting position). The message after loading lists every setting that changed, for example "Connections.MaxLegs 3 -> 4". This is how you replay a saved game with changed rules.

#### 10.4 Ask Claude about this game

On the Game page, under *Ask Claude about this game* at the bottom,, type a question and press *Export to Claude*. The game writes a summary into the exports folder inside the game folder: your question, every airline's last 12 months, your routes, aircraft (sold ones too), orders and latest messages. It shows the file in your file manager and copies the question. Then, in the Claude app or at claude.ai, open your project and the thread for your game, drag the file into the message box, paste the question and send. *Start new game* clears the question once it was exported; if not, it asks first.

#### 10.5 Players table

The Game page's table of airlines keeps each change as soon as you leave the box or pick from the list. The columns depend on the way to play (section 15):

- **Name** and **Type** (Human, Computer or Inactive).
- **Months**: how often the airline's fares are optimized, 0 = never. 1 keeps fares closest to each month's demand and is the usual choice. With Months above 0 a route is also re-priced at the end of any day its aircraft change in number or type, or another airline begins flying one of its city pairs (11.13).
- **Policy at start** (Enhanced Game and Analytical Tool): the policy each new game gives the airline (11.17).
- **Territory** (Enhanced Game and Analytical Tool): the column heading is a choice, *Global* or *Regional*. Global has no territory boxes. Regional shows a box for each territory on every active row, and each active row needs at least one ticked (13).
- **Strict cabotage** (Analytical Tool, in a Regional game, 13). Every change of it is written to the log.

A change applies to this game (type and months from the end of today) and is remembered for every new game. Before the game has started (10.12), a change that only a new game can take (*Policy at start*, a territory, an airline added) sets the game up again at once. Once it has started, such changes are for the next new game only. The table always has at least four rows; rows not in the game in progress are marked "(not in this game)" and count for new games only. Under *Start a new game* the page warns when an airline is Inactive (*Computer 2 and Computer 3 are Inactive in the Players table above: they will not play*).

**An airline switched on during the game.** An airline that was Inactive from the start holds what every airline was given when the game started (in 1946, $500,000 and one DC-3) and plays none of it. Under the Players table, *An airline switched on during the game starts with* sets what it has when its Type is changed to Human or Computer later in the game:

- *what it was given when the game started* (the default): it keeps that cash and those aircraft.
- *the starting position of the year it joins*: what a new game started that year gives (10.9): one new aircraft of the year's short-range type at its home base and the cash that buys five more (in 1955, one Viscount and $1,112,000). The aircraft it was given at the start leave the game, and the cash is set to the new amount (the Cash report shows the difference as *Starting position of the year it joined*).

Only the first time it is switched on counts; an airline that has played keeps what it has. The choice is saved with the game, and new games keep the last choice.

#### 10.6 Errors: the red box and the beep

When the game refuses something you asked (a status line starting with *Rejected* or *Problem*), the status line becomes a red box marked ✖ and the computer beeps once. Where the game can tell, the refusal says how to fix the mistake (11.24). Warnings (marked ⚠) are shown in the warning colour and do not beep. The Game page's *Sound* section has *Beep on errors* (on by default) and *Test the beep*. Some browsers play no sound until you have clicked the page once; the box then says so.

#### 10.7 A new game: seed, world and home base

*Start a new game* on the Game page sets up the next game. Once the game in progress has begun, it asks first: *Start a new game? The game in progress is replaced*. Choices typed into the form are kept if you tick a switch elsewhere on the page before pressing Start.

**Seed.** The seed drives the regions' economic ups and downs and the order of the landing-rights draft (1.3); the same seed and the same play give the same game. Classic and the Enhanced Game take a new seed from the clock for every game. The Analytical Tool offers *Specified* (12345 unless changed) and *From the clock*. The seed is saved with the game, shown under *This game* and written in the first game message. **Play this seed again** (Enhanced Game and Analytical Tool) starts a new game with the game's own seed, world seed, start date and starting position. For testing, `TestSeed` in data/config.json or `run.py --seed 12345` gives every new game that seed, and the Game page says so.

**World.**

- *Real world*: every airport with its own people and income.
- *Shuffled within regions*: every airport stays where it is, with its region and opening year, but the population and income series that make its demand are dealt out at random among the airports of its region, from the *world seed*. So some North American airport has New York's 12.3 million, but it is usually not New York, and a policy must find the best airports instead of knowing them (11.4). Each region keeps its total demand.
- *Shuffled worldwide*: dealt among all airports, so a region's total changes too.

The fuel stops (Canton Island, Wake, Shemya, Gander and Nuuk) and the airports that open after 1946 keep their own numbers. Landing-rights prices and the Map's circles follow the numbers an airport was dealt. The names stay the real ones; the header says *⇄ shuffled within regions, world seed 7*, and pointing at an airport on the Map says whose numbers it was dealt. While the World box says a shuffle, a line beside *Start new game* says so, since the box is kept from the last game. *Reshuffle* starts the new game again with a world dealt from a new world seed, so you can reshuffle until the markets suit you.

**See it on the Map.** The *See it on the Map* link beside the World box opens a preview of the world a new game would be dealt, with every airport's circle and code and a table of the twelve largest markets. It is only a preview: the game in progress and the next game are unchanged.

**The market.** An airport's market is its people (in thousands) times their income per head relative to the USA in 1946, to the power 1.5 (*Demand.IncomeElasticity*), so it is in proportion to the travellers the airport makes. A city of a million people at the 1946 US income has a market of 1,000; the same city at 0.3 of that income has 164. The market sets landing-rights prices, the Map's circles, *Largest market* as a home base, Expand by range with rank=market, and the rule of thumb behind Route advice.

**Home base.** Pick an airport, or *Largest market in the player's region*: each airline starts at the largest market in its own region (in a Regional game, its territory) among the airports its starting aircraft can fly from. The list gives each airport's market for the next new game; once a game has begun, it says it shows the next game's markets, not this one's. A shuffled world is dealt with the same world seed until a game starts with it, so the markets shown are the ones the game deals.

#### 10.8 A new game: the aircraft types offered

data/aircraft.json is a catalogue of 28 types. *Start a new game* has a tick box for each, with *Classic twelve*, *Standard (twelve + DC-9-10)* and *All 28* buttons. The classic twelve are the DC-3, DC-4, DC-6, Viscount, B707, Electra, B720, B737, B747, B757, A320 and A330; a new game offers them and the DC-9-10, so a short-haul type is on sale every year. The airlines' starting types (the DC-3, and the DC-4 of the Regional game's Latin America and Asia and Pacific) are always offered. The choice is kept between runs and saved with the game (`Aircraft.Offered` in data/config.json). Buying, announcements, the policy and the computers see only the types offered. *This game* on the Game page lists the types when they are not the classic twelve.

Resting the pointer on a type in any of the Game page's type boxes shows its years on sale, role, range, speed, capacity and useful life, and its costs at this year's prices.

**Adding types to a game in progress.** The *Aircraft types for this game* box lists the catalogue types the game does not offer yet; tick them and press *Add to this game*. They go on sale at once (from their own first year). A type cannot be taken out of a game once added. Before the game has started the box is a box of ticks for every type (10.12).

The types beyond the classic twelve follow. A figure marked * is an estimate where the sources give none. The hourly and departure costs follow the rule of OPERATING_COSTS (cost per unit-mile from Sarames' generations and the game's DC-4 and DC-6, times capacity and speed), in dollars of the price year.

| Type | Orders from | Range (mi) | Speed (mph) | Units | Price (year) | Hourly / departure cost | Lead months / built per month | Life (years) | From the sources |
|---|---|---|---|---|---|---|---|---|---|
| L-049 (Constellation) | 1946 | 2,900 | 313 | 81 | $650,000* (1946) | $368 / $65 | 9 / 2 | 20 | TWA from Feb 1946; 40-81 seats; 2,290 mi at full payload, 3,995 with full fuel; 88 built |
| L-749 (Constellation) | 1947 | 3,300 | 320 | 81 | $850,000* (1947) | $428 / $75 | 9 / 2 | 20 | Air France from Apr 1947; 60-81 seats; 2,600 mi at full payload, 4,995 with full fuel; 119 built |
| B377 (Stratocruiser) | 1949 | 3,600 | 301 | 100 | $1,225,000 (1949) | $572 / $100 | 12 / 2 | 20 | Pan Am from Apr 1949; up to 100 on the main deck; 4,200 mi; Pan Am's 20 cost $24.5 million; 56 built |
| DC-7 | 1953 | 3,200* | 346 | 105 | $823,000 (1953) | $581 / $105 | 9 / 3 | 20 | American from Nov 1953; up to 105 seats; 105 built |
| DC-7C (Seven Seas) | 1956 | 4,600 | 355* | 105 | $1,156,000 (1956) | $615 / $110 | 9 / 4 | 20 | Pan Am 1956, nonstop across the Atlantic; 4,635 mi at full payload; 121 built |
| B727-100 | 1964 | 2,590 | 570 | 129 | $4,400,000* (1964) | $1,029 / $200 | 12 / 5 | 25 | Eastern from Feb 1964; 106 in two classes, 129 in one; 2,250 nmi; 572 built |
| B727-200 | 1967 | 2,200 | 570 | 155 | $5,500,000* (1967) | $1,149 / $230 | 12 / 6 | 25 | Northeast from Dec 1967; 134 in two classes, 155 in one; 1,900 nmi |
| B737-100 | 1968 | 1,700* | 485* | 118 | $3,600,000 (1968) | $858 / $170 | 12 / 1 | 25 | Lufthansa from Feb 1968; 30 built |
| B737-200 | 1968 | 1,850* | 485* | 130 | $4,000,000 (1968) | $914 / $180 | 12 / 8 | 25 | United from Apr 1968 |
| DC-9-10 | 1965 | 1,300 | 485* | 90 | $3,100,000* (1965) | $620 / $140 | 12 / 3 | 25 | Delta from Dec 1965; typically 90 seats in one class, 72 in two, 109 at most; 690 mi at full payload to 1,670 mi with full fuel (1,090 typical); 137 built (113 and 24 -10C) |
| B737-300 | 1984 | 2,595 | 490 | 149 | $22,000,000* (1984) | $2,190 / $430 | 12 / 6* | 25 | first delivered to USAir 28 Nov 1984, Southwest from Dec 1984; 126 to 149 seats; 2,255 nmi; 1,113 built; last delivered Dec 1999 |
| B737-400 | 1988 | 2,370 | 490 | 188 | $30,000,000* (1988) | $2,672 / $545 | 12 / 3* | 25 | Piedmont from 15 Sep 1988; 147 to 168 seats, up to 188; 2,060 nmi; 486 built; the last two delivered Feb 2000 |
| B737-500 | 1990 | 2,733 | 490 | 140 | $28,000,000* (1990) | $2,264 / $460 | 12 / 2* | 25 | Southwest from 28 Feb 1990; 110 to 132 seats, up to 140; 2,375 nmi, the longest of the three; 389 built; last delivered Jul 1999 |
| B737-700 | 1997 | 3,460* | 515 | 149 | $45,000,000* (1997) | $3,069 / $640 | 18 / 8* | 25 | Southwest from 17 Dec 1997; 126 in two classes, 149 all economy; about 1,130 built by 2018; cruise Mach 0.785 (518 mph) |
| B737-800 | 1998 | 3,378* | 515 | 189 | $52,000,000* (1998) | $3,504 / $810 | 18 / 30* | 25 | Hapag-Lloyd from Apr 1998; 162 in two classes, 189 in one; about 4,980 built by 2019; the last to KLM in Dec 2019 |
| B737-MAX8 | 2017 | 4,000* | 520* | 189* | $110,000,000* (2017) | $4,521 / $1,230 | 24 / 30* | 25 | Malindo Air from 22 May 2017 (Southwest the launch customer); the MAX family seats 138 to 204 in two classes; still built |

The sources give no list prices for the later 737s, so their prices are estimates, and their costs follow the same rule from the cost per unit-mile of the game's B757 (1983) and A320 (1988) and inflation. Units are each type's highest-density seating. Ranges are between the range at full payload and the range with full fuel. A type can be ordered from January of its year. The classic B737 (1969, 115 units, 2,135 miles) is about a 737-200 Advanced, so a game offering both has two similar 737s. Sources: the Wikipedia articles on each type (Lockheed L-049 and L-749 Constellation, Boeing 377 Stratocruiser, Douglas DC-7, Boeing 727, Boeing 737, Boeing 737 Classic, Boeing 737 Next Generation, Boeing 737 MAX, McDonnell Douglas DC-9), read 3-8 Nov 2026.

**Last year of sale.** Each type has a last year in which new ones can be ordered (`LastSale` in data/aircraft.json). From January of that year a message and the top of every page say it is the type's last year; from the next January ordering one is refused ("the DC-6 is no longer built: the last new ones were delivered in 1958"), and the policy, the computers and the estimates no longer offer it. Aircraft already flying or on order are not affected. A type with no last year is on sale for ever. The *Aircraft types offered* boxes show each type's years, such as *1946-1958*.

| Type | Last year | From the sources (Wikipedia, read 5 Nov 2026) |
| --- | --- | --- |
| DC-3 | 1950* | civil production ended in 1943; after the war thousands of cheap ex-military DC-3s (C-47s) came onto the civil market |
| DC-4 | 1950* | 79 new DC-4s built from January 1946 to August 1947; about 500 ex-military C-54s came onto the civil market |
| L-049 Constellation | 1946 | production ceased in 1946 |
| B377 Stratocruiser | 1950 | the last was delivered to BOAC in May 1950 |
| L-749 Constellation | 1951 | production of the L-749A ended in 1951 |
| DC-6 | 1958 | built from 1946 to 1958 |
| DC-7, DC-7C | 1958 | built from 1953 to 1958 |
| Electra | 1961 | production ended in 1961 |
| Viscount | 1964 | the last batch was delivered during 1964 |
| B720 | 1967 | production ended in 1967 |
| DC-9-10 | 1968* | 137 built; the source gives no last year for the Series 10 (the DC-9 family was built until 1982) |
| B737-100 | 1969 | the last was delivered on 31 October 1969 |
| B727-100 | 1972 | the last in October 1972 |
| B707 | 1978 | built for civil use from 1958 to 1978 |
| B727-200 | 1984 | production ended in September 1984 |
| B737, B737-200 | 1988 | the last -200 was delivered in August 1988 |
| B737-300, B737-500 | 1999 | the last -300 in December 1999, the last -500 in July 1999 |
| B737-400 | 2000 | the last two, the last 737 Classics, in February 2000 |
| B757 | 2005 | the last was delivered on 28 November 2005 |
| B737-700, B737-800 | 2019 | the last -800 assembled went to KLM in December 2019 (the -700's last year is an estimate) |
| B747 | 2023 | the last was delivered to Atlas Air in January 2023 |
| A320, A330, B737-MAX8 | none | still in production |

\* The DC-3 and DC-4 were sold after the war mostly as converted military aircraft, for which the sources give no end; the game keeps them on sale until 1950. The DC-9-10's 1968 is an estimate: 137 built at about three a month from 1965, when the larger Series 30 had taken over.

#### 10.9 Starting positions

A game may start on another date than 1 January 1946, so later years can be studied without playing every year before them, and a *starting position* sets up a game the way one sets up a chess problem.

**Start date.** *Start date* under *Start a new game* takes the 1st of a month (1965-01-01, 1965-01 or 1965). Left empty, the game starts on 1 January 1946. A later start gives each airline:

- the era's short-range type: the newest short-range type the game offers that came out at least two years before the start (with the classic twelve: the DC-3 until 1951, the Viscount from 1952, the Electra from 1961, the B737 from 1971, the B757 from 1985 and the A320 from 1990);
- five of them as a fleet, with the price of one more in cash, rounded to $1,000 (1965: five Electras and $1,082,000): the buying power of the $500,000 of 1946, which bought five DC-3s besides the one each airline was given. The cash is never less than the price of the cheapest type on sale in the start year.

**Aircraft at start** sets how many era aircraft each airline starts with: `auto` (one in the standard 1946 start, five in a later one) or a whole number from 1 to 20. The cash is $500,000's buying power less the aircraft given, but never less than one aircraft's price. Classic's form has *Start date* too, and a Classic game started later starts the same way, keeping Classic's rules.

The status line and the game's first message say what the start gave. Everything else that depends on the year follows the calendar from 1946, whatever year the game starts in: the aircraft on sale and their prices, population, incomes and travel, fares, operating costs, landing-rights prices, the income-tax rate, deregulation in 1978 and seat values. So a game started in 1965 has the same 1965 as a game played from 1946.

**A starting position** is a short text file in the game's `positions` folder. You write, check and save it in the *Starting positions* box at the end of the Game page, and choose it in the *Starting position* list under *Start a new game*. An example:

```text
name = Jets arrive 1965
date = 1965-01-01
cash = auto
aircraft = auto
pay = off
Player 1: home ATL; rights ATL, BOS, NYC, MIA; fleet 2 Electra, 1 B707
Computer 1: home CHI; rights CHI, DTT, IND; cash 3000000
Computer 2: rights LON, PAR
```

| Line | What it sets | If left out |
| --- | --- | --- |
| `name =` | the position's name; the file is positions/NAME.txt | the name it is saved under |
| `date =` | the first day: 1965-01-01, 1965-01 or 1965 (always the 1st of a month) | the Start date box, or 1 January 1946 |
| `cash =` | every airline's cash: `auto` (as above), `cpi` ($500,000 raised by the consumer price index: $808,000 in 1965) or an amount, such as 2000000 or $2,000,000 | auto |
| `aircraft =` | the type an airline starts with when its line lists no fleet: `auto` (the era's type) or a type the game offers that is out by the start | auto |
| `pay =` | `on`: each airline pays that year's price for the landing rights listed, out of its cash; `off`: they are given free | off |
| `fleet_size =` | how many aircraft of the position's type each airline without a `fleet` list starts with: `auto` or 1 to 20 | the *Aircraft at start* box |
| an airline's line | the airline (P1, Player 1 or Airline 1 by number, or its name in the Players table), a colon, then any of `home CODE`, `rights CODE, CODE`, `fleet N TYPE, N TYPE`, `cash AMOUNT`, `route`, `order`, `pending` and `policy` (below), separated by semicolons. An airline may have several lines: they add up | the standard start for that airline |

Anything left out takes the standard value, so `date = 1965-01-01` alone is a complete position. The Players table still decides who plays and how. Landing rights listed are usable from the first day. A fleet listed is the airline's whole fleet: new aircraft, paid for, at its home base and without routes, which its policy (or you) puts on routes on the first day. `home` moves the airline's home base, where its aircraft are delivered.

A position is checked before the game starts, and every mistake is named with its line and how to fix it: an airport that does not exist (with the airports it may have meant) or is not open yet, a type not offered or not out yet, an airline that is not in the Players table or is Inactive, an airport listed by more airlines than it has slots, and in a Regional game an airport outside the airline's territories. *Start new game* with a faulty position is refused, and the game in progress goes on.

**Routes, orders, pending rights and policy.** A position can also give an airline what is already moving, as a saved game holds it:

```text
Player 1: route NYC-LAS with 3 B737-300 built 1985 fares 1869/282/440 945/437/187
Player 1: route NYC-CHI-LAX finite express with 1 B757
Player 1: order 2 B757 1991-03 for NYC-LAS; order 1 B747 1991-06
Player 1: pending LAS 1990-09, DEN 1990-10; policy Autopilot
```

| Item | What it gives the airline |
| --- | --- |
| `route STOPS [finite] [express] [with N TYPE, N TYPE built YEAR] [fares F/E/C F/E/C ...]` | a route through the stops joined by `-` (repeating, unless `finite`), with its aircraft starting at its first stop. The aircraft are new, or built in the year given (their age counts for Replace and their sale value). The fares are First/Economy/Cargo for each leg in order; without them, Optimize prices sets them on the first day. Landing rights at its stops come with the route (paid with `pay = on`) where the airline has none |
| `order N TYPE YEAR-MONTH [for STOPS]` | aircraft on order, delivered at the home base on the 1st of that month (after the start), already paid for (with `pay = on`, out of its cash); `for` puts them on that route of the position when delivered |
| `pending CODE YEAR-MONTH, ...` | landing rights bought but not usable until the 1st of that month (after the start); they count against the airport's slots |
| `policy NAME` | the airline's policy at start (Autopilot, a preset or a policy file), instead of the Players table's |

A position is checked for these too: a type that cannot fly a leg of its route, fares for the wrong number of legs, an order or pending rights dated at or before the start, an order for a route the position does not have, a policy that does not exist.

**Save as a starting position** writes the game in progress as a position: the 1st of next month, and for every active airline its cash, home base, landing rights, aircraft without a route, policy at start, and its routes (their aircraft, with the year each was built, and their fares), its aircraft on order (with the route each joins) and its landing rights still pending. A game started from it holds the same airlines, and saving that game as a position gives the same text. What a position does not carry: the statistics and history, messages, market studies, an aircraft half-way through a leg (every aircraft starts at its route's first stop), cabin layouts other than the airline's default, and what Other Airlines sold the month before (in a position it starts from its seats with no history). So you can play once to 1965, save that position, and study it again and again with changes. The sensitivity tool can start its games from a position (`--position`) or a saved game (`--save`); see docs/TOOLS.md.

#### 10.10 Settings and the Utilities menu

The list of pages ends with a **Utilities** menu: *Settings* (key S), *Messages* (E), *Log* (L), *Export to Claude* (10.4), *Compare* (7.13), *Game Admin* (10.2), *Site map* (I, 7.16) and *Save and quit* (10.3). Click *Utilities* to open it; the keys open its pages with the menu closed.

The **Settings page** lists every setting of the game, grouped as in data/config.json, with what it does from the Configuration document (CONFIG). Each setting has two values: *This game*, the game in progress's own copy (saved with it), and *New games*, the value the next *Start new game* uses. A ✱ marks a value that differs from data/config.json. *Find a setting* shows only the settings whose name or explanation holds the words typed.

The Settings page is in the menu in the Analytical Tool, and for the Game Admin in every way to play. In the other ways a player's Utilities menu lists it as *Settings (as Game Admin)*, with *Compare cores (as Game Admin)*: choosing one switches to Game Admin and opens the page (the Log page in Classic likewise). At the top of the page the *Engine* card says which engine plays this game, the C++ engine or Python, and when it is Python, why; the Game Admin can change it there (19.1). The top bar names the engine beside the build in every way.

Only the Game Admin changes settings; everyone else sees them.

- *Save changes to this game* changes the game in progress at once, and every airline is told in its messages (for example *Game Admin changed the settings of this game on 1 Mar 1948: Connections.MaxLegs 4 -> 3.*).
- Settings that belong to a game's start are marked *fixed at the start* and change for new games only.
- *Save changes for new games* keeps the changes, between runs too, for every new game; data/config.json itself is never written.
- *Reset this game to defaults* and *Reset new games to defaults* go back to data/config.json.

Type a value as it is shown: a number (commas and $ are allowed), true or false, text, or a list in brackets such as [1950, 2000]. A value of the wrong kind is refused, saying how to write it. The page also has the sections *Historical data: fuel prices* and *Historical data: airline pay* (section 20).

#### 10.11 Market studies

At the end of the Routes page, *Market study* buys a study of any city pair, whether you hold its landing rights or not. Type the two cities (ATL-NYC, or Atlanta, Boston) and press *Quick study* or *Detailed study*. A study tells how many people want to travel between the two cities each month, each way, in first class, economy and cargo (100 kg), at the reference fares (shown with it), and which airlines fly the pair now, with their monthly seats, departures and fares, and whether each has changed its cabin layout from the one it started with.

| | Quick study | Detailed study |
| --- | --- | --- |
| Price (1946 dollars, growing with prices) | $1,000 | $5,000 |
| Error (one standard deviation) | about ±25% | about ±5% |
| Also tells | | the market a year from now (with today's economic cycle) and the travellers at 75%, 100%, 125% and 150% of the reference fare |

Each class and direction of a study is off by its own error: about one figure in three is off by more than the error, and none by more than 2.5 times it. The errors come from the study's own random numbers, so buying a study changes nothing else in the game, and the same study bought twice in one month says the same thing. The price is paid at once (refused if the cash is short), shows in the month's cash as *Market studies*, and is an expense for income tax. The airline keeps its latest 20 studies under the box. The settings are the MarketStudy block of data/config.json.

**Cabin layouts.** Every study also gives cabin layouts:

- **for the pair named:** when you fly that leg, for your busiest route that flies it, with its aircraft; when you do not, for a new nonstop route between the two cities, with as many aircraft as *Try a route* picks;
- **for your busiest route** (the one that carried the most units last month).

For each type that can fly the route it gives the cabin layout that earns most: first class and cargo each tried from 0 to 50% of the units, valued by the Route outlook's projection (10.1). The table shows the best layout and its seats, the profit per month and per aircraft, your own layout with its profit, and the gain. The order of the layouts is more reliable than their dollars. On the Fleet page, the *Market research* link beside *Make default split* opens the study box, and its *Explanation* shows the layouts from your latest study.

**Cabin layout studies twice a year.** With *Cabin layout studies* ticked (Routes page, under *Market study*; off unless you tick it), every 1 January and 1 July the airline buys a detailed study of its own cabin layout. It takes the type of its newest aircraft and every route that type flies, and the layout with the highest summed projected profit over all of them becomes its default split, used for every aircraft it buys from then on. Aircraft already flying keep their cabins. When the airline cannot afford the study, or has no aircraft on a route, none is made. Once you fly five or more routes with your newest type, the Fleet page points to the switch.

**Saving a study.** Each study's card has *spreadsheet (.csv)* and *page (.html)* links; the browser saves the file, named after the study (*study_NYC-LON_1950-10-08_detailed.csv*).

*Try a route*, higher on the Routes page, estimates what one route would carry; a study measures the market itself.

#### 10.12 Not started and started; the start save

A game is **not started** until you press a clock button. Until then the top bar shows *▷ not started*, and the Game page says *This game (set up now, not started)*. While it is not started:

- the Game page's *Aircraft types for this game (not started yet)* is a box of ticks, one for every catalogue type, with the *Classic twelve*, *Standard* and *All* buttons; a tick sets the game up again with it;
- a change in the Players table that only a new game can take sets the game up again too (10.5);
- in Classic and the Enhanced Game each set-up draws a new seed from the clock; the seed is fixed when the game starts. A shuffled world keeps its world seed until a game starts with it.

Setting the game up again would undo what the human airlines bought, ordered or bid that day. When there is any, the Game page asks *Set up again?* with two buttons, *Set up again and undo your N purchases* and *Keep the game as it is* (the changes then wait for the next new game, and a line names them). In a Regional game, an active airline with no territory ticked is a step not yet done: the status line says *Still to do for the Regional game: tick a territory for ...*.

The choices in *Start a new game* (home base, world, seeds, start and end) apply only when you press its Start button, which deals a new game with them.

**The start save.** When a clock button starts the game, and *Save the game automatically* is ticked, the game is first saved as Auto\_Start\_YYYY\_MM\_DD\_HHMMSS (named by the computer's clock). Loaded, it is the game as set up, not started, so you can change the set-up or play the first day again. The latest five start saves are kept.

**No policy chosen.** When you press the first clock button of a game not started and a human airline's policy is Off, the game asks first: nothing will buy landing rights, order aircraft or make routes for it. Choose a policy (the box's link opens the Policy page) and press the clock button again, or press *Play it by hand and start the game*. The game asks only once.

#### 10.13 The end of the game

The game ends on 31 December of its last year (2010 unless the Game page sets another). The Game page's *End of this game* box takes a new last year for the game in progress, earlier or later. A game already over can be extended the same way: GAME OVER is lifted, and the clock plays on to the new end, where the final ranking comes again.

Near the end:

- the Airports page warns when rights bought now would become usable only after the game ends (*Landing rights bought now become usable on 1 Feb 1951, after this game ends on 31 Dec 1950: no route could use them*), and a hand order of an aircraft that would arrive after the end is warned too;
- the route study and Best new routes rank only the types that would be delivered before the end; a policy pays no attention to the end: it may buy rights usable only after the end and order aircraft delivered after it (Choose, 11.8), since the game can be carried on from its last save;
- the idle-cash note (10.17) stops once no type ordered now would arrive with at least three months left.

The game does not otherwise change what it does with cash or orders as the end approaches: that depends on what you want. The guide discusses it (FIRST\_YEARS\_GUIDE, *The last year*).

#### 10.14 Idle aircraft, routes on delivery, and what Try a route warns of

**Assign all idle aircraft.** A button on the Fleet page, beside the line about aircraft without a route (with Route advice on, 10.15). Each aircraft without a route goes where its note advises (1.1), in the order the page lists them: onto one of your routes, or onto a new two-airport route made for it at the end of the day. An aircraft whose best place would not earn a profit, its ownership counted, stays where it is, and the answer names it with the loss: you decide whether to keep it, fly it at a loss, or sell it. Advice considers only places the aircraft can reach from where it stands, directly or after a repositioning flight (11.15).

**Route on delivery.** The Fleet page's order form has a list *Route on delivery*: one of your routes, or none. The aircraft joins that route the day it is delivered (with a repositioning flight when the route does not touch your home base), and the clock does not stop for it. The form keeps the route chosen for the last order, so ordering several aircraft for one route needs one choice. The *On order* list shows each order's route with a list to change it until delivery. A route the type cannot fly is refused. If the route has gone by the delivery day, the aircraft waits at home, a message says why, and the clock stops. An order may also name an aircraft *To replace*: with a route, the new aircraft joins that route and the old one is sold; with none, it takes the old one's route. When another airline begins flying a city pair of the route an order joins, the messages say so and the order's row keeps the note until delivery.

**Try a route warns of:**

- **an airport that cannot be had:** every landing-right slot taken, or outside your territory (*you cannot get landing rights at Philadelphia (PHL) now: all 2 landing-right slots there are taken (by ...)*);
- **what your own routes would lose:** for the best row, each of your routes that touches one of its airports is projected with the new route and without it, and the difference given (*with 1 DC-4, it would take about 339 passengers per month from your route R0001 (NYC-BOS), which would earn about $4,013 per month less*), with what your airline as a whole would gain. The Analytical Tool's *Network effect (flow model)* gives the same kind of answer from a whole month solved by the flow model (16);
- **when the aircraft would arrive:** an aircraft ordered today arrives months later, and computer airlines often open busy pairs meanwhile (*A DC-4 ordered today would arrive about 1 Aug 1946 (6 months from now); the estimate is today's*), with the other airlines' aircraft on the route's pairs today.

#### 10.15 Route advice

**Route advice** is a switch on the Game page, off for new games, and the computer airlines play by the same rule. Working out the best routes yourself, from how big each market is, is part of the game; advice does it for you.

**With advice off**, the game does not search every pair of airports for you: the Fleet page's note for an aircraft without a route says only what it costs on the ground and points to *Try a route*, and *Best new routes between your airports* is not worked out for free. What stays: *Try a route* with all its figures, the Route outlook of your own routes, market studies (10.11), the Map's circles (each airport's market) and the Airports page's prices, which follow the market.

**The route study.** With advice off, *Best new routes between your airports* can be bought, at a detailed study's price: *Buy a route study* on Reports, Routes considered. It is the table *Work them out* gives with advice on, kept with its date, and its rows have their *Create* buttons. It ranks every pair where you hold landing rights, usable now or still waiting (a *Possible* column says *now* or *from* the day). The *Type* box limits it to one type, any type of the game: a type you own is studied whether or not it is still on sale; one you can neither order nor own is studied only after you confirm. Every study bought is kept, numbered, under *Your route studies*; *Show* opens one. A second study of the same kind on the same day is refused, and nothing is charged.

**Idle cash.** After three months with nothing on order, room in the fleet and cash for the cheapest aircraft on sale, the cash box says so (*idle 3 months, nothing on order*), and a line under the top bar on every page offers **Buy a route study** (with advice on, a link to Best new routes instead); **Not now** hides it until next month.

**The computers play by the same rule.** A computer, and any player's policy, picks the pairs to try from what every player sees: the market at each end and the distance. A rule of thumb (`advice.guess_market`) guesses the traffic from the two markets, the distance and the year; then only the best few (*Shortlist*, 8) are tried with the game's own estimate, the one Try a route gives. The pairs a route study the airline bought found profitable (in the last *StudyMonths*, 24) take the first places on that shortlist, ahead of the rule of thumb's, in every policy: a study changes which pairs are tried, not how many, so a policy takes no longer with it. Spend (11.6) also weighs every pair a study found profitable for a new aircraft, beside the best few by the rule of thumb, even a pair that does not touch the home base; and with Mix on (11.7), a turn of a kind for which the airline's latest study found no route that pays for its aircraft (its profit over Choose's *PaybackMonths* is less than the price of the aircraft it needs) goes to the other kind, or goes by if the other kind has nothing worth buying. The policy order *Buy route studies* (11.33) buys them; the Route outlook does not use the shortlist. Fares are public, so the guess uses the game's reference fares. The settings are under *RouteAdvice* in config.json (CONFIG.md).

**When to turn it on.** Advice is a convenience that saves work when you are testing something other than how routes earn. Turning it on or off takes effect at once, and the Game page remembers the choice for new games.

#### 10.16 Landing rights on the Airports page

The Airports page tells you what you need to choose an airport. Since build 104 its heading is only *Landing rights*, and the lines that explain the wait, the draft and the market are behind a **?** button beside it: resting the pointer on it shows them, and pressing it opens a box with *Close* (Esc also closes it; the box can be dragged). A second **?** beside *Distances on this page from* says that the *Miles from* columns and the distance sorts use that airport.

- **the wait:** behind the **?**, when rights bought today become usable (*Rights bought today: usable from 01 Aug 1947 (a wait of 9 months, the same for every airline).*) and, while the wait is growing, what it will be next month;
- **each airport's market**, beside its price (the price follows the market, but a cheap airport may be cheap because its market is small), with *Sort by* market (largest first) among the choices;
- **slots:** *1 slot left* for an airport with one slot left, and, behind *List airports not for sale*, the airports where every slot is taken and who holds them; a slot frees up when its airline sells it;
- **the order:** the airports for sale are listed nearest first (distance from the airport in *Distances on this page from*) unless another sort is chosen; the table of them is behind *Show table*.

**Two choice boxes.** The *First choice* and *Second choice* boxes are always on the page, one under the other, so the page does not move when you choose. A queued choice stays in its box, which is then fixed, and its button becomes *Cancel*; cancelling (there, or in *Waiting for the end of today*) empties the box again. **A second choice** is queued on the 1st, before the draft, and bought only if the first choice is full at your turn; it may be queued before the first, and with no first choice at the draft it is bought as one. On other days the box is greyed out. While both boxes are open they share one button, *Submit choices* (key Y): it buys the airport in the First choice box and queues the one in the Second choice box, the first before the second; either box may be left empty (a refused first choice queues no second choice, which would otherwise be bought as the only one). Cash available counts the second choice only for what it costs above the pick. A second choice not needed is dropped with a message. The computers do not use it: their policy picks at their turn, knowing what was taken.

The red line *Landing rights not bought* (1.3) goes at the next month's draft or when you press OK.

#### 10.17 Cash, net worth and the monthly statement

- **The statement's cash rows.** A month's ownership charge comes off the cash on its 1st. The statement's first cash row is *Cash at start of month, before its ownership charge*, and the statement of a month just finished ends with the next month's charge and the cash after it, which is the cash the new month began with.
- **A sale to come.** A sale is made at the end of the day, and an aircraft in the air is sold when it lands (2.7); the answer says which (*it is in the air: sold when it lands at CHI, about 04 Jan 1946 12:00*). Until then its money is not in Cash available, and the cash box says *sale to come: about $96,667, when made*.
- **Net worth, part by part.** Reports, *All airlines* has a second table with each airline's net worth in parts: cash, aircraft at sale value, orders at refund value, landing rights at the bank's bid, and income tax owed (taken off). Its *Airports* column counts rights usable now and *Pending* those still waiting.
- **Idle cash** is said in the cash box and in a line on every page (10.15).

#### 10.18 Routes: names, waiting routes and repeats

- **Names.** Every page and message names a route by its id and its airports: *R0117 (BOS-LAX)*, or *R0003 Windy (ATL-CHI)* for a route you renamed. Lists of routes add whether it repeats or is flown once. A route made without a name is named by its stops (*LON-MUC*); a name already used gets *(2)*, *(3)* after it. While you choose the stops under *Create a route*, the *Name* box suggests that name (*NYC-GOH-LON-GOH*). The route card says *Route R1234 LON-PAR (London-Paris)*.
- **Waiting for the end of today.** A route asked for today is made at the end of today. Until then it is a row of *Your routes*, marked *⏳ waiting*, with a *Cancel* button. Asking for another route with its name is refused with the route's id.
- **No duplicate new routes.** Best new routes leaves out every pair you fly now, in either direction, and *Create* makes no second route for a pair flown or already asked for today. A route made by hand with the same airports as one you have is still made (another order of stops may be wanted), and the answer names the other route.
- **Deleting a route** that an order names as its route on delivery says so: that aircraft waits at home when delivered unless another route is chosen.
- **Your routes** on the Routes page has one row per route: Route, Name, Stops, Legs, Miles, Aircraft, *Keep last* and a *Details* link to the route's legs, fares and through tickets.
- **Keep last.** Each route has a *Keep last* tick box (off unless ticked; in *Your routes*, and on *Create a route* for a new one). While it is ticked, no policy order takes the route's last aircraft off it (by moving, selling or trading it in), changes its stops (Improve routes, Serve's milk runs) or deletes the route, so a skeleton network keeps its structure, for example for coverage. Every airline's routes have it, the computers' too. Unticked, the policy may change its stops, take every aircraft off the route, and delete it once it is empty, whoever made it (11.29).

#### 10.19 Two or more people on one screen

With two or more human airlines in the game:

- **Take turns.** The Game page offers *Take turns*, with the turn's length: a day, a week, to the next 1st or 15th, or a month. The top bar then shows *End my turn* in place of the clock buttons, the date the turn plays to, the airlines still to move (and how long ago the others ended), and this month's draft order. When every human airline has ended its turn, the clock plays the turn. An airline that has ended its turn is told so if it tries to act; *Take back my turn* undoes the end. When the clock stops early for lost picks in the draft, only the airlines concerned owe a turn.
- **The hand-over page** (since build 104b, one screen only, not a network game). *End my turn* leaves a page with no airline's figures: who has ended, whether the clock is playing the turn, who is still to move, and an *I am ...* button for each human airline. The next person presses their own; until someone does, every page shows the hand-over page.
- **Acting as another person's airline** asks first (*Act as Bob* or *Stay as Ann*), and both airlines' messages say so.
- **Each airline's own last search** (Try a route, Reports and the others) is kept for that airline.

#### 10.20 Network play

Several people can play over a network, each in a browser of their own. The host starts the game with `run.py --network` (INSTALL, section 5). Every page then asks for a join code before it shows anything.

- **The host's code**, printed when the game starts, opens the whole game: any airline, Game Admin, the set-up and the clock.
- **Each human airline has its own code**, which the host gives out from the Game page's *Network play* box, as the code or as a link ending in *?join=* and the code. A browser keeps it as a cookie; a script sends it in the header *X-AirlineSim-Seat*. A wrong code opens nothing and costs a second.
- **An airline's seat** plays only that airline: the top bar says *network game, playing* and its name, with *Leave*. It may press every button that plays its airline, *End my turn* and *Take back my turn*, and its own page settings. The set-up (Players table, types, Take turns, new game, load, save, Settings) and the clock buttons are the host's.
- **Each seat has its own page state**: the airline, its status line, each page's last choices and the text size.
- **Waiting.** With Take turns on, a page checks every 5 seconds whether the turn has moved on and draws itself again (or, while you are typing, says *The turn has moved on* with *Show it*).
- **The host** sees when each seat was last seen and on which page, can give an airline a *New code*, and has *End its turn* for a player who is away. The codes are kept in saves/netplay.json between runs.

#### 10.21 Pages that keep their place

- **Every button and selection** brings the page back where it was: the window's scroll, the scroll inside each long table's box, and the box that had the focus. A button that does something without opening another page (*Create* in a route study, the alert lines' *OK* and *Not now*, the clock buttons) leaves you on the same page. A page goes elsewhere only when a refusal sends it to the line to fix, the answer opens a place of its own on the page, or the button is meant to take you elsewhere.
- **Pages reopen where you left them** in this browser tab, and the aircraft window keeps one place for every aircraft.
- **Choices not yet used are kept.** Each switch on the Game page (Route advice, Stop the clock, Sound, the weekly split and the rest) is sent as soon as it is ticked; the choices typed into *Start a new game* and not yet used (*World*, *Home base*, the last year and the other boxes) are kept in the browser tab and put back.
- **A button pressed once** greys out its form at once and is outlined and ticked, so a second press is not sent.
- **Long lists** (more than 12 entries) open as a box on the page, 14 entries high, with a scroll bar always shown; the arrow keys and Enter choose, Esc closes.
- **Notes said once:** a note that would repeat down a table is written once in a notes box, and each cell says *(see note N)*. On the Fleet page the advice for aircraft without a route is in a box above the table.

#### 10.22 Playing days, weeks, months or years

The box beside the clock buttons has a number and a unit: *days*, *weeks*, *months* or *years*, and its button reads *Play*. Months and years are calendar months: *3 months* from 15 January 1950 is 90 days, to 15 April; a day the month lacks becomes its last day. While it runs, the top bar names the run by both (*3 months (90 days)*). The /api button *advance* takes *unit* and *days n*.

#### 10.23 Swappable methods

Each important task is a *slot* with named *methods* that take the same arguments and give the same kind of answer. The game calls the slot, not a method, so a new technique is one more method, and comparing two is changing one name. The slots so far:

- *airport_rank*: how Expand by range scores an airport it could buy (profit, population, market, coverage, hub and hub\_profit; the order's *rank*, 11.20);
- *line_search*: how a policy grows a line of stops from a seed (local, the add-drop-swap search);
- *path*: the fewest-stop line between two airports too far apart for one leg (fewest_stops).

A slot's method is chosen by the order's setting where it has one, else by the config's `Methods` = {slot: name}, which a test harness sets and a save keeps. DESIGN section 12 says how to add one.

**rank=hub** scores an airport by its share of the leading eigenvector of the matrix whose entry for airports i and j is the square root of the product of their markets when they are within the airline's reach of each other, and 0 otherwise. An airport scores high when it is within one leg of big markets that are themselves within one leg of big markets; the best-connected airport scores 1 (at 1,000 miles in 1946: New York 1.00, Chicago 0.81, Philadelphia 0.66). **rank=hub_profit** buys only where the best new route pays, scored by the profit ranking times a factor from 0.5 (the least connected airport) to 1 (the best connected). In the goal tests rank=hub alone did worse than profit for Autopilot, and hub\_profit helped one airline when the others ranked by profit but left all four poorer when all used it, so Autopilot's default stays rank=profit.

### 11. Playing by policy

A policy is a short list of standing orders the game carries out for an airline every day, after the flights and before the queued actions, through the same actions you use. Subsections 11.2 to 11.14 describe the orders in the order the game runs them (Buy also is in 11.22, Trim losers, which runs just before Spend, in 11.25, Auctions in 11.27, Serve in 11.29, Rescue in 11.30 and Profit guard in 11.31), each with a table of lines as you would type them in *As text* on the Policy page. Subsection 11.28 describes the Policy page itself, part by part.

Each decision about buying aircraft is made by exactly one order: Reserve (how much cash is kept), Spend (how much of the rest, and when), Mix (which kind), Choose (which type), Trim losers (when to give up on an aircraft) and Replace (when to trade up). A policy lists every order, even when off (11.26). The computer airlines play by these same orders (11.20), so no airline decides by hidden code. Section 12 lists every order and setting from A to Z.

#### 11.1 Modes and policy lines

Each order is **Off**, **Suggest** or **Act**. With Suggest, the order proposes what it would do under *Waiting for you* on the Policy page, and nothing happens until you press OK; Dismiss drops it, and the decision log has a *Bring back* button beside a dismissed proposal, which puts it back under *Waiting for you*. With Act, it does it and tells you, with a *Why?* link on the Messages page.

A line of policy text is the order's name, its mode, then any settings as `name=value`. A line without a mode acts. Capitals, spaces, underscores and dashes in names don't matter, so `max_stops`, `MaxStops` and `max-stops` are the same. A setting you leave out keeps its default. Each order's subsection has a *Settings* table with every setting, every value it takes and its default; section 12 lists them all from A to Z. On/off settings take on or off (also yes/no, true/false, 1/0); a number may have a decimal point (0.5) unless the table says a whole number; and amounts may be written with $ and commas. Spaces around = do not matter: `max_loss = 20000`, `max_loss= 20000` and `max_loss =20000` all read as `max_loss=20000`. An = followed by another setting, as in `chains= from=1947-06`, is an empty value. A dash typed between airports or in a type's name (– or —, as a word processor may turn a hyphen into) reads as a hyphen, here and in *Try a route*.

| Line as typed | What it does |
| --- | --- |
| `Spacing act` | the order acts: it does the work and logs why |
| `Spacing suggest` | the order proposes, and waits for your OK or Dismiss |
| `Spacing off` | the order does nothing (every order is listed, even when off: 11.26) |
| `Spacing` | a line without a mode acts |
| `RouteIdle act min_profit=$5,000` | a setting written with $ and a comma, the same as `min_profit=5000` |
| `RouteIdle act min_profit = 5000` | spaces around = do not matter |
| `# buy the west coast first` | a note: everything after # is ignored |

#### 11.2 Buy these first (BuyFirst)

Buy these first, Gateways, Buy also (11.22) and Expand by range all run at your turn in the landing-rights draft on the 1st (1.3). Together they buy one airport per month, and the first of them that finds one buys it, in this order: Buy these first, Gateways, Buy also, Expand by range.

Your list of entries is tried in order every month:
- An entry (NYC, WAS) buys the first of its airports you do not hold that has a free slot, and is then done. An entry whose airports you all hold is done too.
- An entry in double parentheses, ((CHI, DEN)), buys every one of its airports, one per month, before the next entry.
- An entry that can buy nothing this month (its airports full or not open yet) passes the month to the next entry and is tried first again next month.
- An airport can be given by its code or its name, such as (New Orleans, Azores) (11.23). A line such as WestCoast = (LAX, SFO) names a group of airports that entries, chains and other groups can use (11.17).
- An entry remembers what it bought by its words, not by its place in the list, so deleting or adding another entry does not make it buy again.

**Asking you.** With Alert, (LAX, SFO, Alert), the clock stops and asks you the first time the entry is stuck, and the policy buys nothing more that month, so the choice is yours. After that the entry passes the month on like one without Alert, so the policy needs no editing to go on. The Alert comes back only when you change that entry's own words; editing other entries does not bring it back. AlertAlways asks every month the entry is stuck, and AlertOnce is another name for Alert.

With *AskWhenDone* on, the clock also stops once when the list can buy nothing more: every entry is done, or every entry left is stuck on airports that are all full. The next rights order (Gateways, Expand by range) may still buy that month, so the question costs no purchase.

When none of your landing-rights orders finds an airport at your draft turn, the clock stops the first time in a game, and after that a game message is sent each month instead while the clock runs on. Expand by range's *ask\_when\_none* changes this (11.4): never only sends the message, always stops the clock every month. When *AskWhenDone* has asked, that was the stop.

**Single parentheses and Serve.** An entry of several airports in single parentheses buys only one of them, so a city that Serve (11.29) needs may never be bought. When a Serve city is in such an entry, *Use this policy for now* ends with a warning such as: "(NYC, LON, TYO) with only single parentheses buys only the first one available. Serve needs all three; write either NYC, LON, TYO with no parentheses or ((NYC, LON, TYO)) with double parentheses." Serve's own "waiting for rights" line in the decision log names the entry that is already done and what it bought.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `list` | entries separated by commas. (A, B) buys the first airport of the entry you do not hold that is free, then the entry is done; ((A, B)) buys every one of them, one per month. Inside an entry: airport codes or names, group names, and Alert (also written AlertOnce) or AlertAlways. Empty: buys nothing | (empty) | the entries, for example (NYC, WAS, Alert), (DFW, CHI), ((WestCoast)) |
| `ask_when_done` | on or off | off | stop the clock and ask you once when the list can buy nothing more: every entry is done or its airports are full (otherwise the next rights order takes over) |

| Line as typed | What it does |
| --- | --- |
| `BuyFirst act list=(NYC, WAS)` | one entry: buys New York, or Washington if New York is yours already or full; then the entry is done |
| `BuyFirst act list=(NYC, WAS), (DFW, CHI)` | two entries, tried in order each month: once the first is done, the second buys Dallas or Chicago |
| `BuyFirst act list=((CHI, DTT, PIT))` | a buy-all entry (double parentheses): Chicago, Detroit and Pittsburgh, one per month, before any later entry |
| `BuyFirst act list=((WestCoast)), (JAX, MIA)` | a named group as a buy-all entry (WestCoast = (LAX, SFO) on a line of its own), then Jacksonville or Miami |
| `BuyFirst act list=(NYC, Alert), (BOS)` | the first month New York can't be bought, the clock stops and asks you, and nothing else is bought that month; after that, Boston gets the month, as without Alert |
| `BuyFirst act list=(NYC, AlertAlways), (BOS)` | every month New York can't be bought, the clock stops and asks you; Boston is never bought while New York is stuck |
| `BuyFirst act list=(NYC), (BOS)` | without Alert: when New York is full, Boston gets the month, and New York is tried first again next month |
| `BuyFirst act list=(NYC, WAS) ask_when_done=on` | the clock also stops once when the list can buy nothing more (every entry done, or the ones left full), so you can extend the list |
| `BuyFirst suggest list=(NYC, WAS)` | proposes the purchase under *Waiting for you* instead of making it |

#### 11.3 Gateways

Chains of stepping stones, such as ((SFO, HNL, AWK, GUM)), bought in chain order from the month in *From* (empty: at once), whether or not an aircraft can reach them yet, because each airport has only two slots. A full airport is reported once and passed over. Chains are written in double parentheses, as Buy these first writes an entry that buys every one of its airports in order. A chain in single parentheses is read as a chain too, and *Use this text* then suggests the double form.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `chains` | chains in double parentheses separated by commas, such as ((SFO, HNL, AWK, GUM)), ((GOH, PDL)): airport codes or names, and group names (a chain in single parentheses is read the same). Empty: buys nothing | (empty) | chains in order, each in double parentheses, for example ((SFO, HNL, AWK, GUM)), ((GOH, PDL)) |
| `from` | a month as year-month, such as 1947-06; empty: at once | (empty) | first month to buy in, as 1947-06 (empty: at once) |

| Line as typed | What it does |
| --- | --- |
| `Gateways act chains=((SFO, HNL, AWK, GUM))` | buys San Francisco, Honolulu, Wake and Guam in that order, one per month, starting at once |
| `Gateways act chains=((SFO, HNL, AWK, GUM)), ((BOS, YQX, SNN, LON))` | two chains: the Pacific one first, then the North Atlantic one |
| `Gateways act chains=((BOS, YQX, SNN, LON)) from=1946-07` | starts buying in July 1946 |
| `Gateways suggest chains=((SFO, HNL))` | proposes each purchase instead of making it |
| `Gateways act chains=(SFO, HNL)` | single parentheses: read the same as ((SFO, HNL)), with a warning suggesting the double form |

#### 11.4 Expand by range (ExpandByRange)

Buys the airport within reach of one you hold whose best new two-airport route promises the most profit per month, less a twelfth of its price. Reach is the longest range of the aircraft you own or have on order; *MinShare* and *MaxShare* keep the nearest airport you hold between those shares of it, and *MaxPrice* caps the price. The settings below change what counts as within reach, how the candidates are ranked, and when the order holds back.

**Only pairs your aircraft can get to.** With *FromHome* on (the default), a pair is valued only with a type an aircraft of which can get there from your home base, flying legs within its range through airports where you hold landing rights (the test Choose uses, 11.8). An airport in range of one you hold but out of reach of your aircraft is passed over, and the decision log names it. So an airline based in Atlanta with DC-3s does not buy Zurich for a DC-3 route to London it could never fly. *FromHome*=off counts a type wherever its range covers the pair.

**Which types count.** *Reach*=fleet (the default) judges the types you own or have on order. *Reach*=affordable also judges the types on sale that the cash above the Reserve could still buy after paying for the rights, so an airline whose own type pays nowhere looks at the types it could buy. Autopilot and Coverage use reach=affordable. For example, an airline in Asia and Pacific that starts with one DC-4, which pays on no route from its airports in 1946, buys nothing with reach=fleet; with reach=affordable it finds the DC-3 routes that pay. For an airline made active after the game's first month, the first airport after the home base counts only the types it owns, so that its aircraft have somewhere to fly at once.

**Near usable airports first.** With *PreferUsable* on (the default), candidates within reach of an airport whose landing rights you can use now come before those within reach only of rights bought but not yet usable; within each group the best comes first. A gateway bought ahead still opens the way, but the airline fills in around the airports it flies before it builds out from one it cannot use yet. The decision log says when this changed the order.

**Rank: how candidates are ordered.**
- *profit* (the default): by the best new route less a twelfth of the price, as above.
- *population*: by the largest city.
- *market*: by population times income per head, the nearest to how demand is made (9). With population or market the best route need not pay yet: the order buys the largest airport it can reach, and the decision log gives the estimate for its best route.
- *coverage*: the airport that serves most new people for the money (below).
- *hub*: by how well connected an airport is at the airline's reach, by the markets within one leg of it and of them (10.23). As with market, the best route need not pay yet.
- *hub\_profit*: the profit ranking times 0.5 to 1 by the hub value; it buys only where the best route pays.

**Regions: where it looks.** any (the default), home (the home base's region), or a list of the game's regions, such as NorthAmerica, WesternEurope (the regions are Africa, EastAsia, EasternEurope, LatinAmerica, MiddleEast, NorthAmerica, Oceania, Pacific, SouthAsia, SoutheastAsia and WesternEurope). Rank and regions help most in a shuffled world (10.7), where knowing the real map does not help.

**Anywhere.** *Reach*=any looks at every airport still open, however far from the airports you hold and whatever your aircraft can reach: *MinShare*, *MaxShare* and *FromHome* do not apply, while *Regions*, *MaxPrice*, the reserve and *MaxAirports* still do. With rank=population it buys the largest city still open and with rank=market the biggest market, which is the dearest airport on sale (landing rights are priced by market). With rank=profit it buys the airport whose best new route to one of your airports, flown by a type you own or have on order, pays most. The decision log names the next three, such as *next: TYO (10,419 thousand people), LON (8,333 thousand people), OSA (6,543 thousand people)*.

**Far and bridge.** With reach=any an airline can hold airports none of its aircraft can get to yet: London for an airline in Atlanta with only DC-3s. *Far* is how many airports you may hold that your aircraft cannot reach yet: far=1 holds at most one airport that none of your types, owned or on order, can reach from the home base through your airports (the reach test of *FromHome*); with that one held it buys no more out of reach until one comes within reach, by an airport on the way or a type with more range. far=0 holds none, and far=any (the default) as many as you like. Unlike *max\_airports*, where 0 means no limit, far=0 means none; and *far* counts airports, not distance (*reach*=any decides how far it looks). *Bridge*=on buys first, while you hold a far airport, the airport that brings it within reach (the largest that does), or else the one that gets closest to it; the decision log says so (*bridge: DEN brings ANC within reach of your aircraft*). Both apply only with reach=any. For example, an airline in Atlanta with DC-3s and `ExpandByRange act reach=any rank=population far=1 bridge=on` buys the largest city; when that city is out of reach, it next buys the airport that brings it within reach, and buys no second city out of reach meanwhile.

**Coverage.** *Rank*=coverage buys the airport that serves most new people for the money. Its cost is the rights price less 24 months of the result of its best new route. When that route pays the rights back within 24 months the cost is nothing, and such airports come first, the largest first. Otherwise the airport with most people per dollar of cost comes next, so a small city whose route loses little can come before a large one whose route loses much. Rights are priced by market (people times income), so a poor city gives more people per dollar. It buys even where the best route loses, since the Coverage policy (11.32) lets profitable routes pay for the others. The decision log gives the figure, such as *4,822 thousand people, the rights paid back within 24 months* (Chicago from New York in 1946) or *1,250.4 thousand people per $1 million*.

So that rights are not bought faster than aircraft can serve them, rank=coverage buys only while at most two of the airports whose rights you can use are not yet served (none of your aircraft flies a route through them). Rights still waiting out the rights delay do not count, and nor does an airport that no type you own or could buy with the cash above the Reserve can fly to from another of your airports: it waits for a longer range, not for an aircraft. An aircraft on order counts once it is delivered. The decision log says so once a month (*rank=coverage waits: 3 airports whose rights you can use are not served yet*) and names the airports out of reach (*not counted, out of reach of every type you own or could buy (1000 miles): DRW, MNL, POM, SIN, TYO*).

**Gas stops.** *GasStops* (`gas_stops=N`, 0 = off by default) buys the stops an aircraft needs on the way to a remote market. In a month when no airport within reach has a best new route that pays back its rights within 24 months, it looks at the airports you hold in another region than your home base's (within the home region the ordinary choice fills the gaps) that a type cannot reach from the home base. The types are those you own, have on order or, with reach=affordable, could buy with the cash above the Reserve.
- For each such airport and type it finds the fewest airports to buy on the way, at most N, and values the type there with the quick estimate (11.20): the best route from that airport to another airport you hold within range, or the line from the home base through the stops to it, a month per dollar of the aircraft's price (as Choose weighs a type by its payback).
- A stop is bought only where the type would serve the airport better, by this measure, than every type that reaches it already.
- The type that serves best picks the stop: the one that opens the most people (the populations of the held airports it brings within reach), then the one that needs fewer stops, then the cheaper stop.
- While an airport within reach still pays back its rights within 24 months, that airport is bought first, so a stop is not bought before a reachable large market. Then the stop comes before the ordinary choice. MaxPrice and WithinReserve apply.

The decision log says what a stop opens: *gas stop (gas\_stops=2): YQX lets a DC-4 (range 2,500 miles) reach LON from NYC; of your types it would serve it best for its price*. Gander (1,103 miles from New York, 2,358 from London) is the usual first answer on the North Atlantic; once the Viscount (1,725 miles) is on sale, with Gander held, the next stop is one such as Keflavik or the Azores that lets a Viscount reach London and Paris. The Coverage policy writes gas\_stops=2 (11.32). Unlike *bridge*, it works with any reach, and it is for the aircraft you would fly, not for airports no type can reach.

**The computers' settings.** These reproduce how the computer airlines once chose airports in the Simple policy (11.20). *Estimate*=quick values a pair with the quick estimate (one aircraft flying it out and back, with your default cabin) instead of the route projection. *WithinReserve* buys only rights that the cash above the reserve covers. *MaxAirports* caps the airports you hold, with *PerAircraft* more for each aircraft you own. The limit counts the airports whose landing rights are in force, whether or not a route or an aircraft uses them; airports bought and still waiting for their rights do not count, so a long rights delay does not stop the airline buying aircraft. The decision log says how many usable airports are at the limit and how many more are still waiting. The computers play with prefer\_usable=off.

**When the Reserve leaves no airport.** With *WithinReserve* on, an airport whose price is more than the cash above the Reserve is passed over. When that leaves no airport at all, the decision log says so once a month: *order nothing*, *no airport within the Reserve (within\_reserve=on)*, with what is left to spend above the Reserve (cash, less the Reserve, purchases queued today and income tax kept back) and how many airports cost more. If the tax spent on the 1st is what leaves no cash, the cure is the Reserve's *HoldTax* (11.5), not turning *WithinReserve* off.

**When every route loses.** When the order finds airports within reach but every new route to them loses money, the decision log and the month's message say so, once a month: how many airports it found, and the best of them with its route, type and monthly estimate, less a twelfth of the price. It then says what would help. With *Reach*=fleet it looks at the types on sale that the cash above the Reserve could buy, and if one of them would pay, it says that reach=affordable would look at them too and names the type and the route. Otherwise, or when reach=affordable is already in use, it says that no type on sale that the cash above the Reserve could buy pays from your airports.

**A pair of new airports when nothing else pays.** When no route between a new airport and one you hold pays (with rank=profit and reach other than any), the order also looks at routes between two airports you do not hold: the first one an aircraft can get to from your home base (with *FromHome* on), the second within the type's range of it. It buys the first airport of the best pair whose monthly profit, less a twelfth of both rights prices, is above zero; the next month the second airport scores as an ordinary candidate, a paying route to an airport you hold. This keeps an airline that holds only a poor home city from standing still. The quick estimate ranks every pair and the best five are valued with the full one; it is worked out once a month, and the decision log names the pair.

**Asking when nothing is found.** With *AskWhenNone*=once (the default) the clock stops the first time in the game that no landing-rights order finds an airport, and then a message is sent each month; with never it only sends the message; with always the clock stops and asks every month.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `min_share` | a number from 0 to 1 | 0 | nearest, as a share of that range (0.75 = only airports at least 75% of the range away) |
| `max_share` | a number from 0 to 1, at least min_share | 1 | furthest, as a share of that range |
| `max_price` | dollars, 0 or more; 0: no limit | 0 | dearest landing rights it buys (0 = no limit) |
| `estimate` | projected or quick | projected | projected: the game's route projection; quick: the computers' quick estimate (one aircraft flying the pair out and back, with your default cabin) |
| `reach` | fleet, affordable or any | fleet | types judged: fleet (owned or on order) or affordable (owned, plus the types on sale that the cash above the Reserve could still buy after paying for the rights) or any (every free airport, however far; MinShare, MaxShare and FromHome do not apply) |
| `from_home` | on or off | on | on: a type counts for an airport only where an aircraft of it can get there from the home base through your airports; off: wherever its range covers the pair |
| `within_reserve` | on or off | off | on: buys only landing rights that the cash above the Reserve covers |
| `max_airports` | a whole number, 0 or more; 0: no limit | 0 | buy no airport while this many are usable (rights in force; ones still waiting do not count) (0: no limit) |
| `per_aircraft` | a number, 0 or more, such as 0.5 or 2; counts only when max_airports is above 0 (max_airports=0 is no limit) | 0 | with MaxAirports: this many more for each aircraft owned (max_airports=2 per_aircraft=2: 2 + 2 per aircraft). No effect when max_airports=0, since that means no limit |
| `prefer_usable` | on or off | on | on: airports within reach of one whose landing rights you can use now come before those near only rights bought but not yet usable |
| `rank` | profit, population, market, coverage, hub or hub_profit | profit | profit: the best new route less a twelfth of the price; population: the largest city; market: population times income per head to the power 1.5 (as demand is made); coverage: most people per dollar: population over the rights price plus 24 months of the best route's loss; hub: the best-connected airport at the airline's reach, by the markets within one leg of it and of them (methods.py); hub_profit: profit times 0.5 to 1 by how well connected |
| `regions` | any; home; or one or more regions separated by commas: Africa, EastAsia, EasternEurope, LatinAmerica, MiddleEast, NorthAmerica, Oceania, Pacific, SouthAsia, SoutheastAsia, WesternEurope | any | where it looks: any, home (the home base's region) or regions such as NorthAmerica, WesternEurope |
| `ask_when_none` | once, never or always | once | when no landing-rights order finds an airport in a month: once stops the clock and asks the first time in the game, then sends a message each month; never only sends the message; always stops the clock and asks every month |
| `far` | any (the default: as many as you like), or a whole number, 0 or more, such as 1 (0: none); counts only with reach=any | any | how many airports you may hold that your aircraft cannot reach yet (any: as many as you like; 0: none). Counts only with reach=any. Cannot reach means none of your types, owned or on order, gets there from the home base; with that many held it buys no more out of reach until one comes within reach |
| `bridge` | on or off | off | on: while you hold an airport none of your types can reach, buy first the airport that brings it within reach (the largest such), else the one that gets closest to it |
| `gas_stops` | a whole number, 0 or more, such as 2: the most stops it may buy to reach one airport (0, the default: off) | 0 | 0: off; N: in a month when no airport within reach pays back its rights within 24 months, buy a gas stop: an airport that, with at most N-1 more, lets the type that would serve a held airport outside your home region best for its price (owned, on order or, reach=affordable, one you could buy) reach it from the home base (Gander lets a DC-4 fly New York to London) |

| Line as typed | What it does |
| --- | --- |
| `ExpandByRange act` | buys the most promising airport within reach each month, at any price |
| `ExpandByRange act max_price=10000` | only landing rights at $10,000 or less |
| `ExpandByRange act min_share=0.75` | only airports at least 75% of your longest range from the nearest airport you hold: long hops |
| `ExpandByRange act max_share=0.5` | only airports within half your longest range: filling in near home |
| `ExpandByRange suggest` | proposes each purchase instead of making it |
| `ExpandByRange act from_home=off` | values a pair with any type whose range covers it, reachable from home or not |
| `ExpandByRange act within_reserve=on max_airports=2 per_aircraft=2` | buys only what the cash above the reserve covers, and buys no airport while it can use 2 airports plus 2 per aircraft owned |
| `ExpandByRange act estimate=quick reach=affordable` | values pairs the computers' way: the quick estimate, with the types you could afford |
| `ExpandByRange act rank=market regions=home` | buys the biggest market within reach in the home base's region |
| `ExpandByRange act rank=hub` | buys the best-connected airport within reach: the one nearest to the most market by one leg and two (10.23) |
| `ExpandByRange act rank=hub_profit` | buys where the best new route pays, preferring well-connected airports (10.23) |
| `ExpandByRange act rank=population regions=NorthAmerica, WesternEurope` | buys the largest city within reach in North America or Western Europe |
| `ExpandByRange act prefer_usable=off` | does not put airports near usable rights first (the computers' way) |
| `ExpandByRange act ask_when_none=never` | when no landing-rights order finds an airport, sends a message and never stops the clock (11.2) |
| `ExpandByRange act ask_when_none=always` | stops the clock and asks every month no landing-rights order finds an airport |
| `ExpandByRange act reach=any rank=population` | buys the largest city still open, anywhere in the world |
| `ExpandByRange act reach=any rank=population far=1 bridge=on` | buys the largest city anywhere, then the airports that bring it within reach before another out of reach |
| `ExpandByRange act reach=any rank=market far=0` | buys the biggest market among the airports your types can reach |
| `ExpandByRange act rank=coverage reach=affordable gas_stops=2` | once no airport within reach pays back its rights within 24 months, buys a gas stop that lets the type that would serve a remote airport you hold best reach it, with at most two stops (the Coverage policy) |

#### 11.5 Reserve (Reserve)

The cash always kept back from the aircraft purchases the policy makes (Spend, Mix's trade-ins and Replace): nothing is ordered that would take cash, less what is already committed today, below *Amount* plus *Months* times last month's operating costs. It is one number for the whole airline. *CashShare* adds a share of cash, such as 0.2 for a fifth; with *Largest* on the reserve is the largest of the three parts instead of their sum; and with *PriceLevel* on, *Amount* is in 1946 dollars and grows with prices. The computers keep the largest of $5,000 at 1946 prices, 0.15 months of costs and a fifth of their cash.

**Landing rights are not held back by it**: a landing-rights order buys whenever cash covers the price, so a gateway is never delayed. Of the landing-rights orders only Expand by range with *WithinReserve* heeds it, and Auctions bids within it. An order the reserve stops waits, and the decision log says so once a month. Suggest works as Act here. With the order off there is no reserve.

**The tax building up (HoldTax).** With taxes on (6.2), the income tax on this month's income is owed only at the month's end, but the cash is in the bank meanwhile. With *HoldTax* on (the default) the policy keeps that tax back from what it spends, as well as the tax already owed, even with the order off. Without it the policy spends that money during the month, and on the 1st, when the tax becomes owed, the airline is short by it. In test games, computer airlines with hold\_tax=off bought no landing rights within the Reserve for a year and a half, crowded their aircraft onto too few routes and ended 16 aircraft smaller and $1.3 to $2.1 million poorer. A quarterly payment the cash does not cover also bounces and costs 2% (6.3). Turning it off, on the Policy page, in policy text or by loading a policy, asks you to confirm first, with that warning: *Turn it off* saves the change, *Keep it on* saves nothing.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `amount` | dollars, 0 or more | 25000 | dollars always kept |
| `months` | a number, 0 or more, such as 0.25 | 0.5 | plus this many months of last month's operating costs |
| `cash_share` | a number from 0 to 1 | 0 | plus this share of cash (0.2 = a fifth) |
| `largest` | on or off | off | on: the largest of the three parts instead of their sum |
| `price_level` | on or off | off | on: Amount is in 1946 dollars and grows with prices |
| `hold_tax` | on or off | on | on (the default): also keep back the income tax building up this month, not only the tax owed; off (asks you to confirm) spends it until the month's end |

| Line as typed | What it does |
| --- | --- |
| `Reserve act` | the defaults: keeps $25,000 plus half a month of last month's operating costs |
| `Reserve act amount=100000 months=0.25` | keeps $100,000 plus a quarter of a month of operating costs |
| `Reserve act amount=300000 months=0` | keeps $300,000, whatever the costs |
| `Reserve act amount=100000 cash_share=0.1` | keeps $100,000 plus half a month of costs plus a tenth of cash |
| `Reserve act amount=5000 price_level=on months=0.15 cash_share=0.2 largest=on` | the computers' reserve: the largest of $5,000 at 1946 prices, 0.15 months of costs and a fifth of cash |
| `Reserve off` | no reserve: every dollar above today's commitments may go on aircraft |

#### 11.6 Spend (Spend)

On each day of the month in *Days* (such as 1,15; empty: every day), orders aircraft while cash above the reserve allows, up to *Share* of that spare cash: share=1 buys as many as cash allows, share=0.5 spends at most half of it that day and keeps the rest growing. Mix (11.7) decides the kind of each aircraft and Choose (11.8) the type. Spend's mode decides whether a purchase is made (Act) or proposed (Suggest).

- *MaxOnOrder* is the most aircraft on order at once (0: no limit), counting only the aircraft that will grow the fleet: trade-ins by Replace and Mix have their own limits and are left out, so a long factory queue of replacements does not stop Spend. With *PerAircraft* it grows with the fleet, so max\_on\_order=1 per\_aircraft=0.5 is the computers' rule, 1 + half the fleet.
- The fleet limit counts orders: at the limit Spend orders nothing, except the trade-ins Mix makes (11.7) and those of Choose's at\_limit=trade\_in (11.8).
- Each aircraft ordered is counted where it would fly before the next one that day is judged, and so are aircraft already on order and idle aircraft.
- With *Used aircraft* on (1.8), when the airline has no aircraft and none on order and no new type is bought, Spend buys the used aircraft that would add the most profit, if one adds any, leaving out those the airline sold itself (only in Act mode).
- With *Every* above 0, Spend orders every that many days instead of on *Days*, at the airline's turn after every airline's daily orders. *PerDay* caps the aircraft ordered in a day. With *SkipAfterLoss* on, nothing is ordered while the airline as a whole lost money last month.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `share` | a number above 0, at most 1 | 1 | share of the spare cash (cash above the reserve) an order day may spend: 1 = as many aircraft as cash allows, 0.5 = half of it |
| `days` | days of the month from 1 to 31 separated by commas, such as 1,15; empty: every day. A day the month does not have (31 in April) is skipped that month | 1 | days of the month it orders on, as 1,15 (empty: every day) |
| `max_on_order` | a whole number, 0 or more; 0: no limit | 0 | most aircraft on order at once, trade-ins by Replace and Mix not counted (0: no limit) |
| `per_aircraft` | a number, 0 or more, such as 0.5; counts only when max_on_order is above 0 (max_on_order=0 is no limit) | 0 | with MaxOnOrder: this many more for each aircraft owned (1 + half the fleet: max_on_order=1 per_aircraft=0.5). No effect when max_on_order=0, since that means no limit |
| `every` | a whole number, 0 or more; 0: on days | 0 | 0: on Days; N: every N days instead, at the airline's turn after every airline's daily orders |
| `per_day` | a whole number, 0 or more; 0: no limit | 0 | most aircraft ordered in a day, orders already placed today counted (0: no limit) |
| `skip_after_loss` | on or off | off | order nothing while the airline as a whole lost money last month |

| Line as typed | What it does |
| --- | --- |
| `Spend act` | the defaults: on the 1st, as many aircraft as cash above the reserve allows |
| `Spend act days=1,15` | on the 1st and the 15th |
| `Spend act days=` | any day (empty *days*: every day) |
| `Spend act share=0.5` | spends at most half the spare cash on an order day |
| `Spend act max_on_order=6` | at most 6 aircraft on order at once, trade-ins not counted |
| `Spend act max_on_order=1 per_aircraft=0.5` | at most 1 + half the fleet on order, as the computer airlines do |
| `Spend act every=7 per_day=1` | one aircraft at most every 7 days |
| `Spend act skip_after_loss=on` | orders nothing in a month after a month the airline lost money |
| `Spend suggest days=1` | proposes each purchase under *Waiting for you*; nothing is ordered until you press OK |
| `Spend off` | orders no aircraft |

#### 11.7 Mix (Mix)

Each aircraft type is short haul or long haul (its *Role* in data/aircraft.json: the DC-3, Viscount, Electra, B737, B757 and A320 are short haul; the DC-4, DC-6, B707, B720, B747 and A330 long haul). *Short* and *Long* are the shares of purchases (they add up to 100), counted from when the shares took effect: since Mix was turned on, or its numbers changed, for example when an if branch starts to hold. The fleet you already have does not count. Each purchase goes to the kind furthest behind its share of those purchases once one more is counted: 60/40 gives short, long, short, long, short, and 50/50 alternates, starting with the kind the fleet has fewer of. There is no random draw, so a game replays the same way. short=100 or long=100 buys only one kind; 0 means never that kind.

**When the kind due cannot be paid for yet.** With *Wait* on (the default) Mix saves up for it: nothing else is bought until cash above the reserve allows it. This keeps cheap DC-3s from using up the cash meant for DC-4s and DC-6s. It saves up only for a type that cash above the reserve should reach within about three months. The pace is the average profit of the last three months with flights or, when lower, how fast cash above the reserve really grew over the last months (so rights, tax and other buying are counted). When the type is further off than that, Spend buys the best type of the kind due that cash allows now; failing that it saves for the best of that kind within three months' reach (the log names the type passed over and why); failing that it saves up as usual. With wait=off the other kind is bought and the kind due is owed the next turn; an owed turn then waits for cash in the same way. When no type of the kind due adds more than Choose's *MinProfit*, the other kind is bought and nothing is owed.

**At the fleet limit.** When the fleet, orders counted, is at its limit and a kind is below its share of the limit, the weakest aircraft of the other kind is traded in for the type Choose picks of the kind below its share, up to *MaxTradedPerMonth* a month (0, the default: no limit; the factories and the reserve are the real limits).
- The weakest is the one worth least to the airline over the last three months: its own profit plus its share of the connecting revenue its route brings to your other flights, counted only for seats those flights would not have sold otherwise (11.25), so a feeder is judged with the long-haul passengers it brings. Idle aircraft go first.
- An aircraft owned less than three months, or the last aircraft on its route, is never traded in.
- There is no test that the new aircraft earns more today, because long-haul aircraft are bought ahead of the routes their gateways will open: the shares you set are the instruction.
- Each old aircraft is sold when its replacement arrives (until then the pair counts once against the fleet limit), and Route every idle aircraft flies the new one. When the old aircraft is the only one on its route and no other aircraft can take its place, the new one waits idle beside it so the route keeps its service, for at most one month: then the new aircraft is put on the old one's route (flying there if it must), the old one is sold, and the decision log says *waited a month*.
- Mix's mode decides whether a trade-in is made (Act) or proposed (Suggest); for purchases Suggest works as Act.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `short` | a percentage from 0 to 100; short and long add up to 100 | 50 | percent of purchases short haul (0: never short haul) |
| `long` | a percentage from 0 to 100; short and long add up to 100 | 50 | percent of purchases long haul; Short and Long add up to 100 |
| `wait` | on or off | on | on: when the kind due cannot be paid for yet, save up for it and buy nothing else; off: buy the other kind and owe the turn |
| `max_traded_per_month` | a whole number, 0 or more; 0: no limit | 0 | at the fleet limit: most aircraft traded in a month to reach the shares (0: no limit) |

| Line as typed | What it does |
| --- | --- |
| `Mix act short=60 long=40` | of every five purchases from now on, three short haul and two long haul: short, long, short, long, short |
| `Mix act short=50 long=50` | alternates, starting with the kind the fleet has fewer of |
| `Mix act short=20 long=80 wait=on` | mostly long haul, saving up for each long-haul aircraft rather than buying a DC-3 with its cash |
| `Mix act short=50 long=50 wait=off` | when a long-haul aircraft is due but cash is short, buys a short-haul one and owes long haul the next turn |
| `Mix act short=100 long=0` | every purchase short haul |
| `Mix act short=30 long=70 max_traded_per_month=4` | at the fleet limit, at most 4 trade-ins per month to reach the shares |
| `Mix off` | purchases are not split: Choose ranks every type together |

#### 11.8 Choose (Choose)

Picks the type of the kind due, among the types on sale in *Types* (all, or a list such as DC-4, DC-6). Each type's score is the profit per month one more aircraft of it adds where it adds most, earned over the months of *PaybackMonths* left after it is delivered, less its price, all divided by *PaybackMonths*. A short payback favours cheap aircraft; a long one favours big ones, and payback\_months=999 buys the most profit per month, whatever the price. The profit per month is the best of one more aircraft on a route you fly and a new two-airport route between your airports, with the aircraft already on order and the idle aircraft counted where they would fly first. Two rules decide which airports count:
- **Only what it can reach.** A new aircraft is delivered at your home base, so only routes and airports it can reach from there count, flying legs within its range through airports where you hold landing rights. A DC-3 delivered at Atlanta is never bought for London-Paris.
- **Rights bought ahead.** Airports whose landing rights you have bought but cannot use yet count when they will be usable by the aircraft's delivery month, so gateways bought ahead count for the long-haul aircraft that will fly them. Airports you have not bought do not.

- **It must pay for itself within its life.** A type is bought only when the profit per month it adds, over its useful life (20 to 30 years by type, data/aircraft.json) less the months it waits for delivery, comes to more than its price. The game's last day does not count: a game can be carried on from its last save, so an aircraft delivered after the end may still be ordered.

*MinProfit* is the least profit per month an aircraft must add to be bought. min\_profit=any buys even where the estimate says one more aircraft would lose money: when you want to load up on aircraft as fast as cash allows. A new aircraft that has no route worth flying waits in the hangar until one pays (Route every idle aircraft, 11.10).

**The wait for delivery.** Each type has a lead time, such as DC-4 6 months, DC-6 9 and Viscount 12, and a monthly production shared by all airlines, such as DC-6 4 and Viscount 4; when a month is booked up, orders move to the next month. With *CountWait* on (the default), the months until the aircraft would be delivered earn nothing. With payback\_months=60, a DC-6 adding $40,000 per month that would arrive in 9 months earns for 51 of the 60 months: ($40,000 × 51 − $730,000) / 60 = $21,833 per month. So a type that comes sooner can beat a bigger one stuck in a factory queue. The decision log lists the three best scores with each wait, such as *DC-6 $40,000 per month for the 51 months left after a 9-month wait for delivery, less $730,000, / 60 = $21,833*. Suggest works as Act here.

**The computers' settings.** *Estimate*=quick ranks every pair of your airports a type can fly by the quick estimate (11.20), each pair a choice of its own, less a repositioning flight from the home base. *AffordableOnly* chooses only among types the cash Spend may use can pay for now, instead of waiting for the best. *MustPayBack* buys only a type that pays for itself within *PaybackMonths* (a score above 0). *HeedWarning* passes over a choice the order warning would flag (7) and takes the next best. The computers play with count\_wait=off.

With *affordable\_only* on, when no type that cash can pay for adds money, Spend's decision-log line names the best type it left out for its price, with its price, its route and what it would add (*... the best type, a DC-4 ($400,000), would add about $227,576 per month on NYC-SEA (quick estimate), but affordable\_only=on leaves out types that cost more than that*). Turning *affordable\_only* off makes Spend wait for the best type instead.

**At the fleet limit.** With *AtLimit*=off (the default) Spend buys nothing once the fleet, orders counted, is at its limit, apart from Mix's trade-ins (11.7). With at\_limit=trade\_in it keeps buying by trading in, one aircraft per day. The weakest aircraft goes for the type Choose picks: idle ones first, then the one worth least per month over the last three months, connecting passengers counted, as for Mix; never one owned less than three months, one already being replaced, or the last on its route. It goes only when what the new one adds per month beyond the old one's worth pays the new one's price, less what the old one sells for, within *PaybackMonths*. The order may take the fleet over its limit until the old aircraft is sold, when the new one arrives; Route every idle aircraft flies the new one where it adds most. When Mix is on, its trade-ins to reach the shares come first.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `payback_months` | a number of months above 0, such as 24 or 60; 999: the most profit per month whatever the price | 60 | months in which an aircraft should pay for itself |
| `types` | all, or one or more types separated by commas: DC-3, DC-4, DC-6, Viscount, B707, Electra, B720, B737, B747, B757, A320, A330, DC-9-10 (a type is bought only once it is on sale) | all | types it may buy, as DC-4, DC-6 (all: every type on sale) |
| `min_profit` | dollars per month (below 0 allows an estimated loss up to that much), or any | 0 | least profit per month one more aircraft must add (any: buy even at an estimated loss; the aircraft waits parked until a route pays) |
| `count_wait` | on or off | on | count the months waiting for delivery as months that earn nothing |
| `estimate` | projected or quick | projected | projected: the game's route projection, where one more aircraft adds most; quick: the computers' quick estimate for every pair of your airports the type can fly, each pair a choice of its own, less a repositioning flight from the home base |
| `affordable_only` | on or off | off | on: choose only among types the cash Spend may use can pay for now (off: wait for the best type) |
| `must_pay_back` | on or off | off | on: buy only what pays for itself within PaybackMonths (a score above 0) |
| `heed_warning` | on or off | off | on: pass over a choice the order warning would flag and take the next best |
| `share` | a number from 0 to 1, such as 0.2 (0: profit alone) | 0 | weight of revenue beside profit, 0 to 1 (0: profit alone). With share=0.2 a route is worth its profit plus a fifth of its revenue when aircraft are bought, placed and judged (Choose, Route every idle aircraft, Improve routes, Trim losers), so the airline adds departures where they win travellers even at a small loss, as airlines did to win market share |
| `at_limit` | off or trade_in | off | at the fleet limit: off stops buying; trade_in trades in the weakest aircraft (idle first, then the least worth a month over the last three months) when what the type it picks earns beyond it pays the new price, less the old one's sale value, within PaybackMonths; one per day; the old one is sold when the new one arrives |

| Line as typed | What it does |
| --- | --- |
| `Choose act` | the defaults: payback in 60 months, every type, at least $0 per month added |
| `Choose act payback_months=24` | favours cheaper aircraft that pay for themselves in 2 years |
| `Choose act payback_months=999` | the most profit per month, whatever the price |
| `Choose act types=DC-4, DC-6` | only DC-4s and DC-6s |
| `Choose act min_profit=10000` | only an aircraft that adds more than $10,000 per month |
| `Choose act min_profit=any` | buys even at an estimated loss; the aircraft waits parked until a route pays |
| `Choose act count_wait=off` | does not count the months waiting for delivery |
| `Choose act affordable_only=on must_pay_back=on` | only types cash can pay for now, and only one that pays for itself in time |
| `Choose act estimate=quick payback_months=60 count_wait=off affordable_only=on must_pay_back=on heed_warning=on` | the computers' choice |
| `Choose act at_limit=trade_in` | at the fleet limit, trades in the weakest aircraft for a new one that earns enough more |

#### 11.9 Replace with a newer type (Replace)

On the 1st, for each route, a newer type on sale that can fly every leg is ordered when its extra projected profit pays its price, less the sale value of the aircraft it replaces, within *PaybackMonths*. *MaxAircraftReplacedPerMonth* caps the month's total (0, the default, is no limit, so the airline trades up as fast as cash and the factories allow), and a route may have several of its aircraft replaced in one month. The route is judged with all its aircraft, those already being replaced included. The quickest payback goes first, whichever the kind.

**How a replacement arrives.** The order is tagged with the aircraft it replaces. On delivery the new aircraft goes to the route the old one flies by then (Rebalance or Improve routes may have moved it meanwhile), flying there first if it must, and the old one is sold. If the old one flies no route by then, it is kept, the log says so, and the new one is routed like any new aircraft. A replacement may take the fleet over its limit until the old aircraft is sold.

**Hand down.** When Replace, Mix (11.7) or Spend (11.6) would order a new aircraft of a type that another of the policy's orders is already trading in (Replace, Mix or a route being closed; not a replacement you ordered on the Fleet page, nor one for its age), no new one is ordered. The aircraft being traded in is kept instead: when its own replacement arrives, it does what the new aircraft would have done. For Replace it flies to the route of the aircraft replaced, which is sold then; for Mix the aircraft traded in is sold then, and the kept one leaves its route for *Route every idle aircraft* to place where it adds most, as a Mix purchase would be; for Spend it leaves its route the same way. It must have *HandDown.MinYearsLeft* (5) years of its useful life left; of several, the oldest goes, since it saves most. The decision log gives the saving, a new aircraft's price less what the kept one would sell for: *no new DC-6: DC-6 AC0222, which a new DC-7 replaces, is kept and, when that one arrives, flies where it adds most, and Viscount AC0250 is sold then (hand down; it saves about $158,571 ...)*. Should the order bringing the replacement be cancelled, the hand-down is forgotten and the order that wanted the type decides afresh. The fleet is counted as it will be: the kept aircraft stays, the one it is handed down for goes.

**Only a type that can get to the route.** A new aircraft is delivered at your home base and flies out to the old one's route by repositioning flights over your usable airports. Replace orders, and retires at *MaxAge*, only with a type that can do that. Should a delivered replacement still find no way there (its route changed since the order), the old aircraft is not replaced again while it flies that route, and if the fleet is over its limit the old one is sold anyway; the new one is free for other routes (Route every idle aircraft places it).

**The kind.** Mix (11.7) applies: no type of a kind with share 0, and a type of the other kind only while that kind stays within its share. The decision log notes such a refusal once a month for each pair of types (the type to be replaced and the type offered in its place). With SameRole on it replaces only with a newer type of the same kind.

**Age.** With Aircraft Aging on, a new aircraft's extra profit also counts what it saves in crew and maintenance against the old one at the old one's age, and each old aircraft is judged on its own. With *RenewSameType* on, an aircraft a year old or more may also be replaced by a new one of its own type (see *Older aircraft cost more to maintain*).

**Why it matters.** Without Replace an airline that has filled its fleet limit keeps flying the aircraft it bought first. In test games an Autopilot airline without Replace flew the same DC-3s, DC-4s and DC-6s into the 1960s and bought no jet; with Replace its fleet moved to DC-6s and Viscounts by 1952 and to 707s and Electras by 1964, and its net worth in 1964 was more than twice as much. Autopilot has Replace acting (11.17).

**Right-sizing (RightSize, on unless set off).** A newer type is often bigger, so a route needs fewer of it. When a route moves to a bigger type, Replace works out the smallest number of the new type that carries as many passengers per month as the route's aircraft carry now (the route outlook's projection), and orders only that many. The payback is judged on the whole route: the price of the new aircraft less what all the old ones sell for, against the route's extra profit. On delivery each new aircraft takes the place of one old one, which is sold; when all of them have arrived, the route's other old aircraft are sold too, and the log says so. The plan is kept until the route is done, so a route of 6 DC-3s that needs 2 DC-4s gets 2, whatever the later months' figures. The places freed in the fleet go to Spend, which buys new types for the routes their range opens. Every route keeps flying.

**Closing routes at the fleet limit (CloseRoutes, off unless set on).** When the fleet (orders counted) is at its limit, Replace may close your weakest routes to make room for better ones.
- A route's strength is its aircraft's profit per month over the last three months, plus the connecting revenue it brings to your other flights (what its passengers who change planes pay for their onward flights), per aircraft, so a feeder line is judged with the long-haul traffic it brings. A route is short haul or long haul by the role of the aircraft flying it (most of them).
- A route opened in the last four months is not closed: it is judged on three whole months. Only a route whose aircraft can all be traded in for a newer type is closed: a route flown by the newest type stays, because moving those aircraft to another route frees no place in the fleet (Improve routes and Rebalance move aircraft between routes).
- The weakest such route is closed when the best new aircraft elsewhere (the type that adds most per month, of the same role with SameRole on) would pay back its price, less the old aircraft's sale value, within *PaybackMonths*, and only while at least *MinShortRoutes* short-haul and *MinLongRoutes* long-haul routes stay. The two minima are separate numbers: write them as, for example, `min_short_routes=12 min_long_routes=8`.
- Its aircraft are traded in for that type (each old one is sold when its new one arrives, and Route every idle aircraft flies the new one where it adds most), or, where no newer type does better by then, taken off the route to fly elsewhere. They keep flying the route until then, and the route is deleted once nothing flies it. Route every idle aircraft, Rebalance and Improve routes send no aircraft to a route being closed. Trade-ins count against *MaxAircraftReplacedPerMonth*; a route being closed comes first the next month.

**Retiring at the end of its life (MaxAge).** On the 1st, an aircraft *MaxAge* years old gets a replacement on order, as a trade-in that may take the fleet over its limit. The default, max\_age=life, is one year before the type's useful life ends (6.2): at 29 for the DC-3, 19 for the DC-4, DC-6, Viscount and Electra and 24 for the jets, with taxes and depreciation on or off. A number, such as max\_age=25, is a fixed age for every type, and max\_age=0 turns retiring off. This works for every airline, the computers too, even when Replace is off. The new type is the one Replace would choose for the aircraft's route; otherwise the newest type of the same role (short or long haul) that can fly every leg of the route; otherwise the newest type that can. The old aircraft keeps flying until the new one is delivered; then the new one takes its place on the route and the old one is sold. If the factory queue keeps the new one past the old one's next birthday, the decision log notes it once, and nothing else happens. An aircraft that flies no route is sold when its replacement arrives, and the new one is routed like any new aircraft. A DC-4 bought in 1946 reaches 19 in 1965.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `payback_months` | a whole number of months above 0, such as 24 or 36 | 36 | the extra profit must pay the new aircraft's price, less the old one's sale value, within this many months |
| `max_aircraft_replaced_per_month` | a whole number, 0 or more; 0: no limit | 0 | most aircraft replaced per month: new aircraft ordered for replacements (0: no limit) |
| `same_role` | on or off | off | replace only with a newer type of the same role (short haul or long haul) |
| `right_size` | on or off | on | a route that changes to a bigger type gets only as many of it as carry as many passengers as today; its other aircraft are sold once the new ones have arrived |
| `close_routes` | on or off | off | at the fleet limit, close your weakest routes (least profit per aircraft, counting the connecting passengers they bring to your other flights) whose aircraft a newer type can replace, and trade them in for the newer type that earns most elsewhere |
| `min_short_routes` | a whole number, 0 or more; counts only with close_routes=on | 0 | with CloseRoutes: never fewer short-haul routes than this |
| `min_long_routes` | a whole number, 0 or more; counts only with close_routes=on | 0 | with CloseRoutes: never fewer long-haul routes than this |
| `max_age` | life (the default), or a whole number of years, 0 or more; 0: aircraft are never replaced for their age | life | an aircraft this many years old gets a replacement on order (a trade-in, allowed over the fleet limit); it keeps flying until the new one arrives, then is sold. Works even when Replace is off. life: one year before its type's useful life ends (DC-3 29; DC-4, DC-6, Viscount, Electra 19; jets 24; taxes on or off); a number: that many years for every type; 0: never |

| Line as typed | What it does |
| --- | --- |
| `Replace act` | the defaults: a replacement must pay back within 36 months; no monthly limit |
| `Replace act payback_months=24 max_aircraft_replaced_per_month=2` | stricter: pays back within 24 months, at most 2 per month |
| `Replace act same_role=on` | a DC-4 is replaced only by a newer long-haul type, a DC-3 only by a newer short-haul type |
| `Replace suggest` | proposes each replacement under *Waiting for you* |
| `Replace act right_size=off` | one new aircraft for each old one |
| `Replace act same_role=on close_routes=on min_short_routes=12 min_long_routes=8` | at the fleet limit closes the weakest routes, keeping at least 12 short-haul and 8 long-haul routes |
| `Replace off max_age=25` | retires every aircraft at 25 years, without trading up to newer types |

To upgrade the whole fleet once it reaches the fleet limit, switch Replace on with an if block (11.18):

```
if (fleet_with_orders >= 100) then
  Replace act payback_months=120 max_aircraft_replaced_per_month=0 same_role=on
else
  Replace off
end if
```

The speed is then set by the factories, which build only a few of each type a month for all airlines (4 DC-6s and 4 Viscounts per month), and by your cash above the reserve.

#### 11.10 Route every idle aircraft (RouteIdle)

An aircraft with nothing to fly (new, back from a finite route, taken off its route, or not at an airport of its route) joins one of your routes or opens a new route, wherever it adds most to your monthly profit. Every route is judged by what one more aircraft adds to its projected profit on the route outlook (10.1), so the policy agrees with Best share; a pair with no route yet is projected the same way, at the fares the quick estimate would set for it. The aircraft stays idle when nothing adds more than *MinProfit* a month.

- **Repositioning first.** With *Ferry* on, it may first fly to a better route elsewhere on a repositioning flight (11.15) and switch to it on landing. That route must beat the best one from where it stands by *FerryMargin* (20%) after the flight's cost and the days the flight takes (each day costs a thirtieth of a month's gain).
- **Lines of several stops.** With *MaxStops* above 2 (up to 5) it also builds lines such as BOS-CHI-DFW, flown out and back (the repeating route BOS-CHI-DFW-CHI). It grows them from the best pairs within one leg and from the biggest markets too far apart for one leg, adding one stop at a time while that raises the projected profit, every leg within range and the whole line at most *MaxCircuity* (1.5) times the distance between its ends. *Budget* caps the projections it makes in a day, and with *Express* on its new lines are express routes (4.5).
- **Your own moves stand.** After you take an aircraft off a route with *Take off route*, the policy does not put it back on that route for 30 days, and the decision log says so.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `ferry` | on or off | on | repositioning flights: fly to a better route elsewhere first |
| `ferry_margin` | a number, 0 or more: 0.2 = 20%; counts only with ferry=on | 0.2 | a route elsewhere must beat the best one where the aircraft stands by this share (0.2 = 20%) after the flight's cost and the days it takes |
| `min_profit` | dollars per month (below 0 allows an estimated loss up to that much) | 0 | leave the aircraft idle unless it adds more than this per month |
| `max_stops` | a whole number from 2 to 5 (more counts as 5) | 2 | most stops of a new route it builds: 2 = two-airport routes only, up to 5 (a line out and back) |
| `express` | on or off; counts only with max_stops 3 or more | off | new lines of 3 or more stops are express routes (end-to-end passengers get seats first) |
| `budget` | a whole number above 0; counts only with max_stops 3 or more | 1500 | most route projections the line search makes on one day (it keeps the best found) |

| Line as typed | What it does |
| --- | --- |
| `RouteIdle act` | the defaults: routes every idle aircraft, with repositioning flights allowed |
| `RouteIdle act ferry=off` | keeps each aircraft flying from where it stands: no repositioning flights |
| `RouteIdle act ferry=on ferry_margin=0.2` | a route elsewhere must beat the best one where the aircraft stands by 20% |
| `RouteIdle act min_profit=5000` | leaves an aircraft idle rather than add less than $5,000 per month |
| `RouteIdle act max_stops=4` | also builds lines of up to 4 stops, flown out and back |
| `RouteIdle act max_stops=4 express=on` | its new lines are express routes (4.5) |
| `RouteIdle act max_stops=5 budget=3000` | longer lines, and a bigger daily search (slower days) |
| `RouteIdle suggest` | proposes each aircraft's route; the aircraft waits for your OK |

#### 11.11 Rebalance aircraft (Rebalance)

On the 1st, an aircraft on a route with more of your aircraft than its best share (the outlook's yellow or red rows) moves to where it adds more: it flies on along its route when the new one meets it ahead, or takes a repositioning flight. It moves only when the gain beats what its route loses by *Margin* and it has been on the route for *MinStayDays* days; at most *MaxMoves* a month.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `margin` | a number, 0 or more: 0.2 = 20% | 0.2 | the gain elsewhere must beat what its route loses by this share |
| `min_stay_days` | a whole number of days, 0 or more | 60 | days an aircraft stays on a route before it may be moved |
| `max_moves` | a whole number, 0 or more; 0: moves none | 3 | most aircraft moved in a month |

| Line as typed | What it does |
| --- | --- |
| `Rebalance act` | the defaults: margin 20%, 60 days on a route first, at most 3 moves per month |
| `Rebalance act margin=0.1 max_moves=5` | moves more readily, and more aircraft per month |
| `Rebalance act min_stay_days=120` | leaves each aircraft on its route for at least 120 days |
| `Rebalance suggest` | proposes each move |

#### 11.12 Improve routes (ImproveRoutes)

Tries one change to each route, whoever made it, that has been kept for *MinStayDays* days and does not have *Keep last* ticked (10.18): drop, add or swap a stop. A change that beats the route as it is by *Margin* becomes a new route, its aircraft move to it, and the old route is deleted once empty. The route's own aircraft are not counted as rivals on its city pairs, and a route is not changed back to a shape it had in the last 12 months, so it cannot flip between two shapes.

**When it runs.** On the 1st of every month while the airline's fleet is below its limit. Once the fleet is at its limit (aircraft, orders and today's purchases counted), on the 1st of January, April, July and October only: a full airline changes its supply on each leg less often, and the quarterly check makes a long game about a fifth faster with no loss to the airlines. Fares are not affected: each airline still re-prices its routes every *Months* months (11.13).

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `margin` | a number, 0 or more: 0.1 = 10% | 0.1 | the changed route must beat the route as it is by this share |
| `min_stay_days` | a whole number of days, 0 or more | 90 | days a route is kept before it may be changed |

| Line as typed | What it does |
| --- | --- |
| `ImproveRoutes act` | the defaults: a change must win by 10%, on routes kept 90 days, made by the policy |
| `ImproveRoutes act margin=0.2 min_stay_days=180` | changes less often: only clear wins, on routes kept half a year |
| `ImproveRoutes suggest` | proposes each change |

#### 11.13 Re-pricing (not an order)

Re-pricing is not a policy order: one setting, the *Months* column of the Players table (10.5), governs all automatic re-pricing, for every airline, with a policy or without.

- **Months above 0** (1 for a person, 3 for a computer by default): every route is re-priced on the 1st every *Months* months, and a route is also re-priced at the end of any day its aircraft change in number or in type (a DC-3 traded for a DC-4, an aircraft added or taken off), or another airline begins flying one of its city pairs. The airline gets a message, such as *Route R0003 (ATL-MIA) re-priced at the end of today: its aircraft went from 2 to 3 (Months 1, Players table)*.
- **Months 0:** you set every fare by hand, and nothing re-prices them.
- *Optimize all now* and a route's own *Optimize prices* re-price at once.

A policy file with a Reprice line loads with that line made a note (`# Reprice act  Reprice is no longer an order ...`), and the status line says so.

#### 11.14 Space aircraft evenly (Spacing)

Turns on even spacing (2.6) for a route once it has *MinAircraft* aircraft. It does this once per route, so a route you untick stays unticked. It acts in the Route idle and Simple policies (`Spacing act min_aircraft=2`) and in Autopilot and Coverage.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `min_aircraft` | a whole number, 2 or more (less counts as 2) | 2 | aircraft on the route before spacing is turned on |

| Line as typed | What it does |
| --- | --- |
| `Spacing act` | spaces a route once it has 2 aircraft |
| `Spacing act min_aircraft=3` | waits until a route has 3 |
| `Spacing suggest min_aircraft=2` | proposes it for each route |

#### 11.15 Repositioning flights

When an aircraft must get to a route it cannot join where it stands, it flies there first on the cheapest way by flying cost and departure fees: any number of legs (up to 7), each within its range, through airports where you hold usable landing rights. The flight is a finite (once) route of its own, named after the aircraft and its airports, such as *Reposition AC0034 ATL-PIT-CHI*; like every route it belongs to the airline whose aircraft flies it, and it sells tickets to its stops on the way. The policy makes them (with *Ferry* on, for the human airlines and the computers alike), and so does *Assign route*; the game deletes the route once it has been flown. On the Route outlook such a route, and any once route, is shown in grey italics as "once: ends when flown", with no yellow or red mark and no advice. Its *Competitors' aircraft* counts the other airlines' aircraft on their own routes that fly the same city pairs.

#### 11.16 The decision log

The decision log on the Policy page lists every action and proposal with its reason and up to three runners-up, for example: "DC-4 AC0046 at ATL opens route PIT-SFO, flying ATL-PIT first (a repositioning flight, about $1,790, 0.4 days): estimate $230,258 per month. Runner-up: PIT-LAX, $217,588 per month after a repositioning flight ATL-PIT." Purchases name the entry, chain or rule behind them, and an order that could do nothing (a full fleet, cash below the reserve) says so once a month. The last 1,000 entries are saved with the game.

#### 11.17 Built-in policies and policy text

**The built-in policies.** **Load policy** puts one of these, or a policy saved to a file, in force for your airline; **Save policy** writes the policy in force to a file.

| Built-in policy | What it plays |
| --- | --- |
| Off | every order off; a new human airline starts with it |
| Route idle | route idle aircraft with repositioning flights, and spacing. A saved game or a Players table that names the policy Classic gets Route idle (Classic is a way to play, 15) |
| Ask me first | the route orders suggest: route idle aircraft, with lines of up to 4 stops, rebalance and spacing |
| Autopilot | expand by range (looking at the types the airline could buy), a reserve, Spend on the 1st, Mix 50/50, Choose with a 24-month payback, Trim losers, Replace, Rescue, route idle aircraft with lines of up to 4 stops, rebalance, improve routes and spacing, all acting. The computers start with it |
| Coverage | serve as many people as the airline can while it makes money overall (11.32) |
| Simple | a simple, careful way of buying, selling, bidding and routing, with Rescue: the computer airlines' older play, before they played Autopilot (11.20). A saved game or a Players table that names the policy Computer gets Simple |

Rescue is on in Autopilot, Coverage and Simple and off in the others. Every built-in policy lists every order. Buy these first, Gateways and Buy also are in no built-in policy, because their lists are yours.

Autopilot is one policy for every airline: what one territory needs is in an if block in place of the order's line, so Autopilot opens the island chains to Asia for an airline in Asia and Pacific (11.3, 11.18) and leaves Gateways off for every other:

```
if territory = "Asia and Pacific" then
  Gateways act chains=((DRW, SIN)), ((POM, MNL))
else
  Gateways off
end if
```

In a Global game (no territories) the condition is never true, so Gateways stays off.

**Policy text.** **Save policy** saves your own policies, which are text files in the *policies* folder of the game, and you can edit the policy as text, one order per line:

```
name = My plan
WestCoast = (LAX, SFO)
BuyFirst act list=(BOS, WAS), ((CHI, DEN)), (WestCoast, Alert)
Gateways act chains=((SFO, HNL, AWK, GUM)) from=1948-01
BuyAlso off
ExpandByRange off
Reserve act amount=50000 months=0.5
Spend act days=1,15
Mix act short=30 long=70
Choose act payback_months=36 types=all min_profit=0
TrimLosers act
Replace act
RouteIdle act ferry=on ferry_margin=0.2 min_profit=0 max_stops=4 express=on budget=1500
Serve act cities=(LON, WestCoast) take=any
Rebalance act margin=0.2 min_stay_days=60 max_moves=3
ImproveRoutes off
Spacing suggest min_aircraft=2
```

- Lines starting with # are notes. Every order is listed, even when off (11.26).
- A line Name = (A, B) defines a group of airports, and Buy also may have several lines, one list each, each with its own mode.
- A mistake is reported with its line number and changes nothing; so is a list, chain or rule naming an airport, group or aircraft type that does not exist, or a group that includes itself.
- The text is kept exactly as you wrote it (11.23). When the game writes a policy's text itself (a built-in policy loaded, an old policy converted) it leaves out settings that do nothing (ferry\_margin while ferry is off; express and budget with max\_stops 2).

**Loading, saving and using a policy.** *Load policy* puts a built-in or saved policy in force for your airline at once, in place of the one it plays; *Save policy* writes the policy in force to a file, so that any game can load it. The file name box starts with your policy's name. *Use this policy for now* (under the order boxes and under As text) puts what you changed in force in this game only. The Policy list shows the policy you last loaded or saved, remembered between runs; nothing is loaded until you press *Load policy*. A policy that cannot be used (a mistake in the file) leaves the airline with the policy of its type; the status line says so in red with the reason, the airline gets a message and the log a PROBLEM line.

**Policy at start.** The Players table on the Game page has a *Policy at start* column: the policy each new game gives that airline (by type: Off for a human airline, Autopilot for a computer one). It does not change a game in progress, with two exceptions: a change in the table before the first day is played starts the game again with it (10.5), and an airline that has no policy in force at all (one played by hand, as in a Classic game) takes the policy now as well. While no policy is in force for a human airline, the idle-cash warnings say so, with a link to *Load policy*. It works the other way too: a policy loaded on the Policy page before the game has started is also that airline's *Policy at start*, kept for new games, so setting the game up again (a territory ticked, an airline added) keeps it; the status line says so. After the game has started, *Load policy* changes only the game in progress, and the Players table shows *this game: Coverage* (for example) beside a Policy at start that differs.

| Line as typed | What it does |
| --- | --- |
| `name = My plan` | names the policy (and fills the file name box of Save policy) |
| `WestCoast = (LAX, SFO)` | names a group of airports; entries, chains and other groups can use the name |
| `Pacific = (WestCoast, HNL)` | a group may hold other groups, but not itself |

#### 11.18 If, then, else

Orders can depend on conditions, in blocks nested as deep as you like:

```
if (profit_12_months >= 600000) then
    Mix act short=50 long=50
else
    Mix act short=100 long=0
end if
```

Each day, before the orders run, the game picks the branch of each block whose condition holds (*else if* and *else* work as in a program; *end if*, *end* or *endif* closes the block) and keeps that choice all day. A change of branch goes into the decision log, with the values the condition looked at, and into your messages. The line in the branch that holds sets its order: its mode and settings, a setting left out taking its default. An order set in a block is set in every branch of it and nowhere else, and every block has an else (11.26). Names and groups of airports go outside the blocks. The Policy page shows the blocks and today's branches; you edit them in the text box.

**What a condition can test.** A condition compares these numbers with numbers, using >=, <=, >, <, = and != (or <>), joined by and, or, not and parentheses:
- profit\_12\_months (the last three months' profit times four; fewer months at the start of the game) and profit\_last\_month;
- cash and net\_worth;
- fleet\_size (aircraft owned) and fleet\_with\_orders;
- short\_haul\_share and long\_haul\_share (percent, orders counted);
- year, and date (compared with a month, 1948-01, or a day, 1948-01-15);
- regional, 1 in a Regional game (13) and 0 in a Classic one, so one policy can serve both;
- territory, the airline's territory, compared with = or != and a territory's name in quotes, such as "Latin America" (or the start of one name, at least 4 letters, such as "Asia", "Latin" or "Europe"; capitals, spaces and commas do not matter); in a game without territories it is empty. An airline may have several territories: = holds when the name is one of them, != when it is none of them.

Numbers may have $ and commas. Section 12.3 lists every value.

**Lines, not spaces.** Spaces and indentation mean nothing here, unlike in Python: indent as you like, or not at all. What counts is the line. Every line that starts with *if* opens a block, and each block needs its own *end if*. A line *else if (...) then* is one more branch of the block already open, so a chain of *else if* lines is still one block, closed by one *end if*. A line *else* followed by a line *if (...) then* opens a second block inside the else branch, and that block needs its own *end if* as well. The game counts the blocks as it reads, without looking ahead; if the *end if* lines do not match the *if* lines it refuses the policy and says where an *end if* is missing. You may write *elseif* as one word (or *elif*); it means exactly the same as *else if*, and makes a chain easy to tell from an *else* followed by a new *if*. These two policies are the same:

```
if (date < 1950-01-01) then
  ExpandByRange act rank=profit
elseif (date < 1954-01-01) then
  ExpandByRange act rank=market
else
  ExpandByRange act reach=any rank=population
end if
```

```
if (date < 1950-01-01) then
  ExpandByRange act rank=profit
else
  if (date < 1954-01-01) then
    ExpandByRange act rank=market
  else
    ExpandByRange act reach=any rank=population
  end if
end if
```

| Condition as typed | Holds when |
| --- | --- |
| `if (profit_12_months >= 600000) then` | the last three months' profit, times four, is at least $600,000 |
| `if (cash > $2,000,000 and fleet_size < 50) then` | cash is above $2 million and fewer than 50 aircraft are owned |
| `else if (year >= 1948) then` | an earlier branch did not hold, and it is 1948 or later |
| `if (date >= 1947-07) then` | from 1 July 1947 |
| `if (long_haul_share < 30 or not (net_worth > 5000000)) then` | long haul is under 30% of the fleet, or net worth is $5 million or less |
| `if (fleet_with_orders != 100) then` | the fleet, orders counted, is not exactly 100 |
| `if (regional = 1) then` | the game is a Regional game |
| `if (territory = "Asia and Pacific") then` | the airline's territory is Asia and Pacific |
| `if (regional = 1 and territory != "North America") then` | a Regional game, and the airline's territory is not North America |

#### 11.19 The clock

The clock (Game page, *Stop the clock*) runs in the background: every page can be read while it runs, and *Stop* (key Q) ends a run at the end of the day (1.4). Besides the stops you tick, it stops when your policy needs you:
- when an order in Suggest mode proposes something;
- when an order asks you: an Alert entry of Buy these first that can buy nothing, the list can buy nothing more with *AskWhenDone*, or no landing-rights order finds an airport at your draft turn (11.2);
- the first time in a game your policy finds no route that pays for an idle aircraft, while the box *the first time your policy finds no route for an idle aircraft (stops once a game; only log entries if unticked)* is ticked (it is at first). After that, and whenever the box is unticked, each such aircraft is only written in the log and the decision log. An aircraft that has no pair of airports to fly between at all (at the start of a game, before you hold a second airport) does not stop the clock.

While the policy routes your idle aircraft, the stops for stranded and newly delivered aircraft do not apply. Your own bankruptcy always stops the clock.

A question is shown like a proposal: a red banner under the top bar, marked with ⚠, says what the policy asks, on every page until you move the clock on, and the status line of that stop is red and marked with ⚠ too. An error (a policy text refused, a save name with characters it cannot have, an action the game turns down) is shown in a red box marked with ✖ at the top of the page, and beeps once (10.6); questions do not beep.

**Only airlines played by people stop the clock**: a computer airline keeps its own boxes, but they stop nothing while it plays as a computer, and the Game page says so.

#### 11.20 Computer airlines

**What they play.** The computers start each game on Autopilot (11.17), with a few settings varied (below), the policy a human player is offered too (load Autopilot on the Policy page to play as they do), so every airline starts with the same policy, and nothing is decided by hidden code: a computer's whole play is the policy orders you can read on its Policy page. The Players table's *Policy at start* can give a computer another policy at the start of a new game (10.5), and the Game Admin may change a computer's policy during a game (10.2), for example to try a computer with another payback; the change is the computer's own and is saved with the game.

**Each computer a little different.** Each computer of a new game gets its own value of four settings: Mix *short* (and *long*, the rest of 100), Choose *payback\_months*, Reserve *amount* and Route idle *ferry\_margin*, each the built-in policy's value times a number drawn evenly between 0.75 and 1.25 (*ComputerVariety* in config.json, *Spread* 0.25), from the game's seed and the airline's number, so the same seed gives the same computers. A computer's Policy page shows its values. Those settings matter little in the first year, when cash is short, so each computer also has its own taste in airports: when its Expand by range ranks the airports to buy landing rights at, each airport's value counts for between 0.9 and 1.1 of itself (*Taste* 0.1), a number of its own for each airline and airport. Two airports close in value may then go one to one computer and one to another, as two real airlines would have chosen differently. So in a Classic game, where all start at New York, the computers soon fly different networks.

**The quick estimate.** Several orders can value a pair of airports the way the Simple policy does: one aircraft flying the pair out and back, with the airline's default cabin, at the fares that estimate sets. It is much faster than the route projection and less exact. Expand by range and Choose use it with estimate=quick, and Route every idle aircraft uses its fares for a pair with no route yet.

**The Simple policy.** Still there to load, it is the computers' older play written as orders (it was called Computer while the computers played it):

```
name = Simple
ExpandByRange act estimate=quick reach=affordable from_home=off within_reserve=on max_airports=2 per_aircraft=2
Auctions act in_reach=1 out_of_reach=0.3 every=7
Reserve act amount=5000 price_level=on months=0.15 cash_share=0.2 largest=on
Spend act every=7 share=1 max_on_order=1 per_aircraft=0.5 per_day=1 skip_after_loss=on
Choose act estimate=quick payback_months=60 count_wait=off affordable_only=on must_pay_back=on heed_warning=on
TrimLosers act every=7 judge=aircraft connecting=off settle_months=0 move_after=1 sell_after=2 sell_when_short=on delete_empty_auto_created_routes=on
Rescue act
RouteIdle act ferry=on ferry_margin=0.2 min_profit=0
```

The other orders are off (the policy lists them). In words: a computer holds at most 2 airports plus 2 per aircraft, buying in the monthly draft the airport whose best pair, by the quick estimate, promises most less a twelfth of its price, with the types it could afford. Every 7 days, at its turn after every airline's daily orders, it reviews its aircraft once a month (Trim losers, judging each aircraft's whole result: taken off its route after a losing month, sold after two), buys at most one aircraft (the best 60-month payback among the pairs of its airports, passing over one the order warning would flag, and nothing after a losing month, with up to 1 + half its fleet on order), and bids in auctions. Over six years in a Classic game Autopilot does better than the Simple policy, which is why the computers start on Autopilot.

#### 11.21 Net worth

Net worth, which the policy's conditions and the reports use (10.17), counts cash, aircraft at their sale value, aircraft on order at the refund they would get if cancelled, and landing rights at the bank's bid in an auction (half the price paid).

#### 11.22 Buy also (BuyAlso)

Lists you can add during a game without touching the ones that already work. Write as many *BuyAlso* lines as you like, for example at the end of the policy; each is its own list, with the same entries as Buy these first (first-free entries, buy-all entries in double parentheses, groups, Alert, AskWhenDone), and keeps its own progress. They run at your draft turn after Buy these first and Gateways and before Expand by range, in the order written: a later list buys only in a month when the earlier rights orders and lists buy nothing. All together they still buy one airport per month. A list's progress is kept by its place among the Buy also lines, so add new lines at the end; moving a line up or down gives its progress to another list. The decision log names the list, for example *Buy also list 2 entry 1*.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `list` | entries separated by commas. (A, B) buys the first airport of the entry you do not hold that is free, then the entry is done; ((A, B)) buys every one of them, one per month. Inside an entry: airport codes or names, group names, and Alert (also written AlertOnce) or AlertAlways. Empty: buys nothing. Each BuyAlso line is a list of its own | (empty) | the entries, for example (New Orleans, HOU), ((Lakes)) |
| `ask_when_done` | on or off | off | stop the clock and ask you once when this list can buy nothing more |

| Line as typed | What it does |
| --- | --- |
| `BuyAlso act list=(New Orleans, HOU)` | a list of one entry: New Orleans, or Houston if New Orleans is yours already or full |
| `BuyAlso act list=((WestCoast)), (JAX, MIA)` | the airports of the group WestCoast (a line of its own, 11.17), one per month, then Jacksonville or Miami |
| `BuyAlso act list=(BOS)` and `BuyAlso act list=(Azores)` on two lines | Boston first; Ponta Delgada (Azores) only after list 1 is done or stuck |
| `BuyAlso suggest list=(SEA, PDX)` | proposes each purchase under *Waiting for you* instead of making it |
| `BuyAlso act list=(Fiji, Alert) ask_when_done=on` | stops the clock the first time Fiji cannot be bought, and once when the list can buy nothing more |

#### 11.23 Writing policy text: names, wrapped lines and warnings

**Airport names.** In Buy these first, Gateways, Buy also and groups of airports, an airport can be its code (MSY), its name (New Orleans) or either part of a two-part name: *Azores* and *Ponta Delgada* are both PDL, *Ponta Delgada (Azores)*. Capitals, periods and extra spaces do not matter, and the text is kept as you typed it. Under each list the Policy page shows how the game reads it, such as *Reads as: New Orleans (MSY) or Ponta Delgada, Azores (PDL); then all of Chicago (CHI), Detroit (DTT)*. A name that is no airport and no group is refused with the closest names: *"Helsinky" is not an airport (code or name) nor a group: did you mean Helsinki (HEL)?* A group cannot be named after an airport.

**Wrapped lines.** A line that starts with a setting (name=value), with ( or with a comma, or that follows a line ending in a comma or with a parenthesis still open, is joined to the line above it, so a policy copied from a PDF where a long line broke in two still reads as one line. The message after *Use this text* says which lines were joined.

**Warnings.** A warning (⚠) never changes what the game does; the policy is set. The message after a new text names the orders it turned off (an order left out of the text is off), and every airport on a landing-rights list that nothing you hold or list before it is within reach of: farther than the longest range of any type on sale or announced for next year. It names an airport that would link it, or says to list airports on the way.

**Your text is kept as written.** Comments say what you meant, so the game keeps the policy text exactly as you wrote it: comments, orders you commented out, blank lines, the order of the lines and the if blocks. When you change an order with the boxes of the Policy page, only that order's line is written again, and a comment at the end of the line stays; an order the text does not mention is added after the last order line only once you change it from its default (off). Wrapped lines that belong to a changed line go with it.

**Wrap long lines, Comment out.** Above the *As text* box, *Wrap long lines* (off by default, remembered in your browser) wraps a long line to the width of the box; off, a long line runs on and the box scrolls sideways, so a comment you put on a line of its own never looks as if it were part of the line above. *Comment out / Uncomment* (or Ctrl+/) puts *# * before every line the selection touches, or takes it away if they all have one.

**Find an airport.** *Find an airport* (beside the landing-rights orders, Groups of airports and As text) opens a panel that stays on screen: type part of a name, code, country or region, and each airport shows its code, name, country, region, miles from your home base, slots taken and whether it is yours. Click in a box of the policy first; *Insert* puts the code (or, if chosen, the name) at the cursor, with a comma before it when needed.

**Unsaved text.** Text you type on the Policy page and have not used yet is kept in your browser for that airline: back on the page it is shown again with *Unsaved changes kept: press Use this policy for now, or Discard*. Text the game refused comes back the same way, to be fixed. Leaving the page with changes asks first. *Load policy* drops the kept text.

| Line as typed | What it does |
| --- | --- |
| `BuyFirst act list=(New Orleans, Azores)` | the same as `BuyFirst act list=(MSY, PDL)` |
| `Pacific = (San Francisco, Honolulu, Wake Island)` | a group given by names |
| `Gateways act chains=((SFO, Honolulu, Wake Island, Guam))` | codes and names mixed in a chain |

#### 11.24 The policy boxes: line numbers, refusals and links

**Line numbers.** As text, the Buy also box and Groups of airports show line numbers in a gutter on the left; a long line that wraps keeps one number. Each box grows to show every line, so no line hides below the bottom of the box, and under it *Line 12 of 21* says which line the cursor is on.

**A refusal names its line.** When the game refuses text that names a line (*line 21: ExpandByRange appears twice*), that line is selected and marked ▶ in the gutter, and the red box at the top has a *Show line 21* link that brings it into view again.

**An order written twice.** An order may appear only once (Buy also takes several lines, one per list). When a text repeats one, the game refuses it and sends it back with the later line, and any wrapped lines joined to it, turned into a note: it now starts with *#*. The red box says *line N: X appears twice. Your addition has been commented out. Pick which line you want to keep and press [Use this policy for now].* To keep the new line instead, put *#* before the earlier one and remove it from the later one.

**How to fix it.** Where the game can tell, a refusal says how to fix the mistake: *line 12: amount=0,months=0.5: give a number: remove the comma after amount=0: settings are separated by spaces*. A mistyped order, setting or mode gets a suggestion such as *did you mean Spend?*; *share:0.5* gets *write = instead of :*; *cash\_share=20%* gets *write a share as a number, as cash\_share=0.2*; an if without end if says where end if goes. Other refusals say what to do too, such as *fleet limit of 100 aircraft reached (aircraft on order count): choose an aircraft in To replace (the new one takes its place on delivery), or sell an aircraft or cancel an order first* or *X is not available: its slots are taken, you hold it already, or it has not opened yet*.

**Links within a page.** A link to a place on a page, such as *Your policy proposes 1 thing* (to *Waiting for you*), *Why?* beside a message (to the decision) or the decision log, stops with that place just below the bar that stays at the top of the window, whatever its height (window size, A− / A+).

#### 11.25 Trim losers (TrimLosers)

On the 1st, each aircraft is judged only on the route it flies now, from *SettleMonths* after the month it joined that route (joined in January, settle\_months=2: judged from March). The settling time keeps the repositioning flight and the part month out of the judgement. A month counts as losing when the aircraft's profit on that route, plus its share of the connecting revenue the route brings to your other flights, is below zero, so a feeder that loses money on its own legs but fills your long-haul flights is not judged a loser.

- After *MoveAfter* losing months in a row it is taken off the route and kept off that route's city pairs for a month; Route every idle aircraft places it elsewhere.
- After *SellAfter* losing months in a row on its next route it is sold. With move\_after=0 it is never moved, only sold.
- An aircraft that earns money in a judged month on its new route is judged afresh from then on.
- With *SellWhenShort* on, when cash is below the reserve and nothing else is sold that day, the worst loser, or else an idle aircraft bought before this month, is sold.
- Aircraft being replaced, traded in or sold already are left alone. Trim losers also frees places in the fleet at its limit, for Mix and Spend to fill.

**Only seats the onward flights would not have sold.** A connecting passenger in a seat that a local passenger would have bought anyway brings the airline nothing extra. So the credit for a feeder counts the connecting passengers' fares (the onward legs' share of them, by miles) only as far as those passengers outnumber the local passengers the onward flights turned away for want of a seat, on the same city pair that month. If the onward flights from Atlanta to London carried 100 connecting passengers from all your feeders and turned away 40 local ones, 60% of each connecting fare counts; if they turned away 100 or more, nothing counts; if none, all of it counts. The same credit is used by Mix and Replace (11.7, 11.9) and in the Compare page's connecting revenue (7.13).

**Routes made by hand.** The policy treats a route you made as its own when it adds or takes off aircraft: Trim losers, Rebalance, Profit guard and Replace may take aircraft off it, and Trim losers deletes it once no aircraft flies it or is on its way to it (*DeleteEmptyHandCreatedRoutes*, on by default). Improve routes and Serve's milk runs may change its stops, as on the policy's own routes. A route's **Keep last** switch (10.18) keeps its structure: its last aircraft, its stops, and the route itself; when the last aircraft on such a route keeps losing money (*MoveAfter* or *SellAfter* losing months), Trim losers only says so: a message (*Route R0003 ATL-BOS, whose Keep last switch is on, has lost money 2 months in a row ... The policy keeps its last aircraft*), a line in the decision log, and a red line marked ✖ on the Routes page listing every such route that is losing. One that loses badly (2 months or more in a row, and last month a loss of at least a quarter of its revenue) is also named in a warning marked ⚠ at the top of every other page: the route, last month's loss and revenue, that the policy keeps its last aircraft, and a link to the red line on the Routes page.

**Empty routes.** Two switches delete routes that no aircraft flies or is on its way to, on the days Trim losers judges, with either *Judge*: *DeleteEmptyAutoCreatedRoutes* (on by default) for routes the policy made, and *DeleteEmptyHandCreatedRoutes* (on by default) for routes you made yourself. A computer airline's routes all count as made by the policy. A route with *Keep last* ticked is never deleted.

**The computers' settings.** With *Every* above 0, Trim losers judges at the first of its turns each month (a turn every that many days, after every airline's daily orders) instead of on the 1st. *Judge*=aircraft judges each aircraft's whole result in a month, wherever it flew. *Connecting*=off leaves the connecting revenue out.

**Seeing why a route is kept.** Reports, Routes (7.6) shows for each route its *Connecting revenue* (the feed above, added up over the period chosen; the demand table behind it keeps 13 months, so *All* counts the last 13), its *Profit with connecting* (its own profit plus that) and a *Trim losers* column with what the order sees on the 1st, whatever the period:

| Trim losers says | Meaning |
| --- | --- |
| kept: paid last month | every judged aircraft on it made money last month, its share of the feed counted |
| kept: too new to judge | no aircraft on it has flown it *settle_months* yet |
| kept: Keep last / last aircraft for a Serve city | the policy keeps its last aircraft (above, 11.29) |
| kept: Replace or another order is dealing with it | its aircraft are being replaced, traded in, sold or taken off a route being closed |
| losing N months in a row; moves at M (or sold at M) | the longest losing run among its aircraft, and when Trim losers acts |
| losing N months in a row: due to be moved (or sold) | Trim losers acts on the next 1st |
| no aircraft: deleted on the 1st | an empty route (above) |
| off; judges whole aircraft, not routes; not judged | Trim losers is off, uses *Judge*=aircraft, or the route is not a regular one |

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `settle_months` | a whole number, 0 or more | 2 | months after the month it joined a route before an aircraft is judged on it (joined in January, settle_months=2: judged from March) |
| `move_after` | a whole number, 0 or more; 0: never moved | 1 | losing months on its route before it is moved (0: never moved, sold after SellAfter) |
| `sell_after` | a whole number, 1 or more | 2 | losing months in a row on its next route before it is sold |
| `sell_when_short` | on or off | on | sell the worst loser, or an idle aircraft, when cash is below the reserve |
| `every` | a whole number, 0 or more; 0: on the 1st | 0 | 0: on the 1st; N: at the first of its turns each month, a turn every N days after every airline's daily orders |
| `judge` | route or aircraft | route | route: each aircraft on its current route; aircraft: each aircraft's whole result a month, wherever it flew (moved after MoveAfter losing months in a row, sold after SellAfter) |
| `connecting` | on or off | on | count the connecting passengers a route brings to your other flights |
| `delete_empty_auto_created_routes` | on or off | on | delete routes the policy made that no aircraft flies or is on its way to |
| `delete_empty_hand_created_routes` | on or off | on | also delete routes you made by hand that no aircraft flies or is on its way to |

| Line as typed | What it does |
| --- | --- |
| `TrimLosers act` | the defaults: judged from 2 months after joining a route; moved after 1 losing month, sold after 2 more on the next route |
| `TrimLosers act settle_months=3 move_after=2 sell_after=3` | more patient: 3 settling months, 2 losing months before a move, 3 before a sale |
| `TrimLosers act move_after=0 sell_after=2` | never moves an aircraft: sells it after 2 losing months in a row |
| `TrimLosers act sell_when_short=off` | never sells only because cash is below the reserve |
| `TrimLosers suggest` | proposes each move and sale under *Waiting for you* |
| `TrimLosers act connecting=off` | judges each aircraft on its own profit, without the connecting revenue its route brings |
| `TrimLosers act every=7 judge=aircraft settle_months=0 delete_empty_auto_created_routes=on` | the computers' monthly review |
| `TrimLosers act delete_empty_hand_created_routes=on` | also deletes the empty routes you made yourself |

#### 11.26 A policy that accounts for every order

A policy typed or loaded on the Policy page is taken only when every order is accounted for, so the policy is well defined at all times:
1. Every order is listed, with its mode, even when it is off.
2. Each order appears in one place only: outside the if blocks, or inside one block. It cannot appear both outside and inside, so nothing overrides anything.
3. An order inside a block appears in every branch of it, and every block has an else, so in every situation exactly one line says what the order does.
4. A line gives the whole order. A setting left out takes its default, and the policy written back shows every setting.
5. Nested blocks follow the same rules inside their branch. Several Buy also lines count as one order.
6. An order the policy file does not know yet is added, off, and the message says so.

**The game offers the fix.** When something is missing, the Policy page puts your text back in the box with the missing lines put in and marked:
- a missing order: its line, off, with its default values, at its usual place, under a note such as `# added: Trim losers moves, then sells, aircraft that keep losing money (check the values)`;
- an order missing from a branch: a copy of its line from another branch;
- a block without an else: an else with copies of the then branch's lines;
- an order both outside and inside a block: moved into every branch, with each branch's own settings where it has them.

Check the inserted values, change them if you like, and press *Use this policy for now*. *Discard* keeps the policy as it was.

**Older policy files** with orders the game no longer has are converted once, when you load their text or open a game saved with them, and the message says line by line what each became or that it was dropped:
- Cash floor becomes Reserve.
- An Order aircraft rule becomes Spend (its days; count=all and count become share=1) and Choose (type=best becomes payback\_months=24, biggest\_profit 999, a named type types=).
- Fleet mix shares, Buy mix and do\_not\_buy\_short\_haul / do\_not\_buy\_long\_haul become Mix, with wait=on. Rules for both kinds become Mix short=50 long=50, to check.
- Replace's alternate is dropped, because Mix decides the kind.
- cash\_above, until\_cash, a rule's cash\_floor, fleet\_share and over\_share are dropped. There is one reserve for all purchases, Mix wait=on saves up for the kind due, and stages go in if blocks.

Each old line is replaced in the same place (outside the blocks, or in the same branch).

| Line as typed | What it does |
| --- | --- |
| `BuyAlso off` | says the policy has no Buy also lists (every order is listed, even when off) |
| `Spacing off` | an order listed but off: it does nothing |

#### 11.27 Auctions (Auctions)

When an airline goes bankrupt the bank auctions its landing rights (Auctions page). Classic has no auctions at all (since build 104a, `Auction.On` false in a new Classic game): a bankrupt or closed airline's landing slots are free again at once, for any airline to buy as usual, and no slot can be put up for auction, so the computers and the humans face the same game. With Auctions on, your airline bids in each auction it may join: up to the rights price times *InReach* at an airport within reach of one you hold, and times *OutOfReach* elsewhere, never more than the cash above the reserve (11.5). Reach is the longest range of the types you own or could buy now with that cash. When that bid is not above the bank's bid, it passes. With *Every* 0 it bids the day an auction opens; with every=7, at its turn every 7 days, as the computers do. Suggest proposes the bid under *Waiting for you*; OK places it, if the auction is still open. Auction bids are not part of the monthly draft (1.3).

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `in_reach` | a number, 0 or more: 1 bids up to the full rights price, 0.5 up to half; 0 always passes | 1 | bid up to this share of the rights price at an airport within reach |
| `out_of_reach` | a number, 0 or more, as in_reach | 0.3 | bid up to this share of the rights price elsewhere |
| `every` | a whole number, 0 or more; 0: every day | 0 | 0: every day; N: every N days, at the airline's turn after every airline's daily orders |

| Line as typed | What it does |
| --- | --- |
| `Auctions act` | the defaults: bids up to the rights price within reach and 30% of it elsewhere |
| `Auctions act in_reach=0.5 out_of_reach=0` | bids up to half the price within reach, and passes elsewhere |
| `Auctions suggest` | proposes each bid or pass under *Waiting for you* |
| `Auctions off` | never bids: you bid on the Auctions page yourself |

#### 11.28 The Policy page, part by part

The Policy page shows one airline's policy in two ways at once: as a table of boxes, one row per order, and as text. Both edit the same policy, and each shows what was set in the other. The guide (FIRST\_YEARS\_GUIDE, *The Policy page, box by box*) sets one policy both ways, with pictures. From the top:

| Part | What it shows or does |
| --- | --- |
| Heading | *Policy of Player 1: Safe start*: the airline, and the name of the policy it plays now |
| *Waiting for you* | what the orders in Suggest mode propose, each with **OK**, **Dismiss** and **Why?** (11.1); *Nothing.* when there is none |
| *Orders* | a table of boxes, one row per order, grouped under *Landing rights*, *Fleet and cash*, *Routes* and *Prices* |
| *If blocks* | only when the policy has them: the blocks as written and today's branches (11.18); they are changed in *As text* |
| *Groups of airports* | a box with one group a line, such as `WestCoast = (LAX, SFO, SEA)` (11.17) |
| *Name* and **Use this policy for now** | the policy's name; **Use this policy for now** takes every box above it at once and puts it in force in this game, and a note says to use Save policy below to save it to a file |
| *Load or save a policy* | the *Policy* list with **Load policy**, and *Save the policy in force to a file named* with **Save policy**; the built-in policies are named below them (11.17) |
| *As text* | the whole policy as text, one order a line, with **Use this policy for now** (11.17, 11.23, 11.24, 11.26) |
| *Decision log (latest first)* | every action and proposal, with filters, and **Bring back** beside a dismissed proposal (11.16) |

**A row of the Orders table** has three columns. *Order* gives the order's name in words and what it does; section 12 gives the short name used in text, such as RouteIdle for *Route every idle aircraft*. *Mode* is a list: Off, Suggest or Act. *Settings* has one box per setting, named as in the text but written together (*MinProfit* for min\_profit), with its meaning beside it: a tick box for a setting that is on or off, a number box for a number (plain, without $ or commas), and a text box for a word or a list, such as the *List* of Buy these first, the *Chains* of Gateways or the *Estimate* of Expand by range. Buy also has a box with one list a line, each line starting with its own mode; the order's *Mode* list applies to a line that gives none. An order set in the if blocks shows *in the if blocks* in place of its mode and settings. The *Settings* table in each order's subsection gives every value a box takes.

**Explanation buttons.** Each order's box has an **Explanation** button, off at first. With it off the box shows only the order's name and mode and each setting's name and value; pointing at a setting's name still shows its one-line help. With it on the order's description and each setting's help appear. The page remembers which boxes you opened, in this browser, and **All explanations** at the top of the Orders table opens them all (it then reads **Close all explanations**). The arrow on a button points right while its explanation is closed and down while it is open, so no colour is needed to tell.

**Use this policy for now.** Nothing changed in the boxes counts until **Use this policy for now** is pressed. It reads every box and the name, and sets the policy from the end of the day; the status line names the orders that are not off, such as *Policy "Safe start" set: RouteIdle act, Spacing act*. A box the game cannot read is refused in the red box, naming the order and the setting, and nothing changes. *As text* then shows the same policy with every setting written out, also those at their default. Changes not yet used are kept in the browser (11.23). At the first change in the boxes or in *As text* a panel, *Unsaved policy changes*, floats over the page with **Use this policy for now** (the same as the button under the boxes, or under the text) and **Cancel** (back to the policy in force, as **Discard**). Drag it out of the way by its title bar; it stays until one of its two buttons is pressed, and keeps the place you dragged it to. Pressing it keeps the page where it was.

**Boxes or text.** The boxes show every setting with its meaning, and a name cannot be misspelt. The text sets a whole policy at once, can be copied into a message, a document or a policy file, and is the only way to write if blocks.

#### 11.29 Serve these cities (Serve)

Some cities an airline must serve whatever their routes earn: a goal such as "fly to London", a hub you are building, or a city your passengers connect through. No other order looks at a city for its own sake. *Serve* keeps at least one of your aircraft on a route to each city in its list: when no aircraft flies to a served city, an aircraft is placed on a route serving that city once landing rights are available to reach it. A city may be given by its code or its name, a group of airports (11.17) names every airport in it, and *cities=all* serves every airport whose landing rights you can use, the most populous first, as the Coverage policy (11.32) does.

- **Waiting for landing rights.** Until you can use the city's landing rights it does nothing, and says so in the decision log once a month. It buys none itself: list the city in Buy these first, give Gateways a chain that ends there, or let Expand by range buy it. The message also names the Buy these first entry that already did its work, when one did: an entry in single parentheses such as (NYC, LON, TYO) buys only the first of its airports available, so London may never be bought (11.2).
- **Putting an aircraft there.** Each day, a listed city that no aircraft of yours serves (none flying a route through it, or switching to one) gets one. An idle aircraft goes first; with take=any, when none is idle, the aircraft whose route loses least by its going is taken off it. The route runs out and back through your own usable airports with every leg within the aircraft's range (up to 5 stops, as ATL-BOS-YQX-SNN-LON). With from=best (the default) it is the line with the best estimate among the lines from each of your usable airports, less the cost of flying the aircraft there; with from=home it starts at your home base when that can be done, and with from=nearest (or when from=home cannot be done) at your nearest airport that reaches the city. An existing route with the same stops gets the aircraft; otherwise a new route is made. The aircraft flies there on a repositioning flight if it must (11.15).
- **Ordering an aircraft that can reach it.** When no aircraft you have can get to such a route (a DC-3 cannot cross the Atlantic: its longest leg is 1,000 miles, and Gander to Shannon is about 2,000), it orders the cheapest type in *types* on sale that can, once the cash above the reserve pays for it (buy=on, the default). While that aircraft is on order it waits, and says so; when it is delivered at your home base it is the idle aircraft that goes there.
- **Ordering when the route pays.** With *order\_when\_pays*=on, when no idle aircraft can serve a city and none of your aircraft is needed to reach it, Serve orders the cheapest type on sale that reaches it if a new route there is estimated to make more than a month's ownership of the new aircraft (0.5% of its price), cash above the reserve allowing; one order at a time for each city (*waiting for the DC-3 ordered for PHL*). Without it a city waits for an aircraft that some other order buys. The Coverage policy has it on.
- **Milk runs.** With *extend*=on, before an aircraft is put on a new route to a city, or one is ordered for it, Serve tries adding the city as an extra stop of one of your nearby routes: the policy's own routes flown as a line out and back with fewer than five stops, each leg within the range of every aircraft on it (and within the game's limit on roundabout lines, MaxCircuity). It does so when the longer route is estimated to lose less per month than the new route would (with a new aircraft: less per month's ownership of it), or when no aircraft at all could fly there. When the fleet is at its limit no new aircraft can be bought, so the city is added as an extra stop whenever one of your lines can take it. The decision log says *serve CCS as an extra stop: route R0018 (NYC-MIA-HOU-SFO) becomes CCS-NYC-MIA-HOU-SFO* with both estimates. The aircraft already on the route fly the longer line, so each stop is called at less often. A city no route could take is tried again after 30 days. Extend acts only in act mode.
- **Keeping it there.** The last aircraft serving a listed city is left where it is by Trim losers and Rebalance, and Improve routes does not change a route through a listed city. With cities=all, Improve routes may still change a route, but never drops an airport only that route serves. Other aircraft may join the route or leave it as usual.
- **What it costs.** On the 1st of each month the decision log says, for each listed city, how many aircraft serve it and what their routes made last month, so you can see what serving the city costs. With cities=all it writes one line for all the airports it keeps served (*keep serving 81 airports: ... on 64 routes, which made $5,120,400 last month; 3 of the airports are on routes that lost money*), and a line of its own only for an airport whose routes lost money, so the decision log is not filled with one line per airport.

**The money guard.** A city served whatever it costs can bankrupt an airline: a route to London that loses $60,000 to $139,000 per month will, if Serve keeps it flying. Three settings guard the cash:
- *stop\_below\_reserve* (on by default): while cash is below the Reserve (below zero when Reserve is off), Serve puts no aircraft on a city's route and orders none for it, and the last aircraft serving a city is no longer kept in place, so Trim losers may take it off a losing route. The decision log and a message say so once a month.
- *max\_loss* (any by default, which is no limit): an amount, such as max\_loss=20000, makes Serve put an aircraft on a city's route only when the route's estimate loses less than that per month, and order an aircraft for it only on the same terms. When a city's routes lost more than that last month (on the 1st), Serve pauses the city for six months: its last aircraft is no longer kept in place, and the decision log and a message say so. max\_loss=0 serves only routes estimated not to lose. Estimates can be wrong both ways (a route to London estimated at +$50,251 per month can lose about $60,000), so the pause looks at what the routes actually made. *settle\_months* (1 by default) keeps max\_loss from judging a route's opening month, which carries its start-up costs: a route begun in January with settle\_months=1 is judged first on February's result, on 1 March, as Trim losers' settle\_months does for an aircraft (11.25).
- *stop\_while\_losing* (on by default): while the airline as a whole lost money over its last three months (all three with flights), Serve puts no aircraft on a new route, orders none, and adds no extra stop when the estimate says the route loses money, whatever max\_loss says (as if max\_loss were 0). It goes on as usual once the three months add up to a profit. The decision log says why: "while the airline lost $... over its last three months Serve makes no route that loses money". Routes already flying are left to the Profit guard and max\_loss.

A route's estimate counts the travellers who wait for its next flight (4.1), so a city flown a few times per month is not estimated as if every day's travellers flew. In Suggest mode Serve proposes each step (the aircraft and its route, or the order) under *Waiting for you*, and **OK** works it out again on that day.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `cities` | cities in parentheses separated by commas, such as (LON, TYO): airport codes or names, and group names; or all: every airport whose landing rights you can use. Empty: serves nothing | (empty) | the cities, for example (LON, TYO): airport codes or names, and group names |
| `take` | idle or any | idle | idle: only an idle aircraft is put on a city's route; any: an idle one first, else one taken off another route |
| `from` | best, home or nearest | best | best: the line with the best estimate among lines from each of your usable airports (less the cost of flying the aircraft there); home: the route starts at your home base when its range allows, else at the nearest of your airports; nearest: always at the nearest |
| `buy` | on or off | on | on: when none of your aircraft, on order or flying, has the range to reach the city through your airports, order the cheapest type on sale that does (cash above the reserve allowing) |
| `types` | all, or one or more types separated by commas: DC-3, DC-4, DC-6, Viscount, B707, Electra, B720, B737, B747, B757, A320, A330, DC-9-10 | all | all: any type; or the types Serve may put on a city's route or buy for it, such as types=DC-4, DC-6 (it buys the cheapest of them that reaches the city) |
| `max_loss` | any (the default: no limit), or dollars per month, 0 or more, such as 20000 (0: only routes estimated not to lose) | any | any: serve the city whatever its route loses; an amount: put an aircraft on a city's route only when its estimate loses less than this per month, and pause the city for six months when its routes lost more than this in a month (once settled: settle_months) |
| `settle_months` | a whole number, 0 or more | 1 | months after the month a city's route began before max_loss judges it (began in January, settle_months=1: judged on February's result, on 1 March) |
| `stop_below_reserve` | on or off | on | on: while cash is below the Reserve, put no aircraft on a city's route, order none for it, and no longer keep the last aircraft serving it in place |
| `stop_while_losing` | on or off | on | on: while the airline as a whole lost money over its last three months with flights, open no route to a city and add no extra stop to a route when the estimate says it loses money, whatever max_loss says; Serve goes on as usual once the airline makes money again |
| `extend` | on or off | off | on (milk runs): before an aircraft is put on a new route to a city, or one is ordered for it, try adding the city as an extra stop of one of your nearby routes; done when that costs less per month than the new route would lose (or no aircraft could go) |
| `order_when_pays` | on or off | off | on: when no idle aircraft can serve the city, order the cheapest type on sale that reaches it if its new route there is estimated to pay a month's ownership (one order at a time for each city, cash above the reserve allowing) |

| Line as typed | What it does |
| --- | --- |
| `Serve act cities=(LON)` | keeps an aircraft on a route to London once its landing rights are usable, ordering one that can get there if need be |
| `Serve act cities=(LON, WestCoast) take=any` | London and every airport of the group WestCoast; an aircraft may be taken off another route |
| `Serve act cities=(HNL) from=nearest buy=off` | Honolulu, from your airport nearest to it, with the aircraft you have |
| `Serve suggest cities=(London, Paris)` | proposes each step under *Waiting for you* |
| `Serve act cities=(LON) max_loss=20000` | London, but never a route estimated to lose more than $20,000 per month, and paused for six months after a settled month that lost more |
| `Serve act cities=(LON) types=DC-4, DC-6` | London, flown and bought only with DC-4s or DC-6s |

#### 11.30 Rescue when cash is below zero (Rescue)

An airline whose cash stays below zero for three months goes bankrupt, and everything it has is seized (1.2). Rescue acts on each day cash is below zero, in the airline's daily orders:
1. It cancels aircraft orders not yet delivered, newest first, for their refunds (what the aircraft would sell for just after delivery).
2. If that is not enough, it sells aircraft, the one that lost most last month first (an aircraft that flew nothing counts as losing its costs), until the refunds and sale values cover the shortfall.

Cancellations and sales are queued like a player's, done at the end of the day, and those already queued count, so the next day it does only what is still missing. Each step is in the decision log with its reason, and the airline gets a message. When there is nothing left to cancel or sell, the decision log says so once. Rescue is on (act) in Autopilot, Coverage and Computer and off in every other built-in policy; suggest only writes what it would do in the decision log.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `cancel_orders` | newest_first or off | newest_first | newest_first: cancel orders not yet delivered, newest first, for their refunds; off: keep them |
| `sell` | most_losing or off | most_losing | most_losing: then sell aircraft, the one that lost most last month first; off: sell none |

| Line as typed | What it does |
| --- | --- |
| `Rescue act` | the defaults: cancels orders newest first, then sells the aircraft that lost most |
| `Rescue act sell=off` | cancels orders only; sells nothing |
| `Rescue act cancel_orders=off` | keeps the orders and sells aircraft |
| `Rescue suggest` | writes what it would do in the decision log, and does nothing |
| `Rescue off` | nothing: you rescue the airline yourself (the red line at the top of the page warns you, 1.2) |

#### 11.31 Profit guard (ProfitGuard)

The Coverage policy's guard, in place of Trim losers. Trim losers drops every losing aircraft; Profit guard lets routes lose as long as the airline as a whole makes money. On the 1st of each month it adds up the airline's profit over the last *months* finished months (12 by default; fewer early in a game, but not before 3). While that is at or above *min\_profit* (0) it does nothing but say so in the decision log. While it is below, it acts on one route (*max\_drops*), chosen this way:

- only settled routes (*settle\_months*, 2: a route begun in January is judged first on March's result) that lost money last month, connecting passengers counted (8.4); a route that made money last month is never touched, nor the last aircraft of a route with *Keep last* ticked;
- among them, the one that lost most last month for each thousand people that only it serves (airports no other of your routes calls at). A losing route whose every airport is served by another route too goes first, since dropping it serves the same people for less.

**One aircraft first.** A losing route flown by two or more aircraft first loses one aircraft, the one that joined it last; only a route flown by one aircraft is dropped. The aircraft taken off is kept off the route for six months (*not route R0008d: Profit guard took it off that route on 01 Nov 1949 (kept off for 182 days, until 02 May 1950)*), and the decision log says *take AC0046 off route R0008d (MEL-SYD), flown by 2 aircraft*. So two aircraft that lose money together on a pair where one alone pays leave one behind, rather than both standing idle.

**Dropping a route** takes its aircraft off it (Route every idle aircraft finds them the best route that pays), and Serve leaves the airports that only it served alone for six months (its pause, 11.29). No policy order flies the dropped route's city pairs again for six months: Route every idle aircraft neither joins nor builds a route over any of them, Serve plans no line and no extra stop over them, and Choose and Spend do not count them when they buy (*not NYC-LAX: Profit guard dropped route R0137b on it on 01 Jul 1950 (kept off for six months, until 30 Dec 1950)*). So an airline does not rebuild the same losing pair a few months later. The route itself stays, without aircraft, until you delete it. The decision log and a message give the reason, such as *profit over the last 12 months -$215,000 is below min_profit ($0); the route lost $18,400 last month, $1,226 per month for each thousand people only it serves (TPA: 15 thousand people)*. In Suggest mode it proposes the drop under *Waiting for you*.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `months` | a whole number, 1 or more | 12 | the months whose profit is added up (fewer early in a game, but at least 3 finished months) |
| `min_profit` | dollars, such as 0 or -100000 | 0 | drop a route only while the profit of those months is below this |
| `max_drops` | a whole number, 0 or more; 0: drops none | 1 | most routes dropped on one 1st of the month |
| `settle_months` | a whole number, 0 or more | 2 | a route is judged only from this many whole months after it began |

| Line as typed | What it does |
| --- | --- |
| `ProfitGuard act` | the defaults: while the last 12 months lost money, one losing route a month, the costliest per person |
| `ProfitGuard act min_profit=100000 max_drops=2` | keeps the last 12 months above $100,000, dropping up to two routes a month |
| `ProfitGuard act months=6 settle_months=3` | judges the last 6 months, and routes from three months after they began |
| `ProfitGuard suggest` | proposes each drop under *Waiting for you* |

#### 11.32 The Coverage policy and people served

The Coverage policy aims to serve the largest total population while remaining profitable overall, in any game type. It is Autopilot (11.17) with four changes:

| Order | Autopilot | Coverage |
| --- | --- | --- |
| Expand by range | rank=profit (the best new route), reach=affordable | rank=coverage: most people per dollar, at most two airports waiting to be served (11.4); reach=affordable; gas\_stops=2: first the gas stop that lets the type that would serve a remote airport it holds best reach it, such as Gander for a DC-4 to London (11.4) |
| Serve | off | cities=all take=idle max_loss=any extend=on order_when_pays=on: every usable airport keeps an aircraft, as an extra stop when cheaper, ordering one for it when its route would pay (11.29) |
| Trim losers | act | off |
| Profit guard | off | act: takes an aircraft off, or drops, the route that costs most per person only while the last 12 months lost money (11.31) |

**Reach.** Like Autopilot, Coverage's Expand by range looks at the types the cash above the Reserve could buy (reach=affordable, 11.4), not only the aircraft it owns, so an airline left with no aircraft can get going again: it finds the cheaper type whose route pays. Serve's max\_loss=any takes a losing route, and Rescue may sell that aircraft; with reach=fleet such an airline could be left holding airports it never flies.

Everything else is as in Autopilot: the Reserve, Spend on the 1st, Mix 50/50, Choose with a 24-month payback and min\_profit=0 (aircraft are bought where they pay; Serve takes each new idle aircraft first for an airport not served yet, which is how profitable routes pay for the others), Replace, Rescue, routing with lines of up to 4 stops, Rebalance, Improve routes, spacing, and the island chains for Asia and Pacific.

**People served.** The population of every airport where the airline has at least one scheduled departure (an airport on one of its repeating routes with at least one aircraft), each counted once, however many routes call there. The share is of the population of the airline's territory in a Regional game, else of the world's open airports. It is shown:
- on the Airlines page, for each airline (*People served: 24.7 million people at 12 airports with a scheduled departure: 14.8% of the world's 167.0 million*);
- in the All airlines report, as the columns PeopleServed (thousands) and PeopleShare;
- in the analysis record each month (People, PeopleShare), and on the Compare page as the chart *People served at each month's end (millions)* and the column *People served at the end* (7.13).

**What to look for.** Against Autopilot (same seed), a Coverage airline should hold more airports, serve more of them, and show a higher *People served* line on the Compare page, with less profit. Its 12-month profit should stay above zero; when it dips below, Profit guard acts on one route a month (decision log, order Profit guard) until it recovers. The map shows the network: more small airports, many of them on lines with several stops (milk runs, *as an extra stop* in the decision log). In test games from New York against two computer airlines to 1950, Coverage served about 60 million people at about 34 airports, against Autopilot's 40 million at about 19, with about half the profit and half the fleet. In longer games (to 1956) it served 1.9 to 2.5 times as many people as Autopilot and, once both were at the fleet limit, also made more; with every airline on Coverage nearly every open airport in the world had service by 1956, against under half with every airline on Autopilot.


#### 11.33 Buy route studies (RouteStudy)

Buys a route study (10.15) on the 1st of a month, with Route advice off, when all of these hold: the airline's latest route study is *EveryMonths* months old or it has none; it holds landing rights at *MinAirports* airports or more; and the study's price is at most *MaxShare* of the cash above the Reserve (11.5). Every policy then tries the profitable pairs of the airline's route studies first (10.15), whoever bought them, the player or the policy. Spend weighs those pairs for new aircraft too, and Mix lets a turn go by for a kind the latest study found no paying route for (10.15). It acts in the Autopilot and Computer policies (`RouteStudy act`), so the computer airlines buy studies too.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `every_months` | a whole number, 1 or more | 12 | months between route studies |
| `min_airports` | a whole number, 2 or more (less counts as 2) | 3 | airports with landing rights before the first route study is bought |
| `max_share` | a number from 0 to 1 | 0.1 | most of the cash above the Reserve a route study can cost |

| Line as typed | What it does |
| --- | --- |
| `RouteStudy act` | a route study every 12 months, once the airline holds 3 airports |
| `RouteStudy act every_months=6` | one every 6 months |
| `RouteStudy suggest` | proposes each study, and buys it when you press OK |

#### 11.34 Trade_rights (TradeRights)

Deals in landing rights with other airlines (section 21.6). It works only in a game whose Post Office is on and whose `Federation.Trade` is not false, and its work is done between days, on the Deals page's records, not among the day's other orders. Autopilot and Coverage have it on; the other presets have it off.

**Looking for an airport.** Every `every` days (365 by default: once per year), counted from the game's first day, with the airlines' search days spread evenly through that time, the order lists the airports your airline might buy into: every slot there is taken (while a slot is free, Expand by range buys it from the airport for far less), an aircraft type you own or have ordered reaches the airport from one you can use, and a holder could sell (not its home base; in a Regional game the airport must be one you may hold). It ranks them by the market each would open to you: the travel per month, today, between the airport and every airport you can already use that one of your aircraft types reaches from there. So an airport that opens a big new market comes first. It values the first `consider` of them in full as a buyer, estimates what each holder would give up, and opens a case for the rights with the most room between the two (section 21.7), at the first figure a buyer sends. With `swap` on, where it sees no room in cash (too little of it, most often) it offers one of your airports that you fly no route through in exchange, with a balance in cash. It keeps at most `max_open` cases of its own open, and does not offer again for the same holder's rights within `retry_months`. Whatever these settings say, no airline starts more than `Federation.DealsPerYear` deals (one) in a calendar year (section 21.6), and it opens a case only where it sees a significant advantage (section 21.7).

**Answering.** It answers every offer made to your airline five days after the offer was sent (the days its analysis takes, done beside the clock; section 21.6): accept, counter, or reject, by the rule of section 21.7. With `bids` on, it answers a first offer to buy that is within your reserve by opening a sale by bids when another airline could buy too, to hear from every airline. In another airline's sale by bids it bids once: the middle of the room as it sees it, or nothing when it sees no room. As a seller it takes the best bid that is within its reserve, the day after the bids were due, or none.

**Suggest and act.** With *act* it does all of this itself. With *suggest* it tells you in a message what it would offer, answer, or bid, and why, and leaves the Deals page to you. A computer-run airline always answers the offers made to it, whatever its policy, since an offer must have an answer; it looks for airports and bids only when its order is on.

| Setting as typed | Values | Default | What it does |
| --- | --- | --- | --- |
| `every` | a whole number of days, 1 or more | 365 | days between its searches for an airport to buy, counted from the game's first day (365: once per year) |
| `consider` | a whole number, 1 to 10 | 3 | airports valued in full at each search |
| `max_open` | a whole number, 1 or more | 1 | cases it has opened itself that may be open at once |
| `retry_months` | a whole number, 0 or more | 12 | months before it offers again for rights its offer failed to buy |
| `bids` | on or off | on | on: answer a first offer within its reserve by opening a sale by bids when another airline could buy |
| `swap` | on or off | on | on: offer an airport it does not use in exchange when it has too little cash |

| Line as typed | What it does |
| --- | --- |
| `TradeRights act` | the defaults: looks for an airport once per year, answers offers, bids in sales |
| `Trade_rights act every=30 consider=5` | the same order under the name it has on the Policy page: looks every 30 days and values five airports in full |
| `TradeRights act bids=off swap=off` | bargains with one airline at a time and pays in cash alone |
| `TradeRights suggest` | tells you what it would do; you do it on the Deals page |
| `TradeRights off` | does nothing; you may still deal by hand on the Deals page |

### 12. Policy reference, A to Z

This section is made from the game's own list of orders (airlinesim/policy.py) by tools/doc_tables.py, which also checks that every example line in this document and in the guide is accepted by the Policy page. Every order takes the mode off, suggest or act (11.1); a setting left out keeps its default. Each order's subsection of section 11 has a *Settings* table that gives every value each setting takes.

#### 12.1 Orders and settings

| Order as typed | On the Policy page | Setting as typed | Default | Meaning |
| --- | --- | --- | --- | --- |
| `Auctions` (11.27) | Auctions | `in_reach` | 1 | bid up to this share of the rights price at an airport within reach |
|  |  | `out_of_reach` | 0.3 | bid up to this share of the rights price elsewhere |
|  |  | `every` | 0 | 0: every day; N: every N days, at the airline's turn after every airline's daily orders |
| `BuyAlso` (11.22) | Buy also | `list` | (empty) | the entries, for example (New Orleans, HOU), ((Lakes)) |
|  |  | `ask_when_done` | off | stop the clock and ask you once when this list can buy nothing more |
| `BuyFirst` (11.2) | Buy these first | `list` | (empty) | the entries, for example (NYC, WAS, Alert), (DFW, CHI), ((WestCoast)) |
|  |  | `ask_when_done` | off | stop the clock and ask you once when the list can buy nothing more: every entry is done or its airports are full (otherwise the next rights order takes over) |
| `Choose` (11.8) | Choose | `payback_months` | 60 | months in which an aircraft should pay for itself |
|  |  | `types` | all | types it may buy, as DC-4, DC-6 (all: every type on sale) |
|  |  | `min_profit` | 0 | least profit per month one more aircraft must add (any: buy even at an estimated loss; the aircraft waits parked until a route pays) |
|  |  | `count_wait` | on | count the months waiting for delivery as months that earn nothing |
|  |  | `estimate` | projected | projected: the game's route projection, where one more aircraft adds most; quick: the computers' quick estimate for every pair of your airports the type can fly, each pair a choice of its own, less a repositioning flight from the home base |
|  |  | `affordable_only` | off | on: choose only among types the cash Spend may use can pay for now (off: wait for the best type) |
|  |  | `must_pay_back` | off | on: buy only what pays for itself within PaybackMonths (a score above 0) |
|  |  | `heed_warning` | off | on: pass over a choice the order warning would flag and take the next best |
|  |  | `share` | 0 | weight of revenue beside profit, 0 to 1 (0: profit alone). With share=0.2 a route is worth its profit plus a fifth of its revenue when aircraft are bought, placed and judged (Choose, Route every idle aircraft, Improve routes, Trim losers), so the airline adds departures where they win travellers even at a small loss, as airlines did to win market share |
|  |  | `at_limit` | off | at the fleet limit: off stops buying; trade_in trades in the weakest aircraft (idle first, then the least worth a month over the last three months) when what the type it picks earns beyond it pays the new price, less the old one's sale value, within PaybackMonths; one per day; the old one is sold when the new one arrives |
| `ExpandByRange` (11.4) | Expand by range | `min_share` | 0 | nearest, as a share of that range (0.75 = only airports at least 75% of the range away) |
|  |  | `max_share` | 1 | furthest, as a share of that range |
|  |  | `max_price` | 0 | dearest landing rights it buys (0 = no limit) |
|  |  | `estimate` | projected | projected: the game's route projection; quick: the computers' quick estimate (one aircraft flying the pair out and back, with your default cabin) |
|  |  | `reach` | fleet | types judged: fleet (owned or on order) or affordable (owned, plus the types on sale that the cash above the Reserve could still buy after paying for the rights) or any (every free airport, however far; MinShare, MaxShare and FromHome do not apply) |
|  |  | `from_home` | on | on: a type counts for an airport only where an aircraft of it can get there from the home base through your airports; off: wherever its range covers the pair |
|  |  | `within_reserve` | off | on: buys only landing rights that the cash above the Reserve covers |
|  |  | `max_airports` | 0 | buy no airport while this many are usable (rights in force; ones still waiting do not count) (0: no limit) |
|  |  | `per_aircraft` | 0 | with MaxAirports: this many more for each aircraft owned (max_airports=2 per_aircraft=2: 2 + 2 per aircraft). No effect when max_airports=0, since that means no limit |
|  |  | `prefer_usable` | on | on: airports within reach of one whose landing rights you can use now come before those near only rights bought but not yet usable |
|  |  | `rank` | profit | profit: the best new route less a twelfth of the price; population: the largest city; market: population times income per head to the power 1.5 (as demand is made); coverage: most people per dollar: population over the rights price plus 24 months of the best route's loss; hub: the best-connected airport at the airline's reach, by the markets within one leg of it and of them (methods.py); hub_profit: profit times 0.5 to 1 by how well connected |
|  |  | `regions` | any | where it looks: any, home (the home base's region) or regions such as NorthAmerica, WesternEurope |
|  |  | `ask_when_none` | once | when no landing-rights order finds an airport in a month: once stops the clock and asks the first time in the game, then sends a message each month; never only sends the message; always stops the clock and asks every month |
|  |  | `far` | any | how many airports you may hold that your aircraft cannot reach yet (any: as many as you like; 0: none). Counts only with reach=any. Cannot reach means none of your types, owned or on order, gets there from the home base; with that many held it buys no more out of reach until one comes within reach |
|  |  | `bridge` | off | on: while you hold an airport none of your types can reach, buy first the airport that brings it within reach (the largest such), else the one that gets closest to it |
|  |  | `gas_stops` | 0 | 0: off; N: in a month when no airport within reach pays back its rights within 24 months, buy a gas stop: an airport that, with at most N-1 more, lets the type that would serve a held airport outside your home region best for its price (owned, on order or, reach=affordable, one you could buy) reach it from the home base (Gander lets a DC-4 fly New York to London) |
| `Gateways` (11.3) | Gateways | `chains` | (empty) | chains in order, each in double parentheses, for example ((SFO, HNL, AWK, GUM)), ((GOH, PDL)) |
|  |  | `from` | (empty) | first month to buy in, as 1947-06 (empty: at once) |
| `ImproveRoutes` (11.12) | Improve routes | `margin` | 0.1 | the changed route must beat the route as it is by this share |
|  |  | `min_stay_days` | 90 | days a route is kept before it may be changed |
| `Mix` (11.7) | Mix | `short` | 50 | percent of purchases short haul (0: never short haul) |
|  |  | `long` | 50 | percent of purchases long haul; Short and Long add up to 100 |
|  |  | `wait` | on | on: when the kind due cannot be paid for yet, save up for it and buy nothing else; off: buy the other kind and owe the turn |
|  |  | `max_traded_per_month` | 0 | at the fleet limit: most aircraft traded in a month to reach the shares (0: no limit) |
| `ProfitGuard` (11.31) | Profit guard | `months` | 12 | the months whose profit is added up (fewer early in a game, but at least 3 finished months) |
|  |  | `min_profit` | 0 | drop a route only while the profit of those months is below this |
|  |  | `max_drops` | 1 | most routes dropped on one 1st of the month |
|  |  | `settle_months` | 2 | a route is judged only from this many whole months after it began |
| `Rebalance` (11.11) | Rebalance aircraft | `margin` | 0.2 | the gain elsewhere must beat what its route loses by this share |
|  |  | `min_stay_days` | 60 | days an aircraft stays on a route before it may be moved |
|  |  | `max_moves` | 3 | most aircraft moved in a month |
| `Replace` (11.9) | Replace with a newer type | `payback_months` | 36 | the extra profit must pay the new aircraft's price, less the old one's sale value, within this many months |
|  |  | `max_aircraft_replaced_per_month` | 0 | most aircraft replaced per month: new aircraft ordered for replacements (0: no limit) |
|  |  | `same_role` | off | replace only with a newer type of the same role (short haul or long haul) |
|  |  | `right_size` | on | a route that changes to a bigger type gets only as many of it as carry as many passengers as today; its other aircraft are sold once the new ones have arrived |
|  |  | `close_routes` | off | at the fleet limit, close your weakest routes (least profit per aircraft, counting the connecting passengers they bring to your other flights) whose aircraft a newer type can replace, and trade them in for the newer type that earns most elsewhere |
|  |  | `min_short_routes` | 0 | with CloseRoutes: never fewer short-haul routes than this |
|  |  | `min_long_routes` | 0 | with CloseRoutes: never fewer long-haul routes than this |
|  |  | `max_age` | life | an aircraft this many years old gets a replacement on order (a trade-in, allowed over the fleet limit); it keeps flying until the new one arrives, then is sold. Works even when Replace is off. life: one year before its type's useful life ends (DC-3 29; DC-4, DC-6, Viscount, Electra 19; jets 24; taxes on or off); a number: that many years for every type; 0: never |
| `Rescue` (11.30) | Rescue when cash is below zero | `cancel_orders` | newest_first | newest_first: cancel orders not yet delivered, newest first, for their refunds; off: keep them |
|  |  | `sell` | most_losing | most_losing: then sell aircraft, the one that lost most last month first; off: sell none |
| `Reserve` (11.5) | Reserve | `amount` | 25000 | dollars always kept |
|  |  | `months` | 0.5 | plus this many months of last month's operating costs |
|  |  | `cash_share` | 0 | plus this share of cash (0.2 = a fifth) |
|  |  | `largest` | off | on: the largest of the three parts instead of their sum |
|  |  | `price_level` | off | on: Amount is in 1946 dollars and grows with prices |
|  |  | `hold_tax` | on | on (the default): also keep back the income tax building up this month, not only the tax owed; off (asks you to confirm) spends it until the month's end |
| `RouteIdle` (11.10) | Route every idle aircraft | `ferry` | on | repositioning flights: fly to a better route elsewhere first |
|  |  | `ferry_margin` | 0.2 | a route elsewhere must beat the best one where the aircraft stands by this share (0.2 = 20%) after the flight's cost and the days it takes |
|  |  | `min_profit` | 0 | leave the aircraft idle unless it adds more than this per month |
|  |  | `max_stops` | 2 | most stops of a new route it builds: 2 = two-airport routes only, up to 5 (a line out and back) |
|  |  | `express` | off | new lines of 3 or more stops are express routes (end-to-end passengers get seats first) |
|  |  | `budget` | 1500 | most route projections the line search makes on one day (it keeps the best found) |
| `RouteStudy` (11.33) | Buy route studies | `every_months` | 12 | months between route studies |
|  |  | `min_airports` | 3 | airports with landing rights before the first route study is bought |
|  |  | `max_share` | 0.1 | most of the cash above the Reserve a route study can cost |
| `Serve` (11.29) | Serve these cities | `cities` | (empty) | the cities, for example (LON, TYO): airport codes or names, and group names |
|  |  | `take` | idle | idle: only an idle aircraft is put on a city's route; any: an idle one first, else one taken off another route |
|  |  | `from` | best | best: the line with the best estimate among lines from each of your usable airports (less the cost of flying the aircraft there); home: the route starts at your home base when its range allows, else at the nearest of your airports; nearest: always at the nearest |
|  |  | `buy` | on | on: when none of your aircraft, on order or flying, has the range to reach the city through your airports, order the cheapest type on sale that does (cash above the reserve allowing) |
|  |  | `types` | all | all: any type; or the types Serve may put on a city's route or buy for it, such as types=DC-4, DC-6 (it buys the cheapest of them that reaches the city) |
|  |  | `max_loss` | any | any: serve the city whatever its route loses; an amount: put an aircraft on a city's route only when its estimate loses less than this per month, and pause the city for six months when its routes lost more than this in a month (once settled: settle_months) |
|  |  | `settle_months` | 1 | months after the month a city's route began before max_loss judges it (began in January, settle_months=1: judged on February's result, on 1 March) |
|  |  | `stop_below_reserve` | on | on: while cash is below the Reserve, put no aircraft on a city's route, order none for it, and no longer keep the last aircraft serving it in place |
|  |  | `stop_while_losing` | on | on: while the airline as a whole lost money over its last three months with flights, open no route to a city and add no extra stop to a route when the estimate says it loses money, whatever max_loss says; Serve goes on as usual once the airline makes money again |
|  |  | `extend` | off | on (milk runs): before an aircraft is put on a new route to a city, or one is ordered for it, try adding the city as an extra stop of one of your nearby routes; done when that costs less per month than the new route would lose (or no aircraft could go) |
|  |  | `order_when_pays` | off | on: when no idle aircraft can serve the city, order the cheapest type on sale that reaches it if its new route there is estimated to pay a month's ownership (one order at a time for each city, cash above the reserve allowing) |
| `Spacing` (11.14) | Space aircraft evenly | `min_aircraft` | 2 | aircraft on the route before spacing is turned on |
| `Spend` (11.6) | Spend | `share` | 1 | share of the spare cash (cash above the reserve) an order day may spend: 1 = as many aircraft as cash allows, 0.5 = half of it |
|  |  | `days` | 1 | days of the month it orders on, as 1,15 (empty: every day) |
|  |  | `max_on_order` | 0 | most aircraft on order at once, trade-ins by Replace and Mix not counted (0: no limit) |
|  |  | `per_aircraft` | 0 | with MaxOnOrder: this many more for each aircraft owned (1 + half the fleet: max_on_order=1 per_aircraft=0.5). No effect when max_on_order=0, since that means no limit |
|  |  | `every` | 0 | 0: on Days; N: every N days instead, at the airline's turn after every airline's daily orders |
|  |  | `per_day` | 0 | most aircraft ordered in a day, orders already placed today counted (0: no limit) |
|  |  | `skip_after_loss` | off | order nothing while the airline as a whole lost money last month |
| `TradeRights` (11.34) | Trade_rights | `every` | 365 | days between its searches for an airport to buy, counted from the game's first day (365: once per year) |
|  |  | `consider` | 3 | airports valued in full at each search |
|  |  | `max_open` | 1 | cases it has opened itself that may be open at once |
|  |  | `retry_months` | 12 | months before it offers again for rights its offer failed to buy |
|  |  | `bids` | on | on: answer a first offer within its reserve by opening a sale by bids when another airline could buy |
|  |  | `swap` | on | on: offer an airport it does not use in exchange when it has too little cash |
| `TrimLosers` (11.25) | Trim losers | `settle_months` | 2 | months after the month it joined a route before an aircraft is judged on it (joined in January, settle_months=2: judged from March) |
|  |  | `move_after` | 1 | losing months on its route before it is moved (0: never moved, sold after SellAfter) |
|  |  | `sell_after` | 2 | losing months in a row on its next route before it is sold |
|  |  | `sell_when_short` | on | sell the worst loser, or an idle aircraft, when cash is below the reserve |
|  |  | `every` | 0 | 0: on the 1st; N: at the first of its turns each month, a turn every N days after every airline's daily orders |
|  |  | `judge` | route | route: each aircraft on its current route; aircraft: each aircraft's whole result a month, wherever it flew (moved after MoveAfter losing months in a row, sold after SellAfter) |
|  |  | `connecting` | on | count the connecting passengers a route brings to your other flights |
|  |  | `delete_empty_auto_created_routes` | on | delete routes the policy made that no aircraft flies or is on its way to |
|  |  | `delete_empty_hand_created_routes` | on | also delete routes you made by hand that no aircraft flies or is on its way to |

Several BuyAlso lines make several lists. Older names: Replace's `max_per_month` is still read as `max_aircraft_replaced_per_month`; TrimLosers's `delete_empty_routes` is still read as `delete_empty_auto_created_routes`; Replace's `alternate` is read and ignored; ImproveRoutes's `all_routes` is read and ignored. The buying orders of older policy files (CashFloor, FleetMix, BuyMix, OrderAircraft and the statements do_not_buy_short_haul and do_not_buy_long_haul) are converted to today's orders when a policy is loaded (11.26).

#### 12.2 Other lines

| Line as typed | What it is |
| --- | --- |
| `name = My plan` | the policy's name |
| `WestCoast = (LAX, SFO)` | a named group of airports (11.17); it may hold other groups, not itself |
| `# a note` | a note: everything after # is ignored |
| `if (condition) then` | starts a block (11.18); blocks nest as deep as you like |
| `else if (condition) then` | the next branch, tried when the ones before it did not hold |
| `else` | the branch taken when none before it held |
| `end if` | closes the block (also `end` or `endif`) |

#### 12.3 Condition values

A condition compares these with numbers, using >=, <=, >, <, = and != (or <>), joined by and, or, not and parentheses. Numbers may have $ and commas.

| Value | Meaning |
| --- | --- |
| `profit_12_months` | the last three months' profit times four (fewer months at the start of the game) |
| `profit_last_month` | last month's profit |
| `cash` | cash now |
| `net_worth` | net worth now (11.21) |
| `fleet_size` | aircraft owned |
| `fleet_with_orders` | aircraft owned plus aircraft on order |
| `short_haul_share` | short-haul aircraft as a percent of the fleet, orders counted |
| `long_haul_share` | long-haul aircraft as a percent of the fleet, orders counted |
| `year` | the year, as 1948 |
| `date` | today, compared with a month (1948-01) or a day (1948-01-15) |
| `regional` | 1 in a Regional game (13), 0 in a Classic one |
| `territory` | the airline's territory in a Regional game, compared with = or != and a name in quotes, such as "Latin America"; empty in a game without territories. An airline may have several territories: = holds when the name is one of them, != when it is none of them |

### 13. The Regional game

In a Regional game each airline serves one part of the world, airlines hand passengers to one another, and each is judged by the service it gives for what it costs as well as by profit. In a Classic game (also called Global) every airline may go anywhere.

**Choosing the game type.** The heading of the Players table's *Territory* column on the Game page is a choice, *Global* or *Regional*, and it decides the type of the next game you start (10.5). Each airline ticks the territories it serves: one, several, or none, which is Global; an airline whose type is Inactive has Inactive as its territory. A new airline's is Global, and the table remembers each choice. If every active airline has Global the game is Classic; if any active airline has a territory the game is Regional.

- **In the Players table.** Ticking a territory for an inactive airline makes it active (the first airline Human, the others Computer); choosing Inactive makes it inactive, and an airline made Inactive in the Type column gets Inactive as its territory. The line under the table says whether the next new game is Classic or Regional, and changes as you choose; it also names the game in progress (*game in progress: Classic*), with a ⚠ warning when it differs from the next new game. The table is only for the next game you start: territories ticked while a game is being played do not change that game.
- **Airlines left on Global.** In a Regional game the territories chosen stay as they are (two airlines may share one), and each active airline left on Global gets the first territory nobody has, in the order North America, Latin America, Europe, Africa and Middle East, Asia and Pacific. An inactive airline gets none. The table keeps Global for it, so the next game fills it in again.

**Territories.** North America (the region NorthAmerica); Latin America (LatinAmerica); Europe, Africa and Middle East (WesternEurope, EasternEurope, Africa, MiddleEast); Asia and Pacific (EastAsia, SouthAsia, SoutheastAsia, Oceania, Pacific). An airline's home base, where its aircraft are delivered, is its territory's hub: the game's home base (Atlanta unless chosen otherwise) for North America, Mexico City, London and Sydney. The policy's *home* (regions=home, from\_home) is that hub.

**Several territories.** An airline may tick several territories, and airlines may share territories (Player 1 and Computer 1 both North America, say). The first territory ticked is its home territory: its hub is the airline's home base, shown as *← home* and the hub's code to the right of its box. Unticking the home territory moves home to the earliest territory still ticked; ticking it again puts it at the end, so home does not move back. The airline buys landing rights in all its territories, the policy condition *territory* holds for any of them (`territory = "Latin America"` is true for an airline with Latin America among its territories), and its service score counts all of them together.

**Landing rights.** An airline buys landing rights only at airports of its territory and at the shared ports. The monthly draft, the policy's landing-rights orders and auctions keep to them: only the airlines whose territory holds an airport bid for its slot. The Airports page names your territory and marks the shared ports *⇄ shared*.

**Shared ports.** New York, Miami, New Orleans, Los Angeles, London, Cairo, Honolulu and Tokyo, and the fuel stops the ocean crossings need (Canton Island, Wake, Shemya, Gander and Nuuk), are open to every airline and have 4 slots each instead of 2. The ocean stepping stones are shared ports too: Guam, Nadi (Fiji), Pago Pago, Anchorage, Bermuda, Ponta Delgada (Azores), Reykjavik, Shannon and Dakar (`Regional.SteppingStones`), so an airline of any territory can buy the chain of stops an ocean crossing needs. The Map rings the shared ports in bold black and the airport lists mark them *⇄ shared*. A saved game keeps the shared ports it was started with.

**Strict cabotage.** Each active row of a Regional game has a *Strict cabotage* tick box, off at first and remembered. Without it an airline may fly any route between airports where it holds landing rights, so a route between two shared ports, such as New York-London for a Latin America airline, is allowed. With it every route must touch the airline's own territory: at least one stop in one of its territories. A route that does not is refused with the reason (*strict cabotage: a route must touch your own territory*), and the policy's orders and estimates pass such routes over.

**Interline tickets.** A passenger may change at a shared port from one airline's flight to another's, on one ticket, as on an airline's own connecting tickets (5.3): the first airline sells the ticket, the fare is split by miles, and the same limits apply (the detour, at most 4 legs, the onward flight at least once in *MaxConnectHours*, the whole journey within *MaxJourneyHours*). The demand table counts them under the first airline.

With the weekly split on (1.5) the airlines work as under a block-space agreement. At the start of each week the partner holds, on its flights from the shared port to the destination, a block of seats per day for the first airline's passengers. The block is the travellers expected to buy those tickets (from the week's shares), at most the first airline's own seats to the shared port, and all blocks on a partner's flights together at most its seats onward. The first airline sells only up to the day's block, and the partner's own passengers cannot have the held seats. At the end of the week the passengers sold are booked on the partner's flights that held the seats: the partner gets its share of the fare and the passengers count on its legs. A block bigger than the sales flies its spare seats empty that week; the next week's block is worked out again. So a little fewer passengers change airline with the split on than day by day (283 against 323 in a 40-day test with Atlanta-Miami on one airline and Miami-Havana on another).

**Starting aircraft.** Latin America and Asia and Pacific start with a DC-4 (`Regional.StartingAircraft`); North America and Europe, Africa and Middle East start with a DC-3. In 1946 the first two have airports too far apart for a DC-3 to earn much. The gift stands for the American foreign aid of the time, which helped airlines in the developing world (Civil Air Transport in Asia, for one, was owned by the CIA from 1950 and later became Air America). Even so, in 1946 Latin America and Asia and Pacific have few airports open and little traffic (Latin America has 11 airports and about 74,000 would-be travellers per month), so an airline there may find no route that pays at first; a later start year gives it more to work with.

**Fleet limit.** 100 aircraft per airline, aircraft on order counted, as in a Classic game (`Regional.MaxFleetSize`; 0 is no limit). In the Analytical Tool (15) a new Regional game has no fleet limit unless the Game page's *Fleet limit per territory* boxes give one: an airline's limit is then the sum of its territories' limits, its aircraft fly anywhere in its territories, and an airline with a territory that has no limit has none (`Regional.TerritoryFleetLimits` holds the limits of a game started that way).

**Policies that know the game type.** The policy conditions regional and territory (11.18) let one policy play both kinds of game, or each territory its own way, for example `if (territory = "Latin America") then` before the orders that suit a DC-4 start.

**Service score.** Over the last 12 months (fewer early in a game): the percent of the territory's would-be travellers the airline carried (its passengers on trips that start in the territory, against the travellers the game's demand would send between the territory's airports at the reference fares), times the percent of the territory's open airports its routes call at, divided by its annual cost in $ millions (operating costs plus depreciation). Higher is better service for the money: 0.26% of the travellers × 4.3% of the airports ÷ $0.5 million a year is a score of about 2.3. The Airlines page gives the score with its parts, and the *All airlines* report has the columns PassengerShare, AirportShare and ServiceScore beside profit.

**Settings.** `GameType` and the `Regional` block of data/config.json (CONFIG): the territories, hubs, shared ports, SteppingStones, StartingAircraft, SharedSlots, FuelStopsShared and MaxFleetSize.

### 14. Other Airlines

The game has a few airlines; the real world had many more. *Other Airlines* stands for every airline that is not in the game. It is not an airline with aircraft, routes or money: it is one more offer on every city pair, which travellers weigh against our airlines' offers in the usual way (by fare, time and frequency²), and which every estimate of a route (Try a route, Route outlook, the policy's choices) sees too. The travellers who choose it are lost to our airlines. Without it, the game's long-haul markets would have many times the historic traffic all to themselves (in 1966 North America-Europe 9.6 times, North America-Asia 17 times), and our aircraft would fly 93% to 99% full at up to 1.5 times the reference fare.

**Its seats while fares are regulated.** Each city pair belongs to a traffic flow by the regions of its two cities: North American domestic, North America-Latin America, North America-Europe, North America-Asia, within Europe, Europe-Latin America, Europe-Africa, Europe-Asia, within Africa, within Asia, Oceania, within Latin America, and the rest. Each flow has its historic traffic in revenue passenger-miles per year (*data/other\_airlines.json*), from these sources:

- United States 1946, 1950, 1960, 1970 and 1973, and the average seats per aircraft: F. A. Spencer, "Technology, Economics, and Corporate Strategy in US Air Transportation, 1946-73", *Business and Economic History* 7 (1978), Table 1 (FAA and CAB data);
- the world flows in 1960 and 1970, and the ICAO world total in 1950: A. Sarames, "World Air Travel Demand, 1950-1980" (Lockheed, 1972 MIT/NASA workshop, NASA NTRS 19730024135), from ICAO data; before 1960 each flow outside the US is scaled back by the world total less North America, the least certain figures;
- passengers carried 1970 to 1978, world and United States (World Bank indicator IS.AIR.PSGR, from ICAO), as the growth after the last traffic figure.

Between those years the traffic grows smoothly (log-linear). A flow's traffic is spread over its city pairs in proportion to each pair's demand at the reference fare times its miles (the game's own demand, in July of the year, without the business cycle). A pair's part is its demand over the flow's demand in the real world, so in a shuffled world (10.7) Other Airlines carry the same share of the travellers as in the real world, whatever demand the shuffle dealt each city. A pair's travellers per month, divided by the historic load factor (*LoadFactor*, 0.6) and multiplied by the strength (below), are Other Airlines' seats per month on the pair, in first and economy as the pair's demand is; cargo space in the same proportion. Its departures per month are those seats over the era's average seats per aircraft (25 in 1946, 37 in 1950, 65 in 1960, 110 in 1970, 135 from 1973). Its fare is the reference fare.

**It gives way seat for seat while fares are regulated.** Every seat our airlines offer on a pair (the seats per month of the departures that sell it) is one seat fewer for Other Airlines, down to none: the market is shared, not doubled. A route estimate counts the seats of the route being estimated the same way, so a new route that takes 2,000 seats per month on a pair meets an Other Airlines with 2,000 fewer seats, as it would once it flies. Connecting-passenger estimates see Other Airlines but not the give-way. When a route's seats push Other Airlines off a pair completely, the estimate leaves them out of that market, as travellers do with an offer that has no seats; otherwise the estimate would size the whole market at Other Airlines' fare, and the price optimizer would push the route's fares to the cap.

Two settings change this for the regulated years, for experiments; both are off by default. *RegulatedGiveWay* is the share of our airlines' seats it gives way: 1 (the default) is seat for seat, 0.5 gives way half, 0 keeps all its historical seats whatever our airlines fly. With *RegulatedRace* on, where its seats on a pair were fuller than *RaceLoadFactor* (0.6) the month before, it adds seats and departures to bring them back to it, never more than *RaceMax* (2) times its historical seats, as airlines competed with departures while fares were fixed. At full strength either one leaves our airlines almost no travellers in the 1940s, when the game has far more travellers than history had.

**After deregulation it follows the market** (from *DeregulationYear*, 1978, with *OtherAirlines.Response* `market`, the default). Other Airlines then acts like the airlines that could enter any market:

- **Its fare** covers the cost of flying the pair, plus *Margin* (5%). With *CostRule* `realistic` (the default) the cost is that of the aircraft a real airline would choose for the pair. It picks from the types this game has on sale that year that can fly the distance. For each type it works out how many flights per day would carry the pair's travellers (those who would fly at the reference fare) at *MarketLoadFactor* (0.7). It then chooses the type whose cost per traveller, plus the travellers' cost of waiting for a flight, is least. The waiting cost is the game's own (*Demand.WaitCostPerHour*, 2% of the reference fare per hour, over half the 18-hour operating day divided by the flights per day). So a busy short pair gets smaller aircraft flown often, and a long thin one a large aircraft flown less often. Each aircraft flies *BlockHoursPerDay* (7) hours a day, about what the game's airlines reach. A pair too thin to fill even one flight a week (*MinFlightsPerWeek*, 1) is flown that often with emptier seats, so its fare is high. The cost per seat counts hourly, departure, ownership and indirect costs, plus the cost per passenger, and is worked out for each band of 25 miles of distance, at the middle of the band. With *CostRule* `ideal` the cost is the cheapest seat of any type ever built that is on sale that year, flying 10 hours a day. First class and cargo keep their proportion to economy of the reference fares.
- **Its seats** are those that carry the travellers who would fly the pair at that fare, at *MarketLoadFactor*, times the strength. Where fares are high it adds seats; where its fare drives travellers away it offers fewer. With *GiveWay* 0 (the default) it offers them whatever the game's airlines fly, as a competitor would, so the game's airlines must match its fare to fill their seats. With *GiveWay* 1 it takes away one seat for every seat the game's airlines offer, so they can sell well above its fare and still fill their aircraft; values between give way in part.
- **Its seats follow its sales** (*FollowSales*, on): each month its seats on a pair are the travellers it carried there the month before over *MarketLoadFactor*, never more than the seats it has room for and never less than *SalesFloor* (10%) of them, so it stays on the pair and can grow again. A pair where it carried no one the month before (one the game's airlines did not fly, or the game's first month) keeps the seats it has room for. How often it flies stays that of the seats it has room for, as if it flew the same timetable with smaller aircraft, so a cut does not feed on itself.
- **Phase-in:** the change runs over *PhaseInYears* (5) from 1978.

With *Response* `history`, Other Airlines keeps the reference fare after 1978, and its traffic stops growing: it keeps the capacity it had then.

**What it does to the game after 1978.** Without the market response the game's airlines sold far above Other Airlines' fare and still filled their aircraft, with margins above 30%. With the market response, the realistic cost and no giving way, their margin from 1980 to 1991 is about 2% to 11% until 1987 and 14% to 20% after, and their fleets stay near 50 aircraft. Real US airlines made a few percent in those years. Other Airlines fills 71% to 76% of its seats at a margin of 15% to 27%, not the 70% it aims at, because it cannot have more seats than the market at its fare would fill.

**Strength.** *OtherAirlines.Strength* scales its seats: 0 is no Other Airlines, 1 is history. A new Classic game has half strength (0.5), and one in the Enhanced Game or the Analytical Tool full strength (15). In the Analytical Tool the Game page has an *Other Airlines strength* box for the next new game (0 to 1; it is kept between runs), and the Game Admin can change the game in progress on the Settings page (10.10), where *OtherAirlines.LoadFactor* is too.

**Where to see it.** Reports, *Other Airlines* (7.8):
- for each market you sold last month, your travellers, those who chose Other Airlines, your share and *Other Airlines' seats per month now (estimate)*;
- *Other Airlines year by year (estimates)*, which sets Other Airlines against all the game's airlines: its travellers, passenger-miles, load factor, average fare, cents per passenger-mile, revenue, profit and margin, beside the game's airlines' travellers, load factor and margin, and Other Airlines' share of the travellers. Travellers and passenger-miles are counted; its seats (on the markets where it carried travellers), revenue (its travellers at its fares) and cost (each seat flown at the cost of the cheapest suitable aircraft, plus the cost per passenger) are estimates and say so. Where a value cannot be worked out, the table says *not calculated*.

The game counts Other Airlines' travellers by month and city pair for 13 months (economy *OtherAirlines* in the save) and keeps the yearly totals for every month (economy *OtherAirlinesHistory*). With the weekly split each airline's week counts Other Airlines as one more airline in the share of the week's travellers.

**What it does in the early years.** At full strength, with three airlines on Autopilot, Other Airlines carries 72% to 85% of the travellers in our markets, and our aircraft still fly 83% to 99% full, because the airlines fly only where it pays. An airline ends six years from 1946 with about a third of the net worth it would have without Other Airlines.

### 15. Three ways to play

One game engine, three ways to see it: **Classic**, the **Enhanced Game** and the **Analytical Tool**. The way decides only what the pages show and which defaults a new game takes. The rules, the saves and the results are the same in all three, so a game started in one way opens in another.

**Choosing.** Every time the program starts, a start page asks which way to play, each button with one line: *Classic: run an airline by hand, as in the original 1946 game, best for a first game*; *Enhanced Game: pick a starting position, a region of the world, and let policies fly the routine for you*; *Analytical Tool: every setting, specified seeds, strict cabotage and the comparison tools, for studying airline structure*. The last choice is marked (*Last time you chose Classic*): press it to go on as before, or choose another; the game in progress opens in the way chosen. Above the buttons, **What each way shows** opens the table below in a box, first placed to the right of the buttons; the box can be dragged and closes with *Close*, the button again, or Esc. The Game page keeps the Players table's notes, and the note on an airline switched on during the game, behind **Explanation** buttons; so does the Fleet page for ordering, used aircraft, and your aircraft.
- Until a way is pressed, the header's box of clock buttons, *Find* and the page menu is greyed out, with the words *Not yet: choose a way to play first* above it (so the grey is not the only sign). A clock button or key pressed anyway is refused with a red message and plays no day, and a page chosen from the menu keeps the question on screen with the same message. *Text* size and the keys list still work. Before the first choice the top bar says *Way to play: not chosen yet (every page shown)*.
- *Utilities, Way to play*, or the *Way to play* link in every page's header, changes the way at any time. `run.py --play classic` (or enhanced, analytical) opens straight in a way and keeps it.
- The Way to play page also lists the settings a new game started now takes in each way (start, starting cash and aircraft, game type, Other Airlines strength, taxes, fleet limit, layout studies, how passengers are settled, the seed). It has the seed for new games in Classic and the Enhanced Game: a new one from the clock for every game (the default) or always one number. That number also sets a shuffled world's shuffle, so the same number plays the same shuffled world again.

**What each way shows.** Every page, box and button not shown in all three is tagged with the lowest way that shows it (the table in airlinesim/ways.py):

| Page or box | Classic | Enhanced Game | Analytical Tool |
| --- | --- | --- | --- |
| Game, Airports, Routes, Fleet, Airlines, Map, Messages; Try a route; Find and the Site map | yes | yes | yes |
| Auctions page, Sell a slot by auction (Airports page), Used aircraft from the bank (Fleet page) | no | yes | yes |
| Players table: Name, Type, Months | yes | yes | yes |
| Players table: Policy at start, Territory (Global or Regional) | no | yes | yes |
| Players table: Strict cabotage | no | no | yes, ticked for a new airline row |
| Start a new game: start date, aircraft at start, starting position | the start date (1 January 1946 when empty) | yes | yes |
| Seed | new from the clock | new from the clock, Play this seed again | Specified or From the clock, Play this seed again |
| Shuffled world | yes | yes | yes, with its own seed |
| Aircraft types for a new game | no (the standard types) | yes | yes |
| Reports | statement, all airlines, routes, aircraft, routes considered, net worth history | all | all |
| Market studies, Connecting tickets (Routes page) | no | yes | yes |
| Policy page | no | yes | yes |
| Log (with every airline's actions for the Game Admin) | the Game Admin only | yes | yes |
| Game Admin (changing a computer's policy where the Policy page is shown) | yes | yes | yes |
| Tracking, Compare, Settings, Mail (the federation's Post Office, 21), acting as a computer | no | no | yes |
| Starting positions editor, analysis record, weekly split, taxes, connecting estimates and Debug switches, fleet limit per territory, Other Airlines strength | no | no | yes |

Find and the Site map list only the way's own pages, sections, reports, settings and policy orders. A page the way does not show, opened from an old link, says which ways show it. A button of a hidden box that reaches the game anyway (an old page, a typed address) is refused, naming the ways that show it, such as *Rejected: taxes is not part of Classic; it is shown in the Analytical Tool*.

**Never a silent change.** Switching changes only what is shown: the game in progress keeps its rules and settings. When the game uses something the way hides, the Game page says so in one line, such as *The game in progress keeps its policy orders (Player 1: Autopilot); the Policy page is shown in the Enhanced Game and the Analytical Tool. A new Classic game starts without them: you fly by hand.*, or *Computer 2 plays under strict cabotage ...; the box shows in the Analytical Tool*. The same notes follow the switch's status line. The computer airlines still play by their policies in Classic. A game not yet started takes the chosen way's settings when the way changes.

**A new game's defaults.**
- **Classic:** the Start date box (1 January 1946 when empty; a later start gives the Enhanced Game's five era aircraft, 10.9), no territories (Global), the human airlines by hand (no policy at start, and the game does not ask before the first day, 10.12), the standard aircraft types, income tax and depreciation as in history (as every way), Other Airlines at half strength. Classic's Game page has no switch for taxes and depreciation, and its stop-the-clock box has no policy items.
- **Enhanced Game:** as the form says, Other Airlines at full strength, no strict cabotage.
- **Analytical Tool:** as the form says, Other Airlines at full strength unless its box says otherwise, a Regional game with no fleet limit unless the boxes per territory give one (13), and the Settings page's changes for new games (those apply only here).

Fares are optimized automatically in every way (11.13).

### 16. The flow model (estimates)

*Enhanced Game and Analytical Tool.* Beside the game's own estimates, which value one route at a time (10.1), the **flow model** solves the whole month at once. It never changes the game: it only reads the state, and a "what if" adds or takes out a route for the length of the solve.

**What it solves.** The month from today, for as many days as the month has, per class (first, economy, cargo):

- **Seats** on every leg of every repeating route with aircraft: the aircraft on the route stepped through the month by the game's own day rules (curfew, block hours per day, turnaround, even spacing, the timetable cap), from where they are now, times their seats.
- **Offers** in every market: nonstop legs, through tickets, connecting tickets (one change of plane at a hub) and Other Airlines, at today's fares (above the regulated cap, the cap).
- **First choices** from the game's demand: the weekly split among the airlines, then within each airline the departure rounds (each day's travellers choose among the offers leaving that day), as in 4.1. A day with a departure carries the travellers who waited for it since the last one, fewer the longer they waited.
- **Seats taken** by the game's law: until 1978 first come, first served, with travellers already on board or changing planes first; from 1978 by seat values, the markets with the highest reference fare first. A traveller changing planes who finds the onward leg full is lost, as in the game.
- **Second choices**: travellers whose first choice is full try the airline's and the others' offers that still have seats, in proportion to their weights in the choice. (In Flow mode, section 17, the game's own rule applies unless second choices are switched on.)

The month's flow is where all of these agree: each leg's travellers fit its seats, each path's travellers are its requests times its acceptance, and the requests include the second choices. It is found by repeated sweeps, each moving every acceptance part of the way toward what the network makes of the current loads. It takes about a hundred sweeps; a big network of 1957 takes 4 to 8 seconds in Python 3 and 1 to 3 in PyPy.

**Money.** Revenue is each path's travellers times the fare charged; handling is a cost per passenger. A nonstop or through ticket's revenue goes to its route; a connecting ticket's is split between the routes it rides by the miles flown on each. Flying cost (block hours times the type's hourly cost) and departure fees come from the month's departures; ownership is 0.5% of each aircraft's price per month.

**Where it shows.**

- **Try a route** (Routes page, Reports, Routes considered): a button *Network effect (flow model)* under the best type and number of aircraft. Pressed, it solves the month with the route (its aircraft new, at the first stop, ready today; fares set as Try a route sets them) and without it, and shows the route's own profit, revenue and passengers; what your other routes win or lose; your airline as a whole; the other airlines' change; and how many more travellers fly across the game. For one of your own routes (a route number), it is the month with the route against the month without it, its aircraft as if sold. The explanation lists the three routes the change takes most travellers from and the three that gain most.
- **Route outlook**: a button *Add flow model figures* adds a column *Flow model profit per month* (connecting tickets included). A route's card has a button *What this route adds (flow model)*.
- **Reports, Flow model against last month** (Analytical Tool): last month solved on today's network against what the simulator flew: each airline's passengers, cargo, revenue and costs, the economy loads leg by leg (R squared and mean error) and the trips by kind. Best on the 1st of a month, before the month's changes.

**How close.** On test months the flow model's legs fit the simulator's with R squared 0.86 to 0.99; in a June 1957 test each airline's passengers came within 2%, revenue within 3% and costs within 1%. A route's network effect was checked against the simulator by playing the month with and without the route, for 44 busy routes: the flow model's median error was $88k per month against $367k for the one-route estimate, closer on 41 of the 44, but within 15% on only 10. So the network effect is a better guide than the one-route estimate, not an exact figure.

### 17. Flow mode

*All three ways to play.* The Game page's box **How passengers are settled** chooses between two ways of playing a period. Both are simulations; they differ in how they simulate.

- **Day by day (discrete time steps)** (the default): the clock moves one day at a time and every departure sells its seats as it leaves, round by round (4.1 to 4.3). It is a discrete-time simulation rather than a discrete-event one: there is no queue of timed events, though within a day the aircraft on spaced routes move in time order.
- **By the flow model** (Flow mode): the aircraft still fly day by day by exactly the same rules (curfew, block hours per day, turnaround, even spacing, the timetable cap, refits, repositioning, deliveries), so departures, positions, block hours and costs are the same kind of thing as day by day. Only the passengers are settled differently: once a **period**, all at once, by the flow model of section 16, from the flights that actually flew that period. Rather than playing the sales out departure by departure, it finds where the period's passenger flows settle: a damped fixed point, the resting point of the differential equations tau ds/dt = V(s) - s, where s are the legs' acceptances of new travellers.

**The period.** A week (days 1-7, 8-14, 15-21, 22-28 and the 29th to the month's end) or a month. The player chooses; a week is the default and the closer to day-by-day play. Flying cost and departure fees are paid on the day of each departure, as day by day. Passengers do not cross from one period to the next: nobody is on board or waiting to change planes when a period starts.

**By the month, a little faster.** Settled by the month, fares are paid as the departures fly and settled at the month's end, a pair's shares are taken week by week, and an estimate tries two fares instead of five. A game runs about 10% to 25% faster than by the week, in the C++ engine as in Python, and its results differ somewhat from the week's (airlines about 4% poorer in one test game, richer in another). By the week, revenue reaches cash at the end of each week.

**What the flow model does with a period.**
- **Seats and demand.** The seats are the seats that flew, leg by leg. The demand is the period's part of the month's (its days over the month's days), with the departure rounds from the period's own departures, and Other Airlines' seats for the period. Travellers choose by the game's fares, frequencies and times, and take seats by the year's law (first come, first served until 1978, seat values from then).
- **Connections the same day** (build 103, with `HoldOnwardSeat` as day by day, 5.3). A connecting ticket is offered on a flight to the hub only when one of the airline's flights on to the destination leaves the hub the same day, at least `MinConnectHours` after landing; the departure rounds count only those flights. A game saved before build 103 keeps the old rule.
- **A full flight.** Travellers who find no seat follow the game's own rules. As in a departure round of day by day (4.2), a traveller whose flight is full tries the other flights of the same round, in proportion to their weights and less the dearer they are; a full flight takes no part. The travellers still without a seat then take the seats left free on the pair's nonstop flights of any airline, as day by day's same-day rebooking does (4.3). A flight with no seats in a class is not offered in that class at all, as day by day (the travellers are not counted as turned away).
- **Second choices** (Analytical Tool). A row of the box switches second choices on instead: every traveller whose first choice is full then tries the next best offer with seats, the airline's own included, as in the flow model's estimates (section 16).
- **Money.** Each path's travellers pay its fare (above the regulated cap, the cap). A through or connecting fare is split over the legs it rides by their miles, as day by day; handling is paid once per traveller. Each leg's travellers and money go to the leg's departures in proportion to their seats, so a departure's load is its leg's average for the period.
- **Records.** Other Airlines' travellers go to their record, and the Demand report's rows are filled from the paths: wanted (first choices), flew, no seat (first choices the offer could not carry, as the game counts them), and from full flights (second choices).

**With the weekly split on** (1.5), Flow mode also plays the split's way: each airline sells a pair from its share of the travellers worked out as the period begins (a pair nobody sold then is each airline's whole; an airline that begins to sell a pair others sold has none of it until the next period), and the travellers each airline turned away go to the pair's other airlines the next period.

**Decisions in Flow mode.** By default the airlines' policies run in one process, so each airline sees its rivals' moves of the same day at once. *As the weekly split* runs each airline's policy orders in a process of their own, so that an airline decides without seeing what its rivals do that day; a choice made there holds whatever the period. Because the game sees each departure full or not while the flow model sees the period's average, the flow model's second choices within a round are more than the game's: with decisions as the split they are scaled by a **fitted round factor**, 0.5, measured on five test weeks as the factor that gives the passengers the game flew. In the Analytical Tool the box shows both: Decisions in Flow mode and the Round factor (0 to 1).

**Policies in Flow mode** run daily, weekly (the 1st, 8th, 15th, 22nd and 29th) or monthly (the 1st), as the player chooses; weekly is the default. Orders that act on the 1st (Trim losers, the rights orders and others) still act on the 1st. A Spend order limited to certain days of the month acts only on those that are policy days. Whatever the choice, **Rescue** checks cash every day, so an airline below zero still cancels orders and sells aircraft at once. Weekly or monthly policies save some time.

**Speed.** One process settles every airline at once. A period's solve takes a fraction of a second in the 1940s and one to two seconds in 1952 (PyPy). The passengers are therefore not the slow part; the policies' estimates and the re-pricing of routes after changes are. The Game page shows the last period's time.

**How close.** Whole games of four computer airlines on Autopilot, played from 1946 both day by day and in Flow mode with weekly periods, on five seeds: the median airline's net worth in Flow mode was 3.6% lower in 1950 and 4.3% lower in 1955, with the same leader in all five games both years. One airline can still end well away from its day-by-day self, since an early difference changes which routes it opens.

**Traveller traces** (Reports, *Traveller traces (Flow mode)*). The flow model's travellers are known itinerary by itinerary, so the last period can be traced as particles are traced through a solved flow in a hydrological model:

- *From airport*: exactly where the travellers who started there went, by destination, airline and kind of trip.
- *Route and leg*: exactly who rode one leg, by where they started and where they were going. *Draw their paths on the Map* under the table opens the Map with those travellers' paths drawn (below), zoomed to the airports the paths use.
- *Sample N travellers* (seed S): N travellers drawn from the paths in proportion to their travellers, each put on actual departures of the period: the first flight chosen by its seats, a through trip on the same aircraft's next leg, a change of plane on the first onward flight that leaves at least the minimum connecting time after landing. The same seed gives the same travellers.

Traces cover the last full week: with weekly periods a month ends with a period of one to three days (29 to 31 December, say), so when the last period was shorter than a week the traces are of the week before it. Reports and the Map say which week is traced and why. Traces are not saved with the game. Day by day, Tracking (section 8) follows simulated passengers instead.

**Traveller paths on the Map.** In Flow mode the Map's settings have *Traveller paths on*, a list of every leg the last period flew (*R0067c A3 (PIT-CHI) leg 1 PIT-CHI*). Choosing a leg draws the travellers who rode it, itinerary by itinerary, from the airport where they started to the one where they were going, through every airport on the way, along the great circles of the legs they flew:

- each line is everyone who took that path (the flow model knows travellers by itinerary; *Sample* in Reports follows single travellers flight by flight), and its width grows with them, from 1.2 pixels for the fewest to 9 for the most;
- a small square marks where they started and an arrowhead where they were going; the line is solid for a nonstop trip, long dashes for a through trip (the traveller stays on board) and dots for a trip that changes plane, so nothing is told by colour alone;
- the traced leg itself is a dashed line on a light band, labelled with its travellers; the other routes are drawn faint and without their symbols;
- pointing at a line names its airports, travellers, share of the leg, kind of trip and airline, and a table under the map lists the same, with a sample of each line and the legs flown (the same airports flown on two routes, say LAX-PIT on either of two routes then PIT-CHI, make one line);
- at most 60 itineraries are drawn, the largest; the rest, and any itinerary with under half a traveller, are counted in a line under the table.

Outside Flow mode, or before its first period, the Map says in words that there are no paths to draw.

**Flows on the Map.** *Flows* (7.10) draws an arrow for each direction of each leg, as wide as its travellers per week, from the period Flow mode settled last, the coming month as the flow model solves it, or last month as flown; the coming month works in every game.

**Saves and switching.** The choice (passengers, period, policies) is saved with the game, and loading a Flow game goes on in Flow mode. The switch can be changed at any time; the log notes each change, and the Game page remembers the last choice for new games. A game can be played partly each way.

### 18. Real-world data: what the game takes from history, and how to bring it up to date

The game tries to be a business simulation, not a fantasy. Wherever it can, it takes its numbers from published history. This section covers each part of the model that rests on real-world data: what the data is, where it comes from, how the game turns it into its own numbers, and how a keeper of the game updates it when newer data comes out. Each data file lives in `data/`, and each tool that rebuilds one lives in `tools/`. Every rebuilt file records its sources inside itself.

#### 18.1 What history decides, and what it does not

History sets the **world the airlines play in**: how many people live in each city, how rich they are, how prices, fuel and pay rise, which aircraft exist and what they cost, and how much the airlines not in the game (Other Airlines) fly. History does **not** set what the airlines in the game do. Their traffic, fares and profits come from the game's own rules (demand, prices, seats, costs) working on that world. This is how the game can be checked: if its rules are right, the traffic they produce in a historical world should come out close to the traffic that really flew. Where it does not, the rule is fixed rather than the history; the border factors (18.2) are such a fix, for demand between regions.

#### 18.2 The data, part by part

| Part of the model | File | What it holds | Source | Tool that builds it |
|---|---|---|---|---|
| City people | `data/airports.json`, `Pop` | People (thousands) every 5 years, 1950-2035 | United Nations, *World Urbanization Prospects 2018*, file F12 (cities of 300,000 or more); 2020-2035 are the UN's projections | `tools/city_data_442.py` |
| City income | `data/airports.json`, `Income` | Income per head relative to the USA of the same year, every year 1946-2022 | *Maddison Project Database 2023*: real GDP per head in 2011 international dollars, the country's over the USA's | `tools/city_data_442.py` |
| The USA's own income | `data/us_income.json` | US real GDP per head by year, 1946 = 1, to 2022 | Maddison Project Database 2023 | `tools/city_data_442.py` |
| Prices (inflation) | `data/cpi.json` | US consumer price index by year, 1946-2010 (1946 = 19.5) | US Bureau of Labor Statistics CPI-U, annual averages (the values match it; the file came over from the Mathematica version) | by hand |
| Aircraft types | `data/aircraft.json` | 28 types: first and last years of sale, price, range, speed, seats, useful life, hourly and departure costs | Wikipedia articles on each type and the manufacturers' figures they cite (section 10.8); costs by the rule of OPERATING_COSTS | by hand |
| Fuel prices | `data/fuel_price.json` | The airlines' price of jet fuel, US cents per gallon, every year 1946-2025 | US Energy Information Administration: jet fuel wholesale price by refiners 1978-2021, Gulf Coast jet fuel spot price after it, crude oil first purchase price before 1978 scaled to jet fuel (an estimate) | Settings page, *Update fuel prices*, or `tools/update_fuel_prices.py` (section 20) |
| Airline pay | `data/labor_cost.json` | Wages and salaries per full-time employee of US air transportation, every year 1948-2025 | US Bureau of Economic Analysis, national accounts, from FRED (three series joined at 1987 and 1998) | Settings page, *Update airline pay*, or `tools/update_airline_pay.py` (section 20) |
| Interest rates | `data/interest_rates.json` | Five US series by year, percent per year: Treasury bill, prime, Aaa, Baa, municipal bonds | Federal Reserve Bank of St. Louis (FRED): TB3MS, MPRIME, AAA, BAA, WSLB20; yearly averages (21.5) | Settings page, *Update interest rates* |
| Fuel burn | `data/aircraft.json`, `FuelGPH`, `Fuel` | Gallons a type burns in a block hour, and whether it burns aviation gasoline (pistons) or jet fuel | Typical published figures for each type (estimates, rounded) | by hand |
| Other Airlines' traffic | `data/other_airlines.json` | Revenue passenger-miles by flow (North America, North America-Europe, ...) 1946-1978, seats per aircraft | Spencer (1978) from FAA and CAB data for the USA; Sarames (1972) from ICAO data for the world's flows; World Bank (ICAO) passengers carried for 1970-1978 | by hand |
| Border factors | `data/border_factors.json` | A factor for each flow and year scaling demand between regions so it stands to history as North American demand does | Fitted to `data/other_airlines.json` to 1978 and, from 1985 to 2018, to the World Bank's passengers carried by region (indicator IS.AIR.PSGR, from ICAO) | `tools/border_factors_446.py` |

Airports that a source does not cover keep their earlier numbers and say so. `PopSource` and `IncomeSource` on each airport in `data/airports.json` name where its numbers came from: 18 airports (small islands and fuel stops such as Gander and Guam) are not UN cities, and 9 countries (such as Bermuda) are not in Maddison.

#### 18.3 What the game does with the data

- **Between data points** the game interpolates on a log scale, so a steady rate of growth stays steady between the points.
- **After the data ends**, the game does not carry the last trend on for ever:
  - a city's growth in people fades, halving every `Economy.GrowthHalfLifeYears` (15) years;
  - its income relative to the USA stays at its last value, so no country overtakes the USA unless the data says it did;
  - the USA's income grows at `Economy.USRealGrowth` (2%) per year;
  - prices rise at `Economy.InflationAfterData` (2.5%) per year;
  - fuel (and airline pay, when followed) follow the consumer price index from their last year;
  - border factors stay at their last fitted value.
- **Before the data starts**, the first value is held (income, border factors), or the first trend is carried back (people).
- **The market of a city** is its people times its income to the power 1.5. Demand between two cities is the gravity model of the business rules (Demand): the square root of the product of their people, times the share of their people who can afford to fly (those above an income threshold, from the Census Bureau's US incomes and a Gini index for each region), falling with distance, times the border factor of their flow. With *Demand.IncomeThreshold* off it uses their incomes to the power 1.5 and a travel trend of 2.5% per year instead. With *Demand.Seasons* on (off by default) demand also varies by month, from 0.82 in February to 1.18 in August (six months on south of 10 degrees South).
- **Other Airlines** carries the historic traffic of each flow, spread over the game's city pairs in proportion to their demand. From deregulation (1978) it follows the market instead: it sells at the cost of the aircraft a real airline would choose plus a margin, and its seats follow its own sales (section 14).
- **Costs** follow fuel prices year by year, and the types' costs match history's 1965 figures (section 20).

#### 18.4 How to check the model against history

`tools/border_factors_446.py` prints, for each flow and fitted year, the factor needed (it fits data/border_factors_income.json for the income threshold, or with INCOME_THRESHOLD=0 data/border_factors.json for the formula before it). `goaltests/todo467/cal467.py` compares North American demand with history 1946-2018 under both formulas. A factor far from 1 shows where the gravity model and history disagree; North American domestic travel is the reference, with a factor of 1. The goal-test reports compare the game's traffic, margins and load factors with history, and the Other Airlines report shows Other Airlines year by year beside the airlines in the game, with its seats and money labelled as estimates.

#### 18.5 How to bring the data up to date

Keep the raw downloads. Put each in a dated folder (such as `data442/raw/`) with a `sources.txt` that gives each file's address, the date, its size and its sha256, so anyone can check that the game was built from those files. The folders the present data came from are in `data/sources/` (data442 and data446, with their CSV files and `sources.txt`; the raw downloads themselves are left out, and `sources.txt` says where to get them). Then:

1. **City people.** Download the newest *World Urbanization Prospects* (the UN publishes a revision every few years; WUP 2025 replaced WUP 2018 on the UN's site, and the 2018 files are in its archive). Write the cities of the file into `city_pop_wup2018.csv` (code, UN city, UN country, the match, and one column per 5 years), and run `python3 tools/city_data_442.py DATA_DIR`. Check the airports the tool reports as unmatched. A new revision may name a city differently, and the match column records each choice.
2. **City income.** Download the newest Maddison Project Database (or another series of real GDP per head with the same years for every country). Write one row per game country into `country_gdppc_maddison2023.csv`, with its years as columns. Composite countries, such as the USSR and then Russia, take two rows with "use to YYYY" and "use from YYYY" notes. Then run the same tool, which also writes `data/us_income.json`.
3. **Prices.** Add the newer years of the US CPI-U annual averages to `data/cpi.json`. Prices beyond the last year rise at `Economy.InflationAfterData`.
4. **Fuel prices, airline pay, and interest rates.** The Game Admin presses *Update fuel prices*, *Update airline pay*, and *Update interest rates* on the Settings page (Utilities), or, for the first two, runs `python3 tools/update_fuel_prices.py` and `python3 tools/update_airline_pay.py`. Section 20 says what the first two read and how to do it by hand; section 21.5 does the same for the interest rates.
5. **Aircraft.** Add a type to `data/aircraft.json` with its sourced figures, mark estimates, and follow OPERATING_COSTS for its costs. Section 10.8 lists the sources of each type.
6. **Traffic history and border factors.** Download the World Bank's passengers carried (indicator IS.AIR.PSGR) for every country and region as JSON into `data446/raw/wb_IS.AIR.PSGR_1970-2019.json`, with the years you want. Add the years to `LATER` in `tools/border_factors_446.py`, and run `python3 tools/border_factors_446.py DATA_DIR`. A better source of traffic by flow, such as ICAO's traffic by route group in passenger-kilometres (divide by 1.609 for miles), can be written into `flows_later.csv` by hand; set `WB_LATER = False` so the tool leaves the file alone.
7. **Run the tests.** New data changes every game, so the tests that record exact cash amounts (the 3-year games) and the tests that name a city's numbers need new expected values. Each such test keeps its old values in its note. Then compare the game with history again (18.4) and say what changed in BUILD_HISTORY.

#### 18.6 For an AI helping to keep the game

When asked to update the data, follow the steps above, keep the raw files and their `sources.txt`, never type numbers from memory into a data file, mark any estimate as one, and report which airports, countries or flows the new source does not cover. When the game and history disagree, say so and propose a change to a rule. Do not adjust the data to make the game fit.

### 19. The C++ engine and the game's own mathematics

#### 19.1 The C++ engine

The game's days are played by a C++ library in the game's `lib` folder when the library for the computer is there (`libasim.so` on Linux and WSL, `asim.dll` on Windows); Python draws the pages. Without a library (on a Mac, or with the file missing) Python plays the days. Both play the same game: the same seed gives the same result to the cent. Nothing on the pages differs except that the clock runs faster: 10 to 16 times in four test games played month by month and week by week (200 weeks of a 1975 game take 14 seconds in the engine and 132 in Python). Pages take as long as before, so how much faster a whole game is depends on how often you look at them.

**Which engine plays** is named in the top bar beside the build: *C++ engine* or *Python*; resting the pointer on it says why. The Settings page (Utilities, in the Analytical Tool; for the Game Admin in every way to play) has a card at the top, *Engine*, that says the same, and the Game Admin can change the engine there. The choice is kept between runs and is not part of a save. To play in Python whatever is in `lib`, choose Python there or start the game with `ASIM_ENGINE=python`.

**Cores.** The engine shares its fare searches over the computer's cores, and on the 1st of the month the estimates behind Rebalance and Improve routes: each core works from its own copy of the engine's remembered tables, reading the game itself, which waits meanwhile. It asks the computer how many it has: up to 4 it uses them all, above 4 half the logical cores, at least 4 and at most 8. The result of a game never depends on it: the same seed gives the same game on one core or on eight. The Settings page's *Engine cores* box (Utilities, *Compare cores*) says how many are in use; the Game Admin can switch to one core and back, and *Compare one core with all cores* plays the next 30 days of the game in progress twice on a copy, on one core and on all, and gives both times with a verdict (under 3% apart is no difference). The game in progress is not touched. The choice is kept between runs and is not part of a save. Starting the game with `ASIM_THREADS` set to a number (0: ask the computer) overrules the page, which then says so. On a 4-core computer the gain is mostly on the 1st of the month (in a 4-airline game of 1962, 1 December took 6.7 seconds instead of 10.0); on a computer with more cores the comparison tells.

**How the two work together.** While the clock runs the game lives in the engine. Python hands it over when a run starts and takes back only the parts a page reads, when the page reads them. Before the next day Python hands back the parts it took, since a page may have changed them. The large parts that only the engine writes (the statistics, the economy, the analysis, the history and the ledger) are the exception: a page drawn while the clock runs reads them as a copy for that game day, which is never handed back. Of the statistics, which grow by one month every month (56 MB in a 1967 game), the engine gives only last month and this month; the older months, which no longer change, are read once a month. So a page left open, the Map or a Dashboard panel, costs the clock little: in a 1967 game of four Autopilot airlines a month takes about 28 seconds with no page open, a page reading the statistics after every day makes it about 32 seconds (137 when the whole part went back and forth), and a page reading every part after every day about 58 seconds (188). A save made while the clock runs, the automatic save on the 1st of the month too, writes the engine's own copy of each part the engine holds, which loads as the same game; nothing is taken back from the engine, so in a 1980 game (statistics about 100 MB) the save takes about 2 seconds instead of 15, and the next day does not pay for handing the parts back. The engine decides when the clock stops. Estimates asked for from a page (Route outlook, Network effect, the Flow model report, market studies) are worked out in Python.

**One day at a time.** A new game plays one day at a time in one process, in the engine and in Python alike: every airline sees the other airlines' moves of the day before. The weekly split by airline (1.5) is a different game, because an airline does not see the other airlines' moves of that week; in four 5-year test games an Autopilot airline ended 12% to 60% richer with the split on. A game saved with the split on keeps it on while Python plays it. The engine never splits: when it plays such a game it goes on day by day, and the Game page says so.

**When Python plays although the library is there.** The engine does not play the Regional game (13), traveller traces of single departures (8), the Debug switch, Flow mode's second choices and split decisions (17), connecting prices set by hand, or policies saved by builds 39 to 45. A game that uses one of these plays in Python, and the Engine card names the rule. If the engine fails inside a day, the game goes back to the start of that run and Python plays the run; nothing is lost.

**Kept answers.** The engine keeps the answer of a route estimate (the fare search) while nothing it rests on has changed: the routes, the aircraft on them, the fares and the month. The answers are exactly those of the full search, and games that search many routes run up to 1.9 times faster. Python works each estimate out afresh.

**Empty seats in route estimates.** A route estimate counts connecting travellers only into seats the other route leaves empty (10.1). `Pricing.EmptySeatsMemory` says how long each route's empty seats are remembered: `month` (new games: worked out afresh on the 1st of each month), `day` (every day; a loaded game then always repeats straight play, and route searches are about 1.5 times slower in the engine) or `routes` (until a route or an aircraft's assignment changes; a game saved without the setting plays this way). With `month` or `routes` a game loaded in mid-month can differ slightly from the same game played straight through, because a save does not hold the memory.

**Checking a library.** `python3 tools/engine_check.py` (on Windows `python tools\engine_check.py`) plays nineteen kept games in the library (among them two with the income threshold or mail pay on, one from 1961 with the default settings, one from 1982 to 1984 in which estimates count the travellers Other Airlines turns away, two with connecting seats held on a same-day flight, one of them in Flow mode, one from 1958 with weaker demand for very short trips, and two without auctions, one with a bankruptcy and one with a closing), on one core and on all cores, and compares every day with what Python wrote (`lib/selfcheck`). It takes under a minute, writes nothing, and ends with one line: the library plays the kept games exactly as Python does, or it does not and should not be used. Run it once after installing a new build on Windows.

**Building the library.** The engine's source comes as its own zip (AirlineSim\_cpp\_engine\_source). With g++ 13 or newer, `make libasim.so` builds the Linux library in about two minutes and `make asim.dll` the Windows one (on Linux, with `g++-mingw-w64-x86-64-posix`); copy the file to the game's `lib` folder and run the check above. A change to a rule of a day's play is made in the Python game and in the engine together, and the kept games are made again from fresh games checked day by day.

#### 19.2 The game's own mathematics

A game played twice from the same seed comes out the same to the cent, on any computer and under any Python. Three things would otherwise get in the way. The functions `exp`, `log` and `**` of the computer's own mathematics library give a different last digit on some machines. CPython 3.12 and later add long lists of numbers with a correction that PyPy does not make. And loops over sets run in an order that changes from one run to the next. Small differences in the last digit grow into different cents and, now and then, a different decision.

The game works out exp, log, powers, sine, cosine, arcsine and its random bell curve itself, in `airlinesim/xmath.py`, with only + − × ÷ and square roots. It uses the same methods as the standard C libraries (fdlibm and musl). It adds lists of numbers plainly, one after another, and every loop over a set runs in sorted order. Flow mode numbers its offers and works through them in that order. So:

- the same game gives the same result to the cent under CPython and PyPy, on Windows, Mac and Linux, and in every run;
- the C++ engine (19.1) can be checked against the Python game day by day, to the last digit (`tools/engine_check.py`).

The game's own functions are slower than the computer's: day by day about 12%, Flow by the month about 30% in CPython.

#### 19.3 The fast library for Flow mode

When Python plays the days, the Flow mode solve (section 17) can run in a small C++ library that makes up that time. The library is not in the zip, because it must be built for each kind of computer. To build it on Linux or WSL:

```
sudo apt install g++
python3 tools/build_native.py
```

On a Mac, `xcode-select --install` gives clang++, which the tool also uses. When the game starts, it checks the library's exp, log and power against its own and uses it only if every digit agrees. `python3 tools/build_native.py --status` says whether it is in use, `--remove` deletes it, and `ASIM_NATIVE=0` switches it off for one run. With and without it the game is the same to the cent. Without it the game runs in Python alone.

### 20. Costs that follow history: fuel and airline pay

Real airlines' costs did not simply rise with prices. Fuel cost about 12 cents a gallon through the 1960s, doubled in 1974, reached a dollar in 1981, halved in 1986 and passed three dollars in 2008. Airline pay rose much faster than prices until deregulation and fell behind them afterwards, yet the cost of flying an aircraft for an hour, crew and maintenance included, rose about as fast as prices. The game follows the price of fuel from the start of the game, and can follow airline pay as an option.

**The rule.** Each type's hourly cost (crew, fuel and maintenance, in its price year's dollars) is split in two.
- **Fuel.** The fuel part is its fuel burn per block hour (`FuelGPH` in `data/aircraft.json`) times the price of fuel in its price year. Each year that part becomes the same burn times that year's price of fuel. Piston types burn aviation gasoline, which costs `Economy.AvgasFactor` (1.3) times jet fuel. The price of fuel is `data/fuel_price.json`, one value a year; after its last year it follows the consumer price index.
- **Crew and maintenance.** The rest moves with the consumer price index. With *Economy.LaborCosts* `history`, *Economy.LaborShare* (0.7) of it moves instead with the wages and salaries per full-time employee of US air transportation (`data/labor_cost.json`), and the remainder, parts and materials, with the consumer price index; before 1948 and after the last year of the table, pay moves with the consumer price index.

The overhead factor (1.7) applies to both parts. A type's cost in its own price year is the same as if every cost followed prices. Departure fees and aircraft prices rise with the consumer price index.

**Why prices and not pay.** Each type's hourly and departure costs are set so that its direct cost per seat-mile in 1965 matches what US airlines paid that year (OPERATING_COSTS). Carried back to 1946 with the consumer price index, the DC-3's direct cost is 1.69 cents per seat-mile, near the 1.65 cents of the US domestic airlines' aircraft costs in 1946. Carried back with airline pay it would be 1.17 cents, 29% too low.

**What it means.** Fuel is about a tenth of a piston airliner's hourly cost, a quarter of a jet's around 1970, half of a 747's in 1981, a quarter again in 1987 and half in 2008. Airline pay in 1978 bought 2.2 times what it bought in 1948, and by 1995 it bought 28% less than in 1978. With *Economy.LaborCosts* `history` an old type grows dearer to fly as pay rises (a DC-3's hour in 1970 costs $443 instead of $264), and after 1978 every type grows cheaper (a 747's hour in 1990 costs $11,749 instead of $12,807). Other Airlines' cost (section 14) follows the same rules.

**For comparison.** *Economy.FuelPrices* `cpi` makes the fuel part follow the consumer price index. A game saved before the game followed fuel keeps the consumer price index for it, and a game saved with *Economy.LaborCosts* `history` keeps following airline pay.

**What the player sees.** On 1 January every airline is told what fuel now costs (and, with *Economy.LaborCosts* `history`, how airline pay moved), as the price of fuel was announced in the classic game: "New year 1974: fuel now costs 30 cents per gallon, 77% more than last year; flying costs rise with it." and "New year 1988: airline pay is 5% lower than last year, while prices rose 4%; crew and maintenance costs follow it." The Game page's aircraft tooltips and route estimates use the year's costs, so they show the change at once.

**Where fuel prices come from.** Three yearly tables of the US Energy Information Administration (EIA):

| Name | Table | Years used |
|---|---|---|
| `jet_wholesale` | Kerosene-type jet fuel, wholesale/resale price by refiners (dollars per gallon) | 1978 to its last year |
| `crude` | US crude oil first purchase price (dollars per barrel) | 1946-1977, times jet fuel's price per barrel over crude's in 1978 (1.80): an estimate, since no airline fuel price series before 1978 was found |
| `jet_spot` | US Gulf Coast kerosene-type jet fuel spot price (dollars per gallon) | after the wholesale table ends, times 1.03 (`SpotMargin`) |

**Where the pay comes from.** Three yearly series of the US Bureau of Economic Analysis's national accounts (wage and salary accruals per full-time equivalent employee, air transportation), read as CSV files from FRED, the Federal Reserve Bank of St. Louis's data service:

| Name | FRED series | Years |
|---|---|---|
| `pay_1948` | J4443C0A052NBEA (old industry codes, SIC) | 1948-1987 |
| `pay_1987` | B4443C0A052NBEA (SIC) | 1987-2000, joined to the first at 1987 |
| `pay_1998` | N4444C0A052NBEA (NAICS) | 1998 on, joined to the second at 1998 |

**Bringing them up to date (Settings page).** The Game Admin opens *Settings* in the Utilities menu. The sections *Historical data: fuel prices* and *Historical data: airline pay* list the tables with their web addresses and the last check of each.
- *Check links* tries each address and says whether it gives a yearly table the game can read, with its first and last year.
- *Update fuel prices* reads all three fuel tables and writes a new `data/fuel_price.json`, keeping the old one as `data/fuel_price.previous.json`; *Update airline pay* does the same for `data/labor_cost.json` (the old table is kept as `data/labor_cost.previous.json`). Nothing is written unless every table can be read.
- When EIA moves a page, find the table on eia.gov (search for its name), open its annual view, and put its address in the box beside the source, then *Save link*. When FRED moves a series, search fred.stlouisfed.org for its name and use `https://fred.stlouisfed.org/graph/fredgraph.csv?id=` followed by the series's id. An empty box puts back the original address. The links are kept in `data/data_sources.json`.
- The same can be done without the game running: `python3 tools/update_fuel_prices.py` and `python3 tools/update_airline_pay.py` (add `--check` to only check the links).

**By hand.** Open `data/fuel_price.json` and add a line for each new year under `Prices`, such as `"2026": 230.0`, in US cents per gallon of jet fuel, the year's average. Any source of airline jet fuel prices will do (the US Bureau of Transportation Statistics publishes the airlines' own cost per gallon); say which in `Method`. For pay, add the years to `PerEmployee` in `data/labor_cost.json`, in the same dollars (join a new series at a year it shares with the table, as the tool does). Start a new game, or load one: the tables are read when the program starts.

#### Older aircraft cost more to maintain

An aircraft's maintenance grows with its age: little while the maker's warranty covers it, quickly as it comes off warranty, and slowly after that. The game follows the rates RAND measured on US Air Force aircraft (M. Dixon, *The Maintenance Costs of Aging Aircraft*, RAND MG-486, 2006): maintenance grows 17.6% per year of age for the first 6 years, 3.5% per year from 6 to 12, and 0.7% per year after 12.

**The rule.** The crew and maintenance part of each flight's hourly cost (not the fuel part) is multiplied by 1 + 0.45 × (the aircraft's maintenance against that of an aircraft of its type's reference age, less 1). 0.45 is maintenance's share of that part, an estimate. Age counts whole years from the day the aircraft was bought, so a used aircraft keeps its age.

**Each type's reference age.** The types' costs were matched to what US airlines paid in 1965 (OPERATING_COSTS), and those airlines flew fleets of every age. So a type's cost is taken to be that of its 1965 fleet's age: 1965 less the middle of its deliveries up to 1965 (from its first year to its last year of sale, at most 1965), in whole years. A type first delivered after 1965 takes 3 years.

| Type | DC-3 | DC-4 | L-049 | L-749 | B377 | DC-6 | DC-7 | Viscount, DC-7C | Electra | B707 | B720 | B727-100, DC-9-10 | Later types |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Reference age (years) | 22 | 18 | 19 | 16 | 15 | 12 | 9 | 8 | 5 | 3 | 2 | 0 | 3 |

| Age (years) | 0 | 6 | 12 | 20 | 30 |
|---|---|---|---|---|---|
| DC-3: crew and maintenance, times the type's | 0.68 | 0.89 | 0.97 | 0.99 | 1.03 |
| DC-6 | 0.69 | 0.92 | 1.00 | 1.03 | 1.06 |
| B707 and later types | 0.83 | 1.28 | 1.45 | 1.50 | 1.57 |

**What it means.** A new aircraft flies its first years cheaper than its type's figure, most of all the early propeller types, whose 1965 fleets were old; a jet's cost climbs steeply over its first twelve years. Replacing old aircraft pays sooner. Route estimates and Other Airlines use the type's figure; the cost charged for each flight follows the aircraft's age.

**What the policies make of it.** Replace and Choose count it:

- **Replace** adds to a new aircraft's extra profit what it saves in crew and maintenance against the old aircraft at the old one's age. Each old aircraft on a route is judged on its own: the older it is, the sooner a new one pays back. With *RenewSameType* on (off by default), an aircraft a year old or more may also be replaced by a new one of its own type, when the saving alone pays back the new one's price, less what the old one sells for, within Payback months. In test games that kept propeller fleets young into the jet age, so jets replaced them later and the airlines ended poorer; with it off, the airlines ended a little richer than without weighing age, with younger fleets.
- **Choose**, and so Spend and the trades it makes, counts what a new aircraft of each type saves against its type's figure while new. This favors the early propeller types most, whose figures stand for old fleets. A used aircraft is counted at its own age.
- Route estimates themselves, Serve, and the other orders still use the type's figure.

The saving is the estimate's flying cost for the aircraft, times one less its own hourly cost over its type's.

**Settings.** *Aircraft.Aging*: `Enabled` (on in new games), `PoliciesWeighAge` (on: Replace and Choose count it as above; off: they use the type's figure), `RenewSameType` (off: Replace renews an aircraft with a new one of its own type only when on), `MaintenanceShare` (0.45), `GrowthByAge` (the rates by age), `ReferenceAge` (`by_type`, as above, or a number of years for every type), `ReferenceYear` (1965) and `LaterTypeAge` (3). A game saved before the rule plays without it.

### 21. The federation: two seams and the Post Office

AirlineSim is being opened so that other simulations can play in the same game: airport authorities that set fees and build slots, a bank that lends, investment bankers who arrange deals. Each of these is a *federate*, as each airline is, and as the world and market the airlines share is. The first stage (21.1 to 21.4) changes no result of any game. The second (21.5 to 21.8) brings interest rates from history and the first deal between federates, a trade of landing rights; it changes a game only when a deal is made.

#### 21.1 The two seams

Everything the game asks about airports, and everything it asks about the bank, goes through two short lists of questions: the *airport seam* and the *bank seam*. Behind each seam sits a *stand-in* that answers.

| The airport seam asks | The classic airports answer |
| --- | --- |
| How many slots has this airport? | Two (LandingRights SlotsPerAirport); more at a shared port of a Regional game |
| What does access cost? | The price of landing rights by the airport's market, for the year |
| From when can access bought today be used? | After the rights delay (RightsDelay) |
| What does one departure of this aircraft type cost? | The type's departure cost for the year, the same at every airport |

| The bank seam asks | The classic bank answers |
| --- | --- |
| What will the bank pay for this aircraft? | Its sale value: the lower of today's new price and the price paid, by the share of its life left |
| What is the bank's share of the price paid for landing rights? | One half (Auction BankBidFraction): its bid in every auction of a slot, and what rights count for in net worth |
| How many months may an airline stay below zero? | Three (Bankruptcy GraceMonths) |
| What interest is due on a cash balance? How much may an airline borrow? | None, and nothing |

The classic stand-ins are the rules described in the rest of this document, so a game plays to the cent as it did before the seams existed. The settings `Federation.Airports` and `Federation.Bank` name the stand-ins; this build has only `classic`. The Python game and the C++ engine (19.1) both ask through the seams. The engine has the classic stand-ins only, and a game that names another plays in Python.

#### 21.2 The Post Office

Federates do not reach into one another. They exchange messages, and the *Post Office* carries every one.

- Every federate has one **box**. In this build the federates are the airlines (P1, P2, and so on), the world and market (WORLD), the airports (AIRPORTS: the classic airports, under one name until each city has an authority of its own), and the bank (BANK).
- A message is **addressed** to one box, or **published** under a **topic**. A published message goes to the box of every federate subscribed to the topic, except its sender. A federate reads only its own box.
- Every message has an identifier made of its sender and the sender's own count (`P2-000017`), the day it was sent, the day it takes effect, its kind, and a body of plain data: numbers, dates, names, and lists. A field that is not calculated is empty and says why in words.
- **The next-day rule.** A message posted on one day takes effect the next day at the earliest, as a purchase asked for today is carried out at the end of today.
- **No sender has priority.** The messages due on a day are all in the boxes before any federate decides. They are filed in an order that comes from the messages themselves: the day sent, then the sender, then the sender's own count. The order of senders is drawn afresh each day from the game's seed, with a random stream of its own, so a game repeats exactly however many computers play it, and no federate is first for long.
- The Post Office keeps every message in a **log**, in delivery order. The log is saved beside the game as its own file (`<name>_mail.json`); a game with no mail has no such file.

**What is published now.** The Post Office publishes what the game does already, from the game's own records, and nothing in the game acts on what is published. It also carries the offers and answers of business cases (21.6), which the airlines do act on.

| Topic | Published by | When | Holds |
| --- | --- | --- | --- |
| Accounts | every federate | each month, sent on its last day | an airline: revenue, cost, profit, cash, debt (nothing under the classic bank), net worth, fleet, routes, and airports; the world, the airports, and the bank: what they received and paid, and their balance |
| Notices | the airports, the bank, the world | when it happens | access granted (landing rights bought) or refunded, a slot sold or bought at auction, an airline gone, books that do not balance |
| Calendar | the world | each year, sent the day before it begins | the year's price level, fuel price, and airline pay; interest rates are not loaded yet |
| FeeTable | the airports | each year | the departure fee by aircraft type, the price of access by airport, the slots, and the delay |
| BankTerms | the bank | each year | interest on cash (none), lending (none), the months of grace, the bank's share for landing rights |

Because the mail is read from the game's records after each month is played, it is the same whichever engine played the days, and a Post Office switched on in the middle of a game publishes the game's whole past at once.

#### 21.3 The books

Each month the Post Office checks the books. An airline's cash should change by exactly what it earned from flying plus its recorded payments (the ledger). The other side of each payment is put to the account of the federate across the table: landing rights to the airports; aircraft sold to or bought used from the bank, and auctions of slots, to the bank; ticket revenue, flying costs, new aircraft, tax, and all else to the world. A month *balances* when every airline's cash changed by exactly that much, to the dollar. Then every dollar that left one account entered another, and the changes of all accounts sum to nothing. A month that does not balance is listed on the Mail page, and the world publishes a notice. (With the Debug switch on, the game checks each airline's cash the same way at the end of every day: 6.4.)

Under the classic rules the airports and the bank have no costs of their own, so their accounts only grow or shrink with what the airlines pay and receive. A later stage gives them costs, and reasons.

#### 21.4 The Mail page

*Mail* is in the Utilities menu in the Analytical Tool (key O). It has the switch *Post Office on* (the setting `Federation.On`, saved with the game, off in a new game), the stand-ins behind the two seams, the federates with the number of messages in each box, the messages, the books, and the list of topics, including those that later stages will publish.

A player sees the box of their own airline. The Game Admin sees any box, the whole log in delivery order, and the books: for each of the last 36 months, the change in every account and whether the month balanced.

#### 21.5 Interest rates from history

The federation prices money as history did. `data/interest_rates.json` holds five series of the United States by year, in percent per year, each figure the average of the figures published for that year:

| Series | What it is | Years | Source (FRED series) |
|---|---|---|---|
| `short` | Three-month Treasury bill | from 1934 | TB3MS |
| `prime` | Bank prime loan rate | from 1949 | MPRIME |
| `corporate_aaa` | Moody's seasoned Aaa corporate bond yield | from 1919 | AAA |
| `corporate_baa` | Moody's seasoned Baa corporate bond yield | from 1919 | BAA |
| `municipal` | Bond Buyer index of 20 municipal bonds | 1953 to 2016 | WSLB20 |

They are American figures used for the whole world, as the game's prices, fuel, and pay are. The Baa yield was 3.2% in 1950, 5.2% in 1960, 9.1% in 1970, and 16.0% in 1981: money is cheap when the jets must be bought and very dear just after deregulation, without any tuning.

**What they are used for.** At this stage, one thing only: an airline values a deal at the Baa yield (21.7). No interest is charged or paid. A rate asked for a year before its series begins is *not calculated*, and the game says so; after a series ends its last figure is held, and the game says that too. Each year's Calendar (21.2) publishes the rates of the year before, which is the latest anyone can know when a year begins.

**Bringing them up to date.** The Game Admin presses *Update interest rates* on the Settings page (Utilities, *Historical data: interest rates*). *Check links* tries each address first. The update reads the five series, writes a new table, and keeps the old one as `data/interest_rates.previous.json`; nothing is written unless all five can be read. By hand: download each series from fred.stlouisfed.org as a CSV file (Download, CSV), average each year's figures, and put them under `PercentPerYear` in the file, in percent per year, with the year as the key.

#### 21.6 Business cases: a trade of landing rights

A *business case* is the record of one deal between federates. The deals of this stage are in landing rights: an airline that holds rights at an airport passes them to another airline for a price (a *trade*), or in exchange for the other's rights at another airport with a balance in cash either way (a *swap*), or offers them to every airline at once (a *sale by bids*). Either side may open a trade or a swap: a buyer offers to buy, or a holder offers to sell. A home base cannot be sold, the buyer cannot already hold rights there, and in a Regional game the airport must be one the buyer may hold; in a swap the same holds for the airport given in exchange. Cases need the Post Office on, because every step travels as mail, and `Federation.Trade` not false.

**The course of a case.**

| Status | Meaning |
|---|---|
| Offered | Offer 1 has been sent and waits for an answer |
| Countered | A counter-offer waits for an answer |
| For sale | A sale by bids is open: bids are awaited, or the seller's choice |
| Accepted | Both agree; the case waits for the transfer day |
| Completed | The price is paid and the rights have passed |
| Rejected | The side asked said no, or answered a first offer by opening a sale by bids |
| Lapsed | No answer by the due date; no bid, or none taken, in a sale; or, on the transfer day, the payer could not pay or a holder no longer held its rights |
| Withdrawn | The offeror took its waiting offer back, or the seller ended its sale without selling |

An offer reaches the other side the next day (the next-day rule of 21.2) and must be answered within `Federation.AnswerDays` days (10), or it lapses. The answers are accept, reject, or a counter-offer with another price. A case has at most `Federation.CounterOffers` counter-offers (3); after the last, the answer is accept or reject.

**A swap.** A swap is one case with two things given. Its terms name the airport, its holder, the buyer, the airport the buyer gives in exchange, and the cash: an amount the buyer adds, an amount below zero that the holder adds, or nothing. It is offered, countered (on the cash), accepted, and carried out as a trade is. On the transfer day both rights change holder, each keeping the price it was booked at, and each airline's routes through the airport it gives up end.

**A sale by bids.** A holder may offer its rights to every airline: it publishes *rights for sale* under the mail's topic ForSale, with the date bids are due, `Federation.AnswerDays` days on. It may do so of its own accord, or as its answer to a first offer to buy; that offer then stands as a bid, its own case is closed, and its bidder may change the bid like any other. The notice reaches the other airlines the next day. Every airline that could buy the rights may send one sealed bid and change it until the due date. A bid is seen only by its bidder and, from the day after it was sent, by the seller. From the day after the due date the seller chooses a bid, or none, within `Federation.AnswerDays` more days; the sale is then a trade agreed with that bidder at its bid, and is carried out the same way. The others are told they were not chosen. This is the game's auction of a slot with two changes: the floor is the seller's own reserve, not the bank's share of the price, and the seller keeps flying until the transfer day.

**One deal started per year.** An airline starts at most `Federation.DealsPerYear` deals (one) in a calendar year: an offer to buy or to sell, or a sale by bids opened of its own accord, whatever becomes of it. The rule holds for every airline, a person's too, and the Deals page says how many the airline has started this year. Answering is not starting: an airline answers every offer made to it, bids in others' sales, and may answer a first offer by opening a sale by bids. With 0 there is no limit. Every figure that steers deal-making is a setting of the game, under Federation on the Settings page (docs/CONFIG.md lists them); the order Trade_rights has its own settings in each airline's policy (section 11.34).

**The history.** Every step is kept, numbered, with the same fields: step, date, phase (*Negotiation*, *Consents*, or *Carrying out*), action, by, to, the terms of an offer, the date an answer is due, and the message that carried it. Nothing is overwritten. *Consents* is for deals that need a third party, which no deal of this stage does.

**The transfer.** When both agree, the rights pass on the 1st of the next month, before that day is played:

1. The buyer pays the holder the price (in a swap, whoever adds cash pays it). In the accounts it is a landing slot bought and a landing slot sold, as at an auction.
2. The rights record changes holder. The buyer can use the airport at once: there is no delay, since the rights were already in use.
3. The holder's routes through the airport end. Each aircraft on them is taken off: at once if it is on the ground at another airport; when it lands if it is flying to another airport. An aircraft at that airport, or flying to it, flies on along its route to the next airport that is not it, selling no new tickets, and stops there. Each route is deleted once no aircraft is on it. The holder's policy, if it has one, then finds the aircraft other work.

If the buyer does not have the price in cash that day, or the holder no longer holds the rights, the case lapses and nothing changes hands. Until the transfer day the holder keeps flying.

**The clock.** While a case waits for the answer of an airline that answers by itself, for bids, for a seller's choice, or for a transfer day, the clock plays no further in one step than that day; nor past an airline's next search day (section 11.34) or the 1st of the next month, when the timetables are published and, each quarter, the records of estimates are kept (section 21.7). The federation's work is done on those days alone; on any other day the clock stops, only the mail that is due is delivered. So a deal comes out the same however the days are played.

**The analysis is done beside the clock.** Valuing landing rights and projecting routes takes time, and the clock should not wait for it. So an airline that answers by itself takes `Federation.AnalysisDays` days (5) over its analysis, as a firm would: an offer or a counter-offer sent on day D is answered on day D + 5, a sale opened on day D gets its bids on day D + 5, and a search, a seller's choice, and the quarter's projections for the record of estimates use the figures of five days before. On the day the analysis begins the game hands a copy of itself to a helper program, which runs beside the game at the lowest priority on Windows, Linux, and macOS alike. The helper works out on its copy every valuation and projection the coming day will ask for, while the clock plays the five days. On the day itself the airlines decide from the helper's figures. The clock waits only if the helper has not finished by then. A figure is therefore always the figure of five days before, however fast the machine is, so the game is the same on every machine and in both engines. A figure the helper did not send, because the game took another turn in the five days, is worked out on the day itself. A game saved while the helper still owes figures waits for them and keeps them with its mail, so the saved game plays on as the game that was not interrupted. The copy holds the whole game except the monthly statistics older than three months, which the projections do not read. A person's own answers are not delayed, and *Value it* on the Deals page is worked out at once from the game as it is. `Federation.Helper` false plays without the helper: the airlines answer the day after an offer arrives and value everything on that day, and the clock waits for it; that is another game than with the helper. Cases, like the rest of the mail, are kept by the Post Office and saved in the game's mail file; the C++ engine does not hold them, and the federation's work is done between days, the same way whichever engine plays the days.

#### 21.7 What a deal is worth, and how a computer-run airline bargains

**The comparison.** A deal is worth the airline's money over the coming years with it, less its money without it.

- The *holder* gives up the profit per month of its routes through the airport. It knows its own books, so each route that flew last month counts at what it earned then, and only a route too new for that at its projected profit. What the aircraft freed would earn elsewhere is not taken off: had the airline a use for them as good, it would be flying it already, so a careful holder does not count on one, and the valuation lists it among the things left out. A holder that flies nothing there yet (no route, or none with an aircraft on it) gives up the use it could make of the rights: the projected profit of the best new route it could fly there, again without taking off what the aircraft would earn elsewhere.
- The *buyer* gains the projected profit per month of the best new route it could fly to the airport from one of its six largest cities within reach whose rights it can use, with a type it owns or has ordered, less what that aircraft would earn elsewhere: the average projected profit per aircraft on its other routes, since the aircraft, or the cash that buys it, could have gone to a route like the others. Each side is thus careful in its own direction: a holder does not count on new work for its aircraft, and a buyer's new route must beat its average.

The projections are the route estimates the game already has (sections 9 and 12). An estimate, like last month's books, is a picture of one month.

**Its own books, and its estimate of the other side.** An airline values its own side as above. Its estimate of the other side's valuation is made without the other's books, from what the other publishes: its routes, fares, and fleet, run through the route estimates. So a buyer's estimate of a holder takes every route of the holder at its projected profit. Where projections run low (by 1950 they do for long routes with several stops), a buyer sees room where the holder, by its books, sees none; the holder then rejects the offer, and the buyer has used its one deal of the year.

**The future is forecast, never read.** The game's data holds the people, incomes, and prices of years to come, because it needs them when those years come. A valuation does not look at them. It extends the month's figure over the horizon by the average yearly growth of the routes' markets, and of the price level, over the last five years (fewer in a game's first five years; none in its first year, and it says so).

**The value.**

```latex
V = \sum_{m=1}^{H} \frac{M \, (1+g)^{m/12}}{(1 + r/12)^{m}}
```

where *M* is the gain or loss per month, *g* the forecast growth per year, *r* the Baa corporate yield of the last full year, and *H* the horizon in months (`Federation.HorizonYears`, 10 years; rights are held for ever, but nothing is counted after). Both the stream and the rate are in the dollars of each day: prices are forecast to rise, and a market rate already holds the inflation lenders expect, so nothing is added or taken off for inflation.

**The record of estimates.** Estimates err, and an airline learns its own error as a careful firm does. On the 1st of each quarter (January, April, July, and October) the projected profit of up to six of each airline's routes, spread evenly over its routes, is noted; a month later it is set against what those routes earned in that month (the routes flown all month with the same number of aircraft). The projected part of a valuation is scaled by what was earned over what was estimated, over the last four months on record (a year's), never below 0 or above 2; what a holder takes from its books is not scaled. An airline with fewer than three months on record uses every airline's record together; with none on record the estimate is used as it is, and the valuation says so. The scaling itself is the airline's own experience; how often estimates are noted, how many routes, how many months count, and the limit of 2 are settings (`Federation.RecordEvery`, `RecordRoutes`, `RecordMonths`, `RecordLeast`, `RecordKept`, and `RecordLimit`). The same quarterly note gives what an aircraft earns *elsewhere*. The record is kept while any airline's order Trade_rights is on or a case is open.

**Rights or aircraft.** Cash paid for rights is cash not spent on aircraft, and in an airline's early years an aircraft pays for itself within months. So while a buyer can still add aircraft (its fleet is below its limit, and the type of its new route is on sale), it counts the rights as worth no more than the aircraft that would earn the same per month on its other routes cost: the gain per month, divided by what an aircraft earns elsewhere, times the price of the aircraft. An airline at its fleet limit has no such use for its cash, and its valuation stands. `Federation.AircraftYardstick` false switches this off.

**A significant advantage.** An airline does not deal for a small gain: estimates err, a sale ends routes, and a deal takes attention. What it gets must be worth to it at least `Federation.Advantage` (0.25: a quarter) more than what it gives up. So a holder asks at least a quarter more than the rights are worth to it, and a buyer pays at most the figure that leaves the rights worth a quarter more to it than they cost: its valuation divided by 1.25. With 0 any advantage will do.

**The reserve.** The value, scaled, held to the cost of aircraft where that applies, with the advantage, and in whole dollars, is the airline's *reserve*: the most a buyer would pay, the least a holder would accept. Before the advantage is added, a holder counts its rights as worth no less than what the bank would bid for the slot at auction, since it can always have that. A buyer's reserve is never above the airport's own price while a slot is still free there, nor above the cash it has available: there are no loans yet. In a swap the reserve is on the cash: what the airport received is worth to the airline less what the airport given up is worth, each valued by itself, and never more cash than the airline has. The reserve is private and is never sent. Every offer, answer, and bid of an airline that answers by itself follows from its reserve, and so does the advice of a policy on *suggest*, so such an airline starts and accepts a deal only for a significant advantage by its own estimate. A person who answers for themselves is free to accept any terms.

**What the advantage cannot promise.** The advantage is in the airline's estimate, made on the day. What the following years bring depends on what the airline and its competitors then do, and an estimate can be wrong; the advantage asked, and a holder's care in not counting on other work for its aircraft, are the margin against that.

**Not calculated.** Each valuation lists what it left out, in words: travellers who would change planes, the value of using bought rights at once, the airline's record of its own past estimates while too few months are on record, and anything it could not work out, such as the gain of an airline with no aircraft.

**How an airline that answers by itself bargains.** A computer-run airline answers by this rule, and so does a person's airline whose order Trade_rights acts. Three words:

| Word | Meaning |
|---|---|
| Reserve | Its own limit |
| Room | From the holder's reserve up to the buyer's, as this airline sees it: its own reserve and its estimate of the other side's, which it works out from the other's published routes, fares, and fleet. No room, no deal |
| Gap | The distance between the two latest offers, one from each side |

A buyer's first figure is its estimate of the holder's reserve plus `Federation.BuyerOpens` (a quarter) of the room. A holder's first figure is its own reserve plus `Federation.HolderOpens` (three quarters) of the room. After that each concedes `Federation.Concede` (half) of the gap, never past its own reserve. It accepts as soon as the figure offered is at least as good for it as the one it was about to send. When the last counter-offer allowed has been made, it accepts if the figure is within its reserve and rejects otherwise. Each answer and its reason are written in the airline's private notes.

A holder may answer a first offer within its reserve by a sale by bids instead (section 11.34). In a sale a bidder that answers by itself bids its estimate of the seller's reserve plus `Federation.Concede` (half) of the room it sees: about where two such airlines bargaining would end. A seller that answers by itself takes the best bid if it is within its reserve.

An airline opens cases of its own when its policy's order Trade_rights is on (section 11.34).

#### 21.8 The Deals page

*Deals* is in the Utilities menu in the Analytical Tool (key Y). It shows the airline's cases, open ones first, each with its terms, its status, the case shown by the offeror (its estimate of what the deal is worth to the other side, with assumptions and what was left out), and the history as a table under the three phases, with the change in price from one offer to the next.

- The page first says how the airline's order Trade_rights is set and when it next searches, and shows **Your record of your own estimates**: the scaling its valuations use and the months behind it.
- **Offer to buy landing rights** and **Offer your landing rights for sale** list what the airline could trade. *Value it* shows the airline's own valuation of the rights picked (nothing is sent); a price and *Send offer* open the case. Under an offer to buy, *Or a swap* names one of the airline's own airports to give in exchange and the cash to add (a number below zero asks for cash; an empty box means none). Under an offer to sell, *Or open a sale by bids* offers the rights to every airline.
- A case waiting for the airline's answer has *Accept*, a box for a counter-offer, and *Reject*; a first offer to buy also has *Open a sale by bids*. The airline's own waiting offer has *Withdraw my offer*.
- A sale by bids is listed for every airline that could bid, from the day its notice arrives, with a box for a sealed bid. The seller sees the bids that have reached it; after the due date it has *Sell to* for each bid, and at any time *End the sale without selling*.
- **Your private notes** show the airline's valuation, its reserve, its estimate of the other side's reserve, the room as it sees it, and how the airline chose each answer when it answered by itself, or what Trade_rights suggested.

A player sees only their own airline's notes, and the other side's steps from the day they arrive. The Game Admin sees every case with both sides' notes, which is the record for studying how a deal came out, and makes no offers.

#### 21.9 The Investment Banker's report on an airport

A player often wants landing rights at an airport where no slot is free. **Ask the Investment Banker about an airport**, on the Deals page, sells a report on the deals the airline could make there. The airline picks the airport and the number of years to count (1 to 30; the game's `Federation.HorizonYears` is offered). The report sends nothing to anyone and starts no deal, so it does not count against the one deal per year.

**(a) What the airline is likely to gain.** The gain per month of the best new route the airline could fly to the airport, as a buyer's valuation takes it (section 21.7), scaled by the airline's record of estimates, and extended over the years asked for by the growth of the past, never the years to come. Two sums are given: the years' gains *added up*, each in the dollars of its year, and their *worth today*, brought back at the valuing rate. The worth today is the figure to set against a price.

```latex
\text{Added up} = \sum_{m=1}^{12X} M \, (1+g)^{m/12} \qquad \text{Worth today} = \sum_{m=1}^{12X} \frac{M \, (1+g)^{m/12}}{(1 + r/12)^{m}}
```

**(b) What each holder is likely to ask.** Every airline with rights at the airport is listed, with the routes and aircraft it flies there. For each that could sell, the banker estimates the least it would accept. A banker sees more of an airline than its competitors do, so it works the figure out as the holder itself would: from the holder's books, with the advantage the holder asks (section 21.7). The banker's figure is off by `Federation.BankerError` (0.1: about 10%, one standard deviation), and the report gives the range of one standard deviation either way. Beside it stands what a deal at that price would leave the airline (its gain's worth today less the price), and the banker's word on it: a significant advantage, a gain smaller than that, or a loss. An airline whose home base the airport is cannot sell, and the report says so. The holder's own reserve stays private; the report shows an estimate, and no two airlines' reports on the same holder err alike.

**The price.** `Federation.BankerReportCost`, $25,000 in 1946 dollars, grown with prices: five times a detailed market study. It is an expense for income tax, booked with the market studies. The same report bought again in the same month says the same thing. The last `Federation.BankerKept` (5) reports stay on the page and are saved with the game.

**Not a report for an airport with a free slot.** There the airport itself sells the rights, and the banker says so and charges nothing.

The estimates of (b) answer "what would I have to pay"; they do not promise a deal. A holder run by a person may ask anything, and a computer-run holder answers by its valuation on the day of the offer, which may have moved.

### Index

Each entry gives the section that explains it (in the PDF, the number is a link).

| Term | Section |
| --- | --- |
| A computer's first airport: only for late starters | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Accounting, how faithful | [6.4](#64-how-faithful-the-accounting-is) How faithful the accounting is |
| Act, Suggest, Off (modes) | [11.1](#111-modes-and-policy-lines) Modes and policy lines |
| Acting as a computer airline (interventions) | [10.2](#102-game-admin-and-acting-as-another-airline) Game Admin and acting as another airline |
| Acting as another person's airline | [10.19](#1019-two-or-more-people-on-one-screen) Two or more people on one screen |
| Actions on aircraft (assign, refit, sell) | [2.7](#27-actions-on-aircraft) Actions on aircraft |
| Aircraft at start (new game) | [10.9](#109-starting-positions) Starting positions |
| Aircraft filter (Map page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Aircraft to add (Route outlook) | [10.1](#101-route-outlook) Route outlook |
| Aircraft types added to a game in progress | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| Aircraft types, new | [1.1](#11-new-aircraft-types-and-aircraft-without-a-route) New aircraft types and aircraft without a route |
| Aircraft types offered (new game) | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| Airline pay in history (LaborCosts) | [20](#20-costs-that-follow-history-fuel-and-airline-pay) Costs that follow history: fuel and airline pay |
| Airport names in policy lists | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Airport seam and bank seam (classic stand-ins) | [21.1](#211-the-two-seams) The two seams |
| Airports for sale after the month's purchase | [1.3](#13-landing-rights-the-monthly-draft) Landing rights: the monthly draft |
| Airports in use (Airlines page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Airports page sort by market | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Airports page: sorting and Miles from | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Airports with no slot left (not for sale) | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Alert (Buy these first) | [11.2](#112-buy-these-first-buyfirst) Buy these first (BuyFirst) |
| Analysis record (on/off switch) | [7.13](#713-the-analysis-record-and-the-compare-page) The analysis record and the Compare page |
| Analytical Tool (way to play) | [15](#15-three-ways-to-play) Three ways to play |
| Annual tax return | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Anywhere (Expand by range, reach=any) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Arrival date and rival aircraft in Try a route | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Ask Claude about this game | [10.4](#104-ask-claude-about-this-game) Ask Claude about this game |
| Ask me first (built-in policy) | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| AskWhenDone (Buy these first) | [11.2](#112-buy-these-first-buyfirst) Buy these first (BuyFirst) |
| Assign all idle aircraft (never to a losing route) | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Auctions (Auctions) | [11.27](#1127-auctions-auctions) Auctions (Auctions) |
| Auto saves (every month, Auto_) | [10.3](#103-saving-loading-and-going-on-later) Saving, loading and going on later |
| Autopilot (built-in policy) | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| B737-300, -400, -500, -700, -800, MAX 8 | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| Bankruptcy | [1.2](#12-cash-below-zero) Cash below zero |
| Beep on errors | [10.6](#106-errors-the-red-box-and-the-beep) Errors: the red box and the beep |
| Best new routes between your airports | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Best new routes for one type (Type box) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Best share and a route no type can fly | [10.1](#101-route-outlook) Route outlook |
| Best share of the fleet in groups | [10.1](#101-route-outlook) Route outlook |
| Block time | [2.4](#24-block-time) Block time |
| Book value of an aircraft | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Books, the federation's (each month's change in every account) | [21.3](#213-the-books) The books |
| Border factors (demand between regions) | [18.3](#183-what-the-game-does-with-the-data) What the game does with the data |
| Bounced tax payment (2% penalty) | [6.3](#63-the-tax-building-up-and-a-payment-that-bounces) The tax building up, and a payment that bounces |
| Boxes of the Policy page (Orders table) | [11.28](#1128-the-policy-page-part-by-part) The Policy page, part by part |
| Bridge (Expand by range, bridge=on) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Built-in policies | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Built-in policies in Find | [7.16](#716-find-and-the-site-map) Find and the Site map |
| Business case (the record of a deal; its history of steps) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| Buttons stay on their page | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Buy also (BuyAlso) | [11.22](#1122-buy-also-buyalso) Buy also (BuyAlso) |
| Buy these first (BuyFirst) | [11.2](#112-buy-these-first-buyfirst) Buy these first (BuyFirst) |
| Buy-all entry ((...)) | [11.2](#112-buy-these-first-buyfirst) Buy these first (BuyFirst) |
| By hand (decision log) | [10.2](#102-game-admin-and-acting-as-another-airline) Game Admin and acting as another airline |
| C++ engine (the days played by a library; Settings, Engine) | [19.1](#191-the-c-engine) The C++ engine |
| Cabin layout studies twice a year (switch, cost, warning) | [10.11](#1011-market-studies) Market studies |
| Cabin layouts on the pair named (market study) | [10.11](#1011-market-studies) Market studies |
| Cabotage, strict | [13](#13-the-regional-game) The Regional game |
| Cargo | [3.1](#31-cargo) Cargo |
| Cash at start, at least the cheapest type | [10.9](#109-starting-positions) Starting positions |
| Cash at start of month (before its ownership charge) | [10.17](#1017-cash-net-worth-and-the-monthly-statement) Cash, net worth and the monthly statement |
| Cash available (banner) | [1.2](#12-cash-below-zero) Cash below zero |
| Cash below zero | [1.2](#12-cash-below-zero) Cash below zero |
| Cash below zero for part of a day | [1.2](#12-cash-below-zero) Cash below zero |
| Changing an aircraft's route | [2.2](#22-changing-an-aircrafts-route) Changing an aircraft's route |
| Charts of routes by length (Compare page) | [7.13](#713-the-analysis-record-and-the-compare-page) The analysis record and the Compare page |
| Choose (Choose) | [11.8](#118-choose-choose) Choose (Choose) |
| Choose near the end of a game | [10.13](#1013-the-end-of-the-game) The end of the game |
| Cities an airline must serve | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| City names on the route card | [10.18](#1018-routes-names-waiting-routes-and-repeats) Routes: names, waiting routes and repeats |
| City people and income from history | [18.2](#182-the-data-part-by-part) The data, part by part |
| Classic (way to play) | [15](#15-three-ways-to-play) Three ways to play |
| Classic's start date | [10.9](#109-starting-positions) Starting positions |
| Clock running in the background | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Clock stops | [11.19](#1119-the-clock) The clock |
| Column widths (drag a heading's edge) | [7.14](#714-long-tables-sorting-scrolling-marking-and-go-to) Long tables: sorting, scrolling, marking and Go to |
| Comment out / Uncomment (Policy page) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Comments kept in the policy text | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Compare page | [7.13](#713-the-analysis-record-and-the-compare-page) The analysis record and the Compare page |
| Computer airlines | [11.20](#1120-computer-airlines) Computer airlines |
| Computers start on Autopilot | [11.20](#1120-computer-airlines) Computer airlines |
| Computers vary a little (ComputerVariety) | [11.20](#1120-computer-airlines) Computer airlines |
| Conditions (if blocks) | [11.18](#1118-if-then-else) If, then, else |
| Connecting passengers in route estimates | [10.1](#101-route-outlook) Route outlook |
| Connecting tickets (change planes) | [5.3](#53-connecting-change-planes) Connecting (change planes) |
| Connecting tickets table (Routes page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Constellation, Stratocruiser, DC-7, 727, 737-100/-200 | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| Coverage (built-in policy) | [11.32](#1132-the-coverage-policy-and-people-served) The Coverage policy and people served |
| Coverage (Expand by range, rank=coverage) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Coverage waiting message | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Crew limit, 10 block hours per day | [2.3](#23-when-an-aircraft-leaves) When an aircraft leaves |
| Curfew | [2.3](#23-when-an-aircraft-leaves) When an aircraft leaves |
| Dashboard (panels that follow the clock) | [7.11](#711-dashboard) Dashboard |
| Dashes typed between airports | [11.1](#111-modes-and-policy-lines) Modes and policy lines |
| Day by day in one process (new games) | [19.1](#191-the-c-engine) The C++ engine |
| Deals page (offers, counter-offers, valuations) | [21.8](#218-the-deals-page) The Deals page |
| Decision log | [11.16](#1116-the-decision-log) The decision log |
| Decisions in Flow mode: as the period suggests | [17](#17-flow-mode) Flow mode |
| Decisions in Flow mode: one process by the week too | [17](#17-flow-mode) Flow mode |
| Delivery wait (Choose) | [11.8](#118-choose-choose) Choose (Choose) |
| Demand by trip (who was turned away) | [9](#9-demand-by-trip-who-was-turned-away) Demand by trip: who was turned away |
| Departure fee, handling, flying cost | [6](#6-money-on-each-flight) Money on each flight |
| Departures per week (timetable cap) | [2.8](#28-departures-per-week-the-timetable-cap) Departures per week (the timetable cap) |
| Depreciation | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Double parentheses (Gateways chains) | [11.3](#113-gateways) Gateways |
| Draft, landing rights | [1.3](#13-landing-rights-the-monthly-draft) Landing rights: the monthly draft |
| Empty routes, deleting | [11.25](#1125-trim-losers-trimlosers) Trim losers (TrimLosers) |
| Empty seats in route estimates (EmptySeatsMemory) | [19.1](#191-the-c-engine) The C++ engine |
| End its turn (the host, for an airline that is away) | [10.20](#1020-network-play) Network play |
| End of this game (change the last year) | [10.13](#1013-the-end-of-the-game) The end of the game |
| Engine check (tools/engine_check.py) | [19.1](#191-the-c-engine) The C++ engine |
| Enhanced Game (way to play) | [15](#15-three-ways-to-play) Three ways to play |
| Era aircraft and cash (later starts) | [10.9](#109-starting-positions) Starting positions |
| Errors (red box) | [10.6](#106-errors-the-red-box-and-the-beep) Errors: the red box and the beep |
| Estimates try several fares | [10.1](#101-route-outlook) Route outlook |
| Even spacing | [2.6](#26-even-spacing) Even spacing |
| Every order listed (a valid policy) | [11.26](#1126-a-policy-that-accounts-for-every-order) A policy that accounts for every order |
| Every route loses (Expand by range message) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Expand by range (ExpandByRange) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Expand by range: rank=hub (connectivity matrix) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Explanation boxes (Try a route, Route outlook) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Explanation buttons (Policy page) | [11.28](#1128-the-policy-page-part-by-part) The Policy page, part by part |
| Express routes | [4.5](#45-express-routes) Express routes |
| Far (Expand by range, far=) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Fast library for Flow mode (optional, C++) | [19.3](#193-the-fast-library-for-flow-mode) The fast library for Flow mode |
| Federation (federates, seams, the Post Office) | [21](#21-the-federation-two-seams-and-the-post-office) The federation: two seams and the Post Office |
| Feeder credit (seats otherwise unsold) | [11.25](#1125-trim-losers-trimlosers) Trim losers (TrimLosers) |
| Feeder routes, value of | [10.1](#101-route-outlook) Route outlook |
| Ferry (repositioning flights) | [11.15](#1115-repositioning-flights) Repositioning flights |
| Find an airport (Policy page) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Find box (key /) | [7.16](#716-find-and-the-site-map) Find and the Site map |
| Finite (once) route | [2.1](#21-routes) Routes |
| First come, first served (until 1978) | [4.4](#44-who-gets-the-seats-within-a-round) Who gets the seats within a round |
| Fix offered (# added) | [11.26](#1126-a-policy-that-accounts-for-every-order) A policy that accounts for every order |
| Fleet check (an airline over the fleet limit) | [1.7](#17-the-fleet-check) The fleet check |
| Fleet limit (100 aircraft, orders count) | [11.6](#116-spend-spend) Spend (Spend) |
| Fleet limit per territory (Analytical Tool) | [13](#13-the-regional-game) The Regional game |
| FleetCheck zip (diagnosis to send to Claude) | [1.7](#17-the-fleet-check) The fleet check |
| fleet_size (starting position) | [10.9](#109-starting-positions) Starting positions |
| Flight traces | [8.1](#81-flight-traces-for-analysis) Flight traces (for analysis) |
| Flow mode by the month: fares paid as flown | [17](#17-flow-mode) Flow mode |
| Flow mode (passengers settled by the flow model) | [17](#17-flow-mode) Flow mode |
| Flow model against last month (report) | [16](#16-the-flow-model-estimates) The flow model (estimates) |
| Flow model (estimates of the whole month) | [16](#16-the-flow-model-estimates) The flow model (estimates) |
| Flows on the Map: filters (busiest arrows, one airport) | [7.10](#710-map) Map |
| Flows on the Map (two-way arrows by travellers) | [7.10](#710-map) Map |
| Fuel burn per hour (FuelGPH) | [20](#20-costs-that-follow-history-fuel-and-airline-pay) Costs that follow history: fuel and airline pay |
| Fuel prices in history (FuelPrices) | [20](#20-costs-that-follow-history-fuel-and-airline-pay) Costs that follow history: fuel and airline pay |
| Game Admin | [10.2](#102-game-admin-and-acting-as-another-airline) Game Admin and acting as another airline |
| Game Admin in Classic; Actions taken (Log page) | [10.2](#102-game-admin-and-acting-as-another-airline) Game Admin and acting as another airline |
| Game type (Classic or Regional) | [13](#13-the-regional-game) The Regional game |
| Gateways | [11.3](#113-gateways) Gateways |
| Give way, seat for seat (Other Airlines) | [14](#14-other-airlines) Other Airlines |
| Giving way (Other Airlines, GiveWay) | [14](#14-other-airlines) Other Airlines |
| Global or Regional (Players table) | [10.5](#105-players-table) Players table |
| Go to (long tables) | [7.14](#714-long-tables-sorting-scrolling-marking-and-go-to) Long tables: sorting, scrolling, marking and Go to |
| Groups of airports, named | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Groups of travellers | [4.6](#46-groups-not-individuals) Groups, not individuals |
| Held buttons (while the clock runs) | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Helper program for the deals (analysis beside the clock, five days) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| Hidden by the way to play (notes, refusals) | [15](#15-three-ways-to-play) Three ways to play |
| HoldTax (tax hold-back) | [11.5](#115-reserve-reserve) Reserve (Reserve) |
| Home base list: market beside each airport | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Home base list: the next game's markets | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| How to fix a refusal | [11.24](#1124-the-policy-boxes-line-numbers-refusals-and-links) The policy boxes: line numbers, refusals and links |
| Idle aircraft advised only where it can get to | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Idle aircraft with no route (stop box) | [11.19](#1119-the-clock) The clock |
| Idle cash in the cash box | [10.17](#1017-cash-net-worth-and-the-monthly-statement) Cash, net worth and the monthly statement |
| Idle cash: line on every page with the route study | [10.15](#1015-route-advice) Route advice |
| If, then, else | [11.18](#1118-if-then-else) If, then, else |
| Improve routes every 3 months once the fleet is full | [11.12](#1112-improve-routes-improveroutes) Improve routes (ImproveRoutes) |
| Improve routes (ImproveRoutes) | [11.12](#1112-improve-routes-improveroutes) Improve routes (ImproveRoutes) |
| Inactive airlines: warning before Start | [10.5](#105-players-table) Players table |
| Income tax | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Interest rates from history (Treasury bill, prime, Aaa, Baa, municipal) | [21.5](#215-interest-rates-from-history) Interest rates from history |
| Interline tickets | [13](#13-the-regional-game) The Regional game |
| Intervention (decision log) | [10.2](#102-game-admin-and-acting-as-another-airline) Game Admin and acting as another airline |
| Investment Banker's report on an airport (likely gain, and what each holder would ask) | [21.9](#219-the-investment-bankers-report-on-an-airport) The Investment Banker's report on an airport |
| Kept answers of route estimates (C++ engine) | [19.1](#191-the-c-engine) The C++ engine |
| Keys for pages and buttons | [7.15](#715-keys) Keys |
| Landing rights | [1.3](#13-landing-rights-the-monthly-draft) Landing rights: the monthly draft |
| Landing rights, bought from another airline (a trade) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| Landing rights usable only after the game ends | [10.13](#1013-the-end-of-the-game) The end of the game |
| Last months: route study types and the idle-cash note | [10.13](#1013-the-end-of-the-game) The end of the game |
| Last year of sale (aircraft types) | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| Lines (routes of 3 or more stops built by the policy) | [11.10](#1110-route-every-idle-aircraft-routeidle) Route every idle aircraft (RouteIdle) |
| Load factor, where to see it | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Load policy | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Loading with today's settings | [10.3](#103-saving-loading-and-going-on-later) Saving, loading and going on later |
| Local tickets | [5.1](#51-local) Local |
| Long lists show their scroll bar | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Loss carryback and carryforward | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Losses carried forward | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Mail page (the Post Office: boxes, messages, the books) | [21.4](#214-the-mail-page) The Mail page |
| Map circles on 1946's scale; Map.CircleSize | [7.10](#710-map) Map |
| Map size on the screen (Smaller, Larger, Fit window) | [7.10](#710-map) Map |
| Market of each airport for sale | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Market: people times income to the power 1.5 | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Market rule (Other Airlines after 1978) | [14](#14-other-airlines) Other Airlines |
| Market study | [10.11](#1011-market-studies) Market studies |
| Marking rows (long tables) | [7.14](#714-long-tables-sorting-scrolling-marking-and-go-to) Long tables: sorting, scrolling, marking and Go to |
| Max age = life (Replace) | [11.9](#119-replace-with-a-newer-type-replace) Replace with a newer type (Replace) |
| Memory (weekly split) | [1.5](#15-the-weekly-split-by-airline) The weekly split by airline |
| Milk runs (Serve, extend=on) | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| Min profit, any (Choose) | [11.8](#118-choose-choose) Choose (Choose) |
| Mix (Mix) | [11.7](#117-mix-mix) Mix (Mix) |
| Month factors (log, tools/month_factors.py) | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Month in Flow mode (a little faster, coarser) | [17](#17-flow-mode) Flow mode |
| Months (how often fares are optimized): 1 or 3 | [10.5](#105-players-table) Players table |
| Net worth | [11.21](#1121-net-worth) Net worth |
| Net worth, part by part (All airlines) | [10.17](#1017-cash-net-worth-and-the-monthly-statement) Cash, net worth and the monthly statement |
| Network effect (flow model) | [16](#16-the-flow-model-estimates) The flow model (estimates) |
| Network play (join codes, seats, run.py --network) | [10.20](#1020-network-play) Network play |
| New aircraft type message: price, delivery, factory output | [1.1](#11-new-aircraft-types-and-aircraft-without-a-route) New aircraft types and aircraft without a route |
| No longer built (aircraft types) | [10.8](#108-a-new-game-the-aircraft-types-offered) A new game: the aircraft types offered |
| No orders that arrive after the game ends | [10.13](#1013-the-end-of-the-game) The end of the game |
| Not started, started | [10.12](#1012-not-started-and-started-the-start-save) Not started and started; the start save |
| Notes said once (see note N) | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Old policies converted (Cash floor, Fleet mix, Buy mix, Order aircraft) | [11.26](#1126-a-policy-that-accounts-for-every-order) A policy that accounts for every order |
| On order list: route on delivery set when chosen | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| One deal started per year (Federation.DealsPerYear) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| One slot left, and your turn in the draft | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Other Airlines (every airline not in the game) | [14](#14-other-airlines) Other Airlines |
| Other Airlines year by year (estimates) | [14](#14-other-airlines) Other Airlines |
| Own mathematics (same result on every computer) | [19.2](#192-the-games-own-mathematics) The game's own mathematics |
| Ownership charge for next month on the statement | [10.17](#1017-cash-net-worth-and-the-monthly-statement) Cash, net worth and the monthly statement |
| Ownership cost | [6](#6-money-on-each-flight) Money on each flight |
| Page keys B and N | [7.14](#714-long-tables-sorting-scrolling-marking-and-go-to) Long tables: sorting, scrolling, marking and Go to |
| Pages keep their place after a button | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Pages reopen where you left them | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Pause (Serve), settle_months, types | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| Payback months (Choose) | [11.8](#118-choose-choose) Choose (Choose) |
| People served | [11.32](#1132-the-coverage-policy-and-people-served) The Coverage policy and people served |
| Period (Flow mode: week or month) | [17](#17-flow-mode) Flow mode |
| Periodic (repeating) route | [2.1](#21-routes) Routes |
| Play days, weeks, months or years | [10.22](#1022-playing-days-weeks-months-or-years) Playing days, weeks, months or years |
| Play this seed again | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Players table | [10.5](#105-players-table) Players table |
| Policies daily, weekly or monthly (Flow mode) | [17](#17-flow-mode) Flow mode |
| Policy changes while the clock runs | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Policy page, part by part | [11.28](#1128-the-policy-page-part-by-part) The Policy page, part by part |
| Policy, playing by | [11](#11-playing-by-policy) Playing by policy |
| Policy reference, A to Z | [12](#12-policy-reference-a-to-z) Policy reference, A to Z |
| Policy text | [11.1](#111-modes-and-policy-lines) Modes and policy lines |
| Post Office (boxes, topics, the next-day rule, the log) | [21.2](#212-the-post-office) The Post Office |
| PreferUsable (Expand by range) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Presets (now built-in policies) | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Preview of the next game's world (See it on the Map) | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Processor cores (weekly split) | [1.5](#15-the-weekly-split-by-airline) The weekly split by airline |
| Profit guard (ProfitGuard) | [11.31](#1131-profit-guard-profitguard) Profit guard (ProfitGuard) |
| Range warning (landing-rights lists) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Rank (Expand by range) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Reach of a new aircraft from the home base | [11.8](#118-choose-choose) Choose (Choose) |
| Reading pages while the clock runs | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Realistic cost of Other Airlines (CostRule) | [14](#14-other-airlines) Other Airlines |
| Real-world data and its sources | [18](#18-real-world-data-what-the-game-takes-from-history-and-how-to-bring-it-up-to-date) Real-world data: what the game takes from history, and how to bring it up to date |
| Rebalance aircraft (Rebalance) | [11.11](#1111-rebalance-aircraft-rebalance) Rebalance aircraft (Rebalance) |
| Record of estimates (what an airline's routes earned against its estimates) | [21.7](#217-what-a-deal-is-worth-and-how-a-computer-run-airline-bargains) What a deal is worth, and how a computer-run airline bargains |
| Refunds | [2.2](#22-changing-an-aircrafts-route) Changing an aircraft's route |
| Regional and territory (policy conditions) | [11.18](#1118-if-then-else) If, then, else |
| Regional game | [13](#13-the-regional-game) The Regional game |
| Regions (Expand by range) | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Replace and route in one order | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Replace with a newer type (Replace) | [11.9](#119-replace-with-a-newer-type-replace) Replace with a newer type (Replace) |
| Reports | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Repositioning flights | [11.15](#1115-repositioning-flights) Repositioning flights |
| Re-price when aircraft change (Months, Players table) | [11.13](#1113-re-pricing-not-an-order) Re-pricing (not an order) |
| Re-pricing when a rival begins flying a pair | [11.13](#1113-re-pricing-not-an-order) Re-pricing (not an order) |
| Rescue (cash below zero) | [11.30](#1130-rescue-when-cash-is-below-zero-rescue) Rescue when cash is below zero (Rescue) |
| Reserve (Reserve) | [11.5](#115-reserve-reserve) Reserve (Reserve) |
| Reserve, room, and gap (how a deal is valued and bargained) | [21.7](#217-what-a-deal-is-worth-and-how-a-computer-run-airline-bargains) What a deal is worth, and how a computer-run airline bargains |
| Reset to defaults (Settings page) | [10.10](#1010-settings-and-the-utilities-menu) Settings and the Utilities menu |
| Reshuffle | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Retiring at the end of its life (Replace, max_age) | [11.9](#119-replace-with-a-newer-type-replace) Replace with a newer type (Replace) |
| Rights not bought: the alert clears at the next draft | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Rival on an order's route on delivery | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Role: short haul, long haul | [11.7](#117-mix-mix) Mix (Mix) |
| Rounds within a day | [4.3](#43-rounds-within-a-day) Rounds within a day |
| Route advice (Game page switch) | [10.15](#1015-route-advice) Route advice |
| Route every idle aircraft (RouteIdle) | [11.10](#1110-route-every-idle-aircraft-routeidle) Route every idle aircraft (RouteIdle) |
| Route idle (built-in policy) | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Route idle: only reachable pairs; order form keeps route | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Route names by stops; no duplicate new routes | [10.18](#1018-routes-names-waiting-routes-and-repeats) Routes: names, waiting routes and repeats |
| Route on delivery (order an aircraft for a route) | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Route outlook | [10.1](#101-route-outlook) Route outlook |
| Route outlook: counts on a route that flies | [10.1](#101-route-outlook) Route outlook |
| Route outlook: green row for one more aircraft (▲), yellow ▼ | [10.1](#101-route-outlook) Route outlook |
| Route outlook: types no longer on sale | [10.1](#101-route-outlook) Route outlook |
| Route study (Best new routes, bought) | [10.15](#1015-route-advice) Route advice |
| Route study: every type, a warning for a type you cannot order | [10.15](#1015-route-advice) Route advice |
| Route study: routes possible later (rights still waiting) | [10.15](#1015-route-advice) Route advice |
| Routes | [2.1](#21-routes) Routes |
| Routes considered (Reports) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Routes made by hand (left alone by the policy) | [11.25](#1125-trim-losers-trimlosers) Trim losers (TrimLosers) |
| Rule of thumb (the computers' guess of a market) | [10.15](#1015-route-advice) Route advice |
| run.py --play | [15](#15-three-ways-to-play) Three ways to play |
| Sale by bids (landing rights offered to every airline; sealed bids) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| Same game to the cent (CPython, PyPy, every run) | [19.2](#192-the-games-own-mathematics) The game's own mathematics |
| Same-day rebooking in Flow mode | [17](#17-flow-mode) Flow mode |
| Save as a starting position | [10.9](#109-starting-positions) Starting positions |
| Save policy (to a file) | [11.17](#1117-built-in-policies-and-policy-text) Built-in policies and policy text |
| Saving a market study as a file (.csv, .html) | [10.11](#1011-market-studies) Market studies |
| Scroll boxes (long tables) | [7.14](#714-long-tables-sorting-scrolling-marking-and-go-to) Long tables: sorting, scrolling, marking and Go to |
| Seams (airport seam, bank seam) | [21.1](#211-the-two-seams) The two seams |
| Seat blocks (interline tickets with the weekly split) | [13](#13-the-regional-game) The Regional game |
| Seat values (from 1978) | [4.4](#44-who-gets-the-seats-within-a-round) Who gets the seats within a round |
| Seats and cargo units | [3](#3-seats-and-cargo-space) Seats and cargo space |
| Second choice in the landing-rights draft | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Second choices (flow model) | [16](#16-the-flow-model-estimates) The flow model (estimates) |
| Seed (new game) | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Seeds before day one (Start again keeps the world) | [10.12](#1012-not-started-and-started-the-start-save) Not started and started; the start save |
| Selling an aircraft in the air: when the sale is made | [10.17](#1017-cash-net-worth-and-the-monthly-statement) Cash, net worth and the monthly statement |
| Serve every airport (cities=all) | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| Serve stops losing routes while the airline loses (stop_while_losing) | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| Serve these cities (Serve) | [11.29](#1129-serve-these-cities-serve) Serve these cities (Serve) |
| Service score | [13](#13-the-regional-game) The Regional game |
| Set up again (a game not started) | [10.12](#1012-not-started-and-started-the-start-save) Not started and started; the start save |
| Settings page | [10.10](#1010-settings-and-the-utilities-menu) Settings and the Utilities menu |
| Several human players: own searches, same-day factory ties | [10.19](#1019-two-or-more-people-on-one-screen) Two or more people on one screen |
| Several territories (Regional game) | [13](#13-the-regional-game) The Regional game |
| Shared ports (Regional game) | [13](#13-the-regional-game) The Regional game |
| Short routes on the map | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Shortlist (pairs tried with Route advice off) | [10.15](#1015-route-advice) Route advice |
| Show size (Map page) | [7.10](#710-map) Map |
| Shuffled world | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Shuffled world said beside Start new game | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| Significant advantage (Federation.Advantage: deals only when worth a quarter more) | [21.7](#217-what-a-deal-is-worth-and-how-a-computer-run-airline-bargains) What a deal is worth, and how a computer-run airline bargains |
| Simple (built-in policy) | [11.20](#1120-computer-airlines) Computer airlines |
| Site map | [7.16](#716-find-and-the-site-map) Find and the Site map |
| Space aircraft evenly (Spacing) | [11.14](#1114-space-aircraft-evenly-spacing) Space aircraft evenly (Spacing) |
| Spaces around = (policy text) | [11.1](#111-modes-and-policy-lines) Modes and policy lines |
| Spend: no other kind when the kind due is out of reach | [11.7](#117-mix-mix) Mix (Mix) |
| Spend saves only for what it can reach | [11.7](#117-mix-mix) Mix (Mix) |
| Spend (Spend) | [11.6](#116-spend-spend) Spend (Spend) |
| Start a new game keeps unused choices when a switch is ticked | [10.21](#1021-pages-that-keep-their-place) Pages that keep their place |
| Start date (a game that starts later) | [10.9](#109-starting-positions) Starting positions |
| Start save (Auto_Start_) | [10.12](#1012-not-started-and-started-the-start-save) Not started and started; the start save |
| Starting positions | [10.9](#109-starting-positions) Starting positions |
| Stepping stones (shared ports) | [13](#13-the-regional-game) The Regional game |
| Stop button (key Q) | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Stop the clock first? (a button pressed during a long run) | [1.4](#14-reading-the-pages-while-the-clock-runs) Reading the pages while the clock runs |
| Stops during the weekly split | [1.5](#15-the-weekly-split-by-airline) The weekly split by airline |
| Stranded airline | [1.6](#16-a-stranded-airline) A stranded airline |
| Strength (Other Airlines) | [14](#14-other-airlines) Other Airlines |
| Strict cabotage | [13](#13-the-regional-game) The Regional game |
| Strict cabotage changes in the log | [10.5](#105-players-table) Players table |
| Swap of landing rights (an airport for an airport, with cash either way) | [21.6](#216-business-cases-a-trade-of-landing-rights) Business cases: a trade of landing rights |
| Swappable methods (compare techniques by one name) | [10.23](#1023-swappable-methods) Swappable methods |
| Synonyms (Find box) | [7.16](#716-find-and-the-site-map) Find and the Site map |
| Take turns: End my turn | [10.19](#1019-two-or-more-people-on-one-screen) Two or more people on one screen |
| Tax building up this month (kept back) | [6.3](#63-the-tax-building-up-and-a-payment-that-bounces) The tax building up, and a payment that bounces |
| Taxes and depreciation (Game page) | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Territory (Regional game) | [13](#13-the-regional-game) The Regional game |
| Test seed (TestSeed, run.py --seed) | [10.7](#107-a-new-game-seed-world-and-home-base) A new game: seed, world and home base |
| This game (set up now, not started) | [10.12](#1012-not-started-and-started-the-start-save) Not started and started; the start save |
| Through tickets (stay on board) | [5.2](#52-through-stay-on-board) Through (stay on board) |
| Ticks put back by the browser (Game page) | [10.5](#105-players-table) Players table |
| Timetable cap (auto, a number, all) | [2.8](#28-departures-per-week-the-timetable-cap) Departures per week (the timetable cap) |
| To replace (Fleet page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Tracking | [8](#8-tracking-optional) Tracking (optional) |
| Trade-ins at the fleet limit (Choose, at_limit) | [11.8](#118-choose-choose) Choose (Choose) |
| Trade-ins at the fleet limit (Mix) | [11.7](#117-mix-mix) Mix (Mix) |
| Traveller paths on the Map (Flow mode) | [17](#17-flow-mode) Flow mode |
| Traveller traces (Flow mode report) | [17](#17-flow-mode) Flow mode |
| Travellers (sample) | [8.3](#83-travellers-for-fun) Travellers (for fun) |
| Trim losers (TrimLosers) | [11.25](#1125-trim-losers-trimlosers) Trim losers (TrimLosers) |
| Try a route: an airport that cannot be had | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Try a route (Reports, Routes considered) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Try a route (Routes page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |
| Try a route: what your own routes would lose | [10.14](#1014-idle-aircraft-routes-on-delivery-and-what-try-a-route-warns-of) Idle aircraft, routes on delivery, and what Try a route warns of |
| Turnaround (3 hours) | [2.3](#23-when-an-aircraft-leaves) When an aircraft leaves |
| Turned off (warning) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Type for routes with no aircraft (Route outlook; was Projected with) | [10.1](#101-route-outlook) Route outlook |
| Unsaved policy changes panel (Policy page) | [11.28](#1128-the-policy-page-part-by-part) The Policy page, part by part |
| Unsaved policy text | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Updating airline pay (Settings page) | [20](#20-costs-that-follow-history-fuel-and-airline-pay) Costs that follow history: fuel and airline pay |
| Updating fuel prices (Settings page) | [20](#20-costs-that-follow-history-fuel-and-airline-pay) Costs that follow history: fuel and airline pay |
| Updating the data (for keepers of the game) | [18.5](#185-how-to-bring-the-data-up-to-date) How to bring the data up to date |
| Use this policy for now (Policy page) | [11.28](#1128-the-policy-page-part-by-part) The Policy page, part by part |
| Useful life of an aircraft | [6.2](#62-depreciation-and-income-tax) Depreciation and income tax |
| Utilities menu | [10.10](#1010-settings-and-the-utilities-menu) Settings and the Utilities menu |
| Wait for landing rights, on the Airports page | [10.16](#1016-landing-rights-on-the-airports-page) Landing rights on the Airports page |
| Wait: saving up for the kind due (Mix) | [11.7](#117-mix-mix) Mix (Mix) |
| Waiting travellers (wait for the next flight) | [4.1](#41-the-days-travellers) The day's travellers |
| Way to play (Classic, Enhanced Game, Analytical Tool) | [15](#15-three-ways-to-play) Three ways to play |
| Week (weekly split) | [1.5](#15-the-weekly-split-by-airline) The weekly split by airline |
| Weekly split by airline | [1.5](#15-the-weekly-split-by-airline) The weekly split by airline |
| Whole cents | [6.1](#61-whole-cents) Whole cents |
| Why a losing route is kept (Reports, Routes) | [11.25](#1125-trim-losers-trimlosers) Trim losers (TrimLosers) |
| Within the Reserve, no airport | [11.4](#114-expand-by-range-expandbyrange) Expand by range (ExpandByRange) |
| Wrap long lines (Policy page) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Wrapped lines (policy text) | [11.23](#1123-writing-policy-text-names-wrapped-lines-and-warnings) Writing policy text: names, wrapped lines and warnings |
| Your routes (one row per route) | [10.18](#1018-routes-names-waiting-routes-and-repeats) Routes: names, waiting routes and repeats |
| Zoom and pan (Map page) | [7](#7-where-to-see-this-in-the-reports) Where to see this in the reports |

### Notes

The numbered notes point to sections of the companion document, [AirlineSim business rules](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f) (BUSINESS\_RULES), where the formulas are. A number used more than once points to the same section each time.

1. [Demand](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.1379): the gravity model for the monthly number of potential travellers on each city pair, reference fares, growth, airport activity and the regional business cycles.
2. [How passengers choose](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.3370): the choice between airlines by fare, flight frequency and the cost of extra travel time (the perceived price).
3. [Which tickets are sold](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.5018): local, through and connecting tickets, trip time and the time limits.
4. [How seats are filled](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.6656): first come, first served until 1978, then the order in which tickets get seats and seat values (bid prices).
5. [How the optimizer sets prices](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.7792): the price search, its look-ahead and the optimization schedule.
6. [Costs](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.9872): flying cost, departure fees and handling.
7. [Cash, orders and bankruptcy](https://claude.ai/code/artifact/27742f0b-37cd-43fd-90d1-26a8ca3eb29f#m0rysf8jv2c.22696): three months below zero before bankruptcy, the warning before an order, cancelling an order and the computer airlines' rules.
