# AirlineSim: User's manual

_Version of 7 Dec 2026, build 104b. The same text is in docs/USER_MANUAL.pdf._

This manual is for someone who has never played AirlineSim. It says how to install and start the game, what is on the screen, how to play a first game by hand, what each page is for, and how to save, play with friends, and get help. It does not repeat every rule: where you want the detail, it names the section of *How the game works* (HOW\_IT\_WORKS, written "*How it works* 10.3" below), which comes with the game in the docs folder.

The pictures come from a Classic game started on 1 January 1946 with test seed 4242. Your figures will differ, since every new game takes a new seed, but the pages are the same.

## 1. What AirlineSim is

You run an airline from 1946 (or a later year you choose) until 2010. You start with $500,000, one DC-3, and landing rights at your home base, New York by default. With them you:

- **buy landing rights** at other airports, one airport per month;
- **make routes** between airports where you hold rights, and put aircraft on them;
- **buy aircraft** as new types come on sale, from the DC-3 to the Boeing 747 and the Airbus A330;
- **set fares**, or let the game set them for you each month.

Travellers between every pair of cities choose among the airlines that fly them, by fare, by how often they fly, and by the time of day. Up to three computer airlines compete with you, and an invisible competitor called **Other Airlines** stands for every airline not in the game. History drives the world: cities grow as they really did, fuel costs what it really cost, and fares are regulated until 1978.

The game is typically won by **net worth**: cash, plus what your aircraft and landing rights would sell for, less the tax you owe. However, you may choose to aim at another objective, such as the portion of total population served (coverage). Coverage is shown as *People served* on the Airlines page and in Reports, *All airlines*.

You play one day at a time, or a week, a month or a year at a go. Nothing happens while the clock is stopped, so you can take as long as you like over each decision.

## 2. Installing and starting

AirlineSim runs on your own computer and you play it in your web browser. It needs one free program, Python 3. There is no online account and nothing to pay.

1. **Unzip** the game you were sent (for example `AirlineSimPy_2026_12_07_build104b.zip`) into a folder of your choice.
2. **Start it** by double-clicking *Start AirlineSim (Windows).bat* on Windows or *Start AirlineSim (Mac).command* on a Mac. On Linux, type `sh startAirlineSim.sh` in the game's folder. If Python is missing, the starter opens python.org so you can install it.
3. **Your browser opens** at http://localhost:8000 with the game in it. If it does not, open that address yourself. If another program already uses port 8000, the black window says so and offers the next free port.

The one-page *Installing AirlineSim* (docs/INSTALL.pdf) has the details for each kind of computer, how to update to a new build, and what to do if something goes wrong.

**Stopping.** Choose *Utilities, Save and quit* and answer *OK* to the question that follows. The game saves itself as *Auto\_Quit* and stops, and you can close the browser tab. Next time, the first page offers *Go on with it* to carry on where you left off. (Closing the black window, or pressing Ctrl+C in it, also stops the game, but then only the latest monthly save is kept: see section 8.)

## 3. Choosing a way to play

Each time the program starts, it asks which way you want to play.

![The start page, with the What each way shows box open](images/manual_way.png)

Press **What each way shows** for a table of the pages and settings each way gives; the box opens to the right of the three buttons (over them, in a narrow window), and *Close* (or Esc) shuts it.

- **Classic** is the game by hand, as the original 1946 game was, and the way this manual's first game is played. In Classic mode, you perform each basic action by hand, which is the best way to learn what they do.
- **Enhanced Game** adds **policies**: standing orders that buy landing rights and aircraft and fly the routine for you, so a long game moves faster. It also offers starting positions and Regional games, where each airline has its own part of the world.
- **Analytical Tool** shows every setting and the tools for studying how airlines do. It is meant for experiments, not for a first game.

The rules are the same in all three. The way decides only which pages and buttons you see and the settings a new game starts with, so a game started in one way opens in another. You can change the way at any time with *Utilities, Way to play* or the *Way to play* link at the top of every page (*How it works* 15).

## 4. The screen

Every page has the same top bar.

![The top bar on 2 May 1946](images/manual_top.png)

On the left:

- **The date** of the game, and *▷ not started* until you first press a clock button.
- **Acting as**: the airline you are playing. With several people at one screen, each picks their own airline here.
- **Cash in bank**: the money in the bank, the figure the reports show.
- **Cash available**: what you can spend now. It keeps back the income tax building up during the month.
- **The build** and the engine that plays the days (the faster C++ engine, or Python on a Mac).
- **The time line** (on every page but Combined): how long the last day, week, or month took to play on your computer. A month takes from under a second to a minute or more, depending on the computer and on how many aircraft fly.
- **The status line**, in blue: what your last action did. Every action you take is *queued* and happens at the end of the current day, so the line says *Queued: ...* until you play a day.

On the right:

- **The clock buttons**: *Next day*, *Next week*, *Next 1st/15th*, and *Next month*. The box beside them plays a number of *days*, *weeks*, *months*, or *years* when you press *Play*. *Stop* (key Q), under *Play*, ends a run at the end of the day being played; while the clock is stopped it does nothing.
- **Find**: type a word or two (*sell aircraft*, *fares*, *tax*) and pick from the list to jump to the place on any page that holds them.
- **Text A− A+** makes the text smaller or larger.
- **The pages**, each with its key, in the order you use them: 1 Game, C Combined, 2 Airports, 3 Routes, 4 Fleet, 6 Airlines, 8 Reports, 0 Map, K Dashboard, and in the Enhanced Game 5 Policy and 7 Auctions. The *Utilities* menu at the end holds Messages, the Site map, Way to play, and Save and quit. It also lists the Game Admin's items (Settings, Compare cores, Log, and Game Admin), which a first game does not need. *Export to Claude* is a button at the bottom of the Game page (section 10).

Before you choose a way to play, the page list is longer: it shows every page of every way.

Below the top bar, an orange line warns you of anything that needs you: an aircraft with no route, cash sitting idle, landing rights you asked for but did not get. Its link takes you where to fix it. An error (the game refused what you asked) is shown in a red box marked ✖, with a beep. To turn the beep off, untick **Beep on errors** under *Sound* on the Game page.

**Keys.** D, W, and M play a day, a week, and a month; H plays to the next 1st or 15th. The number and letter keys open the pages. Press **?** on any page for the full list, including the keys of that page's main buttons. Keys work only while you are not typing in a box; Esc leaves a box.

**Explanations.** Many headings and buttons show a short explanation when you rest the pointer on them, and the larger boxes have an *Explanation* button.

## 5. Your first game, step by step

This section plays the first months of a Classic game by hand. It takes about twenty minutes.

Start the program and press **Classic** on the first page (section 3). Until you choose a way to play, the clock buttons and the other pages do not work.

The pictures in this section follow one example game, started on 1 January 1946 with test seed 4242, against three computer airlines. Your figures will differ, but the steps are the same.

### 5.1 Set up the game

Open the **Game** page (key 1). The **Players** table at the top lists the four airlines. At first it has you as *Human*, one *Computer*, and two *Inactive* airlines, with an orange reminder that the inactive ones will not play.

![The Game page's Players table and Start a new game](images/manual_game.png)

- Set your airline's **Type** to *Human* and give it a name if you like.
- Set each of the other three to *Computer* to play against it, or *Inactive* to leave it out. A first game against one or two computers is gentler; the example game switched the two inactive rows to *Computer* and plays against three.
- **Months** is how often each airline's fares are set by the game: 1 (every month) is the default choice for human players, 3 for computers.

The **Explanation** button beside the table opens the details (when a change takes effect, and what Months does) in a box you can move or close.

A change in the table is kept at once and sets the game up again, so you need not press *Start new game*; the status line then names a new seed, which stays fixed from your first clock press. *Start a new game*, further down, is for changing the home base (a list), the last year (a box), or the start date (a box below them, written as 1946-01-01, always the 1st of a month): set them, then press *Start new game with the players above*.

### 5.2 Day one: buy landing rights

Before you can fly anywhere, you need landing rights at the other end. Open the **Airports** page (key 2).

- Each airline may buy rights at **one airport per month**. On the 1st of every month the airlines take turns in a new random order (the *draft*).
- Each airport other than the home base has room for **two airlines**. Once two hold rights there, it is full for everyone else. Good airports go early.
- Rights become usable only **after a wait**: one month in January 1946, but the wait grows quickly as airports get busier (in the test games, nine months by November 1946). The **?** beside *Landing rights* says when rights bought today become usable, and what the wait would be next month. This is why it pays to buy every month from the start.
- An airport's **price follows its market**: its people times their income. A cheap airport may be cheap because few people fly from it.

The lines that explain all this are behind that **?** button: rest the pointer on it to read them, or press it for a box with a *Close* button. The **?** beside *Distances on this page from* says what that box does.

Choose an airport in the **First choice** box and press *Submit choices* (key Y; on days other than the 1st, when only the First choice box is open, the button is *Buy*). The list holds every airport in the game world that you may buy, nearest first; *Airports for sale, sorted by* offers other orders, and *Show table* lists the same airports as a table. The example game bought Chicago (CHI), 711 miles from New York, for $7,859. The page then looks like this:

![The Airports page on 1 January 1946, after queuing Chicago](images/manual_airports0.png)

The button sits on its own row under the two boxes, and once the month's purchase is made that row says *Bought this month* with the airport. The box keeps your choice, with a *Cancel* button beside it, which takes the purchase back until the day ends (so does *Cancel* under *Waiting for the end of today*, at the bottom of the page); the box is then empty again.

**A second choice is optional.** The **Second choice** box, under the first, is a fallback for the draft on the 1st of a month: if the airlines before you in the draft fill your first choice, the game buys the second one instead. You need not use it. With only two airlines, or when your first choice has no other buyer, leave it alone. On other days of the month it is greyed out, since a purchase is then made at the end of the day, first come, first served. On the 1st, both boxes are open and share one button, *Submit choices* (key Y), which sends both at once: the first choice is bought and the second queued for the draft. Either box may be left at *choose an airport*.

**Which airport?** Big cities within your aircraft's range are the safe choice. A DC-3 flies 1,000 miles, so from New York it reaches Chicago, Washington, Boston, Detroit, and Atlanta, but not Los Angeles. The **Routes** page's *Try a route* (section 5.4) tells you what a route would earn before you buy anything.

### 5.3 Start the clock

Press **Next month** (key M). The game plays to 1 February, and your rights at Chicago become usable that day. The first months of a game may take longer to play than later ones while the computer airlines set up. (In the Enhanced Game, the first clock button first asks whether you want a policy or to play by hand.)

Every day, at the end of the day, the game makes the purchases and changes you queued, then flies every aircraft and sells every ticket. On the 1st of every month it also saves itself (section 8).

### 5.4 Try a route, then make it

Open the **Routes** page (key 3). **Try a route**, below *Create a route*, estimates any route before you make it: type two or more airports, such as `NYC-WAS` or `New York, Chicago`, and press *Try*.

![Try a route for New York - Washington on 3 February 1946](images/manual_try.png)

For each aircraft type on sale it gives the best number of aircraft, the profit per month with one aircraft and with that number, the revenue, the passengers per month, the fare it used, and the price of each aircraft. The *Connecting* column counts travellers who would change to or from your other routes, and the *Best* line under the table names the best choice. It also says what it cannot know: here, that you hold no rights at Washington yet, and that an aircraft ordered today would arrive only in May, when computer airlines might fly the same pair.

To **make a route**, choose its first and second stops under *Create a route* and leave the other boxes at *-* (you may only choose airports where your rights are usable), give it a name if you like, and press *Create*. *Periodic (repeat)* flies the airports in order and back again, over and over; that is what you want almost always. A route may have up to eight stops. A route must spell out all its legs in order. For example, the last leg of NYC-CHI-DFW is DFW-NYC. A return via CHI must be explicit: NYC-CHI-DFW-CHI. The example game made New York - Chicago and named it *Lakeshore*.

The route is only queued: it exists from the end of today. **Press Next day (key D)** before you put an aircraft on it.

**Orders wait for the end of the day.** Buying landing rights, making a route, ordering an aircraft, and putting an aircraft on a route are all orders that the game carries out at the end of the current day. Each page lists its waiting orders at the bottom, under *Waiting for the end of today*, where *Cancel* takes one back before the day ends.

### 5.5 Put an aircraft on it

Open the **Fleet** page (key 4). Your aircraft are listed under *Your aircraft*. An aircraft without a route shows **none ▾** in its *Route* column: click it in the aircraft's row, and a list of your routes opens in the table. Choose the route (in the example, *R0001 Lakeshore (NYC-CHI), repeats*), and the assignment is queued at once.

![Choosing a route for AC0001 in the Route column](images/manual_fleet_pick.png)

(You can also click the aircraft's id, AC0001, to open its window in a second browser window, choose the route there and press *Assign route*, key A.) Advance the clock a day (key D), and the aircraft starts to fly the route. An aircraft that is not where its route begins flies there first, provided that the airports on the way are ones where you hold usable landing rights and each leg is within the aircraft's range. That flight carries passengers to its stops but earns no mail pay. If the aircraft is not able to reach its route, it waits where it is, and the orange line under the top bar and a message say so.

The game sets the route's **fares** at the end of the day an aircraft joins or leaves it, and on the 1st of every month. You can set them yourself on the Routes page: choose the route under *Route* and press *Choose*; the fares panel opens lower down the page. Fares are capped at 1.5 times a reference fare until 1978, when the market is deregulated; the panel shows the reference fare and the cap for first class, economy, and cargo.

### 5.6 Order more aircraft

One aircraft is a small airline. Order a second one, step by step, on the Fleet page under **Order an aircraft**:

1. **Choose the type** in the first box. Each line gives the type's price, range, seats ("units", where a first-class seat counts for more than one in economy), speed, and when it would arrive if ordered today. Leave it at **DC-3**, $100,000 in 1946, which arrives about 1 May 1946. Prices rise over the years (the DC-3 cost about $124,000 by the end of 1948).
2. **To replace**: leave it at *none: a new aircraft*. (With an old aircraft chosen here, the new one takes its place and the old one is sold on delivery.)
3. **Route on delivery**: choose your route, *R0001 Lakeshore (NYC-CHI)*. The new aircraft joins it the day it arrives. With *none*, it waits at your home base, and the clock stops on its arrival to tell you.
4. **First, Economy, Cargo** split the cabin. Leave the default (10%, 80%, 10%); *Make default split* keeps a split of your own for later orders.
5. Press **Order** (key R).

The order is queued, and the price is taken off *Cash available* at once. The blue status line, and the list *Waiting for the end of today* at the bottom of the page, show the queued order; the line under the boxes says how much cash is left:

![The Fleet page: a DC-3 ordered for the Lakeshore route](images/manual_fleet.png)

**Now order one or two more** the same way. The boxes keep your last type and route, so notice them before you press *Order*. The example game above ordered a third DC-3 the same day, with *Route on delivery* left at Lakeshore, and bought landing rights at Washington (WAS) on the Airports page.

**You cannot spend more than you have.** Choose a type you cannot afford, and the line under the boxes says so before you press *Order*. Press it anyway, and the game refuses the order in a red box. Here the example game tried a DC-4 at $400,000 with $289,701 left:

![The order refused: not enough cash](images/manual_fleet_refused.png)

What else to know about orders:

- An aircraft is **paid when you order it** (at the end of the day) and delivered at your home base after the maker's lead time, months later.
- *On order*, below your aircraft, lists your orders once the day has ended, with their delivery dates. You can change an order's route on delivery there, or cancel it for a refund of the aircraft's sale value, a little less than you paid.
- An airline may own at most **100 aircraft**, orders counted.
- The **Explanation** buttons on the Fleet page open the details of each part.

In the example game, Washington's rights became usable on 1 March 1946; the Airports page's *Your airports* table shows it under *Usable from* and *Status*:

![Your airports on 1 March 1946](images/manual_airports_was.png)

The player then made a route New York - Washington named *Capital*, played a day, and in *On order* changed the third DC-3's route on delivery to Capital.

### 5.7 Read how you are doing

Open the **Reports** page (key 8). The **Monthly statement by aircraft** shows, for last month, each aircraft's flights, hours, passengers, and load factor (how full it flew), then its revenue (passengers, cargo, and mail pay) and costs (flying, departure fees, handling, and ownership), the cash for the month, and depreciation and income tax. Choose the month and press *Show*; the latest completed month is chosen at first. *Cash available* in the top bar is a little lower than the cash in the statement, because it keeps back the income tax owed.

![The monthly statement for May 1948](images/manual_reports.png)

In the example shown here, in May 1948, the two Chicago aircraft flew full and made $70,512 each; the Washington aircraft flew 74% full and made $25,534. Together they made $166,558 before depreciation and tax.

The other reports in Classic are **All airlines** (every airline's cash, net worth, fleet, routes, and airports side by side, and net worth part by part), **Routes**, **Aircraft**, **Routes considered** (with *Try a route* and the route study), and **Net worth history**, a chart of every airline month by month.

### 5.8 What the example game teaches

The example player shown below stopped there: three DC-3s, two routes, and from 1946 to mid-1948 nothing more. By June 1948 the player had $3.2 million in cash and a net worth of $3.3 million. The three computer airlines had each bought 24 to 27 aircraft, flew 15 to 22 routes, and were worth $11.3 million to $12.9 million each.

![The Dashboard on 2 June 1948, with the Map (North America), Net worth history, and All airlines panels](images/manual_dashboard.png)

A new Dashboard shows only the Map; the example added panels for Net worth history and All airlines with *Add a panel*.

Cash in the bank earns nothing. The orange line under the top bar said so, and offered a route study, which costs a few thousand dollars:

![The orange line on 2 June 1948: cash idle 26 months](images/manual_orange.png)

*Not now* hides the line until next month. A second orange line tells you when a new aircraft type is coming. An aircraft that pays its way earns its price back in a year or two, so the usual way to grow is to keep buying aircraft and landing rights as fast as cash allows, and to keep each aircraft on a route that pays.

## 6. The pages

### Game (key 1)

The **Players** table, **End of this game** (change the last year of the game in progress), **Start a new game** (home base, start date, last year, and a real or shuffled world), **Route advice** (a switch: on, the game suggests routes for you; off, the default, you find them yourself), the switches for when the clock stops by itself, and **Save and load** (section 8). *How it works* 10.

**Route advice off or on.** Finding the good routes yourself, from the Map and *Try a route*, is much of the fun, so advice is off at first. With it off you can still buy a **route study** (Reports, Routes considered), which ranks the best new routes between your airports. Turn advice on if you would rather the game did the searching (*How it works* 10.15).

### Combined (key C)

The page a Classic game is played from: choosing Classic, or starting a new Classic game, opens it. Three columns side by side hold most of what a month needs, so you seldom leave the page.

- **Airports**, on the left: the *First choice* and *Second choice* boxes for landing rights, *Your airports* (a box six rows tall: scroll it with its scroll bar, at its right, for the rest; *Usable from* gives the date each airport became or becomes usable, with *(p)* after it while still pending), and **Small map**, which opens a small map in a box over the page, of the region chosen in its *Region* list (North America at first; Europe, Asia and Pacific, World, and the Map page's other regions; the choice is kept): every airport's code, the holders' symbols at the airports where airlines hold rights, and your own routes. Click the map to open the Map page.
- **Routes**, in the middle: *Try a route*, whose answer opens in a box over the page (*Last try* opens it again until you leave the page); **Route outlook**, which opens the outlook in a window of its own that can stay open beside the game, with *Close*; then *Create a route*, and **Your routes**, a list in a box over the page.
- **Fleet**, on the right: *Order an aircraft*, then **Your aircraft** and **On order**, each a list in a box over the page. Choose a route for an aircraft right in its Route column.
- **Aircraft without a usable route:** from the fourth month of the game on, the Combined page names them in a box that opens over the page (the other pages show a red line instead). Close it; it opens again the next day while any aircraft is still without a route.
- **Errors and the status line:** on the Combined page the status line beside the game date shows only the first sentence of the last message, on one line (rest the pointer on it for the whole message). An error opens whole in a box over the page, with Close, so the columns never move; the other pages show it in a red box under the top bar.

What you queue today waits at the bottom of its own column, under *Waiting for the end of today*, each with *Cancel*: landing rights under Airports, aircraft orders and sales and route assignments under Fleet, and everything else under Routes.

The lists' boxes open over the page, so the page itself never moves; drag a box by its title bar, and close it with *Close* or Esc. A box left open stays open when the page comes back after a button. On a narrow screen the columns keep their width and the page scrolls sideways. The Airports, Routes, and Fleet pages are still there, with every detail.

### Airports (key 2)

Buy landing rights, see your airports and when each becomes usable, and with *Show all airports* every airport with its price, growth, slots, and holders. Distances are from the airport you choose at the top; the airports for sale are listed nearest first, and their table is behind *Show table*. The lines that explain landing rights, the draft, and the market are behind the **?** buttons: rest the pointer on one to read it, or press it for a box with *Close*. *How it works* 1.3, 10.16.

### Routes (key 3)

Create routes, *Try a route*, and look after the routes you have: rename one, set its fares by hand, optimize them now, space its aircraft evenly, tick *Keep last* so that no policy takes its last aircraft, changes its stops, or deletes it, or delete it once no aircraft flies it. **Show the Route outlook** works out, for every route, the profit per month with its aircraft, at optimized fares, and with the best number of aircraft: it shows where one more aircraft would pay, and which route has one too many. *How it works* 2, 10.1.

### Fleet (key 4)

Order aircraft and manage your own: click an aircraft's id to put it on a route, take it off, change its cabin (refit), or sell it. *On order* lists your orders with their delivery dates, refunds, and routes on delivery. An aircraft sold while in the air is sold when it lands. *How it works* 2, 7.4.

### Airlines (key 6)

What another airline flies: its aircraft on routes, the routes they fly with their fares, and the airports those routes serve. Your own airline shows everything, including idle aircraft, orders, and airports not yet in use. Use it to see what the other airlines are doing. A rival's orders, idle aircraft, and rights it does not fly to stay hidden; in *All airlines* (Reports) its cash and orders show a dash, while its net worth, the score, is shown.

### Reports (key 8)

Choose a report and a month, then *Show*. Section 5.7 lists Classic's reports; the Enhanced Game adds more (the ledger, Other Airlines, the analysis reports). *How it works* 7.

### Map (key 0)

Every airport as a circle whose grey area grows with its market, with the symbol of each airline holding rights there (× Player 1, △ Player 2, + Player 3, ▽ Player 4), and every route as a line in its airline's colour, over the land and its coasts (tick *country borders* to draw the borders between countries too). Choose a **Region** (the World at first; here the lower 48 United States), zoom with the mouse wheel or the buttons, and drag to move. **Flows** draws arrows as wide as the travellers per week on each leg. The tick boxes above the map turn the route names, aircraft counts, and market circles on and off: untick them to declutter a crowded map, as in the second picture. The table under the map (not shown here) lists every route; the load factor last month is shown for your own routes only. The colours are chosen to be told apart by colour-blind players, and no screen relies on colour alone. *How it works* 7.10.

![The Map of the lower 48 United States on 2 June 1948, with route names and aircraft counts ticked](images/manual_map_us.png)

![The same map with route names and aircraft counts unticked](images/manual_map_us_plain.png)

### Dashboard (key K)

Any pages and reports side by side as **panels**, drawn again as the clock runs (every few seconds, or every game day, week or month). Add a panel with *Add a panel*; move, widen or remove it with its own buttons. *Open in its own window* puts the Dashboard in a second browser window, so you can watch it while you play in the first. *How it works* 7.11.

### Messages (Utilities menu, key E)

Everything the game has told your airline: deliveries, the draft's picks, prices of fuel each January, warnings. A message about a decision has a *Why?* link.

### In the Enhanced Game and the Analytical Tool

- **Auctions** (key 7): landing rights put up for sale, by an airline selling a slot or from an airline gone bankrupt or closed; bid or pass (*How it works* 11.27). The Enhanced Game also offers *Used aircraft from the bank* on the Fleet page.
- **Policy** (key 5): your airline's standing orders, from *Off* to full *Autopilot*, with a decision log saying what each order did and why. The computer airlines play *Autopilot*, each with a few settings varied, so loading *Autopilot* plays your airline as they play theirs. The guide *Your first years with policies* (docs/FIRST\_YEARS\_GUIDE.pdf) teaches it with three walkthroughs.
- **Log** (key L): the game's log file, and every airline's decisions for the Game Admin.
- **Tracking**, **Compare**, **Settings**, and **Mail** (Analytical Tool): traced flights and travellers, airlines compared month by month, every setting of the game, and the messages and books of the federation's Post Office (*How the game works*, section 21).
- **Deals** (Analytical Tool, key Y; the Post Office must be on): offer to buy another airline's landing rights, offer yours for sale, swap an airport for another, sell by sealed bids, and answer the offers made to you. *Value it* shows what the rights are worth to your airline before you name a price. Section 13 is its guide (*How the game works*, 21.6 to 21.8).

## 7. How the game works, in brief

**Demand.** Travel between two cities grows with their historical populations and income, and falls with distance beyond about 250 miles. Below 250 miles trains and cars take most of it, and the shorter the trip the more they take: at 125 miles a pair has a quarter of the air travellers it would have at 250, and Miami - Palm Beach (66 miles) about a fourteenth. It rises and falls with a business cycle, and long-distance travel between regions is scaled to what really flew. The bigger the two markets, the more travellers (*How it works* 4, 18).

**Choosing an airline.** Each traveller looks at every offer on the pair: fare, how often the airline flies it, and when. More flights per day win more than their share. A traveller whose flight is full tries the next one. Passengers may also stay on board past a stop (through tickets) or change aircraft at one of your airports (connecting tickets), so a short feeder route can pay with the passengers it brings to your long ones (*How it works* 4, 5).

**Your competitors.** The computer airlines play by policies you can read in the Enhanced Game. **Other Airlines** stands for every airline not in the game: until 1978 it offers seats from the traffic of the time (half of it in a Classic game) and makes room for yours; from 1978 it sells at about its own cost, and you must match its fares to win travellers (*How it works* 14).

**Fares.** The game sets each route's fares for the most profit at the start of every month (the *Months* column), and when a route's aircraft change. Until 1978 fares may not exceed 1.5 times the reference fare; after deregulation they are free (*How it works* 11.13).

**Costs.** Each flight costs crew, fuel, and maintenance per block hour, a fee per departure, and handling per passenger. Each aircraft costs 0.5% of its price per month to own. Fuel follows its historical price, so the 1970s are hard on old, thirsty aircraft. Maintenance also grows with each aircraft's age: each type's figure is that of its fleets' age in 1965, so a new aircraft costs less than the figure (a new DC-6 0.69 of its crew and maintenance) and an old one more (a 30-year-old B707 1.57 times it) (*How it works* 6, 20).

**Taxes.** Aircraft depreciate over their useful life (DC-3 30 years, other propeller aircraft 20, jets 25), and your profit pays the historic US corporate income tax quarterly. A loss is carried back or forward (*How it works* 6.2).

**Aircraft.** Each type is on sale only in its years: the DC-3 and DC-4 until 1950, the DC-6 until 1958, the 707 from 1958, and so on. A type has a range, so long routes need newer aircraft, or a stop on the way at a refuelling airport such as Gander or the Azores. Old types grow costly to fly as fuel and fares change: trade them for new ones (*How it works* 10.8).

**Cash below zero.** If your cash ends a day below zero, you cannot order aircraft or buy rights, and you have three months to get it back above zero. Still below zero then, the airline is bankrupt (*How it works* 1.2). In Classic a bankrupt or closed airline's landing rights are not auctioned: they go back on sale at once, for every airline alike.

**The end.** The game ends on 31 December of its last year (2010 unless you change it on the Game page). The airlines are ranked by net worth. A finished game can be extended by setting a later last year (*How it works* 10.13).

## 8. Saving and loading

On the **Game** page, under *Save and load*:

- **Save** under a name of your choice. A saved game is a set of files in the game's *saves* folder.
- **Load** a game you or the game saved.
- **Automatic saves.** With *Save the game automatically* ticked (the default), the game saves itself on the 1st of every month as *Auto\_YEAR\_MONTH* and keeps the latest two. It also saves the game as it was set up, before the first day (*Auto\_Start\_...*), so a game can be played again from its start. Your own saves are never touched.
- **Save and quit** (Utilities menu) saves as *Auto\_Quit* and stops the program; next time, *Go on with it* loads it.

Orders for airport landing rights, routes, and aircraft can be cancelled on the day they were placed. Otherwise, there is no undo after the clock advances, except that an aircraft on order can be cancelled until it is delivered, for a refund a little below its price. To take back a decision after the clock advances, load an earlier save. *How it works* 10.3.

## 9. Playing with friends

**On one computer.** Make two or more airlines *Human* in the Players table. On the Game page, turn on **Take turns** and choose the turn's length (a day, a week, to the next 1st or 15th, or a month). The top bar then shows *End my turn* instead of the clock buttons, and which airlines still have to move. When everyone has ended their turn, the clock plays it. When a player presses *End my turn*, the screen shows a hand-over page with no airline's figures: who has ended, who is still to move, and an *I am ...* button for each player. The next person presses their own name, so nobody sees what the last player did or queued. A player can still pick another airline under *Acting as*, and answers *Act as* when the game asks whether to play another person's airline. *Take back my turn* undoes *End my turn* until the clock plays, and the keys D, W, and M do nothing while turns are on (*How it works* 10.19).

**Over a network.** One player, the host, starts the game with `python3 run.py --network --host 0.0.0.0` (Windows: `python run.py --network --host 0.0.0.0`) and gives each friend the address and a join code from the Game page's *Network play* box. Each friend then plays their own airline in their own browser; the host keeps the set-up and the clock. *Installing AirlineSim*, section 5, has the steps (*How it works* 10.20).

## 10. Getting help

- **Find** (key /) jumps to any page, button, or setting by a word or two. The **Site map** (Utilities, key I) lists everything.
- **?** lists every key.
- **Explanation** buttons and the pointer resting on a heading or a button explain them in place.
- **Ask an AI.** Attach *docs/AI\_COMPANION.pdf* to a chat with Claude (free or paid) and ask your question. For a question about your own game, press *Export to Claude* under *Ask Claude about this game* at the bottom of the Game page, and attach the file it writes too.
- **The documents** in the docs folder, each as .md and .pdf:

| Document | What it is for |
|---|---|
| *Installing AirlineSim* (INSTALL) | Installing, starting, updating, network play, problems |
| *User's manual* (USER\_MANUAL) | This document |
| *Your first years with policies* (FIRST\_YEARS\_GUIDE) | Playing by policy in the Enhanced Game, with three walkthroughs |
| *How the game works* (HOW\_IT\_WORKS) | Every rule, page, and setting, section by section |
| *Business rules* (BUSINESS\_RULES) | Demand, passenger choice, prices, and costs, with the formulas |
| *Build history* (BUILD\_HISTORY) | What each build changed |

**If something goes wrong.** The game writes everything it does to *saves/AirlineSim\_log.txt*. When you report a problem, send that file with the Export to Claude file or your latest save.

## 11. Tips for a first game

These come from games played while the game was built. They are findings, not rules.

- **Spend your cash.** Money in the bank earns nothing. Keep ordering aircraft as long as *Try a route* or the Route outlook finds a place where one more pays.
- **Buy landing rights every month.** Each airport has two slots and you may buy one airport per month, so an airline that waits finds the good airports taken.
- **Look before you buy.** *Try a route* is free and uses the same estimate the computer airlines use.
- **Fill the aircraft you have.** A route whose load factor is low may do better with fewer flights or a different pair; one that flies full may pay for a second aircraft.
- **Watch the dates.** Order new types as they come on sale; long-range types open the oceans, and old types lose money as costs change.
- **Read the warnings.** The orange line under the top bar names what needs you: an idle aircraft, idle cash, or rights you did not get.
- **Save before a big decision.** There is no undo once the clock advances, but a save can be reloaded.

## 12. Words used in the game

| Word | Meaning |
|---|---|
| Block hours | Time from leaving the gate to arriving at the next, on which flying costs are paid; an aircraft flies at most 10 per day |
| Connecting ticket | A trip on two or more of your routes, changing aircraft at one of your airports |
| Deregulation | From 1978 fares are no longer capped and Other Airlines competes on price |
| The draft | On the 1st of each month the airlines buy landing rights in turn, in a random order |
| Game Admin | A role that sees every airline and may change the game's settings; it plays none |
| Landing rights | The right to fly to an airport; bought once, usable after a wait |
| Leg | One flight between two stops of a route |
| Load factor | The share of seats filled |
| Net worth | Cash + aircraft at sale value + orders at refund value + landing rights at the bank's bid − income tax owed |
| Other Airlines | One competitor on every city pair, standing for every airline not in the game |
| Policy | Standing orders that play for you (Enhanced Game) |
| Route | Airports flown in order and back, over and over (periodic), or once |
| Slot | A place for one airline's rights at an airport; most airports have two |
| Through ticket | A trip staying on board past a stop on one route |
| Units | Seats counted by cabin space: a first-class seat counts for more than one in economy |

## 13. Deals between airlines (Analytical Tool)

Most airports have two slots. Once two airlines hold them, the airport is closed to everyone else, however much a third airline would earn there. A deal opens it: the third airline pays a holder for its rights. Deals are made on the **Deals** page (Utilities menu, key Y) and need the Post Office on (the **Mail** page's switch).

### 13.1 The rules in one page

- **Three kinds of deal.** A *trade*: one airline's rights at an airport for a price. A *swap*: those rights for the buyer's rights at another airport, with cash added by either side or by neither. A *sale by bids*: a holder offers its rights to every airline and takes one sealed bid, or none.
- **Never a home base.** And never rights the buyer already holds.
- **The next day.** An offer, an answer, a notice, or a bid reaches the others the day after it is sent.
- **Five days for an answer.** A computer-run airline, and your own airline when its policy answers for it, takes five days over an offer, a counter-offer, or a bid. Its analysis is done in those days by a helper program beside the game, so the clock does not wait for it.
- **Ten days.** An offer not answered in ten days lapses. A case has at most three counter-offers; after the last, the answer is accept or reject. Bids in a sale are due in ten days, and the seller then has ten more to choose.
- **The 1st of the next month.** When both agree, nothing changes until the 1st of the next month. That day the price is paid in cash, the new holder can use the airport at once, and the old holder's routes through it end: their aircraft are taken off and the routes deleted. If the payer does not have the cash that day, the deal lapses and nothing changes hands.
- **Your reserve is yours.** *Value it* shows what the rights are worth to your airline: the most you should pay, or the least you should accept. The other airline never sees it, and you never see theirs.

### 13.2 What the valuation tells you

*Value it* compares your airline's money over the next ten years with the rights and without them. As a buyer it takes the best new route you could fly to the airport with an aircraft type you own or have ordered, less what that aircraft would earn on your other routes. As a holder it takes what your routes through the airport earned last month, and does not count on other work for their aircraft; if you fly nothing there yet, it takes the use you could make of the rights. It forecasts growth from the last five years and never looks at the years to come, and it brings the stream back to today at the interest rate of the last full year. Then it scales what it projected (not what your books show) by **your record of your own estimates**, shown at the top of the page: what your routes earned over what had been estimated for them. Under every valuation the page lists its assumptions and what it left out.

The reserve it shows already asks for a **significant advantage**: as a buyer, the most you should pay so that the rights are worth a quarter more to you than they cost; as a holder, a quarter more than the rights are worth to you. The computer-run airlines, and a policy that acts or advises, deal only on such terms. The quarter is the setting `Federation.Advantage`. While you can still add aircraft, a buyer's figure is also held to what the aircraft that would earn the same per month cost: early in a game, cash buys more in aircraft than in landing rights.

The figure is an estimate. It is the limit you should not cross, not the price to offer.

**One deal started per year.** Each airline, yours too, may start one deal per calendar year: an offer to buy or to sell, or a sale by bids. The page tells you whether you have started yours. You may always answer offers made to you and bid in other airlines' sales. The limit is the setting `Federation.DealsPerYear`; like every figure that steers deal-making, it can be changed on the Settings page, under Federation.

### 13.3 Walkthrough: buying your way into a full airport

You fly from Atlanta, and Chicago's two slots are held by airlines A and B.

1. **Find it.** On the Deals page, under *Offer to buy landing rights*, pick *CHI, held by A* and press **Value it**. Suppose your reserve is $520,000. Do the same for *CHI, held by B*; your reserve is the same, since it is your gain.
2. **Guess the other side.** A flies three routes through Chicago; B flies none yet. B gives up less, so B should take less. (The order Trade_rights makes this comparison with its own estimate of each holder.)
3. **Open low, not at your reserve.** A computer-run buyer opens at its estimate of the holder's reserve plus a quarter of the room up to its own. Type a price and press **Send offer to B**. The case appears under *Cases* with its history. B sees it tomorrow.
4. **Play on.** Press Play for a day or two. If B answers by itself, the clock stops for each of its answers. It may accept, reject, or counter. The page shows the gap between the two latest offers and how many counter-offers are left.
5. **Counter by halves.** A sound rule is to move half the gap each time and never past your reserve. After the third counter-offer the choice is accept or reject.
6. **Or meet a sale by bids.** B may answer your first offer by opening a sale by bids; your offer then stands as a bid. Every airline that could buy sees the sale, and nobody sees the others' bids. Until the due date you may send a higher bid: one figure, the most you would pay rather than lose the airport, and never above your reserve.
7. **Keep the cash.** Once agreed, the rights pass on the 1st of the next month, and the price must be in your cash that morning. Aircraft you order in between are paid from the same cash.
8. **Fly.** On the 1st the airport is yours to use at once. Create the route you valued, or let your policy do it.

**If cash is short, swap.** Under the offer to buy, *Or a swap* gives one of your airports in exchange. Pick one you fly nothing through, and type the cash you add, a number below zero for cash you ask, or nothing.

**Selling.** Under *Offer your landing rights for sale*, press **Value it** for an airport of yours, then offer it to one airline at a price above your reserve, or press **Or open a sale by bids**. After the bids' due date the page shows each bid that has reached you with a **Sell to** button; **End the sale without selling** ends it at any time. Remember what a sale costs you: on the transfer day every route of yours through that airport ends.

### 13.4 Asking the Investment Banker

You want Chicago, and both its slots are taken. Before you spend your one deal of the year, press **Buy the report** under *Ask the Investment Banker about an airport*: pick the airport and the number of years you want counted. The report costs about five times a detailed market study, and tells you two things.

- **What you are likely to gain** with the rights over those years: per month now, added up over the years, and worth today. Set the *worth today* against any price.
- **What each holder is likely to ask**: for each airline with rights there, the banker's estimate of the least it would accept, the range that estimate is likely to lie in, and what a deal at that price would leave you. The banker's estimate is off by about 10%.

Offer to the holder whose price leaves you most. Offer below the banker's figure and expect a counter-offer or a rejection. A report starts no deal and tells nobody that you asked.

### 13.5 Letting the policy do it

The policy order **Trade_rights** does all of the above for your airline: once per year it looks for a full airport worth significantly more to you than to a holder, taking first the airports that would open the biggest new markets to you, and opens at most one case; it answers offers, bids in sales, and chooses among bids. Set it to *suggest* to be told in a message what it would do and why, and to do it yourself; set it to *act* to let it deal. Its settings are on the Policy page (*How the game works*, 11.34). The computer-run airlines play Autopilot, which has the order on, so with the Post Office on they deal with each other and with you. To play with the Post Office on and no deals at all, set `Federation.Trade` to false on the Settings page.
