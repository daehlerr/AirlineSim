#include "json.hpp"
#include <charconv>
#include <cmath>
#include <cstring>

namespace asim {

#if defined(ASIM_STRTOD) || (defined(_LIBCPP_VERSION) && _LIBCPP_VERSION < 200000)
}  // namespace asim
#include <cerrno>
#include <cstdlib>
#include <locale.h>
#if defined(__APPLE__)
#include <xlocale.h>
#endif
namespace asim {
int read_double(const char* b, const char* e, double& d) {
    static locale_t c_loc = newlocale(LC_ALL_MASK, "C", (locale_t)0);
    std::string s(b, e);
    char* end = nullptr;
    errno = 0;
    double v = strtod_l(s.c_str(), &end, c_loc);
    if (end != s.c_str() + s.size() || s.empty()) return 2;
    if (errno == ERANGE && std::isinf(v)) return 1;
    d = v;
    return 0;
}
#else
int read_double(const char* b, const char* e, double& d) {
    auto r = std::from_chars(b, e, d);
    return r.ec == std::errc() ? 0 : r.ec == std::errc::result_out_of_range ? 1 : 2;
}
#endif


// ---------------------------------------------------------------- Object
Object::Object() = default;
Object::~Object() { drop_index(); }
void Object::drop_index() { delete index_.exchange(nullptr, std::memory_order_acq_rel); }
Object::Object(const Object& o) : items_(o.items_) {}
Object& Object::operator=(const Object& o) { if (this != &o) { items_ = o.items_; drop_index(); } return *this; }
Object::Object(Object&& o) noexcept : items_(std::move(o.items_)), index_(o.index_.exchange(nullptr, std::memory_order_acq_rel)) {}
Object& Object::operator=(Object&& o) noexcept { if (this != &o) { items_ = std::move(o.items_); drop_index(); index_.store(o.index_.exchange(nullptr, std::memory_order_acq_rel), std::memory_order_release); } return *this; }
size_t Object::size() const { return items_.size(); }
std::vector<Object::Entry>::const_iterator Object::begin() const { return items_.begin(); }
std::vector<Object::Entry>::const_iterator Object::end() const { return items_.end(); }
std::vector<Object::Entry>::iterator Object::begin() { return items_.begin(); }
std::vector<Object::Entry>::iterator Object::end() { return items_.end(); }
void Object::clear() { items_.clear(); drop_index(); }

static inline size_t key_hash(std::string_view k) { return std::hash<std::string_view>()(k); }
void Object::build_index() const {
    size_t cap = 32;
    while (cap < items_.size() * 3) cap *= 2;
    std::vector<uint32_t>* ix = new std::vector<uint32_t>(cap, 0);
    for (size_t k = 0; k < items_.size(); k++) {
        size_t h = key_hash(items_[k].first) & (cap - 1);
        while ((*ix)[h]) h = (h + 1) & (cap - 1);
        (*ix)[h] = (uint32_t)k + 1;
    }
    // put in place whole; if another thread was first, its table (the same) stays and this one is dropped
    std::vector<uint32_t>* none = nullptr;
    if (!index_.compare_exchange_strong(none, ix, std::memory_order_acq_rel, std::memory_order_acquire)) delete ix;
}
// speed (to-do 452, large games): most lookups name the key by a literal in the code, and records of one kind keep
// their keys in the same order. So the place a literal's key was found last time is tried first: one comparison in
// place of a hash or a scan. The entry found is checked against the key itself, so the answer is always the true one.
namespace {
struct Hint { const char* p; uint32_t at; };
thread_local Hint hints_[1024];
inline Hint& hint_of(const char* p) { return hints_[(((uintptr_t)p) >> 2 ^ ((uintptr_t)p) >> 12) & 1023]; }
}
// the same answer as a == b, without a call for short keys
static inline bool same_key(const std::string& a, std::string_view b) {
    const size_t n = a.size();
    if (n != b.size()) return false;
    const char* x = a.data(); const char* y = b.data();
    if (n >= 8) {
        uint64_t p, q;
        std::memcpy(&p, x, 8); std::memcpy(&q, y, 8);
        if (p != q) return false;
        if (n <= 16) { std::memcpy(&p, x + n - 8, 8); std::memcpy(&q, y + n - 8, 8); return p == q; }
        return std::memcmp(x + 8, y + 8, n - 8) == 0;
    }
    if (n >= 4) { uint32_t p, q, r, s; std::memcpy(&p, x, 4); std::memcpy(&q, y, 4); std::memcpy(&r, x + n - 4, 4); std::memcpy(&s, y + n - 4, 4); return p == q && r == s; }
    for (size_t i = 0; i < n; i++) if (x[i] != y[i]) return false;
    return true;
}
long Object::index_of(std::string_view key) const {
    Hint& hint = hint_of(key.data());
    if (hint.p == key.data() && hint.at < items_.size() && same_key(items_[hint.at].first, key)) return (long)hint.at;
    long found = index_of_slow(key);
    if (found >= 0) { hint.p = key.data(); hint.at = (uint32_t)found; }
    return found;
}
long Object::index_of_slow(std::string_view key) const {
    if (items_.size() <= 12) {
        for (size_t k = 0; k < items_.size(); k++) if (same_key(items_[k].first, key)) return (long)k;
        return -1;
    }
    const std::vector<uint32_t>* ix = index_.load(std::memory_order_acquire);
    if (!ix) { build_index(); ix = index_.load(std::memory_order_acquire); }
    const size_t mask = ix->size() - 1;
    for (size_t h = key_hash(key) & mask;; h = (h + 1) & mask) {
        uint32_t v = (*ix)[h];
        if (!v) return -1;
        if (same_key(items_[v - 1].first, key)) return (long)v - 1;
    }
}
const Value* Object::find(std::string_view key) const { long k = index_of(key); return k < 0 ? nullptr : &items_[k].second; }
Value* Object::find(std::string_view key) { long k = index_of(key); return k < 0 ? nullptr : &items_[k].second; }
Value& Object::operator[](std::string_view key) {
    long k = index_of(key);
    if (k >= 0) return items_[k].second;
    items_.emplace_back(std::string(key), Value());
    if (std::vector<uint32_t>* ix = index_.load(std::memory_order_acquire)) {
        if (items_.size() * 2 > ix->size()) drop_index();
        else {
            const size_t mask = ix->size() - 1;
            size_t h = key_hash(key) & mask;
            while ((*ix)[h]) h = (h + 1) & mask;
            (*ix)[h] = (uint32_t)items_.size();
        }
    }
    return items_.back().second;
}
bool Object::erase(std::string_view key) {
    long k = index_of(key);
    if (k < 0) return false;
    items_.erase(items_.begin() + k);
    drop_index();
    return true;
}

// ---------------------------------------------------------------- Value
Value::Value(const char* s) : type_(Str), s_(new std::string(s)) {}
Value::Value(std::string s) : type_(Str), s_(new std::string(std::move(s))) {}
Value::Value(Array a) : type_(Arr), a_(new Array(std::move(a))) {}
Value::Value(Object o) : type_(Obj), o_(new Object(std::move(o))) {}
Value::Value(const Value& o) : type_(o.type_), i_(0) {
    switch (type_) {
        case Str: s_ = new std::string(*o.s_); break;
        case Arr: a_ = new Array(*o.a_); break;
        case Obj: o_ = new Object(*o.o_); break;
        case Float: d_ = o.d_; break;
        default: i_ = o.i_;
    }
}
Value::Value(Value&& o) noexcept : type_(o.type_), i_(0) { std::memcpy(&i_, &o.i_, sizeof(i_)); o.type_ = Null; o.i_ = 0; }
Value& Value::operator=(const Value& o) { if (this != &o) { Value t(o); *this = std::move(t); } return *this; }
Value& Value::operator=(Value&& o) noexcept {
    if (this != &o) { destroy(); type_ = o.type_; std::memcpy(&i_, &o.i_, sizeof(i_)); o.type_ = Null; o.i_ = 0; }
    return *this;
}
Value::~Value() { destroy(); }
void Value::destroy() {
    switch (type_) {
        case Str: delete s_; break;
        case Arr: delete a_; break;
        case Obj: delete o_; break;
        default: break;
    }
    type_ = Null;
}
bool Value::operator==(const Value& o) const {
    if (is_number() && o.is_number()) {
        if (type_ == Int && o.type_ == Int) return i_ == o.i_;
        return as_double() == o.as_double();
    }
    if (type_ != o.type_) return false;
    switch (type_) {
        case Null: return true;
        case Bool: return i_ == o.i_;
        case Str: return *s_ == *o.s_;
        case Arr: return *a_ == *o.a_;
        case Obj: {
            if (o_->size() != o.o_->size()) return false;
            for (const auto& e : *o_) { const Value* v = o.o_->find(e.first); if (!v || !(*v == e.second)) return false; }
            return true;
        }
        default: return false;
    }
}

// ---------------------------------------------------------------- writing
std::string float_repr(double x) {
    if (std::isnan(x)) return "NaN";
    if (std::isinf(x)) return x > 0 ? "Infinity" : "-Infinity";
    if (x == 0.0) return std::signbit(x) ? "-0.0" : "0.0";
    // the shortest digits that read back as x, as Python's repr; then Python's layout: plain from 1e-4 up to 1e16
    char buf[40];
    auto r = std::to_chars(buf, buf + sizeof buf, x, std::chars_format::scientific);
    std::string_view sv(buf, r.ptr - buf);              // [-]d[.ddd]e[+-]XX
    bool neg = sv[0] == '-';
    if (neg) sv.remove_prefix(1);
    size_t e = sv.find('e');
    std::string digits;
    for (char c : sv.substr(0, e)) if (c != '.') digits.push_back(c);
    int exp10 = 0;
    std::from_chars(sv.data() + e + (sv[e + 1] == '+' ? 2 : 1), sv.data() + sv.size(), exp10);
    std::string out = neg ? "-" : "";
    int nd = (int)digits.size();
    if (exp10 >= -4 && exp10 < 16) {
        if (exp10 < 0) {
            out += "0.";
            out.append(-exp10 - 1, '0');
            out += digits;
        } else if (nd <= exp10 + 1) {
            out += digits;
            out.append(exp10 + 1 - nd, '0');
            out += ".0";
        } else {
            out.append(digits, 0, exp10 + 1);
            out += '.';
            out.append(digits, exp10 + 1, std::string::npos);
        }
    } else {
        out += digits[0];
        if (nd > 1) { out += '.'; out.append(digits, 1, std::string::npos); }
        out += 'e';
        out += exp10 < 0 ? '-' : '+';
        int a = exp10 < 0 ? -exp10 : exp10;
        if (a < 10) out += '0';
        out += std::to_string(a);
    }
    return out;
}

static void dump_string(const std::string& s, std::string& out) {
    out += '"';
    static const char* hex = "0123456789abcdef";
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            default:
                if (c < 0x20) { out += "\\u00"; out += hex[c >> 4]; out += hex[c & 15]; }
                else out += (char)c;
        }
    }
    out += '"';
}

void dump_to(const Value& v, std::string& out) {
    switch (v.type()) {
        case Value::Null: out += "null"; break;
        case Value::Bool: out += v.as_bool() ? "true" : "false"; break;
        case Value::Int: { char b[24]; auto r = std::to_chars(b, b + sizeof b, v.as_int()); out.append(b, r.ptr - b); break; }
        case Value::Float: out += float_repr(v.as_double()); break;
        case Value::Str: dump_string(v.as_string(), out); break;
        case Value::Arr: {
            out += '[';
            bool first = true;
            for (const Value& x : v.as_array()) { if (!first) out += ','; first = false; dump_to(x, out); }
            out += ']';
            break;
        }
        case Value::Obj: {
            out += '{';
            bool first = true;
            for (const auto& e : v.as_object()) { if (!first) out += ','; first = false; dump_string(e.first, out); out += ':'; dump_to(e.second, out); }
            out += '}';
            break;
        }
    }
}
std::string dump(const Value& v) { std::string s; dump_to(v, s); return s; }

// ---------------------------------------------------------------- reading
namespace {
struct Parser {
    std::string_view t; size_t p = 0;
    [[noreturn]] void fail(const char* w) { throw ParseError{w, p}; }
    void ws() { while (p < t.size() && (t[p] == ' ' || t[p] == '\n' || t[p] == '\t' || t[p] == '\r')) p++; }
    bool lit(std::string_view s) { if (t.substr(p, s.size()) == s) { p += s.size(); return true; } return false; }
    static void utf8(unsigned cp, std::string& o) {
        if (cp < 0x80) o += (char)cp;
        else if (cp < 0x800) { o += (char)(0xC0 | (cp >> 6)); o += (char)(0x80 | (cp & 0x3F)); }
        else if (cp < 0x10000) { o += (char)(0xE0 | (cp >> 12)); o += (char)(0x80 | ((cp >> 6) & 0x3F)); o += (char)(0x80 | (cp & 0x3F)); }
        else { o += (char)(0xF0 | (cp >> 18)); o += (char)(0x80 | ((cp >> 12) & 0x3F)); o += (char)(0x80 | ((cp >> 6) & 0x3F)); o += (char)(0x80 | (cp & 0x3F)); }
    }
    unsigned hex4() {
        if (p + 4 > t.size()) fail("short \\u escape");
        unsigned v = 0;
        for (int k = 0; k < 4; k++) {
            char c = t[p++]; v <<= 4;
            if (c >= '0' && c <= '9') v |= c - '0'; else if (c >= 'a' && c <= 'f') v |= c - 'a' + 10; else if (c >= 'A' && c <= 'F') v |= c - 'A' + 10; else fail("bad \\u escape");
        }
        return v;
    }
    std::string str() {
        std::string o; p++;                               // the opening quote
        for (;;) {
            if (p >= t.size()) fail("text not closed");
            char c = t[p++];
            if (c == '"') return o;
            if (c != '\\') { o += c; continue; }
            if (p >= t.size()) fail("text not closed");
            c = t[p++];
            switch (c) {
                case 'n': o += '\n'; break; case 't': o += '\t'; break; case 'r': o += '\r'; break;
                case 'b': o += '\b'; break; case 'f': o += '\f'; break; case '/': o += '/'; break;
                case '"': o += '"'; break; case '\\': o += '\\'; break;
                case 'u': {
                    unsigned cp = hex4();
                    if (cp >= 0xD800 && cp < 0xDC00 && t.substr(p, 2) == "\\u") { p += 2; unsigned lo = hex4(); cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00); }
                    utf8(cp, o); break;
                }
                default: fail("bad escape");
            }
        }
    }
    Value number() {
        size_t s = p; bool flt = false;
        if (t[p] == '-') p++;
        while (p < t.size() && t[p] >= '0' && t[p] <= '9') p++;
        if (p < t.size() && t[p] == '.') { flt = true; p++; while (p < t.size() && t[p] >= '0' && t[p] <= '9') p++; }
        if (p < t.size() && (t[p] == 'e' || t[p] == 'E')) { flt = true; p++; if (p < t.size() && (t[p] == '+' || t[p] == '-')) p++; while (p < t.size() && t[p] >= '0' && t[p] <= '9') p++; }
        if (p == s || (p == s + 1 && t[s] == '-')) fail("a value expected");
        if (flt) {
            double d = 0; int r = read_double(t.data() + s, t.data() + p, d);
            if (r == 1) d = (t[s] == '-') ? -INFINITY : INFINITY;   // as Python's float("1e999")
            else if (r != 0) fail("bad number");
            return Value(d);
        }
        int64_t i = 0; auto r = std::from_chars(t.data() + s, t.data() + p, i);
        if (r.ec != std::errc()) fail("a whole number too large for the engine (over 64 bits)");
        return Value(i);
    }
    Value value() {
        ws();
        if (p >= t.size()) fail("a value expected");
        char c = t[p];
        if (c == '{') {
            p++; Object o; ws();
            if (p < t.size() && t[p] == '}') { p++; return Value(std::move(o)); }
            for (;;) {
                ws();
                if (p >= t.size() || t[p] != '"') fail("a key expected");
                std::string k = str(); ws();
                if (p >= t.size() || t[p] != ':') fail("':' expected");
                p++;
                o[k] = value();                          // a key given twice: the last value, at the first place (as Python)
                ws();
                if (p < t.size() && t[p] == ',') { p++; continue; }
                if (p < t.size() && t[p] == '}') { p++; return Value(std::move(o)); }
                fail("',' or '}' expected");
            }
        }
        if (c == '[') {
            p++; Array a; ws();
            if (p < t.size() && t[p] == ']') { p++; return Value(std::move(a)); }
            for (;;) {
                a.push_back(value()); ws();
                if (p < t.size() && t[p] == ',') { p++; continue; }
                if (p < t.size() && t[p] == ']') { p++; return Value(std::move(a)); }
                fail("',' or ']' expected");
            }
        }
        if (c == '"') return Value(str());
        if (lit("true")) return Value(true);
        if (lit("false")) return Value(false);
        if (lit("null")) return Value();
        if (lit("NaN")) return Value(std::nan(""));
        if (lit("Infinity")) return Value(INFINITY);
        if (lit("-Infinity")) return Value(-INFINITY);
        return number();
    }
};
}  // namespace

Value parse(std::string_view text) {
    Parser ps{text};
    Value v = ps.value();
    ps.ws();
    if (ps.p != text.size()) ps.fail("text after the value");
    return v;
}

}  // namespace asim
