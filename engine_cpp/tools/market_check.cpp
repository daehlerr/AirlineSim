// market_check DATA_DIR STATE_DIR OUT_DIR: loads a state (STATE_DIR/<part>.json), writes it again to OUT_DIR, then reads
// lines "i j y m plain" from stdin and writes for each the seven numbers of the market (distance, A x3, Pref x3) as
// 16 hex digits each
#include "../src/game.hpp"
#include <chrono>
#include <cstdio>
#include <vector>
#include <cstring>
#include <iostream>
int main(int argc, char** argv) {
    if (argc < 4) return 2;
    try {
        asim::Game g;
        g.load_static_data(argv[1]);
        g.load_state(argv[2], "");
        g.apply_world();
        g.save_state(argv[3], "");
        std::string i, j; int y, m, plain;
        if (argc > 4 && std::string(argv[4]) == "--time") {      // the calculation alone: read all first, then time it
            struct Q { std::string i, j; int y, m, plain; }; std::vector<Q> qs;
            while (std::cin >> i >> j >> y >> m >> plain) qs.push_back(Q{i, j, y, m, plain});
            auto t0 = std::chrono::steady_clock::now(); double sum = 0;
            for (const Q& q : qs) sum += g.compute_market(q.i, q.j, q.y, q.m, q.plain != 0).A[1];
            double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::printf("%zu markets in %.3f s, %.2f microseconds each (check sum %.6g)\n", qs.size(), secs, secs / qs.size() * 1e6, sum);
            return 0;
        }
        while (std::cin >> i >> j >> y >> m >> plain) {
            asim::Market mk = g.compute_market(i, j, y, m, plain != 0);
            double v[7] = {mk.distance, mk.A[0], mk.A[1], mk.A[2], mk.Pref[0], mk.Pref[1], mk.Pref[2]};
            for (double x : v) { uint64_t b; std::memcpy(&b, &x, 8); std::printf("%016llx ", (unsigned long long)b); }
            std::printf("\n");
        }
    } catch (const std::exception& e) { std::cerr << "error: " << e.what() << "\n"; return 1; }
      catch (const asim::ParseError& e) { std::cerr << "unreadable: " << e.what << "\n"; return 1; }
    return 0;
}
