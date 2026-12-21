"""AirlineSim -- an airline business simulation in the spirit of Air Bucks.

Python port of the Wolfram Language version (src/*.wl as of 8 Oct 2026). The public API mirrors the
usage messages of AirlineSim.wl, with snake_case names:

game control   new_game, advance_days, advance_to_next_month, game_date, game_over_q
player actions begin_airport_selection, end_airport_selection, buy_landing_rights, sell_landing_slot,
               place_bid, pass_auction, buy_aircraft, sell_aircraft, refit_aircraft, set_default_split,
               create_route, rename_route, set_route_spacing, set_route_keep_last, delete_route, assign_route, unassign_route, set_route_prices,
               connecting_tickets, set_connection_prices, route_through_markets_info (RouteThroughMarkets),
               optimize_route_prices, set_optimization_schedule, cancel_queued_action, set_player_type,
               set_player_name
information    available_airports, open_auctions, airport_growth, reference_fares, market_demand,
               price_comparison, airline_report, route_report, route_summary_report, demand_report, aircraft_report, history_report,
               monthly_statement, public_route_info, airline_profile, ledger_report
tracking       set_tracking, tracking_settings, clear_tracking, flight_traces, trace_text, travellers,
               traveller_story, traveller_summary, traced_legs, compare_aircraft, leg_flows (optional; see docs/HOW_IT_WORKS.md)
files          save_game, load_game, saved_games, export_game_json
state          airlinesim.state.S (S.config, S.clock, S.players, ... as $GameConfig, $GameClock, ...)
"""
# build number: shown in the page header, on the Game page and by run.py; raised with every zip sent
BUILD = "2026-12-21.106g"

from .state import S
from .util import log_file, show_log, clear_log
from .data import airport_growth
from .demand import reference_fares, market_demand
from .actions import (begin_airport_selection, end_airport_selection, buy_landing_rights, sell_landing_slot, place_bid,
                      pass_auction, buy_aircraft, sell_aircraft, refit_aircraft, set_default_split, create_route,
                      rename_route, set_route_spacing, set_route_keep_last, delete_route, assign_route, unassign_route, set_route_prices, connecting_tickets,
                      set_connection_prices, route_through_markets_info, optimize_route_prices,
                      set_optimization_schedule, cancel_queued_action, set_player_type, set_player_name,
                      available_airports)
from .auctions import open_auctions
from .pricing import price_comparison
from .simulation import new_game, advance_days, advance_to_next_month, game_date, game_over_q
from .reports import (airline_report, route_report, route_summary_report, demand_report, aircraft_report, history_report, monthly_statement,
                      public_route_info, airline_profile, ledger_report)
from .tracking import set_tracking, tracking_settings, clear_tracking, flight_traces, trace_text, travellers, traveller_story, \
    traveller_summary, traced_legs, compare_aircraft, leg_flows
from .saveload import save_game, load_game, saved_games, export_game_json
