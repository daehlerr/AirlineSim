"""actions.py -- everything a player can do (Actions.wl): the action queue, the end-of-day dispatcher, and (build 38,
to-do 59) one front door to the boxes the rest of the game calls through A.<name>: rights.py, fleet.py, routes.py,
tickets.py and airlines.py. Each box owns its part of the game state; tests/ownership.py checks who writes what.

Spec 3-f-1: every action is deemed to be taken at the END of the current day. Public functions
(buy_aircraft, create_route, ...) therefore only check the request and put it in S.queue;
process_queue() carries the queue out after the day's flights. Actions that affect an aircraft
that is in the air at that moment wait in the aircraft's own "Pending" list until it lands.
Public functions return a status string starting with "Queued" or "Rejected".

Index conventions of the port: route positions ("Pos" of an aircraft) are 1-based as in the Wolfram
version (0 = no route); leg numbers used inside Python lists are 0-based.
"""
from .state import S
from .util import (current_day, next_id, next_number, log_message, player_name, active_player_q)


def reject(msg):
    return "Rejected: " + msg


def queue_action(p, action, args):
    qid = next_id("Queue", "Q")
    S.queue.append({"Id": qid, "Player": p, "Action": action, "Args": args,
                    "Day": current_day(), "Seq": S.counters["Queue"]})
    return qid


def queued_actions(p, action):
    return [q for q in S.queue if q["Player"] == p and q["Action"] == action]


def queued_for(action):
    return [q for q in S.queue if q["Action"] == action]


def take_queued(action):
    """remove every queued action of this kind from the queue and give them in queue order (the draft re-queues them)"""
    out = sorted(queued_for(action), key=lambda q: q["Seq"])
    S.queue = [q for q in S.queue if q["Action"] != action]
    return out


def requeue(q, drop_args=()):
    """put an action taken out by take_queued back at the end of the queue"""
    for k in drop_args:
        q["Args"].pop(k, None)
    next_number("Queue")
    q["Seq"] = S.counters["Queue"]
    S.queue.append(q)


def drop_queued_of(p):
    """a bankrupt airline's queued actions are dropped"""
    S.queue = [q for q in S.queue if q["Player"] != p]


def cancel_queued_action(qid):
    n = len(S.queue)
    S.queue = [q for q in S.queue if q["Id"] != qid]
    return "Cancelled " + qid if len(S.queue) < n else reject("no such queued action " + qid)


# =====================================================================
#  Queue execution (end of day)
# =====================================================================

def process_queue():
    q = sorted(S.queue, key=lambda a: a["Seq"])
    S.queue = []
    for act in q:
        execute_queued(act)


def settle_used():
    """build 89 (to-do 472): after the weekly split's processes are merged, the used aircraft they asked for, in the
    order asked (the first to ask gets an aircraft two airlines asked for)"""
    q = sorted([x for x in S.queue if x["Action"] == "BuyUsed"], key=lambda a: (a["Seq"], a["Player"]))
    if not q:
        return
    S.queue = [x for x in S.queue if x["Action"] != "BuyUsed"]
    for act in q:
        execute_queued(act)


def execute_queued(act):
    from . import pricing as PR
    from . import auctions as AU
    p = act["Player"]
    args = act["Args"]
    a = act["Action"]
    if not active_player_q(p) and a != "Schedule":
        return
    if a in AIRCRAFT_ACTIONS:
        aid = args["Aircraft"]
        if aid in S.aircraft and S.aircraft[aid]["Status"] == "Flying":
            hold_until_landing(act)
        else:
            execute_aircraft_action(act, float(current_day() + 1))
        return
    if a == "BuyRights":
        do_buy_rights(p, args["Airport"])
    elif a == "BuyAircraft":
        do_buy_aircraft(p, args["Type"], args["Split"], args.get("Tag", ""), args.get("TradeIn", ""), args.get("Route", ""),
                        act.get("Seq"))
    elif a == "BuyUsed":
        # build 89 (to-do 472): in an airline's own process (weekly split) it waits in the queue; the main process settles
        # every airline's purchases together once the week is merged (usedmarket offers belong to no airline)
        from . import policy as POL
        if POL.ONLY_PLAYER is not None:
            S.queue.append(act)
        else:
            do_buy_used(p, args["Used"])
    elif a == "CancelOrder":
        do_cancel_order(p, args["Order"])
    elif a == "CreateRoute":
        do_create_route(p, args)
    elif a == "DeleteRoute":
        do_delete_route(p, args["Route"])
    elif a == "SetPrices":
        do_set_prices(p, args)
    elif a == "SetConnPrices":
        do_set_connection_prices(p, args["Prices"])
    elif a == "OptimizeRoute":
        if route_owned_q(p, args["Route"]):
            PR.apply_optimized_prices(args["Route"])
            PR.optimize_connection_prices(p, args["Route"])
            log_message(p, "Prices optimized on route " + args["Route"] + ".")
    elif a == "OptimizeAll":
        PR.optimize_all_routes(p)
        log_message(p, "Prices optimized on all routes of %s." % player_name(p))
    elif a == "Schedule":
        do_schedule(p, args["Months"])
    elif a == "SellSlot":
        AU.do_sell_slot(p, args["Airport"])
    elif a == "Bid":
        AU.do_bid(p, args["Auction"], args["Amount"])
    elif a == "Pass":
        AU.do_pass(p, args["Auction"])
    else:
        log_message(p, "Unknown action " + a)


# the front door: every name of the boxes, so A.<name> keeps working everywhere (imported last: see the boxes)
from .rights import (  # noqa: E402,F401
    DRAFT_NUMBERS_PER_MONTH, available_airports, begin_airport_selection, bought_rights_this_month_q, buy_landing_rights, clear_selection,
    buy_second_choice, count_rights_lost, dismiss_rights_lost, do_buy_rights, expire_rights_lost, first_pick, draft_day_q, draft_order, draft_order_text, drop_rights_of, effective_airports,
    end_airport_selection, fit_slots, grant_rights, held_airports, holders_of, new_month_rights, note_rights_lost, rights_lost_count, second_choice_open_q, second_pick, pass_auction,
    place_bid, purchasable_q, remove_rights, rights_effective_q, rights_held_q, rights_of, usable_if_bought_today,
    rights_record, sell_landing_slot, slots_used)
from .fleet import (  # noqa: E402,F401
    AIRCRAFT_ACTIONS, _wl_list, after_game_end_q, aircraft_action_check, aircraft_at, aircraft_of, apply_pending_actions,
    assign_route, best_new_aircraft_profit, bump_passengers, buy_aircraft, buy_used, do_buy_used, cancel_order, cash_free,
    cash_available, committed_cash, tax_held, tax_held_text, create_aircraft, deliver_orders, do_assign_route, do_buy_aircraft, do_cancel_order,
    _trade_ins, _handed, _trade_in_ok, do_refit, do_sell_aircraft, drop_fleet_of, estimated_delivery_month, execute_aircraft_action, fit_deliveries,
    finish_refit, fleet_count, fleet_full_q, IDLE_CASH_MONTHS, idle_cash_months, note_idle_cash, idle_cash_alert_q, dismiss_idle_cash, sales_to_come, sale_when_text, rivals_by_pair, note_order_rivals, time_to_use_order_q, SPLIT_TEXT, note_layout,
    hold_until_landing, joinable_airports, max_fleet, on_landing, end_routes_through, order_cancel_value, order_cost_check,
    order_warning, orders_of, owns_aircraft_q, order_route_problem, set_order_route, route_text, trial_aircraft_put,
    trial_aircraft_drop, _route_or_pending, _join_on_delivery, projected_airline_month, refit_aircraft, remember_choice,
    remembered_choice, replace_starting_fleet, route_ahead, sell_aircraft, set_default_split, set_idle, short_of_cash,
    switch_route, unassign_route)
from .routes import (  # noqa: E402,F401
    _name_taken_text, _num_str, _orders_for_text, create_route, trial_route_put, trial_route_drop, default_route_prices, delete_route, do_create_route, do_delete_route,
    do_schedule, do_set_prices, drop_routes_of, leg_count, note_departure, optimize_all_now,
    optimize_route_prices, queue_create_route, rename_route, route_choice_label, route_cycle_days, route_label,
    route_leg_pairs, route_name_taken_q, route_owned_q, route_problems, routes_of, run_scheduled_optimization,
    set_optimization_schedule, set_route_express, set_route_prices, set_route_spacing, set_route_keep_last, spacing_applies_q, spacing_key, spacing_wait_until, spacing_cycle_days, operating_add, operating_fraction,
    store_prices, unique_route_name, valid_prices_q, valid_through_prices_q,
    auto_timetables, choose_timetable, note_trip_start, set_route_timetable, timetable_setting, timetable_text,
    timetable_wait_until, weekly_cap, natural_trips_a_week)
from .tickets import (  # noqa: E402,F401
    _CONN_DEFAULTS, _price_triple_q, airline_connections, airline_interline, change_planes_q, circuity_ok, compute_connections, onward_ok, _quickest_onward,
    compute_interline, interline_q,
    connecting_tickets, connection_markets, connection_price, connections_cfg, default_through_prices, do_set_connection_prices,
    expected_connection_wait, journey_hours, nominal_type, nonstop_hours, route_markets_from, route_through_markets,
    route_through_markets_info, set_connection_prices, store_connection_prices, through_key, through_legs, through_price,
    valid_connection_prices_q)
from .airlines import (  # noqa: E402,F401
    set_player_name, set_player_type, set_join_start, join_start, joins_first_time_q, give_year_position, JOIN_CHOICES)
