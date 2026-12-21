// AirlineSim C++ engine (to-do 452, step 6). capi.cpp: the engine as a library the Python game loads with ctypes.
// Every call takes the handle asim_new gave. Text goes in and out as UTF-8 JSON, the same text a save holds.
// A call that fails returns -1 (or a null text) and asim_error tells why; the engine never guesses.
#include <cstdlib>
#include "game.hpp"
#include "py.hpp"
#include <string>
#include <set>
#include <stdexcept>

using namespace asim;

namespace {
struct Handle { Game g; std::string err, out; bool have = false; int fail_after = -1; };
template <class F> int guard(Handle* h, F f) {
    try { h->err.clear(); return f(); }
    catch (const NotPorted& e) { h->err = std::string("not in the C++ engine yet: ") + e.what(); }
    catch (const ParseError& e) { h->err = "JSON: " + e.what; }
    catch (const std::exception& e) { h->err = e.what(); }
    catch (...) { h->err = "unknown error"; }
    return -1;
}
}  // namespace

extern "C" {

void* asim_new(const char* data_dir) {
    Handle* h = new Handle;
    h->g.keep_flow_last = true;
    if (guard(h, [&] { h->g.load_static_data(data_dir); return 0; }) != 0) { /* the error stays readable through asim_error */ }
    return h;
}
void asim_free(void* p) { delete (Handle*)p; }
const char* asim_error(void* p) { return ((Handle*)p)->err.c_str(); }
// n: the number of threads; 0 asks the computer (the game's Python side passes ASIM_THREADS, 1 when it is not set)
void asim_threads(void* p, int n) { ((Handle*)p)->g.set_threads(n); }
// the number of threads in use now (1: the searches are not shared out)
int asim_threads_now(void* p) { return ((Handle*)p)->g.threads(); }
// to-do 455: route estimates keep their last answer while nothing it rests on has changed (0 off, 3 on, 4 check)
void asim_kept_answers(void* p, int mode) { ((Handle*)p)->g.warm_mode = mode; }

// the whole game as one JSON object of the sixteen parts; refuse != 0 stops at a rule the engine does not play;
// keep != 0: the same game as before, changed by Python's pages, so what the engine remembers between days stays
int asim_adopt(void* p, const char* state_json, int refuse, int keep) {
    Handle* h = (Handle*)p;
    bool had = h->have; h->have = false;
    return guard(h, [&] { h->g.adopt_state(parse(state_json), refuse != 0, keep != 0 && had); h->have = true; return 0; });
}
// some parts of the game the engine holds, back from Python's pages: {"players": ..., "aircraft": ...}
int asim_put(void* p, const char* parts_json, int refuse) {
    Handle* h = (Handle*)p;
    if (!h->have) { h->err = "no game handed over"; return -1; }
    return guard(h, [&] { h->g.put_parts(parse(parts_json), refuse != 0); return 0; });
}
// {"P1": "policy as text", ...}: kept in the analysis record, as Python writes it
int asim_policy_text(void* p, const char* json) {
    Handle* h = (Handle*)p;
    return guard(h, [&] { Value v = parse(json); h->g.policy_text.clear(); for (const auto& e : v.as_object()) h->g.policy_text[e.first] = e.second.as_string(); return 0; });
}
// a save read from its files, as the game's own load does (it notes the load in the messages); for tests/selfcheck.py
int asim_load(void* p, const char* dir, const char* base) {
    Handle* h = (Handle*)p;
    int r = guard(h, [&] { h->g.load_game(dir, base); return 0; });
    h->have = (r == 0);
    return r;
}
// simulation.advance_step(limit): the next day (Flow mode: the rest of the period, at most limit days); gives the days played
int asim_step(void* p, int limit) {
    Handle* h = (Handle*)p;
    if (!h->have) { h->err = "no game handed over"; return -1; }
    return guard(h, [&] { return h->g.advance_step(limit); });
}
// simulation.advance_days(n): n days, or fewer when the game ends; gives the days played
int asim_days(void* p, int n) {
    Handle* h = (Handle*)p;
    if (!h->have) { h->err = "no game handed over"; return -1; }
    return guard(h, [&] { return h->g.advance_days(n); });
}
// the start of a run (Next day, Next week, ...): a question the policy asked is answered by moving on
int asim_run_start(void* p) {
    Handle* h = (Handle*)p;
    if (!h->have) { h->err = "no game handed over"; return -1; }
    return guard(h, [&] { h->g.run_start(); h->g.keep_morning(); return 0; });
}
// one step of a run with the clock's stops: {"days": played, "date": [y, m, d], "over": game over, "why": [reasons to stop],
// "zips": [[airline, file name, aircraft owned, limit], ...] the fleet-check diagnoses noted, for Python to write}
const char* asim_step_stops(void* p, int limit) {
    Handle* h = (Handle*)p;
    if (!h->have) { h->err = "no game handed over"; return nullptr; }
    if (guard(h, [&] {
            Game::Watch before = h->g.watch();
            int k = h->g.advance_days_checked_step(limit);
            if (h->fail_after >= 0 && h->fail_after-- == 0) throw NotPorted("a failure asked for by a test");
            Array why;
            for (const std::string& s : h->g.stop_reasons(before)) why.push_back(Value(s));
            Date d = h->g.cur_date();
            Object o;
            o["days"] = Value(k); o["date"] = date_value(d.y, d.m, d.d); o["over"] = Value(h->g.game_over_q()); o["why"] = Value(std::move(why));
            o["zips"] = Value(std::move(h->g.noted_zips)); h->g.noted_zips = Array();
            h->out = dump(Value(std::move(o)));
            return 0;
        }) != 0) return nullptr;
    return h->out.c_str();
}
// Flow mode's last period settled, for the Python pages: "[last, last of a week or more]" (null where there is none)
const char* asim_flow_last(void* p) {
    Handle* h = (Handle*)p;
    h->out = "[" + (h->g.flow_last_[0].empty() ? std::string("null") : h->g.flow_last_[0]) + "," +
             (h->g.flow_last_[1].empty() ? std::string("null") : h->g.flow_last_[1]) + "]";
    return h->out.c_str();
}
// after asim_step_stops failed inside a day: the game as it was when the run started (asim_run_start), so that Python
// can take it back and play the run itself; 0 when done
int asim_back_to_start(void* p) {
    Handle* h = (Handle*)p;
    std::string why = h->err;
    int r = guard(h, [&] { return h->g.back_to_morning() ? 0 : -1; });
    h->err = why;
    return r;
}
// for tests: the step after n more good ones fails inside its day
void asim_fail_after(void* p, int n) { ((Handle*)p)->fail_after = n; }
// tools/day_digest.py's line for today (the fingerprints of the sixteen parts)
const char* asim_digest(void* p) {
    Handle* h = (Handle*)p;
    if (guard(h, [&] { h->out = h->g.digest_line(); return 0; }) != 0) return nullptr;
    return h->out.c_str();
}
// one part of the game as JSON text; the text is good until the next call on this handle
const char* asim_part(void* p, const char* name) {
    Handle* h = (Handle*)p;
    if (guard(h, [&] { h->out = dump(h->g.part(name)); return 0; }) != 0) return nullptr;
    return h->out.c_str();
}
// to-do 487: only the named keys of a part that is a JSON object ("stats" by month): keys_json is a JSON array of strings;
// the answer is a JSON object of those keys the part holds, in the order asked (a key asked twice is written once, a key
// the part lacks is left out). Null, with asim_error, for an unknown part, a part that is not an object, or a keys text
// that is not an array of strings. Read-only; the text is good until the next call on this handle
const char* asim_part_keys(void* p, const char* name, const char* keys_json) {
    Handle* h = (Handle*)p;
    if (guard(h, [&] {
            const Value* pp = nullptr;
            try { pp = &h->g.part(name ? name : ""); } catch (const std::out_of_range&) { throw std::runtime_error(std::string("asim_part_keys: the game has no part named ") + (name ? name : "")); }
            const Value& part = *pp;
            if (part.type() != Value::Obj) throw std::runtime_error(std::string("asim_part_keys: the part ") + name + " is not an object");
            Value keys = parse(keys_json ? keys_json : "");
            if (keys.type() != Value::Arr) throw std::runtime_error("asim_part_keys: the keys must be a JSON array of strings");
            std::string out = "{";
            std::set<std::string> seen;
            bool first = true;
            for (const Value& k : keys.as_array()) {
                if (k.type() != Value::Str) throw std::runtime_error("asim_part_keys: the keys must be a JSON array of strings");
                const std::string& key = k.as_string();
                if (!seen.insert(key).second) continue;
                const Value* v = get(part, key);
                if (!v) continue;
                if (!first) out += ",";
                first = false;
                dump_to(k, out); out += ":"; dump_to(*v, out);
            }
            out += "}";
            h->out = std::move(out);
            return 0;
        }) != 0) return nullptr;
    return h->out.c_str();
}
// the whole game as one JSON object
const char* asim_state(void* p) {
    Handle* h = (Handle*)p;
    if (guard(h, [&] {
            h->out = "{";
            bool first = true;
            for (const char* name : STATE_PARTS) {
                if (!first) h->out += ",";
                first = false;
                h->out += "\""; h->out += name; h->out += "\":";
                dump_to(h->g.part(name), h->out);
            }
            h->out += "}";
            return 0;
        }) != 0) return nullptr;
    return h->out.c_str();
}

}  // extern "C"
