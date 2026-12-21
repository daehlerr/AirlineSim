"""policy.py -- standing orders that play parts of an airline (build 35: phases 1 and 2 of the policy design; build 39:
phase 3, with policyrights.py, policyfleet.py and routeplan.py).

A policy is a short list of standing orders, each with a mode:
  off      the order does nothing;
  suggest  the order proposes what it would do in the airline's "Waiting for you" list, and waits for OK or Dismiss;
  act      the order does it, through the same queued actions a player uses, and records why.
Every action or proposal writes one entry to the airline's decision log (date, order, mode, subject, action, result,
reason and the runners-up), and the game message it sends links to that entry ("Why?").

The orders, in priority order (ORDERS below has each one's help text and settings):
  Landing rights (policyrights.py, at the airline's turn in the draft on the 1st): Buy these first, Gateways, Expand
             by range.
  Fleet (build 46, to-do 107: one order for each buying decision, all in policyfleet.py): Reserve (cash kept back from
             aircraft purchases), Spend (how much of the spare cash, on which days), Mix (short-haul and long-haul shares
             of purchases; trade-ins at the fleet limit), Choose (which type), Trim losers (move, then sell, aircraft that
             keep losing money), Replace with a newer type.
  Routes, every day after the day's flights and before the day's queued actions:
  RouteIdle  each idle aircraft joins the own route or new route (two airports, or with MaxStops above 2 a line flown out
             and back) where it adds most profit; when a better one lies elsewhere it can fly there first on a
             repositioning flight (as many legs as it needs, selling tickets to its stops; routeplan.Tree) and switch on
             landing.
  Rebalance  on the 1st: aircraft move off routes with more of them than their best share, when the gain beats the loss.
  ImproveRoutes  on the 1st: one change to a route (add, drop or swap a stop) when clearly better.
  (Reprice, which re-priced a route whenever its aircraft changed in number, was dropped in build 72: the Months column
  of the Players table now re-prices a route whenever its aircraft change in number or type; reprice_on_change below.)
  RouteStudy buys a route study on the 1st of a month when the latest is EveryMonths old (Route advice off); every
             policy tries the profitable pairs of its airline's route studies first.
  Spacing    turns on even spacing once a route has MinAircraft aircraft (once per route, so a route you untick stays so).

A policy is data: it is kept in the player record (saved with the game), and it can be written as a text file:
  name = My policy
  WestCoast = (LAX, SFO)
  BuyFirst act list=(NYC, WAS, Alert), ((WestCoast))
  Spend act share=1 days=1
  RouteIdle act ferry=on ferry_margin=0.2 min_profit=0
Lines starting with # are comments. Order and setting names ignore case, spaces and underscores. A line without a mode
acts (build 41). Build 46 (Richard: everything well-defined at all times): a policy typed or loaded on the Policy page
must name every order, each in one place (outside the if blocks, or in every branch of one block, every block with an
else); policytext.check offers the missing lines, marked "# added", for the player to check and accept with OK. An
order left out of a policy saved before an order existed is added, off. Old buying orders (Cash floor, Fleet mix, Buy
mix, Order aircraft) are converted once (policytext.convert_old).
A line Name = (A, B) defines a group of airports; Buy also may have several lines, each its own list.
Built-in presets are below; presets a player saves go to the game's own "policies" folder.

Build 41 (to-do 72): orders can depend on conditions, in blocks nested as deep as you like:
  if (fleet_with_orders < 12) then
      Mix act short=100 long=0 wait=off
  else if <condition> then
      Mix act short=30 long=70
  else
      Mix act short=20 long=80
  end if
A condition compares the numbers in VARIABLES (and date with a month or a day) with numbers, joined by and, or, not and
parentheses. The blocks are kept as written (pol["Blocks"]). At the start of each day's run choose_branches picks the
branch of each block that holds and keeps its lines in the player record (PolicyBranches, so saves and every order agree);
policy_of applies them to the policy as written (policy_base): a branch's line changes that order's mode and the settings
it names. A change of branch is logged and told.

Human airlines start with the "Off" preset and computer airlines with "Classic" (build 72: "Route idle"; the computers' own routing since
build 35). Policies see only what a player can see in the game.
"""
import os
import re

from .state import S, ROOT
from .util import (current_day, current_date, current_year, distance, player_ids, player_name, active_player_q, computer_q,
                   log_message, fmt_money, date_string, civil_from_days, days_from_civil, next_number, with_route_airports)
from . import data as D
from . import actions as A
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

MODES = ("off", "suggest", "act")
MODE_LABELS = {"off": "Off", "suggest": "Suggest", "act": "Act"}

# in priority order: an order higher in the list goes first. A setting's default fixes its kind: on/off, a whole number, a
# number, or text (build 39: lists of airports, dates, types)
ORDERS = [
    # ---- landing rights (build 39, policy phase 3): bought at the airline's turn in the monthly draft, one per month ----
    {"Key": "BuyFirst", "Title": "Buy these first", "Area": "Rights",
     "Help": "Buys one airport per month from your list, at your turn in the draft on the 1st. Each entry is a choice of airports "
             "in order, (NYC, WAS): it buys the first one you do not hold that is free. ((A, B, C)) buys every one of them before "
             "moving on. Add Alert to an entry, (NYC, WAS, Alert), to stop the clock and ask you the first time none can be "
             "bought (afterwards the entry passes the month on); AlertAlways asks every month it is stuck. A name "
             "defined on a line of its own, WestCoast = (LAX, SFO), stands for its airports.",
     "Settings": [("List", "", "the entries, for example (NYC, WAS, Alert), (DFW, CHI), ((WestCoast))"),
                  ("AskWhenDone", False, "stop the clock and ask you once when the list can buy nothing more: every entry is done "
                                  "or its airports are full (otherwise the next rights order takes over)")]},
    {"Key": "Gateways", "Title": "Gateways", "Area": "Rights",
     "Help": "Buys the stepping stones of long-haul routes in chain order, as soon as the draft allows and before your aircraft can "
             "reach them: each airport has room for only two airlines. A full airport is reported and passed over.",
     "Settings": [("Chains", "", "chains in order, each in double parentheses, for example ((SFO, HNL, AWK, GUM)), ((GOH, PDL))"),
                  ("From", "", "first month to buy in, as 1947-06 (empty: at once)")]},
    # build 44 (to-do 94): more lists added during play, each its own list, without changing the lines before them
    {"Key": "BuyAlso", "Title": "Buy also", "Area": "Rights", "Rules": True,
     "Help": "More lists of airports, one a line, that you can add at the end of the policy as the game goes on without "
             "changing Buy these first or each other. Each works like Buy these first (entries, ((buy all)), Alert, "
             "ask_when_done) and keeps its own progress. They come after Buy these first and Gateways, in the order you wrote "
             "them: a later list buys only in a month when the ones before it can buy nothing. Still one airport per month in all.",
     "Settings": [("List", "", "the entries, for example (New Orleans, HOU), ((Lakes))"),
                  ("AskWhenDone", False, "stop the clock and ask you once when this list can buy nothing more")]},
    {"Key": "ExpandByRange", "Title": "Expand by range", "Area": "Rights",
     "Help": "Buys the airport, within reach of one you hold, whose best new route promises the most profit per month (less a "
             "twelfth of its price). Reach is your longest range: aircraft you own or have on order.",
     "Settings": [("MinShare", 0.0, "nearest, as a share of that range (0.75 = only airports at least 75% of the range away)"),
                  ("MaxShare", 1.0, "furthest, as a share of that range"),
                  ("MaxPrice", 0.0, "dearest landing rights it buys (0 = no limit)"),
                  # build 47 (to-do 105): the settings the computers' own choice needs (the Computer preset)
                  ("Estimate", "projected", "projected: the game's route projection; quick: the computers' quick estimate (one "
                                            "aircraft flying the pair out and back, with your default cabin)"),
                  ("Reach", "fleet", "types judged: fleet (owned or on order) or affordable (owned, plus the types on sale that "
                                     "the cash above the Reserve could still buy after paying for the rights) or any "
                                     "(every free airport, however far; MinShare, MaxShare and FromHome do not "
                                     "apply)"),
                  ("FromHome", True, "on: a type counts for an airport only where an aircraft of it can get there from the home "
                                     "base through your airports; off: wherever its range covers the pair"),
                  ("WithinReserve", False, "on: buys only landing rights that the cash above the Reserve covers"),
                  ("MaxAirports", 0, "buy no airport while this many are usable (rights in force; ones still waiting do not count) (0: no limit)"),
                  ("PerAircraft", 0.0, "with MaxAirports: this many more for each aircraft owned (max_airports=2 "
                                       "per_aircraft=2: 2 + 2 per aircraft). No effect when max_airports=0, since "
                                       "that means no limit"),
                  # build 48 (to-dos 114, 116)
                  ("PreferUsable", True, "on: airports within reach of one whose landing rights you can use now come before "
                                         "those near only rights bought but not yet usable"),
                  ("Rank", "profit", "profit: the best new route less a twelfth of the price; population: the largest city; "
                                     "market: population times income per head to the power 1.5 (as demand is made); coverage: most "
                                     "people per dollar: population over the rights price plus 24 months of the best "
                                     "route's loss; hub: the best-connected airport at the airline's reach, by the "
                                     "markets within one leg of it and of them (methods.py); hub_profit: profit times 0.5 to 1 by how well connected"),
                  ("Regions", "any", "where it looks: any, home (the home base's region) or regions such as NorthAmerica, "
                                     "WesternEurope"),
                  # build 48 (to-do 117)
                  ("AskWhenNone", "once", "when no landing-rights order finds an airport in a month: once stops the clock "
                                          "and asks the first time in the game, then sends a message each month; never "
                                          "only sends the message; always stops the clock and asks every month"),
                  # build 54 (to-do 135, Richard): with reach=any, how many airports out of reach it may hold, and bridges
                  # build 58 (to-do 170, Richard): worded so that 0 and any cannot be misread as in MaxAirports
                  ("Far", "any", "how many airports you may hold that your aircraft cannot reach yet (any: as many as "
                                 "you like; 0: none). Counts only with reach=any. Cannot reach means none of your types, "
                                 "owned or on order, gets there from the home base; with that many held it buys no more "
                                 "out of reach until one comes within reach"),
                  ("Bridge", False, "on: while you hold an airport none of your types can reach, buy first the airport "
                                    "that brings it within reach (the largest such), else the one that gets closest to it"),
                  # Richard 19 Nov 2026: gas stops for the types the airline flies or can afford
                  ("GasStops", 0, "0: off; N: in a month when no airport within reach pays back its rights within 24 months, buy a gas stop: an airport that, with at most N-1 more, lets the type that would "
                                  "serve a held airport outside your home region best for its price (owned, on order or, "
                                  "reach=affordable, one you could buy) reach it from the home base (Gander lets a DC-4 "
                                  "fly New York to London)")]},
    # build 47 (to-do 105): the computers' auction bids as an order
    {"Key": "Auctions", "Title": "Auctions", "Area": "Rights",
     "Help": "Bids for landing rights the bank auctions (a bankrupt airline's slots): up to the rights price times InReach at "
             "an airport within reach of one you hold, times OutOfReach elsewhere, never more than the cash above the Reserve; "
             "it passes when that is not above the bank's bid. Reach is the longest range of the types you own or could buy now. "
             "Suggest proposes the bid; OK places it.",
     "Settings": [("InReach", 1.0, "bid up to this share of the rights price at an airport within reach"),
                  ("OutOfReach", 0.3, "bid up to this share of the rights price elsewhere"),
                  ("Every", 0, "0: every day; N: every N days, at the airline's turn after every airline's daily orders")]},
    # federation stage F1: trades of landing rights between airlines (cases.py does the work, between days)
    {"Key": "TradeRights", "Title": "Trade_rights", "Area": "Rights",
     "Help": "Deals in landing rights with other airlines (the Deals page; needs the Post Office on). Every Every days (once per year) it "
             "looks for an airport where every slot is taken and that would be worth more to this airline than, by its estimate, "
             "to an airline that holds rights there: it ranks them by the market each would open (the travel between the "
             "airport and the airports it can already use, within its aircraft's reach), values the Consider first in full and opens a case for the one with "
             "most room, offering to buy (with Swap on, and too little cash, offering instead one of its own airports that "
             "it flies no route through, with a balance in cash). It answers the offers made to it: accepts, counters, or "
             "rejects by its own valuation; with Bids on it answers a first offer that is within its reserve by opening a "
             "sale by bids when another airline could buy too. It bids in other airlines' sales by bids. Suggest tells you "
             "what it would offer or answer and leaves the Deals page to you; Act does it.",
     "Settings": [("Every", 365, "days between its searches for an airport to buy, counted from the game's first day (365: once per year)"),
                  ("Consider", 3, "airports valued in full at each search"),
                  ("MaxOpen", 1, "cases it has opened itself that may be open at once"),
                  ("RetryMonths", 12, "months before it offers again for rights its offer failed to buy"),
                  ("Bids", True, "on: answer a first offer within its reserve by opening a sale by bids when another airline could buy"),
                  ("Swap", True, "on: offer an airport it does not use in exchange when it has too little cash")]},
    # ---- fleet (build 46, to-do 107: one order and one setting for each buying decision) ----
    {"Key": "Reserve", "Title": "Reserve", "Area": "Fleet",
     "Help": "Cash always kept back from the aircraft purchases and refits the policy makes: the amount plus this many months "
             "of last month's operating costs, plus CashShare of cash (with Largest, the largest of the three instead of their "
             "sum). Landing rights are never held back by it (a gateway is never delayed), unless Expand by range or Auctions "
             "says so. Suggest works as Act here. Income tax (taxes on): the tax owed is always kept back from what the policy "
             "spends, and with HoldTax (on by default) so is the tax building up on this month's income, which is owed only at "
             "the month's end: without it the policy spends that money during the month, and on the 1st the airline is short by "
             "it (no landing rights bought within the Reserve, a quarterly tax payment that bounces and costs 2%). Turning it "
             "off asks you to confirm. HoldTax acts even when the Reserve is off.",
     "Settings": [("Amount", 25000.0, "dollars always kept"),
                  ("Months", 0.5, "plus this many months of last month's operating costs"),
                  # build 47 (to-do 105): the computers' reserve
                  ("CashShare", 0.0, "plus this share of cash (0.2 = a fifth)"),
                  ("Largest", False, "on: the largest of the three parts instead of their sum"),
                  ("PriceLevel", False, "on: Amount is in 1946 dollars and grows with prices"),
                  # build 56 (to-do 157, Richard): the tax hold-back of build 55 (to-do 143) as a setting, on by default
                  ("HoldTax", True, "on (the default): also keep back the income tax building up this month, not only the tax "
                                    "owed; off (asks you to confirm) spends it until the month's end")]},
    {"Key": "Spend", "Title": "Spend", "Area": "Fleet",
     "Help": "On the days listed, orders aircraft while cash above the reserve allows, up to Share of that spare cash. Mix "
             "decides the kind and Choose the type. The fleet limit counts orders.",
     "Settings": [("Share", 1.0, "share of the spare cash (cash above the reserve) an order day may spend: 1 = as many "
                                 "aircraft as cash allows, 0.5 = half of it"),
                  ("Days", "1", "days of the month it orders on, as 1,15 (empty: every day)"),
                  ("MaxOnOrder", 0, "most aircraft on order at once, trade-ins by Replace and Mix not counted (0: no limit)"),
                  ("PerAircraft", 0.0, "with MaxOnOrder: this many more for each aircraft owned (1 + half the fleet: "
                                       "max_on_order=1 per_aircraft=0.5). No effect when max_on_order=0, since "
                                       "that means no limit"),
                  # build 47 (to-do 105): the computers' buying
                  ("Every", 0, "0: on Days; N: every N days instead, at the airline's turn after every airline's daily orders"),
                  ("PerDay", 0, "most aircraft ordered in a day, orders already placed today counted (0: no limit)"),
                  ("SkipAfterLoss", False, "order nothing while the airline as a whole lost money last month")]},
    {"Key": "Mix", "Title": "Mix", "Area": "Fleet",
     "Help": "The share of purchases short haul and long haul (each type's role is in data/aircraft.json), counted from when "
             "the shares took effect: each purchase goes to the kind furthest behind its share. At the fleet limit the fleet "
             "itself (orders counted) is brought to the shares: when a kind is below its share and there is no free place, "
             "the weakest aircraft of the other kind is traded in for it (sold when the new one arrives).",
     "Settings": [("Short", 50.0, "percent of purchases short haul (0: never short haul)"),
                  ("Long", 50.0, "percent of purchases long haul; Short and Long add up to 100"),
                  ("Wait", True, "on: when the kind due cannot be paid for yet, save up for it and buy nothing else; off: buy "
                                 "the other kind and owe the turn"),
                  ("MaxTradedPerMonth", 0, "at the fleet limit: most aircraft traded in a month to reach the shares (0: no limit)")]},
    {"Key": "Choose", "Title": "Choose", "Area": "Fleet",
     "Help": "Picks the type of the kind due: the type with the best profit per month (where it would fly, on a route it can "
             "reach from where it is delivered) less its price divided by PaybackMonths. A short payback favours cheap "
             "aircraft, a long one big aircraft (999: the most profit per month whatever the price).",
     "Settings": [("PaybackMonths", 60.0, "months in which an aircraft should pay for itself"),
                  ("Types", "all", "types it may buy, as DC-4, DC-6 (all: every type on sale)"),
                  ("MinProfit", 0.0, "least profit per month one more aircraft must add (any: buy even at an estimated loss; "
                                     "the aircraft waits parked until a route pays)"),
                  # build 47 (to-do 111, 105)
                  ("CountWait", True, "count the months waiting for delivery as months that earn nothing"),
                  ("Estimate", "projected", "projected: the game's route projection, where one more aircraft adds most; quick: "
                                            "the computers' quick estimate for every pair of your airports the type can fly, "
                                            "each pair a choice of its own, less a repositioning flight from the home base"),
                  ("AffordableOnly", False, "on: choose only among types the cash Spend may use can pay for now (off: wait "
                                            "for the best type)"),
                  ("MustPayBack", False, "on: buy only what pays for itself within PaybackMonths (a score above 0)"),
                  ("HeedWarning", False, "on: pass over a choice the order warning would flag and take the next best"),
                  # build 52 (to-do 118)
                  ("Share", 0.0, "weight of revenue beside profit, 0 to 1 (0: profit alone). With share=0.2 a route is "
                                 "worth its profit plus a fifth of its revenue when aircraft are bought, placed and judged "
                                 "(Choose, Route every idle aircraft, Improve routes, Trim losers), so the airline adds "
                                 "departures where they win travellers even at a small loss, as airlines did to win market share"),
                  ("AtLimit", "off", "at the fleet limit: off stops buying; trade_in trades in the weakest aircraft (idle "
                                     "first, then the least worth a month over the last three months) when what the type it "
                                     "picks earns beyond it pays the new price, less the old one's sale value, within "
                                     "PaybackMonths; one per day; the old one is sold when the new one arrives")]},
    {"Key": "TrimLosers", "Title": "Trim losers", "Area": "Fleet",
     "Help": "On the 1st: judges each aircraft only on the route it flies now, from SettleMonths after it joined it, counting "
             "the connecting passengers the route brings to your other flights (only those in seats the onward flights "
             "would otherwise not have sold). After MoveAfter losing months it is moved "
             "(that route is barred to it for a month and Route every idle aircraft places it); after SellAfter losing months "
             "in a row on its next route it is sold. With SellWhenShort, when cash is below the reserve, the worst loser (or "
             "an idle aircraft) is sold.",
     "Settings": [("SettleMonths", 2, "months after the month it joined a route before an aircraft is judged on it (joined in "
                                      "January, settle_months=2: judged from March)"),
                  ("MoveAfter", 1, "losing months on its route before it is moved (0: never moved, sold after SellAfter)"),
                  ("SellAfter", 2, "losing months in a row on its next route before it is sold"),
                  ("SellWhenShort", True, "sell the worst loser, or an idle aircraft, when cash is below the reserve"),
                  # build 47 (to-do 105): the computers' monthly review
                  ("Every", 0, "0: on the 1st; N: at the first of its turns each month, a turn every N days after every "
                               "airline's daily orders"),
                  ("Judge", "route", "route: each aircraft on its current route; aircraft: each aircraft's whole result a "
                                     "month, wherever it flew (moved after MoveAfter losing months in a row, sold after SellAfter)"),
                  ("Connecting", True, "count the connecting passengers a route brings to your other flights"),
                  # build 58 (Richard 5 Nov): two switches replace DeleteEmptyRoutes (still read: RENAMED); a route made by
                  # hand is never moved off, sold from or deleted unless you say so, and a losing one is only flagged.
                  # To-do 533 (Richard 8 Dec 2026): the policy may take aircraft off routes made by hand and delete them
                  # once empty, as its own; a route's Keep last switch keeps its last aircraft (and the route)
                  ("DeleteEmptyAutoCreatedRoutes", True, "delete routes the policy made that no aircraft flies or is on its "
                                                         "way to"),
                  ("DeleteEmptyHandCreatedRoutes", True, "also delete routes you made by hand that no aircraft flies or is "
                                                          "on its way to")]},
    {"Key": "Replace", "Title": "Replace with a newer type", "Area": "Fleet",
     "Help": "Once a month: where a newer type on sale would earn enough more on a route to pay for the change, orders it; on "
             "delivery each new aircraft takes the place of the route's oldest aircraft of the older type, which is sold. A route "
             "moving to a bigger type may need fewer of it (RightSize); at the fleet limit the weakest routes can be closed to "
             "make room for better ones (CloseRoutes).",
     "Settings": [("PaybackMonths", 36, "the extra profit must pay the new aircraft's price, less the old one's sale value, within this many months"),
                  ("MaxAircraftReplacedPerMonth", 0, "most aircraft replaced per month: new aircraft ordered for replacements (0: no limit)"),
                  ("SameRole", False, "replace only with a newer type of the same role (short haul or long haul)"),
                  ("RightSize", True, "a route that changes to a bigger type gets only as many of it as carry as many passengers "
                                      "as today; its other aircraft are sold once the new ones have arrived"),
                  ("CloseRoutes", False, "at the fleet limit, close your weakest routes (least profit per aircraft, counting the "
                                         "connecting passengers they bring to your other flights) whose aircraft a newer type "
                                         "can replace, and trade them in for the newer type that earns most elsewhere"),
                  ("MinShortRoutes", 0, "with CloseRoutes: never fewer short-haul routes than this"),
                  ("MinLongRoutes", 0, "with CloseRoutes: never fewer long-haul routes than this"),
                  # build 52 (to-do 119, Richard)
                  # build 54 (to-do 130, Richard): "life" = one year before the type's useful life ends
                  ("MaxAge", "life", "an aircraft this many years old gets a replacement on order (a trade-in, allowed over "
                                     "the fleet limit); it keeps flying until the new one arrives, then is sold. Works even "
                                     "when Replace is off. life: one year before its type's useful life ends (DC-3 29; "
                                     "DC-4, DC-6, Viscount, Electra 19; jets 24; taxes on or off); a "
                                     "number: that many years for every type; 0: never")]},
    # build 60 (Richard, 6 Nov 2026, answer to Q4: explicit in every airline's policy)
    {"Key": "Rescue", "Title": "Rescue when cash is below zero", "Area": "Fleet",
     "Help": "Each day that cash is below zero: cancels aircraft orders, newest first, then sells the aircraft that lost "
             "most last month (an idle one counts as losing its costs), until the refunds and sale values cover the "
             "shortfall. Each step is in the decision log. (Three months below zero is bankruptcy: everything is seized.) "
             "Suggest only writes what it would do in the decision log.",
     "Settings": [("CancelOrders", "newest_first", "newest_first: cancel orders not yet delivered, newest first, for their "
                                                   "refunds; off: keep them"),
                  ("Sell", "most_losing", "most_losing: then sell aircraft, the one that lost most last month first; off: "
                                          "sell none")]},
    # ---- routes ----
    {"Key": "RouteIdle", "Title": "Route every idle aircraft", "Area": "Routes",
     "Help": "Each idle aircraft joins the route, or opens the new route, where it adds most to monthly profit. With repositioning "
             "on, it may first fly to a better route elsewhere (as many legs as it needs, selling tickets to the stops on the way) "
             "and switch there. With more than 2 stops it also builds lines such as BOS-CHI-DFW-DEN-LAX, flown out and back.",
     "Settings": [("Ferry", True, "repositioning flights: fly to a better route elsewhere first"),
                  ("FerryMargin", 0.2, "a route elsewhere must beat the best one where the aircraft stands by this share (0.2 = 20%) after the flight's cost and the days it takes"),
                  ("MinProfit", 0.0, "leave the aircraft idle unless it adds more than this per month"),
                  ("MaxStops", 2, "most stops of a new route it builds: 2 = two-airport routes only, up to 5 (a line out and back)"),
                  ("Express", False, "new lines of 3 or more stops are express routes (end-to-end passengers get seats first)"),
                  ("Budget", 1500, "most route projections the line search makes on one day (it keeps the best found)")]},
    # build 58 (to-do 174, Richard): cities the airline must serve, whatever their routes earn
    {"Key": "Serve", "Title": "Serve these cities", "Area": "Routes",
     "Help": "Keeps at least one of your aircraft on a route to each city listed. When no aircraft flies to a served city, "
             "an aircraft will be placed on a route serving that city once landing rights are available to reach it (Serve "
             "buys no landing rights: Buy these first, Gateways or Expand by range buy them). The aircraft is an idle one, or "
             "with take=any the one whose route loses least by its going. The route runs from one of your airports through "
             "your airports to the city, each leg within the aircraft's range, flown out and back (from=best: the line with "
             "the best estimate). Trim losers, Rebalance and Improve routes leave the last aircraft serving a listed city "
             "where it is. When no aircraft you have or have ordered can reach the city (a DC-3 cannot cross the Atlantic), "
             "it orders the cheapest type on sale that can (buy=on; with types= only those types). Each month the decision "
             "log says what each city's route made.",
     "Settings": [("Cities", "", "the cities, for example (LON, TYO): airport codes or names, and group names"),
                  ("Take", "idle", "idle: only an idle aircraft is put on a city's route; any: an idle one first, else one "
                                   "taken off another route"),
                  ("From", "best", "best: the line with the best estimate among lines from each of your usable airports "
                                   "(less the cost of flying the aircraft there); home: the route starts at your home base "
                                   "when its range allows, else at the nearest of your airports; nearest: always at the nearest"),
                  ("Buy", True, "on: when none of your aircraft, on order or flying, has the range to reach the city through "
                                "your airports, order the cheapest type on sale that does (cash above the reserve allowing)"),
                  # build 59 (Richard's answer D, 6 Nov)
                  ("Types", "all", "all: any type; or the types Serve may put on a city's route or buy for it, such as "
                                   "types=DC-4, DC-6 (it buys the cheapest of them that reaches the city)"),
                  # build 58a (Richard 5 Nov, money guard option c: both)
                  ("MaxLoss", "any", "any: serve the city whatever its route loses; an amount: put an aircraft on a city's "
                                     "route only when its estimate loses less than this per month, and pause the city for "
                                     "six months when its routes lost more than this in a month (once settled: settle_months)"),
                  # build 59 (item 5): a route's opening month carries its start-up costs
                  ("SettleMonths", 1, "months after the month a city's route began before max_loss judges it (began in "
                                      "January, settle_months=1: judged on February's result, on 1 March)"),
                  ("StopBelowReserve", True, "on: while cash is below the Reserve, put no aircraft on a city's route, order "
                                             "none for it, and no longer keep the last aircraft serving it in place"),
                  # build 75j (to-do 410, Richard 16 Nov)
                  ("StopWhileLosing", True, "on: while the airline as a whole lost money over its last three months with "
                                            "flights, open no route to a city and add no extra stop to a route when the "
                                            "estimate says it loses money, whatever max_loss says; Serve goes on as usual "
                                            "once the airline makes money again"),
                  # build 62 (to-do 200, Richard): milk runs
                  ("Extend", False, "on (milk runs): before an aircraft is put on a new route to a city, or one is ordered "
                                    "for it, try adding the city as an extra stop of one of your nearby routes; done when "
                                    "that costs less per month than the new route would lose (or no aircraft could go)"),
                  ("OrderWhenPays", False, "on: when no idle aircraft can serve the city, order the cheapest type on sale "
                                           "that reaches it if its new route there is estimated to pay a month's ownership "
                                           "(one order at a time for each city, cash above the reserve allowing)")]},
    # build 62 (to-do 200, Richard): the Coverage policy's guard, in place of Trim losers
    {"Key": "ProfitGuard", "Title": "Profit guard", "Area": "Routes",
     "Help": "On the 1st of each month: while the airline's profit over the last months is below min_profit, the losing "
             "route that costs most per person only it serves loses one aircraft when two or more fly it (the one that joined it "
             "last, kept off it for six months); a route flown by one aircraft is dropped: its aircraft are taken off (Route every idle "
             "aircraft finds them a better route, and keeps them off this one for a month) and Serve leaves the airports "
             "only it served alone for six months. Routes that made money last month are never dropped. Meant for the "
             "Coverage policy, which serves as many people as it can and lets profitable routes pay for the others.",
     "Settings": [("Months", 12, "the months whose profit is added up (fewer early in a game, but at least 3 finished months)"),
                  ("MinProfit", 0.0, "drop a route only while the profit of those months is below this"),
                  ("MaxDrops", 1, "most routes dropped on one 1st of the month"),
                  ("SettleMonths", 2, "a route is judged only from this many whole months after it began")]},
    {"Key": "Rebalance", "Title": "Rebalance aircraft", "Area": "Routes",
     "Help": "On the 1st of each month: an aircraft on a route with more of your aircraft than its best share (the outlook's "
             "yellow or red rows) moves to where it adds more, flying there if it must, when the gain beats what the route loses "
             "by the margin and it has stayed long enough.",
     "Settings": [("Margin", 0.2, "the gain elsewhere must beat what its route loses by this share"),
                  ("MinStayDays", 60, "days an aircraft stays on a route before it may be moved"),
                  ("MaxMoves", 3, "most aircraft moved in a month")]},
    {"Key": "ImproveRoutes", "Title": "Improve routes", "Area": "Routes",
     "Help": "On the 1st of each month (once the airline's fleet is at its limit, the 1st of January, April, July and "
             "October): tries one change to each route (add, drop or swap a stop). A clearly better route is "
             "created, the aircraft move to it, and the old one is deleted once empty.",
     "Settings": [("Margin", 0.1, "the changed route must beat the route as it is by this share"),
                  # to-do 533 (Richard 8 Dec 2026): every route may be changed, whoever made it, unless its Keep last
                  # switch is on (it keeps the route's structure, its stops too); AllRoutes is gone (OBSOLETE)
                  ("MinStayDays", 90, "days a route is kept before it may be changed")]},
    {"Key": "RouteStudy", "Title": "Buy route studies", "Area": "Routes",
     "Help": "On the 1st of a month, with Route advice off, buys a route study (Reports, Routes considered) when the "
             "airline's latest one is EveryMonths months old or it has none, it holds landing rights at MinAirports "
             "airports or more, and the study costs no more than MaxShare of the cash above the Reserve. Every policy "
             "tries the pairs a route study found profitable, whoever bought it; Spend weighs them for new aircraft, and Mix "
             "lets a turn go by for a kind the latest study found no paying route for; this order only buys them.",
     "Settings": [("EveryMonths", 12, "months between route studies"),
                  ("MinAirports", 3, "airports with landing rights before the first route study is bought"),
                  ("MaxShare", 0.1, "most of the cash above the Reserve a route study can cost")]},
    {"Key": "Spacing", "Title": "Space aircraft evenly", "Area": "Routes",
     "Help": "Turns on even spacing on a route once it has MinAircraft aircraft. It does this once per route, so a route "
             "you untick afterwards stays unticked.",
     "Settings": [("MinAircraft", 2, "aircraft on the route before spacing is turned on")]},
]
# build 46 (to-do 107): the buying orders of builds 39-45, kept only to read old policies (convert_old)
OLD_ORDERS = [
    {"Key": "CashFloor", "Title": "Cash floor", "Area": "Fleet",
     "Help": "Guards every purchase the policy makes: nothing is bought that would take cash, less what is already committed "
             "today, below the floor. Suggest works as Act here.",
     "Settings": [("Amount", 25000.0, "dollars always kept"),
                  ("Months", 0.5, "plus this many months of last month's operating costs (build 43: 0.5; it was 2, which in test games held back most of the cash an airline could have used to grow)")]},
    # build 41 (to-do 72): the player's mix of short-haul and long-haul aircraft
    {"Key": "FleetMix", "Title": "Fleet mix", "Area": "Fleet",
     "Help": "The share of your fleet, aircraft on order counted, that is short haul and long haul (each type's role is in "
             "data/aircraft.json). Order aircraft then orders only the role furthest below its share, and nothing is sold to "
             "reach it. Do not buy short haul / long haul stops one role. When the fleet limit leaves no room to reach the shares, "
             "it asks you once whether to keep the fleet as it is or sell the other role down gradually. Suggest works as Act, "
             "except that a sell-down order is proposed.",
     "Settings": [("Short", 0.0, "percent of the fleet short haul (Short and Long both 0: no shares)"),
                  ("Long", 0.0, "percent of the fleet long haul; Short and Long add up to 100"),
                  ("NoShort", False, "buy no short-haul aircraft (the statement do_not_buy_short_haul)"),
                  ("NoLong", False, "buy no long-haul aircraft (the statement do_not_buy_long_haul)"),
                  ("OverShare", "ask", "when the fleet limit leaves no room to reach the shares: ask, keep or sell_down"),
                  ("MaxSoldPerMonth", 2, "with sell_down: most aircraft of the role above its share replaced a month, each sold "
                                         "only when the new aircraft that takes its place arrives")]},
    # build 42: the mix of the aircraft Order aircraft buys from now on (not of the fleet already owned)
    {"Key": "BuyMix", "Title": "Buy mix", "Area": "Fleet",
     "Help": "Splits the aircraft Order aircraft buys from now on between short haul and long haul, such as short=60 long=40, "
             "counting only purchases since the split took effect (the fleet you already have does not count). Each purchase goes to "
             "the role furthest behind its share of those purchases, so 60/40 gives S L S S L ... and 50/50 alternates, starting with "
             "the role the fleet has fewer of. When that role cannot be bought (cash below the floor, or no type of it adds enough), "
             "the other role is bought instead and the role due is owed the next turn. While Buy mix is on, Fleet mix's shares are not "
             "used for ordering; its do-not-buy switches still are. Suggest works as Act.",
     "Settings": [("Short", 0.0, "percent of purchases short haul"),
                  ("Long", 0.0, "percent of purchases long haul; Short and Long add up to 100")]},
    {"Key": "OrderAircraft", "Title": "Order aircraft", "Area": "Fleet", "Rules": True,
     "Help": "Orders aircraft by your rules, one line each, tried in order: a type (or best: the type on sale that earns most a "
             "month per dollar where it would fly; or biggest_profit: the type that earns most a month, whatever its price), the "
             "days of the month it may order on, and cash conditions. The fleet limit counts orders.",
     "Settings": [("Type", "best", "a type such as DC-6, or best, or biggest_profit"),
                  ("Role", "any", "with Type best or biggest_profit: any, short or long (each type's role is in data/aircraft.json)"),
                  ("Days", "1", "days of the month it may order on, as 1,15 (empty: every day)"),
                  ("Count", 1, "most aircraft ordered by this rule on one day (all: as many as cash above the floor allows)"),
                  ("CashFloor", 0.0, "keep at least this much cash after the order (0: the Cash floor order's floor)"),
                  ("CashAbove", 0.0, "order only while cash is above this (0: no condition)"),
                  ("UntilCash", 0.0, "order only while cash is below this (0: no condition)"),
                  ("MaxOnOrder", 0, "most of this rule's types on order at once (0: no limit)"),
                  ("FleetShare", 0.0, "most share of the fleet, orders counted, of this rule's types or role (0: no limit)"),
                  ("MinProfit", 0.0, "order only if one more aircraft of the type would add more than this per month (any: "
                                     "order even at an estimated loss; the aircraft waits parked until a route pays)")]},
]
OLD_BY_KEY = {o["Key"]: o for o in OLD_ORDERS}
ORDER_BY_KEY = {o["Key"]: o for o in ORDERS}
RIGHTS_ORDERS = ("BuyFirst", "Gateways", "BuyAlso", "ExpandByRange")
# build 47 (to-do 105): settings that take one of a few words (the first is the default)
CHOICES = {("ExpandByRange", "Estimate"): ("projected", "quick"), ("ExpandByRange", "Reach"): ("fleet", "affordable", "any"),
           ("ExpandByRange", "Rank"): ("profit", "population", "market", "coverage", "hub", "hub_profit"),
           ("ExpandByRange", "AskWhenNone"): ("once", "never", "always"),
           ("Choose", "Estimate"): ("projected", "quick"), ("Choose", "AtLimit"): ("off", "trade_in"), ("TrimLosers", "Judge"): ("route", "aircraft"),
           ("Serve", "Take"): ("idle", "any"), ("Serve", "From"): ("best", "home", "nearest"),
           ("Rescue", "CancelOrders"): ("newest_first", "off"), ("Rescue", "Sell"): ("most_losing", "off")}

# build 50a (Richard, 28 Oct): every value a setting takes, for the settings tables in section 11 of HOW_IT_WORKS
# (tools/doc_tables.py). On/off settings and CHOICES need no entry; {regions} and {types} are filled from the game's data
_WHOLE, _NO_LIMIT = "a whole number, 0 or more", "a whole number, 0 or more; 0: no limit"
_LIST = ("entries separated by commas. (A, B) buys the first airport of the entry you do not hold that is free, then the "
         "entry is done; ((A, B)) buys every one of them, one per month. Inside an entry: airport codes or names, group names, "
         "and Alert (also written AlertOnce) or AlertAlways. Empty: buys nothing")
VALUES = {
    ("BuyFirst", "List"): _LIST,
    ("Gateways", "Chains"): "chains in double parentheses separated by commas, such as ((SFO, HNL, AWK, GUM)), ((GOH, PDL)): "
                            "airport codes or names, and group names (a chain in single parentheses is read the same). "
                            "Empty: buys nothing",
    ("Gateways", "From"): "a month as year-month, such as 1947-06; empty: at once",
    ("BuyAlso", "List"): _LIST + ". Each BuyAlso line is a list of its own",
    ("Serve", "Cities"): "cities in parentheses separated by commas, such as (LON, TYO): airport codes or names, and group "
                         "names; or all: every airport whose landing rights you can use. Empty: serves nothing",
    ("Serve", "MaxLoss"): "any (the default: no limit), or dollars per month, 0 or more, such as 20000 (0: only routes "
                          "estimated not to lose)",
    ("Serve", "Types"): "all, or one or more types separated by commas: {types}",
    ("Serve", "SettleMonths"): _WHOLE,
    ("ExpandByRange", "MinShare"): "a number from 0 to 1",
    ("ExpandByRange", "MaxShare"): "a number from 0 to 1, at least min_share",
    ("ExpandByRange", "MaxPrice"): "dollars, 0 or more; 0: no limit",
    ("ExpandByRange", "MaxAirports"): _NO_LIMIT,
    ("ExpandByRange", "Far"): "any (the default: as many as you like), or a whole number, 0 or more, such as 1 (0: none); "
                              "counts only with reach=any",
    ("ExpandByRange", "GasStops"): "a whole number, 0 or more, such as 2: the most stops it may buy to reach one airport (0, the default: off)",
    ("ExpandByRange", "PerAircraft"): "a number, 0 or more, such as 0.5 or 2; counts only when max_airports is above 0 (max_airports=0 is no limit)",
    ("ExpandByRange", "Regions"): "any; home; or one or more regions separated by commas: {regions}",
    ("Auctions", "InReach"): "a number, 0 or more: 1 bids up to the full rights price, 0.5 up to half; 0 always passes",
    ("Auctions", "OutOfReach"): "a number, 0 or more, as in_reach",
    ("Auctions", "Every"): _WHOLE + "; 0: every day",
    ("TradeRights", "Every"): "a whole number of days, 1 or more",
    ("TradeRights", "Consider"): "a whole number, 1 to 10",
    ("TradeRights", "MaxOpen"): "a whole number, 1 or more",
    ("TradeRights", "RetryMonths"): _WHOLE,
    ("Reserve", "Amount"): "dollars, 0 or more",
    ("Reserve", "Months"): "a number, 0 or more, such as 0.25",
    ("Reserve", "CashShare"): "a number from 0 to 1",
    ("Spend", "Share"): "a number above 0, at most 1",
    ("Spend", "Days"): "days of the month from 1 to 31 separated by commas, such as 1,15; empty: every day. A day the month "
                       "does not have (31 in April) is skipped that month",
    ("Spend", "MaxOnOrder"): _NO_LIMIT,
    ("Spend", "PerAircraft"): "a number, 0 or more, such as 0.5; counts only when max_on_order is above 0 (max_on_order=0 is no limit)",
    ("Spend", "Every"): _WHOLE + "; 0: on days",
    ("Spend", "PerDay"): _NO_LIMIT,
    ("Mix", "Short"): "a percentage from 0 to 100; short and long add up to 100",
    ("Mix", "Long"): "a percentage from 0 to 100; short and long add up to 100",
    ("Mix", "MaxTradedPerMonth"): _NO_LIMIT,
    ("Choose", "PaybackMonths"): "a number of months above 0, such as 24 or 60; 999: the most profit per month whatever the price",
    ("Choose", "Types"): "all, or one or more types separated by commas: {types} (a type is bought only once it is on sale)",
    ("Choose", "Share"): "a number from 0 to 1, such as 0.2 (0: profit alone)",
    ("Choose", "MinProfit"): "dollars per month (below 0 allows an estimated loss up to that much), or any",
    ("TrimLosers", "SettleMonths"): _WHOLE,
    ("TrimLosers", "MoveAfter"): _WHOLE + "; 0: never moved",
    ("TrimLosers", "SellAfter"): "a whole number, 1 or more",
    ("TrimLosers", "Every"): _WHOLE + "; 0: on the 1st",
    ("Replace", "PaybackMonths"): "a whole number of months above 0, such as 24 or 36",
    ("Replace", "MaxAircraftReplacedPerMonth"): _NO_LIMIT,
    ("Replace", "MinShortRoutes"): _WHOLE + "; counts only with close_routes=on",
    ("Replace", "MinLongRoutes"): _WHOLE + "; counts only with close_routes=on",
    ("Replace", "MaxAge"): "life (the default), or a whole number of years, 0 or more; 0: aircraft are never replaced for "
                           "their age",
    ("RouteIdle", "FerryMargin"): "a number, 0 or more: 0.2 = 20%; counts only with ferry=on",
    ("RouteIdle", "MinProfit"): "dollars per month (below 0 allows an estimated loss up to that much)",
    ("RouteIdle", "MaxStops"): "a whole number from 2 to 5 (more counts as 5)",
    ("RouteIdle", "Express"): "on or off; counts only with max_stops 3 or more",
    ("RouteIdle", "Budget"): "a whole number above 0; counts only with max_stops 3 or more",
    ("ProfitGuard", "Months"): "a whole number, 1 or more",
    ("ProfitGuard", "MinProfit"): "dollars, such as 0 or -100000",
    ("ProfitGuard", "MaxDrops"): _WHOLE + "; 0: drops none",
    ("ProfitGuard", "SettleMonths"): _WHOLE,
    ("Rebalance", "Margin"): "a number, 0 or more: 0.2 = 20%",
    ("Rebalance", "MinStayDays"): "a whole number of days, 0 or more",
    ("Rebalance", "MaxMoves"): _WHOLE + "; 0: moves none",
    ("ImproveRoutes", "Margin"): "a number, 0 or more: 0.1 = 10%",
    ("ImproveRoutes", "MinStayDays"): "a whole number of days, 0 or more",
    ("Spacing", "MinAircraft"): "a whole number, 2 or more (less counts as 2)",
    ("RouteStudy", "EveryMonths"): "a whole number, 1 or more",
    ("RouteStudy", "MinAirports"): "a whole number, 2 or more (less counts as 2)",
    ("RouteStudy", "MaxShare"): "a number from 0 to 1",
}


def values_text(key, name):
    """every value a setting of an order takes, in words (None: an entry is missing from VALUES)"""
    if (key, name) in VALUES:
        t = VALUES[(key, name)]
        if "{" in t:
            t = t.format(regions=", ".join(D.regions()) if S.data else "", types=", ".join(D.aircraft_type_names()) if S.data else "")
        return t
    if (key, name) in CHOICES:
        c = CHOICES[(key, name)]
        return ", ".join(c[:-1]) + " or " + c[-1]
    d = dict((k, v) for k, v, _ in ORDER_BY_KEY[key]["Settings"])[name]
    return "on or off" if isinstance(d, bool) else None

# build 46 (to-do 107): every preset lists every order; the lines here are the orders that are on, the rest are written
# out off with their defaults (PRESETS, at the end of this module). Build 54 (to-do 133, Richard): Spacing acts in every
# preset but Off
PRESET_SPECS = {
    "Off": ("nothing is done for you", []),
    # build 72 (Richard 10 Nov 2026): called Classic until build 71b; Classic is now a way to play
    "Route idle": ("puts idle aircraft on routes and spaces them, as the computer airlines did from build 35; their buying "
                   "and selling is in Simple",
                   ["RouteIdle act ferry=on ferry_margin=0.2 min_profit=0", "Spacing act min_aircraft=2"]),
    # build 47 (to-do 105): the computers' whole play as orders (until build 46 their buying, selling, landing rights and
    # auction bids were code in ai.py); the computers' cash is the same to the cent. Build 106a (to-do 534, Richard 8 Dec
    # 2026): called Computer until build 106; the computers have played Autopilot since build 59, so the name misled
    "Simple": ("a simple, careful policy: one aircraft on order at a time and a small reserve; Improve routes, Mix, "
               "Rebalance and Replace are off. The computer airlines played it long ago; they now play Autopilot, each "
               "with a few settings varied",
                 ["ExpandByRange act estimate=quick reach=affordable from_home=off within_reserve=on max_airports=2 per_aircraft=2 "
                  "prefer_usable=off",
                  "Auctions act in_reach=1 out_of_reach=0.3 every=7",
                  "Reserve act amount=5000 price_level=on months=0.15 cash_share=0.2 largest=on",
                  "Spend act every=7 share=1 max_on_order=1 per_aircraft=0.5 per_day=1 skip_after_loss=on",
                  "Choose act estimate=quick payback_months=60 count_wait=off affordable_only=on must_pay_back=on heed_warning=on",
                  "TrimLosers act every=7 judge=aircraft connecting=off settle_months=0 move_after=1 sell_after=2 sell_when_short=on "
                  "delete_empty_auto_created_routes=on",
                  "Rescue act",
                  "RouteIdle act ferry=on ferry_margin=0.2 min_profit=0", "RouteStudy act", "Spacing act min_aircraft=2"]),
    "Ask me first": ("every order proposes; nothing happens until you press OK",
                     ["RouteIdle suggest ferry=on ferry_margin=0.2 min_profit=0 max_stops=4", "Rebalance suggest",
                      "Spacing suggest min_aircraft=2"]),
    # build 59 (item 22, Richard's yes; answer F): Expand by range values the types the cash above the Reserve could buy
    # too, so an airline whose own type pays nowhere (Asia-Pacific in 1946: the DC-4) still finds an airport
    "Autopilot": ("every order acts\n# Expand by range reach=affordable: it also values the types the cash above the Reserve "
                  "could buy, so an airline whose own type pays nowhere (a DC-4 in Asia-Pacific in 1946) still finds airports",
                  ["ExpandByRange act reach=affordable", "TradeRights act", "Reserve act", "Spend act days=1", "Mix act", "Choose act payback_months=24 min_profit=0",
                   # build 60 (Richard 6 Nov, Q5): Replace on, so a long game does not stay in the propeller age (round 18)
                   "TrimLosers act", "Replace act", "Rescue act",
                   "RouteIdle act ferry=on ferry_margin=0.2 min_profit=0 max_stops=4", "Rebalance act",
                   "ImproveRoutes act", "RouteStudy act", "Spacing act min_aircraft=2"]),
    # build 62 (to-do 200, Richard 8 Nov): serve the most people the airline can while staying profitable overall;
    # build 64 (to-do 203): Expand by range reach=affordable
    "Coverage": ("serve as many people as you can while the airline as a whole makes money: profitable routes pay for "
                 "the others\n# Expand by range rank=coverage buys the airport with most people per dollar; Serve "
                 "cities=all keeps every usable airport served (extend=on: as an extra stop of a nearby route when that is "
                 "cheaper); Profit guard, in place of Trim losers, drops the route that costs most per person only while "
                 "the last 12 months lost money; Expand by range reach=affordable (as in Autopilot): an airline "
                 "whose own aircraft pay nowhere still finds airports that a type it can afford would serve",
                 ["ExpandByRange act rank=coverage reach=affordable gas_stops=2", "TradeRights act", "Reserve act", "Spend act days=1", "Mix act",
                  "Choose act payback_months=24 min_profit=0", "Replace act", "Rescue act",
                  "Serve act cities=all take=idle max_loss=any extend=on order_when_pays=on", "ProfitGuard act",
                  "RouteIdle act ferry=on ferry_margin=0.2 min_profit=0 max_stops=4", "Rebalance act",
                  "ImproveRoutes act", "Spacing act min_aircraft=2"]),
}
# build 72: built-in policies renamed (an old save's policy at start, or a remembered choice, keeps working)
RENAMED_PRESETS = {"Classic": "Route idle", "Computer": "Simple"}     # build 106a: Computer is now Simple


def preset_alias(name):
    return RENAMED_PRESETS.get(name, name)


# build 72 (Richard 5 Nov 2026): the Reprice order was dropped; a policy that still has its line loads with the line made a
# note (the Months column of the Players table re-prices a route whenever its aircraft change, reprice_on_change)
_REPRICE_LINE = re.compile(r"^(\s*)(re[-_ ]?price(?:\s+when\s+aircraft\s+join\s+or\s+leave\s+a\s+route)?)\b(.*)$", re.I)
REPRICE_NOTE = ("# Reprice is no longer an order (build 72): the Months column of the Players table re-prices a route "
                "whenever its aircraft change")


def drop_reprice(text):
    """(text with every Reprice line made a comment, the line numbers changed); line numbers stay"""
    out, nums = [], []
    for n, line in enumerate((text or "").split("\n"), start=1):
        body = line.split("#", 1)[0]
        m = _REPRICE_LINE.match(body)
        if m and body.strip():
            out.append("%s# %s  %s" % (m.group(1), line.strip(), REPRICE_NOTE[2:]))
            nums.append(n)
        else:
            out.append(line)
    return "\n".join(out), nums
# build 60 (Richard 6 Nov, Q2 (a)): one default policy for every airline; what one territory needs goes in an if block,
# written in place of the order's line (an order is named in one place: here in both branches)
PRESET_BLOCKS = {
    "Autopilot": {"Gateways": [
        "# Asia and Pacific: in 1946 every route from Sydney loses money,",
        "# so open the island chains to Asia (goal tests rounds 11 and 16)",
        'if territory = "Asia and Pacific" then',
        "  Gateways act chains=((DRW, SIN)), ((POM, MNL))",
        "else",
        "  Gateways off",
        "end if"]},
}
PRESET_BLOCKS["Coverage"] = PRESET_BLOCKS["Autopilot"]
PRESETS = {}

LOG_KEPT = 1000            # decision-log entries kept per airline
SUGGESTION_DAYS = 7        # a proposal for an idle aircraft is worked out again after this many days
DISMISSED_KEPT = 50        # build 36: dismissed proposals kept so they can be brought back
DISMISS_DAYS = 7           # a dismissed proposal for an aircraft is not made again for this many days
NO_PAIR = "no pair of its airports"   # build 54 (to-do 134): RouteIdle's reason when the aircraft can fly nowhere
NOTHING_PAYS_DAYS = 30     # "nothing pays" is logged at most this often per aircraft
IMPROVE_MEMORY_DAYS = 365  # build 40: Improve routes does not change a route back to a shape it had within this many days
KEEP_OFF_DAYS = 30         # build 37 (to-do 66): an aircraft the player took off a route is not put back on it for this many days


# =====================================================================
#  Policies as data and as text
# =====================================================================

def _near(w, options):
    """build 48 (to-do 103): the option a mistyped word most likely meant, or None"""
    import difflib
    by = {_norm(o): o for o in options}
    m = difflib.get_close_matches(_norm(w), list(by), n=1, cutoff=0.6)
    return by[m[0]] if m else None


def _fix_word(key, w):
    """build 48 (to-do 103): how to fix a word that should have been setting=value"""
    if ":" in w:
        return ": write = instead of :, as %s" % w.replace(":", "=", 1)
    near = _near(w, [_snake(x) for x, _, _ in defs(key)["Settings"]]) if key in ORDER_BY_KEY else None
    if near:
        return ": give %s a value, as %s=..." % (near, near)
    if _norm(w) in {_norm(m) for m in MODES}:
        return ": the mode goes right after the order's name"
    return ""


def _fix_value(k, v):
    """build 48 (to-do 103): how to fix a value the game could not read, where it can tell"""
    t = v.strip()
    m = re.match(r"([^,;]*)[,;]\s*([A-Za-z_]+)=", t)
    if m:
        return ": remove the comma after %s=%s: settings are separated by spaces, as %s=%s %s=..." % (
            k, m.group(1), k, m.group(1), m.group(2))
    if t.endswith(",") or t.endswith(";"):
        return ": remove the %s after %s=%s: settings are separated by spaces" % (t[-1], k, t[:-1])
    if "," in t and re.fullmatch(r"\$?\d{1,3}(,\d{3})+(\.\d+)?", t):
        return ": write it without commas, as %s=%s" % (k, t.replace(",", "").lstrip("$"))
    if t.startswith("$"):
        return ": write it without the $, as %s=%s" % (k, t[1:].replace(",", ""))
    if t.endswith("%") and re.fullmatch(r"\d+(\.\d+)?%", t):
        return ": write a share as a number, as %s=%g" % (k, float(t[:-1]) / 100.0)
    if t == "":
        return ": give it a value after the =, as %s=..." % k
    return ""


_NORM = {}


def _norm(s):
    """the name without spaces, underscores and dashes, in small letters. Build 76: remembered for each text (the policy
    is read many times per day; working it out each time took about a fifth of a game's time)"""
    v = _NORM.get(s) if isinstance(s, str) else None
    if v is None:
        v = re.sub(r"[\s_\-]", "", str(s)).lower()
        if isinstance(s, str) and len(_NORM) < 200000:
            _NORM[s] = v
    return v


def default_settings(key):
    return {k: v for k, v, _ in ORDER_BY_KEY[key]["Settings"]}


def blank_policy(name="Off"):
    pol = {"Name": name, "Orders": {o["Key"]: {"Mode": "off", "Settings": default_settings(o["Key"])} for o in ORDERS}, "Groups": {}}
    for o in ORDERS:
        if o.get("Rules"):
            pol["Orders"][o["Key"]]["Rules"] = []
    return pol


def _value(text, default):
    if isinstance(default, str):
        return " ".join(text.split())
    t = text.strip().replace(",", "").replace("$", "")
    if isinstance(default, bool):
        if t.lower() in ("on", "yes", "true", "1"):
            return True
        if t.lower() in ("off", "no", "false", "0"):
            return False
        raise ValueError("use on or off")
    if isinstance(default, int):
        v = float(t)
        if v != int(v):
            raise ValueError("use a whole number")
        return int(v)
    return float(t)


def max_age_value(v):
    """build 54 (to-do 130): Replace's max_age: the word life, or a whole number of years, 0 or more"""
    if _norm(str(v)) == "life":
        return "life"
    n = _value(str(v), 0)
    if n < 0:
        raise ValueError("use life or a whole number of years, 0 or more")
    return n


def _next_word_sets(s, j):
    """the word starting at s[j] is itself a setting (holds an = outside parentheses)"""
    depth = 0
    for ch in s[j:]:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch.isspace() and depth == 0:
            return False
        elif ch == "=" and depth == 0:
            return True
    return False


def _tokens(s):
    """words of a policy line; a word may hold parentheses with spaces inside, and words joined by ", " stay one word, so
    list=(NYC, WAS, Alert), (DFW, CHI) is one setting. Build 59 (Richard, 6 Nov: spaces must not matter): spaces around
    an = do not end a word either, so max_loss = 20000, max_loss= 20000 and max_loss =20000 all read as max_loss=20000
    (an = followed by another setting, as chains= from=1947-06, is still an empty value)"""
    out, cur, depth, i = [], "", 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch.isspace() and depth == 0:
            j = i
            while j < len(s) and s[j].isspace():
                j += 1
            if cur.endswith(",") or (j < len(s) and s[j] == ","):
                i = j
                continue
            if cur and ((j < len(s) and s[j] == "=" and "=" not in cur) or
                        (cur.endswith("=") and j < len(s) and not _next_word_sets(s, j))):
                i = j
                continue
            if cur:
                out.append(cur)
            cur = ""
            i = j
            continue
        cur += ch
        i += 1
    if cur:
        out.append(cur)
    return out


_GROUP = re.compile(r"^([A-Za-z][\w]*)\s*=\s*(\(.*\))\s*$")

# build 40: settings renamed; the old names are still read (policy text, presets and saved games)
RENAMED = {"Replace": {"MaxPerMonth": "MaxAircraftReplacedPerMonth"},
           "TrimLosers": {"DeleteEmptyRoutes": "DeleteEmptyAutoCreatedRoutes"}}     # build 58
# build 41: settings dropped; text that still has them is read without complaint (Order aircraft roles are now each type's
# Role in data/aircraft.json, not a range boundary). Build 46: Replace's Alternate (Mix decides the kind)
OBSOLETE = {"OrderAircraft": ("ShortRange",), "Replace": ("Alternate",), "ImproveRoutes": ("AllRoutes",)}
# build 41 (to-do 72): statements that set a Fleet mix switch; build 46: read only in old policies (policytext.convert_old)
STATEMENTS = {"donotbuylonghaul": ("FleetMix", "NoLong"), "donotbuyshorthaul": ("FleetMix", "NoShort")}


def defs(key):
    """an order's definition: one of today's orders, or (build 46) one of the buying orders of builds 39-45"""
    return ORDER_BY_KEY.get(key) or OLD_BY_KEY[key]


LIST_SETTINGS = ("List", "Chains", "Cities")    # settings that hold airport lists (Cities: build 58)


def _read_settings(key, words, n, probs, into):
    names = {_norm(k): (k, v) for k, v, _ in defs(key)["Settings"]}
    for old, new in RENAMED.get(key, {}).items():
        names[_norm(old)] = names[_norm(new)]
    last = None
    for w in words:
        if "=" not in w and last is not None:
            # build 44 (to-do 91): an airport name of two words outside parentheses, list=(PHL), New Orleans
            into[last] = into[last] + " " + w
            continue
        last = None
        if "=" not in w:
            probs.append("line %d: \"%s\" should be setting=value%s" % (n, w, _fix_word(key, w)))
            continue
        k, v = w.split("=", 1)
        if _norm(k) in {_norm(x) for x in OBSOLETE.get(key, ())}:
            continue
        if _norm(k) not in names:
            near = _near(k, [_snake(x) for x, _, _ in defs(key)["Settings"]])
            probs.append("line %d: %s has no setting \"%s\"%s%s" % (n, key, k, ": did you mean %s?" % near if near else "", (" (settings: " + ", ".join(
                _snake(x) for x, _, _ in defs(key)["Settings"]) + ")") if names else ""))
            continue
        name, dflt = names[_norm(k)]
        if key == "OrderAircraft" and name == "Count" and v.strip().lower() == "all":
            # build 42: count=all is kept as 0
            into[name] = 0
            continue
        if key == "ExpandByRange" and name == "Far":
            # build 54 (to-do 135): any, or a whole number, 0 or more
            try:
                into[name] = "any" if _norm(v) == "any" else _value(v, 0)
                if into[name] != "any" and into[name] < 0:
                    raise ValueError
            except ValueError:
                probs.append("line %d: %s=%s: use any or a whole number, 0 or more, such as far=1" % (n, k, v))
            continue
        if key == "Serve" and name == "MaxLoss":
            # build 58a (Richard 5 Nov): any, or dollars per month, 0 or more
            try:
                into[name] = "any" if _norm(v) == "any" else float(_value(v, 0.0))
                if into[name] != "any" and into[name] < 0:
                    raise ValueError
            except ValueError:
                probs.append("line %d: %s=%s: use any or dollars per month, 0 or more, such as max_loss=20000" % (n, k, v))
            continue
        if key == "Replace" and name == "MaxAge":
            # build 54 (to-do 130): life, or a whole number of years
            try:
                into[name] = max_age_value(v)
            except ValueError:
                probs.append("line %d: %s=%s: use life or a whole number of years, such as max_age=life or max_age=25" % (n, k, v))
            continue
        if key in ("OrderAircraft", "Choose") and name == "MinProfit" and v.strip().lower() == "any":
            # build 45 (to-do 100): min_profit=any is kept as the word
            into[name] = "any"
            continue
        if key == "ExpandByRange" and name == "Regions":
            # build 48 (to-do 116): any, home, or region names written as the game writes them
            vs = [x.strip() for x in re.split(r"[,\s]+", v.strip().strip("()")) if x.strip()]
            canon = {_norm(r): r for r in (D.regions() if S.data else [])}
            low = [x.lower() for x in vs]
            into[name] = ("any" if not vs or low == ["any"] else "home" if low == ["home"]
                          else ", ".join(canon.get(_norm(x), x) for x in vs))
            continue
        if key == "Choose" and name == "Types":
            # build 46: one way of writing the types, DC-4, DC-6, or all
            vs = [x.strip() for x in re.split(r"[,\s]+", v.strip().strip("()")) if x.strip()]
            into[name] = "all" if not vs or [x.lower() for x in vs] == ["all"] else ", ".join(vs)
            continue
        if key == "OrderAircraft" and name == "Type" and _norm(v) == "biggestprofit":
            # build 45 (to-do 98): BiggestProfit, biggest_profit, biggest profit: one way of writing it
            into[name] = "biggest_profit"
            continue
        if (key, name) in CHOICES:
            # build 47 (to-do 105): a setting that takes one of a few words
            w2 = _norm(v)
            ok = [c for c in CHOICES[(key, name)] if _norm(c) == w2]
            if not ok:
                probs.append("line %d: %s=%s: use %s%s" % (n, k, v, " or ".join(CHOICES[(key, name)]), _fix_value(k, v)))
            else:
                into[name] = ok[0]
            continue
        try:
            into[name] = _value(v, dflt)
            if name in LIST_SETTINGS:
                last = name
        except ValueError as e:
            probs.append("line %d: %s=%s: %s%s" % (n, k, v, e if str(e).startswith("use") else "give a number", _fix_value(k, v)))
    for name in LIST_SETTINGS:
        if isinstance(into.get(name), str) and into[name]:
            # build 44: one way of writing a list, (PHL), New Orleans, however it was typed
            into[name] = ", ".join(_split_top(into[name]))


_ORDER_KEYS = {}


def _order_keys(old=False):
    """order names (keys and titles, as typed) to keys; old=True: the buying orders of builds 39-45 too (build 46). Build
    76: worked out once (a copy is given, so a caller may change it)"""
    k = (bool(old), len(ORDERS), len(OLD_ORDERS))
    keys = _ORDER_KEYS.get(k)
    if keys is None:
        os_ = ORDERS + (OLD_ORDERS if old else [])
        keys = {_norm(o["Key"]): o["Key"] for o in os_}
        keys.update({_norm(o["Title"]): o["Key"] for o in os_})
        _ORDER_KEYS[k] = keys
    return dict(keys)


def _apply_line(pol, s, n, probs, seen=None, keys=None):
    """one order line (or statement) of policy text applied to pol: the order's mode (act when the line names none) and
    the settings it names. seen: orders read so far (a second line for an order that takes one is reported)"""
    keys = keys or _order_keys()
    words = _tokens(s)
    key = keys.get(_norm(words[0]))
    if key is None:
        near = _near(words[0], [o["Key"] for o in ORDERS])
        probs.append("line %d: unknown order \"%s\"%s (orders: %s; or if ... then)" % (
            n, words[0], ": did you mean %s?" % near if near else "", ", ".join(o["Key"] for o in ORDERS)))
        return
    multi = ORDER_BY_KEY[key].get("Rules")
    if seen is not None:
        if key in seen and not multi:
            probs.append("line %d: %s appears twice" % (n, key))
        seen.add(key)
    o = pol["Orders"][key]
    rest = words[1:]
    md = None
    if rest and "=" not in rest[0]:
        md = rest[0].lower()
        if md not in MODES:
            near = _near(rest[0], list(MODES))
            probs.append("line %d: mode must be off, suggest or act, not \"%s\"%s" % (
                n, rest[0], ": did you mean %s?" % near if near else ": write the mode right after the order's name"))
            md = None
        rest = rest[1:]
    if multi:
        # build 39 (to-do 54): one rule per line, each with its own mode
        rule = {"Mode": md or "act", "Settings": default_settings(key)}
        _read_settings(key, rest, n, probs, rule["Settings"])
        if rest or md not in (None, "off"):
            o["Rules"].append(rule)
        o["Mode"] = _rules_mode(o["Rules"])
        return
    # build 41: a line without a mode acts (it was left as it was before)
    o["Mode"] = md or "act"
    _read_settings(key, rest, n, probs, o["Settings"])


def _join_wrapped(lines, notes=None):
    """build 44 (to-do 89): a line that a document or a PDF wrapped is joined to the order line above it, so a copied policy
    still reads: the line goes on with that order's setting=value (max_on_order=6), or begins with ( or a comma, or the
    line above ends with a comma or leaves a parenthesis open. The joined line is left blank, so line numbers stay"""
    keys = _order_keys(old=True)
    out, prev = list(lines), None      # prev: index of the last order line
    for i, line in enumerate(lines):
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        words = s.split()
        if prev is not None:
            ps = out[prev].split("#", 1)[0].rstrip()
            okey = keys.get(_norm(_tokens(ps)[0])) if _tokens(ps) else None
            head = words[0].split("=", 1)[0] if "=" in words[0] else None
            setting = bool(okey and head and _norm(head) in {_norm(k) for k, _, _ in defs(okey)["Settings"]}
                           | {_norm(k) for k in RENAMED.get(okey, {})})
            if setting or s[0] in "(," or ps.endswith(",") or ps.count("(") > ps.count(")"):
                out[prev] = ps + " " + s
                out[i] = ""
                if notes is not None:
                    notes.append(i + 1)
                continue
        first = _norm(words[0])
        prev = i if (first in keys and not _GROUP.match(s)) else None
    return out


def parse_policy(text, notes=None, converted=None):
    """(policy, problems): problems is a list of "line n: ..." texts; the policy holds what could be read. Since build 41
    the text may hold if ... then / else if ... then / else / end if blocks (nested as deep as you like); they are kept as
    text in pol["Blocks"] and chosen each day (choose_branches). notes (build 44): gets the numbers of lines joined to the
    order line above them. Build 46: text with the buying orders of builds 39-45 is converted first (policytext.convert_old);
    converted gets what each old line became"""
    from . import policytext as PT
    # build 59 (item 23): a typed dash (– or —) reads as a hyphen, as between airports (ATL–NYC) or in DC–4
    text = (text or "").replace("\u2013", "-").replace("\u2014", "-")
    text = drop_reprice(text)[0]        # build 72
    if PT.has_old(text):
        text, conv = PT.convert_old(text)
        if converted is not None:
            converted += conv
    pol = blank_policy("")
    probs = []
    keys = _order_keys()
    seen = set()
    base, blocks = _split_blocks(_join_wrapped((text or "").splitlines(), notes), probs)
    for n, s in base:
        m = re.match(r"(?i)name\s*[=:]\s*(.*)$", s)
        if m:
            pol["Name"] = m.group(1).strip()
            continue
        g = _GROUP.match(s)
        if g:
            # build 39: a named group of airports, WestCoast = (LAX, SFO, YVR)
            gname = g.group(1)
            if D.airport_exists_q(gname.upper()):
                probs.append("line %d: %s is an airport code; give the group another name" % (n, gname))
            elif D.airport_code_of(gname):
                probs.append("line %d: %s is the name of an airport (%s); give the group another name" % (
                    n, gname, D.name_and_code(D.airport_code_of(gname))))
            elif _norm(gname) in keys or _norm(gname) in STATEMENTS:
                probs.append("line %d: %s is an order; give the group another name" % (n, gname))
            else:
                pol["Groups"][gname] = " ".join(g.group(2).split())
            continue
        _apply_line(pol, s, n, probs, seen, keys)
    probs += policy_problems(pol)
    if blocks:
        pol["Blocks"] = [b["Text"] for b in blocks]
        for b in blocks:
            _check_block(b["Tree"], pol, probs)
    return pol, probs


# ---------- build 41 (to-do 72): if ... then / else if ... then / else / end if ----------
_IF = re.compile(r"(?i)^if\b(.*?)(?:\bthen)?\s*$")
_ELSEIF = re.compile(r"(?i)^(?:else\s*if|elseif|elif)\b(.*?)(?:\bthen)?\s*$")
_ELSE = re.compile(r"(?i)^else\s*$")
_END = re.compile(r"(?i)^end\s*(?:if)?\s*$|^endif\s*$")


def _split_blocks(lines, probs):
    """(lines outside if blocks as [(n, text)], blocks as [{"Text": the block's own lines, "Tree": its branches}]).
    A tree is {"Branches": [{"Cond": condition text or None for else, "Line": n, "Body": [(n, text) or a tree]}]}"""
    base, blocks = [], []
    stack = []          # open ifs: (tree, raw lines so far)
    raw = []
    for n, line in enumerate(lines, start=1):
        s = line.split("#", 1)[0].strip()
        if stack:
            raw.append(line.rstrip())
        if not s:
            continue
        m = _IF.match(s)
        if m and not _ELSEIF.match(s):
            tree = {"Branches": [{"Cond": m.group(1).strip(), "Line": n, "Body": []}]}
            if stack:
                stack[-1]["Branches"][-1]["Body"].append(tree)
            else:
                raw = [line.rstrip()]
            stack.append(tree)
            continue
        m = _ELSEIF.match(s)
        if m or _ELSE.match(s):
            if not stack:
                probs.append("line %d: %s without an if before it: start the block with if <condition> then, or delete this line" % (
                    n, s.split()[0]))
                continue
            br = stack[-1]["Branches"]
            if br[-1]["Cond"] is None:
                probs.append("line %d: nothing may follow else in the same if except end if: put this branch before the else, "
                             "or close the block with end if first" % n)
            br.append({"Cond": m.group(1).strip() if m else None, "Line": n, "Body": []})
            continue
        if _END.match(s):
            if not stack:
                probs.append("line %d: end if without an if before it: delete this line, or add the if it belongs to" % n)
                continue
            tree = stack.pop()
            tree["End"] = n
            if not stack:
                blocks.append({"Text": "\n".join(raw), "Tree": tree})
            continue
        if stack:
            stack[-1]["Branches"][-1]["Body"].append((n, s))
        else:
            base.append((n, s))
    if stack:
        probs.append("line %d: if without end if: add a line end if after the last line of this block" % stack[0]["Branches"][0]["Line"])
    return base, blocks


def _check_block(tree, pol, probs):
    """mistakes inside an if block: its conditions, and each line as if it were the only one (groups from the policy)"""
    for b in tree["Branches"]:
        if b["Cond"] is not None:
            try:
                parse_condition(b["Cond"])
            except ValueError as e:
                probs.append("line %d: %s" % (b["Line"], e))
        for item in b["Body"]:
            if isinstance(item, dict):
                _check_block(item, pol, probs)
                continue
            n, s = item
            if re.match(r"(?i)name\s*[=:]", s) or _GROUP.match(s):
                probs.append("line %d: names and groups of airports go outside if blocks" % n)
                continue
            scratch = blank_policy("")
            scratch["Groups"] = pol.get("Groups") or {}
            mine = []
            _apply_line(scratch, s, n, mine)
            probs += mine
            if not mine:
                probs += ["line %d: %s" % (n, x) for x in policy_problems(scratch)]


# conditions: comparisons of the numbers below (and date with a month or day, as 1948-01 or 1948-01-15), joined with and,
# or, not and parentheses
VARIABLES = [
    ("profit_12_months", "next 12 months' profit, estimated as 4 times the profit of the last 3 months (fewer at the start)"),
    ("profit_last_month", "last month's profit"),
    ("cash", "cash"),
    ("net_worth", "net worth"),
    ("fleet_size", "aircraft owned"),
    ("fleet_with_orders", "aircraft owned and on order"),
    ("short_haul_share", "percent of the fleet short haul, orders counted"),
    ("long_haul_share", "percent of the fleet long haul, orders counted"),
    ("year", "the year"),
    ("date", "today, compared with a month (1948-01: its first day) or a day (1948-01-15)"),
    # build 56 (to-do 153, Richard)
    ("regional", "1 in a Regional game, 0 in a Classic game"),
    ("territory", "the airline's territory in a Regional game, compared with a territory's name in quotes, as "
                  "territory = \"Latin America\" (= or != only; a Classic game has no territory, so = is never true; an airline "
                  "with several territories is in each of them)"),
]
_TEXT_VARS = ("territory",)


def _territory_names():
    from . import regional as RG
    try:
        return RG.territories()
    except Exception:
        return []


def _territory_match(word):
    """the territory a quoted name stands for: its full name, or the start of one name only (at least 4 letters), any
    case, spaces and punctuation ignored ("Europe" for "Europe, Africa and Middle East"); ValueError otherwise"""
    names = _territory_names()
    k = re.sub(r"[^a-z0-9]", "", word.lower())
    full = [n for n in names if re.sub(r"[^a-z0-9]", "", n.lower()) == k]
    if full:
        return full[0]
    part = [n for n in names if len(k) >= 4 and re.sub(r"[^a-z0-9]", "", n.lower()).startswith(k)]
    if len(part) == 1:
        return part[0]
    raise ValueError("\"%s\" is not a territory (territories: %s)" % (word, ", ".join('"%s"' % n for n in names)))
_VARS = {_norm(k): k for k, _ in VARIABLES}
_TOKEN = re.compile(r"\s*(?:(\d{4}-\d{1,2}(?:-\d{1,2})?)|(\$?[\d][\d,_]*(?:\.\d+)?)|(>=|<=|==|!=|<>|=|<|>)|([()])|([A-Za-z_][\w]*)"
                    r"|\"([^\"]*)\"|'([^']*)')")


def parse_condition(text):
    """a condition as a tree: ("or"/"and", a, b), ("not", a), ("cmp", op, left, right); a value is ("num", x),
    ("date", day) or ("var", name). ValueError with the reason when it cannot be read"""
    toks, pos, t = [], 0, text.strip()
    while pos < len(t):
        m = _TOKEN.match(t, pos)
        if not m or m.end() == pos:
            raise ValueError("cannot read the condition \"%s\" at \"%s\"" % (text, t[pos:].strip()))
        pos = m.end()
        if m.group(1):
            parts = [int(x) for x in m.group(1).split("-")]
            if not (1 <= parts[1] <= 12):
                raise ValueError("%s is not a month" % m.group(1))
            toks.append(("date", days_from_civil([parts[0], parts[1], parts[2] if len(parts) > 2 else 1])))
        elif m.group(2):
            toks.append(("num", float(m.group(2).replace("$", "").replace(",", "").replace("_", ""))))
        elif m.group(3):
            toks.append(("op", {"=": "==", "<>": "!="}.get(m.group(3), m.group(3))))
        elif m.group(4):
            toks.append(("par", m.group(4)))
        elif m.group(6) is not None or m.group(7) is not None:
            # build 56 (to-do 153): a name in quotes, compared with territory
            toks.append(("str", m.group(6) if m.group(6) is not None else m.group(7)))
        else:
            w = m.group(5)
            if w.lower() in ("and", "or", "not"):
                toks.append(("word", w.lower()))
            elif _norm(w) in _VARS:
                toks.append(("var", _VARS[_norm(w)]))
            else:
                raise ValueError("unknown name \"%s\" in a condition (names: %s)" % (w, ", ".join(k for k, _ in VARIABLES)))
    i = [0]

    def peek():
        return toks[i[0]] if i[0] < len(toks) else ("end", None)

    def take():
        i[0] += 1
        return toks[i[0] - 1]

    def expr():
        a = conj()
        while peek() == ("word", "or"):
            take()
            a = ("or", a, conj())
        return a

    def conj():
        a = neg()
        while peek() == ("word", "and"):
            take()
            a = ("and", a, neg())
        return a

    def neg():
        if peek() == ("word", "not"):
            take()
            return ("not", neg())
        if peek() == ("par", "("):
            # a parenthesis opens either a whole condition or the start of a comparison's left side
            save = i[0]
            take()
            try:
                a = expr()
                if take() != ("par", ")"):
                    raise ValueError
                if peek()[0] != "op":
                    return a
            except (ValueError, IndexError):
                pass
            i[0] = save
        return comparison()

    def value():
        k = take() if i[0] < len(toks) else ("end", None)
        if k[0] in ("num", "date", "var", "str"):
            return k
        raise ValueError("expected a number, a date or a name in \"%s\"" % text)

    def comparison():
        a = value()
        k = take() if i[0] < len(toks) else ("end", None)
        if k[0] != "op":
            raise ValueError("expected a comparison (>=, <=, >, <, =, !=) in \"%s\"" % text)
        b = value()
        dated = [x for x in (a, b) if x[0] == "date" or x == ("var", "date")]
        if dated and len(dated) != 2:
            raise ValueError("compare date only with a month or a day, as date >= 1948-01")
        texts = [x for x in (a, b) if x[0] == "str" or (x[0] == "var" and x[1] in _TEXT_VARS)]
        if texts:
            if len(texts) != 2 or not any(x[0] == "str" for x in texts) or not any(x[0] == "var" for x in texts):
                raise ValueError("compare territory only with a territory's name in quotes, as territory = \"Latin America\"")
            if k[1] not in ("==", "!="):
                raise ValueError("territory can only be tested with = or !=, as territory = \"Latin America\"")
            a, b = [("str", _territory_match(x[1])) if x[0] == "str" else x for x in (a, b)]
        return ("cmp", k[1], a, b)

    if not toks:
        raise ValueError("an if needs a condition")
    tree = expr()
    if i[0] != len(toks):
        raise ValueError("cannot read the condition \"%s\"" % text)
    return tree


def eval_condition(tree, vals):
    k = tree[0]
    if k == "or":
        return eval_condition(tree[1], vals) or eval_condition(tree[2], vals)
    if k == "and":
        return eval_condition(tree[1], vals) and eval_condition(tree[2], vals)
    if k == "not":
        return not eval_condition(tree[1], vals)
    _, op, a, b = tree
    x, y = [v[1] if v[0] != "var" else vals[v[1]] for v in (a, b)]
    if isinstance(x, str) or isinstance(y, str):
        # build 57 (to-do 164): an airline with several territories ("A + B") is in each of them
        same = bool({t.strip() for t in str(x).split("+")} & {t.strip() for t in str(y).split("+")}) if x and y else str(x) == str(y)
        return same == (op == "==")
    return {">=": x >= y, "<=": x <= y, ">": x > y, "<": x < y, "==": abs(x - y) < 1e-9, "!=": abs(x - y) >= 1e-9}[op]


def _names_in(tree, out):
    if tree[0] in ("or", "and"):
        _names_in(tree[1], out)
        _names_in(tree[2], out)
    elif tree[0] == "not":
        _names_in(tree[1], out)
    else:
        out += [v[1] for v in tree[2:] if v[0] == "var" and v[1] not in out]
    return out


def condition_values(p):
    """the numbers conditions test, for airline p today"""
    from . import reports as RP
    from . import regional as RG
    from . import simulation as SIM
    from .util import current_month_index
    mi = current_month_index()
    months = [mi - k for k in (1, 2, 3) if mi - k >= 1]
    prof = [RP.month_totals(p, m)["Profit"] for m in months]
    roles = role_counts(p)
    tot = max(1, roles["short"] + roles["long"])
    return {"profit_12_months": 12.0 * sum(prof) / len(prof) if prof else 0.0,
            "profit_last_month": prof[0] if prof else 0.0,
            "cash": S.players[p]["Cash"], "net_worth": SIM.net_worth(p),
            "fleet_size": float(len(A.aircraft_of(p))), "fleet_with_orders": float(roles["short"] + roles["long"]),
            "short_haul_share": 100.0 * roles["short"] / tot, "long_haul_share": 100.0 * roles["long"] / tot,
            "year": float(current_year()), "date": float(current_day()),
            # build 56 (to-do 153)
            "regional": 1.0 if RG.on_q() else 0.0, "territory": RG.territory_of(p) or ""}


def role_counts(p):
    """aircraft of each role, owned, on order and queued today; an aircraft an order will replace is left out (build 41)"""
    gone = A._trade_ins(p)
    types = ([a["Type"] for a in A.aircraft_of(p) if a["Id"] not in gone] + [o["Type"] for o in A.orders_of(p)]
             + [q["Args"]["Type"] for q in A.queued_actions(p, "BuyAircraft")])
    out = {"short": 0, "long": 0}
    for t in types:
        out[D.aircraft_role(t)] += 1
    return out


_cond_cache = {}


def _cond(text):
    if text not in _cond_cache:
        _cond_cache[text] = parse_condition(text)
    return _cond_cache[text]


def _choose(tree, vals, lines, path, used):
    for k, b in enumerate(tree["Branches"]):
        if b["Cond"] is None or eval_condition(_cond(b["Cond"]), vals):
            if b["Cond"] is not None:
                _names_in(_cond(b["Cond"]), used)
            first = tree["Branches"][0]["Cond"]
            path.append("if %s" % b["Cond"] if k == 0 else ("else if %s (of if %s)" % (b["Cond"], first) if b["Cond"] is not None
                                                            else "else (of if %s)" % first))
            for item in b["Body"]:
                if isinstance(item, dict):
                    _choose(item, vals, lines, path, used)
                else:
                    lines.append(item)
            return
        _names_in(_cond(b["Cond"]), used)
    path.append("no branch of if %s" % tree["Branches"][0]["Cond"])


def chosen_lines(pol, vals):
    """(lines of the branches that hold today, the branches as text, the names the conditions looked at)"""
    lines, path, used = [], [], []
    for text in pol.get("Blocks") or []:
        _, blocks = _split_blocks(text.splitlines(), [])
        for b in blocks:
            _choose(b["Tree"], vals, lines, path, used)
    return lines, path, used


def _value_text(k, v):
    if k == "date":
        return date_string(civil_from_days(int(v)))
    if k in ("profit_12_months", "profit_last_month", "cash", "net_worth"):
        return fmt_money(v)
    if k.endswith("_share"):
        return "%.0f%%" % v
    if k == "territory":
        return '"%s"' % v if v else "none (a Classic game)"
    return "%d" % v


def choose_branches(p):
    """build 41: at the start of the policy's day, which branch of each if block holds; kept in the player record (and so
    in saves) so every order follows the same branches all day; a change is logged"""
    pol = policy_base(p)
    if not pol.get("Blocks"):
        S.players[p].pop("PolicyBranches", None)
        return
    vals = condition_values(p)
    lines, path, used = chosen_lines(pol, vals)
    new = {"Lines": [[n, s] for n, s in lines], "Path": path}
    old = S.players[p].get("PolicyBranches")
    S.players[p]["PolicyBranches"] = new
    if not old or old.get("Path") != path:
        did = log_decision(p, "Policy", "act", "if", "follow " + "; ".join(path), "in force",
                           ", ".join("%s = %s" % (k, _value_text(k, vals[k])) for k in used))
        tell(p, "Policy: now follows " + "; ".join(path) + ".", did)


def _effective(base, lines):
    pol = {"Name": base["Name"], "Groups": dict(base.get("Groups") or {}), "Blocks": list(base.get("Blocks") or []),
           "Orders": {k: {"Mode": x["Mode"], "Settings": dict(x["Settings"]),
                          **({"Rules": [dict(r, Settings=dict(r["Settings"])) for r in x["Rules"]]} if "Rules" in x else {})}
                      for k, x in base["Orders"].items()}}
    keys = _order_keys()
    for n, s in lines:
        # an if branch's line changes the order's mode and the settings it names; the rest keep what the lines outside
        # the if blocks give (an Order aircraft rule in a branch is added to the rules)
        _apply_line(pol, s, n, [], None, keys)
    return pol


def _rules_mode(rules):
    ms = [r["Mode"] for r in rules]
    return "act" if "act" in ms else "suggest" if "suggest" in ms else "off"


def _setting_text(v):
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, float) and v == int(v) and abs(v) >= 1:
        return "%d" % v
    return "%g" % v if isinstance(v, float) else str(v)


def _snake(name):
    return re.sub(r"(?<!^)([A-Z])", r"_\1", name).lower()


def _settings_text(o, st):
    return ["%s=%s" % (_snake(k), "all" if (o["Key"], k, st.get(k, d)) == ("OrderAircraft", "Count", 0) else _setting_text(st.get(k, d)))
            for k, d, _ in o["Settings"]
            if _shown(o["Key"], k, st) and not (isinstance(d, str) and st.get(k, d) == "" and o["Key"] not in ("OrderAircraft", "Spend"))]


def order_lines(pol, o):
    """the policy's lines for order o, as the game writes them"""
    x = pol["Orders"].get(o["Key"], {"Mode": "off", "Settings": default_settings(o["Key"])})
    if o.get("Rules"):
        rules = x.get("Rules") or []
        return [" ".join([o["Key"], r["Mode"]] + _settings_text(o, r["Settings"])) for r in rules] or ["%s off" % o["Key"]]
    return [" ".join([o["Key"], x["Mode"]] + _settings_text(o, x["Settings"]))]


def text_with(pol, text):
    """build 54 (to-do 136, Richard: "LEAVE MY COMMENTS ALONE!"): the player's own text with only the lines changed that no
    longer say what the policy holds (a setting changed in the order boxes, a name). Comments, blank lines, the order of
    lines and the if blocks stay exactly as written; a changed line keeps its own comment at its end; an order the text
    lacks is added after the last order line once it differs from its default (off)"""
    from . import policytext as PT
    lines = text.split("\n")
    joined = []
    probs = []
    base, _ = _split_blocks(_join_wrapped(lines, joined), probs)
    keys = _order_keys()
    full = _complete(pol)
    inside = PT.orders_in_blocks(full)
    where = {}                   # order key -> line numbers (1-based) of its lines outside the blocks
    last = 0
    for n, s in base:
        m = re.match(r"(?i)name\s*[=:]\s*(.*)$", s)
        if m:
            if m.group(1).strip() != full.get("Name", ""):
                lines[n - 1] = _with_comment("name = " + full.get("Name", ""), lines[n - 1])
            last = max(last, n)
            continue
        g = _GROUP.match(s)
        if g:
            v = full.get("Groups", {}).get(g.group(1))
            if v is not None and " ".join(g.group(2).split()) != v:
                lines[n - 1] = _with_comment("%s = %s" % (g.group(1), v), lines[n - 1])
            last = max(last, n)
            continue
        t = _tokens(s)
        k = keys.get(_norm(t[0])) if t else None
        if k:
            where.setdefault(k, []).append(n)
            last = max(last, n)
    drop = set()
    for o in ORDERS:
        k = o["Key"]
        if k in inside:
            continue
        want = order_lines(full, o)
        ns = where.get(k)
        if not ns:
            # an order the text lacks is left out while it is as an empty text leaves it (off, its defaults); changed
            # in the order boxes, it is added after the last order line
            if want == order_lines(_complete(blank_policy("")), o):
                continue
            lines.insert(last, "\n".join(want)) if last else lines.append("\n".join(want))
            return text_with(pol, "\n".join(lines))
        joined_text = "\n".join(_join_wrapped(lines, [])[n - 1] for n in ns)
        one = blank_policy("")
        for i, s2 in enumerate(joined_text.split("\n")):
            _apply_line(one, s2.split("#", 1)[0].strip(), i + 1, [], set(), keys)
        have = order_lines(_complete(one), o)
        if have == want:
            continue
        lines[ns[0] - 1] = _with_comment("\n".join(want), lines[ns[0] - 1])
        for n in ns[1:]:
            drop.add(n)
        for n in ns:
            # wrapped lines joined to a changed line go with it: those up to the next line read on its own
            nxt = min([m for m, _ in base if m > n] + [len(lines) + 1])
            drop.update(j for j in joined if n < j < nxt)
    return "\n".join(x for i, x in enumerate(lines, start=1) if i not in drop)


def _with_comment(new, old):
    """new text for a line, keeping the comment at the end of the old one"""
    c = old.split("#", 1)
    return new + ("  #" + c[1] if len(c) > 1 and c[0].strip() else "")


def policy_to_text(pol):
    from . import policytext as PT
    if pol.get("Text"):
        # build 54 (to-do 136): the player's own text, changed only where the policy no longer matches it
        return text_with(pol, pol["Text"])
    out = ["# AirlineSim policy: one order per line: order, mode (off, suggest or act), settings", "name = " + pol.get("Name", "")]
    for g, v in (pol.get("Groups") or {}).items():
        out.append("%s = %s" % (g, v))
    inside = PT.orders_in_blocks(pol)
    for o in ORDERS:
        if o["Key"] in inside:
            # build 46: an order the if blocks set is written there only
            continue
        x = pol["Orders"].get(o["Key"], {"Mode": "off", "Settings": default_settings(o["Key"])})
        if o.get("Rules"):
            rules = x.get("Rules") or []
            if not rules:
                out.append("%s off" % o["Key"])
            for r in rules:
                out.append(" ".join([o["Key"], r["Mode"]] + _settings_text(o, r["Settings"])))
            continue
        out.append(" ".join([o["Key"], x["Mode"]] + _settings_text(o, x["Settings"])))
    for b in pol.get("Blocks") or []:
        # build 41: if blocks are kept as written, after the orders they change
        out += ["", b]
    return "\n".join(out) + "\n"


def _shown(key, setting, settings):
    """build 36 (G7): a setting that does nothing is left out of the text (ferry_margin while ferry is off); text read back
    gives it its default"""
    if key == "RouteIdle" and setting == "FerryMargin" and settings.get("Ferry") is False:
        return False
    if key == "RouteIdle" and setting in ("Express", "Budget") and settings.get("MaxStops", 2) <= 2:
        return False
    if key == "Replace" and setting in ("SameRole", "CloseRoutes") and not settings.get(setting):
        return False
    if key == "Replace" and setting in ("MinShortRoutes", "MinLongRoutes") and not settings.get("CloseRoutes"):
        return False
    return True


def _old_dict_q(pol):
    """build 46: a policy (as kept in a game saved by builds 39-45) with the old buying orders"""
    from . import policytext as PT
    o = pol.get("Orders") or {}
    return any(k in o for k in PT.OLD_KEYS) or any(PT.has_old(b) for b in pol.get("Blocks") or [])


def _old_dict_text(pol):
    """the text of a policy kept by builds 39-45, its old buying orders included, for convert_old"""
    out = ["name = " + pol.get("Name", "")] + ["%s = %s" % (g, v) for g, v in (pol.get("Groups") or {}).items()]
    for k, x in (pol.get("Orders") or {}).items():
        if not isinstance(x, dict) or (k not in ORDER_BY_KEY and k not in OLD_BY_KEY):
            continue
        o = defs(k)
        if o.get("Rules"):
            for r in x.get("Rules") or []:
                st = {kk: v for kk, v, _ in o["Settings"]}
                st.update(r.get("Settings") or {})
                out.append(" ".join([k, r.get("Mode", "act")] + _settings_text(o, st)))
            continue
        if x.get("Mode", "off") == "off" and k in OLD_BY_KEY:
            continue
        st = {kk: v for kk, v, _ in o["Settings"]}
        st.update(x.get("Settings") or {})
        out.append(" ".join([k, x.get("Mode", "off")] + _settings_text(o, st)))
    return "\n".join(out + [""] + list(pol.get("Blocks") or [])) + "\n"


def _complete(pol):
    """the policy with every order present and every setting filled in"""
    if _old_dict_q(pol):
        pol = parse_policy(_old_dict_text(pol))[0]
    out = blank_policy(pol.get("Name", ""))
    out["Groups"] = dict(pol.get("Groups") or {})
    if pol.get("Blocks"):
        out["Blocks"] = [str(b) for b in pol["Blocks"]]
    if pol.get("Text"):
        out["Text"] = str(pol["Text"])      # build 54 (to-do 136): the text as the player wrote it, comments and all
    for k, x in (pol.get("Orders") or {}).items():
        if k in out["Orders"] and isinstance(x, dict):
            if x.get("Mode") in MODES:
                out["Orders"][k]["Mode"] = x["Mode"]
            ren = RENAMED.get(k, {})
            out["Orders"][k]["Settings"].update({ren.get(s, s): v for s, v in (x.get("Settings") or {}).items()
                                                 if ren.get(s, s) in out["Orders"][k]["Settings"]})
            if ORDER_BY_KEY[k].get("Rules"):
                rules = []
                for r in x.get("Rules") or []:
                    st = default_settings(k)
                    st.update({s: v for s, v in (r.get("Settings") or {}).items() if s in st})
                    rules.append({"Mode": r.get("Mode") if r.get("Mode") in MODES else "act", "Settings": st})
                out["Orders"][k]["Rules"] = rules
                out["Orders"][k]["Mode"] = _rules_mode(rules)
    return out


# ---------- build 39: airport lists (Buy these first, Gateways) ----------
def _split_top(text):
    """top-level comma-separated parts of a list text: "(A, B), ((C)), D" -> ["(A, B)", "((C))", "D"]"""
    parts, cur, depth = [], "", 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def expand(names, groups, probs=None, where="", _seen=()):
    """airport codes of a list of names: an airport code, a group's name (its airports, in order, groups inside it
    expanded too) or, since build 44 (to-do 91), an airport's name (New Orleans, Azores); unknown names are reported in
    probs, with the closest airport names"""
    gl = {k.lower(): (k, v) for k, v in (groups or {}).items()}
    out = []
    for nm in names:
        nm = nm.strip().strip("()").strip()
        if not nm:
            continue
        if D.airport_exists_q(nm.upper()):
            if nm.upper() not in out:
                out.append(nm.upper())
        elif nm.lower() in gl:
            gname, gtext = gl[nm.lower()]
            if gname.lower() in _seen:
                if probs is not None:
                    probs.append("%sgroup %s includes itself" % (where, gname))
                continue
            for c in expand(_split_top(gtext.strip()[1:-1] if gtext.strip().startswith("(") else gtext), groups, probs, where,
                            _seen + (gname.lower(),)):
                if c not in out:
                    out.append(c)
        elif D.airport_code_of(nm):
            if D.airport_code_of(nm) not in out:
                out.append(D.airport_code_of(nm))
        elif probs is not None:
            near = D.airport_suggestions(nm)
            probs.append("%s\"%s\" is not an airport (code or name) nor a group%s" % (
                where, nm, ": did you mean %s?" % " or ".join(near) if near else ""))
    return out


ALERT_WORDS = {"alert": "once", "alertonce": "once", "alertalways": "always"}


def list_entries(text, groups, probs=None, where=""):
    """entries of a Buy these first list: [{"Text", "Airports", "All" (buy every one), "Alert" ("", "once" or "always":
    stop and ask)}]"""
    out = []
    for part in _split_top(text or ""):
        allq = part.startswith("((") and part.endswith("))")
        inner = part[2:-2] if allq else (part[1:-1] if part.startswith("(") and part.endswith(")") else part)
        names = [x.strip() for x in _split_top(inner)]
        # build 43 (78.2): Alert (or AlertOnce) stops the clock only the first time the entry is stuck; AlertAlways
        # every month it is stuck (build 39-42's Alert)
        flags = [x.lower() for x in names if x.lower() in ALERT_WORDS]
        alert = ALERT_WORDS[flags[-1]] if flags else ""
        names = [x for x in names if x.lower() not in ALERT_WORDS]
        before = len(probs) if probs is not None else 0
        aps = expand(names, groups, probs, where)
        if aps:
            out.append({"Text": " ".join(part.split()), "Airports": aps, "All": allq, "Alert": alert})
        elif probs is not None and names and len(probs) == before:
            probs.append("%sentry %s names no airport" % (where, part))
    return out


def policy_problems(pol):
    """build 39: mistakes in the airport lists and rules, so a policy with them is not taken"""
    probs = []
    groups = pol.get("Groups") or {}
    for g in groups:
        expand([g], groups, probs, "group %s: " % g)
    o = pol["Orders"]
    list_entries(o["BuyFirst"]["Settings"].get("List", ""), groups, probs, "BuyFirst: ")
    list_entries(o["Gateways"]["Settings"].get("Chains", ""), groups, probs, "Gateways: ")
    if "Serve" in o:
        if not serve_all_q(o["Serve"]["Settings"].get("Cities", "")):
            list_entries(o["Serve"]["Settings"].get("Cities", ""), groups, probs, "Serve: ")
        sv = str(o["Serve"]["Settings"].get("Types", "all"))
        if sv.strip().lower() not in ("all", "any", "") and S.data:
            bad = [x for x in re.split(r"[,\s]+", sv) if x and x not in S.data.get("AircraftTypes", {})]
            if bad:
                probs.append("Serve: types=%s: no aircraft type %s (types: %s, or all)" % (sv, ", ".join(bad), ", ".join(D.aircraft_type_names())))
        if int(o["Serve"]["Settings"].get("SettleMonths", 1)) < 0:
            probs.append("Serve: settle_months must be 0 or more, such as settle_months=1")
    for i, r in enumerate(o["BuyAlso"].get("Rules") or [], start=1):
        # build 46: "BuyAlso off" with no list is how a policy says it has no extra lists (every order is named)
        if not r["Settings"].get("List", "").strip() and r["Mode"] != "off":
            probs.append("BuyAlso list %d: give its airports, as list=(New Orleans, HOU)" % i)
        list_entries(r["Settings"].get("List", ""), groups, probs, "BuyAlso list %d: " % i)
    fr = o["Gateways"]["Settings"].get("From", "")
    if fr and not re.fullmatch(r"\d{4}-\d{1,2}", fr):
        probs.append("Gateways: from=%s: give a month as 1947-06, or leave it empty" % fr)
    mx = o["Mix"]["Settings"]
    if o["Mix"]["Mode"] != "off" and (not (0 <= mx["Short"] <= 100 and 0 <= mx["Long"] <= 100) or abs(mx["Short"] + mx["Long"] - 100) > 1e-6):
        probs.append("Mix: short=%g long=%g: give two percentages that add up to 100, such as short=20 long=80" % (mx["Short"], mx["Long"]))
    if mx["MaxTradedPerMonth"] < 0:
        probs.append("Mix: max_traded_per_month=%d: give 0 (no limit) or more" % mx["MaxTradedPerMonth"])
    sp = o["Spend"]["Settings"]
    if not (0 < sp["Share"] <= 1):
        probs.append("Spend: share=%g: give a share above 0 and at most 1, such as share=0.5" % sp["Share"])
    if sp["Days"] and not re.fullmatch(r"\s*\d{1,2}(\s*,\s*\d{1,2})*\s*", sp["Days"]):
        probs.append("Spend: days=%s: give days of the month as 1, 15, or leave it empty for every day" % sp["Days"])
    if sp["MaxOnOrder"] < 0 or sp["PerAircraft"] < 0:
        probs.append("Spend: max_on_order and per_aircraft must be 0 or more, such as max_on_order=6 (0: no limit)")
    ch = o["Choose"]["Settings"]
    if ch["PaybackMonths"] <= 0:
        probs.append("Choose: payback_months=%g: give a number of months above 0 (999: the most profit whatever the price)" % ch["PaybackMonths"])
    if ch["Types"].strip().lower() != "all" and S.data:
        bad = [x for x in re.split(r"[,\s]+", ch["Types"]) if x and x not in S.data.get("AircraftTypes", {})]
        if bad:
            probs.append("Choose: types=%s: no aircraft type %s (types: %s, or all)" % (ch["Types"], ", ".join(bad), ", ".join(D.aircraft_type_names())))
    ex = o["ExpandByRange"]["Settings"]
    if ex.get("Regions", "any") not in ("any", "home") and S.data:
        bad = [x for x in re.split(r"[,\s]+", ex["Regions"]) if x and x not in D.regions()]
        if bad:
            probs.append("ExpandByRange: regions=%s: no region %s; write any, home, or regions from this list, separated by "
                         "commas: %s" % (ex["Regions"], ", ".join(bad), ", ".join(D.regions())))
    tl = o["TrimLosers"]["Settings"]
    if tl["SettleMonths"] < 0 or tl["MoveAfter"] < 0 or tl["SellAfter"] < 1:
        probs.append("TrimLosers: settle_months=%d move_after=%d sell_after=%d: settle_months and move_after must be 0 or more, "
                     "sell_after 1 or more" % (tl["SettleMonths"], tl["MoveAfter"], tl["SellAfter"]))
    return probs


_parsed = {}


def preset_policy(name):
    """a built-in preset as a policy (read only: callers copy it before changing it)"""
    name = preset_alias(name)
    if name not in _parsed:
        _parsed[name] = parse_policy(PRESETS[name])[0]
    return _parsed[name]


# build 59 (Richard's answer E (a), 6 Nov): the computers play Autopilot too, so every airline starts with the same policy;
# the Computer preset (their play in builds 47-58) stays a preset anyone may load
COMPUTER_PRESET = "Autopilot"


def default_policy(p):
    return preset_policy(COMPUTER_PRESET if computer_q(p) else "Off")


def start_computer(p):
    """build 59 (answer E): a new game's computer airline is given its preset at once, so a computer with no Policy is
    known to come from a save made before build 59 (upgrade_computers pins the Computer preset on it)"""
    S.players[p]["Policy"] = _complete(preset_policy(COMPUTER_PRESET))
    vary_computer(p)


# to-do 351 (Richard 13 Nov 2026: "it would be good to have the computer players vary a bit"): each computer airline of a
# new game gets its own few settings of the preset, drawn from the game's seed and the airline's number, so two computers
# at the same home no longer play move for move alike. (setting, order, the preset's value, rounded to)
VARIED = [("Short", "Mix", 50.0, 1.0), ("PaybackMonths", "Choose", 24.0, 1.0), ("Amount", "Reserve", 25000.0, 1000.0),
          ("FerryMargin", "RouteIdle", 0.2, 0.01)]


def variety_config():
    return S.config.get("ComputerVariety") or {}


def vary_computer(p):
    """to-do 351: the computer p's settings of Mix short (and long), Choose payback_months, Reserve amount and Route idle
    ferry_margin, each the preset's value times a number drawn evenly between 1 - Spread and 1 + Spread (ComputerVariety
    in config.json; a game saved without the key has no variety). Kept in the airline's Variety"""
    import random
    vc = variety_config()
    if not vc.get("On"):
        return {}
    spread = max(0.0, min(0.9, float(vc.get("Spread", 0.25))))
    rng = random.Random(int(S.config.get("RandomSeed", 0)) * 1009 + int(p[1:]) * 7919 + 351)
    orders = S.players[p]["Policy"]["Orders"]
    got = {}
    for key, order, base, step in VARIED:
        st = (orders.get(order) or {}).get("Settings")
        if st is None or key not in st:
            continue
        st[key] = round(round(base * rng.uniform(1.0 - spread, 1.0 + spread) / step) * step, 2)
        got["%s %s" % (order, key)] = st[key]
        if order == "Mix":
            st["Long"] = 100.0 - st["Short"]
    taste = max(0.0, min(0.5, float(vc.get("Taste", 0.1))))
    if taste:
        got["ExpandByRange taste"] = taste
    S.players[p]["Variety"] = got
    return got


def taste(p, code):
    """to-do 351: how much the computer p likes the airport code when Expand by range ranks the airports to buy rights at:
    a number drawn evenly between 1 - Taste and 1 + Taste (ComputerVariety.Taste, 0.1) from the game's seed, the airline
    and the airport; 1 for an airline without variety (every human airline)"""
    ts = (S.players.get(p) or {}).get("Variety", {}).get("ExpandByRange taste", 0.0)
    if not ts:
        return 1.0
    import random
    return 1.0 + ts * random.Random("%s:%s:%s" % (S.config.get("RandomSeed", 0), p, code)).uniform(-1.0, 1.0)


def policy_base(p):
    """the policy as the player set it (if blocks not applied): what the Policy page edits and a preset saves. Build 46: a
    policy saved by builds 39-45 is converted to today's orders once, and the airline is told what changed"""
    pol = S.players[p].get("Policy")
    if isinstance(pol, dict) and _old_dict_q(pol):
        from . import policytext as PT
        conv = []
        text, conv = PT.convert_old(_old_dict_text(pol))
        _, fixed, added = PT.check(text, allow_missing=True)
        new, probs = parse_policy(fixed)
        S.players[p]["Policy"] = pol = _complete(new)
        S.players[p].pop("PolicyBranches", None)
        log_message(p, "%s: policy \"%s\" written in build 46's buying orders: %s." % (
            player_name(p), pol["Name"] or "unnamed", "; ".join(conv + added + probs) or "nothing else changed"))
    return _complete(pol) if isinstance(pol, dict) else default_policy(p)


def all_off_q(p):
    """build 67a (to-do 218): the airline's policy has every order off and no if blocks: nothing is done for it"""
    base = policy_base(p)
    return not base.get("Blocks") and all(o.get("Mode") == "off" for o in base["Orders"].values())


def policy_of(p):
    """the policy in force today: the player's policy with the lines of the if branches that hold (build 41)"""
    base = policy_base(p)
    if not base.get("Blocks"):
        return base
    br = S.players[p].get("PolicyBranches")
    lines = [tuple(x) for x in br["Lines"]] if isinstance(br, dict) else chosen_lines(base, condition_values(p))[0]
    return _effective(base, lines) if lines else base


def mode(p, key):
    return policy_of(p)["Orders"][key]["Mode"]


def settings(p, key):
    return policy_of(p)["Orders"][key]["Settings"]


def share_weight(p):
    """Choose share: the weight of revenue beside profit in what a route is worth (0: profit alone)"""
    try:
        return max(0.0, min(1.0, float(settings(p, "Choose").get("Share", 0.0) or 0.0)))
    except (TypeError, ValueError, KeyError):
        return 0.0


def worth(p, proj):
    """what a projection (pricing's {"Profit", "Revenue", ...}) is worth to airline p: its profit, plus Choose share times
    its revenue"""
    w = share_weight(p)
    return proj["Profit"] + w * proj.get("Revenue", 0.0) if w > 0 else proj["Profit"]


def set_policy(p, pol):
    """takes effect from the next day's run"""
    if p not in S.players:
        return A.reject("unknown player")
    pol = _complete(pol)
    if pol.get("Text"):
        pol["Text"] = text_with(pol, pol["Text"])       # build 54 (to-do 136): the player's text kept in step
    S.players[p]["Policy"] = pol
    S.players[p].pop("PolicyBranches", None)
    pol = S.players[p]["Policy"]
    on = ["%s %s" % (o["Key"], pol["Orders"][o["Key"]]["Mode"]) for o in ORDERS if pol["Orders"][o["Key"]]["Mode"] != "off"]
    log_message(p, "%s: policy \"%s\" in force from today's end (%s)." % (player_name(p), pol["Name"] or "unnamed",
                                                                         ", ".join(on) if on else "every order off"))
    return "Policy \"%s\" set: %s" % (pol["Name"] or "unnamed", ", ".join(on) if on else "every order off")


def set_policy_text(p, text, retry=None, strict=False):
    """sets the policy from its text; refused with the problems if it has any. build 45 (Richard, 25 Oct): an order line
    that repeats an earlier one is commented out in retry["text"], for the Policy page to show, and the player picks.
    Build 46 (to-do 107): text with the buying orders of builds 39-45 is converted (and an order it lacks is added, off);
    strict (the Policy page): every order must be accounted for (policytext), else it is refused and retry["text"] holds the
    text with the fix inserted and marked, for the player to check and press OK"""
    from . import policytext as PT
    conv = []
    text, repriced = drop_reprice(text)     # build 72: the Reprice line becomes a note
    old = PT.has_old(text)
    if old:
        text, conv = PT.convert_old(text)
    joined = []
    pol, probs = parse_policy(text, joined)
    if probs:
        dups = [int(m.group(1)) for m in (re.match(r"line (\d+): \w+ appears twice$", x) for x in probs) if m]
        msg = "policy not changed: " + "; ".join(probs)
        if dups:
            lines = text.split("\n")
            for n in dups:
                # the repeated line, and the wrapped lines joined to it, become notes
                i = n - 1
                while True:
                    lines[i] = "# " + lines[i]
                    i += 1
                    while i < len(lines) and not lines[i].split("#", 1)[0].strip() and (i + 1) not in joined:
                        i += 1
                    if i >= len(lines) or (i + 1) not in joined:
                        break
            if retry is not None:
                retry["text"] = "\n".join(lines)
            msg += (". Your addition has been commented out. Pick which line you want to keep and press [Use this policy for now]."
                    if len(dups) == 1 else ". Your additions have been commented out. Pick which lines you want to keep and "
                    "press [Use this policy for now].")
        elif old and retry is not None:
            retry["text"] = text
        return A.reject(msg)
    added = []
    if strict or old:
        cprobs, fixed, added = PT.check(text, allow_missing=old)
        if cprobs:
            if retry is not None:
                retry["text"] = fixed
                retry["fix"] = True
            return A.reject("policy not changed: %s. The fix is in the box, marked with # added: check it, change the values if "
                            "you like, and press OK (Discard keeps the policy as it was)" % "; ".join(cprobs))
        if old:
            pol, probs = parse_policy(fixed)
    # build 44 (to-do 89b): an order that was on and is left out of the new text is off: say so, as a warning (build 46: an
    # order set in the if blocks is not left out)
    before = policy_base(p)
    inside = PT.orders_in_blocks(pol)
    off = [o["Title"] for o in ORDERS if before["Orders"][o["Key"]]["Mode"] != "off" and pol["Orders"][o["Key"]]["Mode"] == "off"
           and o["Key"] not in inside and o["Key"] not in PT.orders_in_blocks(before)]
    # build 54 (to-do 136): the text is kept as written, comments and all, and shown back on the Policy page
    pol["Text"] = fixed if old else text
    res = set_policy(p, pol)
    if conv or added:
        res += "; written in today's orders: " + "; ".join(conv + added)
    if repriced:
        res += "; line %s: Reprice is no longer needed (made a note): the Months column of the Players table re-prices a " \
               "route whenever its aircraft change" % _and_list([str(n) for n in repriced])
    if joined:
        res += "; line%s %s joined to the line above (a wrapped line)" % ("s" if len(joined) > 1 else "", _and_list([str(n) for n in joined]))
    if off:
        res += "; \u26a0 turned off: %s" % ", ".join(off)
    return res + "".join("; \u26a0 " + w.rstrip(".") for w in range_warnings(p, pol) + serve_entry_warnings(pol)
                                             + gateways_notation_warnings(pol))


def _and_list(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def longest_range():
    """the longest range of the aircraft types on sale or announced (build 44: the range check of to-do 90)"""
    y, m = current_date()[:2]
    return max([D.aircraft_type(t)["Range"] for t in D.aircraft_type_names()
                if D.aircraft_type(t)["Release"] <= y or (D.aircraft_type(t)["Release"] == y + 1 and m >= 7)] + [0])


def reads_as(text, groups, chains=False):
    """build 44 (to-do 91): a rights list as the game reads it, each airport as "New Orleans (MSY)": a Buy these first or
    Buy also list as "A or B; then all of C, D", Gateways chains as "(A, B, C); (D, E)"; "" for an empty list"""
    out = []
    for e in list_entries(text or "", groups, []):
        names = [D.name_and_code(c) for c in e["Airports"]]
        if not names:
            continue
        if chains:
            out.append("(%s)" % ", ".join(names))
        else:
            out.append((("all of " + ", ".join(names)) if e["All"] else " or ".join(names))
                       + {"once": " (Alert)", "always": " (AlertAlways)"}.get(e["Alert"], ""))
    return "; ".join(out) if chains else "; then ".join(out)


_COUNT_WORDS = {2: "both", 3: "all three", 4: "all four", 5: "all five", 6: "all six", 7: "all seven", 8: "all eight"}


def single_entry_warning(e, needed):
    """build 59 (item 9, Richard's words): a Buy these first entry of several airports in single parentheses buys only one
    of them; needed = the ones Serve needs"""
    inner = ", ".join(e["Airports"])
    if len(needed) == len(e["Airports"]):
        need = _COUNT_WORDS.get(len(needed), "all %d" % len(needed))
    else:
        need = _and_list(list(needed))
    return ("(%s) with only single parentheses buys only the first one available. Serve needs %s; write either %s with no "
            "parentheses or ((%s)) with double parentheses." % (inner, need, inner, inner))


def gateways_notation_warnings(pol):
    """build 59 (item 8, Richard's choice (a)): Gateways chains are written in double parentheses, as Buy these first's
    buy-every-one entries; a chain in single parentheses is still read as a chain, and the page suggests the double form"""
    o, groups = pol["Orders"], pol.get("Groups")
    single = [e for e in list_entries(o["Gateways"]["Settings"].get("Chains", ""), groups) if not e["All"] and len(e["Airports"]) > 1]
    if not single:
        return []
    return ["Gateways reads %s as %s; write %s, with double parentheses, as in Buy these first, where ((...)) means every one "
            "in order" % (_and_list(["(" + ", ".join(e["Airports"]) + ")" for e in single]),
                          "a chain" if len(single) == 1 else "chains",
                          _and_list(["((" + ", ".join(e["Airports"]) + "))" for e in single]))]


def serve_entry_warnings(pol):
    """build 59 (item 9): Buy these first and Buy also entries that name a Serve city among other airports in single
    parentheses: the entry buys only the first one available, so Serve may wait for rights that never come"""
    o, groups = pol["Orders"], pol.get("Groups")
    if "Serve" not in o or o["Serve"]["Mode"] == "off":
        return []
    cities = []
    if serve_all_q(o["Serve"]["Settings"].get("Cities", "")):
        return []
    for e in list_entries(o["Serve"]["Settings"].get("Cities", ""), groups):
        cities += [c for c in e["Airports"] if c not in cities]
    lists = [o["BuyFirst"]["Settings"].get("List", "")] if o["BuyFirst"]["Mode"] != "off" else []
    lists += [r["Settings"].get("List", "") for r in o["BuyAlso"].get("Rules") or [] if r["Mode"] != "off"]
    out = []
    for text in lists:
        for e in list_entries(text, groups):
            needed = [c for c in e["Airports"] if c in cities]
            if not e["All"] and len(e["Airports"]) > 1 and needed and not (len(needed) == 1 and needed[0] == e["Airports"][0]):
                w = single_entry_warning(e, needed)
                if w not in out:
                    out.append(w)
    return out


def range_warnings(p, pol):
    """build 44 (to-do 90, from the design): airports on the rights lists that nothing the airline holds, or lists before
    them, is within reach of (the longest range on sale or announced), each with an airport that would link it. A warning
    only: it never holds back a purchase"""
    from .util import home_base
    rng = longest_range()
    if rng <= 0:
        return []
    o, groups = pol["Orders"], pol.get("Groups")
    seq = [e["Airports"] for e in list_entries(o["BuyFirst"]["Settings"].get("List", ""), groups)] if o["BuyFirst"]["Mode"] != "off" else []
    if o["Gateways"]["Mode"] != "off":
        seq += [e["Airports"] for e in list_entries(o["Gateways"]["Settings"].get("Chains", ""), groups)]
    for r in o["BuyAlso"].get("Rules") or []:
        if r["Mode"] != "off":
            seq += [e["Airports"] for e in list_entries(r["Settings"].get("List", ""), groups)]
    known = set(A.held_airports(p)) | {home_base(p)}
    out = []
    for entry in seq:
        for c in entry:
            if c in known:
                continue
            if min(distance(c, k) for k in known) > rng:
                links = sorted((distance(x, c), x) for x in D.airport_codes()
                               if x != c and distance(x, c) <= rng and min(distance(x, k) for k in known) <= rng)
                w = "%s: nothing you hold or list before it is within %s miles (the longest range on sale or announced)" % (
                    D.name_and_code(c), "{:,}".format(int(rng)))
                if links:
                    x = links[0][1]
                    k = min(known, key=lambda k: distance(x, k))
                    w += "; %s (%s miles from it) would link it to %s" % (D.name_and_code(x), "{:,}".format(int(round(links[0][0]))), k)
                else:
                    w += "; no single airport links it: list airports on the way before it"
                out.append(w)
            known.add(c)
    return out


def start_with_preset(p, name):
    """build 43 (to-do 79): a new game's airline takes preset name as its policy; gives a problem text, or "" """
    text = preset_text(name)
    if not text:
        return "%s: no policy named %s; it starts with the policy of its type" % (player_name(p), name)
    from . import policytext as PT
    if PT.has_old(text):
        text = PT.check(PT.convert_old(text)[0], allow_missing=True)[1]
    pol, probs = parse_policy(text)
    if probs:
        return "%s: policy %s not used (%s)" % (player_name(p), name, "; ".join(probs))
    S.players[p]["Policy"] = _complete(pol)
    return ""


def on_type_change(p, typ):
    """a player switched to Computer plays Autopilot (build 59; the Computer preset in builds 47-58, Classic before); a human
    keeps the policy it had"""
    if typ == "Computer":
        S.players[p]["Policy"] = _complete(preset_policy(COMPUTER_PRESET))


# ---------- presets: built in, plus the ones players save in the game's own policies folder ----------
def policies_dir():
    return os.path.join(ROOT, "policies")


def preset_names():
    saved = []
    if os.path.isdir(policies_dir()):
        saved = sorted(f[:-4] for f in os.listdir(policies_dir()) if f.endswith(".txt") and f[:-4] not in PRESETS)
    return list(PRESETS) + saved


def preset_text(name):
    name = preset_alias(name)
    if name in PRESETS:
        return PRESETS[name]
    fn = os.path.join(policies_dir(), name + ".txt")
    if re.fullmatch(r"[\w \-]+", name or "") and os.path.isfile(fn):
        with open(fn, encoding="utf-8") as f:
            return f.read()
    return None


def save_preset(name, text):
    nm = (name or "").strip()
    if not re.fullmatch(r"[\w \-]+", nm):
        return A.reject("use letters, digits, spaces, - and _ only in a policy name")
    if nm in PRESETS or nm in RENAMED_PRESETS:      # build 72: an old name too
        return A.reject("\"%s\" is a built-in policy; save under another name" % nm)
    pol, probs = parse_policy(text)
    if probs:
        return A.reject("policy not saved: " + "; ".join(probs))
    pol["Name"] = nm
    os.makedirs(policies_dir(), exist_ok=True)
    fn = os.path.join(policies_dir(), nm + ".txt")
    with open(fn, "w", encoding="utf-8") as f:
        f.write(policy_to_text(pol))
    return "Policy saved as " + fn


# =====================================================================
#  Decision log, suggestions
# =====================================================================

def log_decision(p, order, md, subject, action, result, reason, runners=None):
    did = "D%d" % next_number("Decision")
    # to-do 420 (Richard 18 Nov 2026): routes named with their airports, as they are on the day
    action, reason = with_route_airports(action), with_route_airports(reason)
    if isinstance(subject, str):
        subject = with_route_airports(subject)
    log = S.players[p].setdefault("DecisionLog", [])
    log.append({"Id": did, "Day": current_day(), "Date": list(current_date()), "Order": order, "Mode": md, "Subject": subject,
                "Action": action, "Result": result, "Reason": reason, "RunnersUp": [with_route_airports(x) for x in runners or []]})
    if len(log) > LOG_KEPT:
        del log[:len(log) - LOG_KEPT]
    return did


def note_intervention(p, label, text, admin=False):
    """build 55 (to-do 152): a hand action taken while acting as a computer airline is an intervention: it is told in
    the airline's messages, kept in its decision log (order "Intervention") and counted for the Claude export. The
    computer goes on playing by its policy. Build 56 (to-do 159, Richard): a hand action on a human airline goes into its
    decision log too, as order "By hand" (no message: the player did it), and so does the Game Admin's change to a
    computer's policy (an intervention by the Game Admin)"""
    words = label.replace("_", " ")
    if not computer_q(p):
        return log_decision(p, "By hand", "by hand", words, words, text, "done by hand by the player")
    did = log_decision(p, "Intervention", "by hand", words, words, text,
                       "done by the Game Admin while viewing this computer airline" if admin
                       else "done by hand while acting as this computer airline")
    S.players[p]["Interventions"] = S.players[p].get("Interventions", 0) + 1
    log_message(p, "Intervention by hand: %s (%s). The airline goes on playing by its policy." % (words, text), why=did)
    return did


def decision_log(p):
    return S.players[p].get("DecisionLog", [])


def tell(p, text, why):
    """a game message with a Why? link to its decision-log entry. Computer airlines send none (their actions still send
    the usual messages, and the Game Admin reads their decision log), so their policies do not crowd the Messages page."""
    if computer_q(p):
        return
    log_message(p, text, why=why)


def suggestions(p):
    return S.players[p].setdefault("PolicySuggestions", [])


def _suggest(p, key, order, text, plan, why):
    lst = [s for s in suggestions(p) if s["Key"] != key]
    lst.append({"Id": "S%d" % next_number("Suggestion"), "Key": key, "Order": order, "Day": current_day(),
                "Date": list(current_date()), "Text": text, "Plan": plan, "Why": why})
    S.players[p]["PolicySuggestions"] = lst
    S.players[p]["PolicySuggested"] = S.players[p].get("PolicySuggested", 0) + 1


def _drop_suggestion(p, key):
    S.players[p]["PolicySuggestions"] = [s for s in suggestions(p) if s["Key"] != key]


def _skipped_q(p, key):
    until = S.players[p].get("PolicySkip", {}).get(key)
    return until is not None and until >= current_day()


# =====================================================================
#  Route every idle aircraft
# =====================================================================

def _queued_aircraft(p):
    return {q["Args"]["Aircraft"] for q in S.queue if q["Player"] == p and "Aircraft" in q["Args"]}


def idle_aircraft(p):
    """aircraft with nothing to fly: idle, or not at an airport of their route (Blocked), with no route change waiting"""
    busy = _queued_aircraft(p)
    return [a for a in A.aircraft_of(p) if a["Status"] in ("Idle", "Blocked") and not a["Pending"] and a["Id"] not in busy
            and not a.get("NextRoute") and not a.get("StopAt")]


def ferry_cost(typ, a, b):
    """flying cost and departure fee of one empty leg a-b"""
    yr = current_year()
    return D.block_hours(typ, distance(a, b)) * D.hourly_cost(typ, yr) + D.departure_cost(typ, yr)


def _route_load(rid):
    """aircraft flying route rid or on their way to it"""
    return sum(1 for a in S.aircraft.values() if (a["Route"] == rid and a["Status"] != "Blocked") or a.get("NextRoute") == rid)


class _Day:
    """what the day's routing has decided so far, so that two idle aircraft do not both count the same free demand"""
    def __init__(self, p):
        from . import ai as AI
        self.pairs = AI.ai_pair_counts()
        self.routes = {}
        self.memo = {}
        self.p = p
        self.trees = {}         # build 39 (71): (type, airport) -> cheapest repositioning flights from there
        self.lines = {}         # build 39 (49): type -> lines worth building today [(line, value)]
        self.new_lines = {}     # build 39 (49): line -> id of the route created for it today

    def route_n(self, rid):
        if rid not in self.routes:
            self.routes[rid] = _route_load(rid)
        return self.routes[rid]

    def project(self, rid, n, typ=None):
        """projected monthly profit of route rid with n aircraft (of type typ when it is not the type flying it)"""
        from . import pricing as PR
        k = (rid, n, typ)
        if k not in self.memo:
            self.memo[k] = self._keep(k, PR.project_route(rid, n, typ)) if n > 0 else 0.0
        return self.memo[k]

    def _keep(self, k, out):
        """to-do 544: an estimate's worth, its flying cost kept beside it (for the age of new aircraft, D.age_saving)"""
        self.memo[("fly",) + k] = out.get("Flying", 0.0)
        return worth(self.p, out)

    def flying(self, k):
        """to-do 544: the flying cost per month of the estimate under memo key k (worked out already), 0 if none"""
        return self.memo.get(("fly",) + k, 0.0)

    def passengers(self, rid, n, typ=None):
        """build 45 (to-do 99): projected passengers per month of route rid with n aircraft (of type typ)"""
        from . import pricing as PR
        k = ("pax", rid, n, typ)
        if k not in self.memo:
            self.memo[k] = PR.project_route(rid, n, typ)["Passengers"] if n > 0 else 0.0
        return self.memo[k]

    def project_new(self, x, y, typ, n):
        """build 37: the same for a two-airport route x-y the airline does not fly yet (or creates today)"""
        from . import pricing as PR
        k = ("new", x, y, typ, n)
        if k not in self.memo:
            from . import regional as RG
            if n > 0 and RG.cabotage_problem(self.p, [x, y]):
                self.memo[k] = -1e12            # build 59 (answer H): a route strict cabotage forbids
            else:
                self.memo[k] = self._keep(k, PR.project_new_route(self.p, x, y, typ, n, self.pairs.get(pair_key(x, y), 0))) if n > 0 else 0.0
        return self.memo[k]

    def project_stops(self, stops, typ, n):
        """build 39 (49): the same for a new repeating route through `stops`"""
        from . import pricing as PR
        k = ("stops", tuple(stops), typ, n)
        if k not in self.memo:
            from . import regional as RG
            if n > 0 and RG.cabotage_problem(self.p, stops):
                self.memo[k] = -1e12            # build 59 (answer H): a route strict cabotage forbids
            else:
                self.memo[k] = self._keep(k, PR.project_new_stops(self.p, stops, typ, n, self.pairs)) if n > 0 else 0.0
        return self.memo[k]

    def gain(self, rid, typ):
        """what one more aircraft of type typ adds to existing route rid's projected profit, counting today's choices"""
        from . import pricing as PR
        flying = PR._route_seats_type(S.routes[rid])
        t = None if flying[2] > 0 and flying[0] == typ else typ
        n = self.route_n(rid)
        return self.project(rid, n + 1, t) - self.project(rid, n, t)

    def gain_fly(self, rid, typ):
        """to-do 544: the flying cost per month one more aircraft of type typ adds to route rid (as gain counts it)"""
        from . import pricing as PR
        flying = PR._route_seats_type(S.routes[rid])
        t = None if flying[2] > 0 and flying[0] == typ else typ
        n = self.route_n(rid)
        self.project(rid, n + 1, t)
        self.project(rid, n, t)
        return self.flying((rid, n + 1, t)) - self.flying((rid, n, t))

    def tree(self, typ, frm):
        from . import routeplan as RP
        k = (typ, frm)
        if k not in self.trees:
            self.trees[k] = RP.Tree(self.p, typ, frm)
        return self.trees[k]

    def line_candidates(self, typ, st):
        """build 39 (49): lines of 3 to MaxStops stops worth flying with one aircraft of type typ, best first. Found once a
        day per type: grown from the best pairs within one leg and from the biggest markets too far apart for one leg, within
        a budget of route projections"""
        from . import routeplan as RP, methods as MT
        mx = min(RP.MAX_LINE_STOPS, int(st.get("MaxStops", 2)))
        if mx <= 2:
            return []
        if typ in self.lines:
            return self.lines[typ]
        rng = D.aircraft_type(typ)["Range"]
        circ = A.connections_cfg()["MaxCircuity"]
        nodes = list(A.effective_airports(self.p))
        budget = RP.Budget(int(st.get("Budget", 1500)))
        from . import advice as ADV
        if not ADV.on():
            # to-do 332: with Route advice off a line is grown by trying no more routes than a player would (LineTries)
            budget = RP.Budget(min(budget.left, int(ADV.config().get("LineTries", 30))))

        def value(line):
            return self.project_stops(RP.line_stops(line), typ, 1)

        near, far = RP.seed_pairs(self.p, typ, nodes, rng, lambda x, y: self.project_new(x, y, typ, 1))
        seeds = [[x, y] for x, y in near]
        for x, y in far:
            ln = MT.call("path", x, y, nodes, rng, mx)     # to-do 433: swappable (methods.py)
            if ln and RP.line_ok(ln, rng, circ):
                seeds.append(ln)
        found = {}
        for ln in seeds:
            if budget.left <= 0:
                break
            best, v = MT.call("line_search", ln, nodes, rng, circ, value, budget, mx)   # to-do 433
            if len(best) >= 3 and v > 0:
                found[tuple(best)] = v
        self.lines[typ] = sorted(([list(k), v] for k, v in found.items()), key=lambda x: -x[1])[:8]
        return self.lines[typ]


def pair_key(a, b):
    return "-".join(sorted([a, b]))


# ---------- build 64 (to-do 204, Richard): a city pair Profit guard dropped is not flown again for six months ----------
DROP_KEEP_DAYS = 182


def note_dropped_pairs(p, rid):
    """remember every city pair of route rid, which Profit guard drops today, for DROP_KEEP_DAYS days"""
    r = S.routes.get(rid)
    if not r:
        return
    d = S.players[p].setdefault("PolicyDroppedPairs", {})
    for pr in A.route_leg_pairs(r):
        d[pair_key(*pr)] = {"Route": rid, "Since": current_day(), "Until": current_day() + DROP_KEEP_DAYS}


def dropped_pairs(p):
    """{pair key: {"Route", "Since", "Until"}} of the pairs still kept off (expired ones are forgotten)"""
    d = S.players[p].get("PolicyDroppedPairs")
    if not d:
        return {}
    today = current_day()
    for k in [k for k, v in d.items() if v["Until"] <= today]:
        del d[k]
    return d


def dropped_leg(p, pairs):
    """the text saying why a route over these legs ([a, b] pairs) is left out, or "" when none of them was dropped"""
    d = dropped_pairs(p)
    if not d:
        return ""
    for a, b in pairs:
        v = d.get(pair_key(a, b))
        if v:
            return "not %s-%s: Profit guard dropped route %s on it on %s (kept off for six months, until %s)" % (
                a, b, v["Route"], date_string(civil_from_days(v["Since"])), date_string(civil_from_days(v["Until"])))
    return ""


def _stop_legs(stops):
    """the legs of a repeating route through stops (the last one back to the start)"""
    n = len(stops)
    return [[stops[k], stops[(k + 1) % n]] for k in range(n)] if n > 1 else []


# ---------- build 37 (to-do 66): the player's own Take off route is remembered ----------
def note_taken_off(p, aid, days=KEEP_OFF_DAYS, by=""):
    """the player takes aircraft aid off its route: the policy keeps it off that route for KEEP_OFF_DAYS days;
    build 66 (to-do 213): Profit guard, taking one aircraft off a losing route, keeps it off for days (by names it)"""
    a = S.aircraft.get(aid)
    if not a or a["Owner"] != p or not a["Route"]:
        return
    ko = {k: v for k, v in S.players[p].get("PolicyKeepOff", {}).items() if v["Until"] > current_day()}
    ko[aid] = {"Route": a["Route"], "Since": current_day(), "Until": current_day() + days}
    if by:
        ko[aid]["By"] = by
    S.players[p]["PolicyKeepOff"] = ko


def kept_off(p, aid):
    """(route id, text) of the route the player took the aircraft off within the last KEEP_OFF_DAYS days, else (None, "")"""
    v = S.players[p].get("PolicyKeepOff", {}).get(aid)
    if not v or v["Until"] <= current_day():
        return None, ""
    return v["Route"], "not route %s: %s took it off that route on %s (kept off for %d days, until %s)" % (
        v["Route"], v.get("By") or "you", date_string(civil_from_days(v["Since"])), v["Until"] - v["Since"],
        date_string(civil_from_days(v["Until"])))


def _shuttle_routes(p):
    """{pair key: route id} of the airline's two-airport repeating routes, created or waiting to be created today"""
    from . import ai as AI
    out = {}
    for r in A.routes_of(p):
        if r["Type"] == "Periodic" and len(r["Airports"]) == 2 and r["Id"] not in S.players[p].get("PolicyFerries", []):
            out.setdefault(AI.pair_key(*r["Airports"]), r["Id"])
    for q in A.queued_actions(p, "CreateRoute"):
        x = q["Args"]
        if x["Type"] == "Periodic" and len(x["Airports"]) == 2:
            out.setdefault(AI.pair_key(*x["Airports"]), x["Route"])
    return out


def plan_for(p, a, day, st, loc=None, exclude=None):
    """(best plan or None, runners-up, reason). A plan: {"Stops", "Route" (existing or queued route id, or None for a new
    route), "Line" (build 39: the stops of a new line, flown out and back), "Gain" (monthly profit it adds to the route's
    projection, as on the Route outlook), "At" (where it joins; not where it stands means a repositioning flight there
    first), "Path" and "FerryCost" (that flight: its airports and its flying cost and fees), "Days" (days the flight takes),
    "KeptOff" (why a route was left out, or "")}. loc: where it starts (default: where it stands); exclude: a route not
    to consider (the one it flies now, when the policy thinks of moving it)"""
    from . import ai as AI
    from . import routeplan as RP
    typ = a["Type"]
    loc = loc or a["Location"]
    rng = D.aircraft_type(typ)["Range"]
    eff = A.effective_airports(p)
    if loc not in eff:
        return None, [], "no usable landing rights at %s, where it stands" % loc
    avoid = S.players[p].get("AIAvoid", {}).get(a["Id"], [])
    off_rid, off_text = kept_off(p, a["Id"])
    skipped = []
    ferry_on = bool(st.get("Ferry"))
    shuttles = _shuttle_routes(p)
    cands = []
    tree = day.tree(typ, loc) if ferry_on else None

    def start_at(stops):
        """where the aircraft would join a route through these stops, and how: where it stands, else (build 39, to-do 71)
        the stop its cheapest repositioning flight reaches (any number of legs)"""
        if loc in stops:
            return loc, [loc], 0.0
        if tree is None:
            return None
        return tree.join(stops)

    def add(c, j):
        c["At"], c["Path"], c["FerryCost"] = j
        cands.append(c)

    # (1) the airline's two-airport routes and any new pair between two of its airports, by the outlook's projection
    # to-do 332: with Route advice off, of the new pairs only those a player would try first (advice.shortlist: the
    # market sizes and the distance) are tried with the estimate
    from . import advice as ADV
    tryable = None
    if not ADV.on():
        # build 75d (goal-test round 124): the shortlist is made of the pairs this aircraft can reach (where it stands, or by
        # a repositioning flight). Before, it was the best pairs of all the airline's airports; in a shuffled world those
        # were all on another coast, out of the DC-3's reach, and two DC-3s stood idle for two years beside 80 pairs in range
        tryable = {AI.pair_key(*x) for x in ADV.shortlist(
            [(x, y) for i, x in enumerate(eff) for y in eff[i + 1:] if distance(x, y) <= rng
             and AI.pair_key(x, y) not in avoid and shuttles.get(AI.pair_key(x, y)) not in S.routes
             and start_at([x, y]) is not None], p=p)}
    for i, x in enumerate(eff):
        for y in eff[i + 1:]:
            k = AI.pair_key(x, y)
            if k in avoid or distance(x, y) > rng:
                continue
            why_off = dropped_leg(p, [[x, y]])
            if why_off:
                skipped.append(why_off)     # build 64 (to-do 204)
                continue
            j = start_at([x, y])
            if j is None:
                continue
            rid = shuttles.get(k)
            if rid is not None and rid in S.players[p].get("PolicyRetire", []):
                continue    # a route being closed or replaced takes no more aircraft (build 45)
            if rid is not None and (rid == off_rid or rid == exclude):
                if rid == off_rid:
                    skipped.append(off_text)
                continue
            if rid in S.routes:
                gain = day.gain(rid, typ)
            else:
                if tryable is not None and k not in tryable:
                    continue
                n = day.routes.get(rid, 0) if rid else 0
                gain = day.project_new(x, y, typ, n + 1) - day.project_new(x, y, typ, n)
            at = j[0]
            add({"Stops": [at, y if at == x else x], "Route": rid, "Gain": gain}, j)
    # (2) the airline's longer repeating routes: what one more aircraft adds to the route's projected profit
    have = set()
    for r in A.routes_of(p):
        if r["Type"] != "Periodic" or len(r["Airports"]) < 3:
            continue
        have.add(tuple(r["Airports"]))
        if r["Id"] in S.players[p].get("PolicyRetire", []):
            continue
        legs = A.route_leg_pairs(r)
        if any(distance(*pr) > rng for pr in legs) or any(AI.pair_key(*pr) in avoid for pr in legs) or r["Id"] == exclude:
            continue
        if r["Id"] == off_rid:
            skipped.append(off_text)
            continue
        why_off = dropped_leg(p, legs)
        if why_off:
            skipped.append(why_off)         # build 64 (to-do 204)
            continue
        j = start_at(r["Airports"])
        if j is None:
            continue
        add({"Stops": list(r["Airports"]), "Route": r["Id"], "Gain": day.gain(r["Id"], typ)}, j)
    # (3) build 39 (to-do 49): new lines of 3 or more stops, flown out and back
    for line, _ in day.line_candidates(typ, st):
        stops = RP.line_stops(line)
        if tuple(stops) in have:
            continue
        why_off = dropped_leg(p, _stop_legs(stops))
        if why_off:
            skipped.append(why_off)         # build 64 (to-do 204)
            continue
        rid = day.new_lines.get(tuple(line))
        if rid is not None and rid == exclude:
            continue
        n = day.routes.get(rid, 0) if rid else 0
        j = start_at(stops)
        if j is None:
            continue
        add({"Stops": stops, "Line": list(line), "Route": rid,
             "Gain": day.project_stops(stops, typ, n + 1) - day.project_stops(stops, typ, n)}, j)
    kept = ("; " + skipped[0]) if skipped else ""
    if not cands:
        return None, [], NO_PAIR + " within its %d-mile range%s%s" % (rng, "" if ferry_on else " from " + loc, kept)
    for c in cands:
        c["Days"] = RP.flight_days(typ, c["Path"])
        # the days the flight takes cost a share of the first month's gain
        c["Score"] = c["Gain"] - c["FerryCost"] - max(0.0, c["Gain"]) * c["Days"] / 30.0
    local = [c for c in cands if c["At"] == loc]
    away = [c for c in cands if c["At"] != loc]
    best_local = max(local, key=lambda c: c["Gain"]) if local else None
    best_away = max(away, key=lambda c: c["Score"]) if away else None
    best = best_local
    if best_away is not None:
        bar = best_local["Gain"] + st.get("FerryMargin", 0.2) * abs(best_local["Gain"]) if best_local else -1e18
        if best_away["Score"] > bar:
            best = best_away
    ranked = sorted(cands, key=lambda c: -c["Score"])
    runners = [describe(c, loc) for c in ranked if c is not best][:3]
    if best is None or best["Score"] <= st.get("MinProfit", 0.0):
        top = ranked[0]
        return None, [describe(c, loc) for c in ranked[:3]], "nothing adds more than %s per month (best: %s)%s" % (
            fmt_money(st.get("MinProfit", 0.0)), describe(top, loc), kept)
    best["KeptOff"] = kept
    return best, runners, ""


def describe(c, loc):
    name = "-".join(c["Line"]) + " out and back" if c.get("Line") else "-".join(c["Stops"])
    s = ("route %s" % c["Route"]) if c.get("Route") else name + " (new route)"     # to-do 420: the route named with its airports
    s += ", %s per month" % fmt_money(c["Gain"])
    if c["At"] != loc:
        s += " after a repositioning flight %s costing %s" % ("-".join(c["Path"]), fmt_money(c["FerryCost"]))
    return s


def carry_out(p, aid, plan, loc=None):
    """queue the plan's actions; gives "" when queued, else the reason it could not be"""
    a = S.aircraft[aid]
    loc = loc or a["Location"]
    stops = plan["Stops"]
    rid = plan.get("Route")
    if rid and not (A.route_owned_q(p, rid) or rid in [q["Args"]["Route"] for q in A.queued_actions(p, "CreateRoute")]):
        rid = None
    rng = D.aircraft_type(a["Type"])["Range"]
    path = plan.get("Path") or [loc, plan["At"]]
    # dry run: the checks the actions would make, before anything is queued
    prob = A.route_problems(p, stops, "Periodic")
    if prob is None and any(distance(*pr) > rng for pr in A.route_leg_pairs({"Airports": stops, "Type": "Periodic"})):
        prob = "a leg is longer than its range"
    if prob is None and plan["At"] != loc:
        prob = A.route_problems(p, path, "Finite")
        if prob is None and any(distance(x, y) > rng for x, y in zip(path, path[1:])):
            prob = "a leg of the repositioning flight is longer than its range"
    if prob:
        return prob
    new = rid is None
    if new:
        base = ((player_name(p) + " ") if computer_q(p) else "") + "-".join(plan.get("Line") or stops)
        express = bool(plan.get("Line")) and bool(settings(p, "RouteIdle").get("Express"))
        res = A.queue_create_route(p, stops, "Periodic", A.unique_route_name(p, base), express=express)
        if isinstance(res, str):
            return res
        rid = res[0]
        # re-pricing on a change (reprice_on_change) counts the aircraft from here: this one, once it is on the route
        for q in A.queued_actions(p, "CreateRoute"):
            if q["Args"]["Route"] == rid:
                q["Args"]["PolicyAircraft"] = 1 if plan["At"] == loc else 0
                # build 39 (49b): Improve routes changes only routes the policy made, unless told otherwise
                q["Args"]["MadeBy"] = "policy"
    if plan["At"] != loc:
        res = A.queue_create_route(p, path, "Finite", A.unique_route_name(p, "Reposition %s %s" % (aid, "-".join(path))), reposition=True)
        if isinstance(res, str):
            return res
        S.players[p].setdefault("PolicyFerries", []).append(res[0])
        A.assign_route(p, aid, res[0])
        A.assign_route(p, aid, rid, via=res[0])
    else:
        A.assign_route(p, aid, rid)
    if new:
        A.optimize_route_prices(p, rid)
    plan["Route"] = rid
    return ""


def _plan_text(aid, a, plan, loc=None):
    loc = loc or a["Location"]
    name = "-".join(plan["Line"]) + " out and back" if plan.get("Line") else "-".join(plan["Stops"])
    where = "joins route %s (%s)" % (plan["Route"], name) if plan.get("Route") else "opens route %s" % name
    if plan.get("Along"):
        ferry = ", flying on along its route to %s first" % plan["At"]
    elif plan["At"] != loc:
        ferry = ", flying %s first (a repositioning flight, about %s, %.1f days)" % ("-".join(plan["Path"]), fmt_money(plan["FerryCost"]), plan.get("Days", 0.0))
    else:
        ferry = ""
    return "%s %s at %s %s%s: estimate %s per month" % (a["Type"], aid, loc, where, ferry, fmt_money(plan["Gain"]))


def route_idle(p, day=None):
    md = mode(p, "RouteIdle")
    if md == "off":
        return day
    st = settings(p, "RouteIdle")
    nothing = S.players[p].setdefault("PolicyNothing", {})
    for a in idle_aircraft(p):
        aid = a["Id"]
        key = "RouteIdle|" + aid
        if md == "suggest":
            old = [s for s in suggestions(p) if s["Key"] == key]
            if (old and current_day() - old[0]["Day"] < SUGGESTION_DAYS) or _skipped_q(p, key):
                continue
        day = day or _Day(p)
        plan, runners, why_not = plan_for(p, a, day, st)
        if plan is None:
            _drop_suggestion(p, key)
            if current_day() - nothing.get(aid, -10 ** 9) >= NOTHING_PAYS_DAYS:
                nothing[aid] = current_day()
                did = log_decision(p, "RouteIdle", md, aid, "leave idle at " + a["Location"], "nothing done", why_not, runners)
                tell(p, "Policy: %s %s stays idle at %s: %s." % (a["Type"], aid, a["Location"], why_not), did)
                # build 54 (to-do 134, Richard): nowhere it can fly (as at the start of a game, before the first landing
                # rights are usable) is told but does not stop the clock; only "nothing pays" does
                if not why_not.startswith(NO_PAIR):
                    S.players[p]["PolicyStuck"] = S.players[p].get("PolicyStuck", 0) + 1
            continue
        nothing.pop(aid, None)
        text = _plan_text(aid, a, plan)
        # build 38 (Richard's 37.1): "maximum", not "best estimate", which suggests a choice among ways of estimating
        if plan["At"] != a["Location"]:
            reason = "maximum estimated monthly profit added after the repositioning flight; beats the best from %s by more than %d%%" % (
                a["Location"], round(100 * st["FerryMargin"]))
        else:
            reason = "maximum estimated monthly profit added of the routes from %s" % a["Location"]
        reason += plan.get("KeptOff", "")
        if md == "suggest":
            did = log_decision(p, "RouteIdle", md, aid, text, "proposed", reason, runners)
            _suggest(p, key, "RouteIdle", text, {k: plan.get(k) for k in ("Stops", "Line", "Route", "Gain", "At", "Path", "FerryCost", "Days")}, did)
            continue
        res = carry_out(p, aid, plan)
        if res:
            did = log_decision(p, "RouteIdle", md, aid, text, "not done: " + res, reason, runners)
            tell(p, "Policy: %s could not be routed: %s." % (aid, res), did)
            continue
        _commit(day, plan)
        did = log_decision(p, "RouteIdle", md, aid, text.replace("opens route", "opens route %s," % plan["Route"]), "queued", reason, runners)
        tell(p, "Policy: " + text + ".", did)
    return day


# ---------- build 58 (to-do 174, Richard): Serve these cities ----------
SERVE_MAX_LINE = 5          # most stops of a city's line (flown out and back: at most 8 airports, a route's limit)
SERVE_PAUSE_DAYS = 182      # build 58a: a city whose routes lost more than max_loss is paused for about six months


_SERVE_ALL = {}      # build 62: cities=all, worked out once a day per airline


def serve_all_q(text):
    """build 62 (to-do 200): cities=all"""
    return str(text or "").strip().strip("()").strip().lower() == "all"


def serve_cities(p):
    """the cities of the airline's Serve order, in the order written (empty when it is off). Build 62 (to-do 200):
    cities=all is every airport whose landing rights the airline can use, the most populous first"""
    if mode(p, "Serve") == "off":
        return []
    if serve_all_q(settings(p, "Serve").get("Cities", "")):
        eff = A.effective_airports(p)
        k = (current_day(), len(eff), tuple(sorted(eff)))
        hit = _SERVE_ALL.get(p)
        if hit and hit[0] == k:
            return list(hit[1])
        t = float(current_year())
        out = sorted(eff, key=lambda c: (-D.city_population(c, t), c))
        _SERVE_ALL[p] = (k, out)
        return list(out)
    out = []
    for e in list_entries(settings(p, "Serve").get("Cities", ""), policy_of(p).get("Groups")):
        for c in e["Airports"]:
            if c not in out:
                out.append(c)
    return out


def serving(p, city):
    """the airline's aircraft flying a repeating route through city, or switching to one"""
    out = []
    for a in A.aircraft_of(p):
        for rid in (a["Route"], a.get("NextRoute") or ""):
            r = S.routes.get(rid)
            if r and r["Type"] == "Periodic" and not r.get("Reposition") and city in r["Airports"]:
                out.append(a)
                break
    return out


def _serve_queued_q(p, city):
    """an aircraft is to join a route through city at the end of today"""
    return any(city in (route_stops(p, q["Args"]["Route"]) or []) for q in A.queued_actions(p, "AssignRoute"))


def hand_made_q(p, rid):
    """build 58 (Richard 5 Nov): a route a person made by hand. A computer airline's routes are all the policy's."""
    r = S.routes.get(rid)
    return bool(r) and r.get("MadeBy") != "policy" and S.players[p].get("Type") == "Human"


def keep_last_q(rid):
    """to-do 533 (Richard 8 Dec 2026): the route's Keep last switch (off unless set; any airline's route, made by hand or
    by the policy): no policy order takes its last aircraft off it or deletes it, so a skeleton network stays flown"""
    return bool((S.routes.get(rid) or {}).get("KeepLast"))


def kept_in_place(p, a):
    """why the policy must not move or sell aircraft a (Trim losers, Rebalance, Profit guard), or "": to-do 533, it is the
    last aircraft on a route whose Keep last switch is on (until then, build 58: any aircraft on a route made by hand), or
    it is the last aircraft serving a city of the Serve order (to-do 174)"""
    rid = a.get("Route") or ""
    r = S.routes.get(rid)
    if not r:
        return ""
    if r.get("KeepLast") and sum(1 for x in A.aircraft_of(p) if x.get("Route") == rid) <= 1:
        return "it is the last aircraft on route %s (%s), whose Keep last switch is on" % (rid, "-".join(r["Airports"]))
    guard = None
    for c in serve_cities(p):
        if c in r["Airports"] and len(serving(p, c)) <= 1:
            # build 58a (money guard): not kept while cash is below the Reserve, nor while the city is paused
            if guard is None:
                guard = _serve_guard(p, settings(p, "Serve"))
            if guard or _serve_paused(p, c):
                continue
            return "it is the last aircraft serving %s (Serve)" % c
    return ""


def _serve_guard(p, st):
    """build 58a (Richard 5 Nov, money guard part b): why Serve holds back today, or "": with stop_below_reserve=on, cash
    below the Reserve (below zero when Reserve is off)"""
    if not st.get("StopBelowReserve", True):
        return ""
    from . import policyrights as POLR
    floor, cash = POLR.cash_floor(p), S.players[p]["Cash"]
    if cash < floor:
        return "cash (%s) is below the reserve (%s) (stop_below_reserve=on)" % (fmt_money(cash), fmt_money(floor))
    return ""


def serve_pauses(p):
    """build 59: the cities Serve has paused, {city: day} (builds 58a-58b called it "PolicyServeGaveUp")"""
    pl = S.players[p]
    if "PolicyServeGaveUp" in pl:
        pl.setdefault("PolicyServePaused", {}).update(pl.pop("PolicyServeGaveUp") or {})
    return pl.setdefault("PolicyServePaused", {})


def _serve_paused(p, city):
    """build 58a (money guard part a): the city's routes lost more than max_loss in a month less than six months ago"""
    d = serve_pauses(p).get(city)
    return d is not None and current_day() - d < SERVE_PAUSE_DAYS


def serve_types(st):
    """build 59 (Richard's answer D): the types Serve may use or buy, or None for any"""
    v = str(st.get("Types", "all")).strip()
    if not v or v.lower() in ("all", "any"):
        return None
    return [x for x in re.split(r"[,\s]+", v) if x]


def _route_settled_q(rid, st):
    """build 59 (item 5): the route began at least settle_months whole months before last month (its opening month, with
    its start-up costs, is not judged)"""
    r = S.routes.get(rid)
    if not r or not r.get("Created"):
        return True
    from .util import month_index, current_month_index
    return month_index(r["Created"][:2]) + int(st.get("SettleMonths", 1)) <= current_month_index() - 1


def _serve_max_loss(st):
    """build 58a: the max_loss setting as dollars, or None for any; build 75j (to-do 410): 0 while the airline loses
    (see serve_losing)"""
    if st.get("Losing") is not None:
        return 0.0
    v = st.get("MaxLoss", "any")
    return None if v == "any" else float(v)


def airline_lost(p):
    """build 75j (to-do 410): what the airline as a whole lost over its last three finished months, when all three had
    flights and their profits add up to a loss (a positive number); None otherwise"""
    from . import reports as RPT
    from .util import current_month_index
    mi = current_month_index()
    ms = [m for m in (RPT.month_totals(p, mi - k) for k in (1, 2, 3)) if m["Departures"] > 0]
    tot = sum(m["Profit"] for m in ms)
    return -tot if len(ms) == 3 and tot < 0 else None


def serve_losing(p, st):
    """build 75j (to-do 410, Richard 16 Nov): the Serve settings for today: while the airline lost money over its last
    three months (stop_while_losing=on), st with Losing set to that loss, so that no route or extra stop estimated to lose
    money is made; st itself otherwise"""
    if not st.get("StopWhileLosing", True):
        return st
    lost = airline_lost(p)
    return st if lost is None else dict(st, Losing=lost)


def _losing_text(st, ml):
    """build 75j: why a route estimated to lose is not made: max_loss, or the airline's own losses (to-do 410)"""
    if st.get("Losing") is not None:
        return "and while the airline lost %s over its last three months Serve makes no route that loses money " \
               "(stop_while_losing=on)" % fmt_money(st["Losing"])
    return "more than max_loss (%s)" % fmt_money(ml)


def _serve_lines(p, city, rng, eff, st):
    """the lines (airports in order) a city's route may fly, out and back. from=home: the line from the home base when its
    range allows, else from the nearest of the airline's usable airports that reaches the city through them; from=nearest:
    from the nearest; build 58a, from=best: the line from each usable airport that reaches the city (the caller picks the
    best estimate). Empty if none does"""
    from . import routeplan as RP
    from .util import home_base
    fr = st.get("From", "best")
    if fr == "home":
        h = home_base(p)
        if h in eff and h != city:
            line = RP.shortest_line(h, city, eff, rng, max_stops=SERVE_MAX_LINE)
            if line and not dropped_leg(p, list(zip(line, line[1:]))):
                return [line]
    out, seen = [], set()
    for x in sorted((x for x in eff if x != city), key=lambda x: (distance(x, city), x)):
        line = RP.shortest_line(x, city, eff, rng, max_stops=SERVE_MAX_LINE)
        if line and dropped_leg(p, list(zip(line, line[1:]))):
            continue        # build 64 (to-do 204): a line over a pair Profit guard dropped waits six months
        if line and tuple(line) not in seen:
            if fr != "best":
                return [line]
            seen.add(tuple(line))
            out.append(line)
    from . import advice as ADV
    if not ADV.on():
        # to-do 332: with Route advice off, from=best tries only the lines from the nearest Shortlist airports
        out = out[:ADV.shortlist_size()]
    return out


def _serve_line(p, city, rng, eff, st):
    """the first of _serve_lines, or None"""
    lines = _serve_lines(p, city, rng, eff, st)
    return lines[0] if lines else None


def _serve_reaches(p, city, typ, eff, st, day):
    """build 58 (to-do 174): an aircraft of type typ delivered at the home base could fly to a line serving city"""
    from . import routeplan as RP
    from .util import home_base
    tree = day.tree(typ, home_base(p))
    for line in _serve_lines(p, city, D.aircraft_type(typ)["Range"], eff, st):
        if tree.join(list(line) if len(line) == 2 else RP.line_stops(line)) is not None:
            return True
    return False


def _serve_estimate(p, city, typ, eff, st, day):
    """build 58a: the best estimate a month of a new route serving city flown by one aircraft of type typ (None if no line)"""
    from . import routeplan as RP
    best = None
    for line in _serve_lines(p, city, D.aircraft_type(typ)["Range"], eff, st):
        g = day.project_stops(list(line) if len(line) == 2 else RP.line_stops(line), typ, 1)
        best = g if best is None else max(best, g)
    return best


def _serve_buy(p, city, st, day, md, why):
    """build 58 (to-do 174, buy=on): no aircraft of the airline can get to a route serving city, so order the cheapest type
    on sale that can, once; while one is on order (or one the airline has could go), wait. Returns the log text or None"""
    eff = A.effective_airports(p)
    allowed = serve_types(st)

    def ok_type(t):
        return allowed is None or t in allowed
    for t in sorted(set(a["Type"] for a in A.aircraft_of(p))):
        if ok_type(t) and _serve_reaches(p, city, t, eff, st, day):
            return None
    coming = [o["Type"] for o in A.orders_of(p)] + [q["Args"].get("Type") for q in A.queued_actions(p, "BuyAircraft")]
    for t in sorted(set(x for x in coming if x and ok_type(x))):
        if _serve_reaches(p, city, t, eff, st, day):
            return "nothing done", "waiting for the %s on order, which can reach %s" % (t, city)
    if A.fleet_full_q(p):
        return "nothing done", why + "; no type you have reaches it and the fleet is at its limit"
    from . import policyrights as POLR
    ok = sorted((D.aircraft_price(t), t) for t in D.available_types(current_year())
                if ok_type(t) and _serve_reaches(p, city, t, eff, st, day))
    if not ok:
        return "nothing done", why + "; no type on sale%s reaches it through your airports" % (
            "" if allowed is None else " of types=%s" % ", ".join(allowed))
    price, t = ok[0]
    ml = _serve_max_loss(st)
    if ml is not None:
        # build 58a (money guard): no order for a route estimated to lose more than max_loss
        g = _serve_estimate(p, city, t, eff, st, day)
        if g is not None and g < -ml:
            return "nothing done", "%s; a %s would reach it, but its route is estimated to lose %s per month, %s" % (
                why, t, fmt_money(-g), _losing_text(st, ml))
    if price > POLR.spendable(p):
        return "nothing done", "%s; a %s would reach it, but it costs %s and the cash above the reserve is %s" % (
            why, t, fmt_money(price), fmt_money(max(0.0, POLR.spendable(p))))
    text = "order a %s for %s to serve %s" % (t, fmt_money(price), city)
    reason = "%s; the %s is the cheapest type on sale%s that reaches %s (buy=on)" % (
        why, t, "" if allowed is None else " of types=%s" % ", ".join(allowed), city)
    if md == "suggest":
        did = log_decision(p, "Serve", md, city, text, "proposed", reason)
        _suggest(p, "Serve|" + city, "Serve", text[0].upper() + text[1:], {"Buy": t}, did)
        return "", ""
    res = A.buy_aircraft(p, t, tag="Serve " + city)
    if not res.startswith("Queued"):
        return "not done: " + res, reason
    from . import policyfleet as POLF
    POLF.note_purchase(p, t)
    did = log_decision(p, "Serve", md, city, text, "queued", reason)
    tell(p, "Policy: " + text + ".", did)
    return "", ""


def _serve_order_pays(p, city, st, day, md, why):
    """build 62 (to-do 200, order_when_pays=on): no idle aircraft can serve city, so order the cheapest type on sale that
    reaches it when its new route there is estimated to pay a month's ownership; one order at a time for each city (the
    order carries the tag "Serve <city>"). Returns (result, reason) to log, or None when a new aircraft would not pay"""
    from .util import cfg
    from . import policyrights as POLR
    tag = "Serve " + city
    coming = [o["Type"] for o in A.orders_of(p) if o.get("Tag") == tag] + \
             [q["Args"].get("Type") for q in A.queued_actions(p, "BuyAircraft") if q["Args"].get("Tag") == tag]
    if coming:
        return "nothing done", "%s; waiting for the %s ordered for %s" % (why, coming[0], city)
    if A.fleet_full_q(p):
        return None
    eff = A.effective_airports(p)
    allowed = serve_types(st)
    for price, t in sorted((D.aircraft_price(t), t) for t in D.available_types(current_year())
                           if allowed is None or t in allowed):
        if not _serve_reaches(p, city, t, eff, st, day):
            continue
        g = _serve_estimate(p, city, t, eff, st, day)
        own = cfg("Aircraft", "MonthlyFixedCostFraction") * price
        if g is None or g < own:
            return None
        if price > POLR.spendable(p):
            return "nothing done", "%s; a new %s would pay there (estimate %s per month, ownership %s), but it costs %s and " \
                                   "the cash above the reserve is %s" % (why, t, fmt_money(g), fmt_money(own), fmt_money(price),
                                                                         fmt_money(max(0.0, POLR.spendable(p))))
        text = "order a %s for %s to serve %s" % (t, fmt_money(price), city)
        reason = "%s; a new route there with a %s, the cheapest type on sale%s that reaches %s, is estimated to make %s a " \
                 "month, more than a month's ownership (%s) (order_when_pays=on)" % (
                     why, t, "" if allowed is None else " of types=%s" % ", ".join(allowed), city, fmt_money(g), fmt_money(own))
        if md == "suggest":
            did = log_decision(p, "Serve", md, city, text, "proposed", reason)
            _suggest(p, "Serve|" + city, "Serve", text[0].upper() + text[1:], {"Buy": t}, did)
            return "", ""
        res = A.buy_aircraft(p, t, tag=tag)
        if not res.startswith("Queued"):
            return "not done: " + res, reason
        from . import policyfleet as POLF
        POLF.note_purchase(p, t)
        did = log_decision(p, "Serve", md, city, text, "queued", reason)
        tell(p, "Policy: " + text + ".", did)
        return "", ""
    return None


def _serve_plan(p, city, st, day):
    """(aircraft, plan, why not): the aircraft to put on a route to city and how, cheapest first: idle aircraft, then with
    take=any those whose route loses least by their going (never the last on a route with Keep last on or serving a city)"""
    from . import routeplan as RP
    from . import pricing as PR
    eff = A.effective_airports(p)
    busy = _queued_aircraft(p)
    cands = [(0.0, a) for a in idle_aircraft(p)]
    if st.get("Take") == "any":
        for a in A.aircraft_of(p):
            rid = a["Route"]
            if not rid or a["Id"] in busy or a.get("NextRoute") or rid not in S.routes or S.routes[rid].get("Reposition") \
                    or kept_in_place(p, a) or city in S.routes[rid]["Airports"]:
                continue
            n = day.route_n(rid)
            cands.append((day.project(rid, n) - day.project(rid, n - 1), a))
    why = "no aircraft to put there" + ("" if st.get("Take") == "any" else " (only idle aircraft are taken: take=idle)")
    ml = _serve_max_loss(st)
    gains = {}
    best = None
    allowed = serve_types(st)
    for loss, a in sorted(cands, key=lambda x: (x[0], x[1]["Id"])):
        typ = a["Type"]
        if allowed is not None and typ not in allowed:
            why = "no aircraft of types=%s to put there" % ", ".join(allowed)
            continue
        rng = D.aircraft_type(typ)["Range"]
        lines = _serve_lines(p, city, rng, eff, st)
        if not lines:
            why = "no line of your airports reaches %s within the %s's %d-mile range" % (city, typ, rng)
            continue
        loc = A.aircraft_at(a) if a["Route"] else a["Location"]
        found = False
        for line in lines:
            stops = list(line) if len(line) == 2 else RP.line_stops(line)
            if loc in stops:
                at, path, fc = loc, [loc], 0.0
            else:
                j = day.tree(typ, loc).join(stops)
                if j is None:
                    why = "%s %s cannot fly from %s to the route" % (typ, a["Id"], loc)
                    continue
                at, path, fc = j
            rid = None
            for r in A.routes_of(p):
                if r["Type"] == "Periodic" and list(r["Airports"]) in (stops, list(reversed(stops))) and not r.get("Reposition"):
                    rid = r["Id"]
            gk = (tuple(stops), typ)
            if gk not in gains:
                n = day.route_n(rid) if rid else 0
                gains[gk] = (day.project(rid, n + 1, typ) - day.project(rid, n, typ)) if rid else day.project_stops(stops, typ, 1)
            gain = gains[gk]
            if ml is not None and gain < -ml:
                # build 58a (money guard): never a route estimated to lose more than max_loss
                why = "the route %s is estimated to lose %s per month with %s %s, %s" % (
                    "-".join(line), fmt_money(-gain), typ, a["Id"], _losing_text(st, ml))
                continue
            found = True
            plan = {"Stops": stops, "Line": list(line) if len(line) > 2 else None, "Route": rid, "Gain": gain, "At": at,
                    "Path": path, "FerryCost": fc, "Days": RP.flight_days(typ, path), "Loss": loss}
            # build 58a: the best estimate less the cost of flying the aircraft there (less what its old route loses)
            if best is None or (loss, -(gain - fc)) < (best[1]["Loss"], -(best[1]["Gain"] - best[1]["FerryCost"])):
                best = (a, plan)
        if loss == 0.0 and found:
            break
    if best is None:
        return None, None, why
    return best[0], best[1], ""


def serve(p, day=None):
    """build 58 (to-do 174): every day, each city of the Serve order that no aircraft serves gets one (see ORDERS); on the
    1st the decision log says what each city's routes made last month"""
    md = mode(p, "Serve")
    if md == "off":
        return day
    st = settings(p, "Serve")
    cities = serve_cities(p)
    waits = S.players[p].setdefault("PolicyServeWait", {})
    eff = A.effective_airports(p)
    first = current_date()[2] == 1
    guard = _serve_guard(p, st)
    ml = _serve_max_loss(st)
    # build 75j (to-do 410): while the airline loses, no new route or extra stop that loses money (the pause above keeps
    # max_loss itself)
    st = serve_losing(p, st)
    gave = serve_pauses(p)
    # build 63 (to-do 202, Richard): with cities=all, one line a month for the airports kept served, not one per airport
    allq = serve_all_q(st.get("Cities", ""))
    kept = {"Cities": 0, "Routes": set(), "Losing": 0}
    for c in cities:
        flying = serving(p, c)
        if flying or _serve_queued_q(p, c):
            waits.pop(c, None)
            if first and flying:
                rids = sorted({a["Route"] if c in S.routes.get(a["Route"], {}).get("Airports", []) else a.get("NextRoute")
                               for a in flying} - {None, ""})
                if _serve_paused(p, c):
                    continue
                made = sum(_route_last_month(rid) for rid in rids)
                settled = [rid for rid in rids if _route_settled_q(rid, st)]
                if ml is not None and settled and sum(_route_last_month(rid) for rid in settled) < -ml:
                    # build 58a (money guard part a): pause the city for six months; build 59: only routes past their
                    # opening month (settle_months) are judged
                    made = sum(_route_last_month(rid) for rid in settled)
                    gave[c] = current_day()
                    did = log_decision(p, "Serve", md, c, "pause serving %s" % c, "done",
                                       "route%s %s lost %s last month, more than max_loss (%s): the last aircraft serving %s "
                                       "is no longer kept in place, and Serve tries again in six months" % (
                                           "s" if len(settled) != 1 else "", ", ".join(settled), fmt_money(-made),
                                           fmt_money(ml), c))
                    tell(p, "Policy: paused serving %s for six months: its routes lost %s last month, more than max_loss "
                            "(%s)." % (c, fmt_money(-made), fmt_money(ml)), did)
                    continue
                if allq:
                    kept["Cities"] += 1
                    kept["Routes"].update(rids)
                    if made >= 0:
                        continue
                    kept["Losing"] += 1
                log_decision(p, "Serve", md, c, "keep serving %s" % c, "nothing to do",
                             "%d aircraft on route%s %s, which made %s last month%s" % (
                                 len(flying), "s" if len(rids) != 1 else "", ", ".join(rids), fmt_money(made),
                                 "; %s, so its last aircraft is no longer kept in place" % guard if guard else ""))
            continue
        key = "Serve|" + c
        if _serve_paused(p, c):
            continue
        if guard:
            # build 58a (money guard part b): no aircraft placed or ordered while cash is below the Reserve
            if current_day() - waits.get(c, -10 ** 9) >= NOTHING_PAYS_DAYS:
                waits[c] = current_day()
                did = log_decision(p, "Serve", md, c, "serve %s: wait" % c, "nothing done", guard)
                tell(p, "Policy: no aircraft serves %s, and Serve waits: %s." % (c, guard), did)
            continue
        if c not in eff:
            if current_day() - waits.get(c, -10 ** 9) >= NOTHING_PAYS_DAYS:
                waits[c] = current_day()
                from . import policyrights as POLR
                log_decision(p, "Serve", md, c, "serve %s: wait" % c, "nothing done",
                             "no usable landing rights at %s yet: Buy these first, Gateways or Expand by range buy them%s" % (
                                 c, POLR.done_entry_note(p, c)))
            continue
        if md == "suggest":
            old = [x for x in suggestions(p) if x["Key"] == key]
            if (old and current_day() - old[0]["Day"] < SUGGESTION_DAYS) or _skipped_q(p, key):
                continue
        day = day or _Day(p)
        a, plan, why = _serve_plan(p, c, st, day)
        if st.get("Extend") and md == "act" and _serve_extend(p, c, day, a, plan, waits, st.get("Losing")):
            continue
        if a is None:
            bought = _serve_buy(p, c, st, day, md, why) if st.get("Buy", True) else None
            if bought is None and st.get("OrderWhenPays"):
                bought = _serve_order_pays(p, c, st, day, md, why)
            if bought is not None:
                if bought[0]:
                    if current_day() - waits.get(c, -10 ** 9) >= NOTHING_PAYS_DAYS:
                        waits[c] = current_day()
                        did = log_decision(p, "Serve", md, c, "serve %s" % c, bought[0], bought[1])
                        tell(p, "Policy: no aircraft serves %s: %s." % (c, bought[1]), did)
                continue
            if current_day() - waits.get(c, -10 ** 9) >= NOTHING_PAYS_DAYS:
                waits[c] = current_day()
                did = log_decision(p, "Serve", md, c, "serve %s" % c, "nothing done", why)
                tell(p, "Policy: no aircraft serves %s: %s." % (c, why), did)
            continue
        waits.pop(c, None)
        text = "serve %s: %s" % (c, _plan_text(a["Id"], a, plan, A.aircraft_at(a) if a["Route"] else None))
        reason = "no aircraft of yours serves %s (Serve); %s" % (
            c, "it was idle" if plan["Loss"] == 0.0 else "its route %s loses least by its going (%s per month)" % (
                a["Route"], fmt_money(plan["Loss"])))
        if md == "suggest":
            did = log_decision(p, "Serve", md, c, text, "proposed", reason)
            _suggest(p, key, "Serve", text[0].upper() + text[1:], dict({k: plan.get(k) for k in (
                "Stops", "Line", "Route", "Gain", "At", "Path", "FerryCost", "Days")}, Aircraft=a["Id"]), did)
            continue
        res = _move(p, a["Id"], plan, A.aircraft_at(a)) if a["Route"] else carry_out(p, a["Id"], plan)
        if res:
            did = log_decision(p, "Serve", md, c, text, "not done: " + res, reason)
            tell(p, "Policy: %s could not be put on a route to %s: %s." % (a["Id"], c, res), did)
            continue
        _commit(day, plan)
        did = log_decision(p, "Serve", md, c, text, "queued", reason)
        tell(p, "Policy: " + text + ".", did)
    if first and allq and kept["Cities"]:
        made = sum(_route_last_month(rid) for rid in sorted(kept["Routes"]))
        log_decision(p, "Serve", md, "all", "keep serving %d airports" % kept["Cities"], "nothing to do",
                     "cities=all: %d airports have a scheduled departure, on %d routes, which made %s last month; %s" % (
                         kept["Cities"], len(kept["Routes"]), fmt_money(made),
                         "%d of the airports are on routes that lost money (a line each above)" % kept["Losing"]
                         if kept["Losing"] else "none of them is on routes that lost money"))
    return day


PROFIT_GUARD_MIN_MONTHS = 3


def trailing_profit(p, months):
    """(profit, months counted) of airline p over its last `months` finished months, from the game's history"""
    from .util import current_month_index
    mi = current_month_index()
    rows = [h for h in S.history if h["Player"] == p and mi - months <= h["Month"] < mi]
    return sum(float(h["Profit"]) for h in rows), len(rows)


def profit_guard(p):
    """build 62 (to-do 200, Richard): see ORDERS ("Profit guard")"""
    from . import reports as RPT
    from . import coverage as CV
    from .util import current_month_index, month_index
    md = mode(p, "ProfitGuard")
    if md == "off" or current_date()[2] != 1:
        return
    st = settings(p, "ProfitGuard")
    months = max(1, int(st.get("Months", 12)))
    total, k = trailing_profit(p, months)
    if k < min(months, PROFIT_GUARD_MIN_MONTHS):
        return
    floor = float(st.get("MinProfit", 0.0))
    if total >= floor:
        log_decision(p, "ProfitGuard", md, "airline", "keep every route", "nothing to do",
                     "profit over the last %d months %s, not below min_profit (%s)" % (k, fmt_money(total), fmt_money(floor)))
        return
    t = float(current_year())
    mi = current_month_index()
    last = {x["Route"]: float(x["Profit with connecting"]) for x in RPT.route_summary_report(p)}
    flown = {}
    for a in A.aircraft_of(p):
        if a.get("Route"):
            flown.setdefault(a["Route"], []).append(a)
    calls = {}
    for r in A.routes_of(p):
        if r["Id"] in flown and r["Type"] == "Periodic" and not r.get("Reposition"):
            for c in sorted(set(r["Airports"])):
                calls[c] = calls.get(c, 0) + 1
    cands = []
    for r in A.routes_of(p):
        rid = r["Id"]
        # to-do 533: a route made by hand is judged as any other; one with Keep last on keeps its last aircraft
        if rid not in flown or r["Type"] != "Periodic" or r.get("Reposition") or (r.get("KeepLast") and len(flown[rid]) <= 1):
            continue
        if r.get("Created") and month_index(r["Created"][:2]) + int(st.get("SettleMonths", 2)) > mi - 1:
            continue
        prof = last.get(rid)
        if prof is None or prof >= 0:
            continue            # never a route that made money last month
        only = sorted(c for c in set(r["Airports"]) if calls.get(c, 0) == 1)
        people = sum(D.city_population(c, t) for c in only)
        per = -prof / max(people, 1e-3)
        cands.append((per, rid, prof, only, people, len(flown[rid])))
    if not cands:
        log_decision(p, "ProfitGuard", md, "airline", "drop no route", "nothing to do",
                     "profit over the last %d months %s, below min_profit (%s), but no settled route lost money last month" % (
                         k, fmt_money(total), fmt_money(floor)))
        return
    cands.sort(key=lambda x: (-x[0], x[1]))
    for per, rid, prof, only, people, n in cands[:max(0, int(st.get("MaxDrops", 1)))]:
        r = S.routes[rid]
        line = "-".join(_as_line(list(r["Airports"])) or r["Airports"])
        reason = "profit over the last %d months %s is below min_profit (%s); the route lost %s last month%s, %s" % (
            k, fmt_money(total), fmt_money(floor), fmt_money(-prof), " (connecting passengers counted)",
            ("%s per month for each thousand people only it serves (%s: %s people)" % (
                fmt_money(per), ", ".join(only), CV.people_text(people))) if only else
            "and every airport on it is served by another route too")
        if n >= 2:
            # build 66 (to-do 213, Richard): a losing route flown by two or more aircraft loses one first, the one that
            # joined it last, kept off it for six months; the route is dropped only once a single aircraft still loses.
            # In his 1949 game two DC-3s lost money on MEL-SYD where one had made $17k per month, and dropping the route
            # stranded the airline: every other airport it held was out of DC-3 range
            off = trim_pick(p, rid)
            text = "take %s off route %s (%s), flown by %d aircraft" % (off, rid, line, n)
            reason += "; %d aircraft fly it, so one is taken off before the route is dropped" % n
            if md == "suggest":
                key = "ProfitGuard|" + rid
                if not _skipped_q(p, key) and not [x for x in suggestions(p) if x["Key"] == key]:
                    did = log_decision(p, "ProfitGuard", md, rid, text, "proposed", reason)
                    _suggest(p, key, "ProfitGuard", text[0].upper() + text[1:], {"Route": rid, "TakeOff": off}, did)
                continue
            take_one_off(p, off)
            did = log_decision(p, "ProfitGuard", md, rid, text, "queued", reason)
            tell(p, "Policy: " + text + ": " + reason + ".", did)
            continue
        text = "drop route %s (%s)" % (rid, line)
        if md == "suggest":
            key = "ProfitGuard|" + rid
            if not _skipped_q(p, key) and not [x for x in suggestions(p) if x["Key"] == key]:
                did = log_decision(p, "ProfitGuard", md, rid, text, "proposed", reason)
                _suggest(p, key, "ProfitGuard", text[0].upper() + text[1:], {"Route": rid}, did)
            continue
        drop_route(p, rid, only)
        did = log_decision(p, "ProfitGuard", md, rid, text, "queued", reason)
        tell(p, "Policy: " + text + ": " + reason + ".", did)


def trim_pick(p, rid):
    """build 66 (to-do 213): the aircraft Profit guard takes off route rid: the one that joined it last"""
    acs = [a for a in A.aircraft_of(p) if a["Route"] == rid]
    return max(acs, key=lambda a: (a.get("RouteSince", 0), a["Id"]))["Id"]


def take_one_off(p, aid):
    """build 66 (to-do 213): Profit guard takes aircraft aid off its losing route and keeps it off for DROP_KEEP_DAYS"""
    note_taken_off(p, aid, DROP_KEEP_DAYS, "Profit guard")
    A.unassign_route(p, aid)


def drop_route(p, rid, only):
    """build 62: take every aircraft off route rid (kept off it for a month) and pause Serve for the airports only it served;
    build 64 (to-do 204): no policy order flies its city pairs again for six months"""
    note_dropped_pairs(p, rid)
    for a in [x for x in A.aircraft_of(p) if x["Route"] == rid]:
        note_taken_off(p, a["Id"])
        A.unassign_route(p, a["Id"])
    gave = serve_pauses(p)
    for c in only:
        gave[c] = current_day()


EXTEND_RETRY_DAYS = 30     # build 62: a city no route could take as an extra stop is tried again after this many days


def _serve_extend(p, city, day, a, plan, waits, losing=None):
    """build 62 (to-do 200, Richard: milk runs; extend=on): add city as an extra stop of one of the airline's routes when
    that costs the route less a month than the new route Serve would make (plan, flown by aircraft a) is estimated to
    lose, or when no aircraft could go there at all (a is None). Only routes the policy made, flown as a line out and back
    with fewer than SERVE_MAX_LINE stops, each leg within the range of every aircraft on it. Build 75j (to-do 410): while
    the airline loses (losing: what it lost over its last three months), never an extra stop that costs the route money.
    Returns True when done"""
    from . import pricing as PR
    from . import routeplan as RP
    tried = S.players[p].setdefault("PolicyExtendTried", {})
    if current_day() - tried.get(city, -10 ** 9) < EXTEND_RETRY_DAYS:
        return False
    alt = None if a is None else plan["Gain"] - plan.get("FerryCost", 0.0) - plan.get("Loss", 0.0)
    alt_text = "" if a is None else "a new route with %s %s" % (a["Type"], a["Id"])
    full = a is None and A.fleet_full_q(p)
    if full:
        # build 63 (to-do 201, Richard): at the fleet limit no new aircraft can come, so a milk run is the only way to
        # serve the city: it is made whenever one of the airline's lines can take it
        alt_text = "the fleet is at its limit, so no new aircraft can be bought for it"
    if a is None and not full:
        # no aircraft could go: the other way is a new aircraft, the cheapest type on sale that reaches the city, whose
        # route estimate less a month's ownership is what the milk run must beat
        from .util import cfg
        eff = A.effective_airports(p)
        st = settings(p, "Serve")
        allowed = serve_types(st)
        for price, t in sorted((D.aircraft_price(t), t) for t in D.available_types(current_year())
                               if allowed is None or t in allowed):
            if _serve_reaches(p, city, t, eff, st, day):
                g = _serve_estimate(p, city, t, eff, st, day)
                if g is not None:
                    alt = g - cfg("Aircraft", "MonthlyFixedCostFraction") * price
                    alt_text = "a new route with a new %s, less a month's ownership" % t
                break
    if a is not None and alt >= 0:
        return False            # the idle aircraft's new route pays: no need for a milk run
    circ = A.connections_cfg()["MaxCircuity"]
    skip = set(S.players[p].get("PolicyFerries", [])) | set(S.players[p].get("PolicyRetire", []))
    best = None
    for r in A.routes_of(p):
        rid = r["Id"]
        # to-do 533: any route but one with Keep last on (was: only the policy's own routes)
        if r["Type"] != "Periodic" or r.get("Reposition") or rid in skip or r.get("KeepLast") or city in r["Airports"]:
            continue
        acs = [x for x in A.aircraft_of(p) if x["Route"] == rid]
        line = _as_line(list(r["Airports"]))
        if not acs or line is None or len(line) >= min(SERVE_MAX_LINE, RP.MAX_LINE_STOPS):
            continue
        rng = min(D.aircraft_type(x["Type"])["Range"] for x in acs)
        if min(distance(city, x) for x in line) > rng:
            continue
        typ, _, n = PR._route_seats_type(r)
        others = dict(day.pairs)
        for pr in sorted({pair_key(*x) for x in A.route_leg_pairs(r)}):
            others[pr] = max(0, others.get(pr, 0) - n)
        base = None
        for i in range(len(line) + 1):
            v = line[:i] + [city] + line[i:]
            if not RP.line_ok(v, rng, circ) or dropped_leg(p, list(zip(v, v[1:]))):
                continue
            stops = RP.line_stops(v)
            if A.route_problems(p, stops, "Periodic", check_rights=False) is not None:
                continue
            if base is None:
                base = PR.project_new_stops(p, list(r["Airports"]), typ, n, others)["Profit"]
            d = PR.project_new_stops(p, stops, typ, n, others)["Profit"] - base
            if best is None or d > best[0]:
                best = (d, rid, line, v, stops, n)
    # with an idle aircraft at hand the milk run must beat its new route; with none, it must beat the new aircraft's route
    # when that loses, and must not lose itself when a new aircraft's route would pay (the city would otherwise wait for one)
    need = alt if a is not None else (None if alt is None else min(alt, 0.0))
    if best is None or (need is not None and best[0] < need) or (losing is not None and best[0] < 0):
        tried[city] = current_day()
        return False
    d, rid, line, v, stops, n = best
    md = mode(p, "Serve")
    text = "serve %s as an extra stop: route %s (%s) becomes %s" % (city, rid, "-".join(line), "-".join(v))
    reason = "milk run (extend=on): with its %d aircraft the route is estimated to make %s per month %s than now, %s" % (
        n, fmt_money(abs(d)), "more" if d >= 0 else "less",
        ("and " + alt_text) if full else "and no aircraft could fly a new route there" if alt is None else "against %s per month for %s%s" % (
            fmt_money(alt), alt_text, "" if a is not None or alt < 0 else ", which no idle aircraft can fly now"))
    res = _replace_route(p, rid, stops, v)
    did = log_decision(p, "Serve", md, city, text, ("not done: " + res) if res else "queued", reason)
    if res:
        tried[city] = current_day()
        return False
    waits.pop(city, None)
    tell(p, "Policy: " + text[0].upper() + text[1:] + ".", did)
    return True


_ROUTE_MONTH = {}


def _route_last_month(rid):
    """the route's profit last month (0 when not known)"""
    from . import reports as RPT
    owner = S.routes.get(rid, {}).get("Owner")
    if owner is None:
        return 0.0
    # build 63: the report is made once a day for each airline (Serve with cities=all asks for every route on the 1st)
    key = (owner, current_day(), len(S.routes))
    if _ROUTE_MONTH.get("Key") != key:
        _ROUTE_MONTH.clear()
        _ROUTE_MONTH["Key"] = key
        tot = {}
        for x in RPT.route_summary_report(owner):
            tot[x["Route"]] = tot.get(x["Route"], 0.0) + float(x["Profit"])
        _ROUTE_MONTH["Profit"] = tot
    return _ROUTE_MONTH["Profit"].get(rid, 0.0)


def _commit(day, plan):
    from . import ai as AI
    if len(plan["Stops"]) == 2:
        k = AI.pair_key(*plan["Stops"])
        day.pairs[k] = day.pairs.get(k, 0) + 1
    if plan.get("Line"):
        day.new_lines[tuple(plan["Line"])] = plan["Route"]
    if plan.get("Route"):
        # build 37: two-airport routes count today's choices per route too (they are judged by the projection now)
        day.routes[plan["Route"]] = (day.route_n(plan["Route"]) if plan["Route"] in S.routes else day.routes.get(plan["Route"], 0)) + 1


# ---------- build 37 (to-do 67): Assign route by hand flies the aircraft empty to the route first ----------
def route_stops(p, rid):
    """airports of route rid: an existing route, or one created at the end of today"""
    if rid in S.routes:
        return S.routes[rid]["Airports"]
    for q in A.queued_actions(p, "CreateRoute"):
        if q["Args"]["Route"] == rid:
            return q["Args"]["Airports"]
    return None


def hand_ferry(p, a, stops, tree=None):
    """None when the aircraft can join a route through `stops` on its own (where it is, or along its route); else
    (airport, cost, path) of the cheapest repositioning flight (build 39, to-do 71: any number of legs through airports with
    usable landing rights, each within range) to the route's nearest stop, or False when there is none"""
    from . import routeplan as RP
    if set(A.joinable_airports(a)) & set(stops):
        return None
    at = A.aircraft_at(a)
    j = (tree or RP.Tree(p, a["Type"], at)).join(stops)
    if j is None or A.route_problems(p, j[1], "Finite") is not None:
        return False
    return j[0], j[2], j[1]


def assign_by_hand(p, aid, rid):
    """the player's Assign route: straight on when the aircraft can join the route, else a repositioning flight (a finite
    route, flown once, selling tickets to its own stops, deleted once flown) to the nearest airport of the route, then the
    route. Build 39 (38.7): the route order waits for the flight, even when the aircraft must first fly on along its old
    route to where the flight starts."""
    a = S.aircraft.get(aid)
    stops = route_stops(p, rid)
    if not a or a["Owner"] != p or stops is None:
        return A.assign_route(p, aid, rid)
    f = hand_ferry(p, a, stops)
    if not f:
        return A.assign_route(p, aid, rid)
    at, cost, path = A.aircraft_at(a), f[1], f[2]
    chk = A.aircraft_action_check(p, aid)
    if chk:
        return chk
    res = A.queue_create_route(p, path, "Finite", A.unique_route_name(p, "Reposition %s %s" % (aid, "-".join(path))), reposition=True)
    if isinstance(res, str):
        return res
    S.players[p].setdefault("PolicyFerries", []).append(res[0])
    A.assign_route(p, aid, res[0])
    A.assign_route(p, aid, rid, via=res[0])
    return "Queued: %s flies %s (a repositioning flight selling tickets to its stops, about %s) and then joins route %s" % (
        aid, "-".join(path), fmt_money(cost), rid)


def tidy_ferries(p):
    """ferry routes the policy made are deleted once no aircraft flies them or is waiting to"""
    fl = S.players[p].get("PolicyFerries", [])
    if not fl:
        return
    queued = {q["Args"]["Route"] for q in S.queue if q["Player"] == p and q["Action"] in ("AssignRoute", "CreateRoute")}
    keep = []
    for rid in fl:
        if rid in queued or any(a["Route"] == rid or a.get("NextRoute") == rid for a in S.aircraft.values()) or \
                any(x["Args"].get("Route") == rid for a in S.aircraft.values() for x in a["Pending"]):
            keep.append(rid)
        elif A.route_owned_q(p, rid) and not A.queued_actions(p, "DeleteRoute"):
            A.delete_route(p, rid)
        elif A.route_owned_q(p, rid):
            keep.append(rid)
    S.players[p]["PolicyFerries"] = keep


def tidy_retired(p):
    """build 39 (49b): a route Improve routes replaced is deleted once no aircraft flies it or is on its way to it"""
    fl = S.players[p].get("PolicyRetire", [])
    if not fl:
        return
    keep = []
    for rid in fl:
        if not A.route_owned_q(p, rid):
            continue
        if any(a["Route"] == rid or a.get("NextRoute") == rid or a.get("ThenRoute") == rid for a in S.aircraft.values()) or \
                any(x["Args"].get("Route") == rid for a in S.aircraft.values() for x in a["Pending"]) or \
                any(q["Args"].get("Route") == rid for q in S.queue if q["Player"] == p and q["Action"] == "AssignRoute"):
            keep.append(rid)
        elif not any(q["Args"].get("Route") == rid for q in A.queued_actions(p, "DeleteRoute")):
            A.delete_route(p, rid)
            keep.append(rid)
        else:
            keep.append(rid)
    S.players[p]["PolicyRetire"] = keep


# =====================================================================
#  Build 39 (policy phase 3): moving aircraft between routes (to-do 70) and improving routes (to-do 49b)
# =====================================================================

def _settled(a):
    """an aircraft flying its route with no change waiting"""
    return a["Route"] and a["Status"] != "Blocked" and not a.get("NextRoute") and not a.get("StopAt") and not a.get("ThenRoute") \
        and not a["Pending"]


def _stayed(a, days):
    since = a.get("RouteSince")
    return since is None or current_day() - since >= days


def rebalance(p, day=None):
    """on the 1st: an aircraft on a route with more of the airline's aircraft than its best share moves to where it adds
    more, when that beats what its route loses by the margin. It flies on along its route when the new one meets it, or
    takes a repositioning flight."""
    from . import pricing as PR
    md = mode(p, "Rebalance")
    if md == "off" or current_date()[2] != 1:
        return day
    st = settings(p, "Rebalance")
    rst = dict(settings(p, "RouteIdle"), Ferry=True)
    ferries = set(S.players[p].get("PolicyFerries", [])) | set(S.players[p].get("PolicyRetire", []))
    adv = PR.route_aircraft_advice(p)
    busy = _queued_aircraft(p)
    on = {}
    for a in A.aircraft_of(p):
        if _settled(a) and a["Id"] not in busy:
            on.setdefault(a["Route"], []).append(a)
    over = sorted(((len(on.get(rid, [])) - x["Best share"], rid) for rid, x in adv.items()
                   if rid not in ferries and len(on.get(rid, [])) > x["Best share"]), reverse=True)
    moves = 0
    for excess, rid in over:
        if moves >= st["MaxMoves"]:
            break
        cand = [a for a in on.get(rid, []) if _stayed(a, st["MinStayDays"]) and not kept_in_place(p, a)]
        # aircraft on the ground first (they can leave at once), then the rest, at most three of each route
        cand = sorted(cand, key=lambda a: (a["Status"] == "Flying", a["Id"]))[:3]
        if not cand:
            continue
        day = day or _Day(p)
        n = day.route_n(rid)
        loss = day.project(rid, n) - day.project(rid, n - 1)
        best = None
        for a in cand:
            loc = A.aircraft_at(a)
            if loc not in A.effective_airports(p):
                continue
            plan, runners, _ = plan_for(p, a, day, rst, loc=loc, exclude=rid)
            if plan is None:
                continue
            # it may reach the new route along its own route, without a repositioning flight
            meet = [x for x in A.joinable_airports(a) if x in plan["Stops"]]
            if meet and plan["At"] != loc:
                plan = dict(plan, At=meet[0], Path=[loc, meet[0]], FerryCost=0.0, Days=0.0, Along=True)
                plan["Score"] = plan["Gain"]
            if best is None or plan["Score"] > best[1]["Score"]:
                best = (a, plan, runners, loc)
        if best is None:
            continue
        a, plan, runners, loc = best
        bar = loss + st["Margin"] * abs(loss)
        if plan["Score"] <= bar:
            continue
        aid = a["Id"]
        key = "Rebalance|" + aid
        rest = _plan_text(aid, a, plan, loc).split(" at %s " % loc, 1)[1]
        rest = ("join " + rest[len("joins "):]) if rest.startswith("joins ") else ("open " + rest[len("opens "):]) if rest.startswith("opens ") else rest
        text = "move %s %s off route %s (%s) to %s" % (a["Type"], aid, rid, "-".join(S.routes[rid]["Airports"]), rest)
        # build 93 (Richard 27 Nov 2026: "If R1308 loses its one aircraft, then how could it then lose anything?"): loss is
        # the route's projected profit with this aircraft less without it, said as what the route gives up
        if loss < 0:
            gives = "with one fewer it makes about %s per month more" % fmt_money(-loss)
        elif n - 1 <= 0:
            gives = "it makes about %s per month with this one and nothing without it" % fmt_money(loss)
        else:
            gives = "with one fewer it makes about %s per month less" % fmt_money(loss)
        reason = ("route %s has %d of your aircraft, %d more than its best share; %s; this aircraft adds %s per month "
                  "elsewhere%s" % (rid, n, excess, gives, fmt_money(plan["Score"]),
                                   "" if plan["At"] == loc else " after the flight there"))
        if md == "suggest":
            if not _skipped_q(p, key) and not [x for x in suggestions(p) if x["Key"] == key]:
                did = log_decision(p, "Rebalance", md, aid, text, "proposed", reason, runners)
                _suggest(p, key, "Rebalance", text[0].upper() + text[1:], dict(
                    {k: plan.get(k) for k in ("Stops", "Line", "Route", "Gain", "At", "Path", "FerryCost", "Days", "Along")}, From=rid), did)
            moves += 1
            continue
        res = _move(p, aid, plan, loc)
        if res:
            log_decision(p, "Rebalance", md, aid, text, "not done: " + res, reason, runners)
            continue
        day.routes[rid] = n - 1
        _commit(day, plan)
        moves += 1
        did = log_decision(p, "Rebalance", md, aid, text, "queued", reason, runners)
        tell(p, "Policy: " + text[0].upper() + text[1:] + ".", did)
    return day


def _move(p, aid, plan, loc):
    """an aircraft already on a route goes to the plan's route: along its own route when that meets it, else by a
    repositioning flight from where it is (or is flying to)"""
    if plan.get("Along"):
        rid = plan.get("Route")
        if rid is None:
            # a new route it meets along its own: created now, joined where they meet
            res = A.queue_create_route(p, plan["Stops"], "Periodic", A.unique_route_name(p, "-".join(plan.get("Line") or plan["Stops"])),
                                       express=bool(plan.get("Line")) and bool(settings(p, "RouteIdle").get("Express")))
            if isinstance(res, str):
                return res
            rid = res[0]
            for q in A.queued_actions(p, "CreateRoute"):
                if q["Args"]["Route"] == rid:
                    q["Args"]["MadeBy"] = "policy"
            A.optimize_route_prices(p, rid)
            plan["Route"] = rid
        A.assign_route(p, aid, rid)
        return ""
    return carry_out(p, aid, plan, loc)


FULL_FLEET_MONTHS = (1, 4, 7, 10)    # build 75z: the months Improve routes acts in once the fleet is full


def improve_routes(p, day=None):
    """on the 1st (build 75z: once the fleet is full, the 1st of January, April, July and October): one change to each
    route (add, drop or swap a stop) when the changed route's projection, with the same
    aircraft, beats the route as it is by the margin. The new route is created, the aircraft move to it (each switches at
    the first airport of it that it reaches, as for any route change), and the old route is deleted once empty."""
    from . import pricing as PR
    from . import routeplan as RP
    md = mode(p, "ImproveRoutes")
    if md == "off" or current_date()[2] != 1:
        return day
    from . import fleet as FL
    if FL.fleet_full_q(p) and current_date()[1] not in FULL_FLEET_MONTHS:
        # build 75z (Richard 21 Nov 2026, goal-test rounds 173-176): once the airline's fleet is at its limit, every 3
        # months (January, April, July, October); about 19% faster over four test games, net worth about the same
        return day
    st = settings(p, "ImproveRoutes")
    budget = RP.Budget(int(settings(p, "RouteIdle").get("Budget", 1500)))
    ferries = set(S.players[p].get("PolicyFerries", [])) | set(S.players[p].get("PolicyRetire", []))
    eff = A.effective_airports(p)
    circ = A.connections_cfg()["MaxCircuity"]
    today = current_day()
    from .util import days_from_civil
    for r in A.routes_of(p):
        if budget.left <= 0:
            break
        rid = r["Id"]
        # to-do 533: any route, whoever made it, unless Keep last keeps its stops (was: the policy's own, or all with AllRoutes)
        if r["Type"] != "Periodic" or rid in ferries or r.get("KeepLast"):
            continue
        keep = ()
        if serve_all_q(settings(p, "Serve").get("Cities", "")) and mode(p, "Serve") != "off":
            # build 62 (to-do 200): with cities=all a route may change, but never drop an airport only it serves
            others_at = {c for x in A.routes_of(p) if x["Id"] != rid and x["Type"] == "Periodic" for c in x["Airports"]}
            keep = {c for c in r["Airports"] if c not in others_at}
        elif any(c in r["Airports"] for c in serve_cities(p)):
            continue            # build 58 (to-do 174): a route serving a city of the Serve order is kept as it is
        if today - days_from_civil(r.get("Created") or [1900, 1, 1]) < st["MinStayDays"]:
            continue
        acs = [a for a in A.aircraft_of(p) if a["Route"] == rid]
        if not acs or any(not _settled(a) for a in acs):
            continue
        typ, _, n = PR._route_seats_type(r)
        rng = min(D.aircraft_type(a["Type"])["Range"] for a in acs)
        day = day or _Day(p)
        stops = list(r["Airports"])
        # build 40: the route's own aircraft are not competitors. The pair counts hold every aircraft on a pair, this
        # route's included, so in build 39 the route as it is was priced as if its own aircraft were rivals while a
        # changed route through other pairs was not, and a route could be changed back and forth every few months
        others = dict(day.pairs)
        for pr in sorted({pair_key(*x) for x in A.route_leg_pairs(r)}):
            others[pr] = max(0, others.get(pr, 0) - n)

        def value(v):
            return worth(p, PR.project_new_stops(p, v, typ, n, others)) if n > 0 else 0.0
        base = value(stops)
        line = _as_line(stops)
        variants = []
        if line is not None:
            # a line: drop an inner stop, add one between two stops, or swap an inner stop
            for i in range(1, len(line) - 1):
                variants.append(line[:i] + line[i + 1:])
            for i in range(len(line) - 1):
                for x in eff:
                    if x not in line:
                        variants.append(line[:i + 1] + [x] + line[i + 1:])
            for i in range(1, len(line) - 1):
                for x in eff:
                    if x not in line:
                        variants.append(line[:i] + [x] + line[i + 1:])
            variants = [v for v in variants if len(v) <= RP.MAX_LINE_STOPS and RP.line_ok(v, rng, circ)]
            variants.sort(key=lambda v: RP.line_miles(v))
            variants = [(v, RP.line_stops(v)) for v in variants]
        else:
            # any other repeating route: drop one stop, or add one between two stops
            for i in range(len(stops)):
                if len(stops) > 2:
                    variants.append(stops[:i] + stops[i + 1:])
            for i in range(len(stops)):
                for x in eff:
                    if x not in stops and len(stops) < RP.MAX_AIRPORTS:
                        variants.append(stops[:i + 1] + [x] + stops[i + 1:])
            variants = [(None, v) for v in variants if A.route_problems(p, v, "Periodic", check_rights=False) is None and
                        all(distance(*pr) <= rng for pr in A.route_leg_pairs({"Airports": v, "Type": "Periodic"}))]
        best = None
        been = {h[0] for h in S.players[p].get("PolicyImproved", {}).get(rid, []) if today - h[1] < IMPROVE_MEMORY_DAYS}
        if keep:
            variants = [(ln, v) for ln, v in variants if all(c in v for c in keep)]
        for ln, v in variants:
            if _shape(v) in been:
                continue
            if not budget.spend():
                break
            val = value(v)
            if best is None or val > best[2]:
                best = (ln, v, val)
        if best is None or best[2] <= base + st["Margin"] * abs(base):
            continue
        ln, v, val = best
        name = "-".join(ln) if ln else "-".join(v)
        text = "change route %s (%s) to %s: projected %s per month with its %d aircraft, against %s as it is" % (
            rid, "-".join(_as_line(stops) or stops), name, fmt_money(val), n, fmt_money(base))
        reason = "beats the route as it is by more than %d%%" % round(100 * st["Margin"])
        key = "ImproveRoutes|" + rid
        if md == "suggest":
            if not _skipped_q(p, key) and not [x for x in suggestions(p) if x["Key"] == key]:
                did = log_decision(p, "ImproveRoutes", md, rid, text, "proposed", reason)
                _suggest(p, key, "ImproveRoutes", text[0].upper() + text[1:], {"Stops": v, "Line": ln, "From": rid}, did)
            continue
        res = _replace_route(p, rid, v, ln)
        did = log_decision(p, "ImproveRoutes", md, rid, text, ("not done: " + res) if res else "queued", reason)
        if not res:
            tell(p, "Policy: " + text[0].upper() + text[1:] + ".", did)
    return day


def _as_line(stops):
    """the line a repeating route flies out and back (A-X-B-X is A-X-B), or None"""
    n = len(stops)
    if n == 2:
        return list(stops)
    if n % 2 == 1 or n < 4:
        return None
    k = n // 2
    line = stops[:k + 1]
    from . import routeplan as RP
    return line if RP.line_stops(line) == list(stops) else None


def _shape(stops):
    """a route's airports as a key that is the same whichever stop the route starts at or which way it runs"""
    st = list(stops)
    alts = []
    for seq in (st, st[::-1]):
        for i in range(len(seq)):
            alts.append("-".join(seq[i:] + seq[:i]))
    return min(alts)


def _replace_route(p, rid, stops, line):
    """create the changed route, move every aircraft of route rid to it, and retire rid"""
    r = S.routes[rid]
    prob = A.route_problems(p, stops, "Periodic")
    if prob:
        return prob
    res = A.queue_create_route(p, stops, "Periodic", A.unique_route_name(p, "-".join(line or stops)), express=bool(r.get("Express")))
    if isinstance(res, str):
        return res
    new = res[0]
    # build 40: the new route remembers the shapes its line had, so Improve routes does not change it back
    hist = S.players[p].setdefault("PolicyImproved", {})
    hist[new] = [h for h in hist.pop(rid, []) if current_day() - h[1] < IMPROVE_MEMORY_DAYS] + [[_shape(r["Airports"]), current_day()]]
    for q in A.queued_actions(p, "CreateRoute"):
        if q["Args"]["Route"] == new:
            q["Args"]["MadeBy"] = "policy"
            q["Args"]["Spacing"] = bool(r.get("Spacing", True))
    for a in A.aircraft_of(p):
        if a["Route"] == rid:
            A.assign_route(p, a["Id"], new)
    A.optimize_route_prices(p, new)
    S.players[p].setdefault("PolicyRetire", []).append(rid)
    return ""


# =====================================================================
#  Re-price and spacing
# =====================================================================

def _flying(p, blocked=False):
    """{route id: aircraft on it} for airline p (Blocked aircraft, not at an airport of their route, only with blocked=True)"""
    out = {}
    for a in A.aircraft_of(p):
        if a["Route"] and (blocked or a["Status"] != "Blocked"):
            out[a["Route"]] = out.get(a["Route"], 0) + 1
    return out


def reprice_on_change(p):
    """build 72 (Richard 5 Nov 2026: the Reprice order dropped, its work part of automatic optimization): an airline whose
    Months (Players table, OptimizeEvery) is above 0 has a route re-priced at the end of any day its aircraft change in
    number or in type, or (build 74s, to-do 374) when another airline begins flying one of its city pairs. Months 0: the
    player sets every fare, and nothing re-prices them"""
    on = int(S.players[p].get("OptimizeEvery") or 0) > 0
    fl = {}
    for a in A.aircraft_of(p):
        if a["Route"] and a["Status"] != "Blocked":
            fl.setdefault(a["Route"], []).append(a["Type"])
    rivals = A.rivals_by_pair(p)
    for r in A.routes_of(p):
        if r["Id"] in S.players[p].get("PolicyFerries", []) or r["Id"] in S.players[p].get("PolicyRetire", []):
            continue
        types = sorted(fl.get(r["Id"], []))
        n = len(types)
        was, wast = r.get("PolicyAircraft"), r.get("PolicyTypes")
        r["PolicyAircraft"] = n
        r["PolicyTypes"] = types
        # build 74s (to-do 374, naive bot G2: a rival opened Boston-New Orleans and the route's fares stayed as they were,
        # projected at $37,600 per month against $104,000 at optimized fares, until the bot pressed Optimize all): another
        # airline beginning to fly one of the route's city pairs re-prices it too
        riv = sorted({x for pr in A.route_leg_pairs(r) for x in rivals.get(tuple(sorted(pr)), ())})
        wasr = r.get("PolicyRivals")
        r["PolicyRivals"] = riv
        if not on or was is None or n == 0:
            continue
        new_riv = [x for x in riv if wasr is not None and x not in wasr]
        if was != n:
            why = "its aircraft went from %d to %d" % (was, n)
        elif wast is not None and wast != types:
            why = "its aircraft changed type (%s to %s)" % (_types_text(wast), _types_text(types))
        elif new_riv:
            why = "%s began flying one of its city pairs" % " and ".join(player_name(x) for x in new_riv)
        else:
            continue
        if not any(q["Args"].get("Route") == r["Id"] for q in A.queued_actions(p, "OptimizeRoute")) and not A.queued_actions(p, "OptimizeAll"):
            A.optimize_route_prices(p, r["Id"])
            log_message(p, "Route %s (%s) re-priced at the end of today: %s (Months %d, Players table)." % (
                r["Id"], "-".join(r["Airports"]), why, int(S.players[p]["OptimizeEvery"])))
    # a proposal of the Reprice order (games saved before build 72) for a route no longer owned is out of date
    for s in [x for x in suggestions(p) if x["Order"] == "Reprice" and not A.route_owned_q(p, x["Plan"]["Route"])]:
        _drop_suggestion(p, s["Key"])


def _types_text(ts):
    out = []
    for t in sorted(set(ts)):
        k = ts.count(t)
        out.append("%s%s" % ("%d " % k if k > 1 else "", t))
    return ", ".join(out) or "none"


def route_study(p):
    """the Buy route studies order: on the 1st of a month, with Route advice off, a route study when the latest is
    EveryMonths old (or there is none), the airline holds rights at MinAirports airports or more, and the price is at
    most MaxShare of the cash above the Reserve"""
    from . import advice as ADV
    from . import market as MK
    from . import rights as RT
    from . import policyrights as POLR
    md = mode(p, "RouteStudy")
    if md == "off" or ADV.on() or current_date()[2] != 1:
        return
    st = settings(p, "RouteStudy")
    key = "RouteStudy|" + p
    _drop_suggestion(p, key)
    y, m = current_date()[0], current_date()[1]
    studies = MK.route_studies(p)
    if studies:
        last = max(tuple(x["Date"]) for x in studies)
        age = (y - last[0]) * 12 + (m - last[1])
        if age < max(1, int(st["EveryMonths"])):
            return
    if len(RT.held_airports(p)) < max(2, int(st["MinAirports"])):
        return
    price = MK.cost("detailed")
    spare = S.players[p]["Cash"] - POLR.cash_floor(p)
    if price > float(st["MaxShare"]) * spare:
        return
    why = ("%s latest route study is %d months old" % (player_name(p) + "'s", age) if studies else
           "%s has no route study" % player_name(p)) + "; it costs %s of %s above the reserve" % (
        fmt_money(price), fmt_money(max(0.0, spare)))
    text = "buy a route study for %s" % fmt_money(price)
    if md == "suggest":
        if not _skipped_q(p, key):
            did = log_decision(p, "RouteStudy", md, p, text, "proposed", why)
            _suggest(p, key, "RouteStudy", text[0].upper() + text[1:], {}, did)
        return
    res = MK.route_study(p)
    did = log_decision(p, "RouteStudy", md, p, text, res, why)
    if not res.startswith("Rejected"):
        tell(p, "Policy: " + res, did)


def spacing(p):
    md = mode(p, "Spacing")
    k = settings(p, "Spacing").get("MinAircraft", 2)
    fl = _flying(p)
    for r in A.routes_of(p):
        key = "Spacing|" + r["Id"]
        n = fl.get(r["Id"], 0)
        if md == "off" or r.get("Spacing") or r.get("PolicySpacingDone") or n < max(2, k) or \
                r["Id"] in S.players[p].get("PolicyFerries", []):
            if r.get("Spacing"):
                _drop_suggestion(p, key)
            continue
        text = "space the %d aircraft of route %s (%s) evenly" % (n, r["Id"], "-".join(r["Airports"]))
        if md == "suggest":
            if not [s for s in suggestions(p) if s["Key"] == key]:
                did = log_decision(p, "Spacing", md, r["Id"], text, "proposed", "%d or more aircraft on the route" % k)
                _suggest(p, key, "Spacing", text[0].upper() + text[1:], {"Route": r["Id"]}, did)
            continue
        A.set_route_spacing(p, r["Id"], True)
        r["PolicySpacingDone"] = True
        did = log_decision(p, "Spacing", md, r["Id"], text, "done", "%d or more aircraft on the route" % k)
        tell(p, "Policy: " + text + ".", did)
    for s in [x for x in suggestions(p) if x["Order"] == "Spacing" and not A.route_owned_q(p, x["Plan"]["Route"])]:
        _drop_suggestion(p, s["Key"])


# =====================================================================
#  The daily run; OK and Dismiss
# =====================================================================

ONLY_PLAYER = None     # build 50 (to-do 108): in an airline's own process (weekly split) only its orders run


def daily_tick():
    """after the day's flights, before the day's queued actions"""
    from . import fleet as FL
    FL.POLICY_ORDERING["on"] = True
    try:
        _daily_tick()
    finally:
        FL.POLICY_ORDERING["on"] = False


def _daily_tick():
    from . import policyfleet as POLF
    from .util import current_month_index
    for p in player_ids():
        if not active_player_q(p) or (ONLY_PLAYER is not None and p != ONLY_PLAYER):
            continue
        # build 41: the if branches that hold today, fixed for the whole day
        choose_branches(p)
        POLF.rescue(p)                # build 60 (Q4): first, while cash is below zero
        tidy_ferries(p)
        tidy_retired(p)
        # proposals for aircraft no longer idle, and landing rights proposed for an earlier month's draft, are out of date
        idle = {a["Id"] for a in idle_aircraft(p)}
        for s in [x for x in suggestions(p) if (x["Order"] == "RouteIdle" and x["Key"].split("|", 1)[1] not in idle) or
                  (x["Order"] in RIGHTS_ORDERS and x["Plan"].get("Month") != current_month_index())]:
            _drop_suggestion(p, s["Key"])
        # build 39: one day's reckoning shared by the orders that place aircraft, so none counts the same free demand twice
        POLF.replacements(p)
        POLF.right_size_tick(p)
        POLF.mix_deliveries(p)
        POLF.close_deliveries(p)
        POLF.tidy_hand_downs(p)       # to-do 486
        route_study(p)                # before the orders that place aircraft, which try the pairs it finds
        profit_guard(p)               # build 62 (to-do 200): before Serve, so a dropped city is not served again at once
        day = serve(p)                # build 58 (to-do 174): before idle aircraft are placed elsewhere
        day = route_idle(p, day)
        day = rebalance(p, day)
        day = improve_routes(p, day)
        # build 46 (to-do 107): Trim losers on the 1st, before buying, so that the places it frees can be filled
        POLF.trim_losers(p)
        POLF.mix_tick(p)
        day = POLF.spend(p, day)
        POLF.replace(p, day)
        reprice_on_change(p)          # build 72: the Reprice order's work, for every airline with Months above 0
        A.note_order_rivals(p)        # build 74t (to-do 377): a rival on the route an order joins on delivery
        spacing(p)


def turn_due(p, key, every):
    """build 47 (to-do 105): an order with Every N > 0 acts at the airline's turn, every N days (the computers' decision
    days until build 46, AILastDecision); each order keeps its own last turn (PolicyTurns). N = 0: every day"""
    if every <= 0:
        return True
    turns = S.players[p].setdefault("PolicyTurns", {})
    last, d = turns.get(key, -10 ** 9), current_day()
    if d >= last >= d - every + 1:
        return False
    turns[key] = d
    return True


def turn_tick():
    """build 47 (to-do 105): after every airline's daily orders, each airline in turn: Trim losers, Spend and Auctions
    when their Every is above 0 and their turn has come (Auctions with every=0 every day). This is where, and the order
    in which, the computers decided until build 46 (ai.ai_daily_tick: review, buy, auctions), so their queued actions
    come in the same order and their cash is the same to the cent"""
    from . import fleet as FL
    FL.POLICY_ORDERING["on"] = True
    try:
        _turn_tick()
    finally:
        FL.POLICY_ORDERING["on"] = False


def _turn_tick():
    from . import policyfleet as POLF
    from . import policyrights as POLR
    for p in player_ids():
        if not active_player_q(p) or (ONLY_PLAYER is not None and p != ONLY_PLAYER):
            continue
        POLF.trim_losers(p, turn=True)
        POLF.spend(p, turn=True)
        POLR.auctions(p)


def upgrade_computers():
    """build 47 (to-do 105): a computer airline saved by builds 35-46 played the Classic preset and decided its buying,
    selling and bids in ai.py; it now plays the Computer preset, which does the same as orders. Its decision days carry
    over (AILastDecision, AIReviewMonth), so the game goes on exactly as before. Gives the airlines changed"""
    out = []
    for p in player_ids():
        pl = S.players[p]
        if computer_q(p) and "PolicyTurns" in pl and pl.get("Policy") is None:
            # build 59: a computer airline of a game saved by builds 47-58 played the Computer preset by default; it goes on
            # with it, so the saved game plays as before (new games give the computers Autopilot at the start)
            pl["Policy"] = _complete(preset_policy("Simple"))
            continue
        if not computer_q(p) or "PolicyTurns" in pl:
            continue
        pol = pl.get("Policy")
        if pol is not None and not (isinstance(pol, dict) and pol.get("Name") == "Classic"):
            continue
        pl["Policy"] = _complete(preset_policy("Simple"))
        last = pl.get("AILastDecision", -10 ** 9)
        pl["PolicyTurns"] = {"TrimLosers": last, "Spend": last, "Auctions": last}
        if "AIReviewMonth" in pl:
            pl["PolicyTrimMonth"] = pl["AIReviewMonth"]
        out.append(p)
    return out


def _find(p, sid):
    for s in suggestions(p):
        if s["Id"] == sid:
            return s
    return None


def accept_suggestion(p, sid):
    s = _find(p, sid)
    if s is None:
        return A.reject("that proposal is no longer waiting")
    _drop_suggestion(p, s["Key"])
    subj = s["Key"].split("|", 1)[1]
    if s["Order"] == "RouteIdle":
        if subj not in {a["Id"] for a in idle_aircraft(p)}:
            return A.reject(subj + " is no longer idle")
        plan = dict(s["Plan"])
        a = S.aircraft[subj]
        if plan["At"] != a["Location"] and plan["At"] not in plan["Stops"]:
            return A.reject("the proposal is out of date")
        if plan["At"] != a["Location"]:
            from . import routeplan as RP
            j = RP.Tree(p, a["Type"], a["Location"]).join(plan["Stops"])
            if j is None:
                return A.reject("the proposal is out of date: no repositioning flight reaches the route now")
            plan["At"], plan["Path"], plan["FerryCost"] = j
        res = carry_out(p, subj, plan)
        if res:
            log_decision(p, "RouteIdle", "suggest", subj, s["Text"], "OK pressed, not done: " + res, "")
            return A.reject(res)
        log_decision(p, "RouteIdle", "suggest", subj, s["Text"], "OK pressed: queued", "")
        return "Queued: " + s["Text"]
    if s["Order"] == "Serve":
        # build 58 (to-do 174): the proposal is made afresh, since aircraft and routes may have changed since
        if serving(p, subj):
            return A.reject("%s is served already" % subj)
        if (s.get("Plan") or {}).get("Buy"):
            res = A.buy_aircraft(p, s["Plan"]["Buy"], tag="Serve " + subj)
            log_decision(p, "Serve", "suggest", subj, s["Text"], "OK pressed: " + ("queued" if res.startswith("Queued") else
                                                                                   "not done: " + res), "")
            if res.startswith("Queued"):
                from . import policyfleet as POLF
                POLF.note_purchase(p, s["Plan"]["Buy"])
            return res
        a, plan, why = _serve_plan(p, subj, serve_losing(p, settings(p, "Serve")), _Day(p))
        if a is None:
            return A.reject("the proposal is out of date: " + why)
        res = _move(p, a["Id"], plan, A.aircraft_at(a)) if a["Route"] else carry_out(p, a["Id"], plan)
        log_decision(p, "Serve", "suggest", subj, s["Text"], ("OK pressed, not done: " + res) if res else "OK pressed: queued", "")
        return A.reject(res) if res else "Queued: " + s["Text"]
    if s["Order"] == "ProfitGuard":
        rid = (s.get("Plan") or {}).get("Route")
        if not A.route_owned_q(p, rid):
            return A.reject("route %s is no longer yours" % rid)
        off = (s.get("Plan") or {}).get("TakeOff")
        if off:
            if not (off in S.aircraft and S.aircraft[off]["Owner"] == p and S.aircraft[off]["Route"] == rid):
                return A.reject("the proposal is out of date: %s no longer flies route %s" % (off, rid))
            take_one_off(p, off)
        else:
            drop_route(p, rid, [])
        log_decision(p, "ProfitGuard", "suggest", subj, s["Text"], "OK pressed: queued", "")
        return "Queued: " + s["Text"]
    if s["Order"] == "Rebalance":
        a = S.aircraft.get(subj)
        plan = dict(s["Plan"])
        if not a or a["Route"] != plan.get("From") or not _settled(a):
            return A.reject("the proposal is out of date: %s is no longer settled on route %s" % (subj, plan.get("From")))
        loc = A.aircraft_at(a)
        if not plan.get("Along") and plan["At"] != loc:
            from . import routeplan as RP
            j = RP.Tree(p, a["Type"], loc).join(plan["Stops"])
            if j is None:
                return A.reject("the proposal is out of date: no repositioning flight reaches the route now")
            plan["At"], plan["Path"], plan["FerryCost"] = j
        res = _move(p, subj, plan, loc)
        log_decision(p, "Rebalance", "suggest", subj, s["Text"], ("OK pressed, not done: " + res) if res else "OK pressed: queued", "")
        return A.reject(res) if res else "Queued: " + s["Text"]
    if s["Order"] == "ImproveRoutes":
        plan = s["Plan"]
        if not A.route_owned_q(p, plan["From"]):
            return A.reject("route %s no longer exists" % plan["From"])
        res = _replace_route(p, plan["From"], plan["Stops"], plan.get("Line"))
        log_decision(p, "ImproveRoutes", "suggest", subj, s["Text"], ("OK pressed, not done: " + res) if res else "OK pressed: queued", "")
        return A.reject(res) if res else "Queued: " + s["Text"]
    if s["Order"] in RIGHTS_ORDERS:
        from . import policyrights as POLR
        res = POLR.accept(p, s)
        log_decision(p, s["Order"], "suggest", subj, s["Text"], "OK pressed: " + res, "")
        return res
    if s["Order"] in ("Spend", "Mix", "TrimLosers", "Replace"):
        from . import policyfleet as POLF
        res = POLF.accept(p, s)
        log_decision(p, s["Order"], "suggest", subj, s["Text"], "OK pressed: " + res, "")
        return res
    if s["Order"] == "Auctions":
        from . import policyrights as POLR
        res = POLR.accept_bid(p, s)
        log_decision(p, s["Order"], "suggest", subj, s["Text"], "OK pressed: " + res, "")
        return res
    if s["Order"] == "RouteStudy":
        from . import market as MK
        res = MK.route_study(p)
        log_decision(p, s["Order"], "suggest", subj, s["Text"], "OK pressed: " + res, "")
        return A.reject(res[len("Rejected: "):]) if res.startswith("Rejected: ") else res
    if s["Order"] == "Reprice":
        res = A.optimize_route_prices(p, subj)
    else:
        res = A.set_route_spacing(p, subj, True)
        if A.route_owned_q(p, subj):
            S.routes[subj]["PolicySpacingDone"] = True
    log_decision(p, s["Order"], "suggest", subj, s["Text"], "OK pressed: " + res, "")
    return res


def dismiss_suggestion(p, sid):
    s = _find(p, sid)
    if s is None:
        return A.reject("that proposal is no longer waiting")
    _drop_suggestion(p, s["Key"])
    subj = s["Key"].split("|", 1)[1]
    if s["Order"] == "Spacing" and A.route_owned_q(p, subj):
        S.routes[subj]["PolicySpacingDone"] = True
    else:
        S.players[p].setdefault("PolicySkip", {})[s["Key"]] = current_day() + DISMISS_DAYS
    did = log_decision(p, s["Order"], "suggest", subj, s["Text"], "dismissed", "")
    # build 36 (G1): kept, so a proposal dismissed by mistake can be brought back from the decision log
    kept = [x for x in dismissed(p) if x["Key"] != s["Key"]] + [dict(s, Decision=did)]
    S.players[p]["PolicyDismissed"] = kept[-DISMISSED_KEPT:]
    return "Dismissed: " + s["Text"] + ("" if s["Order"] == "Spacing" else " (not proposed again for %d days)" % DISMISS_DAYS)


def dismissed(p):
    return S.players[p].get("PolicyDismissed", [])


def bring_back(p, did):
    """build 36 (G1): the proposal dismissed in decision `did` waits for OK or Dismiss again (Bring back in the decision log).
    Accepting it checks again that it can still be done."""
    s = next((x for x in dismissed(p) if x.get("Decision") == did), None)
    if s is None:
        return A.reject("that dismissed proposal can no longer be brought back")
    S.players[p]["PolicyDismissed"] = [x for x in dismissed(p) if x is not s]
    subj = s["Key"].split("|", 1)[1]
    S.players[p].get("PolicySkip", {}).pop(s["Key"], None)
    if s["Order"] == "Spacing" and A.route_owned_q(p, subj):
        S.routes[subj]["PolicySpacingDone"] = False
    if not any(x["Key"] == s["Key"] for x in suggestions(p)):
        lst = suggestions(p) + [{k: v for k, v in s.items() if k != "Decision"}]
        S.players[p]["PolicySuggestions"] = lst
    log_decision(p, s["Order"], "suggest", subj, s["Text"], "brought back", "")
    return "Back in Waiting for you: " + s["Text"]


def ask(p, text, did):
    """build 39: an order asks the player something: the clock stops (simulation.stop_reasons) and the question is a
    game message with a Why? link"""
    S.players[p]["PolicyAsk"] = S.players[p].get("PolicyAsk", 0) + 1
    S.players[p]["PolicyAskText"] = text
    # build 43 (to-do 81): shown as a red banner on every page until the clock moves again
    S.players[p]["PolicyAskOpen"] = True
    tell(p, "Policy asks: " + text, did)


def counts(p):
    """(proposals made, idle aircraft for which nothing paid, questions asked) so far: the clock stops compare them before
    and after a day"""
    return S.players[p].get("PolicySuggested", 0), S.players[p].get("PolicyStuck", 0), S.players[p].get("PolicyAsk", 0)


def _preset_text(name, note, lines):
    """build 46: a built-in preset with every order listed: its lines, and every other order off with its defaults"""
    given = {}
    for s in lines:
        given.setdefault(_order_keys()[_norm(s.split()[0])], s)
    out = ["# " + note, "name = " + name]
    blocks = PRESET_BLOCKS.get(name, {})
    for o in ORDERS:
        if o["Key"] in blocks:
            out.extend(blocks[o["Key"]])
        elif o["Key"] in given:
            pol = blank_policy("")
            _apply_line(pol, given[o["Key"]], 0, [])
            x = pol["Orders"][o["Key"]]
            out.append(" ".join([o["Key"], x["Mode"]] + _settings_text(o, x["Settings"])))
        else:
            out.append(" ".join([o["Key"], "off"] + _settings_text(o, default_settings(o["Key"]))))
    return "\n".join(out) + "\n"


PRESETS.update({n: _preset_text(n, note, lines) for n, (note, lines) in PRESET_SPECS.items()})


# ---------- build 56 (to-do 157, Richard): turning the tax hold-back off needs a confirmation ----------
_HOLD_OFF = re.compile(r"(?:^|\s)hold_?tax\s*=\s*(off|no|false|0)\b", re.I)


def hold_tax_off_q(text):
    """whether a policy text turns the tax hold-back off on any Reserve line (in any if branch)"""
    for line in str(text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and _norm(line.split()[0]) == "reserve" and _HOLD_OFF.search(line):
            return True
    return False


def hold_tax_on_now_q(p):
    """the airline's policy keeps the tax hold-back on everywhere today"""
    return not hold_tax_off_q(policy_to_text(policy_base(p)))


HOLD_TAX_WARNING = ("hold_tax=off lets the policy spend the income tax building up on this month's income, which is owed only "
                    "at the month's end. In the build 55 tests that left the computer airlines short of cash on the 1st of "
                    "most months for a year and a half: they bought no landing rights within the Reserve, crowded their "
                    "aircraft onto too few routes and sold 17 of them; a quarterly tax payment the cash does not cover bounces "
                    "and costs a 2% penalty")
