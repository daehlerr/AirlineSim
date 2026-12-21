# AirlineSim business rules

_Version of 27 Nov 2026, build 89. The same text is in docs/BUSINESS_RULES.pdf._

This document gives the economic rules of the game's world: how many people want to fly, how they choose an airline, which tickets are sold, how seats are shared, how prices are set, what flying costs, and how cash, orders and bankruptcy work. The pages, the policy orders, the ways to play and the game's settings screens are explained in *How the game works* (HOW_IT_WORKS); this document points to its sections where they say more.

## Overview

Every city pair has a monthly demand curve. Travellers choose among the airlines by price, by how often each one flies, and by a penalty for slow trips. Each airline's optimizer sets its prices to earn the most given everyone else's current prices. Nothing in the game singles out "leftover seats" and discounts them: a slow trip is cheap only because travellers value it less, as described under *How passengers choose* and *How the optimizer sets prices*.

Each simulated day runs in this order (airlinesim/simulation.py):

1. On the 1st of the month, before anything flies, the landing-rights draft (see *Landing rights* below).
2. Aircraft fly the next legs of their routes. Each departure records which tickets it can sell at its origin.
3. That day's demand for every city pair is one day's share of the monthly demand (the monthly figure divided by the days in the month), plus the travellers of earlier days who waited for this departure (*Travellers wait for the next flight*, below).
4. Departures are settled in rounds: each aircraft's first departure of the day, then each one's second, and so on. Within a round the travellers of each market are shared among the offers by price, frequency and the time penalty, and no airline sells more seats than it has free. How the seats of one departure are shared among its markets depends on the year (*How seats are filled*).
5. Travellers turned away in a round try the other flights of that round, then the seats still free on the pair's other nonstop departures of the day (*Same-day rebooking*, below).
6. Revenue, handling costs and flying costs are booked to each leg, and cash moves.
7. Each airline's policy runs, then the actions queued during the day (purchases, orders, route changes) are carried out.

At the end of each month the fixed aircraft costs are charged, the regional business cycles move, and airlines on an optimization schedule re-price their routes.

The days are played by the C++ engine when the computer has its library, and by Python otherwise, with the same results to the cent (HOW_IT_WORKS 19.1). The game can settle travellers in three ways that give nearly the same results: every airline together, one day at a time (the default); the *weekly split*, where each airline plays a week on its own with its share of the travellers (below and HOW_IT_WORKS 1.5); and *Flow mode*, where a flow model settles a week or a month at once (HOW_IT_WORKS 17).

## Demand

For each direction of a city pair (i to j), each class (first, economy, cargo) and each month, demand at price p is one exponential curve (airlinesim/demand.py, compute_market):

```latex
\text{passengers per month} = A \, e^{-p / P_{ref}}
```

A is the potential market: how many would fly if the ticket were free. Pref is the reference fare. At p = Pref, A/e (37% of A) fly. With unlimited seats and no costs, Pref is also the price that brings in the most revenue.

**Potential market A (economy) is a gravity model of the people who can afford to fly:**

```latex
A = G_f \sqrt{\text{pop}_i \, \text{pop}_j} \; \sqrt{f_i \, f_j} \; g(d) \; \text{activity} \; \text{cycle} \; b
```

- f: the city's *flyers*: the share of its people whose income is above FlyerIncome (2.37 times the US income per head of 1946), against the same share in the USA of 1946 (3.3%), so a city at the 1946 US income counts 1. People rarely fly below that income; above it they do. Incomes inside a city spread as a lognormal distribution around its income per head w, with its region's Gini index (World Bank, earliest figures: Western Europe 0.32, Eastern Europe 0.24, Latin America 0.53, Africa 0.45, Middle East 0.40, South Asia 0.30, East Asia 0.33, Southeast Asia 0.42, Oceania 0.31, Pacific 0.40). North America uses the measured incomes instead: the share of US families above $108,000 per year in 2025 dollars (US Census Bureau, Historical Income Tables F-1), 3.3% in 1947, 7.5% in 1960, 20% in 1970, 25% in 1977, 32% in 1990 and 49% in 2019; a North American city at another income than the USA's is scaled by the lognormal shares' ratio. The threshold is the income above which 25% of Americans were in 1977, when the Gallup survey for the Air Transport Association found that 25% of adults had flown in the past year; held fixed, it gives the surveyed share of adults who flew from 1977 to 2019 within about 8%. A rise in income adds flyers fast while few are above the threshold, and slowly once most are.
- G_f = 3.66 economy trips per month per thousand people (FlyerGravity), set so the game's North American demand at the reference fare matches history from 1946 to 2018 on average. How often the flyers fly is left to the fare (below): there is no yearly trend.
- **With Demand setting IncomeThreshold off** (on by default) A is the older formula: G √(pop_i pop_j) w^1.5 g(d) 1.025^(t−1946) activity cycle b, with G = 5.5 (GravityConstant), income elasticity 1.5 (IncomeElasticity) and 2.5% per year of general growth in the habit of flying (TravelTrend), and the border factors of data/border_factors.json.

- pop: the city's population (thousands) on the current date, from the UN's *World Urbanization Prospects 2018*, every 5 years from 1950 to 2035, interpolated on a log scale. After 2035 a city's growth fades, halving every 15 years (GrowthHalfLifeYears). Airports the UN does not list have a series through two points. Sources and how to update them: HOW_IT_WORKS 18.
- w: a city's real income per head, relative to the USA in 1946 (the first-class and cargo shares and the reference fare use the geometric mean of the two cities'). A city's income is its country's real GDP per head over the USA's in the same year (*Maddison Project Database 2023*, every year 1946 to 2022, held at its last value after that), times the USA's own growth since 1946 (Maddison to 2022, then 2% per year, USRealGrowth).
- g(d): the distance effect, min(1, d/250)^2 × exp(−d/4000). Trips under 250 miles lose traffic to trains and cars, the more the shorter the trip (125 miles: a quarter of the air travellers of 250 miles; Miami-Palm Beach, 66 miles: 7%), and very long trips are rarer. The power is ShortHaulPower (2 in new games; a game saved before build 104 keeps 1, a straight line).
- activity: 1 + 0.03 × ln(1 + departures last month/100) at each end. Busy airports draw slightly more traffic.
- cycle: each region's business cycle, a random walk that drifts back to normal (95% persistence, 1% monthly shocks).
- b: the border factor of the pair's traffic flow (Demand setting BorderFactors, on). A gravity model alone treats an ocean or a border like any other distance, and between continents it would give 10 to 20 times the traffic that really flew. Each flow (North America-Europe, within Europe, North America-Asia and so on) has a factor for 1950, 1960, 1970, 1978, 1985, 1990, 2000, 2010 and 2018, fitted so that the game's demand on the flow stands to history as North American domestic demand does (factor 1). Between those years it changes smoothly (log-linear); before 1950 and after 2018 it is held. With the income threshold the factors are fitted again (data/border_factors_income.json): North America-Europe is 0.084 in 1950, 0.159 in 1978 and 0.162 in 2018. Where incomes were low the threshold leaves far fewer flyers than history had (within Africa and within Asia the factor is 4 to 50 in 1950-1970, and 1 to 7 from 2000): there flying was often the only way to travel, and the few who flew were richer than a lognormal spread of incomes gives. With IncomeThreshold off the factors of the formula before it are used (data/border_factors.json: North America-Europe 0.033 in 1950, 0.118 in 1978, 0.195 in 2018). The data and the tool that fits them: HOW_IT_WORKS 18.
- season: with Demand setting Seasons on (off by default) demand varies by month. Each airport has a factor for the month from SeasonFactors (January 0.88, February 0.82, March 0.98, April 0.97, May 0.98, June 1.08, July 1.15, August 1.18, September 1.00, October 0.99, November 0.93, December 1.04, roughly US domestic travel; the mean over a year is 1). An airport south of 10 degrees South uses the factor six months on, so its busy months are December to February. A city pair's demand is multiplied by the square root of its two airports' factors. With Seasons off the factor is 1 and demand is the same every month.
- The demand is zero if either airport has not opened yet.
- In a shuffled world, pop and w are those of the airport whose numbers this airport was dealt (*A shuffled world*, below).

First class is 6% of economy and cargo 15%. Both are scaled up by √w, because richer cities send more of each.

**Reference fare Pref (economy):**

```latex
P_{ref} = \text{price level} \times (5 + 0.04 \, d) \times w^{0.3} \times (0.988)^{t-1946}
```

The fare is $5 plus 4 cents per mile in 1946 dollars. It is raised by inflation (the consumer price index), a little higher where incomes are higher, and falls 1.2% per year in real terms. First class is 2.2 × economy per seat, and cargo 0.6 × economy per 100 kg.

**Measured from 1946.** The growth of flying, incomes and real fares, the price level and landing-rights prices are measured from 1946 whatever year a game starts in, so a game started in 1965 charges 1965 fares and pays 1965 prices.

There is no seasonality. Month-to-month changes come from growth, the business cycle and airport activity.

**Travellers wait for the next flight.** A day gets 1/(days in the month) of the month's demand. A departure carries that day's travellers and also those of the days since the last departure on its pair, who waited for it, with fewer of them the longer they would wait. A day's wait costs as much as 24 hours of a slower trip (WaitCostPerHour, the same 0.02 of Pref per hour as the time cost of a connection), so a departure w days after the last one carries

```latex
\text{days of travellers} = \sum_{k=0}^{\min(w,\,W)-1} e^{-24 \times 0.02 \times k}
```

with W = WaitingDays = 7: 1 day's travellers for a daily service, 1.62 every second day, 2.00 every third day and 2.53 once a week. Playing day by day, the travellers take the next departure of any airline on the pair; under the weekly split, where they are already shared among the airlines, each airline's travellers wait for its own. Every estimate (the Route outlook, Try a route, the policy's orders, the computers' quick estimate) counts the same waiting travellers, with the route's departures per month.

**A shuffled world.** A new game may be played in the real world (the default) or a shuffled one. In a shuffled world every airport keeps its place, region and opening year, but the population and income series behind its demand are dealt at random, from a world seed of their own, among the airports of its region (*within regions*, so each region keeps its total demand) or among all airports (*worldwide*). The fuel stops Canton Island, Wake, Shemya, Gander and Nuuk (`WorldFixed`) and the airports that open after 1946 keep their own numbers. The names stay the real ones. Landing-rights prices and the Map's circles follow the market an airport was dealt. HOW_IT_WORKS 10.7.

## How passengers choose

Passengers decide in two steps, both driven only by price as they perceive it (airlinesim/demand.py, share_travellers).

1. **Whether to fly at all.** The lowest perceived price on offer sets the total: A × exp(−lowest/Pref) passengers.
2. **Which airline.** Those passengers are split among the offers by a logit rule. An offer's weight is F^1.3 × exp(−(its price − lowest)/(0.1 × Pref)), where F is its airline's departures per month on the pair (*Flight frequency*, below). An offer 10% of the reference fare dearer than the cheapest gets 1/e (37%) as many passengers, all else equal. Offers from the same airline at the same price are pooled.

**Flight frequency.** Passengers prefer the airline that flies a pair more often, because it offers more choice of departure times and shorter waits. An airline's weight grows as F^1.3 (FrequencyExponent). Because the exponent is above 1, the airline with more flights wins more than its share of seats, the "S-curve" seen in real airline markets. At the same fare, an airline with 20 departures per month against a rival's 10 gets 71% of the passengers, not 67%. The rival can win back half by charging 10% of the reference fare less. F counts nonstop, through and connecting departures on the pair. Frequency moves passengers between airlines but does not change how many fly in total. An exponent of 1 makes shares exactly proportional to flights.

**Perceived price.** This is the fare plus a cost for slow trips. Every hour a through or connecting trip takes beyond a nonstop flight adds 2% of the reference fare (TimeCostPerHour). A Paris to London trip via Nuuk, about 22 hours slower than a nonstop, is perceived as 44% of the reference fare dearer than its fare. Revenue is always the fare actually charged.

**Full flights.** If an offer has fewer seats than its share, the turned-away passengers try the other offers that still have seats. They take them in proportion to exp(−(price − lowest)/Pref), the same curve as step 1: someone who wanted the $50 seat takes a $60 one only some of the time. This is repeated three times, and whoever is still left over does not fly that round.

**Same-day rebooking.** Travellers a pair still turned away after their round are offered the seats left free on the pair's nonstop departures of any airline later that day, choosing by fare and frequency as above. No traveller already booked loses a seat, and Other Airlines take no part. In Flow mode the same is done once the flow model has settled a period. The setting `Demand.SameDayRebooking` switches it off.

**What does not matter to passengers:** aircraft type, comfort and the airline's name. Of departure times and frequency, only frequency counts. The game does not model times of day.

**Fare regulation.** Until 1978 (DeregulationYear) no ticket can be charged above 1.5 × the reference fare. A higher price set by the player is cut to the cap when tickets are sold, and the Routes page says so under the box (*charged $49.50 (cap)*). A price that is not above 0 is refused, naming its leg and class.

**Other Airlines.** Every city pair has one more offer, from *Other Airlines*: every airline that is not in the game. It takes part in both steps like any airline, with weight F^1.3 × exp(−(its fare − lowest)/(0.1 × Pref)), where F is its departures per month. Travellers who choose it are lost to the game's airlines; the report *Other Airlines* counts them.

- *Its seats while fares are regulated.* Its seats per month on a pair are the historic air traffic of the pair's flow (North America-Europe, within Asia and so on), spread over the flow's pairs in proportion to each pair's demand at the reference fare times its miles, divided by the historic load factor 0.6 (LoadFactor), times Strength. Every seat the game's airlines offer on the pair is one seat fewer for it, down to none, and route estimates count the seats of the route being estimated the same way. Its departures are its seats over the era's average seats per aircraft (25 in 1946, 110 in 1970). Its fare is the reference fare.
- *After deregulation* (with Response `market`, the default) it follows the market, phased in over five years from 1978. Its fare is the cost per seat, at a 70% load factor, of the type of this game an airline would choose for the pair (the one with the least cost per traveller plus the travellers' cost of waiting for a flight, each aircraft flying 7 hours a day), plus 5%. Its seats are those that carry the travellers who would fly at that fare, and each month its seats on a pair follow what it sold there the month before. With Response `history` its fare is the seat-weighted mean of the other offers' fares and its capacity stops growing in 1978.
- *Strength* is 0.5 in a new Classic game and 1 in the Enhanced Game and the Analytical Tool; 0 is no Other Airlines, 1 is history. In a shuffled world its traffic is spread as a share of the real world's demand, so it carries the same share of the travellers as in the real world.

Sources and method: HOW_IT_WORKS 14.

**The weekly split.** With the Game page's *Weekly split* ticked (off unless ticked), step 2 is taken once a week rather than within every round. At the start of each week (days 1-7, 8-14, 15-21, 22-28, the 29th to the end of the month) each airline's share of a pair's travellers in a class is its weight from step 2 divided by the sum of all the airlines' weights, using each airline's cheapest perceived price on the pair (a price above the regulated cap counts as the cap) and its F. Each airline then plays the week alone, in a process of its own, with its share of the demand: in its process the demand on the pair is A × share × exp((its price − lowest)/Pref). The last factor makes the passengers who fly at all, summed over the airlines, the same as step 1 gives. Passengers an airline turned away for want of seats in the past week (its *No seat* in the demand report), less those it was itself handed by the others, go to the other airlines of the pair in the next week in proportion to their weights; this takes the place of *Full flights* between airlines (within one airline's offers *Full flights* works as above). A pair an airline starts to sell during the week, where others sell it already, gets passengers from the next week. Over 91 days of the 1950 and 1952 test games the totals of passengers and revenue are within 0.3% of the same games played day by day. HOW_IT_WORKS 1.5.

**Groups, not individuals.** The game does not track individual passengers. Every count is a decimal number for a group, such as 12.4 economy passengers from New York to Paris on one departure. Each aircraft carries a short list of groups, one per destination, each with its total fare. "Passengers choose" means the formulas above split each group into shares.

## Which tickets are sold

An airline sells three kinds of ticket. Each kind competes in the same market as every other offer on that city pair, its own and other airlines'.

| Ticket | Example | When it is sold | Price |
| --- | --- | --- | --- |
| Leg | NYC-GOH on NYC-GOH-PAR | Always, on every leg of a route | Route price for that leg |
| Through | NYC-PAR on NYC-GOH-PAR, staying on board at GOH | 2 to 4 legs on one aircraft, no airport twice, whole trip at most 48 hours and at most 1.5 × the nonstop miles | Route's through price for that pair |
| Connecting | ATL-SFO on ATL-DFW, then DFW-SFO on another aircraft | One change of plane on the same airline, at most 4 legs, at most 48 hours including the expected wait at the hub, at most 1.5 × the nonstop miles | One airline-wide fare per city pair |

**Trip time** is the block hours of each leg (miles ÷ cruising speed + 0.25 h taxi) plus 3 hours at each intermediate stop. A connection also adds the expected wait at the hub. That wait is half the average gap between the airline's flights onward to the destination, and at least 1 hour.

**Extra connecting rules.** A connection is offered only if the airline flies on from the hub at least once every 48 hours on average. From build 103 (`HoldOnwardSeat`, on in a new game) a connecting ticket is sold only with a seat held on one of the airline's onward flights leaving the hub the same day, at least 1 hour after landing; the traveller's trip time counts that actual wait, and the held seat boards first, so nobody misses a connection. In a game saved before build 103, connecting passengers can only be sold up to the seats the airline has onward from the hub that day. At the hub they board the first suitable flight to their destination leaving 1 to 48 hours after they land, before any new passengers are sold seats. Anyone still waiting after 48 hours is lost, and the fare for their first flight is refunded.

**Detour limit.** A through or connecting ticket is sold only if the miles flown are at most 1.5 × the nonstop miles (MaxCircuity). Dallas to Charleston via Pittsburgh (1,598 miles against 979 nonstop) is not sold. Without the limit, first come, first served would let absurd detours fill seats: New York to Philadelphia (81 miles) via Atlanta (1,411 miles) at the $15 Philadelphia fare, about $7 per leg, could take nearly all the Atlanta-Philadelphia seats.

**No airport twice on one trip.** No one-way trip visits the same airport more than once. A connecting passenger flies on from the hub only on a flight that does not pass back through the trip's first airport and that keeps the whole trip, as flown, within 1.5 × the nonstop miles; the airline sells the connection only where such an onward flight exists, and the quickest of them sets the journey time. The same rule holds day by day, under the weekly split, in Flow mode and in the estimates.

## How seats are filled

How the seats of a departure are shared among its markets depends on the year (airlinesim/simulation.py, settle_round). Until deregulation in 1978 seats go first come, first served: local, through and connecting passengers share a departure's seats in proportion to how many want them, whatever their trip or fare. From 1978 (SeatValuesFromYear) seats go to the markets with the highest reference fare first, the way an airline's seat inventory control favours long, high-fare journeys, and the seat values below apply.

1. **Passengers already on board stay.** Through passengers bound further along the route keep their seats.
2. **Connecting passengers waiting at this airport board next,** soonest deadline first.
3. **New tickets are sold:** until 1978 to all markets at once, each offer getting a share of the free seats in proportion to the passengers who want it; from 1978 market by market, from the highest reference fare down. On NYC-GOH-PAR from 1978, New York to Paris is sold before New York to Nuuk, and Nuuk locals get the seats that are left.
4. **Each market gets its share of the day.** If 4 departures offer a market today and 2 are in this round, this round gets half of today's demand.

From 1978, this order is the only place where "leftover seats" really appear. A short, low-fare market on a busy leg gets whatever the long, high-fare markets have not taken. It is a seat priority, not a price rule.

Revenue from a through or connecting ticket is split over its legs in proportion to their miles, and each part is booked when that leg is flown. The handling cost is charged once, when the passenger first boards.

**First come, first served until 1978.** Before deregulation, US airlines sold seats first come, first served; yield management arrived in the mid-1980s and origin-destination bid prices in the 1990s. The game does the same before 1978. It first works out what each offer would sell if it had all the departure's free seats (and, for a connecting ticket, all the onward seats at the hub) to itself. Each offer then gets a share of the seats in proportion to that, and the passengers choose. No ticket is refused for paying less than local passengers would, so connecting tickets can take about a third of the seats.

**Seat values ("bid prices"), from 1978.** A through or connecting passenger takes seats that a passenger flying a single leg could have bought. Each leg's seat value is its fare less handling, times the chance the seat would have sold: expected local demand at today's fare divided by seats, at most 1. From 1978 a through or connecting ticket is sold only if its fare less handling covers the seat values of all the legs it rides; otherwise that class is closed for the day. The optimizer counts the same seat values as a cost when it prices those tickets, in every year. This keeps a $91 Atlanta-Los Angeles connection from filling New York-Los Angeles seats worth $185 to local passengers. Since build 101 the expected local demand is worked out as a route estimate counts it: the airline's own legs on the pair at their fares and seats (not its through tickets on other routes), against the other offers. Before, it was the seat-weighted fare of all the airline's offers on the pair, through tickets included, with unlimited seats; on big networks that put seat values near nothing (Philadelphia-Chicago economy: $28, against local fares over $300), so cheap connecting trips took the seats first. In a 1990 test the new rule earned Computer 3 5% to 14% more. `SeatValueRule` "average" plays the old rule.

**Sold-out offers are not shown.** Passengers choose only among offers that have a seat to sell in their class. An offer whose aircraft is full, whose onward flight from the hub is full, or (from 1978) whose seats are kept for passengers paying more is left out of the choice, as a real booking system would not show it; its low fare does not raise the market's total demand either.

**Express routes.** A route of three or more airports can be marked express. On its departures, in the first come, first served years, the markets with the most legs on board (the end-to-end trips) take the seats they want first, up to the free seats; the other markets on the departure share what is left in proportion to what they want. From 1978 seat values already fill the longest, highest-fare trips first, so the mark changes nothing then. It lets a long line such as Boston-Chicago-Dallas-Denver-Los Angeles keep its through passengers from being crowded out by short hops.

**Route changes.** An aircraft given a new route keeps flying its old one, selling no new tickets, until it reaches an airport of the new route, and changes there. If the routes never meet, it flies to the start of its old route (the end of a finite one) and stops. Passengers on board whose stop the aircraft will no longer reach leave it and get their whole fare back. HOW_IT_WORKS 2.2.

**Even spacing.** A route can space its aircraft evenly; new routes do by default, and it can be switched off route by route. The gap between two aircraft is the round trip as flown, with the curfew and the daily block-hour limit, never shorter than the bare trip, divided by the number of aircraft on the route, and it is counted in operating time (the hours outside the curfew) so that no aircraft's slot falls in the curfew. An aircraft waits at each airport until the route's last other departure from there left at least that gap ago. A route flown by more than one type spaces each type among its own aircraft, by its own trip. Of aircraft ready to leave at the same moment, the one that has flown fewer block hours that day goes first. HOW_IT_WORKS 2.6.

**Departures per week.** A repeating route may cap its departures per week: all (the default), a number, or auto, which picks each month the number with the best estimated profit and, when every number loses, flies once a week and flags the loss. A capped aircraft waits at the route's first stop until its next departure is due; the departures are spread evenly over the week. HOW_IT_WORKS 2.8.

## How the optimizer sets prices

*Optimize prices* picks, for each market and class separately, the fare that earns the most until the airline's next scheduled optimization (airlinesim/pricing.py, optimize_route_all). An airline that re-prices every month looks 1 month ahead, and one that re-prices every 6 months looks 6 months ahead. With no schedule set, it looks ahead 3 months (HorizonMonths). A new human airline re-prices every month (*Months* 1 on the Game page); Months 0 leaves every fare to the player.

```latex
\max_p \sum_{\text{months until next optimization}} (p - \text{handling cost}) \times \text{expected passengers}(p)
```

**Inputs:** that market's A and Pref for each month ahead, the handling cost per passenger, this route's monthly seats, and every other offer on the city pair with its current price, seats and departures per month. The other offers include the airline's own other routes and other airlines. Expected passengers come from the same choice rules passengers use, time penalty and frequency included. Competitors' prices are taken as fixed, so the optimizer does not anticipate their reply.

**Search:** 40 prices spaced evenly on a log scale from 0.2 to 6 × Pref, then a finer search around the best one. Until 1978 the top is the fare cap, 1.5 × Pref. The result is rounded.

**Order:** through markets are priced first, from the highest reference fare down, each with the seats left on the legs it rides. Their expected passengers are then taken off those legs, and the legs are priced with what remains. If through passengers fill a leg entirely, the leg is priced at the top of the range. Connecting fares are priced last, one per city pair for the whole airline. Optimizing one route re-prices only the connecting fares that use it: those changing planes where that route flies the first or second part of the trip, or where it flies the whole trip itself. The scheduled optimization of all routes re-prices every connecting fare. The rule is the same for every airline, human or computer.

**Re-pricing between schedules.** An airline whose Months is above 0 also has a route re-priced at the end of any day its aircraft change in number or in type, by policy or by hand, and at the end of a day another airline begins flying one of its city pairs. HOW_IT_WORKS 11.13.

**What the time penalty does to price.** It depends on whether seats or passengers are scarce.

- **Plenty of seats, no competitor:** the best fare is Pref + handling cost, whatever the penalty. The penalty just cuts the number of passengers, by exp(−0.02 × extra hours). For Paris to London via Nuuk that is 36% fewer passengers at the same fare.
- **Seats run out:** the fare is set where demand just fills the seats. The penalty lowers that fare by about 2% of Pref per extra hour, which is 44% for Paris to London.
- **A faster competitor:** passengers compare perceived prices. The slow trip must be priced lower by about the penalty to win a share, and the optimizer finds that price.

So the game has no explicit "cheap leftover seats" rule. A slow trip is cheap only when it has to be, to fill seats or to compete.

## How routes are estimated

Every choice that values a route before it flies (Try a route, the Route outlook, Routes considered, the policy's orders and the computer airlines' choices) uses one projection of the route's month: the travellers it would carry under the rules above, at fares it would charge, less its costs (airlinesim/pricing.py, project_route). HOW_IT_WORKS 10.1 and 16.

- **Several fares tried.** A route with a given number of aircraft is valued at the fares set from its own seats (the reference fare plus handling, or higher where the aircraft would be overfull, at most the fare cap) and at 0.8, 0.9, 1.0, 1.15 and 1.3 × each market's reference fare within the cap, and the most profitable is kept. So a route facing many Other Airlines flights at the reference fare is priced to compete rather than at the cap. In Flow mode settled by the month, two fares are tried (0.9 and 1.15 × the reference fare).
- **Waiting travellers** are counted with the route's departures per month (*Travellers wait for the next flight*).
- **Other Airlines** are treated as the game treats them once the route flies. Until the market rule is complete (DeregulationYear plus PhaseInYears, 1983 by default) they give way to the route's seats; where the route's seats push them off a pair completely, their offer is left out of that market. From then on they give way only as far as GiveWay says (none by default), and the travellers their full flights turn away take the seats left on the route's nonstop flights, as same-day rebooking does (OverflowInEstimates; build 102). While their fare follows the market (1978 to 1983), the fare counts the route's own fares, as in the game (build 102).
- **Mixed fleets.** A route flown by aircraft of more than one type is projected with each aircraft's own seats, departures and costs.
- **Connecting passengers** (Game page *Connecting passengers in route estimates*, on for new games). The projection also counts the connecting tickets the route would sell with the airline's other routes, under the rules of *Which tickets are sold* and with the passenger's choice among all offers on the city pair. Only trips the route opens are counted, only in seats the route has left after its own passengers, and only in seats the other route has left after its own projection. The route is credited with the whole fare less handling (the other route's seats would otherwise fly empty); in a sum over the airline's routes each counts only its share of the fare by miles. It is cautious: in a two-year test game it projected about 2,840 connecting passengers per month where 9,229 were carried.
- **Feeder credit only for seats otherwise unsold.** Where an order credits a route with the connecting revenue it brings to the airline's other flights, the onward share of each connecting fare counts only in the proportion 1 − min(F, T) ÷ F. F is the connecting passengers all the airline's feeders put on the onward city pair that month, and T the local passengers that pair's flights turned away for want of a seat. A connecting passenger in a seat a local passenger would have bought brings nothing extra.
- **The best share of the fleet.** The Route outlook gives a route up to 12 aircraft at once where together they add more profit per aircraft than one alone, so a route where one aircraft loses but several pay is not left at 0.

## Costs

Three costs are charged, all in the dollars of the day (airlinesim/data.py).

| Cost | Charged | Amount |
| --- | --- | --- |
| Flying | Every departure | The aircraft type's hourly cost × block hours, plus its cost per departure, both × 1.7 for overhead. The fuel part of the hourly cost (the type's fuel burn per hour times the year's price of fuel) follows the historical price of fuel; the rest follows inflation and grows with the aircraft's age (each type's figure is that of its 1965 fleet's age, such as 22 years for the DC-3 and 3 for the B707; a new DC-6 pays 0.69 of it, a 30-year-old one 1.06; Aircraft.Aging, from RAND's rates of maintenance growth). Each type's costs match US airlines' 1965 cost per seat-mile (OPERATING_COSTS, HOW_IT_WORKS 20) |
| Handling | Each passenger or 100 kg of cargo, when first boarded | $1.50 in 1946 dollars, raised by inflation; a first-class seat counts double |
| Ownership | Every month per aircraft | 0.5% of the type's current new price |

**Air mail pay.** Every scheduled departure (not a repositioning flight) also earns mail pay for the aircraft-miles it flies, in the dollars of the year: 6.8 cents per aircraft-mile in 1946, 9.1 in 1947, 17.5 in 1948, 16.7 in 1949, 17.2 in 1950, 13.9 in 1951, 12.7 in 1952, 12.3 in 1953, 11.8 in 1954, 8.9 in 1955, 9.6 in 1956, 9.4 in 1957, 10.4 in 1958, 11.3 in 1959, 13.8 in 1960, 16.2 in 1961, 10.2 in 1970, 17.0 in 1979, 21 to 25 in 1980-1997, about 30 in 1998-2000, 21 to 25 in 2001-2010, about 31 in 2014-2019, 50.5 in 2020 (when flying fell by more than a third), 29.8 in 2024 and 21.7 in 2025 (Economy setting MailPay, on; every year is in the table). These are the mail revenue, subsidy included, of the US scheduled domestic airlines per revenue aircraft-mile: 1946-1960 from Historical Statistics of the United States, 1970, Series Q 577-603; 1961-2004 from the Air Transport Association's annual reports, with 1980-1986 estimated (those reports give only the whole industry's mail, so the domestic share is interpolated); 2005-2025 from the Bureau of Transportation Statistics' Form 41. From 2001 to 2024 FedEx flew most of the Postal Service's air mail and booked it as freight, so its pay is estimated from the published contract values and added (an estimate; for 2007-2013 it may be about 20% low). The subsidy was more than half of it until 1965, a few million dollars a year after 1984, and from about 2008 the Essential Air Service route subsidy. Between the years it changes in a straight line; after 2025 it stays at 21.7 cents. The same pay counts on every route of the world and in every estimate (the policies, the computers and Other Airlines). In 1948-1950 it was 11-14% of the airlines' revenue, and it turned their losses into profits.

The 1.7 factor is IndirectCostFactor (0.7): sales, reservations and administration on top of direct operating costs. Flying cost is the same whether the aircraft is full or empty, so load factor drives profit. A type's hourly and departure costs are set for its cabin, so a seat costs the same to fly whatever layout the cabin has; a bigger cabin pays only where it fills.

**Depreciation and income tax.** With *Taxes and depreciation* on (the Game page; on in new games except the Classic way to play), each aircraft is depreciated in equal monthly parts of its price over its type's useful life (DC-3 30 years; DC-4, DC-6, Viscount and Electra 20; jets 25). Depreciation moves no cash but sets the aircraft's book value. Each month's taxable income is operating profit less depreciation, less landing rights and slots bought (expensed when bought), less refits, plus gains on aircraft sold over book value; within a year a month's loss is set against the later months' profits. Tax is charged at the US federal corporate top rate of the year (38% in 1946 to 21% from 2018), owed at once (net worth counts it and the policy does not spend it) and paid on the 15th of January, April, July and October. The annual return is settled on 15 April: a losing year's loss is carried back against earlier years' taxable income, with the tax paid on it refunded, and what is left is carried forward, for as many years as the US law of the loss year allowed (2 back and 2 forward from 1942, 3 and 15 from 1981, none back and forward without limit from 2018, among others); a loss not used in time expires. HOW_IT_WORKS 6.2.

**The tax building up, and a payment that bounces.** The policy keeps back from what it spends both the tax owed for finished months and the tax building up during the current month. A quarterly tax payment the cash does not cover costs the IRS's dishonored-payment penalty, 2% of a payment of $1,250 or more (`Taxes.BouncePenalty`, `Taxes.BounceMinimum`); a bank's flat fee is left out. HOW_IT_WORKS 6.3, and how faithful the accounting is, point by point, 6.4.

**Useful life and sale value.** A type's useful life counts with the tax switch off too: it sets the aircraft's sale value and the age at which *Replace* with max\_age=life replaces it, one year before the life ends.

**Aircraft catalogue.** data/aircraft.json holds 28 types, from sourced figures where the sources give them. A new game offers the types ticked on the Game page: by default the classic twelve and the DC-9-10, so a short-haul type is on sale every year; the starting types are always offered, and types can be added to a game in progress. Each type has a first year of sale and may have a last one (`LastSale`: DC-6 1958, Viscount 1964, B707 1978, B747 2023 and so on; the A320 and A330 none). From the January after its last year a type cannot be ordered, and the policy, the computers and the estimates no longer offer it; aircraft flying or on order are not affected. The DC-3 and DC-4, sold after the war mostly as converted military aircraft, stay on sale until 1950. Details and sources: HOW_IT_WORKS 10.8.

## Landing rights

An airline may fly only between airports where it holds usable landing rights. Each airport has two slots (four at a Regional game's shared ports). Rights bought become usable after a wait, the same for every airline and every airport: 1 month in the game's first 3 months, then a month longer for each month played, up to 12 months (RightsDelay).

**Prices.** Landing rights are priced by the airport's market, people times income per head to the power 1.5 (the demand formula's own power of income, so it is in proportion to the travellers an airport makes), measured against New York's (`LandingRights.PriceBy`, market). A big but poor city is cheap. The Map's circles show the same market.

**The monthly draft.** On the 1st of each month, before the aircraft fly, the airlines take turns buying landing rights, one airport each per month, in a new random order each month drawn from the game's random seed. A computer airline chooses at its turn, by its policy, judging each airport by the aircraft it owns or could still buy after paying for the rights. A human airline's purchase queued while the game shows the 1st is made at its turn if a slot is still free; otherwise the player is told who took it and may buy elsewhere later that month. A player whose pick is queued may also queue one second choice, bought at its turn only if the pick has no slot left by then (a second choice not needed is dropped with a message). The Airports page gives the airline's turn in the draft and marks airports with one slot left. HOW_IT_WORKS 1.3 and 10.16.

**Auctions.** When an airline goes bankrupt the bank auctions its landing rights for 10 days, itself bidding half the price paid; the other airlines may bid more (Auction settings; HOW_IT_WORKS 11.27). A Classic game has no auctions (`Auction.On` false): the failed airline's landing slots are free again at once, for every airline alike.

## Cash, orders and bankruptcy

**Cash available.** The cash at the top of every page is cash in the bank less the purchases already queued today and the income tax kept back. Purchases asked for during a day are carried out at the end of that day. Each one (an aircraft order, landing rights, a refit or an auction bid) is checked when it is asked for against the cash available, and refused at once with the reason, such as `not enough cash: $X needed, $Y available after today's queued purchases ($Z) and income tax kept back`. HOW_IT_WORKS 1.2.

**Money in whole cents.** Each flight's revenue and costs, refunds and monthly ownership costs are rounded to the cent before they move cash, and statistics and the demand table are kept to the cent (passenger counts to the hundredth). A game played straight through ends exactly as the same game saved and reloaded, and cash reconciles with the statements to the cent.

**Three months below zero.** An airline whose cash in the bank is below zero at the end of a day gets a warning, sent to every airline, and has until the same day three calendar months later (GraceMonths) to get back above zero. If its cash is still below zero on that day it goes bankrupt: its aircraft are seized and its landing rights freed. Getting back above zero ends the warning. While its cash is below zero it can order no aircraft and buy no landing rights. Every time cash goes below zero, even for part of a day, the airline gets a message naming the payment and the Game page shows a red line marked ✖; such dips are information only and do not count toward bankruptcy.

**Rescue.** A policy may include *Rescue*: each day cash is below zero it cancels aircraft orders, newest first, then sells the aircraft that lost most last month, until the refunds and sale values cover the shortfall. HOW_IT_WORKS 11.30.

**Warning before an order.** Before an aircraft is ordered, the game projects the airline's monthly profit with it: each route's projected profit as it stands (this month's demand at today's fares, less flying, fees and ownership of its aircraft), less ownership of aircraft with no route, plus the new aircraft flying back and forth on the best city pair between the airline's airports, sharing it with the aircraft already there. Aircraft on order are left out: they cost nothing until delivered. If the total is a loss and the cash available after paying for the aircraft would not cover three months of it, the order is flagged and the player is asked to confirm.

**Cancelling an order, and selling an aircraft.** An aircraft not yet delivered can be cancelled. The refund is the lower of today's price and the price paid, × (life − 1) ÷ life: a DC-4 bought for $494,359 refunds $477,880. An aircraft's sale value is the lower of today's new price and what was paid for it (for an aircraft from the start of the game, the new price in its year), × (life − max(1, 1 + whole years owned)) ÷ life. A refund or sale never pays more than the price paid, so ordering and cancelling, or ordering in December and selling on delivery after a New Year price rise, makes no money.

**Used aircraft.** An aircraft an airline sells, or that is seized, goes to the bank at its sale value, and the bank offers it to every airline at that price for 12 months (UsedAircraft); one not bought by then, or worth nothing when sold, is scrapped. It keeps the date it was first delivered, its cabin and its price when new, so its sale value later goes by its age as before. The buyer pays at the end of the day and finds it without a route at its home base the next morning; for taxes it writes off what it paid over the useful life left. A policy buys one only when its airline has no aircraft and none on order and it buys no new type, and never one its own airline sold; an airline with aircraft buys used ones only by hand. HOW_IT_WORKS 1.8.

**An airline that has stopped.** A computer airline with no aircraft for 12 months (CloseIdle), none on order and no growth in net worth over those months is closed on the 1st: its cash is paid out to its owners and its landing rights are auctioned as a bankrupt airline's are. A human airline in that state is told once a year and not closed. HOW_IT_WORKS 1.8.

**A stranded airline.** An airline is stranded when it has no aircraft, none coming and not the cash for the cheapest type on sale, or when none of its aircraft has flown a route for 30 days and it waits for no landing rights (the 30 days start when its rights become usable). The game then says why in a message, the log and a red line on its pages, and stops the clock for a human airline. HOW_IT_WORKS 1.6.

**Net worth** is cash, plus what the airline's aircraft would sell for, plus the refund its undelivered orders would get if cancelled, plus its landing rights at the bank's bid in an auction (half the price paid), less the income tax owed. HOW_IT_WORKS 10.17 and 11.21.

**The fleet limit.** Each airline may have at most 100 aircraft, orders counted (MaxFleetSize), in a Global and a Regional game alike.

## The federation: seams, mail, and books

**Two seams.** The game asks about airports (slots, the price of access, the delay, the cost of a departure) and about the bank (what it pays for an aircraft, its share of the price of landing rights, the months of grace, interest, and credit) through two short lists of questions. The *classic* airports and the *classic* bank answer with the rules of this document, and they are the only stand-ins in this build (`Federation.Airports`, `Federation.Bank`). HOW_IT_WORKS 21.1.

**The Post Office.** Every federate (each airline, the world and market, the airports, and the bank) has one box. A message is addressed to one box or published under a topic. A message posted on one day takes effect the next day at the earliest. No sender has priority: the messages due on a day are delivered together, in the order of the day sent, the sender (in an order drawn afresh each day from the game's seed), and the sender's own count. With the Post Office on (`Federation.On`; Utilities, Mail, in the Analytical Tool), each month every federate's accounts and the month's notices are published, and each year the calendar, the airports' fee table, and the bank's terms. Nothing in the game acts on what is published, so no result changes with the Post Office on or off unless a deal is made (below). HOW_IT_WORKS 21.2.

**The books.** Each month every airline's change in cash must equal what it earned from flying plus its recorded payments, to the dollar; the other side of each payment goes to the account of the airports (landing rights), the bank (aircraft bought back and sold used, auctions of slots), or the world (everything else). The changes of all accounts then sum to nothing. HOW_IT_WORKS 21.3.

**Interest rates.** Five United States series by year (Treasury bill, prime, Aaa, Baa, municipal bonds) are loaded from history. At this stage they are used only to value deals, at the Baa yield of the last full year. No interest is charged or paid.

**A trade of landing rights.** An airline may offer to buy another airline's landing rights at an airport, or offer its own for sale, for a price (never a home base; the Post Office must be on). The offer arrives the next day and is answered within 10 days by accept, reject, or a counter-offer, or it lapses (an airline that answers by itself answers five days after the offer was sent, from the figures of the day it was sent; `Federation.AnalysisDays`); a case has at most 3 counter-offers. When both agree, the rights pass on the 1st of the next month: the buyer pays the price in cash, can use the airport at once, and the holder's routes through it end (their aircraft are taken off and the routes deleted). If the buyer cannot pay that day, the case lapses and nothing changes hands.

**A swap.** The same case with two things given: the buyer's rights at another airport pass to the holder in exchange, with cash added by either side or by neither. Both rights pass on the same day, each keeping the price it was booked at, and each airline's routes through the airport it gives up end. HOW_IT_WORKS 21.6.

**A sale by bids.** A holder may offer its rights to every airline at once, of its own accord or as its answer to a first offer to buy, which then stands as a bid. The notice is published and arrives the next day; sealed bids are due in 10 days, each seen only by its bidder and the seller, and may be changed until then; the seller then has 10 days to take a bid, or none. The sale is then carried out as a trade at the bid taken. The seller keeps flying until the transfer day.

**The order Trade_rights.** An airline whose policy has it on looks once per year (its setting *every*, 365 days) for an airport where every slot is taken and whose rights would be worth more to it than, by its estimate, to a holder. It ranks such airports by the market each would open (the travel between the airport and the airports it can already use, within its aircraft's reach), values the first three in full, and opens a case for the one with the most room (a swap where cash is short); answers offers; bids in sales; and as a seller takes the best bid within its reserve. A computer-run airline always answers the offers made to it. No airline, a person's included, starts more than one deal in a calendar year (`Federation.DealsPerYear`; an offer, or a sale by bids opened of its own accord; answers are not counted). `Federation.Trade` false switches every deal in landing rights off. HOW_IT_WORKS 11.34.

**The record of estimates.** On the 1st of each quarter (January, April, July, and October) the projected profit of up to six of each airline's routes is noted, and a month later set against what they earned in that month. The projected part of a valuation is scaled by earned over estimated for the last four months on record, a year's (never below 0 or above 2; with fewer than three months on record, every airline's record together; with none, not scaled, and it says so).

**The Investment Banker's report.** For an airport where no slot is free, an airline may buy a report (`Federation.BankerReportCost`, $25,000 in 1946 dollars, grown with prices; an expense booked with the market studies). It gives the airline's likely gain with rights there over the years it chooses (added up, and worth today), and for each holder the banker's estimate of the least it would accept: the holder's own reserve, off by `Federation.BankerError` (10%, one standard deviation). It starts no deal and sends no mail. HOW_IT_WORKS 21.9.

**What rights are worth.** Each side values the rights for itself: the profit per month it gives up or gains, by the game's route estimates, extended over 10 years by the growth of the last five years (never by the years to come) and brought back to today at the interest rate:

```latex
V = \sum_{m=1}^{120} \frac{M \, (1+g)^{m/12}}{(1 + r/12)^{m}}
```

A holder gives up what its routes through the airport earned last month by its books (a route too new for that, its projected profit), and does not count on other work for the aircraft freed; a buyer gains its best new route there, less what an aircraft earns on average on its other routes. An airline deals only for a significant advantage (`Federation.Advantage`, 0.25): a holder's reserve, the least it would accept, is a quarter above that value (which is never counted below the bank's bid at auction); a buyer's reserve, the most it would pay, is the value divided by 1.25 (the value being held, while it can still add aircraft, to the cost of the aircraft that would earn the same; and no more than its cash, or than the airport's own price while a slot is free). Every offer, answer, and bid an airline makes by itself, or is advised to make, follows from its reserve; a person's own answers are free. A computer-run airline opens a quarter of the way (as buyer) or three quarters of the way (as holder) into the room it sees between the two reserves, then concedes half the gap between the two latest offers, never past its reserve.

## Computer airlines

Computer airlines follow the same rules as human ones, and decide nothing in hidden code: they play a policy, standing orders anyone can read on their Policy page (HOW_IT_WORKS 11.20). In a new game they play Autopilot, the preset a human player is offered, so every airline starts with the same policy; a game saved with its computers on the older Computer preset keeps it. With *ComputerVariety* on (new games), each computer's Autopilot settings Mix short, Choose payback\_months, Reserve amount and Route idle ferry\_margin are the preset's values times a random factor between 0.75 and 1.25 (Spread 0.25), and Expand by range ranks its candidate airports by value times a random factor between 0.9 and 1.1 (Taste 0.1), one draw per airline and airport, from the game's seed and the airline's number. Human airlines are never varied. The Game Admin may change a computer's policy, and *Acting as* a computer airline lets a player do anything its own player could; the computer keeps playing by its policy, and each hand action is told in the airline's messages and kept in its decision log (HOW_IT_WORKS 10.2).

## Starting a game later

A game may start on the 1st of any month. A later start gives each airline the era's short-range aircraft (the newest short-range type offered that came out at least two years before) and cash for buying more, the buying power of 1946's $500,000 (five DC-3s): by default five era aircraft as a fleet and the price of one more as cash, and never less cash than the price of the cheapest type on sale. A starting position, a text file, may instead give each airline its own cash, home base, landing rights and fleet. HOW_IT_WORKS 10.9.

## Regional game

A game is Global or Regional, chosen in the heading of the Players table's Territory column. In a Regional game each airline has one or more territories (North America; Latin America; Europe, Africa and Middle East; Asia and Pacific), the first chosen being its home territory, whose hub is its home base (the game's home base, Mexico City, London, Sydney). It buys landing rights only in its territories and at the shared ports, which have 4 slots each: New York, Miami, New Orleans, Los Angeles, London, Cairo, Honolulu, Tokyo, the ocean fuel stops, and the ocean stepping stones Guam, Nadi, Pago Pago, Anchorage, Bermuda, Ponta Delgada, Reykjavik, Shannon and Dakar. With *Strict cabotage* ticked, an airline may fly only routes with at least one stop in its own territory. Latin America and Asia and Pacific start with a DC-4 instead of a DC-3.

**Interline.** Passengers may change between airlines at a shared port on one ticket: the first airline sells it and the fare is split by miles, as for an airline's own connecting tickets. Under the weekly split, at the start of each week the partner holds a block of seats per day on its flights from the shared port for the first airline's passengers (the travellers expected to buy those tickets, at most the first airline's seats to the port, all blocks together at most the partner's seats onward); the first airline sells only into the block, and at the week's end the passengers are booked on the partner's flights that held the seats. Spare block seats fly empty that week.

**Service score.** Each airline's service score is the percent of its territory's would-be travellers it carried, times the percent of its territory's airports it serves, divided by its annual cost in $ millions; it is shown beside profit. HOW_IT_WORKS 13.

## Settings

Every number above is a setting in data/config.json and can be changed for a new game. The Settings page shows every setting with its explanation, and the Game Admin may change any of them for the game in progress (except those that belong to its start) or for new games (HOW_IT_WORKS 10.10). A saved game can be loaded with the settings now in data/config.json; only the dates, home base, starting cash and players stay as saved. The main ones:

| Setting | Block | Value | Controls |
| --- | --- | --- | --- |
| GravityConstant | Demand | 5.5 | Size of all markets |
| BorderFactors | Demand | on | Border and ocean factors by traffic flow |
| WaitingDays | Demand | 7 | Longest wait for the next flight, in days, the day of the flight counted (1: no waiting) |
| WaitCostPerHour | Demand | 0.02 | Cost of waiting, share of Pref per hour: of the travellers who would wait w days, e^(−24 × 0.02 × w) fly |
| SameDayRebooking | Demand | on | Turned-away travellers take free seats on the pair's later nonstop flights that day |
| IncomeElasticity | Demand | 1.5 | How much more rich cities fly |
| TravelTrend | Demand | 0.025 | Yearly growth in flying |
| DistanceDecayMiles | Demand | 4000 | How fast demand falls with distance |
| ShortHaulMiles | Demand | 250 | Below this, trains and cars take traffic |
| ShortHaulPower | Demand | 2 | How fast demand falls below ShortHaulMiles: (d/ShortHaulMiles)^power; 1 in saves before build 104 |
| FareBase, FarePerMile | Demand | 5.0, 0.04 | Reference economy fare, 1946 $ |
| FareIncomeElasticity | Demand | 0.3 | Higher fares in richer cities |
| FareRealTrend | Demand | −0.012 | Yearly real change in fares |
| FirstClassShare, FirstClassFareMultiple | Demand | 0.06, 2.2 | First-class market size and fare |
| CargoShare, CargoFareMultiple | Demand | 0.15, 0.6 | Cargo market size and rate |
| PriceSensitivity | Demand | 0.10 | How sharply passengers switch airlines on price |
| FrequencyExponent | Demand | 1.3 | How strongly more flights win passengers (1 = in proportion) |
| ActivityEffect | Demand | 0.03 | Pull of busy airports |
| VariableCostPerUnit | Demand | 1.50 | Handling cost per passenger |
| MaxFareFactor, DeregulationYear | FareRegulation | 1.5, 1978 | Fare cap and when it ends |
| Strength | OtherAirlines | 0.5 | Other Airlines' seats as a share of history (0: none) |
| LoadFactor | OtherAirlines | 0.6 | Historic load factor: Other Airlines' seats = its travellers ÷ this |
| Response | OtherAirlines | market | After deregulation: follow the market, or history |
| MaxLegs | Connections | 4 | Longest through or connecting trip, in legs |
| MaxJourneyHours | Connections | 48 | Longest trip allowed |
| TimeCostPerHour | Connections | 0.02 | Penalty per extra hour, share of Pref |
| MinConnectHours, MaxConnectHours | Connections | 1, 48 | Window to change planes |
| SeatValuesFromYear | Connections | 1978 | First come, first served before; seat values from this year |
| SeatValueRule | Connections | local | How seat values count local demand: "local" (the airline's own legs, as an estimate does; build 101) or "average" (before build 101) |
| NetworkInEstimates | Connections | true | Route estimates keep the seats connecting passengers took on the route last month (build 101) |
| RivalsInEstimates | Connections | true | Route estimates meet the other airlines' connecting tickets (build 101) |
| OverflowInEstimates | Connections | true | Once the market rule is complete, route estimates follow Other Airlines' GiveWay and count the travellers its full flights turn away (build 102) |
| MaxCircuity | Connections | 1.5 | Longest detour for through and connecting tickets: miles flown ÷ nonstop miles |
| HorizonMonths | Pricing | 3 | Optimizer look-ahead when the airline has no optimization schedule |
| MinFactor, MaxFactor | Pricing | 0.2, 6.0 | Optimizer's price range, × Pref |
| TurnaroundHours, TaxiHours | Aircraft | 3.0, 0.25 | Ground time per stop, taxi per leg |
| IndirectCostFactor | Aircraft | 0.7 | Overhead on flying costs |
| MonthlyFixedCostFraction | Aircraft | 0.005 | Monthly ownership cost |
| Aging | Aircraft | on; 0.45, rates 17.6% / 3.5% / 0.7% from ages 0 / 6 / 12, reference age by type (1965 fleet age) | Maintenance rising with the aircraft's age (Costs) |
| USRealGrowth | Economy | 0.02 | Yearly real income growth after the data end |
| GrowthHalfLifeYears | Economy | 15 | After 2035, years for a city's growth to halve |
| CyclePersistence, CycleShock | Economy | 0.95, 0.01 | Regional business cycles |
| GraceMonths | Bankruptcy | 3 | Months with cash below zero before bankruptcy; also the months the order warning counts |
| MaxFleetSize | (top level) | 100 | Aircraft per airline, orders counted |
| UsedAircraft | (top level) | on, 12 | Sold aircraft are offered by the bank for this many months (On, Months) |
| CloseIdle | (top level) | on, 12 | A computer airline with no aircraft and no growth for this many months is closed (On, Months) |
| RandomSeed | (top level) | 12345 | The seed of a new game when the Game page's choice is Specified |
| WorldShuffle | (top level) | off | off, region or world: deal airports' population and income series among the airports of their region or of the world |
| WorldSeed | (top level) | 1 | Seed of the shuffled world |
| WorldFixed | (top level) | CIS, AWK, SYA, YQX, GOH | Airports that keep their own numbers in a shuffled world (the fuel stops) |

The AI block's ReserveFractionOfMonthlyCost and OrderCapFraction are not read: the computers' presets carry their values (Reserve months=0.15 and Spend per\_aircraft=0.5 in the Simple policy).
