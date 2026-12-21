// AirlineSim C++ engine (to-do 452), step 4. policy_rights.cpp: the landing-rights orders (airlinesim/policyrights.py:
// the Reserve's cash floor, Buy these first, Gateways, Buy also, Expand by range, Auctions), the ways of ranking an
// airport (methods.py) and the computers' taste (policy.taste, with Python's own random numbers).
#include "policy.hpp"
#include <cstring>
#include <functional>

namespace asim {
using namespace pol;

namespace {
typedef std::vector<std::string> Strs;
typedef std::pair<std::string, std::string> Pair;
const int COVERAGE_LOSS_MONTHS = 24;
const double COVERAGE_PAYS = 1e12;
const int COVERAGE_MAX_WAITING = 2;
const int PAIR_TOP = 5;

double sd(const Value& st, const char* k, double d) { const Value* v = get(st, k); return v && v->is_number() ? v->as_double() : d; }
bool sb(const Value& st, const char* k, bool d) { const Value* v = get(st, k); return v ? truthy(*v) : d; }
std::string ss(const Value& st, const char* k, const char* d) { const Value* v = get(st, k); return v && v->type() == Value::Str ? v->as_string() : std::string(d); }
std::string int_commas(double x) { return commas(py_round_int(x)); }                     // format(int(round(x)), ",")
std::string f0_commas(double x) { return commas((int64_t)std::strtoll(fmt("%.0f", x).c_str(), nullptr, 10)); }   // "{:,.0f}".format(x)
std::string float_commas(double x) {                                                    // format(x, ",") of a decimal number
    std::string s = float_repr(x);
    if (s.find('e') != std::string::npos || s.find("inf") != std::string::npos || s.find("nan") != std::string::npos) return s;
    size_t dot = s.find('.');
    std::string ip = s.substr(0, dot), fp = dot == std::string::npos ? std::string() : s.substr(dot);
    bool neg = !ip.empty() && ip[0] == '-';
    return std::string(neg ? "-" : "") + commas((int64_t)std::strtoll(ip.c_str() + (neg ? 1 : 0), nullptr, 10)) + fp;
}
std::string num_commas(const Value& v) { return v.type() == Value::Int ? commas(v.as_int()) : float_commas(v.as_double()); }   // "{:,}".format(v)
std::string head8(const Strs& v) { Strs h(v.begin(), v.begin() + std::min<size_t>(8, v.size())); return join(h, ", "); }

// ---------- Python's random.Random(text).uniform(a, b): SHA-512 of the text, then the Mersenne Twister ----------
struct Sha512 {
    uint64_t h[8] = {0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL, 0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
                     0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL, 0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL};
    static uint64_t rotr(uint64_t x, int n) { return (x >> n) | (x << (64 - n)); }
    void block(const unsigned char* p) {
        static const uint64_t K[80] = {
            0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL, 0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL, 0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL,
            0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL, 0xd807aa98a3030242ULL, 0x12835b0145706fbeULL, 0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
            0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL, 0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL, 0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL,
            0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL, 0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL, 0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
            0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL, 0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL, 0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL,
            0x06ca6351e003826fULL, 0x142929670a0e6e70ULL, 0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL, 0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
            0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL, 0x81c2c92e47edaee6ULL, 0x92722c851482353bULL, 0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL,
            0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL, 0xd192e819d6ef5218ULL, 0xd69906245565a910ULL, 0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
            0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL, 0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL, 0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL,
            0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL, 0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL, 0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
            0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL, 0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL, 0xca273eceea26619cULL, 0xd186b8c721c0c207ULL,
            0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL, 0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL, 0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
            0x28db77f523047d84ULL, 0x32caab7b40c72493ULL, 0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL, 0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL,
            0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL};
        uint64_t w[80];
        for (int i = 0; i < 16; i++) { w[i] = 0; for (int j = 0; j < 8; j++) w[i] = (w[i] << 8) | p[8 * i + j]; }
        for (int i = 16; i < 80; i++) {
            uint64_t s0 = rotr(w[i - 15], 1) ^ rotr(w[i - 15], 8) ^ (w[i - 15] >> 7), s1 = rotr(w[i - 2], 19) ^ rotr(w[i - 2], 61) ^ (w[i - 2] >> 6);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint64_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (int i = 0; i < 80; i++) {
            uint64_t t1 = hh + (rotr(e, 14) ^ rotr(e, 18) ^ rotr(e, 41)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
            uint64_t t2 = (rotr(a, 28) ^ rotr(a, 34) ^ rotr(a, 39)) + ((a & b) ^ (a & c) ^ (b & c));
            hh = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    std::string digest(const std::string& s) {
        size_t n = s.size(), i = 0;
        for (; i + 128 <= n; i += 128) block((const unsigned char*)s.data() + i);
        unsigned char tail[256] = {0};
        size_t r = n - i;
        memcpy(tail, s.data() + i, r);
        tail[r] = 0x80;
        size_t len = r + 17 <= 128 ? 128 : 256;
        uint64_t bits = (uint64_t)n * 8;
        for (int k = 0; k < 8; k++) tail[len - 1 - k] = (unsigned char)(bits >> (8 * k));
        block(tail);
        if (len == 256) block(tail + 128);
        std::string out(64, '\0');
        for (int k = 0; k < 8; k++) for (int j = 0; j < 8; j++) out[8 * k + j] = (char)(h[k] >> (56 - 8 * j));
        return out;
    }
};
struct PyRandom {
    uint32_t mt[624]; int idx = 624;
    void init_genrand(uint32_t s) { mt[0] = s; for (int i = 1; i < 624; i++) mt[i] = 1812433253U * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i; idx = 624; }
    void init_by_array(const std::vector<uint32_t>& key) {
        init_genrand(19650218U);
        int i = 1, j = 0, n = (int)key.size();
        for (int k = std::max(624, n); k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525U)) + key[j] + (uint32_t)j;
            i++; j++;
            if (i >= 624) { mt[0] = mt[623]; i = 1; }
            if (j >= n) j = 0;
        }
        for (int k = 623; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941U)) - (uint32_t)i;
            i++;
            if (i >= 624) { mt[0] = mt[623]; i = 1; }
        }
        mt[0] = 0x80000000U;
    }
    explicit PyRandom(const std::string& text) {
        std::string bytes = text + Sha512().digest(text);            // the number these bytes spell, most significant first
        size_t first = 0;
        while (first < bytes.size() && bytes[first] == 0) first++;
        std::vector<uint32_t> key;
        for (size_t end = bytes.size(); end > first; end = end >= 4 ? end - 4 : 0) {
            uint32_t w = 0;
            size_t start = end >= 4 ? end - 4 : 0;
            if (start < first) start = first;
            for (size_t k = start; k < end; k++) w = (w << 8) | (unsigned char)bytes[k];
            key.push_back(w);
            if (end < 4) break;
        }
        if (key.empty()) key.push_back(0);
        init_by_array(key);
    }
    uint32_t next32() {
        if (idx >= 624) {
            for (int k = 0; k < 624; k++) {
                uint32_t y = (mt[k] & 0x80000000U) | (mt[(k + 1) % 624] & 0x7fffffffU);
                mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ ((y & 1U) ? 0x9908b0dfU : 0U);
            }
            idx = 0;
        }
        uint32_t y = mt[idx++];
        y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680U; y ^= (y << 15) & 0xefc60000U; y ^= y >> 18;
        return y;
    }
    double random() { uint32_t a = next32() >> 5, b = next32() >> 6; return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0); }
};
}  // namespace

// policy.taste: how much the computer p likes the airport code when Expand by range ranks the airports
double Game::taste(const std::string& p, const std::string& code) const {
    const Value* pl = get(S("players"), p);
    const Value* var = pl ? get(*pl, "Variety") : nullptr;
    const Value* tv = var ? get(*var, "ExpandByRange taste") : nullptr;
    double ts = tv && tv->is_number() ? tv->as_double() : 0.0;
    if (!ts) return 1.0;
    const Value* seed = get(config(), "RandomSeed");
    std::string text = (seed ? (seed->type() == Value::Str ? seed->as_string() : seed->type() == Value::Int ? std::to_string(seed->as_int()) : float_repr(seed->as_double())) : std::string("0")) +
                       ":" + p + ":" + code;
    PyRandom r(text);
    return 1.0 + ts * (-1.0 + (1.0 - -1.0) * r.random());
}

// ---------- the Reserve ----------
double Game::cash_floor(const std::string& p) {
    if (policy_mode(p, "Reserve") == "off") return 0.0;
    const Value& st = policy_settings(p, "Reserve");
    double cost = month_totals(p, cur_month_index() - 1).cost;
    double amount = num(st, "Amount") * (sb(st, "PriceLevel", false) ? price_level(cur_date().y) : 1.0);
    double cash = num(at(S("players"), p), "Cash");
    if (sb(st, "Largest", false)) return std::max(std::max(amount, sd(st, "CashShare", 0.0) * cash), num(st, "Months") * cost);
    double out = amount + num(st, "Months") * std::max(0.0, cost);
    if (sb(st, "CashShare", false)) out += num(st, "CashShare") * cash;
    return out;
}
double Game::spendable(const std::string& p) {
    double cash = num(at(S("players"), p), "Cash");
    double a = cash - committed_cash(p);
    a = a - cash_floor(p);
    return a - tax_held(p);
}
double Game::free_cash(const std::string& p) { return num(at(S("players"), p), "Cash") - committed_cash(p) - tax_held(p); }

void Game::policy_ask(const std::string& p, const std::string& text, const std::string& did) {
    Value& pl = at(S("players"), p);
    const Value* n = get(pl, "PolicyAsk");
    put(pl, "PolicyAsk", Value((n ? n->as_int() : 0) + 1));
    put(pl, "PolicyAskText", Value(text));
    put(pl, "PolicyAskOpen", Value(true));
    tell(p, "Policy asks: " + text, did);
}
// policyfleet._once: a 'nothing done' entry in the decision log, at most once a month per rule and reason
void Game::log_once(const std::string& p, const std::string& what, const std::string& order, const std::string& md, const std::string& subject, const std::string& text) {
    std::string k = order + "|" + what;
    Value& seen = sub_object(at(S("players"), p), "PolicyOnce");
    const Value* v = get(seen, k);
    if (v && v->is_number() && v->as_int() == cur_month_index()) return;
    put(seen, k, Value(cur_month_index()));
    log_decision(p, order, md, Value(subject), "order nothing", "nothing done", text);
}
bool Game::usable_if_bought_today(Date& eff) const {
    Date d = cur_date();
    int y = d.y, m = d.m;
    add_months(y, m, rights_delay_months(d));
    eff = Date{y, m, 1};
    return days_from_civil(eff) > days_from_civil(date_of(cfg("EndDate")));
}
std::vector<std::string> Game::available_airports(const std::string& p) const {
    Strs out;
    for (const std::string& c : airport_order_) if (purchasable_q(p, c)) out.push_back(c);
    return out;
}

// ---------- the airline's turn in the draft ----------
static const char* const RIGHTS_ORDERS[] = {"BuyFirst", "Gateways", "BuyAlso", "ExpandByRange"};

void Game::rights_draft_turn(const std::string& p) {
    auto pl = [&]() -> Value& { return at(S("players"), p); };
    if (bought_rights_this_month_q(p) || has(pl(), "RedDeadline")) return;
    // to-do 497 (replaces build 74q's stop): the game's last day does not stop a policy buying rights
    auto ask_count = [&]() { const Value* n = get(pl(), "PolicyAsk"); return n ? n->as_int() : 0; };
    int64_t asks = ask_count();
    for (const char* key : RIGHTS_ORDERS) {
        if (policy_mode(p, key) == "off") continue;
        std::string k = key;
        bool used = k == "BuyFirst" ? buy_first(p) : k == "Gateways" ? gateways(p) : k == "BuyAlso" ? buy_also(p) : expand_by_range(p);
        if (used) return;
    }
    if (ask_count() > asks) { put(pl(), "PolicyNoBuyStopped", Value(true)); return; }
    Strs on;
    for (const char* key : RIGHTS_ORDERS) if (policy_mode(p, key) != "off") on.push_back(str(order_def(key), "Title"));
    int mi = cur_month_index();
    { const Value* m = get(pl(), "PolicyNoBuyMonth"); if (on.empty() || computer_q(p) || (m && m->is_number() && m->as_int() == mi)) return; }
    put(pl(), "PolicyNoBuyMonth", Value(mi));
    bool expand_on = policy_mode(p, "ExpandByRange") != "off";
    if (const Value* w = get(pl(), "PolicyExpandWaits")) if (truthy(*w) && w->as_array()[0].is_number() && w->as_array()[0].as_int() == mi && expand_on) {
        Strs ws = strings_of(w->as_array()[1]);
        std::string what = "Expand by range (rank=coverage) is waiting, not out of airports: " + std::to_string(ws.size()) + " airports you hold have no aircraft serving them yet (" +
                           head8(ws) + (ws.size() > 8 ? ", ..." : "") + "), and it buys again when no more than " + std::to_string(COVERAGE_MAX_WAITING) + " wait";
        std::string text = what + ". Put aircraft on routes to them (Serve does this with idle aircraft), or buy aircraft that reach them.";
        std::string did = log_decision(p, "Policy", "act", Value("draft"), "tell", "told", what);
        tell(p, text, did);
        return;
    }
    std::string what = "none of your landing-rights orders (" + join(on, ", ") + ") found an airport to buy this month";
    std::string hint = expand_on ? "add airports to your lists, or widen Expand by range" : "add airports to your lists, or turn on Expand by range";
    if (const Value* nn = get(pl(), "PolicyExpandNone")) if (truthy(*nn) && nn->as_array()[0].is_number() && nn->as_array()[0].as_int() == mi && expand_on) {
        std::string t = nn->as_array()[1].as_string();
        what += " (" + lower(t.substr(0, 1)) + t.substr(1) + ")";
        hint = "add airports to your lists";
    }
    std::string text = upper_first(what) + ": " + hint + ", or buy one yourself.";
    std::string when = ss(policy_settings(p, "ExpandByRange"), "AskWhenNone", "once");
    if (when == "always") {
        put(pl(), "PolicyNoBuyStopped", Value(true));
        std::string did = log_decision(p, "Policy", "act", Value("draft"), "stop and ask", "asked", what);
        policy_ask(p, text + " The clock stops for this every month it happens (ask_when_none=always).", did);
    } else if (when != "never" && !truthy(get(pl(), "PolicyNoBuyStopped")) && !has(pl(), "PolicyNoBuyAsked")) {
        put(pl(), "PolicyNoBuyStopped", Value(true));
        std::string did = log_decision(p, "Policy", "act", Value("draft"), "stop and ask", "asked", what);
        policy_ask(p, text + " The clock stops for this only this once; from now on it is a message each month that leaves the clock running.", did);
    } else {
        std::string did = log_decision(p, "Policy", "act", Value("draft"), "tell", "told", what);
        tell(p, text, did);
    }
}

// policyrights._state: progress of Buy these first, or of Buy also list number also (1, 2, ...)
Value& Game::rights_state(const std::string& p, int also) {
    auto fresh = []() { Object o; o["Done"] = Value(Object()); o["Asked"] = Value(false); return Value(std::move(o)); };
    if (also) {
        sub_object(at(S("players"), p), "PolicyBuyAlso");
        Value& ba = at(at(S("players"), p), "PolicyBuyAlso");
        std::string k = std::to_string(also);
        if (!has(ba, k)) put(ba, k, fresh());
        return at(ba, k);
    }
    Value& pl = at(S("players"), p);
    if (!has(pl, "PolicyBuyFirst")) put(pl, "PolicyBuyFirst", fresh());
    return at(at(S("players"), p), "PolicyBuyFirst");
}
bool Game::rights_full_q(const std::string& p, const std::string& code) const { return !rights_held_q(p, code) && slots_used(code) >= airport_slots(code); }
std::string Game::rights_why_not(const std::string& p, const std::string& code) const {
    if (rights_held_q(p, code)) return "held";
    if (!airport_open_q(code, cur_date().y)) return "not open yet";
    if (rights_full_q(p, code)) return "full";
    return "not for sale";
}
// policyrights._buy: buys (act) or proposes (suggest) landing rights; true when the month's turn is used
bool Game::rights_buy(const std::string& p, const std::string& key, const std::string& code, const std::string& reason, const std::string& subject,
                      const Value* plan, const std::string& md0) {
    std::string md = md0.empty() ? policy_mode(p, key) : md0;
    double price = landing_rights_price(code);
    std::string text = "buy landing rights at " + airport_label(code) + " for " + fmt_money(price);
    int mi = cur_month_index();
    auto month_mark = [&](const char* mk) {
        Value& pl = at(S("players"), p);
        const Value* v = get(pl, mk);
        if (v && v->is_number() && v->as_int() == mi) return false;
        put(pl, mk, Value(mi));
        return true;
    };
    // to-do 497: a policy buys rights without regard to the game's last day
    if (free_cash(p) < price) {
        if (month_mark("PolicyCashWait")) {
            std::string why = "not enough cash (" + fmt_money(price) + " needed)";
            std::string did = log_decision(p, key, md, Value(subject), text, "waiting: " + why, reason);
            tell(p, "Policy: landing rights at " + code + " wait: " + why + ".", did);
        }
        return true;
    }
    if (md == "suggest") {
        std::string did = log_decision(p, key, md, Value(subject), text, "proposed", reason);
        Value pv = plan ? *plan : Value(Object());
        put(pv, "Airport", Value(code)); put(pv, "Month", Value(mi));
        suggest(p, "Rights|" + code, key, upper_first(text), std::move(pv), did);
        return true;
    }
    std::string res = buy_landing_rights(p, code);
    if (starts_with(res, "Queued")) {
        std::string did = log_decision(p, key, md, Value(subject), text, "queued", reason);
        tell(p, "Policy: " + text + " (" + reason + ").", did);
        return true;
    }
    log_decision(p, key, md, Value(subject), text, "not done: " + res, reason);
    return false;
}
static Strs entry_keys(const std::vector<ListEntry>& entries) {
    std::map<std::string, int> seen; Strs out;
    for (const ListEntry& e : entries) {
        int n = ++seen[e.text];
        out.push_back(n == 1 ? e.text : e.text + "#" + std::to_string(n));
    }
    return out;
}
static std::string old_key(const std::string& k) {
    size_t i = 0;
    while (i < k.size() && isdigit((unsigned char)k[i])) i++;
    if (i > 0 && i < k.size() && k[i] == ':' && k.find('\n', i) == std::string::npos) return k.substr(i + 1);
    return k;
}
bool Game::buy_first(const std::string& p) { return buy_list(p, "BuyFirst", policy_mode(p, "BuyFirst"), policy_settings(p, "BuyFirst"), 0, "Buy these first"); }
bool Game::buy_also(const std::string& p) {
    const Value* rules = get(policy_order(p, "BuyAlso"), "Rules");
    if (!rules || rules->type() != Value::Arr) return false;
    const Array rs = rules->as_array();
    for (size_t i = 0; i < rs.size(); i++)
        if (str(rs[i], "Mode") != "off" && buy_list(p, "BuyAlso", str(rs[i], "Mode"), at(rs[i], "Settings"), (int)i + 1, "Buy also list " + std::to_string(i + 1))) return true;
    return false;
}
// policyrights._buy_list: one list of entries (Buy these first, or a Buy also list)
bool Game::buy_list(const std::string& p, const std::string& key, const std::string& md, const Value& st0, int also, const std::string& label) {
    const Value st = st0;
    auto state = [&]() -> Value& { return rights_state(p, also); };
    state();
    const Value* groups = get(policy_of(p), "Groups");
    static const Value NOGROUPS = Value(Object());
    std::vector<ListEntry> entries = list_entries(ss(st, "List", ""), groups ? *groups : NOGROUPS);
    std::string sub = also ? "list " + std::to_string(also) + " " : std::string();
    Strs ekeys = entry_keys(entries);
    std::set<std::string> keys(ekeys.begin(), ekeys.end());
    {
        Object done;
        for (const auto& e : at(state(), "Done").as_object()) done[old_key(e.first)] = e.second;
        Object keep;
        for (const auto& e : done) if (keys.count(e.first) && (e.second.as_string().empty() || rights_held_q(p, e.second.as_string()))) keep[e.first] = e.second;
        put(state(), "Done", Value(std::move(keep)));
        Array al;
        if (const Value* a = get(state(), "Alerted")) if (a->type() == Value::Arr) for (const Value& k : a->as_array()) if (keys.count(k.as_string())) al.push_back(k);
        put(state(), "Alerted", Value(std::move(al)));
    }
    auto state_is = [&](const char* k, const std::string& v) { const Value* x = get(state(), k); return x && x->type() == Value::Str && x->as_string() == v; };
    int mi = cur_month_index();
    size_t left = 0; Strs stuck;
    for (size_t i1 = 1; i1 <= entries.size(); i1++) {
        const ListEntry& e = entries[i1 - 1];
        const std::string& k = ekeys[i1 - 1];
        std::string entry_n = "entry " + std::to_string(i1);
        if (has(at(state(), "Done"), k)) continue;
        Strs unheld;
        for (const std::string& c : e.airports) if (!rights_held_q(p, c)) unheld.push_back(c);
        if (unheld.empty()) { put(at(state(), "Done"), k, Value("")); continue; }
        Strs free;
        for (const std::string& c : unheld) if (purchasable_q(p, c)) free.push_back(c);
        if (!free.empty()) {
            const std::string code = free[0];
            std::string reason = entry_n + " of " + label + ", " + e.text + ": " + (e.all ? "every airport of it, in order" : "its first airport you do not hold that is free");
            Strs skipped;
            for (const std::string& c : e.airports) { if (c == code) break; skipped.push_back(c + " " + rights_why_not(p, c)); }
            if (!skipped.empty()) reason += " (" + join(skipped, ", ") + ")";
            Object plan; plan["Entry"] = Value(k); plan["All"] = Value(e.all); plan["Also"] = also ? Value(also) : Value();
            Value pv(std::move(plan));
            if (rights_buy(p, key, code, reason, sub + entry_n, &pv, md)) {
                if (md == "act" && !queued_actions(p, "BuyRights").empty() && !e.all) put(at(state(), "Done"), k, Value(code));
                return true;
            }
            continue;
        }
        left++;
        Strs whys;
        for (const std::string& c : unheld) whys.push_back(c + " " + rights_why_not(p, c));
        std::string why = join(whys, ", ");
        bool all_full = true;
        for (const std::string& c : unheld) if (!rights_full_q(p, c)) all_full = false;
        if (all_full) stuck.push_back(why);
        std::string ak = "Alert|" + std::to_string(mi) + "|" + k;
        bool alerted_k = listed(state(), "Alerted", k);
        if (!e.alert.empty() && !computer_q(p) && (e.alert == "always" || !alerted_k || state_is("LastAlert", ak))) {
            if (!state_is("LastAlert", ak)) {
                put(state(), "LastAlert", Value(ak));
                if (!alerted_k) at(state(), "Alerted").as_array().push_back(Value(k));
                std::string text = entry_n + " of " + label + ", " + e.text + ", can buy nothing this month (" + why + ")";
                std::string did = log_decision(p, key, md, Value(sub + entry_n), "stop and ask", "asked", text);
                policy_ask(p, upper_first(text) + ": choose this month's landing rights yourself.", did);
            }
            return true;
        }
        std::string lk = "Pass|" + std::to_string(mi) + "|" + k;
        if (!state_is("LastPass", lk)) {
            put(state(), "LastPass", Value(lk));
            log_decision(p, key, md, Value(sub + entry_n), "pass the month on", "nothing bought for this entry", e.text + ": " + why + "; tried first again next month");
        }
    }
    if (!entries.empty() && left == stuck.size()) {
        std::string sig = join(ekeys, "|");
        if (is_true(get(state(), "Asked"))) put(state(), "Asked", Value(sig));
        if (sb(st, "AskWhenDone", false) && !state_is("Asked", sig) && !computer_q(p)) {
            put(state(), "Asked", Value(sig));
            std::string what = stuck.empty() ? "every entry of " + label + " is done" : label + " can buy nothing more: every entry is done or full (" + join(stuck, "; ") + ")";
            std::string did = log_decision(p, key, md, Value(sub + "list"), "stop and ask", "asked", what);
            policy_ask(p, upper_first(what) + ": extend the list or let the next rights order take over.", did);
            return false;
        }
    } else put(state(), "Asked", Value(false));
    return false;
}
static std::string single_entry_warning(const ListEntry& e, const Strs& needed) {
    static const char* WORDS[] = {"", "", "both", "all three", "all four", "all five", "all six", "all seven", "all eight"};
    std::string inner = join(e.airports, ", "), need;
    if (needed.size() == e.airports.size()) need = needed.size() >= 2 && needed.size() <= 8 ? WORDS[needed.size()] : "all " + std::to_string(needed.size());
    else need = needed.size() == 1 ? needed[0] : join(Strs(needed.begin(), needed.end() - 1), ", ") + " and " + needed.back();
    return "(" + inner + ") with only single parentheses buys only the first one available. Serve needs " + need + "; write either " + inner +
           " with no parentheses or ((" + inner + ")) with double parentheses.";
}
std::string Game::done_entry_note(const std::string& p, const std::string& city) {
    const Value polv = policy_of(p);
    const Value* groups = get(polv, "Groups");
    static const Value NOGROUPS = Value(Object());
    struct L { std::string label; Value st; int also; };
    std::vector<L> lists;
    lists.push_back(L{"Buy these first", at(at(at(polv, "Orders"), "BuyFirst"), "Settings"), 0});
    rights_state(p, 0);
    if (const Value* rules = get(at(at(polv, "Orders"), "BuyAlso"), "Rules")) if (rules->type() == Value::Arr)
        for (size_t i = 0; i < rules->as_array().size(); i++) { lists.push_back(L{"Buy also list " + std::to_string(i + 1), at(rules->as_array()[i], "Settings"), (int)i + 1}); rights_state(p, (int)i + 1); }
    for (const L& l : lists) {
        std::vector<ListEntry> entries = list_entries(ss(l.st, "List", ""), groups ? *groups : NOGROUPS);
        Strs ekeys = entry_keys(entries);
        for (size_t i = 0; i < entries.size(); i++) {
            const ListEntry& e = entries[i];
            const Value* done = get(rights_state(p, l.also), "Done");
            const Value* got = done ? get(*done, ekeys[i]) : nullptr;
            if (in(e.airports, city) && !e.all && e.airports.size() > 1 && got && !got->is_null() && got->as_string() != city) {
                std::string d = got->as_string().empty() ? std::string() : " (it bought " + got->as_string() + ")";
                return ". The entry (" + join(e.airports, ", ") + ") of " + l.label + " is already done" + d + ": " + single_entry_warning(e, {city});
            }
        }
    }
    return "";
}
bool Game::gateways(const std::string& p) {
    const Value st = policy_settings(p, "Gateways");
    std::string fr = ss(st, "From", "");
    if (!fr.empty()) {
        size_t dash_ = fr.find('-');
        int y = atoi(fr.substr(0, dash_).c_str()), m = atoi(fr.substr(dash_ + 1).c_str());
        Date d = cur_date();
        if (std::make_pair(d.y, d.m) < std::make_pair(y, m)) return false;
    }
    const Value* groups = get(policy_of(p), "Groups");
    static const Value NOGROUPS = Value(Object());
    std::vector<ListEntry> chains = list_entries(ss(st, "Chains", ""), groups ? *groups : NOGROUPS);
    sub_array(at(S("players"), p), "PolicyGatewaysFull");
    for (size_t i = 0; i < chains.size(); i++) {
        std::string chain_n = "chain " + std::to_string(i + 1);
        for (const std::string& code : chains[i].airports) {
            if (rights_held_q(p, code)) continue;
            if (purchasable_q(p, code))
                return rights_buy(p, "Gateways", code, chain_n + " of Gateways, " + chains[i].text + ": its next stepping stone you do not hold", chain_n, nullptr, "");
            if (rights_full_q(p, code) && !listed(at(S("players"), p), "PolicyGatewaysFull", code)) {
                at(at(S("players"), p), "PolicyGatewaysFull").as_array().push_back(Value(code));
                std::string did = log_decision(p, "Gateways", policy_mode(p, "Gateways"), Value(chain_n), "pass over " + code, "full",
                                               "both slots at " + code + " are taken; the chain goes on without it");
                tell(p, "Policy: Gateways passes over " + code + ": both its slots are taken.", did);
            }
        }
    }
    return false;
}

// ---------- Expand by range ----------
double Game::type_range(const std::string& t) const { return num(aircraft_type(t), "Range"); }
double Game::policy_reach(const std::string& p) const {
    std::set<std::string> types;
    for (const Value* a : aircraft_of(p)) types.insert(str(*a, "Type"));
    for (const Value* o : orders_of(p)) types.insert(str(*o, "Type"));
    double r = 0;
    for (const std::string& t : types) r = std::max(r, type_range(t));
    return r;
}
std::vector<std::string> Game::affordable_types(const std::string& p, double sp) const {
    Strs out;
    int yr = cur_date().y;
    for (const Value* a : aircraft_of(p)) if (!in(out, str(*a, "Type"))) out.push_back(str(*a, "Type"));
    for (const std::string& t : available_types(yr)) if (aircraft_price(t, yr) <= sp && !in(out, t)) out.push_back(t);
    return out;
}
double Game::affordable_reach(const std::string& p) {
    double r = 0;
    for (const std::string& t : affordable_types(p, spendable(p))) r = std::max(r, type_range(t));
    return r;
}
// policyfleet.reach_legs: {airport: legs} a new aircraft of range rng can reach from start, in the order found
ReachLegs Game::reach_legs(const std::vector<std::string>& aps, double rng, const std::string& start) const {
    ReachLegs seen;
    seen.order.push_back(start); seen.legs[start] = 0;
    for (size_t k = 0; k < seen.order.size(); k++) {
        const std::string x = seen.order[k];
        int n = seen.legs[x];
        if (n >= MAX_AIRPORTS - 1) continue;
        for (const std::string& y : aps) if (!seen.legs.count(y) && distance(x, y) <= rng) { seen.legs[y] = n + 1; seen.order.push_back(y); }
    }
    return seen;
}
bool Game::reaches_q(const ReachLegs& legs, double rng, const std::string& c) const {
    if (legs.legs.count(c)) return true;
    for (const std::string& x : legs.order) if (legs.legs.at(x) < MAX_AIRPORTS - 1 && distance(x, c) <= rng) return true;
    return false;
}
// methods.hub_scores: each open airport's hub value at range rng (power iteration of the market-weighted connectivity)
const std::map<std::string, double>& Game::hub_scores(double rng, double year) {
    std::pair<int64_t, int64_t> key((int64_t)rng, (int64_t)year);
    auto hit = hub_.find(key);
    if (hit != hub_.end()) return hit->second;
    Strs codes;
    for (const std::string& c : airport_order_) if (airport_open_q(c, (int)year)) codes.push_back(c);
    size_t n = codes.size();
    std::vector<double> m(n);
    for (size_t i = 0; i < n; i++) m[i] = xpow(std::max(0.0, market_size(codes[i], (double)(int64_t)year)), 0.5);
    std::vector<std::vector<std::pair<size_t, double>>> nb(n);
    for (size_t i = 0; i < n; i++) for (size_t j = 0; j < n; j++) if (j != i && distance(codes[i], codes[j]) <= rng) nb[i].push_back({j, m[i] * m[j]});
    std::vector<double> x(n, 1.0), y(n);
    for (int it = 0; it < 100; it++) {
        for (size_t i = 0; i < n; i++) { double s = 0.0; for (const auto& ow : nb[i]) s = s + ow.second * x[ow.first]; y[i] = x[i] + s; }
        double top = n ? y[0] : 0.0;
        for (size_t i = 1; i < n; i++) if (y[i] > top) top = y[i];
        if (top == 0.0) top = 1.0;
        for (size_t i = 0; i < n; i++) y[i] = y[i] / top;
        double d = 0.0;
        for (size_t i = 0; i < n; i++) d = std::max(d, std::fabs(y[i] - x[i]));
        x = y;
        if (d < 1e-9) break;
    }
    if (hub_.size() > 64) hub_.clear();
    std::map<std::string, double>& out = hub_[key];
    for (size_t i = 0; i < n; i++) out[codes[i]] = x[i];
    return out;
}

namespace {
struct Scored { double sc; std::string c; bool has_best; double v; std::string o, t; double price; bool near_usable; };
}

bool Game::expand_by_range(const std::string& p) {
    std::string code, reason;
    if (!expand_pick(p, code, reason)) return false;
    return rights_buy(p, "ExpandByRange", code, reason, code, nullptr, "");
}

static bool far_and_bridges(Game& g, const std::string& p, const Value& st, const Strs& own, std::vector<Scored>& scored, std::string& note);

bool Game::expand_pick(const std::string& p, std::string& code_out, std::string& reason_out) {
    const Value st = policy_settings(p, "ExpandByRange");
    const std::string md = policy_mode(p, "ExpandByRange");
    Strs own = held_airports(p);
    int64_t n_aircraft = (int64_t)aircraft_of(p).size();
    if (truthy(get(st, "MaxAirports"))) {
        double lim = num(st, "MaxAirports") + sd(st, "PerAircraft", 0.0) * (double)n_aircraft;
        Strs usable = effective_airports(p);
        if ((double)usable.size() >= lim) {
            log_once(p, "airports", "ExpandByRange", md, "airports",
                     std::to_string(usable.size()) + " usable airports, the most allowed (max_airports=" + std::to_string(inum(st, "MaxAirports")) + " per_aircraft=" +
                     gfmt(sd(st, "PerAircraft", 0.0)) + " with " + std::to_string(n_aircraft) + " aircraft; " + std::to_string((int64_t)own.size() - (int64_t)usable.size()) +
                     " more bought and still waiting do not count)");
            return false;
        }
    }
    bool quick = ss(st, "Estimate", "") == "quick";
    bool have_tryable = false; std::set<std::string> tryable;
    bool affordable = ss(st, "Reach", "") == "affordable";
    double rng = 0.0;
    int mi = cur_month_index();
    if (ss(st, "Rank", "") == "coverage") {
        Strs eff = effective_airports(p);
        std::set<std::string> usable(eff.begin(), eff.end()), flown, served;
        for (const Value* a : aircraft_of(p)) if (!opt_s(*a, "Route").empty()) flown.insert(str(*a, "Route"));
        for (const Value* r : routes_of(p)) if (flown.count(str(*r, "Id")) && str(*r, "Type") == "Periodic" && !truthy(get(*r, "Reposition")))
            for (const Value& c : at(*r, "Airports").as_array()) served.insert(c.as_string());
        std::set<std::string> ws;
        for (const std::string& c : own) if (!served.count(c) && usable.count(c)) ws.insert(c);
        rng = 0.0;
        for (const std::string& t : affordable_types(p, spendable(p))) rng = std::max(rng, type_range(t));
        Strs waiting, out_of_reach;
        for (const std::string& c : ws) {
            bool near = false;
            for (const std::string& o : own) if (o != c && distance(c, o) <= rng) near = true;
            (near ? waiting : out_of_reach).push_back(c);
        }
        if ((int)waiting.size() > COVERAGE_MAX_WAITING) {
            put(at(S("players"), p), "PolicyExpandWaits", Value(Array{Value(mi), list_value(waiting)}));
            log_once(p, "coverage", "ExpandByRange", md, "airports",
                     "rank=coverage waits: " + std::to_string(waiting.size()) + " airports whose rights you can use are not served yet (" + head8(waiting) +
                     (waiting.size() > 8 ? ", ..." : "") + "); it buys again when no more than " + std::to_string(COVERAGE_MAX_WAITING) + " wait" +
                     (!out_of_reach.empty() ? "; not counted, out of reach of every type you own or could buy (" + std::to_string((int64_t)rng) + " miles): " +
                                              head8(out_of_reach) + (out_of_reach.size() > 8 ? ", ..." : "") : std::string()));
            return false;
        }
    }
    bool anywhere = ss(st, "Reach", "") == "any";
    std::string rank = ss(st, "Rank", "profit");
    {
        static const char* METHODS[] = {"profit", "coverage", "population", "market", "hub_profit", "hub"};
        auto known = [&](const std::string& n) { for (const char* m : METHODS) if (n == m) return true; return false; };
        if (!known(rank)) {
            std::string pick;
            if (const Value* ms = get(config(), "Methods")) if (ms->type() == Value::Obj) pick = opt_s(*ms, "airport_rank");
            rank = known(pick) ? pick : "profit";
        }
    }
    bool pays = rank == "profit" || rank == "hub_profit";
    bool from_home = sb(st, "FromHome", true) && !anywhere;
    bool within = sb(st, "WithinReserve", false);
    double spend = within ? spendable(p) : free_cash(p);
    Strs types;
    if (!affordable) {
        std::set<std::string> ts;
        for (const Value* a : aircraft_of(p)) ts.insert(str(*a, "Type"));
        for (const Value* o : orders_of(p)) ts.insert(str(*o, "Type"));
        types.assign(ts.begin(), ts.end());
        rng = policy_reach(p);
        if ((types.empty() || rng <= 0) && !(anywhere && !pays)) return false;
    }
    std::map<std::string, int> counts = ai_pair_counts();
    auto count_of = [&](const std::string& a, const std::string& b) { auto it = counts.find(pair_key(a, b)); return it == counts.end() ? 0 : it->second; };
    const std::string home = home_base(p);
    std::map<std::string, ReachLegs> legs;
    std::function<const ReachLegs&(const std::string&)> legs_of = [&](const std::string& t) -> const ReachLegs& {
        auto it = legs.find(t);
        if (it == legs.end()) it = legs.emplace(t, reach_legs(own, type_range(t), home)).first;
        return it->second;
    };
    bool any_region = true; std::set<std::string> regs;
    {
        std::string rv = ss(st, "Regions", "any");
        if (rv == "home") { any_region = false; regs.insert(airport(home).region); }
        else if (rv != "any") {
            any_region = false;
            size_t a = 0;
            for (;;) { size_t b = rv.find(',', a); std::string x = strip(rv.substr(a, b == std::string::npos ? b : b - a)); if (!x.empty()) regs.insert(x); if (b == std::string::npos) break; a = b + 1; }
        }
    }
    auto region_ok = [&](const std::string& c) { return any_region || regs.count(airport(c).region) > 0; };
    bool have_usable = sb(st, "PreferUsable", true) && !anywhere;
    Strs usable;
    if (have_usable) for (const std::string& o : own) if (rights_effective_q(p, o)) usable.push_back(o);
    std::map<std::string, V3> seats;
    auto seats_of = [&](const std::string& t) -> const V3& {
        auto it = seats.find(t);
        if (it == seats.end()) it = seats.emplace(t, seats_from_split(t, at(at(S("players"), p), "DefaultSplit"))).first;
        return it->second;
    };
    std::vector<Scored> scored; Strs unreachable;
    int64_t over_reserve = 0;
    Strs owned_types;
    { std::set<std::string> ts; for (const Value* a : aircraft_of(p)) ts.insert(str(*a, "Type")); owned_types.assign(ts.begin(), ts.end()); }
    bool first_only = false;
    if (mi > 1) { first_only = true; for (const std::string& o : own) if (o != home) first_only = false; }
    Strs avail = available_airports(p);
    if (!advice_on()) {
        double rmax = rng;
        if (affordable) { rmax = 0; for (const std::string& t : affordable_types(p, spend)) rmax = std::max(rmax, type_range(t)); }
        std::vector<Pair> prs;
        for (const std::string& c : avail) if (region_ok(c)) for (const std::string& o : own) if (o != c && distance(c, o) <= rmax) prs.push_back({c, o});
        have_tryable = true;
        for (const Pair& x : shortlist(prs, 0)) tryable.insert(pair_key(x.first, x.second));
    }
    double year = (double)cur_date().y;
    double max_price = num(st, "MaxPrice");
    for (const std::string& c : avail) {
        if (!region_ok(c)) continue;
        double price = landing_rights_price(c);
        if (max_price && price > max_price) continue;
        if (within && price > spend) { over_reserve++; continue; }
        if (affordable) {
            types = affordable_types(p, spend - price);
            if (first_only && !owned_types.empty()) { Strs keep; for (const std::string& t : types) if (in(owned_types, t)) keep.push_back(t); types = keep; }
            rng = 0;
            for (const std::string& t : types) rng = std::max(rng, type_range(t));
        }
        double lo = num(st, "MinShare") * rng, hi = num(st, "MaxShare") * rng;
        double near = 1e12; bool hn = false;
        for (const std::string& o : own) { double d = distance(c, o); near = hn ? std::min(near, d) : d; hn = true; }
        if (!anywhere && !(lo - 1e-9 <= near && near <= hi + 1e-9)) continue;
        bool has_best = false; double bv = 0; std::string bo, bt;
        for (const std::string& t : types) {
            double r = type_range(t);
            const Strs* others = &own;
            if (from_home) {
                const ReachLegs& lg = legs_of(t);
                if (!reaches_q(lg, r, c)) continue;
                others = &lg.order;
            }
            for (const std::string& o : *others) {
                if (o != c && distance(c, o) <= r) {
                    if (have_tryable && !tryable.count(pair_key(c, o))) continue;
                    double v;
                    if (quick) v = ai_route_profit(c, o, t, seats_of(t), count_of(c, o), {});
                    else { std::map<std::string, int> oth; oth[pair_key(c, o)] = count_of(c, o); v = project_new_stops(p, {c, o}, t, 1, oth).profit; }
                    if (!has_best || v > bv) { has_best = true; bv = v; bo = o; bt = t; }
                }
            }
        }
        if (has_best || (anywhere && !pays)) {
            double sc;
            if (rank == "profit") sc = bv - price / 12.0;
            else if (rank == "coverage") {
                double pop = city_population(c, year);
                double cost = price - COVERAGE_LOSS_MONTHS * (has_best ? bv : 0.0);
                sc = cost <= 0 ? COVERAGE_PAYS + pop : pop * 1e6 / cost;
            }
            else if (rank == "population") sc = city_population(c, year);
            else if (rank == "market") sc = market_size(c, year);
            else {
                const std::map<std::string, double>& hs = hub_scores(rng, year);
                auto it = hs.find(c);
                double h = it == hs.end() ? 0.0 : it->second;
                sc = rank == "hub" ? h : (bv - price / 12.0) * (0.5 + 0.5 * h);
            }
            bool near_usable = !have_usable;
            if (have_usable) for (const std::string& o : usable) if (distance(c, o) <= rng + 1e-9) near_usable = true;
            scored.push_back(Scored{sc, c, has_best, bv, bo, bt, price, near_usable});
        } else if (from_home) {
            bool any = false;
            for (const std::string& o : own) for (const std::string& t : types) if (distance(c, o) <= type_range(t)) any = true;
            if (any) unreachable.push_back(c);
        }
    }
    std::vector<Scored> losing;
    for (const Scored& x : scored) if (pays && x.sc <= 0 && x.has_best) losing.push_back(x);
    {
        std::vector<std::pair<std::pair<bool, double>, Scored>> keyed;
        for (const Scored& x : scored) if (!pays || x.sc > 0) keyed.push_back({{!x.near_usable, -x.sc * taste(p, x.c)}, x});
        std::stable_sort(keyed.begin(), keyed.end(), [](const std::pair<std::pair<bool, double>, Scored>& a, const std::pair<std::pair<bool, double>, Scored>& b) { return a.first < b.first; });
        scored.clear();
        for (const auto& k : keyed) scored.push_back(k.second);
    }
    {
        const Value* gs = get(st, "GasStops");
        if (gs && gs->is_number() && gs->as_int() > 0) {
            bool any = false;
            for (const Scored& x : scored) if (x.has_best && x.v * COVERAGE_LOSS_MONTHS >= x.price) any = true;
            if (!any && gas_stop(p, st, own, code_out, reason_out)) return true;
        }
    }
    if (scored.empty() && !losing.empty()) {
        // policyrights._expand_found_nothing
        const Value* en = get(at(S("players"), p), "PolicyExpandNone");
        if (!(en && en->type() == Value::Arr && !en->as_array().empty() && en->as_array()[0].is_number() && en->as_array()[0].as_int() == mi)) {
            const Scored* top = &losing[0];
            for (const Scored& x : losing) if (x.sc > top->sc) top = &x;
            std::string msg = "Expand by range found " + std::to_string(losing.size()) + " airport" + (losing.size() == 1 ? "" : "s") +
                              " within reach, but every new route to them loses money: the best is " + top->c + "-" + top->o + " with a " + top->t + ", about " + fmt_money(top->v) +
                              " per month" + (quick ? " (quick estimate)" : "") + ", less a twelfth of the price (" + fmt_money(top->price / 12.0) + ")";
            std::string tip;
            if (!affordable) {
                std::set<std::string> have;
                for (const Value* a : aircraft_of(p)) have.insert(str(*a, "Type"));
                for (const Value* o : orders_of(p)) have.insert(str(*o, "Type"));
                bool found = false; double fg = 0; std::string fc, fo, ft;
                std::vector<Scored> ls = losing;
                std::stable_sort(ls.begin(), ls.end(), [](const Scored& a, const Scored& b) { return -a.sc < -b.sc; });
                if (ls.size() > 8) ls.resize(8);
                for (const Scored& x : ls) {
                    for (const std::string& t2 : affordable_types(p, spend - x.price)) {
                        if (have.count(t2)) continue;
                        double r = type_range(t2);
                        for (const std::string& o2 : own) {
                            if (o2 == x.c || distance(x.c, o2) > r) continue;
                            double gg;
                            if (quick) gg = ai_route_profit(x.c, o2, t2, seats_from_split(t2, at(at(S("players"), p), "DefaultSplit")), count_of(x.c, o2), {});
                            else { std::map<std::string, int> oth; oth[pair_key(x.c, o2)] = count_of(x.c, o2); gg = project_new_stops(p, {x.c, o2}, t2, 1, oth).profit; }
                            if (gg - x.price / 12.0 > 0 && (!found || gg > fg)) { found = true; fg = gg; fc = x.c; fo = o2; ft = t2; }
                        }
                    }
                }
                if (found) tip = "reach=affordable would also look at the types the cash above the Reserve could buy: a " + ft + " would pay on " + fc + "-" + fo +
                                 " (about " + fmt_money(fg) + " per month)";
            }
            if (tip.empty()) tip = "no type on sale that the cash above the Reserve could buy pays from your airports";
            msg += "; " + tip;
            put(at(S("players"), p), "PolicyExpandNone", Value(Array{Value(mi), Value(msg)}));
            log_once(p, "nopay", "ExpandByRange", md, "airports", msg);
        }
    }
    std::string note;
    {
        const Value* far = get(st, "Far");
        bool far_set = far && !(far->type() == Value::Str && far->as_string() == "any");
        if (anywhere && (far_set || sb(st, "Bridge", false))) far_and_bridges(*this, p, st, own, scored, note);
    }
    if (scored.empty() && pays && !anywhere) {
        // policyrights._pair_of_new_airports
        const Value* memo = get(at(S("players"), p), "PolicyPairPick");
        if (memo && truthy(*memo) && memo->as_array()[0].is_number() && memo->as_array()[0].as_int() == mi) {
            const Value& got = memo->as_array()[1];
            if (truthy(got) && in(available_airports(p), got.as_array()[0].as_string())) { code_out = got.as_array()[0].as_string(); reason_out = got.as_array()[1].as_string(); return true; }
        } else {
            std::vector<std::pair<std::string, double>> cands;
            for (const std::string& c : available_airports(p)) {
                if (!region_ok(c)) continue;
                double price = landing_rights_price(c);
                if ((max_price && price > max_price) || price > spend) continue;
                cands.push_back({c, price});
            }
            Strs all_types = affordable ? affordable_types(p, spend) : types;
            Value got;
            if (!all_types.empty()) {
                std::vector<std::pair<std::string, double>> firsts;
                for (const auto& cp : cands) {
                    bool ok = !from_home;
                    if (from_home) for (const std::string& t : all_types) if (reaches_q(legs_of(t), type_range(t), cp.first)) { ok = true; break; }
                    if (ok) firsts.push_back(cp);
                }
                struct F { double sc, v; std::string c, d, t; double both; };
                std::vector<F> found;
                for (const auto& cp : firsts) for (const auto& dp : cands) {
                    if (dp.first == cp.first || cp.second + dp.second > spend) continue;
                    Strs ts = affordable ? affordable_types(p, spend - cp.second - dp.second) : types;
                    for (const std::string& t : ts) {
                        double r = type_range(t);
                        if (distance(cp.first, dp.first) > r || (from_home && !reaches_q(legs_of(t), r, cp.first))) continue;
                        double v = ai_route_profit(cp.first, dp.first, t, seats_of(t), count_of(cp.first, dp.first), {});
                        found.push_back(F{v - (cp.second + dp.second) / 12.0, v, cp.first, dp.first, t, cp.second + dp.second});
                    }
                }
                std::stable_sort(found.begin(), found.end(), [](const F& a, const F& b) {
                    if (-a.sc != -b.sc) return -a.sc < -b.sc;
                    if (a.c != b.c) return a.c < b.c;
                    if (a.d != b.d) return a.d < b.d;
                    return a.t < b.t;
                });
                if (found.size() > (size_t)PAIR_TOP) found.resize(PAIR_TOP);
                bool hb = false; F best{};
                for (F f : found) {
                    if (!quick) {
                        std::map<std::string, int> oth; oth[pair_key(f.c, f.d)] = count_of(f.c, f.d);
                        f.v = project_new_stops(p, {f.c, f.d}, f.t, 1, oth).profit;
                        f.sc = f.v - f.both / 12.0;
                    }
                    if (f.sc > 0 && (!hb || f.sc > best.sc)) { hb = true; best = f; }
                }
                if (hb) {
                    std::string text = "no new route to an airport you hold pays, so a pair of new airports (to-do 320): best new route " + best.c + "-" + best.d + " with a " +
                                       best.t + ": about " + fmt_money(best.v) + " per month" + (quick ? " (quick estimate)" : "") + ", less a twelfth of both rights prices (" +
                                       fmt_money(best.both / 12.0) + "): " + fmt_money(best.sc) + "; " + best.c + " now, " + best.d + " next";
                    got = Value(Array{Value(best.c), Value(text)});
                }
            }
            bool have_got = !got.is_null();
            if (have_got) { code_out = got.as_array()[0].as_string(); reason_out = got.as_array()[1].as_string(); }
            put(at(S("players"), p), "PolicyPairPick", Value(Array{Value(mi), std::move(got)}));
            if (have_got) return true;
        }
    }
    if (scored.empty()) {
        if (over_reserve) {
            double cash = num(at(S("players"), p), "Cash");
            std::string t1 = "no airport within the Reserve (within_reserve=on): " + fmt_money(spend) + " left to spend above the Reserve (cash " + fmt_money(cash) +
                             ", less the Reserve " + fmt_money(cash_floor(p));
            t1 += ", purchases queued today " + fmt_money(committed_cash(p));
            t1 += " and income tax kept back " + fmt_money(tax_held(p)) + "); " + std::to_string(over_reserve) + " airport" + (over_reserve == 1 ? "" : "s") + " cost more";
            log_once(p, "reserve", "ExpandByRange", md, "airports", t1);
        }
        return false;
    }
    const Scored& s0 = scored[0];
    const std::string& code = s0.c;
    std::function<std::string(double)> shown;
    if (pays) shown = [](double x) { return fmt_money(x); };
    else if (rank == "coverage") shown = [](double x) {
        return x >= COVERAGE_PAYS ? int_commas(x - COVERAGE_PAYS) + " thousand people, the rights paid back within " + std::to_string(COVERAGE_LOSS_MONTHS) + " months"
                                  : float_commas(py_round(x, 1)) + " thousand people per $1 million"; };
    else if (rank == "population") shown = [](double x) { return int_commas(x) + " thousand people"; };
    else if (rank == "hub") shown = [](double x) { return fmt("hub value %.2f of the best-connected airport's 1.00", x); };
    else shown = [](double x) { return "market " + int_commas(x); };
    std::string route_text = "best new route " + code + "-" + s0.o + " with a " + s0.t + ": about " + fmt_money(s0.v) + " per month" + (quick ? " (quick estimate)" : "");
    std::string tail = s0.has_best ? ", " + route_text : std::string(", no route to it yet within your aircraft's range");
    std::string where = anywhere ? "still open anywhere" : "it can reach";
    std::string reason;
    if (rank == "profit") reason = route_text + ", less a twelfth of the price (" + fmt_money(s0.price / 12.0) + "): " + fmt_money(s0.sc);
    else if (rank == "hub_profit") {
        double base = s0.v - s0.price / 12.0;
        reason = route_text + ", less a twelfth of the price (" + fmt_money(s0.price / 12.0) + "), times " + fmt("%.2f", base ? s0.sc / base : 1.0) + " for how well connected " + code +
                 " is (rank=hub_profit): " + fmt_money(s0.sc);
    } else if (rank == "coverage") {
        reason = "the airport " + where + " that serves most new people for the money (" + shown(s0.sc) + "; rights " + fmt_money(s0.price) +
                 ((s0.has_best && s0.v < 0) ? ", plus " + std::to_string(COVERAGE_LOSS_MONTHS) + " months of its best route's loss of " + fmt_money(-s0.v) + " per month" : std::string()) +
                 "; " + (anywhere ? "reach=any, " : "") + "rank=coverage)" + tail;
    } else {
        reason = std::string("the ") + (rank == "population" ? "largest" : rank == "hub" ? "best-connected" : "biggest market") + " airport " + where + " (" + shown(s0.sc) + "; " +
                 (anywhere ? "reach=any, " : "") + "rank=" + rank + ")" + tail;
    }
    if (starts_with(note, "bridge"))
        reason = note + " (" + shown(s0.sc) + ")" + (s0.has_best ? ", best new route " + code + "-" + s0.o + " with a " + s0.t + ": about " + fmt_money(s0.v) + " per month" : std::string());
    else if (!note.empty()) reason = note + "; " + reason;
    if (!any_region) reason += "; regions: " + join(Strs(regs.begin(), regs.end()), ", ");
    bool any_not_near = false;
    for (const Scored& x : scored) if (!x.near_usable) any_not_near = true;
    if (have_usable && !s0.near_usable) reason += "; no candidate is within reach of an airport whose rights you can use now";
    else if (have_usable && any_not_near) reason += "; airports near only rights not yet usable come after those near usable ones";
    Strs runners;
    for (size_t i = 1; i < scored.size() && i < 4; i++) runners.push_back(scored[i].c + " (" + shown(scored[i].sc) + ")");
    if (!runners.empty()) reason += "; next: " + join(runners, ", ");
    if (!unreachable.empty()) {
        Strs u = unreachable;
        std::sort(u.begin(), u.end());
        Strs h(u.begin(), u.begin() + std::min<size_t>(6, u.size()));
        reason += "; passed over, in range of one of your airports but out of reach of your aircraft from " + home + ": " + join(h, ", ") +
                  (u.size() > 6 ? " and " + std::to_string(u.size() - 6) + " more" : std::string());
    }
    code_out = code; reason_out = reason;
    return true;
}

// policyrights._far_and_bridges (reach=any: far=N and bridge=on)
static bool far_and_bridges(Game& g, const std::string& p, const Value& st, const Strs& own, std::vector<Scored>& scored, std::string& note) {
    std::set<std::string> ts;
    for (const Value* a : g.aircraft_of(p)) ts.insert(str(*a, "Type"));
    for (const Value* o : g.orders_of(p)) ts.insert(str(*o, "Type"));
    Strs types(ts.begin(), ts.end());
    if (types.empty()) types = g.available_types(g.cur_date().y);
    std::set<double> ranges;
    for (const std::string& t : types) ranges.insert(g.type_range(t));
    const std::string home = g.home_base(p);
    auto reach = [&](const Strs& aps) {
        std::set<std::string> out;
        for (double r : ranges) { ReachLegs l = g.reach_legs(aps, r, home); out.insert(l.order.begin(), l.order.end()); }
        return out;
    };
    auto with = [&](const std::string& c) { Strs a = own; a.push_back(c); return reach(a); };
    std::set<std::string> now = reach(own);
    Strs far;
    for (const std::string& c : own) if (!now.count(c)) far.push_back(c);
    std::sort(far.begin(), far.end());
    double yr = (double)g.cur_date().y;
    std::map<std::string, bool> is_far;
    for (const Scored& x : scored) is_far[x.c] = !with(x.c).count(x.c);
    note.clear();
    if (sb(st, "Bridge", false) && !far.empty()) {
        std::vector<Scored> links;
        for (const Scored& x : scored) if (!is_far[x.c]) { std::set<std::string> r = with(x.c); bool any = false; for (const std::string& f : far) if (r.count(f)) any = true; if (any) links.push_back(x); }
        if (!links.empty()) {
            std::stable_sort(links.begin(), links.end(), [&](const Scored& a, const Scored& b) { return -g.city_population(a.c, yr) < -g.city_population(b.c, yr); });
            std::set<std::string> r = with(links[0].c);
            Strs got;
            for (const std::string& f : far) if (r.count(f)) got.push_back(f);
            note = "bridge: " + links[0].c + " brings " + join(got, ", ") + " within reach of your aircraft";
            std::set<std::string> lc;
            for (const Scored& x : links) lc.insert(x.c);
            for (const Scored& x : scored) if (!lc.count(x.c)) links.push_back(x);
            scored = links;
            return true;
        }
        auto dist = [&](const std::string& c) { double d = 0; bool h = false; for (const std::string& f : far) { double x = g.distance(c, f); d = h ? std::min(d, x) : x; h = true; } return d; };
        double gap = 1e12; bool hg = false;
        for (const std::string& a : now) for (const std::string& f : far) { double x = g.distance(a, f); gap = hg ? std::min(gap, x) : x; hg = true; }
        std::vector<Scored> steps;
        for (const Scored& x : scored) if (!is_far[x.c] && dist(x.c) < gap) steps.push_back(x);
        std::stable_sort(steps.begin(), steps.end(), [&](const Scored& a, const Scored& b) {
            double da = dist(a.c), db = dist(b.c);
            if (da != db) return da < db;
            return -g.city_population(a.c, yr) < -g.city_population(b.c, yr);
        });
        if (!steps.empty()) {
            note = "bridge: " + steps[0].c + ", " + f0_commas(dist(steps[0].c)) + " miles from " + join(far, ", ") + " (now " + f0_commas(gap) + " miles away), is the step that gets closest to it";
            std::set<std::string> lc;
            for (const Scored& x : steps) lc.insert(x.c);
            for (const Scored& x : scored) if (!lc.count(x.c)) steps.push_back(x);
            scored = steps;
            return true;
        }
    }
    const Value* cap = get(st, "Far");
    if (cap && cap->is_number() && (int64_t)far.size() >= cap->as_int()) {
        std::vector<Scored> kept;
        for (const Scored& x : scored) if (!is_far[x.c]) kept.push_back(x);
        if (kept.size() < scored.size())
            note = "far=" + std::to_string(cap->as_int()) + ": " + (far.empty() ? std::string("none held") : join(far, ", ")) + " out of reach already, so only airports your aircraft can reach";
        scored = kept;
    }
    return true;
}

// policyrights._gas_stop: an airport that lets a type reach a held airport in another region from the home base
bool Game::gas_stop(const std::string& p, const Value& st, const std::vector<std::string>& own0, std::string& code_out, std::string& reason_out) {
    int mi = cur_month_index();
    const Value* gs = get(st, "GasStops");
    int64_t n_max = gs && gs->is_number() ? gs->as_int() : 0;
    Strs own = own0;
    if (const Value* memo = get(at(S("players"), p), "PolicyGasStop"))
        if (truthy(*memo) && memo->as_array()[0].is_number() && memo->as_array()[0].as_int() == mi && memo->as_array()[1].as_int() == (int64_t)own.size()) {
            const Value& got = memo->as_array()[2];
            if (truthy(got) && in(available_airports(p), got.as_array()[0].as_string())) { code_out = got.as_array()[0].as_string(); reason_out = got.as_array()[1].as_string(); return true; }
            return false;
        }
    const std::string home = home_base(p);
    const std::string home_region = airport(home).region;
    std::set<std::string> tset;
    for (const Value* a : aircraft_of(p)) tset.insert(str(*a, "Type"));
    for (const Value* o : orders_of(p)) tset.insert(str(*o, "Type"));
    if (ss(st, "Reach", "") == "affordable") for (const std::string& t : affordable_types(p, spendable(p))) tset.insert(t);
    Strs types(tset.begin(), tset.end());
    double spend = sb(st, "WithinReserve", false) ? spendable(p) : free_cash(p);
    double max_price = num(st, "MaxPrice");
    Strs stones;
    for (const std::string& c : available_airports(p)) if ((!max_price || landing_rights_price(c) <= max_price) && landing_rights_price(c) <= spend) stones.push_back(c);
    std::set<std::string> owned(own.begin(), own.end());
    double yr = (double)cur_date().y;
    std::map<std::string, int> counts = ai_pair_counts();
    auto count_of = [&](const std::string& a, const std::string& b) { auto it = counts.find(pair_key(a, b)); return it == counts.end() ? 0 : it->second; };
    const Value split = at(at(S("players"), p), "DefaultSplit");
    struct Need { std::string f; Strs need, path; };
    auto paths = [&](double r) {
        std::map<std::string, std::pair<int, int>> cost; std::map<std::string, std::string> prev;
        cost[home] = {0, 0};
        Strs todo{home}, nodes = own;
        nodes.insert(nodes.end(), stones.begin(), stones.end());
        while (!todo.empty()) {
            std::stable_sort(todo.begin(), todo.end(), [&](const std::string& a, const std::string& b) { return cost[a] < cost[b]; });
            std::string x = todo.front(); todo.erase(todo.begin());
            std::pair<int, int> cx = cost[x];
            if (cx.second >= MAX_AIRPORTS - 1) continue;
            for (const std::string& y : nodes) {
                if (y == x || distance(x, y) > r) continue;
                std::pair<int, int> cy(cx.first + (owned.count(y) ? 0 : 1), cx.second + 1);
                if (cy.first > n_max) continue;
                auto it = cost.find(y);
                if (it == cost.end() || cy < it->second) {
                    cost[y] = cy; prev[y] = x;
                    if (!in(todo, y)) todo.push_back(y);
                }
            }
        }
        ReachLegs now = reach_legs(own, r, home);
        std::vector<Need> out;
        for (const std::string& f : own) {
            if (now.legs.count(f) || !cost.count(f) || airport(f).region == home_region) continue;
            bool dup = false;
            for (const Need& n : out) if (n.f == f) dup = true;
            if (dup) continue;
            Strs path; std::string x = f;
            for (;;) { path.push_back(x); auto it = prev.find(x); if (it == prev.end()) break; x = it->second; }
            std::reverse(path.begin(), path.end());
            Strs need;
            for (const std::string& c : path) if (!owned.count(c)) need.push_back(c);
            if (!need.empty()) out.push_back(Need{f, need, path});
        }
        return out;
    };
    auto value = [&](const std::string& t, const std::string& f, const Strs* line, double& out) {
        double r = type_range(t);
        V3 seats = seats_from_split(t, split);
        bool have = false; double best = 0;
        for (const std::string& x : own) if (x != f && distance(f, x) <= r) {
            double v = ai_route_profit(f, x, t, seats, count_of(f, x), {});
            best = have ? std::max(best, v) : v; have = true;
        }
        if (line && !line->empty()) {
            Strs via(line->begin() + 1, line->end() - 1);
            double v = ai_route_profit((*line)[0], f, t, seats, count_of((*line)[0], f), via);
            best = have ? std::max(best, v) : v; have = true;
        }
        if (!have) return false;
        out = best / aircraft_price(t, cur_date().y);
        return true;
    };
    std::vector<double> ranges;
    for (const std::string& t : types) if (std::find(ranges.begin(), ranges.end(), type_range(t)) == ranges.end()) ranges.push_back(type_range(t));
    std::map<double, std::vector<Need>> need_of; std::map<double, ReachLegs> reach_now;
    for (double r : ranges) need_of[r] = paths(r);
    for (double r : ranges) reach_now[r] = reach_legs(own, r, home);
    typedef std::tuple<double, double, int, double> Key;
    bool have_best = false; Key bkey; std::string bg, bt; Strs bfs; int bstops = 0;
    for (const std::string& t : types) {
        double r = type_range(t);
        struct Op { std::string f; int k; double v; };
        std::vector<std::pair<std::string, std::vector<Op>>> opened;
        for (const Need& nd : need_of[r]) {
            double v;
            if (!value(t, nd.f, &nd.path, v) || v <= 0) continue;
            bool hn = false; double mx = 0;
            for (const std::string& u : types) if (reach_now[type_range(u)].legs.count(nd.f)) { double x; if (value(u, nd.f, nullptr, x)) { mx = hn ? std::max(mx, x) : x; hn = true; } }
            if (hn && mx >= v) continue;
            bool had = false;
            for (auto& o : opened) if (o.first == nd.need[0]) { o.second.push_back(Op{nd.f, (int)nd.need.size(), v}); had = true; }
            if (!had) opened.push_back({nd.need[0], {Op{nd.f, (int)nd.need.size(), v}}});
        }
        if (opened.empty()) continue;
        double tv = 0; bool ht = false;
        for (const auto& o : opened) for (const Op& x : o.second) { tv = ht ? std::max(tv, x.v) : x.v; ht = true; }
        for (const auto& o : opened) {
            double people = 0.0; int stops = 0; bool hs = false;
            for (const Op& x : o.second) { people = people + city_population(x.f, yr); stops = hs ? std::min(stops, x.k) : x.k; hs = true; }
            Key key(-tv, -people, stops, landing_rights_price(o.first));
            if (!have_best || key < bkey) {
                have_best = true; bkey = key; bg = o.first; bt = t; bstops = stops;
                bfs.clear();
                for (const Op& x : o.second) bfs.push_back(x.f);
                std::sort(bfs.begin(), bfs.end());
            }
        }
    }
    Value got;
    if (have_best) {
        std::string text = "gas stop (gas_stops=" + std::to_string(n_max) + "): " + bg + " lets a " + bt + " (range " + num_commas(at(aircraft_type(bt), "Range")) + " miles) reach " +
                           head8(bfs) + (bfs.size() > 8 ? " and " + std::to_string(bfs.size() - 8) + " more" : std::string()) + " from " + home +
                           (bstops == 1 ? std::string() : ", the first of " + std::to_string(bstops) + " stops it needs") + "; of your types it would serve " +
                           (bfs.size() == 1 ? "it" : "them") + " best for its price (the computers' quick estimate)";
        got = Value(Array{Value(bg), Value(text)});
        code_out = bg; reason_out = text;
    }
    put(at(S("players"), p), "PolicyGasStop", Value(Array{Value(mi), Value((int64_t)own.size()), std::move(got)}));
    return have_best;
}

// ---------- Auctions ----------
void Game::auctions_order(const std::string& p) {
    std::string md = policy_mode(p, "Auctions");
    if (md == "off") return;
    const Value st = policy_settings(p, "Auctions");
    if (!turn_due(p, "Auctions", inum(st, "Every"))) return;
    Strs ids;
    for (const auto& e : S("auctions").as_object()) {
        const Value& a = e.second;
        if (str(a, "Status") != "Open" || !in(eligible_bidders(str(a, "Id")), p)) continue;
        bool responded = listed(a, "Passed", p);
        for (const Value& b : at(a, "Bids").as_array()) if (b.as_array()[0].as_string() == p) responded = true;
        if (!responded) ids.push_back(str(a, "Id"));
    }
    for (const std::string& id : ids) {
        const Value auc = at(S("auctions"), id);
        const std::string code = str(auc, "Airport");
        Strs own = held_airports(p);
        double rng = affordable_reach(p);
        bool inside = false;
        for (const std::string& o : own) if (distance(code, o) <= rng) inside = true;
        double share = inside ? num(st, "InReach") : num(st, "OutOfReach");
        double value = landing_rights_price(code) * share;
        int64_t bid = py_round_int(std::min(value, spendable(p)));
        double bank = num(auc, "BankBid");
        std::string why = code + " is " + (inside ? "within" : "out of") + " your reach (" + f0_commas(rng) + " miles): up to " + gfmt(share) + " of its rights price " +
                          fmt_money(landing_rights_price(code)) + ", at most the cash above the Reserve (" + fmt_money(spendable(p)) + "); the bank bids " + fmt_money(bank);
        bool bids = (double)bid > bank;
        std::string text = bids ? "bid " + fmt_money((double)bid) + " for the landing rights at " + code : "pass in the auction of the landing rights at " + code;
        if (md == "suggest") {
            std::string key = "Auction|" + id;
            if (suggested_q(p, key) || skipped_q(p, key)) continue;
            std::string did = log_decision(p, "Auctions", md, Value(code), text, "proposed", why);
            Object plan; plan["Auction"] = Value(id); plan["Bid"] = bids ? Value(bid) : Value();
            suggest(p, key, "Auctions", upper_first(text), Value(std::move(plan)), did);
            continue;
        }
        std::string res = bids ? place_bid(p, id, (double)bid) : pass_auction(p, id);
        std::string did = log_decision(p, "Auctions", md, Value(code), text, res, why);
        tell(p, "Policy: " + text + ".", did);
    }
}

}  // namespace asim
