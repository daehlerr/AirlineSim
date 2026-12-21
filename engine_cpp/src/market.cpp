#include <cstring>
// AirlineSim C++ engine (to-do 452), step 2. market.cpp: pricing.py's route index and what the settlement asks of it,
// demand.py's choice of the travellers, and otherair.py (Other Airlines), line for line as the Python.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>

namespace asim {

// ---------- pricing.py: the route index ----------
void Game::invalidate_route_index() { index_ = Index(); }

std::string Game::index_key() const {
    // the same facts as Python's _index_key, packed as bytes (it is only ever compared with the key before)
    std::string k;
    k.reserve(index_.key.size() + 64);
    auto raw = [&k](const void* p, size_t n) { k.append((const char*)p, n); };
    for (const auto& e : S("routes").as_object()) { k += e.first; k += ','; int64_t w = weekly_cap(e.second); raw(&w, sizeof w); k += ';'; }
    k += '#';
    uint32_t ps = 0, pr = 0;
    for (const auto& e : S("aircraft").as_object()) {
        const Value& a = e.second;
        const std::string& st = str_at(a, "Status", ps);
        k += e.first; k += ','; k += str_at(a, "Route", pr); k += (st == "Ground" || st == "Flying") ? ",1," : ",0,";
        for (const Value& s : at(a, "Seats").as_array()) { double d = s.as_double(); raw(&d, sizeof d); }
        k += ';';
    }
    k += '#';
    if (const Value* c = get(config(), "Connections")) k += dump(*c);
    return k;
}

void Game::route_index() {
    if (index_.frozen && index_.have) return;
    std::string key = index_key();
    if (index_.have && key == index_.key) return;
    int frozen = index_.frozen;
    index_ = Index();
    index_.frozen = frozen;
    // speed: while the index is made, the first aircraft of every route is listed once for nominal_type (no aircraft
    // changes route meanwhile); the list is dropped again at the end
    for (const auto& e : S("aircraft").as_object()) index_.first_type.emplace(str(e.second, "Route"), str(e.second, "Type"));
    index_.building = true;
    struct Built { Index& ix; ~Built() { ix.building = false; ix.first_type.clear(); ix.first_type_built = false; } } built{index_};
    for (const auto& e : S("aircraft").as_object()) {
        const std::string& st = str(e.second, "Status");
        if (st == "Ground" || st == "Flying") index_.by_route[str(e.second, "Route")].push_back(e.first);
    }
    const Object& aircraft = S("aircraft").as_object();
    for (const auto& e : S("routes").as_object()) {
        const std::string& rid = e.first; const Value& r = e.second;
        int nl = leg_count(r);
        V3 leg_cap{0.0, 0.0, 0.0};
        auto acs = index_.by_route.find(rid);
        if (acs != index_.by_route.end() && !acs->second.empty()) {
            double fsum = 0.0;
            for (const std::string& aid : acs->second) {
                const Value& a = *aircraft.find(aid);
                double f = leg_frequency(r, str(a, "Type"));
                V3 seats = v3(at(a, "Seats"));
                for (int c = 0; c < 3; c++) leg_cap[c] += f * seats[c];
            }
            for (const std::string& aid : acs->second) fsum = fsum + leg_frequency(r, str(*aircraft.find(aid), "Type"));
            double k = timetable_share(r, fsum);
            for (int c = 0; c < 3; c++) leg_cap[c] = leg_cap[c] * k;
        }
        index_.capacity[rid] = std::vector<V3>(nl, leg_cap);
        int L = 0;
        for (const auto& pr : route_leg_pairs(r)) {
            std::string pk = pr.first + "|" + pr.second;
            auto& lst = index_.pairs[pk];
            if (lst.empty()) index_.pair_order.push_back(pk);
            lst.emplace_back(rid, L++);
        }
        for (const ThroughRow& t : route_through_markets(r)) {
            std::vector<int> legs;
            for (int i = 0; i < t.legs; i++) legs.push_back((t.first + i) % nl);
            auto& tl = index_.through[t.o + "|" + t.d];
            if (tl.empty()) index_.through_order.push_back(t.o + "|" + t.d);
            tl.push_back(Through{rid, legs, t.extra});
        }
    }
    // by_route holds the types of the working aircraft from here on (their ids are not asked for again)
    for (auto& e : index_.by_route) for (std::string& aid : e.second) aid = str(*aircraft.find(aid), "Type");
    index_.have = true;
    index_.key = key;
    // to-do 542: each airline's connections on a core of its own when there are several (each reads only the game and
    // what is warmed here first); they are kept in the airlines' order, as before
    const std::vector<std::string> ps = player_ids();
    std::vector<std::vector<const Value*>> rsv;
    for (const std::string& p : ps) rsv.push_back(routes_of(p));
    std::vector<OMap<std::vector<ConnRow>>> outs(ps.size());
    if (pool_ && !par_ && ps.size() > 1 && change_planes_q()) {
        nominal_fallback();
        if (!airports_.empty()) { const std::string& a = airports_.begin()->first; distance(a, a); }
        par_ = true;
        struct Off { bool& b; ~Off() { b = false; } } off{par_};
        pool_->run((int)ps.size(), [&](int i) { outs[i] = compute_connections(rsv[i]); });
    } else for (size_t i = 0; i < ps.size(); i++) outs[i] = compute_connections(rsv[i]);
    for (size_t i = 0; i < ps.size(); i++) index_.connections[ps[i]] = std::move(outs[i]);
}

double Game::leg_frequency(const Value& r, const std::string& typ) const {
    if (str(r, "Type") == "Periodic") {
        auto pairs = route_leg_pairs(r);
        double tot = 0.0;
        for (const auto& pr : pairs) tot = tot + block_hours(typ, distance(pr.first, pr.second));
        double n = (double)pairs.size();
        return 30.4 * legs_per_day(tot / n) / n;
    }
    return 1.0 / cfgd("Pricing", "HorizonMonths");
}
double Game::timetable_share(const Value& r, double f) const {
    int64_t n = weekly_cap(r);
    if (!n || f <= 0) return 1.0;
    return std::min(1.0, n * 30.4 / 7.0 / f);
}
double Game::route_frequency(const std::string& rid) {
    const Value* r = get(S("routes"), rid);
    if (!r) return 0.0;
    route_index();
    std::string key = "RF|" + rid;
    auto it = index_.freq.find(key);
    if (it != index_.freq.end()) return it->second;
    double f = 0.0;
    auto acs = index_.by_route.find(rid);
    if (acs != index_.by_route.end()) for (const std::string& typ : acs->second) f = f + leg_frequency(*r, typ);
    double v = 0.0 + f * timetable_share(*r, f);
    index_.freq[key] = v;
    return v;
}
V3 Game::time_cost(const std::string& frm, const std::string& to, double extra, int y, int m) {
    double k = connections_cfg().time_cost * extra;
    const Market& mp = market_params(frm, to, y, m);
    return V3{k * mp.Pref[0], k * mp.Pref[1], k * mp.Pref[2]};
}
std::vector<PairOffer> Game::pair_offers_own(const std::string& frm, const std::string& to, const std::string& skip_route, int skip_leg) {
    route_index();
    std::vector<PairOffer> out;
    const Object& routes = S("routes").as_object();
    std::string key = frm + "|" + to;
    auto pi = index_.pairs.find(key);
    if (pi != index_.pairs.end()) {
        auto lst = pi->second;                  // (a copy: route_frequency may add to the caches, never to this list)
        for (const auto& e : lst) {
            const Value* r = routes.find(e.first);
            if (!r || (e.first == skip_route && e.second == skip_leg)) continue;
            V3 cap = index_.capacity[e.first][e.second];
            if (sum3(cap) > 0) out.push_back(PairOffer{str(*r, "Owner"), v3(at(*r, "Prices").as_array()[e.second]), cap, route_frequency(e.first)});
        }
    }
    auto ti = index_.through.find(key);
    if (ti != index_.through.end()) {
        auto lst = ti->second;
        Date d = cur_date();
        for (const Through& t : lst) {
            const Value* r = routes.find(t.rid);
            if (!r || (!skip_route.empty() && t.rid == skip_route)) continue;
            const std::vector<V3>& cl = index_.capacity[t.rid];
            V3 cap;
            for (int c = 0; c < 3; c++) { double mn = cl[t.legs[0]][c]; for (int L : t.legs) mn = std::min(mn, cl[L][c]); cap[c] = mn; }
            if (sum3(cap) > 0) {
                V3 tp = through_price(*r, frm, to);
                V3 tc = time_cost(frm, to, t.extra, d.y, d.m);
                out.push_back(PairOffer{str(*r, "Owner"), V3{tp[0] + tc[0], tp[1] + tc[1], tp[2] + tc[2]}, cap, route_frequency(t.rid)});
            }
        }
    }
    return out;
}
std::vector<PairOffer> Game::pair_offers(const std::string& frm, const std::string& to, bool other_airlines,
                                         const std::string& skip_route, int skip_leg) {
    std::vector<PairOffer> out = pair_offers_own(frm, to, skip_route, skip_leg);
    if (other_airlines && oa_on_q()) {
        Date d = cur_date();
        PairOffer x;
        if (oa_offer(frm, to, out, d.y, d.m, x)) {
            // to-do 504: Other Airlines' fare counts the route being estimated among the airlines on the pair
            std::vector<PairOffer> own = own_offer(frm, to, skip_route, skip_leg);
            if (!own.empty()) { std::vector<PairOffer> all = out; all.push_back(own[0]); x.prices = oa_fare(frm, to, d.y, d.m, all); }
            out.push_back(x);
        }
    }
    return out;
}
// pricing._own_offer (to-do 504): the offer that pair_offers leaves out (leg skip_leg of route skip_route, or its through
// trip frm -> to when skip_leg is -1), for Other Airlines' fare only; empty when there is none
std::vector<PairOffer> Game::own_offer(const std::string& frm, const std::string& to, const std::string& skip_route, int skip_leg) {
    std::vector<PairOffer> none;
    const Value* r = skip_route.empty() ? nullptr : get(S("routes"), skip_route);
    if (!r) return none;
    if (!par_) route_index();
    auto ci = index_.capacity.find(skip_route);
    static const std::vector<V3> no_caps;
    const std::vector<V3>& cl = ci == index_.capacity.end() ? no_caps : ci->second;
    V3 cap{0.0, 0.0, 0.0}, prices;
    if (skip_leg >= 0) {
        const Array& pr = at(*r, "Prices").as_array();
        if ((size_t)skip_leg >= pr.size()) return none;
        if (cl.size() > (size_t)skip_leg) cap = cl[skip_leg];
        prices = v3(pr[skip_leg]);
    } else {
        auto ti = index_.through.find(frm + "|" + to);
        const Through* hit = nullptr;
        if (ti != index_.through.end()) for (const Through& t : ti->second) if (t.rid == skip_route) { hit = &t; break; }
        if (!hit) return none;
        if (!cl.empty()) for (int c = 0; c < 3; c++) { double mn = cl[hit->legs[0]][c]; for (int L : hit->legs) mn = std::min(mn, cl[L][c]); cap[c] = mn; }
        prices = through_price(*r, frm, to);
    }
    if (!(sum3(cap) > 0)) cap = V3{1.0, 1.0, 1.0};
    none.push_back(PairOffer{str(*r, "Owner"), prices, cap, route_frequency(skip_route)});
    return none;
}
double Game::caught(const std::string& p, double f, const std::vector<PairOffer>& others) const {
    // one process: travellers take any airline's next flight (Other Airlines' flights carry its own); under the weekly
    // split an airline's travellers wait for its own flights
    double s = 0.0;
    for (const PairOffer& o : others) if (weekly_split ? o.owner == p : o.owner != "OA") s = s + o.deps;
    return caught_fraction(f + s);
}
double Game::own_pair_frequency(const std::string& p, const std::string& a, const std::string& b) {
    route_index();
    std::string key = p + "|" + a + "|" + b;
    auto it = index_.freq.find(key);
    if (it != index_.freq.end()) return it->second;
    double tot = 0.0;
    const Object& routes = S("routes").as_object();
    std::vector<std::string> rids;
    auto pi = index_.pairs.find(a + "|" + b);
    if (pi != index_.pairs.end()) for (const auto& e : pi->second) rids.push_back(e.first);
    auto ti = index_.through.find(a + "|" + b);
    if (ti != index_.through.end()) for (const Through& t : ti->second) rids.push_back(t.rid);
    for (const std::string& rid : rids) {
        const Value* r = routes.find(rid);
        if (r && str(*r, "Owner") == p) tot += route_frequency(rid);
    }
    index_.freq[key] = tot;
    return tot;
}
double Game::conn_frequency(const std::string& p, const std::string& o, const std::string& d) {
    std::string key = "C|" + p + "|" + o + "|" + d;
    auto it = index_.freq.find(key);
    if (it != index_.freq.end()) return it->second;
    std::vector<std::string> hubs;
    for (const auto& e : airline_connections(p)) {
        size_t bar = e.first.find('|');
        std::string o2 = e.first.substr(0, bar), h = e.first.substr(bar + 1);
        if (o2 != o || std::find(hubs.begin(), hubs.end(), h) != hubs.end()) continue;
        for (const ConnRow& x : e.second) if (x.d == d) { hubs.push_back(h); break; }
    }
    double s = 0.0;
    for (const std::string& h : hubs) s = s + std::min(own_pair_frequency(p, o, h), own_pair_frequency(p, h, d));
    double v = 0.0 + s;
    index_.freq[key] = v;
    return v;
}
double Game::market_frequency(const std::string& p, const std::string& o, const std::string& d) {
    double a = own_pair_frequency(p, o, d);
    return a + (change_planes_q() ? conn_frequency(p, o, d) : 0.0);
}
V3 Game::own_pair_capacity(const std::string& p, const std::string& a, const std::string& b) {
    V3 tot{0.0, 0.0, 0.0};
    for (const PairOffer& o : pair_offers(a, b))
        if (o.owner == p) for (int c = 0; c < 3; c++) tot[c] += o.seats[c];
    return tot;
}

// ---------- demand.py ----------
double Game::wait_weights(double days) const {
    const Value& dem = cfg("Demand");
    double n = std::min(days, getd(dem, "WaitingDays", 7));
    if (n <= 1.0) return std::max(0.0, n);
    double r = xexp(-24.0 * getd(dem, "WaitCostPerHour", 0.02));
    return r >= 1.0 ? n : (1.0 - xpow(r, n)) / (1.0 - r);
}
double Game::caught_fraction(double f) const {
    if (f <= 0) return 1.0;
    double days = std::min(30.4, f);
    double gap = 30.4 / days;
    return wait_weights(gap) / gap;
}
double Game::frequency_weight(double f, double big_f) const {
    if (f <= 0) return 0.0;
    // the same power is asked for again and again within a day: the last answers are kept by their exact inputs
    if (!par_ && !hot_have_) hot_fill();
    const double base = std::max(big_f, f), ex = (par_ ? getd(cfg("Demand"), "FrequencyExponent", 1.3) : hot_freq_exp_) - 1;
    struct Kept { double b, e, r; bool have; };
    thread_local Kept kept[256];
    uint64_t bits; std::memcpy(&bits, &base, sizeof bits);
    Kept& k = kept[(bits ^ (bits >> 17) ^ (bits >> 41)) & 255];
    if (!(k.have && k.b == base && k.e == ex)) { k.b = base; k.e = ex; k.r = xpow(base, ex); k.have = true; }
    return f * k.r;     // (xpow is the cost here, not the setting)
}

std::vector<double> share_travellers(double a, double pref, double sens, const std::vector<Group>& groups) {
    size_t n = groups.size();
    if (n == 0 || a <= 0 || pref <= 0) return std::vector<double>(n, 0.0);
    bool any_empty = false;
    for (const Group& g : groups) if (g.cap <= 0.0) any_empty = true;
    if (any_empty) {
        std::vector<Group> live; std::vector<size_t> at_;
        for (size_t k = 0; k < n; k++) if (groups[k].cap > 0.0) { live.push_back(groups[k]); at_.push_back(k); }
        std::vector<double> out(n, 0.0), got = share_travellers(a, pref, sens, live);
        for (size_t i = 0; i < at_.size(); i++) out[at_[i]] = got[i];
        return out;
    }
    if (n == 1) {
        double q0 = a * xexp(-groups[0].price / pref);
        double cap = groups[0].cap;
        return {q0 < cap ? q0 : cap};
    }
    double pmin = groups[0].price;
    for (const Group& g : groups) pmin = std::min(pmin, g.price);
    double q0 = a * xexp(-pmin / pref);
    double sp = sens * pref;
    // speed: the working lists stand on the stack for the usual few groups (the arithmetic and its order are unchanged)
    double e_small[24], w_small[24]; size_t opn_small[24];
    std::vector<double> e_big, w_big; std::vector<size_t> opn_big;
    double* e = e_small; double* w = w_small; size_t* opn = opn_small;
    if (n > 24) { e_big.resize(n); w_big.resize(n); opn_big.resize(n); e = e_big.data(); w = w_big.data(); opn = opn_big.data(); }
    for (size_t k = 0; k < n; k++) {
        double x = (groups[k].price - pmin) / sp;
        e[k] = xexp(-(x < 0.0 ? 0.0 : x > 50.0 ? 50.0 : x));
    }
    double tw = 0.0;
    for (size_t k = 0; k < n; k++) { w[k] = groups[k].weight * e[k]; tw = tw + w[k]; }
    if (tw <= 0) { for (size_t k = 0; k < n; k++) w[k] = e[k]; tw = 0.0; for (size_t k = 0; k < n; k++) tw = tw + w[k]; }
    std::vector<double> load(n);
    double excess = 0.0;
    for (size_t k = 0; k < n; k++) {
        double qk = q0 * w[k] / tw;
        double lk = qk < groups[k].cap ? qk : groups[k].cap;
        load[k] = lk;
        excess += qk - lk;
    }
    for (int round = 0; round < 3; round++) {
        if (excess <= 1e-9) break;
        size_t n_opn = 0;
        for (size_t k = 0; k < n; k++) if (groups[k].cap - load[k] > 1e-9) opn[n_opn++] = k;
        if (n_opn == 0) break;
        double wo = 0.0;
        for (size_t i = 0; i < n_opn; i++) wo = wo + w[opn[i]];
        double new_excess = 0.0;
        for (size_t i = 0; i < n_opn; i++) {
            const size_t k = opn[i];
            double x = (groups[k].price - pmin) / pref;
            double offer = excess * (w[k] / wo) * xexp(-(x < 0.0 ? 0.0 : x > 50.0 ? 50.0 : x));
            double room = groups[k].cap - load[k];
            double take = offer < room ? offer : room;
            load[k] += take;
            new_excess += offer - take;
        }
        excess = new_excess;
    }
    return load;
}

std::vector<std::array<double, 6>> demand_split(double a, double pref, double sens, const std::vector<Group>& groups,
                                                const std::vector<double>& loads, const std::vector<std::string>& owners) {
    size_t n = groups.size();
    std::vector<std::array<double, 6>> out;
    if (n == 0 || a <= 0 || pref <= 0) {
        for (size_t g = 0; g < n; g++) out.push_back({0.0, g < loads.size() ? loads[g] : 0.0, 0.0, 0.0, 0.0, 0.0});
        return out;
    }
    double pmin = groups[0].price;
    for (const Group& g : groups) pmin = std::min(pmin, g.price);
    double q0 = a * xexp(-pmin / pref);
    double sp = sens * pref;
    std::vector<double> e(n), w(n);
    for (size_t k = 0; k < n; k++) {
        double x = (groups[k].price - pmin) / sp;
        e[k] = xexp(-(x < 0.0 ? 0.0 : x > 50.0 ? 50.0 : x));
    }
    double tw = 0.0;
    for (size_t k = 0; k < n; k++) { w[k] = groups[k].weight * e[k]; tw = tw + w[k]; }
    if (tw <= 0) w = e;
    tw = 0.0;
    for (size_t k = 0; k < n; k++) tw = tw + w[k];
    OMap<double> own;
    for (size_t g = 0; g < n; g++) { double cur = own.has(owners[g]) ? *own.find(owners[g]) : 0.0; own[owners[g]] = cur + w[g]; }
    for (size_t g = 0; g < n; g++) {
        double wanted = q0 * w[g] / tw;
        double first = std::min(wanted, groups[g].cap);
        double wo = *own.find(owners[g]);
        double part = wo > 0 ? w[g] / wo : 0.0;
        double other = q0 * (tw - wo) / tw * part, home = (a - q0) * part;
        out.push_back({wanted, loads[g], wanted - first, std::max(0.0, loads[g] - first), other, home});
    }
    return out;
}

// ---------- pricing.py: seat values (from deregulation) ----------
V3 Game::pair_bid_price(const std::string& p, const std::string& a, const std::string& b) {
    Date today = cur_date();
    if (!bid_cache_.have || bid_cache_.date.y != today.y || bid_cache_.date.m != today.m || bid_cache_.date.d != today.d) {
        bid_cache_.have = true; bid_cache_.date = today; bid_cache_.rows.clear();
    }
    std::string key = p + "|" + a + "|" + b;
    auto it = bid_cache_.rows.find(key);
    if (it != bid_cache_.rows.end()) return it->second;
    {   // to-do 500: Connections "SeatValueRule": "local" (the default, also when missing or unknown), "average" the rule before build 101
        const Value* cc = get(config(), "Connections"); const Value* rv = cc ? get(*cc, "SeatValueRule") : nullptr;
        if (!(rv && rv->type() == Value::Str && rv->as_string() == "average")) { V3 out = bid_local(p, a, b); bid_cache_.rows[key] = out; return out; }
    }
    V3 out{0.0, 0.0, 0.0};
    std::vector<PairOffer> offers = pair_offers(a, b);
    bool mine = false;
    for (const PairOffer& o : offers) if (o.owner == p) mine = true;
    if (mine) {
        const Market mp = market_params(a, b, today.y, today.m);
        double cf = fare_cap_factor(today.y);
        V3 vc = variable_costs(today.y);
        double sens = cfgd("Demand", "PriceSensitivity");
        for (int c = 0; c < 3; c++) {
            OMap<V3> by_owner;
            for (const PairOffer& o : offers) {
                if (!by_owner.has(o.owner)) by_owner[o.owner] = V3{0.0, 0.0, 0.0};
                V3& g = by_owner[o.owner];
                g[0] += o.seats[c];
                g[1] += o.seats[c] * std::min(o.prices[c], cf * mp.Pref[c]);
                g[2] += o.deps;
            }
            V3 own = by_owner[p];
            if (own[0] <= 0) continue;
            double fare = own[1] / own[0];
            std::vector<Group> groups; size_t me = 0, i = 0;
            for (const auto& e : by_owner) {
                const V3& g = e.second;
                groups.push_back(Group{g[0] > 0 ? g[1] / g[0] : fare, e.first == p ? 1e12 : g[0], frequency_weight(g[2], g[2])});
                if (e.first == p) me = i;
                i++;
            }
            double k = caught(p, 0.0, offers);
            double dem = share_travellers(k * mp.A[c], mp.Pref[c], sens, groups)[me];
            out[c] = std::max(0.0, fare - vc[c]) * std::min(1.0, dem / own[0]);
        }
    }
    bid_cache_.rows[key] = out;
    return out;
}
V3 Game::path_bid_price(const std::string& p, const std::vector<std::string>& path) {
    V3 tot{0.0, 0.0, 0.0};
    for (size_t i = 0; i + 1 < path.size(); i++) {
        V3 b = pair_bid_price(p, path[i], path[i + 1]);
        tot = V3{tot[0] + b[0], tot[1] + b[1], tot[2] + b[2]};
    }
    return tot;
}

// ---------- otherair.py ----------
Value Game::oa_setting(const char* k) const {
    static const Object DEFAULTS = [] {
        Object d;
        d["Strength"] = Value(0.0); d["LoadFactor"] = Value(0.6); d["Response"] = Value("market"); d["MarketLoadFactor"] = Value(0.7);
        d["Margin"] = Value(0.05); d["PhaseInYears"] = Value(5); d["FollowSales"] = Value(true); d["SalesFloor"] = Value(0.1);
        d["CostRule"] = Value("ideal"); d["BlockHoursPerDay"] = Value(7.0); d["MinFlightsPerWeek"] = Value(1.0); d["GiveWay"] = Value(1.0);    // build 78
        d["RegulatedGiveWay"] = Value(1.0); d["RegulatedRace"] = Value(false); d["RaceLoadFactor"] = Value(0.6); d["RaceMax"] = Value(2.0);    // experiment, rounds 213+
        return d;
    }();
    if (const Value* oa = get(config(), "OtherAirlines")) if (const Value* v = get(*oa, k)) return *v;
    const Value* d = DEFAULTS.find(k);
    return d ? *d : Value();
}
double Game::oa_num(const char* k, double dflt) const {
    Value v = oa_setting(k);
    return v.is_number() ? v.as_double() : dflt;
}
double Game::oa_strength() const {
    Value v = oa_setting("Strength");
    return v.is_number() ? std::max(0.0, v.as_double()) : 0.0;
}
bool Game::oa_regulated_q(int y) const {
    const Value* fr = get(config(), "FareRegulation");
    return fr && fr->type() == Value::Obj && y < getd(*fr, "DeregulationYear", 0);
}
double Game::oa_freeze_year() const {
    const Value* fr = get(config(), "FareRegulation");
    return fr && fr->type() == Value::Obj ? getd(*fr, "DeregulationYear", 1978) : 1978.0;
}
static double oa_interp(const std::map<int, double>& tbl, double y, bool hold = false) {
    int first = tbl.begin()->first, last = tbl.rbegin()->first;
    if (hold) y = std::min(std::max(y, (double)first), (double)last);
    int lo, hi;
    if (y <= first) { lo = first; hi = std::next(tbl.begin())->first; }
    else if (y >= last) { hi = last; lo = std::next(tbl.rbegin())->first; }
    else { auto it = tbl.upper_bound((int)std::floor(y)); hi = it->first; lo = std::prev(it)->first; }
    double g = xlog(tbl.at(hi) / tbl.at(lo)) / (hi - lo);
    return tbl.at(lo) * xexp(g * (y - lo));
}
double Game::oa_hist_rpm(const std::string& flow, double y) const {
    y = std::min(y, oa_freeze_year());
    if (flow == "NA") {
        if (y <= 1973) return oa_interp(hist_.us, y);
        return hist_.us.at(1973) * oa_interp(hist_.pax_us, y, true) / hist_.pax_us.at(1973);
    }
    auto f = hist_.flows.find(flow);
    if (f == hist_.flows.end()) throw std::runtime_error("KeyError: flow " + flow);
    double v0 = f->second.first, v1 = f->second.second;
    int y0 = hist_.y0, y1 = hist_.y1;
    if (y >= y1) return v1 * oa_interp(hist_.pax_nonus, y, true) / hist_.pax_nonus.at(y1);
    if (y >= y0) return oa_interp(std::map<int, double>{{y0, v0}, {y1, v1}}, y);
    return v0 * oa_interp(hist_.nonus, y) / hist_.nonus.at(y0);
}
double Game::oa_seats_per_aircraft(double y) const { return oa_interp(hist_.seats, y, true); }

const std::map<std::string, double>& Game::oa_flow_totals(int y) {
    auto it = oa_years_.find(y);
    if (it != oa_years_.end()) return it->second;
    std::map<std::string, double> t;
    std::vector<const std::string*> codes;
    for (const std::string& c : airport_order_) if (airport_open_q(c, y)) codes.push_back(&c);
    for (const std::string* i : codes) {
        const std::string& ri = airport(*i).region;
        for (const std::string* j : codes) {
            if (i == j) continue;
            std::string f = flow_of(ri, airport(*j).region);
            Market mp = compute_market(*i, *j, y, 7, true, shuffled_);      // the real world's, whatever world the game deals
            double rpm = (mp.A[0] + mp.A[1]) / 2.718281828459045 * mp.distance;
            auto cur = t.find(f);
            t[f] = (cur == t.end() ? 0.0 : cur->second) + rpm;
        }
    }
    return oa_years_[y] = t;
}
V3 Game::oa_potential(const std::string& i, const std::string& j, int y, int m) {
    std::string k = i + "|" + j + "|" + std::to_string(y) + "|" + std::to_string(m);
    auto hit = oa_pairs_.find(k);
    if (hit != oa_pairs_.end()) return hit->second;
    V3 v{0.0, 0.0, 0.0};
    if (i != j && airport_open_q(i, y) && airport_open_q(j, y)) {
        std::string f = flow_of(airport(i).region, airport(j).region);
        const std::map<std::string, double>& tots = oa_flow_totals(y);
        auto ti = tots.find(f);
        double tot = ti == tots.end() ? 0.0 : ti->second;
        Market mp = compute_market(i, j, y, 7, true, false);
        double rpm = (mp.A[0] + mp.A[1]) / 2.718281828459045 * mp.distance;
        double fe = mp.A[0] + mp.A[1];
        if (tot > 0 && fe > 0 && mp.distance > 0) {
            double yy = y + (m - 0.5) / 12.0;
            double pax = oa_hist_rpm(f, yy) * 1e9 / 12.0 * (rpm / tot) / mp.distance;
            double k_seats = oa_strength() * pax / std::max(0.05, oa_setting("LoadFactor").as_double());
            v = V3{k_seats * mp.A[0] / fe, k_seats * mp.A[1] / fe, k_seats * mp.A[2] / fe};
        }
    }
    if (oa_pairs_.size() + oa_plain_.size() > 400000) { oa_pairs_.clear(); oa_plain_.clear(); }
    oa_pairs_[k] = v;
    return v;
}
double Game::oa_market_weight(double y) const {
    Value r = oa_setting("Response");
    if (!(r.type() == Value::Str && r.as_string() == "market")) return 0.0;
    double y0 = oa_freeze_year();
    if (y < y0) return 0.0;
    Value s = oa_setting("PhaseInYears");
    double span = std::max(0.0, truthy(s) ? s.as_double() : 0.0);
    return span <= 0 ? 1.0 : std::min(1.0, (y - y0) / span);
}
// build 78: (economy-seat units per month that would fly i -> j at the reference fares, first class counting two; the
// economy reference fare), for the realistic cost rule
std::pair<double, double> Game::oa_pair_traffic(const std::string& i, const std::string& j, int y, int m) {
    const Market mp = oa_plain(i, j, y, m);
    return {oa_strength() * (2.0 * mp.A[0] + mp.A[1]) * xexp(-1.0), mp.Pref[1]};
}
// build 78, the realistic rule: the type of this game on sale that an airline would choose for the pair's traffic
double Game::oa_real_cost(double miles, int yr, double traffic, double pref) {
    double lf = std::max(0.05, std::min(1.0, oa_num("MarketLoadFactor", 0.7)));
    double minf = std::max(0.01, oa_num("MinFlightsPerWeek", 1.0)) / 7.0;
    Ops ops = ops_cfg();
    double opday = std::max(1.0, 24.0 - py_mod(ops.e - ops.s, 24));
    double day = std::max(1.0, std::min(std::min(oa_num("BlockHoursPerDay", 7.0), ops.max_block), opday));
    double taxi = cfgd("Aircraft", "TaxiHours"), turnaround = cfgd("Aircraft", "TurnaroundHours");
    double wait_cost = cfgd("Demand", "WaitCostPerHour") * pref;
    std::vector<const Value*> types;
    for (const std::string& t : available_types(yr)) types.push_back(&aircraft_type(t));
    if (types.empty()) {
        const Value* b = nullptr;
        for (const Value& x : catalogue_.as_array()) if (!b || num(x, "Release") > num(*b, "Release")) b = &x;
        types.push_back(b);
    }
    std::vector<const Value*> able;
    for (const Value* x : types) if (num(*x, "Range") >= miles) able.push_back(x);
    if (able.empty()) {
        const Value* b = nullptr;
        for (const Value* x : types) if (!b || num(*x, "Range") > num(*b, "Range")) b = x;
        able.push_back(b);
    }
    bool have = false; double bc = 0.0, bg = 0.0;
    for (const Value* xp : able) {
        const Value& x = *xp;
        int py = (int)inum(x, "PriceYear");
        double scale = cpi_value(std::max(yr, py)) / cpi_value(py);
        double block = miles / num(x, "Speed") + taxi;
        double flights = 30.4 * day / (block + turnaround);
        double price = num(x, "Price") * scale;
        const Value* ul = get(x, "UsefulLife");
        double life = truthy(ul) ? ul->as_double() : cfgd("Aircraft", "UsefulLifeYears");
        double month = price * (cfgd("Aircraft", "MonthlyFixedCostFraction") + 1.0 / (12.0 * life));
        double flight = block * hourly_cost_of(x, yr) + num(x, "DepartureCost") * scale * (1 + cfgd("Aircraft", "IndirectCostFactor"))
                        + month / flights - mail_pay(miles, yr);      // to-do 469
        double per_day = traffic / 30.4 / (num(x, "Capacity") * lf);
        double load = per_day >= minf ? lf : std::max(0.01, lf * per_day / minf);
        double c = flight / (num(x, "Capacity") * load);
        double g = c + wait_cost * opday / (2.0 * std::max(per_day, minf));
        if (!have || g < bg || (g == bg && c < bc)) { have = true; bc = c; bg = g; }
    }
    return bc + variable_costs(yr)[1];
}
double Game::oa_seat_cost(double miles, double y, const std::pair<double, double>* traffic) {
    Value rule = oa_setting("CostRule");
    if (traffic && rule.type() == Value::Str && rule.as_string() == "realistic") {
        std::array<int64_t, 4> key{py_round_int(miles / 25.0), (int64_t)y, py_round_int(20.0 * xlog(std::max(1.0, traffic->first))), py_round_int(traffic->second)};
        auto hit = oa_real_cost_.find(key);
        if (hit != oa_real_cost_.end()) return hit->second;
        double v = oa_real_cost(key[0] * 25.0, (int)y, xexp(key[2] / 20.0), (double)key[3]);
        oa_real_cost_[key] = v;
        return v;
    }
    std::pair<int64_t, int64_t> key{py_round_int(miles / 25.0), (int64_t)y};
    auto hit = oa_cost_.find(key);
    if (hit != oa_cost_.end()) return hit->second;
    miles = key.first * 25.0;                      // to-do 454: the middle of the 25-mile band, whoever asks first
    int yr = (int)y;
    std::vector<const Value*> types;
    for (const Value& x : catalogue_.as_array()) if (num(x, "Release") <= yr && yr <= last_sale_year(x)) types.push_back(&x);
    if (types.empty()) {
        const Value* best = nullptr;
        for (const Value& x : catalogue_.as_array()) if (!best || num(x, "Release") > num(*best, "Release")) best = &x;
        types.push_back(best);
    }
    std::vector<const Value*> able;
    for (const Value* x : types) if (num(*x, "Range") >= miles) able.push_back(x);
    if (able.empty()) {
        const Value* best = nullptr;
        for (const Value* x : types) if (!best || num(*x, "Range") > num(*best, "Range")) best = x;
        able.push_back(best);
    }
    double lf = std::max(0.05, std::min(1.0, oa_num("MarketLoadFactor", 0.7)));
    Ops ops = ops_cfg();
    double day = std::max(1.0, std::min(ops.max_block, 24.0 - py_mod(ops.e - ops.s, 24)));
    double taxi = cfgd("Aircraft", "TaxiHours"), turnaround = cfgd("Aircraft", "TurnaroundHours");
    bool have = false; double best = 0.0;
    for (const Value* xp : able) {
        const Value& x = *xp;
        int py = (int)inum(x, "PriceYear");
        double scale = cpi_value(std::max(yr, py)) / cpi_value(py);
        double block = miles / num(x, "Speed") + taxi;
        double flights = 30.4 * day / (block + turnaround);
        double price = num(x, "Price") * scale;
        const Value* ul = get(x, "UsefulLife");
        double life = truthy(ul) ? ul->as_double() : cfgd("Aircraft", "UsefulLifeYears");
        double month = price * (cfgd("Aircraft", "MonthlyFixedCostFraction") + 1.0 / (12.0 * life));
        double flight = block * hourly_cost_of(x, yr) + num(x, "DepartureCost") * scale * (1 + cfgd("Aircraft", "IndirectCostFactor"))
                        + month / flights - mail_pay(miles, yr);      // to-do 469
        double c = flight / (num(x, "Capacity") * lf);
        if (!have || c < best) { have = true; best = c; }
    }
    best = best + variable_costs(yr)[1];
    if (oa_cost_.size() > 200000) oa_cost_.clear();
    oa_cost_[key] = best;
    return best;
}
const Market& Game::oa_plain(const std::string& i, const std::string& j, int y, int m) {
    std::string k = i + "|" + j + "|" + std::to_string(y) + "|" + std::to_string(m);
    auto hit = oa_plain_.find(k);
    if (hit != oa_plain_.end()) return hit->second;
    return oa_plain_[k] = compute_market(i, j, y, m, true, false);
}
V3 Game::oa_competitive_fare(const std::string& i, const std::string& j, int y, int m) {
    const Market mp = oa_plain(i, j, y, m);
    std::pair<double, double> tr = oa_pair_traffic(i, j, y, m);
    double c = oa_seat_cost(mp.distance, y + (m - 0.5) / 12.0, &tr);
    double k = c * (1.0 + oa_num("Margin", 0.05)) / std::max(1e-9, mp.Pref[1]);
    return V3{mp.Pref[0] * k, mp.Pref[1] * k, mp.Pref[2] * k};
}
V3 Game::oa_market_seats(const std::string& i, const std::string& j, int y, int m, const V3& fares) {
    const Market mp = oa_plain(i, j, y, m);
    double lf = std::max(0.05, std::min(1.0, oa_num("MarketLoadFactor", 0.7)));
    V3 out;
    for (int c = 0; c < 3; c++) out[c] = oa_strength() * mp.A[c] * xexp(-fares[c] / std::max(1e-9, mp.Pref[c])) / lf;
    return out;
}
V3 Game::oa_fare(const std::string& i, const std::string& j, int y, int m, const std::vector<PairOffer>& others) {
    const Market mp = market_params(i, j, y, m);
    if (oa_regulated_q(y)) return mp.Pref;
    V3 out;
    for (int c = 0; c < 3; c++) {
        double seats = 0.0, rev = 0.0;
        for (const PairOffer& o : others) seats = seats + o.seats[c];
        for (const PairOffer& o : others) rev = rev + o.prices[c] * o.seats[c];
        out[c] = seats > 0 ? rev / seats : mp.Pref[c];
    }
    double w = oa_market_weight(y + (m - 0.5) / 12.0);
    if (w > 0) {
        V3 comp = oa_competitive_fare(i, j, y, m);
        for (int c = 0; c < 3; c++) out[c] = (1 - w) * out[c] + w * comp[c];
    }
    return out;
}
static const Value* oa_month_rows(const Value& economy, int mi) {
    const Value* rows = get(economy, "OtherAirlines");
    return truthy(rows) ? get(*rows, std::to_string(mi)) : nullptr;
}
V3 Game::oa_follow_sales(const std::string& i, const std::string& j, int y, int m, const V3& seats, double w) {
    if (!truthy(oa_setting("FollowSales"))) return seats;
    double lf = std::max(0.05, std::min(1.0, oa_num("MarketLoadFactor", 0.7)));
    double floor_ = std::max(0.0, std::min(1.0, oa_num("SalesFloor", 0.1)));
    const Value* rows = oa_month_rows(S("economy"), month_index(Date{y, m, 1}) - 1);
    const Value* sold = rows ? get(*rows, i + "|" + j) : nullptr;
    if (!sold || sold->is_null()) return seats;
    V3 s = v3(*sold), out;
    for (int c = 0; c < 3; c++) out[c] = (1 - w) * seats[c] + w * std::min(seats[c], std::max(s[c] / lf, floor_ * seats[c]));
    return out;
}
// otherair.regulated_race: where its seats on i -> j were fuller than RaceLoadFactor the month before, the seats that
// bring them back to it; never fewer than now, never more than RaceMax times its historical seats
V3 Game::oa_regulated_race(const std::string& i, const std::string& j, int y, int m, const V3& seats, const V3& pot) {
    double lf = std::max(0.05, std::min(1.0, oa_num("RaceLoadFactor", 0.6)));
    double top = std::max(0.0, oa_num("RaceMax", 2.0));
    const Value* rows = oa_month_rows(S("economy"), month_index(Date{y, m, 1}) - 1);
    const Value* sold = rows ? get(*rows, i + "|" + j) : nullptr;
    if (!sold || sold->is_null()) return seats;
    V3 s = v3(*sold), out;
    for (int c = 0; c < 3; c++) out[c] = std::max(seats[c], std::min(s[c] / lf, top * pot[c]));
    return out;
}
bool Game::oa_offer(const std::string& i, const std::string& j, const std::vector<PairOffer>& others, int y, int m, PairOffer& out) {
    if (!oa_on_q()) return false;
    V3 pot = oa_potential(i, j, y, m);
    V3 fares = oa_fare(i, j, y, m, others);
    double w = oa_market_weight(y + (m - 0.5) / 12.0);
    if (w > 0 && i != j && airport_open_q(i, y) && airport_open_q(j, y)) {
        V3 ms = oa_market_seats(i, j, y, m, fares);
        for (int c = 0; c < 3; c++) pot[c] = (1 - w) * pot[c] + w * ms[c];
    }
    if (sum3(pot) <= 0) return false;
    V3 seats;
    for (int c = 0; c < 3; c++) { double s = 0.0; for (const PairOffer& o : others) s = s + o.seats[c]; seats[c] = std::max(0.0, pot[c] - s); }
    if (w <= 0) {
        // experiment (rounds 213+): while fares are regulated, how far it gives way, and the race in departures
        double rg = std::max(0.0, std::min(1.0, oa_num("RegulatedGiveWay", 1.0)));
        if (rg < 1.0)
            for (int c = 0; c < 3; c++) { double s = 0.0; for (const PairOffer& o : others) s = s + o.seats[c]; seats[c] = std::max(0.0, pot[c] - rg * s); }
        if (truthy(oa_setting("RegulatedRace"))) seats = oa_regulated_race(i, j, y, m, seats, pot);
    }
    double deps = (seats[0] + seats[1]) / oa_seats_per_aircraft(y + (m - 0.5) / 12.0);
    double gw = std::max(0.0, std::min(1.0, oa_num("GiveWay", 1.0)));
    if (w > 0 && gw < 1.0) {
        // build 78: after deregulation it gives way only for GiveWay of the game's seats (0: not at all)
        for (int c = 0; c < 3; c++) { double sm = 0.0; for (const PairOffer& o : others) sm = sm + o.seats[c]; seats[c] = (1 - w) * seats[c] + w * std::max(0.0, pot[c] - gw * sm); }
        deps = (seats[0] + seats[1]) / oa_seats_per_aircraft(y + (m - 0.5) / 12.0);
    }
    if (w > 0) seats = oa_follow_sales(i, j, y, m, seats, w);
    if (deps <= 1e-9) return false;
    out = PairOffer{"OA", fares, seats, deps};
    return true;
}
void Game::oa_record(int mi, const std::string& i, const std::string& j, int c, double x) {
    if (x <= 0) return;
    Object& eco = S("economy").as_object();
    if (!eco.find("OtherAirlines")) eco["OtherAirlines"] = Value(Object());
    Object& rows = eco.find("OtherAirlines")->as_object();
    std::string m = std::to_string(mi);
    if (!rows.find(m)) {
        std::vector<std::string> old;
        for (const auto& e : rows) if (std::stoi(e.first) < mi - 13 + 1) old.push_back(e.first);
        for (const std::string& k : old) rows.erase(k);
        rows[m] = Value(Object());
    }
    Object& month = rows.find(m)->as_object();
    std::string key = i + "|" + j;
    if (!month.find(key)) month[key] = fl3(V3{0.0, 0.0, 0.0});
    Value& cell = month.find(key)->as_array()[c];
    cell = Value(cell.as_double() + x);
}
void Game::oa_close_month(int mi) {
    if (!oa_on_q()) return;
    const Value* rows = oa_month_rows(S("economy"), mi);
    int y, m; month_from_index(mi, y, m);
    double yy = y + (m - 0.5) / 12.0;
    double var = variable_costs(y)[1];
    double lf = std::max(0.05, std::min(1.0, oa_num("MarketLoadFactor", 0.7)));
    double passengers = 0.0, pmiles = 0.0, seats_t = 0.0, smiles = 0.0, revenue = 0.0, cost = 0.0; int64_t pairs = 0;
    std::vector<std::string> keys;
    if (rows) for (const auto& e : rows->as_object()) keys.push_back(e.first);
    std::sort(keys.begin(), keys.end());
    for (const std::string& key : keys) {
        V3 x = v3(at(*rows, key));
        double pax = x[0] + x[1];
        if (pax <= 0) continue;
        size_t bar = key.find('|');
        std::string i = key.substr(0, bar), j = key.substr(bar + 1);
        double miles = distance(i, j);
        std::vector<PairOffer> others = pair_offers(i, j, false);
        PairOffer o;
        bool got = oa_offer(i, j, others, y, m, o);
        V3 fares = got ? o.prices : oa_fare(i, j, y, m, others);
        double seats = std::max(pax, got ? (o.seats[0] + o.seats[1]) : 0.0);
        std::pair<double, double> tr = oa_pair_traffic(i, j, y, m);
        double flown = std::max(0.0, oa_seat_cost(miles, yy, &tr) - var) * lf;
        passengers += pax;
        pmiles += pax * miles;
        seats_t += seats;
        smiles += seats * miles;
        revenue += x[0] * fares[0] + x[1] * fares[1];
        cost += seats * flown + pax * var;
        pairs += 1;
    }
    Object out;
    out["Passengers"] = Value(py_round(passengers, 2)); out["PassengerMiles"] = Value(py_round(pmiles, 2));
    out["Seats"] = Value(py_round(seats_t, 2)); out["SeatMiles"] = Value(py_round(smiles, 2));
    out["Revenue"] = Value(py_round(revenue, 2)); out["Cost"] = Value(py_round(cost, 2)); out["Pairs"] = Value(pairs);
    Object& eco = S("economy").as_object();
    if (!eco.find("OtherAirlinesHistory")) eco["OtherAirlinesHistory"] = Value(Object());
    eco.find("OtherAirlinesHistory")->as_object()[std::to_string(mi)] = Value(std::move(out));
}

}  // namespace asim
