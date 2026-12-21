// AirlineSim C++ engine (to-do 452), step 2. play: loads a saved game and plays it on, day by day, writing
// tools/day_digest.py's line after every day (tests/handmade.py play writes the same lines from the Python game).
//   play DATA_DIR SAVE_DIR BASE DAYS OUT [--dump YYYY-MM-DD DIR] [--no-digest] [--policy-text FILE]
// FILE (tests/handmade.py setup writes it): {airline: its policy as text}, until the policies are in C++ (step 3).
#include "../src/game.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sys/stat.h>

using namespace asim;

int main(int argc, char** argv) {
    if (argc < 6) { fprintf(stderr, "usage: play DATA_DIR SAVE_DIR BASE DAYS OUT [--dump YYYY-MM-DD DIR] [--no-digest] [--policy-text FILE]\n"); return 2; }
    std::string dump_day, dump_dir, ptext, script_file; bool digest = true; int step = 0; int threads = 1;
    for (int i = 6; i < argc; i++) {
        if (!strcmp(argv[i], "--dump") && i + 2 < argc) { dump_day = argv[i + 1]; dump_dir = argv[i + 2]; i += 2; }
        else if (!strcmp(argv[i], "--no-digest")) digest = false;
        else if (!strcmp(argv[i], "--threads") && i + 1 < argc) { i++; threads = !strcmp(argv[i], "auto") ? 0 : atoi(argv[i]); }
        else if (!strcmp(argv[i], "--step") && i + 1 < argc) step = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--policy-text") && i + 1 < argc) ptext = argv[++i];
        else if (!strcmp(argv[i], "--script") && i + 1 < argc) script_file = argv[++i];
    }
    try {
        Game g;
        g.load_static_data(argv[1]);
        g.load_game(argv[2], argv[3]);
        if (const char* e = getenv("ASIM_THREADS")) if (threads == 1) threads = atoi(e);
        g.set_threads(threads);
        if (const char* e = getenv("ASIM_WARM")) g.warm_mode = atoi(e);
        if (const char* e = getenv("ASIM_WARM_DAYS")) g.warm_days = atoi(e);
        if (!ptext.empty()) { Value pt = parse(read_file(ptext)); for (const auto& e : pt.as_object()) g.policy_text[e.first] = e.second.as_string(); }
        int days = atoi(argv[4]);
        std::ofstream out(argv[5]);
        auto now = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); };
        double play = 0.0, dig = 0.0;
        int k = 0;
        // --script: requests made by hand before a day (tests/acts.py), each with Python's answer, which must be ours
        Value script = script_file.empty() ? Value(Array()) : parse(read_file(script_file));
        size_t si = 0; int asked = 0, differ = 0;
        while (k < days && !g.game_over_q()) {
            while (si < script.as_array().size() && script.as_array()[si].as_object().find("day")->as_int() <= k) {
                const Value& c = script.as_array()[si++];
                std::string ans = g.request(c);
                const Value* want = c.as_object().find("result");
                asked++;
                if (want && want->type() == Value::Str && want->as_string() != ans) {
                    if (differ++ < 5) fprintf(stderr, "answer differs on day %d (%s):\n  python: %s\n  c++:    %s\n", k, dump(c).c_str(), want->as_string().c_str(), ans.c_str());
                }
            }
            double t0 = now();
            // Flow mode settles a period (a week or a month) at a time: one line per period
            int n = g.flow_on_q() ? std::min(g.flow_period_days(g.cur_date()), days - k) : 1;
            if (step > 0) n = std::min(n, step);          // a Flow period cut short is settled at the stop
            k += g.advance_days(n);
            double t1 = now();
            play += t1 - t0;
            if (digest) {
                std::string line = g.digest_line();
                out << line << "\n";
                if (!dump_day.empty() && line.compare(0, dump_day.size(), dump_day) == 0) {
                    mkdir(dump_dir.c_str(), 0777);
                    for (const char* p : STATE_PARTS) { std::ofstream f(dump_dir + "/" + p + ".json", std::ios::binary); f << g.part_text(p); }
                }
                dig += now() - t1;
            }
        }
        if (g.warm_mode) fprintf(stderr, "fare searches: %ld full, %ld short (last winner only), %ld answers kept\n", g.warm_full, g.warm_short, g.warm_reused);
        printf("c++: %d days in %.3f s of play (flying %.3f, seat sales %.3f, flow model %.3f, the rest %.3f) and %.3f s of fingerprints; cash",
               k, play, g.secs_fly, g.secs_settle - g.secs_flow, g.secs_flow, g.secs_rest, dig);
        for (const auto& e : g.part("players").as_object()) printf(" %s", float_repr(e.second.as_object().find("Cash")->as_double()).c_str());
        printf("\n");
        if (!script_file.empty()) printf("requests: %d made, %d answers differ from Python's\n", asked, differ);
    } catch (const NotPorted& e) { fprintf(stderr, "not in the C++ engine yet: %s\n", e.what()); return 3;
    } catch (const ParseError& e) { fprintf(stderr, "cannot read a file: %s\n", e.what.c_str()); return 1;
    } catch (const std::exception& e) { fprintf(stderr, "error: %s\n", e.what()); return 1; }
    return 0;
}
