// AirlineSim C++ engine (to-do 452), step 4. policy_routes.cpp: the orders that place aircraft on routes (policy.py:
// Route idle, Serve, Profit guard, Rebalance, Improve routes) and the route search behind them (routeplan.py,
// methods.py's line_search and path, advice.shortlist). Line for line as the Python: the same steps in the same order.
#include <unordered_map>
#include "policy.hpp"
#include <functional>
#include <queue>

namespace asim {
using namespace pol;

namespace {
double sd(const Value& st, const char* k, double d) { const Value* v = get(st, k); return v && v->is_number() ? v->as_double() : d; }
int64_t si(const Value& st, const char* k, int64_t d) { const Value* v = get(st, k); return v && v->is_number() ? v->as_int() : d; }
bool sb(const Value& st, const char* k, bool d) { const Value* v = get(st, k); return v ? truthy(*v) : d; }
std::string ss(const Value& st, const char* k, const char* d) { const Value* v = get(st, k); return v && v->type() == Value::Str ? v->as_string() : std::string(d); }
std::string memo_key(std::initializer_list<std::string> parts) { std::string k; for (const std::string& s : parts) { k += s; k += '\x1f'; } return k; }
typedef std::vector<std::string> Strs;
typedef std::pair<std::string, std::string> Pair;
std::vector<Pair> zip_legs(const Strs& v) { std::vector<Pair> out; for (size_t i = 0; i + 1 < v.size(); i++) out.push_back({v[i], v[i + 1]}); return out; }
std::vector<Pair> stop_legs(const Strs& s) { std::vector<Pair> out; size_t n = s.size(); if (n > 1) for (size_t k = 0; k < n; k++) out.push_back({s[k], s[(k + 1) % n]}); return out; }
}  // namespace

// ---------- routeplan.py ----------
std::vector<std::string> line_stops(const std::vector<std::string>& line) {
    std::vector<std::string> out = line;
    for (size_t i = line.size() >= 2 ? line.size() - 2 : 0; i >= 1 && line.size() >= 2; i--) out.push_back(line[i]);
    return out;
}
bool as_line(const std::vector<std::string>& stops, std::vector<std::string>& line) {
    size_t n = stops.size();
    if (n == 2) { line = stops; return true; }
    if (n % 2 == 1 || n < 4) return false;
    size_t k = n / 2;
    Strs l(stops.begin(), stops.begin() + k + 1);
    if (line_stops(l) != stops) return false;
    line = l;
    return true;
}
std::string route_shape(const std::vector<std::string>& stops) {
    std::string best; bool have = false;
    Strs rev(stops.rbegin(), stops.rend());
    const Strs* both[2] = {&stops, &rev};
    for (const Strs* seq : both) for (size_t i = 0; i < seq->size(); i++) {
        Strs rot(seq->begin() + i, seq->end());
        rot.insert(rot.end(), seq->begin(), seq->begin() + i);
        std::string s = join(rot, "-");
        if (!have || s < best) { best = s; have = true; }
    }
    return best;
}
std::vector<std::string> Tree::path(const std::string& x) const {
    Strs out;
    if (!cost.count(x)) return out;
    std::string c = x;
    for (;;) { out.push_back(c); auto it = prev.find(c); if (it == prev.end()) break; c = it->second; }
    std::reverse(out.begin(), out.end());
    return out;
}
bool Tree::join(const std::vector<std::string>& stops, std::string& where, std::vector<std::string>& pth, double& cst) const {
    if (in(stops, frm)) { where = frm; pth = {frm}; cst = 0.0; return true; }
    const std::string* best = nullptr;
    for (const std::string& s : stops) {
        auto it = cost.find(s);
        if (it != cost.end() && (!best || it->second < cost.at(*best) - 1e-9)) best = &s;
    }
    if (!best) return false;
    where = *best; pth = path(*best); cst = cost.at(*best);
    return true;
}
Tree Game::build_tree(const std::string& p, const std::string& typ, const std::string& frm) const {
    Tree t; t.frm = frm; t.typ = typ;
    double rng = num(aircraft_type(typ), "Range");
    Strs nodes = effective_airports(p);
    if (!in(nodes, frm)) nodes.push_back(frm);
    int yr = cur_date().y;
    t.cost[frm] = 0.0; t.legs[frm] = 0;
    std::set<std::string> done;
    typedef std::pair<double, std::string> E;
    std::priority_queue<E, std::vector<E>, std::greater<E>> heap;
    heap.push(E(0.0, frm));
    while (!heap.empty()) {
        E top = heap.top(); heap.pop();
        const std::string x = top.second;
        if (done.count(x)) continue;
        done.insert(x);
        if (t.legs[x] >= MAX_AIRPORTS - 1) continue;
        for (const std::string& y : nodes) {
            if (done.count(y) || y == x || distance(x, y) > rng) continue;
            double cy = top.first + (block_hours(typ, distance(x, y)) * hourly_cost(typ, yr) + departure_cost(typ, yr));
            auto it = t.cost.find(y);
            if (cy < (it == t.cost.end() ? 1e300 : it->second) - 1e-9) {
                t.cost[y] = cy; t.prev[y] = x; t.legs[y] = t.legs[x] + 1;
                heap.push(E(cy, y));
            }
        }
    }
    return t;
}
double Game::flight_days(const std::string& typ, const std::vector<std::string>& path) const {
    if (path.size() < 2) return 0.0;
    double hrs = 0.0;
    for (size_t i = 0; i + 1 < path.size(); i++) hrs = hrs + block_hours(typ, distance(path[i], path[i + 1]));
    double turns = (double)((int64_t)path.size() - 2) * cfgd("Aircraft", "TurnaroundHours");
    double per_day = std::min(24.0, ops_cfg().max_block);
    return (hrs + turns) / std::max(1.0, per_day);
}
double Game::line_miles(const std::vector<std::string>& line) const {
    double s = 0.0;
    for (size_t i = 0; i + 1 < line.size(); i++) s = s + distance(line[i], line[i + 1]);
    return s;
}
bool Game::line_ok(const std::vector<std::string>& line, double rng, double circ) const {
    if (line.size() < 2 || std::set<std::string>(line.begin(), line.end()).size() != line.size()) return false;
    for (size_t i = 0; i + 1 < line.size(); i++) if (distance(line[i], line[i + 1]) > rng) return false;
    return line.size() == 2 || line_miles(line) <= circ * distance(line[0], line.back()) + 1e-9;
}
// the answers for one list of airports, one range and one number of stops: found once for a run of questions about that list
Game::LineTable& Game::line_table(const std::vector<std::string>& nodes, double rng, int max_stops) const {
    std::string key;
    key.reserve(nodes.size() * 4 + 16);
    key.append((const char*)&rng, sizeof rng); key.append((const char*)&max_stops, sizeof max_stops);
    for (const std::string& y : nodes) { key += y; key += ','; }
    if (line_memo_count_ > 200000) { line_memo_.clear(); line_memo_count_ = 0; }
    auto it = line_memo_.find(key);
    if (it == line_memo_.end()) it = line_memo_.emplace(std::move(key), std::make_unique<LineTable>()).first;
    return *it->second;
}
bool Game::shortest_line(const std::string& a, const std::string& b, const std::vector<std::string>& nodes, double rng, int max_stops,
                         std::vector<std::string>& out, LineTable* table) const {
    // the answer depends only on the airports given, the range and the stops allowed, so it is remembered from one day to
    // the next under exactly those (distances never change)
    LineTable* own = table ? table : &line_table(nodes, rng, max_stops);
    std::string memo_key;
    memo_key.reserve(a.size() + b.size() + 1);
    memo_key += a; memo_key += '>'; memo_key += b;
    {
        auto hit = own->find(memo_key);
        if (hit != own->end()) { if (hit->second.first) out = hit->second.second; return hit->second.first; }
    }
    bool found = shortest_line_search(a, b, nodes, rng, max_stops, out);
    own->emplace(std::move(memo_key), std::make_pair(found, found ? out : std::vector<std::string>()));
    line_memo_count_++;
    return found;
}
bool Game::shortest_line_search(const std::string& a, const std::string& b, const std::vector<std::string>& nodes, double rng, int max_stops,
                                std::vector<std::string>& out) const {
    // airports by number: the same search as before (same order of visits, same ties), without text keys in the inner loop
    std::unordered_map<std::string_view, int> id;
    std::vector<const std::string*> name;
    auto num_of = [&](const std::string& s) {
        auto it = id.find(s);
        if (it != id.end()) return it->second;
        int k = (int)name.size(); id.emplace(std::string_view(s), k); name.push_back(&s); return k;
    };
    std::vector<int> ys; ys.reserve(nodes.size());
    for (const std::string& y : nodes) ys.push_back(num_of(y));
    const int ia = num_of(a), ib = num_of(b), n = (int)name.size();
    std::vector<double> dist(n, 1e300); std::vector<int> prev(n, -1), stops(n, 0); std::vector<char> done(n, 0);
    dist[ia] = 0.0; stops[ia] = 1;
    typedef std::pair<double, int> E;
    auto later = [&](const E& l, const E& r) { return l.first != r.first ? l.first > r.first : *name[l.second] > *name[r.second]; };
    std::priority_queue<E, std::vector<E>, decltype(later)> heap(later);
    heap.push(E(0.0, ia));
    while (!heap.empty()) {
        E top = heap.top(); heap.pop();
        const int x = top.second;
        if (done[x]) continue;
        done[x] = 1;
        if (x == ib) break;
        if (stops[x] >= max_stops) continue;
        const std::string& xs = *name[x];
        for (int y : ys) {
            if (done[y] || y == x) continue;
            double d = distance(xs, *name[y]);
            if (d > rng) continue;
            double dy = top.first + d;
            if (dy < dist[y] - 1e-9) {
                dist[y] = dy; prev[y] = x; stops[y] = stops[x] + 1;
                heap.push(E(dy, y));
            }
        }
    }
    if (ib != ia && prev[ib] < 0) return false;
    out.clear();
    for (int c = ib; c >= 0; c = prev[c]) out.push_back(*name[c]);
    std::reverse(out.begin(), out.end());
    return true;
}
// routeplan.improve_line: greedy insertion of the stop that raises value(line) most
static std::pair<Strs, double> improve_line(const Game& g, Strs line, const Strs& nodes, double rng, double circ,
                                            const std::function<double(const Strs&)>& value, Budget& budget, int max_stops, double margin = 0.01) {
    double best_v = value(line);
    while ((int)line.size() < max_stops && budget.left > 0) {
        bool has_room = line.size() > 2;
        double room = has_room ? circ * g.distance(line[0], line.back()) - g.line_miles(line) : 0.0;
        std::vector<std::tuple<double, int, std::string>> cands;
        for (int i = 0; i + 1 < (int)line.size(); i++) {
            const std::string& u = line[i]; const std::string& v = line[i + 1];
            double duv = g.distance(u, v);
            for (const std::string& x : nodes) {
                if (in(line, x) || g.distance(u, x) > rng || g.distance(x, v) > rng) continue;
                double detour = g.distance(u, x) + g.distance(x, v) - duv;
                double lim = has_room ? room : circ * g.distance(line[0], line.back()) - duv;
                if (detour > lim + 1e-9) continue;
                cands.emplace_back(detour, i, x);
            }
        }
        std::sort(cands.begin(), cands.end());
        bool found = false; Strs fl; double fv = 0.0;
        for (const auto& c : cands) {
            if (!budget.spend()) break;
            int i = std::get<1>(c);
            Strs nw(line.begin(), line.begin() + i + 1);
            nw.push_back(std::get<2>(c));
            nw.insert(nw.end(), line.begin() + i + 1, line.end());
            if (!g.line_ok(nw, rng, circ)) continue;
            double v = value(nw);
            if (v > best_v + margin * std::fabs(best_v) && (!found || v > fv)) { found = true; fl = nw; fv = v; }
        }
        if (!found) break;
        line = fl; best_v = fv;
    }
    return {line, best_v};
}

// ---------- advice.py: the pairs a player would try first ----------
int Game::shortlist_size() const { return (int)std::max<int64_t>(1, (int64_t)advice_num("Shortlist", 8)); }
double Game::pair_score(const std::string& a, const std::string& b) {
    Date d = cur_date();
    V3 A1, P1, A2, P2; double dist;
    ranking_market(a, b, d.y, d.m, A1, P1, dist);
    ranking_market(b, a, d.y, d.m, A2, P2, dist);
    return psum(A1.begin(), A1.end()) + psum(A2.begin(), A2.end());
}
// market.route_studies: the airline's route studies, oldest first (a game from before to-do 417 kept only the latest)
std::vector<Value> Game::route_studies(const std::string& p) const {
    const Value& pl = at(S("players"), p);
    std::vector<Value> out;
    const Value* xs = get(pl, "RouteStudies");
    if (truthy(xs)) { for (const Value& x : xs->as_array()) out.push_back(x); return out; }
    const Value* rs = get(pl, "RouteStudy");
    if (truthy(rs)) { Value r = *rs; const Value* no = get(r, "No"); put(r, "No", no ? *no : Value(1)); out.push_back(r); }
    return out;
}
// advice.studied_pairs (to-do 484): the pairs the airline's route studies of the last StudyMonths months found profitable
std::set<std::pair<std::string, std::string>> Game::studied_pairs(const std::string& p) const {
    std::set<Pair> out;
    if (p.empty()) return out;
    int64_t months = (int64_t)advice_num("StudyMonths", 24);
    Date d = cur_date();
    for (const Value& st : route_studies(p)) {
        Date sd = date_of(at(st, "Date"));
        if ((d.y - sd.y) * 12 + (d.m - sd.m) >= months) continue;
        const Value* rows = get(st, "Rows");
        if (!truthy(rows)) continue;
        for (const Value& r : rows->as_array()) {
            const Value* pf = get(r, "Profit");
            if (!(truthy(pf) && pf->as_double() > 0)) continue;
            std::string pr = opt_s(r, "Pair");
            size_t k = pr.find('-');
            if (k == std::string::npos) continue;
            std::string a = pr.substr(0, k), b = pr.substr(k + 1);
            out.insert(a < b ? Pair{a, b} : Pair{b, a});
        }
    }
    return out;
}
std::vector<std::pair<std::string, std::string>> Game::shortlist(const std::vector<std::pair<std::string, std::string>>& pairs, int n, const std::string& p) {
    if (advice_on()) return pairs;
    std::map<Pair, double> sc;
    for (const Pair& x : pairs) if (!sc.count(x)) sc[x] = pair_score(x.first, x.second);
    std::set<Pair> studied = studied_pairs(p);
    auto unstudied = [&](const Pair& x) { return !studied.count(x.first < x.second ? x : Pair{x.second, x.first}); };
    std::vector<Pair> out = pairs;
    std::stable_sort(out.begin(), out.end(), [&](const Pair& x, const Pair& y) {
        bool ux = unstudied(x), uy = unstudied(y);
        if (ux != uy) return !ux;
        double a = -sc[x], b = -sc[y];
        if (a != b) return a < b;
        return x < y;
    });
    size_t k = (size_t)(n ? n : shortlist_size());
    if (out.size() > k) out.resize(k);
    return out;
}
double Game::ai_pair_value(const std::string& a, const std::string& b) {
    Date d = cur_date();
    V3 A1, P1, A2, P2; double dist;
    ranking_market(a, b, d.y, d.m, A1, P1, dist);
    ranking_market(b, a, d.y, d.m, A2, P2, dist);
    double s1 = 0.0, s2 = 0.0;
    for (int c = 0; c < 3; c++) s1 = s1 + A1[c] * P1[c];
    for (int c = 0; c < 3; c++) s2 = s2 + A2[c] * P2[c];
    return (s1 + s2) / 2.718281828459045;
}

// ---------- policy._Day ----------
PolDay& Game::ensure_day(DayPtr& day, const std::string& p) {
    if (!day) { day.reset(new PolDay()); day->p = p; day->pairs = ai_pair_counts(); }
    return *day;
}
int Game::route_load(const std::string& rid) const {
    int n = 0;
    for (const auto& e : S("aircraft").as_object()) {
        const Value& a = e.second;
        if ((str(a, "Route") == rid && str(a, "Status") != "Blocked") || opt_s(a, "NextRoute") == rid) n++;
    }
    return n;
}
int Game::day_route_n(PolDay& day, const std::string& rid) {
    auto it = day.routes.find(rid);
    if (it == day.routes.end()) it = day.routes.emplace(rid, route_load(rid)).first;
    return it->second;
}
// policy.share_weight, worth (build 83): Choose share is the weight of revenue beside profit in what a route is worth
double Game::share_weight(const std::string& p) {
    try {
        const Value* v = get(policy_settings(p, "Choose"), "Share");
        if (!v || !truthy(*v)) return 0.0;
        double x = v->is_number() ? v->as_double() : (v->type() == Value::Str ? std::stod(v->as_string()) : throw std::runtime_error("share"));
        return std::max(0.0, std::min(1.0, x));
    } catch (const std::exception&) { return 0.0; }
}
double Game::worth(const std::string& p, double profit, double revenue) {
    double w = share_weight(p);
    return w > 0 ? profit + w * revenue : profit;
}
double Game::day_project(PolDay& day, const std::string& rid, int n, const std::string* typ) {
    std::string k = memo_key({"r", rid, std::to_string(n), typ ? *typ : std::string("\x01")});
    auto it = day.memo.find(k);
    if (it != day.memo.end()) return it->second;
    if (day.collect && n > 0) { day.collect->push_back(PolDay::Want{0, k, rid, "", typ ? *typ : "", typ != nullptr, {}, n}); return 0.0; }
    double v = 0.0;
    if (n > 0) { Projection o = project_route(rid, &n, typ); day.memo["\x02" + k] = o.flying; v = worth(day.p, o); }
    day.memo[k] = v;
    return v;
}
// to-do 544: the flying cost per month of the estimate under memo key k (worked out already), 0 if none
double Game::day_flying(PolDay& day, const std::string& key) const {
    auto it = day.memo.find("\x02" + key);
    return it == day.memo.end() ? 0.0 : it->second;
}
double Game::day_passengers(PolDay& day, const std::string& rid, int n, const std::string* typ) {
    std::string k = memo_key({"pax", rid, std::to_string(n), typ ? *typ : std::string("\x01")});
    auto it = day.memo.find(k);
    if (it != day.memo.end()) return it->second;
    double v = n > 0 ? project_route(rid, &n, typ).passengers : 0.0;
    day.memo[k] = v;
    return v;
}
double Game::day_project_new(PolDay& day, const std::string& x, const std::string& y, const std::string& typ, int n) {
    std::string k = memo_key({"new", x, y, typ, std::to_string(n)});
    auto it = day.memo.find(k);
    if (it != day.memo.end()) return it->second;
    if (day.collect && n > 0) { day.collect->push_back(PolDay::Want{1, k, x, y, typ, true, {}, n}); return 0.0; }
    double v = 0.0;
    if (n > 0) {
        std::map<std::string, int> others;
        auto pc = day.pairs.find(pair_key(x, y));
        others[pair_key(x, y)] = pc == day.pairs.end() ? 0 : pc->second;
        Projection o = project_new_stops(day.p, {x, y}, typ, n, others);
        day.memo["\x02" + k] = o.flying;
        v = worth(day.p, o);
    }
    day.memo[k] = v;
    return v;
}
double Game::day_project_stops(PolDay& day, const std::vector<std::string>& stops, const std::string& typ, int n) {
    std::string k = memo_key({"stops", join(stops, ","), typ, std::to_string(n)});
    auto it = day.memo.find(k);
    if (it != day.memo.end()) return it->second;
    if (day.collect && n > 0) { day.collect->push_back(PolDay::Want{2, k, "", "", typ, true, stops, n}); return 0.0; }
    double v = 0.0;
    if (n > 0) { Projection o = project_new_stops(day.p, stops, typ, n, day.pairs); day.memo["\x02" + k] = o.flying; v = worth(day.p, o); }
    day.memo[k] = v;
    return v;
}
double Game::day_gain(PolDay& day, const std::string& rid, const std::string& typ) {
    std::string ft; V3 seats; int fn = 0;
    route_seats_type(at(S("routes"), rid), ft, seats, fn);
    const std::string* t = (fn > 0 && ft == typ) ? nullptr : &typ;
    int n = day_route_n(day, rid);
    double a = day_project(day, rid, n + 1, t);
    return a - day_project(day, rid, n, t);
}
double Game::day_gain_fly(PolDay& day, const std::string& rid, const std::string& typ) {
    std::string ft; V3 seats; int fn = 0;
    route_seats_type(at(S("routes"), rid), ft, seats, fn);
    const std::string* t = (fn > 0 && ft == typ) ? nullptr : &typ;
    int n = day_route_n(day, rid);
    day_project(day, rid, n + 1, t);
    day_project(day, rid, n, t);
    std::string tk = t ? *t : std::string("\x01");
    double a = day_flying(day, memo_key({"r", rid, std::to_string(n + 1), tk}));
    return a - day_flying(day, memo_key({"r", rid, std::to_string(n), tk}));
}
const Tree& Game::day_tree(PolDay& day, const std::string& typ, const std::string& frm) {
    std::string k = typ + '\x1f' + frm;
    auto it = day.trees.find(k);
    if (it == day.trees.end()) it = day.trees.emplace(k, build_tree(day.p, typ, frm)).first;
    return it->second;
}
const std::vector<std::pair<std::vector<std::string>, double>>& Game::day_line_candidates(PolDay& day, const std::string& typ, const Value& st) {
    static const std::vector<std::pair<Strs, double>> NONE;
    int mx = (int)std::min<int64_t>(MAX_LINE_STOPS, si(st, "MaxStops", 2));
    if (mx <= 2) return NONE;
    auto hit = day.lines.find(typ);
    if (hit != day.lines.end()) return hit->second;
    double rng = num(aircraft_type(typ), "Range");
    double circ = connections_cfg().max_circuity;
    Strs nodes = effective_airports(day.p);
    Budget budget{si(st, "Budget", 1500)};
    if (!advice_on()) budget.left = std::min<int64_t>(budget.left, (int64_t)advice_num("LineTries", 30));
    auto value = [&](const Strs& line) { return day_project_stops(day, line_stops(line), typ, 1); };
    // routeplan.seed_pairs
    std::vector<Pair> near; std::vector<std::tuple<double, std::string, std::string>> far;
    for (size_t i = 0; i < nodes.size(); i++) for (size_t j = i + 1; j < nodes.size(); j++) {
        double d = distance(nodes[i], nodes[j]);
        if (d <= rng) near.push_back({nodes[i], nodes[j]});
        else if (d <= (MAX_LINE_STOPS - 1) * rng) far.emplace_back(ai_pair_value(nodes[i], nodes[j]), nodes[i], nodes[j]);
    }
    {
        std::vector<Pair> sl = shortlist(near, std::max(6, shortlist_size()), day.p);
        std::vector<std::pair<double, Pair>> keyed;
        for (const Pair& pr : sl) keyed.push_back({-day_project_new(day, pr.first, pr.second, typ, 1), pr});
        std::stable_sort(keyed.begin(), keyed.end(), [](const std::pair<double, Pair>& a, const std::pair<double, Pair>& b) { return a.first < b.first; });
        near.clear();
        for (size_t i = 0; i < keyed.size() && i < 6; i++) near.push_back(keyed[i].second);
    }
    std::stable_sort(far.begin(), far.end(), [](const std::tuple<double, std::string, std::string>& a, const std::tuple<double, std::string, std::string>& b) {
        return -std::get<0>(a) < -std::get<0>(b); });
    if (far.size() > 6) far.resize(6);
    std::vector<Strs> seeds;
    for (const Pair& pr : near) seeds.push_back({pr.first, pr.second});
    for (const auto& f : far) {
        Strs ln;
        if (shortest_line(std::get<1>(f), std::get<2>(f), nodes, rng, mx, ln) && line_ok(ln, rng, circ)) seeds.push_back(ln);
    }
    std::vector<std::pair<Strs, double>> found;
    for (const Strs& ln : seeds) {
        if (budget.left <= 0) break;
        std::pair<Strs, double> r = improve_line(*this, ln, nodes, rng, circ, value, budget, mx);
        if (r.first.size() >= 3 && r.second > 0) {
            bool had = false;
            for (auto& f : found) if (f.first == r.first) { f.second = r.second; had = true; }
            if (!had) found.push_back(r);
        }
    }
    std::stable_sort(found.begin(), found.end(), [](const std::pair<Strs, double>& a, const std::pair<Strs, double>& b) { return -a.second < -b.second; });
    if (found.size() > 8) found.resize(8);
    return day.lines[typ] = found;
}

// ---------- city pairs Profit guard dropped; aircraft taken off a route ----------
void Game::note_dropped_pairs(const std::string& p, const std::string& rid) {
    const Value* r = get(S("routes"), rid);
    if (!r) return;
    std::vector<Pair> legs = route_leg_pairs(*r);
    Value& d = sub_object(at(S("players"), p), "PolicyDroppedPairs");
    for (const Pair& pr : legs) {
        Object o; o["Route"] = Value(rid); o["Since"] = Value(cur_day()); o["Until"] = Value(cur_day() + DROP_KEEP_DAYS);
        put(d, pair_key(pr.first, pr.second), Value(std::move(o)));
    }
}
Value* Game::dropped_pairs(const std::string& p) {
    Value* d = get(at(S("players"), p), "PolicyDroppedPairs");
    if (!d || !truthy(*d)) return nullptr;
    int64_t today = cur_day();
    Strs gone;
    for (const auto& e : d->as_object()) if (inum(e.second, "Until") <= today) gone.push_back(e.first);
    for (const std::string& k : gone) d->as_object().erase(k);
    return d;
}
std::string Game::dropped_leg(const std::string& p, const std::vector<std::pair<std::string, std::string>>& pairs) {
    Value* d = dropped_pairs(p);
    if (!d || !truthy(*d)) return "";
    for (const Pair& pr : pairs) {
        const Value* v = get(*d, pair_key(pr.first, pr.second));
        if (v && truthy(*v)) {
            Date s = civil_from_days(inum(*v, "Since")), u = civil_from_days(inum(*v, "Until"));
            return "not " + pr.first + "-" + pr.second + ": Profit guard dropped route " + str(*v, "Route") + " on it on " + date_string(s.y, s.m, s.d) +
                   " (kept off for six months, until " + date_string(u.y, u.m, u.d) + ")";
        }
    }
    return "";
}
void Game::note_taken_off(const std::string& p, const std::string& aid, int days, const std::string& by) {
    const Value* a = get(S("aircraft"), aid);
    if (!a || str(*a, "Owner") != p || str(*a, "Route").empty()) return;
    Object ko;
    if (const Value* old = get(at(S("players"), p), "PolicyKeepOff")) if (old->type() == Value::Obj)
        for (const auto& e : old->as_object()) if (inum(e.second, "Until") > cur_day()) ko[e.first] = e.second;
    Object o; o["Route"] = at(*a, "Route"); o["Since"] = Value(cur_day()); o["Until"] = Value(cur_day() + days);
    if (!by.empty()) o["By"] = Value(by);
    ko[aid] = Value(std::move(o));
    put(at(S("players"), p), "PolicyKeepOff", Value(std::move(ko)));
}
void Game::kept_off(const std::string& p, const std::string& aid, std::string& rid, std::string& text) const {
    rid.clear(); text.clear();
    const Value* ko = get(at(S("players"), p), "PolicyKeepOff");
    const Value* v = ko ? get(*ko, aid) : nullptr;
    if (!v || !truthy(*v) || inum(*v, "Until") <= cur_day()) return;
    rid = str(*v, "Route");
    std::string by = opt_s(*v, "By");
    Date s = civil_from_days(inum(*v, "Since")), u = civil_from_days(inum(*v, "Until"));
    text = "not route " + rid + ": " + (by.empty() ? "you" : by) + " took it off that route on " + date_string(s.y, s.m, s.d) + " (kept off for " +
           std::to_string(inum(*v, "Until") - inum(*v, "Since")) + " days, until " + date_string(u.y, u.m, u.d) + ")";
}
// policy._shuttle_routes: {pair key: route id} of the airline's two-airport repeating routes, made or waiting to be made
std::map<std::string, std::string> shuttle_routes(const Game& g, const std::string& p) {
    std::map<std::string, std::string> out;
    const Value& pl = at(g.part("players"), p);
    for (const Value* r : g.routes_of(p)) {
        const Array& aps = at(*r, "Airports").as_array();
        if (str(*r, "Type") == "Periodic" && aps.size() == 2 && !listed(pl, "PolicyFerries", str(*r, "Id")))
            out.emplace(pair_key(aps[0].as_string(), aps[1].as_string()), str(*r, "Id"));
    }
    for (const Value* q : g.queued_actions(p, "CreateRoute")) {
        const Value& x = at(*q, "Args");
        const Array& aps = at(x, "Airports").as_array();
        if (str(x, "Type") == "Periodic" && aps.size() == 2) out.emplace(pair_key(aps[0].as_string(), aps[1].as_string()), str(x, "Route"));
    }
    return out;
}

// ---------- a plan for an aircraft (policy.plan_for, describe, carry_out, _plan_text) ----------
static std::string describe(const Plan& c, const std::string& loc) {
    std::string name = c.has_line ? dash(c.line) + " out and back" : dash(c.stops);
    std::string s = !c.route.empty() ? "route " + c.route : name + " (new route)";
    s += ", " + fmt_money(c.gain) + " per month";
    if (c.at != loc) s += " after a repositioning flight " + dash(c.path) + " costing " + fmt_money(c.ferry_cost);
    return s;
}
Value plan_value(const Plan& plan, bool along) {
    Object o;
    o["Stops"] = list_value(plan.stops);
    o["Line"] = plan.has_line ? list_value(plan.line) : Value();
    o["Route"] = plan.route.empty() ? Value() : Value(plan.route);
    o["Gain"] = Value(plan.gain);
    o["At"] = Value(plan.at);
    o["Path"] = list_value(plan.path);
    o["FerryCost"] = Value(plan.ferry_cost);
    o["Days"] = plan.has_days ? Value(plan.days) : Value();
    if (along) o["Along"] = plan.along ? Value(true) : Value();
    return Value(std::move(o));
}
// to-do 542: the listed estimates worked out together on several cores, then kept in the day's memo as day_project,
// day_project_new and day_project_stops would have kept them (the same values: nothing in the game changes meanwhile)
void Game::day_fill(PolDay& day, std::vector<PolDay::Want>& want, Readers& rd) {
    std::vector<const PolDay::Want*> todo;
    std::set<std::string> seen;
    for (const PolDay::Want& w : want) if (!day.memo.count(w.key) && seen.insert(w.key).second) todo.push_back(&w);
    if (todo.empty()) return;
    std::vector<double> v(todo.size()), fl(todo.size());
    const PolDay& d = day;
    share_out(rd, (int)todo.size(), [&](Game& g, int i) {
        const PolDay::Want& w = *todo[i];
        int n = w.n;
        Projection o;
        if (w.kind == 0) o = g.project_route(w.a, &n, w.has_typ ? &w.typ : nullptr);
        else if (w.kind == 1) {
            std::map<std::string, int> others;
            auto pc = d.pairs.find(pair_key(w.a, w.b));
            others[pair_key(w.a, w.b)] = pc == d.pairs.end() ? 0 : pc->second;
            o = g.project_new_stops(d.p, {w.a, w.b}, w.typ, n, others);
        } else o = g.project_new_stops(d.p, w.stops, w.typ, n, d.pairs);
        v[i] = g.worth(d.p, o); fl[i] = o.flying;
    });
    for (size_t i = 0; i < todo.size(); i++) { day.memo[todo[i]->key] = v[i]; day.memo["\x02" + todo[i]->key] = fl[i]; }
}
bool Game::plan_for(const std::string& p, const std::string& aid, PolDay& day, const Value& st, Plan& best_out, std::vector<std::string>& runners,
                    std::string& why, const std::string& loc0, const std::string& exclude, Readers* rd) {
    runners.clear(); why.clear();
    const std::string typ = str(at(S("aircraft"), aid), "Type");
    const std::string loc = loc0.empty() ? str(at(S("aircraft"), aid), "Location") : loc0;
    double rng = num(aircraft_type(typ), "Range");
    Strs eff = effective_airports(p);
    if (!in(eff, loc)) { why = "no usable landing rights at " + loc + ", where it stands"; return false; }
    Strs avoid;
    if (const Value* av = get(at(S("players"), p), "AIAvoid")) if (const Value* l = get(*av, aid)) if (l->type() == Value::Arr) avoid = strings_of(*l);
    std::string off_rid, off_text;
    kept_off(p, aid, off_rid, off_text);
    Strs skipped;
    bool ferry_on = sb(st, "Ferry", false);
    std::map<std::string, std::string> shuttles = shuttle_routes(*this, p);
    std::vector<Plan> cands;
    const Tree* tree = ferry_on ? &day_tree(day, typ, loc) : nullptr;
    auto start_at = [&](const Strs& stops, std::string& at_, Strs& path, double& fc) {
        if (in(stops, loc)) { at_ = loc; path = {loc}; fc = 0.0; return true; }
        if (!tree) return false;
        return tree->join(stops, at_, path, fc);
    };
    const Value& pl = at(S("players"), p);
    // (1) the airline's two-airport routes and any new pair between two of its airports, by the outlook's projection
    bool have_tryable = false; std::set<std::string> tryable;
    if (!advice_on()) {
        have_tryable = true;
        std::vector<Pair> prs;
        for (size_t i = 0; i < eff.size(); i++) for (size_t j = i + 1; j < eff.size(); j++) {
            const std::string& x = eff[i]; const std::string& y = eff[j];
            if (!(distance(x, y) <= rng)) continue;
            std::string k = pair_key(x, y);
            if (in(avoid, k)) continue;
            auto sh = shuttles.find(k);
            if (sh != shuttles.end() && has(S("routes"), sh->second)) continue;
            std::string a_; Strs pa; double fc;
            if (!start_at({x, y}, a_, pa, fc)) continue;
            prs.push_back({x, y});
        }
        for (const Pair& x : shortlist(prs, 0, p)) tryable.insert(pair_key(x.first, x.second));
    }
    std::set<Strs> have;
    auto gen = [&]() {
    cands.clear(); skipped.clear();
    for (size_t i = 0; i < eff.size(); i++) for (size_t j = i + 1; j < eff.size(); j++) {
        const std::string& x = eff[i]; const std::string& y = eff[j];
        std::string k = pair_key(x, y);
        if (in(avoid, k) || distance(x, y) > rng) continue;
        std::string why_off = dropped_leg(p, {{x, y}});
        if (!why_off.empty()) { skipped.push_back(why_off); continue; }
        Plan c;
        if (!start_at({x, y}, c.at, c.path, c.ferry_cost)) continue;
        auto sh = shuttles.find(k);
        std::string rid = sh == shuttles.end() ? std::string() : sh->second;
        if (!rid.empty() && listed(pl, "PolicyRetire", rid)) continue;
        if (!rid.empty() && (rid == off_rid || rid == exclude)) {
            if (rid == off_rid) skipped.push_back(off_text);
            continue;
        }
        double gain;
        if (!rid.empty() && has(S("routes"), rid)) gain = day_gain(day, rid, typ);
        else {
            if (have_tryable && !tryable.count(k)) continue;
            int n = 0;
            if (!rid.empty()) { auto it = day.routes.find(rid); n = it == day.routes.end() ? 0 : it->second; }
            double g1 = day_project_new(day, x, y, typ, n + 1);
            gain = g1 - day_project_new(day, x, y, typ, n);
        }
        c.stops = {c.at, c.at == x ? y : x}; c.route = rid; c.gain = gain;
        cands.push_back(c);
    }
    // (2) the airline's longer repeating routes: what one more aircraft adds to the route's projected profit
    have.clear();
    {
        Strs rids;
        for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
        for (const std::string& rid : rids) {
            const Value& r = at(S("routes"), rid);
            Strs aps = strings_of(at(r, "Airports"));
            if (str(r, "Type") != "Periodic" || aps.size() < 3) continue;
            have.insert(aps);
            if (listed(pl, "PolicyRetire", rid)) continue;
            std::vector<Pair> legs = route_leg_pairs(r);
            bool far = false, avoided = false;
            for (const Pair& pr : legs) { if (distance(pr.first, pr.second) > rng) far = true; }
            for (const Pair& pr : legs) { if (in(avoid, pair_key(pr.first, pr.second))) avoided = true; }
            if (far || avoided || rid == exclude) continue;
            if (rid == off_rid) { skipped.push_back(off_text); continue; }
            std::string why_off = dropped_leg(p, legs);
            if (!why_off.empty()) { skipped.push_back(why_off); continue; }
            Plan c;
            if (!start_at(aps, c.at, c.path, c.ferry_cost)) continue;
            c.stops = aps; c.route = rid; c.gain = day_gain(day, rid, typ);
            cands.push_back(c);
        }
    }
    // (3) new lines of 3 or more stops, flown out and back
    {
        std::vector<std::pair<Strs, double>> lines = day_line_candidates(day, typ, st);
        for (const auto& lv : lines) {
            const Strs& line = lv.first;
            Strs stops = line_stops(line);
            if (have.count(stops)) continue;
            std::string why_off = dropped_leg(p, stop_legs(stops));
            if (!why_off.empty()) { skipped.push_back(why_off); continue; }
            auto nl = day.new_lines.find(line);
            std::string rid = nl == day.new_lines.end() ? std::string() : nl->second;
            if (!rid.empty() && rid == exclude) continue;
            int n = 0;
            if (!rid.empty()) { auto it = day.routes.find(rid); n = it == day.routes.end() ? 0 : it->second; }
            Plan c;
            if (!start_at(stops, c.at, c.path, c.ferry_cost)) continue;
            c.stops = stops; c.has_line = true; c.line = line; c.route = rid;
            double g1 = day_project_stops(day, stops, typ, n + 1);
            c.gain = g1 - day_project_stops(day, stops, typ, n);
            cands.push_back(c);
        }
    }
    };
    // to-do 542: a first pass lists the estimates the candidates need; they are worked out together on several cores,
    // and the real pass then finds them all in the day's memo (the line candidates are found first, as they would be)
    if (pool_ && !par_ && pool_->threads() > 1) {
        day_line_candidates(day, typ, st);
        std::vector<PolDay::Want> want;
        day.collect = &want;
        struct Unset { PolDay& d; ~Unset() { d.collect = nullptr; } } unset{day};
        gen();
        day.collect = nullptr;
        Readers local;
        day_fill(day, want, rd ? *rd : local);
    }
    gen();
    std::string kept = skipped.empty() ? std::string() : "; " + skipped[0];
    if (cands.empty()) {
        why = std::string(NO_PAIR) + " within its " + std::to_string((int64_t)rng) + "-mile range" + (ferry_on ? "" : " from " + loc) + kept;
        return false;
    }
    for (Plan& c : cands) {
        c.days = flight_days(typ, c.path); c.has_days = true;
        c.score = c.gain - c.ferry_cost - std::max(0.0, c.gain) * c.days / 30.0;
    }
    int best_local = -1, best_away = -1;
    for (int i = 0; i < (int)cands.size(); i++) {
        if (cands[i].at == loc) { if (best_local < 0 || cands[i].gain > cands[best_local].gain) best_local = i; }
        else { if (best_away < 0 || cands[i].score > cands[best_away].score) best_away = i; }
    }
    int best = best_local;
    if (best_away >= 0) {
        double bar = best_local >= 0 ? cands[best_local].gain + sd(st, "FerryMargin", 0.2) * std::fabs(cands[best_local].gain) : -1e18;
        if (cands[best_away].score > bar) best = best_away;
    }
    std::vector<int> ranked;
    for (int i = 0; i < (int)cands.size(); i++) ranked.push_back(i);
    std::stable_sort(ranked.begin(), ranked.end(), [&](int a, int b) { return -cands[a].score < -cands[b].score; });
    double min_profit = sd(st, "MinProfit", 0.0);
    if (best < 0 || cands[best].score <= min_profit) {
        for (size_t i = 0; i < ranked.size() && i < 3; i++) runners.push_back(describe(cands[ranked[i]], loc));
        why = "nothing adds more than " + fmt_money(min_profit) + " per month (best: " + describe(cands[ranked[0]], loc) + ")" + kept;
        return false;
    }
    for (int i : ranked) if (i != best && runners.size() < 3) runners.push_back(describe(cands[i], loc));
    best_out = cands[best];
    best_out.kept_off = kept;
    return true;
}

// policy.carry_out: queue the plan's actions; "" when queued, else the reason it could not be
std::string Game::carry_out(const std::string& p, const std::string& aid, Plan& plan, const std::string& loc0) {
    const std::string typ = str(at(S("aircraft"), aid), "Type");
    const std::string loc = loc0.empty() ? str(at(S("aircraft"), aid), "Location") : loc0;
    const Strs stops = plan.stops;
    std::string rid = plan.route;
    if (!rid.empty()) {
        bool ok = route_owned_q(p, rid);
        if (!ok) for (const Value* q : queued_actions(p, "CreateRoute")) if (str(at(*q, "Args"), "Route") == rid) ok = true;
        if (!ok) rid.clear();
    }
    double rng = num(aircraft_type(typ), "Range");
    Strs path = !plan.path.empty() ? plan.path : Strs{loc, plan.at};
    // dry run: the checks the actions would make, before anything is queued
    std::string prob;
    bool bad = route_problems(p, stops, "Periodic", true, prob);
    if (!bad) { for (const Pair& pr : stop_legs(stops)) if (distance(pr.first, pr.second) > rng) { prob = "a leg is longer than its range"; bad = true; break; } }
    if (!bad && plan.at != loc) {
        bad = route_problems(p, path, "Finite", true, prob);
        if (!bad) for (const Pair& pr : zip_legs(path)) if (distance(pr.first, pr.second) > rng) { prob = "a leg of the repositioning flight is longer than its range"; bad = true; break; }
    }
    if (bad && !prob.empty()) return prob;
    bool nw = rid.empty();
    if (nw) {
        std::string base = (computer_q(p) ? player_name(p) + " " : std::string()) + dash(plan.has_line ? plan.line : stops);
        bool express = plan.has_line && sb(policy_settings(p, "RouteIdle"), "Express", false);
        std::string res = queue_create_route(p, stops, "Periodic", unique_route_name(p, base), false, express, nullptr, "", rid);
        if (!res.empty()) return res;
        for (Value& q : S("queue").as_array()) if (str(q, "Player") == p && str(q, "Action") == "CreateRoute" && str(at(q, "Args"), "Route") == rid) {
            put(at(q, "Args"), "PolicyAircraft", Value(plan.at == loc ? 1 : 0));
            put(at(q, "Args"), "MadeBy", Value("policy"));
        }
    }
    if (plan.at != loc) {
        std::string fid;
        std::string res = queue_create_route(p, path, "Finite", unique_route_name(p, "Reposition " + aid + " " + dash(path)), true, false, nullptr, "", fid);
        if (!res.empty()) return res;
        sub_array(at(S("players"), p), "PolicyFerries").as_array().push_back(Value(fid));
        assign_route(p, aid, fid, "");
        assign_route(p, aid, rid, fid);
    } else assign_route(p, aid, rid, "");
    if (nw) optimize_route_prices(p, rid);
    plan.route = rid;
    return "";
}
std::string Game::plan_text(const std::string& aid, const Plan& plan, const std::string& loc0) const {
    const Value& a = at(S("aircraft"), aid);
    const std::string loc = loc0.empty() ? str(a, "Location") : loc0;
    std::string name = plan.has_line ? dash(plan.line) + " out and back" : dash(plan.stops);
    std::string where = !plan.route.empty() ? "joins route " + plan.route + " (" + name + ")" : "opens route " + name;
    std::string ferry;
    if (plan.along) ferry = ", flying on along its route to " + plan.at + " first";
    else if (plan.at != loc) ferry = ", flying " + dash(plan.path) + " first (a repositioning flight, about " + fmt_money(plan.ferry_cost) + ", " +
                                     fmt("%.1f", plan.has_days ? plan.days : 0.0) + " days)";
    return str(a, "Type") + " " + aid + " at " + loc + " " + where + ferry + ": estimate " + fmt_money(plan.gain) + " per month";
}
static std::string replace_first(const std::string& s, const std::string& what, const std::string& with) {
    std::string out; size_t pos = 0;
    for (;;) { size_t k = s.find(what, pos); if (k == std::string::npos) break; out += s.substr(pos, k - pos) + with; pos = k + what.size(); }
    return out + s.substr(pos);
}

// ---------- Route every idle aircraft ----------
void Game::route_idle(const std::string& p, DayPtr& dayp) {
    std::string md = policy_mode(p, "RouteIdle");
    if (md == "off") return;
    const Value st = policy_settings(p, "RouteIdle");
    sub_object(at(S("players"), p), "PolicyNothing");
    auto nothing = [&]() -> Value& { return at(at(S("players"), p), "PolicyNothing"); };
    for (const std::string& aid : idle_aircraft(p)) {
        std::string key = "RouteIdle|" + aid;
        if (md == "suggest") {
            bool recent = false;
            for (const Value& s : suggestions(p)) if (str(s, "Key") == key) { recent = cur_day() - inum(s, "Day") < SUGGESTION_DAYS; break; }
            if (recent || skipped_q(p, key)) continue;
        }
        PolDay& day = ensure_day(dayp, p);
        Plan plan; Strs runners; std::string why_not;
        const std::string a_type = str(at(S("aircraft"), aid), "Type"), a_loc = str(at(S("aircraft"), aid), "Location");
        if (!plan_for(p, aid, day, st, plan, runners, why_not)) {
            drop_suggestion(p, key);
            const Value* last = get(nothing(), aid);
            if (cur_day() - (last ? last->as_int() : -1000000000) >= NOTHING_PAYS_DAYS) {
                put(nothing(), aid, Value(cur_day()));
                std::string did = log_decision(p, "RouteIdle", md, Value(aid), "leave idle at " + a_loc, "nothing done", why_not, runners);
                tell(p, "Policy: " + a_type + " " + aid + " stays idle at " + a_loc + ": " + why_not + ".", did);
                if (!starts_with(why_not, NO_PAIR)) {
                    Value& pl = at(S("players"), p);
                    const Value* n = get(pl, "PolicyStuck");
                    put(pl, "PolicyStuck", Value((n ? n->as_int() : 0) + 1));
                }
            }
            continue;
        }
        nothing().as_object().erase(aid);
        std::string text = plan_text(aid, plan);
        std::string reason;
        if (plan.at != a_loc)
            reason = "maximum estimated monthly profit added after the repositioning flight; beats the best from " + a_loc + " by more than " +
                     std::to_string(py_round_int(100 * num(st, "FerryMargin"))) + "%";
        else reason = "maximum estimated monthly profit added of the routes from " + a_loc;
        reason += plan.kept_off;
        if (md == "suggest") {
            std::string did = log_decision(p, "RouteIdle", md, Value(aid), text, "proposed", reason, runners);
            suggest(p, key, "RouteIdle", text, plan_value(plan, false), did);
            continue;
        }
        std::string res = carry_out(p, aid, plan);
        if (!res.empty()) {
            std::string did = log_decision(p, "RouteIdle", md, Value(aid), text, "not done: " + res, reason, runners);
            tell(p, "Policy: " + aid + " could not be routed: " + res + ".", did);
            continue;
        }
        commit_plan(day, plan);
        std::string did = log_decision(p, "RouteIdle", md, Value(aid), replace_first(text, "opens route", "opens route " + plan.route + ","), "queued", reason, runners);
        tell(p, "Policy: " + text + ".", did);
    }
}
void Game::commit_plan(PolDay& day, const Plan& plan) {
    if (plan.stops.size() == 2) day.pairs[pair_key(plan.stops[0], plan.stops[1])]++;
    if (plan.has_line) day.new_lines[plan.line] = plan.route;
    if (!plan.route.empty()) {
        int n;
        if (has(S("routes"), plan.route)) n = day_route_n(day, plan.route);
        else { auto it = day.routes.find(plan.route); n = it == day.routes.end() ? 0 : it->second; }
        day.routes[plan.route] = n + 1;
    }
}

// ---------- Serve these cities ----------
static bool serve_all_q(const std::string& text) {
    std::string t = strip(text);
    size_t a = 0, b = t.size();
    while (a < b && (t[a] == '(' || t[a] == ')')) a++;
    while (b > a && (t[b - 1] == '(' || t[b - 1] == ')')) b--;
    return lower(strip(t.substr(a, b - a))) == "all";
}
std::vector<std::string> Game::serve_cities(const std::string& p) const {
    if (policy_mode(p, "Serve") == "off") return {};
    std::string cities = ss(policy_settings(p, "Serve"), "Cities", "");
    if (serve_all_q(cities)) {
        Strs eff = effective_airports(p);
        double t = (double)cur_date().y;
        std::vector<std::pair<double, std::string>> keyed;
        for (const std::string& c : eff) keyed.push_back({-city_population(c, t), c});
        std::stable_sort(keyed.begin(), keyed.end());
        Strs out;
        for (const auto& k : keyed) out.push_back(k.second);
        return out;
    }
    Strs out;
    const Value* groups = get(policy_of(p), "Groups");
    static const Value NOGROUPS = Value(Object());
    for (const ListEntry& e : list_entries(cities, groups ? *groups : NOGROUPS)) for (const std::string& c : e.airports) if (!in(out, c)) out.push_back(c);
    return out;
}
std::vector<std::string> Game::serving(const std::string& p, const std::string& city) const {
    Strs out;
    for (const Value* a : aircraft_of(p)) {
        for (const std::string& rid : {str(*a, "Route"), opt_s(*a, "NextRoute")}) {
            const Value* r = get(S("routes"), rid);
            if (r && str(*r, "Type") == "Periodic" && !truthy(get(*r, "Reposition")) && listed(*r, "Airports", city)) { out.push_back(str(*a, "Id")); break; }
        }
    }
    return out;
}
bool Game::route_stops(const std::string& p, const std::string& rid, std::vector<std::string>& stops) const {
    if (const Value* r = get(S("routes"), rid)) { stops = strings_of(at(*r, "Airports")); return true; }
    for (const Value* q : queued_actions(p, "CreateRoute")) if (str(at(*q, "Args"), "Route") == rid) { stops = strings_of(at(at(*q, "Args"), "Airports")); return true; }
    return false;
}
static bool serve_queued_q(const Game& g, const std::string& p, const std::string& city) {
    for (const Value* q : g.queued_actions(p, "AssignRoute")) {
        Strs stops;
        if (g.route_stops(p, str(at(*q, "Args"), "Route"), stops) && in(stops, city)) return true;
    }
    return false;
}
bool Game::hand_made_q(const std::string& p, const std::string& rid) const {
    const Value* r = get(S("routes"), rid);
    return r && truthy(*r) && opt_s(*r, "MadeBy") != "policy" && opt_s(at(S("players"), p), "Type") == "Human";
}
std::string Game::serve_guard(const std::string& p, const Value& st) {
    if (!sb(st, "StopBelowReserve", true)) return "";
    double floor = cash_floor(p), cash = num(at(S("players"), p), "Cash");
    if (cash < floor) return "cash (" + fmt_money(cash) + ") is below the reserve (" + fmt_money(floor) + ") (stop_below_reserve=on)";
    return "";
}
Value& Game::serve_pauses(const std::string& p) {
    Value& pl = at(S("players"), p);
    if (has(pl, "PolicyServeGaveUp")) {
        Value old = at(pl, "PolicyServeGaveUp");
        pl.as_object().erase("PolicyServeGaveUp");
        Value& sp = sub_object(at(S("players"), p), "PolicyServePaused");
        if (old.type() == Value::Obj) for (const auto& e : old.as_object()) put(sp, e.first, e.second);
    }
    return sub_object(at(S("players"), p), "PolicyServePaused");
}
bool Game::serve_paused(const std::string& p, const std::string& city) {
    const Value* d = get(serve_pauses(p), city);
    return d && !d->is_null() && cur_day() - d->as_int() < SERVE_PAUSE_DAYS;
}
// policy.kept_in_place: why the policy must not move or sell the aircraft, or ""
std::string Game::kept_in_place(const std::string& p, const std::string& aid) {
    const std::string rid = opt_s(at(S("aircraft"), aid), "Route");
    const Value* r = get(S("routes"), rid);
    if (!r || !truthy(*r)) return "";
    Strs aps = strings_of(at(*r, "Airports"));
    // to-do 533: the last aircraft of a route whose Keep last switch is on (was: any aircraft on a route made by hand)
    if (truthy(get(*r, "KeepLast"))) {
        int on = 0;
        for (const Value* a : aircraft_of(p)) if (opt_s(*a, "Route") == rid) ++on;
        if (on <= 1) return "it is the last aircraft on route " + rid + " (" + dash(aps) + "), whose Keep last switch is on";
    }
    bool have_guard = false; std::string guard;
    for (const std::string& c : serve_cities(p)) {
        if (in(aps, c) && serving(p, c).size() <= 1) {
            if (!have_guard) { guard = serve_guard(p, policy_settings(p, "Serve")); have_guard = true; }
            if (!guard.empty() || serve_paused(p, c)) continue;
            return "it is the last aircraft serving " + c + " (Serve)";
        }
    }
    return "";
}
static bool serve_types(const Value& st, Strs& out) {
    std::string v = strip(ss(st, "Types", "all"));
    if (const Value* x = get(st, "Types")) if (x->type() != Value::Str) v = "";
    if (v.empty() || lower(v) == "all" || lower(v) == "any") return false;
    out.clear();
    std::string cur;
    for (char c : v) { if (c == ',' || isspace((unsigned char)c)) { if (!cur.empty()) out.push_back(cur); cur.clear(); } else cur += c; }
    if (!cur.empty()) out.push_back(cur);
    return true;
}
bool Game::route_settled_q(const std::string& rid, const Value& st, int dflt) const {
    const Value* r = get(S("routes"), rid);
    if (!r || !truthy(get(*r, "Created"))) return true;
    return month_index(date_of(at(*r, "Created"))) + si(st, "SettleMonths", dflt) <= cur_month_index() - 1;
}
static bool serve_max_loss(const Value& st, double& ml) {
    const Value* l = get(st, "Losing");
    if (l && !l->is_null()) { ml = 0.0; return true; }
    const Value* v = get(st, "MaxLoss");
    if (!v || (v->type() == Value::Str && v->as_string() == "any")) return false;
    ml = v->as_double();
    return true;
}
bool Game::airline_lost(const std::string& p, double& lost) const {
    int mi = cur_month_index();
    int k = 0; double tot = 0.0;
    for (int j = 1; j <= 3; j++) { Summary m = month_totals(p, mi - j); if (m.departures > 0) { k++; tot = tot + m.profit; } }
    if (k == 3 && tot < 0) { lost = -tot; return true; }
    return false;
}
static std::string losing_text(const Value& st, double ml) {
    const Value* l = get(st, "Losing");
    if (l && !l->is_null())
        return "and while the airline lost " + fmt_money(l->as_double()) + " over its last three months Serve makes no route that loses money (stop_while_losing=on)";
    return "more than max_loss (" + fmt_money(ml) + ")";
}
std::vector<std::vector<std::string>> Game::serve_lines(const std::string& p, const std::string& city, double rng, const std::vector<std::string>& eff, const Value& st) {
    std::string fr = ss(st, "From", "best");
    if (fr == "home") {
        std::string h = home_base(p);
        if (in(eff, h) && h != city) {
            Strs line;
            if (shortest_line(h, city, eff, rng, SERVE_MAX_LINE, line) && dropped_leg(p, zip_legs(line)).empty()) return {line};
        }
    }
    std::vector<Strs> out;
    std::vector<std::pair<double, std::string>> keyed;
    for (const std::string& x : eff) if (x != city) keyed.push_back({distance(x, city), x});
    std::stable_sort(keyed.begin(), keyed.end());
    LineTable* table = keyed.empty() ? nullptr : &line_table(eff, rng, SERVE_MAX_LINE);     // one look-up of the list for all the questions below
    for (const auto& kx : keyed) {
        Strs line;
        bool have = shortest_line(kx.second, city, eff, rng, SERVE_MAX_LINE, line, table);
        if (have && !dropped_leg(p, zip_legs(line)).empty()) continue;
        if (have && std::find(out.begin(), out.end(), line) == out.end()) {
            if (fr != "best") return {line};
            out.push_back(line);
        }
    }
    if (!advice_on() && (int)out.size() > shortlist_size()) out.resize(shortlist_size());
    return out;
}
bool Game::serve_reaches(const std::string& p, const std::string& city, const std::string& typ, const std::vector<std::string>& eff, const Value& st, PolDay& day) {
    const Tree& tree = day_tree(day, typ, home_base(p));
    for (const Strs& line : serve_lines(p, city, num(aircraft_type(typ), "Range"), eff, st)) {
        std::string w; Strs pa; double c;
        if (tree.join(line.size() == 2 ? line : line_stops(line), w, pa, c)) return true;
    }
    return false;
}
bool Game::serve_estimate(const std::string& p, const std::string& city, const std::string& typ, const std::vector<std::string>& eff, const Value& st, PolDay& day, double& best) {
    bool have = false;
    Frozen frozen(*this);       // speed: estimates only; the route index is checked once for all the lines
    for (const Strs& line : serve_lines(p, city, num(aircraft_type(typ), "Range"), eff, st)) {
        double g = day_project_stops(day, line.size() == 2 ? line : line_stops(line), typ, 1);
        best = have ? std::max(best, g) : g;
        have = true;
    }
    return have;
}
namespace { struct Bought { bool some = false; std::string result, reason; }; }
static Bought serve_buy(Game& g, const std::string& p, const std::string& city, const Value& st, PolDay& day, const std::string& md, const std::string& why) {
    Bought out;
    Strs eff = g.effective_airports(p), allowed;
    bool limited = serve_types(st, allowed);
    auto ok_type = [&](const std::string& t) { return !limited || in(allowed, t); };
    std::set<std::string> own;
    for (const Value* a : g.aircraft_of(p)) own.insert(str(*a, "Type"));
    for (const std::string& t : own) if (ok_type(t) && g.serve_reaches(p, city, t, eff, st, day)) return out;
    std::set<std::string> coming;
    for (const Value* o : g.orders_of(p)) if (!str(*o, "Type").empty() && ok_type(str(*o, "Type"))) coming.insert(str(*o, "Type"));
    for (const Value* q : g.queued_actions(p, "BuyAircraft")) { std::string t = opt_s(at(*q, "Args"), "Type"); if (!t.empty() && ok_type(t)) coming.insert(t); }
    out.some = true;
    for (const std::string& t : coming) if (g.serve_reaches(p, city, t, eff, st, day)) {
        out.result = "nothing done"; out.reason = "waiting for the " + t + " on order, which can reach " + city; return out;
    }
    if (g.fleet_full_q(p)) { out.result = "nothing done"; out.reason = why + "; no type you have reaches it and the fleet is at its limit"; return out; }
    std::string of_types = limited ? " of types=" + join(allowed, ", ") : std::string();
    std::vector<std::pair<double, std::string>> ok;
    int yr = g.cur_date().y;
    for (const std::string& t : g.available_types(yr)) if (ok_type(t) && g.serve_reaches(p, city, t, eff, st, day)) ok.push_back({g.aircraft_price(t, yr), t});
    std::sort(ok.begin(), ok.end());
    if (ok.empty()) { out.result = "nothing done"; out.reason = why + "; no type on sale" + of_types + " reaches it through your airports"; return out; }
    double price = ok[0].first; const std::string t = ok[0].second;
    double ml;
    if (serve_max_loss(st, ml)) {
        double gg;
        if (g.serve_estimate(p, city, t, eff, st, day, gg) && gg < -ml) {
            out.result = "nothing done";
            out.reason = why + "; a " + t + " would reach it, but its route is estimated to lose " + fmt_money(-gg) + " per month, " + losing_text(st, ml);
            return out;
        }
    }
    if (price > g.spendable(p)) {
        out.result = "nothing done";
        out.reason = why + "; a " + t + " would reach it, but it costs " + fmt_money(price) + " and the cash above the reserve is " + fmt_money(std::max(0.0, g.spendable(p)));
        return out;
    }
    std::string text = "order a " + t + " for " + fmt_money(price) + " to serve " + city;
    std::string reason = why + "; the " + t + " is the cheapest type on sale" + of_types + " that reaches " + city + " (buy=on)";
    if (md == "suggest") {
        std::string did = g.log_decision(p, "Serve", md, Value(city), text, "proposed", reason);
        Object plan; plan["Buy"] = Value(t);
        g.suggest(p, "Serve|" + city, "Serve", upper_first(text), Value(std::move(plan)), did);
        return out;
    }
    std::string res = g.buy_aircraft(p, t, nullptr, "Serve " + city);
    if (!starts_with(res, "Queued")) { out.result = "not done: " + res; out.reason = reason; return out; }
    g.note_purchase(p, t);
    std::string did = g.log_decision(p, "Serve", md, Value(city), text, "queued", reason);
    g.tell(p, "Policy: " + text + ".", did);
    return out;
}
static Bought serve_order_pays(Game& g, const std::string& p, const std::string& city, const Value& st, PolDay& day, const std::string& md, const std::string& why) {
    Bought out;
    std::string tag = "Serve " + city;
    Strs coming;
    for (const Value* o : g.orders_of(p)) if (opt_s(*o, "Tag") == tag) coming.push_back(str(*o, "Type"));
    for (const Value* q : g.queued_actions(p, "BuyAircraft")) if (opt_s(at(*q, "Args"), "Tag") == tag) coming.push_back(opt_s(at(*q, "Args"), "Type"));
    if (!coming.empty()) { out.some = true; out.result = "nothing done"; out.reason = why + "; waiting for the " + coming[0] + " ordered for " + city; return out; }
    if (g.fleet_full_q(p)) return out;
    Strs eff = g.effective_airports(p), allowed;
    bool limited = serve_types(st, allowed);
    int yr = g.cur_date().y;
    std::vector<std::pair<double, std::string>> ts;
    for (const std::string& t : g.available_types(yr)) if (!limited || in(allowed, t)) ts.push_back({g.aircraft_price(t, yr), t});
    std::sort(ts.begin(), ts.end());
    for (const auto& pt : ts) {
        double price = pt.first; const std::string& t = pt.second;
        if (!g.serve_reaches(p, city, t, eff, st, day)) continue;
        double gg = 0.0;
        bool have = g.serve_estimate(p, city, t, eff, st, day, gg);
        double own = g.cfgd("Aircraft", "MonthlyFixedCostFraction") * price;
        if (!have || gg < own) return out;
        out.some = true;
        if (price > g.spendable(p)) {
            out.result = "nothing done";
            out.reason = why + "; a new " + t + " would pay there (estimate " + fmt_money(gg) + " per month, ownership " + fmt_money(own) + "), but it costs " +
                         fmt_money(price) + " and the cash above the reserve is " + fmt_money(std::max(0.0, g.spendable(p)));
            return out;
        }
        std::string text = "order a " + t + " for " + fmt_money(price) + " to serve " + city;
        std::string reason = why + "; a new route there with a " + t + ", the cheapest type on sale" + (limited ? " of types=" + join(allowed, ", ") : std::string()) +
                             " that reaches " + city + ", is estimated to make " + fmt_money(gg) + " a month, more than a month's ownership (" + fmt_money(own) +
                             ") (order_when_pays=on)";
        if (md == "suggest") {
            std::string did = g.log_decision(p, "Serve", md, Value(city), text, "proposed", reason);
            Object plan; plan["Buy"] = Value(t);
            g.suggest(p, "Serve|" + city, "Serve", upper_first(text), Value(std::move(plan)), did);
            return out;
        }
        std::string res = g.buy_aircraft(p, t, nullptr, tag);
        if (!starts_with(res, "Queued")) { out.result = "not done: " + res; out.reason = reason; return out; }
        g.note_purchase(p, t);
        std::string did = g.log_decision(p, "Serve", md, Value(city), text, "queued", reason);
        g.tell(p, "Policy: " + text + ".", did);
        return out;
    }
    return out;
}
// policy._serve_plan: the aircraft to put on a route to city and how, cheapest first
bool Game::serve_plan(const std::string& p, const std::string& city, const Value& st, PolDay& day, std::string& aid_out, Plan& plan_out, std::string& why) {
    Strs eff = effective_airports(p);
    std::set<std::string> busy = queued_aircraft(p);
    std::vector<std::pair<double, std::string>> cands;
    for (const std::string& aid : idle_aircraft(p)) cands.push_back({0.0, aid});
    bool take_any = ss(st, "Take", "") == "any";
    if (take_any) {
        Strs ids;
        for (const Value* a : aircraft_of(p)) ids.push_back(str(*a, "Id"));
        for (const std::string& aid : ids) {
            const Value& a = at(S("aircraft"), aid);
            const std::string rid = str(a, "Route");
            if (rid.empty() || busy.count(aid) || truthy(get(a, "NextRoute")) || !has(S("routes"), rid) || truthy(get(at(S("routes"), rid), "Reposition"))) continue;
            if (!kept_in_place(p, aid).empty() || listed(at(S("routes"), rid), "Airports", city)) continue;
            int n = day_route_n(day, rid);
            double a1 = day_project(day, rid, n, nullptr);
            cands.push_back({a1 - day_project(day, rid, n - 1, nullptr), aid});
        }
    }
    why = std::string("no aircraft to put there") + (take_any ? "" : " (only idle aircraft are taken: take=idle)");
    double ml = 0.0; bool has_ml = serve_max_loss(st, ml);
    std::map<std::pair<Strs, std::string>, double> gains;
    bool have_best = false;
    Strs allowed; bool limited = serve_types(st, allowed);
    std::stable_sort(cands.begin(), cands.end());
    for (const auto& la : cands) {
        double loss = la.first; const std::string& aid = la.second;
        const Value& a = at(S("aircraft"), aid);
        const std::string typ = str(a, "Type");
        if (limited && !in(allowed, typ)) { why = "no aircraft of types=" + join(allowed, ", ") + " to put there"; continue; }
        double rng = num(aircraft_type(typ), "Range");
        std::vector<Strs> lines = serve_lines(p, city, rng, eff, st);
        if (lines.empty()) { why = "no line of your airports reaches " + city + " within the " + typ + "'s " + std::to_string((int64_t)rng) + "-mile range"; continue; }
        const std::string loc = !str(at(S("aircraft"), aid), "Route").empty() ? aircraft_at(at(S("aircraft"), aid)) : str(at(S("aircraft"), aid), "Location");
        bool found = false;
        for (const Strs& line : lines) {
            Strs stops = line.size() == 2 ? line : line_stops(line);
            std::string at_; Strs path; double fc;
            if (in(stops, loc)) { at_ = loc; path = {loc}; fc = 0.0; }
            else if (!day_tree(day, typ, loc).join(stops, at_, path, fc)) { why = typ + " " + aid + " cannot fly from " + loc + " to the route"; continue; }
            std::string rid;
            Strs rev(stops.rbegin(), stops.rend());
            for (const Value* r : routes_of(p)) {
                if (str(*r, "Type") != "Periodic" || truthy(get(*r, "Reposition"))) continue;
                Strs aps = strings_of(at(*r, "Airports"));
                if (aps == stops || aps == rev) rid = str(*r, "Id");
            }
            auto gk = std::make_pair(stops, typ);
            if (!gains.count(gk)) {
                if (!rid.empty()) {
                    int n = day_route_n(day, rid);
                    double g1 = day_project(day, rid, n + 1, &typ);
                    gains[gk] = g1 - day_project(day, rid, n, &typ);
                } else gains[gk] = day_project_stops(day, stops, typ, 1);
            }
            double gain = gains[gk];
            if (has_ml && gain < -ml) {
                why = "the route " + dash(line) + " is estimated to lose " + fmt_money(-gain) + " per month with " + typ + " " + aid + ", " + losing_text(st, ml);
                continue;
            }
            found = true;
            Plan plan;
            plan.stops = stops; plan.has_line = line.size() > 2; if (plan.has_line) plan.line = line;
            plan.route = rid; plan.gain = gain; plan.at = at_; plan.path = path; plan.ferry_cost = fc;
            plan.days = flight_days(typ, path); plan.has_days = true; plan.loss = loss;
            if (!have_best || std::make_pair(loss, -(gain - fc)) < std::make_pair(plan_out.loss, -(plan_out.gain - plan_out.ferry_cost))) {
                have_best = true; aid_out = aid; plan_out = plan;
            }
        }
        if (loss == 0.0 && found) break;
    }
    if (!have_best) return false;
    why.clear();
    return true;
}
double Game::route_last_month(const std::string& rid) {
    const Value* r = get(S("routes"), rid);
    if (!r) return 0.0;
    const std::string owner = str(*r, "Owner");
    std::string key = owner + "|" + std::to_string(cur_day()) + "|" + std::to_string(S("routes").as_object().size());
    if (route_month_key_ != key) {
        route_month_key_ = key;
        route_month_.clear();
        for (const RouteRow& x : route_summary_report(owner)) route_month_[x.route] += x.profit;
    }
    auto it = route_month_.find(rid);
    return it == route_month_.end() ? 0.0 : it->second;
}

void Game::serve(const std::string& p, DayPtr& dayp) {
    std::string md = policy_mode(p, "Serve");
    if (md == "off") return;
    Value st = policy_settings(p, "Serve");
    Strs cities = serve_cities(p);
    sub_object(at(S("players"), p), "PolicyServeWait");
    auto waits = [&]() -> Value& { return at(at(S("players"), p), "PolicyServeWait"); };
    auto waited = [&](const std::string& c) { const Value* w = get(waits(), c); return cur_day() - (w ? w->as_int() : -1000000000) >= NOTHING_PAYS_DAYS; };
    Strs eff = effective_airports(p);
    bool first = cur_date().d == 1;
    std::string guard = serve_guard(p, st);
    double ml = 0.0; bool has_ml = serve_max_loss(st, ml);
    if (sb(st, "StopWhileLosing", true)) { double lost; if (airline_lost(p, lost)) put(st, "Losing", Value(lost)); }
    serve_pauses(p);
    bool allq = serve_all_q(ss(st, "Cities", ""));
    int64_t kept_cities = 0, kept_losing = 0; std::set<std::string> kept_routes;
    for (const std::string& c : cities) {
        Strs flying = serving(p, c);
        if (!flying.empty() || serve_queued_q(*this, p, c)) {
            waits().as_object().erase(c);
            if (first && !flying.empty()) {
                std::set<std::string> rs;
                for (const std::string& aid : flying) {
                    const Value& a = at(S("aircraft"), aid);
                    const Value* r = get(S("routes"), str(a, "Route"));
                    std::string x = (r && listed(*r, "Airports", c)) ? str(a, "Route") : opt_s(a, "NextRoute");
                    if (!x.empty()) rs.insert(x);
                }
                Strs rids(rs.begin(), rs.end());
                if (serve_paused(p, c)) continue;
                double made = 0.0;
                for (const std::string& rid : rids) made = made + route_last_month(rid);
                Strs settled;
                for (const std::string& rid : rids) if (route_settled_q(rid, st, 1)) settled.push_back(rid);
                double smade = 0.0;
                if (has_ml && !settled.empty()) for (const std::string& rid : settled) smade = smade + route_last_month(rid);
                if (has_ml && !settled.empty() && smade < -ml) {
                    made = smade;
                    put(serve_pauses(p), c, Value(cur_day()));
                    std::string did = log_decision(p, "Serve", md, Value(c), "pause serving " + c, "done",
                        std::string("route") + (settled.size() != 1 ? "s" : "") + " " + join(settled, ", ") + " lost " + fmt_money(-made) + " last month, more than max_loss (" +
                        fmt_money(ml) + "): the last aircraft serving " + c + " is no longer kept in place, and Serve tries again in six months");
                    tell(p, "Policy: paused serving " + c + " for six months: its routes lost " + fmt_money(-made) + " last month, more than max_loss (" + fmt_money(ml) + ").", did);
                    continue;
                }
                if (allq) {
                    kept_cities++;
                    kept_routes.insert(rids.begin(), rids.end());
                    if (made >= 0) continue;
                    kept_losing++;
                }
                log_decision(p, "Serve", md, Value(c), "keep serving " + c, "nothing to do",
                    std::to_string(flying.size()) + " aircraft on route" + (rids.size() != 1 ? "s" : "") + " " + join(rids, ", ") + ", which made " + fmt_money(made) +
                    " last month" + (guard.empty() ? std::string() : "; " + guard + ", so its last aircraft is no longer kept in place"));
            }
            continue;
        }
        std::string key = "Serve|" + c;
        if (serve_paused(p, c)) continue;
        if (!guard.empty()) {
            if (waited(c)) {
                put(waits(), c, Value(cur_day()));
                std::string did = log_decision(p, "Serve", md, Value(c), "serve " + c + ": wait", "nothing done", guard);
                tell(p, "Policy: no aircraft serves " + c + ", and Serve waits: " + guard + ".", did);
            }
            continue;
        }
        if (!in(eff, c)) {
            if (waited(c)) {
                put(waits(), c, Value(cur_day()));
                log_decision(p, "Serve", md, Value(c), "serve " + c + ": wait", "nothing done",
                             "no usable landing rights at " + c + " yet: Buy these first, Gateways or Expand by range buy them" + done_entry_note(p, c));
            }
            continue;
        }
        if (md == "suggest") {
            bool recent = false;
            for (const Value& s : suggestions(p)) if (str(s, "Key") == key) { recent = cur_day() - inum(s, "Day") < SUGGESTION_DAYS; break; }
            if (recent || skipped_q(p, key)) continue;
        }
        PolDay& day = ensure_day(dayp, p);
        std::string aid, why; Plan plan;
        bool have = serve_plan(p, c, st, day, aid, plan, why);
        if (sb(st, "Extend", false) && md == "act") {
            const Value* l = get(st, "Losing");
            if (serve_extend(p, c, day, have ? &aid : nullptr, have ? &plan : nullptr, l && !l->is_null())) continue;
        }
        if (!have) {
            Bought bought;
            if (sb(st, "Buy", true)) bought = serve_buy(*this, p, c, st, day, md, why);
            if (!bought.some && sb(st, "OrderWhenPays", false)) bought = serve_order_pays(*this, p, c, st, day, md, why);
            if (bought.some) {
                if (!bought.result.empty() && waited(c)) {
                    put(waits(), c, Value(cur_day()));
                    std::string did = log_decision(p, "Serve", md, Value(c), "serve " + c, bought.result, bought.reason);
                    tell(p, "Policy: no aircraft serves " + c + ": " + bought.reason + ".", did);
                }
                continue;
            }
            if (waited(c)) {
                put(waits(), c, Value(cur_day()));
                std::string did = log_decision(p, "Serve", md, Value(c), "serve " + c, "nothing done", why);
                tell(p, "Policy: no aircraft serves " + c + ": " + why + ".", did);
            }
            continue;
        }
        waits().as_object().erase(c);
        const std::string a_route = str(at(S("aircraft"), aid), "Route");
        const std::string a_at = a_route.empty() ? std::string() : aircraft_at(at(S("aircraft"), aid));
        std::string text = "serve " + c + ": " + plan_text(aid, plan, a_at);
        std::string reason = "no aircraft of yours serves " + c + " (Serve); " +
            (plan.loss == 0.0 ? std::string("it was idle") : "its route " + a_route + " loses least by its going (" + fmt_money(plan.loss) + " per month)");
        if (md == "suggest") {
            std::string did = log_decision(p, "Serve", md, Value(c), text, "proposed", reason);
            Value pv = plan_value(plan, false);
            put(pv, "Aircraft", Value(aid));
            suggest(p, key, "Serve", upper_first(text), std::move(pv), did);
            continue;
        }
        std::string res = !a_route.empty() ? move_aircraft(p, aid, plan, a_at) : carry_out(p, aid, plan);
        if (!res.empty()) {
            std::string did = log_decision(p, "Serve", md, Value(c), text, "not done: " + res, reason);
            tell(p, "Policy: " + aid + " could not be put on a route to " + c + ": " + res + ".", did);
            continue;
        }
        commit_plan(day, plan);
        std::string did = log_decision(p, "Serve", md, Value(c), text, "queued", reason);
        tell(p, "Policy: " + text + ".", did);
    }
    if (first && allq && kept_cities) {
        double made = 0.0;
        for (const std::string& rid : kept_routes) made = made + route_last_month(rid);
        log_decision(p, "Serve", md, Value("all"), "keep serving " + std::to_string(kept_cities) + " airports", "nothing to do",
            "cities=all: " + std::to_string(kept_cities) + " airports have a scheduled departure, on " + std::to_string(kept_routes.size()) + " routes, which made " +
            fmt_money(made) + " last month; " + (kept_losing ? std::to_string(kept_losing) + " of the airports are on routes that lost money (a line each above)"
                                                             : std::string("none of them is on routes that lost money")));
    }
}

// ---------- Profit guard ----------
static std::string people_text(double x) {
    if (x >= 1000) return fmt("%.1f million", x / 1000.0);
    return std::to_string(py_round_int(x)) + " thousand";
}
std::string Game::trim_pick(const std::string& p, const std::string& rid) const {
    std::string best; double bs = 0; bool have = false;
    for (const Value* a : aircraft_of(p)) {
        if (str(*a, "Route") != rid) continue;
        const Value* rs = get(*a, "RouteSince");
        double s = rs && rs->is_number() ? rs->as_double() : 0.0;
        if (!have || s > bs || (s == bs && str(*a, "Id") > best)) { have = true; bs = s; best = str(*a, "Id"); }
    }
    return best;
}
void Game::take_one_off(const std::string& p, const std::string& aid) {
    note_taken_off(p, aid, DROP_KEEP_DAYS, "Profit guard");
    unassign_route(p, aid);
}
void Game::drop_route(const std::string& p, const std::string& rid, const std::vector<std::string>& only) {
    note_dropped_pairs(p, rid);
    Strs ids;
    for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid) ids.push_back(str(*a, "Id"));
    for (const std::string& aid : ids) { note_taken_off(p, aid, KEEP_OFF_DAYS, ""); unassign_route(p, aid); }
    serve_pauses(p);
    for (const std::string& c : only) put(serve_pauses(p), c, Value(cur_day()));
}
void Game::profit_guard(const std::string& p) {
    std::string md = policy_mode(p, "ProfitGuard");
    if (md == "off" || cur_date().d != 1) return;
    const Value st = policy_settings(p, "ProfitGuard");
    int64_t months = std::max<int64_t>(1, si(st, "Months", 12));
    int mi = cur_month_index();
    double total = 0.0; int64_t k = 0;
    for (const Value& h : S("history").as_array()) {
        if (str(h, "Player") != p) continue;
        int64_t m = inum(h, "Month");
        if (mi - months <= m && m < mi) { total = total + num(h, "Profit"); k++; }
    }
    if (k < std::min<int64_t>(months, PROFIT_GUARD_MIN_MONTHS)) return;
    double floor = sd(st, "MinProfit", 0.0);
    std::string over = "profit over the last " + std::to_string(k) + " months " + fmt_money(total);
    if (total >= floor) {
        log_decision(p, "ProfitGuard", md, Value("airline"), "keep every route", "nothing to do", over + ", not below min_profit (" + fmt_money(floor) + ")");
        return;
    }
    double t = (double)cur_date().y;
    std::map<std::string, double> last;
    for (const RouteRow& x : route_summary_report(p)) last[x.route] = x.profit_with_connecting;
    std::map<std::string, int> flown;
    for (const Value* a : aircraft_of(p)) if (!opt_s(*a, "Route").empty()) flown[str(*a, "Route")]++;
    std::map<std::string, int> calls;
    for (const Value* r : routes_of(p)) if (flown.count(str(*r, "Id")) && str(*r, "Type") == "Periodic" && !truthy(get(*r, "Reposition"))) {
        Strs aps = strings_of(at(*r, "Airports"));
        for (const std::string& c : std::set<std::string>(aps.begin(), aps.end())) calls[c]++;
    }
    struct Cand { double per; std::string rid; double prof; Strs only; double people; int n; };
    std::vector<Cand> cands;
    for (const Value* r : routes_of(p)) {
        const std::string& rid = str(*r, "Id");
        if (!flown.count(rid) || str(*r, "Type") != "Periodic" || truthy(get(*r, "Reposition")) || (truthy(get(*r, "KeepLast")) && flown[rid] <= 1)) continue;
        if (truthy(get(*r, "Created")) && month_index(date_of(at(*r, "Created"))) + si(st, "SettleMonths", 2) > mi - 1) continue;
        auto it = last.find(rid);
        if (it == last.end() || it->second >= 0) continue;
        double prof = it->second;
        Strs aps = strings_of(at(*r, "Airports")), only;
        for (const std::string& c : std::set<std::string>(aps.begin(), aps.end())) { auto cc = calls.find(c); if (cc != calls.end() && cc->second == 1) only.push_back(c); }
        double people = 0.0;
        for (const std::string& c : only) people = people + city_population(c, t);
        double per = -prof / std::max(people, 1e-3);
        cands.push_back(Cand{per, rid, prof, only, people, flown[rid]});
    }
    if (cands.empty()) {
        log_decision(p, "ProfitGuard", md, Value("airline"), "drop no route", "nothing to do",
                     over + ", below min_profit (" + fmt_money(floor) + "), but no settled route lost money last month");
        return;
    }
    std::stable_sort(cands.begin(), cands.end(), [](const Cand& a, const Cand& b) { if (-a.per != -b.per) return -a.per < -b.per; return a.rid < b.rid; });
    size_t drops = (size_t)std::max<int64_t>(0, si(st, "MaxDrops", 1));
    if (cands.size() > drops) cands.resize(drops);
    for (const Cand& c : cands) {
        const std::string& rid = c.rid;
        Strs aps = strings_of(at(at(S("routes"), rid), "Airports")), ln;
        std::string line = dash(as_line(aps, ln) ? ln : aps);
        std::string reason = over.substr(0, over.find(" months ") + 8) + fmt_money(total) + " is below min_profit (" + fmt_money(floor) + "); the route lost " + fmt_money(-c.prof) +
            " last month (connecting passengers counted), " +
            (!c.only.empty() ? fmt_money(c.per) + " per month for each thousand people only it serves (" + join(c.only, ", ") + ": " + people_text(c.people) + " people)"
                             : std::string("and every airport on it is served by another route too"));
        std::string key = "ProfitGuard|" + rid;
        if (c.n >= 2) {
            std::string off = trim_pick(p, rid);
            std::string text = "take " + off + " off route " + rid + " (" + line + "), flown by " + std::to_string(c.n) + " aircraft";
            reason += "; " + std::to_string(c.n) + " aircraft fly it, so one is taken off before the route is dropped";
            if (md == "suggest") {
                if (!skipped_q(p, key) && !suggested_q(p, key)) {
                    std::string did = log_decision(p, "ProfitGuard", md, Value(rid), text, "proposed", reason);
                    Object plan; plan["Route"] = Value(rid); plan["TakeOff"] = Value(off);
                    suggest(p, key, "ProfitGuard", upper_first(text), Value(std::move(plan)), did);
                }
                continue;
            }
            take_one_off(p, off);
            std::string did = log_decision(p, "ProfitGuard", md, Value(rid), text, "queued", reason);
            tell(p, "Policy: " + text + ": " + reason + ".", did);
            continue;
        }
        std::string text = "drop route " + rid + " (" + line + ")";
        if (md == "suggest") {
            if (!skipped_q(p, key) && !suggested_q(p, key)) {
                std::string did = log_decision(p, "ProfitGuard", md, Value(rid), text, "proposed", reason);
                Object plan; plan["Route"] = Value(rid);
                suggest(p, key, "ProfitGuard", upper_first(text), Value(std::move(plan)), did);
            }
            continue;
        }
        drop_route(p, rid, c.only);
        std::string did = log_decision(p, "ProfitGuard", md, Value(rid), text, "queued", reason);
        tell(p, "Policy: " + text + ": " + reason + ".", did);
    }
}

// ---------- Serve's milk runs (policy._serve_extend) ----------
bool Game::serve_extend(const std::string& p, const std::string& city, PolDay& day, const std::string* aid, const Plan* plan, bool losing) {
    {
        Value& tried = sub_object(at(S("players"), p), "PolicyExtendTried");
        const Value* t = get(tried, city);
        if (cur_day() - (t ? t->as_int() : -1000000000) < EXTEND_RETRY_DAYS) return false;
    }
    auto tried = [&]() -> Value& { return at(at(S("players"), p), "PolicyExtendTried"); };
    bool has_alt = aid != nullptr; double alt = aid ? plan->gain - plan->ferry_cost - plan->loss : 0.0;
    std::string alt_text = aid ? "a new route with " + str(at(S("aircraft"), *aid), "Type") + " " + *aid : std::string();
    bool full = !aid && fleet_full_q(p);
    if (full) alt_text = "the fleet is at its limit, so no new aircraft can be bought for it";
    if (!aid && !full) {
        Strs eff = effective_airports(p), allowed;
        const Value st = policy_settings(p, "Serve");
        bool limited = serve_types(st, allowed);
        int yr = cur_date().y;
        std::vector<std::pair<double, std::string>> ts;
        for (const std::string& t : available_types(yr)) if (!limited || in(allowed, t)) ts.push_back({aircraft_price(t, yr), t});
        std::sort(ts.begin(), ts.end());
        for (const auto& pt : ts) {
            if (serve_reaches(p, city, pt.second, eff, st, day)) {
                double g;
                if (serve_estimate(p, city, pt.second, eff, st, day, g)) {
                    alt = g - cfgd("Aircraft", "MonthlyFixedCostFraction") * pt.first; has_alt = true;
                    alt_text = "a new route with a new " + pt.second + ", less a month's ownership";
                }
                break;
            }
        }
    }
    if (aid && alt >= 0) return false;
    double circ = connections_cfg().max_circuity;
    const Value& pl0 = at(S("players"), p);
    std::set<std::string> skip;
    for (const char* k : {"PolicyFerries", "PolicyRetire"}) if (const Value* l = get(pl0, k)) if (l->type() == Value::Arr) for (const Value& x : l->as_array()) skip.insert(x.as_string());
    struct Best { double d; std::string rid; Strs line, v, stops; int n; };
    bool have_best = false; Best best;
    Strs rids;
    for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        const Value& r = at(S("routes"), rid);
        Strs aps = strings_of(at(r, "Airports"));
        if (str(r, "Type") != "Periodic" || truthy(get(r, "Reposition")) || skip.count(rid) || truthy(get(r, "KeepLast")) || in(aps, city)) continue;   // to-do 533
        Strs line;
        bool is_line = as_line(aps, line);
        double rng = 0; bool any = false;
        for (const Value* x : aircraft_of(p)) if (str(*x, "Route") == rid) { double rr = num(aircraft_type(str(*x, "Type")), "Range"); rng = any ? std::min(rng, rr) : rr; any = true; }
        if (!any || !is_line || (int)line.size() >= std::min(SERVE_MAX_LINE, MAX_LINE_STOPS)) continue;
        double nearest = 0; bool hn = false;
        for (const std::string& x : line) { double d = distance(city, x); nearest = hn ? std::min(nearest, d) : d; hn = true; }
        if (nearest > rng) continue;
        std::string typ; V3 seats; int n = 0;
        route_seats_type(r, typ, seats, n);
        std::map<std::string, int> others = day.pairs;
        std::set<std::string> keys;
        for (const Pair& x : route_leg_pairs(r)) keys.insert(pair_key(x.first, x.second));
        for (const std::string& pr : keys) { auto it = others.find(pr); others[pr] = std::max(0, (it == others.end() ? 0 : it->second) - n); }
        bool have_base = false; double base = 0.0;
        for (size_t i = 0; i <= line.size(); i++) {
            Strs v(line.begin(), line.begin() + i);
            v.push_back(city);
            v.insert(v.end(), line.begin() + i, line.end());
            if (!line_ok(v, rng, circ) || !dropped_leg(p, zip_legs(v)).empty()) continue;
            Strs stops = line_stops(v);
            std::string prob;
            if (route_problems(p, stops, "Periodic", false, prob)) continue;
            if (!have_base) { base = project_new_stops(p, aps, typ, n, others).profit; have_base = true; }
            double d = project_new_stops(p, stops, typ, n, others).profit - base;
            if (!have_best || d > best.d) { have_best = true; best = Best{d, rid, line, v, stops, n}; }
        }
    }
    bool has_need = aid ? true : has_alt;
    double need = aid ? alt : std::min(alt, 0.0);
    if (!have_best || (has_need && best.d < need) || (losing && best.d < 0)) {
        put(tried(), city, Value(cur_day()));
        return false;
    }
    std::string md = policy_mode(p, "Serve");
    std::string text = "serve " + city + " as an extra stop: route " + best.rid + " (" + dash(best.line) + ") becomes " + dash(best.v);
    std::string tail = full ? "and " + alt_text : !has_alt ? std::string("and no aircraft could fly a new route there")
                     : "against " + fmt_money(alt) + " per month for " + alt_text + ((aid || alt < 0) ? "" : ", which no idle aircraft can fly now");
    std::string reason = "milk run (extend=on): with its " + std::to_string(best.n) + " aircraft the route is estimated to make " + fmt_money(std::fabs(best.d)) +
                         " per month " + (best.d >= 0 ? "more" : "less") + " than now, " + tail;
    std::string res = replace_route(p, best.rid, best.stops, &best.v);
    std::string did = log_decision(p, "Serve", md, Value(city), text, res.empty() ? "queued" : "not done: " + res, reason);
    if (!res.empty()) { put(tried(), city, Value(cur_day())); return false; }
    at(at(S("players"), p), "PolicyServeWait").as_object().erase(city);
    tell(p, "Policy: " + upper_first(text) + ".", did);
    return true;
}

// ---------- moving aircraft between routes (Rebalance) and improving routes ----------
static bool settled_q(const Value& a) {
    return !str(a, "Route").empty() && str(a, "Status") != "Blocked" && !truthy(get(a, "NextRoute")) && !truthy(get(a, "StopAt")) && !truthy(get(a, "ThenRoute")) &&
           !truthy(get(a, "Pending"));
}
std::string Game::move_aircraft(const std::string& p, const std::string& aid, Plan& plan, const std::string& loc) {
    if (plan.along) {
        std::string rid = plan.route;
        if (rid.empty()) {
            bool express = plan.has_line && sb(policy_settings(p, "RouteIdle"), "Express", false);
            std::string res = queue_create_route(p, plan.stops, "Periodic", unique_route_name(p, dash(plan.has_line ? plan.line : plan.stops)), false, express, nullptr, "", rid);
            if (!res.empty()) return res;
            for (Value& q : S("queue").as_array()) if (str(q, "Player") == p && str(q, "Action") == "CreateRoute" && str(at(q, "Args"), "Route") == rid)
                put(at(q, "Args"), "MadeBy", Value("policy"));
            optimize_route_prices(p, rid);
            plan.route = rid;
        }
        assign_route(p, aid, rid, "");
        return "";
    }
    return carry_out(p, aid, plan, loc);
}
void Game::rebalance(const std::string& p, DayPtr& dayp) {
    std::string md = policy_mode(p, "Rebalance");
    if (md == "off" || cur_date().d != 1) return;
    const Value st = policy_settings(p, "Rebalance");
    Value rst = policy_settings(p, "RouteIdle");
    put(rst, "Ferry", Value(true));
    std::set<std::string> ferries;
    for (const char* k : {"PolicyFerries", "PolicyRetire"}) if (const Value* l = get(at(S("players"), p), k)) if (l->type() == Value::Arr) for (const Value& x : l->as_array()) ferries.insert(x.as_string());
    OMap<Advice> adv = route_aircraft_advice(p);
    std::set<std::string> busy = queued_aircraft(p);
    std::map<std::string, Strs> on;
    for (const Value* a : aircraft_of(p)) if (settled_q(*a) && !busy.count(str(*a, "Id"))) on[str(*a, "Route")].push_back(str(*a, "Id"));
    std::vector<std::pair<int64_t, std::string>> over;
    for (const auto& e : adv) {
        int64_t have = on.count(e.first) ? (int64_t)on[e.first].size() : 0;
        if (!ferries.count(e.first) && have > e.second.best_share) over.push_back({have - e.second.best_share, e.first});
    }
    std::sort(over.begin(), over.end(), [](const std::pair<int64_t, std::string>& a, const std::pair<int64_t, std::string>& b) { return a > b; });
    int64_t moves = 0;
    Readers prd;        // to-do 542: for plan_for's estimates; dropped whenever the game changes below
    for (const auto& ov : over) {
        int64_t excess = ov.first; const std::string& rid = ov.second;
        if (moves >= inum(st, "MaxMoves")) break;
        std::vector<std::pair<bool, std::string>> cand;
        if (on.count(rid)) for (const std::string& aid : on[rid]) {
            const Value& a = at(S("aircraft"), aid);
            const Value* since = get(a, "RouteSince");
            bool stayed = !since || since->is_null() || cur_day() - since->as_int() >= inum(st, "MinStayDays");
            if (stayed && kept_in_place(p, aid).empty()) cand.push_back({str(at(S("aircraft"), aid), "Status") == "Flying", aid});
        }
        std::stable_sort(cand.begin(), cand.end());
        if (cand.size() > 3) cand.resize(3);
        if (cand.empty()) continue;
        PolDay& day = ensure_day(dayp, p);
        int n = day_route_n(day, rid);
        double l1 = day_project(day, rid, n, nullptr);
        double loss = l1 - day_project(day, rid, n - 1, nullptr);
        bool have_best = false; std::string b_aid, b_loc; Plan b_plan; Strs b_runners;
        for (const auto& ca : cand) {
            const std::string& aid = ca.second;
            std::string loc = aircraft_at(at(S("aircraft"), aid));
            if (!in(effective_airports(p), loc)) continue;
            Plan plan; Strs runners; std::string why;
            if (!plan_for(p, aid, day, rst, plan, runners, why, loc, rid, &prd)) continue;
            Strs meet;
            for (const std::string& x : joinable_airports(at(S("aircraft"), aid))) if (in(plan.stops, x)) meet.push_back(x);
            if (!meet.empty() && plan.at != loc) {
                plan.at = meet[0]; plan.path = {loc, meet[0]}; plan.ferry_cost = 0.0; plan.days = 0.0; plan.has_days = true; plan.along = true;
                plan.score = plan.gain;
            }
            if (!have_best || plan.score > b_plan.score) { have_best = true; b_aid = aid; b_plan = plan; b_runners = runners; b_loc = loc; }
        }
        if (!have_best) continue;
        double bar = loss + num(st, "Margin") * std::fabs(loss);
        if (b_plan.score <= bar) continue;
        const std::string& aid = b_aid; const std::string& loc = b_loc; Plan& plan = b_plan;
        std::string key = "Rebalance|" + aid;
        std::string pt = plan_text(aid, plan, loc);
        std::string sep = " at " + loc + " ";
        std::string rest = pt.substr(pt.find(sep) + sep.size());
        if (starts_with(rest, "joins ")) rest = "join " + rest.substr(6);
        else if (starts_with(rest, "opens ")) rest = "open " + rest.substr(6);
        std::string text = "move " + str(at(S("aircraft"), aid), "Type") + " " + aid + " off route " + rid + " (" + dash(strings_of(at(at(S("routes"), rid), "Airports"))) + ") to " + rest;
        std::string gives = loss < 0 ? "with one fewer it makes about " + fmt_money(-loss) + " per month more"
                          : n - 1 <= 0 ? "it makes about " + fmt_money(loss) + " per month with this one and nothing without it"
                          : "with one fewer it makes about " + fmt_money(loss) + " per month less";
        std::string reason = "route " + rid + " has " + std::to_string(n) + " of your aircraft, " + std::to_string(excess) + " more than its best share; " + gives +
                             "; this aircraft adds " + fmt_money(plan.score) + " per month elsewhere" + (plan.at == loc ? "" : " after the flight there");
        prd.drop();
        if (md == "suggest") {
            if (!skipped_q(p, key) && !suggested_q(p, key)) {
                std::string did = log_decision(p, "Rebalance", md, Value(aid), text, "proposed", reason, b_runners);
                Value pv = plan_value(plan, true);
                put(pv, "From", Value(rid));
                suggest(p, key, "Rebalance", upper_first(text), std::move(pv), did);
            }
            moves++;
            continue;
        }
        std::string res = move_aircraft(p, aid, plan, loc);
        if (!res.empty()) { log_decision(p, "Rebalance", md, Value(aid), text, "not done: " + res, reason, b_runners); continue; }
        day.routes[rid] = n - 1;
        commit_plan(day, plan);
        moves++;
        std::string did = log_decision(p, "Rebalance", md, Value(aid), text, "queued", reason, b_runners);
        tell(p, "Policy: " + upper_first(text) + ".", did);
    }
}

// policy._replace_route: create the changed route, move every aircraft of route rid to it, and retire rid
std::string Game::replace_route(const std::string& p, const std::string& rid, const std::vector<std::string>& stops, const std::vector<std::string>* line) {
    const Value r = at(S("routes"), rid);
    std::string prob;
    if (route_problems(p, stops, "Periodic", true, prob) && !prob.empty()) return prob;
    std::string nw;
    std::string res = queue_create_route(p, stops, "Periodic", unique_route_name(p, dash(line && !line->empty() ? *line : stops)), false, truthy(get(r, "Express")), nullptr, "", nw);
    if (!res.empty()) return res;
    {
        Value& hist = sub_object(at(S("players"), p), "PolicyImproved");
        Array keep;
        if (const Value* old = get(hist, rid)) { for (const Value& h : old->as_array()) if (cur_day() - h.as_array()[1].as_int() < IMPROVE_MEMORY_DAYS) keep.push_back(h); }
        hist.as_object().erase(rid);
        keep.push_back(Value(Array{Value(route_shape(strings_of(at(r, "Airports")))), Value(cur_day())}));
        put(hist, nw, Value(std::move(keep)));
    }
    for (Value& q : S("queue").as_array()) if (str(q, "Player") == p && str(q, "Action") == "CreateRoute" && str(at(q, "Args"), "Route") == nw) {
        put(at(q, "Args"), "MadeBy", Value("policy"));
        const Value* sp = get(r, "Spacing");
        put(at(q, "Args"), "Spacing", Value(sp ? truthy(*sp) : true));
    }
    Strs ids;
    for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid) ids.push_back(str(*a, "Id"));
    for (const std::string& aid : ids) assign_route(p, aid, nw, "");
    optimize_route_prices(p, nw);
    sub_array(at(S("players"), p), "PolicyRetire").as_array().push_back(Value(rid));
    return "";
}

void Game::improve_routes(const std::string& p, DayPtr& dayp) {
    std::string md = policy_mode(p, "ImproveRoutes");
    if (md == "off" || cur_date().d != 1) return;
    int mo = cur_date().m;
    if (fleet_full_q(p) && !(mo == 1 || mo == 4 || mo == 7 || mo == 10)) return;
    const Value st = policy_settings(p, "ImproveRoutes");
    Budget budget{si(policy_settings(p, "RouteIdle"), "Budget", 1500)};
    std::set<std::string> ferries;
    for (const char* k : {"PolicyFerries", "PolicyRetire"}) if (const Value* l = get(at(S("players"), p), k)) if (l->type() == Value::Arr) for (const Value& x : l->as_array()) ferries.insert(x.as_string());
    Strs eff = effective_airports(p);
    double circ = connections_cfg().max_circuity;
    int64_t today = cur_day();
    Strs rids;
    for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    Readers readers;
    for (const std::string& rid : rids) {
        if (budget.left <= 0) break;
        const Value* rp = get(S("routes"), rid);
        if (!rp) continue;
        const Value r = *rp;
        Strs stops = strings_of(at(r, "Airports"));
        if (str(r, "Type") != "Periodic" || ferries.count(rid) || truthy(get(r, "KeepLast"))) continue;   // to-do 533
        std::set<std::string> keep;
        if (serve_all_q(ss(policy_settings(p, "Serve"), "Cities", "")) && policy_mode(p, "Serve") != "off") {
            std::set<std::string> others_at;
            for (const Value* x : routes_of(p)) if (str(*x, "Id") != rid && str(*x, "Type") == "Periodic") for (const Value& c : at(*x, "Airports").as_array()) others_at.insert(c.as_string());
            for (const std::string& c : stops) if (!others_at.count(c)) keep.insert(c);
        } else {
            bool serves = false;
            for (const std::string& c : serve_cities(p)) if (in(stops, c)) serves = true;
            if (serves) continue;
        }
        Date created = truthy(get(r, "Created")) ? date_of(at(r, "Created")) : Date{1900, 1, 1};
        if (today - days_from_civil(created) < inum(st, "MinStayDays")) continue;
        bool any = false, unsettled = false; double rng = 0;
        for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid) {
            if (!settled_q(*a)) unsettled = true;
            double rr = num(aircraft_type(str(*a, "Type")), "Range");
            rng = any ? std::min(rng, rr) : rr; any = true;
        }
        if (!any || unsettled) continue;
        std::string typ; V3 seats; int n = 0;
        route_seats_type(r, typ, seats, n);
        PolDay& day = ensure_day(dayp, p);
        std::map<std::string, int> others = day.pairs;
        {
            std::set<std::string> keys;
            for (const Pair& x : route_leg_pairs(r)) keys.insert(pair_key(x.first, x.second));
            for (const std::string& pr : keys) { auto it = others.find(pr); others[pr] = std::max(0, (it == others.end() ? 0 : it->second) - n); }
        }
        auto value = [&](Game& g, const Strs& v) { return n > 0 ? g.worth(p, g.project_new_stops(p, v, typ, n, others)) : 0.0; };
        Strs line;
        bool is_line = as_line(stops, line);
        std::vector<std::pair<Strs, Strs>> variants;      // (line or empty, stops)
        if (is_line) {
            std::vector<Strs> vs;
            for (size_t i = 1; i + 1 < line.size(); i++) { Strs v(line.begin(), line.begin() + i); v.insert(v.end(), line.begin() + i + 1, line.end()); vs.push_back(v); }
            for (size_t i = 0; i + 1 < line.size(); i++) for (const std::string& x : eff) if (!in(line, x)) {
                Strs v(line.begin(), line.begin() + i + 1); v.push_back(x); v.insert(v.end(), line.begin() + i + 1, line.end()); vs.push_back(v);
            }
            for (size_t i = 1; i + 1 < line.size(); i++) for (const std::string& x : eff) if (!in(line, x)) {
                Strs v(line.begin(), line.begin() + i); v.push_back(x); v.insert(v.end(), line.begin() + i + 1, line.end()); vs.push_back(v);
            }
            std::vector<std::pair<double, Strs>> keyed;
            for (const Strs& v : vs) if ((int)v.size() <= MAX_LINE_STOPS && line_ok(v, rng, circ)) keyed.push_back({line_miles(v), v});
            std::stable_sort(keyed.begin(), keyed.end(), [](const std::pair<double, Strs>& a, const std::pair<double, Strs>& b) { return a.first < b.first; });
            for (const auto& kv : keyed) variants.push_back({kv.second, line_stops(kv.second)});
        } else {
            std::vector<Strs> vs;
            for (size_t i = 0; i < stops.size(); i++) if (stops.size() > 2) { Strs v(stops.begin(), stops.begin() + i); v.insert(v.end(), stops.begin() + i + 1, stops.end()); vs.push_back(v); }
            for (size_t i = 0; i < stops.size(); i++) for (const std::string& x : eff) if (!in(stops, x) && (int)stops.size() < MAX_AIRPORTS) {
                Strs v(stops.begin(), stops.begin() + i + 1); v.push_back(x); v.insert(v.end(), stops.begin() + i + 1, stops.end()); vs.push_back(v);
            }
            for (const Strs& v : vs) {
                std::string prob;
                if (route_problems(p, v, "Periodic", false, prob)) continue;
                bool ok = true;
                for (const Pair& pr : stop_legs(v)) if (!(distance(pr.first, pr.second) <= rng)) ok = false;
                if (ok) variants.push_back({Strs(), v});
            }
        }
        std::set<std::string> been;
        if (const Value* pi = get(at(S("players"), p), "PolicyImproved")) if (const Value* hs = get(*pi, rid))
            for (const Value& h : hs->as_array()) if (today - h.as_array()[1].as_int() < IMPROVE_MEMORY_DAYS) been.insert(h.as_array()[0].as_string());
        // to-do 542: the variants the budget allows are listed first, then the route as it is and they are estimated at
        // once, shared out over the cores; the best is then picked in the variants' own order, as before
        std::vector<const std::pair<Strs, Strs>*> todo;
        for (const auto& lv : variants) {
            if (!keep.empty()) { bool all = true; for (const std::string& c : keep) if (!in(lv.second, c)) all = false; if (!all) continue; }
            if (been.count(route_shape(lv.second))) continue;
            if (!budget.spend()) break;
            todo.push_back(&lv);
        }
        std::vector<double> vals(todo.size() + 1);
        share_out(readers, (int)todo.size() + 1, [&](Game& g, int i) { vals[i] = value(g, i == 0 ? stops : todo[i - 1]->second); });
        double base = vals[0];
        bool have_best = false; Strs b_ln, b_v; double b_val = 0;
        for (size_t i = 0; i < todo.size(); i++) {
            double val = vals[i + 1];
            if (!have_best || val > b_val) { have_best = true; b_ln = todo[i]->first; b_v = todo[i]->second; b_val = val; }
        }
        if (!have_best || b_val <= base + num(st, "Margin") * std::fabs(base)) continue;
        std::string name = !b_ln.empty() ? dash(b_ln) : dash(b_v);
        std::string text = "change route " + rid + " (" + dash(is_line ? line : stops) + ") to " + name + ": projected " + fmt_money(b_val) + " per month with its " +
                           std::to_string(n) + " aircraft, against " + fmt_money(base) + " as it is";
        std::string reason = "beats the route as it is by more than " + std::to_string(py_round_int(100 * num(st, "Margin"))) + "%";
        std::string key = "ImproveRoutes|" + rid;
        if (md == "suggest") {
            if (!skipped_q(p, key) && !suggested_q(p, key)) {
                readers.drop();
                std::string did = log_decision(p, "ImproveRoutes", md, Value(rid), text, "proposed", reason);
                Object plan; plan["Stops"] = list_value(b_v); plan["Line"] = b_ln.empty() ? Value() : list_value(b_ln); plan["From"] = Value(rid);
                suggest(p, key, "ImproveRoutes", upper_first(text), Value(std::move(plan)), did);
            }
            continue;
        }
        readers.drop();         // the game changes here
        std::string res = replace_route(p, rid, b_v, &b_ln);
        std::string did = log_decision(p, "ImproveRoutes", md, Value(rid), text, res.empty() ? "queued" : "not done: " + res, reason);
        if (res.empty()) tell(p, "Policy: " + upper_first(text) + ".", did);
    }
}

}  // namespace asim
