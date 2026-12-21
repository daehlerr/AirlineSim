// AirlineSim C++ engine (to-do 452, step 6). stops.cpp: simulation.py's rules for stopping the clock after a day
// (_watch, stop_settings, stop_reasons), so that the Python pages need not read the game back after every day.
#include "game.hpp"
#include "py.hpp"
#include "policy.hpp"

namespace asim {

static int64_t geti(const Value& v, const char* k) { const Value* x = get(v, k); return x ? x->as_int() : 0; }

Game::Watch Game::watch() const {
    Watch w;
    const Value& players = part("players");
    for (const auto& e : part("aircraft").as_object()) {
        w.aircraft.insert(e.first);
        if (stranded_q(e.second)) w.stranded.insert(e.first);
    }
    for (const std::string& p : player_ids()) {
        const Value& pl = at(players, p);
        w.cash[p] = num(pl, "Cash");
        if (truthy(get(pl, "Bankrupt"))) w.bankrupt.insert(p);
        if (truthy(get(pl, "StrandedSince"))) w.stranded_airlines.insert(p);
        w.policy[p] = {geti(pl, "PolicySuggested"), geti(pl, "PolicyStuck"), geti(pl, "PolicyAsk")};
        const Value* n = get(pl, "RightsLostN");
        const Value* lost = get(pl, "RightsLost");
        w.rights_lost[p] = n ? n->as_int() : (lost ? (int64_t)lost->as_array().size() : 0);
    }
    return w;
}

// why the clock should stop after the day just played (empty: it need not); as Python, it notes IdleStopDone
std::vector<std::string> Game::stop_reasons(const Watch& before) {
    std::vector<std::string> why;
    Value& players = S("players");
    const Value& aircraft = S("aircraft");
    for (const std::string& p : player_ids()) {
        Value& pl = at(players, p);
        if (str(pl, "Type") != "Human") continue;
        const std::string name = player_name(p);
        if (truthy(get(pl, "Bankrupt"))) {
            if (!before.bankrupt.count(p)) why.push_back(name + " is bankrupt");
            continue;
        }
        // STOP_DEFAULTS, then the airline's own ticks
        bool st_stranded = false, st_noroute = true, st_idle = true, st_cash = true, st_waiting = true, st_rights = true;
        if (const Value* so = get(pl, "StopOn")) if (so->type() == Value::Obj) {
            auto take = [&](const char* k, bool& b) { if (const Value* x = get(*so, k)) b = truthy(*x); };
            take("Stranded", st_stranded); take("NoRoute", st_noroute); take("IdleNoRoute", st_idle);
            take("NegativeCash", st_cash); take("Waiting", st_waiting); take("RightsLost", st_rights);
        }
        if (truthy(get(pl, "StrandedSince")) && !before.stranded_airlines.count(p))
            why.push_back(name + " is stranded: " + gets(pl, "StrandedWhy"));
        const bool routed = policy_mode(p, "RouteIdle") != "off";
        if (st_stranded && !routed) {
            std::vector<std::string> fresh;
            for (const auto& e : aircraft.as_object()) {
                const Value& a = e.second;
                if (str(a, "Owner") == p && stranded_q(a) && !before.stranded.count(str(a, "Id"))) fresh.push_back(str(a, "Id") + " at " + str(a, "Location"));
            }
            if (!fresh.empty()) why.push_back(name + ": aircraft stranded (" + join(fresh, ", ") + ")");
        }
        if (st_noroute && !routed) {
            std::vector<std::string> fresh;
            for (const auto& e : aircraft.as_object()) {
                const Value& a = e.second;
                if (str(a, "Owner") != p || before.aircraft.count(str(a, "Id")) || !str(a, "Route").empty()) continue;
                bool queued = false;
                for (const Value& q : S("queue").as_array()) {
                    if (str(q, "Action") != "AssignRoute") continue;
                    const Value* ac = get(at(q, "Args"), "Aircraft");
                    if (ac && ac->type() == Value::Str && ac->as_string() == str(a, "Id")) { queued = true; break; }
                }
                if (!queued) fresh.push_back(str(a, "Id"));
            }
            if (!fresh.empty()) why.push_back(name + ": delivered with no route (" + join(fresh, ", ") + ")");
        }
        const std::array<int64_t, 3> pc = {geti(pl, "PolicySuggested"), geti(pl, "PolicyStuck"), geti(pl, "PolicyAsk")};
        auto pbi = before.policy.find(p);
        const std::array<int64_t, 3> pb = pbi == before.policy.end() ? pc : pbi->second;
        if (routed && st_idle && pc[1] > pb[1] && !truthy(get(pl, "IdleStopDone"))) {
            pol::put(pl, "IdleStopDone", Value(true));
            why.push_back(name + ": the policy found no route that pays for an idle aircraft (Policy page). The clock stops for this only "
                                 "this once; from now on it is in the log and the decision log");
        }
        const Value* nl = get(pl, "RightsLostN");
        const Value* lost = get(pl, "RightsLost");
        const int64_t n_lost = nl ? nl->as_int() : (lost ? (int64_t)lost->as_array().size() : 0);
        auto rb = before.rights_lost.find(p);
        const int64_t n_new = n_lost - (rb == before.rights_lost.end() ? n_lost : rb->second);
        if (st_rights && n_new > 0) {
            std::vector<std::string> rows;
            if (lost) {
                const Array& L = lost->as_array();
                size_t from = (size_t)n_new >= L.size() ? 0 : L.size() - (size_t)n_new;
                for (size_t i = from; i < L.size(); i++) rows.push_back(str(L[i], "Airport") + ": " + str(L[i], "Why"));
            }
            why.push_back(name + ": landing rights not bought (" + join(rows, "; ") + ")");
        }
        auto cb = before.cash.find(p);
        const double cash0 = cb == before.cash.end() ? 0.0 : cb->second;
        if (st_cash && num(pl, "Cash") < 0 && 0 <= cash0) why.push_back(name + ": cash below zero (" + fmt_money(num(pl, "Cash")) + ")");
        if (st_waiting && pc[0] > pb[0]) why.push_back(name + ": your policy proposes something (Policy page, Waiting for you)");
        if (pc[2] > pb[2]) {
            std::string t = gets(pl, "PolicyAskText");
            while (!t.empty() && t.back() == '.') t.pop_back();
            why.push_back(name + ": your policy asks you: " + t);
        }
    }
    return why;
}

// the start of a run: a question the policy asked is answered by moving on (advance_with_stops)
void Game::run_start() {
    for (auto& e : S("players").as_object()) e.second.as_object().erase("PolicyAskOpen");
}

// the game as it was when the run started; what the engine remembers between days is forgotten, as after a load
bool Game::back_to_morning() {
    if (!have_morning_) return false;
    parts_ = morning_;
    part_owner_ = nullptr; conn_cfg_have_ = false; hot_have_ = false;
    after_state(false, false);
    return true;
}

}  // namespace asim
