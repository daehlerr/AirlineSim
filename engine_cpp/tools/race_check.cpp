// race_check: many threads look up keys in the same fresh 20-key record at the same moment, again and again.
// Every lookup must find its key. (Build 86 lost keys here: "KeyError: Price" in a player's game on 8 cores.)
#include "../src/json.hpp"
#include <atomic>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>
using namespace asim;
int main(int argc, char** argv) {
    int rounds = argc > 1 ? atoi(argv[1]) : 20000, nt = argc > 2 ? atoi(argv[2]) : 8;
    Object proto;
    std::vector<std::string> keys;
    for (int k = 0; k < 20; k++) { keys.push_back("Key" + std::to_string(k)); proto[keys.back()] = Value((int64_t)k); }
    std::atomic<long> missing{0};
    for (int r = 0; r < rounds; r++) {
        Object o(proto);                     // a copy has no table yet: the first lookup builds it
        std::atomic<int> go{0};
        std::vector<std::thread> ts;
        for (int t = 0; t < nt; t++)
            ts.emplace_back([&, t] {
                while (!go.load()) {}
                for (int k = 0; k < 20; k++) {
                    const Value* v = static_cast<const Object&>(o).find(keys[(k + t) % 20]);
                    if (!v || v->as_int() != (k + t) % 20) missing++;
                }
            });
        go = 1;
        for (auto& t : ts) t.join();
    }
    printf("race_check: %d rounds, %d threads, %ld lookups lost\n", rounds, nt, missing.load());
    return missing.load() ? 1 : 0;
}
