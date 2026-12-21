// AirlineSim C++ engine (to-do 452), step 2. rules.cpp: util.py (calendar, random numbers, ids, messages, cash,
// statistics), data.py (aircraft money, operating hours), rights.py, fleet.py, routes.py and tickets.py, as far as a day
// of a game played by hand needs them. Line for line as the Python: the same steps in the same order.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <set>

namespace asim {

static const double INF = std::numeric_limits<double>::infinity();

// ---------- util.py ----------
Date Game::cur_date() const {
    const Array& d = at(S("clock"), "Date").as_array();
    return Date{(int)d[0].as_int(), (int)d[1].as_int(), (int)d[2].as_int()};
}
int64_t Game::cur_day() const { return inum(S("clock"), "Day"); }
Date date_of(const Value& v) { const Array& d = v.as_array(); return Date{(int)d[0].as_int(), (int)d[1].as_int(), d.size() > 2 ? (int)d[2].as_int() : 1}; }
Value date_value(Date d) { return date_value(d.y, d.m, d.d); }

int Game::month_index(Date d) const {
    const Array& sd = cfg("StartDate").as_array();
    return 12 * (d.y - (int)sd[0].as_int()) + (d.m - (int)sd[1].as_int()) + 1;
}
void Game::month_from_index(int k, int& y, int& m) const {
    const Array& sd = cfg("StartDate").as_array();
    y = (int)sd[0].as_int(); m = (int)sd[1].as_int();
    add_months(y, m, k - 1);
}
std::vector<std::string> Game::player_ids() const {
    std::vector<std::string> out;
    for (const auto& e : S("players").as_object()) out.push_back(e.first);
    return out;
}
double Game::rng_next() {
    int64_t s = (16807 * inum(S("economy"), "RNG")) % 2147483647;
    at(S("economy"), "RNG") = Value(s);
    return (double)s / 2147483647.0;
}
double Game::rng_normal() {
    double u1 = rng_next();
    double u2 = rng_next();
    return std::sqrt(-2.0 * xlog(std::max(u1, 1e-12))) * xcos(2.0 * 3.141592653589793 * u2);
}
int64_t Game::next_number(const std::string& kind) {
    const Value* v = get(S("counters"), kind);
    int64_t n = (v ? v->as_int() : 0) + 1;
    S("counters").as_object()[kind] = Value(n);
    return n;
}
std::string Game::next_id(const std::string& kind, const std::string& prefix) { return prefix + fmt("%04lld", (long long)next_number(kind)); }

const Value* Game::route_or_queued(const std::string& rid) const {
    if (const Value* r = get(S("routes"), rid)) return r;
    for (const Value& q : S("queue").as_array())
        if (str(q, "Action") == "CreateRoute") { const Value* x = get(at(q, "Args"), "Route"); if (x && x->type() == Value::Str && x->as_string() == rid) return &at(q, "Args"); }
    return nullptr;
}
static std::string strip(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && isspace((unsigned char)s[a])) a++;
    while (b > a && isspace((unsigned char)s[b - 1])) b--;
    return s.substr(a, b - a);
}
static std::string rstrip(const std::string& s) {
    size_t b = s.size();
    while (b > 0 && isspace((unsigned char)s[b - 1])) b--;
    return s.substr(0, b);
}
static std::string airports_line(const Value& r) {
    std::string line;
    for (const Value& a : at(r, "Airports").as_array()) { if (!line.empty()) line += "-"; line += a.as_string(); }
    return line;
}
std::string Game::route_tag(const std::string& rid) const {
    const Value* r = route_or_queued(rid);
    if (!r) return rid;
    std::string line = airports_line(*r);
    std::string nm = strip(truthy(get(*r, "Name")) ? str(*r, "Name") : rid);
    if (nm.size() > line.size() && nm.compare(nm.size() - line.size() - 1, std::string::npos, " " + line) == 0)
        nm = rstrip(nm.substr(0, nm.size() - line.size() - 1));
    return rid + ((nm == rid || nm == line || nm.empty()) ? "" : " " + nm) + " (" + line + ")";
}
static bool wordc(unsigned char c) { return isalnum(c) || c == '_' || c >= 0x80; }
static bool code3(const std::string& s, size_t i) {
    if (i + 3 > s.size()) return false;
    for (size_t k = 0; k < 3; k++) { unsigned char c = s[i + k]; if (!(isupper(c) || isdigit(c))) return false; }
    return true;
}
// re.match(re.escape(" " + what) + r"(?![\w-])", rest)
static bool follows(const std::string& text, size_t at_, const std::string& what) {
    std::string w = " " + what;
    if (text.compare(at_, w.size(), w) != 0) return false;
    size_t e = at_ + w.size();
    return e >= text.size() || !(wordc(text[e]) || text[e] == '-');
}
// re.match(r"\s*\([A-Z0-9]{3}-|:\s*[A-Z0-9]{3}-| [A-Z0-9]{3}(?:-[A-Z0-9]{3})+(?![\w-])", rest)
static bool other_airports_follow(const std::string& t, size_t i) {
    size_t j = i;
    while (j < t.size() && isspace((unsigned char)t[j])) j++;
    if (j < t.size() && t[j] == '(' && code3(t, j + 1) && j + 4 < t.size() && t[j + 4] == '-') return true;
    if (i < t.size() && t[i] == ':') {
        j = i + 1;
        while (j < t.size() && isspace((unsigned char)t[j])) j++;
        if (code3(t, j) && j + 3 < t.size() && t[j + 3] == '-') return true;
    }
    if (i < t.size() && t[i] == ' ' && code3(t, i + 1)) {
        j = i + 4; int reps = 0;
        while (j < t.size() && t[j] == '-' && code3(t, j + 1)) { j += 4; reps++; }
        if (reps >= 1 && (j >= t.size() || !(wordc(t[j]) || t[j] == '-'))) return true;
    }
    return false;
}
std::string Game::with_route_airports(const std::string& text) const {
    if (text.find('R') == std::string::npos) return text;
    std::string out; size_t pos = 0, scan = 0, n = text.size();
    while (scan < n) {
        // the next match of (?<![\w(/=])(R\d{4,}[a-z]?)\b
        size_t i = text.find('R', scan);
        if (i == std::string::npos) break;
        size_t end = 0;
        bool ok = !(i > 0 && (wordc(text[i - 1]) || text[i - 1] == '(' || text[i - 1] == '/' || text[i - 1] == '='));
        if (ok) {
            size_t j = i + 1;
            while (j < n && isdigit((unsigned char)text[j])) j++;
            if (j - i - 1 < 4) ok = false;
            else if (j < n && islower((unsigned char)text[j]) && (j + 1 == n || !wordc(text[j + 1]))) end = j + 1;
            else if (j == n || !wordc(text[j])) end = j;
            else ok = false;
        }
        if (!ok) { scan = i + 1; continue; }
        scan = end;
        if (i < pos) continue;
        std::string rid = text.substr(i, end - i);
        const Value* r = route_or_queued(rid);
        if (!r) continue;
        std::string tag = route_tag(rid);
        out += text.substr(pos, i - pos);
        std::string nm = strip(truthy(get(*r, "Name")) ? str(*r, "Name") : "");
        std::string line = airports_line(*r);
        if (text.compare(i, tag.size(), tag) == 0) { out += tag; pos = i + tag.size(); }
        else if (!nm.empty() && nm != rid && follows(text, end, nm)) { out += tag; pos = end + 1 + nm.size(); }
        else if (follows(text, end, line)) { out += tag; pos = end + 1 + line.size(); }
        else if (other_airports_follow(text, end)) { out += rid; pos = end; }
        else { out += tag; pos = end; }
    }
    out += text.substr(pos);
    return out;
}

void Game::log_message(const std::string& player, const std::string& text0, const std::string* why) {
    std::string text = with_route_airports(text0);
    int64_t keep = 500;
    if (const Value* k = get(config(), "MessagesKept")) keep = k->as_int();
    Date d = cur_date();
    Object m;
    m["Date"] = date_value(d); m["Player"] = Value(player); m["Text"] = Value(text);
    if (why) m["Why"] = Value(*why);
    Array& ms = S("messages").as_array();
    ms.push_back(Value(std::move(m)));
    if ((int64_t)ms.size() > keep) ms.erase(ms.begin(), ms.end() - keep);
}

static const char* category_words(const std::string& c) {
    static const std::map<std::string, const char*> W = {
        {"FareAdvance", "fares paid as flown"}, {"IncomeTax", "income tax"}, {"TaxPenalty", "tax penalty"},
        {"AircraftPurchase", "aircraft order"}, {"LandingRights", "landing rights"}, {"Refit", "refit"},
        {"SlotPurchase", "landing slot"}, {"MarketStudy", "market study"}, {"UsedPurchase", "used aircraft"}};
    auto it = W.find(c);
    return it == W.end() ? c.c_str() : it->second;
}
void Game::adjust_cash(const std::string& p, double amount, const std::string& category, const std::string& detail) {
    Value& pl = at(S("players"), p);
    double before = num(pl, "Cash");
    at(pl, "Cash") = Value(before + amount);
    Object e;
    e["Day"] = Value(cur_day()); e["Date"] = date_value(cur_date()); e["Player"] = Value(p);
    e["Category"] = Value(category); e["Amount"] = Value(amount); e["Detail"] = Value(detail);
    S("ledger").as_array().push_back(Value(std::move(e)));
    if (before >= 0 && 0 > num(pl, "Cash"))
        note_dip(p, std::string(category_words(category)) + " " + fmt_money(-amount) + " (" + detail + ")");
}
void Game::add_cash(const std::string& p, double amount) {
    Value& pl = at(S("players"), p);
    double before = num(pl, "Cash");
    at(pl, "Cash") = Value(before + amount);
    if (before >= 0 && 0 > num(pl, "Cash")) note_dip(p, "operating costs");
}
void Game::note_dip(const std::string& p, const std::string& cause) {
    Value& pl = at(S("players"), p);
    if (!has(pl, "Dips")) pl.as_object()["Dips"] = Value(Array());
    int64_t day = cur_day();
    Date d = cur_date();
    Object rec;
    rec["Day"] = Value(day); rec["Date"] = date_value(d); rec["Cash"] = Value(py_round(num(pl, "Cash"), 2)); rec["Cause"] = Value(cause);
    Array& dips = at(pl, "Dips").as_array();
    if (!dips.empty() && inum(dips.back(), "Day") == day && str(dips.back(), "Cause") == cause) { dips.back() = Value(std::move(rec)); return; }
    dips.push_back(Value(std::move(rec)));
    if (dips.size() > 50) dips.erase(dips.begin(), dips.end() - 50);
    if (!has(pl, "RedDeadline"))
        log_message(p, "Cash went below zero (" + fmt_money(num(pl, "Cash")) + ") on " + date_string(d.y, d.m, d.d) + ": " + cause +
                       ". Cash below zero at the end of a day starts the bankruptcy countdown; a payment the day's sales make up "
                       "again costs nothing more.");
}

static const size_t STAT_LENGTH = 20;      // to-do 469: entry 20, the flight's air mail pay
static void add_stat_key(Object& month, const std::string& k, const std::vector<double>& vec) {
    Value* row = month.find(k);
    if (!row) {
        Array a;
        for (size_t i = 0; i < std::max(vec.size(), STAT_LENGTH); i++) a.push_back(Value(py_round(i < vec.size() ? vec[i] : 0.0, 2)));
        month[k] = Value(std::move(a));
    } else {
        Array& r = row->as_array();
        Array a;
        size_t n = std::min(std::max(r.size(), STAT_LENGTH), std::max(vec.size(), STAT_LENGTH));      // zip of the two padded lists
        for (size_t i = 0; i < n; i++) a.push_back(Value(py_round((i < r.size() ? r[i].as_double() : 0.0) + (i < vec.size() ? vec[i] : 0.0), 2)));
        *row = Value(std::move(a));
    }
}
void Game::add_stat(int mi, const std::string& owner, const std::string& route, const std::string& ac, const std::string& frm,
                    const std::string& to, const std::vector<double>& vec) {
    std::string m = std::to_string(mi);
    Object& stats = S("stats").as_object();
    if (!stats.find(m)) stats[m] = Value(Object());
    Object& month = stats.find(m)->as_object();
    add_stat_key(month, owner + "|" + route + "|" + ac + "|" + frm + "|" + to, vec);
    add_stat_key(month, owner + "|*|*|*|*", vec);
}

std::string Game::player_name(const std::string& p) const {
    if (p == "BANK") return "Bank";
    if (p == "OA") return "Other Airlines";
    const Value* pl = get(S("players"), p);
    return pl ? gets(*pl, "Name", p) : p;
}
bool Game::active_player_q(const std::string& p) const {
    const Value* pl = get(S("players"), p);
    if (!pl) return false;
    const std::string& t = str(*pl, "Type");
    return (t == "Human" || t == "Computer") && !truthy(get(*pl, "Bankrupt"));
}
std::string Game::home_base(const std::string& p) const {
    if (const Value* pl = get(S("players"), p)) if (truthy(get(*pl, "HomeBase"))) return str(*pl, "HomeBase");
    return cfg("HomeBase").as_string();
}

// ---------- data.py ----------
void Game::apply_catalogue() {
    nominal_year_ = 0; nominal_fallback_.clear();
    static const char* DEFAULT_TYPES[] = {"DC-3", "DC-4", "DC-6", "Viscount", "B707", "Electra", "B720", "B737", "B747", "B757", "A320", "A330", "DC-9-10"};
    std::set<std::string> cat, want;
    for (const Value& t : catalogue_.as_array()) cat.insert(str(t, "Type"));
    const Value* ac = get(config(), "Aircraft");
    const Value* off = ac ? get(*ac, "Offered") : nullptr;
    if (off && off->type() == Value::Arr) { for (const Value& t : off->as_array()) if (t.type() == Value::Str && cat.count(t.as_string())) want.insert(t.as_string()); }
    else for (const char* t : DEFAULT_TYPES) want.insert(t);
    want.insert("DC-3");
    const Value* reg = get(config(), "Regional");
    const Value* st = reg ? get(*reg, "StartingAircraft") : nullptr;
    if (truthy(st)) { for (const auto& e : st->as_object()) want.insert(e.second.as_string()); }
    else want.insert("DC-4");                 // regional.DEFAULTS StartingAircraft: Latin America and Asia and Pacific start with a DC-4
    for (const auto& e : S("aircraft").as_object()) want.insert(str(e.second, "Type"));
    if (S("orders").type() == Value::Obj) for (const auto& e : S("orders").as_object()) if (has(e.second, "Type")) want.insert(str(e.second, "Type"));
    types_.clear();
    for (const Value& t : catalogue_.as_array()) if (want.count(str(t, "Type"))) types_[str(t, "Type")] = t;
}
const Value& Game::aircraft_type(const std::string& t) const {
    const Value* v = types_.find(t);
    if (!v) throw std::runtime_error("KeyError: aircraft type " + t);
    return *v;
}
std::vector<std::string> Game::aircraft_type_names() const { std::vector<std::string> out; for (const auto& e : types_) out.push_back(e.first); return out; }
double last_sale_year(const Value& t) { const Value* v = get(t, "LastSale"); return truthy(v) ? v->as_double() : 9999; }
static double last_sale(const Value& t) { return last_sale_year(t); }
std::vector<std::string> Game::available_types(int yr) const {
    std::vector<std::string> out;
    for (const auto& e : types_) if (num(e.second, "Release") <= yr && yr <= last_sale(e.second)) out.push_back(e.first);
    return out;
}
double Game::aircraft_price(const std::string& typ, int yr) const {
    const Value& t = aircraft_type(typ);
    int py = (int)inum(t, "PriceYear");
    return (double)py_round_int(num(t, "Price") * cpi_value(std::max(yr, py)) / cpi_value(py));
}
double Game::cost_scale(const std::string& typ, int yr) const {
    const Value& t = aircraft_type(typ);
    int py = (int)inum(t, "PriceYear");
    return cpi_value(std::max(yr, py)) / cpi_value(py) * (1 + cfgd("Aircraft", "IndirectCostFactor"));
}
static std::string lower_text(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = (char)(c - 'A' + 'a'); return s; }
static std::string economy_text(const Value& config, std::string_view key, const std::string& dflt) {
    const Value* e = get(config, "Economy");
    if (!e || e->type() != Value::Obj) return dflt;
    const Value* v = get(*e, key);
    return (v && v->type() == Value::Str && !v->as_string().empty()) ? lower_text(v->as_string()) : dflt;
}
static double economy_num(const Value& config, std::string_view key, double dflt, bool zero_is_default) {
    const Value* e = get(config, "Economy");
    if (!e || e->type() != Value::Obj) return dflt;
    const Value* v = get(*e, key);
    if (!v || !v->is_number()) return dflt;
    return (zero_is_default && v->as_double() == 0.0) ? dflt : v->as_double();
}
bool Game::fuel_history_q() const { return economy_text(config(), "FuelPrices", "cpi") == "history" && !fuel_.empty(); }
double Game::fuel_price(int y) const {
    auto it = fuel_.find(y);
    if (it != fuel_.end()) return it->second / 100.0;
    int lo = fuel_.begin()->first, hi = fuel_.rbegin()->first;
    if (y < lo) return fuel_.begin()->second / 100.0;
    return fuel_.rbegin()->second / 100.0 * cpi_value(y) / cpi_value(hi);
}
double Game::fuel_cost_hour(const Value& t, int yr) const {
    const Value* gph = get(t, "FuelGPH");
    if (fuel_.empty() || !gph || !truthy(*gph)) return 0.0;
    double p = fuel_price(yr);
    double k = lower_text(gets(t, "Fuel", "jet")) == "avgas" ? economy_num(config(), "AvgasFactor", 1.3, true) : 1.0;
    return gph->as_double() * p * k;
}
bool Game::labor_history_q() const { return economy_text(config(), "LaborCosts", "cpi") == "history" && !labor_.empty(); }
double Game::labor_level(int y) const {
    auto it = labor_.find(y);
    if (it != labor_.end()) return it->second;
    int lo = labor_.begin()->first, hi = labor_.rbegin()->first;
    int k = y < lo ? lo : hi;
    return labor_.at(k) * cpi_value(y) / cpi_value(k);
}
double Game::rest_scale(int py, int y) const {
    double ratio = cpi_value(y) / cpi_value(py);
    if (!labor_history_q()) return ratio;
    double share = economy_num(config(), "LaborShare", 0.7, false);
    return share * labor_level(y) / labor_level(py) + (1.0 - share) * ratio;
}
double Game::hourly_cost_of(const Value& t, int yr) const {
    int py = (int)inum(t, "PriceYear");
    int y = std::max(yr, py);
    double ratio = cpi_value(y) / cpi_value(py);
    double ind = 1 + cfgd("Aircraft", "IndirectCostFactor");
    const Value* gph = get(t, "FuelGPH");
    if (!fuel_history_q() || !gph || !truthy(*gph))
        return num(t, "HourlyCost") * (labor_history_q() ? rest_scale(py, y) : ratio) * ind;
    double fuel0 = fuel_cost_hour(t, py);
    double rest = std::max(0.0, num(t, "HourlyCost") - fuel0);
    return (rest * rest_scale(py, y) + fuel_cost_hour(t, y)) * ind;
}
double Game::hourly_cost(const std::string& typ, int yr) const { return hourly_cost_of(aircraft_type(typ), yr); }
// to-do 179: data.aging_settings / maintenance_curve / age_cost_factor / aircraft_age_years / hourly_cost(typ, yr, age)
const Value* Game::aging_settings() const {
    const Value* ac = get(config(), "Aircraft");
    const Value* a = ac ? get(*ac, "Aging") : nullptr;
    if (!a || a->type() != Value::Obj || !truthy(get(*a, "Enabled"))) return nullptr;
    return a;
}
static double maintenance_curve(int n, const std::vector<std::pair<int, double>>& growth) {
    double r = 1.0;
    for (int k = 0; k < std::max(0, n); k++) {
        double g = 0.0;
        for (const auto& x : growth) if (k >= x.first) g = x.second;
        r *= 1.0 + g;
    }
    return r;
}
int Game::reference_age(const std::string& typ) const {
    const Value* a = aging_settings();
    const Value* rv = get(*a, "ReferenceAge");
    if (!rv) return 6;
    if (rv->type() != Value::Str) return (int)rv->as_double();
    const Value* yv = get(*a, "ReferenceYear");
    int y = yv ? (int)yv->as_double() : 1965;
    const Value& t = aircraft_type(typ);
    const Value* rel = get(t, "Release");
    if (!truthy(rel) || (int)rel->as_double() > y) {
        const Value* lv = get(*a, "LaterTypeAge");
        return lv ? (int)lv->as_double() : 3;
    }
    const Value* ls = get(t, "LastSale");
    int last = truthy(ls) ? std::min((int)ls->as_double(), y) : y;
    int n = 2 * y - (int)rel->as_double() - last;
    return n >= 0 ? n / 2 : -((-n + 1) / 2);
}
double Game::age_cost_factor(int age, const std::string& typ) const {
    const Value* a = aging_settings();
    if (!a || age < 0) return 1.0;
    std::vector<std::pair<int, double>> growth;
    const Value* gv = get(*a, "GrowthByAge");
    if (truthy(gv) && gv->type() == Value::Arr)
        for (const Value& x : gv->as_array()) growth.push_back({(int)x.as_array()[0].as_double(), x.as_array()[1].as_double()});
    else growth = {{0, 0.176}, {6, 0.035}, {12, 0.007}};
    const Value* sv = get(*a, "MaintenanceShare");
    double ref = maintenance_curve(reference_age(typ), growth);
    double share = sv ? sv->as_double() : 0.45;
    return 1.0 + share * (maintenance_curve(age, growth) / ref - 1.0);
}
int Game::aircraft_age_years(const std::string& aid, Date date) const {
    const Value* a = get(S("aircraft"), aid);
    if (!a) return -1;
    const Value* pu = get(*a, "Purchased");
    if (!truthy(pu)) return -1;
    Date b = date_of(*pu);
    int y = date.y - b.y - ((date.m < b.m || (date.m == b.m && date.d < b.d)) ? 1 : 0);
    return std::max(0, y);
}
// to-do 544: data.policies_weigh_age / age_saving
bool Game::policies_weigh_age() const {
    const Value* a = aging_settings();
    if (!a) return false;
    const Value* w = get(*a, "PoliciesWeighAge");
    return !(w && w->type() == Value::Bool && !w->as_bool());
}
bool Game::renew_same_type() const {
    if (!policies_weigh_age()) return false;
    const Value* w = get(*aging_settings(), "RenewSameType");
    return w && w->type() == Value::Bool && w->as_bool();
}
double Game::age_saving(const std::string& typ, int yr, int age, double fly) const {
    if (fly == 0.0 || !policies_weigh_age()) return 0.0;
    double h = hourly_cost(typ, yr);
    return fly * (h - hourly_cost_aged(typ, yr, age)) / h;
}
double Game::hourly_cost_aged(const std::string& typ, int yr, int age) const {
    const Value& t = aircraft_type(typ);
    double h = hourly_cost_of(t, yr);
    double f = age_cost_factor(age, typ);
    if (f == 1.0) return h;
    double fuel = 0.0;
    const Value* gph = get(t, "FuelGPH");
    if (fuel_history_q() && gph && truthy(*gph))
        fuel = fuel_cost_hour(t, std::max(yr, (int)inum(t, "PriceYear"))) * (1 + cfgd("Aircraft", "IndirectCostFactor"));
    return fuel + (h - fuel) * f;
}
// to-do 469: data.mail_pay: dollars a scheduled flight of `miles` aircraft-miles earns in year yr (Economy MailPay)
double Game::mail_pay(double miles, int yr) const {
    const Value* mp = cfg("Economy").as_object().find("MailPay");
    if (!truthy(mp) || mp->type() != Value::Obj) return 0.0;
    const Value* tv = get(*mp, "CentsPerAircraftMile");
    if (!truthy(get(*mp, "Enabled")) || !truthy(tv) || tv->type() != Value::Arr || miles <= 0) return 0.0;
    const Array& tbl = tv->as_array();
    auto yy = [&](size_t k) { return tbl[k].as_array()[0].as_double(); };
    auto cc = [&](size_t k) { return tbl[k].as_array()[1].as_double(); };
    double y = (double)yr;
    double c = cc(tbl.size() - 1);
    if (y <= yy(0)) c = cc(0);
    else
        for (size_t k = 0; k + 1 < tbl.size(); k++)
            if (yy(k) <= y && y <= yy(k + 1)) { c = cc(k) + (cc(k + 1) - cc(k)) * (y - yy(k)) / (yy(k + 1) - yy(k)); break; }
    return miles * c / 100.0;
}
double Game::departure_cost(const std::string& typ, int yr) const { return airport_seam_->departure_fee(*this, typ, yr); }    // federation stage F0
double Game::classic_departure_cost(const std::string& typ, int yr) const { return num(aircraft_type(typ), "DepartureCost") * cost_scale(typ, yr); }
V3 Game::variable_costs(int yr) const {
    double v = cfgd("Demand", "VariableCostPerUnit") * price_level(yr);
    return V3{2.0 * v, 1.0 * v, 1.0 * v};
}
double Game::useful_life(const std::string& typ) const {
    const Value* v = get(aircraft_type(typ), "UsefulLife");
    return truthy(v) ? v->as_double() : cfgd("Aircraft", "UsefulLifeYears");
}
static int whole_years_between(Date a, Date b) { return b.y - a.y - ((b.m < a.m || (b.m == a.m && b.d < a.d)) ? 1 : 0); }
// federation stage F0: the questions about the bank go through the bank seam; the classic bank answers with the rules
// as they were
namespace {
struct ClassicBank : BankSeam {
    const char* name() const override { return "classic"; }
    double buy_back_price(const Game& g, const Value& a) const override { return g.classic_aircraft_sale_value(a); }
    double rights_share(const Game& g) const override { return g.cfgd("Auction", "BankBidFraction"); }
    double auction_bid(const Game& g, double original_price) const override { return (double)py_round_int(rights_share(g) * original_price); }
    int64_t grace_months(const Game& g) const override { return g.classic_grace_months(); }
    double interest_rate(const Game&, const std::string&, double) const override { return 0.0; }
    double credit_limit(const Game&, const std::string&) const override { return 0.0; }
};
}
const BankSeam& classic_bank() { static const ClassicBank b; return b; }
int64_t Game::classic_grace_months() const {
    if (const Value* b = get(config(), "Bankruptcy")) if (const Value* g = get(*b, "GraceMonths")) return g->as_int();
    return 3;
}
double Game::aircraft_sale_value(const Value& a) const { return bank_seam_->buy_back_price(*this, a); }
double Game::classic_aircraft_sale_value(const Value& a) const {
    const std::string& typ = str(a, "Type");
    double life = useful_life(typ);
    Date pd = date_of(at(a, "Purchased"));
    int yrs = whole_years_between(pd, cur_date());
    double remain = life - std::max(1, 1 + yrs);
    const Value* pv = get(a, "Paid");
    double paid = truthy(pv) ? pv->as_double() : aircraft_price(typ, pd.y);
    return (double)py_round_int(std::min(aircraft_price(typ, cur_date().y), paid) * std::max(0.0, remain) / life);
}
void Game::hot_fill() const {
    hot_freq_exp_ = getd(cfg("Demand"), "FrequencyExponent", 1.3);
    hot_taxi_ = cfgd("Aircraft", "TaxiHours");
    hot_speed_.clear();
    hot_have_ = true;
}
double Game::block_hours(const std::string& typ, double miles) const {
    if (par_) return miles / num(aircraft_type(typ), "Speed") + cfgd("Aircraft", "TaxiHours");
    if (!hot_have_) hot_fill();
    for (const auto& e : hot_speed_) if (e.first == typ) return miles / e.second + hot_taxi_;
    const double speed = num(aircraft_type(typ), "Speed");
    hot_speed_.emplace_back(typ, speed);
    return miles / speed + hot_taxi_;
}
Ops Game::ops_cfg() const {
    Ops o{0, 0, 24};
    if (const Value* v = get(config(), "Operations")) {
        if (const Value* x = get(*v, "CurfewStartHour")) o.s = x->as_double();
        if (const Value* x = get(*v, "CurfewEndHour")) o.e = x->as_double();
        if (const Value* x = get(*v, "MaxBlockHoursPerDay")) o.max_block = x->as_double();
    }
    return o;
}
double Game::curfew_adjust(double t) const {
    Ops o = ops_cfg();
    double s = o.s, e = o.e;
    double d = std::floor(t);
    double h = 24.0 * (t - d);
    if (s == e) return t;
    if (s < e && s <= h && h < e) return d + e / 24.0;
    if (s > e && h >= s) return d + 1 + e / 24.0;
    if (s > e && h < e) return d + e / 24.0;
    return t;
}
double Game::legs_per_day(double blk) const {
    Ops o = ops_cfg();
    double turn = cfgd("Aircraft", "TurnaroundHours");
    double window = 24.0 - py_mod(o.e - o.s, 24);
    if (blk + turn >= 24.0) return 24.0 / (blk + turn);
    double a = std::floor((window - 1e-9) / (blk + turn)) + 1;
    double b = std::max(1.0, std::floor(o.max_block / blk));
    double c = 24.0 / (blk + turn);
    return std::min(a, std::min(b, c));
}
double Game::fare_cap_factor(int y) const {
    const Value* fr = get(config(), "FareRegulation");
    if (fr && fr->type() == Value::Obj && has(*fr, "MaxFareFactor") && y < getd(*fr, "DeregulationYear", 0)) return num(*fr, "MaxFareFactor");
    return INF;
}
const std::vector<std::string>& Game::regions() const {
    if (regions_.empty()) {
        std::set<std::string> s;
        for (const auto& e : airports_) s.insert(e.second.region);
        regions_.assign(s.begin(), s.end());
    }
    return regions_;
}
void Game::step_business_cycle() {
    double rho = cfgd("Economy", "CyclePersistence");
    double s = cfgd("Economy", "CycleShock");
    Object nw;
    const Value& old = at(S("economy"), "Cycle");
    for (const std::string& r : regions()) nw[r] = Value(rho * getd(old, r, 0.0) + s * rng_normal());
    at(S("economy"), "Cycle") = Value(std::move(nw));
}
const Market& Game::market_params(const std::string& i, const std::string& j, int y, int m) {
    // speed: the pair's place by airport numbers for the year and month asked last; the table by name stays as it was
    const size_t na = airports_.size();
    const int ni = airport_no(i), nj = airport_no(j);
    const bool quick = ni >= 0 && nj >= 0;
    size_t slot = 0;
    if (quick) {
        // four tables, each for one year and month, so that estimates for a later month do not empty today's
        const int tag = y * 16 + m;
        if (market_fast_.size() != 4 * na * na) { market_fast_.assign(4 * na * na, nullptr); for (int& t : market_fast_tag_) t = 0; market_fast_next_ = 0; }
        int w = -1;
        for (int k = 0; k < 4; k++) if (market_fast_tag_[k] == tag) { w = k; break; }
        if (w < 0) {
            w = market_fast_next_; market_fast_next_ = (market_fast_next_ + 1) & 3;
            std::fill(market_fast_.begin() + (size_t)w * na * na, market_fast_.begin() + (size_t)(w + 1) * na * na, nullptr);
            market_fast_tag_[w] = tag;
        }
        slot = (size_t)w * na * na + (size_t)ni * na + nj;
        if (market_fast_[slot]) return *market_fast_[slot];
    }
    std::string key = i + "|" + j + "|" + std::to_string(y) + "|" + std::to_string(m);
    auto it = market_cache_.find(key);
    if (it == market_cache_.end()) it = market_cache_.emplace(key, compute_market(i, j, y, m)).first;
    if (quick) market_fast_[slot] = &it->second;
    return it->second;
}
std::string Game::airport_label(const std::string& code) const {
    auto it = airports_.find(code);
    return it == airports_.end() ? code : code + " " + it->second.name;
}
std::string Game::type_announcement_text(const std::string& kind, const std::string& t) const {
    const Value& a = aircraft_type(t);
    int rel = (int)inum(a, "Release");
    int yr = std::max(cur_date().y, rel);
    std::string spec = fmt("%lld mph, range %s miles, capacity %lld units (%lld economy seats)", (long long)inum(a, "Speed"),
                           commas(inum(a, "Range")).c_str(), (long long)inum(a, "Capacity"), (long long)inum(a, "Capacity"));
    const Value* mp = get(a, "MonthlyProduction");
    const Value* lm = get(a, "LeadMonths");
    std::string money = "about " + fmt_money(aircraft_price(t, yr)) + fmt(" each at %d prices, delivered about %lld months after ordering, ", yr,
                        (long long)(lm ? lm->as_int() : 0)) + (mp ? commas(mp->as_int()) : std::string("any number")) + " per month built for all airlines";
    if (kind == "soon") return "New aircraft coming: the " + t + fmt(" can be ordered from January %d (", rel) + spec + "; " + money + ").";
    if (kind == "last")
        return "Last year for the " + t + fmt(": it can be ordered until the end of %lld, when the last new ones were delivered; "
                                               "those already flying go on flying.", (long long)inum(a, "LastSale"));
    return "New aircraft available: the " + t + " can be ordered from this month (" + spec + "; " + money + ").";
}

// ---------- rights.py ----------
std::vector<const Value*> Game::rights_of(const std::string& p) const {
    std::vector<const Value*> out;
    for (const auto& e : S("rights").as_object()) if (str(e.second, "Player") == p) out.push_back(&e.second);
    return out;
}
bool Game::rights_held_q(const std::string& p, const std::string& code) const { return code == home_base(p) || rights_record(p, code) != nullptr; }
bool Game::rights_effective_q(const std::string& p, const std::string& code) const {
    if (code == home_base(p)) return true;
    const Value* r = rights_record(p, code);
    return r && days_from_civil(date_of(at(*r, "Effective"))) <= cur_day();
}
std::vector<std::string> Game::held_airports(const std::string& p) const {
    // one pass over the airline's records, then the airports in their own order (the same list as rights_held_q for each)
    std::set<std::string> have; have.insert(home_base(p));
    for (const Value* r : rights_of(p)) have.insert(str(*r, "Airport"));
    std::vector<std::string> out;
    for (const std::string& c : airport_order_) if (have.count(c)) out.push_back(c);
    return out;
}
std::vector<std::string> Game::effective_airports(const std::string& p) const {
    std::set<std::string> have; have.insert(home_base(p));
    int64_t today = cur_day();
    // rights_record gives an airline's FIRST record at an airport, so a later record there does not count
    std::set<std::string> seen;
    for (const Value* r : rights_of(p)) {
        const std::string& c = str(*r, "Airport");
        if (!seen.insert(c).second) continue;
        if (days_from_civil(date_of(at(*r, "Effective"))) <= today) have.insert(c);
    }
    std::vector<std::string> out;
    for (const std::string& c : airport_order_) if (have.count(c)) out.push_back(c);
    return out;
}

// ---------- fleet.py ----------
std::vector<Value*> Game::aircraft_of(const std::string& p) {
    std::vector<Value*> out;
    uint32_t po = 0;
    for (auto& e : S("aircraft").as_object()) if (str_at(e.second, "Owner", po) == p) out.push_back(&e.second);
    return out;
}
std::vector<const Value*> Game::aircraft_of(const std::string& p) const {
    std::vector<const Value*> out;
    uint32_t po = 0;
    for (const auto& e : S("aircraft").as_object()) if (str_at(e.second, "Owner", po) == p) out.push_back(&e.second);
    return out;
}
std::vector<const Value*> Game::routes_of(const std::string& p) const {
    std::vector<const Value*> out;
    for (const auto& e : S("routes").as_object()) if (str(e.second, "Owner") == p) out.push_back(&e.second);
    return out;
}
int64_t Game::max_fleet(const std::string&) const {
    // (fleet limits per territory are a Regional game's; the engine refuses Regional games for now)
    const Value* n = get(config(), "MaxFleetSize");
    int64_t v = n ? n->as_int() : 100;
    return v ? v : 1000000000;
}
double Game::tax_held(const std::string& p) {
    double held = tax_owed(p);
    bool hold = true;                        // the Reserve order's hold_tax
    if (const Value* h = get(policy_settings(p, "Reserve"), "HoldTax")) hold = truthy(*h);
    if (hold) held += tax_accrued(p);
    return held;
}
double Game::cash_available(const std::string& p) { return cash_free(p) - tax_held(p); }
void Game::note_idle_cash() {
    int yr = cur_date().y;
    std::vector<double> prices;
    for (const std::string& t : available_types(yr)) prices.push_back(aircraft_price(t, yr));
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        bool orders = !orders_of(p).empty();
        bool idle = !prices.empty() && !orders && fleet_count(p) < max_fleet(p)
                    && cash_available(p) >= *std::min_element(prices.begin(), prices.end());
        Value& pl = at(S("players"), p);
        const Value* cur = get(pl, "IdleCashMonths");
        pl.as_object()["IdleCashMonths"] = Value((int64_t)(idle ? (cur ? cur->as_int() : 0) + 1 : 0));
    }
}
double Game::bump_passengers(const std::string& aid, const std::vector<std::string>& keep, const std::string& why) {
    Value& a = at(S("aircraft"), aid);
    const Value* onb = get(a, "Onboard");
    if (!truthy(onb)) return 0.0;
    const std::string loc = str(a, "Location");
    auto leaves = [&](const Value& x) { const std::string& d = str(x, "Dest"); return std::find(keep.begin(), keep.end(), d) == keep.end() && d != loc; };
    Array out, stay;
    for (const Value& x : onb->as_array()) (leaves(x) ? out : stay).push_back(x);
    if (out.empty()) return 0.0;
    at(a, "Onboard") = Value(std::move(stay));
    V3 refund{0.0, 0.0, 0.0};
    for (const Value& x : out) {
        const Value* b = get(x, "Booked");
        V3 bb = truthy(b) ? v3(*b) : V3{0.0, 0.0, 0.0};
        refund = vadd(refund, bb);
    }
    for (double& v : refund) v = py_round(v, 2);
    if (sum3(refund) > 0) {
        add_cash(str(a, "Owner"), -sum3(refund));
        std::string route = str(a, "Route").empty() ? "-" : str(a, "Route");
        std::vector<double> vec(7, 0.0);
        for (double v : refund) vec.push_back(-v);
        vec.insert(vec.end(), 6, 0.0);
        add_stat(cur_month_index(), str(a, "Owner"), route, aid, gets(a, "From", loc), gets(a, "To", loc), vec);
    }
    double n = 0.0;
    for (const Value& x : out) n = n + sum3(v3(at(x, "Load")));
    log_message(str(a, "Owner"), aid + " at " + loc + fmt(": %.1f", n) + " passengers and cargo units had to leave because " + why +
                                 "; their fares (" + fmt_money(sum3(refund)) + ") were refunded.");
    return sum3(refund);
}
void Game::set_idle(const std::string& aid, const std::string& note) {
    bump_passengers(aid, {}, "its route was ended");
    Value& a = at(S("aircraft"), aid);
    if (str(a, "Status") != "Refit") at(a, "Status") = Value("Idle");
    at(a, "Route") = Value("");
    at(a, "Pos") = Value(0);
    a.as_object()["NextRoute"] = Value("");
    a.as_object()["StopAt"] = Value("");
    a.as_object().erase("ThenRoute");
    a.as_object().erase("AfterStop");
    at(a, "Note") = Value(note);
    if (!note.empty()) log_message(str(a, "Owner"), aid + " at " + str(a, "Location") + ": " + note);
}

// ---------- routes.py ----------
int Game::leg_count(const Value& r) const {
    int n = (int)at(r, "Airports").as_array().size();
    return str(r, "Type") == "Periodic" ? n : n - 1;
}
std::vector<std::pair<std::string, std::string>> Game::route_leg_pairs(const Value& r) const {
    const Array& s = at(r, "Airports").as_array();
    int n = (int)s.size();
    std::vector<std::pair<std::string, std::string>> out;
    for (int k = 0; k < leg_count(r); k++) out.emplace_back(s[k].as_string(), s[(k + 1) % n].as_string());
    return out;
}
double Game::route_cycle_days(const Value& r, const std::string& typ) const {
    double turn = cfgd("Aircraft", "TurnaroundHours");
    double tot = 0.0;
    for (const auto& pr : route_leg_pairs(r)) tot = tot + (block_hours(typ, distance(pr.first, pr.second)) + turn);
    return tot / 24.0;
}
double Game::spacing_cycle_days(const Value& r, const std::string& typ) {
    const int laps = 6;
    double base = route_cycle_days(r, typ);
    auto pairs = route_leg_pairs(r);
    if (pairs.empty()) return base;
    std::string key = airports_line(r) + "|" + str(r, "Type") + "|" + typ;
    auto hit = cycle_cache_.find(key);
    if (hit != cycle_cache_.end()) return hit->second;
    Ops o = ops_cfg();
    double turn = cfgd("Aircraft", "TurnaroundHours") / 24.0;
    std::vector<double> blks;
    for (const auto& pr : pairs) blks.push_back(block_hours(typ, distance(pr.first, pr.second)));
    double t = curfew_adjust(0.0);
    double bday = std::floor(t), used = 0.0;
    std::vector<double> starts;
    for (int lap = 0; lap < laps + 1; lap++)
        for (size_t k = 0; k < blks.size(); k++) {
            double h = blks[k];
            for (int guard = 0; guard < 4; guard++) {
                t = curfew_adjust(t);
                if (std::floor(t) != bday) { bday = std::floor(t); used = 0.0; }
                if (used > 0 && used + h > o.max_block) { t = std::floor(t) + 1; continue; }
                break;
            }
            if (k == 0) starts.push_back(t);
            used += h;
            t += h / 24.0 + turn;
        }
    double v = std::max(base, (starts.back() - starts.front()) / laps);
    cycle_cache_[key] = v;
    return v;
}
double Game::operating_fraction() const {
    Ops o = ops_cfg();
    return (24.0 - py_mod(o.e - o.s, 24)) / 24.0;
}
double Game::operating_add(double t, double days) const {
    Ops o = ops_cfg();
    double s = o.s, e = o.e;
    if (s == e) return t + days;
    t = curfew_adjust(t);
    double left = days;
    for (int guard = 0; guard < 10000; guard++) {
        double d = std::floor(t);
        double cs = d + s / 24.0;
        if (cs <= t + 1e-12) cs += 1.0;
        if (left < cs - t - 1e-9) return t + left;
        left -= cs - t;
        t = curfew_adjust(cs);
        if (left <= 1e-9) return t;
    }
    return t;
}
static std::string spacing_key(const Value& a) { return std::to_string(inum(a, "Pos")); }
double Game::spacing_wait_until(const Value& a, double t) {
    const Value* r = get(S("routes"), str(a, "Route"));
    if (!r || !truthy(get(*r, "Spacing"))) return t;
    if (truthy(get(a, "NextRoute")) || truthy(get(a, "StopAt"))) return t;
    const Value* ld = get(*r, "LastDepartures");
    const Value* last = truthy(ld) ? get(*ld, spacing_key(a)) : nullptr;
    if (!truthy(last) || last->as_array()[1].as_string() == str(a, "Id")) return t;
    const std::string& rid = str(*r, "Id");
    const std::string& typ = str(a, "Type");
    std::vector<const std::string*> types;
    bool mixed = false;
    { uint32_t pr = 0, pt = 0;
      for (const auto& e : S("aircraft").as_object()) if (str_at(e.second, "Route", pr) == rid) { types.push_back(&str_at(e.second, "Type", pt)); if (*types.back() != *types.front()) mixed = true; } }
    if (mixed) {
        last = truthy(ld) ? get(*ld, spacing_key(a) + "|" + typ) : nullptr;
        if (!truthy(last) || last->as_array()[1].as_string() == str(a, "Id")) return t;
    }
    int n = 0;
    for (const std::string* x : types) if (*x == typ) n++;
    if (n < 2) return t;
    double cyc = std::max(spacing_cycle_days(*r, typ) * operating_fraction(), route_cycle_days(*r, typ));
    return std::max(t, operating_add(last->as_array()[0].as_double(), cyc / n));
}
void Game::note_departure(const Value& a, double t) {
    Value* r = get(S("routes"), str(a, "Route"));
    if (r && truthy(get(*r, "Spacing"))) {
        if (!has(*r, "LastDepartures")) r->as_object()["LastDepartures"] = Value(Object());
        Object& ld = at(*r, "LastDepartures").as_object();
        const std::string& id = str(a, "Id");
        ld[spacing_key(a)] = Value(Array{Value(t), Value(id)});
        const std::string& rid = str(*r, "Id");
        bool other = false;
        { uint32_t pr = 0, pt = 0; const std::string& ty = str(a, "Type");
          for (const auto& e : S("aircraft").as_object()) if (str_at(e.second, "Route", pr) == rid && str_at(e.second, "Type", pt) != ty) { other = true; break; } }
        if (other) ld[spacing_key(a) + "|" + str(a, "Type")] = Value(Array{Value(t), Value(id)});
    }
}
int64_t Game::weekly_cap(const Value& r) const {
    { const Value* t = get(r, "Type"); if (!t || t->type() != Value::Str || t->as_string() != "Periodic") return 0; }      // gets(r, "Type") without the copy
    const Value* v = get(r, "Timetable");
    if (!v) return 0;
    if (v->type() == Value::Str) {
        if (v->as_string() == "all") return 0;
        if (v->as_string() == "auto") { const Value* n = get(r, "TimetableN"); return truthy(n) ? n->as_int() : 0; }
        return std::stoll(v->as_string());
    }
    return v->as_int();
}
bool Game::spacing_applies_q(const Value& a) const {
    auto applies = [&](const std::string& rid) {
        const Value* r = get(S("routes"), rid);
        return r && (truthy(get(*r, "Spacing")) || weekly_cap(*r) != 0);
    };
    if (applies(str(a, "Route")) || applies(gets(a, "NextRoute"))) return true;
    if (const Value* pend = get(a, "Pending"))
        for (const Value& x : pend->as_array()) if (str(x, "Action") == "AssignRoute" && applies(str(at(x, "Args"), "Route"))) return true;
    return false;
}
double Game::timetable_wait_until(const Value& a, double t) const {
    const Value* r = get(S("routes"), str(a, "Route"));
    if (!r || inum(a, "Pos") != 1) return t;
    int64_t n = weekly_cap(*r);
    const Value* last = get(*r, "LastTripStart");
    if (!n || !last || last->is_null()) return t;
    return std::max(t, last->as_double() + 7.0 / n);
}
void Game::note_trip_start(const Value& a, double t) {
    Value* r = get(S("routes"), str(a, "Route"));
    if (r && inum(a, "Pos") == 1 && weekly_cap(*r)) r->as_object()["LastTripStart"] = Value(t);
}

// ---------- tickets.py ----------
ConnCfg Game::connections_cfg() const {
    if (conn_cfg_have_) return conn_cfg_;                   // the settings do not change after a game is loaded
    ConnCfg c{true, true, 4, 48.0, 0.02, 1.0, 48.0, 1978, 1.5};
    if (const Value* v = get(config(), "Connections")) {
        if (const Value* x = get(*v, "Enabled")) c.enabled = is_true(x);
        if (const Value* x = get(*v, "ChangePlanes")) c.change_planes = is_true(x);
        if (const Value* x = get(*v, "MaxLegs")) c.max_legs = x->as_double();
        if (const Value* x = get(*v, "MaxJourneyHours")) c.max_journey = x->as_double();
        if (const Value* x = get(*v, "TimeCostPerHour")) c.time_cost = x->as_double();
        if (const Value* x = get(*v, "MinConnectHours")) c.min_connect = x->as_double();
        if (const Value* x = get(*v, "MaxConnectHours")) c.max_connect = x->as_double();
        if (const Value* x = get(*v, "SeatValuesFromYear")) c.seat_values_from = x->as_double();
        if (const Value* x = get(*v, "MaxCircuity")) c.max_circuity = x->as_double();
    }
    conn_cfg_ = c; conn_cfg_have_ = true;
    return c;
}
bool Game::circuity_ok(const std::string& o, const std::string& d, double flown) const {
    return flown <= connections_cfg().max_circuity * distance(o, d) + 1e-9;
}
bool Game::change_planes_q() const { ConnCfg c = connections_cfg(); return c.enabled && c.change_planes; }
std::string Game::nominal_type(const Value& r) const {
    const std::string rid = gets(r, "Id");
    if (index_.building) {
        auto it = index_.first_type.find(rid);
        if (it != index_.first_type.end()) return it->second;
    } else if (index_.frozen && index_.have) {
        // while the route index is frozen no aircraft changes route, so the first aircraft of every route is listed once
        if (!index_.first_type_built) {
            for (const auto& e : S("aircraft").as_object()) index_.first_type.emplace(str(e.second, "Route"), str(e.second, "Type"));
            index_.first_type_built = true;
        }
        auto it = index_.first_type.find(rid);
        if (it != index_.first_type.end()) return it->second;
    } else {
        for (const auto& e : S("aircraft").as_object()) if (str(e.second, "Route") == rid) return str(e.second, "Type");
    }
    return nominal_fallback();
}
// a route without aircraft: the fastest type on sale this year (kept for the year)
const std::string& Game::nominal_fallback() const {
    int year = cur_date().y;
    if (nominal_year_ == year && !nominal_fallback_.empty()) return nominal_fallback_;
    std::vector<std::string> ts = available_types(year);
    if (ts.empty()) return aircraft_type_names().at(0);
    std::stable_sort(ts.begin(), ts.end(), [&](const std::string& a, const std::string& b) {
        double sa = num(aircraft_type(a), "Speed"), sb = num(aircraft_type(b), "Speed");
        return sa < sb || (sa == sb && a < b);
    });
    nominal_year_ = year; nominal_fallback_ = ts.back();
    return nominal_fallback_;
}
double Game::journey_hours(const std::string& typ, const std::vector<double>& leg_miles) const {
    double tot = 0.0;
    for (double m : leg_miles) tot = tot + block_hours(typ, m);
    return tot + (double)((int)leg_miles.size() - 1) * cfgd("Aircraft", "TurnaroundHours");
}
std::vector<MarketRow> Game::route_markets_from(const Value& r, int k, const std::string* type0) const {
    const Array& s = at(r, "Airports").as_array();
    int n = (int)s.size();
    ConnCfg cc = connections_cfg();
    int max_m;
    if (k < 0 || k >= leg_count(r)) max_m = 0;
    else if (!cc.enabled) max_m = 1;
    else if (str(r, "Type") == "Periodic") max_m = (int)std::min(cc.max_legs, (double)(n - 1));
    else max_m = (int)std::min(cc.max_legs, (double)(n - 1 - k));
    std::string typ;
    if (type0) typ = *type0; else if (max_m > 1) typ = nominal_type(r);
    std::vector<MarketRow> out;
    out.reserve(max_m > 0 ? (size_t)max_m : 0);
    std::vector<const std::string*> seq;
    for (int m = 1; m <= max_m; m++) {
        seq.clear();
        for (int i = 0; i <= m; i++) seq.push_back(&s[(k + i) % n].as_string());
        bool dup = false;
        for (size_t x = 0; x < seq.size() && !dup; x++) for (size_t y = x + 1; y < seq.size(); y++) if (*seq[x] == *seq[y]) { dup = true; break; }
        if (dup) break;
        std::vector<double> miles;
        miles.reserve((size_t)m);
        for (int i = 0; i < m; i++) miles.push_back(distance(*seq[i], *seq[i + 1]));
        if (m == 1) out.push_back(MarketRow{*seq.back(), 1, std::move(miles), 0.0});
        else {
            double jh = journey_hours(typ, miles);
            double tot = 0.0; for (double x : miles) tot = tot + x;
            if (jh <= cc.max_journey && circuity_ok(*seq.front(), *seq.back(), tot))
                out.push_back(MarketRow{*seq.back(), m, miles, std::max(0.0, jh - block_hours(typ, distance(*seq.front(), *seq.back())))});
        }
    }
    return out;
}
std::vector<ThroughRow> Game::route_through_markets(const Value& r) const {
    std::vector<ThroughRow> out; std::set<std::pair<std::string, std::string>> seen;
    const Array& s = at(r, "Airports").as_array();
    for (int k = 0; k < leg_count(r); k++)
        for (const MarketRow& m : route_markets_from(r, k, nullptr))
            if (m.legs > 1 && seen.insert({s[k].as_string(), m.dest}).second) out.push_back(ThroughRow{s[k].as_string(), m.dest, m.legs, k, m.extra});
    return out;
}
OMap<std::vector<ConnRow>> Game::compute_connections(const std::vector<const Value*>& rs) const {
    OMap<std::vector<ConnRow>> out;
    ConnCfg cc = connections_cfg();
    if (!change_planes_q() || rs.empty()) return out;
    double turn = cfgd("Aircraft", "TurnaroundHours");
    struct First { std::string o, h, t; };
    std::vector<First> first; std::set<std::pair<std::string, std::string>> seen;
    for (const Value* r : rs) {
        std::string t1 = nominal_type(*r);
        for (const auto& pr : route_leg_pairs(*r)) if (seen.insert(pr).second) first.push_back(First{pr.first, pr.second, t1});
    }
    struct On { std::string dest; int legs; double miles, hours; std::vector<std::string> path; };
    OMap<std::vector<On>> onward;
    for (const Value* r : rs) {
        const Array& s = at(*r, "Airports").as_array();
        int n = (int)s.size();
        std::string t2 = nominal_type(*r);
        for (int k = 0; k < leg_count(*r); k++)
            for (const MarketRow& m : route_markets_from(*r, k, &t2)) {
                double tot = 0.0; for (double x : m.miles) tot = tot + x;
                std::vector<std::string> path;
                for (int i = 0; i <= m.legs; i++) path.push_back(s[(k + i) % n].as_string());
                onward[s[k].as_string()].push_back(On{m.dest, m.legs, tot, journey_hours(t2, m.miles), path});
            }
    }
    for (auto& e : onward) std::stable_sort(e.second.begin(), e.second.end(), [](const On& a, const On& b) { return a.hours < b.hours; });
    for (const First& f : first) {
        double m1 = distance(f.o, f.h);
        double b1 = block_hours(f.t, m1);
        const std::vector<On>* lst = onward.find(f.h);
        if (!lst) continue;
        // tickets._quickest_onward: per destination the quickest onward journey a traveller from o may take
        std::vector<const On*> best; std::set<std::string> have;
        for (const On& x : *lst)
            if (!have.count(x.dest) && x.dest != f.o && std::find(x.path.begin(), x.path.end(), f.o) == x.path.end()
                && circuity_ok(f.o, x.dest, m1 + x.miles)) { have.insert(x.dest); best.push_back(&x); }
        for (const On* x : best)
            if (1 + x->legs <= cc.max_legs)
                out[f.o + "|" + f.h].push_back(ConnRow{x->dest, m1, x->miles, f.h, b1 + turn + x->hours, block_hours(f.t, distance(f.o, x->dest)), 0.0});
    }
    return out;
}
bool Game::expected_connection_wait(const std::string& p, const std::string& h, const std::string& d, double& w) {
    ConnCfg cc = connections_cfg();
    double f = own_pair_frequency(p, h, d);
    if (f * cc.max_connect / (30.4 * 24.0) < 0.999) return false;
    w = std::max(cc.min_connect, 0.5 * 30.4 * 24.0 / f);
    return true;
}
const OMap<std::vector<ConnRow>>& Game::airline_connections(const std::string& p) {
    route_index();
    auto it = index_.airline_conn.find(p);
    if (it != index_.airline_conn.end()) return it->second;
    double mx = connections_cfg().max_journey;
    OMap<std::vector<ConnRow>> out;
    auto ci = index_.connections.find(p);
    if (ci != index_.connections.end())
        for (const auto& e : ci->second) {
            std::vector<ConnRow> keep;
            for (const ConnRow& x : e.second) {
                double w;
                if (expected_connection_wait(p, x.h, x.d, w) && x.hours + w <= mx) { ConnRow y = x; y.extra = std::max(0.0, x.hours + w - x.nonstop); keep.push_back(y); }
            }
            out[e.first] = keep;
        }
    return index_.airline_conn[p] = out;
}
V3 Game::connection_price(const std::string& p, const std::string& o, const std::string& d) {
    if (const Value* cp = get(at(S("players"), p), "ConnectionPrices")) if (const Value* v = get(*cp, o + "|" + d)) if (!v->is_null()) return v3(*v);
    Date dt = cur_date();
    const Market& mp = market_params(o, d, dt.y, dt.m);
    return V3{round_price(mp.Pref[0]), round_price(mp.Pref[1]), round_price(mp.Pref[2])};
}
V3 Game::through_price(const Value& r, const std::string& o, const std::string& d) {
    if (const Value* tp = get(r, "ThroughPrices")) if (const Value* v = get(*tp, o + "|" + d)) if (!v->is_null()) return v3(*v);
    Date dt = cur_date();
    const Market& mp = market_params(o, d, dt.y, dt.m);
    return V3{round_price(mp.Pref[0]), round_price(mp.Pref[1]), round_price(mp.Pref[2])};
}

}  // namespace asim
