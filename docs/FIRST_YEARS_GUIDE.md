# AirlineSim: your first years with policies

_Version of 17 Dec 2026, build 106d. The same text is in docs/FIRST_YEARS_GUIDE.pdf._

Three guided games of AirlineSim from 1946, for someone who has never played. **Walkthrough 1** is safe: you learn the controls and let a cautious policy do the routing. **Walkthrough 2** is aggressive: the policy routes everything, and you decide what to buy and where aircraft should go. **Walkthrough 3** plays four years, 1946 to 1949, against three computer airlines, with a policy that also buys the landing rights and the aircraft; it shows every policy order at work.

All three were played with the Enhanced Game's defaults as they are now (Other Airlines at full strength, taxes and depreciation on, aircraft aging on), home base Atlanta, and the seed fixed at 777. The game repeats exactly: the same choices from the same seed give the same results. So to see the numbers below, choose *Seeds for new games: always 777* on the Way to play page (Utilities, Way to play) before you start a walkthrough's new game, and follow its steps as written. Anything you do differently, such as another airport or an extra order, changes what follows, since the computer airlines react to what you do.

## Getting started

**Way to play.** Each time the game opens it asks how you want to play, with your last choice marked. Until you press one, the clock buttons and the page menu are greyed out and say so; press your way (the marked one to go on as before) and they work. The walkthroughs use the Policy page, so choose the **Enhanced Game** (or the Analytical Tool) for them; Classic, the by-hand game, has no Policy page. *Playing Classic* below is for Classic players: a recipe to follow step by step, and a one-page plan. You can change it at any time under *Utilities, Way to play* (HOW\_IT\_WORKS 15).

**Run the game.** Unzip the latest build and double-click the starter for your computer (*Start AirlineSim (Windows).bat* or *Start AirlineSim (Mac).command*; on Linux `sh startAirlineSim.sh`; docs/INSTALL.pdf has the details), or open a terminal in the AirlineSimPy folder and type `python3 run.py`. Your browser opens the game at http://localhost:8000. To quit, save first (Game page), then press Ctrl+C in the terminal.

**The top bar** is on every page. It shows the date, who you are *Acting as*, your cash, and the clock buttons: *Next day*, *Next week*, *Next 1st/15th*, *Next month* and a box that plays a number of days, weeks, months or years with its *Play* button (keys D, W, H and M do the same as the four buttons). It is two boxes. The left box is the game: the date, *Acting as*, *Cash in bank* and *Cash available* (with a small line under it for the purchases queued today) on its top line, then the world, the way to play and *Link to Start new game* (it goes to the Game page's new-game form, whose button *Start new game with the players above* starts the game), then the **status line**, which says what your last button did or why the clock stopped. The right box is the clock and the pages: the clock buttons, then the *Find* box and the text size, then the page links. Orange alerts below the boxes point at things that need you. Hold the mouse over a column heading or a button to see what it means.

**Finding things.** The *Find* box on the top bar (key /) finds a page, section, button, policy order, report or setting: type a word such as *split* or *guard*, pick a match with the arrows and press Enter, and the page opens at that spot, marked *▶ found:* for a few seconds. The *Site map* in the Utilities menu lists everything on one page (HOW\_IT\_WORKS 7.16). It also finds the built-in policies (type autopilot or coverage), an aircraft's Sell and Refit buttons, column headings, and everyday words: plane, ticket, delete, competitors, help, keys.

**Setting up, then starting.** A new game is *not started* (the top bar says *▷ not started*) until you press a clock button. Until then a change to the aircraft types on the Game page, or to the Players table's policy at start or territories, sets the game up again, and the game asks first if that would undo something you bought that day. When the first clock button starts the game it is saved as Auto\_Start\_ and the date and time, so you can go back to the start. If your airline's policy is Off when you press that first clock button, the game asks first: choose a policy, or press Play it by hand and start the game (HOW\_IT\_WORKS 10.12).

A long run, such as 366 *N days*, plays in the background: open and read any page while it runs. A blue bar marked ▶ under the menu gives the date the page shows and where the clock has got to; *Stop* (key Q), under *Play* in the clock box, ends the run at the end of the day, and buttons that would change the game wait until the run ends (HOW\_IT\_WORKS 1.4).

The game plays every airline together, one day at a time, in the C++ engine when your computer has its library (HOW\_IT\_WORKS 19.1) and in Python otherwise, with the same results. The *Weekly split* switch on the Game page (off unless you tick it) plays a week at a time with each airline on its own processor core instead. Travellers are then shared among the airlines at the start of each week, so a fare cut, new flights or a rival's full flights bring you travellers from the next week, and auctions, bankruptcy checks and the clock's stops act at the end of the week (HOW\_IT\_WORKS 1.5). The walkthroughs below were played day by day.

New games have *Taxes and depreciation* on (Game page): aircraft depreciate and your airline pays income tax each quarter (HOW\_IT\_WORKS 6.2). The walkthroughs were played with them on. The top bar's *Cash available* leaves out the tax kept back for the next payment, so it is the figure to watch before you order.

New games also have *Aircraft aging* on: an aircraft's maintenance grows with its age (HOW\_IT\_WORKS 20, *Older aircraft cost more to maintain*), and the policy's *Replace* counts it. The walkthroughs were played with it on.

**The pages you will use**

| Page | What you do there |
| --- | --- |
| Game | Start a new game, save and load, choose when the clock stops |
| Airports | Buy landing rights (one airport per month) |
| Fleet | Order aircraft, see your aircraft and orders, assign an aircraft to a route by hand |
| Routes | Create routes by hand; the *Route outlook* table (*Show the Route outlook*) says how each route is doing |
| Policy | Your standing orders, proposals waiting for your OK, and the decision log (not in Classic) |
| Reports | Monthly statement, routes, aircraft, all airlines, net-worth chart |
| Messages | What happened, newest first; policy messages have a *Why?* link |

**Six things to know before you start**

1. **Money.** You start on 1 January 1946 with $500,000 and one DC-3 at Atlanta, your home base. (A new game's home base is New York unless you choose another: choose Atlanta under *Start a new game* to follow the walkthroughs here.) Net worth (cash plus what your aircraft, orders and landing rights are worth) is the score.
2. **Aircraft.** A DC-3 costs $100,000, carries 32 units (a unit is one seat or 100 kg of cargo) and flies up to 1,000 miles. A DC-4 costs $400,000, carries 86 units and flies 2,500 miles. A new aircraft arrives at Atlanta 3 months (DC-3) or 6 months (DC-4) after you order it, and you pay when you order.
3. **Landing rights.** You can fly only between airports where you hold usable landing rights; Atlanta is free. Each airline may buy one airport per month, and each airport has room for two airlines. Purchases happen on the 1st of the month, in a draft whose order is drawn each month (see HOW\_IT\_WORKS 1.3).
4. **Buy rights early.** Rights bought in January to March 1946 become usable the next month. From April each month adds one month of waiting: April purchases wait 2 months, July 5 months, December 10 months.
5. **The day's queue.** Everything you do (buy, order, assign, create) is queued and happens at the end of the day, when you press a clock button.
6. **Policies.** (Enhanced Game and Analytical Tool only; Classic has no policies: skip this point and the next paragraph if you play Classic.) A policy is a set of standing orders the game carries out for you every day, after the flights. Each order is **Off**, **Suggest** (it proposes and waits for your OK on the Policy page) or **Act** (it does it and tells you why). Your airline starts with every order off (see HOW\_IT\_WORKS 11).

**Before you press any clock button (Enhanced Game and Analytical Tool),** open the Game page, scroll to *Stop the clock*, and make sure *your policy proposes something* is ticked (it is by default). The clock then stops at the end of any day (with the weekly split, of any week) on which something needs you.

**Where to learn more.** This guide shows the steps. Three other documents in the game's *docs* folder explain the rest, each also as a PDF:

- *AirlineSim: how the game works* (HOW\_IT\_WORKS): how a day is played, routes, tickets, money, reports, and every policy order with examples. Its sections are numbered, and a pointer in this guide such as (see HOW\_IT\_WORKS 4.5) means its section 4.5. Its section 12 lists every policy order and setting from A to Z.
- *AirlineSim business rules* (BUSINESS\_RULES): the formulas behind demand, how passengers choose, fares and costs.
- *AirlineSim: playing by policy (design)* (POLICY\_DESIGN): why the policy works the way it does, and what is planned.

The **Index** at the end of this guide lists the parts of the game and where HOW\_IT\_WORKS explains each.

## Playing Classic: your first game by hand

Classic is the by-hand game: there is no Policy page, and you buy, route and sell everything yourself. This section is for it. Follow the recipe first, to see an airline at work. The one-page plan after it is for the rest of the game. The walkthroughs further on use the Enhanced Game's Policy page.

### Route advice: convenience, or learning your map

The Game page has a switch, **Route advice**, off for new games. Which way to play it is up to you.

- **Off (the default) is the game as Air Bucks played it.** You can see how big each market is: the circles on the Map, the prices on the Airports page, the *Home base* list. You cannot see what a route between two of them would carry until you try it. So you choose the routes to look at, type them in **Try a route** (Routes page, or Reports, Routes considered) and read its figures, then make the ones you like with the Routes page's form. That is the fun part, and the way to learn the game world. For a price you can have the work done for you: **Buy a route study** (Reports, Routes considered) costs as much as the detailed market study and lists the best new routes between your airports, worked out by the game's own estimate, as on the day you buy it. Press **Create** on as many of its rows as you like: the page stays where it is after each one.
- **On, the game does the searching:** the Fleet page gives every aircraft without a route the best place for it, *Assign all idle aircraft* puts them all there, and *Best new routes* is worked out free whenever you ask. It is quicker, and it is handy when you are testing something else and do not want to work out routes by hand: if you are not testing how routes earn, advice saves a lot of time and work. But it turns much of the game into pressing buttons.
- **The computer airlines play by the same rule.** With advice off they choose routes as you would: they guess from the market sizes and the distance which few pairs look best, and try only those with the same estimate Try a route gives you. So they make mistakes you can beat. With advice on they search every pair.

You can change the switch at any time, and it takes effect at once for every airline. The recipe below uses advice, so that a first game is about learning the controls. The same recipe with advice off, the default, follows it.

### The invisible competition: Other Airlines at half strength

Besides the computer airlines you can see, every city pair has one more offer, *Other Airlines*. It stands for every real airline that is not in the game, with seats from the historic traffic. It is invisible in the sense that it owns no aircraft or landing rights you can look at, but it takes travellers on every pair you fly. A new Classic game plays it at **half strength** (half the historic seats), so that a first game is easier. A new game in the Enhanced Game, used in the walkthroughs below, plays it at full strength, as in history. To choose another strength, play the Analytical Tool: its Game page has an *Other Airlines strength* box for the next new game (0 none, 0.5 half, 1 history), and its Settings page changes the strength of the game in progress.

### Step by step: a recipe for your first game

Follow these steps as written. The figures in brackets come from a test game played exactly this way. Your game will differ, because each game draws its own seed and the game has changed a little since. To play the same game, choose *Seeds for new games: always 777* on the Way to play page (Utilities) before you start.

**Before day one**

1. Start AirlineSim and choose **Classic** on the Way to play page.
2. The Game page shows a new game ready to start: your airline (Player 1) and Computer 1, home base New York, 1 January 1946. Computers 2 and 3 are listed as *Inactive* and take no part. To play against three computers, set their *Type* to *Computer* in the Players table and save it before you start. You have $500,000 and one DC-3 at New York. (Classic has a *Start date* box: a game started later, such as 1960-01-01, gives each airline five of that era's aircraft and some cash instead; this guide follows the 1946 start.) Leave the settings as they are, except one: tick **Route advice** (Game page), which this recipe uses. To play with advice off, see *The same recipe with Route advice off* below.

**1 January 1946**

3. **Airports page.** Sort *Airports for sale* by price, highest first. A price follows the airport's market, so the dearest airports are the biggest. Buy landing rights at the dearest one within 1,000 miles of New York, a DC-3's range: Chicago (about $8,000). The purchase is made at your turn in today's draft. Rights bought in early 1946 are usable from the next month.
4. **Fleet page.** Your DC-3 is listed first, marked *⚠ Idle*: with only New York it has nowhere to fly yet. Order nothing more this month.
5. Press **Next month** (key M).

**1 February**

6. **Fleet page.** The DC-3's note now gives the best place for it: *a new route CHI-NYC ... about $35,007 per month more profit*. Follow its link to Reports, Routes considered, press *Work them out*, and press **Create** on the CHI-NYC row.
7. Back on the Fleet page, click **none ▾** in the DC-3's Route column and choose the new route, listed as *starts at the end of today*. There is no need to wait a day.
8. **Airports page.** Buy rights at the dearest airport for sale within 1,000 miles again (Philadelphia).
9. Press **Next 1st/15th** (key H).

**From 15 February: the routine**

10. **On the 1st and the 15th, order aircraft.** If no aircraft is idle, order two DC-3s on the Fleet page (four from 1947), as long as $100,000 stays in hand. A DC-3 arrives about three months after you order it.
11. **On every 1st, buy landing rights** at the dearest airport for sale within 1,000 miles of New York (Detroit, Boston, Pittsburgh, Washington, Montreal, Toronto ...). Each airport has 2 landing-right slots in Classic, so with four airlines the big ones fill up: an airport whose slots are all taken drops out of the list, and the Airports page names those airports and their holders under the list. In a shuffled world the dearest airport can be very near (190 miles away in one test), and a short route earns little: prefer one a few hundred miles away. The Game page's *Home base* list shows each airport's market in the world the *World* box gives, so in a shuffled world you can see before you start whether your home is a big market or a poor one.
12. **When an aircraft arrives,** the clock stops (*delivered with no route*). The Fleet page lists it first with the best place for it. If that is one of your routes, click **none ▾** and choose it. If it is a new route, create it on Routes considered as in step 6 and put the aircraft on it the same day. If the page says *No route would earn a profit with it now*, leave it and look again on the 1st, after your next airport. Two buttons save these stops. **Assign all idle aircraft** (Fleet page, beside the line about aircraft without a route) puts every one of them where its note says, making a new route where the note names one. It never puts an aircraft on a route where it would lose money: those stay idle, and the answer names them, so you decide (wait for landing rights, fly at a loss smaller than standing idle, or sell). **Route on delivery** (Fleet page, under the type you order) names the route the new aircraft joins the day it arrives. You can change it in the *On order* list until then. The clock then does not stop for that delivery.
13. Press **Next 1st/15th** and repeat steps 10 to 12.

**What you will see**

- **1 March:** Reports, Monthly statement shows February: the DC-3 flew 54 flights between New York and Chicago, full, and earned $82,650, for a profit of $29,773.
- **1 July 1946:** 5 aircraft on 3 routes. Net worth (the score) $0.95M against Computer 1's $0.68M.
- **1 January 1947:** 15 aircraft flying (aircraft on order are not counted), 4 routes, 8 airports. Net worth $2.79M against $1.88M. These figures are for the recipe with advice on.
- **1 January 1948:** 59 aircraft on 10 routes between 14 airports. Net worth $13.99M against $10.90M. You lead, but $6.9M of cash lies idle: that is where the one-page plan takes over (its points 3 and 6: DC-4s on long routes, and more routes between the airports you hold).

### The same recipe with Route advice off

Advice off is the default. Only the steps that find routes change; the rest of the recipe is the same. The figures come from a test game played this way, seed 777, Classic, with Computer 1 the only rival.

- **Step 2.** Leave **Route advice** off.
- **Step 6 (1 February).** On the Routes page, type **CHI-NYC** in *Try a route* and press *Try*. The table gives each type the route could use: the best was 4 DC-4s at about $453,017 per month, and the DC-3 row 9 DC-3s at $315,067, *With 1 aircraft* $35,007. You have one DC-3, so the figure that counts is *With 1 aircraft*: about $35,000 per month. (Each estimate tries fares from 0.8 to 1.3 × the usual fare and keeps the best, so yours will differ. The *Fare* column says which fare it used, and the fare with one aircraft: on a busy pair one aircraft often does best a little under the usual fare.) Make the route with the Routes page's form (stops Chicago, New York), then put the DC-3 on it (Fleet page, **none ▾**, as in step 7).
- **Step 12 (when an aircraft arrives, and on each 1st after a new airport).** Try the pairs between the airports you hold, the biggest markets first and a few hundred miles apart. On 1 June 1946, with Chicago, Detroit, New York and Philadelphia held, the *With 1 aircraft* figures for a DC-3 were: Detroit-New York $37,708, Detroit-Philadelphia $35,204, Chicago-New York $34,814, Chicago-Philadelphia $32,788, Chicago-Detroit $29,600, and New York-Philadelphia only $9,311 (93 miles: too short to pay). Put a new aircraft where the figure is highest. For a route you already fly, type its number (R0001) instead: the table then values it as it flies now, and the Routes page's Route outlook gives its most profitable number of aircraft.
- **Read the last note.** Try a route ends by saying when an aircraft of the best type ordered today would arrive, and how many aircraft the other airlines fly on the route's pairs today. The estimate is today's. Computer airlines often open busy pairs, so by the time your aircraft arrive the figure may be lower: in one test game, a player tried Los Angeles-Dallas in April at about $360,000 per month for three DC-4s; a computer opened the pair with four aircraft on the day the DC-4s arrived in October, and the route then showed $111,000 per month for one.

Without advice a search takes a few minutes each month, and is how you learn the map. If you would rather pay, **Buy a route study** (Reports, Routes considered) lists the best new routes between your airports for the price of a detailed market study.

### A one-page plan for the rest of the game

1. **In 1946 money is the limit; from 1947 landing rights are.** A DC-3 on a busy route pays for itself in about 3 months, so put every dollar into aircraft in 1946. But also buy landing rights at one airport **every month of 1946**, starting 1 January. The wait before new rights can be used is 1 month at first and grows by a month each month of the game, to 12 months from February 1947. Each airport has only a few slots, and the computers take the big ones fast. **Keep buying one per month through about the end of 1947** even though the wait has grown: it is the same for every airline, and rights bought in 1947 open airports all through 1948. In one test game a player who stopped in November 1946, when the wait reached 9 months, ended with 12 airports against the computer's 20, and lost. The Airports page says under its heading when rights bought today become usable and how many months of play that leaves. If you are not first in the month's draft, an airport marked *1 slot left* may go to an airline before you: queue a second choice beside your pick, bought only if the pick is full at your turn.
2. **Order aircraft early.** Delivery takes about 3 months for a DC-3, 6-7 for a DC-4 and 9-10 for a DC-6 (from 1948), and prices rise every 1 January with inflation (14.4% in 1947 and 8.1% in 1948; the message on 1 January gives the year's rise), so an aircraft ordered in December costs less than the same aircraft in January. Each type's factory also builds only so many aircraft per month for all the airlines together (DC-3s 20, DC-4s 10, DC-6s 4): when the other airlines order, your delivery date moves back. The order form gives the date an aircraft ordered today would arrive, so read it before you order, above all in the last year. Create the route before the aircraft arrives, or the clock stops on its delivery day. An aircraft ordered after mid-1948 will not pay back before the end of a 3-year game.
3. **DC-4s on long routes pay most** (about 1,000-2,000 miles between big cities); DC-3s suit short routes.
4. **Fly between all your airports, not only from home.** The computers fly 30-45 routes between about 20 airports, many not touching their home city. Reports, Routes considered, *Work them out* lists the best new routes between any two airports you hold (with Route advice on; with it off, try the pairs you think best in *Try a route*, or buy a route study). Use it every few months, and whenever an aircraft has no route: the Fleet page's note for an idle aircraft points there too. *Try a route* also says what a new route would take from the routes you fly now, and what your airline as a whole would gain. A new route between two cities you already join through a third one can take that route's travellers: in one test, a new PHL-DFW nonstop emptied the player's own BDA-DFW. It also says when an airport of the route has no landing-right slot left, so the route cannot be flown.
5. **Don't overload a route.** The Routes page's Route outlook shows the most profitable number of aircraft for each route; more than that lowers the route's profit. Keep one type on a route: earlier tests found that mixing types on one route usually costs, though it may be needed for a while until the older type can be replaced. A route with no aircraft is estimated with the best of the types you own or have on order, not a type you may never buy.
6. **Keep the cash working.** Idle cash earns nothing. If it piles up, open more routes between the airports you hold (point 4) and order aircraft for them. With Route advice off, the quickest way to find them is **Buy a route study** (Reports, Routes considered): in test games with advice off, the one player that bought it, in 1947, found Lisbon-Milan at $497,000 per month for 5 DC-4s and won by $9 million, while one that never did ended with 80% of its net worth in idle cash. The cash box says so when cash has been idle 3 months with nothing on order, and links there, and a line on every page offers the study's Buy button too. Selling an aircraft does not free its money at once: the sale is made at the end of the day, or when the aircraft lands if it is flying then. Compare yourself with the computers on Reports, All airlines, every few months. Two limits for the last year: the fleet limit (100 aircraft) counts aircraft on order too, so a player who reached it in July 1948 was left with $31M it could not spend; and an aircraft ordered after about July of the last year arrives too late to pay for itself.

### The last year: cash, orders and replacing aircraft

The game does not change what it does as the end comes near; what to do depends on what you want. As the end of the game comes near, cash piles up and the question is whether to spend it. The game does not decide for you.

- **If the score at the end is all you want,** an order placed in the last months earns nothing before the end. Net worth counts it at its refund value (the price less one year's share of the type's useful life), so ordering turns cash into something worth a little less. Then the best use of cash is aircraft for routes that are short of seats, ordered early enough to fly for some months (point 2 above).
- **If the game is a training run, or the start of a longer game,** keep ordering to the end. On the last day, save the game (Game page, *Save*). Later, load it, give a later year in *This game ends on* and press *Change*: the game plays on from where it stopped. The aircraft you ordered are already paid for, arrive in the first months of the longer game, and join their routes at once if you gave each a *Route on delivery*.
- **Replacing DC-3s with DC-6s** (Fleet page, order a DC-6 with a DC-3 in *To replace*: the DC-6 takes the DC-3's route when it arrives and the DC-3 is sold; choose a *Route on delivery* too and the DC-6 joins that route instead) depends on the route and the time left.
    - *For it:* a DC-6 carries 88 units against a DC-3's 32, flies 315 mph against 180 and 3,000 miles against 1,000, so on a long, busy route each flight earns much more.
    - *Against it:* a DC-6 costs about six times as much ($730,000 in 1948) and takes about 9 months to arrive against a DC-3's 3, and the factory builds only 4 per month for every airline together. Until it arrives the DC-3 goes on earning, and after it the route has nearly three times the seats from one aircraft, which a short or thin route might not fill.
    - *To decide:* type the route's number (such as R0003) in *Try a route*. It values each type replacing the aircraft on the route now, beside the route as it flies today. Replace a route's aircraft together where you can, since a route with two types usually earns less.

## The Policy page, box by box

The Policy page shows your policy in two ways at once: as a table of boxes, one row per order, and as text in the *As text* box further down. Both are the same policy, and each shows what you set in the other. This section sets the policy *Safe start* of Walkthrough 1 with the boxes, where the walkthrough types it as text. You can do it on 1 March of that walkthrough in place of step 2. The pictures were taken in that game. HOW\_IT\_WORKS 11.28 describes every part of the page.

**The top of the page.** The heading names the airline and the policy it plays now, here the *Ask me first* policy. Under it, *Waiting for you* lists what the orders in Suggest mode propose. **OK** does it, **Dismiss** drops it, and **Why?** shows the reasons and the runners-up. This is the first proposal of Walkthrough 1, on 1 February.

![The top of the Policy page on 2 February 1946, with one proposal waiting](images/guide_policy_waiting.png)

**The Orders table.** Below *Waiting for you* the orders are grouped by what they deal with: *Landing rights*, *Fleet and cash* and *Routes*, followed by the *Groups of airports* box. Each row has three columns:

- **Order**: the order's name in words, and what it does. In text the same order has a short name, such as RouteIdle for *Route every idle aircraft* (HOW\_IT\_WORKS section 12 lists both).
- **Mode**: a list with Off, Suggest and Act.
- **Settings**: one box per setting, with its name before it and its meaning after it. A tick box is a setting that is on or off; a number box takes a plain number, without $ or commas; a text box takes a word or a list, such as the airports of *Buy these first*. Each order's subsection of HOW\_IT\_WORKS section 11 has a *Settings* table with every value a box takes.

**Set Safe start with the boxes.** On 1 March, after buying Philadelphia:

1. In *Routes*, row **Route every idle aircraft**: choose **Act** under *Mode*, untick **Ferry**, type **5000** in *MinProfit*, and type **2** in *MaxStops* (the *Ask me first* policy has 4; Safe start keeps the default, 2).
2. Row **Rebalance aircraft**: choose **Off**.
3. Row **Space aircraft evenly**: choose **Act**, and leave *MinAircraft* at 2.

![The Routes group with Route every idle aircraft and Space aircraft evenly on Act, and Rebalance off](images/guide_policy_routes_boxes.png)

4. Below the table, type **Safe start** in *Name* and press **Use this policy for now**.

![The Groups of airports box and the Name box with Use this policy for now](images/guide_policy_prices_save.png)

The *Groups of airports* box above the Name box is for names that stand for several airports, one group a line, such as WestCoast = (LAX, SFO, SEA). Safe start needs none.

Nothing you change in the boxes counts until you press **Use this policy for now**. It takes every box at once and the policy is in force from the end of the day. The status line under the menu then says *Policy "Safe start" set: RouteIdle act, Spacing act*: the orders that are not off. If an order that was on is now off, the line ends with a warning such as *⚠ turned off: Rebalance aircraft*. A box the game cannot read is refused in the red box, naming the order and the setting, and nothing changes. If you leave the page before saving, your browser keeps what you changed: back on the page it shows *Unsaved changes kept*, with **Use this policy for now** and **Discard** (HOW\_IT\_WORKS 11.23). A panel, *Unsaved policy changes*, appears at your first change, with **Use this policy for now** (the same as the button under the boxes) and **Cancel** (back to the policy in force); drag it by its title bar if it covers a box you need.

**The same policy as text.** Scroll down to *As text*. It now shows Safe start, one order a line, also the orders that are off and the settings left at their default. Line 28 is the row you filled in, Route every idle aircraft, and line 39 is Space aircraft evenly. The three lines of Walkthrough 1, March step 2, give the same policy (the picture shows the text after them). The text you write yourself is kept as you wrote it, comments and all, and a change made in the boxes changes only that order's line. Above the box, *Comment out / Uncomment* (or Ctrl+/) puts # before the lines you select, or takes it away, and *Wrap long lines* wraps long lines to the width of the box (HOW\_IT\_WORKS 11.23).

![As text after Use this policy for now: the same policy, one order a line](images/guide_policy_as_text.png)

**Boxes or text?** Use the boxes to change one or two settings: you see every setting with its meaning, and a name cannot be misspelt. Use the text to set a whole policy at once, to copy a policy into a message or a document, and for if blocks (*if ... then ... else ... end if*), which only the text can change. An order set in the if blocks shows *in the if blocks* in the table.

**Loading and saving a policy.** **Use this policy for now** changes this game's policy only. To keep it for other games, type a name in *Save the policy in force to a file named* (it starts with your policy's name) and press **Save policy**, as in Walkthrough 1, March step 3. Choose a policy in the *Policy* list (the built-in policies and the ones you saved) and press **Load policy** to put it in force in place of yours. Before your first clock button it is also the airline's *Policy at start* on the Game page, kept for your next new games.

![The Load or save a policy box](images/guide_policy_presets.png)

**The decision log.** At the bottom of the page is every action and proposal of your policy, latest first, with the reason and the runners-up. Type in *Filter rows* or pick a value under a column heading to narrow it. Here on 1 May, with Route every idle aircraft on Act, the policy put the new DC-3 on Atlanta-New York without asking, and lists the two new routes it considered. Below it are your own purchases that day, marked *By hand*.

![The decision log on 2 May 1946](images/guide_policy_log.png)

## Walkthrough 1: a safe first year

You buy one airport per month and one DC-3 every three months, and the policy decides where each aircraft flies. In the test run this ended 1946 with 4 aircraft, 3 routes and a net worth of about $1.15 million. The goal is to learn the motions: setting a policy, approving its proposals, then letting it act and reading why it did what it did.

This is an Enhanced Game, so Other Airlines plays at full strength, as in history, and takes more of each market than in Classic (its half strength is explained under *Playing Classic*). The Enhanced Game has no box for the strength; the Analytical Tool's Game page and Settings page do.

### January: set up and wait

1. On the **Game** page, under *Players*, leave Player 1 as Human and Computer 1 as Computer, and leave *Months* at 1 for Player 1 (your fares are then re-optimized every month; 0 turns that off). The computers show 3; that is no edge either way, as test games found no steady difference between 1 and 3. You may type your airline's name: every change in the table is kept as soon as you leave the box. Press **Start new game with the players above**. You are at Atlanta on 1 Jan 1946.
2. On the **Policy** page, under *Load or save a policy*, choose **Ask me first** and press **Load policy**. Every order now proposes and waits for you.
3. On the **Airports** page, choose **New York (NYC)** in the *First choice* box and press **Submit choices** (on the 1st of a month; **Buy** on other days). It costs $20,000 and is usable on 1 February.
4. Press **Next month** to reach 1 February. Your DC-3 stays at Atlanta all January: it has nowhere to go until New York opens, and the *Decision log* on the Policy page says so (*leave idle at ATL*).

### February: your first proposal

1. On 1 February, buy **Chicago (CHI)** on the Airports page ($7,859).
2. On the **Fleet** page, choose DC-3 in *Order an aircraft* and press **Order**. It arrives at Atlanta in May.
3. Press **Next day**. The clock stops: *your policy proposes something*.
4. Open the **Policy** page. Under *Waiting for you* you will see *DC-3 AC0001 at ATL opens route ATL-NYC: estimate $21,809 per month*. Press **Why?** to see the reason at the top of the pane (scroll up if it is hidden under the top bar); runners-up would also be shown there if there were any. You can also read the *Decision log* at the bottom of the page. Then press **OK**. If you ever press **Dismiss** by mistake, the *Decision log* has a **Bring back** button on that line.
5. Press **Next day**. Your DC-3 now flies Atlanta to New York and back. The **Messages** page (in the *Utilities* menu) shows only that the route was assigned; to see the aircraft earn money, watch *Cash* in the top bar as you press **Next day** a few more times. Then press **Next month** to reach 1 March.

### March: write your own policy

1. Buy **Philadelphia (PHL)**.
2. On the **Policy** page, replace the text in *As text* with these three lines, then press **Use this policy for now**:

```
name = Safe start
RouteIdle act ferry=off min_profit=5000
Spacing act min_aircraft=2
```

- *RouteIdle act* routes each idle aircraft without asking (see HOW\_IT\_WORKS 11.10). *ferry=off* keeps aircraft flying from where they stand, and *min\_profit=5000* leaves an aircraft idle rather than put it on a route that adds less than $5,000 per month.
- You need no line for prices: your fares are re-priced every month, and a route also the day its aircraft change, by the *Months* column of the Players table (see HOW\_IT\_WORKS 11.13).
- *Spacing act* spreads the aircraft on a route evenly through the day once it has two (even spacing: see HOW\_IT\_WORKS 2.6 and 11.14).

   You can set the same policy with the boxes instead: *The Policy page, box by box* above shows each step with pictures.

   A policy must list every order, even the ones that are off, so that nothing is left unsaid. The game does not use these three lines as they are: it puts your text back in the box with the 18 missing orders inserted, each **off** and under a note that starts with `# added:` saying what the order does, and the red box lists what it added. Read them (this is a quick tour of every order), then press **Use this policy for now** again. Your policy is now in force, with the other orders off (see HOW\_IT\_WORKS 11.26). The status line ends with *⚠ turned off: Rebalance aircraft*: Ask me first had Rebalance on, and Safe start leaves it off.

3. Under *Load or save a policy*, the box *Save the policy in force to a file named* already shows **Safe start**, your policy's name, so press **Save policy**. The policy is now a text file in the game's *policies* folder. To use it in another game, choose it in the *Policy* list and press **Load policy**.
4. Press **Next month**. (From here on the guide won't repeat it: press **Next month** to go from one month to the next, and each month's steps happen on its 1st.)

### April to December: the routine

On the 1st of each month, do three things, then press **Next month**:

- **Buy one airport**, in this order: April Detroit (DTT), May Pittsburgh (PIT), June Boston (BOS), July Dallas (DFW), August Washington (WAS), September Miami (MIA), October Houston (HOU), November Toronto (YTO), December Montreal (YMQ).
- **In May, August and November, order one DC-3** on the Fleet page. If the Fleet page shows a warning under the type list, don't order that month.
- **Read last month's results** on the **Reports** page (*Monthly statement*): revenue, costs and load factor (the share of seats filled) for each aircraft.

### What you will see

| Date | What happens | Your aircraft | Last month's profit |
| --- | --- | --- | --- |
| 1 Jan | The game starts: one DC-3 at Atlanta and $500,000. You buy New York; the DC-3 waits | 1 | – |
| 1 Feb | New York opens. You buy Chicago, order a DC-3 and OK the first proposal, Atlanta-New York. January earned nothing | 1 | $0 |
| 1 Mar | One DC-3 on Atlanta-New York, 99% of its seats full (February has 28 days) | 1 | $31,400 |
| 1 Apr | March, a full 31-day month | 1 | $32,700 |
| 1 May | Second DC-3 delivered; the policy puts it on Atlanta-New York. Read its *Why?* on the Messages page | 2 | $31,600 |
| 1 Jun | First month with two DC-3s on Atlanta-New York, nearly every seat full | 2 | $74,900 |
| 1 Jul | Profit falls by more than half: in June Computer 1 put three more DC-3s on its Atlanta-New York-Boston line, and your seats were 65% full | 2 | $30,600 |
| 1 Aug | Third DC-3 delivered; the policy opens Atlanta-Philadelphia | 3 | $67,400 |
| 1 Sep | First full month on two routes | 3 | $99,800 |
| 1 Oct | Nearly every seat full (99.6%) | 3 | $97,100 |
| 1 Nov | Fourth DC-3 delivered; the policy opens Atlanta-Boston | 4 | $152,800 |
| 1 Dec | First full month on three routes | 4 | $158,900 |
| 1 Jan 1947 | Cash $818,000, net worth about $1.15 million, 3 routes | 4 + 1 on order | $151,500 |

*Last month's profit* is the whole month before the date: the 1 Apr row shows March's profit. It swings with the fares and the rivals: on a route two airlines share, the one with the lower fare that month fills its seats first.

On 1 June, open the **Routes** page and press *Show the Route outlook* (see HOW\_IT\_WORKS 10.1). *Most aircraft still in profit* tells you how many aircraft a route can carry before it loses money (5 on Atlanta-New York); *Best share of your fleet* tells you how many of yours belong there (2). *Competitors' aircraft* counts the other airlines' aircraft on the same city pairs: on Atlanta-New York it shows Computer 1's one DC-3. In June Computer 1 adds three more, which is why your profit falls.

**The lesson of the safe year.** Computer 1 ended 1946 with 9 aircraft and a net worth of about $1.87 million, well ahead of you (compare on the **Reports** page, *All airlines*). You finished with $818,000 sitting in cash while almost every seat you flew was full. In 1946 demand far exceeds the seats on offer, so caution costs money. Walkthrough 2 spends that cash.

## Walkthrough 2: an aggressive first year

The policy routes every aircraft, including repositioning flights to better city pairs away from Atlanta, and you make the money decisions: which airport next, when to order, which type, and where a new aircraft should go. In the test run this ended 1946 with 13 aircraft, 4 more on order and a net worth of about $1.94 million, against $1.60 million for Computer 1.

### January: set up and spend

1. Start a new game as in Walkthrough 1, step 1.
2. On the **Policy** page, put these lines in *As text* and press **Use this policy for now**. Save it to a file named **Fast growth** (**Save policy**).

```
name = Fast growth
RouteIdle act ferry=on ferry_margin=0.2 min_profit=0
Spacing act min_aircraft=2
```

As in Walkthrough 1, the game inserts the orders you left out, each off and marked `# added:`; press **Use this policy for now** again. *ferry=on* lets an idle aircraft fly to a better route elsewhere, selling tickets on the way (a repositioning flight: see HOW\_IT\_WORKS 11.15), and start work there. It does so only when that pair beats the best one from where the aircraft stands by 20% (*ferry\_margin=0.2*), after the cost of the flight and the days it takes.

3. Buy **New York (NYC)**.
4. Order **two DC-3s**: one on 1 January and one on 15 January (press **Next 1st/15th** to get there). They arrive in April.
5. From here on, press **Next 1st/15th** (key H) to go from one stop to the next: it stops on each 1st and 15th.

### February to December, every 1st: buy an airport

February Chicago (CHI), March Detroit (DTT), April Philadelphia (PHL), May Boston (BOS), June Dallas (DFW), July Los Angeles (LAX), August San Francisco (SFO), September Pittsburgh (PIT), October Washington (WAS), November Miami (MIA), December Montreal (YMQ).

Los Angeles and San Francisco are beyond a DC-3's 1,000 miles. They are for the DC-4s you will order later, and buying them early matters because the wait for new rights grows every month.

### February to December, every 1st and 15th: decide whether to order

Open the **Fleet** page and choose the type in *Order an aircraft*.

- **Order a DC-3** if no warning appears under the type list and *Cash available* in the top bar is above $150,000, so that $50,000 stays available after paying $100,000. Go by *Cash available*, not *Cash in bank*: it leaves out the purchases already queued today and the income tax kept back for the quarter's payment (HOW\_IT\_WORKS 6.3). If cash available cannot cover an order, the game refuses it and the status line says why. In the test run this rule ordered on 14 of the 22 order days from February to December.
- **Order a DC-4 instead** once cash available passes about $650,000. Buying DC-3s this fast, that did not happen in 1946 in the test run: cash available never passed $300,000 on an order day.
- **Why not a DC-4 straight away?** A test that ordered a DC-4 on 1 January instead of the two DC-3s ended the year at $1.33 million instead of $1.94 million. The DC-4 tied up $400,000 for six months that DC-3s would have been earning with.

### March to December, every 1st: read the Route outlook and place new aircraft

Open the **Routes** page and press *Show the Route outlook*.

- **If** *Aircraft now* is larger than *Most aircraft still in profit* (the row is red and the number is marked ✖), the route has too many aircraft. Move one straight to the route the outlook recommends, one whose *Best share of your fleet* is larger than its *Aircraft now*: on the **Fleet** page click the aircraft's id, choose that route and press **Assign route**. If the route does not pass where the aircraft is, the list shows the repositioning flight there and its cost, and Assign route makes that flight first. A yellow row marked ▼ and a type (more aircraft than the best share, but still in profit) says the same more mildly: the extra aircraft would earn more elsewhere. The green row marked ▲ and the same type is where one more aircraft of that type would earn most: move it there, as *3 ▼ DC-3* to *2 ▲ DC-3*.
- **If** *Best share of your fleet* is larger than *Aircraft now*, the route could use another aircraft. When a new one is delivered on the 1st, assign it to that route yourself (on the Fleet page, click its id, choose the route and press Assign route) *before* pressing Next day. The policy leaves alone any aircraft you have already given an order to.
- Routes named *Reposition AC00xx ATL-DTT* are the repositioning flights, shown in grey on the outlook as "once: ends when flown". They disappear once the aircraft has arrived, whether the policy or your own Assign route made them.

The test run below left every placement to the policy. Move aircraft by hand to learn how the outlook works, not because the policy needs help.

### At the end of the year: read the decision log

On the **Policy** page, the *Decision log* (see HOW\_IT\_WORKS 11.16) shows each choice with the runners-up. In December the test run showed: *DC-3 AC0020 at ATL joins route R0004 (DTT-NYC), flying ATL-DTT first (a repositioning flight, about $498, 0.4 days): estimate $25,751 per month*, with Chicago-Boston ($23,425) and Chicago-Dallas ($22,268) as runners-up. Notice where the aircraft went: from May the best pairs were Detroit-New York, Detroit-Boston and New York-Boston, not routes from Atlanta, and new aircraft flew out to them.

### What you will see

| Date | What happens | Your aircraft | Last month's profit | Net worth |
| --- | --- | --- | --- | --- |
| 1 Jan | The game starts; you buy New York and order the first of two DC-3s | 1 | – | $597,000 |
| 1 Feb | New York opens and the policy opens Atlanta-New York; you order a DC-3 today and another on the 15th | 1 | $0 | $580,000 |
| 1 Mar | One DC-3 flying, four on order | 1 | $31,400 | $599,000 |
| 1 Apr | Two DC-3s delivered: one joins Atlanta-New York, one opens Atlanta-Detroit | 3 | $32,700 | $618,000 |
| 1 May | Two more DC-3s fly empty to Detroit and open Detroit-New York | 5 | $101,000 | $679,000 |
| 1 Jun | Five DC-3s on three routes, nearly every seat full | 5 | $176,000 | $785,000 |
| 1 Jul | Computer 1 has grown from one aircraft to five | 5 | $166,500 | $885,000 |
| 1 Aug | The sixth DC-3 flies empty to Detroit and opens Detroit-Boston | 6 | $184,900 | $996,000 |
| 1 Sep | The seventh joins Detroit-New York | 7 | $269,700 | $1,156,000 |
| 1 Oct | The eighth flies empty to New York and opens New York-Boston | 8 | $268,500 | $1,319,000 |
| 1 Nov | Two more: one joins Detroit-Boston, one New York-Boston | 10 | $280,600 | $1,486,000 |
| 1 Dec | The eleventh joins Detroit-New York, which now has four | 11 | $347,500 | $1,696,000 |
| 1 Jan 1947 | Two more delivered; 5 routes, 4 aircraft on order | 13 | $412,400 | $1,940,000 |

As in the first table, *Last month's profit* is the month before the date. *Net worth* is the figure on **Reports**, *All airlines*, on that day.

Every seat was still full at the end of the year (99% in December), so the market had room for more. In 1947 the DC-4s, Los Angeles and San Francisco come into play. Walkthrough 3 goes on to 1949 and lets a policy do that work.

## Walkthrough 3: four years by policy, 1946-1949

This walkthrough carries the fast-growth idea of Walkthrough 2 on to the end of 1949, and this time the policy does nearly all the work: it buys landing rights from your lists, buys the gateway chains to the Pacific and to Europe, buys new airports by range, orders aircraft, replaces older types, moves aircraft between routes and reshapes routes. It is a new game with four airlines, so 1946 does not repeat Walkthrough 2; the land grab and the gateways start in the first year. Most orders and cases in *How the game works* (HOW\_IT\_WORKS), section 11, show up somewhere; the checklist at the end of this walkthrough says where, and names the few this game did not reach.

**How long it takes.** About four game years. The landing-rights lists and the gateway chains act in 1946. Spending by the policy itself, *Replace*, *Rebalance* and *Improve routes* start when you load the second policy on 1 January 1947. The DC-6 goes on sale in 1948. At the keyboard that is 48 months of **Next month**, five stops where you change something, one where the policy only asks you something, and ten OKs for aircraft proposals in 1946. With the C++ engine the game itself needs only a few minutes of computing for the four years (four airlines, each growing to between 18 and 57 aircraft); later months take longer than early ones.

**Your policies, and when to change them.** You will change policies in this walkthrough, on purpose: a policy is a plan for one stage of the airline's life, and the stages differ. **Land grab** is for 1946, the first year. It buys landing rights while the best airports are still free (your *Buy these first* list, then the gateway chains towards Asia and Europe) and only proposes aircraft, one DC-3 at a time, so that cash goes to airports before it goes to aircraft. **Fast growth** takes over on 1 January 1947 and stays in effect to the end of the walkthrough. It builds the fleet: the policy itself orders long-haul and short-haul aircraft, buys more airports by range, replaces older types and moves aircraft between routes. On 1 January 1949 you lift its cap on aircraft on order, but it stays the same policy. Nothing in the Fast growth policy runs out, so you could keep it after 1949; *What the four years teach*, at the end of this walkthrough, shows why a growing airline should still look at its policy again about once a year. Besides the change of policy, in 1946 you change one entry of the list (July) and turn on one order (September), because airports you wanted were taken.

**Signs that your policy needs updating.** Look at these about once a month:

- **No airports bought.** On the **Airports** page, click the *Bought* heading twice (newest first). If the newest date is months old while a landing-rights order is on, then every airport on your lists is held or full: add airports to the lists, or turn on *Expand by range*. Another indicator is if the decision log says the same each month: *... full; tried first again next month*.
- **Cash piling up.** If the decision log says *... aircraft on order already, the most Spend allows* on every order day while cash in the top bar keeps growing, the cap on aircraft on order is the brake, not cash: raise or lift *max\_on\_order* (as here on 1 January 1949).
- **Aircraft that lose money.** On **Reports**, choose *Aircraft (any period)* for the last three months and click the *Profit* heading (lowest first). An aircraft in the red month after month is on a crowded route or one that does not suit it. *Trim losers* moves it, then sells it, and *Rebalance* moves aircraft off crowded routes; if neither does, move or sell it yourself.
- **Falling behind the other airlines.** On **Reports**, *All airlines* and *Net worth history* compare you with the computers. If your monthly profit falls while your fleet grows, the policy buys faster than the market grows: raise Choose's *min\_profit*, or switch *Spend* to *suggest* and press OK only when the Route outlook agrees.

The numbers below come from that test, played with the seed fixed at 777 (see *Getting started*). Do the same steps and your game matches them.

### 1 January 1946: four airlines and a land-grab policy

1. On the **Game** page, under *Players*, set Player 1 to Human and Computer 1, Computer 2 and Computer 3 to Computer, and leave *Policy at start* at *by type*. Press **Start new game with the players above**. Check the status line under the top bar: it must say *New game started: Player 1 (Human), Computer 1 (Computer), Computer 2 (Computer), Computer 3 (Computer); seed 777, real world* (with your airline's name). The Players table remembers its last settings, so an airline left Inactive from an earlier game would change everything that follows.
2. On the **Policy** page, put these lines in *As text*, press **Use this policy for now**, and save it to a file named **Land grab**. If you copy them from the PDF, a line that breaks in two is joined again, and the message after **Use this policy for now** says which lines were joined. Every order is listed, the ones that are off too (see HOW\_IT\_WORKS 11.26), so the game takes the text as it is. The status line ends with *⚠ turned off: Rebalance aircraft*: the policy you started with had it on.

```
name = Land grab
Lakes = (CHI, DTT, PIT)
WestCoast = (LAX, SFO)
BuyFirst act list=(NYC, Alert), ((Lakes)), ((WestCoast)), (JAX, MIA) ask_when_done=on
Gateways act chains=((SFO, HNL, AWK, GUM)), ((BOS, YQX, SNN, LON)) from=1946-07
BuyAlso off
ExpandByRange off
Auctions off
TradeRights off
Reserve act amount=100000 months=0.5
Spend suggest days=1,15
Mix act short=100 long=0
Choose act payback_months=24
TrimLosers off
Replace off
Rescue off
RouteIdle act ferry=on ferry_margin=0.2 min_profit=0
Serve off
ProfitGuard off
Rebalance off
ImproveRoutes off
RouteStudy off
Spacing act min_aircraft=2
```

What each line does:

- *Lakes* and *WestCoast* are **named groups** of airports. Entries, chains and other groups can use them (see HOW\_IT\_WORKS 11.17).
- **Buy these first** (*BuyFirst*; see HOW\_IT\_WORKS 11.2) has four entries, tried in order at your turn in each month's landing-rights draft. *(NYC, Alert)* buys New York, or, if it cannot, **stops the clock and asks you**. *((Lakes))*, with double parentheses, is a **buy-all** entry: Chicago, Detroit and Pittsburgh, one per month. *((WestCoast))* buys Los Angeles and San Francisco the same way. *(JAX, MIA)* is a **first-free** entry: Jacksonville, or Miami if Jacksonville is full or already yours. With *ask\_when\_done* the clock stops once when every entry is done, or when the list can buy nothing more.
- **Gateways** (see HOW\_IT\_WORKS 11.3) has two chains of stepping stones: San Francisco, Honolulu, Wake and Guam towards Asia, and Boston, Gander, Shannon and London across the North Atlantic. They are bought in chain order from July 1946 (*from=1946-07*), whether or not an aircraft can reach them yet, because each airport has only two slots.
- **Reserve** (see HOW\_IT\_WORKS 11.5): no aircraft bought by the policy may leave less than $100,000 plus half of last month's operating costs. Landing rights are never held back by it. With taxes on, the policy also keeps back the tax owed for the quarter and the tax building up during the current month, so the quarter's payment does not take cash below zero; a payment that bounced would cost a 2% penalty (HOW\_IT\_WORKS 6.3).
- **Spend** (see HOW\_IT\_WORKS 11.6) is *suggest*: on the 1st and 15th it proposes an aircraft whenever the cash above the reserve pays for one, and waits for your OK.
- **Mix** (see HOW\_IT\_WORKS 11.7) *short=100 long=0*: every purchase this year is short haul, that is a DC-3. **Choose** (see HOW\_IT\_WORKS 11.8) picks the type of that kind; with only the DC-3 on sale as short haul, it has nothing to compare yet.
- *Buy also*, *Expand by range*, *Auctions*, *Trade rights*, *Trim losers*, *Replace*, *Rescue*, *Serve*, *Profit guard*, *Rebalance*, *Improve routes* and *Buy route studies* are listed but off.
- *RouteIdle* and *Spacing* are as in Walkthrough 1, and *ferry=on* as in Walkthrough 2.

3. Press **Next month**.

### January: New York, and the first proposal

On 1 January *Buy these first* buys **New York** for $20,000 at your turn in the draft: *entry 1 of Buy these first, (NYC, Alert): its first airport you do not hold that is free*. Had both New York slots already gone to airlines with earlier turns, the clock would have stopped on 2 January and asked you to choose the month's landing rights yourself (the *Alert*, also shown in a red banner marked ⚠ under the top bar). An Alert asks only the first time its entry is stuck; after that the entry passes the month on to the next entry and is tried first again the next month. (`AlertAlways` would ask every month.)

On 1 January Spend proposes nothing: *no type on sale has a route it can reach from ATL adding more than $0 per month*, because New York cannot be used before February. On 15 January it proposes *Order a DC-3 for $100,000 (about $35,864 per month on a new route ATL-NYC)*, and the clock stops on 16 January. The orders run at the end of the day, so a proposal for the 1st or the 15th shows on the 2nd or the 16th. Open the **Policy** page and press **OK**.

### February to July: the list at work

From here, press **Next month** and let the clock stop for proposals. Read the decision log on the Policy page each month. The list buys one airport per month:

| Month | Bought | Decision log |
| --- | --- | --- |
| February | Chicago | *entry 2 of Buy these first, ((Lakes)): every airport of it, in order* |
| March | Detroit | *... (CHI held)* |
| April | Pittsburgh | *... (CHI held, DTT held)* |
| May | San Francisco | *entry 3 of Buy these first, ((WestCoast)): every airport of it, in order (LAX full)* |
| June | Jacksonville ($500) | first *((WestCoast)): LAX full; tried first again next month*, then *entry 4 of Buy these first, (JAX, MIA): its first airport you do not hold that is free* |

Los Angeles was full before your turn came, so entry 3 bought the next airport of its group, and from June it **passes the month on**.

**Aircraft proposals.** In the test every proposal got **OK**: 16 January, 16 February, 2 March, 2 April, 16 June, 2 September, 2 October, 2 and 16 November, and 16 December. The estimate counts landing rights you have bought by the time the new aircraft arrives: on 15 February, *Order a DC-3 for $100,000 (about $30,543 per month on a new route CHI-NYC)*, with Chicago usable from 1 March. On the other order days the log says why nothing was proposed, for example on 15 March: *Mix 100/0: short haul due (bought since 01 Jan 1946: 3 short haul, 0 long haul): saving up for a DC-3 ($100,000); nothing else is bought until cash above the reserve of $113,393 allows it ($95,946 now)*. That is the **reserve** at work.

On 1 February the policy put your first DC-3 on Atlanta-New York; new DC-3s joined it in April and opened Atlanta-Detroit in May and Atlanta-Pittsburgh in June. On 1 July a new DC-3 took a **repositioning flight** Atlanta-Detroit, selling tickets on the way, and opened Detroit-New York: *beats the best from ATL by more than 20%*.

### July: gateways, and changing an entry

On 1 July *Buy these first* has nothing left to buy: New York, the Lakes and Jacksonville are yours, and Los Angeles is full. The clock stops on 2 July with a question (*ask\_when\_done*): *Buy these first can buy nothing more: every entry is done or full (LAX full): extend the list or let the next rights order take over.* The question costs no purchase: the next rights order still takes the month, *Gateways ... buy landing rights at HNL Honolulu for $500: chain 1 of Gateways, ((SFO, HNL, AWK, GUM)): its next stepping stone you do not hold*. San Francisco, the first stone, was already yours.

Answer the question by extending the list: change the first entry from `(NYC, Alert)` to `(NYC, HOU)` and press **Use this policy for now**. The list remembers each entry by its words, so entries 2 to 4 stay as they were; the changed entry is a new one, and on 1 August it buys **Houston** ($1,000): *its first airport you do not hold that is free (NYC held)*.

### September: turn on Expand by range

On 2 September the clock stops again with the same question, because Los Angeles is still full: the list changed in July, so *ask\_when\_done* asks once more. The month is not lost: Gateways buys **Wake Island**. This time, answer by letting another order take over.

On 2 September, in *As text*, find the line that starts with `ExpandByRange off`. Replace that whole line with this one, and press **Use this policy for now**:

```
ExpandByRange act max_price=10000
```

Do not add it as a second line: an order may appear only once. If you do, the game sends the text back with your added line turned into a note (it starts with #), and the red box names the line, for example *line 24: ExpandByRange appears twice. Your addition has been commented out. Pick which line you want to keep and press [Use this policy for now].* That line is selected and marked ▶ in the numbered gutter beside the text, and the red box's *Show line 24* link brings it back into view. Put # before the line you do not want, remove it from the one you keep, and press **Use this policy for now** again.

**Expand by range** (see HOW\_IT\_WORKS 11.4) buys the airport within reach of one you hold whose best new route promises the most profit per month, but only at $10,000 or less. It waits its turn: Gateways comes first and still has stones to buy.

### September 1946 to January 1947: the gateway chains

| Month | Bought | Decision log |
| --- | --- | --- |
| September | Wake Island | *chain 1 of Gateways, ((SFO, HNL, AWK, GUM)): its next stepping stone you do not hold* |
| October | Guam | the same: chain 1 is complete |
| November | Gander | first *pass over BOS*, because both slots at Boston are taken and the chain goes on without it, then *chain 2 ... its next stepping stone you do not hold* |
| December | Shannon | chain 2 |
| January 1947 | London ($10,251) | chain 2 is complete. Max\_price is Expand by range's limit, not the gateways' |

### What you will see in 1946

| Date | What happens | Your aircraft (on order) | Last month's profit | Net worth |
| --- | --- | --- | --- | --- |
| 1 Jan | Four airlines, one DC-3 each; the list buys New York | 1 | – | $597,000 |
| 1 Feb | Chicago; Atlanta-New York opens; the first DC-3 proposal (15 January) got OK | 1 (1) | $0 | $583,000 |
| 1 Mar | Detroit | 1 (2) | $31,400 | $606,000 |
| 1 Apr | Pittsburgh; the first new DC-3 joins Atlanta-New York | 2 (2) | $32,700 | $622,000 |
| 1 May | San Francisco (Los Angeles full); a DC-3 opens Atlanta-Detroit | 3 (2) | $72,500 | $663,000 |
| 1 Jun | Jacksonville; a DC-3 opens Atlanta-Pittsburgh | 4 (1) | $98,500 | $723,000 |
| 1 Jul | The list can buy nothing more: the clock stops; Honolulu (Gateways); a DC-3 flies to Detroit and opens Detroit-New York | 5 (1) | $77,000 | $768,000 |
| 1 Aug | Houston (the changed entry) | 5 (1) | $93,700 | $826,000 |
| 1 Sep | The question again: you turn on Expand by range; Wake Island (Gateways); a DC-3 flies to Pittsburgh and opens Pittsburgh-Chicago | 6 (0) | $115,600 | $898,000 |
| 1 Oct | Guam | 6 (1) | $162,900 | $996,000 |
| 1 Nov | Gander (Boston passed over) | 6 (2) | $201,000 | $1,118,000 |
| 1 Dec | Shannon; a DC-3 opens Atlanta-Chicago | 7 (3) | $215,100 | $1,245,000 |
| 1 Jan 1947 | 6 routes. Computer 1: 3 aircraft, $1.04 million; Computer 2: 7, $1.36 million; Computer 3: 2, $1.00 million | 8 (3) | $210,700 | $1,368,000 |

This first year ends below Walkthrough 2's $1.94 million. Two more computer airlines compete for airports and passengers, and the policy proposed one DC-3 at a time while keeping $100,000 and more in cash. On the other hand you bought 12 airports in 1946, among them the whole Pacific chain as far as Guam, and you lead the three computers.

### 1 January 1947: the fast-growth policy

Replace the policy text with this and press **Use this policy for now**; save it to a file named **Fast growth**. The groups, lists and chains are the same as before (their done entries stay done); the rest is new.

```
name = Fast growth
Lakes = (CHI, DTT, PIT)
WestCoast = (LAX, SFO)
BuyFirst act list=(NYC, HOU), ((Lakes)), ((WestCoast)), (JAX, MIA) ask_when_done=on
Gateways act chains=((SFO, HNL, AWK, GUM)), ((BOS, YQX, SNN, LON)) from=1946-07
BuyAlso off
ExpandByRange act max_price=10000
Auctions off
TradeRights off
Reserve act amount=100000 months=0.5
Spend act days=1,15 max_on_order=6
Mix act short=30 long=70
Choose act payback_months=24 min_profit=10000
TrimLosers act
Replace act payback_months=24
Rescue off
RouteIdle act ferry=on ferry_margin=0.2 min_profit=0 max_stops=4 express=on budget=1500
Serve off
ProfitGuard off
Rebalance act margin=0.2 min_stay_days=60 max_moves=3
ImproveRoutes act margin=0.1 min_stay_days=90
RouteStudy off
Spacing act min_aircraft=2
```

- **Spend** (see HOW\_IT\_WORKS 11.6) now acts: on the 1st and 15th it orders aircraft while the cash above the reserve pays for them, at most 6 on order at once (*max\_on\_order*; trade-ins by Replace and Mix are not counted).
- **Mix** *short=30 long=70*: from today, 30% of the purchases are short haul and 70% long haul, each purchase going to the kind furthest behind its share. *wait* is on by default: when the kind due cannot be paid for yet, Spend saves up for it and buys nothing else.
- **Choose** (see HOW\_IT\_WORKS 11.8) picks the type of the kind due with the best profit per month less its price divided by 24 (*payback\_months*), and only if one more aircraft adds more than $10,000 per month (*min\_profit*).
- **Trim losers** (see HOW\_IT\_WORKS 11.25), with its defaults: an aircraft that loses money for a month on its route, counted from two months after it joined it and with the connecting passengers it brings to your other flights, is moved; after two more losing months on its next route it is sold.
- **Replace** (see HOW\_IT\_WORKS 11.9): on the 1st, order a newer type for a route when its extra profit pays back its price, less the old aircraft's sale value, within 24 months, with no limit per month. A route moving to a bigger type gets only as many as carry its passengers (*right\_size*, on by default). With Aircraft Aging on, the extra profit also counts crew and maintenance by the aircraft's age (HOW\_IT\_WORKS 11.9).
- **RouteIdle** may now build lines of up to 4 stops (*max\_stops*; see HOW\_IT\_WORKS 11.10), as express routes (*express*): on an express route the passengers going furthest get seats first (see HOW\_IT\_WORKS 4.5).
- **Rebalance** (see HOW\_IT\_WORKS 11.11): on the 1st, move up to 3 aircraft per month off routes with more of your aircraft than their best share, when the gain beats the loss by 20% and the aircraft has flown the route for 60 days.
- **Improve routes** (see HOW\_IT\_WORKS 11.12): on the 1st, try dropping, adding or swapping one stop on each route the policy made and kept for 90 days, and make the change when it beats the route by 10%.

The game writes every setting back out after **Use this policy for now**, so you can see the defaults you left out.

### 1947: the first long-haul aircraft, and lines of several stops

Things to look for in the decision log, in the order they happened in the test:

- **1 January.** Spend orders nothing: *Mix 30/70: long haul due (bought since 01 Jan 1947: 0 short haul, 0 long haul): saving up for a DC-4 ($457,436); nothing else is bought until cash above the reserve of $202,331 allows it ($80,178 now)*. Your fleet is all DC-3s, so the first purchase is long haul, and *wait* keeps the cash for it. Replace waits for cash too: *a new DC-4 ($457,436) would take cash below the reserve of $202,331*. RouteIdle builds its first line of three stops: *DC-3 AC0021 at ATL opens route R0032 JAX-ATL-NYC (JAX-ATL-NYC-ATL), JAX-ATL-NYC out and back: estimate $32,854 per month*. The first **Rebalance** moves two DC-3s, and **Improve routes** makes its first change: *change route R0005 (ATL-DTT) to ATL-PIT-DTT: projected $24,132 per month with its 1 aircraft, against -$22,911 as it is*.
- **1 February.** Gateways is done, so **Expand by range** buys for the first time: *buy landing rights at YOW Ottawa for $572: best new route YOW-NYC with a DC-3: about $39,050 per month, less a twelfth of the price ($48): $39,002; next: MEM ($14,410)*. Trim losers deletes the empty route Pittsburgh-Chicago, which Rebalance had left without aircraft (*delete\_empty\_auto\_created\_routes*).
- **2 March.** The clock stops once: *None of your landing-rights orders (Buy these first, Gateways, Expand by range) found an airport to buy this month: add airports to your lists, or widen Expand by range, or buy one yourself. The clock stops for this only this once; from now on it is a message each month that leaves the clock running.* Nothing needs doing; press **Next month**.
- **15 March.** The first DC-4: *order a DC-4 for $457,436 (about $170,229 per month on route R0038 (HOU-ATL-NYC-ATL)) ... Choose payback\_months=24: DC-4 $170,229 per month for the 18 months left after a 6-month wait for delivery, less $457,436, / 24 = $108,612*.
- **1 April.** Now short haul is due: *Mix 30/70: short haul due (bought since 01 Jan 1947: 0 short haul, 1 long haul)*, and Spend orders a DC-3, now $114,359 after January's price rise. Expand by range buys **San Diego** ($697; *best new route SAN-NYC with a DC-4: about $73,702 per month*). Improve routes drops a stop (*CHI-PIT-NYC* becomes *CHI-NYC*) and swaps one (*JAX-ATL-NYC* becomes *JAX-PIT-NYC*).
- **From 1 May.** Expand by range finds nothing more: *Expand by range found 8 airports within reach, but every new route to them loses money: the best is STO-LON with a DC-4, about -$17,357 per month ...*. The three computers hold the other airports nearby; what is left within reach is around London, where new routes lose money with the aircraft you have. The price limit is not the brake: a test with *max\_price=50000* bought the same airports.
- **2 June: take an aircraft off a route.** On the **Fleet** page click **AC0001**, press **Take off route**, and press **Next day**. The policy routes it again, but not back where it was: *DC-3 AC0001 at ATL joins route R0035 (ATL-PIT-DTT-PIT): estimate $35,420 per month ... not route R0050 (ATL-DTT): you took it off that route on 02 Jun 1947 (kept off for 30 days, until 02 Jul 1947)*.
- **1 September.** The first DC-4 arrives and flies to Chicago to join a line of three stops: *DC-4 AC0037 at ATL joins route R0063 (CHI-DTT-NYC-DTT), flying ATL-CHI first ... estimate $123,205 per month*.

| Date | Your aircraft (on order) | Last month's profit | Net worth | Computers 1, 2, 3: aircraft and net worth |
| --- | --- | --- | --- | --- |
| 1 Apr 1947 | 11 (1) | $440,200 | $2.00 million | 3, $1.25M; 11, $1.95M; 2, $1.30M |
| 1 Jul 1947 | 12 (2) | $356,600 | $2.71 million | 3, $1.43M; 13, $2.64M; 2, $1.61M |
| 1 Oct 1947 | 13 (4) | $648,800 | $3.56 million | 5, $1.71M; 13, $3.37M; 6, $2.17M |
| 1 Jan 1948 | 16 (4) | $591,500 | $4.72 million | 5, $2.19M; 14, $4.17M; 6, $2.65M |

### 1948: the DC-6, Europe from London, and the first replacements

- **1 February.** The DC-6 is on sale, and Choose compares the long-haul types: *order a DC-6 for $730,000 (about $172,893 per month on a new route HOU-NYC) ... Choose payback\_months=24: DC-6 $172,893 per month for the 15 months left after a 9-month wait for delivery, less $730,000, / 24 = $77,642; DC-4 $110,874 per month for the 18 months left after a 6-month wait for delivery, less $494,359, / 24 = $62,557*. The DC-6 costs more and arrives later, but earns enough more to win.
- **1 April and 1 May.** With the DC-6 on order, routes from London begin to pay a little, and Expand by range buys **Stockholm** (*best new route STO-LON with a DC-6: about $3,604 per month*) and **Copenhagen** ($2,154 per month). From June it finds nothing again.
- **From 15 April.** Spend stops at its cap for the first time: *6 aircraft on order already, the most Spend allows (max\_on\_order=6)*. It says so on 8 order days in 1948.
- **1 July.** The first **Trim losers** move: *take DC-3 AC0048 off route R0130 (NYC-ATL); it is kept off that route for a month: 1 losing month in a row ... (last month -$5,893, connecting passengers counted), judged from 2 months after it joined*. The next day RouteIdle puts it on a route from Chicago.
- **1 August.** The first **Replace** order: *replace DC-4 AC0039 on route R0146 CHI-DTT-HOU (CHI-DTT-HOU-DTT) with a new DC-6 ($730,000; it earns about $73,043 per month more and pays back in 4 months)*. The reason says *the extra profit counts the old aircraft's crew and maintenance at its age and a new one's*: that is Aircraft aging at work.
- **1 November.** The first DC-6 arrives and RouteIdle opens a line of four stops with it: *DC-6 AC0070 at ATL opens route R0234 NYC-PIT-SAN-SFO (NYC-PIT-SAN-SFO-SAN-PIT), NYC-PIT-SAN-SFO out and back ... estimate $172,129 per month*.
- **All year.** Cash in bank grows from $1.5 million at the start of the year to $3.2 million at the end, while the reserve and the tax kept back hold much of it.

| Date | Your aircraft (on order) | Last month's profit | Net worth | Computers 1, 2, 3: aircraft and net worth |
| --- | --- | --- | --- | --- |
| 1 Apr 1948 | 18 (4) | $1,003,700 | $6.31 million | 6, $2.63M; 16, $5.75M; 8, $3.39M |
| 1 Jul 1948 | 21 (5) | $957,600 | $8.10 million | 7, $3.50M; 18, $7.34M; 10, $4.46M |
| 1 Oct 1948 | 23 (5) | $1,109,500 | $9.96 million | 8, $4.31M; 22, $8.87M; 13, $5.77M |
| 1 Jan 1949 | 27 (7) | $1,349,200 | $11.94 million | 10, $5.09M; 27, $10.34M; 16, $7.15M |

### 1 January 1949: lift the cap on orders

In the policy text change Spend's `max_on_order=6` to `max_on_order=0` (no limit), and press **Use this policy for now**.

### 1949: growth, replacements and the factory queue

- **1 January.** Spend orders one DC-6 ($720,913, for route NYC-PIT-SFO) and then saves up: *Mix 30/70: long haul due (bought since 01 Jan 1947: 7 short haul, 17 long haul): saving up for a DC-6 ($720,913); nothing else is bought until cash above the reserve of $993,635 allows it ($167,872 now)*. The reserve has grown with the airline: half a month of operating costs is now nearly $900,000. From here cash, not the cap, sets the pace: the decision log never says *the most Spend allows* in 1949.
- **1 April.** Replace trades a DC-3 for a DC-4 for the first time: *replace DC-3 AC0021 on route R0190 HOU-CHI-DTT-NYC ... with a new DC-4 ($488,205; it earns about $58,266 per month more and pays back in 7 months)*.
- **1 May.** The first replacement arrives: *DC-6 AC0099 takes the place of DC-4 AC0039 on route R0190 HOU-CHI-DTT-NYC ...; the old one is handed down ...: it leaves its route, free for another*. The old DC-4 is not sold: the next day RouteIdle puts it on Houston-Detroit-Pittsburgh-New York, a line opened the day before.
- **1 August.** The first right-sizing: *replace DC-3 AC0005 on route R0108 (CHI-DTT) with a new DC-4 ($488,205): the route needs 1 DC-4 where it flies 2 DC-3s now, for as many passengers ... paid back in 6 months*. When the DC-4 arrives, the other DC-3 is sold.
- **All year.** The factories build only 4 DC-6s per month for all airlines, so a DC-6 ordered late in 1949 arrives between July and September 1950.

| Date | Your aircraft (on order) | Last month's profit | Net worth | Computers 1, 2, 3: aircraft and net worth |
| --- | --- | --- | --- | --- |
| 1 Apr 1949 | 30 (10) | $1,338,100 | $14.23 million | 12, $5.88M; 33, $12.82M; 20, $8.70M |
| 1 Jul 1949 | 36 (8) | $1,574,200 | $16.82 million | 13, $6.76M; 39, $15.53M; 25, $10.54M |
| 1 Oct 1949 | 41 (10) | $1,611,800 | $19.72 million | 16, $8.00M; 46, $18.27M; 28, $12.44M |
| 1 Jan 1950 | 45 (12): 21 DC-3s, 17 DC-4s, 7 DC-6s | $1,828,700 | $23.09 million | 18, $9.71M; 57, $20.97M; 34, $14.76M |

### What the four years teach

**Your airline finishes first.** At the start of 1950 your net worth is $23.1 million, against $21.0 million for Computer 2, $14.8 million for Computer 3 and $9.7 million for Computer 1, on 29 routes. Four things made the difference, and one held the airline back:

1. **The land grab.** You bought 12 airports in 1946, among them the Pacific chain to Guam, and led the computers from the first year.
2. **The mix was yours.** *Mix 30/70* kept the DC-3s to their share of the purchases, and *wait=on* saved the cash for the long-haul aircraft instead of spending it on the cheaper DC-3s. Choose's payback of 24 months still let the cheap DC-3 win where it earned well.
3. **Lines of several stops.** With *max\_stops=4*, RouteIdle built lines of three and four stops from the first day of Fast growth (Jacksonville-Atlanta-New York, New York-Pittsburgh-San Diego-San Francisco), and Improve routes added, swapped and dropped stops. By 1950 most of your routes have three stops or more.
4. **Replacing with age in mind.** Replace counted the old aircraft's crew and maintenance at its age, handed the old aircraft down to a route of its own, and right-sized a busy DC-3 route to one DC-4.
5. **Landing rights ran out.** After April 1947 Expand by range bought only Stockholm and Copenhagen, two thin routes to London: the computers held the other airports nearby. This is the first sign in *Signs that your policy needs updating*. To grow further, add airports beyond the computers' reach to your lists (South America, the Caribbean, the Pacific), and fly to them from the gateways you hold.

The cap on orders mattered little in this game: Spend stopped at it on 8 order days in 1948, and after it was lifted on 1 January 1949, Spend bought one DC-6 and then saved up. With taxes on, the reserve and the tax kept back set the pace.

**What the walkthrough does not show.** *Buy these first*'s Alert never stopped the clock, because New York was free on 1 January; nor did the list ever finish, because Los Angeles stayed full. The fleet limit of 100 aircraft was not reached, so Mix never traded in an aircraft to keep the fleet at its shares. *Trim losers* moved two aircraft but sold none. The settings *share* and *per\_aircraft* (Spend), *types* (Choose), *MinShare* and *MaxShare* (Expand by range) were left at their defaults.

### Checklist: every case in HOW\_IT\_WORKS section 11, and where you see it

| Order or case | Where in this walkthrough |
| --- | --- |
| Named groups of airports | Lakes and WestCoast, 1 January 1946 |
| Policy at start | *by type* in the Players table, 1 January 1946 |
| Every order listed, the ones that are off too | both policies; Walkthrough 1 shows the game adding the ones left out |
| Buy these first: Alert stops the clock | not in this game: New York was free on 1 January 1946 |
| ... an entry passes the month on | every month from June 1946: *((WestCoast)): LAX full; tried first again next month* |
| ... buy-all entry ((...)) | Chicago, Detroit, Pittsburgh (February to April 1946), San Francisco (May, Los Angeles full) |
| ... first-free entry | Jacksonville, June 1946; Houston, August 1946 (NYC held) |
| ... entries remembered by their words | 2 July 1946: entry 1 changed, entries 2 to 4 stay as they were |
| ... AskWhenDone | 2 July and 2 September 1946 (the list can buy nothing more) |
| Gateways: chain order, From | Honolulu, Wake, Guam (July to October 1946); from=1946-07 |
| ... a full airport passed over | Boston, November 1946 |
| An order may appear only once | 2 September 1946, if you add ExpandByRange as a second line |
| Expand by range, with max\_price | Ottawa and San Diego (1947), Stockholm and Copenhagen (1948) |
| ... found nothing that pays | from May 1947: *found 8 airports within reach, but every new route to them loses money* |
| Reserve | *saving up for a DC-3 ... until cash above the reserve ... allows it* in 1946; Replace waits for it on 1 January 1947 |
| Spend: suggest, with OK | DC-3 proposals, January to December 1946 |
| ... act, on its days | from 15 March 1947 |
| ... max\_on\_order | 8 order days in 1948; lifted on 1 January 1949 |
| Mix: shares counted on purchases | 100/0 in 1946, 30/70 from 1947 (*bought since 01 Jan 1947: ...*) |
| ... wait: saving up for the kind due | January to mid-March 1947 (a DC-4); 1 January 1949 (a DC-6) |
| ... trade-ins at the fleet limit | not in this game: the fleet stayed below 100 |
| Choose: payback\_months | DC-4 against DC-6, 1 February 1948 and 1 January 1949 |
| ... only routes it can reach from home | *no type on sale has a route it can reach from ATL*, 1 January 1946 |
| Fleet limit (orders count) | not reached: 45 aircraft and 12 on order at the start of 1950 |
| Trim losers | moves on 1 July 1948 and 1 January 1949; deletes empty routes from 1 February 1947 |
| Replace: newer type, payback | from 1 August 1948 (DC-4 to DC-6) and 1 April 1949 (DC-3 to DC-4) |
| ... crew and maintenance by age | every Replace reason, from 1 August 1948 |
| ... right-sizing | 1 August 1949, route R0108: 1 DC-4 for 2 DC-3s |
| ... delivery takes the old one's place, old one handed down | from 1 May 1949 |
| Route every idle aircraft, with repositioning flights | from 1 July 1946 |
| ... lines of up to 4 stops | from 1 January 1947 (JAX-ATL-NYC), 1 November 1948 (NYC-PIT-SAN-SFO) |
| ... not back on a route you took it off, for 30 days | 2 June 1947 |
| Rebalance, flying on along its route or repositioning | from 1 January 1947 |
| Improve routes: add, swap or drop a stop | an add on 1 January 1947 (ATL-DTT to ATL-PIT-DTT), a swap and a drop on 1 April 1947 |
| Spacing | all along, after every change of aircraft on a route |
| The clock stops for proposals and questions | every proposal day in 1946, 2 July and 2 September 1946, 2 March 1947 (no airport bought) |
| Presets | Land grab and Fast growth, saved by you |

To go faster, you can stop reading the log after 1947: from then on the policy needs nothing from you except the edit on 1 January 1949. If you want the clock to stop less often, untick *your policy proposes something* on the Game page once nothing is on suggest (from 1 January 1947 nothing proposes).

## Which ready-made policy does best?

The graph shows how the ready-made policies (the presets on the Policy page) did on their own, from 1946 to 1951. Each line is the average net worth of eight airlines: two new games on the real map (seeds 194898 and 652155), with all four airlines on the same preset. The games used the Enhanced Game's defaults with New York as home, and fares re-priced as in the game (yours every month, the computers' every 3 months). Each line has its own colour, dash and marker, and is named at its end.

![Average net worth of an airline by policy preset, 1946-1951](images/policy_net_worth.svg)

| Preset | 1 Jan 1948 | 1 Jan 1949 | 1 Jan 1950 | 1 Jan 1951 | Airlines in 1951, lowest to highest |
| --- | --- | --- | --- | --- | --- |
| Simple | $4.8M | $14.7M | $34.2M | $58.5M | $33.8M to $99.2M |
| Coverage | $4.0M | $10.9M | $22.2M | $35.9M | $28.1M to $43.2M |
| Autopilot | $4.1M | $11.0M | $23.5M | $33.9M | $29.7M to $38.7M |

- **Simple** (the computer airlines' older play, called Computer then) did best by far. It buys aircraft fast: most of its airlines reached the fleet limit of 100 by 1951. Its airlines also ended furthest apart.
- **Coverage** and **Autopilot** were close. Coverage flies more routes with fewer aircraft each, so it serves more cities. It ended 6% ahead here and 13.5% ahead in two other worlds.
- **Route idle** is not on the graph. It only puts idle aircraft on routes you already have and makes no routes itself, so on its own an airline stays at about $0.5M. It is meant for playing by hand.
- **Off** and **Ask me first** do nothing until you act, so they are left out.

**In worlds shuffled within regions** (goal-test rounds 146 and 147: three worlds, seeds 128384, 956367 and 567105) the order held on average, but Simple varied most:

| Preset | Average airline, 1 Jan 1951 | Lowest airline | Highest airline |
| --- | --- | --- | --- |
| Simple | $44.0M | $10.7M | $81.7M |
| Autopilot | $34.5M | $24.0M | $46.5M |
| Coverage | $33.0M | $16.6M | $54.2M |

Simple came first in two of the three worlds and last in the third, where two of its airlines stayed small. **Autopilot is the safest choice**: none of its airlines fell below $24.0M. Only usable airports count toward the Computer policy's airport limit, so a long wait for landing rights does not stop its buying.

These are averages of a few games. Your own game can come out differently, and a preset can always be changed on the Policy page.

## Ideas to try next

These are suggestions, not steps. Each one teaches something about how the game or the policy thinks.

1. **Keep a save for each month.** Save a dated copy on the 1st of each month (for example `1946-06.json`). Before a risky change, such as a hand-made multi-stop route or a big DC-4 order, save first. Make the change, advance one day, and compare *Projected profit* on the Route outlook. If the result is worse, load the save and try something else. This is the cheapest way to learn what pays.
2. **Buy far-away landing rights early.** If you plan to fly DC-4s to the West Coast, buy LAX or SFO by March 1946. A purchase in January to March is usable the next month. From April the wait grows by one month for every month you delay, up to a year. Rights are cheap (SFO $3k, LAX $6.3k), and a late purchase costs months of DC-4 profit.
3. **Watch the policy think before you trust it.** Run *Ask me first* for a few weeks even if you plan to use *Autopilot*. Every proposal shows the route it picked and why. Click **Why?** on any message, and read the runners-up in the decision log: they show which routes nearly won and by how much.
4. **Change one setting and compare.** On a copy of your save, raise `min_profit` (for example to 20000) or turn `ferry` off, then play the same three months. Compare cash and net worth with your original run. Changing one thing at a time tells you what each setting is worth. To change a rule of the game instead, edit *data/config.json* and load your save with the box *with the settings in data/config.json instead of the save's own* ticked; the message after loading lists what changed.
5. **Play your friend head to head.** In the Players table on the Game page, change one of the Inactive airlines to Human. Each of you plays one airline, switching with *Acting as* at the top of the page. Agree on a rule such as "one turn = one month" and compare net worth on the Airlines page at the end of the year.
6. **Add more competition.** Change the remaining Inactive airlines to Computer. The biggest change is at the airports. Only two airlines can hold landing rights at any airport, and the monthly draft decides who buys first, so the best airports are taken early and some you planned on will already be closed to you. Busy routes such as ATL-NYC also fill up faster, and the policy steers new aircraft to quieter pairs. A policy order does this for you: a *Buy these first* list of airports in order of preference, with fallbacks when one is taken, so your choices are made on time every month.
7. **Study Computer 1.** The computers start on Autopilot, as you can: every rule they follow is a policy order you can read on their Policy page (choose Game Admin under Acting as and Computer 1 under Viewing). The Computer policy, the computers' older way, can be loaded for your own airline to see how it does (see HOW\_IT\_WORKS 11.20). The Airlines page shows what it owns, and the Map page can show its routes alone. If it beats you, its route list is a good hint about which pairs pay.
8. **Try a cautious reserve.** The *Reserve* order keeps, by default, $25,000 plus half a month of last month's operating costs out of reach of aircraft purchases. On a copy of your save, change it to `Reserve act amount=25000 months=2` and play a year. Expect fewer aircraft bought, a bigger cash pile and slower growth: in test games a reserve of 2 months held about $9 million unspent by the end of 1949, and the airline finished last of four, where half a month finished first. In return the airline can ride out a bad month or a fare war without cash going below zero (see HOW\_IT\_WORKS 11.5). Landing rights are never held back by the reserve.
9. **Add to your plan without touching it.** You can add a *Buy also* list at the end of a policy that already works, and another one later, each with its own entries: `BuyAlso act list=(New Orleans, HOU), (Azores)`. They buy only in months when *Buy these first* and *Gateways* buy nothing, in the order written (see HOW\_IT\_WORKS 11.22). Airports can be given by name, and **Find an airport** on the Policy page looks up a code without leaving the page (11.23).
10. **Buy big aircraft ahead of demand.** When cash keeps piling up and you would rather have aircraft, let *Choose* pick the type that earns most whatever its price, and buy even where the estimate shows no profit yet. In Walkthrough 3's policy, from 1948, change two lines to:

```
Spend act share=1 days=1,15 max_on_order=0 per_aircraft=0
Choose act payback_months=999 types=all min_profit=any
```

`payback_months=999` makes the price count for almost nothing, so Choose picks the type that adds most profit per month: on the long-haul routes of late 1948 that is the DC-6 rather than the DC-4, though the DC-4 earns more per dollar. `max_on_order=0` lifts the cap on aircraft on order. `min_profit=any` orders an aircraft even where the estimate is a loss. Your *Reserve* still decides how much stays in the bank. An aircraft with no route that pays waits in the hangar, which is cheaper than flying almost empty, until traffic grows or a new airport opens a route; meanwhile it costs its ownership and takes a place in the fleet (see HOW\_IT\_WORKS 11.8). Remember that new types arrive slowly: the factories build only 4 DC-6s and 4 Viscounts per month for all airlines, and the computers order them too, so a DC-6 ordered in 1949 can take a year to arrive.

11. **Upgrade the fleet at the limit.** Once the fleet reaches 100 aircraft, Spend can buy nothing more, but Replace can trade old types for new ones. Put this in your policy in place of its Replace line:

```
if (fleet_with_orders >= 100) then
  Replace act payback_months=120 max_aircraft_replaced_per_month=0 right_size=on same_role=on close_routes=on min_short_routes=12 min_long_routes=8
else
  Replace off payback_months=120 max_aircraft_replaced_per_month=0 right_size=on same_role=on close_routes=on min_short_routes=12 min_long_routes=8
end if
```

Replace must be in both branches, because every order is said once in every situation (see HOW\_IT\_WORKS 11.26). From the day the fleet, orders counted, reaches 100, DC-3s are replaced by Viscounts and DC-4s by DC-6s (`same_role=on`), as many a month as pay back within 120 months (`max_aircraft_replaced_per_month=0` is no limit). Because the new types are bigger, a route gets only as many of them as carry its passengers (right-sizing), and the old aircraft left over are sold once the new ones arrive: the freed places go to Spend, which uses the new types' range for new routes. With `close_routes=on` the weakest routes still flown by DC-3s and DC-4s are closed too, judged with the connecting passengers they bring to your long-haul flights, and their aircraft are traded in for new types. At least 12 short-haul and 8 long-haul routes always stay; choose your own numbers. Your *Mix* shares keep working at the limit too: when one kind is below its share, the weakest aircraft of the other kind is traded in for it (see HOW\_IT\_WORKS 11.7). Read the log's Replace and Mix lines on the 1st of each month to see each choice (see HOW\_IT\_WORKS 11.9).

12. **Compare your airline with the computers.** The game keeps an analysis record of every airline, month by month (switched on and off on the Game page, beside *Start a new game*). The **Compare** page, after Reports, sets the airlines side by side: money as charts, what each bought and sold, how each aircraft type earned, the best and worst routes, and the policies with the lines that differ marked ≠. Save the game, play the same years again from the same save with one setting changed, and choose the first save under *Saved game beside this one*: the two runs of your airline then stand side by side (see HOW\_IT\_WORKS 7.13). On a long table, such as Routes, type a route number, an airport or a row number in the *Go to* box to jump there; the keys B and N page through the table in view (HOW\_IT\_WORKS 7.14).

13. **Play a world you do not know.** *Start a new game* on the Game page can shuffle the world: every airport keeps its place, but the population and income behind its demand are dealt at random within its region (HOW\_IT\_WORKS 10.7). New York's numbers go to some other North American airport, so a list such as (NYC, BOS) is only a guess. The *show size* circles on the Map page (ticked by default) show where the big markets went: each is the airport's market, people times income, the same measure its landing rights are priced by, then let Expand by range look for them:

```
ExpandByRange act rank=market regions=home ask_when_none=never
```

*rank=market* buys the airport with the most people times income per head within reach, *regions=home* keeps it in your home base's region, and *ask\_when\_none=never* keeps the clock running when nothing is left to buy (the clock stops for that only once a game anyway). Play the same policy in a few worlds (world seed 1, 2, 3, ...) to see whether it wins by its rules or by knowing the map. The game's own seed (12345 unless you change it, or one from the clock) sets the business cycles and the draft order.

14. **Fly the Constellation, the Stratocruiser or the 727.** The game has more aircraft types than the classic twelve. Under *Start a new game* on the Game page, press *All 28* (or tick the ones you want) before *Start new game*: the Constellation can be ordered from 1946, against the DC-4, and the Stratocruiser from 1949, the DC-7 from 1953, the 727 from 1964 and the 737-100 and -200 from 1968 (HOW\_IT\_WORKS 10.8 has their figures and sources). Choose and the computers compare them with the others as usual. The classic twelve play the game as before.

15. **Serve as many people as you can.** Load the Coverage policy (Policy page). Your airline then buys the airports that bring most people for the money, keeps every one of them served (a small city as an extra stop of a nearby route when that is cheaper), and lets its profitable routes pay for the others; when the last 12 months lose money, Profit guard takes an aircraft off the route that costs most per person, or drops it when one aircraft flies it. Watch *People served* on the Airlines page and on the Compare page against an Autopilot airline, and the network on the Map: more small airports, more lines with several stops. HOW\_IT\_WORKS 11.32 says what to look for.

16. **Fly the later 737s.** A game that runs past 1984 can offer the 737-300, -400 and -500, and later the -700, -800 and MAX 8. A game already started can add them on the Game page (*Aircraft types for this game*), and *End of this game* moves the last year so a game can run on to them.

17. **Step in for a computer airline.** *Acting as* lists the computer airlines too, marked *(computer)*. Choose one to try a change to its policy, or to order an aircraft or buy an airport for it by hand; it goes on playing by its policy, and each thing you do by hand is noted in its messages and decision log as an intervention (HOW\_IT\_WORKS 10.2). Choose your own airline again under *Acting as* when you are done.

18. **Watch where the travellers go.** On the Map choose *Flows: the flow model, the coming month* and *by airport pair*, pick a region such as USA (lower 48) and press *Draw map*. Each leg becomes two arrows, one each way, as wide as the travellers it carries a week; each arrowhead, a third of the way along, points to where its travellers go. A hub stands out as the place where the thick arrows meet: to see one clearly, choose *Within N miles of* the hub as the region and *at* the hub, or *show* only the busiest 20 arrows. Switch to *by route* to see whose routes carry them, each in its airline's colour with its symbol, and hold the pointer over an arrow for its travellers, seats and how full it is (HOW\_IT\_WORKS 7.10).

19. **Play fast.** For a long game, on the Game page set *How passengers are settled* to *by the flow model* and the period to *month (a little faster, coarser)*, then play years at a time with the box beside the clock buttons. Estimates then try fewer fares: a game runs about a third faster than by the week, with airlines a few percent poorer (HOW\_IT\_WORKS 17). Once an airline has its full fleet, its Improve routes order looks at its routes every 3 months instead of every month (HOW\_IT\_WORKS 11.12).
20. **Watch it happen on the Dashboard.** Open the Dashboard (key K) and play a few years: the map, the net worth graph and the table of all airlines are drawn again together as the clock runs, so you can see a new route on the map and its effect on net worth side by side. Add, move or remove panels, or change the map's settings in its panel, without stopping the clock; *Draw the panels again* sets how often, in seconds or in game time (HOW\_IT\_WORKS 7.11).

## Goals and the orders that reach them

A policy is a list of orders, and each order serves a goal. This section starts from the goal. Each entry gives the line or lines to put in your policy on the Policy page (in place of the order's line if your policy already has one), and what the decision log says when the order acts. *How the game works* (HOW\_IT\_WORKS) section 11 has every setting.

**1. Get a gas stop when your aircraft need one.** You hold London, but your DC-4s (range 2,500 miles) cannot fly the 3,461 miles from New York; later you would rather serve Europe with Viscounts (1,725 miles). Let Expand by range buy the stops on the way first:

```
ExpandByRange act reach=affordable gas_stops=2
```

In a month when no airport within reach would pay back its rights within two years (it buys Los Angeles first), it looks at the airports you hold outside your home region that a type you own, have on order or could buy cannot reach. It works out which type would serve them best for its price and buys the next stop that type needs, using at most two stops to reach an airport. The log says: *gas stop (gas\_stops=2): YQX lets a DC-4 (range 2,500 miles) reach LON from NYC*. Gander is the usual first answer on the North Atlantic. Once the Viscount is on sale, a second stop such as Keflavik or the Azores follows. The Coverage policy has gas\_stops=2 (HOW\_IT\_WORKS 11.4).

**2. Open an ocean crossing before you need it.** If you know the way you want, name it as a chain. The stops are bought in order, one per month, whether or not an aircraft can use them yet. That matters, because each airport has only two slots:

```
Gateways act chains=((BOS, YQX, SNN, LON)), ((SFO, HNL, AWK, GUM)) from=1946-07
```

The log says: *chain 2 of Gateways, (SFO, HNL, AWK, GUM): its next stepping stone you do not hold*. Walkthrough 3 uses this (HOW\_IT\_WORKS 11.3).

**Do not be the last airline to a region.** With four airlines and two slots at each airport, the first two airlines to reach a region can take every airport in it. In one test game, Player 1 and Computer 1 crossed the Atlantic in 1948 and held both slots at Reykjavik, London and every other European airport by January 1950. Computer 3 reached Shannon in May 1951, found no slot left in Europe, and stayed at about $35 million until 1955 while Computer 2 grew past $200 million. A holder may sell its slot at auction, but nothing makes it sell, so claim the region you mean to fly to early, even before an aircraft can reach it.

**3. Hold one big city far away, then the airports that lead to it.**

```
ExpandByRange act reach=any rank=population far=1 bridge=on
```

It buys the largest city still open anywhere. While that city is out of reach of every type you have, it buys no second one out of reach, and it buys first the airport that brings it within reach. The log says: *bridge: DEN brings ANC within reach of your aircraft* (HOW\_IT\_WORKS 11.4).

**4. Make sure you get the airports you want most.**

```
BuyFirst act list=(BOS, PHL), (MIA), ((CHI, DEN))
```

Each month it tries the entries in order. (BOS, PHL) buys Boston, or Philadelphia if Boston is full, and is then done. ((CHI, DEN)) buys both, one per month. The log says *buy landing rights at ...* with the entry it served (HOW\_IT\_WORKS 11.2).

**5. Keep more cash in the bank.**

```
Reserve act amount=25000 months=2
```

No aircraft is bought that would take cash below $25,000 plus two months of last month's costs. Landing rights are not held back (HOW\_IT\_WORKS 11.5; Ideas to try next, 8).

**6. Buy aircraft only where they pay back.**

```
Choose act payback_months=24 min_profit=0
```

A type is chosen only where its estimated profit pays back its price within 24 months, and an order is placed only where the estimate is not a loss. The log's Choose line names the type, the route and the months to pay back (HOW\_IT\_WORKS 11.8).

**7. Keep every airport you hold served, feeder lines too.**

```
Serve act cities=all take=idle max_loss=any extend=on order_when_pays=on
ProfitGuard act
TrimLosers off
```

Serve gives each usable airport an aircraft, as an extra stop of a nearby route when that is cheaper. Profit guard drops a route only while the airline as a whole lost money over the last 12 months, so small losing routes that feed your long-haul flights stay. Trim losers would cut them one by one. This is how the Coverage policy works (HOW\_IT\_WORKS 11.29, 11.31, 11.32).

**8. Replace old aircraft with the newer type of the same kind.**

```
Replace act payback_months=120 same_role=on right_size=on
```

DC-3s are replaced by short-haul types such as the Viscount and DC-4s by long-haul types such as the DC-6, where the newer type pays back within 120 months. A route gets only as many of the bigger aircraft as carry its passengers. The log's Replace line names each trade (HOW\_IT\_WORKS 11.9; Ideas to try next, 11).

To see what an order did and why, open the decision log on the Log page, or click **Why?** beside a message. Load a save and change one line at a time: that is the quickest way to learn what each order is worth.

## A Regional game in a small territory

In a Regional game (HOW\_IT\_WORKS 13) your airline may start in a small territory, such as Europe, Africa and Middle East or Latin America in 1946, while another airline has all of North America. Expect to grow more slowly than that airline: you have fewer big cities, and a slower start type. Judge your airline against your own earlier games, not against the biggest one. These are the results of six-year tests with an earlier version of the game, without a fleet limit (1946 to January 1952, seed 12345 unless named, every airline on Autopilot except where your own policy is changed), net worth of your airline on 1 January 1952:

| Your policy | Europe | Europe, seed 1001 | Latin America |
| --- | ---: | ---: | ---: |
| Autopilot | $13.9M (25 aircraft) | $14.6M (30) | $11.0M (20) |
| Autopilot with a lower Reserve: `Reserve act amount=5000 months=0.15` | $12.7M (30) | | |
| Autopilot buying every day: `Spend act share=1 days= ` | $13.7M (27) | | |
| Autopilot with both, Spend on the 1st and 15th | $13.7M (31) | | |
| Autopilot with the Simple policy's Choose line | $11.3M (42) | | |
| The Simple policy | $16.4M (44) | $14.6M (47) | $20.2M (4) |

What this shows:

- **Spending faster does not help.** A lower Reserve and more buying days each changed the result by less than the difference between two seeds. Autopilot is not short of cash in a small territory; it is short of routes that pay.
- **The Simple policy did as well or better** in all three tests. In Europe it buys more, cheaper aircraft (44 against 25). To try it, choose *Simple* in the Policy list on the Policy page and press *Load policy*, on a copy of your save, and compare a few years later.
- **Watch the shared ports.** In Latin America, Autopilot's airline grew to $20.1M by 1950 with 39 aircraft, flying many routes through the shared ports MSY, MIA and LAX to New York and Los Angeles. From 1950 the North American airline, with over 200 aircraft, took those routes: they lost money, and Trim losers sold 30 aircraft in 18 months. The Computer policy's airline sold its aircraft sooner and kept the cash ($16.4M of its $20.2M). Neither kept flying much. When your routes through shared ports start to lose (the Routes page, and the Trim losers lines in the decision log), look for routes inside your own territory while you still have the cash to fly them.

## Quick reference: policy text, stops, pages

### Policy text

One line per order: the order's name, its mode, then any settings as `name=value`. A `name =` line names the policy, and anything after `#` is a comment. Capitals, spaces, underscores and dashes in names don't matter. A setting you leave out keeps its default, and the game writes the settings back out, leaving out `ferry_margin` while ferry is off. Every order must be listed, even when it is off; when you leave some out, as in the example below, the game puts them in, each off and marked `# added:`, and you press **Use this policy for now** (see HOW\_IT\_WORKS 11.26).

```
# my first policy
name = Safe start
RouteIdle suggest ferry=off min_profit=5000
Spacing act min_aircraft=2
```

The three modes are **off** (the order does nothing), **suggest** (it proposes, and you press OK or Dismiss) and **act** (it does the work and logs why).

| Order | What it does | Settings (default) |
| --- | --- | --- |
| RouteIdle | Puts each idle aircraft on the route, or opens the new two-airport route, where it adds most to monthly profit | `ferry` (on): may fly to a better route elsewhere first (a repositioning flight, selling tickets); `ferry_margin` (0.2): that pair must beat the best one where the aircraft stands by 20% after the flight's cost and the days it takes; `min_profit` (0): leave the aircraft idle unless it adds more than this per month |
| Spacing | Turns on even spacing once a route has enough aircraft, once per route | `min_aircraft` (2) |

### Built-in policies

| Policy | RouteIdle | Spacing |
| --- | --- | --- |
| Off (new human airlines) | off | off |
| Simple (called Computer until build 106; the computer airlines from build 47 to 58) | act | act (since build 54) |
| Route idle (called Classic until build 71b; the computer airlines until build 46) | act | act (since build 54) |
| Ask me first | suggest | suggest |
| Autopilot (the computer airlines since build 59) | act | act |

Policies you save yourself (**Save policy**) are kept as text files in the game's `policies` folder. The Players table on the Game page has a *Policy at start* column: pick a policy there and every new game gives that airline the policy, so *Start new game* no longer leaves you with the Off policy (see HOW\_IT\_WORKS 10.5 and 11.17).

*Ask me first* also proposes *Rebalance* and builds lines of up to 4 stops. *Autopilot* also acts on *Expand by range* and on the buying orders: *Reserve* ($25,000 plus half a month of costs), *Spend* (on the 1st), *Mix* (half short haul, half long haul), *Choose* (payback 24 months) and *Trim losers*, and on *Rebalance* and *Improve routes*. It also replaces old aircraft with newer types (*Replace*), rescues the cash when it goes below zero by cancelling orders and then selling the worst aircraft (*Rescue*), and, for an airline in Asia and Pacific, opens the island chains to Asia (*Gateways*, in an if block). The Simple policy has *Rescue* too. *How the game works* (HOW\_IT\_WORKS), section 11, explains each order with examples, and its section 12 lists every setting. Walkthroughs 1 and 2 use only the routing orders; Walkthrough 3 uses most of the others.

Orders can depend on conditions (see HOW\_IT\_WORKS 11.18), with blocks nested as deep as you like, written the way a programmer would. *Mix* (11.7) sets the share of your purchases that is short haul and long haul (each type's kind is in the game's data: the DC-3 is short haul, the DC-4 and DC-6 long haul):

```
if (profit_12_months >= 600000) then
    Mix act short=50 long=50 wait=on
else
    Mix act short=100 long=0 wait=on
end if
```

This buys only short-haul aircraft until the last three months' profit, times four, reaches $600,000 per year, and from then on buys short haul and long haul in turn. An order inside a block must be in every branch, and every block has an else, so that in every situation exactly one line says what the order does. With `wait=on`, when the kind whose turn it is cannot be paid for yet, the policy saves up for it rather than buying the other kind. *How the game works* (HOW\_IT\_WORKS), 11.18 and 12.3, lists the conditions you can test, and 11.5 to 11.8 and 12.1 the buying orders and their settings.

An older policy file, with *Cash floor*, *Order aircraft*, *Fleet mix* or *Buy mix*, is converted when you load it, and the message says what each old line became (see HOW\_IT\_WORKS 11.26).

### Stop the clock when...

These checkboxes are on the Game page. The clock always stops if your own airline goes bankrupt. Only airlines played by people stop the clock: a computer airline's boxes stop nothing. While your policy routes idle aircraft (Route every idle aircraft on), the first two boxes do not apply, and the third stops the clock only once in a game; after that each idle aircraft it cannot place is a line in the log and the decision log, so a long run goes on.

| Stop when | Default |
| --- | --- |
| an aircraft is stranded (it cannot fly its route) | off |
| an aircraft is delivered with no route to fly | on |
| the first time your policy finds no route for an idle aircraft (stops once a game; only log entries if unticked) | on (since build 60) |
| cash drops below zero | on |
| your policy proposes something (the *Waiting for you* list) | on |
| landing rights you asked for are not bought (lost in the monthly draft) | on (since build 74h) |

The clock also stops whenever your policy asks you something (an Alert entry, a list with nothing left to buy, or a draft turn in which no landing-rights order finds an airport; that one stops the clock only the first time, and then is a message each month, or never with *ask\_when\_none=never* on Expand by range). The question is shown in a red banner marked ⚠ under the top bar, like a proposal, until you move the clock on, and the status line turns red with the same mark.

**Other Airlines.** Every city pair also has an offer from *Other Airlines*, standing for every airline not in the game, with seats from the historic traffic (half of it in a new Classic game, all of it in the Enhanced Game and the Analytical Tool; the Analytical Tool's *Other Airlines strength* box sets 0 to 1 for the next new game). While fares are regulated every seat you fly on a pair is a seat fewer for it; after 1978 it sells at the cost of flying the pair. Try a route and the Route outlook already count it. Reports, *Other Airlines*, shows how many travellers in your markets chose it. See HOW\_IT\_WORKS section 14.

**Why a losing route is kept.** Reports, Routes has a *Connecting revenue* column (what the route's passengers who change planes are worth to your other routes, as Trim losers counts it), *Profit with connecting*, and a *Trim losers* column saying why the policy keeps the route or when it will move its aircraft. One *LF* column shows the route's load factor; the details window keeps it by class. An *Aircraft* column counts each route's aircraft, and the route's details window lists them with their own figures; click an aircraft's id to move or sell it. Reports, Aircraft links each aircraft to its window and its route to the route's window the same way. See HOW\_IT\_WORKS 11.25.

**A fleet over the limit.** If an airline ever owns more aircraft than the fleet limit, something went wrong in the game. A red line on the Game page says so, the game goes on, and a zip named *FleetCheck\_* with the date and the airline is saved in the saves folder: send it to Claude. Once a month the game sells the weakest aircraft until the fleet is back at the limit. See HOW\_IT\_WORKS 1.7.

**Marking rows.** Click a row of a long table, such as Reports, Routes, to mark it with a ★; it stays marked as you sort and page. Click it again to unmark it.

An error, such as a policy text the game refused or a save name with a space in it, is shown in a red box marked ✖ under the top bar and beeps once (questions do not beep). The *Sound* section of the Game page turns the beep off or tests it. Warnings marked ⚠ in the message after **Use this policy for now** (an order the new text turned off, an airport nothing you hold can reach) change nothing; read them and decide.

### Buttons and keys

| Where | Buttons |
| --- | --- |
| Header | **Next day** (key D), **Next week** (key W), **Next 1st/15th** (key H), **Next month** (key M); while the clock runs (since build 49) **Stop** (key Q) and **Show the latest day** (key G) |
| Every page | Since build 48: keys 1 to 9 and 0, T, E and L open the pages (shown small beside each name in the menu; since build 57 also C, Settings); J jumps to the page's main box (/ until build 66), Esc leaves a box, ? lists every key. Since build 67 / opens the Find box on the top bar. Since build 57 Settings, Messages, Log, Export to Claude, Compare and Game Admin are in the *Utilities* menu at the end of the list of pages, and since build 67 the Site map (key I) |
| Policy page | **Use this policy for now** (under the Orders table, and under As text: key U), **Load policy** (key P), **Save policy** (to a file), **Find an airport** (then **Insert**), **Discard** (unsaved changes kept from before), **OK** / **Dismiss** on each proposal (key O: the first OK), and **Bring back** on a dismissed one in the decision log; since build 52 **Use this policy for now** and **Cancel** in the floating panel that appears at your first change |
| Airports page | **Submit choices** (the 1st of a month) or **Buy** (other days) landing rights, key Y (after the month's purchase the airports for sale are still listed, without the button) |
| Fleet page | **Order** an aircraft (key R) |
| Routes page | **Create** a route |
| Aircraft window (click an aircraft's id on the Fleet page) | **Assign route** (key A; with a repositioning flight first if the route is elsewhere), **Take off route** |
| Messages page | **Why?** opens the decision that caused a message |

## Index

Where *How the game works* (HOW\_IT\_WORKS) explains each part of the game. The numbers are its sections and subsections.

| Term | How the game works (HOW\_IT\_WORKS) |
| --- | --- |
| A computer's first airport: only for late starters | 11.4 Expand by range (ExpandByRange) |
| Accounting, how faithful | 6.4 How faithful the accounting is |
| Act, Suggest, Off (modes) | 11.1 Modes and policy lines |
| Acting as a computer airline (interventions) | 10.2 Game Admin and acting as another airline |
| Acting as another person's airline | 10.19 Two or more people on one screen |
| Actions on aircraft (assign, refit, sell) | 2.7 Actions on aircraft |
| Aircraft at start (new game) | 10.9 Starting positions |
| Aircraft filter (Map page) | 7 Where to see this in the reports |
| Aircraft to add (Route outlook) | 10.1 Route outlook |
| Aircraft types added to a game in progress | 10.8 A new game: the aircraft types offered |
| Aircraft types, new | 1.1 New aircraft types and aircraft without a route |
| Aircraft types offered (new game) | 10.8 A new game: the aircraft types offered |
| Airline pay in history (LaborCosts) | 20 Costs that follow history: fuel and airline pay |
| Airport names in policy lists | 11.23 Writing policy text: names, wrapped lines and warnings |
| Airport seam and bank seam (classic stand-ins) | 21.1 The two seams |
| Airports for sale after the month's purchase | 1.3 Landing rights: the monthly draft |
| Airports in use (Airlines page) | 7 Where to see this in the reports |
| Airports page sort by market | 10.16 Landing rights on the Airports page |
| Airports page: sorting and Miles from | 7 Where to see this in the reports |
| Airports with no slot left (not for sale) | 10.16 Landing rights on the Airports page |
| Alert (Buy these first) | 11.2 Buy these first (BuyFirst) |
| Analysis record (on/off switch) | 7.13 The analysis record and the Compare page |
| Analytical Tool (way to play) | 15 Three ways to play |
| Annual tax return | 6.2 Depreciation and income tax |
| Anywhere (Expand by range, reach=any) | 11.4 Expand by range (ExpandByRange) |
| Arrival date and rival aircraft in Try a route | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Ask Claude about this game | 10.4 Ask Claude about this game |
| Ask me first (built-in policy) | 11.17 Built-in policies and policy text |
| AskWhenDone (Buy these first) | 11.2 Buy these first (BuyFirst) |
| Assign all idle aircraft (never to a losing route) | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Auctions (Auctions) | 11.27 Auctions (Auctions) |
| Auto saves (every month, Auto_) | 10.3 Saving, loading and going on later |
| Autopilot (built-in policy) | 11.17 Built-in policies and policy text |
| B737-300, -400, -500, -700, -800, MAX 8 | 10.8 A new game: the aircraft types offered |
| Bankruptcy | 1.2 Cash below zero |
| Beep on errors | 10.6 Errors: the red box and the beep |
| Best new routes between your airports | 7 Where to see this in the reports |
| Best new routes for one type (Type box) | 7 Where to see this in the reports |
| Best share and a route no type can fly | 10.1 Route outlook |
| Best share of the fleet in groups | 10.1 Route outlook |
| Block time | 2.4 Block time |
| Book value of an aircraft | 6.2 Depreciation and income tax |
| Books, the federation's (each month's change in every account) | 21.3 The books |
| Border factors (demand between regions) | 18.3 What the game does with the data |
| Bounced tax payment (2% penalty) | 6.3 The tax building up, and a payment that bounces |
| Boxes of the Policy page (Orders table) | 11.28 The Policy page, part by part |
| Bridge (Expand by range, bridge=on) | 11.4 Expand by range (ExpandByRange) |
| Built-in policies | 11.17 Built-in policies and policy text |
| Built-in policies in Find | 7.16 Find and the Site map |
| Business case (the record of a deal; its history of steps) | 21.6 Business cases: a trade of landing rights |
| Buttons stay on their page | 10.21 Pages that keep their place |
| Buy also (BuyAlso) | 11.22 Buy also (BuyAlso) |
| Buy these first (BuyFirst) | 11.2 Buy these first (BuyFirst) |
| Buy-all entry ((...)) | 11.2 Buy these first (BuyFirst) |
| By hand (decision log) | 10.2 Game Admin and acting as another airline |
| C++ engine (the days played by a library; Settings, Engine) | 19.1 The C++ engine |
| Cabin layout studies twice a year (switch, cost, warning) | 10.11 Market studies |
| Cabin layouts on the pair named (market study) | 10.11 Market studies |
| Cabotage, strict | 13 The Regional game |
| Cargo | 3.1 Cargo |
| Cash at start, at least the cheapest type | 10.9 Starting positions |
| Cash at start of month (before its ownership charge) | 10.17 Cash, net worth and the monthly statement |
| Cash available (banner) | 1.2 Cash below zero |
| Cash below zero | 1.2 Cash below zero |
| Cash below zero for part of a day | 1.2 Cash below zero |
| Changing an aircraft's route | 2.2 Changing an aircraft's route |
| Charts of routes by length (Compare page) | 7.13 The analysis record and the Compare page |
| Choose (Choose) | 11.8 Choose (Choose) |
| Choose near the end of a game | 10.13 The end of the game |
| Cities an airline must serve | 11.29 Serve these cities (Serve) |
| City names on the route card | 10.18 Routes: names, waiting routes and repeats |
| City people and income from history | 18.2 The data, part by part |
| Classic (way to play) | 15 Three ways to play |
| Classic's start date | 10.9 Starting positions |
| Clock running in the background | 1.4 Reading the pages while the clock runs |
| Clock stops | 11.19 The clock |
| Column widths (drag a heading's edge) | 7.14 Long tables: sorting, scrolling, marking and Go to |
| Comment out / Uncomment (Policy page) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Comments kept in the policy text | 11.23 Writing policy text: names, wrapped lines and warnings |
| Compare page | 7.13 The analysis record and the Compare page |
| Computer airlines | 11.20 Computer airlines |
| Computers start on Autopilot | 11.20 Computer airlines |
| Computers vary a little (ComputerVariety) | 11.20 Computer airlines |
| Conditions (if blocks) | 11.18 If, then, else |
| Connecting passengers in route estimates | 10.1 Route outlook |
| Connecting tickets (change planes) | 5.3 Connecting (change planes) |
| Connecting tickets table (Routes page) | 7 Where to see this in the reports |
| Constellation, Stratocruiser, DC-7, 727, 737-100/-200 | 10.8 A new game: the aircraft types offered |
| Coverage (built-in policy) | 11.32 The Coverage policy and people served |
| Coverage (Expand by range, rank=coverage) | 11.4 Expand by range (ExpandByRange) |
| Coverage waiting message | 11.4 Expand by range (ExpandByRange) |
| Crew limit, 10 block hours per day | 2.3 When an aircraft leaves |
| Curfew | 2.3 When an aircraft leaves |
| Dashboard (panels that follow the clock) | 7.11 Dashboard |
| Dashes typed between airports | 11.1 Modes and policy lines |
| Day by day in one process (new games) | 19.1 The C++ engine |
| Deals page (offers, counter-offers, valuations) | 21.8 The Deals page |
| Decision log | 11.16 The decision log |
| Decisions in Flow mode: as the period suggests | 17 Flow mode |
| Decisions in Flow mode: one process by the week too | 17 Flow mode |
| Delivery wait (Choose) | 11.8 Choose (Choose) |
| Demand by trip (who was turned away) | 9 Demand by trip: who was turned away |
| Departure fee, handling, flying cost | 6 Money on each flight |
| Departures per week (timetable cap) | 2.8 Departures per week (the timetable cap) |
| Depreciation | 6.2 Depreciation and income tax |
| Double parentheses (Gateways chains) | 11.3 Gateways |
| Draft, landing rights | 1.3 Landing rights: the monthly draft |
| Empty routes, deleting | 11.25 Trim losers (TrimLosers) |
| Empty seats in route estimates (EmptySeatsMemory) | 19.1 The C++ engine |
| End its turn (the host, for an airline that is away) | 10.20 Network play |
| End of this game (change the last year) | 10.13 The end of the game |
| Engine check (tools/engine_check.py) | 19.1 The C++ engine |
| Enhanced Game (way to play) | 15 Three ways to play |
| Era aircraft and cash (later starts) | 10.9 Starting positions |
| Errors (red box) | 10.6 Errors: the red box and the beep |
| Estimates try several fares | 10.1 Route outlook |
| Even spacing | 2.6 Even spacing |
| Every order listed (a valid policy) | 11.26 A policy that accounts for every order |
| Every route loses (Expand by range message) | 11.4 Expand by range (ExpandByRange) |
| Expand by range (ExpandByRange) | 11.4 Expand by range (ExpandByRange) |
| Expand by range: rank=hub (connectivity matrix) | 11.4 Expand by range (ExpandByRange) |
| Explanation boxes (Try a route, Route outlook) | 7 Where to see this in the reports |
| Explanation buttons (Policy page) | 11.28 The Policy page, part by part |
| Express routes | 4.5 Express routes |
| Far (Expand by range, far=) | 11.4 Expand by range (ExpandByRange) |
| Fast library for Flow mode (optional, C++) | 19.3 The fast library for Flow mode |
| Federation (federates, seams, the Post Office) | 21 The federation: two seams and the Post Office |
| Feeder credit (seats otherwise unsold) | 11.25 Trim losers (TrimLosers) |
| Feeder routes, value of | 10.1 Route outlook |
| Ferry (repositioning flights) | 11.15 Repositioning flights |
| Find an airport (Policy page) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Find box (key /) | 7.16 Find and the Site map |
| Finite (once) route | 2.1 Routes |
| First come, first served (until 1978) | 4.4 Who gets the seats within a round |
| Fix offered (# added) | 11.26 A policy that accounts for every order |
| Fleet check (an airline over the fleet limit) | 1.7 The fleet check |
| Fleet limit (100 aircraft, orders count) | 11.6 Spend (Spend) |
| Fleet limit per territory (Analytical Tool) | 13 The Regional game |
| FleetCheck zip (diagnosis to send to Claude) | 1.7 The fleet check |
| fleet_size (starting position) | 10.9 Starting positions |
| Flight traces | 8.1 Flight traces (for analysis) |
| Flow mode by the month: fares paid as flown | 17 Flow mode |
| Flow mode (passengers settled by the flow model) | 17 Flow mode |
| Flow model against last month (report) | 16 The flow model (estimates) |
| Flow model (estimates of the whole month) | 16 The flow model (estimates) |
| Flows on the Map: filters (busiest arrows, one airport) | 7.10 Map |
| Flows on the Map (two-way arrows by travellers) | 7.10 Map |
| Fuel burn per hour (FuelGPH) | 20 Costs that follow history: fuel and airline pay |
| Fuel prices in history (FuelPrices) | 20 Costs that follow history: fuel and airline pay |
| Game Admin | 10.2 Game Admin and acting as another airline |
| Game Admin in Classic; Actions taken (Log page) | 10.2 Game Admin and acting as another airline |
| Game type (Classic or Regional) | 13 The Regional game |
| Gateways | 11.3 Gateways |
| Give way, seat for seat (Other Airlines) | 14 Other Airlines |
| Giving way (Other Airlines, GiveWay) | 14 Other Airlines |
| Global or Regional (Players table) | 10.5 Players table |
| Go to (long tables) | 7.14 Long tables: sorting, scrolling, marking and Go to |
| Groups of airports, named | 11.17 Built-in policies and policy text |
| Groups of travellers | 4.6 Groups, not individuals |
| Held buttons (while the clock runs) | 1.4 Reading the pages while the clock runs |
| Helper program for the deals (analysis beside the clock, five days) | 21.6 Business cases: a trade of landing rights |
| Hidden by the way to play (notes, refusals) | 15 Three ways to play |
| HoldTax (tax hold-back) | 11.5 Reserve (Reserve) |
| Home base list: market beside each airport | 10.7 A new game: seed, world and home base |
| Home base list: the next game's markets | 10.7 A new game: seed, world and home base |
| How to fix a refusal | 11.24 The policy boxes: line numbers, refusals and links |
| Idle aircraft advised only where it can get to | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Idle aircraft with no route (stop box) | 11.19 The clock |
| Idle cash in the cash box | 10.17 Cash, net worth and the monthly statement |
| Idle cash: line on every page with the route study | 10.15 Route advice |
| If, then, else | 11.18 If, then, else |
| Improve routes every 3 months once the fleet is full | 11.12 Improve routes (ImproveRoutes) |
| Improve routes (ImproveRoutes) | 11.12 Improve routes (ImproveRoutes) |
| Inactive airlines: warning before Start | 10.5 Players table |
| Income tax | 6.2 Depreciation and income tax |
| Interest rates from history (Treasury bill, prime, Aaa, Baa, municipal) | 21.5 Interest rates from history |
| Interline tickets | 13 The Regional game |
| Intervention (decision log) | 10.2 Game Admin and acting as another airline |
| Investment Banker's report on an airport (likely gain, and what each holder would ask) | 21.9 The Investment Banker's report on an airport |
| Kept answers of route estimates (C++ engine) | 19.1 The C++ engine |
| Keys for pages and buttons | 7.15 Keys |
| Landing rights | 1.3 Landing rights: the monthly draft |
| Landing rights, bought from another airline (a trade) | 21.6 Business cases: a trade of landing rights |
| Landing rights usable only after the game ends | 10.13 The end of the game |
| Last months: route study types and the idle-cash note | 10.13 The end of the game |
| Last year of sale (aircraft types) | 10.8 A new game: the aircraft types offered |
| Lines (routes of 3 or more stops built by the policy) | 11.10 Route every idle aircraft (RouteIdle) |
| Load factor, where to see it | 7 Where to see this in the reports |
| Load policy | 11.17 Built-in policies and policy text |
| Loading with today's settings | 10.3 Saving, loading and going on later |
| Local tickets | 5.1 Local |
| Long lists show their scroll bar | 10.21 Pages that keep their place |
| Loss carryback and carryforward | 6.2 Depreciation and income tax |
| Losses carried forward | 6.2 Depreciation and income tax |
| Mail page (the Post Office: boxes, messages, the books) | 21.4 The Mail page |
| Map circles on 1946's scale; Map.CircleSize | 7.10 Map |
| Map size on the screen (Smaller, Larger, Fit window) | 7.10 Map |
| Market of each airport for sale | 10.16 Landing rights on the Airports page |
| Market: people times income to the power 1.5 | 10.7 A new game: seed, world and home base |
| Market rule (Other Airlines after 1978) | 14 Other Airlines |
| Market study | 10.11 Market studies |
| Marking rows (long tables) | 7.14 Long tables: sorting, scrolling, marking and Go to |
| Max age = life (Replace) | 11.9 Replace with a newer type (Replace) |
| Memory (weekly split) | 1.5 The weekly split by airline |
| Milk runs (Serve, extend=on) | 11.29 Serve these cities (Serve) |
| Min profit, any (Choose) | 11.8 Choose (Choose) |
| Mix (Mix) | 11.7 Mix (Mix) |
| Month factors (log, tools/month_factors.py) | 1.4 Reading the pages while the clock runs |
| Month in Flow mode (a little faster, coarser) | 17 Flow mode |
| Months (how often fares are optimized): 1 or 3 | 10.5 Players table |
| Net worth | 11.21 Net worth |
| Net worth, part by part (All airlines) | 10.17 Cash, net worth and the monthly statement |
| Network effect (flow model) | 16 The flow model (estimates) |
| Network play (join codes, seats, run.py --network) | 10.20 Network play |
| New aircraft type message: price, delivery, factory output | 1.1 New aircraft types and aircraft without a route |
| No longer built (aircraft types) | 10.8 A new game: the aircraft types offered |
| No orders that arrive after the game ends | 10.13 The end of the game |
| Not started, started | 10.12 Not started and started; the start save |
| Notes said once (see note N) | 10.21 Pages that keep their place |
| Old policies converted (Cash floor, Fleet mix, Buy mix, Order aircraft) | 11.26 A policy that accounts for every order |
| On order list: route on delivery set when chosen | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| One deal started per year (Federation.DealsPerYear) | 21.6 Business cases: a trade of landing rights |
| One slot left, and your turn in the draft | 10.16 Landing rights on the Airports page |
| Other Airlines (every airline not in the game) | 14 Other Airlines |
| Other Airlines year by year (estimates) | 14 Other Airlines |
| Own mathematics (same result on every computer) | 19.2 The game's own mathematics |
| Ownership charge for next month on the statement | 10.17 Cash, net worth and the monthly statement |
| Ownership cost | 6 Money on each flight |
| Page keys B and N | 7.14 Long tables: sorting, scrolling, marking and Go to |
| Pages keep their place after a button | 10.21 Pages that keep their place |
| Pages reopen where you left them | 10.21 Pages that keep their place |
| Pause (Serve), settle_months, types | 11.29 Serve these cities (Serve) |
| Payback months (Choose) | 11.8 Choose (Choose) |
| People served | 11.32 The Coverage policy and people served |
| Period (Flow mode: week or month) | 17 Flow mode |
| Periodic (repeating) route | 2.1 Routes |
| Play days, weeks, months or years | 10.22 Playing days, weeks, months or years |
| Play this seed again | 10.7 A new game: seed, world and home base |
| Players table | 10.5 Players table |
| Policies daily, weekly or monthly (Flow mode) | 17 Flow mode |
| Policy changes while the clock runs | 1.4 Reading the pages while the clock runs |
| Policy page, part by part | 11.28 The Policy page, part by part |
| Policy, playing by | 11 Playing by policy |
| Policy reference, A to Z | 12 Policy reference, A to Z |
| Policy text | 11.1 Modes and policy lines |
| Post Office (boxes, topics, the next-day rule, the log) | 21.2 The Post Office |
| PreferUsable (Expand by range) | 11.4 Expand by range (ExpandByRange) |
| Presets (now built-in policies) | 11.17 Built-in policies and policy text |
| Preview of the next game's world (See it on the Map) | 10.7 A new game: seed, world and home base |
| Processor cores (weekly split) | 1.5 The weekly split by airline |
| Profit guard (ProfitGuard) | 11.31 Profit guard (ProfitGuard) |
| Range warning (landing-rights lists) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Rank (Expand by range) | 11.4 Expand by range (ExpandByRange) |
| Reach of a new aircraft from the home base | 11.8 Choose (Choose) |
| Reading pages while the clock runs | 1.4 Reading the pages while the clock runs |
| Realistic cost of Other Airlines (CostRule) | 14 Other Airlines |
| Real-world data and its sources | 18 Real-world data: what the game takes from history, and how to bring it up to date |
| Rebalance aircraft (Rebalance) | 11.11 Rebalance aircraft (Rebalance) |
| Record of estimates (what an airline's routes earned against its estimates) | 21.7 What a deal is worth, and how a computer-run airline bargains |
| Refunds | 2.2 Changing an aircraft's route |
| Regional and territory (policy conditions) | 11.18 If, then, else |
| Regional game | 13 The Regional game |
| Regions (Expand by range) | 11.4 Expand by range (ExpandByRange) |
| Replace and route in one order | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Replace with a newer type (Replace) | 11.9 Replace with a newer type (Replace) |
| Reports | 7 Where to see this in the reports |
| Repositioning flights | 11.15 Repositioning flights |
| Re-price when aircraft change (Months, Players table) | 11.13 Re-pricing (not an order) |
| Re-pricing when a rival begins flying a pair | 11.13 Re-pricing (not an order) |
| Rescue (cash below zero) | 11.30 Rescue when cash is below zero (Rescue) |
| Reserve (Reserve) | 11.5 Reserve (Reserve) |
| Reserve, room, and gap (how a deal is valued and bargained) | 21.7 What a deal is worth, and how a computer-run airline bargains |
| Reset to defaults (Settings page) | 10.10 Settings and the Utilities menu |
| Reshuffle | 10.7 A new game: seed, world and home base |
| Retiring at the end of its life (Replace, max_age) | 11.9 Replace with a newer type (Replace) |
| Rights not bought: the alert clears at the next draft | 10.16 Landing rights on the Airports page |
| Rival on an order's route on delivery | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Role: short haul, long haul | 11.7 Mix (Mix) |
| Rounds within a day | 4.3 Rounds within a day |
| Route advice (Game page switch) | 10.15 Route advice |
| Route every idle aircraft (RouteIdle) | 11.10 Route every idle aircraft (RouteIdle) |
| Route idle (built-in policy) | 11.17 Built-in policies and policy text |
| Route idle: only reachable pairs; order form keeps route | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Route names by stops; no duplicate new routes | 10.18 Routes: names, waiting routes and repeats |
| Route on delivery (order an aircraft for a route) | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Route outlook | 10.1 Route outlook |
| Route outlook: counts on a route that flies | 10.1 Route outlook |
| Route outlook: green row for one more aircraft (▲), yellow ▼ | 10.1 Route outlook |
| Route outlook: types no longer on sale | 10.1 Route outlook |
| Route study (Best new routes, bought) | 10.15 Route advice |
| Route study: every type, a warning for a type you cannot order | 10.15 Route advice |
| Route study: routes possible later (rights still waiting) | 10.15 Route advice |
| Routes | 2.1 Routes |
| Routes considered (Reports) | 7 Where to see this in the reports |
| Routes made by hand (left alone by the policy) | 11.25 Trim losers (TrimLosers) |
| Rule of thumb (the computers' guess of a market) | 10.15 Route advice |
| run.py --play | 15 Three ways to play |
| Sale by bids (landing rights offered to every airline; sealed bids) | 21.6 Business cases: a trade of landing rights |
| Same game to the cent (CPython, PyPy, every run) | 19.2 The game's own mathematics |
| Same-day rebooking in Flow mode | 17 Flow mode |
| Save as a starting position | 10.9 Starting positions |
| Save policy (to a file) | 11.17 Built-in policies and policy text |
| Saving a market study as a file (.csv, .html) | 10.11 Market studies |
| Scroll boxes (long tables) | 7.14 Long tables: sorting, scrolling, marking and Go to |
| Seams (airport seam, bank seam) | 21.1 The two seams |
| Seat blocks (interline tickets with the weekly split) | 13 The Regional game |
| Seat values (from 1978) | 4.4 Who gets the seats within a round |
| Seats and cargo units | 3 Seats and cargo space |
| Second choice in the landing-rights draft | 10.16 Landing rights on the Airports page |
| Second choices (flow model) | 16 The flow model (estimates) |
| Seed (new game) | 10.7 A new game: seed, world and home base |
| Seeds before day one (Start again keeps the world) | 10.12 Not started and started; the start save |
| Selling an aircraft in the air: when the sale is made | 10.17 Cash, net worth and the monthly statement |
| Serve every airport (cities=all) | 11.29 Serve these cities (Serve) |
| Serve stops losing routes while the airline loses (stop_while_losing) | 11.29 Serve these cities (Serve) |
| Serve these cities (Serve) | 11.29 Serve these cities (Serve) |
| Service score | 13 The Regional game |
| Set up again (a game not started) | 10.12 Not started and started; the start save |
| Settings page | 10.10 Settings and the Utilities menu |
| Several human players: own searches, same-day factory ties | 10.19 Two or more people on one screen |
| Several territories (Regional game) | 13 The Regional game |
| Shared ports (Regional game) | 13 The Regional game |
| Short routes on the map | 7 Where to see this in the reports |
| Shortlist (pairs tried with Route advice off) | 10.15 Route advice |
| Show size (Map page) | 7.10 Map |
| Shuffled world | 10.7 A new game: seed, world and home base |
| Shuffled world said beside Start new game | 10.7 A new game: seed, world and home base |
| Significant advantage (Federation.Advantage: deals only when worth a quarter more) | 21.7 What a deal is worth, and how a computer-run airline bargains |
| Simple (built-in policy) | 11.20 Computer airlines |
| Site map | 7.16 Find and the Site map |
| Space aircraft evenly (Spacing) | 11.14 Space aircraft evenly (Spacing) |
| Spaces around = (policy text) | 11.1 Modes and policy lines |
| Spend: no other kind when the kind due is out of reach | 11.7 Mix (Mix) |
| Spend saves only for what it can reach | 11.7 Mix (Mix) |
| Spend (Spend) | 11.6 Spend (Spend) |
| Start a new game keeps unused choices when a switch is ticked | 10.21 Pages that keep their place |
| Start date (a game that starts later) | 10.9 Starting positions |
| Start save (Auto_Start_) | 10.12 Not started and started; the start save |
| Starting positions | 10.9 Starting positions |
| Stepping stones (shared ports) | 13 The Regional game |
| Stop button (key Q) | 1.4 Reading the pages while the clock runs |
| Stop the clock first? (a button pressed during a long run) | 1.4 Reading the pages while the clock runs |
| Stops during the weekly split | 1.5 The weekly split by airline |
| Stranded airline | 1.6 A stranded airline |
| Strength (Other Airlines) | 14 Other Airlines |
| Strict cabotage | 13 The Regional game |
| Strict cabotage changes in the log | 10.5 Players table |
| Swap of landing rights (an airport for an airport, with cash either way) | 21.6 Business cases: a trade of landing rights |
| Swappable methods (compare techniques by one name) | 10.23 Swappable methods |
| Synonyms (Find box) | 7.16 Find and the Site map |
| Take turns: End my turn | 10.19 Two or more people on one screen |
| Tax building up this month (kept back) | 6.3 The tax building up, and a payment that bounces |
| Taxes and depreciation (Game page) | 6.2 Depreciation and income tax |
| Territory (Regional game) | 13 The Regional game |
| Test seed (TestSeed, run.py --seed) | 10.7 A new game: seed, world and home base |
| This game (set up now, not started) | 10.12 Not started and started; the start save |
| Through tickets (stay on board) | 5.2 Through (stay on board) |
| Ticks put back by the browser (Game page) | 10.5 Players table |
| Timetable cap (auto, a number, all) | 2.8 Departures per week (the timetable cap) |
| To replace (Fleet page) | 7 Where to see this in the reports |
| Tracking | 8 Tracking (optional) |
| Trade-ins at the fleet limit (Choose, at_limit) | 11.8 Choose (Choose) |
| Trade-ins at the fleet limit (Mix) | 11.7 Mix (Mix) |
| Traveller paths on the Map (Flow mode) | 17 Flow mode |
| Traveller traces (Flow mode report) | 17 Flow mode |
| Travellers (sample) | 8.3 Travellers (for fun) |
| Trim losers (TrimLosers) | 11.25 Trim losers (TrimLosers) |
| Try a route: an airport that cannot be had | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Try a route (Reports, Routes considered) | 7 Where to see this in the reports |
| Try a route (Routes page) | 7 Where to see this in the reports |
| Try a route: what your own routes would lose | 10.14 Idle aircraft, routes on delivery, and what Try a route warns of |
| Turnaround (3 hours) | 2.3 When an aircraft leaves |
| Turned off (warning) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Type for routes with no aircraft (Route outlook; was Projected with) | 10.1 Route outlook |
| Unsaved policy changes panel (Policy page) | 11.28 The Policy page, part by part |
| Unsaved policy text | 11.23 Writing policy text: names, wrapped lines and warnings |
| Updating airline pay (Settings page) | 20 Costs that follow history: fuel and airline pay |
| Updating fuel prices (Settings page) | 20 Costs that follow history: fuel and airline pay |
| Updating the data (for keepers of the game) | 18.5 How to bring the data up to date |
| Use this policy for now (Policy page) | 11.28 The Policy page, part by part |
| Useful life of an aircraft | 6.2 Depreciation and income tax |
| Utilities menu | 10.10 Settings and the Utilities menu |
| Wait for landing rights, on the Airports page | 10.16 Landing rights on the Airports page |
| Wait: saving up for the kind due (Mix) | 11.7 Mix (Mix) |
| Waiting travellers (wait for the next flight) | 4.1 The day's travellers |
| Way to play (Classic, Enhanced Game, Analytical Tool) | 15 Three ways to play |
| Week (weekly split) | 1.5 The weekly split by airline |
| Weekly split by airline | 1.5 The weekly split by airline |
| Whole cents | 6.1 Whole cents |
| Why a losing route is kept (Reports, Routes) | 11.25 Trim losers (TrimLosers) |
| Within the Reserve, no airport | 11.4 Expand by range (ExpandByRange) |
| Wrap long lines (Policy page) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Wrapped lines (policy text) | 11.23 Writing policy text: names, wrapped lines and warnings |
| Your routes (one row per route) | 10.18 Routes: names, waiting routes and repeats |
| Zoom and pan (Map page) | 7 Where to see this in the reports |
