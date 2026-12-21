// AirlineSim C++ engine (to-do 452), step 2. day.cpp: simulation.py's day: the clock, the aircraft moving through the day,
// and the settlement of the day's departures (who flies, what they pay, what it costs), line for line as the Python.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <set>

namespace asim {

static const V3 ZERO3{0.0, 0.0, 0.0};
static double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
static V3 v3_or_zero(const Value* v) { return truthy(v) ? v3(*v) : ZERO3; }
static double psum(const std::vector<double>& v) { double t = 0.0; for (double x : v) t = t + x; return t; }
static bool contains(const std::vector<std::string>& v, const std::string& x) { return std::find(v.begin(), v.end(), x) != v.end(); }

bool Game::game_over_q() const { return truthy(get(S("clock"), "GameOver")); }

int Game::advance_days(int n) {
    if (!checked_) refuse_unported();
    int k = 0;
    while (k < n && !game_over_q()) k += advance_step(n - k);
    return k;
}

int Game::advance_days_checked_step(int limit) {
    if (!checked_) refuse_unported();
    return game_over_q() ? 0 : advance_step(limit);
}

int Game::advance_step(int limit) {
    if (!truthy(get(S("clock"), "Started"))) put(S("clock"), "Started", Value(true));
    int k = 1;
    if (flow_on_q()) k = flow_run_period(limit);
    else advance_one_day();
    note_stranded();
    return k;
}

// ---------- an airline that cannot earn anything ----------
bool Game::stranded_q(const Value& a) const {
    const std::string& st = str(a, "Status");
    if (st == "Blocked") return true;
    const std::string& note = str(a, "Note");
    return st == "Idle" && str(a, "Route").empty() && !note.empty() && note.rfind("Taken off route by owner", 0) != 0;
}
bool Game::stranded_text(const std::string& p, std::string& why) {
    const Value& pl = at(S("players"), p);
    if (truthy(get(pl, "Bankrupt")) || gets(pl, "Type") == "Inactive") return false;
    size_t mine = aircraft_of(p).size();
    if (!mine) {
        for (const auto& e : S("orders").as_object()) if (str(e.second, "Player") == p) return false;
        int yr = cur_date().y;
        bool have = false; std::string lt; double lp = 0.0;
        for (const std::string& t : available_types(yr)) { double pr = aircraft_price(t, yr); if (!have || pr < lp) { have = true; lt = t; lp = pr; } }
        if (!have || num(pl, "Cash") >= lp) return false;
        why = "it has no aircraft, none on order, and its cash (" + fmt_money(num(pl, "Cash")) + ") is less than the cheapest aircraft on sale (" +
              lt + ", " + fmt_money(lp) + ")";
        return true;
    }
    const Value* since = get(pl, "StrandedIdleSince");
    std::vector<std::string> held = held_airports(p), eff = effective_airports(p);
    for (const std::string& c : held) if (!contains(eff, c)) return false;
    if (since && !since->is_null() && cur_day() - since->as_int() >= 30) {
        why = fmt("none of its %d aircraft has flown a route for %lld days", (int)mine, (long long)(cur_day() - since->as_int()));
        return true;
    }
    return false;
}
void Game::note_stranded() {
    int64_t day = cur_day();
    for (const std::string& p : player_ids()) {
        Value& pl = at(S("players"), p);
        std::vector<const Value*> mine = const_cast<const Game*>(this)->aircraft_of(p);
        bool flying = false;
        for (const Value* a : mine) if (!str(*a, "Route").empty() && !stranded_q(*a)) { flying = true; break; }
        bool waiting = false;
        { std::vector<std::string> held = held_airports(p), eff = effective_airports(p);
          for (const std::string& c : held) if (!contains(eff, c)) { waiting = true; break; } }
        if (!mine.empty() && !flying) {
            const Value* s = get(pl, "StrandedIdleSince");
            if (!s || s->is_null() || waiting) put(pl, "StrandedIdleSince", Value(day));
        } else if (has(pl, "StrandedIdleSince")) pl.as_object().erase("StrandedIdleSince");
        std::string why;
        bool is = stranded_text(p, why);
        if (is && !truthy(get(pl, "StrandedSince"))) {
            put(pl, "StrandedSince", Value(day));
            put(pl, "StrandedWhy", Value(why));
            std::string fix = !mine.empty()
                ? "Put an aircraft on a route that its range allows (Routes page; Try a route shows what pays), or buy landing rights within its range (Airports page)."
                : "It can earn nothing until it has an aircraft: it can only wait, or sell landing rights it holds.";
            log_message(p, player_name(p) + " is stranded: " + why + ". " + fix);
        } else if (is) put(pl, "StrandedWhy", Value(why));
        else if (truthy(get(pl, "StrandedSince"))) {
            Date d = civil_from_days(inum(pl, "StrandedSince"));
            log_message(p, player_name(p) + " is no longer stranded (since " + date_string(d.y, d.m, d.d) + ").");
            pl.as_object().erase("StrandedSince");
            pl.as_object().erase("StrandedWhy");
        }
    }
}

void Game::expire_rights_lost() {
    int64_t today = cur_day();
    for (auto& e : S("players").as_object()) {
        Value& pl = e.second;
        if (!truthy(get(pl, "RightsLost"))) continue;
        Array keep;
        for (const Value& x : at(pl, "RightsLost").as_array()) if (days_from_civil(date_of(at(x, "Date"))) >= today) keep.push_back(x);
        if (keep.empty()) pl.as_object().erase("RightsLost"); else at(pl, "RightsLost") = Value(std::move(keep));
    }
}
void Game::advance_one_day() {
    double t0 = now_s();
    int64_t day = cur_day();
    Date date = cur_date();
    if (empty_seats_memory() == 2) { index_.free_seats.clear(); est_epoch_++; }   // to-do 457
    landing_rights_draft();
    if (date.d == 15) { tax_quarter_payment(); tax_annual_return(); }
    if (date.d == 1)
        for (const std::string& t : aircraft_type_names()) {
            const Value& ty = aircraft_type(t);
            int rel = (int)inum(ty, "Release");
            const Value* ls = get(ty, "LastSale");
            if (date.y == rel - 1 && date.m == 7) log_message("ALL", type_announcement_text("soon", t));
            else if (date.y == rel && date.m == 1) log_message("ALL", type_announcement_text("now", t));
            else if (truthy(ls) && date.y == ls->as_int() && date.m == 1) log_message("ALL", type_announcement_text("last", t));
        }
    std::vector<std::string> ids, spaced;
    for (const auto& e : S("aircraft").as_object()) ids.push_back(e.first);
    for (const std::string& aid : ids) if (spacing_applies_q(at(S("aircraft"), aid))) spaced.push_back(aid);
    std::map<std::string, std::vector<Dep>> sd;
    if (!spaced.empty()) sd = process_in_time_order(spaced, day);
    std::vector<Dep> deps;
    for (const std::string& aid : ids) {
        auto it = sd.find(aid);
        std::vector<Dep> mine = it != sd.end() ? std::move(it->second) : process_aircraft_day(aid, day);
        for (Dep& d : mine) deps.push_back(std::move(d));
    }
    double t1 = now_s();
    bool in_flow = flow_.on;
    if (!in_flow) settle_departures(deps, date);
    else {
        // Flow mode: the departures are recorded and their flying costs paid; the period's last day settles its passengers
        flow_record(deps, date);
        if (day >= flow_.day0 + flow_.ndays - 1) { flow_.on = false; flow_settle(); }
    }
    double t2 = now_s();
    // the policies' daily and turn orders: every order is off; what is left is the daily note on each route of its
    // aircraft and its rivals (policy.reprice_on_change, for an airline that sets its own fares). The queue: empty
    if (!in_flow || flow_policies_today(date)) { daily_tick(); turn_tick(); }
    else {
        // flow.mode.guards: on the days the policies do not run, the money guard that cannot wait (Rescue sells or
        // cancels while cash is below zero)
        for (const std::string& p : player_ids()) if (active_player_q(p)) rescue(p);
    }
    process_queue();
    process_auctions();
    check_bankruptcies();
    fleet_check_day();
    Date nd = civil_from_days(day + 1);
    put(S("clock"), "Day", Value(day + 1));
    put(S("clock"), "Date", date_value(nd));
    if (days_from_civil(nd) > days_from_civil(date_of(cfg("EndDate")))) end_game();
    else if (nd.m != date.m) month_start(false);
    double t3 = now_s();
    secs_fly += t1 - t0; secs_settle += t2 - t1; secs_rest += t3 - t2;
}

// ---------- phase 1: move aircraft through the day ----------
std::vector<Dep> Game::process_aircraft_day(const std::string& aid, int64_t day) {
    std::vector<Dep> deps;
    int guard = 0;
    while (guard < 100 && has(S("aircraft"), aid)) {
        guard++;
        Dep d;
        int r = aircraft_step(aid, day, d);
        if (r == 0) break;
        if (r == 2) deps.push_back(std::move(d));
    }
    return deps;
}

int Game::aircraft_step(const std::string& aid, int64_t day, Dep& dep) {
    Value& a = at(S("aircraft"), aid);
    const std::string& st = str(a, "Status");
    if (st == "Flying") {
        if (num(a, "ArriveTime") < (double)(day + 1)) { land_aircraft(aid); return 1; }
        return 0;
    }
    if (st == "Refit") {
        if (num(a, "RefitUntil") < (double)(day + 1)) { finish_refit(aid); return 1; }
        return 0;
    }
    if (st != "Ground" || num(a, "ReadyTime") >= (double)(day + 1)) return 0;
    double t = curfew_adjust(std::max(num(a, "ReadyTime"), (double)day));
    if (t >= (double)(day + 1)) { at(a, "ReadyTime") = Value(t); return 0; }
    double w = std::max(spacing_wait_until(a, t), timetable_wait_until(a, t));
    if (w > t + 1e-9) { at(a, "ReadyTime") = Value(w); return 1; }
    double hrs = 0.0;
    bool have = next_leg_hours(aid, hrs);
    const Value* bd = get(a, "BlockDay");
    double used = (bd ? bd->as_double() : -1e9) == std::floor(t) ? getd(a, "BlockToday", 0.0) : 0.0;
    if (have && used > 0 && used + hrs > ops_cfg().max_block) { at(a, "ReadyTime") = Value(curfew_adjust(std::floor(t) + 1)); return 1; }
    if (!depart_aircraft(aid, t, dep)) return 0;
    Value& a2 = at(S("aircraft"), aid);
    put(a2, "BlockDay", Value((int64_t)std::floor(t)));
    put(a2, "BlockToday", Value(used + dep.hours));
    return 2;
}

double Game::step_time(const std::string& aid, int64_t day) const {
    const Value& a = at(S("aircraft"), aid);
    const std::string& st = str(a, "Status");
    if (st == "Flying") return num(a, "ArriveTime");
    if (st == "Refit") return num(a, "RefitUntil");
    if (st == "Ground") return curfew_adjust(std::max(num(a, "ReadyTime"), (double)day));
    return (double)day;
}

std::map<std::string, std::vector<Dep>> Game::process_in_time_order(const std::vector<std::string>& ids, int64_t day) {
    // the aircraft are kept by their place in ids: the same order of steps as before, without a lookup by name per comparison
    std::map<std::string, std::vector<Dep>> deps;
    const size_t n = ids.size();
    std::vector<int> steps(n, 0);
    std::vector<double> when(n);
    std::vector<std::vector<Dep>*> out(n);
    for (size_t i = 0; i < n; i++) { out[i] = &deps[ids[i]]; }
    for (size_t i = 0; i < n; i++) when[i] = step_time(ids[i], day);
    std::vector<size_t> active(n);
    for (size_t i = 0; i < n; i++) active[i] = i;
    auto block_today = [&](const Value& a) { const Value* bd = get(a, "BlockDay"); return (bd ? bd->as_int() : -1000000000) == day ? getd(a, "BlockToday", 0.0) : 0.0; };
    auto flown_less = [&](const std::string& x, const std::string& y) {
        const Object& aircraft = S("aircraft").as_object();
        const Value& a = *aircraft.find(x); const Value& b = *aircraft.find(y);
        if (str(a, "Status") != "Ground" || str(b, "Status") != "Ground") return false;
        return block_today(a) < block_today(b) - 1e-9;
    };
    while (!active.empty()) {
        size_t bi = 0;
        double wb = when[active[0]];
        for (size_t i = 1; i < active.size(); i++) {
            double wa = when[active[i]];
            if (wa < wb - 1e-9 || (wa < wb + 1e-9 && flown_less(ids[active[i]], ids[active[bi]]))) { bi = i; wb = wa; }
        }
        const size_t bk = active[bi];
        const std::string& best = ids[bk];
        steps[bk] += 1;
        Dep d;
        int r = steps[bk] <= 100 ? aircraft_step(best, day, d) : 0;
        if (r == 2) out[bk]->push_back(std::move(d));
        if (r == 0 || !has(S("aircraft"), best)) active.erase(active.begin() + bi);
        else when[bk] = step_time(best, day);
    }
    return deps;
}

void Game::land_aircraft(const std::string& aid) {
    Value& a = at(S("aircraft"), aid);
    double t = num(a, "ArriveTime");
    at(a, "Location") = Value(str(a, "To"));
    at(a, "Status") = Value("Ground");
    at(a, "ReadyTime") = Value(t + cfgd("Aircraft", "TurnaroundHours") / 24.0);
    if (truthy(get(a, "NextRoute")) || truthy(get(a, "StopAt"))) on_landing(aid, t);
    if (has(S("aircraft"), aid) && truthy(get(at(S("aircraft"), aid), "Pending"))) apply_pending_actions(aid, t);
}

bool Game::next_leg_hours(const std::string& aid, double& hrs) const {
    const Value& a = at(S("aircraft"), aid);
    const std::string& rid = str(a, "Route");
    const Value* r = rid.empty() ? nullptr : get(S("routes"), rid);
    if (!r) return false;
    const Array& stops = at(*r, "Airports").as_array();
    int n = (int)stops.size();
    int k = (int)inum(a, "Pos");
    if (k < 1 || k > n || (str(*r, "Type") == "Finite" && k == n)) return false;
    hrs = block_hours(str(a, "Type"), distance(stops[k - 1].as_string(), stops[k == n ? 0 : k].as_string()));
    return true;
}

bool Game::depart_aircraft(const std::string& aid, double t, Dep& dep) {
    Value& a = at(S("aircraft"), aid);
    const std::string rid = str(a, "Route");
    Value* r = rid.empty() ? nullptr : get(S("routes"), rid);
    if (!r) { set_idle(aid, rid.empty() ? "" : "Route " + rid + " no longer exists."); return false; }
    std::vector<std::string> stops;
    for (const Value& s : at(*r, "Airports").as_array()) stops.push_back(s.as_string());
    int n = (int)stops.size();
    int k = (int)inum(a, "Pos");
    const std::string loc = str(a, "Location");
    if (k < 1 || k > n || stops[k - 1] != loc) {
        auto it = std::find(stops.begin(), stops.end(), loc);
        if (it != stops.end()) { at(a, "Pos") = Value((int64_t)(it - stops.begin()) + 1); return depart_aircraft(aid, t, dep); }
        at(a, "Status") = Value("Blocked");
        return false;
    }
    bool finite = str(*r, "Type") == "Finite";
    if (finite && k == n) { set_idle(aid, "completed finite route " + rid + " and waits at " + loc + " for a new route."); return false; }
    int nxt = k == n ? 1 : k + 1;
    const std::string frm = stops[k - 1], to = stops[nxt - 1];
    const std::string typ = str(a, "Type");
    double miles = distance(frm, to);
    double hrs = block_hours(typ, miles);
    note_departure(a, t);
    note_trip_start(a, t);
    r = get(S("routes"), rid);
    at(a, "Status") = Value("Flying");
    put(a, "From", Value(frm));
    put(a, "To", Value(to));
    put(a, "DepartTime", Value(t));
    put(a, "ArriveTime", Value(t + hrs / 24.0));
    at(a, "Pos") = Value((int64_t)nxt);
    int leg = k - 1;
    bool no_sales = truthy(get(a, "StopAt")) || (truthy(get(a, "NextRoute")) && !truthy(get(*r, "Reposition")));
    dep = Dep();
    dep.aircraft = aid; dep.owner = str(a, "Owner"); dep.type = typ; dep.route = rid; dep.leg = k;
    dep.from = frm; dep.to = to; dep.time = t; dep.hours = hrs; dep.miles = miles; dep.seats = v3(at(a, "Seats"));
    if (!no_sales)
        for (const MarketRow& m : route_markets_from(*r, leg, &typ)) {
            Offer o;
            o.dest = m.dest; o.legs = m.legs; o.leg_miles = m.miles; o.extra = m.extra;
            for (int i = 0; i <= m.legs; i++) o.path.push_back(stops[(leg + i) % n]);
            o.prices = m.legs == 1 ? v3(at(*r, "Prices").as_array()[leg]) : through_price(*r, frm, m.dest);
            dep.markets.push_back(std::move(o));
        }
    int cnt = finite ? n - k : n - 1;
    for (int i = 1; i <= cnt; i++) dep.ahead.push_back(stops[(k + i - 1) % n]);
    dep.no_sales = no_sales;
    dep.express = truthy(get(*r, "Express"));
    return true;
}

// ---------- phase 2: share the day's demand among the day's departures ----------
double Game::wait_factor(const std::string& frm, const std::string& dest, int64_t today) const {
    const Value* lf = get(S("economy"), "LastFlown");
    const Value* seen = lf ? get(*lf, frm + "|" + dest) : nullptr;
    if (!truthy(seen)) return 1.0;
    bool have = false; int64_t last = 0;
    for (const auto& e : seen->as_object()) if (!have || e.second.as_int() > last) { have = true; last = e.second.as_int(); }
    if (today - last <= 1) return 1.0;
    return wait_weights((double)(today - last));
}

void Game::with_connection_offers(Dep& d) {
    d.conn.clear();
    if (!change_planes_q() || d.no_sales) return;
    const OMap<std::vector<ConnRow>>& ac = airline_connections(d.owner);
    const std::vector<ConnRow>* rows = ac.find(d.from + "|" + d.to);
    if (!rows) return;
    std::vector<ConnRow> lst = *rows;                // (connection_price may add to the caches, never to this list)
    std::set<std::string> seen;
    for (const ConnRow& x : lst) {
        bool reached = false;
        for (const Offer& m : d.markets) if (m.dest == x.d) { reached = true; break; }
        if (reached || !seen.insert(x.d).second) continue;
        Offer o;
        o.dest = x.d; o.hub = d.to; o.miles1 = x.m1; o.miles2 = x.m2; o.extra = x.extra; o.conn = true;
        o.hours = x.hours; o.nonstop = x.nonstop;
        o.path = {d.from, d.to, x.d}; o.legs = 1;
        o.prices = connection_price(d.owner, d.from, x.d);
        d.conn.push_back(std::move(o));
    }
}

V3& Game::conn_room(const std::string& owner, const std::string& h, const std::string& dd) {
    std::string key = owner + "|" + h + "|" + dd;
    if (V3* hit = conn_room_.find(key)) return *hit;
    V3 cap = own_pair_capacity(owner, h, dd);
    V3 waiting = ZERO3;
    if (const Value* pool = transfers_.find(owner + "|" + h))
        for (const Value& x : pool->as_array())
            if (str(x, "Dest") == dd) { V3 l = v3(at(x, "Load")); for (int c = 0; c < 3; c++) waiting[c] += l[c]; }
    V3 room;
    for (int c = 0; c < 3; c++) room[c] = std::max(0.0, cap[c] / 30.4 - waiting[c]);
    conn_room_[key] = room;
    return *conn_room_.find(key);
}

void Game::add_demand(int mi, const std::string& owner, const std::string& route, const std::string& frm, const std::string& dest,
                      const Offer& m, int c, std::array<double, 6> vals) {
    Object& eco = S("economy").as_object();
    if (!eco.find("Demand")) eco["Demand"] = Value(Object());
    Object& all = eco.find("Demand")->as_object();
    std::string ms = std::to_string(mi);
    if (!all.find(ms)) all[ms] = Value(Object());
    Object& month = all.find(ms)->as_object();
    std::string k = owner + "|" + route + "|" + frm + "|" + dest + "|" + (m.conn ? "C:" + m.hub : m.legs > 1 ? "T" : "");
    Value* row = month.find(k);
    if (!row) { Array z; for (int i = 0; i < 18; i++) z.push_back(Value(0.0)); month[k] = Value(std::move(z)); row = month.find(k); }
    for (double& v : vals) v = py_round(v, 2);
    vals[1] = py_round(vals[0] - vals[2] + vals[3], 2);
    Array& r = row->as_array();
    for (int i = 0; i < 6; i++) r[3 * i + c] = Value(py_round(r[3 * i + c].as_double() + vals[i], 2));
}

void Game::refund_missed_connection(const Value& x, int mi) {
    V3 rf = has(x, "Rev1") ? v3(at(x, "Rev1")) : ZERO3;
    for (double& v : rf) v = py_round(v, 2);
    if (sum3(rf) > 0) {
        add_cash(str(x, "Owner"), -sum3(rf));
        std::vector<double> vec(7, 0.0);
        for (double v : rf) vec.push_back(-v);
        vec.insert(vec.end(), 6, 0.0);
        add_stat(mi, str(x, "Owner"), str(x, "Route"), str(x, "Aircraft"), str(x, "From"), str(x, "Hub"), vec);
    }
}

// ---------- to-do 506: a connecting ticket holds a seat on a particular onward flight of the same day (simulation._hold) ----------
struct Held { std::string dest; V3 load, rev2, rev1; std::string owner, route, aircraft, from, hub; const Offer* m2; };
struct HoldDay {
    std::vector<Dep>* deps = nullptr;
    std::unordered_map<std::string, std::vector<int>> chain;      // aircraft -> its departures of the day (ledger indexes) in order
    std::vector<int> pos, kmap, idx;                               // place in the chain; ledger index -> place in the round (-1), and back
    std::vector<V3> used, left; std::vector<char> settled;
    std::vector<std::vector<Held>> holds;
    std::vector<V3>* rem = nullptr;
    typedef std::map<int, std::pair<const Offer*, V3>> Alloc;
    std::vector<int> legs(int j, const Offer& m2) const {
        if (m2.legs == 1) return {j};
        const std::vector<int>& lst = chain.at((*deps)[j].aircraft);
        std::vector<int> out;
        for (int i = pos[j]; i < pos[j] + m2.legs && i < (int)lst.size(); i++) out.push_back(lst[i]);
        return out;
    }
    double free_(int j, int c) const {
        if (settled[j]) return std::max(0.0, left[j][c]);
        if (kmap[j] >= 0) return std::max(0.0, (*rem)[kmap[j]][c]);
        return std::max(0.0, (*deps)[j].seats[c] - used[j][c]);
    }
    double cand_free(int j, const Offer& m2, int c) const {
        if (settled[j] && m2.legs > 1) return 0.0;          // a flight already flown takes held passengers only to its next stop
        std::vector<int> ls = legs(j, m2);
        double mn = free_(ls[0], c);
        for (int l : ls) mn = std::min(mn, free_(l, c));
        return mn;
    }
    double hold_room(const Offer& m, int c) const { double t = 0.0; for (const Onward& o : m.onward) t = t + cand_free(o.j, *o.m2, c); return t; }
    double hold_extra(const Offer& m, int c, double turn) const {
        for (const Onward& o : m.onward) if (cand_free(o.j, *o.m2, c) > 1e-9) return std::max(0.0, m.hours - turn + o.w - m.nonstop);
        return m.extra;
    }
    double through_room(int k, const Offer& m, int c) const {
        std::vector<int> ls = legs(idx[k], m);
        double mn = std::numeric_limits<double>::infinity();
        for (size_t i = 1; i < ls.size(); i++) mn = std::min(mn, free_(ls[i], c));
        return mn;
    }
    void promise(const std::vector<int>& ls, size_t from, const V3& load) {
        for (size_t i = from; i < ls.size(); i++) { int l = ls[i]; if (!settled[l] && kmap[l] < 0) for (int c = 0; c < 3; c++) used[l][c] += load[c]; }
    }
    // hold seats of class c for `amount` passengers sold on offer m: the earliest onward flights with room first
    double hold_place(const Offer& m, int c, double amount, Alloc& alloc) {
        double lft = amount;
        auto slot = [&](int j, const Offer* m2) -> V3& { return alloc.emplace(j, std::make_pair(m2, V3{0.0, 0.0, 0.0})).first->second.second; };
        for (const Onward& o : m.onward) {
            if (lft <= 1e-9) break;
            double take = std::min(lft, cand_free(o.j, *o.m2, c));
            if (take <= 1e-9) continue;
            lft -= take;
            V3 v{0.0, 0.0, 0.0}; v[c] = take;
            std::vector<int> ls = legs(o.j, *o.m2);
            if (settled[o.j]) left[o.j][c] -= take;
            else if (kmap[o.j] >= 0) { (*rem)[kmap[o.j]][c] -= take; promise(ls, 1, v); }
            else promise(ls, 0, v);
            slot(o.j, o.m2)[c] += take;
        }
        if (lft > 1e-9 && !m.onward.empty()) {
            // only a rounding difference is left here: it rides the first flight
            const Onward& o = m.onward[0];
            slot(o.j, o.m2)[c] += lft;
            if (settled[o.j]) left[o.j][c] -= lft;
            else if (kmap[o.j] >= 0) (*rem)[kmap[o.j]][c] -= lft;
            else { V3 v{0.0, 0.0, 0.0}; v[c] = lft; promise(legs(o.j, *o.m2), 0, v); }
            lft = 0.0;
        }
        return std::max(0.0, lft);
    }
};
// simulation._hold_setup: the day's seat ledger, and each connecting offer's onward flights (dropped when there is none)
void Game::hold_setup(HoldDay& h, std::vector<Dep>& srt) {
    ConnCfg cc = connections_cfg();
    int n = (int)srt.size();
    h.deps = &srt;
    std::unordered_map<std::string, std::vector<int>> by_from;
    std::vector<std::string> order;       // the aircraft in the order of their first departure
    for (int j = 0; j < n; j++) {
        const Dep& d = srt[j];
        auto it = h.chain.find(d.aircraft);
        if (it == h.chain.end()) { it = h.chain.emplace(d.aircraft, std::vector<int>()).first; order.push_back(d.aircraft); }
        it->second.push_back(j);
        if (!d.no_sales) by_from[d.owner + "|" + d.from].push_back(j);
    }
    h.pos.assign(n, 0);
    for (const auto& e : h.chain) for (size_t i = 0; i < e.second.size(); i++) h.pos[e.second[i]] = (int)i;
    h.used.assign(n, ZERO3); h.left.assign(n, ZERO3); h.settled.assign(n, 0); h.holds.assign(n, {}); h.kmap.assign(n, -1);
    // passengers already on board who ride on into today's departures
    const Object& aircraft = S("aircraft").as_object();
    for (const std::string& aid : order) {
        const Value* a = aircraft.find(aid);
        const Value* onb = a ? get(*a, "Onboard") : nullptr;
        struct Rider { const Value* x; size_t off; };
        std::vector<Rider> riders;
        if (onb) for (const Value& x : onb->as_array()) riders.push_back(Rider{&x, 0});
        for (int j : h.chain[aid]) {
            const Dep& d = srt[j];
            std::vector<Rider> keep;
            for (const Rider& r : riders) {
                const std::string& dest = str(*r.x, "Dest");
                if (dest != d.from && contains(d.ahead, dest) && at(*r.x, "Rev").as_array().size() > r.off) keep.push_back(r);
            }
            for (Rider& r : keep) { V3 l = v3(at(*r.x, "Load")); for (int c = 0; c < 3; c++) h.used[j][c] += l[c]; r.off++; }
            riders.swap(keep);
        }
    }
    for (Dep& d : srt) {
        if (d.conn.empty()) continue;
        double arr = d.time + d.hours / 24.0;
        std::vector<Offer> keep;
        for (Offer& m : d.conn) {
            const std::string& own = m.partner.empty() ? d.owner : m.partner;
            double m1 = distance(d.from, m.hub);
            std::vector<Onward> cand;
            auto bf = by_from.find(own + "|" + m.hub);
            if (bf != by_from.end())
                for (int j : bf->second) {
                    const Dep& o = srt[j];
                    if (o.time < arr + cc.min_connect / 24.0 - 1e-9) continue;
                    const Offer* m2 = nullptr;
                    for (const Offer& x : o.markets) if (x.dest == m.dest) { m2 = &x; break; }
                    if (!m2 || contains(m2->path, d.from) || !circuity_ok(d.from, m.dest, m1 + psum(m2->leg_miles))) continue;
                    cand.push_back(Onward{j, m2, (o.time - arr) * 24.0});
                }
            if (!cand.empty()) {
                std::stable_sort(cand.begin(), cand.end(), [&](const Onward& a, const Onward& b) {
                    return srt[a.j].time < srt[b.j].time || (srt[a.j].time == srt[b.j].time && a.j < b.j); });
                m.onward = std::move(cand);
                keep.push_back(std::move(m));
            }
        }
        d.conn = std::move(keep);
    }
}

void Game::rebook_turned_away(int y, int m, int mi, double sens) {
    V3 vc = variable_costs(y);
    // to-do 506: with held onward seats a nonstop departure's free seats are the ledger's (seats held on it after its round are gone)
    if (hold_) for (auto& e : nonstop_) for (Nonstop& o : e.second) o.free = hold_->left[o.dep - &(*hold_->deps)[0]];
    struct Extra { Dep* d; V3 loads, rev; std::vector<std::pair<std::string, std::pair<const Offer*, V3>>> mk; };
    std::vector<Extra> extra;
    for (auto& sp : spill_) {
        std::pair<std::string, std::string> key{std::get<0>(sp.first), std::get<1>(sp.first)};
        int c = std::get<2>(sp.first);
        double left = sp.second;
        auto ni = nonstop_.find(key);
        std::vector<Nonstop*> offers;
        if (ni != nonstop_.end()) for (Nonstop& o : ni->second) if (o.free[c] > 1e-9) offers.push_back(&o);
        if (left <= 1e-9 || offers.empty()) continue;
        double pref = market_params(key.first, key.second, y, m).Pref[c];
        std::vector<Group> groups;
        for (Nonstop* o : offers) groups.push_back(Group{o->prices[c], o->free[c], 1.0});
        std::vector<double> got = share_travellers(left, pref, sens, groups);
        for (size_t i = 0; i < offers.size(); i++) {
            double x = got[i];
            if (x <= 1e-9) continue;
            Nonstop* o = offers[i];
            o->free[c] -= x;
            Extra* ex = nullptr;
            for (Extra& e : extra) if (e.d == o->dep) { ex = &e; break; }
            if (!ex) { extra.push_back(Extra{o->dep, ZERO3, ZERO3, {}}); ex = &extra.back(); }
            ex->loads[c] += x;
            ex->rev[c] += x * o->prices[c];
            std::pair<const Offer*, V3>* mk = nullptr;
            for (auto& e : ex->mk) if (e.first == key.second) { mk = &e.second; break; }
            if (!mk) { ex->mk.push_back({key.second, {o->m, ZERO3}}); mk = &ex->mk.back().second; }
            mk->second[c] += x;
        }
    }
    for (Extra& ex : extra) {
        Dep& d = *ex.d;
        V3 rev_vec;
        for (int c = 0; c < 3; c++) rev_vec[c] = py_round(ex.rev[c], 2);
        double handling = py_round(0.0 + ex.loads[0] * vc[0] + ex.loads[1] * vc[1] + ex.loads[2] * vc[2], 2);
        add_cash(d.owner, sum3(rev_vec) - handling);
        add_stat(mi, d.owner, d.route, d.aircraft, d.from, d.to,
                 {0.0, 0.0, 0.0, 0.0, ex.loads[0], ex.loads[1], ex.loads[2], rev_vec[0], rev_vec[1], rev_vec[2], handling, 0.0, 0.0,
                  0.0, 0.0, handling, 0.0, 0.0});
        for (auto& e : ex.mk)
            for (int c = 0; c < 3; c++)
                if (e.second.second[c] > 0)
                    add_demand(mi, d.owner, d.route, d.from, e.first, *e.second.first, c, {0.0, e.second.second[c], 0.0, e.second.second[c], 0.0, 0.0});
    }
}

void Game::settle_departures(std::vector<Dep>& deps, Date date) {
    if (deps.empty()) return;
    route_index();
    index_.frozen++;
    struct Thaw { int& f; ~Thaw() { f--; } } thaw{index_.frozen};
    int y = date.y, m = date.m;
    int mi = month_index(date);
    int64_t today = days_from_civil(date);
    int dim = days_in_month(y, m);
    double sens = cfgd("Demand", "PriceSensitivity");
    std::stable_sort(deps.begin(), deps.end(), [](const Dep& a, const Dep& b) { return a.time < b.time; });
    for (Dep& d : deps) with_connection_offers(d);
    std::vector<int> rounds;
    { std::unordered_map<std::string, int> seen; for (const Dep& d : deps) rounds.push_back(++seen[d.aircraft]); }
    HoldDay hold_day;
    hold_ = nullptr;
    struct Unhold { HoldDay*& h; ~Unhold() { h = nullptr; } } unhold{hold_};
    { const Value* cv = get(config(), "Connections"); const Value* hv = cv ? get(*cv, "HoldOnwardSeat") : nullptr;
      if (truthy(hv) && change_planes_q()) { hold_setup(hold_day, deps); hold_ = &hold_day; } }
    counts_.clear();
    for (const Dep& d : deps) {
        for (const Offer& o : d.markets) counts_[{d.from, o.dest}]++;
        for (const Offer& o : d.conn) counts_[{d.from, o.dest}]++;
    }
    if (const Value* tr = get(S("economy"), "Tracking")) if (tr->type() == Value::Obj) throw NotPorted("flight and traveller traces");
    // passengers who could not make their connection in time are lost, and the fare of their first flight is refunded
    transfers_.clear();
    if (const Value* tv = get(S("economy"), "Transfers")) {
        for (const auto& e : tv->as_object()) for (const Value& x : e.second.as_array()) if (num(x, "Expires") < (double)today) refund_missed_connection(x, mi);
        // moved, not copied: the list in the game's state is written afresh at the end of this settlement
        for (auto& e : const_cast<Value*>(tv)->as_object()) {
            Array keep;
            for (Value& x : e.second.as_array()) if (num(x, "Expires") >= (double)today) keep.push_back(std::move(x));
            if (!keep.empty()) transfers_[e.first] = Value(std::move(keep));
        }
    }
    conn_room_.clear();
    wait_.clear();
    for (const auto& e : counts_) wait_[e.first] = wait_factor(e.first.first, e.first.second, today);
    spill_.clear(); nonstop_.clear();
    int rmax = *std::max_element(rounds.begin(), rounds.end());
    for (int r = 1; r <= rmax; r++) {
        std::vector<Dep*> lst;
        for (size_t i = 0; i < deps.size(); i++) if (rounds[i] == r) lst.push_back(&deps[i]);
        if (hold_) { hold_->idx.clear(); for (size_t i = 0; i < deps.size(); i++) if (rounds[i] == r) hold_->idx.push_back((int)i); }
        settle_round(lst, y, m, mi, dim, sens);
    }
    const Value* rb = get(cfg("Demand"), "SameDayRebooking");
    if (!rb || truthy(*rb)) rebook_turned_away(y, m, mi, sens);
    spill_.clear(); nonstop_.clear();
    // note_flown: the day each airline last sold seats on each pair (for the travellers who wait)
    Object& eco = S("economy").as_object();
    if (!eco.find("LastFlown")) eco["LastFlown"] = Value(Object());
    Object& lf = eco.find("LastFlown")->as_object();
    auto flown = [&](const Dep& d, const Offer& o) {
        std::string k = d.from + "|" + o.dest;
        if (!lf.find(k)) lf[k] = Value(Object());
        lf.find(k)->as_object()[d.owner] = Value(today);
    };
    for (const Dep& d : deps) { for (const Offer& o : d.markets) flown(d, o); for (const Offer& o : d.conn) flown(d, o); }
    Object out;
    for (auto& e : transfers_) if (!e.second.as_array().empty()) out[e.first] = std::move(e.second);     // moved, not copied: transfers_ is emptied just below
    eco["Transfers"] = Value(std::move(out));
    transfers_.clear(); conn_room_.clear(); wait_.clear(); counts_.clear();
}

namespace {
struct Entry { int k; const Offer* m; };
struct MarketSet { std::string frm, dest; std::vector<Entry> es; Market mp; double share = 0; std::vector<V3> prices; std::vector<std::string> owners;
                   bool have_oa = false; PairOffer oa; };
struct Groups { std::vector<std::pair<std::string, double>> gkeys; std::vector<std::vector<int>> members; std::vector<double> gw; };
double fair_share(double free_, double total, double mine) {
    if (total <= 1e-12) return free_;
    return std::max(free_ * mine / total, free_ - total + mine);
}
}  // namespace

void Game::settle_round(std::vector<Dep*>& lst, int yr, int mth, int mi, int dim, double sens) {
    size_t n = lst.size();
    const Value* rbv = get(cfg("Demand"), "SameDayRebooking");
    bool rebook = !rbv || truthy(*rbv);
    ConnCfg cc = connections_cfg();
    double tcost = cc.time_cost;
    V3 vc = variable_costs(yr);
    double cap_factor = fare_cap_factor(yr);
    std::vector<V3> cont(n, ZERO3), cont_rev(n, ZERO3), board_load(n, ZERO3), board_rev(n, ZERO3), xfer(n, ZERO3), rem(n, ZERO3);
    std::vector<Array> keep(n), new_onboard(n);
    Object& aircraft = S("aircraft").as_object();
    // passengers already on board who stay on for this leg
    for (size_t k = 0; k < n; k++) {
        Dep& d = *lst[k];
        const Value* a = aircraft.find(d.aircraft);
        const Value* onb = a ? get(*a, "Onboard") : nullptr;
        std::vector<const Value*> stay, gone;
        if (onb)
            for (const Value& x : onb->as_array()) {
                if (str(x, "Dest") == d.from) continue;                                   // arrived: they left the aircraft here
                bool st = contains(d.ahead, str(x, "Dest")) && !at(x, "Rev").as_array().empty();
                (st ? stay : gone).push_back(&x);
            }
        for (const Value* x : stay) {
            if (truthy(get(*x, "Hold"))) throw NotPorted("seats held for a partner airline (Regional games)");
            cont[k] = vadd(cont[k], v3(at(*x, "Load")));
        }
        V3 cr = ZERO3;
        for (const Value* x : stay) cr = vadd(cr, v3(at(*x, "Rev").as_array()[0]));
        for (const Value* x : gone) cr = vadd(cr, vscale(v3_or_zero(get(*x, "Booked")), -1.0));
        cont_rev[k] = cr;
        for (const Value* x : stay) {
            Value y = *x;
            const Array& rev = at(*x, "Rev").as_array();
            put(y, "Rev", Value(Array(rev.begin() + 1, rev.end())));
            put(y, "Booked", fl3(vadd(v3_or_zero(get(*x, "Booked")), v3(rev[0]))));
            keep[k].push_back(std::move(y));
        }
        for (int c = 0; c < 3; c++) rem[k][c] = std::max(0.0, d.seats[c] - cont[k][c] - 0.0);
    }
    HoldDay* hold = hold_;
    std::map<int, std::vector<Held>> late;
    // to-do 506 (simulation._board_held): held passengers board an onward departure: the rest of their fare is booked as
    // with any connection; on a trip of several legs they stay on board
    auto board_held = [&](size_t k, const Held& x, const V3& take) {
        V3 frac, rv;
        for (int c = 0; c < 3; c++) frac[c] = x.load[c] > 1e-12 ? take[c] / x.load[c] : 0.0;
        for (int c = 0; c < 3; c++) rv[c] = x.rev2[c] * frac[c];
        const Offer& mk2 = *x.m2;
        xfer[k] = vadd(xfer[k], take);
        if (mk2.legs == 1) board_rev[k] = vadd(board_rev[k], rv);
        else {
            double tot = psum(mk2.leg_miles);
            std::vector<V3> rev_legs;
            for (double lm : mk2.leg_miles) rev_legs.push_back(vscale(rv, lm / tot));
            board_rev[k] = vadd(board_rev[k], rev_legs[0]);
            Object g;
            g["Dest"] = Value(x.dest); g["Load"] = fl3(take);
            Array rest; for (size_t i = 1; i < rev_legs.size(); i++) rest.push_back(fl3(rev_legs[i]));
            g["Rev"] = Value(std::move(rest)); g["Orig"] = Value(x.from);
            g["Booked"] = fl3(V3{x.rev1[0] * frac[0] + rev_legs[0][0], x.rev1[1] * frac[1] + rev_legs[0][1], x.rev1[2] * frac[2] + rev_legs[0][2]});
            new_onboard[k].push_back(Value(std::move(g)));
        }
    };
    if (hold) {
        // the seats held on these departures are taken first by the passengers they were held for
        hold->rem = &rem;
        for (size_t k = 0; k < n; k++) hold->kmap[hold->idx[k]] = (int)k;
        for (size_t k = 0; k < n; k++)
            for (const Held& x : hold->holds[hold->idx[k]]) {
                for (int c = 0; c < 3; c++) rem[k][c] = std::max(0.0, rem[k][c] - x.load[c]);
                board_held(k, x, x.load);
            }
    }
    // passengers waiting here to change planes board first
    for (size_t k = 0; k < n; k++) {
        Dep& d = *lst[k];
        std::string tkey = d.owner + "|" + d.from;
        Value* poolv = transfers_.find(tkey);
        if (!poolv || poolv->as_array().empty()) continue;
        Array& pool = poolv->as_array();                 // sorted and thinned where it stands: no copy of the waiting groups
        {   // the same stable order by Expires; each group's Expires is read once, and a pool already in order is left alone
            bool sorted = true;
            { double prev = 0.0; for (size_t q = 0; q < pool.size() && sorted; q++) { double e = num(pool[q], "Expires"); if (q && e < prev) sorted = false; prev = e; } }
            if (!sorted) {
                std::vector<std::pair<double, size_t>> ord(pool.size());
                for (size_t q = 0; q < pool.size(); q++) ord[q] = {num(pool[q], "Expires"), q};
                std::stable_sort(ord.begin(), ord.end(), [](const std::pair<double, size_t>& a, const std::pair<double, size_t>& b) { return a.first < b.first; });
                Array in_order; in_order.reserve(pool.size());
                for (const auto& o : ord) in_order.push_back(std::move(pool[o.second]));
                pool = std::move(in_order);
            }
        }
        Array new_pool;
        for (Value& x : pool) {
            const std::string& dest = str(x, "Dest");      // read before the group's fields are written below
            const Offer* mk = nullptr;
            for (const Offer& o : d.markets) if (o.dest == dest) { mk = &o; break; }
            V3 load = v3(at(x, "Load"));
            if (mk && num(x, "Ready") <= d.time && d.time <= num(x, "Expires") && sum3(rem[k]) > 1e-9
                && !contains(mk->path, str(x, "From"))
                && circuity_ok(str(x, "From"), dest, distance(str(x, "From"), str(x, "Hub")) + psum(mk->leg_miles))) {
                V3 take, frac, rv, rev2 = v3(at(x, "Rev2"));
                for (int c = 0; c < 3; c++) take[c] = std::min(load[c], rem[k][c]);
                for (int c = 0; c < 3; c++) rem[k][c] = rem[k][c] - take[c];
                xfer[k] = vadd(xfer[k], take);
                for (int c = 0; c < 3; c++) frac[c] = load[c] > 1e-12 ? take[c] / load[c] : 0.0;
                for (int c = 0; c < 3; c++) rv[c] = rev2[c] * frac[c];
                V3 r1 = has(x, "Rev1") ? v3(at(x, "Rev1")) : ZERO3;
                if (mk->legs == 1) board_rev[k] = vadd(board_rev[k], rv);
                else {
                    double tot = psum(mk->leg_miles);
                    std::vector<V3> rev_legs;
                    for (double lm : mk->leg_miles) rev_legs.push_back(vscale(rv, lm / tot));
                    board_rev[k] = vadd(board_rev[k], rev_legs[0]);
                    Object g;
                    g["Dest"] = Value(dest); g["Load"] = fl3(take);
                    Array rest; for (size_t i = 1; i < rev_legs.size(); i++) rest.push_back(fl3(rev_legs[i]));
                    g["Rev"] = Value(std::move(rest)); g["Orig"] = Value(str(x, "From"));
                    g["Booked"] = fl3(V3{r1[0] * frac[0] + rev_legs[0][0], r1[1] * frac[1] + rev_legs[0][1], r1[2] * frac[2] + rev_legs[0][2]});
                    new_onboard[k].push_back(Value(std::move(g)));
                    if (hold) hold->promise(hold->legs(hold->idx[k], *mk), 1, take);      // to-do 506: a seat on each later leg
                }
                put(x, "Load", fl3(V3{load[0] - take[0], load[1] - take[1], load[2] - take[2]}));
                put(x, "Rev2", fl3(V3{rev2[0] - rv[0], rev2[1] - rv[1], rev2[2] - rv[2]}));
                put(x, "Rev1", fl3(V3{r1[0] * (1 - frac[0]), r1[1] * (1 - frac[1]), r1[2] * (1 - frac[2])}));
            }
            if (sum3(v3(at(x, "Load"))) > 1e-6) new_pool.push_back(std::move(x));
        }
        pool = std::move(new_pool);
    }
    // offers: (departure, origin, destination, market); connecting tickets carry conn
    std::vector<MarketSet> mk;
    {
        std::unordered_map<std::string, size_t> at_;
        for (size_t k = 0; k < n; k++) {
            Dep& d = *lst[k];
            auto add = [&](const Offer& o) {
                std::string key = d.from + "|" + o.dest;
                auto it = at_.find(key);
                if (it == at_.end()) { it = at_.emplace(key, mk.size()).first; mk.emplace_back(); mk.back().frm = d.from; mk.back().dest = o.dest; }
                mk[it->second].es.push_back(Entry{(int)k, &o});
            };
            for (const Offer& o : d.markets) add(o);
            for (const Offer& o : d.conn) add(o);
        }
        for (MarketSet& s : mk) s.mp = market_params(s.frm, s.dest, yr, mth);
        std::stable_sort(mk.begin(), mk.end(), [](const MarketSet& a, const MarketSet& b) { return -a.mp.Pref[1] < -b.mp.Pref[1]; });
    }
    bool seat_values = yr >= cc.seat_values_from;
    bool oa_on = oa_on_q();
    for (MarketSet& s : mk) {
        s.mp = market_params(s.frm, s.dest, yr, mth);
        for (const Entry& e : s.es) {
            V3 p = e.m->prices;
            if (cap_factor < std::numeric_limits<double>::infinity()) for (int c = 0; c < 3; c++) p[c] = std::min(p[c], cap_factor * s.mp.Pref[c]);
            s.prices.push_back(p);
            s.owners.push_back(lst[e.k]->owner);
        }
        auto w = wait_.find({s.frm, s.dest});
        s.share = (double)s.es.size() / (double)counts_[{s.frm, s.dest}] * (w == wait_.end() ? 1.0 : w->second);
        if (oa_on) s.have_oa = oa_offer(s.frm, s.dest, pair_offers(s.frm, s.dest, false), yr, mth, s.oa);
    }
    // an express route's departure: the trips of the most legs it sells come first
    std::vector<std::set<std::string>> pri(n);
    std::vector<char> has_pri(n, 0);
    for (size_t k = 0; k < n; k++)
        if (lst[k]->express) {
            int most = 0;
            for (const Offer& o : lst[k]->markets) most = std::max(most, o.legs);
            if (most > 1) { has_pri[k] = 1; for (const Offer& o : lst[k]->markets) if (o.legs == most) pri[k].insert(o.dest); }
        }
    auto first_q = [&](int k, const Offer& m) { return has_pri[k] && !m.conn && pri[k].count(m.dest) > 0; };
    auto offer_groups = [&](const MarketSet& s, int c) {
        Groups g;
        size_t ne = s.es.size();
        for (size_t e = 0; e < ne; e++) {
            double perc = s.prices[e][c] + tcost * s.mp.Pref[c] * s.es[e].m->extra;
            size_t i = 0;
            for (; i < g.gkeys.size(); i++) if (g.gkeys[i].first == s.owners[e] && g.gkeys[i].second == perc) break;
            if (i == g.gkeys.size()) { g.gkeys.emplace_back(s.owners[e], perc); g.members.emplace_back(); }
            g.members[i].push_back((int)e);
        }
        for (size_t i = 0; i < g.gkeys.size(); i++) {
            const std::string& own = g.gkeys[i].first;
            double n_own = (double)std::count(s.owners.begin(), s.owners.end(), own);
            double big_f = std::max(1.0, market_frequency(own, s.frm, s.dest));
            g.gw.push_back(frequency_weight((double)g.members[i].size() * big_f / n_own, big_f));
        }
        return g;
    };
    auto with_oa = [&](const MarketSet& s, int c, std::vector<Group>& groups) {
        if (!s.have_oa || groups.empty() || s.oa.seats[c] <= 1e-9) return false;
        groups.push_back(Group{s.oa.prices[c], s.oa.seats[c] * s.share / dim, frequency_weight(s.oa.deps, s.oa.deps)});
        return true;
    };
    std::vector<std::vector<V3>> want(mk.size());
    for (size_t i = 0; i < mk.size(); i++) want[i].assign(mk[i].es.size(), ZERO3);
    std::vector<V3> want_seat(n, ZERO3), want_pri(n, ZERO3);
    std::vector<std::array<char, 3>> have_pri(n, std::array<char, 3>{0, 0, 0});
    std::map<std::string, V3> want_room, room0;
    std::vector<V3> rem0 = rem;
    auto room_key = [&](int k, const Offer& m) { return lst[k]->owner + "|" + m.hub + "|" + m.dest; };
    // to-do 506: with held onward seats, the seats free on the onward flights of the same day; a through ticket riding
    // several legs is sold only as far as every later leg has a seat not promised; the choice counts the actual wait
    const double turn_hours = cfgd("Aircraft", "TurnaroundHours");
    auto onward_cap = [&](int k, const Offer& m, int c) { return hold ? hold->hold_room(m, c) : conn_room(lst[k]->owner, m.hub, m.dest)[c]; };
    auto leg_cap = [&](int k, const Offer& m, int c) { return hold && m.legs > 1 ? std::min(rem[k][c], hold->through_room(k, m, c)) : rem[k][c]; };
    auto set_waits = [&](const MarketSet& s, int c) {
        if (!hold) return;
        for (const Entry& e : s.es) if (e.m->conn) const_cast<Offer*>(e.m)->extra = hold->hold_extra(*e.m, c, turn_hours);
    };
    if (!seat_values)
        for (size_t ki = 0; ki < mk.size(); ki++) {
            MarketSet& s = mk[ki];
            size_t ne = s.es.size();
            for (int c = 0; c < 3; c++) {
                std::vector<double> cap0(ne);
                for (size_t e = 0; e < ne; e++) {
                    int k = s.es[e].k; const Offer& m = *s.es[e].m;
                    cap0[e] = m.conn ? std::min(rem[k][c], onward_cap(k, m, c)) : leg_cap(k, m, c);
                }
                set_waits(s, c);
                Groups g = offer_groups(s, c);
                std::vector<double> caps;
                for (const auto& mem : g.members) { double t = 0.0; for (int e : mem) t = t + cap0[e]; caps.push_back(t); }
                std::vector<size_t> live;
                for (size_t i = 0; i < caps.size(); i++) if (caps[i] > 1e-9) live.push_back(i);
                std::vector<Group> grp;
                for (size_t i : live) grp.push_back(Group{g.gkeys[i].second, caps[i], g.gw[i]});
                with_oa(s, c, grp);
                std::vector<double> gl = share_travellers(s.share * s.mp.A[c] / dim, s.mp.Pref[c], sens, grp);
                for (size_t i = 0; i < live.size(); i++)
                    for (int e : g.members[live[i]]) {
                        double x = gl[i] * cap0[e] / caps[live[i]];
                        int k = s.es[e].k; const Offer& m = *s.es[e].m;
                        want[ki][e][c] = x;
                        want_seat[k][c] = want_seat[k][c] + x;
                        if (first_q(k, m)) { want_pri[k][c] = want_pri[k][c] + x; have_pri[k][c] = 1; }
                        if (m.conn) {
                            std::string rk = room_key(k, m);
                            auto wr = want_room.find(rk);
                            if (wr == want_room.end()) wr = want_room.emplace(rk, V3{-1.0, -1.0, -1.0}).first;      // -1: nothing yet
                            wr->second[c] = (wr->second[c] < 0 ? 0.0 : wr->second[c]) + x;
                            if (!room0.count(rk)) room0[rk] = hold ? V3{onward_cap(k, m, 0), onward_cap(k, m, 1), onward_cap(k, m, 2)} : conn_room(lst[k]->owner, m.hub, m.dest);
                        }
                    }
            }
        }
    auto wanted_room = [&](const std::string& rk, int c) { auto it = want_room.find(rk); return it == want_room.end() || it->second[c] < 0 ? 0.0 : it->second[c]; };
    for (size_t ki = 0; ki < mk.size(); ki++) {
        MarketSet& s = mk[ki];
        size_t ne = s.es.size();
        std::vector<V3> ld(ne, ZERO3);
        std::map<int, HoldDay::Alloc> alloc; std::map<int, V3> lostv;      // to-do 506: per offer, its seats held onward and those not found
        for (int c = 0; c < 3; c++) {
            // seats each offer can sell: its share of what is left on the aircraft, and for connecting tickets also of what is left onward
            std::vector<double> entry_cap(ne);
            for (size_t e = 0; e < ne; e++) {
                int k = s.es[e].k; const Offer& m = *s.es[e].m;
                double x = want[ki][e][c];
                double cap;
                if (seat_values) {
                    if ((m.conn || m.legs > 1) && s.prices[e][c] - vc[c] < path_bid_price(lst[k]->owner, m.path)[c] - 1e-9) cap = 0.0;
                    else if (m.conn) cap = std::min(rem[k][c], onward_cap(k, m, c));
                    else cap = leg_cap(k, m, c);
                } else if (first_q(k, m)) cap = leg_cap(k, m, c);
                else {
                    if (have_pri[k][c]) {
                        double wp = std::min(rem0[k][c], want_pri[k][c]);
                        cap = std::min(leg_cap(k, m, c), fair_share(rem0[k][c] - wp, want_seat[k][c] - want_pri[k][c], x));
                    } else cap = std::min(leg_cap(k, m, c), fair_share(rem0[k][c], want_seat[k][c], x));
                    if (m.conn) {
                        std::string rk = room_key(k, m);
                        double free_ = onward_cap(k, m, c);
                        auto r0 = room0.find(rk);
                        cap = std::min(std::min(cap, free_), fair_share(r0 == room0.end() ? free_ : r0->second[c], wanted_room(rk, c), x));
                    }
                }
                entry_cap[e] = std::max(0.0, cap);
            }
            // to-do 506: the connecting offers, fewest onward flights first (the order they reserve and hold their seats in)
            auto conn_order = [&](const std::vector<double>& amount) {
                std::vector<int> ce;
                for (size_t e = 0; e < ne; e++) if (s.es[e].m->conn && amount[e] > 1e-12) ce.push_back((int)e);
                std::stable_sort(ce.begin(), ce.end(), [&](int a, int b) { return s.es[a].m->onward.size() < s.es[b].m->onward.size(); });
                return ce;
            };
            if (hold) {
                // offers may count the same seats on a later flight: through tickets first, then connecting ones with the
                // fewest onward flights; each sells at most what the offers before it leave, the earliest flights first
                std::vector<int> tr;
                for (size_t e = 0; e < ne; e++) if (!s.es[e].m->conn && s.es[e].m->legs > 1 && entry_cap[e] > 1e-12) tr.push_back((int)e);
                std::vector<int> ce = conn_order(entry_cap);
                if (tr.size() + ce.size() > 1) {
                    std::map<int, double> resv;
                    auto room_left = [&](const std::vector<int>& ls, size_t from) {
                        double mn = 0.0; bool any = false;
                        for (size_t i = from; i < ls.size(); i++) {
                            auto rv = resv.find(ls[i]);
                            double v = std::max(0.0, hold->free_(ls[i], c) - (rv == resv.end() ? 0.0 : rv->second));
                            mn = any ? std::min(mn, v) : v; any = true;
                        }
                        return mn;
                    };
                    for (int e : tr) {
                        std::vector<int> ls = hold->legs(hold->idx[s.es[e].k], *s.es[e].m);
                        if (ls.size() > 1) {
                            entry_cap[e] = std::min(entry_cap[e], room_left(ls, 1));
                            for (size_t i = 1; i < ls.size(); i++) resv[ls[i]] += entry_cap[e];
                        }
                    }
                    for (int e : ce) {
                        double need = entry_cap[e], got = 0.0;
                        for (const Onward& o : s.es[e].m->onward) {
                            if (need - got <= 1e-12) break;
                            if (hold->settled[o.j] && o.m2->legs > 1) continue;
                            std::vector<int> ls = hold->legs(o.j, *o.m2);
                            double t = std::min(need - got, room_left(ls, 0));
                            for (int l : ls) resv[l] += t;
                            got += t;
                        }
                        entry_cap[e] = got;
                    }
                }
            }
            set_waits(s, c);
            Groups g = offer_groups(s, c);
            size_t ng = g.gkeys.size();
            std::vector<double> caps;
            for (const auto& mem : g.members) { double t = 0.0; for (int e : mem) t = t + entry_cap[e]; caps.push_back(t); }
            // passengers choose only among offers with seats to sell: an offer that is full is not shown
            std::vector<size_t> live;
            for (size_t i = 0; i < ng; i++) if (caps[i] > 1e-9) live.push_back(i);
            std::vector<Group> groups; std::vector<std::string> gowners;
            for (size_t i : live) { groups.push_back(Group{g.gkeys[i].second, caps[i], g.gw[i]}); gowners.push_back(g.gkeys[i].first); }
            bool oa = with_oa(s, c, groups);
            if (oa) gowners.push_back("OA");
            double aa = s.share * s.mp.A[c] / dim;
            std::vector<double> gl_live = share_travellers(aa, s.mp.Pref[c], sens, groups);
            std::vector<std::array<double, 6>> split_live = demand_split(aa, s.mp.Pref[c], sens, groups, gl_live, gowners);
            if (!groups.empty() && rebook) {
                // the travellers of this round who found no seat at a fare they would pay
                double pmin = groups[0].price;
                for (const Group& x : groups) pmin = std::min(pmin, x.price);
                double q0 = aa * xexp(-pmin / s.mp.Pref[c]);
                double got = psum(gl_live);
                if (q0 > 1e-12 && got < q0 - 1e-9) spill_[std::make_tuple(s.frm, s.dest, c)] += aa * (1.0 - got / q0);
            } else if (rebook && s.share * s.mp.A[c] > 0) spill_[std::make_tuple(s.frm, s.dest, c)] += s.share * s.mp.A[c] / dim;
            if (oa) oa_record(mi, s.frm, s.dest, c, gl_live.back());
            std::vector<double> gl(ng, 0.0);
            std::vector<std::array<double, 6>> split(ng, std::array<double, 6>{0, 0, 0, 0, 0, 0});
            for (size_t i = 0; i < live.size(); i++) { gl[live[i]] = gl_live[i]; split[live[i]] = split_live[i]; }
            for (size_t i = 0; i < ng; i++)
                for (int e : g.members[i]) {
                    double frac = caps[i] > 0 ? entry_cap[e] / caps[i] : 1.0 / (double)g.members[i].size();
                    int k = s.es[e].k;
                    std::array<double, 6> vals;
                    for (int j = 0; j < 6; j++) vals[j] = split[i][j] * frac;
                    add_demand(mi, lst[k]->owner, lst[k]->route, s.frm, s.dest, *s.es[e].m, c, vals);
                }
            for (size_t i = 0; i < ng; i++)
                if (caps[i] > 0) for (int e : g.members[i]) ld[e][c] = gl[i] * entry_cap[e] / caps[i];
            for (size_t e = 0; e < ne; e++) {
                int k = s.es[e].k; const Offer& m = *s.es[e].m;
                rem[k][c] = std::max(0.0, rem[k][c] - ld[e][c]);
                if (hold && !m.conn && m.legs > 1 && ld[e][c] > 0) {
                    // to-do 506: through passengers take a seat on every later leg they ride
                    V3 v{0.0, 0.0, 0.0}; v[c] = ld[e][c];
                    hold->promise(hold->legs(hold->idx[k], m), 1, v);
                }
                if (m.conn && ld[e][c] > 0 && !hold) { V3& room = conn_room(lst[k]->owner, m.hub, m.dest); room[c] = std::max(0.0, room[c] - ld[e][c]); }
            }
            if (hold) {
                // to-do 506: the seats are held at the sale (after the through tickets' seats), fewest onward flights first
                std::vector<double> sold(ne);
                for (size_t e = 0; e < ne; e++) sold[e] = ld[e][c];
                for (int e : conn_order(sold)) {
                    double lost = hold->hold_place(*s.es[e].m, c, ld[e][c], alloc[e]);
                    lostv.emplace(e, ZERO3).first->second[c] = lost;
                }
            }
        }
        for (size_t e = 0; e < ne; e++) {
            int k = s.es[e].k; const Offer& m = *s.es[e].m;
            V3 rev_vec{ld[e][0] * s.prices[e][0], ld[e][1] * s.prices[e][1], ld[e][2] * s.prices[e][2]};
            board_load[k] = vadd(board_load[k], ld[e]);
            if (m.conn) {
                // first leg's share now; the rest when the passengers fly on from the hub
                double s1 = m.miles1 / (m.miles1 + m.miles2);
                board_rev[k] = vadd(board_rev[k], vscale(rev_vec, s1));
                if (sum3(ld[e]) > 0) {
                    Dep& d = *lst[k];
                    double arr = d.time + d.hours / 24.0;
                    if (hold) {
                        // to-do 506: each passenger's seat is held on a particular onward flight of the same day
                        auto entry = [&](const V3& take, const Offer* m2) {
                            V3 frac;
                            for (int c = 0; c < 3; c++) frac[c] = ld[e][c] > 1e-12 ? take[c] / ld[e][c] : 0.0;
                            Held x;
                            x.dest = m.dest; x.load = take;
                            for (int c = 0; c < 3; c++) { x.rev2[c] = rev_vec[c] * (1 - s1) * frac[c]; x.rev1[c] = rev_vec[c] * s1 * frac[c]; }
                            x.owner = d.owner; x.route = d.route; x.aircraft = d.aircraft; x.from = d.from; x.hub = m.hub; x.m2 = m2;
                            return x;
                        };
                        auto al = alloc.find((int)e);
                        if (al != alloc.end())
                            for (const auto& pl : al->second) {
                                int j = pl.first;
                                Held x = entry(pl.second.second, pl.second.first);
                                if (hold->settled[j]) {
                                    // simulation._book_after: a departure of today already settled: booked on it now, as a same-day rebooking is
                                    const Dep& dj = (*hold->deps)[j];
                                    V3 rev; for (int c = 0; c < 3; c++) rev[c] = py_round(x.rev2[c], 2);
                                    add_cash(dj.owner, sum3(rev));
                                    add_stat(mi, dj.owner, dj.route, dj.aircraft, dj.from, dj.to,
                                             {0.0, 0.0, 0.0, 0.0, x.load[0], x.load[1], x.load[2], rev[0], rev[1], rev[2], 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                                              x.load[0] + x.load[1], x.load[2], 0.0, 0.0});
                                } else if (hold->kmap[j] >= 0) late[hold->kmap[j]].push_back(std::move(x));
                                else hold->holds[j].push_back(std::move(x));
                            }
                        auto lv = lostv.find((int)e);
                        if (lv != lostv.end() && sum3(lv->second) > 1e-9) {
                            Held x = entry(lv->second, nullptr);
                            Object o;
                            o["Rev1"] = fl3(x.rev1); o["Owner"] = Value(x.owner); o["Route"] = Value(x.route); o["Aircraft"] = Value(x.aircraft);
                            o["From"] = Value(x.from); o["Hub"] = Value(x.hub);
                            refund_missed_connection(Value(std::move(o)), mi);
                        }
                        continue;
                    }
                    std::string tkey = d.owner + "|" + m.hub;
                    Object x;
                    x["Dest"] = Value(m.dest); x["Load"] = fl3(ld[e]); x["Rev2"] = fl3(vscale(rev_vec, 1 - s1)); x["Rev1"] = fl3(vscale(rev_vec, s1));
                    x["Owner"] = Value(d.owner); x["Route"] = Value(d.route); x["Aircraft"] = Value(d.aircraft); x["From"] = Value(d.from);
                    x["Hub"] = Value(m.hub); x["Ready"] = Value(arr + cc.min_connect / 24.0); x["Expires"] = Value(arr + cc.max_connect / 24.0);
                    if (!transfers_.find(tkey)) transfers_[tkey] = Value(Array());
                    transfers_.find(tkey)->as_array().push_back(Value(std::move(x)));
                }
            } else if (m.legs == 1) board_rev[k] = vadd(board_rev[k], rev_vec);
            else {
                double tot = psum(m.leg_miles);
                std::vector<V3> rev_legs;
                for (double lm : m.leg_miles) rev_legs.push_back(vscale(rev_vec, lm / tot));
                board_rev[k] = vadd(board_rev[k], rev_legs[0]);
                if (sum3(ld[e]) > 0) {
                    Object g2;
                    g2["Dest"] = Value(m.dest); g2["Load"] = fl3(ld[e]);
                    Array rest; for (size_t i = 1; i < rev_legs.size(); i++) rest.push_back(fl3(rev_legs[i]));
                    g2["Rev"] = Value(std::move(rest)); g2["Orig"] = Value(lst[k]->from); g2["Booked"] = fl3(rev_legs[0]);
                    new_onboard[k].push_back(Value(std::move(g2)));
                }
            }
        }
    }
    if (rebook)
        // the free seats each nonstop departure of this round has left, for travellers turned away later today
        for (MarketSet& s : mk)
            for (size_t e = 0; e < s.es.size(); e++) {
                int k = s.es[e].k; const Offer& m = *s.es[e].m;
                if (!m.conn && m.legs == 1 && m.dest == lst[k]->to && !lst[k]->no_sales)
                    nonstop_[{s.frm, s.dest}].push_back(Nonstop{lst[k], s.prices[e], &m, rem[k]});
            }
    if (hold) {
        // to-do 506: passengers held today on departures of this round, their seats already taken off; then the round is settled
        for (const auto& e : late) for (const Held& x : e.second) board_held((size_t)e.first, x, x.load);
        for (size_t k = 0; k < n; k++) { int j = hold->idx[k]; hold->settled[j] = 1; hold->left[j] = rem[k]; hold->kmap[j] = -1; }
        hold->rem = nullptr;
    }
    Object& eco = S("economy").as_object();
    for (size_t k = 0; k < n; k++) {
        Dep& d = *lst[k];
        V3 loads{cont[k][0] + xfer[k][0] + board_load[k][0], cont[k][1] + xfer[k][1] + board_load[k][1], cont[k][2] + xfer[k][2] + board_load[k][2]};
        V3 rv = vadd(cont_rev[k], board_rev[k]);
        for (double& v : rv) v = py_round(v, 2);
        double fly = py_round(d.hours * hourly_cost_aged(d.type, yr, aircraft_age_years(d.aircraft, cur_date())), 2);   // to-do 179
        double depc = py_round(departure_cost(d.type, yr), 2);
        double handling = py_round(0.0 + board_load[k][0] * vc[0] + board_load[k][1] * vc[1] + board_load[k][2] * vc[2], 2);
        double mail = d.no_sales ? 0.0 : py_round(mail_pay(d.miles, yr), 2);      // to-do 469
        double cost = fly + depc + handling - mail;
        add_cash(d.owner, sum3(rv) - cost);
        add_stat(mi, d.owner, d.route, d.aircraft, d.from, d.to,
                 {1.0, d.seats[0], d.seats[1], d.seats[2], loads[0], loads[1], loads[2], rv[0], rv[1], rv[2], cost, d.miles, d.hours,
                  fly, depc, handling, xfer[k][0] + xfer[k][1], xfer[k][2], 0.0, mail});
        if (Value* a = aircraft.find(d.aircraft)) {
            Array on = std::move(keep[k]);
            for (Value& x : new_onboard[k]) on.push_back(std::move(x));
            put(*a, "Onboard", Value(std::move(on)));
        }
        Object& act = eco.find("ActivityThisMonth")->as_object();
        const Value* cur = act.find(d.from);
        act[d.from] = Value((int64_t)((cur ? cur->as_int() : 0) + 1));
    }
}

}  // namespace asim
