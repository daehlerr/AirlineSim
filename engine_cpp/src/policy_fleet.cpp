// AirlineSim C++ engine (to-do 452), step 4. policy_fleet.cpp: the policy's aircraft orders (policyfleet.py: Spend, Mix,
// Choose, Trim losers, Replace, Rescue) and the route summary they lean on (reports.py). Line for line as the Python.
#include "policy.hpp"
#include <functional>

namespace asim {
using namespace pol;

namespace {
std::string memo_key(std::initializer_list<std::string> parts) { std::string k; for (const std::string& s : parts) { k += s; k += '\x1f'; } return k; }   // as in policy_routes.cpp (to-do 544)
double sd(const Value& st, const char* k, double d) { const Value* v = get(st, k); return v && v->is_number() ? v->as_double() : d; }
int64_t si(const Value& st, const char* k, int64_t d) { const Value* v = get(st, k); return v && v->is_number() ? v->as_int() : d; }
bool sb(const Value& st, const char* k, bool d) { const Value* v = get(st, k); return v ? truthy(*v) : d; }
std::string ss(const Value& st, const char* k, const char* d) { const Value* v = get(st, k); return v && v->type() == Value::Str ? v->as_string() : std::string(d); }
typedef std::vector<std::string> Strs;
typedef std::pair<std::string, std::string> Pair;
bool queued_q(const std::string& res) { return res.rfind("Queued", 0) == 0; }
std::string done_text(const std::string& res) { return queued_q(res) ? "queued" : "not done: " + res; }
const char* role_words(const std::string& r) { return r == "short" ? "short haul" : "long haul"; }
const char* share_key(const std::string& r) { return r == "short" ? "Short" : "Long"; }
const char* other_role(const std::string& r) { return r == "short" ? "long" : "short"; }
const char* const ROLES[2] = {"short", "long"};
std::string M(double x) { return fmt_money(x); }
std::string ds(int64_t day) { Date d = civil_from_days(day); return date_string(d.y, d.m, d.d); }
Strs bar_split(const std::string& s) {
    Strs out; size_t i = 0;
    for (;;) { size_t j = s.find('|', i); if (j == std::string::npos) { out.push_back(s.substr(i)); break; } out.push_back(s.substr(i, j - i)); i = j + 1; }
    return out;
}
typedef std::array<double, 20> Vec;
void add_vec(Vec& t, const Value& row) { const Array& a = row.as_array(); for (size_t i = 0; i < a.size() && i < 20; i++) t[i] += a[i].as_double(); }
double vec_revenue(const Vec& v) { return (v[7] + v[8] + v[9]) + v[19]; }      // to-do 469: with the air mail pay
double vec_profit(const Vec& v) { return (v[7] + v[8] + v[9]) - v[10]; }
std::set<int> days_of(const std::string& text) {
    std::set<int> out; size_t i = 0, n = text.size();
    while (i < n) {
        if (isdigit((unsigned char)text[i])) { size_t j = i; while (j < n && isdigit((unsigned char)text[j])) j++; out.insert(atoi(text.substr(i, j - i).c_str())); i = j; }
        else i++;
    }
    return out;
}
std::set<std::string> queued_arg(const Game& g, const std::string& p, const char* action, const char* key) {
    std::set<std::string> out;
    for (const Value* q : g.queued_actions(p, action)) { const Value* a = get(at(*q, "Args"), key); if (a && a->type() == Value::Str) out.insert(a->as_string()); }
    return out;
}
void olds_into(const Value* lst, std::set<std::string>& out) {
    if (lst && lst->type() == Value::Arr) for (const Value& e : lst->as_array()) out.insert(str(e, "Old"));
}
std::string replace_all(std::string s, const std::string& what, const std::string& with) {
    size_t i = 0;
    while ((i = s.find(what, i)) != std::string::npos) { s.replace(i, what.size(), with); i += with.size(); }
    return s;
}
struct RSPlan { std::string type; int64_t keep = 0, from = 0; double months = 0.0, extra = 0.0; };
RSPlan rs_of(const Value& v) {
    RSPlan pl; pl.type = str(v, "Type"); pl.keep = inum(v, "Keep"); pl.from = si(v, "From", 0); pl.months = num(v, "Months"); pl.extra = sd(v, "Extra", 0.0);
    return pl;
}
Value rs_value(const RSPlan& pl) {
    Object o; o["Type"] = Value(pl.type); o["Keep"] = Value(pl.keep); o["From"] = Value(pl.from); o["Months"] = Value(pl.months); o["Extra"] = Value(pl.extra);
    return Value(std::move(o));
}
struct Cand { double months; std::string rid, old, t; double extra, cost; bool has_plan = false; RSPlan plan; };
bool min_profit_ok(double g, const Value& st) {
    const Value& mp = at(st, "MinProfit");
    return mp.type() == Value::Str ? g > -1e17 : g > mp.as_double();
}
bool min_profit_any(const Value& st) { const Value& mp = at(st, "MinProfit"); return mp.type() == Value::Str && mp.as_string() == "any"; }
bool type_allowed(const std::string& t, const Value& st) {
    const std::string& ts = str(st, "Types");
    if (ts == "all") return true;
    size_t i = 0;
    for (;;) {
        size_t j = ts.find(',', i);
        if (strip(ts.substr(i, j == std::string::npos ? std::string::npos : j - i)) == t) return true;
        if (j == std::string::npos) return false;
        i = j + 1;
    }
}
double choose_score(double g, double price, double wait, double pb) { return (g * std::max(0.0, pb - wait) - price) / pb; }
}  // namespace

// ---------- Mix ----------
bool Game::mix_on(const std::string& p) const { return policy_mode(p, "Mix") != "off"; }
static std::string mix_text(int64_t sh, int64_t lg, const Value& st) {
    int64_t tot = std::max<int64_t>(1, sh + lg);
    std::string out;
    for (const char* r : ROLES) {
        int64_t c = r[0] == 's' ? sh : lg;
        if (!out.empty()) out += ", ";
        out += fmt("%s %d = %.0f%% (share %g%%)", role_words(r), (int)c, 100.0 * (double)c / (double)tot, num(st, share_key(r)));
    }
    return out;
}
std::set<std::string> Game::banned_roles(const std::string& p) const {
    std::set<std::string> out;
    if (!mix_on(p)) return out;
    const Value& st = policy_settings(p, "Mix");
    for (const char* r : ROLES) if (num(st, share_key(r)) <= 0) out.insert(r);
    return out;
}
bool Game::swap_ok(const std::string& p, const std::string& nw) const {
    if (!mix_on(p)) return true;
    const Value& st = policy_settings(p, "Mix");
    if (num(st, share_key(nw)) <= 0) return false;
    int64_t sh, lg; role_counts(p, sh, lg);
    return (double)((nw == "short" ? sh : lg) + 1) <= num(st, share_key(nw)) / 100.0 * (double)(sh + lg) + 1e-9;
}
void Game::mix_tick(const std::string& p) {
    Value& pl = at(S("players"), p);
    if (!mix_on(p)) { pl.as_object().erase("PolicyBuyMix"); return; }
    const Value& st = policy_settings(p, "Mix");
    std::string k = fmt("%g/%g", num(st, "Short"), num(st, "Long"));
    const Value* bm = get(pl, "PolicyBuyMix");
    if (!truthy(bm) || opt_s(*bm, "Key") != k) {
        Object o; o["Key"] = Value(k); o["Since"] = Value(cur_day()); o["short"] = Value(0); o["long"] = Value(0);
        put(pl, "PolicyBuyMix", Value(std::move(o)));
    }
}
std::vector<std::string> Game::mix_roles(const std::string& p) {
    if (!mix_on(p)) return {"short", "long"};
    mix_tick(p);
    const Value& st = policy_settings(p, "Mix");
    const Value& bm = at(at(S("players"), p), "PolicyBuyMix");
    int64_t n = inum(bm, "short") + inum(bm, "long");
    int64_t sh, lg; role_counts(p, sh, lg);
    struct Row { double gap; int64_t c; std::string r; };
    std::vector<Row> rows;
    for (const char* r : ROLES) {
        if (!(num(st, share_key(r)) > 0)) continue;
        double gap = num(st, share_key(r)) / 100.0 * (double)(n + 1) - (double)inum(bm, r);
        rows.push_back(Row{-py_round(gap, 9), r[0] == 's' ? sh : lg, r});
    }
    std::stable_sort(rows.begin(), rows.end(), [](const Row& a, const Row& b) {
        if (a.gap != b.gap) return a.gap < b.gap;
        if (a.c != b.c) return a.c < b.c;
        return a.r < b.r;
    });
    Strs out; for (const Row& x : rows) out.push_back(x.r);
    return out;
}
void Game::note_purchase(const std::string& p, const std::string& typ) {
    if (!mix_on(p)) return;
    mix_tick(p);
    Value& bm = at(at(S("players"), p), "PolicyBuyMix");
    std::string r = aircraft_role(typ);
    put(bm, r, Value(inum(bm, r) + 1));
}

// each aircraft's average monthly profit over the last three months (fixed costs included)
std::map<std::string, double> Game::earnings(const std::string& p) const {
    int mi = cur_month_index();
    std::vector<std::string> order; std::map<std::string, Vec> tot;
    for (const auto& e : S("stats").as_object()) {
        int m = atoi(e.first.c_str());
        if (m < mi - 3 || m > mi - 1) continue;
        for (const auto& row : e.second.as_object()) {
            Strs s = bar_split(row.first);
            if (s[1] == "*" || s[0] != p) continue;
            auto it = tot.find(s[2]);
            if (it == tot.end()) { Vec z; z.fill(0.0); it = tot.emplace(s[2], z).first; }
            add_vec(it->second, row.second);
        }
    }
    std::map<std::string, double> out;
    for (const auto& e : tot) out[e.first] = vec_profit(e.second) / 3.0;
    return out;
}
std::map<std::string, double> Game::feed_values(const std::string& p) {
    int mi = cur_month_index();
    std::map<std::string, double> out;
    for (int m = mi - 3; m < mi; m++) {
        OMap<double> f = month_feed(p, m);
        for (const auto& e : f) { auto it = out.find(e.first); double cur = it == out.end() ? 0.0 : it->second; out[e.first] = cur + e.second / 3.0; }
    }
    return out;
}
std::map<std::string, double> Game::aircraft_values(const std::string& p) {
    std::map<std::string, double> earn = earnings(p), feed = feed_values(p), out;
    std::map<std::string, int> on;
    for (const Value* a : aircraft_of(p)) if (!str(*a, "Route").empty()) on[str(*a, "Route")]++;
    for (const Value* a : aircraft_of(p)) {
        const std::string& rid = str(*a, "Route");
        auto e = earn.find(str(*a, "Id"));
        double v = e == earn.end() ? 0.0 : e->second;
        double f = 0.0;
        if (!rid.empty()) { auto fi = feed.find(rid); f = (fi == feed.end() ? 0.0 : fi->second) / (double)on[rid]; }
        out[str(*a, "Id")] = v + f;
    }
    return out;
}
static double value_of(const std::map<std::string, double>& value, const std::string& id) { auto it = value.find(id); return it == value.end() ? 0.0 : it->second; }

// ---------- to-do 486: hand down ----------
static const char* HAND_DOWN_WHY = "an aircraft of the type wanted is being traded in by another order, so it is kept and flies here instead, "
                                   "and no new one is bought";
static void hand_down_words(std::string& text, std::string& reason, const std::string& res) {
    if (res.rfind("Queued: no new", 0) != 0) return;
    text += "; instead, " + res.substr(8);
    reason += std::string("; hand down: ") + HAND_DOWN_WHY;
}
// instead of buying a new t: an aircraft of type t another order is trading in is kept (hand_down_donor); "" when there is none
std::string Game::hand_down(const std::string& p, const std::string& order, const std::string& t, const std::string& sell, const std::string& route) {
    const Value* c = get(config(), "HandDown");
    bool have_c = truthy(c) && c->type() == Value::Obj;
    if (have_c) { const Value* on = get(*c, "On"); if (on && !truthy(*on)) return ""; }
    double left = 5;
    if (have_c) if (const Value* v = get(*c, "MinYearsLeft")) left = v->as_double();
    std::set<std::string> donors, sells;
    handed(p, donors, sells);
    Array pend;
    { Array lst = sub_array(at(S("players"), p), "PolicyReplace").as_array(); for (const Value& e : lst) if (!truthy(get(e, "Hand")) && !truthy(get(e, "Age"))) pend.push_back(e); }
    { Array lst = sub_array(at(S("players"), p), "PolicyMix").as_array(); for (const Value& e : lst) pend.push_back(e); }
    { Array lst = sub_array(at(S("players"), p), "PolicyClose").as_array(); for (const Value& e : lst) pend.push_back(e); }
    Date today = cur_date();
    bool found = false; int64_t bday = 0; std::string bid; Value be;
    for (const Value& e : pend) {
        const std::string old = str(e, "Old");
        const Value* a = get(S("aircraft"), old);
        if (!a || str(*a, "Owner") != p || str(*a, "Type") != t || donors.count(old) || sells.count(old) || (!sell.empty() && old == sell)) continue;
        Date d1 = date_of(at(*a, "Purchased"));
        int age = today.y - d1.y - ((today.m < d1.m || (today.m == d1.m && today.d < d1.d)) ? 1 : 0);
        std::string tag = opt_s(e, "Tag");
        if (useful_life(t) - age < left || tag.empty()) continue;
        bool pending = false;
        for (const Value* o : orders_of(p)) if (opt_s(*o, "Tag") == tag) { pending = true; break; }
        if (!pending) for (const Value* q : queued_actions(p, "BuyAircraft")) if (opt_s(at(*q, "Args"), "Tag") == tag) { pending = true; break; }
        if (!pending) continue;
        int64_t k = days_from_civil(d1);
        if (!found || k < bday || (k == bday && old < bid)) { found = true; bday = k; bid = old; be = e; }
    }
    if (!found) return "";
    Object h;
    h["Donor"] = Value(bid); h["DonorTag"] = at(be, "Tag"); h["Sell"] = Value(sell); h["Route"] = Value(route); h["Order"] = Value(order);
    h["Day"] = Value(cur_day()); h["Type"] = Value(t);
    sub_array(at(S("players"), p), "PolicyHandDown").as_array().push_back(Value(std::move(h)));
    double saved = aircraft_price(t, today.y) - aircraft_sale_value(at(S("aircraft"), bid));
    std::string what = order == "Replace" ? "takes the place of " + str(at(S("aircraft"), sell), "Type") + " " + sell + ", which is sold then"
                     : !sell.empty() ? "flies where it adds most, and " + str(at(S("aircraft"), sell), "Type") + " " + sell + " is sold then"
                     : std::string("flies where it adds most");
    return "Queued: no new " + t + ": " + t + " " + bid + ", which a new " + str(be, "Type") + " replaces, is kept and, when that one arrives, " + what +
           " (hand down; it saves about " + M(saved) + ", a new " + t + "'s price less what " + bid + " would sell for)";
}
// the new aircraft that replaces aid has arrived: a handed-down aid is kept; "" when it is not handed down (it is sold as before)
std::string Game::hand_down_at_delivery(const std::string& p, const std::string& aid) {
    Value* lst = get(at(S("players"), p), "PolicyHandDown");
    if (!truthy(lst)) return "";
    Array& arr = lst->as_array();
    size_t i = 0;
    for (; i < arr.size(); i++) if (str(arr[i], "Donor") == aid) break;
    if (i == arr.size()) return "";
    Value e = arr[i];
    arr.erase(arr.begin() + (long)i);
    const std::string sell = opt_s(e, "Sell"), order = str(e, "Order");
    const Value* sv = sell.empty() ? nullptr : get(S("aircraft"), sell);
    if (!sell.empty() && (!sv || str(*sv, "Owner") != p)) return "";
    std::string rid, gone;
    if (sv) {
        const std::string sroute = str(*sv, "Route"), stype = str(*sv, "Type"), eroute = opt_s(e, "Route");
        rid = order == "Mix" ? std::string() : (!sroute.empty() && route_owned_q(p, sroute)) ? sroute : (!eroute.empty() && route_owned_q(p, eroute)) ? eroute : std::string();
        std::string res = sell_aircraft(p, sell);
        gone = queued_q(res) ? stype + " " + sell + " is sold" : stype + " " + sell + " is not sold: " + res;
    }
    std::string where;
    if (!rid.empty() && rid != str(at(S("aircraft"), aid), "Route")) {
        std::string res = assign_by_hand(p, aid, rid);
        where = queued_q(res) ? "it joins route " + rid : "it cannot join route " + rid + " (" + res + ")";
        if (!queued_q(res)) unassign_route(p, aid);
    } else if (!rid.empty()) where = "it stays on route " + rid;
    else { unassign_route(p, aid); where = "it leaves its route, free for another"; }
    return "handed down (" + order + " order of " + ds(inum(e, "Day")) + "): " + where + (gone.empty() ? std::string() : "; " + gone);
}
// a hand-down whose aircraft is gone, or whose replacement is no longer coming, is forgotten
void Game::tidy_hand_downs(const std::string& p) {
    if (!truthy(get(at(S("players"), p), "PolicyHandDown"))) return;
    std::set<std::string> tags;
    for (const char* k : {"PolicyReplace", "PolicyMix", "PolicyClose"}) {
        Array lst = sub_array(at(S("players"), p), k).as_array();
        for (const Value& e : lst) tags.insert(opt_s(e, "Tag"));
    }
    Array keep;
    for (const Value& e : at(at(S("players"), p), "PolicyHandDown").as_array()) {
        const Value* a = get(S("aircraft"), str(e, "Donor"));
        if (a && str(*a, "Owner") == p && tags.count(str(e, "DonorTag"))) keep.push_back(e);
    }
    at(at(S("players"), p), "PolicyHandDown") = Value(std::move(keep));
}

// aircraft of the kind that Mix may trade in, weakest first
std::vector<std::string> Game::sell_down_candidates(const std::string& p, const std::string& role, const std::map<std::string, double>& value,
                                                    const std::vector<std::string>& skip) {
    std::set<std::string> gone = trade_ins(p);
    for (const std::string& x : queued_arg(*this, p, "SellAircraft", "Aircraft")) gone.insert(x);
    olds_into(get(at(S("players"), p), "PolicyReplace"), gone);
    olds_into(&sub_array(at(S("players"), p), "PolicyMix"), gone);
    for (const std::string& x : skip) gone.insert(x);
    { std::set<std::string> donors, sells; handed(p, donors, sells); for (const std::string& x : donors) gone.insert(x); }
    std::vector<const Value*> mine;
    for (const Value* a : aircraft_of(p)) if (!gone.count(str(*a, "Id"))) mine.push_back(a);
    std::map<std::string, int> on;
    for (const Value* a : mine) if (!str(*a, "Route").empty()) on[str(*a, "Route")]++;
    int mi = cur_month_index();
    struct Row { bool routed; double v; std::string id; };
    std::vector<Row> rows;
    for (const Value* a : mine) {
        const std::string& rid = str(*a, "Route");
        if (aircraft_role(str(*a, "Type")) == role && month_index(date_of(at(*a, "Purchased"))) <= mi - 3 && (rid.empty() || on[rid] > 1))
            rows.push_back(Row{!rid.empty(), value_of(value, str(*a, "Id")), str(*a, "Id")});
    }
    std::stable_sort(rows.begin(), rows.end(), [](const Row& a, const Row& b) {
        if (a.routed != b.routed) return !a.routed;
        if (a.v != b.v) return a.v < b.v;
        return a.id < b.id;
    });
    Strs out; for (const Row& x : rows) out.push_back(x.id);
    return out;
}
std::string Game::order_mix(const std::string& p, const std::string& old, const std::string& t) {
    std::string tag = "Mix|" + old;
    { std::string hd = hand_down(p, "Mix", t, old, ""); if (!hd.empty()) return hd; }
    std::string res = buy_aircraft(p, t, nullptr, tag, old);
    if (queued_q(res)) {
        Object e; e["Old"] = Value(old); e["Type"] = Value(t); e["Day"] = Value(cur_day()); e["Tag"] = Value(tag);
        sub_array(at(S("players"), p), "PolicyMix").as_array().push_back(Value(std::move(e)));
    }
    return res;
}
static const int MIX_WAIT_DAYS = 30;
// the new aircraft whose order carries the tag ("" when none has arrived), and whether it is still on order or queued
static std::string arrived(const Game& g, const std::string& p, const std::string& tag) {
    for (const Value* a : g.aircraft_of(p)) if (opt_s(*a, "Tag") == tag) return str(*a, "Id");
    return "";
}
static bool still_ordered(const Game& g, const std::string& p, const std::string& tag) {
    for (const Value* o : g.orders_of(p)) if (opt_s(*o, "Tag") == tag) return true;
    for (const Value* q : g.queued_actions(p, "BuyAircraft")) if (opt_s(at(*q, "Args"), "Tag") == tag) return true;
    return false;
}
std::string Game::mix_take_route(const std::string& p, const std::string& new_id, const std::string& old_id) {
    const std::string rid = str(at(S("aircraft"), old_id), "Route");
    if (rid.empty() || !route_owned_q(p, rid)) return "the old one flew no route";
    const Value& nw = at(S("aircraft"), new_id);
    const std::string ntype = str(nw, "Type");
    if (!str(nw, "Route").empty()) return new_id + " already flies route " + str(nw, "Route") + ", so route " + rid + " is left without aircraft";
    Strs stops = strings_of(at(at(S("routes"), rid), "Airports"));
    Tree tree = build_tree(p, ntype, str(nw, "Location"));
    Plan plan; plan.stops = stops; plan.route = rid; plan.gain = 0.0;
    if (!tree.join(stops, plan.at, plan.path, plan.ferry_cost))
        return "no repositioning flight takes " + ntype + " " + new_id + " to route " + rid + ", so the route is left without aircraft";
    std::string res = carry_out(p, new_id, plan);
    if (!res.empty()) return new_id + " could not be sent to route " + rid + " (" + res + ")";
    return new_id + " takes route " + rid;
}
void Game::mix_deliveries(const std::string& p) {
    Array lst = sub_array(at(S("players"), p), "PolicyMix").as_array();
    if (lst.empty()) return;
    Array keep;
    Strs all_olds; for (const Value& x : lst) all_olds.push_back(str(x, "Old"));
    for (Value& e : lst) {
        const std::string old_id = str(e, "Old"), tag = str(e, "Tag");
        const Value* old = get(S("aircraft"), old_id);
        if (!old || str(*old, "Owner") != p) continue;
        std::string new_id = arrived(*this, p, tag);
        if (new_id.empty()) { if (still_ordered(*this, p, tag)) keep.push_back(e); continue; }
        const std::string old_type = str(*old, "Type"), old_route = str(*old, "Route");
        std::string role = aircraft_role(old_type);
        bool others = old_route.empty();
        if (!others) for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == old_route && str(*a, "Id") != old_id) { others = true; break; }
        std::string go = old_id, placed;
        if (!others) {
            Strs alt = sell_down_candidates(p, role, aircraft_values(p), all_olds);
            if (alt.empty()) {
                if (!has(e, "WaitSince")) put(e, "WaitSince", Value(cur_day()));
                if (cur_day() - inum(e, "WaitSince") < MIX_WAIT_DAYS) { keep.push_back(e); continue; }
                placed = mix_take_route(p, new_id, old_id);
            } else go = alt[0];
        }
        std::string hd = go == old_id ? hand_down_at_delivery(p, go) : std::string();
        std::string res = !hd.empty() ? std::string("Queued") : sell_aircraft(p, go);
        const std::string new_type = str(at(S("aircraft"), new_id), "Type"), go_type = str(at(S("aircraft"), go), "Type");
        std::string text = new_type + " " + new_id + " has arrived; " + go_type + " " + go + " is " + (!hd.empty() ? hd : queued_q(res) ? "sold" : "not sold: " + res);
        std::string why = "the Mix trade-in ordered on " + ds(inum(e, "Day"));
        const Value* ws = get(e, "WaitSince");
        if (ws && !ws->is_null() && go == old_id) {
            why += "; " + old_id + " was the only aircraft on route " + old_route + " and no other " + role_words(role) +
                   " aircraft could take its place, so after waiting a month it is sold anyway; " + placed;
            text += " (waited a month: it was the only aircraft on its route)";
        }
        if (go != old_id) why += "; " + old_id + " is now the last aircraft on route " + old_route + ", so the weakest other " + role_words(role) + " aircraft goes";
        std::string did = log_decision(p, "Mix", "act", Value(new_id), text, queued_q(res) ? "queued" : "not done", why);
        tell(p, "Policy: " + text + ".", did);
    }
    put(at(S("players"), p), "PolicyMix", Value(std::move(keep)));
}

// ---------- where one more aircraft adds most (Choose) ----------
std::vector<std::string> Game::airports_by_delivery(const std::string& p, const std::string& typ) const {
    int y, m; month_from_index(estimated_delivery_month(typ), y, m);
    int64_t first = days_from_civil(Date{y, m, 1});
    std::string home = home_base(p);
    Strs out;
    for (const std::string& c : airport_order_) {
        if (c == home) { out.push_back(c); continue; }
        const Value* r = rights_record(p, c);
        if (r && days_from_civil(date_of(at(*r, "Effective"))) <= first) out.push_back(c);
    }
    return out;
}
Somewhere Game::gain_somewhere(const std::string& p, const std::string& typ, PolDay& day, int age) {
    const std::string mk = age ? typ + "\x1f" + std::to_string(age) : typ;
    auto it = day.somewhere.find(mk);
    if (it != day.somewhere.end()) return it->second;
    const bool weigh = policies_weigh_age();         // to-do 544
    const int yr = cur_date().y;
    double rng = num(aircraft_type(typ), "Range");
    Strs aps = airports_by_delivery(p, typ);
    ReachLegs reach = reach_legs(aps, rng, home_base(p));
    Somewhere best;
    Strs rids; for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        const Value& r = at(S("routes"), rid);
        const Value& pl = at(S("players"), p);
        if (str(r, "Type") != "Periodic" || listed(pl, "PolicyFerries", rid) || listed(pl, "PolicyRetire", rid)) continue;
        std::vector<Pair> legs = route_leg_pairs(r);
        bool far = false; for (const Pair& pr : legs) if (distance(pr.first, pr.second) > rng) { far = true; break; }
        bool touch = false; for (const Value& x : at(r, "Airports").as_array()) if (reach.legs.count(x.as_string())) { touch = true; break; }
        if (far || !touch) continue;
        if (!dropped_leg(p, legs).empty()) continue;
        double g = day_gain(day, rid, typ);
        if (weigh) g = g + age_saving(typ, yr, age, day_gain_fly(day, rid, typ));
        if (g > best.g) { best.g = g; best.where = "route " + rid + " (" + dash(strings_of(at(at(S("routes"), rid), "Airports"))) + ")"; best.spot = Spot{1, rid, ""}; }
    }
    V3 seats = seats_from_split(typ, at(at(S("players"), p), "DefaultSplit"));
    struct Q { double v; std::string a, b; };
    std::vector<Q> quick;
    std::map<std::string, std::string> flown = shuttle_routes(*this, p);
    Strs near; for (const std::string& a : aps) if (reach.legs.count(a)) near.push_back(a);
    for (size_t i = 0; i < near.size(); i++) for (size_t j = i + 1; j < near.size(); j++) {
        const std::string& a = near[i]; const std::string& b = near[j];
        if (distance(a, b) <= rng && !flown.count(pair_key(a, b)) && dropped_leg(p, {{a, b}}).empty()) {
            auto pc = day.pairs.find(pair_key(a, b));
            quick.push_back(Q{ai_route_profit(a, b, typ, seats, pc == day.pairs.end() ? 0.0 : (double)pc->second, {}), a, b});
        }
    }
    std::vector<Q> tried = quick;
    std::stable_sort(tried.begin(), tried.end(), [](const Q& x, const Q& y) { return -x.v < -y.v; });
    if (tried.size() > 8) tried.resize(8);
    // to-do 493: the pairs the airline's route studies found profitable are projected too, whatever the quick estimate
    // makes of them (in the order they were found, after the best eight)
    std::set<Pair> studied = studied_pairs(p);
    if (!studied.empty()) {
        auto key = [](const Q& x) { return x.a < x.b ? Pair{x.a, x.b} : Pair{x.b, x.a}; };
        std::set<Pair> have; for (const Q& x : tried) have.insert(key(x));
        for (const Q& x : quick) if (studied.count(key(x)) && !have.count(key(x))) tried.push_back(x);
    }
    for (size_t i = 0; i < tried.size(); i++) {
        const Q& q = tried[i];
        auto pn = day.planned.find(pair_key(q.a, q.b));
        int n = pn == day.planned.end() ? 0 : pn->second;
        double g1 = day_project_new(day, q.a, q.b, typ, n + 1);
        double g = g1 - day_project_new(day, q.a, q.b, typ, n);
        if (weigh) {
            double f1 = day_flying(day, memo_key({"new", q.a, q.b, typ, std::to_string(n + 1)}));
            g = g + age_saving(typ, yr, age, f1 - day_flying(day, memo_key({"new", q.a, q.b, typ, std::to_string(n)})));
        }
        if (g > best.g) { best.g = g; best.where = "a new route " + q.a + "-" + q.b; best.spot = Spot{2, q.a, q.b}; }
    }
    day.somewhere[mk] = best;
    return best;
}
void Game::commit_spot(PolDay& day, const Spot& spot) {
    if (spot.kind == 0) return;
    if (spot.kind == 1) { int n = day_route_n(day, spot.a); day.routes[spot.a] = n + 1; }
    else day.planned[pair_key(spot.a, spot.b)]++;
    day.somewhere.clear();
}
void Game::reserve_orders(const std::string& p, PolDay& day) {
    if (day.reserved) return;
    day.reserved = true;
    Strs types;
    for (const std::string& aid : idle_aircraft(p)) types.push_back(str(at(S("aircraft"), aid), "Type"));
    std::vector<const Value*> os = orders_of(p);
    std::stable_sort(os.begin(), os.end(), [](const Value* a, const Value* b) {
        if (num(*a, "Delivery") != num(*b, "Delivery")) return num(*a, "Delivery") < num(*b, "Delivery");
        return str(*a, "Id") < str(*b, "Id");
    });
    for (const Value* o : os) types.push_back(str(*o, "Type"));
    for (const Value* q : queued_actions(p, "BuyAircraft")) types.push_back(str(at(*q, "Args"), "Type"));
    for (const std::string& t : types) { Somewhere s = gain_somewhere(p, t, day); commit_spot(day, s.spot); }
}
int Game::wait_months(const std::string& t) const { return std::max(0, estimated_delivery_month(t) - cur_month_index()); }
double Game::choice_score(const Value& st, double g, double price, const std::string& t, double pb) const {
    return sb(st, "CountWait", true) ? choose_score(g, price, (double)wait_months(t), pb) : g - price / pb;
}
std::vector<Choice> Game::choose(const std::string& p, PolDay* day, const std::string& role, const double* room) {
    const Value& st = policy_settings(p, "Choose");
    double pb = std::max(1e-9, num(st, "PaybackMonths"));
    int yr = cur_date().y;
    std::vector<Choice> out;
    bool quick = ss(st, "Estimate", "") == "quick";
    if (quick) {
        std::string home = home_base(p);
        Strs aps = effective_airports(p);
        bool ferry = truthy(get(policy_settings(p, "RouteIdle"), "Ferry")) && policy_mode(p, "RouteIdle") != "off";
        std::map<std::string, int> counts = ai_pair_counts();
        for (const std::string& t : available_types(yr)) {
            double price = aircraft_price(t, yr);
            if ((!role.empty() && aircraft_role(t) != role) || !type_allowed(t, st) || (sb(st, "AffordableOnly", false) && room && price > *room)) continue;
            double rng = num(aircraft_type(t), "Range");
            V3 seats = seats_from_split(t, at(at(S("players"), p), "DefaultSplit"));
            for (size_t i = 0; i < aps.size(); i++) for (size_t j = i + 1; j < aps.size(); j++) {
                const std::string& a = aps[i]; const std::string& b = aps[j];
                if (distance(a, b) > rng) continue;
                double fc = 0.0; std::string via;
                if (home == a || home == b) {}
                else if (ferry && std::min(distance(home, a), distance(home, b)) <= rng) {
                    const std::string& nr = distance(home, a) <= distance(home, b) ? a : b;
                    fc = ferry_cost(t, home, nr);
                    via = " (after a " + M(ferry_cost(t, home, nr)) + " flight from " + home + ")";
                } else continue;
                auto pc = counts.find(pair_key(a, b));
                double prof = ai_route_profit(a, b, t, seats, pc == counts.end() ? 0.0 : (double)pc->second, {});
                double g = prof - fc;
                if (!min_profit_ok(g, st)) continue;
                out.push_back(Choice{choice_score(st, g, price, t, pb), t, g, a + "-" + b + via, price, Spot{2, a, b}, prof});
            }
        }
        if (sb(st, "MustPayBack", false)) { std::vector<Choice> k; for (const Choice& x : out) if (x.score > 0) k.push_back(x); out.swap(k); }
        std::stable_sort(out.begin(), out.end(), [](const Choice& x, const Choice& y) { return -x.score < -y.score; });
    } else {
        for (const std::string& t : available_types(yr)) {
            if ((!role.empty() && aircraft_role(t) != role) || !type_allowed(t, st)) continue;
            double price = aircraft_price(t, yr);
            if (sb(st, "AffordableOnly", false) && room && price > *room) continue;
            Somewhere s = gain_somewhere(p, t, *day);
            if (s.spot.kind == 0 || !min_profit_ok(s.g, st)) continue;
            out.push_back(Choice{choice_score(st, s.g, price, t, pb), t, s.g, s.where, price, s.spot, s.g});
        }
        if (sb(st, "MustPayBack", false)) { std::vector<Choice> k; for (const Choice& x : out) if (x.score > 0) k.push_back(x); out.swap(k); }
        std::stable_sort(out.begin(), out.end(), [](const Choice& x, const Choice& y) {
            if (-x.score != -y.score) return -x.score < -y.score;
            if (x.price != y.price) return x.price < y.price;
            return x.type < y.type;
        });
    }
    // to-do 495 (policyfleet.pays_in_life): only a type whose gain per month, over its useful life less the wait for
    // delivery, pays its price; the game's last day no longer counts (build 75f left out types delivered after it)
    { std::vector<Choice> k; for (const Choice& x : out) if (x.g * std::max(0.0, 12.0 * useful_life(x.type) - (double)wait_months(x.type)) > x.price) k.push_back(x); out.swap(k); }
    if (sb(st, "HeedWarning", false) && !out.empty()) {
        double base = projected_airline_month(p);
        double months = (double)grace_months();      // federation stage F0: the bank seam
        for (size_t i = 0; i < out.size(); i++) {
            double total = base + out[i].est;
            double left = cash_free(p) - aircraft_price(out[i].type, yr);
            bool warn = total < 0 && left < months * -total;
            if (!warn) return std::vector<Choice>(out.begin() + i, out.end());
        }
        return {};
    }
    return out;
}
std::string Game::choose_text(const std::string& p, const std::vector<Choice>& c) const {
    const Value& st = policy_settings(p, "Choose");
    double pb = num(st, "PaybackMonths");
    bool quick = ss(st, "Estimate", "") == "quick";
    std::string flags;
    static const char* const F[3][2] = {{"affordable_only", "AffordableOnly"}, {"must_pay_back", "MustPayBack"}, {"heed_warning", "HeedWarning"}};
    for (auto& f : F) if (sb(st, f[1], false)) flags += std::string(" ") + f[0] + "=on";
    Strs rows;
    for (size_t i = 0; i < c.size() && i < 3; i++) {
        const Choice& x = c[i];
        if (!sb(st, "CountWait", true))
            rows.push_back(x.type + " on " + x.where + " " + M(x.g) + " per month" + (quick ? " (quick estimate)" : "") + ", less " + M(x.price) + " / " + gfmt(pb) + " = " + M(x.score));
        else {
            int w = wait_months(x.type);
            rows.push_back(x.type + " " + M(x.g) + " per month" + (quick ? " on " + x.where : std::string()) + " for the " + gfmt(std::max(0.0, pb - w)) +
                           " months left after a " + std::to_string(w) + "-month wait for delivery, less " + M(x.price) + ", / " + gfmt(pb) + " = " + M(x.score));
        }
    }
    return "Choose payback_months=" + gfmt(pb) + (quick ? " estimate=quick" : "") + flags + ": " + join(rows, "; ");
}

// ---------- Spend ----------
static int64_t on_order(const Game& g, const std::string& p) {
    int64_t n = 0;
    for (const Value* o : g.orders_of(p)) if (!truthy(get(*o, "TradeIn"))) n++;
    for (const Value* q : g.queued_actions(p, "BuyAircraft")) if (!truthy(get(at(*q, "Args"), "TradeIn"))) n++;
    return n;
}
static bool suggestion_of_order(Game& g, const std::string& p, const char* order) {
    for (const Value& x : g.suggestions(p)) if (opt_s(x, "Order") == order) return true;
    return false;
}
void Game::spend(const std::string& p, DayPtr& dayp, bool turn) {
    std::string md = policy_mode(p, "Spend");
    if (md == "off") return;
    const Value& st = policy_settings(p, "Spend");
    int64_t every = si(st, "Every", 0);
    if (turn != (every > 0)) return;
    if (turn) { if (!turn_due(p, "Spend", every)) return; }
    else { const std::string& days = str(st, "Days"); if (!strip(days).empty() && !days_of(days).count(cur_date().d)) return; }
    if (has(at(S("players"), p), "RedDeadline")) return;
    if (md == "suggest" && (suggested_q(p, "Spend|buy") || skipped_q(p, "Spend|buy"))) return;
    if (sb(st, "SkipAfterLoss", false)) {
        Summary last = month_totals(p, cur_month_index() - 1);
        if (last.departures > 0 && last.profit <= 0) {
            log_once(p, "loss", "Spend", md, "fleet", "the airline lost " + M(-last.profit) + " last month (skip_after_loss=on)");
            return;
        }
    }
    bool quick = ss(policy_settings(p, "Choose"), "Estimate", "") == "quick";
    bool have_budget = false; double budget = 0.0;
    for (;;) {
        if (truthy(get(st, "PerDay")) && (double)queued_actions(p, "BuyAircraft").size() >= num(st, "PerDay")) return;
        if (fleet_full_q(p)) {
            size_t before = trade_ins(p).size();
            if (mix_on(p)) trade_to_mix(p, ensure_day(dayp, p));
            if (ss(policy_settings(p, "Choose"), "AtLimit", "") == "trade_in" && trade_ins(p).size() == before && !suggestion_of_order(*this, p, "Mix"))
                trade_weakest(p, ensure_day(dayp, p), md);
            else if (!mix_on(p))
                log_once(p, "full", "Spend", md, "fleet", fmt("fleet limit of %d aircraft reached (orders count)", (int)max_fleet(p)));
            return;
        }
        if (truthy(get(st, "MaxOnOrder"))) {
            int64_t lim = (int64_t)(num(st, "MaxOnOrder") + num(st, "PerAircraft") * (double)aircraft_of(p).size());
            if (on_order(*this, p) >= lim) {
                log_once(p, "onorder", "Spend", md, "fleet", fmt("%d aircraft on order already, the most Spend allows (max_on_order=%d", (int)on_order(*this, p), (int)inum(st, "MaxOnOrder")) +
                         (truthy(get(st, "PerAircraft")) ? " per_aircraft=" + gfmt(num(st, "PerAircraft")) : std::string()) + ")");
                return;
            }
        }
        double free = spendable(p);
        if (!have_budget) { budget = num(st, "Share") * free; have_budget = true; }
        double room = std::min(free, budget);
        if (!quick) reserve_orders(p, ensure_day(dayp, p));
        FleetPick pick = pick_purchase(p, dayp.get(), md, room);
        if (!pick.ok) {
            // build 89 (to-do 472): an airline that cannot pay for any new type, or has no aircraft at all, buys a used
            // aircraft from the bank when one pays
            if (md != "act" || !used_on_q()) return;
            PolDay& day = ensure_day(dayp, p);
            if (!aircraft_of(p).empty() || !orders_of(p).empty()) return;     // only an airline with no aircraft and none on order
            const Value& cst = policy_settings(p, "Choose");
            double pb = std::max(1e-9, num(cst, "PaybackMonths"));
            std::vector<const Value*> offers;
            if (const Value* u = get(S("economy"), "UsedAircraft"))
                for (const auto& e : u->as_object()) if (num(e.second, "Price") <= room) offers.push_back(&e.second);
            std::stable_sort(offers.begin(), offers.end(), [](const Value* a, const Value* b) {
                double pa = num(*a, "Price"), pb2 = num(*b, "Price");
                return pa != pb2 ? pa < pb2 : str(*a, "Id") < str(*b, "Id");
            });
            bool found = false; double best_sc = 0.0; const Value* bx = nullptr; Somewhere bs;
            for (const Value* x : offers) {
                const std::string& uid = str(*x, "Id");
                if (opt_s(*x, "Seller") == p) continue;       // a policy never buys back a used aircraft its own airline sold
                if (!type_allowed(str(*x, "Type"), cst)) continue;
                bool asked = false;
                for (const Value& q : S("queue").as_array()) if (str(q, "Action") == "BuyUsed" && opt_s(at(q, "Args"), "Used") == uid) { asked = true; break; }
                if (asked) continue;
                int uage = 0;                         // to-do 544: the used aircraft's own age
                { Date d1 = date_of(at(*x, "Purchased")), d2 = cur_date(); uage = std::max(0, d2.y - d1.y - ((d2.m < d1.m || (d2.m == d1.m && d2.d < d1.d)) ? 1 : 0)); }
                Somewhere s = gain_somewhere(p, str(*x, "Type"), day, uage);
                if (s.spot.kind == 0 || s.g <= 0 || !min_profit_ok(s.g, cst)) continue;
                double sc = choose_score(s.g, num(*x, "Price"), 0, pb);
                if (!found || sc > best_sc) { found = true; best_sc = sc; bx = x; bs = s; }
            }
            if (!found) return;
            const std::string uid = str(*bx, "Id"), utype = str(*bx, "Type");
            double uprice = num(*bx, "Price");
            std::string text = "buy a used " + utype + " " + uid + ", " + used_age_text(*bx) + " for " + M(uprice) + " (about " + M(bs.g) + " per month on " + bs.where + ")";
            std::string why = used_why(p, room);
            std::string res = buy_used(p, uid);
            if (!queued_q(res)) { log_decision(p, "Spend", md, Value("fleet"), text, "not done: " + res, why); return; }
            std::string did = log_decision(p, "Spend", md, Value("fleet"), text, "queued", why);
            tell(p, "Policy: " + text + ".", did);
            note_purchase(p, utype);
            budget -= uprice;
            if (!quick) commit_spot(day, bs.spot);
            continue;
        }
        const Choice& c = pick.choice;
        std::string text = "order a " + c.type + " for " + M(c.price) + " (about " + M(c.g) + " per month on " + c.where + ")";
        if (md == "suggest") {
            std::string did = log_decision(p, "Spend", md, Value("fleet"), text, "proposed", pick.why);
            Object plan; plan["Type"] = Value(c.type);
            suggest(p, "Spend|buy", "Spend", upper_first(text), Value(std::move(plan)), did);
            return;
        }
        std::string res = hand_down(p, "Spend", c.type, "", "");
        if (res.empty()) res = buy_aircraft(p, c.type);
        if (!queued_q(res)) { log_decision(p, "Spend", md, Value("fleet"), text, "not done: " + res, pick.why); return; }
        if (res.rfind("Queued: no new", 0) == 0) { text += "; " + res.substr(8); pick.why += std::string("; hand down: ") + HAND_DOWN_WHY; }
        std::string did = log_decision(p, "Spend", md, Value("fleet"), text, "queued", pick.why);
        tell(p, "Policy: " + text + ".", did);
        note_purchase(p, c.type);
        if (!pick.owe.empty()) put(at(at(S("players"), p), "PolicyBuyMix"), "Owed", Value(pick.owe));
        else if (mix_on(p) && pick.due == aircraft_role(c.type)) at(at(S("players"), p), "PolicyBuyMix").as_object().erase("Owed");
        if (res.rfind("Queued: no new", 0) != 0) budget -= c.price;      // a hand-down buys nothing
        if (!quick) commit_spot(*dayp, c.spot);
    }
}
std::string Game::used_why(const std::string& p, double room) const {
    double c = 0.0;
    bool have = cheapest_new(c);
    std::string dear = (have && c != 0.0) ? "no new type costs " + M(std::max(0.0, room)) + " or less (the cheapest costs " + M(c) + ")" : std::string("no new type is on sale");
    return "the airline has no aircraft and none on order" + ((!have || c > room) ? "; " + dear : std::string());
}
static const int SAVE_MONTHS = 3;
SaveReach Game::save_reach(const std::string& p, double need, const double* room) {
    int mi = cur_month_index();
    auto hist = [&]() -> Value& { return sub_object(at(S("players"), p), "PolicySpendRoom"); };
    hist();
    if (room && !has(hist(), std::to_string(mi))) {
        put(hist(), std::to_string(mi), Value(py_round_int(*room)));
        Strs old; for (const auto& e : hist().as_object()) if (atoi(e.first.c_str()) < mi - SAVE_MONTHS) old.push_back(e.first);
        for (const std::string& k : old) hist().as_object().erase(k);
    }
    if (need <= 0) return SaveReach{true, "cash is enough"};
    std::vector<double> profits;
    for (int k = 1; k <= 3; k++) { Summary m = month_totals(p, mi - k); if (m.departures > 0) profits.push_back(m.profit); }
    if (profits.empty()) return SaveReach{false, "with no month of flights yet there is no recent profit to save from"};
    double tot = 0.0; for (double x : profits) tot = tot + x;
    double rate = tot / (double)profits.size();
    std::string how = "the recent profit of " + M(rate) + " per month";
    int back = 0;
    for (int k = SAVE_MONTHS; k > 0; k--) if (has(hist(), std::to_string(mi - k))) { back = k; break; }
    if (back && room) {
        double grew = (*room - num(hist(), std::to_string(mi - back))) / (double)back;
        if (grew < rate) {
            rate = grew;
            how = std::string("the pace cash above the reserve grew over the last ") + (back == 1 ? std::string("month") : std::to_string(back) + " months") + " (" + M(rate) +
                  " per month, after landing rights, tax and other buying)";
        }
    }
    if (rate <= 0) return SaveReach{false, "at " + how + " saving would not reach it"};
    double n = need / rate;
    if (n > SAVE_MONTHS) return SaveReach{false, "saving the " + M(need) + " more at " + how + fmt(" would take about %.0f months (more than %d)", n, SAVE_MONTHS)};
    return SaveReach{true, "saving the " + M(need) + " more takes about " + fmt("%.1f", n) + " months at " + how};
}
std::string Game::no_type_text(const std::string& p, PolDay* day, const double* room, const std::string& cash_why, const std::string& role) {
    const Value& st = policy_settings(p, "Choose");
    std::string adding = min_profit_any(st) ? std::string() : " adding more than " + M(num(st, "MinProfit")) + " per month";
    std::string text = "no type on sale" + (str(st, "Types") == "all" ? std::string() : " of types=" + str(st, "Types")) + " has a route it can reach from " + home_base(p) + adding;
    if (room && sb(st, "AffordableOnly", false)) {
        std::vector<Choice> dear = choose(p, day, role, nullptr);
        if (!dear.empty()) {
            const Choice& x = dear[0];
            return "no type that " + cash_why + " allows (" + M(std::max(0.0, *room)) + ") has a route it can reach from " + home_base(p) + adding + "; the best type, a " + x.type +
                   " (" + M(x.price) + "), would add about " + M(x.g) + " per month on " + x.where + (ss(st, "Estimate", "") == "quick" ? " (quick estimate)" : "") +
                   ", but affordable_only=on leaves out types that cost more than that";
        }
    }
    return text;
}
// policyfleet.study_kinds (to-do 493): the kinds (short, long) of the types the airline's latest route study, bought
// within StudyMonths, found routes that pay for their aircraft for; have is false when there is no such study
Game::StudyKinds Game::study_kinds(const std::string& p) const {
    StudyKinds out;
    std::vector<Value> sts = route_studies(p);
    if (sts.empty()) return out;
    const Value& st = sts.back();
    Date d = cur_date(), sd = date_of(at(st, "Date"));
    if ((d.y - sd.y) * 12 + (d.m - sd.m) >= (int64_t)advice_num("StudyMonths", 24)) return out;
    const Value* pbv = get(policy_settings(p, "Choose"), "PaybackMonths");
    double pb = truthy(pbv) ? pbv->as_double() : 24.0;
    out.have = true; out.date = sd;
    const Value* rows = get(st, "Rows");
    if (!truthy(rows)) return out;
    for (const Value& r : rows->as_array()) {
        const Value* tv = get(r, "Type");
        if (!tv || tv->type() != Value::Str || !types_.find(tv->as_string())) continue;
        const std::string& t = tv->as_string();
        const Value* pf = get(r, "Profit"); const Value* ac = get(r, "Aircraft");
        double profit = truthy(pf) ? pf->as_double() : 0.0;
        double n = truthy(ac) ? ac->as_double() : 1.0;
        if (profit * pb > aircraft_price(t, d.y) * std::max(1.0, n)) out.kinds.insert(aircraft_role(t));
    }
    return out;
}
FleetPick Game::pick_purchase(const std::string& p, PolDay* day, const std::string& md, double room) {
    FleetPick none;
    double floor = cash_floor(p);
    std::string cash_why = policy_mode(p, "Reserve") != "off" ? "cash above the reserve of " + M(floor) : "cash";
    std::string room_text = M(std::max(0.0, room));
    if (!mix_on(p)) {
        std::vector<Choice> c = choose(p, day, "", &room);
        if (c.empty()) { log_once(p, "nothing", "Spend", md, "fleet", no_type_text(p, day, &room, cash_why, "")); return none; }
        const Choice& x = c[0];
        if (x.price > room) {
            log_once(p, "cash", "Spend", md, "fleet", "a " + x.type + " (" + M(x.price) + ") costs more than " + cash_why + " allows (" + room_text + ")");
            return none;
        }
        FleetPick out; out.ok = true; out.choice = x; out.why = choose_text(p, c);
        return out;
    }
    const Value& mst = policy_settings(p, "Mix");
    Strs order = mix_roles(p);
    if (order.empty()) { log_once(p, "nothing", "Spend", md, "fleet", "Mix buys neither kind (both shares are 0)"); return none; }
    auto bm = [&]() -> const Value& { return at(at(S("players"), p), "PolicyBuyMix"); };
    std::map<std::string, std::vector<Choice>> best;
    for (const std::string& r : order) best[r] = choose(p, day, r, &room);
    const std::string due = order[0];
    std::string head = "Mix " + str(bm(), "Key") + ": " + role_words(due) + " due (bought since " + ds(inum(bm(), "Since")) +
                       fmt(": %d short haul, %d long haul)", (int)inum(bm(), "short"), (int)inum(bm(), "long"));
    // to-do 493: a turn of the kind due goes by when the airline's latest route study found no route that pays for its
    // aircraft for that kind but did for the other; nothing is owed
    StudyKinds sk = study_kinds(p);
    bool sk_other = false; for (size_t i = 1; i < order.size(); i++) if (sk.kinds.count(order[i])) sk_other = true;
    if (sk.have && !sk.kinds.count(due) && !best[due].empty() && sk_other) {
        std::string other;
        for (size_t i = 1; i < order.size(); i++) if (sk.kinds.count(order[i]) && !best[order[i]].empty()) { other = order[i]; break; }
        std::string st_why = "the route study of " + date_string(sk.date.y, sk.date.m, sk.date.d) + " found no " + role_words(due) + " route that pays for its aircraft";
        if (other.empty()) {
            log_once(p, "nothing", "Spend", md, "fleet", head + ", but " + st_why + ", and no type of the other kind adds enough; nothing is bought this turn");
            return none;
        }
        const Choice& x = best[other][0];
        if (x.price > room) {
            log_once(p, "cash", "Spend", md, "fleet", head + ", but " + st_why + "; a " + x.type + " (" + M(x.price) + ") costs more than " + cash_why + " allows (" + room_text + ")");
            return none;
        }
        FleetPick out; out.ok = true; out.choice = x; out.due = due;
        out.why = head + ", but " + st_why + ", so " + role_words(other) + "; " + choose_text(p, best[other]);
        return out;
    }
    if (best[due].empty()) {
        std::string other;
        for (size_t i = 1; i < order.size(); i++) if (!best[order[i]].empty()) { other = order[i]; break; }
        if (other.empty()) { log_once(p, "nothing", "Spend", md, "fleet", no_type_text(p, day, &room, cash_why, "")); return none; }
        const Choice& x = best[other][0];
        if (x.price > room) {
            log_once(p, "cash", "Spend", md, "fleet", head + ", but no " + role_words(due) + " type adds enough; a " + x.type + " (" + M(x.price) + ") costs more than " + cash_why +
                     " allows (" + room_text + ")");
            return none;
        }
        FleetPick out; out.ok = true; out.choice = x; out.due = due;
        out.why = head + ", but no " + role_words(due) + " type adds enough, so " + role_words(other) + "; " + choose_text(p, best[other]);
        return out;
    }
    const Choice x = best[due][0];
    if (x.price <= room) { FleetPick out; out.ok = true; out.choice = x; out.due = due; out.why = head + "; " + choose_text(p, best[due]); return out; }
    if (truthy(get(mst, "Wait")) || opt_s(bm(), "Owed") == due) {
        SaveReach reach = save_reach(p, x.price - room, &room);
        if (!reach.soon) {
            for (const Choice& z : best[due]) if (z.price <= room) {
                FleetPick out; out.ok = true; out.choice = z; out.due = due;
                out.why = head + "; a " + x.type + " (" + M(x.price) + ") is more than " + cash_why + " allows (" + room_text + "), and " + reach.text + ", so the best " +
                          role_words(due) + " type affordable now; " + choose_text(p, best[due]);
                return out;
            }
            for (const Choice& y : best[due]) if (save_reach(p, y.price - room, &room).soon) {
                log_once(p, "wait", "Spend", md, "fleet", head + ": saving up for a " + y.type + " (" + M(y.price) + "): " + save_reach(p, y.price - room, &room).text + "; a " +
                         x.type + " (" + M(x.price) + ") is passed over, as " + reach.text + "; nothing else is bought until " + cash_why + " allows it (" + room_text + " now)");
                return none;
            }
        }
        log_once(p, "wait", "Spend", md, "fleet", head + ": saving up for a " + x.type + " (" + M(x.price) + "); nothing else is bought until " + cash_why + " allows it (" +
                 room_text + " now)" + (truthy(get(mst, "Wait")) ? "" : "; it was owed a turn already"));
        return none;
    }
    std::string other;
    for (size_t i = 1; i < order.size(); i++) if (!best[order[i]].empty() && best[order[i]][0].price <= room) { other = order[i]; break; }
    if (other.empty()) {
        bool any_other = false; for (size_t i = 1; i < order.size(); i++) if (!best[order[i]].empty()) any_other = true;
        std::string tail = any_other ? "and so does the other kind" :
                           order.size() == 1 ? std::string("and the Mix buys no ") + role_words(other_role(due)) : std::string("and no ") + role_words(order[1]) + " type adds enough";
        log_once(p, "cash", "Spend", md, "fleet", head + ": a " + x.type + " (" + M(x.price) + ") costs more than " + cash_why + " allows (" + room_text + "), " + tail);
        return none;
    }
    FleetPick out; out.ok = true; out.choice = best[other][0]; out.due = due; out.owe = md == "act" ? due : "";
    out.why = head + ", but a " + x.type + " (" + M(x.price) + ") costs more than " + cash_why + " allows: wait=off, so " + role_words(other) + " now, and " + role_words(due) +
              " is owed the next turn; " + choose_text(p, best[other]);
    return out;
}

static std::string trade_text(const Game& g, const Value& old, double mine, const Choice& c) {
    (void)g;
    const std::string& rid = str(old, "Route");
    return "trade in " + str(old, "Type") + " " + str(old, "Id") + " (" + (rid.empty() ? std::string("idle") : "route " + rid) + "; worth " + M(mine) +
           " per month over the last three months, connecting passengers counted) for a new " + c.type + " for " + M(c.price) + " (about " + M(c.g) + " per month on " + c.where + ")";
}
void Game::trade_to_mix(const std::string& p, PolDay& day) {
    std::string md = policy_mode(p, "Mix");
    const Value& st = policy_settings(p, "Mix");
    int64_t lim = max_fleet(p);
    int mi = cur_month_index();
    auto tr = [&]() -> Value& { return sub_object(at(S("players"), p), "PolicyMixTraded"); };
    { const Value* m = get(tr(), "Month"); if (!(m && m->is_number() && m->as_int() == mi)) { tr().as_object().clear(); put(tr(), "Month", Value(mi)); put(tr(), "n", Value(0)); } }
    int64_t cap = si(st, "MaxTradedPerMonth", 0); if (!cap) cap = 1000000000;
    reserve_orders(p, day);
    bool have_value = false; std::map<std::string, double> value;
    Strs tried;
    std::map<std::string, int64_t> proposed{{"short", 0}, {"long", 0}};
    if (md == "suggest") for (const Value& x : suggestions(p)) if (opt_s(x, "Order") == "Mix") proposed[aircraft_role(str(at(x, "Plan"), "Type"))]++;
    while (inum(tr(), "n") < cap) {
        int64_t sh, lg; role_counts(p, sh, lg);
        sh += proposed["short"] - proposed["long"];
        lg += proposed["long"] - proposed["short"];
        std::map<std::string, int64_t> c{{"short", sh}, {"long", lg}}, target;
        for (const char* r : ROLES) target[r] = py_round_int(num(st, share_key(r)) / 100.0 * (double)lim);
        Strs due; for (const char* r : ROLES) if (c[r] < target[r]) due.push_back(r);
        if (due.empty()) {
            log_once(p, "full", "Mix", md, "fleet", fmt("fleet limit of %d aircraft reached (orders count); the fleet is at its shares (", (int)lim) + mix_text(sh, lg, st) + ")");
            return;
        }
        const std::string r = due[0], u = other_role(r);
        std::string room = fmt("fleet limit of %d reached with ", (int)lim) + mix_text(sh, lg, st) + " (orders counted)";
        if (!have_value) { value = aircraft_values(p); have_value = true; }
        Strs olds = sell_down_candidates(p, u, value, tried);
        if (olds.empty()) {
            log_once(p, "none", "Mix", md, "fleet", room + "; no " + role_words(u) + " aircraft can be traded in (each is under three months old, being replaced, or the last on its route)");
            return;
        }
        const std::string old = olds[0];
        tried.push_back(old);
        std::vector<Choice> best = choose(p, &day, r, nullptr);
        if (best.empty()) {
            log_once(p, "notype", "Mix", md, "fleet", room + "; " + replace_all(no_type_text(p, nullptr, nullptr, "cash", ""), "no type", std::string("no ") + role_words(r) + " type"));
            return;
        }
        const Choice ch = best[0];
        if (spendable(p) < ch.price) {
            log_once(p, "cash", "Mix", md, "fleet", room + "; a new " + ch.type + " (" + M(ch.price) + ") would take cash below the reserve of " + M(cash_floor(p)));
            return;
        }
        double mine = value_of(value, old);
        std::string text = trade_text(*this, at(S("aircraft"), old), mine, ch);
        std::string reason = room + "; " + role_words(r) + " is below its share, so the weakest " + role_words(u) + " aircraft goes, sold when the new one arrives";
        if (md == "suggest") {
            std::string key = "Mix|" + old;
            if (skipped_q(p, key) || suggested_q(p, key)) continue;
            std::string did = log_decision(p, "Mix", md, Value(old), text, "proposed", reason);
            Object plan; plan["Old"] = Value(old); plan["Type"] = Value(ch.type);
            suggest(p, key, "Mix", upper_first(text), Value(std::move(plan)), did);
            proposed[r]++;
            put(tr(), "n", Value(inum(tr(), "n") + 1));
            continue;
        }
        std::string res = order_mix(p, old, ch.type);
        hand_down_words(text, reason, res);
        std::string did = log_decision(p, "Mix", md, Value(old), text, done_text(res), reason);
        if (!queued_q(res)) return;
        tell(p, "Policy: " + text + ".", did);
        commit_spot(day, ch.spot);
        put(tr(), "n", Value(inum(tr(), "n") + 1));
    }
}
void Game::trade_weakest(const std::string& p, PolDay& day, const std::string& md) {
    Value& pl = at(S("players"), p);
    { const Value* d = get(pl, "PolicyAtLimitDay"); if (d && d->is_number() && d->as_int() == cur_day()) return; }
    put(pl, "PolicyAtLimitDay", Value(cur_day()));
    std::string room = fmt("fleet limit of %d aircraft reached (orders count)", (int)max_fleet(p));
    std::map<std::string, double> value = aircraft_values(p);
    Strs olds = sell_down_candidates(p, "short", value, {});
    for (const std::string& x : sell_down_candidates(p, "long", value, {})) olds.push_back(x);
    std::stable_sort(olds.begin(), olds.end(), [&](const std::string& a, const std::string& b) {
        bool ra = !str(at(S("aircraft"), a), "Route").empty(), rb = !str(at(S("aircraft"), b), "Route").empty();
        if (ra != rb) return !ra;
        double va = value_of(value, a), vb = value_of(value, b);
        if (va != vb) return va < vb;
        return a < b;
    });
    if (olds.empty()) {
        log_once(p, "full", "Choose", md, "fleet", room + "; no aircraft can be traded in (each is under three months old, being replaced, or the last on its route)");
        return;
    }
    const std::string old = olds[0];
    std::vector<Choice> best = choose(p, &day, "", nullptr);
    if (best.empty()) { log_once(p, "full", "Choose", md, "fleet", room + "; " + no_type_text(p, nullptr, nullptr, "cash", "")); return; }
    const Choice ch = best[0];
    double mine = value_of(value, old);
    double pb = num(policy_settings(p, "Choose"), "PaybackMonths");
    double net = ch.price - aircraft_sale_value(at(S("aircraft"), old));
    const std::string old_type = str(at(S("aircraft"), old), "Type");
    if ((ch.g - mine) * pb <= net) {
        log_once(p, "full", "Choose", md, "fleet", room + "; the best new aircraft, a " + ch.type + " at about " + M(ch.g) + " per month, would not earn enough more than the weakest one, " +
                 old_type + " " + old + " at " + M(mine) + " per month, to pay " + M(net) + " (its price less the old one's sale value) within " + gfmt(pb) + " months (at_limit=trade_in)");
        return;
    }
    if (spendable(p) < ch.price) {
        log_once(p, "cash", "Choose", md, "fleet", room + "; a new " + ch.type + " (" + M(ch.price) + ") would take cash below the reserve of " + M(cash_floor(p)));
        return;
    }
    std::string text = trade_text(*this, at(S("aircraft"), old), mine, ch);
    std::string reason = room + "; at_limit=trade_in: what the new one earns beyond the weakest aircraft pays " + M(net) + " (its price less the old one's sale value) within " + gfmt(pb) +
                         " months; the old one is sold when the new one arrives";
    if (md == "suggest") {
        std::string key = "Mix|" + old;
        if (skipped_q(p, key) || suggested_q(p, key)) return;
        std::string did = log_decision(p, "Choose", md, Value(old), text, "proposed", reason);
        Object plan; plan["Old"] = Value(old); plan["Type"] = Value(ch.type);
        suggest(p, key, "Mix", upper_first(text), Value(std::move(plan)), did);
        return;
    }
    std::string res = order_mix(p, old, ch.type);
    hand_down_words(text, reason, res);
    std::string did = log_decision(p, "Choose", md, Value(old), text, done_text(res), reason);
    if (queued_q(res)) { tell(p, "Policy: " + text + ".", did); commit_spot(day, ch.spot); }
}

// ---------- Trim losers ----------
// {(aircraft, route): (departures, profit)} of the airline's flights in month mi
static std::map<Pair, std::pair<int64_t, double>> month_rows(Game& g, const std::string& p, int mi) {
    std::vector<Pair> order; std::map<Pair, Vec> acc;
    std::map<Pair, std::pair<int64_t, double>> out;
    const Value* month = get(g.part("stats"), std::to_string(mi));
    if (!month) return out;
    for (const auto& row : month->as_object()) {
        Strs s = bar_split(row.first);
        if (s[0] != p || s[1] == "*") continue;
        Pair k{s[2], s[1]};
        auto it = acc.find(k);
        if (it == acc.end()) { Vec z; z.fill(0.0); it = acc.emplace(k, z).first; }
        add_vec(it->second, row.second);
    }
    for (const auto& e : acc) out[e.first] = {py_round_int(e.second[0]), g.worth(p, vec_profit(e.second), vec_revenue(e.second))};
    return out;
}
// {aircraft: (departures, profit)} of the airline's aircraft in month mi, all the routes each flew added up
std::map<std::string, std::pair<double, double>> Game::month_aircraft(const std::string& p, int mi, bool connecting) {
    std::map<std::string, std::pair<double, double>> out;
    std::map<std::string, std::set<std::string>> flew;
    if (const Value* month = get(S("stats"), std::to_string(mi))) for (const auto& row : month->as_object()) {
        Strs s = bar_split(row.first);
        if (s[0] != p || s[1] == "*") continue;
        Vec v; v.fill(0.0); add_vec(v, row.second);
        int64_t dep = py_round_int(v[0]);
        auto it = out.find(s[2]);
        if (it == out.end()) it = out.emplace(s[2], std::make_pair(0.0, 0.0)).first;
        it->second.first += (double)dep;
        it->second.second += worth(p, vec_profit(v), vec_revenue(v));
        if (connecting && dep > 0) flew[s[1]].insert(s[2]);
    }
    if (connecting) {
        OMap<double> feed = month_feed(p, mi);
        for (const auto& e : feed) {
            auto f = flew.find(e.first);
            if (f == flew.end()) continue;
            for (const std::string& aid : f->second) out[aid].second += e.second / (double)f->second.size();
        }
    }
    return out;
}
struct TrimFeeds { std::map<int, std::pair<OMap<double>, std::map<Pair, std::pair<int64_t, double>>>> m; };
void Game::losing_streak(const std::string& p, const Value& a, const Value& st, TrimFeeds& feeds, int& k, bool& has_last, double& last) {
    k = 0; has_last = false; last = 0.0;
    const std::string rid = str(a, "Route"), aid = str(a, "Id");
    const Value* rs = get(a, "RouteSince");
    if (rid.empty() || !rs || rs->is_null()) return;
    int first = month_index(civil_from_days(rs->as_int())) + (int)inum(st, "SettleMonths");
    int mi = cur_month_index();
    int n_on = 0; for (const Value* b : aircraft_of(p)) if (str(*b, "Route") == rid) n_on++;
    n_on = std::max(1, n_on);
    bool conn = sb(st, "Connecting", true);
    for (int m = mi - 1; m >= first; m--) {
        auto it = feeds.m.find(m);
        if (it == feeds.m.end()) { OMap<double> f = month_feed(p, m); it = feeds.m.emplace(m, std::make_pair(f, month_rows(*this, p, m))).first; }
        int64_t dep = 0; double prof = 0.0;
        auto r = it->second.second.find({aid, rid});
        if (r != it->second.second.end()) { dep = r->second.first; prof = r->second.second; }
        if (conn) { const double* f = it->second.first.find(rid); prof += (f ? *f : 0.0) / (double)n_on; }
        if (!has_last && dep > 0) { has_last = true; last = prof; }
        if (dep <= 0 || prof >= 0) break;
        k++;
    }
}
std::set<std::string> Game::trim_busy(const std::string& p) {
    std::set<std::string> out = trade_ins(p);
    for (const std::string& x : queued_arg(*this, p, "SellAircraft", "Aircraft")) out.insert(x);
    olds_into(get(at(S("players"), p), "PolicyReplace"), out);
    olds_into(&sub_array(at(S("players"), p), "PolicyMix"), out);
    olds_into(get(at(S("players"), p), "PolicyClose"), out);
    return out;
}
static bool settled_ac(const Value& a) {
    return !str(a, "Route").empty() && str(a, "Status") != "Blocked" && !truthy(get(a, "NextRoute")) && !truthy(get(a, "StopAt")) && !truthy(get(a, "ThenRoute")) &&
           !truthy(get(a, "Pending"));
}
static Value pair_keys(const std::vector<Pair>& legs) { Array a; for (const Pair& pr : legs) a.push_back(Value(pair_key(pr.first, pr.second))); return Value(std::move(a)); }
bool Game::left_alone(const std::string& p, const std::string& aid, const std::string& md, int k, double last) {
    std::string why = kept_in_place(p, aid);
    if (why.empty()) return false;
    const Value& a = at(S("aircraft"), aid);
    const std::string rid = str(a, "Route");
    std::string aps = dash(strings_of(at(at(S("routes"), rid), "Airports")));
    std::string text = "leave " + str(a, "Type") + " " + aid + " on route " + rid + " (" + aps + "), " + std::to_string(k) + " losing month" + plural(k) + " in a row (last month " + M(last) + ")";
    if (truthy(get(at(S("routes"), rid), "KeepLast"))) {
        Value& r = at(S("routes"), rid);
        const Value* flag = get(r, "PolicyLosing");
        const Value* fd = truthy(flag) ? get(*flag, "Day") : nullptr;
        if (!(fd && fd->is_number() && fd->as_int() == cur_day())) {
            Object o; o["Months"] = Value(k); o["Last"] = Value(py_round(last, 2)); o["Day"] = Value(cur_day());
            put(r, "PolicyLosing", Value(std::move(o)));
            std::string did = log_decision(p, "TrimLosers", md, Value(aid), text, "nothing done", why);
            tell(p, "Policy: route " + rid + " (" + aps + "), whose Keep last switch is on, has lost money " + std::to_string(k) + " month" + plural(k) + " in a row (last month " + M(last) +
                 "). The policy keeps its last aircraft: change the route, untick Keep last, or delete it on the Routes page.", did);
        }
    } else log_decision(p, "TrimLosers", md, Value(aid), text, "nothing done", why);
    return true;
}
void Game::trim_unflag(const std::string& p) {
    Strs rids; for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        Value& r = at(S("routes"), rid);
        const Value* f = get(r, "PolicyLosing");
        if (truthy(f) && inum(*f, "Day") != cur_day()) r.as_object().erase("PolicyLosing");
    }
}
void Game::trim_delete_empty(const std::string& p, const Value& st, const std::string& md) {
    bool autoq = sb(st, "DeleteEmptyAutoCreatedRoutes", false), hand = sb(st, "DeleteEmptyHandCreatedRoutes", true);
    if (md != "act" || !(autoq || hand)) return;
    std::set<std::string> used;
    for (const Value* a : aircraft_of(p)) { used.insert(opt_s(*a, "Route")); used.insert(opt_s(*a, "NextRoute")); }
    for (const Value* q : queued_actions(p, "AssignRoute")) used.insert(opt_s(at(*q, "Args"), "Route"));
    Strs rids; for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        if (used.count(rid) || truthy(get(at(S("routes"), rid), "KeepLast"))) continue;
        bool by_hand = hand_made_q(p, rid);
        if (!(by_hand ? hand : autoq)) continue;
        std::string aps = dash(strings_of(at(at(S("routes"), rid), "Airports")));
        std::string res = delete_route(p, rid);
        log_decision(p, "TrimLosers", md, Value(rid), "delete route " + rid + " (" + aps + ")", done_text(res),
                     std::string("no aircraft flies it or is on its way to it (") + (by_hand ? "delete_empty_hand_created_routes" : "delete_empty_auto_created_routes") + "=on)");
    }
}
void Game::propose_trim(const std::string& p, const std::string& aid, const std::string& what, const std::string& rid, const std::string& text, const std::string& why) {
    std::string key = "Trim|" + aid;
    if (skipped_q(p, key) || suggested_q(p, key)) return;
    std::string did = log_decision(p, "TrimLosers", "suggest", Value(aid), text, "proposed", why);
    Object plan; plan["Do"] = Value(what); plan["Route"] = Value(rid);
    suggest(p, key, "TrimLosers", upper_first(text), Value(std::move(plan)), did);
}
std::string Game::trim_do(const std::string& p, const std::string& aid, const std::string& what, const std::string& rid) {
    if (what == "sell") {
        std::string res = sell_aircraft(p, aid);
        if (queued_q(res)) sub_object(at(S("players"), p), "PolicyTrimMoved").as_object().erase(aid);
        return res;
    }
    std::string res = unassign_route(p, aid);
    if (queued_q(res)) {
        if (const Value* r = get(S("routes"), rid)) if (truthy(*r)) put(sub_object(at(S("players"), p), "AIAvoid"), aid, pair_keys(route_leg_pairs(*r)));
        Object o; o["Route"] = Value(rid); o["Day"] = Value(cur_day());
        put(sub_object(at(S("players"), p), "PolicyTrimMoved"), aid, Value(std::move(o)));
    }
    return res;
}
namespace { struct Loser { bool has_last; double last; std::string aid; }; }
static void sell_when_short(Game& g, const std::string& p, const std::string& md, const std::vector<Loser>& losers, const std::set<std::string>& busy) {
    std::set<std::string> sold_q = queued_arg(g, p, "SellAircraft", "Aircraft");
    std::string pick, which;
    const Loser* w = nullptr;
    for (const Loser& x : losers) {
        if (sold_q.count(x.aid)) continue;
        if (!w || x.last < w->last || (x.last == w->last && x.aid < w->aid)) w = &x;
    }
    if (w) { pick = w->aid; which = "the worst loser: " + M(w->last) + " last month on route " + str(at(g.part("aircraft"), w->aid), "Route"); }
    if (pick.empty()) {
        int mi = g.cur_month_index();
        Strs idle;
        for (const std::string& aid : g.idle_aircraft(p))
            if (!busy.count(aid) && !sold_q.count(aid) && g.month_index(date_of(at(at(g.part("aircraft"), aid), "Purchased"))) < mi) idle.push_back(aid);
        if (!idle.empty()) { pick = *std::min_element(idle.begin(), idle.end()); which = "an idle aircraft"; }
    }
    if (pick.empty()) return;
    const Value& a = at(g.part("aircraft"), pick);
    const std::string route = str(a, "Route");
    std::string text = "sell " + str(a, "Type") + " " + pick + " (about " + M(g.aircraft_sale_value(a)) + ")";
    std::string why = "cash " + M(num(at(g.part("players"), p), "Cash") - g.committed_cash(p)) + " is below the reserve of " + M(g.cash_floor(p)) + " (sell_when_short=on): " + which;
    if (md == "suggest") {
        std::string key = "Trim|" + pick;
        if (g.skipped_q(p, key) || g.suggested_q(p, key)) return;
        std::string did = g.log_decision(p, "TrimLosers", md, Value(pick), text, "proposed", why);
        Object plan; plan["Do"] = Value("sell"); plan["Route"] = Value(route);
        g.suggest(p, key, "TrimLosers", upper_first(text), Value(std::move(plan)), did);
        return;
    }
    std::string res = g.sell_aircraft(p, pick);
    std::string did = g.log_decision(p, "TrimLosers", md, Value(pick), text, done_text(res), why);
    if (queued_q(res)) g.tell(p, "Policy: " + text + ".", did);
}
void Game::trim_aircraft(const std::string& p, const Value& st, const std::string& md) {
    int mi = cur_month_index();
    bool conn = sb(st, "Connecting", true);
    std::map<int, std::map<std::string, std::pair<double, double>>> months;
    auto month = [&](int m) -> const std::map<std::string, std::pair<double, double>>& {
        auto it = months.find(m);
        if (it == months.end()) it = months.emplace(m, month_aircraft(p, m, conn)).first;
        return it->second;
    };
    auto of = [&](int m, const std::string& aid) { const auto& mm = month(m); auto it = mm.find(aid); return it == mm.end() ? std::make_pair(0.0, 0.0) : it->second; };
    put(at(S("players"), p), "AIAvoid", Value(Object()));
    int sell_after = (int)inum(st, "SellAfter"), move_after = (int)inum(st, "MoveAfter");
    int look = std::max(std::max(sell_after, move_after), 1);
    struct Sell { double total; std::string aid, why; };
    std::vector<Sell> sell;
    Strs ids; for (const Value* a : aircraft_of(p)) ids.push_back(str(*a, "Id"));
    for (const std::string& aid : ids) {
        const Value& a = at(S("aircraft"), aid);
        const Value& rv = at(a, "Route");
        if (rv.type() != Value::Str || rv.as_string().empty()) continue;
        const std::string rid = rv.as_string(), typ = str(a, "Type");
        int64_t first = truthy(get(a, "Purchased")) ? month_index(date_of(at(a, "Purchased"))) + inum(st, "SettleMonths") : -1000000000;
        int k = 0; std::vector<double> lost;
        for (int m = mi - 1; m >= std::max<int64_t>(first, mi - look); m--) {
            auto dp = of(m, aid);
            if (dp.first <= 0 || dp.second >= 0) break;
            k++; lost.push_back(dp.second);
        }
        if (k == 0) continue;
        if (left_alone(p, aid, md, k, lost[0])) continue;
        const Value* r = get(S("routes"), rid);
        std::string where = truthy(r) ? "route " + rid + " (" + dash(strings_of(at(*r, "Airports"))) + ")" : "route " + rid;
        std::string why = "the aircraft lost money in each of the last " + std::to_string(k) + " month" + plural(k) + " it flew (last month " + M(lost[0]) +
                          (conn ? ", connecting passengers counted" : "") + ")";
        if (sell_after && k >= sell_after) {
            double total = lost[0];
            for (int i = 1; i < sell_after && i < (int)lost.size(); i++) total += lost[i];
            sell.push_back(Sell{total, aid, why});
        } else if (move_after && k >= move_after) {
            std::string text = "take " + typ + " " + aid + " off " + where + "; it is kept off that route's city pairs for the month";
            if (md == "suggest") { propose_trim(p, aid, "move", rid, text, why); continue; }
            if (truthy(r)) put(at(at(S("players"), p), "AIAvoid"), aid, pair_keys(route_leg_pairs(*r)));
            std::string res = unassign_route(p, aid);
            std::string did = log_decision(p, "TrimLosers", md, Value(aid), text, done_text(res), why);
            tell(p, "Policy: " + text + ".", did);
        }
    }
    auto cash = [&]() { return num(at(S("players"), p), "Cash"); };
    bool shortq = truthy(at(st, "SellWhenShort")) && cash() < cash_floor(p);
    bool any_sell = !sell.empty();
    if (!any_sell && shortq) {
        bool have = false; double wv = 0.0; std::string wid;
        for (const Value* a : aircraft_of(p)) {
            const std::string aid = str(*a, "Id");
            if (!kept_in_place(p, aid).empty()) continue;
            double v = of(mi - 1, aid).second;
            if (!(v < 0)) continue;
            if (!have || v < wv || (v == wv && aid < wid)) { have = true; wv = v; wid = aid; }
        }
        if (have) {
            sell.push_back(Sell{wv, wid, "cash " + M(cash()) + " is below the reserve of " + M(cash_floor(p)) + " (sell_when_short=on): the aircraft that lost most last month (" + M(wv) + ")"});
            any_sell = true;
        }
    }
    std::set<std::string> busy = queued_aircraft(p);
    std::stable_sort(sell.begin(), sell.end(), [](const Sell& a, const Sell& b) {
        if (a.total != b.total) return a.total < b.total;
        if (a.aid != b.aid) return a.aid < b.aid;
        return a.why < b.why;
    });
    for (const Sell& s : sell) {
        if (!has(S("aircraft"), s.aid) || busy.count(s.aid)) continue;
        const Value& a = at(S("aircraft"), s.aid);
        const std::string route = opt_s(a, "Route");
        std::string text = "sell " + str(a, "Type") + " " + s.aid + " (about " + M(aircraft_sale_value(a)) + ")";
        if (md == "suggest") { propose_trim(p, s.aid, "sell", route, text, s.why); continue; }
        std::string res = sell_aircraft(p, s.aid);
        std::string did = log_decision(p, "TrimLosers", md, Value(s.aid), text, done_text(res), s.why);
        tell(p, "Policy: " + text + ".", did);
    }
    trim_unflag(p);
    trim_delete_empty(p, st, md);
    busy = queued_aircraft(p);
    std::string idle;
    for (const Value* a : aircraft_of(p)) if (str(*a, "Status") == "Idle" && !busy.count(str(*a, "Id"))) { idle = str(*a, "Id"); break; }
    if (!any_sell && shortq && cash() < cash_floor(p) && !idle.empty()) {
        const Value& a = at(S("aircraft"), idle);
        const std::string route = opt_s(a, "Route");
        std::string text = "sell " + str(a, "Type") + " " + idle + " (about " + M(aircraft_sale_value(a)) + ")";
        std::string why = "cash " + M(cash()) + " is below the reserve of " + M(cash_floor(p)) + " (sell_when_short=on), no aircraft lost money last month: an idle aircraft";
        if (md == "suggest") { propose_trim(p, idle, "sell", route, text, why); return; }
        std::string res = sell_aircraft(p, idle);
        std::string did = log_decision(p, "TrimLosers", md, Value(idle), text, done_text(res), why);
        tell(p, "Policy: " + text + ".", did);
    }
}
void Game::trim_losers(const std::string& p, bool turn) {
    std::string md = policy_mode(p, "TrimLosers");
    if (md == "off") return;
    const Value& st = policy_settings(p, "TrimLosers");
    int64_t every = si(st, "Every", 0);
    if (turn != (every > 0)) return;
    if (turn) {
        if (!turn_due(p, "TrimLosers", every)) return;
        const Value* tm = get(at(S("players"), p), "PolicyTrimMonth");
        if (tm && tm->is_number() && tm->as_int() == cur_month_index()) return;
        put(at(S("players"), p), "PolicyTrimMonth", Value(cur_month_index()));
    } else if (cur_date().d != 1) return;
    if (ss(st, "Judge", "") == "aircraft") { trim_aircraft(p, st, md); return; }
    auto moved = [&]() -> Value& { return sub_object(at(S("players"), p), "PolicyTrimMoved"); };
    moved();
    put(at(S("players"), p), "AIAvoid", Value(Object()));
    std::set<std::string> busy = trim_busy(p);
    {
        Strs gone;
        for (const auto& e : moved().as_object()) { const Value* a = get(S("aircraft"), e.first); if (!a || str(*a, "Owner") != p) gone.push_back(e.first); }
        for (const std::string& x : gone) moved().as_object().erase(x);
    }
    TrimFeeds feeds;
    int sold = 0;
    std::vector<Loser> losers;
    Strs ids; for (const Value* a : aircraft_of(p)) ids.push_back(str(*a, "Id"));
    std::sort(ids.begin(), ids.end());
    int sell_after = (int)inum(st, "SellAfter"), move_after = (int)inum(st, "MoveAfter");
    for (const std::string& aid : ids) {
        const Value& a = at(S("aircraft"), aid);
        const std::string rid = str(a, "Route"), typ = str(a, "Type");
        if (busy.count(aid) || rid.empty() || listed(at(S("players"), p), "PolicyFerries", rid)) continue;
        const Value* r = get(S("routes"), rid);
        if (!r || opt_s(*r, "Type") != "Periodic" || !settled_ac(a)) continue;
        int k; bool has_last; double last;
        losing_streak(p, a, st, feeds, k, has_last, last);
        bool m = false; std::string m_route;
        if (const Value* mv = get(moved(), aid)) if (truthy(*mv)) { m = true; m_route = str(*mv, "Route"); }
        if (m && m_route != rid && k == 0 && has_last) { moved().as_object().erase(aid); m = false; }
        if (k == 0) continue;
        if (left_alone(p, aid, md, k, has_last ? last : 0.0)) continue;
        losers.push_back(Loser{has_last, has_last ? last : 0.0, aid});
        std::string what;
        if (sell_after && k >= sell_after && (m || !move_after)) what = "sell";
        else if (move_after && k >= move_after && !m) what = "move";
        else continue;
        std::string where = "route " + rid + " (" + dash(strings_of(at(at(S("routes"), rid), "Airports"))) + ")";
        std::string why = std::to_string(k) + " losing month" + plural(k) + " in a row on " + where + " (last month " + M(has_last ? last : 0.0) +
                          ", connecting passengers counted), judged from " + std::to_string(inum(st, "SettleMonths")) + " months after it joined";
        std::string text;
        if (what == "sell") {
            text = "sell " + typ + " " + aid + " (about " + M(aircraft_sale_value(at(S("aircraft"), aid))) + ")";
            why += m ? "; it was moved here from route " + m_route + " after losing money there" : std::string("; move_after=0");
        } else text = "take " + typ + " " + aid + " off " + where + "; it is kept off that route for a month";
        if (md == "suggest") {
            std::string key = "Trim|" + aid;
            if (skipped_q(p, key) || suggested_q(p, key)) continue;
            std::string did = log_decision(p, "TrimLosers", md, Value(aid), text, "proposed", why);
            Object plan; plan["Do"] = Value(what); plan["Route"] = Value(rid);
            suggest(p, key, "TrimLosers", upper_first(text), Value(std::move(plan)), did);
            continue;
        }
        std::string res = trim_do(p, aid, what, rid);
        std::string did = log_decision(p, "TrimLosers", md, Value(aid), text, done_text(res), why);
        if (queued_q(res)) { tell(p, "Policy: " + text + ".", did); if (what == "sell") sold++; }
    }
    if (truthy(at(st, "SellWhenShort")) && !sold && num(at(S("players"), p), "Cash") - committed_cash(p) < cash_floor(p)) sell_when_short(*this, p, md, losers, busy);
    trim_unflag(p);
    trim_delete_empty(p, st, md);
}

// ---------- Replace ----------
bool Game::replace_failed_q(const std::string& p, const Value& a) {
    const Value* f = get(sub_object(at(S("players"), p), "PolicyReplaceFailed"), str(a, "Id"));
    return truthy(f) && str(*f, "Route") == opt_s(a, "Route");
}
namespace {
// can a new aircraft of type t, delivered at the home base, fly out to route rid? One search per type
struct Reach {
    Game& g; std::string p; std::map<std::string, Tree> trees;
    bool operator()(const std::string& t, const std::string& rid) {
        const Value* r = get(g.part("routes"), rid);
        if (!truthy(r)) return true;
        auto it = trees.find(t);
        if (it == trees.end()) it = trees.emplace(t, g.build_tree(p, t, g.home_base(p))).first;
        std::string where; Strs path; double cost;
        return it->second.join(strings_of(at(*r, "Airports")), where, path, cost);
    }
};
}  // namespace
static double release_of(const Game& g, const std::string& t) { return num(g.aircraft_type(t), "Release"); }
static std::vector<Cand> replace_candidates(Game& g, const std::string& p, const Value& st, PolDay& day, const std::set<std::string>& claimed, const std::set<std::string>& sold) {
    int yr = g.cur_date().y;
    sub_object(at(g.part("players"), p), "PolicyRightSize");
    std::map<std::string, std::vector<std::string>> pending;       // route -> types on their way
    for (const Value& e : sub_array(at(g.part("players"), p), "PolicyReplace").as_array()) pending[opt_s(e, "Route")].push_back(str(e, "Type"));
    std::vector<Cand> cands;
    Reach reach{g, p, {}};
    auto sale = [&](const std::string& id) { return g.aircraft_sale_value(at(g.part("aircraft"), id)); };
    auto bought = [&](const std::string& id) { return days_from_civil(date_of(at(at(g.part("aircraft"), id), "Purchased"))); };
    auto type_of = [&](const std::string& id) -> const std::string& { return str(at(g.part("aircraft"), id), "Type"); };
    auto by_age = [&](Strs& v) { std::stable_sort(v.begin(), v.end(), [&](const std::string& a, const std::string& b) { int64_t da = bought(a), db = bought(b); return da != db ? da < db : a < b; }); };
    Strs rids; for (const Value* r : g.routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        const Value& r = at(g.part("routes"), rid);
        { const Value& pl = at(g.part("players"), p); if (str(r, "Type") != "Periodic" || listed(pl, "PolicyFerries", rid) || listed(pl, "PolicyRetire", rid)) continue; }
        Strs flying, acs;
        for (const Value* a : g.aircraft_of(p)) if (str(*a, "Route") == rid && !sold.count(str(*a, "Id"))) flying.push_back(str(*a, "Id"));
        for (const std::string& id : flying) if (!claimed.count(id) && !g.replace_failed_q(p, at(g.part("aircraft"), id))) acs.push_back(id);
        if (acs.empty()) continue;
        int n = (int)flying.size();
        std::vector<Pair> legs = g.route_leg_pairs(at(g.part("routes"), rid));
        const Value* planv = get(at(at(g.part("players"), p), "PolicyRightSize"), rid);
        if (truthy(planv)) {
            RSPlan plan = rs_of(*planv);
            const std::string t = plan.type;
            if (!reach(t, rid)) continue;
            Strs olds; for (const std::string& id : acs) if (release_of(g, type_of(id)) < release_of(g, t)) olds.push_back(id);
            by_age(olds);
            int64_t have = 0;
            for (const std::string& id : flying) if (type_of(id) == t) have++;
            for (const std::string& x : pending[rid]) if (x == t) have++;
            int64_t take = std::max<int64_t>(0, plan.keep - have);
            for (int64_t i = 0; i < take && i < (int64_t)olds.size(); i++)
                cands.push_back(Cand{plan.months, rid, olds[i], t, plan.extra, g.aircraft_price(t, yr) - sale(olds[i]), false, RSPlan()});
            continue;
        }
        bool have_best = false; double b_months = 0, b_extra = 0; std::string b_t; int b_k = 0; Strs b_olds;
        const Value& split = at(at(g.part("players"), p), "DefaultSplit");
        const bool weigh = g.policies_weigh_age();         // to-do 544
        const bool renew = g.renew_same_type();
        auto age_of = [&](const std::string& id) { return g.aircraft_age_years(id, g.cur_date()); };
        auto age_sav = [&](const std::string& id, double fly) { return g.age_saving(type_of(id), yr, age_of(id), fly); };
        auto fly_of = [&](int kk, const std::string& tt) { return g.day_flying(day, memo_key({"r", rid, std::to_string(kk), tt})); };
        bool b_each = false; double e0 = 0, e1 = 0, e2 = 0, b_e0 = 0, b_e1 = 0, b_e2 = 0;
        for (const std::string& t : g.available_types(yr)) {
            double rng = num(g.aircraft_type(t), "Range");
            bool far = false; for (const Pair& pr : legs) if (g.distance(pr.first, pr.second) > rng) { far = true; break; }
            if (far) continue;
            if (!reach(t, rid)) continue;
            Strs olds;
            for (const std::string& id : acs)
                if ((release_of(g, type_of(id)) < release_of(g, t) || (renew && type_of(id) == t && age_of(id) >= 1))
                    && !(truthy(at(st, "SameRole")) && g.aircraft_role(type_of(id)) != g.aircraft_role(t))) olds.push_back(id);
            if (olds.empty()) continue;
            by_age(olds);
            int k = n;
            const std::string old_type = type_of(olds[0]);
            if (sb(st, "RightSize", true) && (int)olds.size() == n && pending[rid].empty() && g.seats_from_split(t, split)[1] > g.seats_from_split(old_type, split)[1]) {
                double want = g.day_passengers(day, rid, n, nullptr) - 0.5;
                for (int kk = 1; kk < n; kk++) if (g.day_passengers(day, rid, kk, &t) >= want) { k = kk; break; }
            }
            double gain, cost, extra;
            if (k < n) {
                double a = g.day_project(day, rid, k, &t);
                gain = a - g.day_project(day, rid, n, &old_type);
                double sv = 0.0; for (const std::string& id : olds) sv = sv + sale(id);
                cost = (double)k * g.aircraft_price(t, yr) - sv;
                if (weigh) {
                    double fo = fly_of(n, old_type) / (double)n;
                    double so = 0.0; for (const std::string& id : olds) so = so + age_sav(id, fo);
                    gain = gain + (double)k * g.age_saving(t, yr, 0, fly_of(k, t) / (double)k) - so;
                }
                extra = gain / (double)k;
            } else {
                double a = g.day_project(day, rid, n, &t);
                gain = a - g.day_project(day, rid, n, &old_type);
                extra = gain / (double)n;
                cost = g.aircraft_price(t, yr) - sale(olds[0]);
                if (weigh) {
                    double x0 = gain / (double)n, x1 = g.age_saving(t, yr, 0, fly_of(n, t) / (double)n), x2 = fly_of(n, old_type) / (double)n;
                    extra = x0 + x1 - age_sav(olds[0], x2);
                    if (extra <= 0) continue;
                    gain = extra;
                    e0 = x0; e1 = x1; e2 = x2;
                }
            }
            if (gain <= 0) continue;
            double months = std::max(0.0, cost / (k < n ? gain : extra));
            if (months <= num(st, "PaybackMonths") && (!have_best || months < b_months)) { have_best = true; b_months = months; b_t = t; b_k = k; b_olds = olds; b_extra = extra;
                b_each = weigh && k >= n; if (b_each) { b_e0 = e0; b_e1 = e1; b_e2 = e2; } }
        }
        if (!have_best) continue;
        if (b_each) {
            // to-do 544: each old aircraft by its own age: replaced when its own extra profit pays back its own cost
            for (const std::string& id : b_olds) {
                double ex = b_e0 + b_e1 - age_sav(id, b_e2);
                double c = g.aircraft_price(b_t, yr) - sale(id);
                if (ex > 0 && std::max(0.0, c / ex) <= num(st, "PaybackMonths"))
                    cands.push_back(Cand{std::max(0.0, c / ex), rid, id, b_t, ex, c, false, RSPlan()});
            }
            continue;
        }
        bool pl = b_k < n;
        RSPlan plan; plan.type = b_t; plan.keep = b_k; plan.from = n; plan.months = b_months; plan.extra = b_extra;
        for (size_t i = 0; i < b_olds.size() && (!pl || (int)i < b_k); i++)
            cands.push_back(Cand{b_months, rid, b_olds[i], b_t, b_extra, g.aircraft_price(b_t, yr) - sale(b_olds[i]), pl, pl ? plan : RSPlan()});
    }
    return cands;
}
std::string Game::order_replacement(const std::string& p, const std::string& old, const std::string& t, const std::string& rid, bool age) {
    std::string tag = "Replace|" + old;
    { std::string hd = hand_down(p, "Replace", t, old, rid); if (!hd.empty()) return hd; }
    std::string res = buy_aircraft(p, t, nullptr, tag, old);
    if (queued_q(res)) {
        Object e; e["Old"] = Value(old); e["Type"] = Value(t); e["Route"] = Value(rid); e["Day"] = Value(cur_day()); e["Tag"] = Value(tag);
        if (age) e["Age"] = Value(true);
        sub_array(at(S("players"), p), "PolicyReplace").as_array().push_back(Value(std::move(e)));
    }
    return res;
}
static int aircraft_age(const Game& g, const Value& a) {
    Date d1 = date_of(at(a, "Purchased")), d2 = g.cur_date();
    return d2.y - d1.y - ((d2.m < d1.m || (d2.m == d1.m && d2.d < d1.d)) ? 1 : 0);
}
static double age_limit(const Game& g, const std::string& typ, const Value& st) {
    const Value* v = get(st, "MaxAge");
    if (!v || (v->type() == Value::Str && v->as_string() == "life")) return g.useful_life(typ) - 1;
    return truthy(*v) ? (double)(int64_t)v->as_double() : 0.0;
}
void Game::replace_aged(const std::string& p, DayPtr& dayp, const std::string& md) {
    const Value& st = policy_settings(p, "Replace");
    const Value* mav = get(st, "MaxAge");
    bool life = !mav || (mav->type() == Value::Str && mav->as_string() == "life");
    int64_t top = life ? 0 : (truthy(*mav) ? (int64_t)mav->as_double() : 0);
    if (!life && top <= 0) return;
    auto lst = [&]() -> Array& { return sub_array(at(S("players"), p), "PolicyReplace").as_array(); };
    for (size_t i = 0; i < lst().size(); i++) {
        Value e = lst()[i];
        const Value* old = get(S("aircraft"), str(e, "Old"));
        if (truthy(get(e, "Age")) && !truthy(get(e, "Late")) && old && str(*old, "Owner") == p && (double)aircraft_age(*this, *old) > age_limit(*this, str(*old, "Type"), st)) {
            put(lst()[i], "Late", Value(true));
            const std::string oid = str(*old, "Id"), otype = str(*old, "Type"); int age = aircraft_age(*this, *old);
            log_decision(p, "Replace", md, Value(oid), otype + " " + oid + " keeps flying at " + std::to_string(age) + " years until its replacement arrives", "noted",
                         "the new " + str(e, "Type") + " ordered on " + ds(inum(e, "Day")) + " is not delivered yet");
        }
    }
    std::set<std::string> claimed;
    olds_into(&sub_array(at(S("players"), p), "PolicyReplace"), claimed);
    olds_into(&sub_array(at(S("players"), p), "PolicyClose"), claimed);
    olds_into(&sub_array(at(S("players"), p), "PolicyMix"), claimed);
    for (const std::string& x : trade_ins(p)) claimed.insert(x);
    std::set<std::string> sold = queued_arg(*this, p, "SellAircraft", "Aircraft");
    Strs aged;
    {
        Strs ids; for (const Value* a : aircraft_of(p)) ids.push_back(str(*a, "Id"));
        for (const std::string& id : ids) {
            const Value& a = at(S("aircraft"), id);
            if ((double)aircraft_age(*this, a) >= age_limit(*this, str(a, "Type"), st) && !claimed.count(id) && !sold.count(id) && !replace_failed_q(p, at(S("aircraft"), id)))
                aged.push_back(id);
        }
    }
    auto bought = [&](const std::string& id) { return days_from_civil(date_of(at(at(S("aircraft"), id), "Purchased"))); };
    std::stable_sort(aged.begin(), aged.end(), [&](const std::string& a, const std::string& b) { int64_t da = bought(a), db = bought(b); return da != db ? da < db : a < b; });
    if (aged.empty()) return;
    PolDay& day = ensure_day(dayp, p);
    std::map<std::string, std::string> picks;
    for (const Cand& c : replace_candidates(*this, p, st, day, claimed, sold)) picks.emplace(c.rid, c.t);
    int yr = cur_date().y;
    Strs on_sale = available_types(yr);
    std::stable_sort(on_sale.begin(), on_sale.end(), [&](const std::string& a, const std::string& b) {
        double ra = -release_of(*this, a), rb = -release_of(*this, b);
        return ra != rb ? ra < rb : a < b;
    });
    Reach reach{*this, p, {}};
    for (const std::string& oid : aged) {
        const Value& old = at(S("aircraft"), oid);
        const std::string otype = str(old, "Type"), oroute = str(old, "Route");
        int age = aircraft_age(*this, old);
        std::string rid = !oroute.empty() && route_owned_q(p, oroute) ? oroute : "";
        std::vector<Pair> legs; if (!rid.empty()) legs = route_leg_pairs(at(S("routes"), rid));
        Strs fits, same;
        for (const std::string& t : on_sale) {
            double rng = num(aircraft_type(t), "Range");
            bool ok = true; for (const Pair& pr : legs) if (!(distance(pr.first, pr.second) <= rng)) { ok = false; break; }
            if (ok && (rid.empty() || reach(t, rid))) fits.push_back(t);
        }
        for (const std::string& t : fits) if (aircraft_role(t) == aircraft_role(otype)) same.push_back(t);
        auto pk = picks.find(rid);
        std::string picked = pk == picks.end() ? "" : pk->second;
        std::string t = !picked.empty() && in(fits, picked) ? picked : !same.empty() ? same[0] : !fits.empty() ? fits[0] : "";
        std::string where = !rid.empty() ? "on route " + rid : "(flies no route)";
        if (t.empty()) {
            log_once(p, "age|" + oid, "Replace", md, oid, otype + " " + oid + " is " + std::to_string(age) + " years old, but no type on sale can fly route " + rid +
                     ", or fly out to it from " + home_base(p) + "; it keeps flying");
            continue;
        }
        std::string how = picked == t ? "the type Replace would choose for the route" :
                          in(same, t) ? std::string("the newest ") + role_words(aircraft_role(t)) + " type that can fly the route" : "the newest type that can fly the route";
        double price = aircraft_price(t, yr);
        std::string text = "replace " + otype + " " + oid + " " + where + ", " + std::to_string(age) + " years old, with a new " + t + " (" + M(price) + ")";
        int64_t lim = (int64_t)age_limit(*this, otype, st);
        std::string reason = "max_age=" + (life ? std::string("life") : std::to_string(top)) + ": " + otype + "s are replaced at " + std::to_string(lim) + " years; " + how +
                             "; the old one keeps flying until the new one arrives, then it is sold";
        if (spendable(p) < price) {
            log_once(p, "agecash|" + oid, "Replace", md, oid, text + ": a new " + t + " (" + M(price) + ") would take cash below the reserve of " + M(cash_floor(p)));
            continue;
        }
        if (md == "suggest") {
            std::string key = "Replace|" + oid;
            if (skipped_q(p, key) || suggested_q(p, key)) continue;
            std::string did = log_decision(p, "Replace", md, Value(oid), text, "proposed", reason);
            Object plan; plan["Old"] = Value(oid); plan["Type"] = Value(t); plan["Route"] = Value(oroute); plan["Age"] = Value(true);
            suggest(p, key, "Replace", upper_first(text), Value(std::move(plan)), did);
            continue;
        }
        std::string res = order_replacement(p, oid, t, rid, true);
        hand_down_words(text, reason, res);
        std::string did = log_decision(p, "Replace", md, Value(oid), text, done_text(res), reason);
        if (queued_q(res)) tell(p, "Policy: " + text + ".", did);
    }
}
namespace { struct Elsewhere { bool ok = false; std::string t; double g = 0; std::string where; Spot spot; }; }
static Elsewhere best_elsewhere(Game& g, const std::string& p, PolDay& day, const std::string& role) {
    Elsewhere best;
    for (const std::string& t : g.available_types(g.cur_date().y)) {
        if ((!role.empty() && g.aircraft_role(t) != role) || g.banned_roles(p).count(g.aircraft_role(t))) continue;
        Somewhere s = g.gain_somewhere(p, t, day);
        if (s.g > -1e17 && (!best.ok || s.g > best.g)) { best.ok = true; best.t = t; best.g = s.g; best.where = s.where; best.spot = s.spot; }
    }
    return best;
}
void Game::close_routes(const std::string& p, const Value& st, PolDay& day, int64_t room) {
    const std::string md = "act";
    if (room <= 0) return;
    if (!fleet_full_q(p)) return;
    int yr = cur_date().y;
    auto retire = [&]() -> Array& { return sub_array(at(S("players"), p), "PolicyRetire").as_array(); };
    retire();
    std::set<std::string> gone = trade_ins(p);
    for (const std::string& x : queued_arg(*this, p, "SellAircraft", "Aircraft")) gone.insert(x);
    std::set<std::string> closing;
    olds_into(&sub_array(at(S("players"), p), "PolicyClose"), closing);
    auto sale = [&](const std::string& id) { return aircraft_sale_value(at(S("aircraft"), id)); };
    auto trade = [&](const std::string& rid, const std::string& why) {
        Strs ids;
        for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid && !gone.count(str(*a, "Id")) && !closing.count(str(*a, "Id"))) ids.push_back(str(*a, "Id"));
        std::sort(ids.begin(), ids.end());
        for (const std::string& aid : ids) {
            if (room <= 0) return;
            const std::string atype = str(at(S("aircraft"), aid), "Type");
            Elsewhere best = best_elsewhere(*this, p, day, truthy(at(st, "SameRole")) ? aircraft_role(atype) : "");
            if (!best.ok) { log_once(p, "closenone|" + rid, "Replace", md, aid, "no type on sale has a route it could fly"); return; }
            if (release_of(*this, best.t) <= release_of(*this, atype)) {
                std::string res = unassign_route(p, aid);
                std::string text = "take " + atype + " " + aid + " off route " + rid + " (being closed): it is free for a better route (about " + M(best.g) + " per month on " + best.where + ")";
                std::string did = log_decision(p, "Replace", md, Value(aid), text, done_text(res), why);
                if (queued_q(res)) { closing.insert(aid); tell(p, "Policy: " + text + ".", did); room -= 1; commit_spot(day, best.spot); }
                continue;
            }
            double price = aircraft_price(best.t, yr);
            if (spendable(p) < price) {
                log_once(p, "closecash|" + rid, "Replace", md, aid, "a new " + best.t + " (" + M(price) + ") would take cash below the reserve of " + M(cash_floor(p)));
                return;
            }
            std::string tag = "Close|" + aid;
            std::string res = buy_aircraft(p, best.t, nullptr, tag, aid);
            std::string text = "trade in " + atype + " " + aid + " of route " + rid + " (being closed) for a new " + best.t + " (" + M(price) + "; about " + M(best.g) + " per month on " + best.where + ")";
            std::string did = log_decision(p, "Replace", md, Value(aid), text, done_text(res), why);
            if (!queued_q(res)) return;
            Object e; e["Old"] = Value(aid); e["Type"] = Value(best.t); e["Route"] = Value(rid); e["Day"] = Value(cur_day()); e["Tag"] = Value(tag);
            sub_array(at(S("players"), p), "PolicyClose").as_array().push_back(Value(std::move(e)));
            closing.insert(aid);
            tell(p, "Policy: " + text + ".", did);
            room -= 1;
            commit_spot(day, best.spot);
        }
    };
    auto closed = [&]() -> Array& { return sub_array(at(S("players"), p), "PolicyClosedRoutes").as_array(); };
    { Array k; for (const Value& x : closed()) if (route_owned_q(p, x.as_string())) k.push_back(x); closed() = std::move(k); }
    { Strs c; for (const Value& x : closed()) c.push_back(x.as_string()); for (const std::string& rid : c) trade(rid, "the route is being closed"); }
    if (room <= 0) return;
    int mi = cur_month_index();
    std::map<std::string, double> earn = earnings(p), feed = feed_values(p);
    std::map<std::string, int64_t> mins{{"short", si(st, "MinShortRoutes", 0)}, {"long", si(st, "MinLongRoutes", 0)}};
    std::set<std::string> claimed;
    olds_into(&sub_array(at(S("players"), p), "PolicyReplace"), claimed);
    for (const std::string& x : closing) claimed.insert(x);
    for (const std::string& x : gone) claimed.insert(x);
    std::map<std::string, int64_t> counts{{"short", 0}, {"long", 0}};
    struct RRow { double value; std::string rid, kind; Strs acs; };
    std::vector<RRow> routes;
    Strs rids; for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        const Value& r = at(S("routes"), rid);
        bool retired = false; for (const Value& x : retire()) if (x.type() == Value::Str && x.as_string() == rid) retired = true;
        if (str(r, "Type") != "Periodic" || retired || listed(at(S("players"), p), "PolicyFerries", rid)) continue;
        Strs acs; int ns = 0, nl = 0; bool any_claimed = false;
        for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid) {
            acs.push_back(str(*a, "Id"));
            if (aircraft_role(str(*a, "Type")) == "short") ns++; else nl++;
            if (claimed.count(str(*a, "Id"))) any_claimed = true;
        }
        if (acs.empty()) continue;
        std::string kind = ns > nl ? "short" : "long";
        counts[kind]++;
        Date created{1900, 1, 1};
        if (const Value* c = get(r, "Created")) created = date_of(*c);
        if (any_claimed || has(sub_object(at(S("players"), p), "PolicyRightSize"), rid) || month_index(created) > mi - 4) continue;
        double tot = 0.0; for (const std::string& id : acs) tot = tot + value_of(earn, id);
        double value = (tot + value_of(feed, rid)) / (double)acs.size();
        routes.push_back(RRow{value, rid, kind, acs});
    }
    std::stable_sort(routes.begin(), routes.end(), [](const RRow& a, const RRow& b) { return a.value != b.value ? a.value < b.value : a.rid < b.rid; });
    for (const RRow& x : routes) {
        if (room <= 0) break;
        const std::string& kind = x.kind; const std::string& rid = x.rid;
        if (counts[kind] - 1 < mins[kind]) {
            log_once(p, "closemin|" + kind, "Replace", md, rid, std::string("no ") + role_words(kind) + " route is closed: " + std::to_string(counts[kind]) + " left, the least you set is " +
                     std::to_string(mins[kind]) + " (min_" + kind + "_routes)");
            continue;
        }
        Elsewhere best = best_elsewhere(*this, p, day, truthy(at(st, "SameRole")) ? kind : "");
        if (!best.ok) continue;
        double newest = -1e300; for (const std::string& id : x.acs) newest = std::max(newest, release_of(*this, str(at(S("aircraft"), id), "Type")));
        if (release_of(*this, best.t) <= newest) continue;
        double extra = best.g - x.value;
        if (extra <= 0) continue;
        double sv = 0.0; for (const std::string& id : x.acs) sv = sv + sale(id);
        double cost = aircraft_price(best.t, yr) - sv / (double)x.acs.size();
        double months = std::max(0.0, cost / extra);
        if (months > num(st, "PaybackMonths")) continue;
        counts[kind]--;
        retire().push_back(Value(rid));
        closed().push_back(Value(rid));
        std::string why = "route " + rid + " earns about " + M(x.value) + " per month per aircraft (last 3 months, connecting passengers counted: " + M(value_of(feed, rid)) +
                          " per month); a new " + best.t + " would earn about " + M(best.g) + " on " + best.where + ", paying back its price less the old aircraft's sale value in " +
                          fmt("%.0f", months) + " months; " + std::to_string(counts[kind]) + " " + role_words(kind) + " routes stay (min_" + kind + "_routes=" + std::to_string(mins[kind]) + ")";
        std::string did = log_decision(p, "Replace", md, Value(rid), "close route " + rid + " (" + dash(strings_of(at(at(S("routes"), rid), "Airports"))) + "): its " +
                                       std::to_string(x.acs.size()) + " aircraft are traded in", "in force", why);
        tell(p, "Policy: closing route " + rid + "; its aircraft are traded in for better routes.", did);
        trade(rid, why);
    }
}
void Game::replace_order(const std::string& p, DayPtr& dayp) {
    std::string md = policy_mode(p, "Replace");
    if (cur_date().d != 1) return;
    replace_aged(p, dayp, md == "off" ? "act" : md);
    if (md == "off") return;
    const Value& st = policy_settings(p, "Replace");
    PolDay& day = ensure_day(dayp, p);
    int yr = cur_date().y;
    std::set<std::string> claimed;
    olds_into(&sub_array(at(S("players"), p), "PolicyReplace"), claimed);
    olds_into(&sub_array(at(S("players"), p), "PolicyClose"), claimed);
    { std::set<std::string> donors; handed(p, donors, claimed); }
    std::set<std::string> sold = queued_arg(*this, p, "SellAircraft", "Aircraft");
    std::vector<Cand> cands = replace_candidates(*this, p, st, day, claimed, sold);
    int64_t done = 0;
    auto bought = [&](const std::string& id) { return days_from_civil(date_of(at(at(S("aircraft"), id), "Purchased"))); };
    std::stable_sort(cands.begin(), cands.end(), [&](const Cand& a, const Cand& b) {
        if (a.months != b.months) return a.months < b.months;
        if (a.rid != b.rid) return a.rid < b.rid;
        int64_t da = bought(a.old), db = bought(b.old);
        if (da != db) return da < db;
        return a.old < b.old;
    });
    std::set<std::string> short_cash;
    int64_t maxr = si(st, "MaxAircraftReplacedPerMonth", 0);
    int64_t pbm = (int64_t)num(st, "PaybackMonths");
    auto plans = [&]() -> Value& { return sub_object(at(S("players"), p), "PolicyRightSize"); };
    for (const Cand& c : cands) {
        if (maxr && done >= maxr) break;
        if (short_cash.count(c.rid)) continue;
        const std::string& rid = c.rid; const std::string& t = c.t; const std::string& sub = c.old;
        const std::string otype = str(at(S("aircraft"), c.old), "Type");
        std::string rn = aircraft_role(t), ro = aircraft_role(otype);
        if (banned_roles(p).count(rn) || (rn != ro && !swap_ok(p, rn))) {
            int64_t sh, lg; role_counts(p, sh, lg);
            log_once(p, "mix|" + otype + "|" + t, "Replace", md, otype + " by " + t, std::string("Mix: a ") + role_words(rn) + " " + t + " cannot replace " + role_words(ro) + " " + otype +
                     " now (" + (banned_roles(p).count(rn) ? std::string("Mix buys no ") + role_words(rn) + " (share 0)" :
                                 std::string(role_words(rn)) + " would be above its share: " + mix_text(sh, lg, policy_settings(p, "Mix"))) + ")");
            continue;
        }
        double price = aircraft_price(t, yr);
        std::string text, reason;
        if (c.has_plan || has(plans(), rid)) {
            RSPlan pl = c.has_plan ? c.plan : rs_of(at(plans(), rid));
            text = "replace " + otype + " " + c.old + " on route " + rid + " with a new " + t + " (" + M(price) + "): the route needs " + std::to_string(pl.keep) + " " + t + plural(pl.keep) +
                   " where it flies " + std::to_string(pl.from) + " " + otype + plural(pl.from) + " now, for as many passengers; about " + M(pl.extra) +
                   " per month more a new aircraft, paid back in " + fmt("%.0f", pl.months) + " months";
            reason = "RightSize: the prices of " + std::to_string(pl.keep) + " new aircraft less what all " + std::to_string(pl.from) +
                     " old ones sell for, paid back by the route's extra profit within " + std::to_string(pbm) + " months; the other " + std::to_string(pl.from - pl.keep) +
                     " old aircraft are sold once the new ones have arrived";
        } else {
            text = "replace " + otype + " " + c.old + " on route " + rid + " with a new " + t + " (" + M(price) + "; it earns about " + M(c.extra) + " per month more and pays back in " +
                   fmt("%.0f", c.months) + " months)";
            reason = "price less the old aircraft's sale value, " + M(c.cost) + ", paid back by the extra profit within " + std::to_string(pbm) + " months";
            if (policies_weigh_age()) reason += "; the extra profit counts the old aircraft's crew and maintenance at its age and a new one's";
        }
        if (spendable(p) < price) {
            log_once(p, "cash|" + rid, "Replace", md, sub, "a new " + t + " (" + M(price) + ") would take cash below the reserve of " + M(cash_floor(p)));
            short_cash.insert(rid);
            continue;
        }
        if (md == "suggest") {
            std::string key = "Replace|" + c.old;
            if (skipped_q(p, key)) continue;
            std::string did = log_decision(p, "Replace", md, Value(sub), text, "proposed", reason);
            Object plan; plan["Old"] = Value(c.old); plan["Type"] = Value(t); plan["Route"] = Value(rid);
            suggest(p, key, "Replace", upper_first(text), Value(std::move(plan)), did);
            done++;
            continue;
        }
        std::string res = order_replacement(p, c.old, t, rid, false);
        hand_down_words(text, reason, res);
        std::string did = log_decision(p, "Replace", md, Value(sub), text, done_text(res), reason);
        if (queued_q(res)) {
            if (c.has_plan && !has(plans(), rid)) put(plans(), rid, rs_value(c.plan));
            tell(p, "Policy: " + text + ".", did);
            done++;
        }
    }
    if (sb(st, "CloseRoutes", false) && md == "act") close_routes(p, st, day, maxr ? maxr - done : 1000000000);
}
void Game::close_deliveries(const std::string& p) {
    Array lst = sub_array(at(S("players"), p), "PolicyClose").as_array();
    if (lst.empty()) return;
    Array keep;
    for (const Value& e : lst) {
        const std::string old_id = str(e, "Old"), tag = str(e, "Tag");
        const Value* old = get(S("aircraft"), old_id);
        if (!old || str(*old, "Owner") != p) continue;
        std::string new_id = arrived(*this, p, tag);
        if (new_id.empty()) { if (still_ordered(*this, p, tag)) keep.push_back(e); continue; }
        const std::string old_type = str(*old, "Type"), new_type = str(at(S("aircraft"), new_id), "Type");
        std::string hd = hand_down_at_delivery(p, old_id);
        std::string res = !hd.empty() ? std::string("Queued") : sell_aircraft(p, old_id);
        std::string text = new_type + " " + new_id + " has arrived; " + old_type + " " + old_id + " of closing route " + str(e, "Route") + " is " + (!hd.empty() ? hd : queued_q(res) ? "sold" : "not sold: " + res);
        std::string did = log_decision(p, "Replace", "act", Value(new_id), text, queued_q(res) ? "queued" : "not done", "the trade-in ordered on " + ds(inum(e, "Day")));
        tell(p, "Policy: " + text + ".", did);
    }
    put(at(S("players"), p), "PolicyClose", Value(std::move(keep)));
}
void Game::right_size_tick(const std::string& p) {
    auto plans = [&]() -> Value& { return sub_object(at(S("players"), p), "PolicyRightSize"); };
    if (plans().as_object().empty()) return;
    Strs rids; for (const auto& e : plans().as_object()) rids.push_back(e.first);
    for (const std::string& rid : rids) {
        RSPlan pl = rs_of(at(plans(), rid));
        if (!route_owned_q(p, rid)) { plans().as_object().erase(rid); continue; }
        bool waiting = false;
        for (const Value& e : sub_array(at(S("players"), p), "PolicyReplace").as_array()) if (opt_s(e, "Route") == rid) waiting = true;
        if (waiting) continue;
        Strs acs; int64_t nnew = 0; bool older = false;
        for (const Value* a : aircraft_of(p)) if (str(*a, "Route") == rid) {
            acs.push_back(str(*a, "Id"));
            if (str(*a, "Type") == pl.type) nnew++;
            if (release_of(*this, str(*a, "Type")) < release_of(*this, pl.type)) older = true;
        }
        if (nnew < pl.keep) { if (!older) plans().as_object().erase(rid); continue; }
        std::set<std::string> sold = queued_arg(*this, p, "SellAircraft", "Aircraft");
        for (const std::string& aid : acs) {
            const std::string atype = str(at(S("aircraft"), aid), "Type");
            if (atype == pl.type || sold.count(aid)) continue;
            std::string res = sell_aircraft(p, aid);
            std::string text = "route " + rid + " now flies " + std::to_string(nnew) + " " + pl.type + plural(nnew) + ", which carry its passengers: " + atype + " " + aid + " is " +
                               (queued_q(res) ? "sold" : "not sold: " + res);
            std::string did = log_decision(p, "Replace", "act", Value(aid), text, queued_q(res) ? "queued" : "not done",
                                           "RightSize: " + std::to_string(pl.keep) + " " + pl.type + plural(pl.keep) + " planned for the route's " + std::to_string(pl.from) + " aircraft");
            tell(p, "Policy: " + text + ".", did);
        }
        plans().as_object().erase(rid);
    }
}
static std::string reject(const std::string& msg) { return "Rejected: " + msg; }
std::string Game::order_hand_replacement(const std::string& p, const std::string& old, const std::string& t, const Value* split, const std::string& route) {
    const Value* a = get(S("aircraft"), old);
    if (!truthy(a) || str(*a, "Owner") != p) return reject("choose one of your aircraft to replace");
    if (trade_ins(p).count(old)) return reject(old + " is already being replaced by an aircraft on order");
    if (!route.empty()) { std::string prob; if (order_route_problem(p, t, route, prob)) return reject(prob); }
    const std::string atype = str(*a, "Type"), aroute = str(*a, "Route");
    std::string tag = "Hand|" + old;
    std::string res = buy_aircraft(p, t, split, tag, old, route);
    if (queued_q(res)) {
        Object e; e["Old"] = Value(old); e["Type"] = Value(t); e["Route"] = Value(aroute); e["Day"] = Value(cur_day()); e["Tag"] = Value(tag); e["Hand"] = Value(true);
        sub_array(at(S("players"), p), "PolicyReplace").as_array().push_back(Value(std::move(e)));
        size_t cut = res.find(", then it joins route");
        if (cut != std::string::npos) res = res.substr(0, cut);
        if (!route.empty() && route != aroute)
            res += "; on delivery it joins route " + route_text(p, route) + " and takes the place of " + atype + " " + old + (aroute.empty() ? std::string() : " (on route " + aroute + " now)") +
                   ", which is then sold";
        else res += "; on delivery it takes the place of " + atype + " " + old + (aroute.empty() ? std::string() : " on route " + route_text(p, aroute)) + ", which is then sold";
    }
    return res;
}
void Game::hand_replacement_delivered(const std::string& p, const std::string& aid, const std::string& tag, const std::string& route) {
    Array& lst = sub_array(at(S("players"), p), "PolicyReplace").as_array();
    Value* e = nullptr;
    for (Value& x : lst) if (opt_s(x, "Tag") == tag) { e = &x; break; }
    if (!e) { if (!route.empty()) join_on_delivery(p, aid, route); return; }
    if (!route.empty()) { put(*e, "Route", Value(route)); put(*e, "Chosen", Value(true)); }
    replacements(p, &tag);
}
std::string Game::fleet_accept(const std::string& p, const Value& s) {
    const Value& plan = at(s, "Plan");
    const std::string order = str(s, "Order");
    if (order == "Spend") {
        std::string res = buy_aircraft(p, str(plan, "Type"));
        if (queued_q(res)) note_purchase(p, str(plan, "Type"));
        return res;
    }
    if (order == "Mix") {
        const std::string old = str(plan, "Old");
        const Value* a = get(S("aircraft"), old);
        if (!truthy(a) || str(*a, "Owner") != p || trade_ins(p).count(old)) return reject("the proposal is out of date: " + old + " is no longer yours to trade in");
        return order_mix(p, old, str(plan, "Type"));
    }
    if (order == "TrimLosers") {
        const std::string key = str(s, "Key");
        const std::string aid = key.substr(key.find('|') + 1), proute = opt_s(plan, "Route");
        const Value* a = get(S("aircraft"), aid);
        if (!truthy(a) || str(*a, "Owner") != p || (!proute.empty() && str(*a, "Route") != proute)) return reject("the proposal is out of date: the aircraft is no longer on route " + proute);
        return trim_do(p, aid, str(plan, "Do"), proute);
    }
    const std::string old = str(plan, "Old"), proute = opt_s(plan, "Route");
    const Value* a = get(S("aircraft"), old);
    if (!truthy(a) || str(*a, "Owner") != p || str(*a, "Route") != proute) return reject("the proposal is out of date: " + old + " is no longer on route " + proute);
    return order_replacement(p, old, str(plan, "Type"), proute, truthy(get(plan, "Age")));
}
void Game::replace_not_placed(const std::string& p, const Value& e, const std::string& new_id, const std::string& action, const std::string& result, const std::string& why0,
                              const std::string& who) {
    const std::string old_id = str(e, "Old");
    const std::string old_type = str(at(S("aircraft"), old_id), "Type"), old_route = opt_s(at(S("aircraft"), old_id), "Route");
    const std::string new_type = str(at(S("aircraft"), new_id), "Type");
    Object f; f["Route"] = Value(old_route); f["Type"] = Value(str(e, "Type")); f["Day"] = Value(cur_day());
    put(sub_object(at(S("players"), p), "PolicyReplaceFailed"), old_id, Value(std::move(f)));
    std::string head = why0.empty() ? std::string() : why0 + "; ";
    if (fleet_count(p) > max_fleet(p)) {
        std::string sold = sell_aircraft(p, old_id);
        std::string why = head + "the fleet is over the limit of " + std::to_string(max_fleet(p)) + ", so " + old_id + " is sold anyway (" + (queued_q(sold) ? "queued" : "not sold: " + sold) +
                          "); " + new_id + " is free for other routes";
        std::string did = log_decision(p, who, "act", Value(new_id), action, result, why);
        tell(p, "Policy: " + new_type + " " + new_id + " could not take the place of " + old_type + " " + old_id + " (" + (result != "not done" ? result : "no way to its route") + "); " +
             old_type + " " + old_id + " " + (queued_q(sold) ? "is sold, as the fleet is over its limit" : "could not be sold: " + sold) + ".", did);
    } else
        log_decision(p, who, "act", Value(new_id), action, result, head + old_id + " is kept and not replaced again while it flies this route; " + new_id + " is free for other routes");
}
void Game::replacements(const std::string& p, const std::string* only) {
    {
        Value* f = get(at(S("players"), p), "PolicyReplaceFailed");
        if (truthy(f)) {
            Strs gone;
            for (const auto& e : f->as_object()) { const Value* a = get(S("aircraft"), e.first); if (!a || str(*a, "Owner") != p) gone.push_back(e.first); }
            for (const std::string& k : gone) f->as_object().erase(k);
        }
    }
    Array lst = sub_array(at(S("players"), p), "PolicyReplace").as_array();
    if (lst.empty()) return;
    Array keep;
    std::set<std::string> taken;
    const std::string home = home_base(p);
    for (const Value& e : lst) {
        const std::string tag = opt_s(e, "Tag"), old_id = str(e, "Old"), etype = str(e, "Type"), eroute = opt_s(e, "Route");
        if (only && tag != *only) { keep.push_back(e); continue; }
        const Value* old = get(S("aircraft"), old_id);
        if (!old || str(*old, "Owner") != p) continue;
        const std::string old_type = str(*old, "Type"), old_route = opt_s(*old, "Route");
        bool hand = truthy(get(e, "Hand"));
        int64_t eday = inum(e, "Day");
        if (hand && !tag.empty()) {
            std::string placed;
            std::set<std::string> assigning = queued_arg(*this, p, "AssignRoute", "Aircraft");
            for (const Value* a : aircraft_of(p)) {
                const std::string id = str(*a, "Id");
                if (opt_s(*a, "Tag") == tag && !taken.count(id) && days_from_civil(date_of(at(*a, "Purchased"))) >= eday && (!str(*a, "Route").empty() || assigning.count(id))) { placed = id; break; }
            }
            if (!placed.empty()) {
                taken.insert(placed);
                const std::string ptype = str(at(S("aircraft"), placed), "Type");
                std::string sold = sell_aircraft(p, old_id);
                std::string text = ptype + " " + placed + " replaces " + old_type + " " + old_id + " on the route you gave it; " + (queued_q(sold) ? "the old one is sold" : "not sold: " + sold);
                std::string did = log_decision(p, "Fleet page", "act", Value(placed), text, "queued", "your order on " + ds(eday));
                tell(p, upper_first(text) + ".", did);
                continue;
            }
        }
        std::string new_id;
        for (const std::string& id : idle_aircraft(p)) {
            const Value& a = at(S("aircraft"), id);
            bool mine = !tag.empty() ? opt_s(a, "Tag") == tag : days_from_civil(date_of(at(a, "Purchased"))) >= eday;
            if (str(a, "Type") == etype && !taken.count(id) && str(a, "Route").empty() && str(a, "Location") == home && mine) { new_id = id; break; }
        }
        if (new_id.empty()) {
            bool ordered = false;
            for (const Value* o : orders_of(p)) if (str(*o, "Type") == etype && (tag.empty() || opt_s(*o, "Tag") == tag)) ordered = true;
            for (const Value* q : queued_actions(p, "BuyAircraft")) if (str(at(*q, "Args"), "Type") == etype && (tag.empty() || opt_s(at(*q, "Args"), "Tag") == tag)) ordered = true;
            if (ordered) keep.push_back(e);
            continue;
        }
        taken.insert(new_id);
        const std::string new_type = str(at(S("aircraft"), new_id), "Type");
        std::string rid = !old_route.empty() && route_owned_q(p, old_route) ? old_route : eroute;
        if (truthy(get(e, "Chosen")) && route_owned_q(p, eroute)) rid = eroute;
        std::string who = hand ? "Fleet page" : "Replace";
        std::string why = hand ? "your order on " + ds(eday) : "the replacement ordered on " + ds(eday);
        if ((hand || truthy(get(e, "Age"))) && !route_owned_q(p, rid)) {
            std::string hd = hand_down_at_delivery(p, old_id);
            std::string sold = !hd.empty() ? std::string("Queued") : sell_aircraft(p, old_id);
            std::string text = new_type + " " + new_id + " replaces " + old_type + " " + old_id + ", which flies no route; " + (!hd.empty() ? "the old one is " + hd : queued_q(sold) ? "the old one is sold" : "not sold: " + sold);
            std::string did = log_decision(p, who, "act", Value(new_id), text, "queued", why);
            tell(p, upper_first(text) + ".", did);
            continue;
        }
        if (!route_owned_q(p, rid)) { replace_not_placed(p, e, new_id, "send " + new_id + " to " + old_id + "'s route", "not done", old_id + " flies no route now", who); continue; }
        Strs stops = strings_of(at(at(S("routes"), rid), "Airports"));
        Tree tree = build_tree(p, new_type, str(at(S("aircraft"), new_id), "Location"));
        Plan plan; plan.stops = stops; plan.route = rid; plan.gain = 0.0;
        if (!tree.join(stops, plan.at, plan.path, plan.ferry_cost)) {
            replace_not_placed(p, e, new_id, "send " + new_id + " to route " + rid, "not done", "no repositioning flight reaches the route", who);
            continue;
        }
        std::string res = carry_out(p, new_id, plan);
        if (!res.empty()) { replace_not_placed(p, e, new_id, "send " + new_id + " to route " + rid, "not done: " + res, "", who); continue; }
        std::string hd = hand_down_at_delivery(p, old_id);
        std::string sold = !hd.empty() ? std::string("Queued") : sell_aircraft(p, old_id);
        std::string text = new_type + " " + new_id + " takes the place of " + old_type + " " + old_id + " on route " + rid + "; " + (!hd.empty() ? "the old one is " + hd : queued_q(sold) ? "the old one is sold" : "not sold: " + sold);
        std::string did = log_decision(p, who, "act", Value(new_id), text, "queued", why);
        tell(p, (hand ? std::string() : std::string("Policy: ")) + text + ".", did);
    }
    put(at(S("players"), p), "PolicyReplace", Value(std::move(keep)));
}

// ---------- Rescue ----------
void Game::rescue(const std::string& p) {
    std::string md = policy_mode(p, "Rescue");
    double cash = num(at(S("players"), p), "Cash");
    if (md == "off" || cash >= 0) return;
    const Value& st = policy_settings(p, "Rescue");
    std::set<std::string> queued_orders = queued_arg(*this, p, "CancelOrder", "Order"), queued_sales = queued_arg(*this, p, "SellAircraft", "Aircraft");
    double c1 = 0.0, c2 = 0.0;
    for (const std::string& o : queued_orders) if (has(S("orders"), o)) c1 = c1 + order_cancel_value(o);
    for (const std::string& a : queued_sales) if (has(S("aircraft"), a)) c2 = c2 + aircraft_sale_value(at(S("aircraft"), a));
    double covered = c1 + c2;
    double need = -cash;
    if (covered >= need) return;
    struct Step { bool cancel; std::string x, text; };
    std::vector<Step> steps;
    auto text_of = [](const Value& st, const char* k, const char* d) { const Value* v = get(st, k); return lower(v && v->type() == Value::Str ? v->as_string() : std::string(d)); };
    if (text_of(st, "CancelOrders", "newest_first") == "newest_first") {
        struct O { int64_t day; std::string id; };
        std::vector<O> mine;
        for (const Value* o : orders_of(p)) if (!queued_orders.count(str(*o, "Id"))) mine.push_back(O{truthy(get(*o, "Ordered")) ? days_from_civil(date_of(at(*o, "Ordered"))) : 0, str(*o, "Id")});
        std::stable_sort(mine.begin(), mine.end(), [](const O& a, const O& b) { return a.day != b.day ? a.day > b.day : a.id > b.id; });
        for (const O& x : mine) {
            if (covered >= need) break;
            const Value& o = at(S("orders"), x.id);
            double v = order_cancel_value(x.id);
            std::string when = "?";
            if (truthy(get(o, "Ordered"))) { Date d = date_of(at(o, "Ordered")); when = date_string(d.y, d.m, d.d); }
            steps.push_back(Step{true, x.id, "cancel order " + x.id + " (" + str(o, "Type") + ", ordered " + when + ") for a refund of about " + M(v)});
            covered += v;
        }
    }
    if (covered < need && text_of(st, "Sell", "most_losing") == "most_losing") {
        std::map<std::string, std::pair<double, double>> last = month_aircraft(p, cur_month_index() - 1, false);
        std::set<std::string> busy = queued_aircraft(p);
        for (const std::string& x : queued_sales) busy.insert(x);
        std::vector<std::pair<double, std::string>> cand;
        for (const Value* a : aircraft_of(p)) {
            const std::string id = str(*a, "Id");
            if (busy.count(id)) continue;
            auto it = last.find(id);
            cand.push_back({it == last.end() ? 0.0 : it->second.second, id});
        }
        std::stable_sort(cand.begin(), cand.end());
        for (const auto& c : cand) {
            if (covered >= need) break;
            const Value& a = at(S("aircraft"), c.second);
            double v = aircraft_sale_value(a);
            steps.push_back(Step{false, c.second, "sell " + str(a, "Type") + " " + c.second + " (about " + M(v) + "; last month " + M(c.first) + ")"});
            covered += v;
        }
    }
    if (steps.empty()) { log_once(p, "rescue-nothing", "Rescue", md, "cash", "cash " + M(cash) + " is below zero and nothing is left to cancel or sell"); return; }
    std::string why = "cash " + M(cash) + " is below zero (three months below zero is bankruptcy)";
    for (const Step& s : steps) {
        if (md == "suggest") { log_decision(p, "Rescue", md, Value(s.x), s.text, "proposed (suggest: not done)", why); continue; }
        std::string res = s.cancel ? cancel_order(p, s.x) : sell_aircraft(p, s.x);
        std::string did = log_decision(p, "Rescue", md, Value(s.x), s.text, done_text(res), why);
        if (queued_q(res)) tell(p, "Policy: " + s.text + " (cash is below zero).", did);
    }
}

// ---------- reports.route_summary_report: last month's result of each route ----------
std::vector<RouteRow> Game::route_summary_report(const std::string& p) {
    int mi = cur_month_index() - 1;
    Strs order; std::map<std::string, Vec> tot;
    for (const auto& e : S("stats").as_object()) {
        if (atoi(e.first.c_str()) != mi) continue;
        for (const auto& row : e.second.as_object()) {
            Strs s = bar_split(row.first);
            if (s[1] == "*" || s[0] != p || s[1] == "FIXED") continue;
            auto it = tot.find(s[1]);
            if (it == tot.end()) { Vec z; z.fill(0.0); it = tot.emplace(s[1], z).first; }
            add_vec(it->second, row.second);
        }
    }
    OMap<double> feed;
    if (const Value* dm = get(S("economy"), "Demand")) if (has(*dm, std::to_string(mi))) feed = month_feed(p, mi);
    // reports.trim_status reads the Trim losers order for each route; what it leaves behind in the airline's record is kept
    std::string md = policy_mode(p, "TrimLosers");
    if (md != "off") {
        const Value& st = policy_settings(p, "TrimLosers");
        std::map<std::string, Strs> by_route;
        for (const Value* a : aircraft_of(p)) if (!str(*a, "Route").empty()) by_route[str(*a, "Route")].push_back(str(*a, "Id"));
        trim_busy(p);
        Strs rids; for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
        for (const std::string& rid : rids) {
            auto pl = by_route.find(rid);
            if (pl == by_route.end()) continue;
            const Value& r = at(S("routes"), rid);
            if (opt_s(r, "Type") != "Periodic" || listed(at(S("players"), p), "PolicyFerries", rid)) continue;
            if (ss(st, "Judge", "") == "aircraft") continue;
            bool all = true;
            for (const std::string& aid : pl->second) if (kept_in_place(p, aid).empty()) all = false;
            if (all) continue;
            sub_object(at(S("players"), p), "PolicyTrimMoved");
        }
    }
    std::vector<RouteRow> out;
    for (const auto& e : tot) {
        double profit = vec_profit(e.second);
        const double* f = feed.find(e.first);
        out.push_back(RouteRow{e.first, profit, profit + (f ? *f : 0.0)});
    }
    return out;
}

}  // namespace asim

// ---------- proposals by hand: OK, Dismiss, Bring back (policy.accept_suggestion, dismiss_suggestion, bring_back) ----------
namespace asim {
using namespace pol;
static std::string rej(const std::string& msg) { return "Rejected: " + msg; }
static Plan plan_of(const Value& v) {
    Plan pl;
    if (const Value* s = get(v, "Stops")) if (s->type() == Value::Arr) pl.stops = strings_of(*s);
    if (const Value* l = get(v, "Line")) if (l->type() == Value::Arr) { pl.has_line = true; pl.line = strings_of(*l); }
    pl.route = opt_s(v, "Route");
    pl.gain = getd(v, "Gain", 0.0);
    pl.at = opt_s(v, "At");
    if (const Value* s = get(v, "Path")) if (s->type() == Value::Arr) pl.path = strings_of(*s);
    pl.ferry_cost = getd(v, "FerryCost", 0.0);
    if (const Value* d = get(v, "Days")) if (d->is_number()) { pl.has_days = true; pl.days = d->as_double(); }
    pl.along = truthy(get(v, "Along"));
    return pl;
}
std::string Game::accept_suggestion(const std::string& p, const std::string& sid) {
    Value s;
    { bool found = false; for (const Value& x : suggestions(p)) if (str(x, "Id") == sid) { s = x; found = true; break; } if (!found) return rej("that proposal is no longer waiting"); }
    const std::string key = str(s, "Key"), order = str(s, "Order"), text = str(s, "Text");
    drop_suggestion(p, key);
    const std::string subj = key.substr(key.find('|') + 1);
    const Value none = Value(Object());
    const Value* planp = get(s, "Plan");
    const Value& planv = truthy(planp) ? *planp : none;
    if (order == "RouteIdle") {
        if (!in(idle_aircraft(p), subj)) return rej(subj + " is no longer idle");
        Plan plan = plan_of(planv);
        const Value& a = at(S("aircraft"), subj);
        const std::string loc = str(a, "Location");
        if (plan.at != loc && !in(plan.stops, plan.at)) return rej("the proposal is out of date");
        if (plan.at != loc) {
            Tree tree = build_tree(p, str(a, "Type"), loc);
            if (!tree.join(plan.stops, plan.at, plan.path, plan.ferry_cost)) return rej("the proposal is out of date: no repositioning flight reaches the route now");
        }
        std::string res = carry_out(p, subj, plan);
        if (!res.empty()) { log_decision(p, "RouteIdle", "suggest", Value(subj), text, "OK pressed, not done: " + res, ""); return rej(res); }
        log_decision(p, "RouteIdle", "suggest", Value(subj), text, "OK pressed: queued", "");
        return "Queued: " + text;
    }
    if (order == "Serve") {
        if (!serving(p, subj).empty()) return rej(subj + " is served already");
        if (truthy(get(planv, "Buy"))) {
            const std::string t = str(planv, "Buy");
            std::string res = buy_aircraft(p, t, nullptr, "Serve " + subj);
            log_decision(p, "Serve", "suggest", Value(subj), text, std::string("OK pressed: ") + (res.rfind("Queued", 0) == 0 ? "queued" : "not done: " + res), "");
            if (res.rfind("Queued", 0) == 0) note_purchase(p, t);
            return res;
        }
        Value st = policy_settings(p, "Serve");
        { const Value* swl = get(st, "StopWhileLosing"); if (!swl || truthy(*swl)) { double lost; if (airline_lost(p, lost)) put(st, "Losing", Value(lost)); } }
        DayPtr dayp; PolDay& day = ensure_day(dayp, p);
        std::string aid, why; Plan plan;
        if (!serve_plan(p, subj, st, day, aid, plan, why)) return rej("the proposal is out of date: " + why);
        const Value& a = at(S("aircraft"), aid);
        std::string res = !str(a, "Route").empty() ? move_aircraft(p, aid, plan, aircraft_at(a)) : carry_out(p, aid, plan);
        log_decision(p, "Serve", "suggest", Value(subj), text, !res.empty() ? "OK pressed, not done: " + res : std::string("OK pressed: queued"), "");
        return !res.empty() ? rej(res) : "Queued: " + text;
    }
    if (order == "RouteStudy") {
        std::string res = buy_route_study(p);
        log_decision(p, order, "suggest", Value(subj), text, "OK pressed: " + res, "");
        return res;          // a rejection already starts "Rejected: "
    }
    if (order == "ProfitGuard") {
        const std::string rid = opt_s(planv, "Route");
        if (!route_owned_q(p, rid)) return rej("route " + (rid.empty() ? std::string("None") : rid) + " is no longer yours");
        const std::string off = opt_s(planv, "TakeOff");
        if (!off.empty()) {
            const Value* a = get(S("aircraft"), off);
            if (!(a && str(*a, "Owner") == p && str(*a, "Route") == rid)) return rej("the proposal is out of date: " + off + " no longer flies route " + rid);
            take_one_off(p, off);
        } else drop_route(p, rid, {});
        log_decision(p, "ProfitGuard", "suggest", Value(subj), text, "OK pressed: queued", "");
        return "Queued: " + text;
    }
    if (order == "Rebalance") {
        const Value* a = get(S("aircraft"), subj);
        Plan plan = plan_of(planv);
        const std::string from = opt_s(planv, "From");
        bool settled = a && !str(*a, "Route").empty() && str(*a, "Status") != "Blocked" && !truthy(get(*a, "NextRoute")) && !truthy(get(*a, "StopAt")) &&
                       !truthy(get(*a, "ThenRoute")) && !truthy(get(*a, "Pending"));
        if (!truthy(a) || str(*a, "Route") != from || !settled) return rej("the proposal is out of date: " + subj + " is no longer settled on route " + (from.empty() ? std::string("None") : from));
        std::string loc = aircraft_at(*a);
        if (!plan.along && plan.at != loc) {
            Tree tree = build_tree(p, str(*a, "Type"), loc);
            if (!tree.join(plan.stops, plan.at, plan.path, plan.ferry_cost)) return rej("the proposal is out of date: no repositioning flight reaches the route now");
        }
        std::string res = move_aircraft(p, subj, plan, loc);
        log_decision(p, "Rebalance", "suggest", Value(subj), text, !res.empty() ? "OK pressed, not done: " + res : std::string("OK pressed: queued"), "");
        return !res.empty() ? rej(res) : "Queued: " + text;
    }
    if (order == "ImproveRoutes") {
        const std::string from = str(planv, "From");
        if (!route_owned_q(p, from)) return rej("route " + from + " no longer exists");
        std::vector<std::string> stops = strings_of(at(planv, "Stops")), line;
        const Value* l = get(planv, "Line");
        bool has_line = l && l->type() == Value::Arr;
        if (has_line) line = strings_of(*l);
        std::string res = replace_route(p, from, stops, has_line ? &line : nullptr);
        log_decision(p, "ImproveRoutes", "suggest", Value(subj), text, !res.empty() ? "OK pressed, not done: " + res : std::string("OK pressed: queued"), "");
        return !res.empty() ? rej(res) : "Queued: " + text;
    }
    std::string res;
    if (order == "BuyFirst" || order == "Gateways" || order == "BuyAlso" || order == "ExpandByRange") {
        const std::string code = str(planv, "Airport");
        const Value* m = get(planv, "Month");
        if (!(m && m->is_number() && m->as_int() == cur_month_index())) {
            int y, mo;
            if (m && m->is_number()) month_from_index((int)m->as_int(), y, mo); else { y = cur_date().y; mo = cur_date().m; }
            res = rej("the proposal is out of date: it was for the draft of " + date_string(y, mo));
        } else {
            res = buy_landing_rights(p, code);
            if (res.rfind("Queued", 0) == 0 && truthy(get(planv, "Entry")) && !truthy(get(planv, "All"))) {
                const Value* also = get(planv, "Also");
                put(at(rights_state(p, also && also->is_number() ? (int)also->as_int() : 0), "Done"), str(planv, "Entry"), Value(code));
            }
        }
    } else if (order == "Spend" || order == "Mix" || order == "TrimLosers" || order == "Replace") res = fleet_accept(p, s);
    else if (order == "Auctions") {
        const std::string auc = str(planv, "Auction");
        const Value* a = get(S("auctions"), auc);
        if (!(a && str(*a, "Status") == "Open")) res = rej("the auction is over");
        else res = truthy(get(planv, "Bid")) ? place_bid(p, auc, num(planv, "Bid")) : pass_auction(p, auc);
    } else if (order == "Reprice") res = optimize_route_prices(p, subj);
    else {
        res = set_route_spacing(p, subj, true);
        if (route_owned_q(p, subj)) put(at(S("routes"), subj), "PolicySpacingDone", Value(true));
    }
    log_decision(p, order, "suggest", Value(subj), text, "OK pressed: " + res, "");
    return res;
}
std::string Game::dismiss_suggestion(const std::string& p, const std::string& sid) {
    Value s;
    { bool found = false; for (const Value& x : suggestions(p)) if (str(x, "Id") == sid) { s = x; found = true; break; } if (!found) return rej("that proposal is no longer waiting"); }
    const std::string key = str(s, "Key"), order = str(s, "Order"), text = str(s, "Text");
    drop_suggestion(p, key);
    const std::string subj = key.substr(key.find('|') + 1);
    if (order == "Spacing" && route_owned_q(p, subj)) put(at(S("routes"), subj), "PolicySpacingDone", Value(true));
    else put(sub_object(at(S("players"), p), "PolicySkip"), key, Value(cur_day() + DISMISS_DAYS));
    std::string did = log_decision(p, order, "suggest", Value(subj), text, "dismissed", "");
    Array kept;
    if (const Value* d = get(at(S("players"), p), "PolicyDismissed")) for (const Value& x : d->as_array()) if (str(x, "Key") != key) kept.push_back(x);
    put(s, "Decision", Value(did));
    kept.push_back(s);
    if ((int)kept.size() > DISMISSED_KEPT) kept.erase(kept.begin(), kept.end() - DISMISSED_KEPT);
    put(at(S("players"), p), "PolicyDismissed", Value(std::move(kept)));
    return "Dismissed: " + text + (order == "Spacing" ? std::string() : " (not proposed again for " + std::to_string(DISMISS_DAYS) + " days)");
}
std::string Game::bring_back(const std::string& p, const std::string& did) {
    Value& pl = at(S("players"), p);
    const Value* d = get(pl, "PolicyDismissed");
    Value s; long idx = -1;
    if (d) for (size_t i = 0; i < d->as_array().size(); i++) if (opt_s(d->as_array()[i], "Decision") == did) { s = d->as_array()[i]; idx = (long)i; break; }
    if (idx < 0) return rej("that dismissed proposal can no longer be brought back");
    { Array rest; for (size_t i = 0; i < d->as_array().size(); i++) if ((long)i != idx) rest.push_back(d->as_array()[i]); put(pl, "PolicyDismissed", Value(std::move(rest))); }
    const std::string key = str(s, "Key"), order = str(s, "Order"), text = str(s, "Text");
    const std::string subj = key.substr(key.find('|') + 1);
    if (Value* sk = get(at(S("players"), p), "PolicySkip")) sk->as_object().erase(key);
    if (order == "Spacing" && route_owned_q(p, subj)) put(at(S("routes"), subj), "PolicySpacingDone", Value(false));
    if (!suggested_q(p, key)) {
        Array lst = suggestions(p);
        Object o; for (const auto& e : s.as_object()) if (e.first != "Decision") o[e.first] = e.second;
        lst.push_back(Value(std::move(o)));
        put(at(S("players"), p), "PolicySuggestions", Value(std::move(lst)));
    }
    log_decision(p, order, "suggest", Value(subj), text, "brought back", "");
    return "Back in Waiting for you: " + text;
}
}  // namespace asim
