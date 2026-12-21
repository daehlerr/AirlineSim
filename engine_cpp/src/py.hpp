// AirlineSim C++ engine (to-do 452). py.hpp: the small things of Python the game's rules lean on, done exactly as Python
// does them: round(x, n), round(x), text formats, and reading a value out of a record as dict[key] and dict.get do.
#pragma once
#include <cstring>
#include "json.hpp"
#include <array>
#include <charconv>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

namespace asim {

// a rule the C++ engine does not play yet: it stops and says so, never guesses
struct NotPorted : std::runtime_error { using std::runtime_error::runtime_error; };

using V3 = std::array<double, 3>;

// ---------- records ----------
inline const Value* get(const Value& v, std::string_view k) { return v.type() == Value::Obj ? v.as_object().find(k) : nullptr; }
inline Value* get(Value& v, std::string_view k) { return v.type() == Value::Obj ? v.as_object().find(k) : nullptr; }
// the error for a record that lacks a field names the record, so that a stop in a player's game can be traced
inline std::string key_error(const Value& v, std::string_view k) {
    std::string rec = dump(v);
    if (rec.size() > 300) rec = rec.substr(0, 300) + "...";
    return "KeyError: " + std::string(k) + " (not in the record " + rec + ")";
}
inline const Value& at(const Value& v, std::string_view k) {
    const Value* x = get(v, k);
    if (!x) throw std::runtime_error(key_error(v, k));
    return *x;
}
inline Value& at(Value& v, std::string_view k) {
    Value* x = get(v, k);
    if (!x) throw std::runtime_error(key_error(v, k));
    return *x;
}
inline bool has(const Value& v, std::string_view k) { return get(v, k) != nullptr; }
// Python's truth of a value
inline bool truthy(const Value& v) {
    switch (v.type()) {
        case Value::Null: return false;
        case Value::Bool: return v.as_bool();
        case Value::Int: return v.as_int() != 0;
        case Value::Float: return v.as_double() != 0.0;
        case Value::Str: return !v.as_string().empty();
        case Value::Arr: return !v.as_array().empty();
        case Value::Obj: return !v.as_object().empty();
    }
    return false;
}
inline bool truthy(const Value* v) { return v && truthy(*v); }
inline bool is_true(const Value* v) { return v && v->type() == Value::Bool && v->as_bool(); }      // `x is True`
inline double getd(const Value& v, std::string_view k, double dflt) { const Value* x = get(v, k); return x ? x->as_double() : dflt; }
inline const std::string& str(const Value& v, std::string_view k) { return at(v, k).as_string(); }
// str(v, k) for a walk over many records of one kind: the field is tried first at the place it had in the record before
// (pos, kept by the caller); any record laid out otherwise is read the ordinary way
inline const std::string& str_at(const Value& v, std::string_view k, uint32_t& pos) {
    const Object& o = v.as_object();
    if (pos < o.size()) {
        const auto& e = o.begin()[pos];
        if (e.first.size() == k.size() && std::memcmp(e.first.data(), k.data(), k.size()) == 0) return e.second.as_string();
    }
    uint32_t i = 0;
    for (const auto& e : o) { if (e.first.size() == k.size() && std::memcmp(e.first.data(), k.data(), k.size()) == 0) { pos = i; return e.second.as_string(); } i++; }
    return at(v, k).as_string();         // not there: the ordinary error
}
inline std::string gets(const Value& v, std::string_view k, const std::string& dflt = "") {
    const Value* x = get(v, k);
    return x && x->type() == Value::Str ? x->as_string() : dflt;
}
inline double num(const Value& v, std::string_view k) { return at(v, k).as_double(); }
inline int64_t inum(const Value& v, std::string_view k) { return at(v, k).as_int(); }
inline V3 v3(const Value& v) { const Array& a = v.as_array(); return V3{a[0].as_double(), a[1].as_double(), a[2].as_double()}; }
inline Value fl3(const V3& x) { return Value(Array{Value(x[0]), Value(x[1]), Value(x[2])}); }
inline Value date_value(int y, int m, int d) { return Value(Array{Value(y), Value(m), Value(d)}); }
inline double sum3(const V3& x) { return 0.0 + x[0] + x[1] + x[2]; }               // sum([a, b, c]), left to right
inline V3 vadd(const V3& a, const V3& b) { return V3{a[0] + b[0], a[1] + b[1], a[2] + b[2]}; }
inline V3 vscale(const V3& v, double s) { return V3{v[0] * s, v[1] * s, v[2] * s}; }

// ---------- numbers ----------
// round(x, nd): the decimal number of nd places nearest to x's exact value (ties to even), as the nearest double
inline double py_round(double x, int nd) {
    if (!std::isfinite(x)) return x;
    // the quick way, when x is clearly not half way between two neighbours: the whole number of 10^-nd units nearest to
    // x, divided by 10^nd (both exact, and the division rounds correctly, so this is the double nearest that decimal)
    if (nd >= 0 && nd <= 9) {
        static const double P10[10] = {1.0, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9};
        double y = x * P10[nd];
        double a = std::fabs(y);
        if (a < 4e15) {
            double r = std::nearbyint(y);
            double off = std::fabs(std::fabs(y - r) - 0.5);
            if (off > 1e-6 && off > a * 1e-12) {
                double out = r / P10[nd];
                return out == 0.0 ? (std::signbit(x) ? -0.0 : 0.0) : out;
            }
        }
    }
    char buf[400];
    auto r = std::to_chars(buf, buf + sizeof buf, x, std::chars_format::fixed, nd);
    double out = x;
    read_double(buf, r.ptr, out);
    return out == 0.0 ? (std::signbit(x) ? -0.0 : 0.0) : out;
}
// round(x): the nearest whole number, ties to even
inline int64_t py_round_int(double x) { return (int64_t)std::nearbyint(x); }
inline double py_mod(double a, double b) { double r = std::fmod(a, b); if (r != 0.0 && ((r < 0) != (b < 0))) r += b; return r; }
inline double round_price(double x) { return x < 10 ? py_round(py_round_int(x / 0.01) * 0.01, 2) : (double)py_round_int(x); }

// ---------- text ----------
inline std::string commas(int64_t n) {                                     // "{:,}".format(n)
    std::string s = std::to_string(n < 0 ? -n : n), out;
    int k = 0;
    for (auto it = s.rbegin(); it != s.rend(); ++it) { if (k && k % 3 == 0) out.insert(out.begin(), ','); out.insert(out.begin(), *it); k++; }
    return (n < 0 ? "-" : "") + out;
}
inline std::string fmt_money(double x) {
    if (std::isnan(x) || std::isinf(x)) return "-";
    return std::string(x < 0 ? "-$" : "$") + commas(py_round_int(std::fabs(x)));
}
inline std::string fmt_pct(double x) { return std::isnan(x) ? "-" : std::to_string(py_round_int(100 * x)) + "%"; }
inline const char* month_name(int m) {
    static const char* N[12] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    return N[m - 1];
}
inline std::string fmt(const char* f, ...) __attribute__((format(printf, 1, 2)));
inline std::string fmt(const char* f, ...) {
    char buf[2048];
    va_list ap; va_start(ap, f);
    int n = vsnprintf(buf, sizeof buf, f, ap);
    va_end(ap);
    if (n < (int)sizeof buf) return std::string(buf, n > 0 ? n : 0);
    std::string big(n + 1, '\0');
    va_start(ap, f); vsnprintf(big.data(), big.size(), f, ap); va_end(ap);
    big.resize(n);
    return big;
}
inline std::string date_string(int y, int m, int d) { return fmt("%02d %s %d", d, month_name(m), y); }
inline std::string date_string(int y, int m) { return fmt("%s %d", month_name(m), y); }
inline std::string join(const std::vector<std::string>& v, const std::string& sep) {
    std::string out;
    for (size_t i = 0; i < v.size(); i++) { if (i) out += sep; out += v[i]; }
    return out;
}

}  // namespace asim
