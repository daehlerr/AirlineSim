// AirlineSim C++ engine (to-do 452), step 4. actions2.cpp: routes (airlinesim/routes.py: making, deleting, fares by
// hand, timetables), landing rights (rights.py: buying, the monthly draft of ai.py, selling a slot) and bids
// (auctions.py), and the day's upkeep the policy code does for every airline whatever its orders (policy.py).
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <set>

namespace asim {

std::string time_string(double t);
static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
static std::string reject(const std::string& msg) { return "Rejected: " + msg; }
static const std::string& arg_s(const Value& q, const char* k) { return str(at(q, "Args"), k); }
static std::string opt_s(const Value& obj, const char* k) {
    const Value* v = get(obj, k);
    return v && v->type() == Value::Str ? v->as_string() : std::string();
}
static std::vector<std::string> strings_of(const Value& v) {
    std::vector<std::string> out;
    for (const Value& x : v.as_array()) out.push_back(x.as_string());
    return out;
}
static bool in(const std::vector<std::string>& v, const std::string& x) { return std::find(v.begin(), v.end(), x) != v.end(); }
static std::string strip(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && isspace((unsigned char)s[a])) a++;
    while (b > a && isspace((unsigned char)s[b - 1])) b--;
    return s.substr(a, b - a);
}
static std::string lower(std::string s) { for (char& c : s) c = (char)tolower((unsigned char)c); return s; }
static Value v3_value(const V3& v) { return Value(Array{Value(v[0]), Value(v[1]), Value(v[2])}); }

// ===================================================================== routes.py
bool Game::route_problems(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, bool check_rights,
                          std::string& prob) const {
    int n = (int)stops.size();
    if (typ != "Periodic" && typ != "Finite") { prob = "route type must be \"Periodic\" or \"Finite\""; return true; }
    if (n < 2 || n > 8) { prob = "a route needs 2 to 8 airports"; return true; }
    for (const std::string& s : stops) if (!airports_.count(s)) { prob = "unknown airport in route"; return true; }
    if (check_rights) {
        std::vector<std::string> bad;
        for (const std::string& s : stops) if (!rights_effective_q(p, s) && !in(bad, s)) bad.push_back(s);
        if (!bad.empty()) { prob = "no usable landing rights yet at " + join(bad, ", "); return true; }
    }
    int legs = typ == "Periodic" ? n : n - 1;
    for (int k = 0; k < legs; k++)
        if (stops[k] == stops[(k + 1) % n]) { prob = "the same airport cannot appear twice in a row (including last-to-first on a periodic route)"; return true; }
    return false;
}
bool Game::route_name_taken_q(const std::string& p, const std::string& name, const std::string& except_route) const {
    for (const Value* r : routes_of(p)) if (str(*r, "Id") != except_route && str(*r, "Name") == name) return true;
    for (const Value* q : queued_actions(p, "CreateRoute")) if (arg_s(*q, "Route") != except_route && arg_s(*q, "Name") == name) return true;
    return false;
}
std::string Game::name_taken_text(const std::string& p, const std::string& nm, const std::string& except_route) const {
    for (const Value* q : queued_actions(p, "CreateRoute"))
        if (arg_s(*q, "Route") != except_route && arg_s(*q, "Name") == nm)
            return player_name(p) + " already has a route called \"" + nm + "\": " + route_tag(arg_s(*q, "Route")) +
                   ", asked for today and made at the end of today. It is in Your routes on the Routes page, marked ⏳ waiting, where "
                   "Cancel takes it back; or choose another name";
    const Value* r = nullptr;
    for (const Value* x : routes_of(p)) if (str(*x, "Id") != except_route && str(*x, "Name") == nm) { r = x; break; }
    return player_name(p) + " already has a route called \"" + nm + "\"" + (r ? " (" + route_tag(str(*r, "Id")) + ")" : "") + ": choose another name";
}
std::string Game::unique_route_name(const std::string& p, const std::string& base) const {
    int k = 2; std::string n = base;
    while (route_name_taken_q(p, n, "")) { n = base + " (" + std::to_string(k) + ")"; k++; }
    return n;
}

std::string Game::set_route_spacing(const std::string& p, const std::string& rid, bool on) {
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    Value& r = at(S("routes"), rid);
    put(r, "Spacing", Value(on));
    if (!on) r.as_object().erase("LastDepartures");
    log_message(p, "Route " + rid + ": aircraft " + (on ? "spaced evenly" : "leave as soon as they are ready") + ".");
    return "Route " + rid + ": " + (on ? "aircraft are spaced evenly around the route" : "aircraft leave as soon as they are ready");
}

std::string Game::timetable_text(const Value& r) const {
    const Value* v = get(r, "Timetable");
    if (!v || (v->type() == Value::Str && v->as_string() == "all")) return "all";
    if (v->type() == Value::Str && v->as_string() == "auto") {
        int64_t n = weekly_cap(r);
        return std::string("auto (") + (n ? std::to_string(n) + " per week" : "all") + ")";
    }
    return std::to_string(v->as_int()) + " per week";
}
double Game::natural_trips_a_week(const Value& r) {
    route_index();
    double tot = 0.0;
    auto it = index_.by_route.find(str(r, "Id"));
    if (it != index_.by_route.end()) for (const std::string& t : it->second) tot = tot + leg_frequency(r, t);
    return tot * 7.0 / 30.4;
}
double Game::choose_timetable(const std::string& rid) {
    static const int STEPS[] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 21, 28, 35, 42, 49, 56};
    double nat = natural_trips_a_week(at(S("routes"), rid));
    if (nat <= 0) {
        Value& r = at(S("routes"), rid);
        r.as_object().erase("TimetableN"); r.as_object().erase("TimetableLoss");
        return 0.0;
    }
    Value trial = at(S("routes"), rid);                       // dict(r, Timetable=...)
    put(trial, "Timetable", Value("all"));
    bool have_n = false; int best_n = 0;
    double best = project(trial).profit;
    for (int n : STEPS) {
        if (n >= nat) break;
        put(trial, "Timetable", Value(n));
        double v = project(trial).profit;
        if (v > best + 1e-6) { have_n = true; best_n = n; best = v; }
    }
    bool was = truthy(get(at(S("routes"), rid), "TimetableLoss"));
    if (best < 0) {
        have_n = true; best_n = 1;
        put(trial, "Timetable", Value(1));
        best = project(trial).profit;
        Value& r = at(S("routes"), rid);
        put(r, "TimetableLoss", Value(true));
        if (!was)
            log_message(str(r, "Owner"), "Route " + rid + " " + join(strings_of(at(r, "Airports")), "-") +
                        " loses money at every number of departures per week (best: " + fmt_money(best) + " per month at once a week); it flies once a week.");
    }
    else at(S("routes"), rid).as_object().erase("TimetableLoss");
    put(at(S("routes"), rid), "TimetableN", Value(have_n ? best_n : 0));
    invalidate_route_index();
    return best;
}
void Game::auto_timetables() {
    std::vector<std::string> ids;
    for (const auto& e : S("routes").as_object()) ids.push_back(e.first);
    for (const std::string& rid : ids) {
        const Value* r = get(S("routes"), rid);
        if (!r) continue;
        const Value* tt = get(*r, "Timetable");
        if (tt && tt->type() == Value::Str && tt->as_string() == "auto" && active_player_q(str(*r, "Owner"))) choose_timetable(rid);
    }
}
std::string Game::set_route_timetable(const std::string& p, const std::string& rid, const Value& value) {
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    std::string raw = value.type() == Value::Str ? value.as_string() : (value.type() == Value::Float ? float_repr(value.as_double()) : std::to_string(value.as_int()));
    std::string v = lower(strip(raw));
    {
        Value& r = at(S("routes"), rid);
        if (str(r, "Type") != "Periodic") return reject("Departures per week applies to repeating routes only; route " + rid + " is flown once");
        if (v.empty() || v == "all") {
            for (const char* k : {"Timetable", "TimetableN", "TimetableLoss", "LastTripStart"}) r.as_object().erase(k);
        }
        else if (v == "auto") { put(r, "Timetable", Value("auto")); choose_timetable(rid); }
        else {
            char* end = nullptr;
            double x = strtod(v.c_str(), &end);
            if (end == v.c_str() || *end != '\0')
                return reject("Departures per week must be \"all\", \"auto\" or a whole number such as 7, not \"" + raw + "\"");
            int64_t n = (int64_t)x;
            if (n < 1 || (double)n != x) return reject("Departures per week must be a whole number of 1 or more (or all, or auto), not " + raw);
            put(r, "Timetable", Value(n));
            r.as_object().erase("TimetableN"); r.as_object().erase("TimetableLoss");
        }
    }
    const Value& r = at(S("routes"), rid);
    log_message(p, "Route " + rid + ": departures per week " + timetable_text(r) + ".");
    return "Route " + rid + ": departures per week " + timetable_text(r);
}
std::string Game::set_route_express(const std::string& p, const std::string& rid, bool on) {
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    put(at(S("routes"), rid), "Express", Value(on));
    return "Route " + rid + " is " + (on ? "an express route: end-to-end passengers get seats first" : "no longer an express route") + ".";
}
std::string Game::rename_route(const std::string& p, const std::string& rid, const std::string& name) {
    std::string nm = strip(name);
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    if (nm.empty()) return reject("type a new name first");
    if (route_name_taken_q(p, nm, rid)) return reject(name_taken_text(p, nm, rid));
    std::string old = str(at(S("routes"), rid), "Name");
    put(at(S("routes"), rid), "Name", Value(nm));
    log_message(p, "Route " + rid + " renamed from \"" + old + "\" to \"" + nm + "\".");
    return "Route " + rid + " is now called \"" + nm + "\"";
}

// gives "" and the new route's id when queued, else the refusal
std::string Game::queue_create_route(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, const std::string& name,
                                     bool reposition, bool express, const Value* prices, const std::string& why, std::string& rid) {
    std::string nm = strip(name);
    std::string prob;
    bool bad;
    if (!active_player_q(p)) { prob = "player is not active"; bad = true; }
    else if (!nm.empty() && route_name_taken_q(p, nm, "")) { prob = name_taken_text(p, nm, ""); bad = true; }
    else bad = route_problems(p, stops, typ, true, prob);
    if (bad) return reject(prob);
    rid = next_id("Route", "R");
    Object args;
    args["Route"] = Value(rid);
    Array st; for (const std::string& s : stops) st.push_back(Value(s));
    args["Airports"] = Value(std::move(st)); args["Type"] = Value(typ); args["Name"] = Value(nm.empty() ? rid : nm);
    if (reposition) args["Reposition"] = Value(true);
    if (express) args["Express"] = Value(true);
    if (prices && truthy(*prices)) { args["Prices"] = *prices; args["PricesWhy"] = Value(why); }
    queue_action(p, "CreateRoute", Value(std::move(args)));
    return "";
}
std::string Game::create_route(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, const std::string& name0) {
    std::string name = name0;
    if (strip(name).empty() && !stops.empty()) name = unique_route_name(p, join(stops, "-"));
    std::set<std::string> want(stops.begin(), stops.end());
    std::string same;
    for (const Value* r : routes_of(p)) {
        if (truthy(get(*r, "Reposition"))) continue;
        std::vector<std::string> s = strings_of(at(*r, "Airports"));
        if (std::set<std::string>(s.begin(), s.end()) == want) { same = str(*r, "Id"); break; }
    }
    std::string rid;
    std::string res = queue_create_route(p, stops, typ, name, false, false, nullptr, "", rid);
    if (!res.empty()) return res;
    return "Queued: create route " + route_tag(rid) + (same.empty() ? "" : "; note: your route " + route_tag(same) + " already flies these airports");
}

static bool num_triple_positive(const Value& x) {
    if (x.type() != Value::Arr || x.as_array().size() != 3) return false;
    for (const Value& v : x.as_array()) if (!v.is_number() || !(v.as_double() > 0)) return false;
    return true;
}
bool Game::valid_prices_q(const Value& r, const Value& prices) const {
    if (prices.type() != Value::Arr || (int)prices.as_array().size() != leg_count(r)) return false;
    for (const Value& x : prices.as_array()) if (!num_triple_positive(x)) return false;
    return true;
}
bool Game::valid_through_prices_q(const Value& r, const Value& tp) const {
    if (tp.type() != Value::Obj) return false;
    std::set<std::string> keys;
    for (const ThroughRow& t : route_through_markets(r)) keys.insert(t.o + "|" + t.d);
    for (const auto& e : tp.as_object()) { if (!keys.count(e.first)) return false; if (!num_triple_positive(e.second)) return false; }
    return true;
}

void Game::do_create_route(const std::string& p, const Value& args) {
    std::vector<std::string> stops = strings_of(at(args, "Airports"));
    const std::string rid = str(args, "Route");
    std::string prob;
    if (route_problems(p, stops, str(args, "Type"), true, prob)) { log_message(p, "Route " + rid + " not created: " + prob); return; }
    Date d = cur_date();
    Object r;
    r["Id"] = Value(rid); r["Owner"] = Value(p); r["Name"] = at(args, "Name"); r["Type"] = at(args, "Type");
    r["Airports"] = at(args, "Airports"); r["Prices"] = Value(Array()); r["Created"] = date_value(d.y, d.m, d.d);
    const Value* sp = get(args, "Spacing");
    r["Spacing"] = Value(sp ? truthy(*sp) : true);
    const Value* pa = get(args, "PolicyAircraft");
    r["PolicyAircraft"] = pa ? *pa : Value(0);
    if (truthy(get(args, "Express"))) r["Express"] = Value(true);
    if (truthy(get(args, "KeepLast"))) r["KeepLast"] = Value(true);   // to-do 533
    if (truthy(get(args, "MadeBy"))) r["MadeBy"] = at(args, "MadeBy");
    if (truthy(get(args, "Reposition"))) r["Reposition"] = Value(true);
    Value rv(std::move(r));
    Array prices;
    for (const auto& pr : route_leg_pairs(rv)) {
        const Market& mp = market_params(pr.first, pr.second, d.y, d.m);
        prices.push_back(v3_value(V3{round_price(mp.Pref[0]), round_price(mp.Pref[1]), round_price(mp.Pref[2])}));
    }
    put(rv, "Prices", Value(std::move(prices)));
    Object tp;
    for (const ThroughRow& t : route_through_markets(rv)) {
        const Market& mp = market_params(t.o, t.d, d.y, d.m);
        tp[t.o + "|" + t.d] = v3_value(V3{round_price(mp.Pref[0]), round_price(mp.Pref[1]), round_price(mp.Pref[2])});
    }
    put(rv, "ThroughPrices", Value(std::move(tp)));
    std::string how = "Prices set to reference fares.";
    const Value* given = get(args, "Prices");
    if (truthy(given) && valid_prices_q(rv, *given)) {
        Array out;
        for (const Value& leg : given->as_array()) {
            const Array& a = leg.as_array();
            out.push_back(v3_value(V3{round_price(a[0].as_double()), round_price(a[1].as_double()), round_price(a[2].as_double())}));
        }
        put(rv, "Prices", Value(std::move(out)));
        std::string why = opt_s(args, "PricesWhy");
        how = "Prices set to " + (why.empty() ? std::string("the fares given") : why) + ".";
    }
    S("routes").as_object()[rid] = std::move(rv);
    log_message(p, "Route " + route_label(rid) + ", created. " + how);
}

std::string Game::orders_for_text(const std::string& p, const std::string& rid) const {
    std::vector<std::string> os;
    for (const auto& e : S("orders").as_object()) if (opt_s(e.second, "Player") == p && opt_s(e.second, "Route") == rid) os.push_back(str(e.second, "Id"));
    if (os.empty()) return "";
    std::sort(os.begin(), os.end());
    bool one = os.size() == 1;
    return "; " + join(os, ", ") + " on order " + (one ? "names" : "name") + " it as " + (one ? "its" : "their") +
           " route on delivery: once it is deleted, " + (one ? "it waits" : "they wait") +
           " at home when delivered unless you choose another route in the Fleet page's On order list";
}
std::string Game::delete_route(const std::string& p, const std::string& rid) {
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    Object args; args["Route"] = Value(rid);
    queue_action(p, "DeleteRoute", Value(std::move(args)));
    return "Queued: delete route " + rid + orders_for_text(p, rid);
}
void Game::do_delete_route(const std::string& p, const std::string& rid) {
    std::vector<std::string> users;
    for (const auto& e : S("aircraft").as_object()) if (str(e.second, "Route") == rid) users.push_back(e.first);
    if (!route_owned_q(p, rid)) return;
    if (!users.empty()) { log_message(p, "Route " + rid + " not deleted: aircraft " + join(users, ", ") + " still assigned."); return; }
    analysis_note_closed(rid);
    std::string tail = orders_for_text(p, rid);
    std::string tag = route_tag(rid);
    S("routes").as_object().erase(rid);
    log_message(p, "Route " + tag + " deleted" + tail + ".");
}

std::string Game::set_route_prices(const std::string& p, const std::string& rid, const Value& prices, const Value* through) {
    Value th = through && !through->is_null() ? *through : Value(Object());
    if (!route_owned_q(p, rid)) return reject("no route " + rid + " belonging to " + player_name(p));
    const Value& r = at(S("routes"), rid);
    if (!valid_prices_q(r, prices)) return reject("give one [first, economy, cargo] list of positive prices per leg");
    if (!valid_through_prices_q(r, th)) return reject("through prices must be {\"FROM|TO\": [first, economy, cargo], ...} for through markets of the route");
    Array pr;
    for (const Value& x : prices.as_array()) { const Array& a = x.as_array(); pr.push_back(v3_value(V3{a[0].as_double(), a[1].as_double(), a[2].as_double()})); }
    Object tho;
    for (const auto& e : th.as_object()) { const Array& a = e.second.as_array(); tho[e.first] = v3_value(V3{a[0].as_double(), a[1].as_double(), a[2].as_double()}); }
    Object args; args["Route"] = Value(rid); args["Prices"] = Value(std::move(pr)); args["Through"] = Value(std::move(tho));
    queue_action(p, "SetPrices", Value(std::move(args)));
    return "Queued: new prices for " + rid;
}
std::string Game::optimize_route_prices(const std::string& p, const std::string& rid) {
    bool ok = route_owned_q(p, rid);
    if (!ok) for (const Value* q : queued_actions(p, "CreateRoute")) if (arg_s(*q, "Route") == rid) ok = true;
    if (!ok) return reject("no route " + rid + " belonging to " + player_name(p));
    Object args; args["Route"] = Value(rid);
    queue_action(p, "OptimizeRoute", Value(std::move(args)));
    return "Queued: optimize prices of " + rid;
}
std::string Game::optimize_all_now(const std::string& p) {
    if (!active_player_q(p)) return reject("player is not active");
    if (routes_of(p).empty()) return reject("no routes to optimize: create a route first (Routes page)");
    if (!queued_actions(p, "OptimizeAll").empty()) return reject("already queued for the end of today");
    queue_action(p, "OptimizeAll", Value(Object()));
    return "Queued: optimize the prices of all your routes at the end of today";
}
std::string Game::set_optimization_schedule(const std::string& p, const Value& months) {
    if (!has(S("players"), p)) return reject("unknown player");
    if (months.type() != Value::Int || months.as_int() < 0) return reject("give a whole number of months, 0 or more");
    Object args; args["Months"] = months;
    queue_action(p, "Schedule", Value(std::move(args)));
    return months.as_int() == 0 ? "Queued: automatic optimization off" : "Queued: optimize now and every " + std::to_string(months.as_int()) + " month(s)";
}
void Game::do_schedule(const std::string& p, const Value& k) {
    put(at(S("players"), p), "OptimizeEvery", k);
    if (k.as_int() > 0) {
        optimize_all_routes(p);
        put(at(S("players"), p), "NextOptimize", Value((int64_t)cur_month_index() + k.as_int()));
        log_message(p, player_name(p) + ": prices optimized; next automatic optimization in " + std::to_string(k.as_int()) + " month(s).");
    }
    else log_message(p, player_name(p) + ": automatic price optimization switched off.");
}
void Game::do_set_prices(const std::string& p, const Value& args) {
    const std::string rid = str(args, "Route");
    if (!(route_owned_q(p, rid) && valid_prices_q(at(S("routes"), rid), at(args, "Prices")))) return;
    Value& r = at(S("routes"), rid);
    put(r, "Prices", at(args, "Prices"));
    const Value* th = get(args, "Through");
    if (th && th->type() == Value::Obj && valid_through_prices_q(r, *th)) {
        Value merged = has(r, "ThroughPrices") ? at(r, "ThroughPrices") : Value(Object());
        for (const auto& e : th->as_object()) merged.as_object()[e.first] = e.second;
        put(r, "ThroughPrices", std::move(merged));
    }
    double cap = fare_cap_factor(cur_date().y);
    std::string capt;
    if (cap < INFINITY) { char buf[64]; snprintf(buf, sizeof buf, "%g", cap); capt = std::string(" (Fares are regulated: nothing above ") + buf + " times the reference fare is charged.)"; }
    log_message(p, "New prices in effect on route " + rid + "." + capt);
}

// ===================================================================== rights.py
// federation stage F0: the questions about airports go through the airport seam; the classic airports answer with the
// rules as they were (classic_...)
namespace {
struct ClassicAirports : AirportSeam {
    const char* name() const override { return "classic"; }
    int64_t slots(const Game& g, const std::string& code) const override { return g.classic_airport_slots(code); }
    double access_price(const Game& g, const std::string& code, int yr) const override { return g.classic_landing_rights_price(code, yr); }
    int access_delay_months(const Game& g, Date date) const override { return g.classic_rights_delay_months(date); }
    double departure_fee(const Game& g, const std::string& typ, int yr) const override { return g.classic_departure_cost(typ, yr); }
};
}
const AirportSeam& classic_airports() { static const ClassicAirports a; return a; }
double Game::landing_rights_price(const std::string& code, int yr) const { return airport_seam_->access_price(*this, code, yr); }
int Game::rights_delay_months(Date date) const { return airport_seam_->access_delay_months(*this, date); }
int64_t Game::airport_slots(const std::string& code) const { return airport_seam_->slots(*this, code); }
double Game::classic_landing_rights_price(const std::string& code, int yr) const {
    if (yr == 0) yr = cur_date().y;
    const Value& lr = cfg("LandingRights");
    const Value* upd = get(lr, "UpdatePopulationRatioYearly");
    double t = (upd && upd->type() == Value::Bool && upd->as_bool()) ? (double)yr : (double)MODEL_YEAR;
    const Airport& base = airport(str(lr, "BaselineCity"));
    double ratio = city_population(code, t) / pop_at(base.real_pop, t);
    std::string by = opt_s(lr, "PriceBy");
    if (by != "population") ratio *= xpow(ratio_at(airport(code).income, t) / ratio_at(base.real_income, t), income_power());
    return (double)py_round_int(std::max(num(lr, "MinimumPrice"), num(lr, "BaselinePrice") * ratio) * price_level(yr));
}
int Game::classic_rights_delay_months(Date date) const {
    const Value& rd = cfg("RightsDelay");
    int k = month_index(date);
    if (k <= inum(rd, "InitialMonths")) return (int)inum(rd, "InitialDelay");
    return (int)std::min(inum(rd, "MaxDelay"), inum(rd, "InitialDelay") + k - inum(rd, "InitialMonths"));
}
const Value* Game::rights_record(const std::string& p, const std::string& code) const {
    for (const auto& e : S("rights").as_object()) if (str(e.second, "Player") == p && str(e.second, "Airport") == code) return &e.second;
    return nullptr;
}
int64_t Game::slots_used(const std::string& code) const {
    int64_t n = 0;
    for (const auto& e : S("rights").as_object()) if (str(e.second, "Airport") == code) n++;
    for (const auto& e : S("auctions").as_object()) if (str(e.second, "Airport") == code && str(e.second, "Status") == "Open") n++;
    for (const Value& q : S("queue").as_array())
        if (str(q, "Action") == "BuyRights" && arg_s(q, "Airport") == code && !truthy(get(at(q, "Args"), "Draft"))) n++;
    return n;
}
int64_t Game::classic_airport_slots(const std::string&) const { return inum(cfg("LandingRights"), "SlotsPerAirport"); }
bool Game::purchasable_q(const std::string& p, const std::string& code) const {
    return airports_.count(code) && code != home_base(p) && airport_open_q(code, cur_date().y) && !rights_held_q(p, code) &&
           slots_used(code) < airport_slots(code);
}
bool Game::bought_rights_this_month_q(const std::string& p) const {
    const Value* b = get(at(S("players"), p), "BoughtThisMonth");
    if (b && b->type() == Value::Bool && b->as_bool()) return true;
    // build 104: a second choice queued alone leaves the first choice open
    for (const Value* q : queued_actions(p, "BuyRights")) if (!truthy(get(at(*q, "Args"), "Backup"))) return true;
    return false;
}
bool Game::draft_day_q() const {
    Date d = cur_date(); Date sd = date_of(cfg("StartDate"));
    return d.d == 1 || (d.y == sd.y && d.m == sd.m && d.d == sd.d);
}
static uint64_t powmod(uint64_t b, uint64_t e, uint64_t m) {
    uint64_t r = 1 % m; b %= m;
    while (e) { if (e & 1) r = (unsigned __int128)r * b % m; b = (unsigned __int128)b * b % m; e >>= 1; }
    return r;
}
std::vector<std::string> Game::draft_order(int mi) const {
    const uint64_t m = 2147483647ULL;
    int64_t seed = 1;
    if (const Value* rs = get(config(), "RandomSeed")) seed = rs->as_int();
    // Python: max(1, 48271 * seed % m) * pow(16807, 64 * max(0, mi), m) % m   (seed may be any whole number)
    __int128 prod = (__int128)48271 * seed;
    int64_t first = (int64_t)(((prod % (__int128)m) + (__int128)m) % (__int128)m);
    uint64_t s = (unsigned __int128)(uint64_t)std::max<int64_t>(1, first) * powmod(16807, (uint64_t)64 * (uint64_t)std::max(0, mi), m) % m;
    std::vector<std::string> ids;
    for (const auto& e : S("players").as_object()) ids.push_back(e.first);
    for (int i = (int)ids.size() - 1; i > 0; i--) {
        s = 16807 * s % m;
        uint64_t j = s * (uint64_t)(i + 1) / m;
        std::swap(ids[i], ids[j]);
    }
    std::vector<std::string> out;
    for (const std::string& p : ids) if (active_player_q(p)) out.push_back(p);
    return out;
}
std::string Game::draft_order_text() const {
    std::vector<std::string> names;
    for (const std::string& p : draft_order(cur_month_index())) names.push_back(player_name(p));
    return join(names, ", ");
}
// the airport-selection lock belongs to the pages (S.locks is not saved): the engine has none
const Value* Game::lock_selection() const { return nullptr; }
void Game::clear_selection(const std::string*) {}

std::string Game::first_pick(const std::string& p) const {
    for (const Value* q : queued_actions(p, "BuyRights")) { const Value& a = at(*q, "Args"); if (truthy(get(a, "Draft")) && !truthy(get(a, "Backup"))) return str(a, "Airport"); }
    return "";
}
std::string Game::second_pick(const std::string& p) const {
    for (const Value* q : queued_actions(p, "BuyRights")) { const Value& a = at(*q, "Args"); if (truthy(get(a, "Backup"))) return str(a, "Airport"); }
    return "";
}
bool Game::second_choice_open_q(const std::string& p) const {
    const Value* b = get(at(S("players"), p), "BoughtThisMonth");
    bool bought = b && b->type() == Value::Bool && b->as_bool();
    return draft_day_q() && human_q(p) && !bought && second_pick(p).empty();
}
static const char* NOT_AVAILABLE = " is not available: its slots are taken, you hold it already, or it has not opened yet (see its row on the Airports page)";
std::string Game::buy_second_choice(const std::string& p, const std::string& code) {
    std::string first = first_pick(p);
    if (!active_player_q(p)) return reject("player is not active");
    if (!airports_.count(code)) return reject("unknown airport " + code + ": use a code from the Airports page, or Find an airport");
    if (!second_choice_open_q(p)) return reject("a second choice is queued only on the 1st of a month, before the draft (and only one)");
    if (code == first) return reject(code + " is your pick already: choose another airport as the second choice");
    if (!purchasable_q(p, code)) return reject(code + NOT_AVAILABLE);
    if (has(at(S("players"), p), "RedDeadline")) return reject("no landing rights while cash is below zero: bring cash back above zero first");
    double extra = std::max(0.0, landing_rights_price(code) - (first.empty() ? 0.0 : landing_rights_price(first)));
    if (extra > 0) { std::string sc = short_of_cash(p, extra); if (!sc.empty()) return sc; }
    Object args; args["Airport"] = Value(code); args["Draft"] = Value(true); args["Backup"] = Value(true);
    queue_action(p, "BuyRights", Value(std::move(args)));
    if (first.empty())
        return "Queued as your second choice: landing rights at " + airport_label(code) + " for about " + fmt_money(landing_rights_price(code)) +
               ", bought at your turn in today's draft only if your first choice is full by then (with no first choice, it is bought as one; order: " +
               draft_order_text() + ")";
    return "Queued as your second choice: landing rights at " + airport_label(code) + " for about " + fmt_money(landing_rights_price(code)) +
           ", bought at your turn in today's draft only if an airline before you takes the last slot at " + first + " (order: " + draft_order_text() + ")";
}
std::string Game::buy_landing_rights(const std::string& p, const std::string& code, bool second) {
    if (second) return buy_second_choice(p, code);
    bool exists = airports_.count(code) > 0;
    double price = exists ? landing_rights_price(code) : 0;
    const Value* lock = lock_selection();
    std::string res;
    if (!active_player_q(p)) res = reject("player is not active");
    else if (!exists) res = reject("unknown airport " + code + ": use a code from the Airports page, or Find an airport");
    else if (bought_rights_this_month_q(p)) res = reject("landing rights may be bought only once per month: buy the next airport next month");
    else if (lock && lock->type() == Value::Str && lock->as_string() != p)
        res = reject(player_name(lock->as_string()) + " is selecting an airport; please wait until they buy one or cancel");
    else if (code == second_pick(p)) res = reject(code + " is your second choice already: choose another airport as the first choice");
    else if (!purchasable_q(p, code)) res = reject(code + NOT_AVAILABLE);
    else if (has(at(S("players"), p), "RedDeadline"))
        res = reject("no landing rights while cash is below zero: bring cash back above zero first (sell an aircraft, or wait for revenue)");
    else {
        std::string sc = short_of_cash(p, price);
        if (!sc.empty()) res = sc;
        else {
            bool pick = draft_day_q() && human_q(p);
            Object args; args["Airport"] = Value(code);
            if (pick) args["Draft"] = Value(true);
            queue_action(p, "BuyRights", Value(std::move(args)));
            res = "Queued: landing rights at " + airport_label(code) + " for about " + fmt_money(price);
            if (pick) res += "; bought at your turn in today's draft (order: " + draft_order_text() + ")";
            Date d = cur_date();
            int y = d.y, m = d.m;
            add_months(y, m, rights_delay_months(d));
            Date end = date_of(cfg("EndDate"));
            if (days_from_civil(Date{y, m, 1}) > days_from_civil(end))
                res += "; note: they become usable on " + date_string(y, m, 1) + ", after this game ends on " + date_string(end.y, end.m, end.d) +
                       ", so no route can use them (cancel it on the Fleet page's queue if you did not mean to)";
        }
    }
    clear_selection(&p);
    return res;
}

void Game::note_rights_lost(const std::string& p, const std::string& code, const std::string& why) {
    log_message(p, "Landing rights at " + code + " not bought: " + why + ".");
    Value& pl = at(S("players"), p);
    const Value* n = get(pl, "RightsLostN");
    const Value* l = get(pl, "RightsLost");
    int64_t cnt = n ? n->as_int() : (l ? (int64_t)l->as_array().size() : 0);
    put(pl, "RightsLostN", Value(cnt + 1));
    if (!has(pl, "RightsLost")) put(pl, "RightsLost", Value(Array()));
    Array& lost = at(pl, "RightsLost").as_array();
    Date d = cur_date();
    Object rec; rec["Airport"] = Value(code); rec["Date"] = date_value(d.y, d.m, d.d); rec["Why"] = Value(why);
    lost.push_back(Value(std::move(rec)));
    if (lost.size() > 10) lost.erase(lost.begin(), lost.end() - 10);
}
std::string Game::grant_rights(const std::string& p, const std::string& code, const Value& price, Date purchased, Date effective) {
    std::string rid = next_id("Rights", "LR");
    Object r;
    r["Id"] = Value(rid); r["Player"] = Value(p); r["Airport"] = Value(code); r["Price"] = price;
    r["Purchased"] = date_value(purchased.y, purchased.m, purchased.d); r["Effective"] = date_value(effective.y, effective.m, effective.d);
    S("rights").as_object()[rid] = Value(std::move(r));
    return rid;
}
void Game::do_buy_rights(const std::string& p, const std::string& code) {
    double price = landing_rights_price(code);
    Date date = cur_date();
    if (!active_player_q(p)) return;
    const Value* b = get(at(S("players"), p), "BoughtThisMonth");
    if (b && b->type() == Value::Bool && b->as_bool()) note_rights_lost(p, code, "already bought this month");
    else if (rights_held_q(p, code)) note_rights_lost(p, code, "already held");
    else if (slots_used(code) >= airport_slots(code)) note_rights_lost(p, code, "no slot left");
    else if (num(at(S("players"), p), "Cash") < price) note_rights_lost(p, code, "not enough cash");
    else {
        int delay = rights_delay_months(date);
        int y = date.y, m = date.m;
        add_months(y, m, delay);
        grant_rights(p, code, Value(price), date, Date{y, m, 1});
        put(at(S("players"), p), "BoughtThisMonth", Value(true));
        adjust_cash(p, -price, "LandingRights", "Bought rights at " + code);
        log_message(p, player_name(p) + " bought landing rights at " + airport_label(code) + " for " + fmt_money(price) + "; usable from " +
                       date_string(y, m, 1) + " (" + std::to_string(delay) + "-month delay).");
    }
}

std::string Game::sell_landing_slot(const std::string& p, const std::string& code) {
    if (!active_player_q(p)) return reject("player is not active");
    if (code == home_base(p)) return reject("home-base rights cannot be sold");
    if (!rights_record(p, code)) return reject(player_name(p) + " holds no slot at " + code);
    for (const Value* r : routes_of(p)) if (in(strings_of(at(*r, "Airports")), code)) return reject("delete the routes that use " + code + " first");
    Object args; args["Airport"] = Value(code);
    queue_action(p, "SellSlot", Value(std::move(args)));
    return "Queued: auction of your slot at " + code;
}
std::vector<std::string> Game::eligible_bidders(const std::string& aid) const {
    const Value& a = at(S("auctions"), aid);
    std::vector<std::string> out;
    for (const std::string& p : player_ids()) if (active_player_q(p) && p != str(a, "Seller") && !rights_held_q(p, str(a, "Airport"))) out.push_back(p);
    return out;
}
std::string Game::place_bid(const std::string& p, const std::string& aid, double amount) {
    const Value* a = get(S("auctions"), aid);
    if (!a || str(*a, "Status") != "Open") return reject("no open auction " + aid);
    if (!in(eligible_bidders(aid), p)) return reject(player_name(p) + " cannot bid in auction " + aid);
    if (amount <= num(*a, "BankBid")) return reject("the bank already bids " + fmt_money(num(*a, "BankBid")) + ": bid more than that");
    { std::string sc = short_of_cash(p, amount); if (!sc.empty()) return sc; }
    Object args; args["Auction"] = Value(aid); args["Amount"] = Value(amount);
    queue_action(p, "Bid", Value(std::move(args)));
    return "Queued: bid " + fmt_money(amount) + " in " + aid;
}
std::string Game::pass_auction(const std::string& p, const std::string& aid) {
    if (!has(S("auctions"), aid)) return reject("no auction " + aid);
    Object args; args["Auction"] = Value(aid);
    queue_action(p, "Pass", Value(std::move(args)));
    return "Queued: pass in " + aid;
}
void Game::do_sell_slot(const std::string& p, const std::string& code) {
    const Value* r = rights_record(p, code);
    if (!auctions_on_q()) { log_message(p, "No slot sold at " + code + ": this game has no auctions."); return; }
    if (!r) { log_message(p, "No slot at " + code + " to sell."); return; }
    for (const Value* rt : routes_of(p)) if (in(strings_of(at(*rt, "Airports")), code)) { log_message(p, "Slot at " + code + " not sold: routes still use it."); return; }
    double price = num(*r, "Price");
    std::string id = str(*r, "Id");
    S("rights").as_object().erase(id);
    open_auction(p, code, price);
}
void Game::do_bid(const std::string& p, const std::string& aid, double amount) {
    Value* a = get(S("auctions"), aid);
    if (!(a && str(*a, "Status") == "Open" && in(eligible_bidders(aid), p))) return;
    Array bids;
    for (const Value& b : at(*a, "Bids").as_array()) if (b.as_array()[0].as_string() != p) bids.push_back(b);
    bids.push_back(Value(Array{Value(p), Value(amount), Value(inum(S("counters"), "Queue"))}));
    put(*a, "Bids", Value(std::move(bids)));
    Array passed;
    for (const Value& x : at(*a, "Passed").as_array()) if (x.as_string() != p) passed.push_back(x);
    put(*a, "Passed", Value(std::move(passed)));
    log_message(p, player_name(p) + " bid " + fmt_money(amount) + " in auction " + aid + ".");
}
void Game::do_pass(const std::string& p, const std::string& aid) {
    Value* a = get(S("auctions"), aid);
    if (!(a && str(*a, "Status") == "Open")) return;
    bool there = false;
    for (const Value& x : at(*a, "Passed").as_array()) if (x.as_string() == p) there = true;
    if (!there) at(*a, "Passed").as_array().push_back(Value(p));
    Array bids;
    for (const Value& b : at(*a, "Bids").as_array()) if (b.as_array()[0].as_string() != p) bids.push_back(b);
    put(*a, "Bids", Value(std::move(bids)));
}

// ---------- ai.landing_rights_draft: the monthly draft ----------
void Game::landing_rights_draft() {
    if (game_over_q() || !draft_day_q()) return;
    std::vector<std::string> order = draft_order(cur_month_index());
    clear_selection(nullptr);
    expire_rights_lost();
    // take_queued("BuyRights"): out of the queue, in queue order
    Array waiting, rest;
    for (Value& q : S("queue").as_array()) (str(q, "Action") == "BuyRights" ? waiting : rest).push_back(std::move(q));
    S("queue").as_array() = std::move(rest);
    std::stable_sort(waiting.begin(), waiting.end(), [](const Value& a, const Value& b) { return inum(a, "Seq") < inum(b, "Seq"); });
    std::map<std::string, std::vector<std::string>> taken;
    std::vector<std::string> lines;
    bool news = false;
    for (const std::string& p : order) {
        std::vector<std::string> full;
        std::vector<Value*> picks, backups;
        for (Value& x : waiting) if (str(x, "Player") == p) (truthy(get(at(x, "Args"), "Backup")) ? backups : picks).push_back(&x);
        bool bought = false;
        std::vector<Value*> all = picks;
        all.insert(all.end(), backups.begin(), backups.end());
        for (Value* q : all) {
            const std::string code = arg_s(*q, "Airport");
            bool second = truthy(get(at(*q, "Args"), "Backup"));
            if (second && bought) log_message(p, "Second choice " + code + " not needed: your pick was bought in this month's draft.");
            else if (purchasable_q(p, code)) {
                Value qq = *q;
                at(qq, "Args").as_object().erase("Draft");
                at(qq, "Args").as_object().erase("Backup");
                next_number("Queue");
                put(qq, "Seq", Value(inum(S("counters"), "Queue")));
                S("queue").as_array().push_back(std::move(qq));
                bought = true;
                if (second && !full.empty())
                    log_message(p, "Landing rights: " + join(full, ", ") + " was full at your turn, so your second choice, " + code + ", is bought.");
            }
            else {
                full.push_back(code);
                std::vector<std::string> by;
                auto it = taken.find(code);
                if (it != taken.end()) for (const std::string& x : it->second) by.push_back(player_name(x));
                std::string a = by.empty() ? "no slot was left" : (by.size() == 1 ? "the last slot went to " : "the last slots went to ") + join(by, " and ");
                std::string b = (!backups.empty() && !second) ? "Your second choice is tried next" : "You may buy landing rights at another airport this month";
                note_rights_lost(p, code, a + " earlier in this month's draft. " + b);
            }
        }
        if (queued_actions(p, "BuyRights").empty() && rights_orders_on(p)) rights_draft_turn(p);
        std::vector<std::string> got;
        for (const Value* q : queued_actions(p, "BuyRights")) got.push_back(arg_s(*q, "Airport"));
        for (const std::string& c : got) taken[c].push_back(p);
        news = news || !got.empty() || !full.empty();
        lines.push_back(std::to_string(lines.size() + 1) + ". " + player_name(p) + ": " + (got.empty() ? "no purchase" : join(got, ", ")) +
                        (full.empty() ? "" : " (" + join(full, ", ") + " was full)"));
    }
    if (order.size() > 1 && news) {
        Date d = cur_date();
        log_message("ALL", "Landing-rights draft for " + date_string(d.y, d.m) + ": " + join(lines, "; ") + ".");
    }
}

// ===================================================================== fleet.py: rivals on an order's route
void Game::note_order_rivals(const std::string& p) {
    if (!human_q(p)) return;
    std::vector<std::string> mine;
    for (const Value* o : orders_of(p)) { std::string r = opt_s(*o, "Route"); if (!r.empty() && has(S("routes"), r)) mine.push_back(str(*o, "Id")); }
    if (mine.empty()) return;
    typedef std::pair<std::string, std::string> PK;
    auto key = [](const std::pair<std::string, std::string>& pr) { return pr.first < pr.second ? pr : PK(pr.second, pr.first); };
    std::map<PK, std::set<std::string>> rivals;
    for (const auto& e : S("aircraft").as_object()) {
        const Value& a = e.second;
        const std::string& rid = str(a, "Route");
        if (str(a, "Owner") == p || rid.empty() || str(a, "Status") == "Blocked") continue;
        const Value* r = get(S("routes"), rid);
        if (!r) continue;
        for (const auto& pr : route_leg_pairs(*r)) rivals[key(pr)].insert(str(a, "Owner"));
    }
    for (const std::string& oid : mine) {
        Value& o = at(S("orders"), oid);
        const std::string rid = str(o, "Route");
        std::set<PK> pairs;
        for (const auto& pr : route_leg_pairs(at(S("routes"), rid))) pairs.insert(key(pr));
        std::set<std::string> now;
        for (const PK& k : pairs) { auto it = rivals.find(k); if (it != rivals.end()) now.insert(it->second.begin(), it->second.end()); }
        bool had = has(o, "Rivals") && !at(o, "Rivals").is_null();
        std::vector<std::string> was = had ? strings_of(at(o, "Rivals")) : std::vector<std::string>();
        Array nv; for (const std::string& x : now) nv.push_back(Value(x));
        put(o, "Rivals", Value(std::move(nv)));
        std::vector<std::string> fresh;
        if (had) for (const std::string& x : now) if (!in(was, x)) fresh.push_back(x);
        if (fresh.empty()) continue;
        std::vector<std::string> on, names;
        for (const PK& k : pairs) {
            auto it = rivals.find(k);
            bool any = false;
            if (it != rivals.end()) for (const std::string& x : fresh) if (it->second.count(x)) any = true;
            if (any) on.push_back(k.first + "-" + k.second);
        }
        std::sort(on.begin(), on.end());
        for (const std::string& x : fresh) names.push_back(player_name(x));
        Date d = cur_date();
        std::string note = join(names, " and ") + " began flying " + join(on, ", ") + " on " + date_string(d.y, d.m, d.d);
        put(o, "RivalNote", Value(note));
        log_message(p, "Order " + oid + " (" + str(o, "Type") + ") joins route " + route_text(p, rid) + " on delivery: " + note +
                       "; the route's estimate may have fallen (Routes page, Route outlook).");
    }
}

// ---------- policy.py: repositioning flights and replaced routes are deleted once nothing flies them ----------
void Game::tidy_ferries(const std::string& p) {
    const Value* flv = get(at(S("players"), p), "PolicyFerries");
    if (!truthy(flv)) return;
    std::vector<std::string> fl = strings_of(*flv);
    std::set<std::string> queued;
    for (const Value& q : S("queue").as_array())
        if (str(q, "Player") == p && (str(q, "Action") == "AssignRoute" || str(q, "Action") == "CreateRoute")) queued.insert(arg_s(q, "Route"));
    Array keep;
    for (const std::string& rid : fl) {
        bool used = queued.count(rid) > 0;
        if (!used) for (const auto& e : S("aircraft").as_object()) {
            const Value& a = e.second;
            if (str(a, "Route") == rid || opt_s(a, "NextRoute") == rid) { used = true; break; }
            for (const Value& x : at(a, "Pending").as_array()) if (opt_s(at(x, "Args"), "Route") == rid) used = true;
            if (used) break;
        }
        if (used) keep.push_back(Value(rid));
        else if (route_owned_q(p, rid) && queued_actions(p, "DeleteRoute").empty()) delete_route(p, rid);
        else if (route_owned_q(p, rid)) keep.push_back(Value(rid));
    }
    put(at(S("players"), p), "PolicyFerries", Value(std::move(keep)));
}
void Game::tidy_retired(const std::string& p) {
    const Value* flv = get(at(S("players"), p), "PolicyRetire");
    if (!truthy(flv)) return;
    std::vector<std::string> fl = strings_of(*flv);
    Array keep;
    for (const std::string& rid : fl) {
        if (!route_owned_q(p, rid)) continue;
        bool used = false;
        for (const auto& e : S("aircraft").as_object()) {
            const Value& a = e.second;
            if (str(a, "Route") == rid || opt_s(a, "NextRoute") == rid || opt_s(a, "ThenRoute") == rid) used = true;
            for (const Value& x : at(a, "Pending").as_array()) if (opt_s(at(x, "Args"), "Route") == rid) used = true;
        }
        for (const Value& q : S("queue").as_array()) if (str(q, "Player") == p && str(q, "Action") == "AssignRoute" && opt_s(at(q, "Args"), "Route") == rid) used = true;
        if (used) { keep.push_back(Value(rid)); continue; }
        bool deleting = false;
        for (const Value* q : queued_actions(p, "DeleteRoute")) if (opt_s(at(*q, "Args"), "Route") == rid) deleting = true;
        if (!deleting) delete_route(p, rid);
        keep.push_back(Value(rid));
    }
    put(at(S("players"), p), "PolicyRetire", Value(std::move(keep)));
}

void Game::analysis_note_closed(const std::string& rid) {
    Value& rec = S("analysis");
    if (rec.type() != Value::Obj || !has(rec, "On")) throw NotPorted("a route deleted before the analysis record was begun");
    const Value* r = get(S("routes"), rid);
    if (!truthy(get(rec, "On")) || !r) return;
    std::set<std::pair<std::string, std::string>> seen;
    double miles = 0.0;
    for (const auto& pr : route_leg_pairs(*r)) {
        auto k = pr.first < pr.second ? pr : std::make_pair(pr.second, pr.first);
        if (seen.insert(k).second) miles += distance(pr.first, pr.second);
    }
    if (!has(rec, "Closed")) put(rec, "Closed", Value(Object()));
    Object c; c["Name"] = at(*r, "Name"); c["Airports"] = at(*r, "Airports"); c["Miles"] = Value(py_round_int(miles));
    at(rec, "Closed").as_object()[rid] = Value(std::move(c));
}

}  // namespace asim
