# AirlineSim: build history

27 Nov 2026, build 88

What each build added, newest first: one entry per build, with the to-do numbers of Richard's list (the notes file *2026-10-10_requests_1-10.md*). A build that changed the test games' results says so and gives the new cash figures; "baselines unchanged" means the test games end with exactly the same cash as before. Where a feature is described in the manuals, the section is named: HIW is *How the game works* (docs/HOW\_IT\_WORKS), BR the *Business rules*, the guide is docs/FIRST\_YEARS\_GUIDE.

From build 30 on there is only the Python version; the Wolfram (Mathematica) version stays at build 29.

## Build 106h (21 Dec 2026)

Built on build 106g.

- **Settings before a way to play** (to-do 549): until a way to play was pressed, *Settings* was greyed out with the rest of the menu, and opening it (key S as Game Admin) brought back the question with *choose a way to play first*. Settings come before any way of playing, so the page now opens and its menu entry is not greyed out; the clock buttons and the other pages still wait for a way. The page's buttons also work for the Game Admin in Classic and the Enhanced Game: *Save changes to this game* was refused there as "part of the Analytical Tool", though the page itself was shown. (To raise the fleet limit of a Classic or Enhanced game: Settings, *MaxFleetSize*, *Save changes to this game*.)
- **The World box stays as chosen** (to-do 550): on the Game page, choosing a shuffled world and pressing *See it on the Map* left the choice unsaved, so back on the Game page the box said *real world* again. The link now keeps the World box (and the world seed, when specified) as the next game's choice.
- **Settings for new games apply in every way** (to-do 551): the Settings page's *Save changes for new games* counted only when the Game Admin, or the Analytical Tool, pressed *Start new game*; started by a player in Classic or the Enhanced Game, the new game had data/config.json's values again (MaxFleetSize 200 went back to 100). They now apply whoever starts the game, in every way, until *Reset new games to defaults*. A fleet limit set for new games (MaxFleetSize) applies to Regional games too, which take theirs from Regional.MaxFleetSize. Tested in every way: Next day, Start new game as a player and as the Game Admin, Reshuffle, Play this seed again, save and load, a switch of way, Regional games.
- Baselines unchanged: no game rule changed.

## Build 106g (21 Dec 2026)

Built on build 106f.

- **Land on the maps** (to-do 548): the Map page, the small map on the Combined page and the preview of the next game's world now draw the land, its coasts and the big lakes under the routes and airports, in light and dark colors. *Country borders* on the Map page adds the borders between countries as dashed lines (off at first; the small map follows the Map page's choice). The shapes are Natural Earth's public-domain coastlines and borders, simplified to about 330 KB in data/geo/ (tools/make_geo.py makes them); views wider than 100 degrees use the coarser shapes. Shuffled worlds keep every airport in its real place, so the land is right there too. The borders are today's.
- The User's manual's two Map pictures are taken again, so they show the land.
- Baselines unchanged: no game rule changed.

## Build 106f (21 Dec 2026)

Built on build 106e.

- **The scroll bar of a long list is always in the window** (to-do 547): *To replace* (Order an aircraft) opened as a box as wide as its longest entry, starting under the list; on the Combined page, in the right-hand column, it ran past the right edge of the window, so its scroll bar was off screen and only the first 14 aircraft could be chosen. An open list wider than the room to its right now moves left, so all of it, its scroll bar too, is inside the window, on every page.
- Baselines unchanged: no game code changed.

## Build 106e (21 Dec 2026)

Built on build 106d.

- **Lists keep where you scrolled them** (to-do 546): on the Combined page, *Your airports* went back to its top after a choice was submitted and again after the next day, because the place inside that box was never kept. Now every list with its own scroll bar (each long table, *Your airports*, a box open over the page) is put back where it was after every button and every day played. Each list is kept by its name, not by its place on the page, so a message that comes or goes above it cannot hand its place to another list. The page itself is put back so the first list in view stands where it stood on the screen, even when something above it grew or shrank. The landing-rights choices also keep one height: a queued choice (its list, *Cancel* and *queued*) stays on one line on the Combined page, and the row under the choices keeps a button's height when it holds a message or nothing.
- Baselines unchanged: no game code changed.

## Build 106d (17 Dec 2026)

Built on build 106c.

- **The three walkthroughs replayed with today's game** (to-do 545): *Your first years with policies* was played again with the Enhanced Game's defaults as they are now (taxes and depreciation on, aircraft aging on, the Investment Banker and the other federation rules in place), home base Atlanta, with the seed fixed at 777, so a player who chooses *Seeds for new games: always 777* and follows the steps sees the same numbers. Every table, quoted proposal and decision-log line is from the new games, and the six pictures of the Policy page were taken again. Walkthrough 1 ends 1946 at $1.15 million (4 aircraft), Walkthrough 2 at $1.94 million (13 aircraft), and Walkthrough 3 ends 1949 first of four airlines at $23.1 million (45 aircraft). Steps that changed: Walkthrough 1 reaches 1 February with one press of Next month, and its third route is Atlanta-Boston; Walkthrough 2 decides orders by *Cash available* (above $150,000) instead of cash; in Walkthrough 3 New York is free on 1 January, so there is no Alert and no Philadelphia by hand, Los Angeles is full, the list is extended on 2 July and Expand by range is turned on on 2 September, both its policies now list every order, and the fleet limit is not reached by 1950. The box-by-box section no longer has a Prices group or a Re-price order, and the game now adds 18 missing orders, not 12. The notes that the walkthroughs were played without taxes and before aging are gone.
- Baselines unchanged: no game code changed.

## Build 106c (15 Dec 2026)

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

## Build 106b (8 Dec 2026)

Built on build 106a.

- **The tests pass on Windows itself.** Run in Windows 11 (not WSL), build 106a had 14 failures, none in the game's rules: nine checks need the weekly split by airline, whose airline processes Windows cannot start (they are now skipped there, each saying why, and the 3-year test game is held to its result with the split off); two documentation checks read files in Windows' own text encoding instead of UTF-8; and *Export to Claude* failed when the exports folder was on another drive or network share than the game folder (Windows has no relative path between them), which also left a PROBLEM line in the log. Export to Claude now names the file by its full path then, and the tests no longer open Explorer.
- Baselines unchanged. 1793 tests (1782 run and 9 skipped on Windows).

## Build 106a (8 Dec 2026)

Built on build 106.

- **The Computer policy is called Simple** (to-do 534): the computer airlines have long played Autopilot, each with a few settings varied, so the built-in policy named Computer (their older, leaner play) misled. Its orders are unchanged; a save, a Players table, or a remembered choice that names Computer gets Simple. The Policy page now says which policy the computers play and how they vary, so you can load Autopilot to play as they do. The Game page's Players notes say that Policy at start puts a policy in force at once for an airline that has none during a game, and what a computer left at "by type" plays.
- The C++ engine is unchanged (no rule changed). Baselines unchanged. 1793 tests.

## Build 106 (8 Dec 2026)

Built on build 105b.

- **The Combined page fits a smaller screen** (to-do 529): its top bar leaves out the message about choosing the way to play and setting the game up, the status line sits right of the game date, and the build sits right of Cash available; the small map opens from a *Small map* button in a box over the page; the landing-rights pane is three rows on the Airports and Combined pages: First choice, Second choice, then one row with the button (*Submit choices*, *Buy* or *Queue second choice*) or a short message such as *Bought this month: PHL*; labels sit on the line of their lists; the route advice note and the Fleet column's delivery words are behind **?** buttons; Create a route's airport boxes take two rows; Your airports no longer shows a stray sideways scroll bar and is six rows tall on any screen (it was 30% of the window's height); aircraft without a usable route are named in a box that opens over the page, from the fourth month of the game on, instead of a red line above the columns (closed, it stays closed for that day and those aircraft; the other pages keep the red line).

- **Keep last, and routes made by hand** (to-do 533): every route has a *Keep last* tick box (off unless ticked; in *Your routes* on the Routes and Combined pages, and on *Create a route*), for every airline, the computers too. While it is ticked, no policy order takes the route's last aircraft off it or deletes it, so a skeleton network stays flown for coverage. Routes made by hand are no longer left alone: Trim losers, Rebalance, Profit guard and Replace treat them as the policy's own when they take aircraft off, and Trim losers deletes them once empty (*delete_empty_hand_created_routes* now on by default). Improve routes and Serve's milk runs may change the stops of any route, whoever made it, unless Keep last is ticked: Keep last keeps a route's structure, its stops too (Improve routes' *all_routes* setting is gone; an old policy that has it still reads). The warnings about losing routes the policy cannot touch now name routes with Keep last on. The C++ engine plays the same rule.

- **The small map's region** (to-do 532): the Combined page's *Small map* box has a *Region* list: North America, Europe, Asia and Pacific (India east to Hawaii), World, and the Map page's other regions. The map is drawn again in its box at once, and the choice is kept between days and runs.

- **Policy at start reaches an airline with no policy** (to-do 531): set on the Game page during a game, it puts the policy in force at once for an airline that has none (one played by hand, for example after Classic), instead of waiting for a new game; an airline with a policy keeps it. The idle-cash warnings say when no policy is in force, with a link to *Load policy* on the Policy page. Before, a game switched from Classic to Enhanced with Policy at start set to Computer kept playing by hand, and its cash sat idle.

- **The sort of airports for sale stays where you put it** (to-do 530): the Airports and Combined pages share the sorts chosen (airports for sale, Your airports, distances from), which last over days, other forms on the page, and restarts. Before, a form without the sort, such as Try a route, sent the list back to nearest first.

- **C++ engine:** plays the Keep last rule and the new rule for routes made by hand (to-do 533); engine and Python agree on the kept games and day by day on a 1948 save played 120 days. The engine source in this build is *AirlineSim_cpp_engine_source_build_106.zip*.
- Baselines unchanged. 1788 tests.

## Build 105b (7 Dec 2026)

Built on build 105a.

- **The Combined page's small map** shows every airport's code (to-do 523), not only those where an airline holds rights.
- **Airport lists start with the city name again** (to-do 525), then the price, the distance, the market, and the growth, so typing a city's first letter picks it in any sort (a list picks by the start of a line; build 105 had put the price first).
- **Your airports on the Combined page has an obvious scroll bar** (to-do 526): the box keeps its fixed height, so nothing moves, and a wide vertical scroll bar, always shown just right of the Miles column, says that more rows lie below.
- **Your airports on the Combined page sorts by usable date** (to-do 527): its *Usable from* column gives every airport the date it became or becomes usable (the home base: the game's first day; *(p)* after the date of one still pending), so clicking the heading sorts by date, as the *date usable* sort does.
- **Route outlook follows your changes from the Combined page** (to-do 528): its window is worked out again after every change, as on the Routes page, and has *Work it out again*; the Dashboard's panel stays monthly. Build 105 kept the window's address as the Routes page's last place, so the menu's Routes then opened the bare monthly outlook without that button; such an address is no longer kept, and one kept earlier is dropped.
- **Waiting for the end of today on the Combined page** (to-do 524): each queued action waits at the bottom of its own column: landing rights under Airports, aircraft orders, sales, and route assignments under Fleet, everything else under Routes.
- Baselines unchanged.

## Build 105a (7 Dec 2026)

Built on build 105.

- **One button for both landing-rights choices (to-do 522).** On the 1st of a month, when the First and Second choice boxes are both open, they share one button, *Submit choices* (key Y), on the Airports and Combined pages: it buys the first choice and queues the second for the draft, and either box may be left empty. On other days the First choice box keeps its *Buy* button.
- **The top bar:** only the Combined page leaves out the wall-clock time and the way's explanation; every other page shows them again, in Classic too.
- **No to-do numbers in the documents** (tools/no_todo.py): README, the reference documents, and the hover texts of the settings name no to-do numbers; the build history and the planning documents keep them. FUNCTIONS.md and UI_API.md are written without them.
- How it works 7: Q is Stop while the clock runs.
- Baselines unchanged.

## Build 105 (7 Dec 2026)

Built on build 104c, from the reader's plan for a combined Classic page.

- **The Combined page (to-do 520).** A page between Game and Airports (key C) with three columns side by side: Airports (the First and Second choice boxes, Your airports in a scrolling box, and a small map of North America with the holders' symbols and your own routes, which opens the Map page when clicked), Routes (Try a route, whose answer opens in a box over the page; Route outlook in a window of its own with Close; Create a route; Your routes in a box), and Fleet (Order an aircraft; Your aircraft and On order in boxes). The lists open over the page, so the page keeps its layout; on a narrow window the columns keep a smallest width and the page scrolls sideways. Choosing Classic, or starting a new Classic game, opens it. The Airports, Routes, and Fleet pages stay.
- **Keys:** C Combined, S Settings (was C), Q Stop while the clock runs (was S).
- **Classic's top bar** has no wall-clock time, and choosing Classic says only *Way to play: Classic.*
- **Shorter airport lines:** the lists of airports for sale start with the price and no longer repeat the airport the distances are measured from.
- **The Route outlook's Explanation (to-do 521):** one entry per column, in the table's order, each heading in bold, then the row colours as a list.
- Baselines unchanged.

## Build 104c (7 Dec 2026)

Built on build 104b.

- **Both choice boxes send together (to-do 519).** On the 1st of a month, an airport chosen in the *First choice* box was lost when *Queue second choice* was pressed: each box sent only its own list, so the second choice was queued alone and, with no first choice, bought as one. Now, while both boxes are open, either button queues what both hold, the first choice before the second. A refused first choice queues no second choice. The page looks and stays as before.
- Baselines unchanged.

## Build 104b (7 Dec 2026)

Built on build 104a, from the take-turns bot games (one screen and network play, 5 Dec).

- **A hand-over page on one screen (to-do 513).** With *Take turns* on and no network, *End my turn* leaves a neutral page: who has ended, whether the clock is playing the turn, who is still to move, and an *I am ...* button for each human airline. It shows no airline's cash, pages or queue, so the next person no longer sees what the last one did or queued before their own draft pick. The person at the screen presses their own name.
- **Rivals see only what an airline flies (to-do 518).** In Classic and the Enhanced Game, another airline's Airlines page shows its aircraft on routes, the routes with aircraft on them and their fares, and the airports those routes serve; its idle aircraft, orders, unused or waiting landing rights and routes still to start are hidden, and so they are on the Map. The Airports page names a holder only where it flies (elsewhere *another airline*). In *All airlines* another airline's cash, orders, waiting airports and the parts of its net worth show a dash; its net worth is shown. The Game Admin and the Analytical Tool see everything. Computers play as before.
- Baselines unchanged.

## Build 104a (5 Dec 2026)

Built on build 104.

- **Classic has no auctions, for the computers either (to-do 512).** In build 104 Classic lost its Auctions page, but the computers still bid for a failed airline's landing rights, which a person could not. Now computers and people face the same game: a new Classic game has no auctions at all (`Auction.On` false). A bankrupt or closed airline's landing slots are free again at once, for any airline to buy as usual, and no slot can be sold by auction. The Enhanced Game, the Analytical Tool and games saved before build 104a keep auctions.
- **C++ engine:** follows `Auction.On`; engine and Python agree to the cent on eight games (bankruptcies and closings with auctions on and off); kept games 15 and 16 added, nineteen in all.
- Baselines unchanged.

## Build 104 (5 Dec 2026)

Built on build 103, from the reader's comments on the build 103 user's manual.

- **A simpler Airports page (to-do 508).** The heading is just *Landing rights*; the lines under it (the wait, the draft, the market) are behind a **?** button beside it, which shows them while the pointer rests on it and opens a box with *Close* when pressed. A second **?** explains *Distances on this page from*. The airports for sale are sorted nearest first, and their table is behind *Show table*. The *First choice* and *Second choice* boxes are both always on the page, so it does not move when you choose: a queued choice stays in its box, fixed, with *Cancel* beside it, and cancelling empties the box again. A second choice may be queued before the first; with no first choice at the draft it is bought as one. The page no longer lists the draft's order or the months of play left.
- **Routes before Fleet (to-do 509).** The pages are in the order of play: 1 Game, 2 Airports, 3 Routes, 4 Fleet (the keys too).
- **Classic without Auctions or used aircraft (to-do 510).** The Auctions page, *Sell a slot by auction* on the Airports page and *Used aircraft from the bank* on the Fleet page are in the Enhanced Game and the Analytical Tool only. In Classic the computers still bid for a failed airline's landing rights.
- **Weaker demand for very short trips (to-do 511).** Below 250 miles demand now falls as the square of the distance's share of 250 miles instead of in a straight line: Miami-Palm Beach (66 miles) has 7% of the 250-mile level instead of 26%, New York-Philadelphia (81 miles) 10% instead of 32%. Demand `ShortHaulPower` (2 in a new game; a game saved before build 104 keeps 1). North American demand is 1.6% to 1.8% lower in all.
- **User's manual** revised from the comments: the new Airports page, Routes before Fleet, the rules on cancelling orders, *How it works* in italics, and new pictures (the Washington rights' date, the orange line, the North America map on the Dashboard, the map with route names unticked); the example game's figures are those of build 104.
- **C++ engine:** follows Demand `ShortHaulPower` (to-do 511) and the new second-choice rules for landing rights; engine and Python agree to the cent on six fresh-seed games and three games of requests by hand; kept game 14 added, seventeen in all.
- New baselines: the 3-year game ends with cash [500000, 8402556, 8009424] (build 103: [500000, 7087865, 8816543]); with taxes [500000, 5790354, 7591429]; with the weekly split off [500000, 6967983, 8170381].

## Build 103 (2 Dec 2026)

Built on build 102.

- **User's manual, revised (to-do 45).** From the first reader's comments and two naive-bot play-throughs: the start page's *What each way shows* is now a box beside the three buttons; the Players notes, the join-start notes and four Fleet notes sit behind *Explanation* buttons; a numbered walk-through for ordering aircraft, the second landing-rights choice (optional), orders waiting for the end of the day, the real Utilities menu, rising prices and rights waits, Take turns, and new pictures. Small wording fixes the bots found: the Airports page says "a wait of 1 month" (to-do 505), the Fleet warning says to click none ▾ in the Route column, the Save and quit page names *Go on with it*, and "(to-do 200)" is gone from the Airlines page.
- **A connecting ticket holds a seat on a same-day onward flight (to-do 506).** Day by day, about a fifth to a third of connecting passengers used to miss their connection: tickets were sold against the airline's average onward seats, and most of those who missed it waited for flights that left full. Now a connecting ticket is sold only with a seat held on a particular onward departure from the hub the same day, at least an hour after landing; the traveller's choice counts that actual wait, and held seats board first. No connection is missed. With no onward departure the same day, the connection is not offered that day. A through ticket also needs a free seat on each later leg it rides. Connections `HoldOnwardSeat` (on in a new game; a game saved before build 103 plays as before). In one month of the calibration games: connecting passengers -18% to -22%, boardings -5% (1952) to -0.1% (1976), revenue +3% to +6%. 
- **Flow mode keeps to the same-day rule too (to-do 507).** With `HoldOnwardSeat`, Flow mode offers a connecting ticket on a flight to the hub only when an onward flight leaves the hub the same day, at least an hour after landing, so Flow mode and day by day sell the same connections.
- **A policy note no longer differs by a dollar from run to run.** The Serve order's note "cities=all ... which made $X last month" added its routes in an order that changed from one Python process to the next, so it could read a dollar off (found by the C++ port's checks); it now adds them in route order, as the engine does.
- **C++ engine:** follows both rules (506, 507); engine and Python agree to the cent on fresh-seed games day by day and in Flow mode and on the 1990 game; kept games 12 (same-day holds) and 13 (Flow mode, same-day holds) added, sixteen in all.
- New baselines: the 3-year game ends with cash [500000, 7087865, 8816543] (build 102: [500000, 8649633, 7306069]); with taxes [500000, 5597360, 7775941]; with the weekly split off [500000, 7175508, 10697815]. 1735 tests.

## Build 102 (1 Dec 2026)

Built on build 101.

- **Other Airlines in route estimates, after deregulation (to-do 503, goal-test rounds 248, 250-252).** Since deregulation the game's Other Airlines makes no room for the game's airlines (*GiveWay* 0); when its flights are full, the travellers it turns away rebook the same day onto the game's nonstop flights. Estimates and the fare optimizer had counted on it making room for every seat a route adds. Where it is weak (half strength, the default for new games) that came out close to the overflow; at full strength it did not, and a small airline whose fares were well above Other Airlines' was estimated as if Other Airlines had left the market (17 to 19 times its profit in a 1990 test game). Once the market rule is complete (1983 with the default settings), estimates now let Other Airlines make room only as far as *GiveWay* says and count the travellers it turns away on the route's nonstop flights. In the 1990 test game the four airlines earned 18% more over 8 months, and the small airline earned $8M to $14M per month instead of $1M to $4M; small test games earned 3% to 9% more (HOW_IT_WORKS 10.1; Connections `OverflowInEstimates`). Build 101's experiment `FlownGiveWay` (to-do 502) is gone.
- **Other Airlines' fare while it moves to the market's fare (to-do 504, rounds 249 and 251).** From 1978 to 1983 Other Airlines' fare on a pair moves to the seat-weighted fare of the airlines there. The game counts every route on the pair, but an estimate left out the route being estimated, so it saw Other Airlines at the reference fare: a 1979 route was estimated at 3 to 13 times its profit, and its fares were set much too high. An estimate now counts the route's own fares. In a 1979 test game the two airlines earned $3.0M to $3.3M per month instead of $0.4M to $1.5M; in 1980, with two airlines on one pair, 7% more (BUSINESS_RULES).
- **User's manual (to-do 45).** A new document for a new player, docs/USER_MANUAL (and .pdf): installing and starting, the three ways to play, the screen, a first Classic game step by step with pictures of the pages, every page in a paragraph, the rules in brief, saving and loading, playing with friends, getting help, tips and the game's words. README and INSTALL point to it.
- **C++ engine:** build 102's rules ported (503 estimates follow Other Airlines' GiveWay and count the travellers its full flights turn away; 504 Other Airlines' fare counts the route being estimated; 502 removed). Kept game 11 added (1982 to 1984, where the overflow rule acts); all 14 match on one core and on all cores.
- Baselines unchanged: the test games end before 1978, where neither rule acts. 1729 tests.

## Build 101 (30 Nov 2026)

Built on build 100.

- **Route estimates on big networks (to-do 496, goal-test rounds 244-247).** Most seats on a big network carry connecting trips, each leg paid a mileage share of one fare (Chicago-Toronto economy posted at $669 took in $36 per passenger in a 1990 game), and the estimates that Spend, Route idle, Improve routes, Replace and *Try a route* use filled those seats with the route's own passengers at the posted fares, so big airlines' routes looked 1.5 to 2 times as good as they were. A route that has flown now keeps, in its estimates, the seats and revenue its connecting passengers had last month; its own passengers have the seats left. In a 1990 test game the estimates now come to 1.06, 1.08 and 0.97 of the month as flown for the three big airlines (HOW_IT_WORKS 10.1; Connections `NetworkInEstimates`).
- **Estimates and the fare optimizer meet the other airlines' connecting tickets (to-do 499).** Each is an offer at its fare plus the cost of a change of plane, with the seats it sold there last month and a quarter more (Connections `RivalsInEstimates`).
- **Seat values from the airline's own legs (to-do 500).** From 1978 a connecting or through ticket gets seats only if it pays what they would earn from local passengers. That value is now worked out as an estimate counts local passengers: the airline's own legs on the pair, at their fares and seats. Before, it averaged in the through tickets of its other routes and came out near nothing on big networks, so cheap connecting trips took the seats first (BUSINESS_RULES; Connections `SeatValueRule`, "average" for the old rule). With 499, the 1990 test game's airlines made about 14% more over three months.
- **Other Airlines and a route that already flies (to-do 502, an experiment, off).** Connections `FlownGiveWay` stops estimates and the optimizer counting on Other Airlines making room for a route that already flies. It made a small airline's estimates close, but the optimizer priced lower and earned 10% to 28% less in small games, so it is off (CONFIG).
- **Starting positions hold what a saved game holds (to-dos 498, 501).** A position can now give an airline its routes (aircraft, the year each was built, fares), aircraft on order (with the route each joins), landing rights still pending and its policy, over several lines; *Save as a starting position* writes all of these, and the game's settings beside it (NAME_settings.json, `settings =`). The 1990 test game, saved as a position and started again, has the same cash, 232 routes, 313 aircraft, 28 orders and rights, and saves as the same position (HOW_IT_WORKS 10.9).
- **Policies buy landing rights without regard to the game's end (to-do 497).** A game can be carried on from its last save; the Airports page still warns a player who buys by hand (HOW_IT_WORKS 10.13).
- New baselines, because estimates now keep connecting passengers' seats and see rivals' connections: the 3-year game ends with cash [500000, 8649633, 7306069] (build 100: [500000, 8110856, 8349045]); with the weekly split off [500000, 6383832, 7302924]; with taxes [500000, 5521777, 6757124]; Other Airlines at strength 0 [500000, 25291516, 22070218]; the shared test save [500000, 351623, 780550]. The C++ engine has the same rules (and takes a rival's departures afresh at each estimate, so a game loaded mid-month repeats the unbroken one); kept games 1, 6, 7, 10 and 486_mix were written again, and all 13 match. 1725 tests.

## Build 100 (30 Nov 2026)

Built on build 99.

- **An aircraft must pay for itself within its life; the game's end does not count (to-do 495).** Choose, and so Spend, now buys a type only when the profit per month it adds, over its useful life (20 to 30 years by type) less the months it waits for delivery, comes to more than its price. Policies no longer leave out aircraft delivered after the game's last day (build 75f, to-dos 395 and 398): a game can be carried on from its last save. Hand orders delivered after the end are still noted, and policies still buy no landing rights usable only after the end (HOW_IT_WORKS 10.13, 11.8). The C++ engine has the same rules; the 13 kept games are unchanged.
- Baselines unchanged.

## Build 99 (30 Nov 2026)

Built on build 98.

- **Spend uses route studies (to-do 493).** Spend now weighs every pair the airline's route studies found profitable when it picks a new aircraft, even a pair that does not touch the home base. Before, it weighed only the eight pairs the rule of thumb ranked best, so in a 1990 game Computer 2's study pairs (SCL-SJU, about $2.5M per month with A320s) were never considered (goal-test round 243). With Mix on, a turn of a kind for which the latest study found no route that pays for its aircraft goes to the other kind, or goes by: Computer 2 no longer saves up for 747s it has no route for (HOW_IT_WORKS 10.15, 11.33). The C++ engine has the same rules; kept games 9 and 10 were written again, and all 13 match.
- **The Dashboard's clock line (to-do 492).** While the clock runs, the Dashboard's ▶ bar no longer gives the date the page was first drawn, which stayed while its panels moved on; it says each panel shows its own date (HOW_IT_WORKS 7.11).
- **The panel helper holds one game at a time.** It lets last month's game go before it reads the new monthly save: its memory peaked at 1.26 GB over a year of a 1990 game, down from 2.2 GB (rounds 241-242).
- **Tests beside a game.** Two checks that failed when the tests ran while a game played in the same folder on a busy computer now allow for it: the stack-file check looks for a process before its file, and a page drawn while the airlines' processes play the week must come back before the week ends (3 s), not within 1.5 s.
- Game results change only where an airline holds a route study (Spend, Mix); baselines unchanged.

## Build 98 (30 Nov 2026)

Built on build 97.

- **Dashboard panels drawn from the monthly save.** While the clock runs, a helper program reads each monthly save and draws the Map, Reports and Compare panels from it, so a panel waits for no game day and the clock waits for no panel. Those panels show the game as of the 1st of the month; the top bar keeps the game's own date (HOW_IT_WORKS 7.11).
- **A map setting draws the map at once.** On the Map page and in a Map panel, a changed Region or other setting draws the map at once, in place, as zooming does. Before, the map waited for *Draw map*, or in a panel for the next redraw, which waited for the clock.
- Game results do not change; no change to the engine.
1708 tests pass on three cores and in one process (pypy3). Baselines unchanged.

## Build 97 (29 Nov 2026)

Built on build 96.

- **An airline switched on during the game.** An airline that was Inactive from the start holds what every airline was given when the game started, $500,000 and one DC-3 in 1946, and in a 1967 game one switched on in 1955 joined with just that. Under the Players table, *An airline switched on during the game starts with* now offers *what it was given when the game started* (the default, as before) or *the starting position of the year it joins*: one new aircraft of that year's short-range type at its home base and the cash that buys five more, what a new game started that year gives (HOW_IT_WORKS 10.5). Only the first time it is switched on counts. Saved with the game (*JoinStart*); new games keep the last choice.
- **The month's time on the Dashboard.** While the clock runs, the Dashboard's line *Aug 1955 took 9.3 s of wall-clock time to play* changes as each month ends, as its date does, and so does the line on a page left open in the game's window; before, it waited for *Show the latest day*.
- Game results do not change (the default is as before); no change to the engine.
1699 tests pass on three cores and in one process (pypy3). Baselines unchanged.

## Build 96 (29 Nov 2026)

Built on build 95.

- **Faster saves while the engine plays.** A save took every part of the game back from the C++ engine into Python, wrote it, and the next morning Python handed it all back. By 1980 the statistics part alone is about 100 MB, so the automatic save on the 1st of each month cost 10 to 15 seconds of a month that plays in about 20. Now a save made while the engine holds the game writes the engine's own copy of each part it holds, and nothing is taken back: the save takes about 2 seconds, and the next day is no slower. The files load as the same game, value for value (HOW_IT_WORKS 10.3, 19.1). In a 1968 game of four Autopilot airlines with the Map and two reports open on the Dashboard, a month takes about 22 seconds instead of 33.
- Game results do not change; no change to the engine.
1693 tests pass on three cores and in one process (pypy3). Baselines unchanged.

## Build 95 (29 Nov 2026)

Built on build 94.

- **Pages left open no longer slow the clock.** While the C++ engine plays, a page that reads a part of the game takes it back from the engine, and Python handed it back the next morning. The Map read the whole statistics part (56 MB by 1967, a month more every month) on every drawing, so a game left running with the Map or a Dashboard panel open grew slower year by year: 8 minutes per game month by 1967 in a four-airline Autopilot game whose month plays in 28 seconds with no page open. Now a page drawn while the clock runs reads the large parts the engine writes (statistics, economy, analysis, history, ledger) as copies for that day, never handed back, and of the statistics only last month and this month are asked of the engine each day (HOW_IT_WORKS 19.1). The Map asks for the statistics only to show last month's flows or figures.
- **Engine.** A new read-only call, asim\_part\_keys, gives only the named keys of a part (the months a page shows instead of the whole statistics part). Game results do not change: the 13 kept games play the same on one core and on all cores, and a game whose pages read it between days comes out the same as one nobody looked at.
1689 tests pass on three cores and in one process (pypy3). Baselines unchanged.

## Build 94 (28 Nov 2026)

Built on build 93.

- **Hand down.** When Replace, Mix or Spend would buy a new aircraft of a type that another policy order is already trading in, the aircraft being traded in is kept and, when its own replacement arrives, does what the new one would have done; nothing is bought. In a 1957 game, Mix traded a Viscount for a new DC-6 on the day Replace traded a DC-6 for a DC-7: two purchases where one would do, about $158,000 more. It needs 5 years of useful life left (*HandDown.MinYearsLeft*); of several, the oldest goes (HOW_IT_WORKS 11.9).
- **Engine.** The C++ engine plays hand down exactly as Python, checked day by day on fresh-seed games, on three games made to reach each kind of delivery, and on a 1958 game where Replace starts three hand-downs; those games are added to the engine check (13 kept games).
1685 tests pass on three cores and in one process (pypy3). Baselines unchanged (no hand-down happens in the baseline games).

## Build 93 (27 Nov 2026)

Built on build 92.

- **Policies use route studies.** With Route advice off, every policy (the computers' too) tries first the pairs its airline's route studies found profitable, bought in the last 24 months (*RouteAdvice.StudyMonths*). They take places on the shortlist of pairs tried with the full estimate, ahead of the rule of thumb's; the shortlist is no longer, so the policies take no longer (HOW_IT_WORKS 10.15).
- **Buy route studies.** A new policy order, *RouteStudy*: on the 1st of a month it buys a route study when the latest is *every\_months* old (12) or there is none, the airline holds rights at *min\_airports* airports (3), and the study costs at most *max\_share* (0.1) of the cash above the Reserve. On in the Autopilot and Computer policies, so the computer airlines buy studies (HOW_IT_WORKS 11.33).
- **Rebalance's reason in words that add up.** A route with one aircraft says what it makes with it and that it makes nothing without it (*it makes about $9,611 per month with this one and nothing without it; this aircraft adds $98,146 per month elsewhere*); a route that keeps others says what it makes less (or more) with one fewer.
- **Engine.** The C++ engine plays the Buy route studies order and the studied pairs' first places on the shortlist exactly as Python, checked day by day on four fresh-seed games; it gained the route study itself (Best new routes). A ninth kept game, with route studies bought, is added to the engine check, and the others were written again for Rebalance's new reason.
1679 tests pass on three cores and in one process (pypy3). Baselines unchanged (the tests play with Route advice on, where the new order does nothing); with Route advice off the computer airlines now buy route studies, so their games differ from build 92's.

## Build 92 (27 Nov 2026)

Built on build 91.

- **Income tax in Classic too.** A new Classic game plays with income tax and depreciation, as the Enhanced Game and the Analytical Tool always have: the game's settings follow history unless chosen otherwise. A Classic game saved with them off keeps them off.
- **No stack file left behind.** With the weekly split, each airline's process keeps a small file in saves/ for saying where it is if it gets stuck. The file is now removed before the process is ended, so none is ever left without its process; with 16 test processes at once, the test that looks for leftover files once caught one in the moment between.
- **Other Airlines in the guide.** The first-game guide's Classic section explains Other Airlines, the invisible competition on every city pair, played at half strength in Classic so that a first game is easier, at full strength in the Enhanced Game, and changed in the Analytical Tool (its Game page for the next game, its Settings page for the game in progress). Walkthrough 1 says it plays at full strength. The Game page's strength box says 0.5 is Classic's.

1670 tests pass on three cores and in one process (pypy3). Baselines unchanged; the tests of Classic games now expect income tax.

## Build 91 (27 Nov 2026)

Built on build 90. The game's rules are unchanged.

- **The route's airports as the suggested name.** While you choose the stops under *Create a route*, the *Name* box suggests the airports in order (*NYC-GOH-LON-GOH*), the name the route gets when the box is left empty. The browser's own list of names typed before is no longer offered there.
- **Hide leaves the Route outlook out.** *Hide* beside the outlook's heading had no effect: the Routes page, opened with nothing after its address, comes back as it was last time, so the outlook came straight back. Now *Hide* leaves it out until *Show the Route outlook* is pressed again.
- **Work it out again.** A button under the Route outlook's heading works it out afresh from the game as it is now, beside the game as always: the page says it is being worked out and shows it when it is ready.
- **One window for the game, one for the Dashboard.** In the Dashboard's own window, the page buttons opened a second copy of the page there, so two windows showed the game's pages. Now a page button (or a page's key, a page found with *Find*, or a link in a panel) shows that page in the game's window and brings it to the front. While the Dashboard's window is open, the game's *Dashboard* button brings it to the front instead.
- **The Dashboard's window keeps its date.** The Dashboard in its own window kept the date and Cash available of the moment it was opened, while its panels went on with the game. Now its top bar follows the game too (Cash available whenever the clock is stopped).
- **Both windows follow the clock.** With the game in two windows, the clock started in one (Next day, or a run) left the other showing the day it was drawn: the Dashboard's window ran to 01 Oct while the game's window still said 04 Sep, and the other way round. Now a page drawn with the clock stopped asks every 3 seconds whether the game has moved on and is drawn again at once, keeping its place (while you type in a box it says so instead, with *Show it*); the Dashboard, whose top bar follows the date by itself, is drawn again when the clock starts in the other window, so that it says the clock is running and has its *Stop* button. The game itself always had one clock.
- **Buttons in a Dashboard panel stay in the panel.** A button pressed in a panel (Create on a Routes panel, for example) drew the whole page, with its top bar, inside the panel. Now the panel comes back as a panel.
- **A warning for a hand-made route that loses badly.** The policy never changes a route you made by hand, nor moves or sells its aircraft. When such a route loses badly (2 months or more in a row, and last month a loss of at least a quarter of its revenue), a warning at the top of every other page names it, with last month's loss and revenue and that the policy cannot change it, and sends you to the red line above *Your routes* on the Routes page, until the route is put right.
- **The map fits its Dashboard panel.** The map in a Dashboard panel took the size chosen on the Map page (or, with *Fit window*, the whole panel, scrolled down to the map), so it could hide its own controls. A panel now keeps its own map size, fits the panel by default, and fits it below the controls, which stay in view.
- **Pages drawn while the clock runs.** The All airlines report (on its own or in a Dashboard panel) now and then said *Problem: this view could not be drawn* while the clock ran: it read the airlines' orders as they played, and an order delivered meanwhile was gone. The report no longer needs the order to be there, and any page drawn while the clock runs is drawn again (at most twice) before it counts as a problem. A panel that still cannot be drawn says so in the panel, not in the game's top bar, and the problem line in the top bar goes away with the next page drawn without a problem. The pages' question every second (is the clock running, and what is the date) no longer reads the game while the clock or another page has it: with the faster engine, such a read could make a second copy of a part of the game beside theirs.
- **"Cannot", not "may not".** The game's messages and documents say *cannot* where they said *may not* for something not allowed (a group cannot have an airport's name; an airline under strict cabotage cannot sell trips inside a country outside its territory; an airline that cannot bid in an auction; a Fleet mix type that cannot replace another now), in the Python game and in the faster engine alike, since *may not* can also be read as *possibly will not*.

1670 tests pass on two cores and in one process (pypy3). Baselines unchanged; the engine's kept games were written again for the new wording of its two messages.

## Build 90 (27 Nov 2026)

Built on build 89. The game's rules are unchanged.

- **The Dashboard in its own window.** *Open in its own window* on the Dashboard opens it in a separate browser window, which goes on while you use the game's pages in the first one; pressing it again brings that window forward.
- **The Route outlook as a Dashboard panel.** *Add a panel* offers *Route outlook*, drawn again once a game month. The clock never waits for it: the game hands a copy of itself, made in memory in a fraction of a second, to a helper program that works the outlook out beside the game at the lowest priority, on Windows as elsewhere. Until it is ready the panel shows the last one with its date. With the clock at full speed it may be a few months old, since a month then plays faster than the outlook is worked out. The Routes page links to it: *the Route outlook on the Dashboard, in its own window*.
- **No wait after Create.** Pressing *Create* for a new route (or any button) with the Route outlook shown kept the Routes page working for many seconds (about 20 on a Windows computer with a 1958 game), because the page worked the whole outlook out again before it came back. The route itself is only queued, which takes no time. Now the helper works the outlook out beside the game: the page comes back at once with the last outlook, marked *from before your last change*, and draws itself again in the same place when the new one is ready. *Show the Route outlook* answers at once too, and the outlook follows.
- **A schedule for each panel.** Each Dashboard panel can be drawn again on its own schedule (every game day, week, month, year or settling) or as the dashboard.

1660 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 89 (27 Nov 2026)

Built on build 88.

- **Used aircraft.** An aircraft an airline sells, by hand or by its policy, or that is seized from a bankrupt airline, now goes to the bank, which offers it to every airline for 12 months at the price it paid (its sale value). It keeps its age, its cabin and its price when new. The Fleet page lists the offers above *Your aircraft* with their age, the life they have left, the price and the price of a new one; *Buy* pays at the end of the day and the aircraft waits at your home base the next morning. A policy buys one only when its airline has no aircraft, none on order and no new type to buy, choosing the one that adds most profit as Choose would and never one its own airline sold; an airline with aircraft buys used ones only by hand, so airlines do not trade their old aircraft back and forth through the bank. An offer not taken in 12 months is scrapped, and an aircraft worth nothing when sold is scrapped at once. For taxes a used aircraft is written off from what its buyer paid over the life it has left. Game page switch *Used aircraft* (on in new games; setting UsedAircraft). HOW_IT_WORKS 1.8.
- **Stopped airlines are closed.** A computer airline with no aircraft for 12 months, none on order and a net worth no higher than 12 months before is closed on the 1st of the month: its cash is paid out to its owners and its landing slots go to auction, as a bankrupt airline's do, and the reports mark it *closed*. A human airline is told once a year instead. Game page switch *Close stopped airlines* (on in new games; setting CloseIdle). In the 1973 save with two such computers, both close on 1 Sep 1973. HOW_IT_WORKS 1.8.
- A game saved before this build has neither setting and plays as before; the Game page can turn them on.
- New `lib/libasim.so` and `lib/asim.dll`: the C++ engine plays both rules, the same as Python every day in thirteen test games, and an eighth kept game (lib/selfcheck/game8, 1957, both rules on: a computer closed, a player told, a used DC-3 bought by a policy) is added. On Windows run `python tools\engine_check.py` once.

1656 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 88 (27 Nov 2026)

Built on build 87. Data and kept games are unchanged.

- **Engine fix.** On computers with several cores the C++ engine could stop inside a day with "KeyError: Price" and hand the run to Python, which then played the rest of the game slowly. Two fare searches on different cores read a fresh aircraft-type record at the same moment, and one saw its lookup table half built. The table is now put in place whole. Results were never affected: when the engine stopped, Python played the run again from its start. The engine's error for a missing field now names the record.
- **Settings always in the menu.** In the Enhanced Game and Classic the Utilities menu lists Settings and Compare cores (and the Log page in Classic) even while you act as a player, marked *(as Game Admin)*: choosing one switches to Game Admin and opens it. Before, they appeared only after choosing Game Admin.
- **Faster Routes page.** The Route outlook projects every route with many numbers of aircraft, and it was worked out again at every visit: 7 to 11 seconds for the 21 routes of a 1958 game, longer on a slower computer, and a page asked for meanwhile waited for it. The Routes page now draws it only when you press **Show the Route outlook**; once shown, the page's buttons come back with it shown, and **Hide** leaves it out. The game never needed the page (the policy's Rebalance works out the fleet share on its own). Once worked out, the outlook is kept and shown again at once while the game is as it was (same day, routes, aircraft, orders and settings, and no button pressed since). Working it out also takes about 40% less time (11 seconds down to 7 here): Other Airlines' estimates compare their settings directly instead of writing them out as text at every call. The figures are the same.
- **Play while playing.** A clock button pressed while the clock runs (*Play* again) is ignored, with no message; before, it was shown as an error.
- New `lib/libasim.so` and `lib/asim.dll`. On Windows run `python tools\engine_check.py` once. A game that fell back to Python goes back to the engine with *Try the C++ engine again* on the Settings page.

1645 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 87 (27 Nov 2026)

Built on build 86. Data only: the game's rules are unchanged.

- **Aircraft costs from history.** The hourly and departure costs of the 18 types flown before 1970 are set so that each type's direct cost per seat-mile in 1965 matches what US airlines paid that year (F. A. Spencer, *Business and Economic History* 7, 1978, Chart 1); types Spencer does not show take the factor of their nearest kin. The DC-3 now costs $77 an hour and $18 a departure (was $122 and $30), the DC-6 $366 and $59 (was $471 and $79), the B707 $839 and $157 (was $1,000 and $200). The B747 and later types keep their estimates. OPERATING_COSTS has the whole table.
- **Crew and maintenance follow prices.** Economy LaborCosts is now `cpi` (was `history`, airline pay). With the 1965 costs, prices bring the DC-3 back to 1.69 cents per seat-mile in 1946, near the airlines' 1.65; airline pay would give 1.17. A game saved with `history` keeps it.
- **Mail pay to 2025.** Economy MailPay has every year from 1946 to 2025 (was 1946-1960, held after): the Air Transport Association's annual reports for 1961-2004 (1980-1986 estimated), the Bureau of Transportation Statistics' Form 41 for 2005-2025, and FedEx's pay for the Postal Service's air mail, which it booked as freight, estimated from its contracts for 2001-2024. Held at 21.7 cents per aircraft-mile after 2025.
- In the 1946 test games (round 222) total costs per seat-mile are within 4% of the CAB's 1948-1957 totals (they were 1.3 to 1.5 times them), and the airlines grow from 1946 without stalling. Margins stay at 15-29% because load factors are 90-95% (history 55-62%).
- A seventh kept game (lib/selfcheck/game7, 1961, the new defaults) and the other six written again for the new costs; the library is unchanged. On Windows run `python tools\engine_check.py` once.

1642 tests pass on two cores and in one process (pypy3). New baselines: 3-year game [500000, 8110856, 8349045]; TAXCASH [500000, 5989585, 6636164]; weekly split off [500000, 5961512, 7960645].

## Build 86 (26 Nov 2026)

Built on build 85.

- **Air mail pay.** Every scheduled departure earns mail pay for the aircraft-miles it flies, in the dollars of the year: the CAB's mail revenue (subsidy included) per revenue aircraft-mile of the US scheduled domestic airlines, 6.8 cents in 1946, 17.5 in 1948, 17.2 in 1950, 8.9 in 1955 and 13.8 in 1960, held at 13.8 cents after 1960. It counts in the month's money and in every estimate (Try a route, the Route outlook, the policies, the computers, Other Airlines and Flow mode). The monthly statement has a *Mail pay* column. Setting Economy MailPay (on). BUSINESS_RULES (Costs), HOW_IT_WORKS 6.
- The game's costs were checked against the CAB's 1946-1960 totals: within 3% in 1946, 1.3 to 1.5 times history's from 1948 (report goaltests/2026-11-26_costs_vs_CAB_1946_1960_build_85). The cause is still being looked for; this build does not change the costs.
- New `lib/libasim.so` and `lib/asim.dll` with mail pay, and the kept games written again (a statistics row now has 20 entries) with a sixth that plays with mail pay. On Windows run `python tools\engine_check.py` once.

1642 tests pass on two cores and in one process (pypy3). New baselines: 3-year game [500000, 4776280, 4008335]; TAXCASH [500000, 4047671, 4168685]; weekly split off [500000, 3482259, 4005277].

## Build 85 (26 Nov 2026)

Built on build 84.

- **Who can afford to fly.** Demand between two cities now counts the people of each city whose income is above a threshold (2.37 times the US income per head of 1946), instead of income to the power 1.5 and a travel trend of 2.5% a year. Incomes inside a city spread as a lognormal around its income per head, with its region's Gini index; North America uses the US Census Bureau's measured shares (3.3% of families above the threshold in 1947, 25% in 1977, 49% in 2019). North American demand at the reference fare now stands at 0.84 to 1.46 times history from 1946 to 2018 (before: 1.31 to 2.47 times). Demand is about 0.5 to 0.65 of build 84's in 1946-1950 and about 0.8 of it in 1960-1978. The border factors between regions are fitted again for the new formula (data/border_factors_income.json). Landing-rights prices and the Map's circles are unchanged. Setting Demand IncomeThreshold (on); false gives build 84's formula. BUSINESS_RULES (Demand), HOW_IT_WORKS 18.
- **Seasons (to test).** Setting Demand Seasons (off) makes demand vary by month, from 0.82 of the average in February to 1.18 in August (Demand SeasonFactors); airports south of 10 degrees South have their seasons six months on. A city pair takes the square root of its two airports' factors.
- **Same numbers on every computer.** The income spread uses the game's own error function (xmath), not the system library's, so Windows and Linux play the same to the cent.
- New `lib/libasim.so` and `lib/asim.dll` with both changes, and a fifth kept game (lib/selfcheck/game5) that plays with the threshold and seasons on. On Windows run `python tools\engine_check.py` once.

1640 tests pass on two cores and in one process (pypy3). New baselines: 3-year game [500000, 4295167, 3519257]; TAXCASH [500000, 3252822, 3132763]; weekly split off [500000, 2986883, 4505215].

## Build 84 (26 Nov 2026)

Built on build 83a.

- **Engine cores.** The C++ engine shares its fare searches over the computer's cores by default; it asks the computer how many (all of them up to 4, then half the logical cores, at most 8). A game comes out the same to the cent on any number of cores. Settings page: an *Engine cores* box with *Use one core* / *Use all cores* and *Compare one core with all cores*, which times the next 30 days of the game on a copy; Utilities menu: *Compare cores*. `ASIM_THREADS` still overrules the page. `tools/engine_check.py` checks the library on one core and on all cores. New `lib/libasim.so` and `lib/asim.dll`: on Windows run `python tools\engine_check.py` once; if it reports a difference, choose *Use one core*. HIW 19.1.

1631 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 83a (26 Nov 2026)

Built on build 83.

- **The engine is faster again on large games.** The same game to the cent; against build 83's engine about 1.65 to 1.75 times faster on the clock (a 346-aircraft 1960 game: one month in 7.3 s instead of 12 s; a 900-day 1946 game in 33 s instead of 58 s). Small games gain little. New `lib/libasim.so` and `lib/asim.dll`: on Windows run `python tools\engine_check.py` once.

1626 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 83 (26 Nov 2026)

Built on build 82.

- **Autopilot can weigh market share.** A new Choose setting, *share* (0 to 1, default 0): a route is worth its profit plus share times its revenue when aircraft are bought, placed and judged (Choose, Route every idle aircraft, Improve routes, Trim losers), so an airline adds departures where they win travellers even at a small loss. Share 0 plays as before. Goal-test round 214: share 0.2 lowers margins by a few points and leaves load factors at 95-99%. HIW 11.8.
- **Other Airlines in the regulated years, for experiments.** *OtherAirlines.RegulatedGiveWay* (1: seat for seat, as before; 0: it keeps its historical seats) and *RegulatedRace* with *RaceLoadFactor* and *RaceMax* (it adds departures where its seats were full). Off by default. Goal-test round 213. HIW 14, CONFIG.
- **Dashboard (to-dos 462-465).** In a Map panel the routes table folds behind a *Routes table* button (462). The routes table has *Load factor last month* for your own routes; other airlines' boxes are empty, with a note, since theirs are not public (463). *Fit window* in a panel fits the panel, and panels have *Taller* and *Shorter* (464). A panel in use is not redrawn while the clock runs, so the Region list no longer jumps back to World (465). HIW 7.10, 7.11.
- **Data files written in one step (to-do 466).** The data sources, fuel price and airline pay files are written to a temporary file and then renamed, so a reader never sees a half-written file; the tests that change the sources file use a copy of their own. Four test processes on a network share had read it empty.
- **A faster engine.** The C++ engine plays the same games about 1.4 to 1.55 times faster, and carries share and the regulated-years settings. New `lib/libasim.so` and `lib/asim.dll`: on Windows run `python tools\engine_check.py` once.

1626 tests pass on two cores and in one process (pypy3). Baselines unchanged.

## Build 82 (25 Nov 2026)

Built on build 81.

- **The engine's memory in long games.** The C++ engine kept every month's route-estimate answers and Other Airlines' figures for the whole game, so a 25-year game grew to several gigabytes and could be stopped by the system (goal-test round 210: 7 GB by 1971). It now drops them when the month or year turns: a 1946 game of four airlines played to 1970 peaks at 487 MB instead of 4,711 MB. The game plays exactly as before. New `lib/libasim.so` and `lib/asim.dll`: on Windows run `python tools\engine_check.py` once.
- **Which engine plays, on every page.** The top bar names it beside the build: *C++ engine* or *Python*; the pointer on it says why. The Game Admin sees the Settings page, with its Engine card, in every way to play (in build 81 only in the Analytical Tool). HIW 10.10, 19.1.
- **Flow mode's month is "a little faster, coarser".** The Game page's period choice no longer says "optimized for speed": measured on June 1960 with 383 aircraft, by the month is 10% to 25% faster than by the week, in the engine (9 s against 12 s) and in Python (33 s against 44 s). HIW 17.

1625 tests pass on two cores and in one process (pypy3). Baselines unchanged.


## Build 81 (24 Nov 2026)

Built on build 80. To-dos 452, 455 and 457, and the documents rewritten as explanations.

- **The C++ engine plays the days** (to-do 452). With the library for your computer in the `lib` folder (`libasim.so` for Linux and WSL, `asim.dll` for Windows), the days are played by the C++ engine and the pages are drawn by Python as before: the same game to the cent, the clock 10 to 16 times faster in four test games. Settings page, **Engine**: which engine plays and why, and a button to change it. A game with a rule the engine does not play (Regional, Debug and a few others) plays in Python. `tools/engine_check.py` checks a library against four kept games; on Windows run `python tools\engine_check.py` once, as `asim.dll` is new. HIW 19.1.
- **Day by day everywhere.** A new game plays one day at a time in one process, in Python as in the engine. The weekly split by airline stays on the Game page and is off in new games; a game saved with it on keeps it on while Python plays it. New Flow games share travellers day by day's way too, as Flow mode follows the same switch.
- **Kept answers** (to-do 455). The engine keeps a route estimate's answer while nothing it rests on has changed; the answers are exactly the same, and games that search many routes run up to 1.9 times faster.
- **Empty seats in route estimates** (to-do 457). New setting `Pricing.EmptySeatsMemory`: `month` (new games: worked out afresh on the 1st of each month), `day`, or `routes` (as before; games saved by older builds).
- **Map, Flows and traveller paths** in Flow mode show the last period also when the engine settled it.
- **The documents are explanations, not a change log.** How it works (135 to 104 pages), Business rules (29 to 18 pages), the First years guide and the AI companion's briefing are rewritten in the present tense, with no build numbers, to-do numbers or dates in their text; what changed and when is only here. How it works sections 7 and 10 are renumbered (7.1-7.16, 10.1-10.23); section 11 keeps its numbers. The Claude Docs are no longer kept; the .md and PDF files are the masters.

1625 tests pass on two cores and in one process (pypy3). Baselines unchanged: the tests keep the weekly split on and play in Python, so the figures quoted above ([500000, 6198318, 6725032]) are weekly-split figures; a new game now plays day by day.


## Build 80 (24 Nov 2026)

Built on build 79. To-do 460.

- **Crew and maintenance costs follow airline pay in history** (to-do 460). 70% of the non-fuel part of each type's hourly cost (*Economy.LaborShare*) now moves with the wages and salaries per full-time employee of US air transportation (new data/labor_cost.json, 1948-2025, from the US Bureau of Economic Analysis through FRED); the rest moves with the consumer price index. Pay outran prices until 1978 and fell behind them afterwards, so old types grow dearer to fly before deregulation and every type cheaper after it. Every airline is told each 1 January how pay moved. *Economy.LaborCosts* `cpi` keeps the build 79 rule; games saved before build 80 keep it (HIW section 20; CONFIG).
- **Updating airline pay.** The Settings page has a second section, *Historical data: airline pay*, with *Check links*, *Update airline pay* and a box for each link, as for fuel. `tools/update_airline_pay.py` does the same from the command line.

1611 tests pass on two cores and in one process (pypy3). Baselines unchanged ([500000, 6198318, 6725032]): pay before 1948 follows prices, and the test games end in 1948.


Built on build 78. To-dos 458 and 459.

- **Fuel follows its price in history, from 1946** (to-do 458). Each type's hourly cost has a fuel part, its fuel burn per block hour (new `FuelGPH` and `Fuel` in data/aircraft.json) times the year's price of fuel (new data/fuel_price.json, from the US Energy Information Administration). The rest still follows the consumer price index. Every airline is told each 1 January what fuel costs and how much it changed. Other Airlines' costs follow the same rule. *Economy.FuelPrices* `cpi` keeps the old rule for comparison (HIW section 20; CONFIG).
- **Updating the fuel prices** (to-do 459). The Settings page (Utilities) has a section *Historical data: fuel prices*: the three EIA tables with their addresses, *Check links*, *Update fuel prices* and, for the Game Admin, a box to change each address. `tools/update_fuel_prices.py` does the same from the command line. HIW section 20 says how to do it by hand.

1600 tests pass on two cores and in one process (pypy3). New baselines, since fuel now follows history from 1946: the 3-year game [500000, 6198318, 6725032] (was [500000, 6747923, 6163228]); with the weekly split off [500000, 6574786, 6536359] (was [500000, 6465573, 6234370]); with taxes [500000, 5150729, 5911367] (was [500000, 5412949, 5507500]).


Built on build 77. To-dos 456 and 454.

- **Other Airlines competes with realistic costs and prices** (to-do 456). After deregulation Other Airlines' fare is the cost of the aircraft a real airline would choose for each pair, plus 5%. It picks among the types this game has on sale: the one whose cost per traveller plus the travellers' cost of waiting for a flight is least, each aircraft flying 7 hours a day. Until now its cost was a 747 on every pair, 10 hours a day. It also no longer gives way: it offers the seats its market would fill whatever the game's airlines fly, so they must match its fare to fill their aircraft. Settings *OtherAirlines.CostRule* (`realistic`, or `ideal` as in builds 76-77), *GiveWay* (0; 1 as in builds 76-77), *BlockHoursPerDay* (7), *MinFlightsPerWeek* (1) (HIW 14, BR, CONFIG). In round 203 (1976 to 1991, four airlines on Autopilot) the airlines' margin was 2% to 20% from 1980 instead of 31% to 43%. Their fleet held at about 50 aircraft instead of growing to 185, and their net worth at the end of 1991 was $1.2 billion instead of $7.6 billion. Rounds 199 to 202 found the cause: the game's airlines cost about what Other Airlines did per traveller, but sold far above its fare because it gave way.
- **Other Airlines' cost per 25-mile band** (to-do 454, from the C/C++ port's thread). It is worked out at the middle of each 25-mile band of distance, so it no longer depends on which city pair asks first, and a loaded game plays on as the game would have.

1586 tests pass on two cores and in one process (pypy3). Baselines unchanged ([500000, 6747923, 6163228]): the 3-year test games end before deregulation.

## Build 77 (23 Nov 2026)

Built on build 76. To-do 453, made in the C/C++ port's thread (to-do 452, step 0).

- **The game's own mathematics** (to-do 453). exp, log, powers, sine, cosine, arcsine and the random bell curve are worked out by the game itself (airlinesim/xmath.py, with + − × ÷ and square roots only), lists are added plainly, and loops over sets run in sorted order. The same game now gives the same result to the cent under CPython and PyPy, on every computer and in every run (checked day by day over 912 days); Flow mode numbers its offers, so it too repeats exactly. Against build 76 a game differs in the last digits from its first month, so now and then a decision differs. It costs time: about 12% day by day and 30% in Flow by the month, in CPython (HIW 19).
- **Optional fast library for Flow mode.** The Flow solve can run in a small C++ library that makes up that time (Flow by the month 62 s against 60 s in build 76 and 79 s without it). It is not in the zip: `sudo apt install g++`, then `python3 tools/build_native.py` (README, INSTALL, TOOLS). The game checks it at start and gives the same results with or without it.
- **tools/day_digest.py**: a fingerprint of the whole game after every day, to compare two Pythons, the library or the C++ game (TOOLS).
- **Flow mode rebooking** never rebooks more travellers than were turned away (a last-digit excess the new mathematics showed).
- Other Airlines' load factor corrected in HIW 14 and the build 76 entry: 77% to 85% in round 199, not about 70%.

1577 tests pass on four cores and in one process (pypy3). Baselines unchanged ([500000, 6747923, 6163228]).

## Build 76 (23 Nov 2026)

Built on build 75z. To-dos 442 to 448, from the 100-year game.

- **City people and income from history** (to-do 442). Every airport's people come from the UN's *World Urbanization Prospects 2018*, every 5 years from 1950 to 2035, and its income from the *Maddison Project Database 2023*, every year from 1946 to 2022, relative to the USA of the same year; 110 airports have UN people and 119 Maddison income, the rest keep their earlier series and say so (PopSource, IncomeSource). After the data ends a city's growth fades, halving every 15 years, its income relative to the USA is held, and the USA grows 2% per year. In 1980 Tokyo has 28.7 million people where it had 20.6 million, and by 2046 35 million where it had 75.8 million. Tool: tools/city_data_442.py (HIW 18, BR Demand).
- **Border factors** (to-do 446). Demand between regions is scaled by a factor for each flow, fitted so the game's demand on the flow stands to history as North American domestic demand does: 1950 to 1978 from the traffic table Other Airlines uses, 1985 to 2018 from the World Bank's passengers carried by region (ICAO), held after 2018. Without it the game's demand between continents was 10 to 20 times history. North America-Europe is 0.033 in 1950, 0.118 in 1978 and 0.195 in 2018. Setting Demand.BorderFactors; tool tools/border_factors_446.py (HIW 18, BR Demand).
- **Other Airlines follows the market after 1978** (to-do 444). From deregulation it sells at the cost of the cheapest aircraft that can fly the pair at a 70% load factor plus 5%, and offers the seats that carry the travellers at that fare, phased in over five years. *OtherAirlines.Response* "history" keeps the old rule. In a 1976-1992 test the airlines' margin fell from 77% to about 34% and their net worth at the end of 1991 from $144 billion to $9.0 billion (HIW 14).
- **Other Airlines' seats follow its sales** (to-do 447). Each month its seats on a pair are what it sold there the month before over 70%, never more than the market at its fare would fill and never less than 10% of it; in tests it fills 77% to 85% of them (HIW 14). The results are shown in every test report.
- **Other Airlines in the reports** (to-do 445). Reports, Other Airlines has a second table, *Other Airlines year by year (estimates)*: its travellers, passenger-miles, load factor, fare, revenue, profit and margin beside the game's airlines, with its seats and money labelled as estimates (HIW 14).
- **Chart scales** (to-do 443). The History report and the Compare page's money charts can show a linear or log scale, in each year's dollars or in 1946 dollars.
- **Real-world data chapter** (to-do 448). HIW section 18 says which parts of the model come from history, from which sources, what the game does between and after the data, and step by step how a keeper brings the data up to date.
- **"Per" for rates** (to-do 441). Every page, message and document now says "profit per month", "seats per week" and so on, never "profit a month". The /api's field names (such as profit_a_month) are unchanged.
- **Faster policy reading.** The order names of a policy are worked out once instead of every time it is read: a 3-year game in one process takes 141 s instead of 200 s, with the same results to the cent.

1575 tests pass on four cores and in one process. New baselines (the new city data and the border factors change every game): [500000, 6747923, 6163228] (build 75z [500000, 8717434, 7887250]).

## Build 75z (22 Nov 2026)

Built on build 75y. To-dos 430 to 438 (Richard, 20 to 22 Nov 2026; the first: "I would like to be able to resize the Map view for larger or smaller screens").

- **Map size on the screen.** The Map page has *− Smaller*, *+ Larger*, *Fit window* and *Standard* buttons under the zoom buttons, with a line saying the size now. *Fit window* makes the map as large as the window shows it whole, and follows the window when it changes size; *Standard* is the 1,100 pixels of before. The choice is kept in the browser and holds through zooming, panning and redraws.
- **The Dashboard** (to-do 431, Richard 20 Nov 2026). A new page of panels, each a page or report of the game drawn small; it starts with the Map, Net worth history and All airlines. Panels are added, removed, moved, widened and resized, and their own settings changed, while the clock runs, without stopping it. All panels are drawn again together every N seconds (2 by default) or every game day, week, month, year or settling.
- **One process by the week too** (Richard 21 Nov 2026, goal-test rounds 170 and 172). In Flow mode the airlines' policies run in one process by default whatever the period; the Game page's first choice reads *the default (in one process, optimized for speed)*, and *as the weekly split* is still a choice (HIW 10.45).
- **Improve routes every 3 months once the fleet is full** (Richard 21 Nov 2026, goal-test rounds 173 to 176). Once an airline's fleet is at its limit, Improve routes acts on the 1st of January, April, July and October only; about 19% faster over four games to 1955, net worth about the same (HIW 10.45, 11.12).
- **Swappable methods** (to-do 433, Richard 21 Nov 2026). Important tasks are slots of named methods (airlinesim/methods.py): how Expand by range scores an airport, how a policy grows a line of stops, and the fewest-stop path between far airports. A comparison changes one name, on the order's setting or in the config's *Methods* (HIW 10.46, DESIGN 12).
- **Expand by range rank=hub** (to-do 432, Richard's connectivity matrix). Buys the best-connected airport within reach, by the leading eigenvector of the market-weighted connectivity matrix at the airline's reach; rank=hub_profit weighs the profit ranking by it (HIW 10.46, 11.4).
- **Same-day rebooking in Flow mode** (to-do 435, Richard 22 Nov 2026, goal-test rounds 183 and 187). Travellers a full flight turns away now take the seats left free on the pair's nonstop flights of any airline, as day by day has since build 74c. The game in which Computer 3 collapsed ($3.3M in 1953) now gives it $109.2M (day by day $136.5M); over six fresh seeds Flow mode by the month ends 1952 a median 0.8% below day by day, against 28% below without it (HIW 10.47).
- **The Map's circles on 1946's scale** (to-do 436, Richard 22 Nov 2026). The grey circles take the largest market of 1946 as their standard whatever year the game starts in, so a game started in 1970 shows a grown world (New York's circle about 1.5 times as wide as in 1946); before, every game's first map looked alike. *Map.CircleSize* on the Settings page (1) makes every circle wider or narrower, from 0.25 to 4 (HIW 10.48).
- **Route outlook: types no longer on sale** (to-do 437, Richard 22 Nov 2026, his 1970 save). The outlook's *Most profitable number of aircraft* and *Aircraft to add* now count a type wherever its range covers the route, on sale or not; five B737-100s (sold 1968-1969) on New York-Chicago read "B737-100 cannot fly every leg" and now read 9 at $1,898,762 per month, 4 to add, with a note that no more can be ordered. Best share gives an empty route the airline's own type that does best on it even when that type is no longer on sale (HIW 10.49).
- **Route studies for every type** (to-do 438, Richard 22 Nov 2026). The route study's *Type* box offers every type of the game. A type the airline owns is studied whether or not it is still on sale (Richard's B737-100s), and *Create* on its rows makes the route; for a type it can neither order now nor owns, the game says why and asks before buying (HIW 10.50).
- **Guide: do not be the last airline to a region** (to-do 434, Richard 22 Nov 2026, goal-test round 182). With two slots at each airport, the first two airlines across the Atlantic can take every European airport; the Guide's goal 2 now says so and advises claiming a region early.

1558 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75y (20 Nov 2026)

Built on build 75x. Goal-test round 168, for Richard's priority 2-d (speed).

- **Faster route estimates.** When an estimate counts the passengers who would change plane to or from the airline's other routes, the game now works out its index of routes once for the whole count instead of again for many of the markets it tries. The results are the same to the last aircraft and route (a 1946 to 1962 game by the month played the same, year by year); the game is about 12% faster over the whole game and about 27 to 30% faster in 1960 and 1961.

1533 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75x (20 Nov 2026)

Built on build 75w. Goal-test round 167.

- **Flow by the month: fare advances fixed.** Each departure is now paid its leg's fares less handling as it flies, as the rules say; the game had taken off the whole cost, so only about 40% of the fares were advanced and airlines fell below zero late in the month in their growth years, when Rescue cancelled orders and sold aircraft (HIW 10.44).
- **Decisions as the period suggests.** The Game page's *Decisions in Flow mode* has this as its first choice and default, beside *in one process* and *as the weekly split*; the /api's *flow_mode* takes *decisions* (HIW 10.44).

1532 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75w (20 Nov 2026)

Built on build 75v. Richard's choice of 20 Nov 2026 for a fast game (2-d).

- **The month, optimized for speed.** With Flow mode settled by the month, the airlines now decide in one process by default; by the week they stay as the weekly split, so weekly games are unchanged. A choice on the Game page still holds. The Game page's period reads *month (optimized for speed)*, and How it works says so (HIW 10.43, 17).
- **Flow arrows easier to read.** The two lines of a leg are further apart, and each arrowhead sits a third of the way along its arrow, so a leg's two heads face each other, each pointing at the other's first airport.
- **Filters for flows.** *Show* keeps only the busiest 200, 100, 50, 20 or 10 arrows (the rest counted above the map); *at* keeps only the legs from or to one airport. They join the map's airline, *Aircraft*, region and zoom choices (HIW 10.43).

1531 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75v (20 Nov 2026)

Built on build 75u. Richard's priority of 20 Nov 2026 (2-c): the map as a two-way network graph drawn from the flow model's results.

- **Flows on the Map.** The Map's settings have *Flows* and *by*. Each direction of each leg gets its own arrow, side by side with the other way, as wide as its travellers per week, with an arrowhead in the middle showing the way. The numbers come from the coming month as the flow model solves it now (in any game), the period Flow mode settled last, or last month as flown. *By airport pair* adds up the routes between two airports; *by route* gives each route its own arrows, in its airline's colour with its symbol. The routes are drawn faint underneath. Hovering gives travellers, seats, how full, and the other way; a table under the map lists the arrows with a key of widths. /api/page/map gives the same facts (HIW 10.42).

**What to look for.** On the Map choose *Flows: the flow model, the coming month*, *by airport pair*, zoom to a busy region (USA lower 48 or Europe) and press *Draw map*.

1525 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75u (20 Nov 2026)

Built on build 75t. Richard's priority of 20 Nov 2026 (2-d, speed); the speed profile design/2026-11-20\_speed\_profile\_build\_75t.

- **Flow mode by the month works:** fares are paid as departures fly and settled at the month's end, so cash no longer falls below zero for weeks and Rescue no longer sells aircraft; under the weekly split a month takes each week's shares (HIW 10.41).
- **Faster by the month:** estimates try two fares instead of five. Goal test round 166: within 4.3% (median) of weekly settling; about 8% faster with decisions as the split, a third faster with decisions in one process.

1518 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75t (20 Nov 2026)

Built on build 75s. Richard's priority of 20 Nov 2026: a game to share with friends.

- **Play days, weeks, months or years.** The box beside the clock buttons takes a number and a unit; months and years are calendar ones, to the same day of the month. Its button reads *Play*, and the /api's *advance* takes the field *unit* (HIW 10.40).

1513 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75s (20 Nov 2026)

Built on build 75r. Richard's report of 20 Nov 2026.

- **Replace an aircraft and choose the new one's route in one order.** The Fleet page's order form takes *To replace* and *Route on delivery* together: the new aircraft joins the route chosen (the old one's or another) and the old one is sold; with no route it takes the old one's (HIW 10.39).
- **A replacement takes its place the day it arrives,** so the clock no longer stops with *delivered with no route*; one given a route by hand first keeps it, and the old aircraft is still sold (until now it stayed in the fleet).

1510 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75r (20 Nov 2026)

Built on build 75q. Richard's request of 20 Nov 2026.

- **Buttons stay on their page.** *Create* in a route study leaves the study where it was (it went to the Routes page). The alert lines' *OK*, *Not now* and *Buy a route study*, the top bar's buttons on a page with its own address (Reports, Routes considered), and buttons that jumped to their part of a page now all leave you where you were (HIW 10.38).

1506 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75q (19 Nov 2026)

Built on build 75p. Richard's request of 19 Nov 2026.

- **What a type is.** Resting the pointer on an aircraft type on the Game page, in mid-game too, shows its years on sale, role, range, speed, capacity and useful life, and its costs at this year's prices: new price, a flying hour, a departure, ownership per month (HIW 10.8).
- The AI companion's briefing brought up to date (ways to play, start date, estimates, trips, Flow traces, pages keeping their place).

1505 tests pass on four cores and in one process. Baselines unchanged: [500000, 8717434, 7887250].

## Build 75p (19 Nov 2026)

Built on build 75o. Richard's questions of 19 Nov 2026 about Classic.

- **Classic's own start date.** Classic's *Start a new game* form has the *Start date* box. A Classic game started after 1946 gets the Enhanced Game's later start (five era aircraft each and the price of one more in cash; 1960: five Viscounts) with Classic's rules: by hand, taxes off, Other Airlines at half strength (to-do 427, HIW 10.9).
- **Clearer policy note.** After a switch to Classic, a game in progress that has policy orders now says *The game in progress keeps its policy orders (Player 1: Coverage) ... A new Classic game starts without them: you fly by hand.* It said *This game uses policy orders*, which read as if the next Classic game would too (to-do 426, HIW 15).
- **Link to Start new game.** The top bar's *Start a new game...* is renamed *Link to Start new game*: it only goes to the Game page's new-game form, whose button *Start new game with the players above* starts the game (Richard, HIW 1).

- **Every estimate tries several fares.** Try a route, the Route outlook, the policies and the computers value a route at the fares set from its seats and at 0.8 to 1.3 × the usual fare, and keep the best. One Viscount on New York-Chicago in Richard's 1960 game was estimated at -$238,917 per month at 1.5 × the fare against Other Airlines' 568 flights; it makes $109,015 at 0.9 ×. Try a route has a *Fare* column (to-do 428, HIW 10.37).
- **The fleet share in groups.** The Route outlook's *Best share of your fleet* gives a route several aircraft at once when one alone would lose but several pay; New York-Chicago with five Viscounts showed 0 and ▼ beside a most profitable number of 9, and now shows 5 (to-do 429, HIW 10.37).
- **Pages reopen where you left them.** Every page, and the Aircraft details window for every aircraft, opens where it was last scrolled (Richard, HIW 10.37).

**What to look for.** Choose Classic under Utilities, Way to play; on the Game page type 1960-01-01 in Start date and press Start new game.

1504 tests pass on four cores and in one process. New baselines: [500000, 8717434, 7887250] (was [500000, 6727604, 6972748]); with the weekly split off [500000, 7513503, 8617031]; with Other Airlines at strength 0 and the build 59 presets [500000, 7910219, 8254058]; with taxes on [500000, 6006267, 6072744] (was [500000, 5215555, 4219517]). The game page change and the start date leave them unchanged; the fare search moves them.

## Build 75o (19 Nov 2026)

Built on build 75n. Richard's answers of 19 Nov 2026 to goal-test round 162.

- **No airport twice on one trip.** A connecting passenger now flies on from the hub only on a flight that does not go back through the airport the trip began at, and that keeps the whole trip within 1.5 × the nonstop miles. Before, a traveller from Detroit to Seattle could change at New York onto New York-Boston-Detroit-Seattle. The rule holds day by day, under the weekly split, in Flow mode and in the estimates (to-do 424, Richard: "No one-way trip by a passenger should ever visit the same airport more than once", BR, HIW 5.3).
- **Traces of a full week.** When the last Flow period was shorter than a week (a month's last days), Traveller traces and the Map's traveller paths show the last full week, and say so (to-do 425, Richard, HIW 17).
- The traveller paths table lists at most three ways per itinerary and says how many more there are (round 162).

1494 tests pass on four cores and in one process. New baselines: [500000, 6727604, 6972748] (was [500000, 6686969, 6837438]); with the weekly split off [500000, 6966182, 7322033]; with Other Airlines at strength 0 and the build 59 presets [500000, 7030502, 7051097]; with taxes on unchanged, [500000, 5215555, 4219517].

## Build 75n (19 Nov 2026)

Built on build 75m. Richard's request of 19 Nov 2026.

- **Traveller paths on the Map.** In Flow mode the Map's settings have *Traveller paths on*, which lists every leg the last period flew. Choosing one draws the travellers who rode that leg, from the airport where they started to the one where they were going, through every airport on the way. Each line is everyone who took that itinerary, and its width grows with them. A square marks the start and an arrowhead the destination. The line is solid for a nonstop trip, long dashes for a through trip and dots for a change of plane. The traced leg is a dashed line on a light band, labelled with its travellers, and the other routes are drawn faint. A table under the map lists the paths with their travellers, share and legs flown. Reports, *Traveller traces (Flow mode)* has *Draw their paths on the Map* under a leg's table, which opens the Map zoomed to those airports (to-do 423, Richard, HIW 17).

**What to look for.** Switch the Game page's *How passengers are settled* to the flow model and play a week. On the Map, choose a busy leg of a hub under *Traveller paths on* and press *Draw map*.

1490 tests pass on four cores and in one process. Baselines unchanged: [500000, 6686969, 6837438].

## Build 75m (19 Nov 2026)

Built on build 75l. Richard's requests of 19 Nov 2026, and goal-test rounds 158-160 (the road trip and gas stops).

- **Gas stops.** Expand by range has a new setting, *gas\_stops=N* (0, off, by default). It buys the stops on the way to a remote airport you hold, for the type that would serve that airport best for its price: Gander lets a DC-4 fly New York to London, and later Keflavik or the Azores let a Viscount reach Europe. It waits while an airport within reach still has a new route that pays back its rights within 24 months, so Los Angeles comes before Gander. The Coverage policy now writes gas\_stops=2 (Richard: "Without gas stops, Coverage cannot fulfill its mission"). The decision log names the stop, the type and the airport it opens (Richard, HIW 11.4 and 11.32).
- **Aircraft window.** It shows the price paid beside the sale value now, and the day ordered and the day delivered beside the age. An aircraft of the starting fleet says nothing was paid for it. An aircraft delivered before this build has no order day recorded, and the window says so (to-do 421, Richard, HIW 2.7).
- **How a type performs.** The same window has a section *How a (type) performs*: role (short or long haul), range, speed, capacity, the new price now, the years on sale and the wait for delivery, useful life and the years left, and the costs of a flying hour, a departure, ownership and handling. A small table gives a 500-mile leg and a full-range leg. *This aircraft's results* gives its last month and last 12 months (to-do 422, Richard, HIW 2.7).
- **The guide** has a new section, *Goals and the orders that reach them*: eight goals, such as getting a gas stop or keeping more cash, each with the policy lines to paste and what the decision log says (Richard).
- **Stopping and going on (the road trip).**
  - Monthly saves are kept by when they were saved, so a new game's saves are no longer deleted in favour of the last game's.
  - *Utilities, Save and quit* saves the game and stops the program.
  - After a restart, the Way to play page offers the game saved last, and since round 160 lists every save to choose from.
  - A second launch opens the copy already running.
  - The aircraft types ticked for new games and the last year are kept between runs (Richard, HIW 10.3).
- **Smaller fixes.**
  - The header link *Start a new game...* no longer leaves the page saying *working*.
  - Stop, or the end of a run, now sends a button held in the *clock must stop* box.
  - The new-game question is asked once.
  - *Aircraft types for this game* has a *Tick: All* button after the clock has moved.
  - The Flow mode box reads *day by day (discrete time steps)* (Richard, HIW 17).

1485 tests pass on four cores and in one process. Baselines unchanged: [500000, 6686969, 6837438], with the weekly split off [500000, 7238040, 6725105], with taxes on [500000, 5215555, 4219517].

## Build 75l (18 Nov 2026)

Built on build 75k. Richard's requests of 17 and 18 Nov 2026, and goal-test rounds 146-153.

- Until a way to play is chosen (Classic, Enhanced Game or Analytical Tool), the box of clock buttons is greyed, with a note *Not yet: choose a way to play first*; a clock button or key pressed then is refused with that answer, and the page links keep the question (to-do 415, Richard, HIW 15).
- When the Route outlook's box names one type (*DC-3*), every column counts that type only: Best share, Most aircraft still in profit and One more aircraft adds a month for DC-3s, and a route flown by other types says those are not worked out. In Richard's August 1946 game CHI-NYC showed *one would add $129,435*, a DC-4's figure, beside $34,718 with 1 DC-3 (to-do 416, Richard, HIW 10.1).
- Every route study bought is kept: Reports, Routes considered lists them (*Your route studies*), with the date bought, the type filter, the routes ranked and the cost, and *Show* opens one (to-do 417, Richard, HIW 10.15).
- Expand by range's airport limit (max\_airports, per\_aircraft) counts only usable airports: ones whose rights are in force, whether or not a route uses them. Bought airports still waiting for their rights no longer count, and the message names them. In a shuffled world a Computer airline had stalled nine months on airports it could not use yet (to-do 418, Richard's option A; goal-test rounds 149-151). The shared test save's cash moves to [500000, 182277, 421230].
- A route asked for today (by hand, or with *Create* on Best new routes or a route study) is a row of *Your routes*, marked *⏳ waiting*, with Cancel, until it is made at the end of the day; asking again for its name says where it is. Richard could not find the BOS-LAX his route study had queued (to-do 419, Richard, HIW 10.14).
- Routes are named with their airports on every page and in messages and the decision log: *R0117 (BOS-LAX)*, *R0003 Windy (ATL-CHI)*. A name that is the id or the airports is not repeated, and one that ends with the airports gives them once. The Map's labels beside the lines stay short, with the full name as a tooltip (to-do 420, Richard; goal-test round 153, HIW 10.14).
- With *affordable\_only* on, when no type cash can pay for adds money, Spend's decision-log line names the best type left out for its price, instead of saying that no type had a route adding more than $0 (goal-test round 152, HIW 11.8).
- The guide's *Which ready-made policy does best?* adds the three region-shuffled worlds: Computer best on average but the most variable, Autopilot never below $24.0M (goal-test rounds 146-150).

1468 tests pass on four cores and in one process. Baselines unchanged: [500000, 6686969, 6837438], with the weekly split off [500000, 7238040, 6725105], with taxes on [500000, 5215555, 4219517].

## Build 75k (17 Nov 2026)

Built on build 75j. Richard's requests of 17 Nov 2026.

- The Route outlook's yellow rows (more of your aircraft than the best share) now carry a downward arrowhead and the type that could leave, as *3 ▼ DC-3*, instead of an upward one. For each type you own, the route where one more aircraft of that type would add the most projected profit is green, its count carrying an upward arrowhead and the type, as *2 ▲ DC-3*, and a new column, *One more aircraft adds a month*, gives on every row what one more aircraft of the row's type would add, plus or minus (Richard). So a DC-3 can move from a ▼ DC-3 row to the ▲ DC-3 row. A yellow row whose best share is 0 now says the aircraft there adds less than one would on the green row, instead of only "0: one would add $33,239 per month" (to-do 411, Richard, HIW 10.1).
- A month's wall-clock time (top bar, and the log's CLOCK line) counts from the first clock button pressed on the 1st, not from when the game reached the 1st: in the flow game Richard saw 31.4 s for a month that played in 4 to 5 s, as the clock had sat stopped on 1 September (to-do 413, Richard, HIW 1.4).
- Best new routes (Reports, Routes considered), and the route study with Route advice off, take a *Type* box: every type, as before, or one type such as *DC-3 only*, ranked and valued for that type alone, for aircraft you want to move (to-do 414, Richard, HIW 7 and 10.15).
- The guide (*Your first years with policies*) has a new section, *Which ready-made policy does best?*, with one graph of the average net worth of the Computer, Coverage and Autopilot presets from 1946 to 1951 (eight airlines each, two fresh worlds, fares re-priced), and a table. Computer ended at $58.5M, Coverage $35.9M, Autopilot $33.9M (to-do 412, Richard; goal-test round 145).

1457 tests pass on four cores and in one process. Baselines unchanged: [500000, 6686969, 6837438], with the weekly split off [500000, 7238040, 6725105], with taxes on [500000, 5215555, 4219517].

## Build 75j (16 Nov 2026)

Built on build 75i (flow). Richard's yes to to-do 410, after goal-test round 142.

- While the airline as a whole lost money over its last three months (all three with flights), Serve opens no new route, orders no aircraft for one and adds no milk-run stop when the estimate says it loses money, whatever max_loss says. It goes on as before once the airline makes money again. The new Serve setting *stop_while_losing* (on by default) turns it off. In two worlds shuffled worldwide with all four airlines on the Coverage policy, the airlines ended 1951 1% better on the whole (+15% in one world, -3.5% in the other) (to-do 410, Richard, HIW 11.29).

1452 tests pass on four cores and in one process. Baselines unchanged: [500000, 6686969, 6837438], with the weekly split off [500000, 7238040, 6725105], with taxes on [500000, 5215555, 4219517].

## Build 75i, flow (16 Nov 2026)

Built on build 75h, with the flow thread's work since build 74 (Richard's choices of 11-12 Nov 2026). Only Flow mode changes; day by day plays as in build 75h.

- In Flow mode a traveller whose flight is full tries the other flights of the same departure round, as day by day; a flight of another day or round is no help (HIW 17).
- Under the weekly split (the default), Flow mode decides as the split does. Each airline's policy orders run in a process of their own, so an airline does not see what its rivals do that day. Each airline sells a pair from its share of the travellers as the period begins, and the travellers it turned away go to the pair's other airlines the next period. Before, the airline that moved second saw a rival's new route at once and undercut it, which split airlines never see (HIW 17).
- A flight with no seats in a class is no longer offered in that class in Flow mode (as day by day); its travellers were counted as turned away and handed to rivals.
- The flow model's second choices within a round are scaled by a fitted round factor, 0.5, measured on five test weeks from 1948 to 1955 as the factor that gives the passengers the game flew (0.53 pooled). In the Analytical Tool the Game page's box *How passengers are settled* shows *Decisions in Flow mode* (in one process, or as the weekly split, the default) and the *Round factor* (0 to 1) (Richard, 12 Nov).
- The Demand report's *No seat* in Flow mode counts first choices an offer could not carry, as day by day.
- Whole games, five clock seeds (600332 133132 357547 954194 507534), Flow mode with weekly policies against day by day: median net worth -3.6% in 1950 and -4.3% in 1955, the same leader in 5 of 5 games both years (build 74: +0.3% and -19.7%; leader 4 and 5 of 5).

1449 tests pass on four cores and in one process. Baselines unchanged: the 3-year game ends with [500000, 6686969, 6837438], with the weekly split off [500000, 7238040, 6725105], with taxes on [500000, 5215555, 4219517].

## Build 75h (16 Nov 2026)

Built on build 75g. From goal-test round 132.

- Spend no longer buys the other kind of aircraft when no type of the kind due is affordable or within about three months' reach; it saves up as before build 75g. In four games in worlds shuffled worldwide that step left the airlines worth $67M in 1951 against $114M on build 75f (to-do 408, HIW 10.36).

1439 tests pass on four cores and in one process. Baselines: the 3-year game ends as in build 75f, [500000, 6686969, 6837438] (75g: [500000, 6468185, 7132281]), with the weekly split off too; with taxes on [500000, 5215555, 4219517] (75f: [500000, 4980524, 4219517]; 75g: [500000, 4504087, 4602055]).

## Build 75g (16 Nov 2026)

Built on build 75f. Richard's requests from a shuffled-world game.

- Every airport carries its code on the Map's preview of a new world (before, only the 25 largest markets); codes that would overlap move to another side of their airport (HIW 10.36).
- A Reshuffle button beside Start new game deals the World box's kind of shuffle again with a new world seed.
- The note of how long the last month took to play sits at the right end of the status line's row, beside *Now* and the date (Richard).
- The Game Admin is in every way to play, Classic too (to-do 402, Richard). The Log page, which the Game Admin sees in Classic, lists every airline's actions taken (its decision log) with a Why? for each, and its log lines can be narrowed by kind and words and shown up to all at once. The Game Admin's Messages page shows every airline's messages.
- Routes made by hand without a name are named by their stops (LON-MUC) instead of their number (to-do 403). Best new routes leaves out pairs flown now in either direction, also in a route study bought earlier, and Create makes no second route for a pair.
- The Route outlook's Aircraft to add (minus: too many) column sorts the routes by aircraft to add or to take off (to-do 404).
- A list of more than 12 entries opens on the page with its scroll bar always shown (to-do 405).
- The route card's top row and a route's window name its cities: Route R1234 LON-PAR (London-Paris) (to-do 406).
- When Expand by range (rank=coverage) waits for aircraft to serve airports already held, the month's message says so and names them, instead of saying no airport was found (to-do 407).
- Spend (Mix wait=on) saves up only for a type that cash should reach within about three months, at the recent profit or the real growth of cash above the reserve if lower; otherwise it buys the best type of the kind due that cash allows, or saves for one within reach, or buys the other kind and owes the kind due (to-do 408, Richard, HIW 10.36; the last step was dropped in build 75h).
- While the World box says a shuffle, a line beside Start new game says so, since the box is kept from the last game started (to-do 409, Richard).

1439 tests pass on four cores and in one process. New baselines (to-do 408, Spend saves only for a type within reach): the 3-year game ends with cash [500000, 6468185, 7132281] (before: [500000, 6686969, 6837438]); with taxes on [500000, 4504087, 4602055] (before: [500000, 4980524, 4219517]); with the weekly split off [500000, 7537689, 7647417].

## Build 75f (15 Nov 2026)

Built on build 75e. From goal-test round 127.

- Near the end of a game, Choose ranks only the types that would be delivered before the end (to-do 398, HIW 10.35).

Baselines unchanged. 1421 tests.

## Build 75e (15 Nov 2026)

Built on build 75d. From the testing bots' round on build 75c.

- A policy does not order aircraft delivered after the game ends, nor buy rights usable after it ends; a player ordering by hand is told (to-do 395, HIW 10.34).
- A route change that the present route does not meet goes on by a repositioning flight from the route's start or end (to-do 393).
- The Game page's Inactive warning goes as soon as the Players table changes the Type (to-do 397).

Baselines unchanged. 1420 tests.

## Build 75d (15 Nov 2026)

Built on build 75c. From goal-test round 124 and a careful player's check of build 75c, and Richard's Route 19 question.

- Route idle shortlists only city pairs the idle aircraft can reach, so an aircraft no longer stands idle for years in a shuffled world (HIW 10.33).
- The order form keeps the last order's route on delivery.
- Deleting a route that an aircraft on order names says that aircraft will wait at home when delivered.
- Three buttons no longer make their page jump: the route card's buttons, the Route outlook's type and *Set the last year*.

Baselines unchanged. 1416 tests.

## Build 75c (15 Nov 2026)

Built on build 75b. Richard's request: no *Set* button for the route of an aircraft on order.

- The Fleet page's *On order* list sets an order's route on delivery as soon as it is chosen; the page keeps its place (HIW 10.32).

Baselines unchanged. 1412 tests.

## Build 75b (15 Nov 2026)

Built on build 75a. Richard's report: after the first choice of the month's landing rights, the sort options were gone and the list read in alphabetical order.

- The Airports page keeps the box *Airports for sale, sorted by* once a first choice is queued; it sorts the second-choice list and the table of airports for sale (HIW 10.31).
- The second-choice list shows each airport's rights price, market, growth and distance, as the Buy list does.
- A new sort, market (largest first), for the airports for sale and your airports.

Baselines unchanged. 1411 tests.

## Build 75a (14 Nov 2026)

Built on build 75. From the naive-bot testers' first network game (2 bots, Jan-Mar 1946).

* **The waiting page moves on (387):** with Take turns on, a page asks every 5 seconds whether the turn has moved on (the clock, or another airline's End my turn) and is drawn again, or offers *Show it* while you type. The bots had sat up to 14 minutes on a stale *still to move*. The top bar says who has ended a turn and how long ago; the queue of today's actions says *press End my turn*. HIW 10.30.
* **The host may end an away airline's turn:** *End its turn* in the Game page's *Network play* box (the bots asked for a turn timer or a host skip). HIW 10.30.
* 1407 tests pass on four cores and in one process; baselines unchanged.

## Build 75 (14 Nov 2026)

Built on build 74zb. Richard's go of 14 Nov 2026 for network play (to-do 386), so he can play a game against the naive-bot testers.

* **Network play (386):** `run.py --network` (with `--host 0.0.0.0` for other computers) makes every page ask for a join code. The host's code opens everything; each human airline's code, given out from the Game page's box *Network play* as a code or a link, opens a seat that plays only that airline. The setup and the clock buttons are the host's; with Take turns on, the clock moves when every airline has ended its turn. Each seat has its own status line, page choices and text size. A script sends the code in the header *X-AirlineSim-Seat*. HIW 10.29, BR (Network play), INSTALL section 5.
* 1403 tests pass on four cores and in one process; baselines unchanged.

## Build 74zb (14 Nov 2026)

Built on build 74za. Richard's requests of 14 Nov 2026.

* **Notes said once:** a note that repeated almost word for word down a table's cells is now written once, numbered, in a notes box, and the cell says *(see note N)* (resting the pointer on it shows the note). On the Routes page the Route outlook's notes (no fares to optimize, no number earns a profit, one would lose or add, flown once, not worked out) are in a box to the right of *Your routes*, just above the outlook. On the Fleet page the advice repeated in idle aircraft's Notes is in a box above *Your aircraft*. Each cell keeps its own figures. HIW 10.28.
* **Cash available on the top line:** the top bar's *Cash available* is now right of *Acting as* (Richard). HIW 1.2.
* **Aircraft without a route, linked:** in the alert line *N aircraft without a usable route*, each aircraft's id opens its window, where it can be put on a route (Richard). HIW 10.28.
* **Airports not for sale behind a button:** the Airports page's list of airports with every slot taken opens with *List airports not for sale* (Richard). HIW 10.28.
* 1385 tests pass on four cores and in one process; baselines unchanged.

## Build 74za (14 Nov 2026)

Built on build 74z. A bug Richard found in his game of 14 Nov 2026.

* **Best share and routes no type can fly:** an empty route beyond every type's range (his New York-Ponta Delgada, 2,563 miles) took his only DC-4 in the Route outlook's best share, so every DC-4 route showed 0. Such a route now takes no aircraft in the share, and its most aircraft still in profit is 0. The policy's Rebalance uses the same share. HIW 10.27.
* 1379 tests pass on four cores and in one process; baselines unchanged.

## Build 74z (14 Nov 2026)

Built on build 74y. Richard's requests of 14 Nov 2026.

* **A preview of the next game's world (384).** The Game page's World box has *See it on the Map*. It draws the world the World box and world seed would deal, with each airport's market (or population) circle at the start, the codes of the largest markets and a table of the twelve largest. The game in progress is not drawn. HIW 10.26.
* **A choice is taken once:** a pressed button greys out its form's buttons (an alert line's: the whole line), and a second press is not sent; buying the route study closes the idle-cash line, and a second study the same day is refused without charge (Richard). HIW 10.26.
* **Route study with rights still waiting (385):** Best new routes (and the route study) also ranks pairs with an airport whose landing rights are bought but not usable yet, with a Possible column (now, or from the day). HIW 10.26.
* 1378 tests pass on four cores and in one process; baselines unchanged.

## Build 74y (14 Nov 2026)

Built on build 74x. Richard's requests of 14 Nov 2026.

* **The market is people times income to the power 1.5 (383),** in proportion to the travellers an airport makes (the demand formula's IncomeElasticity); before, people times income. It sets the Map's circles, landing-rights prices, the Largest market home base, Expand rank=market and the rule of thumb. HIW 10.25, BR.
* **Map circles by market or population:** the Map form's *show size by* (market by default). HIW 10.25.
* **Pages keep their place** after every button and selection on every page (window scroll, table boxes, focus), not only after the clock and Map buttons (Richard: "please do NOT jump the pages around"). HIW 10.25.
* **Fleet table:** the Route column only as wide as it needs, the Note column the rest (Richard). HIW 10.25.
* 1368 tests pass on four cores and in one process; new baselines (the market): the 3-year game ends with cash [500000, 6686969, 6837438] (74x: [500000, 6556097, 6835159]); with taxes on [500000, 4980524, 4219517].

## Build 74x (14 Nov 2026)

Built on build 74w. Richard's answers of 14 Nov 2026 to the naive bots' multiplayer test, and one request.

* **Take turns (381).** With two or more human airlines, a Game page setting: each human airline presses End my turn (in the top bar, in place of the clock buttons), and the clock plays a day, a week, to the next 1st or 15th, or a month when all have. A clock stop for lost draft picks gives a turn only to the airlines that lost one. New module turns.py. HIW 10.24, BR.
* **Acting as another person's airline asks first (382),** and both airlines' messages note the switch. HIW 10.24.
* **Show all airports:** the tick box alone; the Show button beside it is gone (Richard).
* **Map legend button:** the Map's explanation of colours, symbols and lines opens under a Legend button beside the zoom buttons (Richard).
* **Wall-clock time of a month** at the bottom of the top bar's clock box, on every page (Richard).
* 1363 tests pass on four cores and in one process; baselines unchanged.

## Build 74w (14 Nov 2026)

Built on build 74v. Richard's request of 14 Nov 2026.

* **Players explanation beside the table.** On the Game page the explanation of the Players table (*Change a name, type or months...*) now stands to the right of the table instead of above it; on a narrow window it goes below. Its sentence on setting the game up again no longer reads "a change a change of policy at start".
* 1347 tests pass on four cores and in one process; baselines unchanged.

## Build 74v (14 Nov 2026)

Built on build 74u. From the naive bots' multiplayer test of build 74u (games with 2, 3 and 4 human airlines).

* **Each airline's own last search (379).** With two or more human airlines, each keeps its own remembered page searches (Try a route, Reports), so one player no longer sees another's last search. HIW 10.23.
* **Same-day factory ties by order of asking (380).** When the week's orders pass a type's monthly production, orders of the same day keep their month in the order they were queued, not by airline number. HIW 10.23 and section 2.
* Not built, waiting for Richard: 381 (optional Take turns setting) and 382 (ask before acting as another human's airline).
* 1345 tests pass on four cores and in one process; baselines unchanged.

## Build 74u (14 Nov 2026)

Built on build 74t. From goal-test round 120 (build 74t in two worldwide shuffles and two Regional games, to 1951).

* **A computer's first airport, only for late starters (376).** Build 74t made Expand by range (reach=affordable) buy the first airport after the home base within the range of the airline's own aircraft, from the first day of every game. In both Regional games North America then bought Detroit for its DC-3 instead of Los Angeles for a DC-4, ran short of cash on 2 July 1946, cancelled its DC-4 and had sold every aircraft by August 1948. The rule now applies only to an airline made active after the game's first month (the case the naive bot found). HIW 10.22, BR.
* 1342 tests pass on four cores and in one process; baselines unchanged.

## Build 74t (14 Nov 2026)

Built on build 74s. From the naive bots' round on build 74s, the last of the Route-advice-off series (4 wins in 8).

* **The set-up game (375).** Before day one the Game page's *This game* reads *set up now, not started*, and says the Start form's choices apply when Start is pressed. HIW 10.22.
* **Inactive airlines (376).** The Start form warns when an airline in the Players table is Inactive; a computer's first airport after its home base is one its own aircraft can reach. HIW 10.22, BR.
* **A rival on an order's route (377).** The day's messages and the On order row say when another airline begins flying a pair of the route an order joins on delivery. HIW 10.22.
* **The last months (378).** The route study ranks only types that would arrive in time; the idle-cash note stops when no order could pay, and after the game ends; the Routes page links to the study with advice off. HIW 10.22.
* 1341 tests pass on four cores and in one process; baselines unchanged.

## Build 74s (14 Nov 2026)

Built on build 74r. From the naive bots' round on build 74r.

* **Idle cash on every page (372).** After 3 idle months a line under the top bar offers a route study with its Buy button (or Best new routes, with advice on); Not now hides it until next month. HIW 10.21.
* **Selling an aircraft in the air (373).** The answer and the aircraft window say when the sale is made (when it lands, about when); the cash box gives sales still to come. HIW 10.21.
* **Re-pricing when a rival arrives (374).** A route is re-priced at the end of a day another airline begins flying one of its city pairs (Months above 0, computers included). The test games' results moved: the 3-year game ends with [500000, 6556097, 6835159] (was [500000, 6499255, 6770949]). HIW 10.21, BR.
* **Days box:** labelled, and its button reads *Play these days*.
* 1334 tests pass on four cores and in one process; new baselines (above).

## Build 74r (14 Nov 2026)

Built on build 74q. From the naive bots' round on build 74q.

* **A second choice in the draft (370).** The Airports page gives your turn in the month's draft, marks airports with one slot left, and lets you queue a second choice beside your pick on the 1st, bought only if the pick is full at your turn. HIW 10.20, BR.
* **Rights not bought.** The alert clears itself at the next month's draft. HIW 10.20.
* **Idle cash (371).** After 3 months with cash idle and nothing on order, the cash box says so and links to the route study (advice off) or Best new routes (advice on). The guide's *Keep the cash working* names the study. HIW 10.20.
* **Route outlook.** On a route that flies, Most aircraft still in profit, Most profitable number and Best share take each number of aircraft at the better of the route's fares now and Try a route's, so a new route's first day no longer reads *none earns a profit* beside a profitable count. Policies count as before. HIW 10.20.
* 1327 tests pass on four cores and in one process; baselines unchanged.

## Build 74q (14 Nov 2026)

Built on build 74p. From the naive bots' rounds on builds 74o and 74p.

* **Wait for landing rights (365).** The Airports page says when rights bought today become usable, the months of play that leaves, and the wait next month; the guide says to keep buying through about the end of 1947. HIW 10.19.
* **No useless rights.** Policies, and so the computers, buy no landing rights usable only after the game ends. The test games' cash is unchanged. HIW 10.19.
* **Seeds before day one (366, 368).** The Game page says a new seed is drawn at each set-up until the game starts; pressing Start again before day one deals the same shuffled world the Home base list shows. HIW 10.19.
* **New types and delivery days (367).** A new type's message gives price, delivery months and factory output; the order form and On order give delivery as a day. HIW 10.19.
* **Market beside every airport for sale (369).** HIW 10.19.
* **All airlines:** the Airports and Pending columns are explained.
* 1313 tests pass on four cores and in one process; baselines unchanged.

## Build 74p (14 Nov 2026)

Built on build 74o. From the naive bots' rounds on build 74n.

* **When your aircraft arrive (363).** Try a route ends with when an aircraft of the best type ordered today would arrive, how many aircraft the other airlines fly on the route's pairs today, and that computers often open busy pairs. The order form's *Route on delivery* says the same. HIW 10.18.
* **Statement's starting cash (naive-bot X).** The first cash row says it is the cash before the month's ownership charge. HIW 10.18.
* **Months (364).** The Players table, and the guide, say 1 is the usual choice and the computers' 3 is no edge. HIW 10.18.
* **Guide (362).** The Classic recipe with Route advice off, with Try a route figures; the 1947 benchmark says it counts aircraft flying, not orders, and is for the advice-on recipe.
* 1306 tests pass on four cores and in one process; baselines unchanged.

## Build 74o (14 Nov 2026)

Built on build 74n. Fixes the naive bots asked for in their round on build 74n.

* **Start a new game keeps unused choices (357).** Ticking a switch on the Game page no longer loses what was typed into *Start a new game* (World, Home base, last year ...). HIW 10.17.
* **Home base list says it is the next game's (358).** Once a game has begun, each entry reads *next game's market* and the note says these are not this game's markets. HIW 10.17.
* **Stops in the weekly split (359).** Landing rights lost (or cash below zero) in the draft on the 1st stop the clock that evening instead of a week later; other stops say between which days they happened. HIW 10.17.
* **Net worth part by part (360).** Reports, All airlines: cash, aircraft at sale value, orders at refund value, rights at the bank's bid, tax owed. HIW 10.17.
* **Late landing rights (361).** The Airports page, and a purchase queued anyway, say when rights bought now would become usable only after the game ends. HIW 10.17.
* 1303 tests pass on four cores and in one process; baselines unchanged.

## Build 74n (14 Nov 2026)

Built on build 74m. Small fixes the naive bots asked for in their rounds on builds 74h to 74l; the game itself is unchanged.

* **Airports with no slot left are named (353).** The Airports page says under the list which airports are missing because every slot is taken, and who holds them. HIW 10.16; the guide's recipe says each airport has 2 slots in Classic.
* **Next month's ownership charge on the statement (342).** The statement ends with the ownership charge taken on the next month's 1st and the cash after it, so it meets the top bar's cash to the dollar. HIW 10.16.
* **Cash box wording (350):** *already taken off: $X queued today, paid at end of day*. **Seed line (356):** the Game page names the fixed seed set on Way to play. HIW 10.16.
* **Guide (352, 355):** price rises every 1 January (14.4% in 1947, 8.1% in 1948) and the factories' monthly output (DC-3 20, DC-4 10, DC-6 4), which pushes delivery dates back; how to make Computers 2 and 3 active in Classic.
* 1293 tests pass on four cores and in one process; baselines unchanged.

## Build 74m (14 Nov 2026)

Built on build 74l. A fix from the goal tests, round 118.

* **With Route advice off, Expand by range tries its shortlist with the real estimate (round 118).** In build 74k an airline with advice off valued every airport it might buy landing rights at by the rule of thumb itself. The rule of thumb runs low on short routes between big cities (Sydney-Melbourne at 0.58 of the game's figure), so in two Regional games to 1951 Asia and Pacific bought no airport beyond its gateway chains and never flew. Now, as for the other orders, the rule of thumb only picks the 8 pairs (an airport for sale, one of the airline's) to try, and those are valued with the estimate the airline uses with advice on. Replayed, Asia and Pacific flew 6 and 7 routes by 1951 (worth $2.5M and $2.0M, about as with advice on). HIW 10.15, BR; report goaltests/2026-11-14\_round118\_route\_advice\_regional.
* 1289 tests pass on four cores and in one process; baselines unchanged (the test games play with advice on).

## Build 74l (14 Nov 2026)

Built on build 74k. Richard's yes to varying the computers a little.

* **Each computer a little different (to-do 351, Richard).** Every computer played Autopilot with the same settings, so in Classic, where all start at New York, two could play move for move alike (Richard asked why Computer 2 did not: it drafted third, when Los Angeles was taken twice, and chose Portland). Each computer of a new game now gets its own Mix short/long, Choose payback\_months, Reserve amount and Route idle ferry\_margin (each within 25% of the preset's) and its own taste in airports when Expand by range ranks them (each airport's value counted at 0.9 to 1.1 of itself), all from the game's seed and the airline's number. A game saved before keeps its computers. HIW 11.20, BR, CONFIG *ComputerVariety*.
* Classic test games to 1 January 1948 (Route advice off, three computers, Player 1 sitting out): seed 4113, the three computers built three different networks by January 1947 (without variety two flew the same route until late summer 1946), together $24.2M against $23.7M; seed 9071, $26.9M against $23.6M.
* 1288 tests pass on four cores and in one process; the test games play without variety, so baselines are unchanged.

## Build 74k (13 Nov 2026)

Built on build 74j. Richard's Route advice switch, and a fix to the idle-aircraft advice from his game.

* **Route advice, a switch on the Game page (to-do 332, Richard).** Richard: route advice "reduces game play to simply pushing buttons ... the player now has no occasion to learn the game world." Off for new games. Off, the Fleet page gives an idle aircraft no best place, *Assign all idle aircraft* and the recommended route in the aircraft's list are gone, and *Best new routes* is a route study bought at the detailed market study's price (Richard: "the detailed route study is part of the more expensive, detailed report"). *Try a route*, the Route outlook and market studies stay as they were. The computers play by the same rule: they guess from the market sizes and the distance which pairs look best (a rule of thumb) and try only the best 8 with the game's own estimate. On, everything is as in build 74j; a game saved before build 74k plays on with advice. HIW 10.15, BR, the guide's *Route advice: convenience, or learning your map*, CONFIG *RouteAdvice*.
* **Advice only where the aircraft can get to (to-do 333, Richard's game).** A DC-6 at New York was advised a new route OSA-RGN across the Pacific, which it could not reach, so the route was missing from its list. The advice now considers only routes the aircraft can join, directly or by a repositioning flight; in his game it now advises NYC-SFO. HIW 10.15.
* **Computers with advice off.** Two Classic games to 1 January 1949 (Classic defaults, three computers, Player 1 sitting out; seeds 4113 and 9071): the three computers together were worth $76.6M and $77.1M with advice off, against $86.2M and $82.9M with it on (about 9% less), with fewer routes (78 and 66 against 85 and 83).
* 1285 tests pass on four cores and in one process; the test games play with advice on, so baselines are unchanged.

## Build 74j (13 Nov 2026)

Built on build 74i. Richard's tweak to the idle-aircraft advice, and a fix from the naive bots' round on build 74h; the game itself is unchanged.

* **The recommended route first in the list (to-do 331, Richard).** Clicking the Route cell of an aircraft without a route opens its list of routes on the one its Note recommends: first, already chosen, marked *★ ... recommended: about $X a month*, with an *Assign* button beside it. Picking any other route still assigns it at once. When the recommendation is a new route, not made yet, it is named under the list with a link to *Routes considered*, where its *Create* button makes it. HIW 1.2 and the Fleet page row of the pages table.
* **The home list's world kept (to-do 341, naive-bot tests).** In a shuffled world the Game page's Home base list shows each airport's market in the world the next game will be dealt (build 74h, to-do 317). Saving the Players table, or any change that sets a game not yet started up again, used up that world's seed, so Start new game dealt another world: a bot chose Jacksonville for a listed market of 4,822 and had 134. The seed is now given up only when Start new game starts a game with it. HIW 10.14.
* 1274 tests pass on four cores and in one process; baselines unchanged.

## Build 74i (13 Nov 2026)

Built on build 74h. Two changes to the top bar, from Richard's notes of 13 Nov 2026; the game itself is unchanged.

* **The top bar keeps its width (to-do 329, Richard).** What comes and goes about the cash (the purchases queued today, the bank balance below zero) is in a small line of its own under *Cash available*, kept empty when there is nothing to say, instead of beside the figure, where it pushed the rest of the bar along. The date, the cash figure and the word under *Next day* (*waiting for you*, *working*, *clock running*) each keep a fixed width too. HIW 1.2.
* **The top bar in two boxes (to-do 330, Richard).** The left box is the game's state: the date (with *▷ not started* before the first clock button) and *Acting as*; the world, the way to play, the build and *Start a new game*; *Cash available* with its line of notes; and the status line. The right box is the clock and the pages: the clock buttons; *Find*, the text size and the keys; and the page links with *Utilities*. The two boxes share the window's width whatever they hold, side by side down to about 950 pixels, one above the other below that. Alerts stay below the boxes. HIW 1.2, the guide's first section.
* 1271 tests pass on four cores and in one process; baselines unchanged.

## Build 74h (13 Nov 2026)

Built on build 74g. Richard's answers of 13 Nov 2026 to the naive bots' proposals 316-328, and two fixes from their games.

* **Assign all idle aircraft (328, HIW 10.14, BR).** A Fleet page button puts every aircraft without a route where its note advises, making a new route where the note names one. It never puts one on a route where it would lose money: those stay idle and the answer names them, so the player decides (Richard: "If no profitable route can be found for an aircraft, inform the player and let the player deal with it").
* **Route on delivery (327, HIW 10.14, BR).** An order may name the route its aircraft joins the day it arrives, changeable in the *On order* list; the clock does not stop for that delivery. If the route is gone, the aircraft waits at home and the player is told.
* **Try a route warns of airports that cannot be had (316)** (every landing-right slot taken, or outside the territory) **and says what your own routes would lose (318)** to the new route, with the airline's total.
* **Market beside each home choice (317).** The Game page's Home base list gives each airport's market in the world the World box gives; a shuffled world's seed from the clock is drawn when the page is shown, so the numbers are the ones the game deals.
* **Route outlook estimates an empty route with your own types (322)** by default (*best of your types*), or the best on sale, said so, when none of yours can fly it.
* **Classic without policy talk (323).** Try a route, Routes considered, the Find box, the Site map and the Game page no longer speak of *your policy* in Classic.
* **A fixed seed fixes the world too (324).** *Seeds for new games: always N* on the Way to play page now also gives the shuffled world seed N, so the same shuffled world comes back.
* **A lost landing-rights purchase stops the clock (326, HIW 1.3)** that evening, with the reason (a new box under *Stop the clock*, on by default).
* **Guide.** *The last year: cash, orders and replacing aircraft* (Richard: the game is not changed for this): saving a short game at its end to play on later with aircraft on order, and the trade-offs of replacing DC-3s with DC-6s. The Classic recipe and plan mention the new buttons, and the guide's general part marks policies as Enhanced Game and Analytical Tool only. 321 (an optimal fleet mix) is not built: see HIW 10.14.
* 1267 tests pass on four cores and in one process, with new checks 327, 328, 316, 317, 318, 322 and 323.
* Baselines unchanged: main [500000, 6499255, 6770949]; weekly split off [500000, 7263612, 6695484]; strength 0 [500000, 7659264, 6959753]; taxes [500000, 4979665, 4218658].

## Build 74g (13 Nov 2026)

Built on build 74f. Fixes from the naive bots' first games on 74f.

* **Advice for several idle aircraft (319, HIW 1.3).** Each idle aircraft's advice on the Fleet page now counts the aircraft advised before it and those queued to join a route today. Before, three idle DC-3s were all told the same route added the same profit.
* **A pair of new airports when nothing else pays (320, HIW 11.4, BR).** When no route to an airport it holds pays, Expand by range now looks at pairs of two new airports and buys the first of the best paying pair. In a bot's worldwide shuffle, Computer 3 (home New York, every New York route losing) had flown nothing from 1946 to 1949; replayed on 74g it buys Jacksonville on 1 January 1946 for Jacksonville to San Francisco with a DC-4 and keeps pace with the other computers (1 Jan 1948: 8 aircraft, 8 routes).
* **"If ordered today" (311).** The Fleet page's list of types on sale says its delivery estimate is for an order placed today; a bot had read it as the date of an order placed earlier. Estimates were checked against 60 orders in a test game: all matched.
* **Recipe without the extra day (guide).** A route created today can take an aircraft today (it is listed as *starts at the end of today*), so the Playing Classic recipe no longer waits a day; its figures are from a new test game on 74g. The recipe and plan also warn that in a shuffled world the dearest airport may be very near, that the 100-aircraft limit counts orders, and that orders after about July of the last year come too late (naive bots K and L).
* 1258 tests pass on four cores and in one process, with new checks 319 (74g) and 320.
* Baselines unchanged: main [500000, 6499255, 6770949]; weekly split off [500000, 7263612, 6695484]; strength 0 [500000, 7659264, 6959753]; taxes [500000, 4979665, 4218658].

## Build 74f (13 Nov 2026)

Built on build 74e. Richard's answers to the naive-bot report (13 Nov 2026, 15:38Z).

* **No refund or sale above the price paid (302, BR).** Richard: "Refunds should never exceed the price originally paid, regardless of inflation. That's the way the world works." An order's refund and an aircraft's sale value now start from the lower of today's price and the price paid. Before, a DC-3 delivered on 1 January 1947 for $100,000 was worth $110,547 that day.
* **Idle aircraft first on the Fleet page (307, HIW 1.3).** Aircraft without a route head the list, each with the best place for it today: one of your routes, or a new route between airports you hold, with the profit it would add. When no place would earn a profit it says so, with the least loss, and whether flying there still beats standing idle or selling. No assign-everything button (Richard: not for now).
* **Playing Classic in the guide (283).** A new section of the getting-started guide: a step-by-step recipe for a first Classic game, played through to 1948 in a test game with what you will see, and the one-page plan from the naive-bot tests.
* 1256 tests pass on four cores and in one process, with new checks 302 and 307.
* Baselines unchanged: main [500000, 6499255, 6770949]; weekly split off [500000, 7263612, 6695484]; strength 0 [500000, 7659264, 6959753]; taxes [500000, 4979665, 4218658].

## Build 74e (13 Nov 2026)

Built on build 74d. Two even-spacing fixes from the naive-bot tests.

* **Mixed-type routes spaced by type (305, HIW 2.6, BR).** On a route flown by more than one type, even spacing now spaces each type among its own aircraft. Before, a DC-3 beside a DC-4 on Charleston to Dallas (too long for two DC-3 legs per day) never flew: it waited a whole operating day after the DC-4's 06:00 departure and met the DC-4 leaving at 06:00 again. Found by the naive-bot tests (D2). Now 62 and 31 legs per month, as with spacing off; 2 DC-3s and a DC-4 fly 31, 31 and 62.
* **The aircraft that has flown less today goes first (306, HIW 2.6, BR).** Aircraft ready to leave at the same moment went in fleet order, so on a bot's New York to Chicago the eleventh of 11 DC-3s lost every slot until 22:22 and flew one leg per day for fifteen months (about $35,000 per month lost). Now the one with fewer block hours today goes first, and all eleven fly 62 legs per month. Found by the naive-bot tests (D3).
* 1254 tests pass on four cores and in one process, with new checks 305 and 306.
* Baselines changed a little by 306: main [500000, 6499255, 6770949]; weekly split off [500000, 7263612, 6695484]; strength 0 [500000, 7659264, 6959753]; taxes unchanged [500000, 4979665, 4218658].

## Build 74d (13 Nov 2026)

Built on build 74c. Clear bugs found by the naive-bot tests (to-dos 276-297 were proposed from them; the rest wait for Richard). Only 279 (refunds capped) and 297 (mixed fleets) change how a game plays.

* **Start new game asks first (276).** Once the game in progress has begun, *Start new game* asks before replacing it. A bot lost its game on day 2 with no question.
* **A lost landing-rights purchase is shown (277, HIW 1.3).** A queued purchase not made in the draft, queued before the 1st or on the draft day itself (no slot left, undone because others took the last slot the same week, not enough cash ...) shows at the top of every page until OK. Three of seven bot games lost one without knowing; it was only in Utilities, Messages.
* **An order's refund is never above the price paid (279, BR).** After a New Year price rise the refund followed the new price (a DC-4 paid $457,436 refunded $469,641), so ordering and cancelling made money.
* **Fare boxes say what will happen (280, BR).** The Routes page's boxes show fares already queued for the end of today, so a second change no longer puts back the first; a fare over the regulated cap says *charged $49.50 (cap)* under its box; a price not above 0 is refused naming its leg and class.
* **Wording (284, 291, 292).** *Not enough cash* names the income tax only when taxes are on; the cash on the bar says when purchases are queued today; before the first choice the bar says *Way to play: not chosen yet*.
* **An aircraft leaving its route is not held by the spacing (296, HIW 2.6).** One queued to change routes waited behind the old route's spacing for a month.
* **Mixed fleets projected by type (297, HIW 10.1, BR).** A route flown by more than one type was projected as if every aircraft were the first one's type: NYC-DTT with 2 DC-3s and a DC-4 projected $104-111K per month and earned $201-214K. Each aircraft now counts with its own seats, departures and costs.

* 1252 tests pass on four cores and in one process, with new checks 276-297.
* Baselines unchanged: main [500000, 6499251, 6770936], taxes [500000, 4979665, 4218658].

## Build 74c (13 Nov 2026)

Built on build 74b. Two changes, both changing how every game plays: travellers turned away take another flight of the day (274, HIW 4.3), and a fix to build 74b's even spacing, which left some aircraft idle on busy routes (275, HIW 2.6).

* **Travellers turned away take another flight of the same day (274, HIW 4.3).** A day's travellers on a pair are shared among the day's departure rounds by the number of departures, not seats. A lone flight beside a rival's many nearly full ones was offered few of them, and the rival's flights turned the rest away, who were lost. Now, after the day's rounds, the travellers turned away on a pair are offered the free seats of that day's nonstop departures on it and choose among them by fare; those who fly show as passengers *from full flights* in the demand report. This was the third reason projections ran high on some routes. In a replay of June 1950 from Richard's save, Moscow to Milan (his one DC-6 beside about 7 of P3's flights per day) made $190K against $192K projected (was $83K), New York to San Juan $318K against $334K (was $189K), and his airline $1.73M instead of $1.22M. Config `Demand.SameDayRebooking` (true) switches it.

* **Every spaced aircraft flies again (275, HIW 2.6; found by the naive-bot tests).** Build 74b's spacing counted the gap between departures in clock time, so with the curfew a slot could fall at midnight and the aircraft waiting for it never flew (4 DC-3s on New York to Chicago: only 3 flew; 8: only 6). The gap is now counted in operating time, the hours outside the curfew, and is never less than the bare round trip shared among the aircraft. Four DC-3s on New York to Chicago leave New York at 06:00, 10:30, 15:00 and 19:30. In the June 1950 replay all 5 aircraft on Moscow to Madrid fly (150 departures instead of 120), and the airline makes $1.62M (Moscow to Milan $194K against $192K projected).

**What to look for.** On a pair where a rival flies more often than you, your flights fill much better, and the Route outlook's projection comes close to last month's profit.

* 1242 tests pass, on four cores and in one process (new: 274 travellers turned away are rebooked by fare on the day's other nonstop flights, with no extra departure; 275 n departures a cycle all fall outside the curfew).
* **Baselines changed** (274 and 275): [500000, 6499251, 6770936] (was [500000, 5192845, 6570361]); split off [500000, 7266577, 6694354] (was [500000, 5939109, 5772971]); taxes on [500000, 4979665, 4218658] (was [500000, 5189740, 4839850]); the shared test save in July 1947 [500000, 182081, 425920] (was [500000, 273718, 397754]); with Other Airlines off and the build 59 presets [500000, 7663407, 6958485] (was [500000, 6446480, 6386908]).

## Build 74b (13 Nov 2026)

Built on build 74a; the flow thread's build 75 is not in it. Richard's comments of 13 Nov 2026 from playing build 74a (to-dos 261-273). Two of them change how every game plays: route estimates no longer price a market at an Other Airlines fare that has no seats left (269), and even spacing counts the night (273).

* **Estimates no longer keep an empty Other Airlines offer (269, HIW 14).** When a route's seats pushed Other Airlines off a pair completely, the estimate kept their offer at its fare with no seats. That sized the whole market at their lower fare, so the route seemed to keep every traveller at any fare. The Route outlook projected far too much (NYC-SJU, 4 DC-4s: $550K per month against $207K flown), and the price optimizer pushed fares to the cap. Now an offer with no seats is left out, as travellers in the game do. On the same February 1948 the fares fell from 255/116/69 to 174/81/55 and the route made $251K.
* **Even spacing counts the night (273, HIW 2.6).** The gap between a route's aircraft is now the round trip as flown, including the curfew and the 10 block hours per day. Before, it was the bare trip, so aircraft flying one leg per day bunched on the same day: 3 of Richard's 4 DC-4s left New York on one day and the 4th the next. In a replay of June 1950 from his save, his airline made $1.22M instead of $574K (269 and 273 together).
* **Routes considered (270, 272).** Each *Best new routes* row has a **Create** button. It makes that route at the fares of its estimate at the end of the day, then opens the Routes page; it buys and assigns no aircraft. *Try a route* and the table now show together. A tried route is a marked row of the table, placed by its profit, and the page opens with it in sight. When a tried route is not one of the table's routes, a line says why (no rights at an airport, a pair you fly, more than two stops, or its place on the quick estimate, such as 31st of 211).
* **Route outlook (262, 266).** A route with no aircraft is projected at the fares demand bears (as Try a route), not reference fares. New columns: *At optimized fares* and *Most profitable number of aircraft*. Best share and Most aircraft now say in words when they are not worked out, or why the number is 0. A *Type* column names the type each row counts, and the box is renamed *Type for routes with no aircraft* (it is not a filter).
* **Fleet page (265, 268, 271).** A route change asked for shows after the aircraft's route (*none → to R9: BOS-NYC (repeat) at the end of today*), with Cancel, here and in the aircraft's window. An aircraft with an Assign waiting is left out of the *aircraft without a usable route* line. Picking a route in the list assigns it at once: no Assign button, and the list opens at *choose a route*, the last route marked.
* **Words instead of zeros (263).** Richard's general rule: what is not worked out says so. The home base's rights read *free (home base)*. Populations and markets that round to nothing read *under 1*. A save without a seed says *none*, and the analysis record says *not started yet* before the game begins. The fleet limit reads *no fleet limit*.
* **Map circle (261, HIW 7).** *Within N miles of X* draws a dashed circle at N miles; the airports outside it, in the square's corners, are farther.
* **Scroll bars that stay (264).** Every page draws its scroll bars solid, with their track, so a list that scrolls shows it.
* **Site map at once (267, HIW 7.4).** While the clock runs, the Site map and the Find list open at once as last drawn, saying the day.

**What to look for.** Load a save with several aircraft on one route (Richard's 1950 save: New York to San Juan, Moscow to Madrid) and play a month. The aircraft spread over the days, the fares drop below the cap, and the Route outlook's projection comes much closer to last month's profit. Open Reports, Routes considered, press *Work them out*, then try MOW-PAR: its row appears marked in the table.

* 1240 tests pass, on four cores and in one process (tests/run_tests.py; new checks for 261-273, among them 269 an offer with no seats sets no fare, 273 the spaced cycle with and without the curfew, 270 Create makes a priced route without aircraft).
* **Baselines changed** (269 and 273): [500000, 5192845, 6570361] (was [500000, 5364891, 4357047]); split off [500000, 5939109, 5772971] (was [500000, 4124516, 5203871]); taxes on [500000, 5189740, 4839850] (was [500000, 4629055, 3256503]); the shared test save in July 1947 [500000, 273718, 397754] (was [500000, 123940, 359041]). With Other Airlines off and the build 59 presets the game no longer ends as in build 59, because of 273's spacing alone: [500000, 6446480, 6386908] (build 59: [500000, 5935478, 6024514]).
* Projections still ran high on some routes (Richard's MOW-MIL, 1 DC-6 against P3's: projected $192K, flown $83K, one direction half empty). Build 74c found and fixed the cause (274).

## Build 74a (12 Nov 2026)

Built on build 74 (with the views of build 72-views-b); the flow thread's build 75 is not in it. Richard's comments from testing the Classic way to play (11 Nov, to-dos 244, 246-254), and his requests of 12 Nov (255-259).

* **Rights and map circles by market (257, HIW 10.7, 7).** Landing rights are priced by the airport's market, people times income per head, against New York's (config `LandingRights.PriceBy`, "market"; "population" keeps the old rule). New York stays $20,000 and US cities cost as before; poorer cities cost less (1946: London $9,933 instead of $13,870, Tokyo $3,185 instead of $17,343). In Richard's worldwide shuffle Orlando, dealt Osaka's 6.5 million people at a fifth of the US income, costs $2,000 instead of $10,891. The Map's grey circles show the same market, and pointing at one gives the market, the people and the income; *Show all airports* has *Income* and *Market (k)* columns.
* **Other Airlines in a shuffled world (259, HIW 14).** Other Airlines' history on a traffic flow is spread over its pairs as a share of the real world's demand, so they carry the same share of a shuffled world's travellers as of the real world's. In Richard's world they offered 1.11 seats per North American traveller at the reference fare (0.32 in the real world) and only 1 of 684 North American pairs paid; now 0.33, and 36 pairs pay (Las Vegas, with New York's numbers, to New York by DC-4 about +$188k per month). The real world is unchanged.
* **The Map says where every airport's numbers came from (260, HIW 7).** Pointing at an airport gives its market, people and income and, in a shuffled world, the airport its numbers were dealt from, also where an airline holds rights (before, the holders' symbols hid that line at New York, the home base, or at any airport bought).
* **The way to play asked at every start (258, HIW 15).** The start page asks which way to play each time the program starts, with the last choice marked; before, only the first time.
* **Home base: Largest market (255, HIW 10.7).** The *Home base* box offers *Largest market in the player's region*: the largest market its starting aircraft can fly from, named in the first message; the Game page warns that a shuffled world can give a fixed home base a poor city.
* **Function reference (256).** docs/FUNCTIONS.md (and PDF), made by tools/function_ref.py: every public function with each argument's name in words, type, meaning, values and default, and what it returns; ARCHITECTURE section 2 has a table of the functions that create and change each record. A test keeps it current.
* **Classic comments (244, 246-254).** Layout studies off by default, the Fleet page pointing to them from five routes of the newest type, and market studies saying whether each other airline changed its cabin layout (244); a *Way to play* link in every page's header (246); the Way to play page lists a new game's settings in each way (247) and the seed for Classic and Enhanced games (249); no taxes note (248) and no policy stop boxes (250) in Classic; Map *show size* on by default and kept (251); table sorts kept under their column headings (252); a route list from the Fleet table's Route field (253); Net worth history among Classic's reports (254).

**What to look for.** Restart the program: it asks the way to play, your last choice marked. Start a game shuffled worldwide with world seed 1710145837 (specified): Orlando's rights cost $2,000, its circle on the Map is small, and Las Vegas (New York's numbers) to New York by DC-4 is worth trying.

* 1224 tests pass, on four cores and in one process (tests/run_tests.py; new: 257 rights and circles by market (6 checks), 258 the way asked at every start, 259 Other Airlines in a shuffled world, 260 the Map's hover text at airports with rights, besides those of 244-256).
* **Baselines changed** (rights by market): [500000, 5364891, 4357047] (was [500000, 5326287, 4348417]); split off [500000, 4124516, 5203871] (was [500000, 5082912, 4463873]); taxes on [500000, 4629055, 3256503] (was [500000, 5118401, 3251489]). With `PriceBy` population and the build 59 presets the game still ends as in build 59.

## Build 74 (10 Nov 2026)

Built on build 73. Richard's go of 10 Nov 23:56Z for phase F2 of the flow model (design note of 10 Nov 2026, design/2026-11-10\_flow\_step3\_design, sections 3 and 9): a game played with its passengers settled by the flow model. Day by day stays the default, so nothing changes unless you switch it on.

* **Flow mode (HIW 17).** The Game page's new box *How passengers are settled*, in all three ways: *day by day* (the simulator, as always) or *by the flow model*. In Flow mode the aircraft still fly day by day by the same rules, so departures, positions, block hours and costs are as before; the passengers of each week (days 1-7, 8-14, 15-21, 22-28, 29th to the end) or month are settled at once by the flow model, from the flights that actually flew, and each departure carries its leg's average load. Flying costs are paid on the day, revenue at the end of the period. The choice is saved with the game, the log notes each change, and the Game page remembers it for new games.
* **Period and policies.** Flow mode settles a week (default) or a month. The policies run daily, weekly (the 1st, 8th, 15th, 22nd and 29th; default) or monthly (the 1st), as the player chooses; Rescue still checks cash every day.
* **The flow model follows two more of the game's rules (HIW 16, 17).** Travellers wait for a less-than-daily flight as in the game, fewer the longer they wait (the estimates of build 73 gave every day with a flight all the month's travellers). In Flow mode, travellers an airline turns away go to the pair's other airlines, as the weekly split hands them on. An Analytical Tool switch gives every traveller a second choice instead, as the estimates do.
* **Traveller traces (Reports, *Traveller traces (Flow mode)*).** From the last period settled: exactly where the travellers from an airport went, exactly who rode one leg (where they started and where they were going), and N sampled travellers, each followed flight by flight on actual departures (the same seed gives the same travellers), like particles traced through a solved flow. In every way while the game is in Flow mode.
* **In the interface (239).** The action `flow_mode` (mode, period, policies, second) and the Game page's `switches.flow`; `/api/page/reports?report=FlowTraces&from=...&route=...&leg=...&sample=N&seed=S`.

**What to look for.** On the Game page, switch *Passengers* to *by the flow model* and play a few months: Reports and the Routes page read as before. Then open Reports, *Traveller traces (Flow mode)*, type your hub under *From airport* and press *Trace*.

**How close (HIW 17).** Five games of four computer airlines on Autopilot, clock seeds 600332, 133132, 357547, 954194 and 507534, played from 1946 both ways (day by day with the weekly split and daily policies; Flow mode weekly with weekly policies). On 1 January 1950 the airlines' net worth in Flow mode was +0.3% from day by day (median of 20 airlines; half within 11%, all within -16% and +29%), and the leader was the same in 4 of the 5 games: Richard's targets for 1950 are met. The years before: 0.0%, +9.4%, +8.1%. The comparison to 1955 is still running.

**Speed.** In a 1952 game of 300 aircraft (PyPy, four cores) a month took 41 s day by day in one process, 33 s with the weekly split, 32 s in Flow mode with weekly policies and 28 s with monthly ones. Settling the passengers takes only 1 to 2 s a week now; the policies' estimates and the re-pricing of routes take most of the month, so the design's "three times faster" waits for to-do 240 and phases F3 and F4.

* 1189 tests pass on four cores (442 s); 13 are new (tests/run\_tests.py, build 74: the switch and its memory for new games, the Debug checks in Flow mode (cash to the cent), weekly policy days, passengers within seats, departures whole, the period's seats and demand, exact traces adding up, sampled travellers on the period's flights in order and repeatable, the report page, saves keeping the mode, a month period with monthly policies, back to day by day). Baselines unchanged: day by day is the default and plays exactly as before.

## Build 73 (10 Nov 2026)

Built on build 72-views. Richard's go of 10 Nov 21:59Z for phase F1 of the flow model (design note of 10 Nov 2026, design/2026-11-10\_flow\_step3\_design): the flow model inside the game, as an estimator beside today's estimates. Nothing the airlines decide changes.

* **The flow model in the game (HIW 16).** A new package, `airlinesim/flow`, solves the whole month at once from the game as it stands: every airline's routes, through and connecting tickets, Other Airlines, and travellers who try a second choice when their first is full, with the game's own demand, fares, frequencies, seat rules (first come, first served; seat values from 1978) and day rules for the aircraft. It is the flow model of the prototype reports of 7, 8 and 10 Nov (to-do 241), rewritten in plain Python so that it runs under PyPy with nothing to install. A big 1957 network takes 4 to 8 seconds in Python 3, 1 to 3 in PyPy.
* **Try a route: Network effect (flow model)** (Enhanced Game and Analytical Tool). A button under the best type and number of aircraft solves the month with the route and without it: the route's own profit, what your other routes win or lose, your airline as a whole, the other airlines, and how many more travellers fly. For one of your own routes (a route number) it is what the route adds, its aircraft as if sold. The Explanation lists the three routes it takes most travellers from and the three that gain most.
* **Route outlook.** *Add flow model figures* adds the column *Flow model profit per month*; a route's card has *What this route adds (flow model)*.
* **Reports, Flow model against last month** (Analytical Tool): last month solved on today's network against what the simulator flew, airline by airline (passengers, cargo, revenue, costs) and leg by leg.
* **In the interface (239).** The same figures are in the page facts: `/api/page/routes?try=...&flow=1` (`try.flow`), `?flow=1` (`outlook.flow` and each row's `flow_profit`), `?route=R...&routeflow=1` (`card.network_effect`), and `/api/page/reports?report=FlowModel&go=1` (`flow_model`).

**What to look for.** Load a game with a few dozen routes in the Enhanced Game, try a route between two of your busy airports and press *Network effect (flow model)*: compare *The route itself* with *Your airline as a whole*. On a route of your own, the card's *What this route adds* shows how much of its profit it takes from your other routes.

**How close (design/2026-11-10\_flow\_F1\_results).** 44 busy routes in six test months were played twice in the simulator, with and without the route, policies frozen. For what a route adds to its airline, the flow model's median error is $88k per month against $367k for today's one-route estimate, and it is closer on 41 of the 44; it is within 15% on 10 of them (the design notes' target was all), today's on 1. On average the flow model is 19% low and today's estimate more than twice too high.

* 1176 tests pass in one process (--jobs=1, PyPy, 589 s) and on four cores (209 s); 17 are new (tests/run\_tests.py, build 73: the flow package uses only the standard library, routes and airline add up, no leg over its seats, the estimate kept until something changes, a new route's and an existing route's network effect, nothing in the game changed afterwards, legs full at a fifth of the seats, what each way shows, the report, and the same figures in the interface). Baselines unchanged: the flow model changes nothing in the game.

## Build 72-views-b (11 Nov 2026)

Richard's word of 11 Nov 04:15Z: the Game page's set-up panels and the Policy page's Find an airport box in the interface too.

* **The last boxes in the interface (239, docs/UI\_API 8).** `/api/page/game` now has `setup`: what the next new game will be (its start date, aircraft and cash, or what is wrong with the starting position), the starting positions editor (the files, the one shown, its text), the seeds, the world and Other Airlines strength for new games, every catalogue type with its years, speed, range, size and life and the ticks for new games, the territories and their hubs, the fleet limit per territory, the game type the Players table gives (and the airlines that still need a territory), whether the game has started, a set-up question waiting, the types of a game not started yet, and the analysis record's switch. `/api/page/policy` has `airport_finder`: every airport with its country, region, miles from home, slots and whether the airline holds it. The Game page and the Policy page are drawn from these, so every page and every box is now drawn from the facts the interface sends.

**What to look for.** Nothing changes on screen (175 drawings of the pages in four games, one of them a Regional game not started yet, are the same as build 72's). Open `http://127.0.0.1:8000/api/page/game` and look for `setup`.

* 1159 tests pass in one process (--jobs=1, PyPy, 498 s) and on four cores (194 s). Baselines unchanged: the game itself did not change.

## Build 72-views (10 Nov 2026)

Richard's word of 10 Nov 21:41Z to go on with part 2 of to-do 239 now, without waiting for another build. Build 72 with each page's HTML in a file of its own; the game plays exactly as in build 72.

* **Each page's view in its own file (239 part 2, docs/UI\_API 8 and 9).** The HTML of every page (the 15 pages, the Way to play page and the 6 details windows) has moved out of `web.py` (6,885 lines in build 72, 3,641 now) into `airlinesim/views/<page>.py`, one small file a page. Each view is drawn from the page's facts, the same facts `/api/page/<page>` sends, so a screen of your own can show anything the game's own page shows, and a change to one page is made in one file. `web.py` keeps the server, the buttons (`press`) and the pieces every page shares (layout, menu, tables).
* **More facts in the interface (239).** To draw the pages from them, some answers gained fields: the Way to play page (`/api/page/way`); the Fleet page's fleet limit per airline (it was the game's); the Routes page's route card (stops, the type its spacing is worked out for), the Route outlook's longest leg when the type chosen cannot fly it, and through tickets' miles flown; Try a route's notes; the Map's rights dates, aircraft on each route, shared ports, airline colours and the form's choices; the Game page's stranded lines, the policy each airline plays now, seeds and world seed; the Compare page's colours and policy changes. Reports, Routes considered works out the best new routes only when asked (*Work them out*), as the page does.

**What to look for.** Nothing changes on screen: every page looks and works as in build 72 (169 drawings of the pages, in three games, are the same to the character as build 72's). The files are in the game folder under `airlinesim/views/`.

* 1159 tests pass in one process (--jobs=1, PyPy, 531 s) and on four cores (203 s); one is new (tests/api_checks.py: every page's view is in views/ and draws from its facts). Baselines unchanged: the game itself did not change.

## Build 72 (10 Nov 2026)

Richard's go of 10 Nov 14:40Z for step 1 of the three ways to play (design note of 5 Nov 2026, design/2026-11-05\_three\_ways\_to\_play), with his answers Q1-Q4, and to-do 237 of 9 Nov. It also takes in to-do 239 (the UI interface), first sent as the preview *Build 71b-api*.

* **Three ways to play (HIW 15, guide).** One game, three ways to see it: **Classic** (run an airline by hand, as in the original 1946 game), the **Enhanced Game** (a starting position, a region of the world, policies for the routine) and the **Analytical Tool** (every setting, specified seeds, strict cabotage, the comparison tools). The first time the program opens, a start page asks which; *Utilities, Way to play* changes it at any time, and `run.py --play classic` (or enhanced, analytical) opens straight in one. The way decides only what the pages show and a new game's defaults: the rules, the saves and the results are the same, so a game started in one way opens in another. Find and the Site map list only the way's own pages; a hidden page opened from an old link says which ways show it, and a hidden box's button is refused, naming them. When the game uses something the way hides (policy orders, a Regional game, strict cabotage, taxes), the Game page says so in one line.
* **A new game's defaults by way (HIW 15, 10.7, 14).** Classic: 1 January 1946, Global, the human airlines by hand, the standard aircraft types, taxes off, Other Airlines at half strength, a new seed from the clock. Enhanced Game: Other Airlines at full strength, a seed from the clock, and *Play this seed again* on the Game page. Analytical Tool: specified or clock seeds, strict cabotage (ticked for a new airline row), and the Settings page's changes for new games. The Game page's *This game* shows the way and how the seed was chosen. `run.py --seed N` (or config *TestSeed*) plays every new game of the run with seed N, with a warning on the Game page.
* **Global, not Classic (HIW 10.5).** The game type that is not Regional is now called *Global* on the pages, so it is not mixed up with the Classic way; saves are unchanged.
* **Route idle, Reprice dropped (Q1, Q3, HIW 11.13, 11.17, BR).** The built-in policy Classic is now **Route idle**; a saved game or policy file that names Classic opens it. The Reprice order is gone: fares are re-optimized at the end of the day whenever the number or types of aircraft on a route change, for every airline whose Optimize every is above 0, with a message (*Route R0003 (ATL-CHI) re-priced at the end of today ...*). A Reprice line in an old policy becomes a comment, and the Policy page says so.
* **Fleet limit per territory (Q4, HIW 13, CONFIG).** In the Analytical Tool, a Regional game can set a fleet limit for each territory (none by default); an airline's limit is the sum of its territories' limits, and an airline with a territory without a limit has none.
* **Connecting tickets only in the Enhanced Game and the Analytical Tool (237).** The Routes page's Connecting tickets box, the market studies and the Fleet page's Market research link are left out of Classic.
* **The UI interface (239, docs/UI\_API).** Every page's facts can be read as JSON at `/api/page/<page>` (all 15 pages and the 6 details windows), every thing by its name (`/api/aircraft/AC0001`, `/api/route/R0001`, `/api/airport/ATL`, `/api/airline/P2`, `/api/order/...`, `/api/type/DC-6`), and every button pressed by sending JSON to `/api/action`. A link between pages is a reference by name, money is a number, dates are ISO text, and no answer holds HTML. A button pressed through the interface goes through the same door as on the page (held while the clock runs, refused for the Game Admin, logged). `/api` lists every page, kind of thing and action with its fields. The interface follows the way to play: a page the way hides answers 404 and a hidden button is refused, as on the pages.
* **Your own screens (239).** Files in the new `clients` folder are served at `http://127.0.0.1:8000/clients/<file>`; `clients/minimal.html` is a small working screen (the Fleet page's order box, your aircraft and orders, the clock) to copy.
* **Next (239, part 2):** each page's HTML moves out of `web.py` into a file of its own, drawn from the same facts.

**What to look for (239).** With the game running, open `http://127.0.0.1:8000/api/page/fleet` in the browser, then `http://127.0.0.1:8000/clients/minimal.html` beside the Fleet page: order an aircraft in one and it shows in the other.

**What to look for.** Start the program after unzipping into a new folder: the start page asks the way. Choose Classic and look at the Game page and Utilities; then *Utilities, Way to play*, Analytical Tool, and the Settings, Compare and Tracking pages come back.

* 1158 tests pass in one process (--jobs=1, PyPy, 618 s) and on four cores (230 s), 38 of them new: 24 for the three ways (tests/run\_tests.py, build 72: what each way shows and refuses, a new game's defaults, seeds, Play this seed again, Route idle, re-pricing on a change of type, fleet limits per territory) and 14 for the interface (tests/api\_checks.py: every page in the same frame, no HTML, every reference opens its thing, a short game played through the interface ends with the same cash to the cent as through the forms, the Game Admin, the clients folder). Tests from earlier builds that named the Reprice order now use Spacing.
* **Baselines changed** (a route is now re-priced also when its aircraft change type, as when Replace trades a DC-3 for a DC-4 on it): the 3-year test game with the weekly split ends with [500000, 5326287, 4348417] (was [500000, 5323754, 4348094]). The 3-year game without the split, the game with taxes and the game with Other Airlines at strength 0 end as before. Classic and the Enhanced Game start new games with their own defaults (HIW 15); the tests choose no way, so they see the Analytical Tool and keep their settings.

## Build 71b (10 Nov 2026)

Richard's yes of 10 Nov 02:05Z for to-do 243, with the layout that earns most over all the routes a type flies.

* **Cabin layout studies twice a year (243, HIW 10.11 and 3, BR).** Every 1 January and 1 July each airline, the computers included, buys a detailed study of its cabin layout ($5,000 in 1946 dollars, growing with prices). For the type of its newest aircraft, the layout that earns most summed over all the routes that type flies becomes its default split for the aircraft it buys. Aircraft already flying keep their cabins; an aircraft moved to another route is not refitted. An airline that cannot afford the study gets none and pays nothing. The studies are on by default; the Routes page, under *Market study*, has the tick box *Cabin layout studies* to turn them off, with the last study's result. While they run, the clock's line shows a warning (⚠) with a link to that box. Each study takes under a second, even for 100 aircraft on 28 routes.

**What to look for.** Play past 1 July: the message log has *Cabin layout study: for the DC-3 on N routes, ...*, and the Fleet page's default split is the new one. Routes page, *Market study*: untick *Cabin layout studies* and no more are made.

* 1120 tests pass in one process (--jobs=1, PyPy, 783 s) and on four cores (230 s). Baselines unchanged: the test games turn the layout studies off (config *MarketStudy.LayoutStudies* false), as they do taxes.

## Build 71a (9 Nov 2026)

Richard's yes of 9 Nov 21:49Z for to-dos 236 and 238.

* **Cabin split in any whole percent (236, HIW 3).** The First, Economy and Cargo lists, in steps of 10, are now number boxes that take any whole percent, such as 15/85/0 from a market study, on the Fleet page and in an aircraft's window (Refit). A note beside them says when the three do not add up to 100, and the game refuses such a split, saying what was given (*first 15, economy 80, cargo 0 = 95%*).
* **Airports for sale says what limits it (238, HIW 1.3).** In a Regional game the list is headed *Airports for sale (available to Player 1 in North America, plus the shared ports)*; a Global game keeps *Airports for sale*.

**What to look for.** Fleet page: type 15 and 85 and 0, press *Make default split*. Airports page in a Regional game: the heading names your territories.

* 1105 tests pass in one process (--jobs=1, PyPy, 519 s) and on four cores (212 s). Baselines unchanged.

## Build 71 (9 Nov 2026)

Richard's yes of 9 Nov 20:23Z for to-do 233, of 20:43Z for 234 and of 20:55Z for 235, and his report of 20:59Z (71.1).

* **Cabin layouts for the pair named (233, HIW 10.11, BR).** A market study now also gives the best cabin layouts for the two cities it names, in a table above the busiest route's. If the airline flies that leg, the table is for its busiest route that flies it, with the aircraft on it now. If not, it is for a new nonstop route: for each type with the range, as many aircraft as *Try a route* picks, at a new route's starting fares. When the pair is on the busiest route itself there is one table. The saved .csv and .html have both.
* **Policy page names (234, HIW 11.17, guide).** The three buttons that put changes in force (under the order boxes, under As text, and in the floating panel) all say **Use this policy for now**, with the note *Use Save policy below to save it to a file.* Load preset is now **Load policy** and Save preset **Save policy**, under *Load or save a policy*; the presets are called the **built-in policies** in the pages, the Find box, the Site map and the manuals. Saved files stay in the policies folder.
* **Ticks the browser puts back (235, HIW 10.5).** The Game page's Players form asks the browser not to fill it in again from memory, and the page puts every box back to what the game sent when it opens, also after Back. Every change of *Strict cabotage* is written to the log.
* **No stranded alerts on 1 Feb 1946 (71.1, HIW 1.6, BR).** Days spent waiting for the first landing rights no longer count toward the 30 days: the count starts on the day the rights become usable. A new game no longer shows four red stranded lines after Next month.

**What to look for.** Routes page, Market study: study NYC-LON (not flown) and a pair on one of your routes; each gives its own table above the busiest route's. Policy page: the buttons say *Use this policy for now*, *Load policy* and *Save policy*. Start a new game and press Next month: no stranded lines. Game page: tick Strict cabotage for an airline, and the log says so.

* 1098 tests pass in one process (--jobs=1, PyPy, 534 s) and on four cores (206 s). Baselines unchanged.

## Build 70 (9 Nov 2026)

Richard's yes of 9 Nov 19:56Z for to-dos 227, 228, 229 and 230, of 20:12Z for 231 and of 20:16Z for 232.

* **Map settings on one line each (227, HIW 7).** Each label of the Map page's settings stays on one line with its box (*Highlight route* was at the end of one line and its list at the start of the next).
* **Short routes on top (228, HIW 7).** A route between near airports, such as London-Paris (about 11 pixels at world view), lay hidden under the two airport circles. Every leg shorter than four airport circles across is now drawn again on top of the airport symbols.
* **Resizable columns (229, HIW 7.2).** Drag the right edge of any table heading to make the column wider or narrower; a double click on the edge fits the column to its contents. The widths are kept in the browser for each table of each page, and a *reset widths* link by the table puts them back.
* **Stop the clock first? (231, HIW 1.4).** Richard pressed *Detailed study* during a run of 36,600 days, and it was held without a word of when. Now a button that changes the game, pressed while the clock runs past the day it is playing, opens a box: *The clock must stop to do this*, with *Stop after today* (the clock stops at the end of the day and the button is done), *Wait until the run ends* (held, as before) and *Cancel*.
* **Save a market study as a file (232, HIW 10.11).** Each study's card on the Routes page has *spreadsheet (.csv)* and *page (.html)* links; the browser saves the study, named after it (*study_NYC-LON_1950-10-08_detailed.csv*).
* **Scroll boxes instead of pages (230, HIW 7.2).** A long table shows all its rows in a box about two thirds of the window high, with its own scroll bar and its heading row always in sight. B and N scroll the box. The very long lists keep their pages with Back and Next: the decision log, connecting tickets, and any table over 1,500 rows.

**What to look for.** Reports, All airlines: drag the edge of a heading, then reload; the width stays, and *reset widths* puts it back. The Routes page's tables scroll in their own boxes. On the world map, London-Paris shows between the two circles. Start a run of 400 days, then press *Detailed study*: the box asks whether to stop the clock. Under Market study, the links save a study as a file.

* 1087 tests pass in one process (--jobs=1, PyPy, 543 s) and on four cores (222 s). Baselines unchanged.

## Build 69 (9 Nov 2026)

Richard's yes of 9 Nov 17:42Z for to-do 225, and his request of 18:08Z (226).

* **The policy chosen before day one is the policy at start (225, HIW 11.17, guide).** Load preset on the Policy page, before the first clock button, also sets the airline's *Policy at start* in the Game page's Players table, kept for new games; setting the game up again (a territory ticked, a type added) keeps the policy. Before, the table still said *by type (Off)*, and the next set-up went back to Off. After the game has started, Load preset changes only the game in progress, and the table shows *this game: Autopilot* (for example) beside a Policy at start that differs.

* **The tests use every core by default (226, README, TOOLS).** Richard 9 Nov 18:08Z: `pypy3 run_tests.py` now runs one process per core, as `--jobs=auto` did; `--jobs=1` is the run in one process.

**What to look for.** On a game not started, load Coverage on the Policy page: the status line says it is also the Policy at start, and the Game page shows Coverage in that column. Tick a territory: the airline still plays Coverage.

* 1075 tests pass in one process (--jobs=1, PyPy, 639 s) and in four (the new default, 213 s). Baselines unchanged.

## Build 68a (9 Nov 2026)

Two tests of build 68 failed on Richard's PC, where all the tests run in one process; and one button set came back (to-do 223).

* **Tick buttons before the game starts (223, HIW 10.13).** Richard 9 Nov 17:10Z: the not-started game's *Aircraft types for this game* box lacked the Start new game form's *Classic twelve*, *Standard (twelve + DC-9-10)* and *All* buttons. They are back on it until the game starts; one press ticks the types and sets the game up again once.

* **Aircraft types chosen before day one are kept (Richard 9 Nov 17:45Z).** In build 68 the All button of the *Start a new game* card ticked boxes that only Start new game sent, so the next set-up (from the Players table or the Policy page) went back to the kept types. Before the game starts that card now points to the game's own box instead of having ticks of its own.
* **The status line names a territory ticked (Richard 9 Nov 17:14Z).** Ticking or unticking a territory (or Strict cabotage) in the Players table said *Players: nothing changed* while it set the game up again; it now says *Players saved. Computer 3: territory Asia and Pacific.*
* The new 221 check set up its game from the Players table an earlier check had left behind (Player 1 and Computer 1), so the note named those airlines; it now takes its own game's airlines first.
* docs/AI_COMPANION.md was made before the last line of the build 68 entry was written; it is made again.
* 1071 tests pass in one process (as on Richard's PC, PyPy). Baselines unchanged.

## Build 68 (9 Nov 2026)

Richard's yes of 9 Nov 15:13Z for to-dos 220 and 221 (219 and 222 not yet).

* **Find knows more words (220, HIW 7.4, guide).** The Find box and the Site map also list the policy presets (type *autopilot* or *coverage*), the buttons of an aircraft's window (Sell, Refit, Assign route, Take off route) and of a chosen route (Rename, Optimize prices now, the market studies), the column headings with what each means, and answers for Keys, Help, Loans, Undo, Delete a route and the speed of the clock. A policy order is found by any word of its help. Everyday words find the program's own: *plane* finds aircraft, *ticket* fares, *delete* drop, sell and cancel, *competitors* the airlines, *old aircraft* Replace; and *fares* finds fare.
* **Set-up messages (221, HIW 10.13, BR).** Choosing Regional before the territories are ticked now says *Still to do for the Regional game: tick a territory for ...* instead of *Rejected: ...*. After *Keep the game as it is*, the Aircraft types ticks show the types the game really offers, with a line naming what waits for the next new game (*Waiting for the next new game: without DC-6*).

**What to look for.** Type *buy plane*, *sell*, *autopilot*, *keys* or *loan* in the Find box. On a game not started, untick a type after buying a DC-3, press Keep the game as it is: the box is ticked again and the line under the ticks says what waits.

* 1068 tests pass (full run, 3 processes, 1546 s). Baselines unchanged.

## Build 67a (9 Nov 2026)

Richard's go of 9 Nov 02:51Z for to-do 218.

* **No game starts silently with no policy (218, HIW 10.13, BR, guide).** When the first clock button of a game is pressed and a human airline's policy is Off, the game does not start but asks: *No policy chosen. Player 1 has no policy (Off): nothing will buy landing rights, order aircraft or make routes for it.* Choose a policy (the link opens the Policy page; or Policy at start in the Players table) and press the clock button again, or press *Play it by hand and start the game*. Off stays allowed for playing by hand, and the game asks only once. In Richard's Regional game of 8 Nov, Player 1's Policy at start was left blank (Off for a human), so its DC-3 stood at New York until the stranded stop on 8 Feb 1946.

**What to look for.** Start a new game and leave Player 1's Policy at start blank; press Next day: the date stays 1 Jan 1946 and the box appears. Load the Autopilot preset on the Policy page: the box is gone, and Next day plays.

* 1058 tests pass (full run). Baselines unchanged (the test games are played without the web pages).

## Build 67 (9 Nov 2026)

Richard's go of 9 Nov for to-dos 215 (parts a and b) and 217; part c of 215 is to-do 216, for later.

* **Find box and Site map (215, HIW 7.4, guide).** Every page's top bar has a *Find* box (key /): type a word or two and it lists the pages, sections, buttons, Explanation boxes, policy orders, reports and settings that match, each with a line on what it is; Enter opens the page at that spot, outlined and marked *▶ found:* for six seconds. The *Site map* (Utilities menu, key I) lists all of them on one page. Both are read from the pages themselves, so they keep up with new builds. The key that jumps to a page's main box is now J (it was /).
* **Not started until a clock button (217, HIW 10.5, 10.8, 10.13, BR, guide).** A game is *not started* (*▷ not started* on the top bar) until the first press of Next day, Next week, Next 1st/15th, Next month or days. Until then the Game page's *Aircraft types for this game* is a box of ticks that change only when you change them, and each change sets the game up again; so do the Players table's start choices. When you have bought, ordered or bid something that day, the game asks first: *Set up again and undo your N purchases* or *Keep the game as it is*. Until build 66 a purchase on the first day counted as the start, and the type boxes then showed only the types not yet offered, unticked.
* **The start save (217).** The first clock button saves the game, as set up, as Auto\_Start\_YYYY\_MM\_DD\_HHMMSS by the computer's clock; the latest five are kept.
* **Export to Claude with a stranded airline (67.1, Richard's report of 9 Nov).** The export failed with *UnboundLocalError: civil_from_days* whenever an airline was stranded; it works again.

**What to look for.** Start a new game: the top bar says *▷ not started*. Untick a type under *Aircraft types for this game*: the status line says the game was set up again, and the tick stays as you left it. Buy a DC-3 on the Fleet page and untick another type: the Game page asks *Set up again?*. Press Next day: saves/ gains Auto\_Start\_ files. Press / and type *split*: Enter opens the Fleet page at *Make default split*.

## Build 66 (9 Nov 2026)

Richard's go of 9 Nov 01:40Z for to-dos 213 (both parts) and 214.

* **Profit guard takes one aircraft off first (213 a, HIW 11.31, BR).** A losing route flown by two or more aircraft now loses one aircraft, the one that joined it last, which is kept off it for six months; only a route flown by one aircraft is dropped. In Richard's Regional game (all four airlines on Coverage) the Asia-Pacific airline's two DC-3s lost money together on MEL-SYD, where one had made $17,000 per month; dropping the route left both idle from November 1949, since its other airports were all beyond DC-3 range.
* **Expand by range does not wait for airports out of reach (213 b, HIW 11.4, BR).** With rank=coverage it buys only while at most two usable airports wait for service. An airport that no type you own or could buy can fly to from another of your airports no longer counts as waiting, and the decision log names it. In the same game five such airports (DRW, MNL, POM, SIN, TYO) stopped the airline from buying Adelaide or Brisbane, which its idle DC-3s could fly.
* **Market research on the Fleet page (214, HIW 10.11, BR).** The Order an aircraft panel has a *Market research* link beside *Make default split*, with an *Explanation* box on the cabin-layout table (to-do 212) that shows the layouts of your latest study.

**What to look for.** In a Coverage game the decision log of Profit guard reads *take AC0046 off route R0008d (MEL-SYD), flown by 2 aircraft* before any *drop route*. Replayed from Richard's save of 1 Mar 1950: by 1 Apr 1951 the Asia-Pacific airline held 13 airports (7 before), flew 3 routes with 3 aircraft and had $222,500; on build 64a (which plays it the same as 65b) it held 7, flew nothing and had sold one of its DC-3s.

* 1037 tests pass (full run). Baselines unchanged since build 62 (the computers play Autopilot, which has neither order on).

## Build 65b (9 Nov 2026)

Richard's go of 9 Nov 01:17Z for to-do 212, choice (c).

* **Market studies suggest a cabin layout (212, HIW 10.11, BR).** Every study, quick or detailed, now ends with *Cabin layouts on your busiest route*: for the route that carried the most units last month, each type you fly or can order within six months (whose range covers the route), with as many aircraft as the route has now, the layout of first class, economy and cargo that the Route outlook's projection says earns most, beside your own layout and the gain. First class and cargo are tried from 0 to 50% of the units each. Fares stay as the route has them. It costs nothing extra and takes about a second.

**What to look for.** Buy a quick study of any pair on the Routes page: under the study's travellers comes the table. In Richard's December 1953 game (Coverage, North America) the busiest route was NYC-PIT-CHI with 5 Viscounts: best 15/85/0 (5 first, 65 economy, no cargo), $367,098 per month, against his 8/83/9 at $337,263, a gain of $29,835; a DC-6 with no cargo would earn $403,457. Estimates run high (to-do 205), alike for every layout.

* 1028 tests pass (full run). Baselines unchanged since build 62.

## Build 65a (9 Nov 2026)

Build 65 with build 64a (to-do 210, the Regional fleet limit of 100) and Richard's yes of 9 Nov 00:56Z for to-do 211.

* **Round years on the Net worth history chart (211).** Reports, *Net worth history* wrote every year under the chart, so in a 100-year game the years ran into each other. Now it labels round years only, 1, 2, 5, 10, 20 or 50 years apart, the smallest gap that keeps it to about 12 labels, each with a small tick on the axis.

**What to look for.** In a game from 1946 to 2001 the chart's years read 1950, 1955, 1960 ... 2000; in a game of three years every year is shown, as before.

* 1024 tests pass (full run). Baselines unchanged since build 62.

## Build 64a (9 Nov 2026)

Richard's request of 9 Nov 00:04Z for to-do 210, after his build 64 Regional game (Coverage for North America, three computers on Autopilot) had 269 aircraft and 186 more on order by December 1953.

* **A Regional game has the fleet limit of 100 (210, HIW 13, BR).** Each airline may have at most 100 aircraft, orders counted, as in a Classic game. From build 54 to 64 a Regional game had no fleet limit, so an airline whose routes kept paying bought without end. A game saved by those builds keeps no limit when loaded. The value is `Regional.MaxFleetSize` in data/config.json (0 is no limit).

**What to look for.** In a new Regional game, the note under the Players table says *Fleet limit 100 aircraft per airline, orders counted*, and the Fleet page shows the count against 100. The North America airline stops buying at 100: Spend and Mix write *fleet limit of 100 aircraft reached (orders count)* in the decision log, Serve adds cities as extra stops on its lines instead (milk runs, build 63), and Replace still trades old aircraft for new ones.

* 1022 tests pass (full run). Baselines unchanged since build 62 (the test games are Classic games).
## Build 65 (8 Nov 2026)

Richard's request of 8 Nov 22:06Z for to-do 209. Only the tests change; the game plays exactly as in build 64.

* **The tests run several at once (209, README *Tests*, TOOLS).** `python3 tests/run_tests.py --jobs=auto` runs the groups of checks side by side, one process per processor core (`--jobs=4` for four). Each group starts in a fresh copy of the program with its own scratch folders and the same new game, so no group depends on what another left behind (two did, and now set up their own game). The output is printed in the usual order once all groups are done, followed by the three longest groups. Without `--jobs`, or where the operating system cannot *fork* (Windows outside WSL), the tests run in one process as before.

**What to look for.** The first line says *(full tests, 4 processes)*, the cores light up together, and the end reads *Longest groups: wl_tests ... s, build50_checks ... s, ...* above *Passed 1020, failed 0.* On a four-core computer with PyPy the full run took 562 seconds in one process and 231 seconds with `--jobs=auto`: the 3-year test game alone takes 231 seconds, and the run cannot be shorter than that.

* 1020 tests pass (full run, in one process and with `--jobs`). Baselines unchanged since build 62.

## Build 64 (8 Nov 2026)

Richard's yes of 8 Nov 18:52Z for to-dos 203 and 204, both found by the goal tests of 8 Nov (rounds 30-35, report goaltests/2026-11-08_goal_tests_round30.pdf).

* **Coverage looks at the aircraft it could buy (203, HIW 11.32).** The Coverage preset's Expand by range now uses reach=affordable, as Autopilot has since build 59. With reach=fleet an airline left with no aircraft could not start again: in a Regional game the Asia-Pacific airline sold its only DC-4 in June 1946 and flew nothing until 1954.
* **A dropped city pair waits six months (204, HIW 11.31).** When Profit guard drops a route, no policy order flies its city pairs again for six months: Route every idle aircraft neither joins nor builds a route over them, Serve plans no line or extra stop over them, and Choose and Spend leave them out when they buy. Until now only the route's aircraft were kept off, that route only, for 30 days.

**What to look for.** In a Regional game with an airline on Coverage in Asia and Pacific, it should fly from 1946 instead of standing with no aircraft (in the goal test, a DC-3 on MEL-SYD from October 1946). When Profit guard drops a route, the decision log of Route every idle aircraft says why the pair is left out: *not NYC-LAX: Profit guard dropped route R0137b on it on 01 Jul 1950 (kept off for six months, until 30 Dec 1950)*.

* 1020 tests pass (full run). Baselines unchanged since build 62.

## Build 63 (8 Nov 2026)

Richard's yes of 8 Nov 13:08Z for to-dos 201 and 202, both found by the goal tests of 8 Nov (rounds 26-29).

* **Milk runs at the fleet limit (201, HIW 11.29).** With the fleet at its limit no new aircraft can be bought, yet Serve's extend=on still compared a milk run with a new aircraft's route and passed the city by when the new route looked better. Now, at the limit, the city is added as an extra stop whenever one of your lines can take it.
* **One Serve line a month with cities=all (202, HIW 11.29).** Serve wrote a *keep serving* line for every served airport each month (81 per month in a 1955 Coverage game), so the decision log, which keeps the last 1,000 entries, held only about 12 days. Now it writes one summary line, plus a line of its own for each airport whose routes lost money last month. With a list of cities each city still gets its line.

**What to look for.** In a Coverage game (or any policy with *Serve ... cities=all*), the decision log on the 1st of each month has one Serve line, subject *all*: *keep serving 81 airports ... cities=all: 81 airports have a scheduled departure, on 64 routes, which made $5,120,400 last month; none of them is on routes that lost money* (your numbers will differ). Once the fleet reaches 100, milk runs go on: lines such as *serve HAN as an extra stop: route ... becomes ...; the fleet is at its limit, so no new aircraft can be bought for it*, and People served keeps rising after the fleet is full instead of standing still. The decision log now reaches back months instead of days, so tools/coverage_trial.py counts the milk runs again.

* 1014 tests pass (full run). Baselines unchanged since build 62.

## Build 62 (8 Nov 2026)

Richard's go of 8 Nov 03:13Z for to-dos 181-183 and 186-200 ("Be sure to document it in the build report, so I know what to look for"). Not in this build: 179, 180, 184, 185.

* **The Coverage preset (to-do 200, HIW 11.32).** Richard: "serve the largest total population, while remaining profitable overall". Autopilot with four changes: Expand by range *rank=coverage* (most people for the money, HIW 11.4), Serve *cities=all* with milk runs (*extend=on*) and *order_when_pays=on* (HIW 11.29), the new **Profit guard** order in place of Trim losers (HIW 11.31). *People served* (the population of every airport with a scheduled departure) is on the Airlines page, in the All airlines report and on the Compare page. tools/coverage_trial.py plays Coverage against Autopilot from one seed.

**What to look for in a Coverage game.** Against Autopilot from the same seed (your airline from New York against two computer airlines, four years to 1 Jan 1950), Coverage held more airports and served many more people, with about half the profit:

| Seed | Preset | Airports held | Served (with a departure) | People served | Share of the world | Fleet | Profit, last 12 months |
|---|---|---|---|---|---|---|---|
| 751980 | Coverage | 38 | 33 | 61.8 million | 35.9% | 23 | $11.6 million |
| 751980 | Autopilot | 30 | 19 | 39.4 million | 22.9% | 47 | $24.4 million |
| 669075 | Coverage | 41 | 35 | 57.8 million | 33.6% | 25 | $11.4 million |
| 669075 | Autopilot | 30 | 18 | 40.2 million | 23.4% | 45 | $24.8 million |

On the Compare page the *People served* line of a Coverage game is above Autopilot's from the first months (22.6 million against 12.2 million on 1 Jul 1946); the two come close in 1949 (41.2 against 39.1 million on 1 Jul 1949, seed 751980), and Coverage pulls away in the second half of 1949. The decision log shows Serve's orders (*order a DC-3 ... to serve PHL*) and, from 1949, a few milk runs (*serve PHL as an extra stop: route R0112a (WAS-PIT-DTT) becomes WAS-PHL-PIT-DTT*). Profit stayed well above zero, so Profit guard dropped no route in either game (*keep every route* each month). The first version of the preset, tried the same day, served fewer people than Autopilot (35.1 million at 13 airports against 39.4 million at 19, seed 751980): rights still waiting out the rights delay held its purchases back, and cities waited months for an idle aircraft. Two changes fixed it before the build went out: only usable airports count as waiting, and Serve's new *order_when_pays* setting.

* **The later 737s (186, HIW 10.8).** B737-300, -400, -500, -700, -800 and MAX 8 (28 types in the catalogue), with their last years of sale; the Game page adds types to a game in progress (*Add to this game*).
* **Cash (193, 194, 196, 198; HIW 1.2, 6.2, 6.4).** The banner shows *Cash available* (less today's queued purchases and the income tax kept back); a purchase by hand can no longer spend the tax kept back; income tax is paid on the 15th of January, April, July and October, the annual return on 15 April; the dip lines say a dip already made up has no penalty and that the count has no effect.
* **Pages (182, 187-192, 195, 197, 199; HIW 10.1, 10.12, 11.7).** Route outlook *Projected with* (189); Try a route without *Profit per aircraft* (190) and with your own route numbers (195); *Your routes* one row per route (191); the Fleet page's order line counts today's queued orders (192); each report remembers its sort in the browser (197); the end of the game can be moved or a finished game extended (199); New York is the default home base (188); a Mix trade-in waits at most a month beside the old aircraft (187); a page closed early writes one PAGE log line (182).
* **Log and tests (181, 183; HIW 1.4, docs/TOOLS.md).** Each month's CLOCK line is followed by its factors; tools/month_factors.py fits month times to them. The tests write their own log.
* 1011 tests pass (full run). Taxes-off baselines unchanged since build 60. **Taxes-on baseline changed** (tax paid on the 15th: the fourth quarter of 1948 is now paid on 15 Jan 1949, after the test game ends): [500000, 5118401, 3251489] (was [500000, 3073193, 1924623]).

## Build 61a (7 Nov 2026)

Found by goal-test round 21 (7 Nov).

* **Fleet check (HIW 1.7).** A replacement's old aircraft is often in the air when its sale is queued; the sale then waits until it lands. Build 61 still counted such an aircraft, so a normal replacement could set off the check (warning, diagnosis zip and a needless sale) when the day's check fell before the landing: every day without the weekly split, at a period's end with it. Now an aircraft whose sale waits for its landing is not counted, and the sell-down never picks one.
* 985 tests pass (full run). Baselines unchanged since build 60.

## Build 61 (6 Nov 2026)

Richard, 6 Nov 20:53Z: a test for excess fleet size that "(1) triggers a warning message without stopping the game, (2) automatically saves whatever information it can that would help diagnose the problem, and (3) package everything up to be delivered to Claude"; 22:34Z: option a, it also sells the excess; 23:51Z: go.

* **The fleet check (HIW 1.7).** At the end of each day, after the day's sales (with the weekly split, at the end of each period), an airline that owns more aircraft than the fleet limit gets a message and a red line on the Game page and at the top of its pages; the clock is not stopped. At each new high a diagnosis zip is saved, saves/FleetCheck\_YYYY\_MM\_DD\_<airline>.zip: the game saved that day, a report of how each aircraft came into the fleet (which replacement ordered it and whether the aircraft it replaced is still there), the policy's pending lists, and two months of decision log and messages. Once a month the weakest aircraft (last month's profit, connecting revenue counted, as Trim losers judges) is sold until the fleet is back at the limit. A normal replacement never sets it off.
* On Richard's 1964 save (Player 1 at 118 aircraft): the check fires on 14 Mar 1964, the zip's report lists 10 Viscounts delivered from 1955 to 1963 as replacements for just three aircraft (two DC-4s and a DC-6) that were never sold (the build 59 fault fixed in 60a), and one aircraft is sold each month: SELLDOWN61.
* **How long a month takes (Richard, 7 Nov 00:01Z, HIW 1.4).** The Reports and Map pages show the wall-clock time the last month took to play, pauses included, updated on each 1st and written to the log each month.
* **Fleet page, On order (Richard, 7 Nov 00:30Z).** A *Replaces* column says which aircraft each order replaces (sold when the new one arrives), or that it adds to the fleet (a plain order, or one whose old aircraft was already sold), and a line above the list gives the fleet once every order is delivered, against the limit (HIW 7).
* 984 tests pass (full run). Baselines unchanged since build 60.

## Build 60b (6 Nov 2026)

Richard, 6 Nov 22:38Z: "The player should be able to go from Reports>Routes to the aircraft that fly a particular route"; "The aircraft belong in the [Details] page for an individual route."

* **Reports, Routes.** An *Aircraft* column counts the aircraft flying each route now. A route's details window lists them first (*Aircraft on this route now*): type, age, on the route since, last month's departures and profit there, its share of the route's connecting revenue, the two together, Trim losers' losing months and the sale value. Each id opens the aircraft's window, where it can be moved, refitted or sold (HIW 7).
* **Reports, Aircraft (Richard, 22:44Z).** The id of each aircraft you own opens its window (with *Sell*), and its route opens the route's details window.
* 972 tests pass (full run). Baselines unchanged since build 60.

## Build 60a (6 Nov 2026)

Richard's yes of 6 Nov 20:33Z.

* **Replace and the fleet limit.** Replace orders a newer type only if it can fly out from the home base to the old aircraft's route (Richard's 100-year game reached 110 aircraft: Viscounts ordered for routes at Anchorage and Baghdad could not get there, so the old aircraft were never sold and Replace ordered again each year). A replacement that still cannot reach its route on delivery is not ordered again for that aircraft on that route, and if the fleet is over its limit the old aircraft is sold anyway (HIW 11.9). In his 1 Aug 1956 save the two pending ones are sold on 1 Oct 1956 (110 to 108).
* 970 tests pass (full run). Baselines unchanged since build 60.

## Build 60 (6 Nov 2026)

Richard's go of 6 Nov 19:35Z: Other Airlines (his idea, design note and goal tests rounds 18 and 19) and the answers Q2, Q4, Q5 and OA1.

* **Other Airlines.** Every city pair has one more offer, standing for every airline that is not in the game: seats from the historic traffic of the pair's flow (Spencer 1978 for the US, Sarames 1972 for the ICAO world flows, World Bank passenger counts to 1978), spread by each pair's demand times miles, over a load factor of 0.6. It gives way seat for seat to the game's airlines, and every estimate sees it the same way. Its fare is the reference fare until 1978, then the market fare, and it keeps its 1978 capacity. Strength 0.5 in new games (OA1 b: half in the game; full is for the Enhanced Game and the Analytical Tool, when they are built), set in the Game page's *Other Airlines strength* box for a new game and on the Settings page for the game in progress. Reports, *Other Airlines*, shows the travellers who chose it in your markets (HIW section 14).
* **Autopilot** replaces old aircraft (Replace act, Q5 a, for every airline on it, computers too; round 18: 2.1 to 2.3 times the net worth by 1964), rescues its cash (Rescue act) and, in Asia and Pacific, opens the island chains to Asia (Gateways, in an if block that replaces the preset's Gateways line, Q2 a).
* **Rescue (Q4 a).** A new policy order: each day cash is below zero it cancels orders newest first, then sells the aircraft that lost most last month, until the refunds and sales cover the shortfall (HIW 11.30). On in Autopilot and Computer, off in the other presets.
* **Stopping the clock (Richard's wording).** A new box, *the first time your policy finds no route for an idle aircraft (stops once a game; only log entries if unticked)*, on at first. Until now the *delivered with no route* box stopped the clock every time the policy could place no idle aircraft, which stopped Richard's 100-year game on 8 Dec 1953. The Game page now says that only airlines played by people stop the clock.
* **Map.** The legend draws each symbol as the map does, at the same size, scaled with the map; an airport with hardly any people (Canton Island, Wake, Shemya) has no population circle (it had a one-pixel grey dot), and the legend's population circle is a city of one million people.
* **Marking rows (Richard).** A click on a row of any sortable table marks it (★, bold, dashed outline); it stays marked through sorting, filtering, paging and redrawing.
* **Reports, Routes (Richard).** One *LF* column for the whole route (the three by class stay in the details window), and three columns that show why Trim losers keeps a losing route: *Connecting revenue*, *Profit with connecting* and *Trim losers* (kept: paid last month, too new, made by hand, being replaced; or losing N months and when it acts) (HIW 11.25).
* 966 tests pass (full run). **Baselines changed** (Other Airlines at half strength, Autopilot with Replace and Rescue): [500000, 5323754, 4348094] (was [500000, 5775649, 6525521]); split off [500000, 5082912, 4463873] (was [500000, 5935478, 6024514]); taxes on [500000, 3073193, 1924623] (was [500000, 2602216, 2158095]). With Other Airlines at strength 0 and the build 59 presets, both three-year games end exactly at the build 59 figures.

## Build 59 (6 Nov 2026)

The build 59 plan (goal tests, rounds 3-10), items 1-23, with Richard's answers D to H.

* **Travellers wait for the next flight (Richard's choice a).** Until build 58 each departure got only that day's travellers, and the travellers of days with no flight were lost. Now they wait for the next flight, up to a week, fewer the longer the wait (the same time cost as a connection): a daily service sells one day's travellers per departure, a flight every second day 1.62 days', a weekly one 2.53 days' (HIW 4.1).
* **The estimates follow the same rule.** They counted every day's demand, even on days the route did not fly, which is why MSY-YQX-LON, flown seven times per month, was estimated at +$192,000 per month and lost $40,000 to $60,000. The route outlook, Try a route, Expand by range, Choose, Serve and the computers' quick estimate now count only the travellers a route's departures catch.
* **Departures per week (Richard's choice a).** A route setting on its card: all (the default), a number, or auto, which picks each month the number with the best estimated profit and, when every number loses, flies once a week and flags the loss (HIW 2.8).
* **Serve.** "Pause" instead of "give up"; max\_loss waits for the route to settle (settle\_months, 1) before judging it; types= limits the types it may use or buy (answer D); the help's second sentence in Richard's words; the waiting-for-rights message names the Buy these first entry that already did its work.
* **Policy text.** Spaces around = no longer matter; a typed dash (– or —) between airports reads as a hyphen; Gateways chains are written ((SFO, HNL, AWK, GUM)) everywhere (single parentheses still read); a Buy these first entry in single parentheses holding cities Serve needs is warned about, in Richard's words.
* **Simpler pages.** An Explanation button for each order on the Policy page (off at first, remembered) and All explanations; Explanation boxes for Try a route and Route outlook that stay open until closed (Close, the button, Escape or leaving the page; never an outside click); the Connecting tickets table under a tick box; the Airports for sale table behind Show table once the month's airport is bought; four small bar charts of routes by length on the Compare page, with patterns and symbols instead of colours.
* **Game page.** The Territory heading is a choice, Global or Regional; under Regional each active airline must tick a territory, and Start new game names any that has none. A Strict cabotage box on each Regional row (answer H): every route must touch the airline's own territory.
* **Small fixes.** Try a route says "ATL is named twice: give two different airports" and has no stray full stop after "Did you mean …?"; the Fleet page's "not enough cash" refusal comes before the projected-loss question; Replace logs a Mix refusal once a month for each pair of types.
* **Later start's cash (Richard's yes).** Each airline starts with at least the price of the cheapest type on sale: $2,179,931 in 1965 instead of $1,082,000.
* **Expand by range's "found nothing" message.** When every route to the airports it found loses, it says so, names the best, and suggests reach=affordable only when that would help.
* **The computers start on Autopilot (answer E a)**, as a human player is told to, and Autopilot's Expand by range uses reach=affordable (answer F: the Asia-Pacific start keeps its DC-4). A game saved before build 59 keeps its computers on the Computer preset.
* The guide's new section *A Regional game in a small territory* gives six-year test results (answer I): a lower Reserve and more Spend days did not help in Europe; the Computer preset did as well or better in Europe and Latin America.
* 938 tests pass (full run). **Baselines changed** (waiting travellers, the computers on Autopilot): [500000, 5775649, 6525521] (was [500000, 2454545, 1510035]); split off [500000, 5935478, 6024514] (was [500000, 1622592, 1493133]); taxes on [500000, 2602216, 2158095] (was [500000, 777343, 981604]).

## Build 58a (5 Nov 2026)

* **Serve's money guard (Richard's choice c, both).** In the goal tests a policy told to serve London bankrupted its airline twice (ATL-YQX-LON lost about $60,000 per month, SNN-LON was estimated to lose $138,709 before it opened). Now *stop_below_reserve* (on): while cash is below the Reserve, Serve puts no aircraft on a city's route, orders none for it, and no longer keeps the last aircraft serving it in place, and says so. *max_loss* (any by default): with an amount, Serve uses no route estimated to lose more than that a month, and gives a city up for six months after a month in which its routes lost more (HIW 11.29).
* **Serve picks the best line.** New default from=best: the line with the best estimate among lines from each of your usable airports, less the cost of flying the aircraft there (in the test, BOS-CHI at $40,197 per month instead of ATL-CHI at $29,802). from=home and from=nearest stay.
* **DC-9-10 (Richard's choice a).** A short-haul jet on sale 1965-1968: 90 seats, 1,300 miles, $3,100,000 (1965), from the sources (HIW 10.8). New games offer it with the classic twelve, which have no short-haul type from 1965 to 1968; the Game page has a *Standard (twelve + DC-9-10)* button. It cannot be ordered before 1965, so games before then play as before.
* 911 tests pass (full run). Baselines unchanged: [500000, 2454545, 1510035]; split off [500000, 1622592, 1493133]; taxes on [500000, 777343, 981604].

## Build 58 (5 Nov 2026)

* **Serve these cities (to-do 174, Richard).** A new policy order, *Serve* (Routes): `Serve act cities=(LON, TYO)` keeps at least one aircraft on a route to each city once its landing rights are usable, from the home base through the airline's airports. It takes an idle aircraft, or with take=any the one whose route loses least, and when no aircraft the airline has can reach the city (a DC-3 cannot cross the Atlantic) it orders the cheapest type that can (buy=on). The last aircraft serving a listed city is left where it is by the other orders, and the decision log says each month what serving the city made. In the goal tests a policy asked to serve London never did (HIW 11.29).
* **A stranded airline is flagged (to-do 171).** An airline with no aircraft, none coming and no cash for one, or whose aircraft have flown no route for 30 days, is *stranded*: a message saying why and what to do, a red line on its pages, a STRANDED log line, and for a human airline the clock stops (HIW 1.6). In the goal tests a Pacific airline had sat idle for three years unnoticed.
* **Starting fleet per airline (to-do 172).** A later start gives each airline its five era aircraft as a fleet and one more aircraft's price in cash (1965: five Electras and $1,082,000), instead of one aircraft and the price of five. *Aircraft at start* on the Game page (auto or 1 to 20) and a position's `fleet_size =` set the number (HIW 10.9).
* **Last year of sale (to-do 173).** Each type has a last year in which it can be ordered, from the sources (DC-6 1958, Viscount 1964, B707 1978, B757 2005, B747 2023 ...); the DC-3 and DC-4 stay on sale until 1950 as war-surplus conversions. The year is announced, and afterwards the type cannot be ordered and no order or estimate offers it (HIW 10.8, with a table of the sources).
* **Expand by range's far, reworded (to-do 170):** "how many airports you may hold that your aircraft cannot reach yet (any: as many as you like; 0: none)".
* **Empty routes (Richard).** Trim losers now deletes empty routes the policy made with either judge (until build 57 only with judge=aircraft, so an Autopilot airline kept every empty route), switch `delete_empty_auto_created_routes` (on); empty routes you made go only with `delete_empty_hand_created_routes=on`. An old `delete_empty_routes` reads as the first (HIW 11.25).
* **Routes made by hand are yours (Richard).** The policy never moves or sells an aircraft on a route you made by hand; when it keeps losing, Trim losers only says so (a message, the decision log and a red line on the Routes page).
* How it works 11.17 now says that a Players-table change before the first day restarts the game (build 57b).
* 902 tests pass (full run). Baselines unchanged: [500000, 2454545, 1510035]; split off [500000, 1622592, 1493133]; taxes on [500000, 777343, 981604].

## Build 57b (5 Nov 2026)

* **The Players table counts before the first day (Richard).** Richard restarted the program, chose *Policy at start* Human_Build_57 for Player 1 and played a year, but Player 1 had no policy: the program had already started its game when it opened, and the table was for the next *Start new game*. Now a game that has not begun (still on its first day, nothing bought or queued) starts again at once when an airline's *Policy at start* or territory changes or an airline is added, and the status line says so (HIW 10.5). Once a day is played such changes are for the next new game only, as before.
* Baselines unchanged.

## Build 57a (5 Nov 2026)

* **Fix: a Regional game loaded with today's settings became a Classic game (Richard).** Loading with the box *with the settings in data/config.json instead of the save's own* took data/config.json's game type (Classic) and fleet limit, while the airlines kept their territories, so a North America + Europe airline could buy rights at Buenos Aires and Rio de Janeiro. Now every setting that belongs to the game's start stays as saved (the game type, the Regional settings, the aircraft types offered, the starting position, besides the dates, home base, cash, players, seeds and world), and a game saved after such a load becomes Regional again when loaded, with a message saying so. Rights already bought outside a territory are kept (How the game works, 10.3).
* **Fix: Start new game was refused in build 57 (Richard).** The starting types' tick boxes (DC-3, and DC-4 for some territories) are greyed because they are always offered, and a browser does not send a greyed box, so the new starting-position check (to-do 162) found DC-3 not offered: *aircraft = DC-3: the game does not offer that type*. The starting types are now always added to the types offered.
* **The Game page names the game in progress (Richard).** Richard's game with territories ticked in the Players table had been Classic since 1 Jan 1946: the table is for the next *Start new game*, and the line under it said only *Next new game: Regional*. It now also says *game in progress: Classic*, with a ⚠ warning when the two differ (HIW 13).
* Baselines unchanged.

## Build 57 (4 Nov 2026)

* **Your own starting position (to-do 162, Richard).** A new game may start on the 1st of any month (Game page, *Start date*), with the era's short-range aircraft (Viscount from 1952, Electra from 1961, B737 from 1971 ...) and the cash that buys five of them, the buying power of 1946's $500,000 ($5.41 million in 1965). A starting position, a text file written in the Game page's *Starting positions* box, also sets each airline's cash, home base, landing rights (given free unless `pay = on`) and fleet; *Save as a starting position* writes the game in progress as one (HIW 10.9).
* **Fix found on the way: later starts used 1946 prices.** Fares, the cost per passenger, landing-rights prices, incomes and the growth of travel were measured from the game's start year, so a game started in 1975 charged 1946 fares (and New York's rights cost $20,000) while its aircraft cost 1975 dollars, and the computers lost money. They are now measured from 1946 whatever the start; every earlier game started in 1946, so nothing changes for them (BUSINESS_RULES, Demand).
* **Airports page sorts by rights price (to-do 163).** Each list has its own *Sort by* box over it, with rights price highest or lowest first; no Sort button; the distance column is always *Miles from* the airport named in *Distances on this page from* (HIW 7).
* **Several territories (to-do 164).** In the Players table an airline ticks one or more territories; the first ticked is home, shown with its hub beside the box. It buys rights in all of them, the policy's *territory* condition holds for any of them, and its service score counts them together (HIW 13).
* **Ocean stepping stones are shared ports (to-do 165).** Guam, Nadi, Pago Pago, Anchorage, Bermuda, Ponta Delgada, Reykjavik, Shannon and Dakar, so any territory can buy the chain of stops an ocean crossing needs (HIW 13).
* **The Linux starter is startAirlineSim.sh (to-do 166)**: `sh startAirlineSim.sh` (README, INSTALL).
* **Try a route back on the Routes page (to-do 167)**, by the form that creates a route; it stays on Reports, Routes considered too, and the Routes page links there (HIW 7).
* **docs/TOOLS.md (to-do 168).** How to use the sensitivity tool, step by step, with its report explained, and what each maintenance tool does. The sensitivity tool now explains t only when two variants are compared.
* **The sensitivity tool starts from a position or a save (to-do 169).** `--position NAME` plays every game from a starting position, all its airlines computers; `--save NAME` goes on from a saved game, each seed replacing the save's random numbers (TOOLS 1.5).
* **Settings page and Utilities menu (to-dos 48 and 149).** Every setting of the game with its explanation from the Configuration document, for this game and for new games, changed by the Game Admin, with Reset to defaults. Settings, Messages, Log, Export to Claude, Compare and Game Admin are in one Utilities menu at the end of the list of pages; their keys still work (HIW 10.10).
* **Market studies (to-do R7b).** At the end of the Routes page, buy a study of any city pair: travellers each way by class at the reference fares, and who flies it now. Quick ($1,000 in 1946 dollars, about ±25%) or detailed ($5,000, about ±5%, with next year's market and other fares). The cost is an expense for income tax (HIW 10.11).
* **Later on 5 Nov (same zip):** the sensitivity report example in TOOLS is a table whose cells wrap (Richard), and test 155 no longer fails when the tool that unpacked the zip dropped the starters' program mark (Richard's WSL); it says how to mark them again, and checks the mark in the zip itself where the git record is.
* Baselines unchanged.

## Build 56b (4 Nov 2026)

* **The Players table always has four rows (to-do 161, Richard).** Loading a game with fewer airlines (Test\_b48\_world has three) left the Game page's table with only those rows and no way to add one back short of deleting saves/ui\_settings.json. The table now always has data/config.json's four rows: the missing ones show as Inactive, marked *new games* and *(not in this game)*, and a change there is kept for the next new game (HIW 10.5).
* Baselines unchanged.

## Build 56a (4 Nov 2026)

* **Fix: the Windows starter works from a network folder.** Double-clicked in a shared folder (a path starting with two backslashes, such as \\\\server\\share), it ran in C:\\Windows and Python could not find run.py. It now opens its own folder with `pushd`, which lends a network folder a drive letter while the game runs. Windows still shows a note first that such paths are not supported as the current directory; the game starts anyway (docs/INSTALL).
* **The Linux starter is now *Start AirlineSim (Linux).sh*** (was start_airlinesim.sh), named like the Windows and Mac ones. In a terminal: `sh "Start AirlineSim (Linux).sh"` (README, docs/INSTALL).
* Baselines unchanged.

## Build 56 (4 Nov 2026)

* **A long game no longer stops on a stuck week (Richard's Regional game, 8 Oct 1952).** The weekly split ended Player 1's and Computer 1's processes three times as stuck and stopped the clock. They were waiting for memory: PyPy put off clearing away memory the game no longer used, so the game grew by about 33 MB a game week, and each airline's process copied it. The game now tidies its memory before each week (and monthly when playing day by day): over 30 weeks of Richard's save its processes stay at about 1.5 GB instead of growing to 5.6 GB, at the same speed. A process waiting for memory or the disk counts as working, and a week still stuck three times is played in one process instead of stopping the game, with a ⚠ message, and the split carries on the next week (HIW 1.5).
* **Connecting passengers in route estimates (to-do 55c).** Route outlook, Try a route, Routes considered and every policy order that values a route count the passengers a route would carry to or from a change of plane onto the airline's other routes, in seats both flights would otherwise fly empty. Feeder routes now show what they bring to long-haul routes. A Game page switch, on for new games, off for games saved before (HIW 10.1, BR).
* **Routes considered (to-do 83).** A new report on the Reports page: Try a route (moved from the Routes page, which links to it), the best new routes between your airports with the best type and number of aircraft, and what your policy weighed this month with its runners-up (HIW 7).
* **Policy conditions regional and territory (to-do 153).** `if (regional = 1) then`, `if (territory = "Latin America") then`: one policy for Classic and Regional games, or each territory its own way (HIW 11.18, 12.3).
* **tools/sensitivity.py (to-do 154).** Plays the same game over many seeds, optionally two variants side by side, and reports each airline's spread, the difference with a verdict (real, maybe, noise) and health counts: airports bought, months with none, aircraft sold, cash dips, tax penalties (README).
* **A package for friends (to-do 155).** Double-click starters for Windows, Mac and Linux that find Python (PyPy first) or open python.org, and a one-page docs/INSTALL.pdf.
* **Expand by range says when the Reserve leaves no airport (to-do 156)**, once a month in the decision log, instead of buying nothing in silence (HIW 11.4).
* **The tax hold-back is a setting (to-do 157).** Reserve hold_tax, on by default, keeps the tax building up this month from being spent; turning it off asks you to confirm, with the reason: in a 10-seed test the computers without it bought no landing rights for 18 months and ended $1.3 to $2.1 million poorer (HIW 11.5).
* **AI companion (to-do 158).** docs/AI_COMPANION.pdf (and .md): a briefing for an AI assistant such as Claude, the latest build history and the whole manual, written again every build. Attach it to a chat and ask about the game.
* **Every hand action in the decision log (to-do 159).** A human player's own actions are logged under *By hand*, as a computer's are under *Intervention* (HIW 10.2).
* **Saving every month (to-do 160).** The game saves itself on the 1st of every month as Auto_YEAR_MONTH and keeps the latest two; your own saves are never touched (Game page, Save and load; HIW 10.3).
* Baselines unchanged.

## Build 55 (3 Nov 2026)

* **More aircraft types, chosen per game (to-do 56).** data/aircraft.json now holds 21 types: the classic twelve and the L-049 and L-749 Constellation (1946, 1947), the B377 Stratocruiser (1949), the DC-7 (1953) and DC-7C (1956), the 727-100 (1964) and 727-200 (1967), and the 737-100 and 737-200 (1968), with figures from the Wikipedia articles where they give them and estimates marked where not (How the game works 10.8). *Start a new game* has a tick box for each type and *Classic twelve* and *All 21* buttons; the choice is kept and saved with the game. The starting types are always offered.
* **Map options kept (to-do 142).** Every Map option is kept as soon as it changes, so a clock run, a stop or a redraw no longer brings back an option you had changed.
* **Every dip below zero recorded (to-do 143).** Cash going below zero, even for part of a day, gives a message naming the payment, a log line, a red line on the Game page (*Cash went below zero on 1 Apr 1949 (-$52,600): income tax $2,911,560*) and an entry in the Export to Claude.
* **The tax building up is kept back (to-do 143).** The policy no longer spends the income tax on the current month's profit before it is owed.
* **Bounced tax payment (to-do 144).** A quarterly payment the cash does not cover costs the IRS's 2% penalty (payments of $1,250 or more).
* **No page jump (to-do 145).** Pressing a clock button keeps the page and the Map where they are.
* **The too-long leg named (to-do 146).** Try a route, and assigning an aircraft to a route, name the leg that is too long with its miles, and Try a route suggests the stops back when it is the return leg.
* **Shared ports marked (to-do 147).** In a Regional game each shared port has a bold black ring on the Map, with a legend entry, and the airport lists say *⇄ shared*.
* **Regional fixes (to-do 150).** Latin America and Asia and Pacific start with a DC-4; New Orleans and Los Angeles are shared ports; the Asia and Pacific hub is Sydney; Brisbane and Auckland are new airports. In the all-computer test game to 1950, Latin America's net worth went from $0.6 million to $14.7 million and Asia and Pacific's from $0.6 million to $1.8 million.
* **Acting as a computer airline (to-do 152).** *Acting as* lists every airline, the computers marked (computer); acting as one, every action is allowed, the computer keeps playing by its policy, and each hand action is an intervention in its messages, decision log and the Export to Claude. The Game Admin's banner is clearer, and the log names Game Admin actions correctly.
* **Docs:** How the game works 6.3 and 6.4 (how faithful the accounting is), 10.8 (aircraft types), 10.2, 13; business rules, guide (ideas 14 and 15), policy design, config, design.
* Baselines unchanged: [500000, 2454545, 1510035], weekly split off [500000, 1622592, 1493133]. The 3-year game with taxes on changes, as meant, from [500000, 489635, 550529] to [500000, 777343, 981604]: the computers keep back the tax building up during the month.

## Build 54c (1 Nov 2026)

* **Fix: the program would not start (build 54b).** With a Players table that had a territory, `run.py` stopped with an error before showing the game (`AttributeError: 'NoneType' object has no attribute 'get'`, in regional.settings). The Regional settings are now read from data/config.json until the first game exists.
* **A Policy at start that cannot be used is said in the game.** When the preset chosen in the Players table has a mistake, the airline starts with the policy of its type; before, only the terminal window said so. Now the status line says it in red with the reason, the airline gets a message, and the log a PROBLEM line (HIW 11.17).
* Baselines unchanged.

## Build 54b (31 Oct 2026)

* **The Territory column decides the game type (to-do 141, Richard's design).** The *Game type* list is gone. In the Players table each airline's territory is Global, one of the four territories, or Inactive; a new airline starts on Global, and the table remembers each choice. If every active airline has Global the new game is Classic; if any active airline has a territory it is Regional. Choosing a territory for an inactive airline makes it active (the first airline Human, the others Computer); choosing Inactive makes it inactive, and an airline made Inactive gets Inactive as its territory. In a Regional game the territories chosen stay (two airlines may share one), and each active airline left on Global gets the first territory nobody has, in the order North America, Latin America, Europe, Africa and Middle East, Asia and Pacific; an inactive airline gets none. A line under the table says whether the next game is Classic or Regional and changes as you choose. Before, the territories chosen were forgotten when a game started (HIW 13).
* Baselines unchanged.

## Build 54a (31 Oct 2026)

* **Interline tickets with the weekly split, by seat blocks (to-do 139).** A Regional game no longer starts with the weekly split off. With the split on, the airlines work as under a block-space agreement: at the start of each week the partner holds, on its flights from the shared port to the destination, a block of seats per day for the first airline's passengers (the travellers expected to buy those tickets, from the week's shares; at most the first airline's own seats to the port; all blocks together at most the partner's seats onward). The first airline sells only into the block; at the week's end the passengers are booked on the partner's flights that held the seats, which get their share of the fare. Spare block seats fly empty that week. In the test game 283 passengers changed airline in 40 days with the split on, 323 day by day (HIW 13).
* **Each type's own useful life, taxes on or off (to-do 140).** Richard: the life is a matter of safety, not of taxes. Replace max_age=life now replaces the DC-4, DC-6, Viscount and Electra at 19 and the jets at 24 (the DC-3 at 29) with taxes off too, and the sale value and an order's cancel value follow each type's own life (builds 53 and 54 used 30 years for every type with taxes off) (HIW 6.2, 11.9).
* Baselines unchanged: in the 3-year test games no aircraft reaches 19 and the shorter lives move no cash (they change net worth); Classic games have no interline tickets.

## Build 54 (31 Oct 2026)

* **Regional game type (to-do 128).** Chosen on the Game page before *Start new game* (with a *Game type* list until build 54b). Each airline has a territory (North America; Latin America; Europe, Africa and Middle East; Asia and Pacific: the *Territory* column of the Players table) and its territory's hub as home base (the game's home base, Mexico City, London, Tokyo). It buys landing rights only inside its territory and at the shared ports (New York, Miami, London, Cairo, Honolulu, Tokyo, and the ocean fuel stops), which have 4 slots. Passengers change airline at a shared port on one ticket (interline); there is no fleet limit; and each airline has a **service score** beside its profit (percent of its territory's would-be travellers carried × percent of its territory's airports served ÷ annual cost in $ millions) on the Airlines page and in the *All airlines* report. Interline tickets needed the weekly split off, so a Regional game started with it off (until build 54a; HIW 13).
* **Annual income tax return (to-do 138).** On 1 April the year's return settles the tax: a loss is carried back against earlier years' tax (a refund) and then forward, for the number of years the US law of the loss year allowed (1942: 2 back, 2 forward; 1950: 1 and 5; 1954: 2 and 5; 1958: 3 and 5; 1976: 3 and 7; 1981: 3 and 15; 1998: 2 and 20; from 2018 none back, forward without limit). The monthly statement shows the return (HIW 6.2).
* **Your comments are kept (to-do 136).** The policy text is kept exactly as you wrote it: comments, commented-out orders, blank lines and blocks. A change made with the order boxes changes only that order's line and keeps the comment at its end. The policy box has a *Wrap long lines* switch (off by default) and a *Comment out / Uncomment* button (Ctrl+/) (HIW 11.28).
* **Expand by range far and bridge (to-do 135).** With reach=any, `far=n` holds at most n airports that none of the airline's types can reach yet (`far=any`, the default, has no limit; `far=0` buys none); `bridge=on` buys the airport that links a far airport to the rest (HIW 11.4).
* **Try a route (to-do 84).** A box on the Routes page values a route you type (codes or names), type by type, with the number of aircraft that earns most, using today's estimates.
* **Replace max_age=life (to-do 130).** Aircraft are replaced one year before their type's useful life ends (DC-3 at 29; with taxes on, DC-4, DC-6, Viscount and Electra at 19, jets at 24). Games saved with max\_age=29 keep it (HIW 11.9).
* **Busy port (to-do 131).** If the port is in use, run.py says which build runs there and from which folder, and offers to open on the next free port.
* **Save changes keeps your place (to-do 132)** on the Policy page instead of jumping to the top.
* **Space aircraft evenly acts (to-do 133)** in the Classic and Computer presets (`Spacing act min_aircraft=2`).
* **No stop at the start of a game (to-do 134)** for an idle aircraft that has no pair of airports to fly between yet.
* **This build history (to-do 137).**
* Help text: *per\_aircraft* has no effect when *max\_on\_order=0* (or *max\_airports=0*), since 0 means no limit.

* Baselines unchanged (the Computer preset already spaced new routes: spacing has been on for new routes since build 34).

## Build 53 (30 Oct 2026)

* **Depreciation and income tax (to-do 4).** *Taxes and depreciation* switch on the Game page, on in new games. Aircraft depreciate over their type's useful life (DC-3 30 years; DC-4, DC-6, Viscount, Electra 20; jets 25); the airline pays the US corporate top rate of the year on profit less depreciation, monthly worked out and paid each quarter (1 January, April, July, October), losses carried forward; tax owed counts in net worth (HIW 6.2).
* **Airports in three rows (to-do 126)** on the Airlines page: in use, usable but not in use, not yet usable.
* **Policy changes while the clock runs (to-do 127)** take effect at once instead of waiting for the run to end.
* **The map redraws in place (to-do 129)** when you zoom or pan; the page no longer jumps to the top.
* Baselines (taxes off) unchanged; the 3-year computer game with taxes on ends with cash [500000, 489635, 550529].

## Build 52 (29 Oct 2026)

* **To replace (to-do 118):** the Fleet page orders an aircraft to replace one of yours, even at the fleet limit; on delivery it takes the old one's route and the old one is sold. Choose `at_limit=trade_in` trades in the weakest aircraft when a new one earns more.
* **Retire at 29 (to-do 119):** Replace max\_age, applied even with Replace off.
* **Save changes panel (to-do 120)** on the Policy page (Save changes / Cancel, can be dragged).
* **Map (to-dos 121, 122, 125):** plain numbers for aircraft counts, zoom and pan (wheel, drag, buttons, keys), filter by aircraft type or short / long haul.
* **Expand by range reach=any (to-do 123)** and **ask\_when\_none=always (to-do 124).**
* Baselines unchanged.

## Build 51b (29 Oct 2026)

* Pages open at once while the airlines' processes play a week of the weekly split, showing the game as it was when the week began (HIW 1.5).

## Build 51a (28 Oct 2026, documents only)

* The guide is renamed FIRST\_YEARS\_GUIDE, with a new section *The Policy page, box by box* (six pictures); HIW 11.28 describes the Policy page part by part.

## Build 51 (28 Oct 2026)

* Weekly split watchdog: an airline process that gets stuck is ended, logged with its stack and its week played again; the web pages run on a fixed pool of threads; the airline processes free the port (the cause of Richard's hang under PyPy on 8 Dec 1947).

## Build 50a (28 Oct 2026, documents only)

* Every order's subsection in HIW 11 has a *Settings* table with every value of every setting and its default (made by tools/doc\_tables.py).

## Build 50 (28 Oct 2026)

* **Weekly split (to-do 108, second part):** the game plays a week at a time with each airline in a process of its own (about twice as fast on four cores). Travellers are shared among the airlines at the start of each week. *Weekly split* on the Game page, on by default (HIW 1.5).
* Baselines: the 3-year game with the split on ends with cash [500000, 2454545, 1510035]; with it off, as before, [500000, 1622592, 1493133].

## Build 49 (28 Oct 2026)

* **The clock runs in the background (to-do 108, first part):** every page can be read during a long run and shows the last finished day in a ▶ bar; *Stop* (key S) ends the run at the end of the day; buttons that would change the game are held until the run ends.
* **Architecture documents (to-do 57):** docs/ARCHITECTURE and docs/DODAF, with UML and DoDAF diagrams.
* Baselines unchanged.

## Build 48 (28 Oct 2026)

* **Seed (to-do 101):** Specified (12345) or from the clock, saved with the game.
* **Keys (to-do 102):** a key for every page (1 to 9, 0, T, E, L) and the main buttons; ? lists them.
* **Refusals say how to fix the problem (to-do 103).**
* **The Preset list remembers the last preset (to-do 104)** and loads nothing until *Load preset*.
* **Expand by range:** usable airports first (to-do 114); rank=profit, population or market and regions=any, home or a list (to-do 116); stops the clock only once when no rights order finds an airport (to-do 117).
* **Shuffled world (to-do 115):** each airport's population and income dealt at random within its region or worldwide, with its own seed; the map's *show size* draws a circle whose area is proportional to the population.
* Baselines unchanged.

## Build 47 (27 Oct 2026)

* **The Computer preset (to-do 105):** the computer airlines' rules are policy orders anyone can read on their Policy page (new settings for Expand by range, Reserve, Spend, Choose and Trim losers, and the Auctions order).
* **Expand by range values a pair only with a type that can get there (to-do 109).**
* **Analysis record and Compare page (to-do 110):** airlines side by side month by month (money, buying, types, routes, policies), also with another saved game.
* Choose counts the months waiting for delivery (to-do 111); feeder credit only for seats otherwise unsold (to-do 112); Go to box on long tables and keys B / N (to-do 113); the routes table's filter also filters the map.
* Baselines unchanged.

## Build 46 (26 Oct 2026)

* **Cleaner buying orders (to-do 107):** Reserve, Spend, Mix, Choose and Trim losers replace Cash floor, Fleet mix, Buy mix and Order aircraft (old policies are converted once, with a report). Every order is listed once in a policy.
* **Reachable routes (to-do 106):** Choose plans only routes a new aircraft can reach from the home base.
* Baselines unchanged.

## Build 45 (25 Oct 2026)

* A repeated order line is commented out and sent back (to-do 95); line numbers in the policy boxes, and a refusal shows the line (96); jumps stop below the top bar (97).
* Order aircraft type=biggest\_profit (98); min\_profit=any (100).
* Replace sizes a route's new aircraft to its passengers and can close the weakest routes a newer type can take over (99).
* Baselines unchanged.

## Build 44 (24 Oct 2026)

* Errors beep and show in a red box marked ✖ (to-do 88); wrapped lines pasted from a PDF are joined (89); range warning (90); airport names in policy lists (91); *Find an airport* (92); unsaved policy text kept in the browser (93); Buy also lists (94).
* Baselines unchanged.

## Build 43 (24 Oct 2026)

* Cash floor months=0.5 by default; Alert once / Alert always (78.2); *Policy at start* in the Players table (79); Order aircraft counts rights bought and idle aircraft (80); red banner for policy questions (81); no silent months (86a, 86b); guide Walkthrough 3 notes (87).
* Baselines unchanged.

## Build 42 (20 Oct 2026)

* **Buy mix:** a counted split of purchases between short and long haul; count=all.
* Baselines unchanged.

## Build 41 (20 Oct 2026)

* **If blocks and fleet mix (to-do 72):** `if ... then ... else if ... else ... end if` in a policy, nestable; aircraft roles (short / long haul); Fleet mix; Replace same\_role or alternate.
* Baselines unchanged.

## Build 40 (20 Oct 2026)

* Policy fixes 40.1 to 40.7: Replace renamed MaxAircraftReplacedPerMonth, a replacement may go over the fleet limit until the old aircraft is sold, tagged replacements follow their aircraft, Buy these first edits, Improve routes no longer flip-flops.
* Guide Walkthrough 3 (1946 to 1949); diagrams in the policy design.
* Baselines unchanged.

## Build 39 (20 Oct 2026)

* **Policy phase 3:** landing-rights orders (Buy these first, Gateways, Expand by range), cash floor, aircraft orders, Replace, multi-stop lines, express routes, Rebalance, Improve routes, repositioning flights that sell tickets; items 38.2 to 38.14.
* Baselines: [500000, 1622592, 1493133]; shared save [500000, 123940, 359041].

## Build 38a (19 Oct 2026, documents only)

* The docs folder holds every document (guide, business rules, policy design) as text and PDF.

## Build 38 (19 Oct 2026)

* **Modules (to-do 59):** actions.py split into rights, fleet, routes, tickets and airlines, with a table of which module may change which part of the game, and a test that checks it.
* Policy reasons say "maximum estimated monthly profit added" (37.1); guide tables for every 1st (37.2); screens usable by colour-blind players: player symbols × △ + ▽ on the map, Players table and charts, marks beside coloured rows (37.3).
* Baselines unchanged.

## Build 37 (19 Oct 2026)

* Human airlines optimize prices every month by default (to-do 61); Export to Claude without the link box (63); the Players table keeps each change at once (64); Route outlook "Not on a route yet" (65); the policy judges two-airport routes by their projected profit and keeps an aircraft off a route you took it off (66); Assign route flies empty to the nearest stop first (67); amber and red rows with marks (69); tests name the build.
* Baselines: [500000, 1539211, 1509242]; shared save [500000, 121916, 358589].

## Build 36a (19 Oct 2026)

* Fix: the Game page no longer fails after a restart when the settings file holds empty values.

## Build 36 (17 Oct 2026)

* Purchases count today's queued spending (to-do 51); *Bring back* for dismissed proposals (G1); *Load preset* (G6); ferry\_margin hidden while ferry is off (G7); *Next 1st/15th* (G11); hover tips on columns and reports (44); competitors' aircraft and best type in the route outlook (52, 53); aircraft window in two columns (41); Miles column in route prices (42); tickets of up to 4 legs (46); load a game with the current settings (47).
* Baselines unchanged.

## Build 35 (16 Oct 2026)

* **Policies, design phases 1 and 2:** standing orders Route every idle aircraft (with ferry flights), Re-price and Space evenly, each Off, Suggest or Act; the Policy page with presets, text and a decision log; computers play the Classic preset.
* Baselines: [500000, 1548539, 1376254].

## Build 34b (16 Oct 2026)

* One aircraft window and one route window, reused; a window with unsent changes asks before it is replaced.

## Build 34a (16 Oct 2026)

* The order warning looks ahead: projected route profits plus the new aircraft's best city pair.

## Build 34 (16 Oct 2026)

* Detour limit for through and connecting tickets (to-do 39); three months below zero before bankruptcy and a warning before an order (30); cancel an aircraft order (38); aircraft details window (26); demand table in the route details window (27); windows keep their size and place (28); sold aircraft in reports (29); *Optimize all now* (32); route outlook with projected profit and aircraft advice (33); spacing on for new routes (34); map per airline (35, 37); Game Admin view (22); Export to Claude (25).
* Baselines: shared save [500000, 518956, 321828].

## Build 33b (15 Oct 2026)

* Fix: even spacing per stop, not per airport (a route that calls twice at one airport no longer grounds an aircraft).

## Build 33a (15 Oct 2026)

* One Players table on the Game page, kept between runs (to-do 31).

## Build 33 (15 Oct 2026)

* Route details window from the Routes report, opened by a double click and reused.

## Build 32 (15 Oct 2026)

* Bermuda listed under B (to-do 18); one line per route in the Routes report (19); aircraft with no route named in every page's header (20); delete box lists only routes with no aircraft (21); map aircraft counts (23); new aircraft types announced (24).
* Baselines unchanged.

## Build 31 (12 Oct 2026)

* Hourly and departure costs raised in step with the bigger cabins of build 30.
* Baselines: [500000, 48761, 348762].

## Build 30 (12 Oct 2026, first Python-only build)

* The DC-6 (from 1948); the DC-3 at 32 cabin units and the DC-4 at 86 (to-do 15); Gander and Shemya (to-do 16); computers judge airports with the types they can afford.

## Build 29 (12 Oct 2026, last build of both versions)

* Even spacing in time order; the monthly landing-rights draft on the 1st in a random order (to-do 14).
* Baselines: [500000, 88394, 340386].

## Build 28 (12 Oct 2026)

* Batch D: route changes with refunds for bumped passengers, even spacing (to-do 1), first come, first served seats until 1978.

## Build 27 (12 Oct 2026)

* Sold-out offers are left out of the passengers' choice.

## Build 26 (12 Oct 2026)

* The *Debug* switch: the game checks its own bookkeeping at the end of every day and stops with a save if a check fails.

## Builds 21 to 25 (12 Oct 2026)

* One saved-game format (JSON) for both versions (21), and fixes to it in the Wolfram version (22 to 25).

## Build 20 (12 Oct 2026)

* Fleet page: Assign keeps the chosen route; clicking an aircraft selects it without reloading the page.

## Build 19 (11 Oct 2026)

* Demand by trip in the Routes report (R7a): wanted, flew, no seat, from full flights, other airline, stayed home. From this build both versions share one build number (the Python build 12 was renamed 19).

## Before build 19

* Builds 15 to 18 (11 Oct 2026, Wolfram version only): speed work, six game months from 360 s to 47 s with identical results. The Python version is a port of the Wolfram version as of 8 Oct 2026.
