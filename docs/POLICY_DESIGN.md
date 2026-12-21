# AirlineSim: playing by policy (design)

_Design for the policy layer (standing orders, autoplay, computer agents), as of 6 Nov 2026; phases 1-2 shipped in build 35, phase 3 in build 39, fixes in build 40, fleet mix and if blocks in build 41, Buy mix in build 42, Richard's testing fixes in build 43, Buy also lists and airport names in build 44, line numbers, biggest_profit and Replace right-sizing and route closing in build 45, the cleaner buying orders Reserve, Spend, Mix, Choose and Trim losers in build 46, the computers' rules as orders (the Computer preset), the Auctions order, Choose's delivery wait, Expand by range's reach and the feeder credit in build 47, Expand by range's rank, regions and usable-first order, fix hints in refusals and the once-only stop when nothing can be bought in build 48, a clock that runs in the background (pages readable while it runs, Stop) in build 49, the weekly split by airline (each airline plays the week in a process of its own) in build 50, and in build 54 the player's text kept as written, Expand by range far and bridge, Replace max_age=life and the Regional game type, and in build 55 the tax building up kept back, acting as a computer airline and the aircraft catalogue, and in build 56 connecting passengers in route estimates, the conditions regional and territory, the HoldTax setting and the Routes considered report, and in build 59 the computers on Autopilot, the timetable cap, Serve's pause and types, and policy text that ignores spaces around =, and in build 60 Rescue, Replace in Autopilot and one Autopilot for every territory (an if block for Asia and Pacific's gateways). The same text is in docs/POLICY_DESIGN.pdf; the online version is https://claude.ai/code/artifact/63ef272a-7748-4811-b25a-f1e95e521f51._

## Your request

This document answers your message of 12 Oct 2026, 03:52 UTC:

> I doubt I'll be able to get to these tonight. In the meantime, I'd like to discuss long-term plans with you. I have in mind to enable each player to define instructions / policy at a higher level and let the game act on those instructions for the player. For example, I know that I want to grab airports close to the maximum aircraft range from my current cities that are likely to maximize revenue. From ATL, I like to buy NYC, DFW, LAX, SFO, and BOS early on. I know I want to buy gateways to international travel, which amount to GOT and Azores in the Atlantic and HNL, AWK, and Guam in the Pacific. I like to buy as many DC-3s as I can afford early on, because that generates revenue to get me ahead of my rivals. Once I can afford to add DC-4s, I start doing that as fast as possible. Before long I'm receiving new aircraft fast enough that creating routes for them and assigning routes to them is a tedious, repetitive task that must be done to stay ahead. It's exactly the sort of thing a computer should be good at.
>
> Having given players the ability to define policy and tasks to perform at a higher level, I would like the game to continue without requiring the human player to advance the clock all the time. I would like to be able to watch status reports and graphs as time advances, and interrupt to tweak things when I see the need.
>
> Having created a way for players to define policy and watch it happen, I would like to have computer agents define the best policies they can, compare results over a period of time (e.g., the first three or six years), tweak the policies, try again, and improve their technique. I would like to capture lessons learned so I can then use them to improve my own play.
>
> That's what I would like to aim for. I would like your advice about it. This is more than just coding to meet requirements, and I am willing to increase your intensity level above Medium to think about it. Question #1: Do you think what I have in mind might be possible? Question #2: Do you think increasing your intensity level and allowing you to think for multiple sessions would help? Question #3: If a session hits its limit and the thread must terminate, can you automatically resume at the same intensity level when the next session window opens up? You could accomplish two sessions while I'm sleeping, and I would like to take advantage of that.

At 05:17 UTC you chose how to go on:

> I choose option 1: Work on design at maximum level (I've set it to Ultracode in the app). If/when the session hits a limit, wake up and continue in the next session at the same level of effort.

Short answers to your three questions:

1. Yes. See "In short" below.
2. Yes. The higher effort and several sessions produced the code readings, the test runs of your playbook and this document. Your plan's five-hour usage limit was the real constraint: it paused the work four times on 12 Oct, about 9½ hours in all.
3. Yes. Each time the limit lifted, the work resumed by itself at the same effort.

## In short

Yes, all three parts are possible, and much of the groundwork is already in the game. The computer airlines already run on rules through the same actions you use, every game repeats exactly from its seed, and the Python version plays three game years in about 10 seconds.

What I recommend:

1. **Policies as standing orders** you pick from a menu and fill in: "buy these airports first", "order DC-3s whenever cash allows", "give every new aircraft a route". Each order can act, suggest, or stay off, and it records why it did what it did. One small engine runs them in both versions, and the computer airlines move onto the same engine.
2. **Autoplay with a live dashboard,** first in Python, then on the Wolfram desktop, with a step button in the Wolfram Cloud. It stops when something needs you, and you can pause and change the policy at any time.
3. **Learning agents in Python:** a tuner that plays thousands of fair, paired games without using your Claude allowance, and a Claude coach that turns the results into lessons with evidence, each stamped with the build and re-tested when the rules change.

The first thing to build is routes for new aircraft, the tedious part, with the decision log. The biggest risk is that agents learn the game's quirks rather than airline sense; the lessons-document labels each lesson and keeps the quirks on your to-do list. Tonight's test runs also found a bug in build 28's even spacing; see the decisions at the end. A rough prototype of the engine also played your ATL playbook against three computer airlines and won all three test games by about two to one (see the test run at the end of Layer 1).

## The plan at a glance

![The plan at a glance: three layers around one engine](images/policy_three_layers.png)

*The plan at a glance · three layers around one engine (also in the online version of this document, https://claude.ai/code/artifact/63ef272a-7748-4811-b25a-f1e95e521f51).*

You write and tweak a policy; one engine runs it, and the computer airlines' presets, under the same rules in both versions; autoplay shows you what happens and stops when it needs you; the learning agents test policies in thousands of games and write lessons you read and apply.

## What the game already has

Most of the machinery exists. What is missing is a layer that ties it together for a human player. These findings come from reading build 28 of both versions and from test runs of the Python version.

**What we can build on**

- **The computer airlines are already a policy, but a fixed one.** Every 7 days each computer airline looks at its idle aircraft, picks the best city pair the aircraft can reach, creates a two-stop route, assigns the aircraft and re-prices. Once a month it buys one landing right and reviews its routes. Every decision goes through the same queued actions you use, so range, slots, cash and delivery rules are checked the same way. That is the right pattern for player policies.
- **Any airline can be switched to Computer and back at any time.** Today that is an all-or-nothing autopilot.
- **Runs repeat exactly.** The only random draw is the regional business cycle, taken from the game's seed. Two runs from the same save and seed give the same cash to the cent, so two policies can be compared fairly by playing both from the same starting point.
- **The Python version is fast.** A 3-year game with two or three computer airlines takes about 10 seconds. Six years take 2 to 3 minutes, and time grows with the fleet: about 24 seconds per game month with 300 aircraft.
- **Stop switches exist** (aircraft stranded, delivery with no route, cash below zero), and Wolfram desktop already has a Run button with a clock.
- **The game keeps detailed monthly records:** revenue, costs and loads per airline, route, aircraft and leg; a month-end history row per airline; and a ledger of every cash movement that is not a flight.

**Gaps that matter for this plan**

- **The computer airlines' judgement is weak.** Their profit estimate runs about 1.7 times too high. They fly only two-stop shuttles. They cannot see what a gateway is worth, because a gateway earns its money from through and connecting passengers, which the estimate leaves out. They take aircraft off routes and put them back: in a 6-year test, 71% of the aircraft taken off a route were put back on the same route 7 days later. They do no cash planning: a 75-aircraft computer airline went bankrupt on 1 Sep 1951 when the monthly ownership charge took its last $28,500.
- **There is no hook for a player's own policy.** "Computer" is wired into two points of the day, with no switches per behaviour and no settings a player can change.
- **Actions answer only "Queued" or "Rejected".** A queued action does not reserve cash, so five aircraft orders on the same day can each say "Queued" and then fail at the end of the day with only a message.
- **The Python version has no running clock.** "Next week" simulates every day inside one page request, so nothing can be shown until it finishes. Wolfram desktop has a clock; the Wolfram Cloud has none.
- **Nothing records why.** Messages are plain text, kept up to 500 (with four airlines the oldest drop off in under 3 years), and nothing records which rule made a decision or what else it considered.
- **Net worth undercounts expansion.** It is cash plus the sale value of aircraft you own. Aircraft on order and landing rights count as zero, so an airline that has just paid for ten DC-4s looks poorer than it is. The final month of a game is also never recorded in the history.
- **The computer airlines buy landing rights first.** They buy at the start of the 1st of each month, before that day's flights. You get first pick only if you queue your purchase while the date shows the 1st. In Wolfram their timing also depends on real seconds (2.5 seconds after the month opens), so an unattended Wolfram run does not repeat exactly unless that delay is set to 0. Build 29 replaced this race with the monthly draft you proposed (decision 6).

## Layer 1: policies you write

### What a policy is

A policy is a short list of standing orders, the way you would brief a deputy: "buy these airports first", "order DC-3s whenever cash allows", "give every new aircraft a route". You pick each order from a menu and fill in its settings. Each order has a mode:

- **Off:** ignored.
- **Suggest:** the game proposes the action and waits for your OK in a "Waiting for you" list.
- **Act:** the game does it and records why.

Orders can be tied to phases you name, such as "Land grab, 1946" or "DC-4 build-up, from the day a DC-4 is affordable". When two orders compete for the same cash or the same monthly rights purchase, the one higher in the list goes first. A cash floor guards every order: nothing is bought that would take cash below it.

A policy is data, not program code. That is what lets both versions run the same policy and still give identical cash, lets a policy travel inside the shared save, and lets the learning agents (Layer 3) tune it without writing code.

### The orders in the first version

| Area | Order | What it does | Main settings (default) |
| --- | --- | --- | --- |
| Rights | Buy these first | Buys one airport per month from your list, at your turn in the monthly draft. Each entry names one airport, or several to try in order, and can say "stop and ask" if none of them can be bought. When an airport is full, it tells you which one and who holds it (see below). | the list of entries, each with its airports in order and "stop and ask" (off); contested airports first (on); when the list is used up: go on to the next rights order (default) or stop and ask |
| Rights | Gateways | Buys the stepping stones of long-haul routes in chain order, as early as the draft allows and before you can reach them, since each has room for only two airlines | chains in order, written in double parentheses (since build 59), such as ((SFO, HNL, AWK, GUM)); from when (at once, or a date) |
| Rights | Expand by range | Buys airports within a band of your longest aircraft range from airports you hold, best expected profit first | band 75 to 100% of range; ranking; highest price; since build 48 rank (profit, population or market), regions, airports near usable ones first, and ask\_when\_none |
| Rights | Auctions | Since build 47: bids in the bank's auctions of a bankrupt airline's rights: up to the price times in_reach at an airport within reach, times out_of_reach elsewhere, never more than the cash above the reserve | in_reach 1.0, out_of_reach 0.3, every 0 (each day) |
| Fleet | Reserve (build 46; was Cash floor) | Cash kept back from aircraft purchases and refits, counting what is already committed that day; landing rights are never held back | amount $25,000 plus 0.5 months of operating costs |
| Fleet | Spend (build 46; was Order aircraft) | On the listed days, orders aircraft with a share of the cash above the reserve, up to a limit on aircraft on order (trade-ins not counted) | share 1, days 1, no limit on order |
| Fleet | Mix (build 46; was Fleet mix and Buy mix) | Each purchase goes to the kind, short or long haul, furthest behind its share of purchases; waits for the kind due; at the fleet limit trades in the weakest aircraft of the other kind | short 50, long 50, wait on, no limit on trade-ins a month |
| Fleet | Choose (build 46; was type=best) | The type of the kind due with the best profit per month less price ÷ payback months, on routes it can reach from the home base; since build 47 the months waiting for delivery earn nothing | payback 60 months, all types, min profit 0 |
| Fleet | Trim losers (build 46) | Moves an aircraft after losing months on its route, sells it after more on the next one, counting the connecting passengers it brings (since build 47 only in seats the onward flights would not have sold) | settle 2, move after 1, sell after 2 months; sell when cash is short (on) |
| Fleet | Rescue (build 60) | Each day cash is below zero: cancels orders newest first, then sells the aircraft that lost most last month, until the shortfall is covered | cancel orders newest first, sell most losing; on in Autopilot and Computer |
| Fleet | Sell | Sells aircraft idle too long, then the weakest earner if cash is below the floor | idle days (30) |
| Routes | Route every idle aircraft | Each new or idle aircraft joins one of your routes that is turning passengers away, or opens the best new route from where it stands; if nothing pays there, it flies empty to your hub first | route shapes (shuttle; chain of up to 3 stops); shortest DC-4 leg (1,200 miles) |
| Routes | Space aircraft evenly | Turns on even spacing for routes with 2 or more aircraft | on (the build 28 spacing bug was fixed in build 29) |
| Routes | Review routes | Moves an aircraft only after several losing months, and only to a route that promises clearly more | 3 months; 20% better |
| Prices | Re-price | Runs the fare optimizer on a schedule and whenever aircraft join or leave a route | monthly |
| Attention | Stop and ask me | Stops the clock (Layer 2) when something needs you | a new type becomes affordable; a rival takes an airport on your lists; a rights entry marked "stop and ask" misses; cash nears the floor; 1 January |

### How the rights orders work: your airport list

You asked how these orders work, using your early-game airport list as the example. The whole list fits one order, **Buy these first**, once each entry on its list can name a choice of airports and can say "stop and ask". I have added both to the table above. In game codes your list reads as below. Your GOT is GOH (Nuuk), as in your playbook. Reykjavik is REK, the Azores airport is PDL (Ponta Delgada) and Guam is GUM. HNL is entry 8, before AWK, where you meant it to be.

| Entry | Airports, in order of preference | If none can be bought |
| --- | --- | --- |
| 1 | NYC, WAS | stop and ask |
| 2 | DFW, CHI | stop and ask |
| 3 | MIA, PHL | tell me and go on |
| 4 | LAX, SFO | stop and ask |
| 5 | LAX, SFO, SEA | tell me and go on |
| 6 | GOH, REK | stop and ask |
| 7 | PDL | tell me and go on |
| 8 | HNL | tell me and go on |
| 9 | AWK | stop and ask |
| 10 | GUM | tell me and go on |
| 11 | PAR, LON, ROM | stop and ask |
| 12 | LON, ROM | tell me and go on |
| 13 | ROM | tell me and go on |

On the Policy page each entry is one row, with its airports in order and a "stop and ask" tick box. You can also type the list in your own notation, (NYC, WAS, Alert), (DFW, CHI, Alert) and so on, and the page turns it into these rows.

**How the order works through the list.** These are your rules, made exact:

- Once a month, at your turn in the draft on the 1st, the order takes the first entry that still has work to do. It tries that entry's airports from left to right, skips any you already hold (bought, even if not usable yet), and buys the first one that is free. That is the month's one purchase.
- An entry is done once it has bought an airport, or when you already hold all of its airports. So entry 5 buys whichever of LAX and SFO you do not hold yet, or SEA if that one is full or you hold both.
- Each airport it could not buy is reported, in a game message and in the log, with who holds it: "Bought WAS. NYC was full (held by C1 and C2)."
- If none of an entry's airports can be bought, an entry without "stop and ask" goes straight on to the next entry in the same turn, so the month's purchase is not lost. An entry with "stop and ask" stops the clock at the end of that day instead and leaves the month's purchase to you: buy an airport by hand, change the list, or press Run and the order goes on to the next entry.
- A missed entry is not tried again. To give it another chance, move it further down the list.
- If an airport is free but buying it would take cash below your floor, the entry waits for next month rather than counting as missed. In 1946 this hardly arises: NYC, the dearest, costs $20,000.
- An airport you buy by hand counts too: that month's purchase is used, and the list skips that airport later.
- Contested first is off for a list like this, so the order stays yours. When the list is used up, the next rights order takes over, such as Expand by range.

So your thirteen entries need at most thirteen monthly purchases, and an entry that misses without stopping costs no month. You confirmed this rule on 12 Oct: an airport you already hold is skipped, and the entry moves on to its next airport. So entry 1 would buy WAS if you already held NYC, and the same rule is what makes your entry 5 work.

**Named groups and buy-all entries (added 16 Oct).** You asked for two more things in the list notation: names for groups of airports, and entries that buy every airport in a group before the list moves on.

- **Named groups.** A line such as `WestCoast = (LAX, SFO, YVR, PDX, SAN)` names a group once. Any entry in the policy can then use the name where it would list airports, in this order or in another rights order such as Gateways. `(WestCoast)` means one of its airports, in that order of preference, and `(NYC, WestCoast)` puts NYC first and the group's airports after it. A group may include another group, as in `Pacific = (WestCoast, HNL)`, but never itself, directly or through another group. A name must not be an airport code, and capitals don't matter. Changing a group's airports changes every entry that uses it, from the next purchase on. On the Policy page the groups are listed above the orders, and an entry that uses a name shows the name with its airports spelled out under it.
- **Buy all: double parentheses.** `((LAX, SFO, YVR, PDX, SAN))`, or `((WestCoast))`, means buy every airport in the group before moving on. Each month the entry buys the first airport, left to right, that you don't hold yet and that is free. An airport that is full that month is passed over for now but stays wanted. The entry is done only when you hold all of its airports. The order still buys one airport per month, at your turn in the draft, so a group of five takes at least five months, and other airlines' turns come in between.
- **When a buy-all entry is stuck.** If none of its remaining airports can be bought this month, the entry is not dropped, unlike a missed one-of entry. Without "stop and ask", the month's purchase goes on to the next entry, and the buy-all entry is tried first again next month, so a full airport is bought if a place frees up there (an airline sells its rights or goes bankrupt). With "stop and ask", the clock stops in each month it is stuck, until you buy by hand, change the list or untick the box. The Policy page and the log show its progress, for example: "WestCoast: 3 of 5 held; PDX full (C1, C2)."
- **Stop and ask works as before.** `((WestCoast, Alert))` is a buy-all entry with "stop and ask". (Build 43: Alert asks only the first time the entry is stuck; AlertAlways asks every month.) The cash floor works as before too: a free airport that would take cash below your floor makes the entry wait for next month.
- **The range check on saving** looks at every airport in every group, so a group with an airport nothing can reach gets the same warning as a single airport.

**Gateways: buy early, in chain order, and check the chain.** A gateway is bought as soon as its turn comes, whether or not any of your aircraft can reach it yet. Each one has room for only two airlines, so an airline that waits can be locked out of Europe or Asia. What a list needs instead is a check of its links, as leaving out HNL showed. When you save a policy, the Policy page checks every airport on your rights lists against the longest range on sale or announced (the DC-4's 2,500 miles today) and warns you about any airport that nothing you hold, or list before it, can reach. For your first list it would have said: "AWK: nothing before it is within 2,500 miles. HNL (2,299 miles) would link it to SFO." It is only a warning and never holds back a purchase.

The islands can stay in your main list, as here, or go into a Gateways order as chains, such as ((GOH, PDL)) and ((SFO, HNL, AWK, GUM)). The Gateways order buys each chain in order. Where it sits in your policy decides when it gets the month's purchase: placed between two Buy these first orders, it buys the gateways after your first five entries, as this list does.

**What this list runs into in today's game.** These notes say when each airport starts to pay, not when to buy it. Until the Boeing 707 arrives in 1958, the longest range in today's game is the DC-4's 2,500 miles. The game has no DC-6, because it was not in the aircraft list of your original spec (see the last note).

- REK, your second choice in entry 6, is 2,612 miles from NYC and further from WAS, PHL and CHI. From your American airports a DC-4 reaches it only through GOH (888 miles). REK works as a fallback with BOS (2,432 miles), Montreal (2,331) or Ottawa (2,399).
- PDL (entry 7) is 2,563 miles from NYC, just too far. From America a DC-4 reaches it only from BOS (2,393), Bermuda (2,229) or Montreal (2,493), or by way of GOH (2,117) or REK (1,831).
- The Pacific chain starts at SFO: SFO-HNL is 2,395 miles, HNL-AWK 2,299 and AWK-GUM 1,503. LAX-HNL (2,560) is too far for a DC-4, and Wake is 4,388 miles from SFO.
- If entry 11 ends with ROM only, note that ROM is 2,908 miles from GOH. It is in reach from REK (2,052) or PDL (2,029).
- A DC-6 with the 3,000 miles you give it (to-do 15) would change much of this: NYC would reach REK and PDL directly, LAX would reach HNL, and GOH would reach ROM. Wake and Guam would still need HNL. Even a DC-6 cannot reach Asia from Honolulu (Tokyo is 3,856 miles away) or from Anchorage (Sapporo is 3,002). Shemya, which Northwest used from 1947, is to be added with Gander (to-do 16), so the gateways to Asia will be Wake, Guam and Shemya. From Shemya, 1,454 miles from Anchorage, a DC-4 reaches Tokyo (2,041 miles), Sapporo (1,640), Osaka (2,256) and Seoul (2,469).
- Gander, once added (to-do 16), opens most of the Atlantic to a DC-4 from NYC, 1,103 miles away. From Gander a DC-4 reaches Shannon (1,979 miles), London (2,358), Lisbon (2,335), REK (1,597) and PDL (1,634), but not Paris (2,524). New York, Gander, Shannon, London was the usual way to London in 1946.

### How it acts each day

The engine runs your orders at fixed points of the day:

- Landing rights on the 1st of each month, before that day's flights, in a draft: each month the game draws a new random order of all airlines, and in that order each airline makes its one purchase of the month from its rights orders (decision 6; the draft itself is in the game since build 29).
- Fleet, routes and prices every day, after the flights.
- The route review once a month.

Every action goes through the same queued actions you use now, so every rule is checked the same way. Two engine helpers come first. One is a tally of cash already committed today, so five orders on one day cannot overspend. The other is a set of dry-run checks (range, slots, cash) before an action is queued, so the policy knows at once whether an action will work.

### How it explains itself

The engine, not the policy, does the explaining. Every action it takes for an airline, yours or a computer's, writes one entry to that airline's decision log: date, phase, order, action, result and reason, with the runners-up. When an order cannot do what it says, such as buying an airport that is already full, that goes in the log too, and you also get a game message. Three entries as they would look, using the computer airlines' own estimates for 1946:

```
1 Apr 1946  Land grab  Buy these first
            Missed BOS: full (held by C1, C2). List done:
            NYC, DFW and LAX bought; SFO and BOS missed.
1 Apr 1946  Land grab  Gateways #1
            Bought GOH for $500; usable 1 Jun 1946.
1 Apr 1946  Land grab  Route idle aircraft
            New DC-3 AC0005 at ATL joins ATL-NYC: estimate
            $24,000 per month. Runner-up: ATL-DFW $23,200.
```

The log is saved with the game, can be filtered by order, aircraft or route, and each game message gets a "Why?" link to its line. The learning agents read the same log. The log stays small: in the test run below, your playbook's log had 63 entries in three years; a large airline might write a few hundred a year.

### Where you set it

- **Python:** a new Policy page. Phases at the top, orders grouped by area, a mode menu and a short form for each order, and buttons to load or save a preset. A "Try it" button plays the next 6 or 12 months on a copy of your game and shows the result and the log without touching your game. That takes seconds in Python.
- **Wolfram:** the same as a panel view. "Try it" would be slow in the Cloud, so it comes later there, if at all.
- **Saves:** the policy is saved inside the player record, so it travels in the shared JSON save and works in either version. Presets are JSON files in the game's own policies folder, readable by both versions.

### Computer airlines on the same engine

Today's computer airlines become one preset, "Classic", run by the same engine. The first test of the engine is that Classic reproduces today's results to the cent in both versions. After that, better presets give you stronger and more varied rivals, and they give the learning agents a league of opponents to test against. Since build 47 (to-do 105) this is done: the computers play the Computer preset, whose orders reproduce their former code (ai.py) to the cent, and the Game Admin may change a computer's policy.

### Your Atlanta playbook as a policy

This is how your playbook would look on the Policy page:

```
Policy: Richard's ATL playbook                  Home: ATL

Phases
  1 Land grab       from 1 Jan 1946
  2 DC-4 build-up   from the day a DC-4 is affordable
                    above the floor
  3 Long haul       from the day the first gateway is usable

#   Order                                 Mode     Phases
C   Keep cash above $25,000 + 2 months    Act      all
    of ownership costs
1   Buy these first: NYC, DFW, LAX, SFO,  Act      1
    BOS (contested first; a full airport
    is skipped and you are told)
2   Gateways: GOH, PDL, HNL, AWK, GUM,    Act      1
    after list 1
3   Expand by range: 75-100% of longest   Act      all
    range, best profit first
4   Order DC-3s whenever cash allows      Act      1
5   Order DC-4s whenever cash allows      Act      2, 3
6   Route every idle aircraft (join a     Act      all
    full route, or open one); shapes:
    shuttle, chain up to 3 stops; DC-4
    legs 1,200 mi or more
7   Long-haul routes through gateways     Suggest  3
    (e.g. NYC-GOH-LON)
8   Space aircraft evenly on routes with  Act      all
    2 or more aircraft
9   Re-price monthly and when aircraft    Act      all
    join or leave
10  Move an aircraft only after 3 losing  Suggest  all
    months
11  Stop and ask me: a DC-4 is            Act      all
    affordable; a rival takes an airport
    on list 1 or 2; cash nears the
    floor; 1 January
```

### Where the rules bite in 1946-47

- **The monthly pick is the scarce thing, not the price.** You may buy one landing right a month. The wait before you can use it grows from 1 month (January to March 1946) to 12 months for anything bought from February 1947. Your five airports and five gateways use 10 of the 12 picks of 1946, and Guam bought in October 1946 is usable in June 1947. Prices hardly matter: NYC costs $20,000, LAX $6,257, BOS $4,083, SFO $2,971, DFW $1,281 and the island airports $500 to $550, against $100,000 for a DC-3.
- **SFO goes on day one.** In a test game both computer airlines bought SFO on 1 Jan 1946, and with two slots per airport it was full that evening. With the monthly draft, putting SFO first on your list ("contested first") gets it unless two airlines ahead of you in that month's order choose it too; if they do, the list goes on to its next airport and the game tells you. The policy also warns you when an airport on your list is about to fill.
- **Range decides when rights start paying.** From ATL a DC-3 (1,000 miles) reaches NYC (746), DFW (720) and BOS (936). LAX (1,932) and SFO (2,136) need a DC-4 (2,500), so those rights wait for your first DC-4.
- **Nothing flies in January 1946.** Rights bought that month are usable on 1 February, so the starting DC-3 waits. A DC-3 ordered on 1 January arrives on 1 April, a DC-4 on 1 July. DC-4 production is 10 per month for all airlines together.
- **The gateways need care.**
  - There is no "GOT" in the game data; the game has GOH (Nuuk). NYC-GOH is 1,852 miles and GOH-LON 2,017, so a DC-4 can fly NYC-GOH-LON. In a test, one DC-4 on NYC-GOH-LON-GOH earned about $57,000 per month.
  - NYC-PDL (2,563 miles) is beyond DC-4 range. BOS-PDL (2,393) works. Gander is not in the game yet; it is to be added with the DC-6 (to-do 16). Adak stays out: it only had local flights from Anchorage.
  - Tickets are sold for trips of at most 3 legs, so SFO-HNL-AWK-TYO (Wake to Tokyo is 1,993 miles) is the longest Pacific trip, and a trip from SFO through Guam would need a fourth leg. Pacific traffic is thin before the jets: in a test, four DC-4s on SFO-HNL lost money.
  - The computer airlines' estimate scores a gateway shuttle as a loss (NYC-GOH about -$57,000 per month for a DC-4), because a gateway earns from through passengers going further. Your gateway order has to come from you, or from the learning agents, not from that estimate.
- **Buying aircraft as fast as cash allows is right in today's game, with one danger.** Capital is cheap: there is no interest or tax, and an aircraft sells back for 96.7% of the new price in its first year, more with inflation. So buying fast pays until the 100-aircraft cap, which counts orders. Whether to start with DC-3s or DC-4s depends on the seat-sharing rule (see the test run below). The danger is the 1st of the month, when ownership costs are charged: an airline with cash below zero at the end of any day is bankrupt. The cash floor is there for that.
- **Hubs pay less under the current seat-sharing rule.** Routes that share an airport automatically sell connecting tickets, which cannot be refused before 1978 and take seats at pro-rated fares. In a test, a crude policy built around an NYC hub was worth about a fifth as much by 1949 as the same policy under the build 27 rule ($2.0M against $10.1M). Keep that in mind when choosing route shapes until the seat-sharing review.

### A test run of your playbook

To check that a real playbook fits this design, I wrote a rough prototype of the engine, about 400 lines of Python outside the game, and gave it your playbook as you wrote it: the cash floor, your five airports, the five gateways, expand by range, DC-3s until a DC-4 is affordable and DC-4s after that, a route for every idle aircraft, monthly re-pricing and a route review. It played build 28 with default settings against three computer airlines from 1 January 1946 to 1 January 1949, with three different random seeds. Each game took under 20 seconds.

**It won every game, by about two to one.** The table counts aircraft already ordered and paid for at their price. The game's own net worth leaves them out, which hid a quarter of your playbook's worth ($1.98M of $7.42M in the first game); by that measure it still won every game, with $5.45M to $5.50M against at most $3.64M.

| On 1 January 1949 | Seed 12345 | Seed 1 | Seed 2 |
| --- | --- | --- | --- |
| Your net worth, with orders | $7.42M | $7.47M | $7.48M |
| Best computer airline's | $3.85M | $3.82M | $3.89M |
| Your profit in 1948 | $3.99M | $4.04M | $4.04M |
| Best computer airline's | $1.96M | $2.00M | $1.98M |

Some lines from the first game's decision log. R1 is your airport list, F2 the DC-4 order, A1 the route order, R3 expand by range and V1 the route review; route R0001 is ATL-NYC.

```
01 Jan 1946  R1  bought NYC for $20,000 (next on list);
                 usable 1 Feb 1946
01 Jan 1946  F2  ordered DC-4 ($400,000); delivery about
                 Jul 1946
01 Feb 1946  R1  blocked: SFO is full (held by C1, C2) -
                 STOP: the list cannot be completed
01 Feb 1946  A1  DC-3 AC0001 at ATL -> shuttle ATL-NYC
                 (est. $23,956/month)
01 Sep 1946  R3  bought SAN for $646 (best in 1875-2500 mi
                 band, est. $103,172/month); usable 1 Apr
                 1947
01 Apr 1948  V1  AC0001 off route R0001: lost money 2
                 months running
02 Apr 1948  A1  DC-3 AC0001 at ATL -> shuttle ATL-NYC
                 (est. $28,550/month)
```

What the test taught:

- **"Until I can afford a DC-4" ended on day one.** You start with $500,000 and a DC-4 costs $400,000, so the playbook taken literally ordered a DC-4 on 1 January 1946 and never bought a DC-3. A second version spelled "afford" out: DC-3s until last month's profit would pay for a DC-4 within 4 months (October 1946 under today's rule, May 1946 under the build 27 rule), DC-4s after that. Under today's seat-sharing rule it finished behind in all three games, by about $0.7M on average. Under the build 27 rule it finished ahead in all three, by about $2.1M ($13.1M to $13.8M against $11.1M to $11.6M). So your DC-3 habit was right for the game you learned it in, and in this test build 28's rule turned it around. That is the kind of lesson Layer 3 is for, and a point for your seat-sharing review.
- **Your list met the computers on day one.** Two of the three computer airlines bought SFO on 1 January, long before your list reached it, and two bought BOS on 1 March. You got NYC, DFW and the last slot at LAX. A version that bought SFO first got it, but two computer airlines took LAX that same day. With three rivals and two slots an airport you will not get all five. As you suggested, a list now skips a full airport, tells you, and goes on to the next one; the prototype already did this, buying DFW on the day it found SFO full.
- **The gateways sat unused.** They took the monthly picks of April to August 1946, at $500 to $550 each, but no aircraft flew through them, because the route order judges routes with the computer airlines' estimate, which scores a gateway shuttle as a loss. In a version with a planned New York-Nuuk-London route, that route's one DC-4 earned $67,900 in December 1948, the second best of its 15 aircraft. A gateway order needs a route plan beside it.
- **Every aircraft flew from Atlanta.** New aircraft are delivered at the home base, and the route order chose the best route from where each one stood, so by 1949 its aircraft flew eight shuttles out of ATL, with load factors of 92 to 100%. That was simple and it worked; chains and hubs are the next shapes to test.
- **The estimate is too hopeful on busy routes.** It was close on some long routes few others fly: ATL-CCS was estimated at $65,400 per month and earned $67,300 in December 1948. It was far too high on busy ones: ATL-PHL promised $74,600 and earned $5,600, and ATL-YMQ promised $50,800 and lost $1,700. The DC-3 on ATL-NYC was twice taken off its route after two losing months and put straight back, because the estimate still promised $28,000 per month. The real engine needs an estimate corrected from results, and it must remember why it moved an aircraft.
- **Buying by range ran past its use.** From September 1946 "expand by range" bought one airport every month, 18 in all, but by early 1948 its best choices were worth little (ANC at $8,570 per month, PTY at $360), and only 6 of the 18 had a route by 1949. It needs a minimum value, and it should look at how many aircraft are on the way.

**What it means for the design.** The prototype supports the plan: a policy written as data played whole games, and the decision log made each problem above easy to find. It also shows where the work is: conditions such as "afford" must be defined in numbers and shown on the Policy page, lists need fallbacks, route choice needs a better estimate (What could go wrong, item 6), and scores must count orders already paid for. Three seeds of a rough prototype are a first look, not proof; the experiment bench in Layer 3 would run many more.

## Layer 2: autoplay and live status

### The clock runs by itself

- **Python:** a Run button with speeds of 1 day, 1 week or 1 month a second, or as fast as possible, and Pause (a button or the space bar). A background runner plays one day at a time and lets go of the game between days. So every page stays usable while the clock runs, and the status areas refresh about once a second without reloading the page, so a form you are filling in is not lost. The engine sets the top speed: about 45 game days a second with 40 aircraft in the game, about 6 with 100 aircraft and about 1 with 300.
- **Wolfram desktop:** the Run clock exists (a tick every half second, 1 to 30 days a tick). It gains "as fast as possible", a dashboard that redraws every few game days instead of every tick, and the new stops.
- **Wolfram Cloud:** it has no background clock, because scheduled tasks are not dependable there, and each action has a time limit. The Cloud gets a "Run to next stop" button that plays up to one game month per press, or until a stop, then redraws. Watching a long game unfold live is best done in Python or desktop Mathematica.

### The dashboard

A Watch page in Python and a Watch view in Wolfram, showing:

- **Graphs per airline,** month by month plus this month so far: net worth (counting aircraft on order and landing rights), cash, revenue and profit, fleet by type, load factor and airports held.
- **This month so far:** revenue, costs, profit, departures, load factor, and cash against your floor.
- **What your policy did:** the latest decisions with their "Why?" links, and anything waiting for your OK.
- **Rivals:** their fleets, routes and airports, and any airport on your lists that they took.
- **Alerts:** what stopped the clock, and why.

The monthly graphs can be drawn from records the game already keeps. Weekly points for cash and net worth need a small new recorder.

### Stops and interrupts

The clock stops between days, never in the middle of one. It stops for:

- today's stops: an aircraft stranded, a delivery with no route, cash below zero, a Debug failure;
- new built-in stops: your own bankruptcy (today it does not stop the clock), cash near the floor, and, if you want, anything waiting for your OK;
- your policy's "Stop and ask me" conditions;
- calendar stops: a date you pick, each 1 January, or each quarter.

One fix comes with it: today, taking your own aircraft off a route counts as "stranded" and stops the clock.

### Tweaking mid-run

Pause, change the policy or do anything by hand, then resume. Changes apply from the next day. Hand actions and policy actions mix freely. You can also mark an aircraft or a route "hands off", and the policy will leave it alone.

### Saving as it goes

Neither version saves on its own today. Autoplay saves every game month, keeping the last 12, and at every stop, in the game's own saves folder.

### What the engine needs for this

- Python's stop rules move from the web pages into the engine, where Wolfram already has them, with one "advance with stops" function that autoplay, experiments and tests all use.
- In Wolfram, the computer airlines buy landing rights only after 2.5 seconds of real time in each month. Under autoplay that delay is set to 0, so a run repeats exactly and matches Python, which already behaves as if it were 0.

## Layer 3: learning agents and lessons learned

### Two kinds of agent

- **A tuner,** in plain Python with no AI. It takes a policy, tries variations of its settings (thresholds, range bands, the order of a list, phase dates), keeps what wins and narrows in. It can run for hours without using any of your Claude allowance.
- **A coach,** a Claude session in this project. It reads the tuner's results and the decision logs, forms an idea ("the gateways pay only once two of them are usable"), designs a fair test, has the tuner run it, and writes up what it learned. It changes the shape of a policy, adding an order or moving a phase, which the tuner cannot do. When an idea needs an order the menu does not have, the coach tries it as a Python experiment first; only orders that prove their worth are added to the menu in both versions.

Both work on policies, not on single moves. An agent never plays day by day: it writes a policy and the game plays it. That keeps runs fast, keeps every result explainable, and means whatever an agent finds is something you can use in your own games.

### The experiment bench

A Python program with no screen that plays many games side by side, one per processor.

- **In:** one or more policies, the opponents, the starting point (a new game or a save), the seeds and the horizon.
- **Out:** one summary line per game, monthly figures per airline and the decision logs, saved in the game's own experiments folder.
- **Speed** on this project's cloud computer (4 processors): about 1,150 three-year games an hour with today's computer airlines, or about 100 six-year games. Games where every airline reaches the 100-aircraft cap are much slower: about 40 three-year or 11 six-year games an hour.
- The same bench runs on your PC.

### Fair comparisons

- **Paired runs.** Every candidate plays the same seeds against the same opponents from the same start. The game repeats exactly, so any difference comes from the policy.
- **Several seeds.** Results swing with the business cycle: across 9 seeds, one computer airline's net worth after 3 years ranged from $2.7M to $5.0M. Each comparison uses 5 to 10 seeds and reports the range as well as the average.
- **Several opponents:** Classic computers, copies of the candidate itself, and earlier champions. Beating today's computer airlines alone proves little.
- **Two horizons:** a 3-year screen (to 1 Jan 1949) for many candidates, then 6 years (to 1 Jan 1952) for the finalists.
- **One score:** net worth counting aircraft on order and landing rights at cost, taken on 1 January, with a bankrupt airline last. Today's net worth leaves orders and rights out, and the last month of a game is not recorded, so the bench fixes both for its scoring.
- **Ablations:** switch off one order at a time to measure what each part of a policy is worth. Applied to your playbook, this answers questions like "what are the gateways worth?" and "what do DC-3s first buy me?".

### The lessons document

The coach writes lessons into a Claude Doc, "AirlineSim: lessons learned". Each lesson has:

- the claim, in one sentence;
- the evidence: paired runs, numbers and a graph;
- the conditions: build number, rule settings (seat-sharing rule, tax, random passengers), opponents, seeds and horizon;
- how sure it is;
- whether it is airline sense or a quirk of the game's model;
- how to use it in your own play;
- the last build it was re-tested on.

When a new build changes the rules, the bench re-tests every lesson and marks the ones that no longer hold.

An early example from tonight's test runs (build 28, one airline alone on the route, April 1946):

> **Space aircraft evenly on long routes.** Six DC-4s on NYC-LAX earned $639,000 per month spaced and $306,000 bunched. Each day's travellers are shared by that day's departures, so aircraft that leave on the same days split the same passengers. *Sure:* high for this route; still to be checked with rivals present. *Airline sense or quirk:* mostly airline sense (frequency matters), made stronger by the game's daily demand. *Use:* tick "Space aircraft evenly" on long routes with several aircraft, once the spacing bug is fixed.

### Where the agents run

- **In this project,** on a schedule such as overnight. A routine starts a Claude session that unpacks the latest zip from the project folder, runs the bench, updates the lessons document and leaves a short morning summary here.
- **On your PC,** for the tuner and the bench, if you prefer.
- **Usage limits matter.** Tonight this session waited about 4 hours on your plan's usage limit. The tuner uses no Claude allowance at all; the coach only reads results and writes, so a night of experiments costs a modest amount of Claude time.

### Keeping the agents honest

- **They learn the model, not the world.** Tonight's probes found several quirks an optimizer would exploit (see the next section). The coach tags each lesson as airline sense or game quirk, and each quirk becomes a to-do item for you to fix or accept.
- **Same information as you.** Policies and agents use only what you can see in the game (reports, your own routes, and later the market study), not the model's exact demand figures. Otherwise their lessons will not carry over to your play.
- **Lessons expire.** The seat-sharing rule, tax, random passengers and the market study will each change what is true. Every lesson carries the build and rules it was found under and is re-tested.

## What could go wrong

Each item is a way the results could mislead you or the work could go off course, with the guard against it.

1. **Agents exploit quirks of the model.** Tonight's probes found several. Auctions skip both the rights delay and the one-a-month limit, so two cooperating airlines can pass slots between them. The Viscount (1950) costs about a quarter as much per seat as the DC-4, and its production of 4 per month can be cornered. Even spacing in build 28 grounds aircraft on short routes. A day's departures are matched to travellers by their order in the day, not by clock time. *Guard:* each lesson is tagged airline sense or game quirk; each quirk goes on your to-do list; in experiments each airline has its own controller.
2. **Lessons expire when the rules change.** The seat-sharing rule alone changed a hub policy's 3-year result about fivefold, and in the test run of your playbook it decided whether starting with DC-3s helped or hurt. Tax and ownership cost, random passengers and the market study will each move results again. *Guard:* every lesson is stamped with its build and rule settings and re-tested on each new build; the model changes you already plan come before the big agent runs (see the build plan).
3. **Weak opponents flatter a policy.** Today's computer airlines fly only shuttles and overestimate profits about 1.7 times. Two of them bought the same airport every month for over a year, and they go bankrupt on their own. *Guard:* a league of opponents that includes copies of the candidate and past champions, and better computer presets.
4. **A lucky seed.** One computer airline's 3-year net worth ranged from $2.7M to $5.0M across 9 seeds. *Guard:* 5 to 10 paired seeds per comparison, and the range reported with the average.
5. **Knowing more than you could.** The engine can tell a policy the exact demand for any city pair; you see far less. *Guard:* policies use only what a player can see (decision 5).
6. **Bad estimates make bad choices.** The computer airlines' profit estimate runs about 1.7 times high and cannot value gateways or connections. In the test run of your playbook it was close on some long routes few others fly and many times too high on busy ones: ATL-PHL promised $74,600 per month and earned $5,600. *Guard:* a better estimate that counts rivals and connections and is corrected from the game's own records; "Try it" previews; the agents judge by real outcomes, not estimates.
7. **Cash cliffs.** An airline with cash below zero at the end of any day is bankrupt, and ownership costs land on the 1st. A 75-aircraft computer airline worth $10M went bankrupt that way. *Guard:* a cash floor that counts the day's committed spending, a sell ladder, and a stop when cash nears the floor.
8. **The month-start race.** Computer airlines buy at the start of the 1st, each airport has two slots, and the first two buyers shut everyone else out. *Guard:* a monthly draft (your proposal, decision 6): a new random order of all airlines each month, in your games and in experiments alike, so no airline has a standing edge. It is in the game since build 29.
9. **Real-time timing in Wolfram.** Until build 29 the 2.5-second rule made Wolfram results depend on machine speed. Now the draft decides who buys first, and the 2.5 seconds only give you time to pick. *Guard:* the delay is 0 under autoplay and in experiments.
10. **Two versions, twice the work.** *Guard:* a small, data-driven policy engine; the bench and the agents in Python only; every phase ends with identical results in both versions.
11. **Wolfram speed.** The Wolfram version is roughly 20 to 50 times slower than Python, and the Cloud has no clock. *Guard:* watch long games in Python or desktop Mathematica; all experiments in Python.
12. **Slow games at the fleet cap.** A 6-year game with three airlines at 100 aircraft each took 19 minutes. *Guard:* screen with 3-year games; only finalists get 6 years.
13. **The game stops being yours.** If the computer does everything, the fun goes. *Guard:* Suggest mode, phases you set, stops that ask you, and lessons written for your own play rather than for an autopilot.

## Build plan

![Build plan: 8 phases, each ending with a gate](images/policy_build_plan.png)

*Build plan · 8 phases, each ending with a gate (also in the online version of this document, https://claude.ai/code/artifact/63ef272a-7748-4811-b25a-f1e95e521f51).*

Each phase is a batch you approve with "go", as now. Phases 1 to 5 change both versions and end with identical results in both; phases 6 and 7 are Python only. Phase 2 is the quickest relief from the tedious part, and phase 3 makes your whole playbook run.

The monthly draft for landing rights (decision 6) is a game rule rather than part of the policy engine. It shipped together with the spacing fix as build 29 (12 Oct). The test game's cash did not change, because that game has only two computer airlines. Rights lists like your airport example come with phase 3.

**Not on the plan:**

- **Agents that play move by move.** They would be slow, costly in Claude time and hard to learn from. Your earlier idea of an agent interface (request 10) stays a separate, later item, and it can reuse the policy engine and the bench.
- **A programming language for policies in both versions.** Menu orders are enough. A new kind of order is added to both versions only after the coach has shown, in a Python experiment, that it pays.
- **Experiments in Wolfram.** Python is roughly 20 to 50 times faster, and both versions give the same results.
- **A server for several people playing live at once.**

## Phase 3 plan: building routes and moving aircraft

Added 20 Oct 2026 from Richard's questions while testing build 38. It covers to-do items 49 (multi-stop routes and reconsidering them), 70 (Rebalance) and 71 (repositioning flights), which share one search. Richard gave the go on 20 Oct; it shipped in build 39 (see Progress).

**What is measured.** Every choice is judged by the Route outlook's own projection (`pricing.project_route` for an existing route, `pricing.project_new_route` for a new pair), which the policy has used since build 37. With the fleet capped at 100 aircraft (`MaxFleetSize`), the measure that matters late in the game is profit added per aircraft. That measure favours multi-stop routes, because one aircraft then serves several city pairs.

**Not a traveling salesman search.** That problem looks for one tour through every city, and its effort explodes as cities are added. The policy builds many short routes of two to five stops instead, and keeps the search small:

- **Few candidates.** A route uses only airports where the airline holds usable rights; every leg must be within the aircraft's range, and the route may be at most 1.5 times the direct distance between its ends (`MaxCircuity`). Through tickets cover at most `MaxLegs` (4) legs.
- **Greedy building.** Start from a strong pair of ends (for example New York-Los Angeles) and insert, one at a time, the stop that adds the most projected profit, until no stop adds anything. This is the same one-at-a-time method the Route outlook's *Best share* uses to hand out aircraft.
- **Small monthly improvements (49b).** On the 1st, try one change per route: add a stop, drop a stop, or swap one. Keep it only when it beats the route as it is by a margin, and only after a minimum stay, so routes do not flip back and forth. Route changes use the build 28 rules (full refunds for bumped passengers).
- **A time budget.** The search stops after a fixed amount of work per airline per month and keeps the best it found: very good rather than provably best, as real airline planners work. The time will be measured on a late-game save before the code is written, so the cost is known before Richard agrees to it.

**Rebalance (70).** On the 1st, an aircraft on a route that has more than its *Best share* (yellow, ▲) or more than *Most aircraft still in profit* (red, ✖) moves to the route the outlook says it does better on, when the gain beats a margin and the aircraft has stayed a minimum time. Today the policy only places idle aircraft and never moves one that is already on a route.

**Repositioning flights (71).** An aircraft that is idle, stranded, rebalanced or assigned by hand to a route it cannot reach gets there in as many legs as it needs, through airports where the airline holds usable rights, each leg within range. Example: a DC-3 (1,000 miles) from Miami to Los Angeles flies Miami-Charleston 485, Charleston-Dallas 979, Dallas-Denver 662 and Denver-Los Angeles 830 miles. The legs carry fare-paying passengers for trips that end at or before the airport where the aircraft joins its new route, so nobody is bumped; the chain is judged by fares minus costs and the days lost on the way. Richard's 10 Oct rule (no new tickets once reassigned) stays for an aircraft flying on along its old route. The computers use the same flights, so their results change a little, which Richard accepted.

**Running the route search in parallel (Richard's question, 20 Oct).** Measured on Richard's save of 1 Apr 1949 (Player 1: 55 aircraft, 42 routes; Computer 1: 76 aircraft, 48 routes): an ordinary day takes 0.11 s on average and the 1st of the month 0.5 s, of which 0.23 s is the monthly fare optimization; so *Next month* is about 3.8 s of game engine time, nine tenths of it the 30 ordinary days. Python runs one thread of game code at a time, so parallel work needs separate processes, each with its own copy of the game.

- **The route explorer suits a separate process.** It only reads the game and proposes routes. On the 1st it gets a copy of the game as it stands (a few megabytes), searches while the month is played, and hands its proposals back on a fixed later day (for example the 15th), when the policy acts on them. If it has not finished by then, the game waits for it. Because the copy and the hand-over day are fixed, the same choices still give the same results, which the tests and the guides rely on. With the explorer working in the background, its time budget can be much larger than what the 1st alone could afford.
- **The daily engine gains little today.** A day's work is sharing each city pair's travellers among that day's flights; the pairs could be split among processes, but sending the day's state back and forth would cost about as much as the 0.11 s it saves. Faster code for the busiest steps (sharing travellers, the fare optimizer) is the better first step for the daily pause, and is worth measuring again on the save with 100 aircraft.

**Known bug to fix first (38.7; fixed in build 39).** Assign route by hand loses its empty flight when the aircraft must first fly on along its old route to reach the flight's start: the second order replaces the first, the aircraft stops, and the policy puts it back on its old route.

## Decisions for you

**Two things from tonight come before any of this:**

- **A bug in build 28's even spacing, fixed in build 29.** With "Space aircraft evenly" ticked on a short route, where an aircraft leaves the same airport several times per day, the other aircraft stopped flying after the first day (three DC-3s on NYC-PIT: two never flew again). Build 29, sent on 12 Oct, fixes it: the aircraft of a spaced route now move through each day together, in time order.
- **Your standing seat-sharing review.** New evidence for it: under the current rule, a crude policy built around an NYC hub was worth about a fifth by 1949 of what the same policy earned under the build 27 rule. Your ATL playbook was worth about half as much again under the build 27 rule ($11.1M to $11.6M against $7.4M to $7.5M, orders counted), and the rule decided whether starting with DC-3s helped or hurt (see the test run in Layer 1).

**Questions.** Answer with numbers, for example "1.1, 2.1, 3.1". My recommendation is marked.

1. **What a policy is**
   1. Standing orders picked from a menu (recommended: it matches how you describe your play, and it runs the same in both versions)
   2. Goals the game plans toward
   3. Small programs you or Claude write
2. **Which versions**
   1. Policies and autoplay in both versions; experiments in Python only (recommended: games with policies keep moving between versions)
   2. Python first, Wolfram later
   3. Python only
3. **First thing to build**
   1. Routes for new and idle aircraft, with the decision log (recommended: it removes the tedious part soonest)
   2. The full set of orders in one go
   3. Autoplay first
4. **Computer airlines**
   1. Move them onto the policy engine, keeping today's behaviour as the "Classic" preset (recommended)
   2. Leave them as they are
5. **What policies and agents may know**
   1. Only what you can see in the game, plus the market study once it exists (recommended: lessons carry over to your play)
   2. The model's exact demand figures
6. **Who buys landing rights first on the 1st (decided; in the game since build 29)**
   1. Decided by you on 12 Oct: a monthly draft. Each month the game draws a new random order of all airlines, and they buy in that order, each taking the first free airport on its list. The draw uses the game's own seeded random numbers, so both versions agree and a replayed game repeats.
   2. Not chosen: a fixed rotation (too predictable)
   3. Not chosen: today's rule, where whoever queues before the day runs buys first
7. **Planned model changes and the agents**
   1. Tax and ownership cost, and the market study, before the experiment bench; random passengers after it (recommended: lessons last longer)
   2. Agents first, model changes later, with lessons re-tested
   3. All model changes first
8. **Where the agents run**
   1. Here in the project, overnight, with a morning summary (recommended)
   2. On your PC
   3. Both
9. **Quirks the agents find**
   1. Report each as a to-do item and flag the lessons that depend on it until you decide (recommended)
   2. Let the agents use them and just label the lessons

**Richard's answers (16 Oct 2026, 04:05Z).** Building starts with build 35: phases 1 and 2, in Python only.

- **1. What a policy is: 1.1, standing orders from a menu.** A policy can also be saved, created, edited and entered as a plain text document.
- **2. Versions: Python only.** Mathematica was dropped on 12 Oct and will be ported later.
- **3. First thing to build: 3.1,** routes for new and idle aircraft, with the decision log.
- **4. Computer airlines: 4.1,** onto the policy engine, with today's behaviour as the Classic preset. Classic may evolve; it is not frozen.
- **5. What policies and agents may know: 5.1.** Players, and agents playing as players, see only what is in the game, plus the market study once it exists. A separate Game Admin role (in the game since build 34) sees everything for every airline. Lessons learned go there, and a human player is alerted to new lessons and told where to find them.
- **Where things run:** everything that can should run on Richard's own PC as well as in the Claude project. The game is standard-library Python, and the bench and tuner will be too.
- Questions 7 to 9 are still open; they matter from phase 6.

## Progress

**Build 35 (16 Oct 2026): phases 1 and 2, Python only.**

- Groundwork: the decision log (saved with the game, Why? links from game messages), dry-run checks before an order acts, a tally of cash already committed today, net worth counting orders and landing rights (and the game's last month recorded), and the clock's stops moved into the engine (new stops: your policy proposes something, your own bankruptcy; taking your own aircraft off a route no longer counts as stranded).
- Three orders with Off, Suggest and Act: Route every idle aircraft (with an empty ferry flight to a better pair elsewhere), Re-price when aircraft join or leave a route, Space aircraft evenly. A Policy page with the orders, a Waiting for you list (OK, Dismiss), presets (Off, Classic, Ask me first, Autopilot, plus your own as text files in the game's policies folder), the policy as editable text, and the decision log.
- Computer airlines play the Classic preset. Their purchases are judged on pairs anywhere they can reach from the home base with one empty flight, with up to 1 + half the fleet on order. Classic does not reproduce build 34 to the cent, since you asked for it to evolve; the tests' baselines were moved.
- Not yet: phases, the cash floor and the other orders (phase 3), autoplay (phase 4), the Game Admin's lessons (phase 7), and "hands off" marks on single aircraft or routes.

**Build 39 (20 Oct 2026): phase 3, Python only.**

- Landing rights at the airline's turn in the monthly draft: Buy these first (entries in order, ((A, B)) buys all, Alert stops the clock and asks, AskWhenDone), Gateways (chains in order from a month, full airports passed over), Expand by range. Named groups of airports, nestable, in the text and on the Policy page; mistakes in lists, groups and rules refuse the policy.
- Cash floor guarding every policy purchase; Order aircraft as rules, one a line, each with its own mode (type or best by profit added per dollar, role, days, count, cash conditions, MaxOnOrder, FleetShare, MinProfit; aircraft on order placed first); Replace with a newer type (payback test, the new aircraft takes the old one's route and the old one is sold).
- The route search of the phase 3 plan above: repositioning flights of any number of legs that sell tickets (71), lines of up to 5 stops flown out and back with an express option (49, 50), Rebalance on the 1st (70), Improve routes on the 1st (49b), and the 38.7 fix. The days a repositioning flight takes count against the route it reaches.
- On Richard's 1 June 1954 save (two airlines of 100 aircraft) the Autopilot preset takes about 3.7 seconds on the 1st of a month; other days are about as fast as before.
- Presets: Ask me first adds Rebalance and lines; Autopilot adds Expand by range, Cash floor, Order aircraft (best, on the 1st), Rebalance and Improve routes. Classic, the computers' preset, is unchanged, but its idle-aircraft routing now uses repositioning flights, so the tests' baselines moved.
- Open question for Richard: at the 100-aircraft limit (orders count) Replace orders nothing; should a replacement order be allowed to go over the limit until the old aircraft is sold (a trade-in)? Richard: yes (20 Oct); done in build 40.
- Not yet: connecting passengers in the policy's estimates (to-do 55c), the auction, sale and phases orders, autoplay (phase 4), the Game Admin's lessons (phase 7), and "hands off" marks on single aircraft or routes.

**Build 40 (20 Oct 2026): policy fixes, Python only.**

- Replace: the setting is now MaxAircraftReplacedPerMonth (the old name MaxPerMonth is still read); a route is judged with all its aircraft; each replacement order is tagged with the aircraft it replaces, and on delivery the new aircraft goes to the route that aircraft flies by then; a replacement may take the fleet over its limit until the old aircraft is sold (Richard's yes).
- Buy these first remembers each entry by its words, so editing the list does not make done entries buy again.
- Improve routes no longer counts a route's own aircraft as rivals, and does not change a route back to a shape it had in the last 12 months (in build 39 routes could flip between two shapes).
- Order aircraft logs once a month when MaxOnOrder or FleetShare stops a rule.
- The new Walkthrough 3 of the guide, *AirlineSim: your first years with policies* (FIRST\_YEARS\_GUIDE), plays 1946-1949 with these orders; in that test the policy airline finished third of four, with 84 DC-3s at the fleet limit, which suggests the per-dollar choice of type and the profit projections on busy routes are the next things to improve.

**Build 41 (20 Oct 2026): fleet mix and if blocks (to-do 72), Python only.**

- Richard asked (20 Oct) to keep regional feeder lines that connect with long-haul routes, rather than trading every aircraft up for the most dollars, and to set the fleet's mix himself, changing it over time by conditions. So the game builds in no such choice; the player states it.
- If blocks in the policy text: if \<condition> then / else if \<condition> then / else / end if, nested as deep as you like. Conditions test profit\_12\_months, profit\_last\_month, cash, net\_worth, fleet\_size, fleet\_with\_orders, short\_haul\_share, long\_haul\_share, year and date, with and, or, not and parentheses. The branch that holds is chosen once a day, kept with the game, and logged when it changes. A line without a mode now acts.
- Each aircraft type has a role, short or long haul, in data/aircraft.json. Fleet mix sets the shares (orders counted); every Order aircraft rule buys only the role furthest below its share, and nothing is sold to reach it. The statements do\_not\_buy\_short\_haul and do\_not\_buy\_long\_haul stop a role. When the fleet limit leaves no room to reach the shares, the game asks once; the answer is the setting over\_share, keep or sell\_down (one for one by trade-in, the weakest by the last three months' profit first, never the last aircraft on a route, at most max\_sold\_per\_month a month).
- Replace: same\_role (newer type of the same role only) and alternate (short-haul and long-haul replacements in turn when both pay); it follows Fleet mix.
- Open, long-term (to-do 73): objectives per player (for example passenger-miles in a region) and one for the whole game (long-distance passenger-miles, or the fewest travellers turned away), to search for the best structure of a world airline network.
- Test game, 1946-1949, four airlines, Richard's if policy with the Autopilot orders (Order aircraft best, two a day on the 1st and 15th; Replace with alternate on): the else branch held until 1 August 1946, when four DC-3s already made profit\_12\_months pass $600,000. From then on only long-haul aircraft could be ordered until they made half the fleet, and a DC-4 costs four DC-3s, so with the cash floor at two months of costs the fleet stayed at 4 to 7 aircraft until mid-1947. By 1 January 1950 the fleet was exactly 25 short haul and 25 long haul (orders counted), net worth $28.0M, fourth of four (the computers $36.7M to $51.8M). Replace changed DC-4s for DC-6s only; no DC-3 was traded for a long-haul type, because that would have put long haul above its share. A higher threshold, or a condition on fleet\_size, would let the short-haul network grow before the switch.

**Build 42 (20 Oct 2026): Buy mix and count=all, Python only.**

- Richard's idea (20 Oct 22:29Z): split the purchases, not the fleet, so short-haul buying goes on after the switch. Built as a counted split rather than a random draw (same proportions, no unlucky runs, the game replays the same): each purchase goes to the role furthest behind its share of the purchases since the split took effect; 50/50 alternates, starting with the role the fleet has fewer of. When the role due cannot be afforded the other is bought and the turn is owed (Richard: "affordability is a short-term problem"). The first test game showed why the owed turn must be owed only once: with the fallback every time, each $100,000 DC-3 spent the money a DC-4 needed, and by mid-1948 the airline had bought 32 short-haul aircraft and no long-haul one. Now an owed role that still cannot be afforded makes the policy save for it.
- Order aircraft count=all: as many aircraft as the cash above the floor allows in one day.
- Test games, 1946-1949, four airlines, Richard's if policy with the Autopilot orders, net worth on 1 January 1950 (build 41's Fleet mix 50/50 run: $28.0M, fourth): Buy mix 60/40 with count=2, $24.9M; with count=all, $25.1M (both fourth). The split was not the brake: the default cash floor, $25,000 plus two months of operating costs, reached $9.0M by the end of 1949 and kept most of the cash idle. With CashFloor months=0.5: Buy mix 60/40 with count=all, $69.1M, first of four (the computers $30.0M to $47.2M, fleet at the 100 limit); Fleet mix 50/50 with count=2, $51.5M, first by a hair over $51.2M.

**Build 43 (24 Oct 2026): fixes from Richard's Walkthrough 3 testing, Python only.**

- Alert asks once (78.2): a plain Alert, or AlertOnce, stops the clock only the first time its entry is stuck, so the policy goes on without editing; the entry's Alert comes back only when its own words change. AlertAlways is the old behaviour.
- No silent months (86): *AskWhenDone* also asks when every entry left is stuck on full airports, and the clock stops once when no landing-rights order finds an airport at the draft turn (again only after the airline's airports have changed).
- Questions are as visible as proposals (81): a red banner with a ⚠ mark under the top bar until the clock moves on, and a red status line.
- Order aircraft looks ahead (80): landing rights already bought count if they are usable by the new aircraft's delivery, and idle aircraft are counted where they would fly. (Richard chose not to count airports the lists have yet to buy.)
- Policy at start (79): the Players table gives each airline the preset a new game starts with, which the auto-runs of phase 6 will need.
- The default cash floor is half a month of operating costs (was 2 months).
- Noted for phase 4 (to-dos 82 and 85): the autoplay dashboard shows and answers every question and proposal itself (not only on the Policy page), and has a live map of the routes with their aircraft counts. Reports to come (83, 84): the routes the policy considered, and *Try a route* with the best fleet for a route the player types. *Both shipped: 84 in build 54, 83 in build 56 (Reports, Routes considered, with Try a route moved there).*

**Build 44 (24 Oct 2026): from Richard's play of build 43, Python only.**

- Buy also (94): any number of *BuyAlso* lines, each its own list with the Buy these first entry rules and its own progress, added during a game without changing what already works. The draft order, as Richard set it: first Buy these first, second Gateways, third Buy also (in the order written; a later list buys only when the earlier ones buy nothing), fourth Expand by range. Still one airport per month in all.
- Airport names (91): a list, group or chain may name an airport by code, full name or either part of a two-part name (Azores is Ponta Delgada, PDL); an unknown name is refused with "did you mean ...?"; the Policy page shows each list as the game reads it.
- The range warning promised in this design (90) is built: on saving, each listed airport that nothing held or listed before it is within the longest range on sale or announced is named, with an airport that would link it. It never stops a purchase.
- Pasting from a PDF (89): a wrapped line is joined to the line above, and the message names the orders a new text turned off (an order left out is off).
- Errors (88) are a red box with ✖ that beeps once; questions stay silent for now (later perhaps one short beep for a question and two longer ones for an error).
- The Policy page (92, 93): *Find an airport* inserts a code or name at the cursor, and typed text not yet used survives leaving the page.

**Build 45 (25 Oct 2026): from Richard's play of build 44, Python only.**

- A repeated order line (95) is commented out and the text sent back, with the line named, for the player to pick which one to keep.
- The policy boxes (96, 97) show line numbers and grow to fit every line; a refusal selects the line it names and the red box has a *Show line N* link. In-page jumps stop below the top bar.
- *OrderAircraft type=biggest_profit* (98) orders the type that adds the most profit per month, whatever its price; the cash floor alone limits spending, and the rule waits for cash rather than buying a cheaper type. *min_profit=any* (100) orders aircraft even when no route shows a profit, to buy ahead of demand; RouteIdle keeps min_profit=0, because an idle aircraft costs less than one flying nearly empty.
- Replace (99) may replace several aircraft on a route in one month. *RightSize* (on by default) gives a route moving to a bigger type only as many as carry today's passengers and sells the surplus old aircraft once the new ones arrive. *CloseRoutes* (off by default) closes, at the fleet limit, the route that earns least per aircraft (counting the connecting revenue it feeds), keeping at least *min_short_routes=N1* and *min_long_routes=N2* routes (a route's kind is the role of its aircraft); routes under 4 months old, and routes flown by the newest type, are spared (the test game moved DC-6s from route to route every month otherwise). Its aircraft are traded in for the best newer type, or unassigned for RouteIdle when no newer type is better by then; no order sends aircraft to a route being closed.

**Build 46 (26 Oct 2026): cleaner buying orders (to-dos 107 and 106), Python only.**

- Each decision about buying aircraft is made by one order and one setting (design: design/2026-10-26_todo107_clean_fleet_orders.pdf). *Reserve* replaces Cash floor and guards only aircraft purchases and refits; landing rights are bought whenever cash covers their price (Richard: "do NOT delay landing rights purchases"). *Spend* (share, days, max_on_order, per_aircraft) replaces the rules' count, days, cash conditions and MaxOnOrder. *Mix* (short, long, wait, max_traded_per_month) replaces Fleet mix and Buy mix: purchases are split by kind, wait=on saves up for the kind due, and at the fleet limit the weakest aircraft of the other kind (3 months' profit with the connecting passengers it feeds; never the last aircraft on a route) is traded in, with no question. *Choose* (payback_months, types, min_profit) replaces type=best, biggest_profit and named types: score = profit per month − price ÷ payback_months (999 is the old biggest_profit). *Trim losers* (settle_months, move_after, sell_after, sell_when_short) is new.
- Replace: alternate is gone (Mix decides the kind) and max_aircraft_replaced_per_month defaults to 0, no limit (Richard: "trade up as fast as possible").
- A policy must account for every order (Richard: "I want everything to be well-defined at all times"): each order is listed once, outside the if blocks or in every branch of one block, every block has an else, and the saved text writes every setting out. When something is missing, the game puts the missing lines in, marked `# added:`, for the player to check and accept with OK, or Discard to keep the old policy ("This would help train the user"). Old policies are converted once on loading, and the status line says what each old line became.
- To-do 106: Choose and Expand by range's aircraft estimates use only routes a new aircraft can reach from the home base, by legs within its range through the airline's airports, so a DC-3 is no longer bought for London-Paris from Atlanta.
- The computers still play Classic, which has no buying orders, so the cash baselines are unchanged.
- Spend's max_on_order counts only the aircraft that will grow the fleet; trade-ins by Replace and Mix have their own limits. In the first replay of Walkthrough 3 a factory queue of DC-6 replacements filled the cap and Spend bought nothing for most of 1948 and 1949, leaving $35 million unspent at the end.
- Test games, 1946-1949, four airlines, seed 12345, net worth on 1 January 1950: BuyEverything4 (the design's rewrite) $52.0M, third of four (the computers $69.4M, $60.1M and $40.8M); BuyEverything3 converted on loading $51.1M, also third. Variants of BuyEverything4 (payback 60, Mix 10/90, reserve $100,000) ended within $2M of it, inside the seed noise of about $3.6M. Walkthrough 3 in the new orders: $60.7M, second of four (build 43: $43.4M, third), with 32 DC-3s, 36 DC-4s and 18 DC-6s and 29 on order.
- Noticed, not changed: Choose judges a type by what it earns where it would fly, not by when it arrives, and late in 1949 a DC-6 takes 12 to 18 months to come from the factory queue; Expand by range's estimate can name an aircraft that cannot reach the pair from the home base (BER-LON "with a DC-3").

**Build 47 (27 Oct 2026): the computers' rules as orders, and the analysis record (to-dos 105, 109 to 113), Python only.**

- To-do 105: the computers play the Computer preset; ai.py keeps only the landing-rights draft and the quick estimate. New settings carry what the code did: Expand by range estimate=quick, reach=affordable, from_home, within_reserve, max_airports, per_aircraft; Reserve cash_share, largest, price_level; Spend every, per_day, skip_after_loss; Choose estimate=quick, count_wait, affordable_only, must_pay_back, heed_warning; Trim losers every, judge=aircraft, connecting, delete_empty_routes; and a new Auctions order (in_reach, out_of_reach, every). Orders with every above 0 act at the airline's turn after every airline's daily orders, where the computers decided before, so their queued actions come in the same order. Proof: the three-year game ends at [500000, 1622592, 1493133] and the shared save at [500000, 123940, 359041], as in build 46, and a game saved by build 46 at 1 July 1947 plays on to the same cash. A saved game's computers move from Classic to Computer on loading. The Game Admin may change a computer's policy.
- To-do 111: Choose's score is (profit per month × (payback_months − months until delivery) − price) ÷ payback_months; count_wait=off gives the old score.
- To-do 109: Expand by range values a pair only with a type that can get there from the home base (from_home=on); an airport in range of one held but out of reach is passed over and named in the decision log.
- To-do 112: the feeder credit counts each connecting fare's onward share only in the proportion 1 − min(F, T) ÷ F (F connecting passengers on the onward pair from all feeders, T local passengers turned away on it).
- To-do 110: the analysis record (each month: money, fleet, buying, types, routes with their feeder credit, and the policy when it changes; on/off switch on the Game page, about 4 to 18 KB a month and 0.002 s a month in the test games) and the Compare page (any airlines of this game and of another saved game, by money, buying, types, routes or policies).
- To-do 113: a Go to box on every long table (a row number, or words such as R12 or an airport), and the page keys B and N act on the table in view, with their hint beside its buttons. Route names show on a zoomed map, and the filter of the routes table under the map also filters the routes drawn on it (Richard, 27 Oct).
- Test game: BuyEverything4, 1946-1949, seed 12345: $52.2M on 1 January 1950, third of four (build 46: $52.0M), with 27 DC-3s, 61 DC-4s and 14 DC-6s.

**Build 48 (28 Oct 2026): a new game's seed, keys, fix hints, a shuffled world and Expand by range's ranking (to-dos 101 to 104, 114 to 117), Python only.**

- Seed (101): a new game takes a specified seed (12345 unless changed) or one from the clock, saved with the game. Shuffled world (115): the airports' population and income series dealt at random within regions or worldwide, from a world seed of their own, fuel stops fixed, so a policy must find the best airports instead of knowing them; the Map page's *show size* circles show where the big markets went.
- Expand by range for such worlds (116): *rank* = profit (default), population or market (population × income per head); *regions* = any (default), home or a list of regions. Usable first (114): with *prefer\_usable* on (default) candidates near an airport whose rights are usable now come before those near only rights not yet usable. The Computer preset keeps prefer\_usable=off, so the computers' cash is unchanged. Test game BuyEverything4, 1946-1949, seed 12345: $52.2M on 1 January 1950, third of four, the same to the dollar as in build 47, so putting usable airports first changed none of its purchases.
- The stop when nothing can be bought (117, Richard 28 Oct, playing 366 days at a time): the clock stops only the first time in a game that no landing-rights order finds an airport, then a message each month leaves the clock running; Expand by range's *ask\_when\_none=never* never stops for it.
- Fix hints (103): a refusal says how to fix the mistake where the game can tell (a comma between settings, *:* for *=*, a near order or setting name, a percentage for a share). Keys (102) for every page and the main buttons, *?* lists them. The Preset list remembers the last preset (104).
- Next (Richard, 28 Oct): the architecture documents (to-do 57), then the multi-process market (108), starting with a clock that runs in the background so every page can be read while a long run plays.

**Build 49 (28 Oct 2026): the clock in the background (to-do 108, first part), and the architecture documents (to-do 57), Python only.**

- A run plays in the background. Every page can be read while it runs and shows the last finished day, with its date, in a ▶ bar that also says where the clock has got to. *Stop* (key Q) ends the run at the end of the day. Buttons that would change the game are held until the run ends and then done in order; since build 53 (to-do 127) changes to the policy are done at once, between two days. This is the base autoplay (phase 4) needs: a live view while the game plays itself.
- Reading pages mid-run changes nothing: the test draws every page every tenth day and gets the same cash to the cent.
- Next: the airlines in processes of their own (108, second part; build 50).

**Build 50 (28 Oct 2026): the weekly split by airline (to-do 108, second part), Python only.**

- Richard's scheme of 26 Oct: the airlines publish their statistics once a week and work independently in between. At the start of each week (days 1-7, 8-14, 15-21, 22-28, the 29th to the end of the month) the game shares each city pair's travellers among the airlines; then each airline plays the week in a process of its own, its policy included, and the results are merged. On by default (*Weekly split*, Game page); off plays day by day exactly as build 49.
- For the policy: each airline's orders see the other airlines as they were at the start of the week. Proposals, questions and the clock's stops come at the end of the week. A Spend order and a rival's order in the same week that pass a type's monthly production: the later moves to the next month with room. Rights two airlines buy in the same week beyond an airport's slots: the later is refunded.
- Speed: 2.1 times faster on four cores on the 1950 and 1952 test games (91 days); totals within 0.3% of day by day. This is what the batch runs and autoplay (phase 4) need. The 3-year test game has a new baseline, [500000, 2454545, 1510035]; with the switch off it still ends at [500000, 1622592, 1493133].

**Builds 51 to 54 (28 to 31 Oct 2026), Python only.** Build 51 guards the weekly split (a stuck airline process is ended and its week played again); 52 adds trade-in orders at the fleet limit, retiring at 29 and Expand by range reach=any; 53 adds depreciation and income tax. For the policy, build 54 brings:

- The player's text is kept as written (to-do 136): comments, commented-out orders and blank lines stay, and a change made with the boxes rewrites only that order's line. Comments carry intention, so the text, not the parsed orders, is the policy's record.
- Expand by range far=n and bridge=on (to-do 135), so reach=any can grab a rich far airport without filling the list with airports no aircraft can fly to.
- Replace max_age=life (to-do 130): replacement one year before the type's useful life ends; since build 54a (to-do 140) each type's own life whether taxes are on or off.
- Spacing acts in the Classic and Computer presets (to-do 133); no clock stop for an aircraft with nowhere to fly at a game's start (to-do 134).
- The Regional game type (to-do 128): territories, shared ports, interline tickets and a service score beside profit, a first step towards Richard's per-player and game-wide objectives (to-do 73).

**Build 55 (3 Nov 2026), Python only.** For the policy:

- Spending keeps back the tax building up during the current month as well as the tax owed for finished months (to-do 143), so a policy that spends freely cannot take cash below zero on a quarter's payment day; a payment that bounces costs 2% (to-do 144).
- *Acting as* lists the computer airlines (to-do 152). A player can change a computer's policy or step in by hand while it keeps playing by its policy; each hand action is an intervention in its messages, decision log (order *Intervention*) and the Export to Claude, so an experiment on a computer's policy stays on the record. This is the bench for trying computer policies before batch runs and learning agents (Layer 3).
- A game offers a chosen set of aircraft types from a catalogue of 28 (to-do 56; the DC-9-10 since build 58a). Choose, Mix, Replace, Expand by range and the computers see only the types offered; the classic twelve keep every baseline.

**Build 56 (4 Nov 2026), Python only.** For the policy:

- Route estimates count connecting passengers (to-do 55c), so a feeder route that loses money alone but brings travellers to a long-haul route is valued for them, in Expand by range, Choose, Routes for idle aircraft, Rebalance, Improve routes and Trim losers (Richard, 20 Oct: keep the feeders; the goal is service, not only dollars).
- Conditions regional and territory (to-do 153): one policy text can play a Classic and a Regional game, or each territory its own way.
- The tax hold-back is the Reserve's setting HoldTax, on by default; turning it off asks for confirmation (to-do 157). Expand by range says when within_reserve leaves no airport (to-do 156). Both come from the seed test of 3 Nov: without the hold-back the computers bought no landing rights for 18 months.
- *Routes considered* on the Reports page (to-do 83) shows what the policy weighed this month with its runners-up, and the best new routes between the airline's airports.
- tools/sensitivity.py (to-do 154) is the experiment bench of Layer 3 in a first form: the same game over many seeds, two variants side by side, a verdict (real, maybe, noise) and health counts. Every hand action on any airline is in the decision log (to-do 159), so an experiment stays on the record.

**Builds 57 to 59 (4 to 6 Nov 2026), Python only.** For the policy:

- Build 57: starting positions (to-do 162), so a policy can be judged from a later year; build 58: the Serve order (to-do 174) keeps an aircraft on a route to each city named, and the stranded alert (171) says when an airline can do nothing useful; build 58a: Serve's money guard (max_loss, stop_below_reserve).
- Build 59, from the goal tests of 5 and 6 Nov 2026: travellers on a day with no flight wait for the next one, up to about a week, and every estimate counts only the travellers a route's timetable catches, so a route flown seven times per month is no longer valued as if it flew daily. A route's *Departures per week* (all, a number, or auto: the number with the best estimate, checked each month) caps its timetable.
- The computers start on Autopilot, the same policy as a new human airline (Richard's answer E (a)): over six years Autopilot did better than the Computer preset in a Classic game (+$28.0M and +$6.2M by 1952 on two seeds), so the computers now play the stronger policy and everyone starts the same. The Computer preset is still a preset. Autopilot's Expand by range uses reach=affordable, so an airline whose own type pays nowhere looks at the types it could buy.
- Serve pauses a city (no longer "gives up") after a settling period, and types= limits the types it may use or buy. Gateways chains are written with double parentheses, and spaces around = no longer matter in any setting.
- Lesson of the goal tests: judge a policy over six years or more. Three-year tests favoured fast, cheap buying that later fills the fleet limit with weaker types.

