// AirlineSim C++ engine (to-do 452), step 4. policy.hpp: what the policy files share (policy.cpp, policy_routes.cpp,
// policy_fleet.cpp, policy_rights.cpp): small helpers on records, the day's reckoning (policy._Day), the cheapest
// repositioning flights from an airport (routeplan.Tree) and a plan for an aircraft.
#pragma once
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

namespace asim {

namespace pol {
inline void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
inline std::string opt_s(const Value& obj, const char* k) {
    const Value* v = get(obj, k);
    return v && v->type() == Value::Str ? v->as_string() : std::string();
}
inline std::vector<std::string> strings_of(const Value& v) {
    std::vector<std::string> out;
    for (const Value& x : v.as_array()) out.push_back(x.as_string());
    return out;
}
inline Value list_value(const std::vector<std::string>& v) {
    Array a;
    for (const std::string& s : v) a.push_back(Value(s));
    return Value(std::move(a));
}
inline bool in(const std::vector<std::string>& v, const std::string& x) { return std::find(v.begin(), v.end(), x) != v.end(); }
inline bool starts_with(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
inline std::string pair_key(const std::string& a, const std::string& b) { return a < b ? a + "-" + b : b + "-" + a; }
inline std::string dash(const std::vector<std::string>& v) { return join(v, "-"); }
// dict.setdefault(k, {}) and dict.setdefault(k, [])
inline Value& sub_object(Value& obj, std::string_view k) {
    Value* v = get(obj, k);
    if (v) return *v;
    obj.as_object()[k] = Value(Object());
    return *get(obj, k);
}
inline Value& sub_array(Value& obj, std::string_view k) {
    Value* v = get(obj, k);
    if (v) return *v;
    obj.as_object()[k] = Value(Array());
    return *get(obj, k);
}
// x in players[p].get(key, []) for a list of texts
inline bool listed(const Value& pl, const char* key, const std::string& x) {
    const Value* l = get(pl, key);
    if (l && l->type() == Value::Arr) for (const Value& v : l->as_array()) if (v.type() == Value::Str && v.as_string() == x) return true;
    return false;
}
inline std::string upper_first(std::string s) { if (!s.empty()) s[0] = (char)toupper((unsigned char)s[0]); return s; }
inline std::string lower(std::string s) { for (char& c : s) c = (char)tolower((unsigned char)c); return s; }
inline std::string strip(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && isspace((unsigned char)s[a])) a++;
    while (b > a && isspace((unsigned char)s[b - 1])) b--;
    return s.substr(a, b - a);
}
inline std::string gfmt(double x) { return fmt("%g", x); }
inline std::string plural(int64_t n) { return n != 1 ? "s" : ""; }
}  // namespace pol

// routeplan.py
struct Budget { int64_t left; bool spend(int64_t k = 1) { left -= k; return left >= 0; } };
constexpr int MAX_AIRPORTS = 8;
constexpr int MAX_LINE_STOPS = 5;
std::vector<std::string> line_stops(const std::vector<std::string>& line);
bool as_line(const std::vector<std::string>& stops, std::vector<std::string>& line);
std::string route_shape(const std::vector<std::string>& stops);

// the policy's constants (policy.py)
constexpr int LOG_KEPT = 1000, SUGGESTION_DAYS = 7, DISMISSED_KEPT = 50, DISMISS_DAYS = 7, NOTHING_PAYS_DAYS = 30,
              IMPROVE_MEMORY_DAYS = 365, KEEP_OFF_DAYS = 30, DROP_KEEP_DAYS = 182, SERVE_MAX_LINE = 5, SERVE_PAUSE_DAYS = 182,
              EXTEND_RETRY_DAYS = 30, PROFIT_GUARD_MIN_MONTHS = 3;
extern const char* const NO_PAIR;

// policy.py's tables and text
class Game;
std::map<std::string, std::string> shuttle_routes(const Game& g, const std::string& p);
const Value& policy_tables();
const Value& order_def(const std::string& key);
std::string pol_norm(const std::string& s);
std::vector<std::string> split_top(const std::string& text);

}  // namespace asim
