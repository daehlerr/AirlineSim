// AirlineSim C++ engine (to-do 452), step 4. actions.cpp: everything an airline can do (airlinesim/actions.py and its
// boxes fleet.py, rights.py, routes.py, with the parts of auctions.py, ai.py, advice.py and routeplan.py they call).
// A request is checked and queued; the queue is carried out at the end of the day; an action for an aircraft in the air
// waits until it lands. Every request gives the answer Python gives, word for word.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <queue>
#include <set>

namespace asim {

static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
static std::string reject(const std::string& msg) { return "Rejected: " + msg; }
static bool starts_with(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
static const std::string& arg_s(const Value& q, const char* k) { return str(at(q, "Args"), k); }
static std::string opt_s(const Value& obj, const char* k) {
    const Value* v = get(obj, k);
    return v && v->type() == Value::Str ? v->as_string() : std::string();
}
static std::string date_text(const Value& d) {
    const Array& a = d.as_array();
    if (a.size() == 2) return date_string((int)a[0].as_int(), (int)a[1].as_int());
    return date_string((int)a[0].as_int(), (int)a[1].as_int(), (int)a[2].as_int());
}
static std::string wl_list(const Value& v) {                       // "{" + ", ".join(str(x) for x in v) + "}"
    std::string out = "{";
    const Array& a = v.as_array();
    for (size_t i = 0; i < a.size(); i++) {
        if (i) out += ", ";
        out += a[i].type() == Value::Float ? float_repr(a[i].as_double()) : std::to_string(a[i].as_int());
    }
    return out + "}";
}
static std::string dash(const std::vector<std::string>& v) { return join(v, "-"); }
static std::vector<std::string> strings_of(const Value& v) {
    std::vector<std::string> out;
    for (const Value& x : v.as_array()) out.push_back(x.as_string());
    return out;
}
static bool in(const std::vector<std::string>& v, const std::string& x) { return std::find(v.begin(), v.end(), x) != v.end(); }

// util.time_string: fractional day -> "dd Mon yyyy hh:mm"
std::string time_string(double t) {
    double d = std::floor(t);
    int64_t h = py_round_int(24 * (t - d) * 60);
    Date dt = civil_from_days((int64_t)d + floordiv(h, 1440));
    return date_string(dt.y, dt.m, dt.d) + fmt(" %02d:%02d", (int)(floormod(h, 1440) / 60), (int)(h % 60));
}

bool Game::human_q(const std::string& p) const { return active_player_q(p) && str(at(S("players"), p), "Type") == "Human"; }
bool Game::computer_q(const std::string& p) const { return active_player_q(p) && str(at(S("players"), p), "Type") == "Computer"; }

// ===================================================================== the queue (actions.py)
std::string Game::queue_action(const std::string& p, const std::string& action, Value args) {
    std::string qid = next_id("Queue", "Q");
    Object q;
    q["Id"] = Value(qid); q["Player"] = Value(p); q["Action"] = Value(action); q["Args"] = std::move(args);
    q["Day"] = Value(cur_day()); q["Seq"] = Value(inum(S("counters"), "Queue"));
    S("queue").as_array().push_back(Value(std::move(q)));
    return qid;
}
std::vector<const Value*> Game::queued_actions(const std::string& p, const std::string& action) const {
    std::vector<const Value*> out;
    for (const Value& q : S("queue").as_array()) if (str(q, "Player") == p && str(q, "Action") == action) out.push_back(&q);
    return out;
}
std::string Game::cancel_queued_action(const std::string& qid) {
    Array& q = S("queue").as_array();
    size_t n = q.size();
    q.erase(std::remove_if(q.begin(), q.end(), [&](const Value& x) { return str(x, "Id") == qid; }), q.end());
    return q.size() < n ? "Cancelled " + qid : reject("no such queued action " + qid);
}
static bool aircraft_action_q(const std::string& a) { return a == "SellAircraft" || a == "Refit" || a == "AssignRoute" || a == "UnassignRoute"; }

void Game::process_queue() {
    Array q = std::move(S("queue").as_array());
    S("queue").as_array().clear();
    std::stable_sort(q.begin(), q.end(), [](const Value& a, const Value& b) { return inum(a, "Seq") < inum(b, "Seq"); });
    for (Value& act : q) execute_queued(act);
}

void Game::execute_queued(Value& act) {
    est_epoch_++;            // to-do 455: an action done may change what a kept route estimate rests on
    const std::string p = str(act, "Player"), a = str(act, "Action");
    const Value& args = at(act, "Args");
    if (!active_player_q(p) && a != "Schedule") return;
    if (aircraft_action_q(a)) {
        const std::string aid = str(args, "Aircraft");
        const Value* ac = get(S("aircraft"), aid);
        if (ac && str(*ac, "Status") == "Flying") hold_until_landing(act);
        else execute_aircraft_action(act, (double)(cur_day() + 1));
        return;
    }
    if (a == "BuyRights") do_buy_rights(p, str(args, "Airport"));
    else if (a == "BuyAircraft") {
        const Value* seq = get(act, "Seq");
        do_buy_aircraft(p, str(args, "Type"), at(args, "Split"), opt_s(args, "Tag"), opt_s(args, "TradeIn"), opt_s(args, "Route"), seq);
    }
    else if (a == "BuyUsed") do_buy_used(p, str(args, "Used"));
    else if (a == "CancelOrder") do_cancel_order(p, str(args, "Order"));
    else if (a == "CreateRoute") do_create_route(p, args);
    else if (a == "DeleteRoute") do_delete_route(p, str(args, "Route"));
    else if (a == "SetPrices") do_set_prices(p, args);
    else if (a == "SetConnPrices") throw NotPorted("connecting fares set by hand (SetConnPrices)");
    else if (a == "OptimizeRoute") {
        const std::string rid = str(args, "Route");
        if (route_owned_q(p, rid)) {
            apply_optimized_prices(rid);
            optimize_connection_prices(p, &rid);
            log_message(p, "Prices optimized on route " + rid + ".");
        }
    }
    else if (a == "OptimizeAll") { optimize_all_routes(p); log_message(p, "Prices optimized on all routes of " + player_name(p) + "."); }
    else if (a == "Schedule") do_schedule(p, at(args, "Months"));
    else if (a == "SellSlot") do_sell_slot(p, str(args, "Airport"));
    else if (a == "Bid") do_bid(p, str(args, "Auction"), num(args, "Amount"));
    else if (a == "Pass") do_pass(p, str(args, "Auction"));
    else log_message(p, "Unknown action " + a);
}

// ===================================================================== fleet.py
bool Game::owns_aircraft_q(const std::string& p, const std::string& aid) const {
    const Value* a = get(S("aircraft"), aid);
    return a && str(*a, "Owner") == p;
}
bool Game::route_owned_q(const std::string& p, const std::string& rid) const {
    const Value* r = get(S("routes"), rid);
    return r && str(*r, "Owner") == p;
}
std::vector<const Value*> Game::orders_of(const std::string& p) const {
    std::vector<const Value*> out;
    for (const auto& e : S("orders").as_object()) if (str(e.second, "Player") == p) out.push_back(&e.second);
    return out;
}

std::string Game::create_aircraft(const std::string& p, const std::string& typ, const Value& split, Date date, const std::string& location,
                                  const std::string& tag) {
    std::string aid = next_id("Aircraft", "AC");
    V3 s = seats_from_split(typ, split);
    bool ints = at(aircraft_type(typ), "Capacity").type() == Value::Int;
    for (const Value& x : split.as_array()) if (x.type() != Value::Int) ints = false;
    auto sv = [&](double x) { return ints ? Value((int64_t)x) : Value(x); };
    Object a;
    a["Id"] = Value(aid); a["Owner"] = Value(p); a["Type"] = Value(typ); a["Split"] = split;
    a["Seats"] = Value(Array{sv(s[0]), sv(s[1]), sv(s[2])});
    a["Purchased"] = date_value(date.y, date.m, date.d); a["Location"] = Value(location);
    a["Status"] = Value("Idle"); a["Route"] = Value(""); a["Pos"] = Value(0); a["From"] = Value(location); a["To"] = Value(location);
    a["DepartTime"] = Value(0.0); a["ArriveTime"] = Value(0.0); a["ReadyTime"] = Value((double)days_from_civil(date));
    a["RefitUntil"] = Value(0); a["Pending"] = Value(Array()); a["Note"] = Value("");
    a["BlockDay"] = Value((int64_t)-1000000000); a["BlockToday"] = Value(0.0); a["NextRoute"] = Value(""); a["StopAt"] = Value("");
    if (!tag.empty()) a["Tag"] = Value(tag);
    S("aircraft").as_object()[aid] = Value(std::move(a));
    return aid;
}

// fleet._handed, then only the aircraft the airline owns
void Game::handed(const std::string& p, std::set<std::string>& donors, std::set<std::string>& sells) const {
    const Value* pl = get(S("players"), p);
    const Value* hd = pl ? get(*pl, "PolicyHandDown") : nullptr;
    if (!truthy(hd)) return;
    for (const Value& e : hd->as_array()) { donors.insert(str(e, "Donor")); std::string s = opt_s(e, "Sell"); if (!s.empty()) sells.insert(s); }
}
void Game::apply_handed(const std::string& p, std::set<std::string>& olds) const {
    std::set<std::string> donors, sells;
    handed(p, donors, sells);
    for (const std::string& d : donors) olds.erase(d);
    for (const std::string& s : sells) olds.insert(s);
    for (auto it = olds.begin(); it != olds.end();) { if (it->empty() || !owns_aircraft_q(p, *it)) it = olds.erase(it); else ++it; }
}
std::set<std::string> Game::trade_ins(const std::string& p) const {
    std::set<std::string> out;
    for (const Value* o : orders_of(p)) { std::string t = opt_s(*o, "TradeIn"); if (!t.empty()) out.insert(t); }
    for (const Value* q : queued_actions(p, "BuyAircraft")) { std::string t = opt_s(at(*q, "Args"), "TradeIn"); if (!t.empty()) out.insert(t); }
    apply_handed(p, out);
    return out;
}
int64_t Game::fleet_count(const std::string& p) const {
    return (int64_t)aircraft_of(p).size() + (int64_t)orders_of(p).size() + (int64_t)queued_actions(p, "BuyAircraft").size() +
           (int64_t)queued_actions(p, "BuyUsed").size() - (int64_t)trade_ins(p).size();
}
bool Game::fleet_full_q(const std::string& p) const { return fleet_count(p) >= max_fleet(p); }
bool Game::trade_in_ok(const std::string& p, const std::string& t) const { return !t.empty() && owns_aircraft_q(p, t) && !trade_ins(p).count(t); }

double Game::lead_months(const std::string& typ) const { const Value* v = get(aircraft_type(typ), "LeadMonths"); return v ? v->as_double() : 0.0; }
double Game::monthly_production(const std::string& typ) const {
    const Value* v = get(aircraft_type(typ), "MonthlyProduction");
    return v ? v->as_double() : INFINITY;
}
int Game::delivery_month(const std::string& typ) const {
    int k = cur_month_index() + (int)std::max(1.0, lead_months(typ));
    double cap = monthly_production(typ);
    for (;;) {
        int n = 0;
        for (const auto& e : S("orders").as_object()) if (str(e.second, "Type") == typ && inum(e.second, "Delivery") == k) n++;
        if (n < cap) return k;
        k++;
    }
}
int Game::estimated_delivery_month(const std::string& typ) const {
    double ahead = 0;
    for (const Value& q : S("queue").as_array()) if (str(q, "Action") == "BuyAircraft" && opt_s(at(q, "Args"), "Type") == typ) ahead += 1;
    int k = cur_month_index() + (int)std::max(1.0, lead_months(typ));
    double cap = monthly_production(typ);
    for (;;) {
        int n = 0;
        for (const auto& e : S("orders").as_object()) if (str(e.second, "Type") == typ && inum(e.second, "Delivery") == k) n++;
        double free = cap - n;
        if (free > ahead) return k;
        ahead -= std::max(0.0, free);
        k++;
    }
}
bool Game::after_game_end_q(const std::string& typ) const {
    const Value* e = get(config(), "EndDate");
    if (!truthy(e)) return false;
    return estimated_delivery_month(typ) > month_index(date_of(*e));
}

double Game::committed_cash(const std::string& p) const {
    double tot = 0.0;
    int yr = cur_date().y;
    const Array& queue = S("queue").as_array();
    for (const Value& q : queue) {
        if (str(q, "Player") != p) continue;
        const std::string& a = str(q, "Action");
        const Value& args = at(q, "Args");
        if (a == "BuyAircraft") tot += aircraft_price(str(args, "Type"), yr);
        else if (a == "BuyRights" && truthy(get(args, "Backup"))) {
            const std::string* first = nullptr;
            for (const Value& x : queue)
                if (str(x, "Player") == p && str(x, "Action") == "BuyRights" && !truthy(get(at(x, "Args"), "Backup"))) { first = &str(at(x, "Args"), "Airport"); break; }
            tot += std::max(0.0, landing_rights_price(str(args, "Airport")) - (first ? landing_rights_price(*first) : 0.0));
        }
        else if (a == "BuyRights") tot += landing_rights_price(str(args, "Airport"));
        else if (a == "Refit" && has(S("aircraft"), str(args, "Aircraft")))
            tot += cfgd("Aircraft", "RefitCostFraction") * aircraft_price(str(at(S("aircraft"), str(args, "Aircraft")), "Type"), yr);
    }
    return tot;
}
double Game::cash_free(const std::string& p) const { return num(at(S("players"), p), "Cash") - committed_cash(p); }

Date Game::tax_next_payment_date() const {
    // taxes.next_payment_date: the 15th of the next quarter month (or of this month, before the 15th)
    Date d = cur_date();
    int y = d.y, m = d.m;
    for (int k = 0; k < 13; k++) {
        bool quarter = (m % 3) == 1;
        if (quarter && !(k == 0 && d.d > 15)) return Date{y, m, 15};
        add_months(y, m, 1);
    }
    return Date{y, m, 15};
}
std::string Game::tax_held_text(const std::string& p) {
    double held = tax_held(p);
    if (held < 0.005) return "";
    double owed = tax_owed(p);
    double acc = held - owed;
    std::vector<std::string> parts;
    if (owed >= 0.005) { Date n = tax_next_payment_date(); parts.push_back(fmt_money(owed) + " owed, paid on " + date_string(n.y, n.m, n.d)); }
    if (acc >= 0.005) parts.push_back(fmt_money(acc) + " building up on this month's income");
    return "income tax kept back " + fmt_money(held) + " (" + join(parts, "; ") + ")";
}
std::string Game::short_of_cash(const std::string& p, double price) {
    double free = cash_available(p);
    if (free >= price) return "";
    double queued = committed_cash(p);
    std::string tax = tax_held_text(p);
    if (queued > 0 || !tax.empty()) {
        std::vector<std::string> parts;
        if (queued > 0) parts.push_back("today's queued purchases (" + fmt_money(queued) + ")");
        if (!tax.empty()) parts.push_back(tax);
        return reject("not enough cash: " + fmt_money(price) + " needed, " + fmt_money(std::max(0.0, free)) + " available after " +
                      join(parts, " and ") + ". Wait for revenue, sell an aircraft, or choose something cheaper");
    }
    return reject("not enough cash (" + fmt_money(price) + " needed): sell an aircraft, wait for revenue, or choose a cheaper type");
}

// ---------- ai.py, advice.py: the quick estimate ----------
bool Game::advice_on() const {
    const Value* ra = get(config(), "RouteAdvice");
    if (!ra) return true;
    if (ra->type() != Value::Obj) return true;
    const Value* on = get(*ra, "On");
    return on ? truthy(*on) : true;
}
double Game::advice_num(const char* k, double dflt) const {
    const Value* ra = get(config(), "RouteAdvice");
    if (ra && ra->type() == Value::Obj) if (const Value* v = get(*ra, k)) return v->as_double();
    return dflt;
}
double Game::income_power() const {
    if (const Value* d = get(config(), "Demand")) if (d->type() == Value::Obj) if (const Value* v = get(*d, "IncomeElasticity")) return v->as_double();
    return 1.5;
}
double Game::market_size(const std::string& code, double t) const { return city_population(code, t) * xpow(city_income(code, t), income_power()); }

// the market the quick estimates rank pairs by: the game's with Route advice on (or in a study paid for), else the rule of thumb's
void Game::ranking_market(const std::string& i, const std::string& j, int y, int m, V3& A, V3& Pref, double& dist) {
    const Market& mp = market_params(i, j, y, m);
    Pref = mp.Pref; dist = mp.distance;
    if (advice_on() || advice_paid > 0) { A = mp.A; return; }
    if (!(airport_open_q(i, y) && airport_open_q(j, y) && i != j)) { A = V3{0.0, 0.0, 0.0}; return; }
    double t = year_fraction(y, m);
    double shortm = advice_num("ShortMiles", 200);
    double grow = xpow(1.0 + advice_num("Growth", 0.037), std::max(0.0, t - MODEL_YEAR));
    double rot = std::sqrt(std::max(0.0, market_size(i, t)) * std::max(0.0, market_size(j, t))) * std::min(1.0, distance(i, j) / shortm) * grow;
    double aE = advice_num("RuleOfThumb", 1.0) * rot;
    double sw = std::sqrt(std::sqrt(city_income(i, t) * city_income(j, t)));
    A = V3{aE * cfgd("Demand", "FirstClassShare") * sw, aE, aE * cfgd("Demand", "CargoShare") * sw};
}

double Game::ai_route_profit(const std::string& a, const std::string& b, const std::string& typ, const V3& seats, double others,
                             const std::vector<std::string>& via) {
    Date today = cur_date();
    int yr = today.y;
    std::vector<std::string> pts{a};
    for (const std::string& v : via) pts.push_back(v);
    pts.push_back(b);
    std::vector<double> legs;
    double mx = 0.0;
    for (size_t i = 0; i + 1 < pts.size(); i++) { legs.push_back(distance(pts[i], pts[i + 1])); mx = std::max(mx, legs.back()); }
    if (a == b || mx > num(aircraft_type(typ), "Range")) return -1e12;
    V3 vc = variable_costs(yr);
    double blk = 0.0;
    for (double d : legs) blk = blk + block_hours(typ, d);
    double cycles = 30.4 * legs_per_day(blk) / 2.0;
    double cap_f = fare_cap_factor(yr);
    double rev = 0.0;
    double k = caught_fraction(cycles);
    for (int dir = 0; dir < 2; dir++) {
        V3 A, Pref; double dist;
        ranking_market(dir == 0 ? a : b, dir == 0 ? b : a, today.y, today.m, A, Pref, dist);
        for (int c = 0; c < 3; c++) {
            double dem = k * A[c] / (1.0 + others);
            double pref = Pref[c];
            double cap = cycles * seats[c];
            if (cap > 0 && dem > 0) {
                double pr = std::min(std::max(pref + vc[c], pref * xlog(dem / cap)), cap_f * pref);
                double load = std::min(cap, dem * xexp(-pr / pref));
                rev += (pr - vc[c]) * load;
            }
        }
    }
    double miles = 0.0;
    for (double d : legs) miles = miles + d;
    return rev + 2.0 * cycles * mail_pay(miles, yr)       // to-do 469: air mail pay
           - 2.0 * cycles * (blk * hourly_cost(typ, yr) + (double)legs.size() * departure_cost(typ, yr))
           - cfgd("Aircraft", "MonthlyFixedCostFraction") * aircraft_price(typ, yr);
}
static std::string ai_pair_key(const std::string& a, const std::string& b) { return a < b ? a + "-" + b : b + "-" + a; }
std::map<std::string, int> Game::ai_pair_counts() const {
    std::map<std::string, int> c;
    for (const auto& e : S("aircraft").as_object()) {
        const std::string& rid = str(e.second, "Route");
        const Value* r = rid.empty() ? nullptr : get(S("routes"), rid);
        if (!r) continue;
        std::set<std::string> seen;
        for (const auto& pr : route_leg_pairs(*r)) {
            std::string k = ai_pair_key(pr.first, pr.second);
            if (seen.insert(k).second) c[k]++;
        }
    }
    return c;
}

double Game::projected_airline_month(const std::string& p) {
    double own = cfgd("Aircraft", "MonthlyFixedCostFraction");
    int yr = cur_date().y;
    double tot = 0.0;
    std::vector<std::string> rids;
    for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        Projection x = project_route(rid);
        tot = tot + (x.profit - x.connecting_revenue + x.connecting_own_share);
    }
    double idle = 0.0;
    for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) {
        const std::string& r = str(*a, "Route");
        if (r.empty() || !has(S("routes"), r)) idle = idle + own * aircraft_price(str(*a, "Type"), yr);
    }
    return tot - idle;
}
double Game::best_new_aircraft_profit(const std::string& p, const std::string& typ, std::string& pair) {
    std::vector<std::string> aps = effective_airports(p);
    std::map<std::string, int> counts = ai_pair_counts();
    V3 seats = seats_from_split(typ, at(at(S("players"), p), "DefaultSplit"));
    double best = -cfgd("Aircraft", "MonthlyFixedCostFraction") * aircraft_price(typ, cur_date().y);
    pair.clear();
    for (size_t i = 0; i < aps.size(); i++)
        for (size_t j = i + 1; j < aps.size(); j++) {
            auto it = counts.find(ai_pair_key(aps[i], aps[j]));
            double v = ai_route_profit(aps[i], aps[j], typ, seats, it == counts.end() ? 0 : it->second, {});
            if (v > best) { best = v; pair = aps[i] + "-" + aps[j]; }
        }
    return best;
}
std::string Game::order_warning(const std::string& p, const std::string& typ) {
    double base = projected_airline_month(p);
    std::string pair;
    double est = best_new_aircraft_profit(p, typ, pair);
    double total = base + est;
    double left = cash_free(p) - aircraft_price(typ, cur_date().y);
    int64_t months = grace_months();      // federation stage F0: the bank seam
    bool warn = total < 0 && left < months * -total;
    if (!warn) return "";
    std::string where = !pair.empty() ? "on " + pair + ", your best city pair for it" : "with no city pair in its range between your airports";
    return "Warning: projected monthly result with one more " + typ + ": your routes as they are now " + fmt_money(base) + ", the new " + typ +
           " " + fmt_money(est) + " " + where + ", together a loss of " + fmt_money(-total) + " per month. The " + fmt_money(left) +
           " left after the order (and today's other queued purchases) covers less than " + std::to_string(months) + " months of that.";
}

static bool valid_split_q(const Value& s) {
    if (s.type() != Value::Arr || s.as_array().size() != 3) return false;
    int64_t tot = 0;
    for (const Value& x : s.as_array()) { if (x.type() != Value::Int) return false; if (x.as_int() < 0 || x.as_int() > 100) return false; tot += x.as_int(); }
    return tot == 100;
}
static std::string py_str(const Value& v) {
    switch (v.type()) {
        case Value::Null: return "None";
        case Value::Bool: return v.as_bool() ? "True" : "False";
        case Value::Int: return std::to_string(v.as_int());
        case Value::Float: return float_repr(v.as_double());
        case Value::Str: return v.as_string();
        default: return dump(v);
    }
}
static std::string split_text(const Value& s) {
    if (s.type() != Value::Arr || s.as_array().size() != 3) return py_str(s);
    const Array& a = s.as_array();
    bool none = false, nums = true; double tot = 0;
    for (const Value& x : a) { if (x.is_null()) none = true; else if (!x.is_number()) nums = false; else tot += x.as_double(); }
    auto one = [](const Value& x) { return x.is_null() ? std::string("?") : py_str(x); };
    if (!none && !nums) return py_str(s);
    return "first " + one(a[0]) + ", economy " + one(a[1]) + ", cargo " + one(a[2]) + (none ? "" : fmt(" = %d%%", (int)tot));
}
static const char* SPLIT_RULE = "split must be three whole percentages adding to 100%, such as first 15, economy 85, cargo 0 (you gave ";

std::string Game::route_text(const std::string& p, const std::string& rid) const {
    return route_or_pending(p, rid) ? route_tag(rid) : rid;
}
const Value* Game::route_or_pending(const std::string& p, const std::string& rid) const {
    if (const Value* r = get(S("routes"), rid)) return str(*r, "Owner") == p ? r : nullptr;
    for (const Value* q : queued_actions(p, "CreateRoute")) if (arg_s(*q, "Route") == rid) return &at(*q, "Args");
    return nullptr;
}
bool Game::order_route_problem(const std::string& p, const std::string& typ, const std::string& rid, std::string& prob) const {
    const Value* r = route_or_pending(p, rid);
    if (!r) { prob = "no route " + rid + " of " + player_name(p); return true; }
    if (truthy(get(*r, "Reposition"))) { prob = "route " + rid + " is a repositioning flight"; return true; }
    double rng = num(aircraft_type(typ), "Range");
    for (const auto& pr : route_leg_pairs(*r))
        if (distance(pr.first, pr.second) > rng) {
            prob = "the " + typ + " cannot fly route " + rid + ": " + pr.first + "-" + pr.second + " is " +
                   std::to_string(py_round_int(distance(pr.first, pr.second))) + " mi, over its range of " + std::to_string((int64_t)rng) + " mi";
            return true;
        }
    return false;
}
std::string Game::set_order_route(const std::string& p, const std::string& oid, const std::string& rid) {
    if (!active_player_q(p)) return reject("player is not active");
    Value* o = get(S("orders"), oid);
    if (!o || str(*o, "Player") != p) return reject("no order " + oid + " of " + player_name(p));
    if (rid.empty()) {
        o->as_object().erase("Route");
        return "Order " + oid + " (" + str(*o, "Type") + "): no route on delivery; it waits at " + home_base(p);
    }
    std::string prob;
    if (order_route_problem(p, str(*o, "Type"), rid, prob)) return reject(prob);
    put(*o, "Route", Value(rid));
    int y, m; month_from_index((int)inum(*o, "Delivery"), y, m);
    return "Order " + oid + " (" + str(*o, "Type") + "): joins route " + route_text(p, rid) + " when it is delivered (" + date_string(y, m) + ")";
}

std::string Game::buy_aircraft(const std::string& p, const std::string& typ, const Value* split, const std::string& tag,
                               const std::string& trade_in, const std::string& route) {
    const Value* pl = get(S("players"), p);
    Value s = (!split || split->is_null()) ? (pl ? at(*pl, "DefaultSplit") : Value()) : *split;
    bool known = types_.find(typ) != nullptr;
    int yr = cur_date().y;
    double price = known ? aircraft_price(typ, yr) : 0;
    if (!active_player_q(p)) return reject("player is not active");
    if (!known) {
        for (const Value& x : catalogue_.as_array())
            if (str(x, "Type") == typ)
                return reject(typ + " is not offered in this game (the types are chosen for a new game on the Game page, Aircraft types offered)");
        return reject("unknown aircraft type " + typ);
    }
    const Value& ty = aircraft_type(typ);
    double ls = last_sale_year(ty);
    if (!(num(ty, "Release") <= yr && yr <= ls)) {
        const Value* lsv = get(ty, "LastSale");
        if (truthy(lsv) && yr > lsv->as_int())
            return reject("the " + typ + " is no longer built: the last new ones were delivered in " + std::to_string(lsv->as_int()) +
                          ". Choose a type on sale (Fleet page); the " + typ + " you own go on flying");
        return reject(typ + " is not available until " + std::to_string(inum(ty, "Release")));
    }
    if (!valid_split_q(s)) return reject(SPLIT_RULE + split_text(s) + ")");
    if (fleet_full_q(p) && !trade_in_ok(p, trade_in))
        return reject("fleet limit of " + std::to_string(max_fleet(p)) + " aircraft reached (aircraft on order count): choose an aircraft in To "
                      "replace (the new one takes its place on delivery), or sell an aircraft or cancel an order first (MaxFleetSize in "
                      "data/config.json sets the limit)");
    if (has(*pl, "RedDeadline"))
        return reject("no aircraft orders while cash is below zero: bring cash back above zero first (sell an aircraft, or wait for revenue)");
    { std::string sc = short_of_cash(p, price); if (!sc.empty()) return sc; }
    // to-do 495: a policy may order an aircraft delivered after the game's last day (build 75e refused it)
    if (!route.empty()) { std::string prob; if (order_route_problem(p, typ, route, prob)) return reject(prob); }
    std::string warn = str(*pl, "Type") == "Computer" ? "" : order_warning(p, typ);
    int k = estimated_delivery_month(typ);
    Object args;
    args["Type"] = Value(typ); args["Split"] = s;
    if (!tag.empty()) args["Tag"] = Value(tag);
    if (!trade_in.empty()) args["TradeIn"] = Value(trade_in);
    if (!route.empty()) args["Route"] = Value(route);
    queue_action(p, "BuyAircraft", Value(std::move(args)));
    const Value* end = get(config(), "EndDate");
    std::string late;
    if (truthy(end) && k > month_index(date_of(*end)))
        late = "; note: that is after this game ends on " + date_text(*end) + ", so it will never fly (cancel it on the Fleet page's queue if you did not mean to)";
    int y, m; month_from_index(k, y, m);
    return "Queued: order a " + typ + " for about " + fmt_money(price) + "; delivery about " + date_string(y, m) +
           (route.empty() ? "" : ", then it joins route " + route_text(p, route)) + late + (warn.empty() ? "" : ". " + warn);
}

void Game::do_buy_aircraft(const std::string& p, const std::string& typ, const Value& split, const std::string& tag,
                           const std::string& trade_in, const std::string& route, const Value* seq) {
    double price = aircraft_price(typ, cur_date().y);
    std::set<std::string> traded;
    std::vector<const Value*> os = orders_of(p);
    for (const Value* o : os) { std::string t = opt_s(*o, "TradeIn"); if (!t.empty()) traded.insert(t); }
    apply_handed(p, traded);            // to-do 486: a handed-down aircraft stays, the one it was handed down for goes
    int64_t have = (int64_t)const_cast<const Game*>(this)->aircraft_of(p).size() + (int64_t)os.size() - (int64_t)traded.size();
    if (have >= max_fleet(p) && !(!trade_in.empty() && owns_aircraft_q(p, trade_in) && !traded.count(trade_in)))
        log_message(p, typ + " not ordered: fleet limit of " + std::to_string(max_fleet(p)) + " aircraft reached (orders count).");
    else if (num(at(S("players"), p), "Cash") < price) log_message(p, typ + " not ordered: not enough cash.");
    else {
        int k = delivery_month(typ);
        std::string oid = next_id("Order", "OR");
        Date d = cur_date();
        Object o;
        o["Id"] = Value(oid); o["Player"] = Value(p); o["Type"] = Value(typ); o["Split"] = split; o["Price"] = Value(price);
        o["Ordered"] = date_value(d.y, d.m, d.d); o["Delivery"] = Value(k);
        if (!tag.empty()) o["Tag"] = Value(tag);
        if (!trade_in.empty()) o["TradeIn"] = Value(trade_in);
        if (!route.empty()) o["Route"] = Value(route);
        if (seq && !seq->is_null()) o["Seq"] = *seq;
        S("orders").as_object()[oid] = Value(std::move(o));
        adjust_cash(p, -price, "AircraftPurchase", "Ordered " + typ + " " + oid);
        int y, m; month_from_index(k, y, m);
        log_message(p, player_name(p) + " ordered a " + typ + " (" + oid + ") for " + fmt_money(price) + "; delivery at " +
                       airport_label(home_base(p)) + " in " + date_string(y, m) + ".");
    }
}

double Game::order_cancel_value(const std::string& oid) const {
    const Value& o = at(S("orders"), oid);
    double life = useful_life(str(o, "Type"));
    double base = aircraft_price(str(o, "Type"), cur_date().y);
    const Value* pr = get(o, "Price");
    if (pr && !pr->is_null()) base = std::min(base, pr->as_double());
    return (double)py_round_int(base * std::max(0.0, life - 1) / life);
}
std::string Game::cancel_order(const std::string& p, const std::string& oid) {
    if (!active_player_q(p)) return reject("player is not active");
    const Value* o = get(S("orders"), oid);
    if (!o || str(*o, "Player") != p) return reject("no order " + oid + " of " + player_name(p));
    for (const Value* q : queued_actions(p, "CancelOrder")) if (opt_s(at(*q, "Args"), "Order") == oid) return reject("order " + oid + " is already being cancelled");
    Object args; args["Order"] = Value(oid);
    queue_action(p, "CancelOrder", Value(std::move(args)));
    return "Queued: cancel order " + oid + " (" + str(*o, "Type") + ") for a refund of about " + fmt_money(order_cancel_value(oid));
}
void Game::do_cancel_order(const std::string& p, const std::string& oid) {
    const Value* o = get(S("orders"), oid);
    if (!o || str(*o, "Player") != p) { log_message(p, "Order " + oid + " not cancelled: it is no longer on order."); return; }
    double v = order_cancel_value(oid);
    std::string typ = str(*o, "Type");
    S("orders").as_object().erase(oid);
    adjust_cash(p, v, "OrderCancelled", "Cancelled order " + oid + " " + typ);
    log_message(p, player_name(p) + " cancelled the order for a " + typ + " (" + oid + "); refund " + fmt_money(v) + ".");
}

void Game::deliver_orders(int mi) {
    std::vector<std::string> due;
    for (const auto& e : S("orders").as_object()) if (inum(e.second, "Delivery") <= mi) due.push_back(str(e.second, "Id"));
    std::sort(due.begin(), due.end());
    for (const std::string& oid : due) {
        Value o = at(S("orders"), oid);
        S("orders").as_object().erase(oid);
        const std::string pl = str(o, "Player");
        if (!(active_player_q(pl) || str(at(S("players"), pl), "Type") == "Inactive")) continue;
        std::string tag = get(o, "Tag") ? py_str(at(o, "Tag")) : "";
        std::string aid = create_aircraft(pl, str(o, "Type"), at(o, "Split"), cur_date(), home_base(pl), opt_s(o, "Tag"));
        Value& a = at(S("aircraft"), aid);
        const Value* price = get(o, "Price");
        put(a, "Paid", price ? *price : Value(0.0));
        if (truthy(get(o, "Ordered"))) put(a, "Ordered", at(o, "Ordered"));
        log_message(pl, player_name(pl) + " took delivery of " + str(o, "Type") + " " + aid + " at " + airport_label(home_base(pl)) +
                        ". Seats F/E/Cargo = " + wl_list(at(a, "Seats")) + ".");
        note_layout(pl, aid);
        std::string route = opt_s(o, "Route");
        if (truthy(get(o, "TradeIn")) && starts_with(tag, "Hand|")) hand_replacement_delivered(pl, aid, tag, route);
        else if (!route.empty()) join_on_delivery(pl, aid, route);
    }
}

void Game::join_on_delivery(const std::string& p, const std::string& aid, const std::string& rid) {
    const std::string typ = str(at(S("aircraft"), aid), "Type");
    std::string prob;
    bool bad = has(S("routes"), rid) ? order_route_problem(p, typ, rid, prob) : (prob = "route " + rid + " no longer exists", true);
    if (bad) {
        log_message(p, typ + " " + aid + " waits at " + airport_label(home_base(p)) + " without a route: it was ordered for route " + rid +
                       ", but " + prob + ". Put it on a route on the Fleet page.");
        return;
    }
    std::string res = assign_by_hand(p, aid, rid);
    log_message(p, typ + " " + aid + " was ordered for route " + rid + ": " + res);
}

void Game::note_layout(const std::string& p, const std::string& aid) {
    const Value* a = get(S("aircraft"), aid);
    if (!a) return;
    const Value& sp = at(*a, "Split");
    for (const auto& e : S("aircraft").as_object()) {
        const Value& b = e.second;
        if (str(b, "Owner") == p && str(b, "Id") != aid && opt_s(b, "Status") != "Refit" && at(b, "Split") == sp) return;
    }
    Value& pl = at(S("players"), p);
    if (!has(pl, "LayoutChanges")) put(pl, "LayoutChanges", Value(Array()));
    Array& lst = at(pl, "LayoutChanges").as_array();
    Date d = cur_date();
    Object rec;
    rec["Date"] = date_value(d.y, d.m, d.d); rec["Split"] = sp; rec["Type"] = at(*a, "Type"); rec["Aircraft"] = Value(aid);
    lst.insert(lst.begin(), Value(std::move(rec)));
    if (lst.size() > 20) lst.resize(20);
}

std::string Game::set_default_split(const std::string& p, const Value& split) {
    if (valid_split_q(split)) { put(at(S("players"), p), "DefaultSplit", split); return "Default split set to " + wl_list(split); }
    return reject(SPLIT_RULE + split_text(split) + ")");
}

std::string Game::aircraft_action_check(const std::string& p, const std::string& aid) const {
    if (!active_player_q(p)) return reject("player is not active");
    if (!owns_aircraft_q(p, aid)) return reject(aid + " is not your aircraft");
    return "";
}
std::string Game::sale_when_text(const std::string& aid) const {
    const Value& a = at(S("aircraft"), aid);
    if (str(a, "Status") == "Flying") return "it is in the air: sold when it lands at " + str(a, "To") + ", about " + time_string(num(a, "ArriveTime"));
    if (!str(a, "Route").empty())
        return "sold at the end of today if it is on the ground then; if it is flying, when it lands. The money comes then, so it cannot pay for an order today";
    return "sold at the end of today";
}
std::string Game::sell_aircraft(const std::string& p, const std::string& aid) {
    std::string chk = aircraft_action_check(p, aid);
    if (!chk.empty()) return chk;
    Object args; args["Aircraft"] = Value(aid);
    queue_action(p, "SellAircraft", Value(std::move(args)));
    return "Queued: sell " + aid + " for about " + fmt_money(aircraft_sale_value(at(S("aircraft"), aid))) + "; " + sale_when_text(aid);
}
std::string Game::refit_aircraft(const std::string& p, const std::string& aid, const Value& split) {
    std::string chk = aircraft_action_check(p, aid);
    if (!chk.empty()) return chk;
    if (!valid_split_q(split)) return reject(SPLIT_RULE + split_text(split) + ")");
    double cost = cfgd("Aircraft", "RefitCostFraction") * aircraft_price(str(at(S("aircraft"), aid), "Type"), cur_date().y);
    { std::string sc = short_of_cash(p, cost); if (!sc.empty()) return sc; }
    Object args; args["Aircraft"] = Value(aid); args["Split"] = split;
    queue_action(p, "Refit", Value(std::move(args)));
    return "Queued: refit " + aid + " to " + wl_list(split) + " (one month out of service, cost about " + fmt_money(cost) + ")";
}
std::string Game::assign_route(const std::string& p, const std::string& aid, const std::string& rid, const std::string& via) {
    std::string chk = aircraft_action_check(p, aid);
    if (!chk.empty()) return chk;
    bool ok = route_owned_q(p, rid);
    if (!ok) for (const Value* q : queued_actions(p, "CreateRoute")) if (arg_s(*q, "Route") == rid) ok = true;
    if (!ok) return reject("no route " + rid + " belonging to " + player_name(p));
    Object args; args["Aircraft"] = Value(aid); args["Route"] = Value(rid);
    if (!via.empty()) args["Via"] = Value(via);
    queue_action(p, "AssignRoute", Value(std::move(args)));
    return "Queued: assign " + aid + " to route " + rid;
}
std::string Game::unassign_route(const std::string& p, const std::string& aid) {
    std::string chk = aircraft_action_check(p, aid);
    if (!chk.empty()) return chk;
    Object args; args["Aircraft"] = Value(aid);
    queue_action(p, "UnassignRoute", Value(std::move(args)));
    return "Queued: take " + aid + " off its route";
}

void Game::execute_aircraft_action(const Value& act, double t) {
    const std::string p = str(act, "Player");
    const Value& args = at(act, "Args");
    const std::string aid = str(args, "Aircraft");
    if (!(owns_aircraft_q(p, aid) && active_player_q(p))) return;
    const std::string& a = str(act, "Action");
    if (a == "SellAircraft") do_sell_aircraft(p, aid);
    else if (a == "Refit") do_refit(p, aid, at(args, "Split"), t);
    else if (a == "AssignRoute") do_assign_route(p, aid, str(args, "Route"), t, opt_s(args, "Via"));
    else if (a == "UnassignRoute") set_idle(aid, "Taken off route by owner.");
}

double Game::book_value(const Value& a) const {
    int m0; double n; tax_span(a, m0, n);
    int k = cur_month_index() - m0 + 1;
    return py_round(tax_paid(a) * std::max(0.0, std::min(1.0, 1.0 - k / n)), 2);
}
void Game::do_sell_aircraft(const std::string& p, const std::string& aid) {
    const Value& a = at(S("aircraft"), aid);
    double v = aircraft_sale_value(a);
    const std::string typ = str(a, "Type");
    if (taxes_on_q()) {
        double bv = book_value(a);
        Value& t = tax_record(str(a, "Owner"));
        put(t, "Gains", Value(py_round(getd(t, "Gains", 0.0) + v - bv, 2)));
    }
    adjust_cash(p, v, "AircraftSale", "Sold " + typ + " " + aid);
    Value& pl = at(S("players"), p);
    if (!has(pl, "GoneAircraft")) put(pl, "GoneAircraft", Value(Object()));
    Date d = cur_date();
    Object g; g["Type"] = Value(typ); g["How"] = Value("sold"); g["Date"] = date_value(d.y, d.m, d.d);
    at(pl, "GoneAircraft").as_object()[aid] = Value(std::move(g));
    bool listed = list_sold(at(S("aircraft"), aid), v, "sold");          // build 89 (to-do 472): the bank offers it for sale
    S("aircraft").as_object().erase(aid);
    std::string more;
    if (listed) {
        int y, m; month_from_index((int)inum(at(at(S("economy"), "UsedAircraft"), aid), "Until") - 1, y, m);
        more = "; the bank offers it for sale until " + date_string(y, m);
    }
    log_message(p, player_name(p) + " sold " + typ + " " + aid + " to the bank for " + fmt_money(v) + more + ".");
}

// ---------- usedmarket.py (build 89, to-do 472): used aircraft from the bank ----------
static bool rule_on(const Value& config, const char* key) {
    const Value* c = get(config, key);
    if (!c || c->type() != Value::Obj) return false;
    const Value* o = get(*c, "On");
    return o && o->type() == Value::Bool && o->as_bool();
}
static int rule_months(const Value& config, const char* key) {
    const Value* c = get(config, key);
    const Value* m = (c && c->type() == Value::Obj) ? get(*c, "Months") : nullptr;
    if (!m) return 12;
    if (m->type() == Value::Int || m->type() == Value::Float || m->type() == Value::Bool) return (int)std::max<int64_t>(1, (int64_t)m->as_double());
    return 12;
}
bool Game::used_on_q() const { return rule_on(config(), "UsedAircraft"); }
int Game::used_months() const { return rule_months(config(), "UsedAircraft"); }
bool Game::close_idle_on_q() const { return rule_on(config(), "CloseIdle"); }
int Game::close_idle_months() const { return rule_months(config(), "CloseIdle"); }

bool Game::list_sold(const Value& a, double price, const char* how) {
    if (!used_on_q() || price <= 0) return false;
    Object& eco = S("economy").as_object();
    if (!eco.find("UsedAircraft")) eco["UsedAircraft"] = Value(Object());
    Object x;
    const std::string aid = str(a, "Id");
    x["Id"] = Value(aid); x["Type"] = at(a, "Type"); x["Split"] = at(a, "Split"); x["Seats"] = at(a, "Seats");
    x["Purchased"] = at(a, "Purchased");
    const Value* pd = get(a, "Paid");
    x["Paid"] = Value(truthy(pd) ? pd->as_double() : aircraft_price(str(a, "Type"), date_of(at(a, "Purchased")).y));
    x["Price"] = Value(price); x["Seller"] = at(a, "Owner"); x["How"] = Value(how); x["Listed"] = date_value(cur_date());
    x["Until"] = Value((int64_t)(cur_month_index() + used_months()));
    eco.find("UsedAircraft")->as_object()[aid] = Value(std::move(x));
    return true;
}
void Game::expire_used(int mi) {
    Value* u = S("economy").as_object().find("UsedAircraft");
    if (!u || u->as_object().empty()) return;
    std::vector<std::string> old;
    for (const auto& e : u->as_object()) if (inum(e.second, "Until") <= mi) old.push_back(e.first);
    for (const std::string& k : old) u->as_object().erase(k);
}
std::string Game::used_age_text(const Value& x) const {
    Date a = date_of(at(x, "Purchased")), b = cur_date();
    int n = b.y - a.y - ((b.m < a.m || (b.m == a.m && b.d < a.d)) ? 1 : 0);
    return n < 1 ? "under a year old" : n == 1 ? "1 year old" : std::to_string(n) + " years old";
}
std::string Game::buy_used(const std::string& p, const std::string& uid) {
    if (!active_player_q(p)) return reject("player is not active");
    if (!used_on_q()) return reject("used aircraft are off in this game (Game page, Used aircraft)");
    const Value* u = get(S("economy"), "UsedAircraft");
    const Value* x = u ? get(*u, uid) : nullptr;
    if (!x) return reject("the bank offers no used aircraft " + uid + " (it was bought, or its offer ended)");
    for (const Value* q : queued_actions(p, "BuyUsed")) if (opt_s(at(*q, "Args"), "Used") == uid) return reject("you are already buying " + uid);
    if (fleet_full_q(p))
        return reject("fleet limit of " + std::to_string(max_fleet(p)) + " aircraft reached (aircraft on order count): sell an aircraft or cancel an order first");
    if (has(at(S("players"), p), "RedDeadline")) return reject("no aircraft bought while cash is below zero: bring cash back above zero first");
    double price = num(*x, "Price");
    { std::string sc = short_of_cash(p, price); if (!sc.empty()) return sc; }
    const std::string typ = str(*x, "Type");
    std::string text = typ + " " + uid + ", " + used_age_text(*x);
    Object args;
    args["Used"] = Value(uid); args["Type"] = Value(typ); args["Price"] = Value(price);
    queue_action(p, "BuyUsed", Value(std::move(args)));
    return "Queued: buy the used " + text + " for " + fmt_money(price) + "; it waits at " + airport_label(home_base(p)) + " from tomorrow";
}
void Game::do_buy_used(const std::string& p, const std::string& uid) {
    Value* u = S("economy").as_object().find("UsedAircraft");
    const Value* xp = u ? get(*u, uid) : nullptr;
    if (!xp) { log_message(p, "Used aircraft " + uid + " not bought: another airline bought it first, or its offer ended."); return; }
    std::set<std::string> traded;
    std::vector<const Value*> os = orders_of(p);
    for (const Value* o : os) { std::string t = opt_s(*o, "TradeIn"); if (!t.empty() && owns_aircraft_q(p, t)) traded.insert(t); }
    int64_t have = (int64_t)const_cast<const Game*>(this)->aircraft_of(p).size() + (int64_t)os.size() - (int64_t)traded.size();
    const std::string typ = str(*xp, "Type");
    if (have >= max_fleet(p)) { log_message(p, "Used " + typ + " not bought: fleet limit of " + std::to_string(max_fleet(p)) + " aircraft reached (orders count)."); return; }
    double price = num(*xp, "Price");
    if (num(at(S("players"), p), "Cash") < price) { log_message(p, "Used " + typ + " not bought: not enough cash."); return; }
    Value x = *xp;
    u->as_object().erase(uid);
    std::string aid = create_aircraft(p, typ, at(x, "Split"), date_of(at(x, "Purchased")), home_base(p), "");
    Value& a = at(S("aircraft"), aid);
    put(a, "Paid", at(x, "Paid"));
    put(a, "UsedPrice", at(x, "Price"));
    put(a, "UsedSince", date_value(cur_date()));
    put(a, "ReadyTime", Value((double)(cur_day() + 1)));
    adjust_cash(p, -price, "UsedPurchase", "Bought used " + typ + " " + aid + " (was " + uid + ")");
    log_message("ALL", player_name(p) + " bought a used " + typ + " (" + uid + ", now " + aid + ", " + used_age_text(x) + ") from the bank for " + fmt_money(price) + ".");
    note_layout(p, aid);
}
bool Game::cheapest_new(double& price) const {
    int yr = cur_date().y;
    bool any = false;
    for (const std::string& t : available_types(yr)) { double c = aircraft_price(t, yr); if (!any || c < price) price = c; any = true; }
    return any;
}
void Game::do_refit(const std::string& p, const std::string& aid, const Value& split, double t) {
    Value& a = at(S("aircraft"), aid);
    double cost = cfgd("Aircraft", "RefitCostFraction") * aircraft_price(str(a, "Type"), cur_date().y);
    if (num(at(S("players"), p), "Cash") < cost) { log_message(p, "Refit of " + aid + " cancelled: not enough cash."); return; }
    int64_t days = 0;
    Date d0 = civil_from_days((int64_t)std::floor(t));
    for (int k = 0; k < (int)cfg("Aircraft", "RefitMonths").as_int(); k++) {
        int y = d0.y, m = d0.m;
        add_months(y, m, k);
        days += days_in_month(y, m);
    }
    adjust_cash(p, -cost, "Refit", "Refit " + aid + " to " + wl_list(split));
    Value& a2 = at(S("aircraft"), aid);
    const std::string typ = str(a2, "Type");
    V3 s = seats_from_split(typ, split);
    bool ints = at(aircraft_type(typ), "Capacity").type() == Value::Int;
    auto sv = [&](double x) { return ints ? Value((int64_t)x) : Value(x); };
    Value seats(Array{sv(s[0]), sv(s[1]), sv(s[2])});
    put(a2, "Split", split);
    put(a2, "Seats", seats);
    put(a2, "Status", Value("Refit"));
    put(a2, "RefitUntil", Value(t + (double)days));
    log_message(p, aid + " is being refitted at " + str(a2, "Location") + " until " + time_string(t + (double)days) +
                   "; new seats F/E/Cargo = " + wl_list(seats) + ".");
}
void Game::finish_refit(const std::string& aid) {
    Value& a = at(S("aircraft"), aid);
    put(a, "Status", Value(str(a, "Route").empty() ? "Idle" : "Ground"));
    put(a, "ReadyTime", at(a, "RefitUntil"));
    log_message(str(a, "Owner"), aid + " refit complete at " + str(a, "Location") + ".");
    note_layout(str(a, "Owner"), aid);
}

std::vector<std::string> Game::route_ahead(const Value& r, int k) const {
    std::vector<std::string> stops = strings_of(at(r, "Airports")), out;
    int n = (int)stops.size();
    int cnt = str(r, "Type") == "Periodic" ? n - 1 : n - k;
    for (int i = 1; i <= cnt; i++) out.push_back(stops[(k + i - 1) % n]);
    return out;
}
std::string Game::aircraft_at(const Value& a) const { return str(a, "Status") == "Flying" ? str(a, "To") : str(a, "Location"); }
std::vector<std::string> Game::joinable_airports(const Value& a) const {
    std::string at_ = aircraft_at(a);
    const std::string& rid = str(a, "Route");
    const Value* r = rid.empty() ? nullptr : get(S("routes"), rid);
    int pos = (int)inum(a, "Pos");
    if (!r) return {at_};
    const Array& stops = at(*r, "Airports").as_array();
    if (!(1 <= pos && pos <= (int)stops.size()) || stops[pos - 1].as_string() != at_) return {at_};
    std::vector<std::string> out{at_};
    for (const std::string& x : route_ahead(*r, pos)) if (x != at_) out.push_back(x);
    return out;
}

void Game::switch_route(const std::string& aid, const std::string& rid, double t) {
    const Value& r = at(S("routes"), rid);
    std::vector<std::string> stops = strings_of(at(r, "Airports"));
    {
        Value& a = at(S("aircraft"), aid);
        put(a, "Route", Value(rid));
        int pos = (int)(std::find(stops.begin(), stops.end(), str(a, "Location")) - stops.begin()) + 1;
        put(a, "Pos", Value(pos));
        put(a, "NextRoute", Value("")); put(a, "StopAt", Value(""));
        a.as_object().erase("AfterStop");
        put(a, "Note", Value(""));
        put(a, "RouteSince", Value(cur_day()));
        bump_passengers(aid, route_ahead(r, pos), "the aircraft changed to route " + rid);
    }
    Value& a = at(S("aircraft"), aid);
    if (str(a, "Status") != "Refit") {
        put(a, "Status", Value("Ground"));
        const Value* rt = get(a, "ReadyTime");
        put(a, "ReadyTime", Value(std::max(t, rt ? rt->as_double() : t)));
    }
    const std::string owner = str(a, "Owner");
    log_message(owner, aid + " assigned to route " + route_label(rid) + ", starting at " + str(a, "Location") + ".");
    std::string then = opt_s(a, "ThenRoute");
    bool had = has(a, "ThenRoute");
    if (had) a.as_object().erase("ThenRoute");
    if (!then.empty()) do_assign_route(owner, aid, then, t, "");
}

void Game::on_landing(const std::string& aid, double t) {
    Value& a = at(S("aircraft"), aid);
    std::string nr = opt_s(a, "NextRoute");
    const std::string owner = str(a, "Owner");
    if (!nr.empty()) {
        const Value* r = get(S("routes"), nr);
        if (!r || str(*r, "Owner") != owner) {
            put(a, "NextRoute", Value("")); put(a, "Note", Value(""));
            log_message(owner, aid + ": route " + nr + " no longer exists; it stays on route " + str(a, "Route") + ".");
        }
        else if (in(strings_of(at(*r, "Airports")), str(a, "Location"))) switch_route(aid, nr, t);
    }
    else if (!opt_s(a, "StopAt").empty() && str(a, "Location") == str(a, "StopAt")) {
        std::string then = opt_s(a, "AfterStop");
        a.as_object().erase("AfterStop");
        const Value* old = get(S("routes"), str(a, "Route"));
        std::string where = (old && opt_s(*old, "Type") == "Finite") ? "end" : "start";
        const std::string loc = str(a, "Location");
        if (!then.empty() && route_owned_q(owner, then)) {
            set_idle(aid, "stopped at " + loc + ", the " + where + " of its old route, on its way to route " + then + ".");
            log_message(owner, aid + ": " + assign_by_hand(owner, aid, then));
        }
        else set_idle(aid, "stopped at " + loc + ", the " + where + " of its old route; it needs a new route through " + loc + ".");
    }
}

std::string Game::route_label(const std::string& rid) const {
    const Value* r = get(S("routes"), rid);
    if (r) return route_tag(rid) + (str(*r, "Type") == "Periodic" ? ", repeats" : ", flown once");
    return rid;
}

void Game::do_assign_route(const std::string& p, const std::string& aid, const std::string& rid, double t, const std::string& via) {
    if (!route_owned_q(p, rid)) { log_message(p, "Route " + rid + " does not exist; " + aid + " not assigned."); return; }
    Value& a = at(S("aircraft"), aid);
    if (!via.empty() && via != str(a, "Route") && opt_s(a, "NextRoute") == via) {
        put(a, "ThenRoute", Value(rid));
        put(a, "Note", Value("Flies on to join route " + via + ", then changes to route " + rid + "."));
        log_message(p, aid + " will join route " + rid + " by way of route " + via + ".");
        return;
    }
    a.as_object().erase("ThenRoute");
    a.as_object().erase("AfterStop");
    const Value& r = at(S("routes"), rid);
    const std::string typ = str(a, "Type");
    double rng = num(aircraft_type(typ), "Range");
    std::vector<std::pair<std::string, std::string>> bad;
    for (const auto& pr : route_leg_pairs(r)) if (distance(pr.first, pr.second) > rng) bad.push_back(pr);
    const std::string cur = str(a, "Route");
    const Value* old = cur.empty() ? nullptr : get(S("routes"), cur);
    const std::string loc = str(a, "Location");
    std::vector<std::string> rstops = strings_of(at(r, "Airports"));
    if (!bad.empty()) {
        std::vector<std::string> parts;
        for (const auto& b : bad) parts.push_back(b.first + "-" + b.second + " (" + commas(py_round_int(distance(b.first, b.second))) + " miles)");
        log_message(p, aid + " cannot fly route " + rid + ": leg(s) " + join(parts, ", ") + " exceed the " + typ + " range of " +
                       std::to_string((int64_t)rng) + " miles. " +
                       (old ? "It stays on route " + cur + "." : "It stays at " + loc + " until given another route."));
        if (!old) set_idle(aid, "cannot fly route " + rid + " (range); waits at " + loc + " for another route.");
    }
    else if (in(rstops, loc)) switch_route(aid, rid, t);
    else if (!old || str(a, "Status") == "Blocked") {
        put(a, "Route", Value(rid)); put(a, "Pos", Value(0)); put(a, "Status", Value("Blocked"));
        put(a, "Note", Value("Not at an airport of route " + rid));
        log_message(p, aid + " is at " + loc + ", which is not on route " + rid + ". It will sit idle until the problem is corrected (assign "
                       "another route, e.g. a finite route from " + loc + ").");
    }
    else if (rid == cur) { put(a, "NextRoute", Value("")); put(a, "StopAt", Value("")); put(a, "Note", Value("")); }
    else {
        int pos = (int)inum(a, "Pos");
        std::vector<std::string> ostops = strings_of(at(*old, "Airports"));
        std::vector<std::string> ahead = (1 <= pos && pos <= (int)ostops.size()) ? route_ahead(*old, pos) : std::vector<std::string>();
        std::string meet;
        for (const std::string& x : ahead) if (in(rstops, x)) { meet = x; break; }
        if (!meet.empty()) {
            put(a, "NextRoute", Value(rid)); put(a, "StopAt", Value(""));
            put(a, "Note", Value("Changes to route " + rid + " at " + meet + "; no new tickets until then."));
            log_message(p, aid + " will fly on along route " + cur + " to " + meet + " and change to route " + rid +
                           " there; it sells no new tickets on the way.");
        }
        else {
            std::string stop = str(*old, "Type") == "Finite" ? ostops.back() : ostops.front();
            put(a, "NextRoute", Value("")); put(a, "StopAt", Value(stop)); put(a, "AfterStop", Value(rid));
            put(a, "Note", Value("Route " + rid + " does not meet route " + cur + "; flying on to " + stop + ", then a repositioning flight to route " + rid + "."));
            log_message(p, aid + " cannot reach route " + rid + " along route " + cur + ". It flies on to " + stop +
                           ", selling no new tickets, and there takes a repositioning flight to route " + rid + ".");
            if (loc == stop && str(a, "Status") != "Flying") on_landing(aid, t);
        }
    }
}

void Game::hold_until_landing(const Value& act) {
    const std::string aid = arg_s(act, "Aircraft");
    Value& a = at(S("aircraft"), aid);
    at(a, "Pending").as_array().push_back(act);
    log_message(str(act, "Player"), aid + " is in the air; \"" + str(act, "Action") + "\" will take effect when it lands at " + str(a, "To") +
                                    " (" + time_string(num(a, "ArriveTime")) + ").");
}
void Game::apply_pending_actions(const std::string& aid, double t) {
    Array pend = std::move(at(at(S("aircraft"), aid), "Pending").as_array());
    put(at(S("aircraft"), aid), "Pending", Value(Array()));
    for (const Value& act : pend) if (has(S("aircraft"), aid)) execute_aircraft_action(act, t);
}

// ---------- routeplan.py: the cheapest repositioning flight ----------
bool Game::ferry_join(const std::string& p, const std::string& typ, const std::string& frm, const std::vector<std::string>& stops,
                      std::string& where, std::vector<std::string>& path, double& cost) {
    double rng = num(aircraft_type(typ), "Range");
    std::vector<std::string> nodes = effective_airports(p);
    if (!in(nodes, frm)) nodes.push_back(frm);
    int yr = cur_date().y;
    std::map<std::string, double> costs; std::map<std::string, std::string> prev; std::map<std::string, int> legs;
    costs[frm] = 0.0; legs[frm] = 0;
    std::set<std::string> done;
    typedef std::pair<double, std::string> E;
    std::priority_queue<E, std::vector<E>, std::greater<E>> heap;
    heap.push(E(0.0, frm));
    while (!heap.empty()) {
        E top = heap.top(); heap.pop();
        const std::string x = top.second;
        if (done.count(x)) continue;
        done.insert(x);
        if (legs[x] >= 8 - 1) continue;
        for (const std::string& y : nodes) {
            if (done.count(y) || y == x || distance(x, y) > rng) continue;
            double cy = top.first + (block_hours(typ, distance(x, y)) * hourly_cost(typ, yr) + departure_cost(typ, yr));
            auto it = costs.find(y);
            if (cy < (it == costs.end() ? 1e300 : it->second) - 1e-9) {
                costs[y] = cy; prev[y] = x; legs[y] = legs[x] + 1;
                heap.push(E(cy, y));
            }
        }
    }
    if (in(stops, frm)) { where = frm; path = {frm}; cost = 0.0; return true; }
    const std::string* best = nullptr;
    for (const std::string& s : stops) {
        auto it = costs.find(s);
        if (it != costs.end() && (!best || it->second < costs[*best] - 1e-9)) best = &s;
    }
    if (!best) return false;
    where = *best; cost = costs[*best];
    path.clear();
    std::string x = *best;
    for (;;) { path.push_back(x); auto it = prev.find(x); if (it == prev.end()) break; x = it->second; }
    std::reverse(path.begin(), path.end());
    return true;
}

// policy.assign_by_hand: straight on when the aircraft can join the route, else a repositioning flight, then the route
std::string Game::assign_by_hand(const std::string& p, const std::string& aid, const std::string& rid) {
    const Value* a = get(S("aircraft"), aid);
    const Value* r = route_or_queued(rid);
    bool mine = false;
    if (r) { if (has(S("routes"), rid)) mine = true; else for (const Value* q : queued_actions(p, "CreateRoute")) if (arg_s(*q, "Route") == rid) mine = true; }
    if (!a || str(*a, "Owner") != p || !r || !mine) return assign_route(p, aid, rid, "");
    std::vector<std::string> stops = strings_of(at(*r, "Airports"));
    for (const std::string& x : joinable_airports(*a)) if (in(stops, x)) return assign_route(p, aid, rid, "");
    std::string where; std::vector<std::string> path; double cost = 0;
    if (!ferry_join(p, str(*a, "Type"), aircraft_at(*a), stops, where, path, cost)) return assign_route(p, aid, rid, "");
    { std::string prob; if (route_problems(p, path, "Finite", true, prob)) return assign_route(p, aid, rid, ""); }
    std::string chk = aircraft_action_check(p, aid);
    if (!chk.empty()) return chk;
    std::string rid2;
    std::string res = queue_create_route(p, path, "Finite", unique_route_name(p, "Reposition " + aid + " " + dash(path)), true, false, nullptr, "", rid2);
    if (!res.empty()) return res;
    Value& pl = at(S("players"), p);
    if (!has(pl, "PolicyFerries")) put(pl, "PolicyFerries", Value(Array()));
    at(pl, "PolicyFerries").as_array().push_back(Value(rid2));
    assign_route(p, aid, rid2, "");
    assign_route(p, aid, rid, rid2);
    return "Queued: " + aid + " flies " + dash(path) + " (a repositioning flight selling tickets to its stops, about " + fmt_money(cost) +
           ") and then joins route " + rid;
}


// one request by name, as a page or a test script makes it
std::string Game::request(const Value& c) {
    est_epoch_++;
    const std::string call = str(c, "call");
    const std::string p = opt_s(c, "p");
    auto S_ = [&](const char* k) { return opt_s(c, k); };
    auto B_ = [&](const char* k) { return truthy(get(c, k)); };
    if (call == "buy_aircraft") return buy_aircraft(p, S_("typ"), get(c, "split"), S_("tag"), S_("trade_in"), S_("route"));
    if (call == "cancel_order") return cancel_order(p, S_("oid"));
    if (call == "sell_aircraft") return sell_aircraft(p, S_("aid"));
    if (call == "refit_aircraft") return refit_aircraft(p, S_("aid"), at(c, "split"));
    if (call == "assign") return assign_by_hand(p, S_("aid"), S_("rid"));
    if (call == "unassign_route") return unassign_route(p, S_("aid"));
    if (call == "create_route") return create_route(p, strings_of(at(c, "stops")), S_("typ"), S_("name"));
    if (call == "delete_route") return delete_route(p, S_("rid"));
    if (call == "set_route_prices") return set_route_prices(p, S_("rid"), at(c, "prices"), get(c, "through"));
    if (call == "optimize_route_prices") return optimize_route_prices(p, S_("rid"));
    if (call == "optimize_all_now") return optimize_all_now(p);
    if (call == "set_optimization_schedule") return set_optimization_schedule(p, at(c, "months"));
    if (call == "set_route_timetable") return set_route_timetable(p, S_("rid"), at(c, "value"));
    if (call == "set_route_spacing") return set_route_spacing(p, S_("rid"), B_("on"));
    if (call == "set_route_express") return set_route_express(p, S_("rid"), B_("on"));
    if (call == "rename_route") return rename_route(p, S_("rid"), S_("name"));
    if (call == "buy_landing_rights") return buy_landing_rights(p, S_("code"), B_("second"));
    if (call == "sell_landing_slot") return sell_landing_slot(p, S_("code"));
    if (call == "place_bid") return place_bid(p, S_("aid"), num(c, "amount"));
    if (call == "pass_auction") return pass_auction(p, S_("aid"));
    if (call == "set_order_route") return set_order_route(p, S_("oid"), S_("rid"));
    if (call == "set_default_split") return set_default_split(p, at(c, "split"));
    if (call == "cancel_queued_action") return cancel_queued_action(S_("qid"));
    if (call == "accept_suggestion") return accept_suggestion(p, S_("sid"));
    if (call == "dismiss_suggestion") return dismiss_suggestion(p, S_("sid"));
    if (call == "bring_back") return bring_back(p, S_("did"));
    if (call == "order_hand_replacement") return order_hand_replacement(p, S_("old"), S_("typ"), get(c, "split"), S_("route"));
    throw NotPorted("request " + call);
}

}  // namespace asim
