#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

namespace asim {

const char* const STATE_PARTS[16] = {"config", "clock", "players", "rights", "aircraft", "routes", "queue", "auctions",
                                     "economy", "counters", "messages", "ledger", "stats", "history", "orders", "analysis"};

std::string read_file(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + path);
    std::stringstream ss; ss << f.rdbuf(); return ss.str();
}
bool file_exists(const std::string& path) { std::ifstream f(path); return (bool)f; }

static std::vector<Point> points(const Value& v) {
    std::vector<Point> out;
    for (const Value& p : v.as_array()) out.push_back(Point{p.as_array()[0].as_double(), p.as_array()[1].as_double()});
    return out;
}

void Game::load_static_data(const std::string& dir) {
    Value airports = parse(read_file(dir + "/airports.json"));
    airports_.clear(); airport3_.clear(); airport_no_.clear(); airport_order_.clear(); distance_cache_.clear();
    for (const Value& a : airports.as_array()) {
        const Object& o = a.as_object();
        Airport ap;
        ap.code = o.find("Code")->as_string(); if (const Value* nm = o.find("Name")) ap.name = nm->as_string(); ap.region = o.find("Region")->as_string();
        ap.lat = o.find("Lat")->as_double(); ap.lon = o.find("Lon")->as_double(); ap.opens = (int)o.find("Opens")->as_int();
        ap.pop = ap.real_pop = points(*o.find("Pop")); ap.income = ap.real_income = points(*o.find("Income"));
        ap.idx = (int)airport_order_.size();
        airport_order_.push_back(ap.code);
        airports_[ap.code] = std::move(ap);
    }
    catalogue_ = parse(read_file(dir + "/aircraft.json"));
    cpi_.clear(); us_income_.clear(); border_.clear(); border_income_.clear();
    Value cpi = parse(read_file(dir + "/cpi.json"));
    for (const auto& e : cpi.as_object()) cpi_[std::stoi(e.first)] = e.second.as_double();
    fuel_.clear(); labor_.clear();
    if (file_exists(dir + "/fuel_price.json")) {
        Value fp = parse(read_file(dir + "/fuel_price.json"));
        const Value* pr = fp.as_object().find("Prices");
        if (pr && pr->type() == Value::Obj) for (const auto& e : pr->as_object()) fuel_[std::stoi(e.first)] = e.second.as_double();
    }
    if (file_exists(dir + "/labor_cost.json")) {
        Value lc = parse(read_file(dir + "/labor_cost.json"));
        const Value* pe = lc.as_object().find("PerEmployee");
        if (pe && pe->type() == Value::Obj) for (const auto& e : pe->as_object()) labor_[std::stoi(e.first)] = e.second.as_double();
    }
    Value us = parse(read_file(dir + "/us_income.json"));
    for (const auto& e : us.as_object().find("Index")->as_object()) us_income_[std::stoi(e.first)] = e.second.as_double();
    for (int which = 0; which < 2; which++) {       // to-do 467: the second table is fitted with the income threshold
        const std::string file = dir + (which ? "/border_factors_income.json" : "/border_factors.json");
        if (!file_exists(file)) continue;
        Value bf = parse(read_file(file));
        const Value* flows = bf.as_object().find("Flows");
        if (flows && flows->type() == Value::Obj)
            for (const auto& f : flows->as_object()) {
                std::vector<Point> pts;
                for (const auto& e : f.second.as_object()) pts.push_back(Point{(double)std::stoi(e.first), e.second.as_double()});
                std::sort(pts.begin(), pts.end(), [](const Point& a, const Point& b) { return a.t < b.t || (a.t == b.t && a.v < b.v); });
                (which ? border_income_ : border_)[f.first] = std::move(pts);
            }
    }
    hist_ = {};
    if (file_exists(dir + "/other_airlines.json")) {
        Value h = parse(read_file(dir + "/other_airlines.json"));
        auto num = [](const Value& t) { std::map<int, double> m; for (const auto& e : t.as_object()) m[std::stoi(e.first)] = e.second.as_double(); return m; };
        hist_.us = num(at(h, "US"));
        for (const auto& e : at(h, "Flows").as_object()) hist_.flows[e.first] = {e.second.as_array()[0].as_double(), e.second.as_array()[1].as_double()};
        hist_.y0 = (int)at(h, "FlowYears").as_array()[0].as_int(); hist_.y1 = (int)at(h, "FlowYears").as_array()[1].as_int();
        hist_.nonus = num(at(h, "WorldLessNorthAmerica"));
        hist_.nonus[1946] = hist_.nonus.at(1950) * hist_.us.at(1946) / hist_.us.at(1950);
        hist_.pax_world = num(at(at(h, "PassengersMillions"), "World")); hist_.pax_us = num(at(at(h, "PassengersMillions"), "US"));
        for (const auto& e : hist_.pax_world) if (hist_.pax_us.count(e.first)) hist_.pax_nonus[e.first] = e.second - hist_.pax_us.at(e.first);
        hist_.seats = num(at(h, "SeatsPerAircraft"));
    }
}

void Game::bind_parts() const {
    for (int i = 0; i < 16; i++) {
        if (part_slot(STATE_PARTS[i]) != i) throw std::logic_error("part_slot");
        part_ptr_[i] = const_cast<Value*>(&parts_.at(STATE_PARTS[i]));
    }
    part_owner_ = this;
}

std::unique_ptr<Game> Game::reader() const {
    if (part_owner_ != this) bind_parts();
    std::unique_ptr<Game> g(new Game(*this));          // the remembered tables; not the parts (PartMap), not shortest_line's answers
    for (int i = 0; i < 16; i++) g->part_ptr_[i] = part_ptr_[i];
    g->part_owner_ = g.get();
    g->pool_.reset(); g->par_ = false; g->hold_ = nullptr;
    g->market_fast_.clear(); for (int& t : g->market_fast_tag_) t = 0; g->market_fast_next_ = 0;
    return g;
}

void Game::share_out(Readers& rd, int count, const std::function<void(Game&, int)>& f) {
    if (count <= 0) return;
    if (!pool_ || par_ || count < 2 || pool_->threads() < 2) { for (int i = 0; i < count; i++) f(*this, i); return; }
    static const bool check = getenv("ASIM_READER_CHECK") != nullptr;      // tests: the readers change nothing in the game
    std::string before;
    if (check) for (int i = 0; i < 16; i++) before += dump(S(STATE_PARTS[i]));
    if (part_owner_ != this) bind_parts();
    {   // readers made now copy the route index: it is brought up to date here once (on all the cores), not in each reader
        bool fresh = (int)rd.list.size() < pool_->threads();
        for (const Readers::One& e : rd.list) if (e.stale) fresh = true;
        if (fresh) route_index();
    }
    pool_->run(count, [&](int i) {
        Readers::One* e = nullptr;
        const std::thread::id id = std::this_thread::get_id();
        { std::lock_guard<std::mutex> l(rd.m); for (Readers::One& x : rd.list) if (x.id == id) { e = &x; break; } }
        if (!e) { std::lock_guard<std::mutex> l(rd.m); rd.list.push_back(Readers::One{id, nullptr, true}); e = &rd.list.back(); }
        if (e->stale) {
            std::unique_ptr<Game> u = reader();
            if (e->g) u->market_cache_ = std::move(e->g->market_cache_);      // the markets of the same day do not change
            e->g = std::move(u); e->stale = false;
        }
        Game* g = e->g.get();
        f(*g, i);
    });
    if (check) {
        std::string after;
        for (int i = 0; i < 16; i++) after += dump(S(STATE_PARTS[i]));
        if (after != before) throw std::logic_error("a reader changed the game (to-do 542)");
    }
}

void Game::load_state(const std::string& dir, const std::string& base) {
    parts_.clear(); part_owner_ = nullptr; conn_cfg_have_ = false; hot_have_ = false;
    for (const char* p : STATE_PARTS) {
        std::string path = dir + "/" + (base.empty() ? std::string(p) : base + "_" + p) + ".json";
        if (!file_exists(path)) { if (std::string(p) == "orders" || std::string(p) == "analysis") { parts_[p] = Value(Object()); continue; } throw std::runtime_error("no " + path); }
        parts_[p] = parse(read_file(path));
    }
}

// Python's random.Random(seed).shuffle: the Mersenne Twister seeded from a whole number as CPython seeds it, and the
// shuffle of Lib/random.py (from the end, each place swapped with one drawn at or before it)
namespace {
struct PyRandom {
    uint32_t mt[624]; int idx = 624;
    void init_genrand(uint32_t s) { mt[0] = s; for (int i = 1; i < 624; i++) mt[i] = 1812433253U * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i; idx = 624; }
    explicit PyRandom(uint64_t seed) {
        std::vector<uint32_t> key{(uint32_t)(seed & 0xffffffffU)};
        if (seed >> 32) key.push_back((uint32_t)(seed >> 32));
        init_genrand(19650218U);
        size_t i = 1, j = 0, n = key.size();
        for (size_t k = std::max<size_t>(624, n); k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525U)) + key[j] + (uint32_t)j;
            i++; j++;
            if (i >= 624) { mt[0] = mt[623]; i = 1; }
            if (j >= n) j = 0;
        }
        for (size_t k = 623; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941U)) - (uint32_t)i;
            i++;
            if (i >= 624) { mt[0] = mt[623]; i = 1; }
        }
        mt[0] = 0x80000000U;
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
    uint32_t below(uint32_t n) {
        int k = 0; for (uint32_t x = n; x; x >>= 1) k++;
        uint32_t r = next32() >> (32 - k);
        while (r >= n) r = next32() >> (32 - k);
        return r;
    }
    template <class T> void shuffle(std::vector<T>& x) { for (size_t i = x.size(); i-- > 1;) std::swap(x[i], x[below((uint32_t)i + 1)]); }
};
}  // namespace

// data.apply_world: the airports' (Pop, Income) pairs dealt out by the save's WorldShuffle and WorldSeed
void Game::apply_world() {
    for (auto& e : airports_) { e.second.pop = e.second.real_pop; e.second.income = e.second.real_income; }
    shuffled_ = false;
    const Value* ws = config().as_object().find("WorldShuffle");
    std::string mode = ws && ws->type() == Value::Str ? ws->as_string() : "off";
    if (mode != "region" && mode != "world") return;
    shuffled_ = true;
    int start = (int)cfg("StartDate").as_array()[0].as_int();
    std::set<std::string> fixed;
    if (const Value* wf = config().as_object().find("WorldFixed")) if (wf->type() == Value::Arr) for (const Value& c : wf->as_array()) fixed.insert(c.as_string());
    const Value* sd = config().as_object().find("WorldSeed");
    int64_t seed = sd ? sd->as_int() : 1;
    std::map<std::string, std::vector<std::string>> groups;          // sorted group names, each with its airports in sorted order
    std::vector<std::string> codes = airport_order_;
    std::sort(codes.begin(), codes.end());
    for (const std::string& c : codes) {
        const Airport& a = airports_.at(c);
        if (fixed.count(c) || a.opens > start || a.real_pop.front().t > start + 10 || a.real_income.front().t > start + 10) continue;
        groups[mode == "region" ? a.region : "World"].push_back(c);
    }
    PyRandom rng((uint64_t)(seed < 0 ? -seed : seed));
    for (auto& g : groups) {
        std::vector<std::string> src = g.second;
        rng.shuffle(src);
        for (size_t i = 0; i < src.size(); i++) {
            Airport& a = airports_.at(g.second[i]); const Airport& f = airports_.at(src[i]);
            a.pop = f.real_pop; a.income = f.real_income;
        }
    }
}

void Game::save_state(const std::string& dir, const std::string& base) const {
    for (const char* p : STATE_PARTS) {
        std::string path = dir + "/" + (base.empty() ? std::string(p) : base + "_" + p) + ".json";
        std::ofstream f(path, std::ios::binary);
        if (!f) throw std::runtime_error("cannot write " + path);
        f << dump(parts_.at(p));
    }
}

const Value& Game::cfg(std::string_view k1) const {
    const Value* v = config().as_object().find(k1);
    if (!v) throw std::runtime_error("no setting " + std::string(k1));
    return *v;
}
const Value& Game::cfg(std::string_view k1, std::string_view k2) const {
    const Value* v = cfg(k1).as_object().find(k2);
    if (!v) throw std::runtime_error("no setting " + std::string(k1) + "." + std::string(k2));
    return *v;
}

const Airport& Game::airport(const std::string& code) const {
    if (code.size() == 3) {
        const unsigned a = (unsigned char)code[0] - 'A', b = (unsigned char)code[1] - 'A', c = (unsigned char)code[2] - 'A';
        if (a < 26 && b < 26 && c < 26) {
            if (airport3_.empty()) {
                airport3_.assign(26 * 26 * 26, nullptr);
                std::vector<int16_t> nos(26 * 26 * 26, (int16_t)-1);
                for (const auto& e : airports_) {
                    const std::string& k = e.first;
                    if (k.size() == 3 && (unsigned)(k[0] - 'A') < 26 && (unsigned)(k[1] - 'A') < 26 && (unsigned)(k[2] - 'A') < 26)
                        { airport3_[((k[0] - 'A') * 26 + (k[1] - 'A')) * 26 + (k[2] - 'A')] = &e.second; nos[((k[0] - 'A') * 26 + (k[1] - 'A')) * 26 + (k[2] - 'A')] = (int16_t)e.second.idx; }
                }
                airport_no_ = std::move(nos);
            }
            if (const Airport* hit = airport3_[(a * 26 + b) * 26 + c]) return *hit;
        }
    }
    auto it = airports_.find(code);
    if (it == airports_.end()) throw std::runtime_error("no airport " + code);
    return it->second;
}

double Game::distance(const std::string& a, const std::string& b) const {
    const size_t n = airports_.size();
    {   // speed: the distance already worked out, found by the two airports' numbers alone
        const int ia = airport_no(a), ib = airport_no(b);
        if (ia >= 0 && ib >= 0 && distance_cache_.size() == n * n) { const double d = distance_cache_[(size_t)ia * n + ib]; if (d >= 0.0) return d; }
    }
    const Airport& pa = airport(a); const Airport& pb = airport(b);
    if (distance_cache_.size() != n * n) distance_cache_.assign(n * n, -1.0);
    double& slot = distance_cache_[(size_t)pa.idx * n + pb.idx];
    if (slot >= 0.0) return slot;
    const double RAD = 0.017453292519943295, EARTH_RADIUS_MILES = 3958.8;
    double la1 = pa.lat * RAD, lo1 = pa.lon * RAD, la2 = pb.lat * RAD, lo2 = pb.lon * RAD;
    double s1 = xsin((la2 - la1) / 2);
    double s2 = xsin((lo2 - lo1) / 2);
    double h = s1 * s1 + xcos(la1) * xcos(la2) * s2 * s2;
    return slot = 2.0 * EARTH_RADIUS_MILES * xasin(std::min(1.0, std::sqrt(h)));
}

double Game::cpi_value(int y) const {
    auto it = cpi_.find(y);
    if (it != cpi_.end()) return it->second;
    int lo = cpi_.begin()->first, hi = cpi_.rbegin()->first;
    if (y < lo) return cpi_.begin()->second;
    return cpi_.rbegin()->second * xpow(1 + cfg("Economy", "InflationAfterData").as_double(), (double)(y - hi));
}
double Game::price_level(int y) const { return cpi_value(y) / cpi_value(MODEL_YEAR); }

double interp_log(const std::vector<Point>& pts, double t) {
    size_t n = pts.size();
    if (n == 1) return pts[0].v;
    size_t k;
    if (t <= pts[0].t) k = 0;
    else if (t >= pts[n - 1].t) k = n - 2;
    else { k = 0; for (size_t i = 0; i + 1 < n; i++) if (pts[i].t <= t) k = i; }
    double t1 = pts[k].t, v1 = pts[k].v, t2 = pts[k + 1].t, v2 = pts[k + 1].v;
    return v1 * xexp(xlog(v2 / v1) * (t - t1) / (t2 - t1));
}

double Game::pop_at(const std::vector<Point>& pts, double t) const {
    size_t n = pts.size();
    if (n < 2 || t <= pts[n - 1].t) return interp_log(pts, t);
    double t1 = pts[n - 2].t, v1 = pts[n - 2].v, t2 = pts[n - 1].t, v2 = pts[n - 1].v;
    double g = xlog(v2 / v1) / (t2 - t1);
    double h = 15.0;
    if (const Value* e = config().as_object().find("Economy"))
        if (e->type() == Value::Obj) if (const Value* x = e->as_object().find("GrowthHalfLifeYears")) h = x->as_double();
    if (h <= 0) return v2;
    double k = xlog(2.0) / h;
    return v2 * xexp(g * (1.0 - xexp(-k * (t - t2))) / k);
}

double ratio_at(const std::vector<Point>& pts, double t) {
    if (t <= pts.front().t) return pts.front().v;
    if (t >= pts.back().t) return pts.back().v;
    return interp_log(pts, t);
}

double Game::us_growth(double t) const {
    double g = 1 + cfg("Economy", "USRealGrowth").as_double();
    if (us_income_.empty()) return xpow(g, t - MODEL_YEAR);
    int lo = us_income_.begin()->first, hi = us_income_.rbegin()->first;
    if (t <= lo) return us_income_.begin()->second;
    if (t >= hi) return us_income_.rbegin()->second * xpow(g, t - hi);
    int y = (int)std::floor(t);
    return us_income_.at(y) * xpow(us_income_.at(y + 1) / us_income_.at(y), t - y);
}

double Game::city_population(const std::string& code, double t, bool real) const {
    const Airport& a = airport(code);
    return pop_at(real ? a.real_pop : a.pop, t);
}
double Game::city_income(const std::string& code, double t, bool real) const {
    const Airport& a = airport(code);
    return ratio_at(real ? a.real_income : a.income, t) * us_growth(t);
}

double Game::cycle_factor(const std::string& code) const {
    const Value* v = economy().as_object().find("Cycle")->as_object().find(airport(code).region);
    return xexp(v ? v->as_double() : 0.0);
}
double Game::activity_factor(const std::string& code) const {
    const Value* v = economy().as_object().find("Activity")->as_object().find(code);
    return 1.0 + cfg("Demand", "ActivityEffect").as_double() * xlog(1.0 + (v ? v->as_double() : 0.0) / 100.0);
}

std::string flow_of(const std::string& ri, const std::string& rj) {
    static const std::set<std::string> ASIA = {"EastAsia", "SoutheastAsia", "SouthAsia", "MiddleEast", "Pacific"};
    static const std::set<std::string> EUROPE = {"WesternEurope", "EasternEurope"};
    std::set<std::string> s = {ri, rj};
    auto in = [](const std::set<std::string>& a, const std::string& x) { return a.count(x) > 0; };
    auto subset = [&](const std::set<std::string>& big) { for (const auto& x : s) if (!big.count(x)) return false; return true; };
    auto as_or_oc = [&](const std::string& o) { return in(ASIA, o) || o == "Oceania"; };
    const std::string NA = "NorthAmerica";
    if (s.size() == 1 && in(s, NA)) return "NA";
    if (in(s, NA)) {
        std::string o; for (const auto& x : s) if (x != NA) o = x;
        return o == "LatinAmerica" ? "NA-LA" : in(EUROPE, o) ? "NA-EU" : as_or_oc(o) ? "NA-AS" : "OT";
    }
    if (subset(EUROPE)) return "EU-EU";
    bool any_eu = false; for (const auto& x : s) if (in(EUROPE, x)) any_eu = true;
    if (any_eu) {
        std::string o; for (const auto& x : s) if (!in(EUROPE, x)) o = x;
        return o == "LatinAmerica" ? "EU-LA" : o == "Africa" ? "EU-AF" : as_or_oc(o) ? "EU-AS" : "OT";
    }
    if (subset(ASIA)) return "AS";
    if (s == std::set<std::string>{"Africa"} || s == std::set<std::string>{"Africa", "MiddleEast"}) return "AF";
    bool any_as = false; for (const auto& x : s) if (in(ASIA, x)) any_as = true;
    if (subset({"Oceania", "Pacific"}) || (in(s, "Oceania") && any_as)) return "OC";
    if (s == std::set<std::string>{"LatinAmerica"}) return "LA";
    return "OT";
}

double Game::border_factor(const std::string& i, const std::string& j, double t) const {
    const std::map<std::string, std::vector<Point>>& tbl = income_threshold_on() ? border_income_ : border_;
    if (tbl.empty()) return 1.0;
    const Value* on = cfg("Demand").as_object().find("BorderFactors");
    if (on && !(on->type() == Value::Bool ? on->as_bool() : on->as_double() != 0.0)) return 1.0;
    auto it = tbl.find(flow_of(airport(i).region, airport(j).region));
    if (it == tbl.end() || it->second.empty()) return 1.0;
    const std::vector<Point>& pts = it->second;
    if (t <= pts.front().t) return pts.front().v;
    if (t >= pts.back().t) return pts.back().v;
    for (size_t k = 0; k + 1 < pts.size(); k++)
        if (pts[k].t <= t && t <= pts[k + 1].t) return pts[k].v * xpow(pts[k + 1].v / pts[k].v, (t - pts[k].t) / (pts[k + 1].t - pts[k].t));
    return 1.0;
}

// ---- to-do 467: who can afford to fly (data.py) ----
static bool cfg_true(const Value* v) {      // Python's bool(v) for a setting
    if (!v) return false;
    switch (v->type()) {
        case Value::Bool: return v->as_bool();
        case Value::Int: case Value::Float: return v->as_double() != 0.0;
        case Value::Str: return !v->as_string().empty();
        case Value::Arr: return !v->as_array().empty();
        case Value::Obj: return v->as_object().begin() != v->as_object().end();
        default: return false;
    }
}
// a number, or [[year, value], ...] read straight between the years and held before the first and after the last
static double table_at(const Value& v, double t) {
    if (v.type() != Value::Arr) return v.as_double();
    const Array& a = v.as_array();
    auto yr = [&](size_t k) { return a[k].as_array()[0].as_double(); };
    auto val = [&](size_t k) { return a[k].as_array()[1].as_double(); };
    if (t <= yr(0)) return val(0);
    if (t >= yr(a.size() - 1)) return val(a.size() - 1);
    for (size_t k = 0; k + 1 < a.size(); k++)
        if (yr(k) <= t && t <= yr(k + 1)) return val(k) + (val(k + 1) - val(k)) * (t - yr(k)) / (yr(k + 1) - yr(k));
    return val(a.size() - 1);
}
bool Game::income_threshold_on() const { return cfg_true(cfg("Demand").as_object().find("IncomeThreshold")); }
double Game::gini_sigma(double g) const {
    g = std::min(0.95, std::max(0.01, g));
    static thread_local std::map<double, double> kept;      // the same answer for the same g, whoever asks
    auto it = kept.find(g);
    if (it != kept.end()) return it->second;
    double lo = 0.0, hi = 8.0;
    for (int k = 0; k < 60; k++) {
        double mid = 0.5 * (lo + hi);
        if (xerf(0.5 * mid) < g) lo = mid; else hi = mid;
    }
    return kept[g] = 0.5 * (lo + hi);
}
double Game::region_gini(const std::string& region, double t) const {
    const Value* gi = cfg("Demand").as_object().find("Gini");
    const Value* v = gi && gi->type() == Value::Obj ? gi->as_object().find(region) : nullptr;
    if (!cfg_true(gi) || !v) return 0.40;
    return table_at(*v, t);
}
double Game::lognormal_share(double income, double t, const std::string& region) const {
    double s = gini_sigma(region_gini(region, t));
    const Value* fy = cfg("Demand").as_object().find("FlyerIncome");
    double thr = fy ? fy->as_double() : 2.37;
    double z = (xlog(thr) - xlog(income) + 0.5 * s * s) / s;
    return 0.5 * xerfc(z / std::sqrt(2.0));
}
double Game::flyer_share(double income, double t, const std::string& region) const {
    if (income <= 0) return 0.0;
    const Value* fs = cfg("Demand").as_object().find("FlyerShare");
    const Value* meas = cfg_true(fs) && fs->type() == Value::Obj ? fs->as_object().find(region) : nullptr;
    if (cfg_true(meas)) {
        double us = us_growth(t);
        return table_at(*meas, t) * lognormal_share(income, t, region) / lognormal_share(us, t, region);
    }
    return lognormal_share(income, t, region);
}
double Game::income_term(double income, double t, const std::string& region) const {
    if (!income_threshold_on()) return xpow(income, cfg("Demand", "IncomeElasticity").as_double());
    return flyer_share(income, t, region) / flyer_share(1.0, (double)MODEL_YEAR, "NorthAmerica");
}
// ---- to-do 468: travel by month (demand.py's season_factor) ----
double Game::season_factor(const std::string& i, int m, const std::string& j) const {
    static const double SEASON_DEFAULT[12] = {0.88, 0.82, 0.98, 0.97, 0.98, 1.08, 1.15, 1.18, 1.00, 0.99, 0.93, 1.04};
    const Object& dem = cfg("Demand").as_object();
    if (!cfg_true(dem.find("Seasons"))) return 1.0;
    const Value* tv = dem.find("SeasonFactors");
    bool own = cfg_true(tv) && tv->type() == Value::Arr;
    auto month = [&](const std::string& code) {
        int mm = m;
        if (airport(code).lat < -10.0) mm = (mm + 5) % 12 + 1;
        int k = ((mm - 1) % 12 + 12) % 12;
        return own ? tv->as_array()[k].as_double() : SEASON_DEFAULT[k];
    };
    return std::sqrt(month(i) * month(j));
}

Market Game::compute_market(const std::string& i, const std::string& j, int y, int m, bool plain, bool real) const {
    const Object& dem = cfg("Demand").as_object();
    auto D = [&](const char* k) { return dem.find(k)->as_double(); };
    double d = distance(i, j);
    double t = year_fraction(y, m);
    int sy = MODEL_YEAR;
    bool is_open = airport_open_q(i, y) && airport_open_q(j, y) && i != j;
    double w = std::sqrt(city_income(i, t, real) * city_income(j, t, real));
    // build 104 (to-do 511): below ShortHaulMiles the share left to the air falls as (d / ShortHaulMiles)^ShortHaulPower;
    // a game saved without the setting uses 1; powers 1 and 2 are exact products
    double sh = std::min(1.0, d / D("ShortHaulMiles"));
    double shp = dem.find("ShortHaulPower") ? D("ShortHaulPower") : 1.0;
    double g = (shp == 1.0 ? sh : shp == 2.0 ? sh * sh : xpow(sh, shp)) * xexp(-d / D("DistanceDecayMiles"));
    double trend = xpow(1 + D("TravelTrend"), t - sy);
    double act = plain ? 1.0 : activity_factor(i) * activity_factor(j);
    double cyc = plain ? 1.0 : std::sqrt(cycle_factor(i) * cycle_factor(j));
    double aE = 0.0;
    if (is_open && income_threshold_on()) {
        // to-do 467: the people of each city who can afford to fly, in place of income^IncomeElasticity and TravelTrend
        double fi = income_term(city_income(i, t, real), t, airport(i).region);
        double fj = income_term(city_income(j, t, real), t, airport(j).region);
        const Value* fg = dem.find("FlyerGravity");
        aE = (fg ? fg->as_double() : 3.66) * std::sqrt(city_population(i, t, real) * city_population(j, t, real))
             * std::sqrt(fi * fj) * g * act * cyc * border_factor(i, j, t) * season_factor(i, m, j);
    } else if (is_open)
        aE = D("GravityConstant") * std::sqrt(city_population(i, t, real) * city_population(j, t, real))
             * xpow(w, D("IncomeElasticity")) * g * trend * act * cyc * border_factor(i, j, t) * season_factor(i, m, j);
    double pE = price_level(y) * (D("FareBase") + D("FarePerMile") * d) * xpow(w, D("FareIncomeElasticity"))
                * xpow(1 + D("FareRealTrend"), t - sy);
    double sw = std::sqrt(w);
    Market mk;
    mk.distance = d;
    mk.A = {aE * D("FirstClassShare") * sw, aE, aE * D("CargoShare") * sw};
    mk.Pref = {pE * D("FirstClassFareMultiple"), pE, pE * D("CargoFareMultiple")};
    return mk;
}

}  // namespace asim
