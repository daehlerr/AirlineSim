// AirlineSim C++ engine (to-do 452), step 2. flow.cpp: Flow mode (airlinesim/flow/mode.py, network.py, solve.py).
// The aircraft fly day by day by the game's own rules; a period's passengers (a week or a month) are settled at its end by
// the flow model, from the departures that flew: the period's network, each class's paths and first choices (the weekly
// split or one process, the departure rounds), the damped fixed point with second choices within the round, same-day
// rebooking, and the booking of travellers and fares to the departures. Every sum is added in Python's order.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <functional>
#include <limits>
#include <set>

namespace asim {

static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
static double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static const double TINY = 1e-300;
static const double INF = std::numeric_limits<double>::infinity();

namespace {
using LU = std::vector<std::pair<int, double>>;              // a dict leg -> use, in the order the legs were added
struct FLeg { std::string route; int leg; std::string from, to, owner; double miles; };
struct FOffer {
    int id = 0; std::string owner, kind, route; LU first, later; bool has_pair = false; std::string pair;
    V3 price{}; double extra = 0.0, freq = 0.0; V3 oa_seats{}; double oa_weight = 0.0;
    bool no_same_day = false;     // to-do 507: a connecting offer with no same-day onward flight in the period
};
struct FMarket { std::string o, d; std::vector<FOffer> offers; size_t ndirect = 0; };
using Cell = std::vector<std::pair<int, int>>;               // a departure round's offers: (offer number, departures), sorted
struct Cells { std::vector<std::pair<Cell, double>> cnt; int ndays = 0; };
struct SchedRow { std::string rid; int64_t day; std::string aircraft, type; int leg; double time; };
struct Rec {
    std::vector<std::pair<std::string, std::vector<SchedRow>>> sched;       // per route, in the order the routes first flew
    std::map<std::pair<std::string, int>, V3> seats;
    int days = 0;
};
struct MkOffer { int id; std::string owner, kind; double pi, w4, v5; };
struct CellEnt { int j; double d, w, sp; };
struct Mk {
    std::string o, d; double a, pref, kappa, prefE, sens; std::vector<MkOffer> offers;
    std::map<std::string, double> owner_w; std::vector<std::vector<CellEnt>> cells;
};
struct Path { int m, qi; double uv; std::string owner, kind, route; LU first, later; int pool; double D, W, spill, price, fare; };
struct Net {
    std::vector<Mk> mk; std::vector<Path> P; std::vector<double> C, K, D0; int nlegs = 0, c = 0;
    std::vector<std::vector<CellEnt>> cells;                 // per round: (path, first choices, weight, second-choice share)
};
struct Sol { std::vector<double> X, Phi, Dhat, Sold, E, Load, Asked, Turned, Rebooked; int sweeps = 0; };

double lnmin1(double num, double den) {
    if (den <= 1e-12) return 0.0;
    double v = xlog(std::max(num, TINY)) - xlog(den);
    return v < 0.0 ? v : 0.0;
}

// flow/solve.py solve, spill "rounds": one class's period of flow
Sol solve(const Net& net, bool values, double tol, double theta, int maxit, double open_power) {
    size_t nP = net.P.size(), nL = net.C.size(), nK = net.K.size(), nM = net.mk.size();
    const std::vector<double>& C = net.C; const std::vector<double>& K = net.K; const std::vector<double>& D0 = net.D0;
    // the seat-law groups: one per leg, or one per (leg, market) with seat values
    std::vector<LU> grp(nP); std::vector<int> gleg; std::vector<std::vector<int>> order; bool have_order = false;
    if (!values) {
        for (size_t p = 0; p < nP; p++) grp[p] = net.P[p].first;
        for (size_t l = 0; l < nL; l++) gleg.push_back((int)l);
    } else {
        std::vector<int> ms(nM), rank(nM);
        for (size_t i = 0; i < nM; i++) ms[i] = (int)i;
        std::stable_sort(ms.begin(), ms.end(), [&](int a, int b) { return -net.mk[a].prefE < -net.mk[b].prefE; });
        for (size_t r = 0; r < nM; r++) rank[ms[r]] = (int)r;
        std::map<std::pair<int, int>, int> gid;
        for (size_t p = 0; p < nP; p++)
            for (const auto& lu : net.P[p].first) {
                std::pair<int, int> key(lu.first, rank[net.P[p].m]);
                auto it = gid.find(key);
                if (it == gid.end()) { it = gid.emplace(key, (int)gleg.size()).first; gleg.push_back(lu.first); }
                grp[p].emplace_back(it->second, lu.second);
            }
        order.assign(nL, {});
        for (const auto& e : gid) order[e.first.first].push_back(e.second);
        have_order = true;
    }
    size_t nG = gleg.size();
    std::vector<double> lnphi(nG, 0.0), lnchi(nL, 0.0), lnpsi(nK, 0.0), Dh(D0);
    std::vector<double> Xo, lnPhi(nP, 0.0), X(nP, 0.0), Rg, Ereq, Q, blocked, wopen, sec;
    bool have_xo = false; double last = INF; int it = 0;
    for (it = 1; it <= maxit; it++) {
        Rg.assign(nG, 0.0); Ereq.assign(nL, 0.0); Q.assign(nK, 0.0); blocked.assign(nM, 0.0); wopen.assign(nM, 0.0);
        double big = 1.0;
        for (size_t p = 0; p < nP; p++) {
            const Path& P = net.P[p];
            double s = 0.0;
            for (const auto& gu : grp[p]) s += gu.second * lnphi[gu.first];
            for (const auto& lv : P.later) s += lv.second * lnchi[lv.first];
            int k = P.pool;
            if (k >= 0) s += lnpsi[k];
            lnPhi[p] = s;
            double Phi = xexp(s);
            double d = Dh[p];
            double x = d * Phi;
            X[p] = x;
            if (x > big) big = x;
            for (const auto& gu : grp[p]) Rg[gu.first] += gu.second * d * xexp(s - gu.second * lnphi[gu.first]);
            for (const auto& lv : P.later) Ereq[lv.first] += lv.second * d * xexp(s - lv.second * lnchi[lv.first]);
            if (k >= 0) Q[k] += x / xexp(lnpsi[k]);
            blocked[P.m] += D0[p] * (1.0 - Phi);
            wopen[P.m] += P.W * Phi;
        }
        if (have_xo) {
            double ch = 0.0;
            if (nP) {
                double mx = std::fabs(X[0] - Xo[0]);
                for (size_t p = 1; p < nP; p++) { double v = std::fabs(X[p] - Xo[p]); if (v > mx) mx = v; }
                ch = mx / big;
            }
            if (ch < tol) break;
            theta = ch > last ? std::max(0.05, theta * 0.7) : std::min(0.5, theta * 1.05);
            last = ch;
        }
        Xo = X; have_xo = true;
        for (size_t l = 0; l < nL; l++) lnchi[l] += theta * (lnmin1(C[l], Ereq[l]) - lnchi[l]);
        if (!have_order) {
            for (size_t l = 0; l < nL; l++) lnphi[l] += theta * (lnmin1(std::max(C[l] - Ereq[l], 1e-6 * C[l]), Rg[l]) - lnphi[l]);
        } else {
            for (size_t l = 0; l < nL; l++) {
                double A = std::max(C[l] - std::min(Ereq[l], C[l]), 0.0);
                double above = 0.0;
                for (int g : order[l]) {
                    double r = Rg[g];
                    double got = std::min(std::max(A - above, 1e-9 * C[l]), std::max(r, 1e-12));
                    lnphi[g] = std::min(0.0, xlog(std::max(got, TINY) / std::max(r, 1e-12)));
                    above += r;
                }
            }
        }
        for (size_t k = 0; k < nK; k++) lnpsi[k] += theta * (lnmin1(K[k], Q[k]) - lnpsi[k]);
        // travellers whose offer is full try the other offers of the same departure round
        sec.assign(nP, 0.0);
        for (const auto& row : net.cells) {
            double blk = 0.0, wop = 0.0;
            for (const CellEnt& e : row) {
                double ph = xexp(lnPhi[e.j]);
                blk += e.d * (1.0 - ph);
                wop += e.w * xpow(ph, open_power);
            }
            if (blk <= 0.0 || wop <= TINY) continue;
            double f = blk / wop;
            for (const CellEnt& e : row) sec[e.j] += f * e.w * xpow(xexp(lnPhi[e.j]), open_power) * e.sp;
        }
        for (size_t p = 0; p < nP; p++) Dh[p] += theta * (D0[p] + sec[p] - Dh[p]);
    }
    if (it > maxit) it = maxit;
    Sol sol;
    sol.Sold.assign(nL, 0.0); sol.E.assign(nL, 0.0); sol.Turned.assign(nM, 0.0); sol.Asked.assign(nM, 0.0);
    for (size_t p = 0; p < nP; p++) {
        const Path& P = net.P[p];
        for (const auto& lu : P.first) sol.Sold[lu.first] += lu.second * X[p];
        for (const auto& lv : P.later) sol.E[lv.first] += lv.second * X[p];
        sol.Asked[P.m] += D0[p];
        sol.Turned[P.m] += D0[p] - X[p];
    }
    sol.Load.resize(nL);
    for (size_t l = 0; l < nL; l++) sol.Load[l] = sol.Sold[l] + std::min(sol.E[l], C[l]);
    for (double& t : sol.Turned) t = std::max(0.0, t);
    sol.Phi.resize(nP);
    for (size_t p = 0; p < nP; p++) sol.Phi[p] = xexp(lnPhi[p]);
    sol.X = X; sol.Dhat = Dh; sol.sweeps = it;
    return sol;
}

// flow/mode.py rebook: the travellers each market turned away are offered the seats still free on its nonstop flights
void rebook(const Net& net, Sol& sol) {
    int nl = net.nlegs;
    size_t nP = net.P.size();
    std::vector<double> free(nl);
    for (int l = 0; l < nl; l++) free[l] = std::max(0.0, net.C[l] - sol.Load[l]);
    std::map<int, std::vector<int>> by_m;
    for (size_t p = 0; p < nP; p++) by_m[net.P[p].m].push_back((int)p);
    std::vector<int> ms;
    for (const auto& e : by_m) ms.push_back(e.first);
    std::stable_sort(ms.begin(), ms.end(), [&](int a, int b) {
        return std::make_pair(net.mk[a].o, net.mk[a].d) < std::make_pair(net.mk[b].o, net.mk[b].d); });
    std::vector<double> add(nP, 0.0);
    for (int m : ms) {
        double t = sol.Turned[m];
        if (t <= 1e-9) continue;
        const Mk& mk = net.mk[m];
        double pref = mk.pref, sens = mk.sens;
        double pmin = mk.offers[0].pi;
        for (const MkOffer& o : mk.offers) pmin = std::min(pmin, o.pi);
        const std::vector<int>& ps = by_m[m];
        std::vector<std::pair<int, int>> cand;
        for (int p : ps) {
            const Path& P = net.P[p];
            if (!P.kind.empty() || !P.later.empty() || P.first.size() != 1) continue;
            int l = P.first[0].first;
            if (l < nl && free[l] > 1e-9) cand.emplace_back(p, l);
        }
        if (cand.empty()) continue;
        double num = 0.0, den = 0.0;
        for (int p : ps) {
            double r = net.D0[p] * (1.0 - sol.Phi[p]);
            if (r > 0) {
                num += r * xexp(std::min(50.0, (mk.offers[net.P[p].qi].pi - pmin) / pref));
                den += r;
            }
        }
        if (den <= 0) continue;
        double left = t * xexp(std::min(50.0, pmin / pref)) * num / den;
        std::vector<Group> groups;
        for (const auto& pl : cand) {
            double pi = mk.offers[net.P[pl.first].qi].pi;
            double e = xexp(-std::min(50.0, (pi - pmin) / (sens * pref)));
            groups.push_back(Group{pi, free[pl.second], e > 0 ? net.P[pl.first].W / e : 1.0});
        }
        std::vector<double> got = share_travellers(left, pref, sens, groups);
        for (size_t i = 0; i < cand.size(); i++) {
            double x = got[i];
            if (x <= 1e-9) continue;
            int p = cand[i].first, l = cand[i].second;
            if (free[l] < x) x = free[l];
            if (sol.Turned[m] < x) x = sol.Turned[m];
            add[p] += x;
            free[l] -= x;
            sol.X[p] += x;
            sol.Sold[l] += x;
            sol.Load[l] += x;
            sol.Turned[m] = std::max(0.0, sol.Turned[m] - x);
        }
    }
    sol.Rebooked = add;
}
}  // namespace

// the period's network (flow/network.py build, month_cells, paths) and its booking (flow/mode.py book)
struct FlowWork {
    Game& g;
    int y, m, dim, ndays; double scale;
    std::vector<FLeg> legs; std::vector<V3> cap;
    std::vector<FMarket> markets; std::unordered_map<std::string, size_t> mkt_of;
    OMap<std::vector<std::vector<int>>> pairs;
    std::map<std::pair<std::string, int>, int> lid;
    std::unordered_map<std::string, Cells> cells;

    size_t market(const std::string& o, const std::string& d) {
        std::string k = o + "|" + d;
        auto it = mkt_of.find(k);
        if (it != mkt_of.end()) return it->second;
        mkt_of[k] = markets.size();
        markets.push_back(FMarket{o, d, {}, 0});
        return markets.size() - 1;
    }
    std::vector<int> offer_legs(const FOffer& q) const {
        std::vector<int> ls;
        if (!q.first.empty()) ls.push_back(q.first[0].first);
        for (const auto& lv : q.later) ls.push_back(lv.first);
        return ls;
    }

    void build(const Rec& rec) {
        const Object& routes = g.S("routes").as_object();
        Game::Index& idx = g.index_;
        for (const auto& e : rec.seats) {                    // routes in sorted order, each one's legs in order
            const std::string& rid = e.first.first; int L = e.first.second;
            const Value& r = *routes.find(rid);
            auto prs = g.route_leg_pairs(r);
            const V3& c3 = e.second;
            if (L >= (int)prs.size() || sum3(c3) <= 0) continue;
            lid[{rid, L}] = (int)legs.size();
            legs.push_back(FLeg{rid, L, prs[L].first, prs[L].second, str(r, "Owner"), g.distance(prs[L].first, prs[L].second)});
            cap.push_back(c3);
        }
        for (const std::string& key : idx.pair_order) {
            size_t bar = key.find('|');
            std::string o = key.substr(0, bar), d = key.substr(bar + 1);
            for (const auto& rl : idx.pairs[key]) {
                auto li = lid.find({rl.first, rl.second});
                if (li == lid.end()) continue;
                const Value& r = *routes.find(rl.first);
                FOffer q;
                q.owner = str(r, "Owner"); q.kind = ""; q.route = rl.first; q.first = {{li->second, 1.0}};
                q.price = v3(at(r, "Prices").as_array()[rl.second]); q.extra = 0.0; q.freq = g.route_frequency(rl.first);
                markets[market(o, d)].offers.push_back(std::move(q));
            }
        }
        for (const std::string& key : idx.through_order) {
            size_t bar = key.find('|');
            std::string o = key.substr(0, bar), d = key.substr(bar + 1);
            for (const Game::Through& t : idx.through[key]) {
                bool all = true;
                for (int L : t.legs) if (!lid.count({t.rid, L})) { all = false; break; }
                if (!all) continue;
                const Value& r = *routes.find(t.rid);
                FOffer q;
                q.owner = str(r, "Owner"); q.kind = "T"; q.route = t.rid; q.first = {{lid[{t.rid, t.legs[0]}], 1.0}};
                for (size_t i = 1; i < t.legs.size(); i++) {
                    int l = lid[{t.rid, t.legs[i]}];
                    bool seen = false;
                    for (auto& lv : q.later) if (lv.first == l) seen = true;
                    if (!seen) q.later.emplace_back(l, 1.0);
                }
                q.price = g.through_price(r, o, d); q.extra = t.extra; q.freq = g.route_frequency(t.rid);
                markets[market(o, d)].offers.push_back(std::move(q));
            }
        }
        if (g.change_planes_q()) {
            for (FMarket& mk : markets) mk.ndirect = mk.offers.size();
            std::vector<std::string> players;
            for (const auto& e : g.S("players").as_object()) players.push_back(e.first);
            for (const std::string& p : players) {
                const OMap<std::vector<ConnRow>>& conns = g.airline_connections(p);
                for (const auto& ce : conns) {
                    const std::string& oh = ce.first;
                    size_t bar = oh.find('|');
                    std::string o = oh.substr(0, bar), h = oh.substr(bar + 1);
                    std::vector<std::pair<int, std::set<std::string>>> first_all;
                    auto pi = idx.pairs.find(oh);
                    if (pi != idx.pairs.end())
                        for (const auto& rl : pi->second) {
                            auto li = lid.find({rl.first, rl.second});
                            const Value& r = *routes.find(rl.first);
                            if (li == lid.end() || str(r, "Owner") != p) continue;
                            std::set<std::string> reach;
                            for (const MarketRow& mr : g.route_markets_from(r, rl.second, nullptr)) reach.insert(mr.dest);
                            first_all.emplace_back(li->second, std::move(reach));
                        }
                    if (first_all.empty()) continue;
                    for (const ConnRow& x : ce.second) {
                        const std::string& d = x.d;
                        std::vector<int> first;
                        for (const auto& fr : first_all) if (!fr.second.count(d)) first.push_back(fr.first);
                        if (d == o || first.empty()) continue;
                        double m1 = g.distance(o, h);
                        size_t nevery = 0;
                        std::vector<std::vector<int>> onward;
                        auto mi = mkt_of.find(h + "|" + d);
                        if (mi != mkt_of.end()) {
                            const FMarket& hd = markets[mi->second];
                            for (size_t i = 0; i < hd.ndirect; i++) {
                                const FOffer& q = hd.offers[i];
                                if (q.owner != p) continue;
                                nevery++;
                                std::vector<int> ls = offer_legs(q);
                                bool through_o = false; double m2 = 0.0;
                                if (!ls.empty()) {
                                    if (legs[ls[0]].from == o) through_o = true;
                                    for (int l : ls) { if (legs[l].to == o) through_o = true; m2 = m2 + legs[l].miles; }
                                }
                                if (through_o || !g.circuity_ok(o, d, m1 + m2)) continue;
                                std::vector<int> all;
                                for (const auto& lu : q.first) all.push_back(lu.first);
                                for (const auto& lv : q.later) all.push_back(lv.first);
                                onward.push_back(std::move(all));
                            }
                        }
                        if (onward.empty()) continue;
                        double c1 = 0.0;
                        for (int l : first) c1 = c1 + cap[l][1];
                        FOffer q;
                        for (int l : first) q.first.emplace_back(l, c1 > 0 ? cap[l][1] / c1 : 1.0 / first.size());
                        std::string pk = onward.size() == nevery ? p + "|" + h + "|" + d : p + "|" + h + "|" + d + "|" + o;
                        if (!pairs.has(pk)) pairs[pk] = onward;
                        q.owner = p; q.kind = "C:" + h; q.has_pair = true; q.pair = pk;
                        q.price = g.connection_price(p, o, d); q.extra = x.extra;
                        q.freq = std::min(g.own_pair_frequency(p, o, h), g.own_pair_frequency(p, h, d));
                        markets[market(o, d)].offers.push_back(std::move(q));
                    }
                }
            }
        }
        if (g.oa_on_q()) {
            for (size_t i = 0; i < markets.size(); i++) {
                PairOffer x;
                std::string o = markets[i].o, d = markets[i].d;
                if (!g.oa_offer(o, d, g.pair_offers(o, d, false), y, m, x)) continue;
                FOffer q;
                q.owner = "OA"; q.kind = "OA";
                for (int c = 0; c < 3; c++) q.oa_seats[c] = x.seats[c] * scale;
                q.price = x.prices; q.extra = 0.0; q.freq = x.deps; q.oa_weight = g.frequency_weight(x.deps, x.deps);
                markets[i].offers.push_back(std::move(q));
            }
        }
        int n = 0;
        for (FMarket& mk : markets) for (FOffer& q : mk.offers) q.id = n++;
        std::vector<char> sold = month_cells(rec);
        if (same_day_q()) {
            // to-do 507: a connecting offer with no same-day onward flight in the period is not sold at all
            for (FMarket& mk : markets)
                for (FOffer& q : mk.offers)
                    if (q.has_pair && !sold[q.id]) q.no_same_day = true;
        }
    }
    bool same_day_q() const {
        const Value* cv = get(g.config(), "Connections"); const Value* hv = cv ? get(*cv, "HoldOnwardSeat") : nullptr;
        return g.change_planes_q() && truthy(hv);
    }

    // the departure rounds: per market, and per market and airline, each round's offers and its share of a day's travellers
    struct Rnd { int rnd; std::vector<std::pair<int, int>> cn; };
    struct DayE { int64_t day; std::vector<Rnd> rounds; };
    static void note(OMap<std::vector<DayE>>& inst, const std::string& key, int64_t day, int rnd, int oid, int n) {
        std::vector<DayE>& days = inst[key];
        DayE* de = nullptr;
        for (DayE& x : days) if (x.day == day) { de = &x; break; }
        if (!de) { days.push_back(DayE{day, {}}); de = &days.back(); }
        Rnd* rr = nullptr;
        for (Rnd& x : de->rounds) if (x.rnd == rnd) { rr = &x; break; }
        if (!rr) { de->rounds.push_back(Rnd{rnd, {}}); rr = &de->rounds.back(); }
        for (auto& e : rr->cn) if (e.first == oid) { e.second += n; return; }
        rr->cn.emplace_back(oid, n);
    }
    std::vector<char> month_cells(const Rec& rec) {
        const Object& routes = g.S("routes").as_object();
        // to-do 507: with Connections HoldOnwardSeat a connecting offer is offered on a flight to the hub only when one of
        // its onward flights leaves the hub the same day, at least MinConnectHours after it lands
        bool same_day = !pairs.empty() && same_day_q();
        std::unordered_map<int, std::vector<double>> times;
        std::vector<std::vector<const std::vector<double>*>> onward_times;
        std::map<std::pair<std::string, int>, double> blk_cache;
        double minc = g.connections_cfg().min_connect / 24.0;
        if (same_day) {
            for (const auto& e : rec.sched)
                for (const SchedRow& x : e.second) {
                    auto li = lid.find({x.rid, x.leg});
                    if (li != lid.end()) times[li->second].push_back(x.time);
                }
            for (auto& e : times) std::sort(e.second.begin(), e.second.end());
            for (const FMarket& mk : markets)
                for (const FOffer& q : mk.offers) {
                    if ((int)onward_times.size() <= q.id) onward_times.resize(q.id + 1);
                    if (!q.has_pair) continue;
                    for (const auto& off : *pairs.find(q.pair)) {
                        if (off.empty()) continue;
                        auto ti = times.find(off[0]);
                        if (ti != times.end() && !ti->second.empty()) onward_times[q.id].push_back(&ti->second);
                    }
                }
        }
        auto connects = [&](int qid, int l, const std::string& typ, int64_t day, double t) {
            auto bk = std::make_pair(typ, l);
            auto bi = blk_cache.find(bk);
            if (bi == blk_cache.end()) bi = blk_cache.emplace(bk, g.block_hours(typ, legs[l].miles) / 24.0).first;
            double arr = t + bi->second;
            double ready = arr + minc - 1e-9;
            for (const std::vector<double>* v : onward_times[qid]) {
                auto it = std::lower_bound(v->begin(), v->end(), ready);
                if (it != v->end() && *it < (double)(day + 1)) return true;
            }
            return false;
        };
        size_t noffers = 0;
        for (const FMarket& mk : markets) noffers += mk.offers.size();
        std::vector<char> sold(noffers, 0);
        std::unordered_map<std::string, int> look;
        std::vector<std::string> owner_of;
        for (const FMarket& mk : markets)
            for (const FOffer& q : mk.offers) {
                owner_of.push_back(q.owner);
                if (q.kind.empty() || q.kind == "T") { for (const auto& lu : q.first) look["R|" + q.route + "|" + std::to_string(lu.first) + "|" + mk.d] = q.id; }
                else if (q.kind.compare(0, 2, "C:") == 0) { for (const auto& lu : q.first) look["C|" + q.owner + "|" + std::to_string(lu.first) + "|" + mk.d] = q.id; }
            }
        std::vector<const SchedRow*> deps;
        for (const auto& e : rec.sched) for (const SchedRow& x : e.second) deps.push_back(&x);
        std::stable_sort(deps.begin(), deps.end(), [](const SchedRow* a, const SchedRow* b) {
            return a->day != b->day ? a->day < b->day : a->time < b->time; });
        std::map<std::pair<int64_t, std::string>, int> seen;
        OMap<std::vector<DayE>> inst;
        std::unordered_map<std::string, std::vector<std::string>> reach_cache, conn_cache;
        bool change = g.change_planes_q();
        for (const SchedRow* x : deps) {
            int rnd = ++seen[{x->day, x->aircraft}];
            const Value& r = *routes.find(x->rid);
            const Array& stops = at(r, "Airports").as_array();
            const std::string& o = stops[x->leg].as_string();
            const std::string& h = stops[(x->leg + 1) % stops.size()].as_string();
            auto li = lid.find({x->rid, x->leg});
            if (li == lid.end()) continue;
            int l = li->second;
            std::string ls = std::to_string(l);
            std::string rk = x->rid + "|" + std::to_string(x->leg) + "|" + x->type;
            auto rc = reach_cache.find(rk);
            if (rc == reach_cache.end()) {
                std::vector<std::string> v;
                for (const MarketRow& mr : g.route_markets_from(r, x->leg, &x->type)) v.push_back(mr.dest);
                rc = reach_cache.emplace(rk, std::move(v)).first;
            }
            std::set<std::string> dests;
            for (const std::string& dd : rc->second) {
                dests.insert(dd);
                auto q = look.find("R|" + x->rid + "|" + ls + "|" + dd);
                if (q != look.end()) note(inst, o + "|" + dd, x->day, rnd, q->second, 1);
            }
            if (change) {
                const std::string& owner = str(r, "Owner");
                std::string key = owner + "|" + o + "|" + h;
                auto cc = conn_cache.find(key);
                if (cc == conn_cache.end()) {
                    std::vector<std::string> v;
                    if (const std::vector<ConnRow>* rows = g.airline_connections(owner).find(o + "|" + h)) for (const ConnRow& cr : *rows) v.push_back(cr.d);
                    cc = conn_cache.emplace(key, std::move(v)).first;
                }
                for (const std::string& dd : cc->second) {
                    if (dests.count(dd)) continue;
                    auto q = look.find("C|" + owner + "|" + ls + "|" + dd);
                    if (q != look.end() && (!same_day || connects(q->second, l, x->type, x->day, x->time))) note(inst, o + "|" + dd, x->day, rnd, q->second, 1);
                }
            }
        }
        for (const auto& e : inst)
            for (const DayE& de : e.second)
                for (const Rnd& rr : de.rounds)
                    for (const auto& on : rr.cn) sold[on.first] = 1;
        OMap<std::vector<DayE>> own;
        for (const auto& e : inst)
            for (const DayE& de : e.second)
                for (const Rnd& rr : de.rounds)
                    for (const auto& on : rr.cn) note(own, e.first + "|" + owner_of[on.first], de.day, rr.rnd, on.first, on.second);
        for (const OMap<std::vector<DayE>>* part : {&inst, &own})
            for (const auto& e : *part) {
                std::vector<const DayE*> days;
                for (const DayE& de : e.second) days.push_back(&de);
                std::stable_sort(days.begin(), days.end(), [](const DayE* a, const DayE* b) { return a->day < b->day; });
                Cells out; out.ndays = ndays;
                std::map<Cell, size_t> at_;
                for (size_t i = 0; i < days.size(); i++) {
                    int64_t day = days[i]->day;
                    int64_t gap = i > 0 ? day - days[i - 1]->day : day + ndays - days.back()->day;
                    double wt = g.wait_weights((double)gap);
                    int64_t nday = 0;
                    for (const Rnd& rr : days[i]->rounds) for (const auto& on : rr.cn) nday += on.second;
                    for (const Rnd& rr : days[i]->rounds) {
                        int64_t s = 0;
                        for (const auto& on : rr.cn) s += on.second;
                        Cell cell = rr.cn;
                        std::sort(cell.begin(), cell.end());
                        double v = wt * (double)s / (double)nday;
                        auto it = at_.find(cell);
                        if (it == at_.end()) { at_[cell] = out.cnt.size(); out.cnt.emplace_back(cell, 0.0 + v); }
                        else out.cnt[it->second].second += v;
                    }
                }
                cells[e.first] = std::move(out);
            }
        return sold;
    }

    bool seats_q(const FOffer& q, int c) const {
        if (!q.first.empty()) {
            bool none = true;
            for (const auto& lu : q.first) if (!(cap[lu.first][c] <= 0)) none = false;
            if (none) return false;
        }
        for (const auto& lv : q.later) if (cap[lv.first][c] <= 0) return false;
        if (q.has_pair) {
            for (const auto& off : *pairs.find(q.pair)) {
                bool all = true;
                for (int l : off) if (!(cap[l][c] > 0)) all = false;
                if (all) return true;
            }
            return false;
        }
        return true;
    }

    // one class's paths and first-choice demand
    Net paths(int c, const std::function<bool(const FOffer&, const std::string&, const std::string&, int)>* drop) {
        double sens = g.cfgd("Demand", "PriceSensitivity");
        double tcost = g.connections_cfg().time_cost;
        double capf = g.fare_cap_factor(y);
        double expo = getd(g.cfg("Demand"), "FrequencyExponent", 1.3);
        Net net;
        OMap<int> pool_id; std::vector<double> extra_cap;
        int nl = (int)cap.size();
        for (const FMarket& fm : markets) {
            const Market& mp = g.market_params(fm.o, fm.d, y, m);
            double a = mp.A[c] * scale, pref = mp.Pref[c];
            if (a <= 0 || pref <= 0) continue;
            std::vector<const FOffer*> lst;
            for (const FOffer& q : fm.offers) {
                if (drop && (*drop)(q, fm.o, fm.d, c)) continue;
                lst.push_back(&q);
            }
            if (drop && lst.empty()) continue;
            { std::vector<const FOffer*> keep;
              for (const FOffer* q : lst) if (q->kind == "OA" || (seats_q(*q, c) && !q->no_same_day)) keep.push_back(q);
              lst.swap(keep); }
            if (lst.empty()) continue;
            std::vector<double> perc;
            for (const FOffer* q : lst) {
                double price = q->kind == "OA" ? q->price[c] : std::min(q->price[c], capf * pref);
                perc.push_back(price + tcost * pref * q->extra);
            }
            double pmin = perc[0];
            for (double v : perc) pmin = std::min(pmin, v);
            OMap<double> ftot;
            for (const FOffer* q : lst) if (q->kind != "OA") { double cur = ftot.has(q->owner) ? *ftot.find(q->owner) : 0.0; ftot[q->owner] = cur + q->freq; }
            double fsum = 0.0;
            for (const auto& e : ftot) fsum = fsum + e.second;
            double kappa = g.caught_fraction(fsum);
            double q0 = kappa * a * xexp(-pmin / pref);
            std::vector<double> W;
            for (size_t i = 0; i < lst.size(); i++) {
                const FOffer* q = lst[i];
                double e = xexp(-std::min(50.0, (perc[i] - pmin) / (sens * pref)));
                double w;
                if (q->kind == "OA") w = q->oa_weight;
                else {
                    double F = std::max(1.0, *ftot.find(q->owner));
                    w = std::max(q->freq, 1e-9) * xpow(std::max(F, q->freq), expo - 1.0);
                }
                W.push_back(w * e);
            }
            double tw = 0.0;
            for (double v : W) tw = tw + v;
            int mno = (int)net.mk.size();
            Mk mk;
            mk.o = fm.o; mk.d = fm.d; mk.a = a; mk.pref = pref; mk.kappa = kappa; mk.prefE = mp.Pref[1]; mk.sens = sens;
            for (size_t i = 0; i < lst.size(); i++) {
                const FOffer* q = lst[i];
                bool oa = q->kind == "OA";
                mk.offers.push_back(MkOffer{q->id, q->owner, q->kind, perc[i],
                                            oa ? q->oa_weight : xpow(std::max(1.0, *ftot.find(q->owner)), expo),
                                            oa ? q->oa_seats[c] : std::max(1.0, *ftot.find(q->owner))});
            }
            net.mk.push_back(std::move(mk));
            for (size_t qi = 0; qi < lst.size(); qi++) {
                const FOffer* q = lst[qi];
                double pi = perc[qi], wk = W[qi];
                LU first = q->first; int pool = -1;
                if (q->kind == "OA") {
                    if (q->oa_seats[c] <= 0) continue;
                    first = {{nl + (int)extra_cap.size(), 1.0}};
                    extra_cap.push_back(q->oa_seats[c]);
                }
                std::vector<std::pair<LU, double>> onward;
                if (q->has_pair) {
                    const std::vector<std::vector<int>>& offs = *pairs.find(q->pair);
                    if (!pool_id.has(q->pair)) {
                        pool_id[q->pair] = (int)net.K.size();
                        double tot = 0.0;
                        for (const auto& off : offs) {
                            double mn = cap[off[0]][c];
                            for (int l : off) mn = std::min(mn, cap[l][c]);
                            tot = tot + mn;
                        }
                        net.K.push_back(tot);
                    }
                    pool = *pool_id.find(q->pair);
                    std::vector<double> wo;
                    for (const auto& off : offs) {
                        double mn = cap[off[0]][1];
                        for (int l : off) mn = std::min(mn, cap[l][1]);
                        wo.push_back(mn);
                    }
                    double to = 0.0;
                    for (double v : wo) to = to + v;
                    for (size_t i = 0; i < offs.size(); i++) {
                        LU lat;
                        for (int l : offs[i]) { bool seen = false; for (auto& e : lat) if (e.first == l) seen = true; if (!seen) lat.emplace_back(l, 1.0); }
                        onward.emplace_back(std::move(lat), to > 0 ? wo[i] / to : 1.0 / offs.size());
                    }
                } else onward.emplace_back(q->later, 1.0);
                std::vector<std::pair<int, double>> firsts;          // (-1: every first leg together)
                if (first.size() > 1) firsts = first; else firsts = {{-1, 1.0}};
                for (const auto& lu : firsts)
                    for (const auto& on : onward) {
                        double u = lu.second, v = on.second;
                        if (u * v <= 0) continue;
                        Path P;
                        P.m = mno; P.qi = (int)qi; P.uv = u * v; P.owner = q->owner; P.kind = q->kind; P.route = q->route;
                        P.first = lu.first < 0 ? first : LU{{lu.first, 1.0}};
                        P.later = on.first; P.pool = pool;
                        P.D = q0 * wk * u * v / tw; P.W = wk * u * v;
                        P.spill = xexp(-std::min(50.0, (pi - pmin) / pref)); P.price = q->price[c];
                        P.fare = q->kind == "OA" ? q->price[c] : std::min(q->price[c], capf * pref);
                        net.P.push_back(std::move(P));
                    }
            }
        }
        for (const V3& x : cap) net.C.push_back(x[c]);
        for (double v : extra_cap) net.C.push_back(v);
        net.nlegs = nl; net.c = c;
        for (const Path& P : net.P) net.D0.push_back(P.D);
        const Value* ws = get(g.config(), "WeeklySplit");
        if (!ws || truthy(*ws)) split_demand(net); else round_demand(net);
        return net;
    }

    void set_demand(Net& net, const std::map<int, std::vector<double>>& Dq) {
        for (size_t i = 0; i < net.P.size(); i++) {
            const Path& P = net.P[i];
            auto it = Dq.find(P.m);
            if (it != Dq.end()) net.D0[i] = it->second[P.qi] * P.uv;
        }
        std::map<std::pair<int, int>, std::vector<int>> of;
        for (size_t i = 0; i < net.P.size(); i++) of[{net.P[i].m, net.P[i].qi}].push_back((int)i);
        for (size_t m_ = 0; m_ < net.mk.size(); m_++) {
            for (const auto& cell : net.mk[m_].cells) {
                std::vector<CellEnt> row;
                for (const CellEnt& e : cell) {
                    auto it = of.find({(int)m_, e.j});
                    if (it == of.end()) continue;
                    for (int i : it->second) { double u = net.P[i].uv; row.push_back(CellEnt{i, e.d * u, e.w * u, e.sp}); }
                }
                if (!row.empty()) net.cells.push_back(std::move(row));
            }
            net.mk[m_].cells.clear();
        }
    }

    // weekly split off: every airline's offers and Other Airlines share each round's travellers (one process)
    void round_demand(Net& net) {
        std::map<int, std::vector<double>> Dq;
        for (size_t m_ = 0; m_ < net.mk.size(); m_++) {
            Mk& mkt = net.mk[m_];
            auto ci = cells.find(mkt.o + "|" + mkt.d);
            if (ci == cells.end()) continue;
            const Cells& x = ci->second;
            const std::vector<MkOffer>& offers = mkt.offers;
            std::map<int, int> byid;
            std::vector<int> oa;
            for (size_t j = 0; j < offers.size(); j++) { byid[offers[j].id] = (int)j; if (offers[j].kind == "OA") oa.push_back((int)j); }
            double pref = mkt.pref, sens = mkt.sens;
            std::vector<double> tot(offers.size(), 0.0);
            for (const auto& cs : x.cnt) {
                std::vector<std::pair<int, int>> js;
                for (const auto& on : cs.first) { auto b = byid.find(on.first); if (b != byid.end()) js.emplace_back(b->second, on.second); }
                if (js.empty()) continue;
                std::map<std::string, int> nown;
                for (const auto& jn : js) nown[offers[jn.first].owner] += jn.second;
                std::vector<std::pair<int, double>> members;
                for (const auto& jn : js) members.emplace_back(jn.first, (double)jn.second / (double)nown[offers[jn.first].owner] * offers[jn.first].w4);
                for (int j : oa) members.emplace_back(j, offers[j].w4);
                double pmin = offers[members[0].first].pi;
                for (const auto& mb : members) pmin = std::min(pmin, offers[mb.first].pi);
                std::vector<std::pair<int, double>> ws;
                for (const auto& mb : members) ws.emplace_back(mb.first, mb.second * xexp(-std::min(50.0, (offers[mb.first].pi - pmin) / (sens * pref))));
                double tw = 0.0;
                for (const auto& w : ws) tw = tw + w.second;
                double q0 = mkt.kappa * mkt.a * cs.second / x.ndays * xexp(-pmin / pref);
                std::vector<CellEnt> ents;
                for (const auto& w : ws) {
                    tot[w.first] += q0 * w.second / tw;
                    ents.push_back(CellEnt{w.first, q0 * w.second / tw, w.second, xexp(-std::min(50.0, (offers[w.first].pi - pmin) / pref))});
                }
                if (!ents.empty()) mkt.cells.push_back(std::move(ents));
            }
            Dq[(int)m_] = tot;
        }
        set_demand(net, Dq);
    }

    // the weekly split, then the departure rounds within each airline
    void split_demand(Net& net) {
        std::map<int, std::vector<double>> Dq;
        for (size_t m_ = 0; m_ < net.mk.size(); m_++) {
            Mk& mkt = net.mk[m_];
            const std::vector<MkOffer>& offers = mkt.offers;
            double pref = mkt.pref, sens = mkt.sens, a = mkt.a;
            double pmin = offers[0].pi;
            for (const MkOffer& o : offers) pmin = std::min(pmin, o.pi);
            std::map<std::string, double> P, F, wbase, w;        // by owner, in sorted order
            for (const MkOffer& o : offers) {
                if (o.kind == "OA") continue;
                if (!P.count(o.owner)) { P[o.owner] = o.pi; F[o.owner] = o.v5; wbase[o.owner] = o.w4; }
                else { P[o.owner] = std::min(P[o.owner], o.pi); F[o.owner] = std::max(F[o.owner], o.v5); wbase[o.owner] = std::max(wbase[o.owner], o.w4); }
            }
            double tw = 0.0;
            for (const auto& e : wbase) { w[e.first] = e.second * xexp(-std::min(50.0, (P[e.first] - pmin) / (sens * pref))); tw = tw + w[e.first]; }
            mkt.owner_w = w;
            std::vector<double> tot(offers.size(), 0.0);
            double keep = 1.0;
            double q0 = a * xexp(-pmin / pref);
            for (size_t j = 0; j < offers.size(); j++) {
                const MkOffer& o = offers[j];
                if (o.kind != "OA") continue;
                double w_oa = o.w4 * xexp(-std::min(50.0, (o.pi - pmin) / (sens * pref)));
                double s_oa = w_oa / (tw + w_oa);
                if (q0 > 0 && s_oa * q0 > o.v5) s_oa = o.v5 / q0;
                keep = 1.0 - s_oa;
                tot[j] = s_oa * q0 * mkt.kappa;
            }
            for (const auto& oe : w) {
                const std::string& q = oe.first;
                double T = tw > 0 ? keep * w[q] / tw * q0 * g.caught_fraction(F[q]) : 0.0;
                std::vector<int> mine;
                for (size_t j = 0; j < offers.size(); j++) if (offers[j].owner == q) mine.push_back((int)j);
                auto ci = cells.find(mkt.o + "|" + mkt.d + "|" + q);
                if (ci == cells.end()) {
                    std::vector<std::pair<int, double>> ws;
                    for (int j : mine) ws.emplace_back(j, xexp(-std::min(50.0, (offers[j].pi - P[q]) / (sens * pref))));
                    double tws = 0.0;
                    for (const auto& v : ws) tws = tws + v.second;
                    std::vector<CellEnt> ents;
                    for (const auto& v : ws) {
                        tot[v.first] += T * v.second / tws;
                        ents.push_back(CellEnt{v.first, T * v.second / tws, v.second, xexp(-std::min(50.0, (offers[v.first].pi - P[q]) / pref))});
                    }
                    if (!ents.empty()) mkt.cells.push_back(std::move(ents));
                    continue;
                }
                const Cells& x = ci->second;
                std::map<int, int> byid;
                for (int j : mine) byid[offers[j].id] = j;
                for (const auto& cs : x.cnt) {
                    std::vector<std::pair<int, int>> js;
                    for (const auto& on : cs.first) { auto b = byid.find(on.first); if (b != byid.end()) js.emplace_back(b->second, on.second); }
                    if (js.empty()) continue;
                    double pm = offers[js[0].first].pi;
                    for (const auto& jn : js) pm = std::min(pm, offers[jn.first].pi);
                    std::vector<std::pair<int, double>> ws;
                    for (const auto& jn : js) ws.emplace_back(jn.first, jn.second * xexp(-std::min(50.0, (offers[jn.first].pi - pm) / (sens * pref))));
                    double tws = 0.0;
                    for (const auto& v : ws) tws = tws + v.second;
                    double qc = T * cs.second / x.ndays * xexp(-(pm - P[q]) / pref);
                    std::vector<CellEnt> ents;
                    for (const auto& v : ws) {
                        tot[v.first] += qc * v.second / tws;
                        ents.push_back(CellEnt{v.first, qc * v.second / tws, v.second, xexp(-std::min(50.0, (offers[v.first].pi - pm) / pref))});
                    }
                    if (!ents.empty()) mkt.cells.push_back(std::move(ents));
                }
            }
            Dq[(int)m_] = tot;
        }
        set_demand(net, Dq);
    }

    // each path's travellers and fares onto the legs it rides, then onto the legs' departures
    void book(const std::vector<Net>& nets, const std::vector<Sol>& sols,
              const std::map<std::pair<std::string, int>, std::vector<const FlowDep*>>& by_leg, int mi) {
        V3 vc = g.variable_costs(y);
        size_t nl = legs.size();
        std::vector<V3> rev(nl, V3{0, 0, 0}), hand(nl, V3{0, 0, 0}), xfer(nl, V3{0, 0, 0}), load(nl, V3{0, 0, 0});
        for (int c = 0; c < 3; c++) {
            const Net& net = nets[c]; const Sol& sol = sols[c];
            std::vector<double> fit(nl);
            for (size_t l = 0; l < nl; l++) fit[l] = sol.Load[l] > net.C[l] ? std::min(1.0, net.C[l] / sol.Load[l]) : 1.0;
            struct Row { std::string owner, route, o, dd, kind; double want, flew, noseat; };
            std::vector<Row> rows; std::unordered_map<std::string, size_t> row_of;
            for (size_t i = 0; i < net.P.size(); i++) {
                const Path& P = net.P[i];
                double x = sol.X[i];
                std::vector<int> ls;
                for (const auto& lu : P.first) ls.push_back(lu.first);
                for (const auto& lv : P.later) ls.push_back(lv.first);
                if (P.kind != "OA" && x > 0) {
                    double mn = fit[ls[0]];
                    for (int l : ls) mn = std::min(mn, fit[l]);
                    x *= mn;
                    for (const auto& lu : P.first) load[lu.first][c] += lu.second * x;
                    for (const auto& lv : P.later) load[lv.first][c] += lv.second * x;
                }
                const Mk& mk = net.mk[P.m];
                if (P.kind == "OA") { if (x > 0) g.oa_record(mi, mk.o, mk.d, c, x); continue; }
                if (x > 0) {
                    double tot = 0.0;
                    for (int l : ls) tot = tot + legs[l].miles;
                    if (tot == 0.0) tot = 1.0;
                    for (int l : ls) rev[l][c] += P.fare * x * legs[l].miles / tot;
                    hand[ls[0]][c] += vc[c] * x;
                    if (P.kind.compare(0, 2, "C:") == 0) for (const auto& lv : P.later) xfer[lv.first][c] += x;
                }
                const FLeg& first = legs[ls[0]];
                std::string key = first.owner + "|" + first.route + "|" + mk.o + "|" + mk.d + "|" + P.kind;
                auto it = row_of.find(key);
                if (it == row_of.end()) { it = row_of.emplace(key, rows.size()).first; rows.push_back(Row{first.owner, first.route, mk.o, mk.d, P.kind, 0.0, 0.0, 0.0}); }
                Row& r = rows[it->second];
                r.want += net.D0[i];
                r.flew += x;
                r.noseat += net.D0[i] * (1.0 - sol.Phi[i]);
            }
            for (const Row& r : rows) {
                if (r.want <= 0 && r.flew <= 0) continue;
                Offer mo;
                if (r.kind.compare(0, 2, "C:") == 0) { mo.conn = true; mo.hub = r.kind.substr(2); }
                else mo.legs = r.kind == "T" ? 2 : 1;
                g.add_demand(mi, r.owner, r.route, r.o, r.dd, mo, c,
                             {r.want, r.flew, std::max(0.0, r.noseat), std::max(0.0, r.flew - (r.want - r.noseat)), 0.0, 0.0});
            }
        }
        for (size_t l = 0; l < nl; l++) {
            const FLeg& gl = legs[l];
            auto bi = by_leg.find({gl.route, gl.leg});
            if (bi == by_leg.end() || bi->second.empty()) continue;
            const std::vector<const FlowDep*>& deps = bi->second;
            V3 tot{0.0, 0.0, 0.0};
            for (int c = 0; c < 3; c++) for (const FlowDep* d : deps) tot[c] = tot[c] + d->seats[c];
            std::map<std::string, std::array<V3, 4>> per;
            for (const FlowDep* d : deps) {
                auto it = per.find(d->aircraft);
                if (it == per.end()) it = per.emplace(d->aircraft, std::array<V3, 4>{V3{0, 0, 0}, V3{0, 0, 0}, V3{0, 0, 0}, V3{0, 0, 0}}).first;
                for (int c = 0; c < 3; c++) {
                    double f = tot[c] > 0 ? d->seats[c] / tot[c] : 1.0 / deps.size();
                    it->second[0][c] += load[l][c] * f;
                    it->second[1][c] += rev[l][c] * f;
                    it->second[2][c] += hand[l][c] * f;
                    it->second[3][c] += xfer[l][c] * f;
                }
            }
            for (const auto& e : per) {
                const V3& ld = e.second[0]; V3 rv = e.second[1]; const V3& hd = e.second[2]; const V3& xf = e.second[3];
                for (double& v : rv) v = py_round(v, 2);
                double h = py_round(sum3(hd), 2);
                g.add_cash(gl.owner, sum3(rv) - h);
                g.add_stat(mi, gl.owner, gl.route, e.first, gl.from, gl.to,
                           {0.0, 0.0, 0.0, 0.0, ld[0], ld[1], ld[2], rv[0], rv[1], rv[2], h, 0.0, 0.0, 0.0, 0.0, h, xf[0] + xf[1], xf[2]});
            }
        }
    }
};

// ---------------------------------------------------------------- flow/mode.py
bool Game::flow_on_q() const { return gets(config(), "PassengersBy", "day") == "flow"; }

int Game::flow_period_days(Date d) const {
    int dim = days_in_month(d.y, d.m);
    if (gets(config(), "FlowPeriod", "week") == "month") return dim + 1 - d.d;
    for (int b : {8, 15, 22, 29}) if (b > d.d && b < dim + 1) return b - d.d;
    return dim + 1 - d.d;
}

bool Game::flow_policies_today(Date d) const {
    std::string ev = gets(config(), "FlowPolicies", "weekly");
    if (ev == "daily") return true;
    if (ev == "monthly") return d.d == 1;
    return d.d == 1 || d.d == 8 || d.d == 15 || d.d == 22 || d.d == 29;
}

void Game::flow_clear_carried() {
    put(S("economy"), "Transfers", Value(Object()));
    for (auto& e : S("aircraft").as_object()) if (truthy(get(e.second, "Onboard"))) put(e.second, "Onboard", Value(Array()));
}

int Game::flow_run_period(int limit) {
    Date date = cur_date();
    int64_t n = std::min<int64_t>(flow_period_days(date), limit);
    n = std::min<int64_t>(n, days_from_civil(date_of(cfg("EndDate"))) - cur_day() + 1);
    n = std::max<int64_t>(1, n);
    flow_clear_carried();
    flow_ = FlowPeriod();
    flow_.on = true; flow_.start = date; flow_.day0 = days_from_civil(date); flow_.ndays = (int)n; flow_.advance_on = n > 7;
    int k = 0;
    while (k < n && !game_over_q()) { advance_one_day(); k++; }
    if (flow_.on) {                    // settled on the last day already, unless the days were cut short
        flow_.on = false;
        if (!flow_.deps.empty()) { flow_.ndays = k; flow_settle(); }
    }
    return k;
}

void Game::flow_record(const std::vector<Dep>& deps, Date date) {
    int mi = month_index(date);
    int yr = date.y;
    int64_t day = days_from_civil(date);
    Object& act = S("economy").as_object().find("ActivityThisMonth")->as_object();
    for (const Dep& d : deps) {
        double fly = py_round(d.hours * hourly_cost_aged(d.type, yr, aircraft_age_years(d.aircraft, date)), 2);   // to-do 179
        double depc = py_round(departure_cost(d.type, yr), 2);
        double mail = d.no_sales ? 0.0 : py_round(mail_pay(d.miles, yr), 2);      // to-do 469
        add_cash(d.owner, -(fly + depc - mail));
        add_stat(mi, d.owner, d.route, d.aircraft, d.from, d.to,
                 {1.0, d.seats[0], d.seats[1], d.seats[2], 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, fly + depc - mail, d.miles, d.hours, fly, depc, 0.0, 0.0, 0.0, 0.0, mail});
        const Value* cur = act.find(d.from);
        act[d.from] = Value((int64_t)((cur ? cur->as_int() : 0) + 1));
        flow_.deps.push_back(FlowDep{day, d.aircraft, d.owner, d.type, d.route, d.leg - 1, d.from, d.to, d.time, d.hours, d.seats, d.no_sales});
    }
    if (flow_.advance_on) {
        // a month settled at once pays fares as the departures fly; the advances are taken back when the month is settled
        std::map<std::string, double> paid;
        for (const Dep& d : deps) {
            if (d.no_sales) continue;
            double v = flow_advance_rate(d) * sum3(d.seats);
            if (v > 0) { auto it = paid.find(d.owner); paid[d.owner] = (it == paid.end() ? 0.0 : it->second) + v; }
        }
        for (const auto& e : paid) {
            double v = py_round(e.second, 2);
            auto it = flow_.advance.find(e.first);
            flow_.advance[e.first] = (it == flow_.advance.end() ? 0.0 : it->second) + v;
            adjust_cash(e.first, v, "FareAdvance", "fares of " + date_string(date.y, date.m, date.d) +
                        "'s departures, paid as flown; the month is settled on its last day");
        }
    }
}

double Game::flow_advance_rate(const Dep& d) {
    if (!flow_.have_rates) {
        flow_.have_rates = true;
        flow_.rates.clear();
        std::map<std::string, std::array<double, 3>> sums;
        if (const Value* prev = get(S("stats"), std::to_string(month_index(flow_.start) - 1)))
            if (prev->type() == Value::Obj)
                for (const auto& e : prev->as_object()) {
                    std::vector<std::string> k;
                    size_t at_ = 0;
                    for (;;) { size_t b = e.first.find('|', at_); k.push_back(e.first.substr(at_, b == std::string::npos ? b : b - at_)); if (b == std::string::npos) break; at_ = b + 1; }
                    if (k.size() != 5) throw std::runtime_error("a stats key that is not five parts: " + e.first);
                    std::string key = k[1] == "*" ? k[0] + "|*" : k[0] + "|" + k[1] + "|" + k[3] + "|" + k[4];
                    auto it = sums.find(key);
                    if (it == sums.end()) it = sums.emplace(key, std::array<double, 3>{0.0, 0.0, 0.0}).first;
                    const Array& v = e.second.as_array();
                    auto f = [&](size_t i) { return i < v.size() ? v[i].as_double() : 0.0; };
                    it->second[0] += (0.0 + f(7) + f(8) + f(9)) - f(15);
                    it->second[1] += 0.0 + f(1) + f(2) + f(3);
                    it->second[2] += 0.0 + f(4) + f(5) + f(6);
                }
        for (const auto& e : sums)
            if (e.second[1] > 0) flow_.rates[e.first] = e.first.size() >= 2 && e.first.compare(e.first.size() - 2, 2, "|*") == 0
                                                         ? e.second[2] / e.second[1] : e.second[0] / e.second[1];
    }
    double r;
    auto it = flow_.rates.find(d.owner + "|" + d.route + "|" + d.from + "|" + d.to);
    if (it != flow_.rates.end()) r = it->second;
    else {
        auto st = flow_.rates.find(d.owner + "|*");
        double lf = std::min(1.0, st == flow_.rates.end() ? 0.7 : st->second);
        const Value* rt = get(S("routes"), d.route);
        int L = d.leg - 1;
        const Value* pr = rt ? get(*rt, "Prices") : nullptr;
        double ss = sum3(d.seats);
        if (!pr || pr->type() != Value::Arr || !(0 <= L && L < (int)pr->as_array().size()) || ss == 0.0) return 0.0;
        V3 vc = variable_costs(flow_.start.y);
        V3 p3 = v3(pr->as_array()[L]);
        double tot = 0.0;
        for (int c = 0; c < 3; c++) tot = tot + lf * d.seats[c] * std::max(0.0, p3[c] - vc[c]);
        r = tot / ss;
    }
    return std::max(0.0, r);
}

void Game::flow_take_back() {
    for (const auto& e : flow_.advance)
        if (e.second != 0.0 && has(S("players"), e.first))
            adjust_cash(e.first, -e.second, "FareAdvance", "fares paid as flown this month, taken back as the month is settled");
    flow_.advance.clear();
}

void Game::flow_settle() {
    double t0 = now_s();
    const Object& routes = S("routes").as_object();
    Rec rec; rec.days = flow_.ndays;
    std::map<std::pair<std::string, int>, std::vector<const FlowDep*>> by_leg;
    std::unordered_map<std::string, size_t> sched_of;
    for (const FlowDep& d : flow_.deps) {
        const Value* r = routes.find(d.route);
        if (!r || d.no_sales) continue;
        auto prs = route_leg_pairs(*r);
        int L = d.leg;
        if (!(0 <= L && L < (int)prs.size() && prs[L].first == d.from && prs[L].second == d.to)) {
            L = -1;                    // the route changed under the aircraft this period: find the leg by its airports
            for (size_t i = 0; i < prs.size(); i++) if (prs[i].first == d.from && prs[i].second == d.to) { L = (int)i; break; }
            if (L < 0) continue;
        }
        auto so = sched_of.find(d.route);
        if (so == sched_of.end()) { so = sched_of.emplace(d.route, rec.sched.size()).first; rec.sched.emplace_back(d.route, std::vector<SchedRow>()); }
        rec.sched[so->second].second.push_back(SchedRow{d.route, d.day, d.aircraft, d.type, L, d.time});
        auto si = rec.seats.find({d.route, L});
        if (si == rec.seats.end()) si = rec.seats.emplace(std::make_pair(d.route, L), V3{0.0, 0.0, 0.0}).first;
        for (int c = 0; c < 3; c++) si->second[c] += d.seats[c];
        by_leg[{d.route, L}].push_back(&d);
    }
    int y = flow_.start.y, m = flow_.start.m;
    int mi = month_index(flow_.start);
    if (rec.sched.empty()) {
        if (keep_flow_last) {
            Object o; o["From"] = date_value(flow_.start.y, flow_.start.m, flow_.start.d);
            o["Days"] = Value(flow_.ndays); o["Departures"] = Value((int64_t)flow_.deps.size()); o["Seconds"] = Value(0.0);
            flow_last_[0] = dump(Value(std::move(o)));
        }
        flow_take_back(); secs_flow += now_s() - t0; return;
    }
    {
        route_index();
        index_.frozen++;
        struct Thaw { int& f; ~Thaw() { f--; } } thaw{index_.frozen};
        FlowWork w{*this, y, m, days_in_month(y, m), flow_.ndays, flow_.ndays / (double)days_in_month(y, m), {}, {}, {}, {}, {}, {}, {}};
        w.build(rec);
        bool vals = y >= connections_cfg().seat_values_from;
        V3 vc = variable_costs(y);
        std::function<bool(const FOffer&, const std::string&, const std::string&, int)> drop =
            [&](const FOffer& q, const std::string& o, const std::string& d, int c) {
                bool conn = q.kind.compare(0, 1, "C") == 0;
                if (q.kind != "T" && !conn) return false;
                std::vector<std::string> path{o};
                if (q.kind == "T") {
                    for (const auto& lu : q.first) path.push_back(w.legs[lu.first].to);
                    for (const auto& lv : q.later) path.push_back(w.legs[lv.first].to);
                } else { path.push_back(q.kind.substr(2)); path.push_back(d); }
                return q.price[c] - vc[c] < path_bid_price(q.owner, path)[c] - 1e-9;
            };
        const Value* wsv = get(config(), "WeeklySplit");
        double open_power = (!wsv || truthy(*wsv)) ? 1.0 : 8.0;
        const Value* rb = get(cfg("Demand"), "SameDayRebooking");
        bool rebooking = !rb || truthy(*rb);
        std::vector<Net> nets; std::vector<Sol> sols;
        for (int c = 0; c < 3; c++) {
            nets.push_back(w.paths(c, vals ? &drop : nullptr));
            sols.push_back(solve(nets.back(), vals, 3e-4, 0.5, 1000, open_power));
            if (rebooking) rebook(nets.back(), sols.back());
        }
        w.book(nets, sols, by_leg, mi);
        if (keep_flow_last) {
            // what the Python pages read of the last period settled (flow.mode.LAST: the Map's Flows, the travellers'
            // paths): the legs, and for first and economy each path that carried someone
            Object o;
            o["From"] = date_value(flow_.start.y, flow_.start.m, flow_.start.d);
            o["Days"] = Value(flow_.ndays); o["Departures"] = Value((int64_t)flow_.deps.size());
            Array ymv; ymv.push_back(Value(y)); ymv.push_back(Value(m)); o["ym"] = Value(std::move(ymv));
            Array legs;
            for (const FLeg& g : w.legs) {
                Array a; a.push_back(Value(g.route)); a.push_back(Value(g.leg)); a.push_back(Value(g.from)); a.push_back(Value(g.to));
                a.push_back(Value(g.owner)); legs.push_back(Value(std::move(a)));
            }
            o["legs"] = Value(std::move(legs));
            auto lus = [](const LU& lu) { Array a; for (const auto& e : lu) { Array p; p.push_back(Value(e.first)); p.push_back(Value(e.second)); a.push_back(Value(std::move(p))); } return Value(std::move(a)); };
            auto nums = [](const std::vector<double>& v) { Array a; for (double x : v) a.push_back(Value(x)); return Value(std::move(a)); };
            Array nv; int sweeps = 0;
            for (int c = 0; c < 3; c++) sweeps += sols[c].sweeps;
            for (int c = 0; c < 2; c++) {
                Object n; n["C"] = nums(nets[c].C); n["Load"] = nums(sols[c].Load);
                Array ps;
                for (size_t i = 0; i < nets[c].P.size(); i++) {
                    double x = sols[c].X[i];
                    if (!(x > 1e-9)) continue;
                    const Path& P = nets[c].P[i]; const Mk& k = nets[c].mk[P.m];
                    Array a; a.push_back(Value(k.o)); a.push_back(Value(k.d)); a.push_back(Value(P.owner)); a.push_back(Value(P.kind));
                    a.push_back(Value(P.fare)); a.push_back(Value(x)); a.push_back(lus(P.first)); a.push_back(lus(P.later));
                    ps.push_back(Value(std::move(a)));
                }
                n["paths"] = Value(std::move(ps));
                nv.push_back(Value(std::move(n)));
            }
            o["nets"] = Value(std::move(nv)); o["Sweeps"] = Value(sweeps);
            Array bl;
            for (const auto& e : by_leg) {
                Array ds;
                for (const FlowDep* d : e.second) {
                    Array a; a.push_back(Value(d->time)); a.push_back(Value(d->hours)); a.push_back(Value(d->aircraft));
                    Array s; for (int c = 0; c < 3; c++) s.push_back(Value(d->seats[c]));
                    a.push_back(Value(std::move(s))); ds.push_back(Value(std::move(a)));
                }
                Array a; a.push_back(Value(e.first.first)); a.push_back(Value(e.first.second)); a.push_back(Value(std::move(ds)));
                bl.push_back(Value(std::move(a)));
            }
            o["ByLeg"] = Value(std::move(bl));
            o["Seconds"] = Value(now_s() - t0);
            flow_last_[0] = dump(Value(std::move(o)));
            if (flow_.ndays >= 7) flow_last_[1] = flow_last_[0];
        }
    }
    flow_take_back();
    secs_flow += now_s() - t0;
}

}  // namespace asim
