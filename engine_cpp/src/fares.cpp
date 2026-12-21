#include <chrono>
#include <unordered_set>
// AirlineSim C++ engine (to-do 452), step 3. fares.cpp: the fare search and the route estimates (airlinesim/pricing.py
// from maximize_1d on): the best fare of every leg, through market and connecting market, and what a route would earn
// (its own passengers, through passengers and, when the game counts them, connecting passengers), the best number and
// type of aircraft for it and the airline's best share of aircraft among its routes. Every figure as Python's, in
// Python's order: each function asks for the offers on a city pair in the order Python asks.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <functional>

namespace asim {

static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }

namespace {
struct Quad { std::string owner; double price, cap, deps; };
struct MG { Group g; bool oa; double deps; };

// maximise f on [lo, hi]: geometric grid, then golden-section refinement around the best point
bool maximize_1d(const std::function<double(double)>& f, double lo, double hi, int n, double& best) {
    double gr = (std::sqrt(5.0) - 1) / 2;
    std::vector<double> grid(n), vals(n);
    for (int i = 0; i < n; i++) grid[i] = lo * xpow(hi / lo, (double)i / (double)(n - 1));
    for (int i = 0; i < n; i++) vals[i] = f(grid[i]);
    int k = 0;
    for (int i = 1; i < n; i++) if (vals[i] >= vals[k]) k = i;        // the last of the largest
    if (vals[k] <= 0) return false;
    double a = grid[std::max(k - 1, 0)], b = grid[std::min(k + 1, n - 1)];
    double c = b - gr * (b - a), d = a + gr * (b - a);
    double fc = f(c), fd = f(d);
    for (int i = 0; i < 40; i++) {
        if (fc > fd) { b = d; d = c; fd = fc; c = b - gr * (b - a); fc = f(c); }
        else { a = c; c = d; fc = fd; d = a + gr * (b - a); fd = f(d); }
    }
    double mid = (a + b) / 2;
    best = f(mid) >= vals[k] ? mid : grid[k];
    return true;
}

std::vector<Quad> quads_of(const std::vector<PairOffer>& others, int c) {
    std::vector<Quad> q; q.reserve(others.size());
    for (const PairOffer& o : others) q.push_back(Quad{o.owner, o.prices[c], o.seats[c], o.deps});
    return q;
}
std::string pair_key(const std::string& a, const std::string& b) { return a < b ? a + "-" + b : b + "-" + a; }
}  // namespace

// offers of the same owner at the same price act as one group; Other Airlines' group keeps its departures
static std::vector<MG> merge_groups(const Game& g, const std::vector<Quad>& quads, const std::string& own, double own_freq) {
    // speed: the few owners' totals and the groups are kept in short lists found by looking along them (sums in the same order)
    struct Tot { const std::string* owner; double deps; };
    std::vector<Tot> tot; tot.reserve(8);
    auto total = [&tot](const std::string& o) -> double& {
        for (Tot& t : tot) if (*t.owner == o) return t.deps;
        tot.push_back(Tot{&o, 0.0});
        return tot.back().deps;
    };
    for (const Quad& q : quads) { double& t = total(q.owner); t = t + q.deps; }
    { double& t = total(own); t = t + own_freq; }
    struct Acc { const std::string* owner; double price, cap, deps; };
    std::vector<Acc> groups; groups.reserve(quads.size());
    for (const Quad& q : quads) {
        Acc* a = nullptr;
        for (Acc& x : groups) if (x.price == q.price && *x.owner == q.owner) { a = &x; break; }
        if (!a) { groups.push_back(Acc{&q.owner, q.price, 0.0, 0.0}); a = &groups.back(); }
        a->cap += q.cap;
        a->deps += q.deps;
    }
    std::vector<MG> out; out.reserve(groups.size());
    for (const Acc& a : groups) {
        if (*a.owner == "OA") out.push_back(MG{Group{a.price, a.cap, g.frequency_weight(a.deps, a.deps)}, true, a.deps});
        else out.push_back(MG{Group{a.price, a.cap, g.frequency_weight(a.deps, total(*a.owner))}, false, 0.0});
    }
    return out;
}
// Other Airlines gives way to the seats the offer adds on the pair
// to-do 503: with overflow_q the seats are scaled by Other Airlines' GiveWay. oa (when asked for) says which of the groups
// given back are still Other Airlines' own rows (Python's OAGroup): a row that gave way is a plain row from then on
static std::vector<Group> give_way(const Game& g, const std::vector<MG>& groups, double seats, std::vector<char>* oa = nullptr) {
    if (g.overflow_q()) seats *= std::max(0.0, std::min(1.0, g.oa_num("GiveWay", 1.0)));
    std::vector<Group> out;
    if (oa) oa->clear();
    bool any_oa = false;
    for (const MG& x : groups) if (x.oa) any_oa = true;
    for (const MG& x : groups) {
        if (seats > 0 && any_oa && x.oa && x.g.cap > 0) {
            double left = std::max(0.0, x.g.cap - seats);
            double deps = x.deps * left / x.g.cap;
            out.push_back(Group{x.g.price, left, g.frequency_weight(deps, deps)});
            if (oa) oa->push_back(0);
        } else { out.push_back(x.g); if (oa) oa->push_back(x.oa ? 1 : 0); }
    }
    return out;
}
// pricing.own_load (to-do 503): the load of the first of groups; with overflow, plus the travellers turned away (no seat
// at a fare they would pay, Other Airlines full) who take its seats left, as same-day rebooking does in the settlement.
// oa: which of groups[1:] are Other Airlines' rows
static double own_load(double a, double pref, double sens, const std::vector<Group>& groups, const std::vector<char>& oa, bool overflow) {
    std::vector<double> got = share_travellers(a, pref, sens, groups);
    double res = got[0];
    if (!overflow || res >= groups[0].cap) return res;
    bool live = false; double mn = 0.0;
    for (const Group& x : groups) if (x.cap > 0) { mn = live ? std::min(mn, x.price) : x.price; live = true; }
    double q0 = live && pref > 0 ? a * xexp(-mn / pref) : 0.0;
    double tot = 0.0; for (double x : got) tot = tot + x;
    if (q0 > 1e-12 && tot < q0 - 1e-9) {
        double left = a * (1.0 - tot / q0);
        std::vector<Group> rg;
        rg.push_back(Group{groups[0].price, groups[0].cap - res, 1.0});
        for (size_t i = 1; i < groups.size(); i++) if (!oa[i - 1]) rg.push_back(Group{groups[i].price, std::max(0.0, groups[i].cap - got[i]), 1.0});
        res += share_travellers(left, pref, sens, rg)[0];
    }
    return res;
}
static double own_weight(const Game& g, const std::vector<Quad>& quads, const std::string& own, double f) {
    double s = 0.0;
    for (const Quad& q : quads) if (q.owner == own) s = s + q.deps;
    return g.frequency_weight(f, f + s);
}

V3 Game::seats_from_split(const std::string& typ, const Value& split) const {
    const Array& s = split.as_array();
    double u = num(aircraft_type(typ), "Capacity");
    double nf = std::floor(u * s[0].as_double() / 200.0), nc = std::floor(u * s[2].as_double() / 100.0);
    return V3{nf, u - 2 * nf - nc, nc};
}

int Game::horizon_months(const std::string& p) const {
    if (const Value* pl = get(S("players"), p))
        if (const Value* k = get(*pl, "OptimizeEvery")) if (k->type() == Value::Int && k->as_int() > 0) return (int)k->as_int();
    return (int)cfg("Pricing", "HorizonMonths").as_int();
}

FareResult Game::optimize_route_all(const std::string& rid) {
    route_index();
    index_.frozen++;
    struct Thaw { int& f; ~Thaw() { f--; } } thaw{index_.frozen};
    const Value& r = at(S("routes"), rid);
    const std::string owner = str(r, "Owner");
    const Value& pc = cfg("Pricing");
    double fr = route_frequency(rid);
    auto pairs = route_leg_pairs(r);
    int nl = (int)pairs.size();
    std::vector<V3> caps = index_.capacity.count(rid) ? index_.capacity[rid] : std::vector<V3>();
    if ((int)caps.size() != nl) caps.assign(nl, V3{0.0, 0.0, 0.0});
    std::vector<V3> rem_cap = caps;
    Date today = cur_date();
    int hm = horizon_months(owner);
    std::vector<std::pair<int, int>> months;
    for (int k = 0; k < hm; k++) { int y = today.y, m = today.m; add_months(y, m, k); months.emplace_back(y, m); }
    const bool ov = overflow_q();      // to-do 503
    double sens = cfgd("Demand", "PriceSensitivity");
    std::vector<V3> vcs;
    for (const auto& mm : months) vcs.push_back(variable_costs(mm.first));
    double hi_factor = std::min(num(pc, "MaxFactor"), fare_cap_factor(months[0].first));
    double tcph = connections_cfg().time_cost;
    double min_factor = num(pc, "MinFactor");
    int grid_points = (int)inum(pc, "GridPoints");

    auto best_price = [&](const std::vector<Market>& mps, int c, double cap, const std::vector<PairOffer>& others, double extra,
                          double bid, double seats, double& load, bool nonstop) {
        double pref0 = mps[0].Pref[c];
        std::vector<Quad> quads = quads_of(others, c);
        std::vector<char> oa_rows;
        std::vector<Group> other_groups = give_way(*this, merge_groups(*this, quads, owner, fr), seats, &oa_rows);
        const bool spill = ov && nonstop;
        double w_own = own_weight(*this, quads, owner, fr);
        double tc = tcph * extra;
        double k = caught(owner, fr, others);
        std::vector<Group> groups(1);
        groups.insert(groups.end(), other_groups.begin(), other_groups.end());
        auto f = [&](double q) {
            double tot = 0.0;
            for (size_t m = 0; m < months.size(); m++) {
                groups[0] = Group{q + tc * mps[m].Pref[c], cap, w_own};
                tot = tot + (q - vcs[m][c] - bid) * own_load(k * mps[m].A[c], mps[m].Pref[c], sens, groups, oa_rows, spill);
            }
            return tot;
        };
        double p;
        bool found = maximize_1d(f, min_factor * pref0, hi_factor * pref0, grid_points, p);
        if (!found && bid > 0) { p = hi_factor * pref0; found = true; }
        p = round_price(found ? p : pref0);
        groups[0] = Group{p + tc * pref0, cap, w_own};
        load = own_load(k * mps[0].A[c], mps[0].Pref[c], sens, groups, oa_rows, spill);
        return p;
    };
    auto markets_of = [&](const std::string& o, const std::string& d) {
        std::vector<Market> mps;
        for (const auto& mm : months) mps.push_back(market_params(o, d, mm.first, mm.second));
        return mps;
    };

    std::vector<ThroughRow> thr = route_through_markets(r);
    { std::vector<double> key;
      for (const ThroughRow& t : thr) key.push_back(-market_params(t.o, t.d, today.y, today.m).Pref[1]);
      std::vector<size_t> ix(thr.size());
      for (size_t i = 0; i < ix.size(); i++) ix[i] = i;
      std::stable_sort(ix.begin(), ix.end(), [&](size_t a, size_t b) { return key[a] < key[b]; });
      std::vector<ThroughRow> s;
      for (size_t i : ix) s.push_back(thr[i]);
      thr.swap(s); }
    // to-do 542: what each through market and leg reads from the game is gathered first; the classes (and the legs) are
    // then priced on several cores when there are some. The three classes never meet (each has its own seats left), and a
    // class's through markets are priced in the same order as before, so the prices are the same on any number of cores
    auto share = [&](int count, const std::function<void(int)>& f) {
        if (pool_ && !par_ && count > 1) {
            par_ = true;
            struct Off { bool& b; ~Off() { b = false; } } off{par_};
            pool_->run(count, f);
        } else for (int i = 0; i < count; i++) f(i);
    };
    struct ThroughIn { std::vector<int> legs; std::vector<Market> mps; std::vector<PairOffer> others; V3 bid{0.0, 0.0, 0.0}; double extra = 0.0; };
    std::vector<ThroughIn> tin(thr.size());
    for (size_t k = 0; k < thr.size(); k++) {
        const ThroughRow& t = thr[k];
        ThroughIn& in = tin[k];
        for (int i = 0; i < t.legs; i++) in.legs.push_back((t.first + i) % nl);
        in.mps = markets_of(t.o, t.d);
        in.others = pair_offers(t.o, t.d, true, rid, -1);
        { auto rc = rival_connections(t.o, t.d, owner); in.others.insert(in.others.end(), rc.begin(), rc.end()); }
        bool any = false;
        for (int c = 0; c < 3; c++) {
            double cap = rem_cap[in.legs[0]][c], mx = caps[in.legs[0]][c];
            for (int L : in.legs) { cap = std::min(cap, rem_cap[L][c]); mx = std::max(mx, caps[L][c]); }
            if (mx > 0) any = true;
        }
        if (any) {
            std::vector<std::string> path;
            for (int L : in.legs) path.push_back(pairs[L].first);
            path.push_back(pairs[in.legs.back()].second);
            in.bid = path_bid_price(owner, path);
        }
        in.extra = t.extra;
    }
    std::vector<V3> trow(thr.size());
    share(3, [&](int c) {
        for (size_t k = 0; k < thr.size(); k++) {
            const ThroughIn& in = tin[k];
            double cap = rem_cap[in.legs[0]][c], mx = caps[in.legs[0]][c], mn = caps[in.legs[0]][c];
            for (int L : in.legs) { cap = std::min(cap, rem_cap[L][c]); mx = std::max(mx, caps[L][c]); mn = std::min(mn, caps[L][c]); }
            if (mx <= 0 || cap <= 0) trow[k][c] = round_price(in.mps[0].Pref[c]);
            else {
                double load = 0.0;
                trow[k][c] = best_price(in.mps, c, cap, in.others, in.extra, in.bid[c], mn, load, false);
                for (int L : in.legs) rem_cap[L][c] = std::max(0.0, rem_cap[L][c] - load);
            }
        }
    });
    FareResult res;
    for (size_t k = 0; k < thr.size(); k++) res.through.emplace_back(thr[k].o + "|" + thr[k].d, trow[k]);
    std::vector<std::vector<PairOffer>> lothers(nl);
    std::vector<std::vector<Market>> lmps(nl);
    for (int L = 0; L < nl; L++) {
        lothers[L] = pair_offers(pairs[L].first, pairs[L].second, true, rid, L);
        { auto rc = rival_connections(pairs[L].first, pairs[L].second, owner); lothers[L].insert(lothers[L].end(), rc.begin(), rc.end()); }
        lmps[L] = markets_of(pairs[L].first, pairs[L].second);
    }
    res.prices.assign(nl, V3{0.0, 0.0, 0.0});
    share(nl * 3, [&](int i) {
        int L = i / 3, c = i % 3;
        const std::vector<Market>& mps = lmps[L];
        if (caps[L][c] <= 0) res.prices[L][c] = round_price(mps[0].Pref[c]);
        else if (rem_cap[L][c] <= 1e-6) res.prices[L][c] = round_price(hi_factor * mps[0].Pref[c]);
        else { double load = 0.0; res.prices[L][c] = best_price(mps, c, rem_cap[L][c], lothers[L], 0.0, 0.0, caps[L][c], load, true); }
    });
    return res;
}

void Game::apply_optimized_prices(const std::string& rid) {
    est_epoch_++;
    FareResult res = optimize_route_all(rid);
    Value& r = at(S("routes"), rid);
    Array prices;
    for (const V3& row : res.prices) prices.push_back(fl3(row));
    put(r, "Prices", Value(std::move(prices)));
    Object thr;
    for (const auto& e : res.through) thr[e.first] = fl3(e.second);
    put(r, "ThroughPrices", Value(std::move(thr)));
    clear_bid_prices();
}

std::vector<ConnMarket> Game::connection_markets(const std::string& p) {
    struct G { std::string o, d; std::vector<std::pair<std::string, double>> hs; };
    std::vector<G> g; std::map<std::pair<std::string, std::string>, size_t> at_;
    for (const auto& ce : airline_connections(p)) {
        size_t bar = ce.first.find('|');
        std::string o = ce.first.substr(0, bar), h = ce.first.substr(bar + 1);
        for (const ConnRow& x : ce.second) {
            auto it = at_.find({o, x.d});
            if (it == at_.end()) { it = at_.emplace(std::make_pair(o, x.d), g.size()).first; g.push_back(G{o, x.d, {}}); }
            g[it->second].hs.emplace_back(h, x.extra);
        }
    }
    std::vector<ConnMarket> out;
    for (const G& x : g) {
        ConnMarket m{x.o, x.d, {}, x.hs[0].second};
        for (const auto& he : x.hs) {
            if (std::find(m.hubs.begin(), m.hubs.end(), he.first) == m.hubs.end()) m.hubs.push_back(he.first);
            m.extra = std::min(m.extra, he.second);
        }
        out.push_back(std::move(m));
    }
    return out;
}

void Game::optimize_connection_prices(const std::string& p, const std::string* rid) {
    route_index();
    index_.frozen++;
    struct Thaw { int& f; ~Thaw() { f--; } } thaw{index_.frozen};
    if (!has(S("players"), p)) return;
    std::vector<ConnMarket> mk = connection_markets(p);
    if (rid) {
        const Value* r = get(S("routes"), *rid);
        std::vector<ConnMarket> keep;
        if (r) {
            std::set<std::pair<std::string, std::string>> prs;
            for (const auto& pr : route_leg_pairs(*r)) prs.insert(pr);
            for (const ThroughRow& t : route_through_markets(*r)) prs.insert({t.o, t.d});
            for (const ConnMarket& m : mk) {
                bool use = prs.count({m.o, m.d}) > 0;
                for (const std::string& h : m.hubs) if (prs.count({m.o, h}) || prs.count({h, m.d})) use = true;
                if (use) keep.push_back(m);
            }
        }
        mk.swap(keep);
    }
    if (mk.empty()) return;
    const Value& pc = cfg("Pricing");
    Date today = cur_date();
    int hm = horizon_months(p);
    std::vector<std::pair<int, int>> months;
    for (int k = 0; k < hm; k++) { int y = today.y, m = today.m; add_months(y, m, k); months.emplace_back(y, m); }
    double sens = cfgd("Demand", "PriceSensitivity");
    std::vector<V3> vcs;
    for (const auto& mm : months) vcs.push_back(variable_costs(mm.first));
    double hi_factor = std::min(num(pc, "MaxFactor"), fare_cap_factor(months[0].first));
    double tcph = connections_cfg().time_cost;
    double min_factor = num(pc, "MinFactor");
    int grid_points = (int)inum(pc, "GridPoints");
    // Each market's inputs are read from the game first, one market after another as before. The search for the best
    // price of each market and class then uses those inputs alone (no look at the game), so the searches are shared out
    // over the pool's threads; every search writes only its own answer, and the answers are used in the markets' order.
    struct Job { bool search; double pref0, my_cap, bid, tc, w_own, kc; std::vector<Group> groups; std::vector<Market> mps; };
    std::vector<Job> jobs(mk.size() * 3);
    for (size_t mi = 0; mi < mk.size(); mi++) {
        const ConnMarket& m = mk[mi];
        double fc = conn_frequency(p, m.o, m.d);
        V3 cap{0.0, 0.0, 0.0};
        for (const std::string& h : m.hubs) {
            V3 c1 = own_pair_capacity(p, m.o, h), c2 = own_pair_capacity(p, h, m.d);
            for (int c = 0; c < 3; c++) cap[c] += std::min(c1[c], c2[c]);
        }
        std::vector<PairOffer> others = pair_offers(m.o, m.d);
        std::vector<V3> hub_bids;
        for (const std::string& h : m.hubs) hub_bids.push_back(path_bid_price(p, {m.o, h, m.d}));
        std::vector<Market> mps;
        for (const auto& mm : months) mps.push_back(market_params(m.o, m.d, mm.first, mm.second));
        double kc = caught(p, fc, others);
        for (int c = 0; c < 3; c++) {
            Job& job = jobs[mi * 3 + c];
            job.pref0 = mps[0].Pref[c]; job.my_cap = cap[c];
            double bid = hub_bids[0][c];
            for (const V3& b : hub_bids) bid = std::min(bid, b[c]);
            job.bid = bid;
            job.tc = tcph * m.extra;
            std::vector<Quad> quads = quads_of(others, c);
            std::vector<MG> og = merge_groups(*this, quads, p, fc);
            job.w_own = own_weight(*this, quads, p, fc);
            job.kc = kc;
            job.search = !(job.my_cap <= 0);
            if (!job.search) continue;
            job.groups.resize(1);
            for (const MG& x : og) job.groups.push_back(x.g);
            job.mps = mps;
        }
    }
    std::vector<double> answer(jobs.size(), 0.0);
    auto search = [&](int ji) {
        const Job& job = jobs[ji];
        const int c = ji % 3;
        if (!job.search) { answer[ji] = round_price(job.pref0); return; }
        std::vector<Group> groups = job.groups;
        auto f = [&](double q) {
            double tot = 0.0;
            for (size_t mm = 0; mm < months.size(); mm++) {
                groups[0] = Group{q + job.tc * job.mps[mm].Pref[c], job.my_cap, job.w_own};
                tot = tot + (q - vcs[mm][c] - job.bid) * share_travellers(job.kc * job.mps[mm].A[c], job.mps[mm].Pref[c], sens, groups)[0];
            }
            return tot;
        };
        double best;
        bool found = maximize_1d(f, min_factor * job.pref0, hi_factor * job.pref0, grid_points, best);
        if (!found && job.bid > 0) { best = hi_factor * job.pref0; found = true; }
        answer[ji] = round_price(found ? best : job.pref0);
    };
    if (pool_ && !par_ && jobs.size() > 3) pool_->run((int)jobs.size(), search);
    else for (size_t ji = 0; ji < jobs.size(); ji++) search((int)ji);
    std::vector<std::pair<std::string, V3>> res;
    for (size_t mi = 0; mi < mk.size(); mi++) res.emplace_back(mk[mi].o + "|" + mk[mi].d, V3{answer[mi * 3], answer[mi * 3 + 1], answer[mi * 3 + 2]});
    Value& pl = at(S("players"), p);
    Object merged;
    if (const Value* cur = get(pl, "ConnectionPrices")) if (cur->type() == Value::Obj) merged = cur->as_object();
    for (const auto& e : res) merged[e.first] = fl3(e.second);
    put(pl, "ConnectionPrices", Value(std::move(merged)));
    clear_bid_prices();
}

void Game::optimize_all_routes(const std::string& p) {
    std::vector<std::string> rids;
    for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) apply_optimized_prices(rid);
    optimize_connection_prices(p);
}

void Game::run_scheduled_optimization(int mi) {
    for (const std::string& p : player_ids()) {
        Value& pl = at(S("players"), p);
        if (active_player_q(p) && num(pl, "OptimizeEvery") > 0 && mi >= num(pl, "NextOptimize")) {
            optimize_all_routes(p);
            const Value& oe = at(at(S("players"), p), "OptimizeEvery");
            put(at(S("players"), p), "NextOptimize", oe.type() == Value::Int ? Value((int64_t)(mi + oe.as_int())) : Value(mi + oe.as_double()));
            log_message(p, player_name(p) + ": scheduled price optimization done.");
        }
    }
}

// ---------------------------------------------------------------- projected monthly profit of a route
void Game::route_seats_type(const Value& r, std::string& typ, V3& seats, int& n) const {
    const std::string rid = gets(r, "Id");
    std::vector<const Value*> acs;
    for (const auto& e : S("aircraft").as_object()) if (str(e.second, "Route") == rid) acs.push_back(&e.second);
    if (!acs.empty()) {
        typ = str(*acs[0], "Type");
        V3 tot{0.0, 0.0, 0.0}; int same = 0;
        for (const Value* a : acs) if (str(*a, "Type") == typ) { V3 s = v3(at(*a, "Seats")); for (int c = 0; c < 3; c++) tot[c] = tot[c] + s[c]; same++; }
        for (int c = 0; c < 3; c++) seats[c] = tot[c] / same;
        n = (int)acs.size();
        return;
    }
    typ = nominal_type(r);
    seats = seats_from_split(typ, at(at(S("players"), str(r, "Owner")), "DefaultSplit"));
    n = 0;
}

std::vector<double> Game::fare_tries() const {
    if (flow_on_q() && gets(config(), "FlowPeriod", "week") == "month") return {0.9, 1.15};
    return {0.8, 0.9, 1.0, 1.15, 1.3};
}

std::vector<V3> Game::demand_fares(const Value& r, const std::string& typ, const V3& seats, int n, const std::map<std::string, int>& others) {
    Date today = cur_date();
    V3 vc = variable_costs(today.y);
    double cap_f = fare_cap_factor(today.y);
    double cyc = leg_frequency(r, typ);
    std::vector<V3> prices;
    for (const auto& pr : route_leg_pairs(r)) {
        const Market& mp = market_params(pr.first, pr.second, today.y, today.m);
        auto oi = others.find(pair_key(pr.first, pr.second));
        double oth = oi == others.end() ? 0.0 : (double)oi->second;
        double k = caught_fraction(cyc * n);
        V3 leg;
        for (int c = 0; c < 3; c++) {
            double dem = k * mp.A[c] / (1.0 + oth), pref = mp.Pref[c], cap = cyc * seats[c];
            leg[c] = (cap > 0 && dem > 0) ? std::min(std::max(pref + vc[c], pref * xlog(dem / cap)), cap_f * pref) : pref;
        }
        prices.push_back(leg);
    }
    return prices;
}

static Value with_prices(const Value& r, const std::vector<V3>& prices) {
    Value out = r;
    Array a;
    for (const V3& row : prices) a.push_back(fl3(row));
    put(out, "Prices", Value(std::move(a)));
    return out;
}

Projection Game::estimate_fares(const Value& r, const std::string& typ, int n, const std::map<std::string, int>& others, const Value* split) {
    // nothing in here changes a route or an aircraft, so the route index is checked once for the whole fare search
    route_index();
    index_.frozen++;
    struct Thaw { int& f; ~Thaw() { f--; } } thaw{index_.frozen};
    V3 seats = seats_from_split(typ, split ? *split : at(at(S("players"), str(r, "Owner")), "DefaultSplit"));
    Date today = cur_date();
    V3 vc = variable_costs(today.y);
    double cap_f = fare_cap_factor(today.y);
    std::vector<Market> mps;
    for (const auto& pr : route_leg_pairs(r)) mps.push_back(market_params(pr.first, pr.second, today.y, today.m));
    struct Cand { bool has; double m; std::vector<V3> prices; };
    std::vector<Cand> cands;
    cands.push_back(Cand{false, 0.0, demand_fares(r, typ, seats, n, others)});
    for (double m : fare_tries()) {
        if (!(m <= cap_f)) continue;
        std::vector<V3> prices;
        for (const Market& mp : mps) prices.push_back(V3{std::max(mp.Pref[0] * m, vc[0]), std::max(mp.Pref[1] * m, vc[1]), std::max(mp.Pref[2] * m, vc[2])});
        cands.push_back(Cand{true, m, std::move(prices)});
    }
    // every try is worked out from the same game; the first one alone (it fills the remembered tables the others read),
    // the rest on the pool's threads when there is one. The best is then picked in the tries' own order, as before.
    // to-do 455 (behind a switch, off unless warm_mode is set): the search starts from the last answer for the same route.
    // 3: the last answer is given while nothing it rests on has changed (the same routes and aircraft assignments, no
    // action done and no price set since, the same month); otherwise the full search. The game stays the same.
    // 2: as 3, and when something has changed only the demand fares and the try that won last time are worked out.
    // 1: always that short search. 4: a check of 3 (the full search every time, compared with the kept answer).
    // A full search is made again in a new month and when the last one is older than warm_days.
    std::string wkey;
    Warm* wm = nullptr;
    if (warm_mode && !par_) {
        wkey = str(r, "Owner") + "|" + typ + "|" + std::to_string(n) + "|" + str(r, "Type") + "|";
        for (const Value& x : at(r, "Airports").as_array()) wkey += x.as_string() + "-";
        for (const char* k : {"Timetable", "Express", "Spacing"}) if (const Value* x = get(r, k)) wkey += "|" + dump(*x);
        wkey += "|" + dump(fl3(seats));
        if (const Value* x = get(r, "Id")) wkey += "|" + dump(*x);
        { uint64_t hsh = 1469598103934665603ull; for (const auto& o : others) { for (char ch : o.first) hsh = (hsh ^ (unsigned char)ch) * 1099511628211ull; hsh = (hsh ^ (uint64_t)(o.second + 7)) * 1099511628211ull; } wkey += "|" + std::to_string(hsh); }
        if (warm_ym_ != today.y * 12 + today.m) { warm_.clear(); warm_ym_ = today.y * 12 + today.m; }   // answers of an earlier month are never reused
        auto it = warm_.find(wkey);
        int dn = (int)days_from_civil(today);
        if (it != warm_.end() && it->second.ym == today.y * 12 + today.m && dn - it->second.full_day <= warm_days && (size_t)it->second.win < cands.size()) {
            wm = &it->second;
            const bool valid = wm->index_key == index_.key && wm->epoch == est_epoch_;
            if (warm_mode == 4) { if (valid) { warm_check_ = true; warm_kept_ = wm->best; warm_kept_day_ = wm->full_day; } wm = nullptr; }      // 4: check only
            else if (warm_mode >= 2 && valid) { warm_reused++; return wm->best; }
            if (warm_mode == 3) wm = nullptr;      // 3: the last answer is kept only while nothing changed; otherwise the full search
        }
    }
    std::vector<Projection> res(cands.size());
    res[0] = project(with_prices(r, cands[0].prices), &n, &typ, true, split);
    if (wm) {
        // the try that won last time against the demand fares
        warm_short++;
        Projection best = res[0]; const Cand* bc = &cands[0];
        if (wm->win > 0) {
            Projection pr = project(with_prices(r, cands[wm->win].prices), &n, &typ, true, split);
            if (pr.profit > best.profit + 1e-6) { best = pr; bc = &cands[wm->win]; }
        }
        best.has_fares = true; best.fares = bc->prices; best.has_factor = bc->has; best.fare_factor = bc->m;
        wm->win = (int)(bc - &cands[0]); wm->best = best; wm->index_key = index_.key; wm->epoch = est_epoch_;
        return best;
    }
    warm_full++;
    if (pool_ && !par_ && cands.size() > 2) {
        par_ = true;
        struct Off { bool& f; ~Off() { f = false; } } off{par_};
        pool_->run((int)cands.size() - 1, [&](int i) { res[i + 1] = project(with_prices(r, cands[i + 1].prices), &n, &typ, true, split); });
    } else {
        for (size_t i = 1; i < cands.size(); i++) res[i] = project(with_prices(r, cands[i].prices), &n, &typ, true, split);
    }
    bool have = false; Projection best; const Cand* bc = nullptr;
    for (size_t i = 0; i < cands.size(); i++) {
        const Projection& pr = res[i];
        if (!have || pr.profit > best.profit + 1e-6) { have = true; best = pr; bc = &cands[i]; }
    }
    best.has_fares = true; best.fares = bc->prices; best.has_factor = bc->has; best.fare_factor = bc->m;
    if (warm_mode == 4 && warm_check_) {
        warm_check_ = false; warm_reused++;
        if (std::fabs(warm_kept_.profit - best.profit) > 1e-6) {
            if (warm_short++ < 8) fprintf(stderr, "kept answer differs on %04d-%02d-%02d (kept %d days before): %s kept %.2f now %.2f\n", today.y, today.m, today.d,
                                         (int)days_from_civil(today) - warm_kept_day_, wkey.c_str(), warm_kept_.profit, best.profit);
        }
    }
    if (warm_mode && !par_) {
        Warm w; w.ym = today.y * 12 + today.m; w.full_day = (int)days_from_civil(today); w.win = (int)(bc - &cands[0]);
        w.best = best; w.index_key = index_.key; w.epoch = est_epoch_;
        warm_[wkey] = std::move(w);
    }
#ifdef ASIM_STATS
    {   // to-do 455, measurement only: how much of yesterday's fare search comes back today, and with the same answer
        struct Seen { int win; double profit; };
        static std::unordered_map<std::string, Seen> today_seen, yesterday;
        static Date day{0, 0, 0};
        static long calls = 0, again_today = 0, seen_yesterday = 0, same_win = 0, near = 0, win_first = 0;
        static FILE* f = fopen(getenv("ASIM_STATS_FILE") ? getenv("ASIM_STATS_FILE") : "search_stats.txt", "w");
        if (!(day.y == today.y && day.m == today.m && day.d == today.d)) {
            if (day.y) fprintf(f, "%04d-%02d-%02d calls %ld unique %zu repeats_today %ld seen_yesterday %ld same_winner %ld profit_within_2pct %ld demand_fares_win %ld\n",
                               day.y, day.m, day.d, calls, today_seen.size(), again_today, seen_yesterday, same_win, near, win_first), fflush(f);
            yesterday.swap(today_seen); today_seen.clear(); day = today;
            calls = again_today = seen_yesterday = same_win = near = win_first = 0;
        }
        std::string key = str(r, "Owner") + "|" + typ + "|" + std::to_string(n) + "|";
        for (const Value& x : at(r, "Airports").as_array()) key += x.as_string() + "-";
        key += "|" + std::to_string(seats[0]) + "," + std::to_string(seats[1]) + "," + std::to_string(seats[2]);
        int win = (int)(bc - &cands[0]);
        calls++;
        if (win == 0) win_first++;
        if (today_seen.count(key)) again_today++;
        else {
            auto y = yesterday.find(key);
            if (y != yesterday.end()) {
                seen_yesterday++;
                if (y->second.win == win) same_win++;
                if (std::fabs(best.profit - y->second.profit) <= 0.02 * std::max(1000.0, std::fabs(y->second.profit))) near++;
            }
            today_seen[key] = Seen{win, best.profit};
        }
    }
#endif
    return best;
}

std::map<std::string, int> Game::pairs_but(const std::string& rid) const {
    std::map<std::string, int> c;
    const Object& routes = S("routes").as_object();
    for (const auto& e : S("aircraft").as_object()) {
        const std::string& ar = str(e.second, "Route");
        if (ar.empty() || ar == rid) continue;
        const Value* r = routes.find(ar);
        if (!r) continue;
        std::set<std::string> keys;
        for (const auto& pr : route_leg_pairs(*r)) keys.insert(pair_key(pr.first, pr.second));
        for (const std::string& k : keys) c[k] += 1;
    }
    return c;
}

Projection Game::project_route(const std::string& rid, const int* n, const std::string* typ, const Value* split) {
    return project(at(S("routes"), rid), n, typ, true, split);
}

Projection Game::project_new_stops(const std::string& p, const std::vector<std::string>& stops, const std::string& typ, int n,
                                   const std::map<std::string, int>& others, const Value* split) {
    Object r;
    r["Id"] = Value("_new"); r["Owner"] = Value(p); r["Name"] = Value("_new"); r["Type"] = Value("Periodic");
    Array s;
    for (const std::string& x : stops) s.push_back(Value(x));
    r["Airports"] = Value(std::move(s)); r["ThroughPrices"] = Value(Object()); r["Spacing"] = Value(true);
    return estimate_fares(Value(std::move(r)), typ, n, others, split);
}

Projection Game::project_route_priced(const std::string& rid, int n, const std::string& typ, const std::map<std::string, int>* others) {
    Value r = at(S("routes"), rid);
    put(r, "ThroughPrices", Value(Object()));
    return estimate_fares(r, typ, n, others ? *others : pairs_but(rid));
}

Projection Game::project_route_optimized(const std::string& rid) {
    FareResult o = optimize_route_all(rid);
    Value r = at(S("routes"), rid);
    Object thr;
    if (const Value* cur = get(r, "ThroughPrices")) if (cur->type() == Value::Obj) thr = cur->as_object();
    for (const auto& e : o.through) thr[e.first] = fl3(e.second);
    Value r2 = with_prices(r, o.prices);
    put(r2, "ThroughPrices", Value(std::move(thr)));
    return project(r2);
}

bool Game::best_count_priced(const std::string& rid, const std::string& typ, int max_n, int& n_out, double& profit) {
    std::map<std::string, int> oth = pairs_but(rid);
    std::string t0; V3 s0; int n0;
    route_seats_type(at(S("routes"), rid), t0, s0, n0);
    bool any = false;
    for (const auto& e : S("aircraft").as_object()) if (str(e.second, "Route") == rid) { any = true; break; }
    bool now = typ == t0 && any;
    bool have = false; int n = 0;
    while (n < max_n) {
        n++;
        double v = project_route_priced(rid, n, typ, &oth).profit;
        if (now) v = std::max(v, project_route(rid, &n).profit);
        if (have && v <= profit) break;
        have = true; n_out = n; profit = v;
    }
    return have;
}

bool Game::connecting_in_estimates_q() const {
    if (!change_planes_q()) return false;
    const Value* c = get(config(), "Connections");
    return c && is_true(get(*c, "InEstimates"));
}

Projection Game::project(const Value& r, const int* n, const std::string* typ, bool connecting, const Value* split) {
    std::vector<V3> rem; double fr = 0.0; std::string t;
    Frozen frozen(*this);       // speed: one check of the route index for the estimate and its connecting part (neither changes a route or an aircraft)
    Projection out = project_core(r, n, typ, split, rem, fr, t);
    if (connecting && fr > 0 && connecting_in_estimates_q() && gets(r, "Type") == "Periodic") add_connecting(r, t, fr, rem, out);
    return out;
}

Projection Game::project_core(const Value& r, const int* n_in, const std::string* typ_in, const Value* split, std::vector<V3>& rem,
                              double& fr, std::string& typ) {
    const std::string rid = gets(r, "Id");
    const std::string owner = str(r, "Owner");
    struct Mix { std::string t; int k; V3 seats; double fl; };
    std::vector<Mix> mix;
    V3 seats; int n_now = 0;
    if (!typ_in) {
        route_seats_type(r, typ, seats, n_now);
        if (split) seats = seats_from_split(typ, *split);
        else if (n_now && (!n_in || *n_in == n_now)) {
            // a mixed fleet counts each aircraft's own type
            std::vector<std::pair<std::string, std::vector<const Value*>>> by;
            for (const auto& e : S("aircraft").as_object()) {
                if (str(e.second, "Route") != rid) continue;
                const std::string& t = str(e.second, "Type");
                auto it = std::find_if(by.begin(), by.end(), [&](const auto& x) { return x.first == t; });
                if (it == by.end()) { by.emplace_back(t, std::vector<const Value*>()); it = by.end() - 1; }
                it->second.push_back(&e.second);
            }
            if (by.size() >= 2)
                for (const auto& e : by) {
                    V3 tot{0.0, 0.0, 0.0};
                    for (const Value* a : e.second) { V3 s = v3(at(*a, "Seats")); for (int c = 0; c < 3; c++) tot[c] = tot[c] + s[c]; }
                    for (int c = 0; c < 3; c++) tot[c] = tot[c] / (double)e.second.size();
                    mix.push_back(Mix{e.first, (int)e.second.size(), tot, 0.0});
                }
        }
    } else {
        typ = *typ_in;
        seats = seats_from_split(typ, split ? *split : at(at(S("players"), owner), "DefaultSplit"));
    }
    int n = n_in ? *n_in : n_now;
    Projection out;
    out.aircraft = n;
    rem.clear(); fr = 0.0;
    if (n <= 0) return out;
    Date today = cur_date();
    int yr = today.y;
    auto pairs = route_leg_pairs(r);
    int nl = (int)pairs.size();
    double f1 = leg_frequency(r, typ);
    fr = n * f1;
    double sh = timetable_share(r, fr);
    fr *= sh;
    double fr0 = 0.0;
    if (!mix.empty()) {
        for (Mix& x : mix) x.fl = leg_frequency(r, x.t);
        for (const Mix& x : mix) fr0 = fr0 + x.k * x.fl;
        sh = timetable_share(r, fr0);
        fr = fr0 * sh;
        for (int c = 0; c < 3; c++) {
            if (fr0 > 0) { double s = 0.0; for (const Mix& x : mix) s = s + x.k * x.fl * x.seats[c]; seats[c] = s / fr0; }
            else seats[c] = 0.0;
        }
    }
    std::vector<V3> caps(nl, V3{fr * seats[0], fr * seats[1], fr * seats[2]});
    rem = caps;
    V3 vc = variable_costs(yr);
    double sens = cfgd("Demand", "PriceSensitivity");
    double tcph = connections_cfg().time_cost;
    // to-do 496: the seats the airline's connecting passengers took on each leg last month are theirs again, with what
    // they paid for that leg
    std::vector<V3> net_ld, net_rv;
    const bool have_net = has(S("routes"), rid) && network_in_estimates_q() && network_load(rid, net_ld, net_rv);
    const bool ov = overflow_q();      // to-do 503
    double rev = 0.0, pax = 0.0;
    if (have_net)
        for (int L = 0; L < nl; L++) for (int c = 0; c < 3; c++) {
            double q = std::min(rem[L][c], net_ld.at(L)[c]);
            if (q > 0) {
                rem[L][c] -= q;
                rev += net_rv.at(L)[c] * q / net_ld.at(L)[c] - vc[c] * q;
                pax += c < 2 ? q : 0.0;
            }
        }
    auto sold = [&](const Market& mp, int c, double price, double cap, const std::vector<PairOffer>& others, double extra, double seats_, bool nonstop) {
        std::vector<Quad> quads = quads_of(others, c);
        std::vector<Group> groups(1);
        std::vector<char> oa_rows;
        std::vector<Group> og = give_way(*this, merge_groups(*this, quads, owner, fr), seats_, &oa_rows);
        groups.insert(groups.end(), og.begin(), og.end());
        double w = own_weight(*this, quads, owner, fr);
        double k = caught(owner, fr, others);
        groups[0] = Group{price + tcph * extra * mp.Pref[c], cap, w};
        return own_load(k * mp.A[c], mp.Pref[c], sens, groups, oa_rows, ov && nonstop);
    };
    {
        Frozen frozen(*this);
        std::vector<ThroughRow> thr = route_through_markets(r);
        { std::vector<double> key;
          for (const ThroughRow& t : thr) key.push_back(-market_params(t.o, t.d, today.y, today.m).Pref[1]);
          std::vector<size_t> ix(thr.size());
          for (size_t i = 0; i < ix.size(); i++) ix[i] = i;
          std::stable_sort(ix.begin(), ix.end(), [&](size_t a, size_t b) { return key[a] < key[b]; });
          std::vector<ThroughRow> s;
          for (size_t i : ix) s.push_back(thr[i]);
          thr.swap(s); }
        for (const ThroughRow& t : thr) {
            std::vector<int> legs;
            for (int i = 0; i < t.legs; i++) legs.push_back((t.first + i) % nl);
            Market mp = market_params(t.o, t.d, today.y, today.m);
            std::vector<PairOffer> others = pair_offers(t.o, t.d, true, rid, -1);
            { auto rc = rival_connections(t.o, t.d, owner); others.insert(others.end(), rc.begin(), rc.end()); }
            V3 tp = through_price(r, t.o, t.d);
            for (int c = 0; c < 3; c++) {
                double cap = rem[legs[0]][c], mn = caps[legs[0]][c];
                for (int L : legs) { cap = std::min(cap, rem[L][c]); mn = std::min(mn, caps[L][c]); }
                if (cap > 0) {
                    double q = std::min(cap, sold(mp, c, tp[c], cap, others, t.extra, mn, false));
                    rev += (tp[c] - vc[c]) * q;
                    pax += c < 2 ? q : 0.0;
                    for (int L : legs) rem[L][c] = std::max(0.0, rem[L][c] - q);
                }
            }
        }
        const Array& prices = at(r, "Prices").as_array();
        for (int L = 0; L < nl; L++) {
            Market mp = market_params(pairs[L].first, pairs[L].second, today.y, today.m);
            std::vector<PairOffer> others = pair_offers(pairs[L].first, pairs[L].second, true, rid, L);
            { auto rc = rival_connections(pairs[L].first, pairs[L].second, owner); others.insert(others.end(), rc.begin(), rc.end()); }
            for (int c = 0; c < 3; c++) {
                if (rem[L][c] > 0) {
                    double price = prices[L].as_array()[c].as_double();
                    double q = std::min(rem[L][c], sold(mp, c, price, rem[L][c], others, 0.0, caps[L][c], true));
                    rev += (price - vc[c]) * q;
                    pax += c < 2 ? q : 0.0;
                    rem[L][c] -= q;
                }
            }
        }
    }
    out.revenue = rev;
    double fixed = cfgd("Aircraft", "MonthlyFixedCostFraction");
    if (!mix.empty()) {
        std::vector<double> dist;
        for (const auto& pr : pairs) dist.push_back(distance(pr.first, pr.second));
        double fly = 0.0, fees = 0.0, own = 0.0;
        for (const Mix& x : mix) {
            double hrs = 0.0;
            for (double d : dist) hrs = hrs + block_hours(x.t, d);
            fly = fly + x.k * x.fl * hrs * hourly_cost(x.t, yr);
            fees = fees + x.k * x.fl * nl * departure_cost(x.t, yr);
            own = own + x.k * aircraft_price(x.t, yr);
        }
        out.flying = sh * fly; out.fees = sh * fees; out.ownership = fixed * own;
    } else {
        double blk = 0.0;
        for (const auto& pr : pairs) blk = blk + block_hours(typ, distance(pr.first, pr.second));
        out.flying = fr * blk * hourly_cost(typ, yr);
        out.fees = fr * nl * departure_cost(typ, yr);
        out.ownership = n * fixed * aircraft_price(typ, yr);
    }
    { double miles = 0.0;      // to-do 469: air mail pay
      for (const auto& pr : pairs) miles = miles + distance(pr.first, pr.second);
      out.mail = mail_pay(fr * miles, yr); }
    out.profit = rev + out.mail - out.flying - out.fees - out.ownership;
    out.passengers = pax;
    return out;
}

// ---------------------------------------------------------------- connecting passengers in route projections
void Game::add_connecting(const Value& r, const std::string& typ, double fr, std::vector<V3>& rem, Projection& out) {
    Frozen frozen(*this);
    const std::string p = str(r, "Owner");
    ConnCfg cc = connections_cfg();
    double turn = cfgd("Aircraft", "TurnaroundHours");
    double mxh = cc.max_journey, mxl = cc.max_legs;
    const std::string rid = gets(r, "Id");
    const Array& s = at(r, "Airports").as_array();
    auto pairs = route_leg_pairs(r);
    int nl = (int)pairs.size();
    const Object& routes = S("routes").as_object();
    // the airline's periodic routes with aircraft, as pieces of connecting trips (cached until routes or aircraft change)
    if (!index_.conn_tables.count(p)) {
        Index::ConnTables ct;
        for (const Value* rp : routes_of(p)) {
            const Value& r2 = *rp;
            if (str(r2, "Type") != "Periodic") continue;
            auto acs = index_.by_route.find(str(r2, "Id"));
            if (acs == index_.by_route.end() || acs->second.empty()) continue;
            const std::string t = acs->second[0];
            double f = (double)acs->second.size() * leg_frequency(r2, t);
            const Array& s2 = at(r2, "Airports").as_array();
            auto prs = route_leg_pairs(r2);
            int nl2 = (int)prs.size();
            for (int k = 0; k < nl2; k++) {
                ct.inbound[prs[k].second].push_back(Index::In{prs[k].first, str(r2, "Id"), k, distance(prs[k].first, prs[k].second), t, f});
                for (const MarketRow& m : route_markets_from(r2, k, &t)) {
                    std::vector<int> legs;
                    for (int i = 0; i < m.legs; i++) legs.push_back((k + i) % nl2);
                    ct.onward[s2[k].as_string()].push_back(Index::On{m.dest, str(r2, "Id"), legs, m.miles, journey_hours(t, m.miles), f});
                }
            }
        }
        for (const auto& he : ct.inbound)
            for (const Index::In& in : he.second)
                if (const std::vector<Index::On>* ons = ct.onward.find(he.first))
                    for (const Index::On& on : *ons) {
                        double m2 = 0.0;
                        for (double x : on.miles) m2 = m2 + x;
                        if (in.rid != on.rid && on.d != in.o && 1 + (double)on.legs.size() <= mxl && circuity_ok(in.o, on.d, in.miles + m2))
                            ct.pairs[{in.o, on.d}].insert({in.rid, on.rid});
                    }
        index_.conn_tables[p] = std::move(ct);
    }
    const Index::ConnTables& ct = index_.conn_tables[p];
    // speed: a city pair is known here by its two airports' numbers, so that asking about it builds no text
    const uint64_t n_ap = airports_.size();
    auto pair_no = [&](const std::string& o, const std::string& d) { const int a = airport_no(o), b = airport_no(d); return a >= 0 && b >= 0 ? (uint64_t)a * n_ap + (uint64_t)b : (uint64_t)airport(o).idx * n_ap + (uint64_t)airport(d).idx; };
    std::unordered_set<uint64_t> served, refused;
    for (const auto& pr : pairs) served.insert(pair_no(pr.first, pr.second));
    for (const ThroughRow& t : route_through_markets(r)) served.insert(pair_no(t.o, t.d));
    auto wait = [&](double f, double& w) {
        if (f * cc.max_connect / (30.4 * 24.0) < 0.999) return false;
        w = std::max(cc.min_connect, 0.5 * 30.4 * 24.0 / f);
        return true;
    };
    struct Opt { double extra; std::vector<int> mine; std::string rid2; std::vector<int> legs2; double m_mine, m_all; std::string o, d; };
    std::unordered_map<uint64_t, Opt> options;
    auto offer = [&](const std::string& o, const std::string& d, double extra, const std::vector<int>& mine, const std::string& rid2,
                     const std::vector<int>& legs2, double m_mine, double m_all) {
        if (o == d) return;
        const uint64_t pn = pair_no(o, d);
        if (served.count(pn)) return;
        // the checks below depend on the pair alone: a pair already taken has passed them, a pair refused stays refused
        auto it = options.find(pn);
        if (it != options.end()) { if (extra < it->second.extra) it->second = Opt{extra, mine, rid2, legs2, m_mine, m_all, o, d}; return; }
        if (refused.count(pn)) return;
        struct Refuse { std::unordered_set<uint64_t>& s; uint64_t k; bool on = true; ~Refuse() { if (on) s.insert(k); } } refuse{refused, pn};
        auto sn = ct.pairs.find({o, d});
        if (sn != ct.pairs.end()) for (const auto& x : sn->second) if (x.first != rid && x.second != rid) return;
        auto pi = index_.pairs.find(o + "|" + d);
        if (pi != index_.pairs.end())
            for (const auto& e : pi->second) { const Value* r2 = routes.find(e.first); if (e.first != rid && r2 && str(*r2, "Owner") == p) return; }
        auto ti = index_.through.find(o + "|" + d);
        if (ti != index_.through.end())
            for (const Through& e : ti->second) { const Value* r2 = routes.find(e.rid); if (e.rid != rid && r2 && str(*r2, "Owner") == p) return; }
        refuse.on = false;
        options.emplace(pn, Opt{extra, mine, rid2, legs2, m_mine, m_all, o, d});
    };
    // this route's leg first (o -> h), then the airline's other routes on from h
    for (int L = 0; L < nl; L++) {
        const std::string& o = pairs[L].first; const std::string& h = pairs[L].second;
        double m1 = distance(o, h);
        double b1 = block_hours(typ, m1);
        if (const std::vector<Index::On>* ons = ct.onward.find(h))
            for (const Index::On& on : *ons) {
                double m2 = 0.0;
                for (double x : on.miles) m2 = m2 + x;
                if (on.rid == rid || 1 + (double)on.legs.size() > mxl || !circuity_ok(o, on.d, m1 + m2)) continue;
                double w;
                if (!wait(on.f, w) || b1 + turn + on.hours + w > mxh) continue;
                offer(o, on.d, std::max(0.0, b1 + turn + on.hours + w - block_hours(typ, distance(o, on.d))), {L}, on.rid, on.legs, m1, m1 + m2);
            }
    }
    // another route's leg first (o -> h), then this route on from h
    double w;
    if (wait(fr, w)) {
        for (int k = 0; k < nl; k++) {
            const std::string& h = s[k].as_string();
            for (const MarketRow& m : route_markets_from(r, k, &typ)) {
                std::vector<int> legs;
                for (int i = 0; i < m.legs; i++) legs.push_back((k + i) % nl);
                double h2 = journey_hours(typ, m.miles);
                double m2 = 0.0;
                for (double x : m.miles) m2 = m2 + x;
                if (const std::vector<Index::In>* ins = ct.inbound.find(h))
                    for (const Index::In& in : *ins) {
                        if (in.rid == rid || 1 + (double)legs.size() > mxl || !circuity_ok(in.o, m.dest, in.miles + m2)) continue;
                        double b1 = block_hours(in.type, in.miles);
                        if (b1 + turn + h2 + w > mxh) continue;
                        offer(in.o, m.dest, std::max(0.0, b1 + turn + h2 + w - block_hours(in.type, distance(in.o, m.dest))), legs, in.rid,
                              {in.leg}, m2, in.miles + m2);
                    }
            }
        }
    }
    if (options.empty()) return;
    Date today = cur_date();
    V3 vc = variable_costs(today.y);
    double sens = cfgd("Demand", "PriceSensitivity");
    double tcph = cc.time_cost;
    std::map<std::string, std::vector<V3>> free;
    double pax = 0.0, rev = 0.0, own = 0.0;
    // the biggest markets first (they take the free seats first)
    struct Ord { double key; const Opt* op; };
    std::vector<Ord> order;
    for (const auto& e : options) order.push_back(Ord{-market_params(e.second.o, e.second.d, today.y, today.m).Pref[1], &e.second});
    std::sort(order.begin(), order.end(), [](const Ord& a, const Ord& b) {       // as before: by market, then by the pair's names
        if (a.key != b.key) return a.key < b.key;
        if (a.op->o != b.op->o) return a.op->o < b.op->o;
        return a.op->d < b.op->d; });
    for (const Ord& oe : order) {
        const Opt& op = *oe.op;
        const std::string& o = op.o; const std::string& d = op.d;
        Market mp = market_params(o, d, today.y, today.m);
        V3 price = connection_price(p, o, d);
        std::vector<PairOffer> offers = pair_offers(o, d);
        if (!free.count(op.rid2)) {
            auto fs = index_.free_seats.find(op.rid2);
            if (fs == index_.free_seats.end()) {
                std::vector<V3> v;
                const Value* r2 = routes.find(op.rid2);
                if (r2 && str(*r2, "Type") == "Periodic") { double f2; std::string t2; project_core(*r2, nullptr, nullptr, nullptr, v, f2, t2); }
                fs = index_.free_seats.emplace(op.rid2, std::move(v)).first;
            }
            free[op.rid2] = fs->second;
        }
        std::vector<V3>& fs = free[op.rid2];
        for (int c = 0; c < 3; c++) {
            double cap = rem[op.mine[0]][c];
            for (int L : op.mine) cap = std::min(cap, rem[L][c]);
            for (int L : op.legs2) if (L < (int)fs.size()) cap = std::min(cap, fs[L][c]);
            if (cap <= 0) continue;
            std::vector<Quad> quads = quads_of(offers, c);
            std::vector<Group> groups(1);
            for (const MG& x : merge_groups(*this, quads, p, fr)) groups.push_back(x.g);
            double wt = own_weight(*this, quads, p, fr);
            groups[0] = Group{price[c] + tcph * op.extra * mp.Pref[c], cap, wt};
            double q = share_travellers(caught(p, fr, offers) * mp.A[c], mp.Pref[c], sens, groups)[0];
            q = std::min(cap, q);
            if (q <= 0) continue;
            for (int L : op.mine) rem[L][c] = std::max(0.0, rem[L][c] - q);
            for (int L : op.legs2) if (L < (int)fs.size()) fs[L][c] = std::max(0.0, fs[L][c] - q);
            double gain = (price[c] - vc[c]) * q;
            rev += gain;
            own += gain * (op.m_all > 0 ? op.m_mine / op.m_all : 1.0);
            pax += c < 2 ? q : 0.0;
        }
    }
    out.connecting = pax;
    out.connecting_revenue = rev;
    out.connecting_own_share = own;
    out.revenue += rev;
    out.profit += rev;
    out.passengers += pax;
}

// ---------------------------------------------------------------- the best type and the best share of aircraft
std::vector<std::string> Game::route_types(const Value& r) const {
    double longest = 0.0;
    for (const auto& pr : route_leg_pairs(r)) longest = std::max(longest, distance(pr.first, pr.second));
    std::vector<std::string> out;
    for (const std::string& t : available_types(cur_date().y)) if (num(aircraft_type(t), "Range") >= longest) out.push_back(t);
    return out;
}

bool Game::can_fly_route(const Value& r, const std::string& t) const {
    double longest = 0.0;
    for (const auto& pr : route_leg_pairs(r)) longest = std::max(longest, distance(pr.first, pr.second));
    return types_.find(t) && num(aircraft_type(t), "Range") >= longest;
}

bool Game::best_type_for_route(const std::string& rid, bool priced, const std::vector<std::string>* among, std::string& typ, double& profit) {
    const Value& r = at(S("routes"), rid);
    std::vector<std::string> ts;
    if (!among) ts = route_types(r);
    else {
        std::set<std::string> uniq(among->begin(), among->end());
        for (const std::string& t : uniq) {
            if (!types_.find(t)) continue;
            bool ok = true;
            for (const auto& pr : route_leg_pairs(r)) if (!(distance(pr.first, pr.second) <= num(aircraft_type(t), "Range"))) ok = false;
            if (ok) ts.push_back(t);
        }
    }
    bool have = false;
    int one = 1;
    for (const std::string& t : ts) {
        double v = priced ? project_route_priced(rid, 1, t).profit : project_route(rid, &one, &t).profit;
        if (!have || v > profit) { have = true; typ = t; profit = v; }
    }
    return have;
}

OMap<Advice> Game::route_aircraft_advice(const std::string& p, int max_n, bool priced, const std::string* only_type) {
    Frozen frozen(*this);       // speed: the advice only estimates; the route index is checked once for all its estimates
    std::vector<std::string> rs;
    for (const Value* r : routes_of(p)) if (str(*r, "Type") == "Periodic") rs.push_back(str(*r, "Id"));
    std::map<std::pair<std::string, int>, double> memo;
    std::set<std::string> owned_set;
    for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) owned_set.insert(str(*a, "Type"));
    std::vector<std::string> owned(owned_set.begin(), owned_set.end());
    struct RT { bool has = false; std::string t; };
    std::map<std::string, RT> rtype; std::set<std::string> empty, other; std::map<std::string, int> now;
    const Object& routes = S("routes").as_object();
    int one_n = 1;
    for (const std::string& rid : rs) {
        const Value& r = *routes.find(rid);
        std::string typ; V3 seats; int n_now;
        route_seats_type(r, typ, seats, n_now);
        bool has = true;
        now[rid] = n_now;
        if (only_type) {
            std::set<std::string> here;
            for (const auto& e : S("aircraft").as_object()) if (str(e.second, "Route") == rid) here.insert(str(e.second, "Type"));
            if (n_now == 0) empty.insert(rid);
            if (n_now && !here.count(*only_type)) { other.insert(rid); has = false; }
            else if (n_now == 0 || here.size() == 1) { if (can_fly_route(r, *only_type)) typ = *only_type; else has = false; }
        } else if (n_now == 0) {
            empty.insert(rid);
            std::vector<std::string> fly;
            for (const std::string& t : owned) if (can_fly_route(r, t)) fly.push_back(t);
            if (!fly.empty()) {
                bool have = false; double best = 0.0;
                for (const std::string& t : fly) {
                    double v = priced ? project_route_priced(rid, 1, t).profit : project_route(rid, &one_n, &t).profit;
                    if (!have || v > best) { have = true; best = v; typ = t; }
                }
            } else { double pv; has = best_type_for_route(rid, priced, nullptr, typ, pv); }
        }
        rtype[rid] = RT{has, has ? typ : ""};
    }
    // the route's estimated profit with n aircraft, worked out on the game g (the game itself or a reader)
    auto work_out = [&](Game& g, const std::string& rid, int n) {
        const RT& rt = rtype.find(rid)->second;
        double v = 0.0;
        if (n > 0) {
            bool emp = empty.count(rid) > 0;
            v = emp && priced ? g.project_route_priced(rid, n, rt.t).profit : g.project_route(rid, &n, emp ? &rt.t : nullptr).profit;
        }
        if (priced && n > 0 && !empty.count(rid)) v = std::max(v, g.project_route_priced(rid, n, rt.t).profit);
        return v;
    };
    auto prof = [&](const std::string& rid, int n) {
        const RT& rt = rtype[rid];
        if (!rt.has) return 0.0;
        auto it = memo.find({rid, n});
        if (it != memo.end()) return it->second;
        double v = work_out(*this, rid, n);
        memo[{rid, n}] = v;
        return v;
    };
    // to-do 542: the estimates the steps below will ask for are worked out ahead, a batch at a time, shared out over the
    // cores (nothing in the game changes meanwhile); the steps then read them as before, so the advice is the same
    Readers readers;
    auto fill = [&](const std::vector<std::pair<std::string, int>>& want) {
        std::vector<std::pair<std::string, int>> keys;
        std::set<std::pair<std::string, int>> seen;
        for (const auto& k : want) if (rtype[k.first].has && !memo.count(k) && seen.insert(k).second) keys.push_back(k);
        if (keys.size() < 2) return;
        std::vector<double> v(keys.size());
        share_out(readers, (int)keys.size(), [&](Game& g, int i) { v[i] = work_out(g, keys[i].first, keys[i].second); });
        for (size_t i = 0; i < keys.size(); i++) memo[keys[i]] = v[i];
    };
    std::map<std::string, int> pool;
    for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) if (!only_type || str(*a, "Type") == *only_type) pool[str(*a, "Type")] += 1;
    std::map<std::string, int> share;
    for (const std::string& rid : rs) share[rid] = 0;
    for (;;) {
        {
            std::vector<std::pair<std::string, int>> want;
            for (const std::string& rid : rs) {
                const RT& rt = rtype[rid];
                int left = rt.has && pool.count(rt.t) ? pool[rt.t] : 0;
                if (!rt.has || left <= 0) continue;
                for (int j = 0; j <= std::min(left, 12); j++) want.push_back({rid, share[rid] + j});
            }
            fill(want);
        }
        bool any = false; double bg = 0.0; std::string brid; int bj = 0;
        for (const std::string& rid : rs) {
            const RT& rt = rtype[rid];
            int left = rt.has && pool.count(rt.t) ? pool[rt.t] : 0;
            if (!rt.has || left <= 0) continue;
            // the most profit per aircraft that the next j aircraft add to the route, and that j
            int s = share[rid];
            bool have = false; double g = 0.0; int jb = 0;
            for (int j = 1; j <= std::min(left, 12); j++) {
                double gj = (prof(rid, s + j) - prof(rid, s)) / j;
                if (!have || gj > g + 1e-9) { have = true; g = gj; jb = j; }
            }
            // max(gains): by gain, then route id, then j
            if (!any || g > bg || (g == bg && (rid > brid || (rid == brid && jb > bj)))) { any = true; bg = g; brid = rid; bj = jb; }
        }
        if (!any || bg <= 0) break;
        share[brid] += bj;
        pool[rtype[brid].t] -= bj;
    }
    {   // the counts the loop below looks at: for each route from 1 aircraft up, until three past the last profitable count
        std::map<std::string, std::pair<int, int>> scan;      // route -> (next count to look at, last profitable count)
        for (const std::string& rid : rs) scan[rid] = {1, 0};
        for (;;) {
            std::vector<std::pair<std::string, int>> want;
            for (auto& e : scan) {
                int& n = e.second.first; int& m = e.second.second;
                while (n <= max_n) {
                    auto it = memo.find({e.first, n});
                    if (!rtype[e.first].has) { n = max_n + 1; break; }
                    if (it == memo.end()) { want.push_back({e.first, n}); break; }
                    if (it->second > 0) m = n;
                    else if (n > m + 3) { n = max_n + 1; break; }
                    n++;
                }
            }
            if (want.empty()) break;
            size_t before = memo.size();
            fill(want);
            if (memo.size() == before) break;      // one route left: the loop below works it out
        }
        std::vector<std::pair<std::string, int>> want;
        for (const std::string& rid : rs) { want.push_back({rid, share[rid] + 1}); want.push_back({rid, share[rid]}); want.push_back({rid, now[rid] + 1}); want.push_back({rid, now[rid]}); }
        fill(want);
    }
    OMap<Advice> out;
    for (const std::string& rid : rs) {
        int m = 0;
        for (int n = 1; n <= max_n; n++) {
            if (prof(rid, n) > 0) m = n;
            else if (n > m + 3) break;
        }
        const RT& rt = rtype[rid];
        Advice a;
        a.best_share = share[rid]; a.most = m; a.has_type = rt.has; a.type = rt.t; a.empty = empty.count(rid) > 0; a.other_type = other.count(rid) > 0;
        a.next_gain = prof(rid, share[rid] + 1) - prof(rid, share[rid]);
        a.add_gain = prof(rid, now[rid] + 1) - prof(rid, now[rid]);
        if (rt.has && !rt.t.empty()) for (const Value* ac : const_cast<const Game*>(this)->aircraft_of(p)) if (str(*ac, "Type") == rt.t) a.owned_of_type++;
        out[rid] = a;
    }
    return out;
}


// ---------------------------------------------------------------- cabin layout studies on 1 January and 1 July (market.py)
static double study_setting(const Value& config, const char* key, double dflt) {
    if (const Value* ms = get(config, "MarketStudy")) if (const Value* v = get(*ms, key)) return v->type() == Value::Bool ? (v->as_bool() ? 1.0 : 0.0) : v->as_double();
    return dflt;
}

bool Game::layout_studies_on(const std::string& p) const {
    const Value* pl = get(S("players"), p);
    const Value* v = pl ? get(*pl, "LayoutStudies") : nullptr;
    if (!v || v->type() == Value::Null) {
        if (const Value* ms = get(config(), "MarketStudy")) if (const Value* x = get(*ms, "LayoutStudies")) return truthy(*x);
        return false;
    }
    return truthy(*v);
}

int Game::auto_layout_studies() {
    std::vector<std::string> ids;
    for (const std::string& p : player_ids()) if (active_player_q(p) && layout_studies_on(p)) ids.push_back(p);
    if (ids.empty()) return 0;
    int done = 0;
    Date today = cur_date();
    double price = (double)py_round_int(study_setting(config(), "DetailedCost", 5000) * price_level(today.y));
    for (const std::string& p : ids) {
        if (cash_available(p) < price) {
            log_message(p, "No cabin layout study this half-year: it costs " + fmt_money(price) + " and " + player_name(p) + " has " +
                           fmt_money(cash_available(p)) + " available.");
            continue;
        }
        // the type of the airline's newest aircraft and its aircraft of that type by route
        std::vector<const Value*> acs = static_cast<const Game*>(this)->aircraft_of(p);
        std::string note, typ;
        std::map<std::string, int> per;                      // sorted by route id, as the sums go
        if (acs.empty()) note = "it has no aircraft";
        else {
            auto key = [](const Value* a) {
                std::array<double, 3> d{0, 0, 0};
                const Value* pu = get(*a, "Purchased");
                if (pu && truthy(*pu)) for (int i = 0; i < 3; i++) d[i] = pu->as_array()[i].as_double();
                return std::make_pair(d, str(*a, "Id"));
            };
            const Value* newest = acs[0];
            for (const Value* a : acs) if (key(a) > key(newest)) newest = a;
            typ = str(*newest, "Type");
            for (const Value* a : acs) {
                const Value* rv = get(*a, "Route");
                if (str(*a, "Type") == typ && rv && rv->type() == Value::Str && !rv->as_string().empty() && has(S("routes"), rv->as_string()))
                    per[rv->as_string()]++;
            }
            if (per.empty()) note = "no " + typ + " of its flies a route";
        }
        if (!note.empty()) { log_message(p, "No cabin layout study this half-year (nothing paid): " + note + "."); continue; }
        auto profit = [&](const Value& sp) {
            double t = 0.0;
            for (const auto& e : per) t = t + project_route(e.first, &e.second, &typ, &sp).profit;
            return t;
        };
        auto split_value = [](int f, int c) { return Value(Array{Value((int64_t)f), Value((int64_t)(100 - f - c)), Value((int64_t)c)}); };
        const int LMAX = 50, STEP = 10, H = STEP / 2;
        std::map<std::pair<int, int>, double> tried;
        auto run = [&](int f, int c) {
            auto it = tried.find({f, c});
            if (it != tried.end()) return it->second;
            double v = profit(split_value(f, c));
            tried[{f, c}] = v;
            return v;
        };
        auto better = [](double v, int f, int c, double bv, int bf, int bc) {      // Python: key (profit, -f, -c), the first of equals
            if (v != bv) return v > bv;
            if (f != bf) return f < bf;
            return c < bc;
        };
        bool first = true; double bv = 0; int f0 = 0, c0 = 0;
        for (int f = 0; f <= LMAX; f += STEP) for (int c = 0; c <= LMAX; c += STEP) {
            double v = run(f, c);
            if (first || better(v, f, c, bv, f0, c0)) { bv = v; f0 = f; c0 = c; first = false; }
        }
        first = true; int f1 = 0, c1 = 0;
        for (int f : {f0 - H, f0, f0 + H}) for (int c : {c0 - H, c0, c0 + H}) {
            if (f < 0 || f > LMAX || c < 0 || c > LMAX) continue;
            double v = run(f, c);
            if (first || better(v, f, c, bv, f1, c1)) { bv = v; f1 = f; c1 = c; first = false; }
        }
        int64_t prof = py_round_int(tried[{f1, c1}]);
        Value best = split_value(f1, c1);
        Value old = at(at(S("players"), p), "DefaultSplit");                       // a copy
        int64_t now = py_round_int(profit(old));
        V3 seats = seats_from_split(typ, best);            // as Python: the searched layout's seats stay in the record
        if (prof <= now) { best = old; prof = now; }
        int nr = (int)per.size();
        std::string s = nr == 1 ? "" : "s";
        adjust_cash(p, -price, "MarketStudy", "Cabin layout study (" + typ + " on " + std::to_string(nr) + " route" + s + ")");
        const Value& cap = at(aircraft_type(typ), "Capacity");
        auto seat_value = [&](double x) { return cap.type() == Value::Int ? Value((int64_t)x) : Value(x); };
        Value& pl = at(S("players"), p);
        pl.as_object()["DefaultSplit"] = best;
        Object rec;
        rec["Type"] = Value(typ);
        Array routes; for (const auto& e : per) routes.push_back(Value(e.first));
        rec["Routes"] = Value(std::move(routes));
        rec["Profit"] = Value(prof);
        rec["Best"] = best;
        rec["Seats"] = Value(Array{seat_value(seats[0]), seat_value(seats[1]), seat_value(seats[2])});
        rec["NowProfit"] = Value(now);
        rec["Date"] = date_value(today.y, today.m, today.d);
        rec["Cost"] = Value(price);
        rec["Was"] = old;
        pl.as_object()["LayoutStudy"] = Value(std::move(rec));
        auto pct = [](const Value& sp) {
            const Array& a = sp.as_array();
            return fmt("%d/%d/%d", (int)a[0].as_double(), (int)a[1].as_double(), (int)a[2].as_double());
        };
        std::string what;
        if (best == old) what = "your default split " + pct(old) + " already earns most; it stays";
        else what = pct(best) + " earns most (" + fmt_money((double)(prof - now)) + " per month more than " + pct(old) +
                    "); it is now your default split for the aircraft you buy. Aircraft already flying keep their cabins";
        log_message(p, "Cabin layout study: for the " + typ + " on " + std::to_string(nr) + " route" + s + ", " + what + ". (Paid " +
                       fmt_money(price) + "; turn these studies off on the Routes page, under Market study.)");
        done++;
    }
    return done;
}

// ---------- build 101: to-dos 496, 499, 500, 502 (pricing.py) ----------
namespace {
std::vector<std::string> bar_split(const std::string& k) {
    std::vector<std::string> out; size_t i = 0;
    for (;;) { size_t j = k.find('|', i); if (j == std::string::npos) { out.push_back(k.substr(i)); break; } out.push_back(k.substr(i, j - i)); i = j + 1; }
    return out;
}
bool starts_c(const std::string& s) { return !s.empty() && s[0] == 'C'; }
const double CONN_ROOM = 1.25, CONN_EXTRA_HOURS = 3.0;
}  // namespace

// pricing._network_rows for last month, made once per month (pricing._net_cache "rows")
void Game::net_rows_fill() {
    int mi = cur_month_index() - 1;
    if (net_cache_.have && net_cache_.mi == mi) return;
    net_cache_.have = true; net_cache_.mi = mi; net_cache_.rows.clear();
    const Value* st = get(S("stats"), std::to_string(mi));
    const Value* all = get(S("economy"), "Demand");
    const Value* dem = truthy(all) ? get(*all, std::to_string(mi)) : nullptr;
    if (!truthy(st)) return;
    for (const auto& e : st->as_object()) {
        std::vector<std::string> s_ = bar_split(e.first);
        const std::string& rt = s_.at(1);
        if (rt == "*" || rt == "FIXED" || rt == "-") continue;
        const Array& v = e.second.as_array();
        auto& x = net_cache_.rows[rt].load.emplace(std::make_pair(s_.at(3), s_.at(4)), std::array<double, 6>{0, 0, 0, 0, 0, 0}).first->second;
        for (int c = 0; c < 3; c++) {
            x[c] += (size_t)(4 + c) < v.size() ? v[4 + c].as_double() : 0.0;
            x[3 + c] += (size_t)(7 + c) < v.size() ? v[7 + c].as_double() : 0.0;
        }
    }
    if (!truthy(dem)) return;        // no demand table (Flow mode): flown, but no split by trip
    for (auto& e : net_cache_.rows) e.second.have_own = true;
    for (const auto& e : dem->as_object()) {
        std::vector<std::string> s_ = bar_split(e.first);
        if (s_.size() < 5 || starts_c(s_[4])) continue;
        auto it = net_cache_.rows.find(s_[1]);
        if (it == net_cache_.rows.end()) continue;
        auto& own = it->second.own;
        std::array<std::string, 3> key{s_[2], s_[3], s_[4]};
        V3* x = nullptr;
        for (auto& o : own) if (o.first == key) { x = &o.second; break; }
        if (!x) { own.emplace_back(key, V3{0.0, 0.0, 0.0}); x = &own.back().second; }
        const Array& row = e.second.as_array();
        for (int c = 0; c < 3; c++) (*x)[c] += row[3 + c].as_double();
    }
}
// to-do 503 (pricing.overflow_q): estimates follow Other Airlines' own rule (GiveWay) and count the travellers its full
// flights turn away (Connections "OverflowInEstimates", on unless false), once the market rule is complete and same-day
// rebooking is on
bool Game::overflow_q() const {
    const Value* cc = get(config(), "Connections"); const Value* v = cc ? get(*cc, "OverflowInEstimates") : nullptr;
    if ((v && v->type() == Value::Bool && !v->as_bool()) || !oa_on_q()) return false;
    const Value* rb = get(cfg("Demand"), "SameDayRebooking");
    if (rb && !truthy(*rb)) return false;
    Date d = cur_date();
    return oa_market_weight(d.y + (d.m - 0.5) / 12.0) >= 1.0;
}
// to-do 496: Connections "NetworkInEstimates", on unless a game's settings say false
bool Game::network_in_estimates_q() const {
    const Value* cc = get(config(), "Connections"); const Value* v = cc ? get(*cc, "NetworkInEstimates") : nullptr;
    return !(v && v->type() == Value::Bool && !v->as_bool());
}
// pricing.network_load: per leg and class the passengers and the revenue that the route's legs carried last month for
// trips other than its own markets; false when it has no such month
bool Game::network_load(const std::string& rid, std::vector<V3>& ld, std::vector<V3>& rv) {
    if (!par_) net_rows_fill();
    const Value* rp = get(S("routes"), rid);
    auto ri = net_cache_.rows.find(rid);
    if (!rp || ri == net_cache_.rows.end()) return false;
    // the game's first month (month 1: every aircraft started at its route's first stop) is not a usual month
    if (cur_month_index() - 1 <= 1) return false;
    const NetRows& rows = ri->second;
    if (!rows.have_own) return false;
    const Value& r = *rp;
    auto pairs = route_leg_pairs(r);
    int nl = (int)pairs.size();
    std::vector<double> miles; for (const auto& pr : pairs) miles.push_back(distance(pr.first, pr.second));
    typedef std::pair<std::string, std::string> PP;
    std::map<PP, std::array<double, 6>> mine;
    auto slot = [&](const PP& k) -> std::array<double, 6>& { return mine.emplace(k, std::array<double, 6>{0, 0, 0, 0, 0, 0}).first->second; };
    const Array& prices = at(r, "Prices").as_array();
    std::vector<ThroughRow> thr; bool have_thr = false;
    for (const auto& oe : rows.own) {
        const std::string& frm = oe.first[0]; const std::string& dest = oe.first[1]; const V3& flew = oe.second;
        if (oe.first[2].empty()) {
            int L = -1;
            for (int i = 0; i < nl; i++) if (pairs[i].first == frm && pairs[i].second == dest) { L = i; break; }
            if (L >= 0) {
                auto& x = slot(PP{frm, dest});
                for (int c = 0; c < 3; c++) { x[c] += flew[c]; x[3 + c] += flew[c] * prices[L].as_array()[c].as_double(); }
            }
        } else {
            if (!have_thr) { thr = route_through_markets(r); have_thr = true; }
            const ThroughRow* t = nullptr;
            for (const ThroughRow& y : thr) if (y.o == frm && y.d == dest) { t = &y; break; }
            if (!t) continue;
            std::vector<int> legs; for (int i = 0; i < t->legs; i++) legs.push_back((t->first + i) % nl);
            V3 tp = through_price(r, frm, dest);
            double tm = 0.0; for (int L : legs) tm = tm + miles[L];
            if (tm == 0.0) tm = 1.0;
            for (int L : legs) {
                auto& x = slot(pairs[L]);
                for (int c = 0; c < 3; c++) { x[c] += flew[c]; x[3 + c] += flew[c] * tp[c] * miles[L] / tm; }
            }
        }
    }
    std::map<PP, int> n_by;
    for (const auto& pr : pairs) n_by[pr]++;
    ld.assign(nl, V3{0.0, 0.0, 0.0}); rv.assign(nl, V3{0.0, 0.0, 0.0});
    const std::array<double, 6> zero{0, 0, 0, 0, 0, 0};
    for (int L = 0; L < nl; L++) {
        auto ti = rows.load.find(pairs[L]); const std::array<double, 6>& tot = ti == rows.load.end() ? zero : ti->second;
        auto mi_ = mine.find(pairs[L]); const std::array<double, 6>& m = mi_ == mine.end() ? zero : mi_->second;
        double nb = (double)n_by[pairs[L]];
        for (int c = 0; c < 3; c++) {
            double q = std::max(0.0, tot[c] - m[c]);
            ld[L][c] = q / nb;
            double avg = tot[c] > 0 ? tot[3 + c] / tot[c] : 0.0;
            rv[L][c] = std::min(std::max(0.0, tot[3 + c] - m[3 + c]), avg * q) / nb;
        }
    }
    return true;
}
// to-do 499 (pricing.rival_connections): the connecting tickets o -> d of airlines other than p, as pair_offers rows,
// from last month's sales (Connections "RivalsInEstimates", on unless false)
std::vector<PairOffer> Game::rival_connections(const std::string& o, const std::string& d, const std::string& p) {
    std::vector<PairOffer> out;
    { const Value* cc = get(config(), "Connections"); const Value* v = cc ? get(*cc, "RivalsInEstimates") : nullptr;
      if ((v && v->type() == Value::Bool && !v->as_bool()) || !change_planes_q()) return out; }
    int mi = cur_month_index() - 1;
    if (!par_ && !(net_cache_.chave && net_cache_.cmi == mi)) {
        // pricing._connection_sales: made once per month: the seats sold and the routes they boarded
        net_cache_.chave = true; net_cache_.cmi = mi; net_cache_.conn.clear();
        const Value* all = get(S("economy"), "Demand");
        const Value* dem = truthy(all) ? get(*all, std::to_string(mi)) : nullptr;
        if (truthy(dem))
            for (const auto& e : dem->as_object()) {
                std::vector<std::string> s_ = bar_split(e.first);
                if (s_.size() < 5 || !starts_c(s_[4])) continue;
                auto& lst = net_cache_.conn[std::make_pair(s_[2], s_[3])];
                ConnSale* x = nullptr;
                for (ConnSale& y : lst) if (y.airline == s_[0]) { x = &y; break; }
                if (!x) { lst.push_back(ConnSale{s_[0], V3{0.0, 0.0, 0.0}, {}}); x = &lst.back(); }
                const Array& row = e.second.as_array();
                for (int c = 0; c < 3; c++) x->sold[c] += row[3 + c].as_double();
                if (std::find(x->rids.begin(), x->rids.end(), s_[1]) == x->rids.end()) x->rids.push_back(s_[1]);
            }
        for (auto& e : net_cache_.conn) {
            std::vector<ConnSale> keep;
            for (const ConnSale& y : e.second) if (y.sold[0] + y.sold[1] + y.sold[2] > 0) keep.push_back(y);
            e.second.swap(keep);
        }
    }
    auto it = net_cache_.conn.find(std::make_pair(o, d));
    if (it == net_cache_.conn.end()) return out;
    Date today = cur_date();
    for (const ConnSale& y : it->second) {
        // departures taken now, not when the month's table was made
        double deps = 0.0; bool any = false;
        for (const std::string& r : y.rids) if (has(S("routes"), r)) { double f = route_frequency(r); deps = any ? std::max(deps, f) : f; any = true; }
        const Value* pl = get(S("players"), y.airline);
        if (y.airline == p || !pl || truthy(get(*pl, "Bankrupt")) || deps <= 0) continue;
        V3 tc = time_cost(o, d, CONN_EXTRA_HOURS, today.y, today.m);
        V3 price = connection_price(y.airline, o, d);
        out.push_back(PairOffer{y.airline, V3{price[0] + tc[0], price[1] + tc[1], price[2] + tc[2]},
                                V3{y.sold[0] * CONN_ROOM, y.sold[1] * CONN_ROOM, y.sold[2] * CONN_ROOM}, deps});
    }
    return out;
}
// to-do 500 (pricing._bid_local): the value of one of airline p's seats a -> b: its legs a -> b at their fares and seats,
// against the other offers with Other Airlines giving way as in a route estimate, and the travellers its departures catch
V3 Game::bid_local(const std::string& p, const std::string& a, const std::string& b) {
    route_index();
    V3 out{0.0, 0.0, 0.0};
    std::vector<std::pair<std::string, int>> own;
    { auto pi = index_.pairs.find(a + "|" + b);
      if (pi != index_.pairs.end()) for (const auto& e : pi->second) { const Value* r = get(S("routes"), e.first); if (r && str(*r, "Owner") == p) own.push_back(e); } }
    if (own.empty()) return out;
    Date today = cur_date();
    const Market mp = market_params(a, b, today.y, today.m);
    double cf = fare_cap_factor(today.y);
    V3 vc = variable_costs(today.y);
    double sens = cfgd("Demand", "PriceSensitivity");
    std::vector<PairOffer> others;
    for (const PairOffer& o : pair_offers(a, b)) if (o.owner != p) others.push_back(o);
    { auto rc = rival_connections(a, b, p); others.insert(others.end(), rc.begin(), rc.end()); }
    double f_own = 0.0; for (const auto& e : own) f_own = f_own + route_frequency(e.first);
    double k = caught(p, f_own, others);
    const bool ov = overflow_q();      // to-do 503
    for (int c = 0; c < 3; c++) {
        double seats = 0.0; for (const auto& e : own) seats = seats + index_.capacity[e.first][e.second][c];
        if (seats <= 0) continue;
        double fs = 0.0;
        for (const auto& e : own)
            fs = fs + index_.capacity[e.first][e.second][c] * std::min(at(at(S("routes"), e.first), "Prices").as_array()[e.second].as_array()[c].as_double(), cf * mp.Pref[c]);
        double fare = fs / seats;
        std::vector<Quad> quads = quads_of(others, c);
        std::vector<Group> groups(1);
        std::vector<char> oa_rows;
        std::vector<Group> og = give_way(*this, merge_groups(*this, quads, p, f_own), seats, &oa_rows);
        groups.insert(groups.end(), og.begin(), og.end());
        double w = own_weight(*this, quads, p, f_own);
        groups[0] = Group{fare, seats, w};
        double dem = own_load(k * mp.A[c], mp.Pref[c], sens, groups, oa_rows, ov);
        out[c] = std::max(0.0, fare - vc[c]) * std::min(1.0, dem / seats);
    }
    return out;
}

}  // namespace asim
