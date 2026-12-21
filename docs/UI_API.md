# AirlineSim: the UI interface

*For anyone who wants to build another screen for the game. November 2026.*

## 1. What it is

Every page of the game can be read as plain data (JSON), every thing in the game can be looked up by its name, and every button can be pressed by sending JSON. The game's own pages and any new screen can work side by side on the same running game, in the same browser or in two.

Nothing has to be installed. Start the game as usual (`python3 run.py`, or a starter) and the interface answers on the same address, `http://127.0.0.1:8000`. It answers only on this computer, with no password, like the pages.

The rules, the engine and the saved games do not change. A button pressed through the interface goes through the same door as the button on the page: the same checks, the same answer, the same log line, held while the clock runs, refused for the Game Admin where the page refuses it.

Since build 72 the interface follows the way to play (Classic, the Enhanced Game or the Analytical Tool, *How the game works* 15): `/api` lists only the way's pages, a page the way hides answers 404 with the ways that show it, and a button of a hidden box is refused with the same words as on the page. The action `set_way` changes the way.

## 2. The addresses

| Address | Method | What it gives or does |
|---|---|---|
| `/api` | GET | The index: build, every page, every kind of thing, every action with its fields |
| `/api/state` | GET | The clock and the status line (ask it every second or so while the clock runs) |
| `/api/page/<page>` | GET | One page's facts, e.g. `/api/page/fleet`; the page's own query words open more of it, e.g. `/api/page/airlines?p=P2` |
| `/api/<kind>/<name>` | GET | One thing by its name: `/api/aircraft/AC0021`, `/api/route/R0012`, `/api/airport/ATL`, `/api/airline/P1`, `/api/order/O0007`, `/api/type/DC-6` |
| `/api/action` | POST | Press a button: `{"do": "assign_route", "aircraft": "AC0021", "route": "R0012"}` |
| `/clients/<file>` | GET | A file of the game folder's `clients` folder: your own screens (section 7) |

Pages: `game`, `airports`, `fleet`, `routes`, `policy`, `airlines`, `auctions`, `reports`, `map`, `tracking`, `settings`, `messages`, `log`, `compare`, `sitemap`, `way` (the Way to play page, since part 2), and the details windows `aircraft_details`, `route_details`, `trace`, `person`, `travellers`, `track_aircraft`.

## 3. What every answer looks like

A page's answer always has the same frame:

```json
{
  "api": 1,
  "build": "2026-11-10.72",
  "page": "fleet",
  "viewer": {"airline": "P1", "name": "Me", "admin": false, "computer": false, "type": "Human"},
  "header": {"date": "1946-03-02", "cash": 416844.56, "cash_available": 416844.56, "status": "...",
             "status_is_error": false, "alerts": [...], "clock": {"running": false, ...}, ...},
  "data": { ... the page's own facts ... },
  "actions": ["buy_aircraft", "default_split", "cancel_order", ...]
}
```

- `header` is what the top of every page shows: the game date, cash, the status line, and the lines that stay while they are true (`alerts`: cash below zero, stranded, fleet check, a question from the policy, proposals waiting, aircraft without a route, new aircraft types). `asks_before_start` is true when a clock button waits because a human airline has no policy: choose a policy, or press `start_by_hand`.
- `actions` lists the buttons the page offers that the viewer may press now (the Game Admin only looks, so a page of an airline shows the Game Admin almost none).
- A thing's answer (`/api/<kind>/<name>`) has `api`, `build`, `viewer` and `data`.

Rules every answer keeps:

1. **Things are named, not addressed.** A link to another thing is a reference: `{"ref": "aircraft", "id": "AC0021"}` (routes, airports and airlines carry their `name` too). `GET /api/<ref>/<id>` opens it. A screen decides for itself what a reference opens: a window, a side panel, a spoken summary. A thing that no longer exists (an aircraft sold, a route deleted) is shown as `{"id": "AC0004", "gone": true}`, with no `ref`.
2. **Numbers stay numbers.** Money is dollars as a number (`1250000.0`), never `$1,250,000`. Dates are ISO text (`"1952-07-01"`). Shares are fractions (`0.15`), except a cabin split, which is three whole percentages (`[10, 80, 10]`: first, economy, cargo). Formatting is the screen's job.
3. **The game's own words come along.** Where a page shows text that depends on the game (a warning, a reason, the answer to a button), the answer carries it: `warn`, `short`, `notes`, `status`, `text`. Fixed help text is left to the screen.
4. **Yours in full, theirs as published.** Your own airline, aircraft, routes and orders come in full; another airline's only as the Airlines page publishes them (no cash, no aircraft details).
5. **No HTML.** No answer holds HTML; the tests check every page for it.

Errors: an unknown page, thing or address answers HTTP 404, a bad request 400, both as `{"ok": false, "error": "..."}`.

## 4. Pressing a button

Send the same fields the page's form sends, as one JSON object:

```
POST /api/action
{"do": "buy_aircraft", "type": "DC-6", "f": 10, "e": 80, "c": 10}
```

The answer:

```json
{"ok": true, "status": "Queued: order a DC-6 for about $595,000; delivery about Oct 1947",
 "error": false, "held": false, "running": false, "clock": {...}}
```

- `ok` is false when the game refused (the `status` then starts with *Rejected*, in the game's own words) or something went wrong.
- `held` is true when the clock was running: the button waits until it stops, then runs, as on the pages.
- Numbers and ticks may be sent as numbers or `true`/`false`; they become the form's text (`true` is `"1"`).
- Changes happen at the end of the current day, as with the pages: an order is *queued* today and placed when the day ends. Read the page again after the clock moves to see it.

### The clock

`{"do": "advance", "days": "7"}` (or `"1"`, `"half"`, `"month"`, or `"n"` with `"n": 30`) starts the clock. The answer comes back at once with `running: true`, and the game plays in the background. Ask `GET /api/state` every second or so: `header.clock` says the day it is playing and the days done; when `running` is false the run is over and `header.status` says why it stopped. `{"do": "stop"}` stops it at the end of the day it is playing.

The first clock button of a new game in which a human airline has no policy does not start the clock: `header.asks_before_start` turns true. Load a policy (`policy_load`), or press `{"do": "start_by_hand"}` to play by hand.

### Who is acting

The interface acts as the airline chosen under *Acting as* (`viewer` says which). `{"do": "act_as", "p": "P2"}` changes it for the pages too; `{"do": "act_as", "p": "ADMIN"}` makes you the Game Admin, who looks at any airline (`{"do": "admin_view", "p": "P3"}`) and plays none.

## 5. A first session, by hand

With the game running, in a terminal (curl comes with Windows, Mac and Linux):

```
curl http://127.0.0.1:8000/api
curl http://127.0.0.1:8000/api/page/fleet
curl http://127.0.0.1:8000/api/aircraft/AC0001
curl -X POST http://127.0.0.1:8000/api/action -d '{"do": "start_by_hand"}'
curl -X POST http://127.0.0.1:8000/api/action -d '{"do": "advance", "days": "7"}'
curl http://127.0.0.1:8000/api/state
```

In a browser, the same GET addresses show the JSON (Firefox and Chrome lay it out readably).

## 6. In a program

Python, with nothing to install:

```python
import json, urllib.request

BASE = "http://127.0.0.1:8000"

def get(path):
    return json.load(urllib.request.urlopen(BASE + path))

def press(**fields):
    req = urllib.request.Request(BASE + "/api/action", data=json.dumps(fields).encode,
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))

fleet = get("/api/page/fleet")
for a in fleet["data"]["fleet"]:
    print(a["aircraft"]["id"], a["type"]["id"], a["status"], a["route"] and a["route"]["name"])
print(press(do="buy_aircraft", type="DC-3", f=10, e=80, c=10)["status"])
```

JavaScript in a page served from `clients/` (same address, so the browser allows it):

```js
const fleet = await (await fetch("/api/page/fleet")).json;
const answer = await (await fetch("/api/action", {method: "POST", headers: {"Content-Type": "application/json"},
                                                  body: JSON.stringify({do: "advance", days: "1"})})).json;
```

## 7. Your own screens: the clients folder

The game serves every `.html`, `.js`, `.css`, `.json`, `.png`, `.svg` and `.jpg` file in the game folder's `clients` folder at `http://127.0.0.1:8000/clients/<file>`. A screen there talks to the interface on the same address, so the browser needs no special permission.

`clients/minimal.html` is a small working example to copy: the date, cash and status line; the aircraft types on sale with their warnings and an Order button; your aircraft and orders with Cancel; Next day, Next week and Next month, with the clock followed through `/api/state`. Open `http://127.0.0.1:8000/clients/minimal.html` while the game runs, beside the game's own Fleet page, and press buttons in either: both show the same game.

Screens for people who do not tell colours apart: the game never tells anything by colour alone (a mark or a word goes with it), and the facts give each airline a `symbol` (`x`, `up`, `plus`, `down`) besides its id.

## 8. What comes next

- **Each page's view in its own file (done, part 2).** Each page's HTML is in `airlinesim/views/<page>.py` (the six details windows in `views/windows.py`) and is drawn from the page's facts, `data_<page>`, the same facts `/api/page/<page>` sends. So anything the game's own page shows, a screen of your own can show too, and a change to a page is made in one small file. The views still use the world's fixed data (airport names and places, the aircraft catalogue, the policy orders' names and help) and the way to play (which boxes to show). Since build 72-views-b the Game page's panels that set up a new game are in the facts too (`setup` in `/api/page/game`: the next game's start, the starting positions editor, seeds and world, the aircraft types offered, territories and their hubs, fleet limits per territory, the game type the Players table gives, a set-up question waiting, the analysis record), and so is the Policy page's Find an airport box (`airport_finder` in `/api/page/policy`).
- Fields may be added to answers without notice; a field removed or renamed raises `api` to 2.

## 9. Where it is in the code

| File | What it holds |
|---|---|
| `airlinesim/api.py` | The addresses, the frame, references, things by name, the list of actions, `/api/action` |
| `airlinesim/pages/` | One file per page with its facts: `data_<page>(query)` gives the facts and the page's buttons |
| `airlinesim/views/` | One file per page with its HTML, drawn from `data_<page>`; `views/common.py` has the small pieces they share (dates, Try a route, the day's queue) |
| `airlinesim/web.py` | `press`: the one door every button goes through, from a page or from the interface; `/api/...` and `/clients/...` in `do_GET` and `do_POST`; the pieces every page shares (layout, menu, tables) |
| `clients/minimal.html` | The example screen |
| `tests/api_checks.py` | The checks: every page in the frame, no HTML, every reference opens, a short game by the interface ends with the same cash to the cent as by the forms, the Game Admin, every view drawn from its page's facts |
| `tools/api_reference.py` | Writes the reference below from the code and a short game (`--write`) |

<!-- api-reference -->

## Reference: every action

The fields are the page's form fields; values are text (a tick is `"1"`). `<P>` is an airline id, `<type>` an aircraft type, and so on.

| Action (`do`) | Page | Fields |
|---|---|---|
| `assign_route` | aircraft | `aircraft`: aircraft id; `route`: route id |
| `refit` | aircraft | `aircraft`: aircraft id; `f`: first %; `e`: economy %; `c`: cargo % |
| `sell_aircraft` | aircraft | `aircraft`: aircraft id |
| `unassign` | aircraft | `aircraft`: aircraft id |
| `buy_rights` | airports | `code`: airport code; `second`: 1 queues a second choice for today's draft (bought only if the pick is full at your turn); `code2`: with both choice lists open (build 104c): the second choice's airport; code is then the first choice, and either button queues both |
| `rights_lost_seen` | airports | none |
| `sell_slot` | airports | `code`: airport code |
| `bid` | auctions | `auction`: auction id; `amount`: dollars |
| `pass` | auctions | `auction`: auction id |
| `mini_region` | combined | `region`: a region of the Combined page's small map |
| `deal_accept` | deals | `case`: case id |
| `deal_award` | deals | `case`: case id of your sale by bids; `bidder`: optional: the airline whose bid is taken (else the best) |
| `deal_banker` | deals | `airport`: code of an airport where no slot is free and you hold no rights; `years`: optional: years the gain is counted over, 1 to 30 (else the game's HorizonYears) |
| `deal_bid` | deals | `case`: case id of a sale by bids; `price`: dollars |
| `deal_counter` | deals | `case`: case id; `price`: dollars |
| `deal_offer` | deals | `side`: buy or sell; `with`: the other airline's id; `airport`: airport code; `price`: dollars; `swap`: optional: an airport of the buyer's given in exchange (the price is then the cash the buyer adds; below zero: the holder adds it) |
| `deal_reject` | deals | `case`: case id |
| `deal_sale` | deals | `airport`: airport code of your own rights; `case`: optional: the case whose first offer this answers |
| `deal_withdraw` | deals | `case`: case id |
| `act_as` | every page | `p`: an airline id (P1..P4) or ADMIN; `sure`: 1 to act as another person's airline without being asked |
| `act_as_no` | every page | none (closes the box that asks before acting as another person's airline, staying as you are) |
| `admin_view` | every page | `p`: the airline the Game Admin looks at |
| `advance` | every page | `days`: 1, 7, half (to the next 1st or 15th), month, or n with the field n; `n`: the number when days is n; `unit`: with days n: days (the default), weeks, months or years; months and years are calendar ones, to the same day of the month (starts the clock; it plays in the background: ask /api/state until running is false) |
| `cancel` | every page | `qid`: a queued action's id (the day's queue) |
| `end_turn` | every page | `for`: optional, the host only (build 75a): another human airline whose turn the host ends (one that is away) (with Take turns on: this airline ends its turn; when every human airline has, the clock plays one turn (see header.turn)) |
| `font` | every page | `d`: 1 larger, -1 smaller |
| `idle_cash_seen` | every page | none |
| `start_by_hand` | every page | none (starts a game in which a human airline has no policy) |
| `stop` | every page | none (stops the clock at the end of the day it is playing) |
| `turn_back` | every page | none (with Take turns on: takes back this airline's ended turn while others are still to move) |
| `assign_all_idle` | fleet | none |
| `buy_aircraft` | fleet | `type`: aircraft type; `trade_in`: an aircraft to replace, or empty; `route`: route joined on delivery, or empty (build 74h); `f`: first class %; `e`: economy %; `c`: cargo % |
| `buy_used` | fleet | `used`: the id of a used aircraft the bank offers (/api/page/fleet used) |
| `cancel_order` | fleet | `order`: order id |
| `default_split` | fleet | `f`: first class %; `e`: economy %; `c`: cargo % |
| `keepwin` | fleet | `keep`: 1 or empty |
| `order_route` | fleet | `order`: order id; `route`: route id, or empty for none |
| `add_types` | game | `add_<type>`: 1 for each catalogue type to add to the game in progress |
| `analysis` | game | `on`: 1 or empty |
| `autosave` | game | `on`: 1 or empty |
| `beep` | game | `on`: 1 or empty |
| `close_idle` | game | `on`: 1 or empty (build 89: a computer airline stopped for a year is closed) |
| `connest` | game | `on`: 1 or empty |
| `debug` | game | `on`: 1 or empty |
| `export` | game | `name`: base name |
| `export_claude` | game | `question`: the question for Claude |
| `fleet_limits` | game | `lim_<k>`: the fleet limit of territory k (0 the first), empty for none (Analytical Tool: fleet limits per territory for new Regional games) |
| `flow_mode` | game | `mode`: day or flow; `period`: week or month; `policies`: daily, weekly or monthly; `second`: on or off (Analytical Tool); `decisions`: auto (by the month in one process, by the week as the weekly split), one or split |
| `join_start` | game | `start`: game (what it was given when the game started) or year (the starting position of the year it joins), for an airline switched on from Inactive |
| `load` | game | `name`: a saved game; `current_config`: 1 to use data/config.json |
| `net_new_code` | game | `p`: a human airline's id (network play (run.py --network): the host gives the airline a new join code) |
| `new_game` | game | `home`: home base code, or largest (the largest market in each airline's region that its starting aircraft can fly from); `end`: last year; `start`: start date 1946-01-01; `start_fleet`: 1-20 or auto; `position`: a starting position or empty; `seed_mode`: random or fixed; `seed`: the seed; `world`: the world (off or shuffled); `world_seed_mode`: random or fixed; `world_seed`: the world's seed; `oa_strength`: Other Airlines strength; `ac_<type>`: 1 for each aircraft type; `question_action`: clear or keep |
| `position_check` | game | `name`: name; `text`: a starting position's text |
| `position_delete` | game | `name`: a starting position |
| `position_from_game` | game | `name`: name |
| `position_save` | game | `name`: name; `text`: a starting position's text |
| `position_show` | game | `name`: a starting position |
| `quit` | game | none (Save and quit: saves the game as Auto_Quit and stops the program) |
| `replay_seed` | game | none (Play this seed again: a new game with this game's seed, world and start) |
| `route_advice` | game | `on`: 1 or empty (the game searches the routes for you) |
| `save` | game | `name`: base name |
| `save_players` | game | `name_<P>`: name; `type_<P>`: Human, Computer or Inactive; `months_<P>`: months between automatic price optimizations; `policy_<P>`: policy at start; `territory_<P>`: territory (Regional game); `cabotage_<P>`: 1 for strict cabotage |
| `schedule_other` | game | `p`: airline; `months`: months |
| `set_end_year` | game | `year`: the game's last year |
| `set_type` | game | `p`: airline; `type`: Human, Computer or Inactive |
| `setup_again` | game | none |
| `setup_keep` | game | none |
| `setup_types` | game | `ac_<type>`: 1 for each aircraft type in the game (before day one) |
| `stop_on` | game | `<stop>`: 1 for each stop of the clock wanted (see /api/page/game stops) |
| `take_turns` | game | `on`: 1 or empty; `length`: day, week, half or month (Take turns, for a game with two or more human airlines) |
| `taxes` | game | `on`: 1 or empty |
| `territory_mode` | game | `mode`: Global or Regional |
| `used_on` | game | `on`: 1 or empty (build 89: the bank offers the aircraft airlines sell) |
| `weekly` | game | `on`: 1 or empty |
| `clear_log` | log | none |
| `mail_on` | mail | `on`: 1 or empty |
| `policy_dismiss` | policy | `sid`: a proposal's id |
| `policy_hold_tax` | policy | `answer`: the answer to the tax question |
| `policy_load` | policy | `preset`: a built-in or saved policy |
| `policy_ok` | policy | `sid`: a proposal's id |
| `policy_save_preset` | policy | `preset_name`: name; `pname`: name |
| `policy_set` | policy | `...`: the order boxes of the Policy page's form |
| `policy_text` | policy | `text`: the whole policy as text |
| `policy_undismiss` | policy | `did`: a dismissed proposal's id |
| `create_best_route` | reports | `a`: airport code; `b`: airport code; `type`: aircraft type; `n`: aircraft the fares are set for |
| `route_study` | reports | `type`: aircraft type, or none for every type; `confirm_type`: 1 to buy a study for a type you can neither order now nor own |
| `create_route` | routes | `stop1`: airport code; `stop2`: ...; `stop8`: up to 8 stops; `type`: Periodic (repeat) or Once; `name`: route name; `keep_last`: 1: Keep last on from the start |
| `delete_route` | routes | `route`: route id |
| `layout_studies` | routes | `on`: 1 or empty |
| `market_study` | routes | `pair`: two codes, as NYC-LON; `kind`: quick or detailed |
| `optimize_all` | routes | none |
| `optimize_route` | routes | `route`: route id |
| `outlook_again` | routes | none |
| `outlook_type` | routes | `type`: aircraft type for the Route outlook: yours (default, build 74h), best, or a type |
| `rename_route` | routes | `route`: route id; `name`: new name |
| `route_express` | routes | `route`: route id; `on`: 1 or empty |
| `route_keep_last` | routes | `route`: route id; `on`: 1 or empty |
| `route_spacing` | routes | `route`: route id; `on`: 1 or empty |
| `route_timetable` | routes | `route`: route id; `value`: all, a number, or auto |
| `schedule` | routes | `months`: months between automatic optimizations (0 never) |
| `set_conn_prices` | routes | `cp_<FROM>\|<TO>_<class>`: connecting fare |
| `set_prices` | routes | `route`: route id; `p_<leg>_<class>`: fare, leg from 0, class 0 first 1 economy 2 cargo; `t_<key>_<class>`: through fare |
| `engine_compare` | settings | none |
| `engine_cores` | settings | `v`: all or one: the cores the C++ engine uses |
| `engine_set` | settings | `v`: cpp or python: which engine plays the days |
| `fuel_check` | settings | none |
| `fuel_link` | settings | `name`: jet_wholesale, crude or jet_spot; `url`: the web address (empty: the original) |
| `fuel_update` | settings | none |
| `labor_check` | settings | none |
| `labor_link` | settings | `name`: pay_1948, pay_1987 or pay_1998; `url`: the web address (empty: the original) |
| `labor_update` | settings | none |
| `rates_check` | settings | none |
| `rates_link` | settings | `name`: short, prime, corporate_aaa, corporate_baa or municipal; `url`: the web address (empty: the original) |
| `rates_update` | settings | none |
| `settings_game` | settings | `g:<Key>`: a setting of the game in progress |
| `settings_next` | settings | `n:<Key>`: a setting for new games |
| `settings_reset_game` | settings | none |
| `settings_reset_next` | settings | none |
| `handover_pick` | the hand-over page (one screen, Take turns) | `p`: the human airline at the screen (build 104b: the person at the screen says who they are after another ended its turn) |
| `track_aircraft` | track_aircraft | `ac_<aircraft>`: 1 for each aircraft traced on its own |
| `clear_tracking` | tracking | none |
| `tracking` | tracking | `travellers`: 1 or empty; `flyers`: 1 or empty; `cargo`: 1 or empty; `per_day`: people followed a day; `rt_<route>`: 1 for each route followed |
| `untrace_all` | tracking | none |
| `set_way` | way | `way`: classic, enhanced or analytical; `resume`: optional: the save the Way to play page offers after a restart (go on with it) (the way to play: which pages, boxes and buttons are shown, and a new game's defaults) |
| `way_seed` | way | `mode`: clock or fixed; `seed`: a whole number, 1 or more (mode fixed) (Classic and Enhanced Game: a new seed from the clock for every new game, or always this one) |

## Reference: every page's facts

Each page's `data`, from a short game (Atlanta, January to March 1946: Chicago bought, a DC-3 ordered, one route). The query words in brackets open more of a page.

### game

`GET /api/page/game`. Buttons: `save_players`, `territory_mode`, `setup_types`, `setup_again`, `setup_keep`, `add_types`, `set_end_year`, `new_game`, `save`, `export`, `load`, `autosave`, `stop_on`, `beep`, `weekly`, `taxes`, `connest`, `used_on`, `close_idle`, `join_start`, `debug`, `analysis`, `export_claude`, `position_show`, `position_check`, `position_save`, `position_from_game`, `position_delete`, `take_turns`.

| Field | Kind | Example |
|---|---|---|
| `lines` | list | `[]` |
| `players` | list of object | `[{"airline": {"ref": "airline", "id": "P1", "name": "Me"}, "in_this_game": true, "symbo...` |
| `players[].airline` | reference | `{"ref": "airline", "id": "P1", "name": "Me"}` |
| `players[].in_this_game` | true/false | `true` |
| `players[].symbol` | text | `"x"` |
| `players[].name` | text | `"Me"` |
| `players[].type` | text | `"Human"` |
| `players[].bankrupt` | true/false | `false` |
| `players[].months` | number | `1` |
| `players[].months_from_end_of_today` | true/false | `false` |
| `players[].policy_at_start` | text | `""` |
| `players[].policy_now_note` | text | `""` |
| `players[].policy_now` | null | `null` |
| `players[].territory_choice` | text | `"Global"` |
| `players[].territory_this_game` | null | `null` |
| `players[].home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `players[].strict_cabotage` | true/false | `false` |
| `player_types` | list of text | `["Human", "Computer", "Inactive"]` |
| `policies_at_start` | list of text | `["", "Off", "Route idle", "Simple", "Ask me first", "Autopilot", "Coverage"]` |
| `territory_mode` | text | `"Global"` |
| `territories` | list of text | `["North America", "Latin America", "Europe, Africa and Middle East", "Asia and Pacific"]` |
| `game_type_line` | text | `"Next new game: Global · game in progress: Global, not started (it starts when you pres...` |
| `setup_pending` | null | `null` |
| `not_started` | true/false | `true` |
| `take_turns` | object | `{"shown": false, "on": false, "length": "month", "lengths": [["day", "a day"], ["week",...` |
| `take_turns.shown` | true/false | `false` |
| `take_turns.on` | true/false | `false` |
| `take_turns.length` | text | `"month"` |
| `take_turns.lengths` | list of list of text | `[["day", "a day"], ["week", "a week"], ["half", "to the next 1st or 15th"], ["month", "...` |
| `aircraft_types` | list of object | `[{"type": {"ref": "type", "id": "DC-3"}, "in_game": true, "release": 1936, "last_sale":...` |
| `aircraft_types[].type` | reference | `{"ref": "type", "id": "DC-3"}` |
| `aircraft_types[].in_game` | true/false | `true` |
| `aircraft_types[].release` | number | `1936` |
| `aircraft_types[].last_sale` | number | `1950` |
| `aircraft_types[].card` | object | `{"release": 1936, "last_sale": 1950, "range": 1000, "speed": 180, "units": 32, "role": ...` |
| `end` | object | `{"date": "1960-12-31", "year": 1960, "game_over": false}` |
| `end.date` | text | `"1960-12-31"` |
| `end.year` | number | `1960` |
| `end.game_over` | true/false | `false` |
| `new_game` | object | `{"home": {"ref": "airport", "id": "ATL", "name": "Atlanta"}, "home_largest": "Largest m...` |
| `new_game.home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `new_game.home_largest` | text | `"Largest market in the player's region"` |
| `new_game.end_year` | number | `1960` |
| `new_game.start` | text | `"1946-01-01"` |
| `new_game.start_fleet` | text | `"auto"` |
| `new_game.position` | text | `""` |
| `new_game.positions` | list | `[]` |
| `new_game.next_game` | text | `"The next new game starts on 01 Jan 1946: each airline starts with one DC-3 (the era's ...` |
| `new_game.seed_mode` | text | `"specified"` |
| `new_game.world_seed_mode` | text | `"specified"` |
| `new_game.airports` | list of reference | `[{"ref": "airport", "id": "ACC", "name": "Accra"}, {"ref": "airport", "id": "ADL", "nam...` |
| `new_game.markets` | object | `{"world": "off", "world_seed": 1, "year": 1946, "by_world": {"off": {"ACC": 6, "ADL": 2...` |
| `saves` | object | `{"name": "MyGame", "last_name": "MyGame", "saved_games": ["Auto_1947_02", "Auto_1947_03...` |
| `saves.name` | text | `"MyGame"` |
| `saves.last_name` | text | `"MyGame"` |
| `saves.saved_games` | list of text | `["Auto_1947_02", "Auto_1947_03", "Auto_Start_2026_12_09_032859", "Auto_Start_2026_12_09...` |
| `saves.autosave` | true/false | `true` |
| `saves.auto_kept` | number | `2` |
| `stops` | list of object | `[{"stop": "Stranded", "label": "an aircraft is stranded (it cannot fly its route)", "on...` |
| `stops[].stop` | text | `"Stranded"` |
| `stops[].label` | text | `"an aircraft is stranded (it cannot fly its route)"` |
| `stops[].on` | true/false | `false` |
| `switches` | object | `{"route_advice": false, "beep": true, "weekly": false, "weekly_state": "The C++ engine ...` |
| `switches.route_advice` | true/false | `false` |
| `switches.beep` | true/false | `true` |
| `switches.weekly` | true/false | `false` |
| `switches.weekly_state` | text | `"The C++ engine plays this game's days (Settings, Engine), one day at a time in one pro...` |
| `switches.taxes` | true/false | `true` |
| `switches.tax_rate` | number | `0.38` |
| `switches.connest` | true/false | `true` |
| `switches.change_planes` | true/false | `true` |
| `switches.debug` | true/false | `false` |
| `switches.used` | true/false | `true` |
| `switches.used_months` | number | `12` |
| `switches.close_idle` | true/false | `true` |
| `switches.close_idle_months` | number | `12` |
| `switches.join_start` | text | `"game"` |
| `switches.flow` | object | `{"mode": "day", "period": "week", "policies": "weekly", "state": "Passengers are settle...` |
| `switches.analysis` | true/false | `true` |
| `this_game` | object | `{"game_type": "Classic", "home": {"ref": "airport", "id": "ATL", "name": "Atlanta"}, "s...` |
| `this_game.game_type` | text | `"Classic"` |
| `this_game.home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `this_game.start` | text | `"1946-01-01"` |
| `this_game.end` | text | `"1960-12-31"` |
| `this_game.seed` | number | `239` |
| `this_game.seed_from_clock` | true/false | `false` |
| `this_game.seed_choice` | text | `"specified"` |
| `this_game.world_seed` | null | `null` |
| `this_game.world` | text | `"real world"` |
| `this_game.acting_type` | text | `"Human"` |
| `this_game.aircraft_types` | list of text | `["DC-3", "DC-4", "DC-6", "Viscount", "B707", "Electra", "B720", "DC-9-10", "B737", "B74...` |
| `this_game.acting_as` | reference | `{"ref": "airline", "id": "P1", "name": "Me"}` |
| `this_game.build` | text | `"2026-12-21.106g"` |
| `this_game.folder` | text | `"<game folder>"` |
| `setup` | object | `{"next_game": {"error": null, "date": "1946-01-01", "aircraft": "DC-3", "era_type": "DC...` |
| `setup.next_game` | object | `{"error": null, "date": "1946-01-01", "aircraft": "DC-3", "era_type": "DC-3", "cash": 5...` |
| `setup.era_total` | number | `6` |
| `setup.position_editor` | object | `{"names": [], "editing": "", "text": "name = Jets arrive 1965\ndate = 1965-01-01\ncash ...` |
| `setup.fleet_limits` | object | `{"territories": [{"territory": "North America", "limit": null}, {"territory": "Latin Am...` |
| `setup.seeds` | object | `{"seed_mode": "specified", "seed": 12345, "world": "off", "world_seed_mode": "specified...` |
| `setup.aircraft_catalogue` | list of object | `[{"type": {"ref": "type", "id": "DC-3"}, "release": 1936, "last_sale": 1950, "speed": 1...` |
| `setup.classic_twelve` | list of text | `["DC-3", "DC-4", "DC-6", "Viscount", "B707", "Electra", "B720", "B737", "B747", "B757",...` |
| `setup.standard_types` | list of text | `["DC-3", "DC-4", "DC-6", "Viscount", "B707", "Electra", "B720", "B737", "B747", "B757",...` |
| `setup.types_for_new_games` | list of text | `["A320", "A330", "B707", "B720", "B737", "B747", "B757", "DC-3", "DC-4", "DC-6", "DC-9-...` |
| `setup.types_always` | list of text | `["DC-3", "DC-4", "DC-4"]` |
| `setup.territories` | list of object | `[{"territory": "North America", "hub": "ATL"}, {"territory": "Latin America", "hub": "M...` |
| `setup.regional` | object | `{"shared_ports": ["NYC", "MIA", "MSY", "LAX", "LON", "CAI", "HNL", "TYO", "CIS", "AWK",...` |
| `setup.next_game_type` | object | `{"type": "Global", "needs_a_territory": []}` |
| `setup.game_in_progress` | object | `{"type": "Global", "loaded": true, "started": false, "start": null}` |
| `setup.unstarted_types` | object | `{"ticked": ["A320", "A330", "B707", "B720", "B737", "B747", "B757", "DC-3", "DC-4", "DC...` |
| `setup.setup_waiting` | null | `null` |
| `setup.analysis_record` | object | `{"on": true, "started": false, "months": 0, "first_month": null, "kb": 0.0, "seconds": ...` |
| `claude_question` | text | `""` |
| `claude_exported` | text | `""` |

### combined

`GET /api/page/combined`. Buttons: `buy_rights`, `cancel`, `create_route`, `buy_aircraft`, `default_split`, `cancel_order`, `assign_route`, `unassign`, `order_route`, `assign_all_idle`.

| Field | Kind | Example |
|---|---|---|
| `airports` | object | `{"distances_from": {"ref": "airport", "id": "ATL", "name": "Atlanta"}, "sort": "Distanc...` |
| `airports.distances_from` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `airports.sort` | text | `"Distance"` |
| `airports.sorts` | list of object | `[{"sort": "Name", "label": "city name"}, {"sort": "Code", "label": "airport code"}, {"s...` |
| `airports.held_sort` | text | `"Name"` |
| `airports.held_sorts` | list of object | `[{"sort": "Name", "label": "city name"}, {"sort": "Code", "label": "airport code"}, {"s...` |
| `airports.rights_delay_months` | number | `1` |
| `airports.usable_if_bought` | object | `{"date": "1946-02-01", "after_end": false, "game_end": "1960-12-31", "wait_months": 1, ...` |
| `airports.draft_order` | text | `"C2, Me"` |
| `airports.draft_day` | true/false | `true` |
| `airports.can_buy` | text | `"your pick is bought at your turn in today's draft"` |
| `airports.pick` | reference | `{"ref": "airport", "id": "CHI", "name": "Chicago"}` |
| `airports.draft_turn` | object | `{"position": 2, "of": 2}` |
| `airports.second_choice` | null | `null` |
| `airports.second_choice_open` | true/false | `true` |
| `airports.for_sale_heading` | text | `"Airports for sale"` |
| `airports.for_sale` | list of reference | `[{"ref": "airport", "id": "BNA", "name": "Nashville", "country": "United States", "shar...` |
| `airports.full` | list | `[]` |
| `airports.yours` | list of reference | `[{"ref": "airport", "id": "ATL", "name": "Atlanta", "home": true, "paid": 0.0, "bought"...` |
| `airports.queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `airports.first_queued` | reference | `{"ref": "airport", "id": "CHI", "name": "Chicago", "qid": "Q0001"}` |
| `airports.second_queued` | null | `null` |
| `airports.bought_this_month` | null | `null` |
| `airports.second_choice_day` | true/false | `true` |
| `routes` | object | `{"stops_usable": [{"ref": "airport", "id": "ATL", "name": "Atlanta"}], "route_kinds": [...` |
| `routes.stops_usable` | list of reference | `[{"ref": "airport", "id": "ATL", "name": "Atlanta"}]` |
| `routes.route_kinds` | list of text | `["Periodic", "Finite"]` |
| `routes.most_stops` | number | `8` |
| `routes.try` | null | `null` |
| `routes.rights_not_usable_yet` | list | `[]` |
| `routes.routes_starting_end_of_today` | list | `[]` |
| `routes.losing_by_hand` | list | `[]` |
| `routes.routes` | list | `[]` |
| `routes.connecting_tickets` | list | `[]` |
| `routes.deletable` | list | `[]` |
| `routes.optimize_every_months` | number | `1` |
| `routes.queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `routes.market_study` | object | `{"pair": "", "kinds": {"quick": {"cost": 1000.0, "error": 0.25}, "detailed": {"cost": 5...` |
| `fleet` | object | `{"home": {"ref": "airport", "id": "ATL", "name": "Atlanta"}, "last_type": "DC-3", "last...` |
| `fleet.home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `fleet.last_type` | text | `"DC-3"` |
| `fleet.last_order_route` | text | `""` |
| `fleet.default_split` | list of number | `[10, 80, 10]` |
| `fleet.types_on_sale` | list of object | `[{"type": {"ref": "type", "id": "DC-3"}, "price": 100000.0, "range": 1000, "units": 32,...` |
| `fleet.used` | object | `{"offers": [], "months": 12}` |
| `fleet.trade_in_choices` | list of object | `[{"aircraft": {"ref": "aircraft", "id": "AC0001"}, "type": "DC-3", "age_years": 0, "rou...` |
| `fleet.fleet_count` | number | `2` |
| `fleet.fleet_limit` | number | `100` |
| `fleet.fleet_full` | true/false | `false` |
| `fleet.layout_invite` | null | `null` |
| `fleet.fleet` | list of object | `[{"aircraft": {"ref": "aircraft", "id": "AC0001"}, "type": {"ref": "type", "id": "DC-3"...` |
| `fleet.idle_count` | number | `1` |
| `fleet.orders` | list | `[]` |
| `fleet.route_choices` | list | `[]` |
| `fleet.fleet_after_orders` | number | `1` |
| `fleet.queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `fleet.keep_windows` | true/false | `true` |

### airports

`GET /api/page/airports`. Buttons: `buy_rights`, `sell_slot`, `cancel`.

| Field | Kind | Example |
|---|---|---|
| `distances_from` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `sort` | text | `"Distance"` |
| `sorts` | list of object | `[{"sort": "Name", "label": "city name"}, {"sort": "Code", "label": "airport code"}, {"s...` |
| `sorts[].sort` | text | `"Name"` |
| `sorts[].label` | text | `"city name"` |
| `held_sort` | text | `"Name"` |
| `held_sorts` | list of object | `[{"sort": "Name", "label": "city name"}, {"sort": "Code", "label": "airport code"}, {"s...` |
| `held_sorts[].sort` | text | `"Name"` |
| `held_sorts[].label` | text | `"city name"` |
| `rights_delay_months` | number | `1` |
| `usable_if_bought` | object | `{"date": "1946-02-01", "after_end": false, "game_end": "1960-12-31", "wait_months": 1, ...` |
| `usable_if_bought.date` | text | `"1946-02-01"` |
| `usable_if_bought.after_end` | true/false | `false` |
| `usable_if_bought.game_end` | text | `"1960-12-31"` |
| `usable_if_bought.wait_months` | number | `1` |
| `usable_if_bought.wait_next_month` | number | `1` |
| `usable_if_bought.months_of_play` | number | `179` |
| `draft_order` | text | `"C2, Me"` |
| `draft_day` | true/false | `true` |
| `can_buy` | text | `"your pick is bought at your turn in today's draft"` |
| `pick` | reference | `{"ref": "airport", "id": "CHI", "name": "Chicago"}` |
| `draft_turn` | object | `{"position": 2, "of": 2}` |
| `draft_turn.position` | number | `2` |
| `draft_turn.of` | number | `2` |
| `second_choice` | null | `null` |
| `second_choice_open` | true/false | `true` |
| `for_sale_heading` | text | `"Airports for sale"` |
| `for_sale` | list of reference | `[{"ref": "airport", "id": "BNA", "name": "Nashville", "country": "United States", "shar...` |
| `full` | list | `[]` |
| `yours` | list of reference | `[{"ref": "airport", "id": "ATL", "name": "Atlanta", "home": true, "paid": 0.0, "bought"...` |
| `queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `queue[].qid` | text | `"Q0001"` |
| `queue[].action` | text | `"BuyRights"` |
| `queue[].args` | object | `{"Airport": "CHI"}` |
| `queue[].in_todays_draft` | true/false | `true` |
| `queue[].second_choice` | true/false | `false` |
| `first_queued` | reference | `{"ref": "airport", "id": "CHI", "name": "Chicago", "qid": "Q0001"}` |
| `second_queued` | null | `null` |
| `bought_this_month` | null | `null` |
| `second_choice_day` | true/false | `true` |

### fleet

`GET /api/page/fleet`. Buttons: `buy_aircraft`, `default_split`, `cancel_order`, `assign_route`, `unassign`, `refit`, `sell_aircraft`, `cancel`, `keepwin`, `order_route`, `assign_all_idle`, `buy_used`.

| Field | Kind | Example |
|---|---|---|
| `home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `last_type` | text | `"DC-3"` |
| `last_order_route` | text | `""` |
| `default_split` | list of number | `[10, 80, 10]` |
| `types_on_sale` | list of object | `[{"type": {"ref": "type", "id": "DC-3"}, "price": 100000.0, "range": 1000, "units": 32,...` |
| `types_on_sale[].type` | reference | `{"ref": "type", "id": "DC-3"}` |
| `types_on_sale[].price` | number | `100000.0` |
| `types_on_sale[].range` | number | `1000` |
| `types_on_sale[].units` | number | `32` |
| `types_on_sale[].speed` | number | `180` |
| `types_on_sale[].delivery` | text | `"1946-04-01"` |
| `types_on_sale[].delivery_months` | number | `3` |
| `types_on_sale[].queued_today` | number | `1` |
| `types_on_sale[].short` | null | `null` |
| `types_on_sale[].warn` | null | `null` |
| `used` | object | `{"offers": [], "months": 12}` |
| `used.offers` | list | `[]` |
| `used.months` | number | `12` |
| `trade_in_choices` | list of object | `[{"aircraft": {"ref": "aircraft", "id": "AC0001"}, "type": "DC-3", "age_years": 0, "rou...` |
| `trade_in_choices[].aircraft` | reference | `{"ref": "aircraft", "id": "AC0001"}` |
| `trade_in_choices[].type` | text | `"DC-3"` |
| `trade_in_choices[].age_years` | number | `0` |
| `trade_in_choices[].route` | null | `null` |
| `fleet_count` | number | `2` |
| `fleet_limit` | number | `100` |
| `fleet_full` | true/false | `false` |
| `layout_invite` | null | `null` |
| `fleet` | list of object | `[{"aircraft": {"ref": "aircraft", "id": "AC0001"}, "type": {"ref": "type", "id": "DC-3"...` |
| `fleet[].aircraft` | reference | `{"ref": "aircraft", "id": "AC0001"}` |
| `fleet[].type` | reference | `{"ref": "type", "id": "DC-3"}` |
| `fleet[].route` | null | `null` |
| `fleet[].idle` | object | `{"best_kind": "off", "best_route": null, "best_pair": null, "best_profit": null, "profi...` |
| `fleet[].split` | list of number | `[10, 80, 10]` |
| `fleet[].seats` | object | `{"first": 1, "economy": 27, "cargo": 3}` |
| `fleet[].status` | text | `"Idle"` |
| `fleet[].location` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `fleet[].bought` | text | `"1946-01-01"` |
| `fleet[].age_years` | number | `0` |
| `fleet[].sale_value` | number | `96667.0` |
| `fleet[].waiting` | list | `[]` |
| `fleet[].note` | text | `""` |
| `fleet[].delivered` | text | `"1946-01-01"` |
| `fleet[].ordered` | null | `null` |
| `fleet[].starting_fleet` | true/false | `true` |
| `fleet[].price_paid` | null | `null` |
| `fleet[].price_new_then` | number | `100000.0` |
| `fleet[].age_months` | number | `0` |
| `fleet[].route_change` | null | `null` |
| `idle_count` | number | `1` |
| `orders` | list | `[]` |
| `route_choices` | list | `[]` |
| `fleet_after_orders` | number | `1` |
| `queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `queue[].qid` | text | `"Q0001"` |
| `queue[].action` | text | `"BuyRights"` |
| `queue[].args` | object | `{"Airport": "CHI"}` |
| `queue[].in_todays_draft` | true/false | `true` |
| `queue[].second_choice` | true/false | `false` |
| `keep_windows` | true/false | `true` |

### routes

`GET /api/page/routes?route=R0001`. Buttons: `create_route`, `rename_route`, `delete_route`, `optimize_route`, `optimize_all`, `route_spacing`, `route_keep_last`, `route_express`, `route_timetable`, `set_prices`, `set_conn_prices`, `schedule`, `market_study`, `layout_studies`, `outlook_type`, `outlook_again`, `cancel`.

| Field | Kind | Example |
|---|---|---|
| `stops_usable` | list of reference | `[{"ref": "airport", "id": "ATL", "name": "Atlanta"}]` |
| `route_kinds` | list of text | `["Periodic", "Finite"]` |
| `most_stops` | number | `8` |
| `try` | null | `null` |
| `rights_not_usable_yet` | list | `[]` |
| `routes_starting_end_of_today` | list | `[]` |
| `losing_by_hand` | list | `[]` |
| `routes` | list | `[]` |
| `connecting_tickets` | list | `[]` |
| `deletable` | list | `[]` |
| `optimize_every_months` | number | `1` |
| `queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `queue[].qid` | text | `"Q0001"` |
| `queue[].action` | text | `"BuyRights"` |
| `queue[].args` | object | `{"Airport": "CHI"}` |
| `queue[].in_todays_draft` | true/false | `true` |
| `queue[].second_choice` | true/false | `false` |
| `market_study` | object | `{"pair": "", "kinds": {"quick": {"cost": 1000.0, "error": 0.25}, "detailed": {"cost": 5...` |
| `market_study.pair` | text | `""` |
| `market_study.kinds` | object | `{"quick": {"cost": 1000.0, "error": 0.25}, "detailed": {"cost": 5000.0, "error": 0.05}}` |
| `market_study.studies` | list | `[]` |
| `market_study.layout_studies` | object | `{"on": false, "last": null}` |

### policy

`GET /api/page/policy`. Buttons: `policy_set`, `policy_text`, `policy_load`, `policy_save_preset`, `policy_ok`, `policy_dismiss`, `policy_undismiss`, `policy_hold_tax`.

| Field | Kind | Example |
|---|---|---|
| `airline` | reference | `{"ref": "airline", "id": "P1", "name": "Me"}` |
| `name` | text | `"Off"` |
| `modes` | list of object | `[{"mode": "off", "label": "Off"}, {"mode": "suggest", "label": "Suggest"}, {"mode": "ac...` |
| `modes[].mode` | text | `"off"` |
| `modes[].label` | text | `"Off"` |
| `orders` | list of object | `[{"order": "BuyFirst", "title": "Buy these first", "area": "Rights", "area_title": "Lan...` |
| `orders[].order` | text | `"BuyFirst"` |
| `orders[].title` | text | `"Buy these first"` |
| `orders[].area` | text | `"Rights"` |
| `orders[].area_title` | text | `"Landing rights (bought at your turn in the draft on the 1st, one airport per month)"` |
| `orders[].help` | text | `"Buys one airport per month from your list, at your turn in the draft on the 1st. Each ...` |
| `orders[].in_if_blocks` | true/false | `false` |
| `orders[].mode` | text | `"off"` |
| `orders[].settings` | list of object | `[{"setting": "List", "value": "", "default": "", "help": "the entries, for example (NYC...` |
| `orders[].rules` | null | `null` |
| `if_blocks` | list | `[]` |
| `todays_branches` | list | `[]` |
| `groups` | object | `{}` |
| `text` | text | `"# AirlineSim policy: one order per line: order, mode (off, suggest or act), settings\n...` |
| `variables` | list of text | `["profit_12_months", "profit_last_month", "cash", "net_worth", "fleet_size", "fleet_wit...` |
| `policies` | list of text | `["Off", "Route idle", "Simple", "Ask me first", "Autopilot", "Coverage"]` |
| `built_in` | list of text | `["Off", "Route idle", "Simple", "Ask me first", "Autopilot", "Coverage"]` |
| `waiting` | list | `[]` |
| `airport_finder` | object | `{"home": "ATL", "airports": [{"code": "ACC", "name": "Accra", "shared": false, "country...` |
| `airport_finder.home` | text | `"ATL"` |
| `airport_finder.airports` | list of object | `[{"code": "ACC", "name": "Accra", "shared": false, "country": "Ghana", "region": "Afric...` |
| `decision_log` | list of object | `[{"id": "D2", "date": [1946, 1, 1], "order": "By hand", "mode": "by hand", "subject": "...` |
| `decision_log[].id` | text | `"D2"` |
| `decision_log[].date` | list of number | `[1946, 1, 1]` |
| `decision_log[].order` | text | `"By hand"` |
| `decision_log[].mode` | text | `"by hand"` |
| `decision_log[].subject` | text | `"buy aircraft"` |
| `decision_log[].action` | text | `"buy aircraft"` |
| `decision_log[].result` | text | `"Queued: order a DC-3 for about $100,000; delivery about Apr 1946"` |
| `decision_log[].reason` | text | `"done by hand by the player"` |
| `decision_log[].runners_up` | list | `[]` |
| `decision_log[].may_bring_back` | true/false | `false` |

### airlines

`GET /api/page/airlines`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `airline` | reference | `{"ref": "airline", "id": "P1", "name": "Me"}` |
| `choices` | list of reference | `[{"ref": "airline", "id": "P1", "name": "Me"}, {"ref": "airline", "id": "P2", "name": "...` |
| `profile` | object | `{"Airline": "Me", "Run by": "Human", "Fleet": "1 DC-3  (1 aircraft)", "Aircraft without...` |
| `profile.Airline` | text | `"Me"` |
| `profile.Run by` | text | `"Human"` |
| `profile.Fleet` | text | `"1 DC-3  (1 aircraft)"` |
| `profile.Aircraft without a route` | text | `"1"` |
| `profile.On order` | text | `"none"` |
| `profile.Airports in use` | text | `"none"` |
| `profile.Airports not in use but usable` | text | `"ATL"` |
| `profile.Airports not yet usable` | text | `"none"` |
| `profile.Routes` | text | `"0"` |
| `profile.People served` | text | `"0 thousand people at 0 airports with a scheduled departure: 0.0% of the world's 153.8 ...` |
| `facts` | object | `{"id": "P1", "kind": "airline", "name": "Me", "run_by": "Human", "bankrupt": false, "ho...` |
| `facts.id` | text | `"P1"` |
| `facts.kind` | text | `"airline"` |
| `facts.name` | text | `"Me"` |
| `facts.run_by` | text | `"Human"` |
| `facts.bankrupt` | true/false | `false` |
| `facts.home` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `facts.symbol` | text | `"x"` |
| `facts.fleet` | list of reference | `[{"ref": "aircraft", "id": "AC0001"}]` |
| `facts.fleet_by_type` | object | `{"DC-3": 1}` |
| `facts.routes` | list | `[]` |
| `facts.airports_in_use` | list | `[]` |
| `facts.airports_usable_not_in_use` | list of reference | `[{"ref": "airport", "id": "ATL", "name": "Atlanta"}]` |
| `facts.airports_not_yet_usable` | list | `[]` |
| `facts.orders` | list | `[]` |
| `facts.published` | object | `{"Airline": "Me", "Run by": "Human", "Fleet": "1 DC-3  (1 aircraft)", "Aircraft without...` |
| `facts.cash` | number | `500000.0` |
| `facts.cash_available` | number | `392141.0` |
| `facts.default_split` | list of number | `[10, 80, 10]` |
| `routes` | list | `[]` |
| `rival` | true/false | `false` |

### auctions

`GET /api/page/auctions`. Buttons: `bid`, `pass`, `cancel`.

| Field | Kind | Example |
|---|---|---|
| `auctions` | list | `[]` |
| `queue` | list of object | `[{"qid": "Q0001", "action": "BuyRights", "args": {"Airport": "CHI"}, "in_todays_draft":...` |
| `queue[].qid` | text | `"Q0001"` |
| `queue[].action` | text | `"BuyRights"` |
| `queue[].args` | object | `{"Airport": "CHI"}` |
| `queue[].in_todays_draft` | true/false | `true` |
| `queue[].second_choice` | true/false | `false` |

### reports

`GET /api/page/reports?report=Statement`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `report` | text | `"Statement"` |
| `reports` | list of object | `[{"report": "Statement", "title": "Monthly statement by aircraft", "tip": "by aircraft:...` |
| `reports[].report` | text | `"Statement"` |
| `reports[].title` | text | `"Monthly statement by aircraft"` |
| `reports[].tip` | text | `"by aircraft: flights, hours, passengers, load factor, revenue and costs"` |
| `period` | text | `"LastMonth"` |
| `periods` | list of object | `[{"period": "ThisMonth", "title": "This month"}, {"period": "LastMonth", "title": "Last...` |
| `periods[].period` | text | `"ThisMonth"` |
| `periods[].title` | text | `"This month"` |
| `months` | list | `[]` |
| `month_time` | text | `"Wall-clock time to play a month: shown from the next 1st."` |
| `month` | null | `null` |
| `statement` | object | `{"Airline": "Me", "Month": null, "Error": "No month has been completed yet."}` |
| `statement.Airline` | text | `"Me"` |
| `statement.Month` | null | `null` |
| `statement.Error` | text | `"No month has been completed yet."` |

### map

`GET /api/page/map`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `title` | text | `"World"` |
| `region` | text | `"World"` |
| `regions` | list of text | `["World", "North America", "USA (lower 48)", "Caribbean and Central America", "South Am...` |
| `box` | object | `{"west": -180, "east": 180, "south": -58, "north": 75}` |
| `box.west` | number | `-180` |
| `box.east` | number | `180` |
| `box.south` | number | `-58` |
| `box.north` | number | `75` |
| `center` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `radius` | number | `1000.0` |
| `who` | text | `"all"` |
| `fleet` | text | `"all"` |
| `airlines` | list of reference | `[{"ref": "airline", "id": "P1", "name": "Me", "symbol": "x", "color": "rgb(0,114,178)"}...` |
| `active_airlines` | list of reference | `[{"ref": "airline", "id": "P1", "name": "Me"}, {"ref": "airline", "id": "P2", "name": "...` |
| `regional` | true/false | `false` |
| `highlight_choices` | list | `[]` |
| `fleet_choices` | list of text | `["DC-3", "DC-4"]` |
| `airports` | list of reference | `[{"ref": "airport", "id": "ACC", "name": "Accra", "lat": 5.6, "lon": -0.19, "open": tru...` |
| `routes` | list | `[]` |
| `routes_starting_end_of_today` | list | `[]` |
| `traces` | object | `{"flow_mode": false, "ready": false, "asked": null}` |
| `traces.flow_mode` | true/false | `false` |
| `traces.ready` | true/false | `false` |
| `traces.asked` | null | `null` |
| `flows` | object | `{"source": "off", "by": "pair", "per": "week", "top": "all", "at": "any", "at_choices":...` |
| `flows.source` | text | `"off"` |
| `flows.by` | text | `"pair"` |
| `flows.per` | text | `"week"` |
| `flows.top` | text | `"all"` |
| `flows.at` | text | `"any"` |
| `flows.at_choices` | list | `[]` |
| `flows.left_out` | null | `null` |
| `flows.sources` | list of object | `[{"value": "off", "label": "Off", "ready": true}, {"value": "settled", "label": "the fl...` |
| `flows.arrows` | list | `[]` |
| `flows.period` | null | `null` |
| `flows.note` | null | `null` |

### tracking

`GET /api/page/tracking`. Buttons: `tracking`, `untrace_all`, `clear_tracking`, `track_aircraft`.

| Field | Kind | Example |
|---|---|---|
| `settings` | object | `{"flights": false, "travellers": false, "per_day": 3, "cargo": true, "flyers_only": false}` |
| `settings.flights` | true/false | `false` |
| `settings.travellers` | true/false | `false` |
| `settings.per_day` | number | `3` |
| `settings.cargo` | true/false | `true` |
| `settings.flyers_only` | true/false | `false` |
| `routes` | list | `[]` |
| `single_aircraft` | list | `[]` |
| `legs` | list | `[]` |
| `aircraft_filter` | text | `""` |
| `traced_aircraft` | list | `[]` |
| `flights` | list | `[]` |
| `travellers` | object | `{"columns": ["Trip", "Flew on", "Total"], "rows": []}` |
| `travellers.columns` | list of text | `["Trip", "Flew on", "Total"]` |
| `travellers.rows` | list | `[]` |

### settings

`GET /api/page/settings`. Buttons: `settings_game`, `settings_next`, `settings_reset_game`, `settings_reset_next`, `fuel_check`, `fuel_update`, `fuel_link`, `labor_check`, `labor_update`, `labor_link`, `rates_check`, `rates_update`, `rates_link`, `engine_set`, `engine_cores`, `engine_compare`.

| Field | Kind | Example |
|---|---|---|
| `may_change` | true/false | `false` |
| `settings` | list of object | `[{"setting": "StartDate", "group": "StartDate", "this_game": [1946, 1, 1], "in_this_gam...` |
| `settings[].setting` | text | `"StartDate"` |
| `settings[].group` | text | `"StartDate"` |
| `settings[].this_game` | list of number | `[1946, 1, 1]` |
| `settings[].in_this_game` | true/false | `true` |
| `settings[].differs_from_config` | true/false | `false` |
| `settings[].new_games` | list of number | `[1946, 1, 1]` |
| `settings[].changed_for_new_games` | true/false | `false` |
| `settings[].config_json` | list of number | `[1946, 1, 1]` |
| `settings[].in_config_json` | true/false | `true` |
| `settings[].fixed_at_start` | true/false | `true` |
| `settings[].game_page_box` | text | `"Start date box"` |
| `settings[].explanation` | null | `null` |
| `groups` | object | `{"RightsDelay": "spec 3-g: delay (months) = InitialDelay during the first InitialMonths...` |
| `groups.RightsDelay` | text | `"spec 3-g: delay (months) = InitialDelay during the first InitialMonths months, then gr...` |
| `groups.Operations` | text | `"Operating hours: no departures from CurfewStartHour to CurfewEndHour (game time), and ...` |
| `groups.FareRegulation` | text | `"Regulated fares (as under the US Civil Aeronautics Board): no ticket may cost more tha...` |
| `groups.Connections` | text | `"Through passengers: a route also sells tickets between stops that are not next to each...` |
| `groups.Demand` | text | `"Demand model: see docs/DESIGN.md, section \"Demand\"."` |
| `groups.Bankruptcy` | text | `"Build 34."` |
| `groups.UsedAircraft` | text | `"Build 89. Used aircraft (Game page; HOW_IT_WORKS 1.8). A game saved without this group...` |
| `groups.CloseIdle` | text | `"Build 89. Close stopped airlines (Game page; HOW_IT_WORKS 1.8). A game saved without t...` |
| `groups.Federation` | text | `"The federation (HOW_IT_WORKS 21): the two seams through which the game reaches airport...` |
| `groups.ComputerVariety` | text | `"each computer airline of a new game gets its own few settings of its policy, so comput...` |
| `groups.RouteAdvice` | text | `"Route advice, the game searching the routes for the players (How the game works 10.15)...` |
| `groups.MarketStudy` | text | `"market studies of a city pair, bought on the Routes page (How the game works 10.11). P...` |
| `groups.Map` | text | `"how the Map page draws. Changes only what you see, never the game."` |
| `groups.OtherAirlines` | text | `"Other Airlines, every airline not in the game, as one more offer on every city pair, f...` |
| `fuel` | object | `{"followed": true, "first_year": 1946, "last_year": 2025, "price_now": 0.06, "links": [...` |
| `fuel.followed` | true/false | `true` |
| `fuel.first_year` | number | `1946` |
| `fuel.last_year` | number | `2025` |
| `fuel.price_now` | number | `0.06` |
| `fuel.links` | list of object | `[{"name": "jet_wholesale", "what": "Jet fuel, wholesale price by refiners (dollars per ...` |
| `labor` | object | `{"followed": false, "first_year": 1948, "last_year": 2025, "share": 0.7, "links": [{"na...` |
| `labor.followed` | true/false | `false` |
| `labor.first_year` | number | `1948` |
| `labor.last_year` | number | `2025` |
| `labor.share` | number | `0.7` |
| `labor.links` | list of object | `[{"name": "pay_1948", "what": "Wages and salaries per full-time employee, air transport...` |
| `rates` | object | `{"series": [{"name": "short", "what": "the three-month Treasury bill rate", "first_year...` |
| `rates.series` | list of object | `[{"name": "short", "what": "the three-month Treasury bill rate", "first_year": 1934, "l...` |
| `rates.valuing` | text | `"corporate_baa"` |
| `rates.links` | list of object | `[{"name": "short", "what": "Three-month Treasury bill, secondary market rate (percent p...` |
| `engine` | object | `{"wanted": true, "plays": "C++", "library": "<game folder>/lib/libasim.so", "words": "T...` |
| `engine.wanted` | true/false | `true` |
| `engine.plays` | text | `"C++"` |
| `engine.library` | text | `"<game folder>/lib/libasim.so"` |
| `engine.words` | text | `"The C++ engine plays the days of this game (<game folder>/lib/libasim.so). Pages, repo...` |
| `engine_cores` | object | `{"choice": "all", "threads": null, "fixed": false, "can_compare": true, "words": "The C...` |
| `engine_cores.choice` | text | `"all"` |
| `engine_cores.threads` | null | `null` |
| `engine_cores.fixed` | true/false | `false` |
| `engine_cores.can_compare` | true/false | `true` |
| `engine_cores.words` | text | `"The C++ engine uses all the cores this computer offers for its fare searches."` |
| `engine_cores.compared` | null | `null` |

### messages

`GET /api/page/messages`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `game_admin` | true/false | `false` |
| `messages` | list of object | `[{"date": "1946-01-01", "airline": null, "text": "New game: 01 Jan 1946 to 31 Dec 1960,...` |
| `messages[].date` | text | `"1946-01-01"` |
| `messages[].airline` | null | `null` |
| `messages[].text` | text | `"New game: 01 Jan 1946 to 31 Dec 1960, home base ATL Atlanta. Players: Me (Human), C2 (...` |
| `messages[].why` | null | `null` |

### log

`GET /api/page/log`. Buttons: `clear_log`.

| Field | Kind | Example |
|---|---|---|
| `file` | text | `"<log folder>/log.txt"` |
| `kinds` | object | `{"GAME": "game events", "PANEL": "button presses", "RESULT": "their answers", "PROBLEM"...` |
| `kinds.GAME` | text | `"game events"` |
| `kinds.PANEL` | text | `"button presses"` |
| `kinds.RESULT` | text | `"their answers"` |
| `kinds.PROBLEM` | text | `"errors"` |
| `kinds.CLOCK` | text | `"timing"` |
| `kinds.DEBUG` | text | `"Debug check reports"` |
| `line_choices` | list of text | `["80", "500", "2000", "all"]` |
| `lines_shown` | text | `"80"` |
| `kind` | text | `""` |
| `find` | text | `""` |
| `matching` | number | `13` |
| `lines` | list of text | `["2026-12-21 19:48:51 \| game 01 Jan 1946 \| GAME \| Jan 1946: landing rights may be bough...` |
| `game_admin` | true/false | `false` |

### compare

`GET /api/page/compare`. Buttons: `analysis`.

| Field | Kind | Example |
|---|---|---|
| `record_on` | true/false | `true` |
| `other_game` | null | `null` |
| `note` | null | `null` |
| `saved_games` | list of text | `["Auto_1947_02", "Auto_1947_03", "Auto_Start_2026_12_09_032859", "Auto_Start_2026_12_09...` |
| `topics` | list of object | `[{"topic": "money", "title": "Money"}, {"topic": "buying", "title": "Buying"}, {"topic"...` |
| `topics[].topic` | text | `"money"` |
| `topics[].title` | text | `"Money"` |
| `months_recorded` | list | `[]` |

### sitemap

`GET /api/page/sitemap`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `items` | list of object | `[{"Text": "Game page", "Kind": "page", "Page": "Game", "Url": "/game", "Desc": "the pla...` |
| `items[].Text` | text | `"Game page"` |
| `items[].Kind` | text | `"page"` |
| `items[].Page` | text | `"Game"` |
| `items[].Url` | text | `"/game"` |
| `items[].Desc` | text | `"the players, the game type, aircraft types, the end of the game, a new game, saving an...` |
| `synonyms` | object | `{"plane": ["aircraft"], "planes": ["aircraft"], "airplane": ["aircraft"], "airplanes": ...` |
| `synonyms.plane` | list of text | `["aircraft"]` |
| `synonyms.planes` | list of text | `["aircraft"]` |
| `synonyms.airplane` | list of text | `["aircraft"]` |
| `synonyms.airplanes` | list of text | `["aircraft"]` |
| `synonyms.aeroplane` | list of text | `["aircraft"]` |
| `synonyms.jet` | list of text | `["aircraft"]` |
| `synonyms.jets` | list of text | `["aircraft"]` |
| `synonyms.buy` | list of text | `["order", "bid"]` |
| `synonyms.purchase` | list of text | `["order", "buy"]` |
| `synonyms.ticket` | list of text | `["fare", "price"]` |
| `synonyms.tickets` | list of text | `["fare", "price"]` |
| `synonyms.fare` | list of text | `["price"]` |
| `synonyms.price` | list of text | `["fare"]` |
| `synonyms.delete` | list of text | `["drop", "sell", "cancel", "remove"]` |
| `synonyms.remove` | list of text | `["drop", "sell", "cancel"]` |
| `synonyms.close` | list of text | `["drop"]` |
| `synonyms.help` | list of text | `["explanation", "keys"]` |
| `synonyms.shortcut` | list of text | `["keys"]` |
| `synonyms.shortcuts` | list of text | `["keys"]` |
| `synonyms.keyboard` | list of text | `["keys"]` |
| `synonyms.undo` | list of text | `["set up again", "cancel"]` |
| `synonyms.speed` | list of text | `["clock"]` |
| `synonyms.faster` | list of text | `["clock"]` |
| `synonyms.fast` | list of text | `["clock"]` |
| `synonyms.competitor` | list of text | `["airlines", "other airlines"]` |
| `synonyms.competitors` | list of text | `["airlines", "other airlines"]` |
| `synonyms.rival` | list of text | `["airlines"]` |
| `synonyms.rivals` | list of text | `["airlines"]` |
| `synonyms.loan` | list of text | `["loans"]` |
| `synonyms.borrow` | list of text | `["loans"]` |
| `synonyms.debt` | list of text | `["loans"]` |
| `synonyms.old` | list of text | `["replace", "age", "life", "newer"]` |
| `synonyms.aging` | list of text | `["replace", "age"]` |
| `synonyms.money` | list of text | `["cash"]` |
| `synonyms.city` | list of text | `["airport"]` |
| `synonyms.cities` | list of text | `["airport", "serve"]` |
| `synonyms.income` | list of text | `["revenue", "profit"]` |
| `synonyms.earnings` | list of text | `["profit", "revenue"]` |
| `synonyms.seat` | list of text | `["cabin", "layout"]` |
| `synonyms.seats` | list of text | `["cabin", "layout"]` |
| `synonyms.upgrade` | list of text | `["refit", "replace"]` |

### way

`GET /api/page/way`. Buttons: `set_way`, `way_seed`.

| Field | Kind | Example |
|---|---|---|
| `chosen` | null | `null` |
| `first_time` | true/false | `true` |
| `start_of_run` | true/false | `false` |
| `ways` | list of object | `[{"way": "classic", "label": "Classic", "line": "Run an airline by hand, as in the orig...` |
| `ways[].way` | text | `"classic"` |
| `ways[].label` | text | `"Classic"` |
| `ways[].line` | text | `"Run an airline by hand, as in the original 1946 game. Best for a first game."` |
| `ways[].chosen` | true/false | `false` |
| `ways[].new_game` | object | `{"start": [1946, 1, 1], "starting_cash": 500000, "starting_aircraft": "DC-3", "game_typ...` |
| `seed` | object | `{"mode": "clock", "seed": null}` |
| `seed.mode` | text | `"clock"` |
| `seed.seed` | null | `null` |

### dashboard

`GET /api/page/dashboard`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `date` | text | `"01 Jan 1946"` |
| `choices` | list of object | `[{"url": "/game", "name": "Game"}, {"url": "/combined", "name": "Combined"}, {"url": "/...` |
| `choices[].url` | text | `"/game"` |
| `choices[].name` | text | `"Game"` |
| `defaults` | list of object | `[{"url": "/map", "width": "full", "height": 700}, {"url": "/reports?report=History", "w...` |
| `defaults[].url` | text | `"/map"` |
| `defaults[].width` | text | `"full"` |
| `defaults[].height` | number | `700` |
| `update_seconds` | list of number | `[1, 2, 5, 10, 30]` |
| `default_update` | number | `2` |
| `settle_words` | text | `"now each day"` |
| `window` | text | `"asimDashboard"` |
| `add` | null | `null` |

### mail

`GET /api/page/mail`. Buttons: `mail_on`.

| Field | Kind | Example |
|---|---|---|
| `game_admin` | true/false | `false` |
| `game_loaded` | true/false | `true` |
| `on` | true/false | `false` |
| `topics` | list of object | `[{"topic": "Accounts", "published_by": "every federate", "rhythm": "monthly", "holds": ...` |
| `topics[].topic` | text | `"Accounts"` |
| `topics[].published_by` | text | `"every federate"` |
| `topics[].rhythm` | text | `"monthly"` |
| `topics[].holds` | text | `"revenue, cost, profit, cash, debt, net worth, fleet, routes, airports"` |
| `topics[].from_stage` | text | `"F0"` |
| `topics[].published_now` | true/false | `true` |
| `seams` | object | `{"airports": "classic", "airports_words": "classic airports: two slots each, landing ri...` |
| `seams.airports` | text | `"classic"` |
| `seams.airports_words` | text | `"classic airports: two slots each, landing rights bought once in the monthly draft, one...` |
| `seams.bank` | text | `"classic"` |
| `seams.bank_words` | text | `"classic bank: buys aircraft back at their sale value, bids a fixed share of the price ...` |
| `summary` | object | `{"on": false, "messages": 0, "waiting": 0, "months_checked": 0, "months_unbalanced": 0,...` |
| `summary.on` | true/false | `false` |
| `summary.messages` | number | `0` |
| `summary.waiting` | number | `0` |
| `summary.months_checked` | number | `0` |
| `summary.months_unbalanced` | number | `0` |
| `summary.balances` | object | `{"WORLD": 0.0, "AIRPORTS": 0.0, "BANK": 0.0}` |
| `summary.published_to` | number | `0` |
| `federates` | list of object | `[{"id": "P1", "name": "Me", "kind": "airline", "in_box": 0, "sent": 0, "subscribed_to":...` |
| `federates[].id` | text | `"P1"` |
| `federates[].name` | text | `"Me"` |
| `federates[].kind` | text | `"airline"` |
| `federates[].in_box` | number | `0` |
| `federates[].sent` | number | `0` |
| `federates[].subscribed_to` | list of text | `["Accounts", "Notices", "Calendar", "FeeTable", "BankTerms", "ForSale"]` |
| `box` | text | `"P1"` |
| `kind` | text | `""` |
| `shown` | text | `"50"` |
| `shown_choices` | list of text | `["50", "200", "1000", "all"]` |
| `matching` | number | `0` |
| `kinds` | list | `[]` |
| `messages` | list | `[]` |

### deals

`GET /api/page/deals`. Buttons: `deal_offer`, `deal_counter`, `deal_accept`, `deal_reject`, `deal_withdraw`, `deal_sale`, `deal_bid`, `deal_award`, `deal_banker`.

| Field | Kind | Example |
|---|---|---|
| `game_admin` | true/false | `false` |
| `game_loaded` | true/false | `true` |
| `on` | true/false | `false` |
| `settings` | object | `{"AnswerDays": 10, "CounterOffers": 3, "BuyerOpens": 0.25, "HolderOpens": 0.75, "Conced...` |
| `settings.AnswerDays` | number | `10` |
| `settings.CounterOffers` | number | `3` |
| `settings.BuyerOpens` | number | `0.25` |
| `settings.HolderOpens` | number | `0.75` |
| `settings.Concede` | number | `0.5` |
| `settings.HorizonYears` | number | `10` |
| `settings.AnalysisDays` | number | `5` |
| `settings.DealsPerYear` | number | `1` |
| `settings.Advantage` | number | `0.25` |
| `settings.AircraftYardstick` | true/false | `true` |
| `settings.ForecastYears` | number | `5` |
| `settings.RecordEvery` | number | `3` |
| `settings.RecordMonths` | number | `4` |
| `settings.RecordRoutes` | number | `6` |
| `settings.RecordLeast` | number | `3` |
| `settings.RecordKept` | number | `36` |
| `settings.RecordLimit` | number | `2.0` |
| `settings.BuyerTries` | number | `6` |
| `settings.BuyerShortlist` | number | `3` |
| `settings.BankerReportCost` | number | `25000` |
| `settings.BankerError` | number | `0.1` |
| `settings.BankerKept` | number | `5` |
| `rate_percent` | number | `3.286` |
| `rate_words` | text | `"Moody's Baa corporate bond yield, 1945 average: 3.29%"` |
| `airline` | text | `"P1"` |
| `names` | object | `{"P1": "Me", "P2": "C2"}` |
| `names.P1` | text | `"Me"` |
| `names.P2` | text | `"C2"` |
| `cases` | list | `[]` |
| `tradable` | object | `{"buy": [], "sell": []}` |
| `tradable.buy` | list | `[]` |
| `tradable.sell` | list | `[]` |
| `valued` | null | `null` |
| `order` | null | `null` |
| `record` | null | `null` |
| `banker` | null | `null` |

### aircraft_details

`GET /api/page/aircraft_details?aircraft=AC0001`. Buttons: `assign_route`, `unassign`, `refit`, `sell_aircraft`.

| Field | Kind | Example |
|---|---|---|
| `aircraft` | reference | `{"ref": "aircraft", "id": "AC0001"}` |
| `yours` | true/false | `true` |
| `type` | reference | `{"ref": "type", "id": "DC-3"}` |
| `route` | null | `null` |
| `range` | number | `1000` |
| `routes_it_may_join` | list | `[]` |
| `last_route` | null | `null` |
| `default_split` | list of number | `[10, 80, 10]` |
| `route_label` | null | `null` |
| `split` | list of number | `[10, 80, 10]` |
| `seats` | object | `{"first": 1, "economy": 27, "cargo": 3}` |
| `seats.first` | number | `1` |
| `seats.economy` | number | `27` |
| `seats.cargo` | number | `3` |
| `status` | text | `"Idle"` |
| `location` | reference | `{"ref": "airport", "id": "ATL", "name": "Atlanta"}` |
| `bought` | text | `"1946-01-01"` |
| `age_years` | number | `0` |
| `sale_value` | number | `96667.0` |
| `waiting` | list | `[]` |
| `note` | text | `""` |
| `delivered` | text | `"1946-01-01"` |
| `ordered` | null | `null` |
| `starting_fleet` | true/false | `true` |
| `price_paid` | null | `null` |
| `price_new_then` | number | `100000.0` |
| `age_months` | number | `0` |
| `route_change` | null | `null` |
| `sale_when` | text | `"sold at the end of today"` |
| `performance` | object | `{"role": "short", "range": 1000, "speed": 180, "capacity_units": 32, "first_seat_units"...` |
| `performance.role` | text | `"short"` |
| `performance.range` | number | `1000` |
| `performance.speed` | number | `180` |
| `performance.capacity_units` | number | `32` |
| `performance.first_seat_units` | number | `2` |
| `performance.price_new_now` | number | `100000.0` |
| `performance.on_sale_from` | number | `1936` |
| `performance.on_sale_until` | number | `1950` |
| `performance.lead_months` | number | `3` |
| `performance.useful_life` | number | `30` |
| `performance.life_left_years` | number | `30` |
| `performance.hourly_cost` | number | `130.9` |
| `performance.departure_cost` | number | `30.6` |
| `performance.ownership_a_month` | number | `500.0` |
| `performance.handling_per_passenger` | number | `1.5` |
| `performance.turnaround_hours` | number | `3.0` |
| `performance.sample_legs` | list of object | `[{"miles": 500, "block_hours": 3.03, "cost": 426.94, "cost_per_seat": 15.25, "legs_a_da...` |
| `performance.last_month` | null | `null` |
| `performance.last_12_months` | null | `null` |

### route_details

`GET /api/page/route_details?route=R0001`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `route` | object | `{"id": "R0001"}` |
| `route.id` | text | `"R0001"` |
| `exists` | true/false | `false` |
| `period` | text | `"LastMonth"` |
| `aircraft_now` | list | `[]` |
| `legs` | list | `[]` |
| `fares` | list | `[]` |
| `demand_by_trip` | list | `[]` |

### trace

`GET /api/page/trace`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `trace` | text | `""` |
| `kept` | true/false | `false` |
| `keep_days` | number | `62` |

### person

`GET /api/page/person`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `person` | text | `""` |
| `kept` | true/false | `false` |

### travellers

`GET /api/page/travellers`. Buttons: none.

| Field | Kind | Example |
|---|---|---|
| `travellers` | list | `[]` |

### track_aircraft

`GET /api/page/track_aircraft`. Buttons: `track_aircraft`.

| Field | Kind | Example |
|---|---|---|
| `aircraft` | list of object | `[{"aircraft": {"ref": "aircraft", "id": "AC0001"}, "type": "DC-3", "route": null, "trac...` |
| `aircraft[].aircraft` | reference | `{"ref": "aircraft", "id": "AC0001"}` |
| `aircraft[].type` | text | `"DC-3"` |
| `aircraft[].route` | null | `null` |
| `aircraft[].traced` | true/false | `false` |
| `aircraft[].route_traced` | true/false | `false` |

<!-- /api-reference -->
