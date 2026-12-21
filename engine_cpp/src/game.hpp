// AirlineSim C++ engine (to-do 452). game.hpp: one game. Nothing here is global: a program may hold many games.
// Step 1: the static data tables (data/*.json), the sixteen parts of the state as a save holds them, and the market
// model (airlinesim/data.py and demand.py: people, incomes, price level, distance, a city pair's demand and fares).
#pragma once
#include "calendar.hpp"
#include "json.hpp"
#include "pool.hpp"
#include "py.hpp"
#include <array>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <thread>
#include <set>
#include <tuple>
#include <string>
#include <unordered_map>
#include <vector>

namespace asim {

struct Point { double t, v; };

struct Airport {
    std::string code, region, name;
    double lat = 0, lon = 0;
    int opens = 0;
    int idx = 0;                          // the airport's number, for tables by airport
    std::vector<Point> pop, income;       // the series in force (a shuffled world deals these out)
    std::vector<Point> real_pop, real_income;   // the airport's own
};

struct Market { double distance; std::array<double, 3> A, Pref; };

extern const char* const STATE_PARTS[16];

// a small map that keeps its keys in the order they were added, as a Python dict does
template <class V> class OMap {
public:
    V* find(const std::string& k) { auto it = idx_.find(k); return it == idx_.end() ? nullptr : &items_[it->second].second; }
    const V* find(const std::string& k) const { auto it = idx_.find(k); return it == idx_.end() ? nullptr : &items_[it->second].second; }
    V& operator[](const std::string& k) {
        auto it = idx_.find(k);
        if (it != idx_.end()) return items_[it->second].second;
        idx_[k] = items_.size(); items_.emplace_back(k, V()); return items_.back().second;
    }
    bool has(const std::string& k) const { return idx_.count(k) > 0; }
    size_t size() const { return items_.size(); }
    bool empty() const { return items_.empty(); }
    void clear() { items_.clear(); idx_.clear(); }
    auto begin() { return items_.begin(); }
    auto end() { return items_.end(); }
    auto begin() const { return items_.begin(); }
    auto end() const { return items_.end(); }
private:
    std::vector<std::pair<std::string, V>> items_;
    std::unordered_map<std::string, size_t> idx_;
};

// one way a departure sells seats: the leg itself, a through trip on the same aircraft, or a connecting ticket
struct Offer;
struct Onward { int j; const Offer* m2; double w; };      // to-do 506: an onward departure of the day (ledger index), its market, the wait in hours
struct Offer {
    std::string dest; int legs = 1; std::vector<double> leg_miles; double extra = 0.0;
    std::vector<std::string> path; V3 prices{};
    bool conn = false; std::string hub, partner; double miles1 = 0.0, miles2 = 0.0;
    double hours = 0.0, nonstop = 0.0; std::vector<Onward> onward;       // to-do 506 (connecting offers)
};
struct HoldDay;
// a departure (simulation.depart_aircraft's record)
struct Dep {
    std::string aircraft, owner, type, route, from, to;
    int leg = 0; double time = 0, hours = 0, miles = 0; V3 seats{};
    std::vector<Offer> markets, conn; std::vector<std::string> ahead; bool no_sales = false, express = false;
};
struct PairOffer { std::string owner; V3 prices, seats; double deps; };          // a row of pricing.pair_offers
struct ConnRow { std::string d; double m1, m2; std::string h; double hours, nonstop, extra; };
struct MarketRow { std::string dest; int legs; std::vector<double> miles; double extra; };   // tickets.route_markets_from
struct ThroughRow { std::string o, d; int legs, first; double extra; };
struct ConnCfg { bool enabled, change_planes; double max_legs, max_journey, time_cost, min_connect, max_connect, seat_values_from, max_circuity; };
struct Ops { double s, e, max_block; };
struct Group { double price, cap, weight; };          // an offer to the travellers of a market (demand.py)
// Flow mode (flow/mode.py): a departure of the period being flown, and the period
struct FlowDep { int64_t day; std::string aircraft, owner, type, route; int leg; std::string from, to; double time, hours; V3 seats; bool no_sales; };
struct FlowPeriod {
    bool on = false; Date start{0, 0, 0}; int64_t day0 = 0; int ndays = 0; std::vector<FlowDep> deps;
    bool advance_on = false; std::map<std::string, double> advance; bool have_rates = false; std::map<std::string, double> rates;
};
struct FlowWork;
// pricing.py's results
struct FareResult { std::vector<V3> prices; std::vector<std::pair<std::string, V3>> through; };
struct ConnMarket { std::string o, d; std::vector<std::string> hubs; double extra; };
struct Projection {
    int aircraft = 0; double revenue = 0, flying = 0, fees = 0, ownership = 0, mail = 0, profit = 0, passengers = 0;
    double connecting = 0, connecting_revenue = 0, connecting_own_share = 0;
    bool has_fares = false; std::vector<V3> fares; bool has_factor = false; double fare_factor = 0;
};
struct Advice { int best_share = 0, most = 0; bool has_type = false; std::string type; bool empty = false, other_type = false;
                double next_gain = 0, add_gain = 0; int owned_of_type = 0; };
struct Summary { int64_t departures, passengers, cargo, connecting; double load_factor, revenue, cost, profit, miles, hours, depreciation; };

// ---------- step 4: what the policy files share ----------
// routeplan.Tree: the cheapest repositioning flights from one airport to every airport the airline can use
struct Tree {
    std::string frm, typ;
    std::map<std::string, double> cost;
    std::map<std::string, std::string> prev;
    std::map<std::string, int> legs;
    std::vector<std::string> path(const std::string& x) const;
    bool join(const std::vector<std::string>& stops, std::string& where, std::vector<std::string>& path, double& cost) const;
};

// a plan for an aircraft (policy.plan_for): the route it joins or opens, and how it gets there
struct Plan {
    std::vector<std::string> stops;
    bool has_line = false; std::vector<std::string> line;
    std::string route;                      // "" for a new route
    double gain = 0.0;
    std::string at; std::vector<std::string> path; double ferry_cost = 0.0;
    bool has_days = false; double days = 0.0;
    double score = 0.0;
    std::string kept_off;
    bool along = false;
    double loss = 0.0;
};

struct Spot { int kind = 0; std::string a, b; };          // 0: none, 1: ("route", id), 2: ("pair", a, b)
struct Somewhere { double g = -1e18; std::string where; Spot spot; };
// Choose's row: (score, type, profit per month, where, price, spot, estimate for the order warning)
struct Choice { double score; std::string type; double g; std::string where; double price; Spot spot; double est; };

// policy._Day: what the day's routing has decided so far, so that two idle aircraft do not both count the same free demand
struct PolDay {
    std::string p;
    std::map<std::string, int> pairs;
    std::map<std::string, int> routes;
    std::map<std::string, double> memo;
    std::map<std::string, Tree> trees;
    std::map<std::string, std::vector<std::pair<std::vector<std::string>, double>>> lines;
    std::map<std::vector<std::string>, std::string> new_lines;
    std::map<std::string, Somewhere> somewhere;
    std::map<std::string, int> planned;
    bool reserved = false;
    // to-do 542: while set, an estimate not yet in memo is listed here (and taken as 0) instead of being worked out, so
    // that the listed ones can then be worked out together on several cores (day_fill) before the real pass
    struct Want { int kind; std::string key, a, b, typ; bool has_typ; std::vector<std::string> stops; int n; };
    std::vector<Want>* collect = nullptr;
};
typedef std::unique_ptr<PolDay> DayPtr;
struct ListEntry { std::string text; std::vector<std::string> airports; bool all = false; std::string alert; };
struct ReachLegs { std::vector<std::string> order; std::map<std::string, int> legs; };
struct RouteRow { std::string route; double profit, profit_with_connecting; };
struct FleetPick { bool ok = false; Choice choice; std::string why, due, owe; };
struct SaveReach { bool soon; std::string text; };
struct TrimFeeds;

// Federation stage F0 (airlinesim/seams.py): the game reaches airports and the bank only through these two interfaces.
// Behind each sits a stand-in; the classic stand-ins are the game's rules as they were (Game::classic_...), so a game
// with both plays to the last bit as before. A later stage puts a living airport authority or a lending bank behind the
// same questions; nothing that asks them changes.
class Game;
struct AirportSeam {
    virtual ~AirportSeam() {}
    virtual const char* name() const = 0;
    virtual int64_t slots(const Game& g, const std::string& code) const = 0;                       // landing slots at the airport
    virtual double access_price(const Game& g, const std::string& code, int yr) const = 0;         // dollars for access in year yr
    virtual int access_delay_months(const Game& g, Date date) const = 0;                           // months until access bought on date is usable
    virtual double departure_fee(const Game& g, const std::string& typ, int yr) const = 0;         // one departure of the type
};
struct BankSeam {
    virtual ~BankSeam() {}
    virtual const char* name() const = 0;
    virtual double buy_back_price(const Game& g, const Value& aircraft) const = 0;                 // what the bank pays for the aircraft today
    virtual double rights_share(const Game& g) const = 0;                                          // its share of the price paid for landing rights
    virtual double auction_bid(const Game& g, double original_price) const = 0;                    // its bid in an auction of a slot
    virtual int64_t grace_months(const Game& g) const = 0;                                         // months an airline may stay below zero
    virtual double interest_rate(const Game& g, const std::string& p, double cash) const = 0;      // yearly interest on a cash balance
    virtual double credit_limit(const Game& g, const std::string& p) const = 0;                    // how far below zero on credit
};
const AirportSeam& classic_airports();
const BankSeam& classic_bank();

class Game {
public:
    // the tables of data/ (airports.json, aircraft.json, cpi.json, us_income.json, border_factors.json, other_airlines.json)
    void load_static_data(const std::string& data_dir);
    // the parts of a save: DIR/BASE_<part>.json, or DIR/<part>.json when base is empty
    void load_state(const std::string& dir, const std::string& base);
    void apply_world();                      // a shuffled world: the save's WorldShuffle and WorldSeed deal it out again
    void save_state(const std::string& dir, const std::string& base) const;
    // as saveload.load_game: the save's own aircraft types, and the message that the game was loaded
    void load_game(const std::string& dir, const std::string& base, bool refuse = true);
    // simulation.py's stops of the clock (stops.cpp): what is looked at before a day, and why to stop after it
    struct Watch { std::set<std::string> stranded, aircraft, bankrupt, stranded_airlines; std::map<std::string, double> cash;
                   std::map<std::string, std::array<int64_t, 3>> policy; std::map<std::string, int64_t> rights_lost; };
    Watch watch() const;
    std::vector<std::string> stop_reasons(const Watch& before);
    void run_start();
    void keep_morning() { morning_ = parts_; have_morning_ = true; }      // the game as it is now, kept for back_to_morning
    bool back_to_morning();                                               // after a failure inside a day of the run
    void put_parts(Value parts, bool refuse = true);            // some parts of the same game back from Python
    void adopt_state(Value parts, bool refuse = true, bool keep_memory = false);       // a game handed over in memory (step 6)
    void after_state(bool refuse, bool keep_memory = false);   // refuse: stop at a rule not in C++ yet
    // until the policies are in C++ (step 3): each airline's policy as text, for its first analysis record
    std::map<std::string, std::string> policy_text;
    // to-do 455: the fare search of route estimates starts from the last answer (3, the default: the last answer kept while nothing it rests on changed, the game stays the same; 0 the full search every time; 4 a check of 3; 1, 2 short searches, results differ)
    int warm_mode = 3, warm_days = 31; long warm_full = 0, warm_short = 0, warm_reused = 0;
    Array noted_zips;        // fleet-check diagnosis zips noted since last taken: [airline, file name, aircraft owned, limit]

    Value& part(const std::string& name) { return parts_.at(name); }
    const Value& part(const std::string& name) const { return parts_.at(name); }
    // the number of threads the computer suggests for the shared-out searches: all its cores up to four, beyond that one
    // per two logical cores (the usual two per physical core), and no more than eight, since the searches are short and
    // more threads no longer shorten them
    static int auto_threads() {
        int hc = (int)std::thread::hardware_concurrency();
        if (hc <= 1) return 1;
        return hc <= 4 ? hc : std::min(8, std::max(4, hc / 2));
    }
    void set_threads(int n) { if (n <= 0) n = auto_threads(); pool_ = n > 1 ? std::make_shared<Pool>(n) : nullptr; }      // 0: ask the computer
    int threads() const { return pool_ ? pool_->threads() : 1; }
    const Value& config() const { return S("config"); }
    const Value& economy() const { return S("economy"); }
    const Value& cfg(std::string_view k1) const;
    const Value& cfg(std::string_view k1, std::string_view k2) const;
    double cfgd(std::string_view k1, std::string_view k2) const { return cfg(k1, k2).as_double(); }

    const Airport& airport(const std::string& code) const;
    const std::vector<std::string>& airport_codes() const { return airport_order_; }
    double distance(const std::string& a, const std::string& b) const;
    double cpi_value(int y) const;
    double price_level(int y) const;
    double us_growth(double t) const;
    double pop_at(const std::vector<Point>& pts, double t) const;
    double city_population(const std::string& code, double t, bool real = false) const;
    double city_income(const std::string& code, double t, bool real = false) const;
    bool airport_open_q(const std::string& code, int y) const { return y >= airport(code).opens; }
    double cycle_factor(const std::string& code) const;
    double activity_factor(const std::string& code) const;
    double border_factor(const std::string& i, const std::string& j, double t) const;
    // to-do 467: the income threshold (data.py's income_threshold_on, gini_sigma, region_gini, flyer_share, income_term)
    bool income_threshold_on() const;
    double gini_sigma(double g) const;
    double region_gini(const std::string& region, double t) const;
    double lognormal_share(double income, double t, const std::string& region) const;
    double flyer_share(double income, double t, const std::string& region) const;
    double income_term(double income, double t, const std::string& region) const;
    // to-do 468: demand.py's season_factor
    double season_factor(const std::string& i, int m, const std::string& j) const;
    Market compute_market(const std::string& i, const std::string& j, int y, int m, bool plain = false, bool real = false) const;

    static constexpr int MODEL_YEAR = 1946;

    // ---------- step 2: the day (simulation.py and what it calls) ----------
    bool game_over_q() const;
    int advance_days(int n);                 // simulation.advance_days, one process, day by day
    int advance_step(int limit);
    int advance_days_checked_step(int limit);     // one step of a run, after the check for rules the engine does not play
    // flow/mode.py: Flow mode (the aircraft day by day, a period's passengers by the flow model)
    bool flow_on_q() const;
    int flow_period_days(Date d) const;
    bool flow_policies_today(Date d) const;
    void flow_clear_carried();
    int flow_run_period(int limit);
    void flow_record(const std::vector<Dep>& deps, Date date);
    double flow_advance_rate(const Dep& d);
    void flow_take_back();
    void flow_settle();
    double secs_flow = 0;
    void advance_one_day();
    Date cur_date() const;
    int64_t cur_day() const;
    std::vector<std::string> player_ids() const;
    std::string digest_line() const;         // tools/day_digest.py's line for today
    std::string part_text(const std::string& part) const;

    // util.py
    int month_index(Date d) const;
    int cur_month_index() const { return month_index(cur_date()); }
    void month_from_index(int k, int& y, int& m) const;
    double rng_next();
    double rng_normal();
    int64_t next_number(const std::string& kind);
    std::string next_id(const std::string& kind, const std::string& prefix);
    const Value* route_or_queued(const std::string& rid) const;
    std::string route_tag(const std::string& rid) const;
    std::string with_route_airports(const std::string& text) const;
    void log_message(const std::string& player, const std::string& text, const std::string* why = nullptr);
    void adjust_cash(const std::string& p, double amount, const std::string& category, const std::string& detail);
    void add_cash(const std::string& p, double amount);
    void note_dip(const std::string& p, const std::string& cause);
    void add_stat(int mi, const std::string& owner, const std::string& route, const std::string& ac, const std::string& frm,
                  const std::string& to, const std::vector<double>& vec);
    std::string player_name(const std::string& p) const;
    bool active_player_q(const std::string& p) const;
    std::string home_base(const std::string& p) const;

    // data.py
    void apply_catalogue();
    const Value& aircraft_type(const std::string& t) const;
    std::vector<std::string> aircraft_type_names() const;
    std::vector<std::string> available_types(int yr) const;
    double aircraft_price(const std::string& typ, int yr) const;
    double cost_scale(const std::string& typ, int yr) const;
    // data.py, builds 79 and 80: fuel at its historical price, crew and maintenance with airline pay
    bool fuel_history_q() const;
    double fuel_price(int y) const;                      // dollars per gallon; call only when the table is there
    double fuel_cost_hour(const Value& t, int yr) const;
    bool labor_history_q() const;
    double labor_level(int y) const;
    double rest_scale(int py, int y) const;
    double hourly_cost_of(const Value& t, int yr) const;
    double hourly_cost(const std::string& typ, int yr) const;
    // to-do 179: maintenance rising with aircraft age (Aircraft Aging), as data.py
    const Value* aging_settings() const;
    int reference_age(const std::string& typ) const;
    double age_cost_factor(int age, const std::string& typ) const;
    int aircraft_age_years(const std::string& aid, Date date) const;
    double hourly_cost_aged(const std::string& typ, int yr, int age) const;
    bool policies_weigh_age() const;
    bool renew_same_type() const;                                                        // to-do 544                                                     // to-do 544
    double age_saving(const std::string& typ, int yr, int age, double fly) const;      // to-do 544
    double departure_cost(const std::string& typ, int yr) const;             // through the airport seam
    double classic_departure_cost(const std::string& typ, int yr) const;
    double mail_pay(double miles, int yr) const;      // to-do 469: data.mail_pay
    V3 variable_costs(int yr) const;
    double useful_life(const std::string& typ) const;
    double aircraft_sale_value(const Value& a) const;                        // through the bank seam
    double classic_aircraft_sale_value(const Value& a) const;
    // federation stage F0: the stand-ins behind the two seams (classic unless the game's Federation settings name another)
    const AirportSeam& airport_seam() const { return *airport_seam_; }
    const BankSeam& bank_seam() const { return *bank_seam_; }
    int64_t grace_months() const { return bank_seam_->grace_months(*this); }
    int64_t classic_grace_months() const;
    double block_hours(const std::string& typ, double miles) const;
    Ops ops_cfg() const;
    double curfew_adjust(double t) const;
    double legs_per_day(double blk) const;
    double fare_cap_factor(int y) const;
    void step_business_cycle();
    const std::vector<std::string>& regions() const;
    const Market& market_params(const std::string& i, const std::string& j, int y, int m);
    std::string airport_label(const std::string& code) const;
    std::string type_announcement_text(const std::string& kind, const std::string& t) const;

    // rights.py, fleet.py
    std::vector<const Value*> rights_of(const std::string& p) const;
    bool rights_held_q(const std::string& p, const std::string& code) const;
    bool rights_effective_q(const std::string& p, const std::string& code) const;
    std::vector<std::string> held_airports(const std::string& p) const;
    std::vector<std::string> effective_airports(const std::string& p) const;
    std::vector<Value*> aircraft_of(const std::string& p);
    std::vector<const Value*> aircraft_of(const std::string& p) const;
    std::vector<const Value*> routes_of(const std::string& p) const;
    int64_t max_fleet(const std::string& p) const;
    void note_idle_cash();
    double cash_available(const std::string& p);
    void set_idle(const std::string& aid, const std::string& note);
    double bump_passengers(const std::string& aid, const std::vector<std::string>& keep, const std::string& why);

    // routes.py, tickets.py
    int leg_count(const Value& r) const;
    std::vector<std::pair<std::string, std::string>> route_leg_pairs(const Value& r) const;
    double route_cycle_days(const Value& r, const std::string& typ) const;
    double spacing_cycle_days(const Value& r, const std::string& typ);
    double spacing_wait_until(const Value& a, double t);
    double operating_fraction() const;
    double operating_add(double t, double days) const;
    void note_departure(const Value& a, double t);
    bool spacing_applies_q(const Value& a) const;
    int64_t weekly_cap(const Value& r) const;                 // 0: no cap
    double timetable_wait_until(const Value& a, double t) const;
    void note_trip_start(const Value& a, double t);
    ConnCfg connections_cfg() const;
    bool circuity_ok(const std::string& o, const std::string& d, double flown) const;
    bool change_planes_q() const;
    std::string nominal_type(const Value& r) const;
    double journey_hours(const std::string& typ, const std::vector<double>& leg_miles) const;
    std::vector<MarketRow> route_markets_from(const Value& r, int k, const std::string* type0) const;
    std::vector<ThroughRow> route_through_markets(const Value& r) const;
    OMap<std::vector<ConnRow>> compute_connections(const std::vector<const Value*>& rs) const;
    const OMap<std::vector<ConnRow>>& airline_connections(const std::string& p);
    bool expected_connection_wait(const std::string& p, const std::string& h, const std::string& d, double& w);
    V3 connection_price(const std::string& p, const std::string& o, const std::string& d);
    V3 through_price(const Value& r, const std::string& o, const std::string& d);

    // pricing.py (the route index and what the settlement asks of it), demand.py
    void invalidate_route_index();
    void route_index();
    double leg_frequency(const Value& r, const std::string& typ) const;
    double timetable_share(const Value& r, double f) const;
    double route_frequency(const std::string& rid);
    // pricing._pair_offers and pair_offers; skip_leg (0-based) of skip_route is left out, and its through tickets
    std::vector<PairOffer> pair_offers_own(const std::string& frm, const std::string& to, const std::string& skip_route = "", int skip_leg = -1);
    std::vector<PairOffer> pair_offers(const std::string& frm, const std::string& to, bool other_airlines = true,
                                       const std::string& skip_route = "", int skip_leg = -1);
    V3 time_cost(const std::string& frm, const std::string& to, double extra, int y, int m);
    double caught(const std::string& p, double f, const std::vector<PairOffer>& others) const;
    V3 pair_bid_price(const std::string& p, const std::string& a, const std::string& b);
    // build 101 (to-dos 496, 499, 500, 502; pricing.py)
    V3 bid_local(const std::string& p, const std::string& a, const std::string& b);
    std::vector<PairOffer> rival_connections(const std::string& o, const std::string& d, const std::string& p);
    bool overflow_q() const;          // to-do 503
    std::vector<PairOffer> own_offer(const std::string& frm, const std::string& to, const std::string& skip_route, int skip_leg);   // to-do 504
    bool network_in_estimates_q() const;
    bool network_load(const std::string& rid, std::vector<V3>& ld, std::vector<V3>& rv);
    V3 path_bid_price(const std::string& p, const std::vector<std::string>& path);
    double own_pair_frequency(const std::string& p, const std::string& a, const std::string& b);
    double conn_frequency(const std::string& p, const std::string& o, const std::string& d);
    double market_frequency(const std::string& p, const std::string& o, const std::string& d);
    V3 own_pair_capacity(const std::string& p, const std::string& a, const std::string& b);
    double wait_weights(double days) const;
    double caught_fraction(double f) const;
    double frequency_weight(double f, double big_f) const;

    // pricing.py: the fare search and the estimates (fares.cpp)
    bool weekly_split = false;               // weekly.on_q(): travellers wait for their own airline's flights (estimates)
    void clear_bid_prices() { bid_cache_ = {}; }
    V3 seats_from_split(const std::string& typ, const Value& split) const;
    int horizon_months(const std::string& p) const;
    FareResult optimize_route_all(const std::string& rid);
    void apply_optimized_prices(const std::string& rid);
    std::vector<ConnMarket> connection_markets(const std::string& p);
    void optimize_connection_prices(const std::string& p, const std::string* rid = nullptr);
    void optimize_all_routes(const std::string& p);
    void run_scheduled_optimization(int mi);
    std::vector<double> fare_tries() const;
    std::vector<V3> demand_fares(const Value& r, const std::string& typ, const V3& seats, int n, const std::map<std::string, int>& others);
    Projection estimate_fares(const Value& r, const std::string& typ, int n, const std::map<std::string, int>& others, const Value* split = nullptr);
    std::map<std::string, int> pairs_but(const std::string& rid) const;
    Projection project(const Value& r, const int* n = nullptr, const std::string* typ = nullptr, bool connecting = true, const Value* split = nullptr);
    Projection project_core(const Value& r, const int* n, const std::string* typ, const Value* split, std::vector<V3>& rem, double& fr, std::string& typ_out);
    bool layout_studies_on(const std::string& p) const;
    int auto_layout_studies();
    Projection project_route(const std::string& rid, const int* n = nullptr, const std::string* typ = nullptr, const Value* split = nullptr);
    Projection project_new_stops(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, int n,
                                 const std::map<std::string, int>& others, const Value* split = nullptr);
    Projection project_route_priced(const std::string& rid, int n, const std::string& typ, const std::map<std::string, int>* others = nullptr);
    Projection project_route_optimized(const std::string& rid);
    bool best_count_priced(const std::string& rid, const std::string& typ, int max_n, int& n, double& profit);
    bool connecting_in_estimates_q() const;
    void add_connecting(const Value& r, const std::string& typ, double fr, std::vector<V3>& rem, Projection& out);
    std::vector<std::string> route_types(const Value& r) const;
    bool can_fly_route(const Value& r, const std::string& t) const;
    bool best_type_for_route(const std::string& rid, bool priced, const std::vector<std::string>* among, std::string& typ, double& profit);
    OMap<Advice> route_aircraft_advice(const std::string& p, int max_n = 40, bool priced = false, const std::string* only_type = nullptr);
    void route_seats_type(const Value& r, std::string& typ, V3& seats, int& n) const;


    // step 4: actions.py and its boxes (actions.cpp, actions2.cpp), the policies' day (policy.cpp)
    bool policy_ordering = false;            // fleet.POLICY_ORDERING: while the day's policy orders run
    int advice_paid = 0;                     // advice.PAID: inside a route study the airline paid for
    bool human_q(const std::string& p) const;
    bool computer_q(const std::string& p) const;
    std::string queue_action(const std::string& p, const std::string& action, Value args);
    std::vector<const Value*> queued_actions(const std::string& p, const std::string& action) const;
    std::string cancel_queued_action(const std::string& qid);
    void process_queue();
    void execute_queued(Value& act);
    bool owns_aircraft_q(const std::string& p, const std::string& aid) const;
    bool route_owned_q(const std::string& p, const std::string& rid) const;
    std::vector<const Value*> orders_of(const std::string& p) const;
    std::string create_aircraft(const std::string& p, const std::string& typ, const Value& split, Date date, const std::string& location,
                                const std::string& tag);
    std::set<std::string> trade_ins(const std::string& p) const;
    int64_t fleet_count(const std::string& p) const;
    bool fleet_full_q(const std::string& p) const;
    bool trade_in_ok(const std::string& p, const std::string& t) const;
    double lead_months(const std::string& typ) const;
    double monthly_production(const std::string& typ) const;
    int delivery_month(const std::string& typ) const;
    int estimated_delivery_month(const std::string& typ) const;
    bool after_game_end_q(const std::string& typ) const;
    double committed_cash(const std::string& p) const;
    double cash_free(const std::string& p) const;
    double tax_held(const std::string& p);
    Date tax_next_payment_date() const;
    std::string tax_held_text(const std::string& p);
    std::string short_of_cash(const std::string& p, double price);
    bool advice_on() const;
    double advice_num(const char* k, double dflt) const;
    double income_power() const;
    double market_size(const std::string& code, double t) const;
    void ranking_market(const std::string& i, const std::string& j, int y, int m, V3& A, V3& Pref, double& dist);
    double ai_route_profit(const std::string& a, const std::string& b, const std::string& typ, const V3& seats, double others,
                           const std::vector<std::string>& via);
    std::map<std::string, int> ai_pair_counts() const;
    double projected_airline_month(const std::string& p);
    double best_new_aircraft_profit(const std::string& p, const std::string& typ, std::string& pair);
    std::string order_warning(const std::string& p, const std::string& typ);
    std::string route_text(const std::string& p, const std::string& rid) const;
    const Value* route_or_pending(const std::string& p, const std::string& rid) const;
    bool order_route_problem(const std::string& p, const std::string& typ, const std::string& rid, std::string& prob) const;
    std::string set_order_route(const std::string& p, const std::string& oid, const std::string& rid);
    std::string buy_aircraft(const std::string& p, const std::string& typ, const Value* split = nullptr, const std::string& tag = "",
                             const std::string& trade_in = "", const std::string& route = "");
    void do_buy_aircraft(const std::string& p, const std::string& typ, const Value& split, const std::string& tag, const std::string& trade_in,
                         const std::string& route, const Value* seq);
    double order_cancel_value(const std::string& oid) const;
    std::string cancel_order(const std::string& p, const std::string& oid);
    void do_cancel_order(const std::string& p, const std::string& oid);
    void deliver_orders(int mi);
    void join_on_delivery(const std::string& p, const std::string& aid, const std::string& rid);
    void note_layout(const std::string& p, const std::string& aid);
    std::string set_default_split(const std::string& p, const Value& split);
    std::string aircraft_action_check(const std::string& p, const std::string& aid) const;
    std::string sale_when_text(const std::string& aid) const;
    std::string sell_aircraft(const std::string& p, const std::string& aid);
    std::string refit_aircraft(const std::string& p, const std::string& aid, const Value& split);
    std::string assign_route(const std::string& p, const std::string& aid, const std::string& rid, const std::string& via);
    std::string unassign_route(const std::string& p, const std::string& aid);
    void execute_aircraft_action(const Value& act, double t);
    double book_value(const Value& a) const;
    // usedmarket.py (build 89, to-do 472) and auctions.close_airline (to-do 473)
    bool used_on_q() const;
    int used_months() const;
    bool list_sold(const Value& a, double price, const char* how);
    void expire_used(int mi);
    std::string used_age_text(const Value& x) const;
    std::string buy_used(const std::string& p, const std::string& uid);
    void do_buy_used(const std::string& p, const std::string& uid);
    bool cheapest_new(double& price) const;
    std::string used_why(const std::string& p, double room) const;
    bool close_idle_on_q() const;
    int close_idle_months() const;
    bool stopped_q(const std::string& p, int mi) const;
    void check_stopped_airlines(int mi);
    void leave_game(const std::string& p, const char* how);
    void close_airline(const std::string& p, int n);
    std::string gone_word(const std::string& p) const;
    void tax_span(const Value& a, int& m0, double& n) const;
    void do_sell_aircraft(const std::string& p, const std::string& aid);
    void do_refit(const std::string& p, const std::string& aid, const Value& split, double t);
    void finish_refit(const std::string& aid);
    std::vector<std::string> route_ahead(const Value& r, int k) const;
    std::string aircraft_at(const Value& a) const;
    std::vector<std::string> joinable_airports(const Value& a) const;
    void switch_route(const std::string& aid, const std::string& rid, double t);
    void on_landing(const std::string& aid, double t);
    std::string route_label(const std::string& rid) const;
    void do_assign_route(const std::string& p, const std::string& aid, const std::string& rid, double t, const std::string& via);
    void hold_until_landing(const Value& act);
    void apply_pending_actions(const std::string& aid, double t);
    bool ferry_join(const std::string& p, const std::string& typ, const std::string& frm, const std::vector<std::string>& stops,
                    std::string& where, std::vector<std::string>& path, double& cost);
    std::string assign_by_hand(const std::string& p, const std::string& aid, const std::string& rid);
    bool route_problems(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, bool check_rights, std::string& prob) const;
    bool route_name_taken_q(const std::string& p, const std::string& name, const std::string& except_route) const;
    std::string name_taken_text(const std::string& p, const std::string& nm, const std::string& except_route) const;
    std::string unique_route_name(const std::string& p, const std::string& base) const;
    std::string set_route_spacing(const std::string& p, const std::string& rid, bool on);
    std::string timetable_text(const Value& r) const;
    double natural_trips_a_week(const Value& r);
    double choose_timetable(const std::string& rid);
    void auto_timetables();
    std::string set_route_timetable(const std::string& p, const std::string& rid, const Value& value);
    std::string set_route_express(const std::string& p, const std::string& rid, bool on);
    std::string rename_route(const std::string& p, const std::string& rid, const std::string& name);
    std::string queue_create_route(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, const std::string& name,
                                   bool reposition, bool express, const Value* prices, const std::string& why, std::string& rid);
    std::string create_route(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, const std::string& name);
    bool valid_prices_q(const Value& r, const Value& prices) const;
    bool valid_through_prices_q(const Value& r, const Value& tp) const;
    void do_create_route(const std::string& p, const Value& args);
    std::string orders_for_text(const std::string& p, const std::string& rid) const;
    std::string delete_route(const std::string& p, const std::string& rid);
    void do_delete_route(const std::string& p, const std::string& rid);
    std::string set_route_prices(const std::string& p, const std::string& rid, const Value& prices, const Value* through);
    std::string optimize_route_prices(const std::string& p, const std::string& rid);
    std::string optimize_all_now(const std::string& p);
    std::string set_optimization_schedule(const std::string& p, const Value& months);
    void do_schedule(const std::string& p, const Value& k);
    void do_set_prices(const std::string& p, const Value& args);
    double landing_rights_price(const std::string& code, int yr = 0) const;  // through the airport seam, as the two below
    int rights_delay_months(Date date) const;
    double classic_landing_rights_price(const std::string& code, int yr = 0) const;
    int classic_rights_delay_months(Date date) const;
    int64_t classic_airport_slots(const std::string& code) const;
    const Value* rights_record(const std::string& p, const std::string& code) const;
    int64_t slots_used(const std::string& code) const;
    int64_t airport_slots(const std::string& code) const;
    bool purchasable_q(const std::string& p, const std::string& code) const;
    bool bought_rights_this_month_q(const std::string& p) const;
    bool draft_day_q() const;
    std::vector<std::string> draft_order(int mi) const;
    std::string draft_order_text() const;
    const Value* lock_selection() const;
    void clear_selection(const std::string* p);
    std::string first_pick(const std::string& p) const;
    std::string second_pick(const std::string& p) const;
    bool second_choice_open_q(const std::string& p) const;
    std::string buy_second_choice(const std::string& p, const std::string& code);
    std::string buy_landing_rights(const std::string& p, const std::string& code, bool second = false);
    void note_rights_lost(const std::string& p, const std::string& code, const std::string& why);
    std::string grant_rights(const std::string& p, const std::string& code, const Value& price, Date purchased, Date effective);
    void do_buy_rights(const std::string& p, const std::string& code);
    std::string sell_landing_slot(const std::string& p, const std::string& code);
    std::vector<std::string> eligible_bidders(const std::string& aid) const;
    std::string place_bid(const std::string& p, const std::string& aid, double amount);
    std::string pass_auction(const std::string& p, const std::string& aid);
    void do_sell_slot(const std::string& p, const std::string& code);
    void do_bid(const std::string& p, const std::string& aid, double amount);
    void do_pass(const std::string& p, const std::string& aid);
    void note_order_rivals(const std::string& p);
    void tidy_ferries(const std::string& p);
    void tidy_retired(const std::string& p);
    void analysis_note_closed(const std::string& rid);
    std::string policy_mode(const std::string& p, const std::string& key) const;
    bool rights_orders_on(const std::string& p) const;
    void rights_draft_turn(const std::string& p);
    Array& suggestions(const std::string& p);
    void drop_suggestion(const std::string& p, const std::string& key);
    void reprice_on_change(const std::string& p);
    void policy_spacing(const std::string& p);
    void daily_tick();
    void turn_tick();
    // policy.py, routeplan.py, policyrights.py, policyfleet.py (policy*.cpp)
    void policy_read_settings(const std::string& key, const std::vector<std::string>& words, Value& into) const;
    void policy_apply_line(Value& polv, const std::string& s) const;
    std::vector<std::string> territory_names() const;
    std::string aircraft_role(const std::string& t) const;
    void role_counts(const std::string& p, int64_t& shortn, int64_t& longn) const;
    void policy_changed();
    Value policy_base(const std::string& p) const;
    const Value& policy_of(const std::string& p) const;
    const Value& policy_settings(const std::string& p, const std::string& key) const;
    const Value& policy_order(const std::string& p, const std::string& key) const;
    void choose_branches(const std::string& p);
    bool airport_exists_q(const std::string& code) const;
    std::string airport_code_of(const std::string& text) const;
    std::string name_and_code(const std::string& code) const;
    std::vector<std::string> expand_names(const std::vector<std::string>& names, const Value& groups) const;
    std::vector<ListEntry> list_entries(const std::string& text, const Value& groups) const;
    std::string log_decision(const std::string& p, const std::string& order, const std::string& md, const Value& subject0, const std::string& action, const std::string& result, const std::string& reason, const std::vector<std::string>& runners = {});
    void tell(const std::string& p, const std::string& text, const std::string& why);
    bool suggested_q(const std::string& p, const std::string& key);
    void suggest(const std::string& p, const std::string& key, const std::string& order, const std::string& text, Value plan, const std::string& why);
    bool skipped_q(const std::string& p, const std::string& key) const;
    std::set<std::string> queued_aircraft(const std::string& p) const;
    std::vector<std::string> idle_aircraft(const std::string& p) const;
    double ferry_cost(const std::string& typ, const std::string& a, const std::string& b) const;
    bool turn_due(const std::string& p, const std::string& key, int64_t every);
    std::map<std::string, int64_t> flying(const std::string& p, bool blocked) const;
    Tree build_tree(const std::string& p, const std::string& typ, const std::string& frm) const;
    double flight_days(const std::string& typ, const std::vector<std::string>& path) const;
    double line_miles(const std::vector<std::string>& line) const;
    bool line_ok(const std::vector<std::string>& line, double rng, double circ) const;
    using LineTable = std::unordered_map<std::string, std::pair<bool, std::vector<std::string>>>;
    LineTable& line_table(const std::vector<std::string>& nodes, double rng, int max_stops) const;
    bool shortest_line(const std::string& a, const std::string& b, const std::vector<std::string>& nodes, double rng, int max_stops, std::vector<std::string>& out, LineTable* table = nullptr) const;
    bool shortest_line_search(const std::string& a, const std::string& b, const std::vector<std::string>& nodes, double rng, int max_stops, std::vector<std::string>& out) const;
    int shortlist_size() const;
    double pair_score(const std::string& a, const std::string& b);
    std::vector<std::pair<std::string, std::string>> shortlist(const std::vector<std::pair<std::string, std::string>>& pairs, int n,
                                                               const std::string& p = std::string());
    // to-do 484: route studies bought by a policy (advice.studied_pairs, market.route_study, reports.best_new_routes, policy.route_study)
    std::set<std::pair<std::string, std::string>> studied_pairs(const std::string& p) const;
    std::vector<Value> route_studies(const std::string& p) const;
    struct StudyKinds { bool have = false; Date date{}; std::set<std::string> kinds; };
    StudyKinds study_kinds(const std::string& p) const;  // to-do 493
    Value best_new_routes(const std::string& p);
    std::string buy_route_study(const std::string& p);
    void policy_route_study(const std::string& p);
    double ai_pair_value(const std::string& a, const std::string& b);
    PolDay& ensure_day(DayPtr& day, const std::string& p);
    int route_load(const std::string& rid) const;
    int day_route_n(PolDay& day, const std::string& rid);
    double day_project(PolDay& day, const std::string& rid, int n, const std::string* typ);
    double day_passengers(PolDay& day, const std::string& rid, int n, const std::string* typ);
    double day_project_new(PolDay& day, const std::string& x, const std::string& y, const std::string& typ, int n);
    double day_project_stops(PolDay& day, const std::vector<std::string>& stops, const std::string& typ, int n);
    double day_gain(PolDay& day, const std::string& rid, const std::string& typ);
    const Tree& day_tree(PolDay& day, const std::string& typ, const std::string& frm);
    const std::vector<std::pair<std::vector<std::string>, double>>& day_line_candidates(PolDay& day, const std::string& typ, const Value& st);
    void note_dropped_pairs(const std::string& p, const std::string& rid);
    Value* dropped_pairs(const std::string& p);
    std::string dropped_leg(const std::string& p, const std::vector<std::pair<std::string, std::string>>& pairs);
    void note_taken_off(const std::string& p, const std::string& aid, int days, const std::string& by);
    void kept_off(const std::string& p, const std::string& aid, std::string& rid, std::string& text) const;
private:
    struct Readers;
public:
    bool plan_for(const std::string& p, const std::string& aid, PolDay& day, const Value& st, Plan& best_out, std::vector<std::string>& runners, std::string& why, const std::string& loc0 = "", const std::string& exclude = "", Readers* rd = nullptr);
    void day_fill(PolDay& day, std::vector<PolDay::Want>& want, Readers& rd);
    std::string carry_out(const std::string& p, const std::string& aid, Plan& plan, const std::string& loc0 = "");
    std::string plan_text(const std::string& aid, const Plan& plan, const std::string& loc0 = "") const;
    void route_idle(const std::string& p, DayPtr& dayp);
    void commit_plan(PolDay& day, const Plan& plan);
    std::vector<std::string> serve_cities(const std::string& p) const;
    std::vector<std::string> serving(const std::string& p, const std::string& city) const;
    bool route_stops(const std::string& p, const std::string& rid, std::vector<std::string>& stops) const;
    bool hand_made_q(const std::string& p, const std::string& rid) const;
    std::string serve_guard(const std::string& p, const Value& st);
    Value& serve_pauses(const std::string& p);
    bool serve_paused(const std::string& p, const std::string& city);
    std::string kept_in_place(const std::string& p, const std::string& aid);
    bool route_settled_q(const std::string& rid, const Value& st, int dflt) const;
    bool airline_lost(const std::string& p, double& lost) const;
    std::vector<std::vector<std::string>> serve_lines(const std::string& p, const std::string& city, double rng, const std::vector<std::string>& eff, const Value& st);
    bool serve_reaches(const std::string& p, const std::string& city, const std::string& typ, const std::vector<std::string>& eff, const Value& st, PolDay& day);
    bool serve_estimate(const std::string& p, const std::string& city, const std::string& typ, const std::vector<std::string>& eff, const Value& st, PolDay& day, double& best);
    bool serve_plan(const std::string& p, const std::string& city, const Value& st, PolDay& day, std::string& aid_out, Plan& plan_out, std::string& why);
    double route_last_month(const std::string& rid);
    void serve(const std::string& p, DayPtr& dayp);
    std::string trim_pick(const std::string& p, const std::string& rid) const;
    void take_one_off(const std::string& p, const std::string& aid);
    void drop_route(const std::string& p, const std::string& rid, const std::vector<std::string>& only);
    void profit_guard(const std::string& p);
    bool serve_extend(const std::string& p, const std::string& city, PolDay& day, const std::string* aid, const Plan* plan, bool losing);
    std::string move_aircraft(const std::string& p, const std::string& aid, Plan& plan, const std::string& loc);
    void rebalance(const std::string& p, DayPtr& dayp);
    std::string replace_route(const std::string& p, const std::string& rid, const std::vector<std::string>& stops, const std::vector<std::string>* line);
    void improve_routes(const std::string& p, DayPtr& dayp);
    double taste(const std::string& p, const std::string& code) const;
    double cash_floor(const std::string& p);
    double spendable(const std::string& p);
    double free_cash(const std::string& p);
    void policy_ask(const std::string& p, const std::string& text, const std::string& did);
    void log_once(const std::string& p, const std::string& what, const std::string& order, const std::string& md, const std::string& subject, const std::string& text);
    bool usable_if_bought_today(Date& eff) const;
    std::vector<std::string> available_airports(const std::string& p) const;
    Value& rights_state(const std::string& p, int also);
    bool rights_full_q(const std::string& p, const std::string& code) const;
    std::string rights_why_not(const std::string& p, const std::string& code) const;
    bool rights_buy(const std::string& p, const std::string& key, const std::string& code, const std::string& reason, const std::string& subject, const Value* plan, const std::string& md0);
    bool buy_first(const std::string& p);
    bool buy_also(const std::string& p);
    bool buy_list(const std::string& p, const std::string& key, const std::string& md, const Value& st0, int also, const std::string& label);
    std::string done_entry_note(const std::string& p, const std::string& city);
    bool gateways(const std::string& p);
    double type_range(const std::string& t) const;
    double policy_reach(const std::string& p) const;
    std::vector<std::string> affordable_types(const std::string& p, double sp) const;
    double affordable_reach(const std::string& p);
    ReachLegs reach_legs(const std::vector<std::string>& aps, double rng, const std::string& start) const;
    bool reaches_q(const ReachLegs& legs, double rng, const std::string& c) const;
    const std::map<std::string, double>& hub_scores(double rng, double year);
    bool expand_by_range(const std::string& p);
    bool expand_pick(const std::string& p, std::string& code_out, std::string& reason_out);
    bool gas_stop(const std::string& p, const Value& st, const std::vector<std::string>& own0, std::string& code_out, std::string& reason_out);
    void auctions_order(const std::string& p);
    bool mix_on(const std::string& p) const;
    std::set<std::string> banned_roles(const std::string& p) const;
    bool swap_ok(const std::string& p, const std::string& nw) const;
    void mix_tick(const std::string& p);
    std::vector<std::string> mix_roles(const std::string& p);
    void note_purchase(const std::string& p, const std::string& typ);
    std::map<std::string, double> earnings(const std::string& p) const;
    std::map<std::string, double> feed_values(const std::string& p);
    std::map<std::string, double> aircraft_values(const std::string& p);
    std::vector<std::string> sell_down_candidates(const std::string& p, const std::string& role, const std::map<std::string, double>& value, const std::vector<std::string>& skip);
    std::string order_mix(const std::string& p, const std::string& old, const std::string& t);
    // to-do 486: hand down (policyfleet.hand_down and its helpers; fleet._handed)
    void handed(const std::string& p, std::set<std::string>& donors, std::set<std::string>& sells) const;
    void apply_handed(const std::string& p, std::set<std::string>& olds) const;
    std::string hand_down(const std::string& p, const std::string& order, const std::string& t, const std::string& sell, const std::string& route);
    std::string hand_down_at_delivery(const std::string& p, const std::string& aid);
    void tidy_hand_downs(const std::string& p);
    std::string mix_take_route(const std::string& p, const std::string& new_id, const std::string& old_id);
    void mix_deliveries(const std::string& p);
    std::vector<std::string> airports_by_delivery(const std::string& p, const std::string& typ) const;
    Somewhere gain_somewhere(const std::string& p, const std::string& typ, PolDay& day, int age = 0);
    double day_flying(PolDay& day, const std::string& key) const;                      // to-do 544
    double day_gain_fly(PolDay& day, const std::string& rid, const std::string& typ);
    void commit_spot(PolDay& day, const Spot& spot);
    void reserve_orders(const std::string& p, PolDay& day);
    int wait_months(const std::string& t) const;
    double choice_score(const Value& st, double g, double price, const std::string& t, double pb) const;
    std::vector<Choice> choose(const std::string& p, PolDay* day, const std::string& role, const double* room);
    std::string choose_text(const std::string& p, const std::vector<Choice>& c) const;
    void spend(const std::string& p, DayPtr& dayp, bool turn);
    SaveReach save_reach(const std::string& p, double need, const double* room);
    std::string no_type_text(const std::string& p, PolDay* day, const double* room, const std::string& cash_why, const std::string& role);
    FleetPick pick_purchase(const std::string& p, PolDay* day, const std::string& md, double room);
    void trade_to_mix(const std::string& p, PolDay& day);
    void trade_weakest(const std::string& p, PolDay& day, const std::string& md);
    std::map<std::string, std::pair<double, double>> month_aircraft(const std::string& p, int mi, bool connecting);
    void losing_streak(const std::string& p, const Value& a, const Value& st, TrimFeeds& feeds, int& k, bool& has_last, double& last);
    std::set<std::string> trim_busy(const std::string& p);
    bool left_alone(const std::string& p, const std::string& aid, const std::string& md, int k, double last);
    void trim_unflag(const std::string& p);
    void trim_delete_empty(const std::string& p, const Value& st, const std::string& md);
    void propose_trim(const std::string& p, const std::string& aid, const std::string& what, const std::string& rid, const std::string& text, const std::string& why);
    std::string trim_do(const std::string& p, const std::string& aid, const std::string& what, const std::string& rid);
    void trim_aircraft(const std::string& p, const Value& st, const std::string& md);
    void trim_losers(const std::string& p, bool turn);
    bool replace_failed_q(const std::string& p, const Value& a);
    std::string order_replacement(const std::string& p, const std::string& old, const std::string& t, const std::string& rid, bool age);
    void replace_aged(const std::string& p, DayPtr& dayp, const std::string& md);
    void close_routes(const std::string& p, const Value& st, PolDay& day, int64_t room);
    void replace_order(const std::string& p, DayPtr& dayp);
    void close_deliveries(const std::string& p);
    void right_size_tick(const std::string& p);
    std::string order_hand_replacement(const std::string& p, const std::string& old, const std::string& t, const Value* split, const std::string& route);
    std::string fleet_accept(const std::string& p, const Value& s);
    void replace_not_placed(const std::string& p, const Value& e, const std::string& new_id, const std::string& action, const std::string& result, const std::string& why0, const std::string& who);
    void replacements(const std::string& p, const std::string* only = nullptr);
    void rescue(const std::string& p);
    std::vector<RouteRow> route_summary_report(const std::string& p);
    void hand_replacement_delivered(const std::string& p, const std::string& aid, const std::string& tag, const std::string& route);
    std::string accept_suggestion(const std::string& p, const std::string& sid);
    std::string dismiss_suggestion(const std::string& p, const std::string& sid);
    std::string bring_back(const std::string& p, const std::string& did);
    // one request by name, as a page or a test script makes it: {"call": name, "p": airline, ...}; gives the answer
    std::string request(const Value& call);

    // otherair.py
    Value oa_setting(const char* k) const;
    double oa_num(const char* k, double dflt) const;
    double oa_strength() const;
    bool oa_on_q() const { return oa_strength() > 0; }
    bool oa_regulated_q(int y) const;
    double oa_freeze_year() const;
    double oa_hist_rpm(const std::string& flow, double y) const;
    double oa_seats_per_aircraft(double y) const;
    const std::map<std::string, double>& oa_flow_totals(int y);
    V3 oa_potential(const std::string& i, const std::string& j, int y, int m);
    double oa_market_weight(double y) const;
    double oa_seat_cost(double miles, double y, const std::pair<double, double>* traffic = nullptr);
    std::pair<double, double> oa_pair_traffic(const std::string& i, const std::string& j, int y, int m);
    double oa_real_cost(double miles, int yr, double traffic, double pref);
    const Market& oa_plain(const std::string& i, const std::string& j, int y, int m);
    V3 oa_competitive_fare(const std::string& i, const std::string& j, int y, int m);
    V3 oa_market_seats(const std::string& i, const std::string& j, int y, int m, const V3& fares);
    V3 oa_fare(const std::string& i, const std::string& j, int y, int m, const std::vector<PairOffer>& others);
    bool oa_offer(const std::string& i, const std::string& j, const std::vector<PairOffer>& others, int y, int m, PairOffer& out);
    V3 oa_regulated_race(const std::string& i, const std::string& j, int y, int m, const V3& seats, const V3& pot);
    double share_weight(const std::string& p);
    double worth(const std::string& p, double profit, double revenue);
    double worth(const std::string& p, const Projection& pr) { return worth(p, pr.profit, pr.revenue); }
    V3 oa_follow_sales(const std::string& i, const std::string& j, int y, int m, const V3& seats, double w);
    void oa_record(int mi, const std::string& i, const std::string& j, int c, double x);
    void oa_close_month(int mi);

    // taxes.py, auctions.py, reports.py, analysis.py, coverage.py
    bool taxes_on_q() const;
    double tax_rate(int yr) const;
    Value& tax_record(const std::string& p);
    double tax_paid(const Value& a) const;
    double month_depreciation(const Value& a, int mi) const;
    void depreciate(int mi, const Value& a);
    double month_depreciation_total(const std::string& p, int mi) const;
    void tax_month_end(int m);
    void tax_quarter_payment();
    void tax_annual_return();
    double tax_accrued(const std::string& p);
    double tax_owed(const std::string& p) const;
    void process_auctions();
    void resolve_auction(const std::string& aid);
    std::string open_auction(const std::string& seller, const std::string& code, double original_price);
    bool auctions_on_q() const;      // build 104a (to-do 512): Auction "On" false = no auctions at all
    void free_slots_of_failed(const std::string& p, const std::vector<std::pair<std::string, double>>& rights);
    void check_bankruptcies();
    void declare_bankrupt(const std::string& p);
    Summary month_totals(const std::string& p, int mi) const;
    double net_worth(const std::string& p);
    void record_history(int mi);
    void analysis_record(int mi);
    void fleet_check_day();

    // simulation.py
    void note_stranded();
    bool stranded_q(const Value& a) const;
    bool stranded_text(const std::string& p, std::string& why);
    void landing_rights_draft();
    std::vector<Dep> process_aircraft_day(const std::string& aid, int64_t day);
    int aircraft_step(const std::string& aid, int64_t day, Dep& dep);     // 0: nothing more today, 1: go on, 2: it left (dep)
    double step_time(const std::string& aid, int64_t day) const;
    std::map<std::string, std::vector<Dep>> process_in_time_order(const std::vector<std::string>& ids, int64_t day);
    void land_aircraft(const std::string& aid);
    bool next_leg_hours(const std::string& aid, double& hrs) const;
    bool depart_aircraft(const std::string& aid, double t, Dep& dep);
    void settle_departures(std::vector<Dep>& deps, Date date);
    void settle_round(std::vector<Dep*>& lst, int y, int m, int mi, int dim, double sens);
    void hold_setup(HoldDay& h, std::vector<Dep>& srt);      // to-do 506
    void rebook_turned_away(int y, int m, int mi, double sens);
    void with_connection_offers(Dep& d);
    V3& conn_room(const std::string& owner, const std::string& h, const std::string& dd);
    void add_demand(int mi, const std::string& owner, const std::string& route, const std::string& frm, const std::string& dest,
                    const Offer& m, int c, std::array<double, 6> vals);
    void refund_missed_connection(const Value& x, int mi);
    double wait_factor(const std::string& frm, const std::string& dest, int64_t today) const;
    void expire_rights_lost();
    void note_route_rivals();
    void people_served(const std::string& p, double& people, double& share) const;
    OMap<double> month_feed(const std::string& p, int mi);
    Summary vector_summary(const Value* row) const;
    void month_start(bool first);
    void charge_fixed_costs(int mi);
    void end_game();

    // speed: how long each part of the play took (seconds), for the report
    double secs_fly = 0, secs_settle = 0, secs_rest = 0;

private:
    friend struct FlowWork;
    mutable int64_t pol_epoch_ = 0, pol_cache_epoch_ = -1;
    mutable std::map<std::string, Value> pol_cache_;
    mutable std::deque<Value> pol_live_;
    mutable std::map<std::string, std::string> name_index_;
    std::string route_month_key_; std::map<std::string, double> route_month_;
    std::map<std::pair<int64_t, int64_t>, std::map<std::string, double>> hub_;
    FlowPeriod flow_;
public:
    // the last period Flow mode settled, as text for the Python pages ([0]; [1] the last one of a week or more); kept
    // only when keep_flow_last is on (the library turns it on)
    bool keep_flow_last = false;
    std::string flow_last_[2];
private:
    // the sixteen parts of a save by name, without a search: the name's first letters give its number in STATE_PARTS
    static int part_slot(const char* n) {
        switch (n[0]) {
            case 'c': return n[1] == 'l' ? 1 : (n[2] == 'n' ? 0 : 9);
            case 'p': return 2;
            case 'r': return n[1] == 'i' ? 3 : 5;
            case 'a': return n[1] == 'i' ? 4 : (n[1] == 'u' ? 7 : 15);
            case 'q': return 6;
            case 'e': return 8;
            case 'm': return 10;
            case 'l': return 11;
            case 's': return 12;
            case 'h': return 13;
            default: return 14;
        }
    }
    void bind_parts() const;
    Value& S(const char* name) { if (part_owner_ != this) bind_parts(); return *part_ptr_[part_slot(name)]; }
    const Value& S(const char* name) const { if (part_owner_ != this) bind_parts(); return *part_ptr_[part_slot(name)]; }
    // step 5: the fare search's tries on several threads. While par_ is set the worker threads only read the game.
    std::shared_ptr<Pool> pool_;
    bool par_ = false;
    // to-do 542: estimates shared out over the cores, each thread with its own reader: a copy of the game's remembered
    // tables that reads the game's own parts (routes, aircraft, players...) without copying them. While the readers work
    // the game itself waits, so nothing changes under them; each call writes only its own slot and the caller reads the
    // slots in order, so the answer is the same on any number of cores. A reader is good until the game changes: the
    // caller drops them (Readers::drop) after anything it does to the game.
    struct Readers { struct One { std::thread::id id; std::unique_ptr<Game> g; bool stale = false; };
                     std::mutex m; std::deque<One> list;      // a deque: an entry stays where it is when another is added
                     void drop() { for (One& e : list) e.stale = true; } };     // made again at their next use, keeping their market tables (the same day)
    std::unique_ptr<Game> reader() const;
    void share_out(Readers& rd, int count, const std::function<void(Game&, int)>& f);
    struct Frozen {                                        // the route index checked once and held still for a scope
        Game& g; bool on;
        explicit Frozen(Game& game) : g(game), on(!game.par_) { if (on) { g.route_index(); g.index_.frozen++; } }
        ~Frozen() { if (on) g.index_.frozen--; }
    };
    mutable const Game* part_owner_ = nullptr;
    mutable Value* part_ptr_[16] = {};
    // settings and type speeds read very often, kept with conn_cfg_ (the settings do not change after a game is loaded);
    // filled by the main thread only
    mutable bool hot_have_ = false; mutable double hot_freq_exp_ = 0.0, hot_taxi_ = 0.0;
    mutable std::vector<std::pair<std::string, double>> hot_speed_;
    void hot_fill() const;
    mutable bool conn_cfg_have_ = false;
    mutable ConnCfg conn_cfg_;
    void refuse_unported() const;

    struct Warm { int ym = 0, full_day = 0, win = 0; Projection best; std::string index_key; int64_t epoch = 0; };
    bool warm_check_ = false; Projection warm_kept_; int warm_kept_day_ = 0;
    // to-do 457: pricing.empty_seats_memory: 0 until routes or aircraft change (old saves), 1 the month, 2 the day
    int empty_seats_memory() const {
        const Value* p = get(config(), "Pricing"); const Value* v = p ? get(*p, "EmptySeatsMemory") : nullptr;
        if (!v || v->type() != Value::Str) return 0;
        return v->as_string() == "month" ? 1 : v->as_string() == "day" ? 2 : 0;
    }
    int64_t est_epoch_ = 0;       // goes up whenever an action is done or prices are set: a kept estimate from before is not used
    template <class M> struct NotCopied : M {      // to-do 542: a reader starts with this table empty (an assignment copies it)
        NotCopied() = default; NotCopied(const NotCopied&) : M() {} NotCopied& operator=(const NotCopied& o) { M::operator=(o); return *this; }
        NotCopied(NotCopied&&) = default; NotCopied& operator=(NotCopied&&) = default;
    };
    NotCopied<std::unordered_map<std::string, Warm>> warm_;
    int warm_ym_ = 0;      // the month warm_ holds answers for; a new month empties it (its answers are never used again)
    // to-do 542: a copy of the game (a reader, see reader()) does not copy these; an assignment copies them whole
    struct PartMap : std::map<std::string, Value> {
        PartMap() = default; PartMap(const PartMap&) : std::map<std::string, Value>() {}
        PartMap& operator=(const PartMap& o) { std::map<std::string, Value>::operator=(o); return *this; }
        PartMap(PartMap&&) = default; PartMap& operator=(PartMap&&) = default;
    };
    PartMap parts_, morning_; bool have_morning_ = false;
    std::unordered_map<std::string, Airport> airports_;
    mutable std::vector<int16_t> airport_no_;           // the same airports' numbers (idx), -1 where there is none: no look at the airport itself
    int airport_no(const std::string& code) const {     // the airport's number, or -1 when the code is not three capital letters of an airport
        if (code.size() != 3) return -1;
        const unsigned a = (unsigned char)code[0] - 'A', b = (unsigned char)code[1] - 'A', c = (unsigned char)code[2] - 'A';
        if (a >= 26 || b >= 26 || c >= 26) return -1;
        if (airport_no_.empty()) airport(code);
        return airport_no_.empty() ? -1 : airport_no_[(a * 26 + b) * 26 + c];
    }
    mutable std::vector<const Airport*> airport3_;      // airports with a code of three capital letters, by the code as a number (speed)
    std::vector<std::string> airport_order_;
    std::map<int, double> cpi_, us_income_, fuel_, labor_;      // fuel_, labor_: data/fuel_price.json, labor_cost.json (builds 79, 80)
    std::map<std::string, std::vector<Point>> border_;
    std::map<std::string, std::vector<Point>> border_income_;     // to-do 467: data/border_factors_income.json
    Value catalogue_;                        // data/aircraft.json, a list
    Object types_;                           // the game's own types (data.apply_catalogue), by name, in catalogue order
    mutable std::vector<std::string> regions_;
    mutable size_t line_memo_count_ = 0;
    struct LineMemo : std::unordered_map<std::string, std::unique_ptr<std::unordered_map<std::string, std::pair<bool, std::vector<std::string>>>>> {
        LineMemo() = default; LineMemo(const LineMemo&) : std::unordered_map<std::string, std::unique_ptr<std::unordered_map<std::string, std::pair<bool, std::vector<std::string>>>>>() {} LineMemo& operator=(const LineMemo&) { clear(); return *this; }   // a copy starts empty
        LineMemo(LineMemo&&) = default; LineMemo& operator=(LineMemo&&) = default;
    };
    mutable LineMemo line_memo_;   // shortest_line's answers
    mutable std::vector<double> distance_cache_;      // airport number x airport number; a negative entry is not worked out yet
    NotCopied<std::unordered_map<std::string, Market>> market_cache_;      // a reader keeps its own (Readers)
    std::vector<const Market*> market_fast_; int market_fast_tag_[4] = {0, 0, 0, 0}, market_fast_next_ = 0;     // market_params: the entries of market_cache_ by airport numbers (emptied with it)
    std::unordered_map<std::string, double> cycle_cache_;
    std::string loaded_base_;

    // pricing.py's route index and the caches that live as long as it does
    struct Through { std::string rid; std::vector<int> legs; double extra; };
    mutable struct Index {
        bool have = false; int frozen = 0; std::string key;
        std::unordered_map<std::string, std::vector<std::string>> by_route;                  // route -> types of its working aircraft
        std::unordered_map<std::string, std::vector<V3>> capacity;
        std::unordered_map<std::string, std::vector<std::pair<std::string, int>>> pairs;
        std::unordered_map<std::string, std::vector<Through>> through;
        std::vector<std::string> pair_order, through_order;                                   // the keys in the order they were added
        std::unordered_map<std::string, OMap<std::vector<ConnRow>>> connections;
        std::unordered_map<std::string, double> freq;                                         // pricing._pair_freq_cache
        std::unordered_map<std::string, OMap<std::vector<ConnRow>>> airline_conn;
        std::unordered_map<std::string, std::vector<V3>> free_seats;                          // pricing._free_seats
        struct In { std::string o, rid; int leg; double miles; std::string type; double f; };
        struct On { std::string d, rid; std::vector<int> legs; std::vector<double> miles; double hours, f; };
        struct ConnTables { OMap<std::vector<In>> inbound; OMap<std::vector<On>> onward;
                            std::map<std::pair<std::string, std::string>, std::set<std::pair<std::string, std::string>>> pairs; };
        std::unordered_map<std::string, ConnTables> conn_tables;                              // pricing._conn_tables
        std::unordered_map<std::string, std::string> first_type; bool first_type_built = false, building = false;   // nominal_type's list
    } index_;
    mutable int nominal_year_ = 0; mutable std::string nominal_fallback_;
    const std::string& nominal_fallback() const;
    std::string index_key() const;
    struct { bool have = false; Date date{0, 0, 0}; std::unordered_map<std::string, V3> rows; } bid_cache_;
    // pricing._net_cache: last month's legs as flown and trips by market, per route; the other airlines' connecting sales
    struct NetRows { std::map<std::pair<std::string, std::string>, std::array<double, 6>> load; bool have_own = false;
                     std::vector<std::pair<std::array<std::string, 3>, V3>> own; };
    struct ConnSale { std::string airline; V3 sold; std::vector<std::string> rids; };
    struct NetCache { bool have = false; int mi = 0; std::unordered_map<std::string, NetRows> rows;
                      bool chave = false; int cmi = 0; std::map<std::pair<std::string, std::string>, std::vector<ConnSale>> conn; } net_cache_;
    void net_rows_fill();

    // otherair.py's tables and caches
    struct { std::map<int, double> us, nonus, pax_world, pax_us, pax_nonus, seats; std::map<std::string, std::pair<double, double>> flows;
             int y0 = 0, y1 = 0; } hist_;
    std::map<int, std::map<std::string, double>> oa_years_;
    std::unordered_map<std::string, V3> oa_pairs_;
    std::unordered_map<std::string, Market> oa_plain_;
    std::map<std::pair<int64_t, int64_t>, double> oa_cost_;
    std::map<std::array<int64_t, 4>, double> oa_real_cost_;

    // during the settlement of a day (simulation.py's module variables)
    Object transfers_;                                           // "owner|hub" -> waiting passengers
    HoldDay* hold_ = nullptr;                                    // to-do 506: the day's seat ledger while a day is settled with held onward seats
    OMap<V3> conn_room_;
    std::map<std::pair<std::string, std::string>, double> wait_;
    bool checked_ = false, shuffled_ = false;
    const AirportSeam* airport_seam_ = &classic_airports();
    const BankSeam* bank_seam_ = &classic_bank();
    std::map<std::pair<std::string, std::string>, int> counts_;
    std::map<std::tuple<std::string, std::string, int>, double> spill_;
    struct Nonstop { Dep* dep; V3 prices; const Offer* m; V3 free; };
    std::map<std::pair<std::string, std::string>, std::vector<Nonstop>> nonstop_;
};

std::vector<double> share_travellers(double a, double pref, double sens, const std::vector<Group>& groups);
std::vector<std::array<double, 6>> demand_split(double a, double pref, double sens, const std::vector<Group>& groups,
                                                const std::vector<double>& loads, const std::vector<std::string>& owners);
double last_sale_year(const Value& type);
Date date_of(const Value& v);
Value date_value(Date d);
double interp_log(const std::vector<Point>& pts, double t);
double ratio_at(const std::vector<Point>& pts, double t);
std::string flow_of(const std::string& ri, const std::string& rj);
std::string read_file(const std::string& path);
bool file_exists(const std::string& path);

}  // namespace asim
