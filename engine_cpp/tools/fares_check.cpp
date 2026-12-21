// AirlineSim C++ engine (to-do 452), step 3. fares_check: loads a saved game and writes the fares and estimates that
// tests/fares_ref.py ref writes from the Python game, line for line.
//   fares_check DATA_DIR SAVE_DIR OUT
#include "../src/game.hpp"
#include <chrono>
#include <cstdio>
#include <fstream>

using namespace asim;

static std::string fl(double x) { return float_repr(x); }
static std::string proj(const Projection& pr) {
    std::string s = std::to_string(pr.aircraft);
    for (double v : {pr.revenue, pr.flying, pr.fees, pr.ownership, pr.profit, pr.passengers, pr.connecting, pr.connecting_revenue,
                     pr.connecting_own_share}) s += " " + fl(v);
    if (pr.has_fares) {
        s += " factor=" + (pr.has_factor ? fl(pr.fare_factor) : std::string("none"));
        s += " fares=";
        bool first = true;
        for (const V3& leg : pr.fares) for (double x : leg) { if (!first) s += ","; first = false; s += fl(x); }
    }
    return s;
}
static std::string row3(const V3& r) { return fl(r[0]) + " " + fl(r[1]) + " " + fl(r[2]); }

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "usage: fares_check DATA_DIR SAVE_DIR OUT\n"); return 2; }
    try {
        Game g;
        g.load_static_data(argv[1]);
        g.load_game(argv[2], "bench", false);
        const Value* ws = get(g.config(), "WeeklySplit");
        g.weekly_split = !ws || truthy(*ws);
        std::ofstream out(argv[3]);
        auto now = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); };
        double t0 = now();
        std::vector<std::string> rids, players;
        for (const auto& e : g.part("routes").as_object()) rids.push_back(e.first);
        for (const auto& e : g.part("players").as_object()) players.push_back(e.first);
        for (const std::string& rid : rids) {
            FareResult o = g.optimize_route_all(rid);
            for (size_t L = 0; L < o.prices.size(); L++) out << "opt " << rid << " " << L << " " << row3(o.prices[L]) << "\n";
            for (const auto& e : o.through) out << "thr " << rid << " " << e.first << " " << row3(e.second) << "\n";
            out << "now " << rid << " " << proj(g.project_route(rid)) << "\n";
            out << "optimized " << rid << " " << proj(g.project_route_optimized(rid)) << "\n";
            const Value& r = at(g.part("routes"), rid);
            std::string typ; V3 seats; int n;
            g.route_seats_type(r, typ, seats, n);
            out << "priced2 " << rid << " " << typ << " " << proj(g.project_route_priced(rid, 2, typ)) << "\n";
            if (str(r, "Type") == "Periodic") {
                int bn = 0; double bp = 0.0;
                g.best_count_priced(rid, typ, 12, bn, bp);
                out << "count " << rid << " " << typ << " " << bn << " " << fl(bp) << "\n";
            }
            for (int priced = 0; priced < 2; priced++) {
                std::string t; double v = 0.0;
                bool have = g.best_type_for_route(rid, priced == 1, nullptr, t, v);
                out << "type " << rid << " " << priced << " " << (have ? t : "None") << " " << (have ? fl(v) : "none") << "\n";
            }
        }
        for (const std::string& p : players) {
            if (!g.active_player_q(p)) continue;
            for (int priced = 0; priced < 2; priced++) {
                OMap<Advice> adv = g.route_aircraft_advice(p, 12, priced == 1);
                for (const auto& e : adv) {
                    const Advice& a = e.second;
                    out << "advice " << p << " " << priced << " " << e.first << " " << a.best_share << " " << a.most << " "
                        << (a.has_type ? a.type : "None") << " " << (int)a.empty << " " << (int)a.other_type << " " << fl(a.next_gain) << " "
                        << fl(a.add_gain) << " " << a.owned_of_type << "\n";
                }
            }
        }
        Value qs = parse(read_file(std::string(argv[2]) + "/queries.json"));
        int i = 0;
        for (const Value& q : qs.as_array()) {
            std::vector<std::string> stops;
            for (const Value& x : at(q, "stops").as_array()) stops.push_back(x.as_string());
            std::map<std::string, int> others;
            for (const auto& e : at(q, "others").as_object()) others[e.first] = (int)e.second.as_int();
            out << "new " << i++ << " " << proj(g.project_new_stops(str(q, "p"), stops, str(q, "typ"), (int)inum(q, "n"), others)) << "\n";
        }
        for (const std::string& p : players) if (g.active_player_q(p)) g.optimize_all_routes(p);
        for (const auto& e : g.part("routes").as_object()) {
            const Value* tp = get(e.second, "ThroughPrices");
            out << "stored " << e.first << " " << dump(at(e.second, "Prices")) << " " << (tp ? dump(*tp) : "{}") << "\n";
            out << "after " << e.first << " " << proj(g.project_route(e.first)) << "\n";
        }
        for (const auto& e : g.part("players").as_object()) {
            const Value* cp = get(e.second, "ConnectionPrices");
            out << "conn " << e.first << " " << (cp ? dump(*cp) : "{}") << "\n";
        }
        printf("c++: %.3f s\n", now() - t0);
    } catch (const NotPorted& e) { fprintf(stderr, "not in the C++ engine yet: %s\n", e.what()); return 3;
    } catch (const ParseError& e) { fprintf(stderr, "cannot read a file: %s\n", e.what.c_str()); return 1;
    } catch (const std::exception& e) { fprintf(stderr, "error: %s\n", e.what()); return 1; }
    return 0;
}
