// AirlineSim C++ engine (to-do 452), step 2. month.cpp: the month's turn (simulation.month_start), income tax (taxes.py),
// auctions and bankruptcy (auctions.py), the fleet check, the history and the analysis record, loading a saved game, and
// the day's fingerprint (tools/day_digest.py). Line for line as the Python.
#include "game.hpp"
#include "xmath.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <set>

namespace asim {

static const V3 ZERO3{0.0, 0.0, 0.0};
static void put(Value& obj, std::string_view k, Value v) { obj.as_object()[k] = std::move(v); }
// Python keeps whole numbers and decimal numbers apart: a - b and round(a, 2) of two whole numbers are whole
static Value vsub(const Value& a, const Value& b) {
    if (a.type() == Value::Int && b.type() == Value::Int) return Value(a.as_int() - b.as_int());
    return Value(a.as_double() - b.as_double());
}
static Value vround2(const Value& a) { return a.type() == Value::Int ? a : Value(py_round(a.as_double(), 2)); }

// ---------- reports.py ----------
Summary Game::vector_summary(const Value* row) const {
    double v[20] = {0};
    if (row) { const Array& a = row->as_array(); for (size_t i = 0; i < a.size() && i < 20; i++) v[i] = a[i].as_double(); }
    double cap_u = 2 * v[1] + v[2] + v[3];
    double load_u = 2 * v[4] + v[5] + v[6];
    double rev = v[7] + v[8] + v[9];
    Summary s;
    s.departures = py_round_int(v[0]); s.passengers = py_round_int(v[4] + v[5]); s.cargo = py_round_int(v[6]);
    s.load_factor = cap_u > 0 ? load_u / cap_u : 0.0;
    s.revenue = rev + v[19]; s.cost = v[10] + v[19]; s.profit = rev - v[10];      // to-do 469: entry 20 is the air mail pay s.miles = v[11]; s.hours = v[12];
    s.connecting = py_round_int(v[16]); s.depreciation = v[18];
    return s;
}
Summary Game::month_totals(const std::string& p, int mi) const {
    const Value* month = get(S("stats"), std::to_string(mi));
    return vector_summary(month ? get(*month, p + "|*|*|*|*") : nullptr);
}

// ---------- taxes.py ----------
static const double RATES[][2] = {{1946, 0.38}, {1950, 0.42}, {1951, 0.5075}, {1952, 0.52}, {1964, 0.5}, {1965, 0.48}, {1968, 0.528}, {1970, 0.492},
                                  {1971, 0.48}, {1979, 0.46}, {1987, 0.4}, {1988, 0.34}, {1993, 0.35}, {2018, 0.21}};
static bool taxed_item(const std::string& c) { return c == "LandingRights" || c == "SlotPurchase" || c == "SlotSale" || c == "Refit" || c == "MarketStudy"; }
static const Value* tax_settings(const Value& config) { const Value* t = get(config, "Taxes"); return t && t->type() == Value::Obj ? t : nullptr; }

bool Game::taxes_on_q() const { const Value* t = tax_settings(config()); return t && truthy(get(*t, "On")); }
static Value tax_rate_value(const Value& config, int yr) {
    Value r(0.0);
    const Value* t = tax_settings(config);
    const Value* rs = t ? get(*t, "IncomeTaxRates") : nullptr;
    if (truthy(rs)) { for (const Value& x : rs->as_array()) if (yr >= x.as_array()[0].as_double()) r = x.as_array()[1]; }
    else for (const auto& x : RATES) if (yr >= x[0]) r = Value(x[1]);
    return r;
}
double Game::tax_rate(int yr) const { return tax_rate_value(config(), yr).as_double(); }
Value& Game::tax_record(const std::string& p) {
    Value& pl = at(S("players"), p);
    if (!has(pl, "Tax")) {
        Object t; t["Loss"] = Value(0.0); t["Owed"] = Value(0.0); t["Gains"] = Value(0.0); t["Months"] = Value(Object());
        put(pl, "Tax", Value(std::move(t)));
    }
    return at(pl, "Tax");
}
double Game::tax_paid(const Value& a) const {
    const Value* up = get(a, "UsedPrice");                   // build 89 (to-do 472): a used aircraft, what it paid the bank
    if (up && !up->is_null()) return up->as_double();
    const Value* pd = get(a, "Paid");
    return truthy(pd) ? pd->as_double() : aircraft_price(str(a, "Type"), date_of(at(a, "Purchased")).y);
}
// taxes._span: the month the write-off starts and its months; a used aircraft from the month after it was bought, over the life left
void Game::tax_span(const Value& a, int& m0, double& n) const {
    double life = 12 * useful_life(str(a, "Type"));
    if (truthy(get(a, "UsedSince"))) {
        m0 = month_index(date_of(at(a, "UsedSince"))) + 1;
        n = std::max(1.0, month_index(date_of(at(a, "Purchased"))) + life - m0);
    } else { m0 = month_index(date_of(at(a, "Purchased"))); n = life; }
}
double Game::month_depreciation(const Value& a, int mi) const {
    int m0; double n; tax_span(a, m0, n);
    int k = mi - m0;
    return (0 <= k && k < n) ? py_round(tax_paid(a) / n, 2) : 0.0;
}
void Game::depreciate(int mi, const Value& a) {
    if (!taxes_on_q()) return;
    double d = month_depreciation(a, mi);
    if (d != 0.0) {
        std::vector<double> v(20, 0.0);
        v[18] = d;
        add_stat(mi, str(a, "Owner"), "FIXED", str(a, "Id"), "-", "-", v);
    }
}
double Game::month_depreciation_total(const std::string& p, int mi) const {
    const Value* month = get(S("stats"), std::to_string(mi));
    const Value* row = month ? get(*month, p + "|*|*|*|*") : nullptr;
    return row && row->as_array().size() > 18 ? row->as_array()[18].as_double() : 0.0;
}
double Game::tax_owed(const std::string& p) const {
    const Value* pl = get(S("players"), p);
    const Value* t = pl ? get(*pl, "Tax") : nullptr;
    return truthy(t) ? getd(*t, "Owed", 0.0) : 0.0;
}

void Game::tax_month_end(int m) {
    if (!taxes_on_q()) return;
    int yr, mm; month_from_index(m, yr, mm);
    OMap<OMap<double>> items;
    const Array& ledger = S("ledger").as_array();
    for (size_t i = ledger.size(); i-- > 0;) {
        const Value& x = ledger[i];
        int mi = month_index(date_of(at(x, "Date")));
        if (mi < m) break;
        if (mi == m && taxed_item(str(x, "Category"))) {
            OMap<double>& it = items[str(x, "Player")];
            if (!it.has(str(x, "Category"))) it[str(x, "Category")] = 0.0;
            it[str(x, "Category")] += num(x, "Amount");
        }
    }
    static const OMap<double> none;
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        Value& t = tax_record(p);
        double op = month_totals(p, m).profit;
        double dep = month_depreciation_total(p, m);
        const OMap<double>* itp = items.find(p);
        const OMap<double>& it = itp ? *itp : none;
        auto item = [&](const char* k) { const double* v = it.find(k); return v ? *v : 0.0; };
        double gains = getd(t, "Gains", 0.0);
        double its = 0.0;
        for (const auto& e : it) its = its + e.second;
        double income = py_round(op - dep + its + gains, 2);
        Value loss = has(t, "Loss") ? at(t, "Loss") : Value(0.0);
        Value used(0.0);
        double base;
        if (income < 0) { put(t, "Loss", Value(py_round(loss.as_double() - income, 2))); base = 0.0; }
        else {
            used = income < loss.as_double() ? Value(income) : loss;             // min(loss, income)
            put(t, "Loss", vround2(vsub(loss, used)));
            base = income - used.as_double();
        }
        Value r = tax_rate_value(config(), yr);
        double tax = py_round(r.as_double() * base, 2);
        put(t, "Owed", Value(py_round(getd(t, "Owed", 0.0) + tax, 2)));
        put(t, "Gains", Value(0.0));
        Object rec;
        rec["Operating"] = Value(py_round(op, 2)); rec["Depreciation"] = Value(py_round(dep, 2));
        rec["Rights"] = Value(py_round(item("LandingRights") + item("SlotPurchase") + item("SlotSale"), 2));
        rec["Refits"] = Value(py_round(item("Refit"), 2)); rec["Studies"] = Value(py_round(item("MarketStudy"), 2));
        rec["Gains"] = Value(py_round(gains, 2)); rec["Income"] = Value(income); rec["LossUsed"] = vround2(used);
        rec["LossCarried"] = at(t, "Loss"); rec["Rate"] = r; rec["Tax"] = Value(tax);
        at(t, "Months").as_object()[std::to_string(m)] = Value(std::move(rec));
    }
}

void Game::tax_quarter_payment() {
    Date d = cur_date();
    if (!(d.m == 1 || d.m == 4 || d.m == 7 || d.m == 10) || d.d != 15) return;
    int py, pm; month_from_index(month_index(d) - 1, py, pm);
    const Value* ts = tax_settings(config());
    for (const std::string& p : player_ids()) {
        Value& pl = at(S("players"), p);
        Value* t = get(pl, "Tax");
        if (!truthy(t) || !active_player_q(p) || getd(*t, "Owed", 0.0) <= 0) continue;
        double owed = num(*t, "Owed");
        bool short_ = num(pl, "Cash") < owed;
        adjust_cash(p, -owed, "IncomeTax", "Income tax for the quarter to " + date_string(py, pm));
        t = get(at(S("players"), p), "Tax");
        put(*t, "Owed", Value(0.0));
        log_message(p, player_name(p) + " paid " + fmt_money(owed) + " income tax for the three months to " + date_string(py, pm) + ".");
        double bp = ts ? getd(*ts, "BouncePenalty", 0.02) : 0.02;
        double pen = py_round(bp * owed, 2);
        if (short_ && pen > 0 && owed >= (ts ? getd(*ts, "BounceMinimum", 1250) : 1250.0)) {
            adjust_cash(p, -pen, "TaxPenalty", "Bounced tax payment: " + fmt("%g%%", 100 * bp) + " of " + fmt_money(owed));
            log_message(p, "The tax payment of " + fmt_money(owed) + " bounced (cash did not cover it): penalty " + fmt_money(pen) +
                           ". Keep the tax owed in your reserve (Policy page, Reserve) to avoid it.");
        }
    }
}

double Game::tax_accrued(const std::string& p) {
    if (!taxes_on_q()) return 0.0;
    const Value* pl = get(S("players"), p);
    const Value* t = pl ? get(*pl, "Tax") : nullptr;
    if (!truthy(t) || !active_player_q(p)) return 0.0;
    Date d = cur_date();
    int m = month_index(d);
    double frac = (d.d - 1) / (double)days_in_month(d.y, d.m);
    double income = month_totals(p, m).profit - month_depreciation_total(p, m - 1) * frac + getd(*t, "Gains", 0.0);
    const Array& ledger = S("ledger").as_array();
    for (size_t i = ledger.size(); i-- > 0;) {
        const Value& x = ledger[i];
        if (month_index(date_of(at(x, "Date"))) < m) break;
        if (str(x, "Player") == p && taxed_item(str(x, "Category"))) income += num(x, "Amount");
    }
    double base = std::max(0.0, income - getd(*t, "Loss", 0.0));
    return py_round(tax_rate(d.y) * base, 2);
}

void Game::tax_annual_return() {
    if (!taxes_on_q()) return;
    Date d = cur_date();
    if (d.m != 4 || d.d != 15) return;
    int yr = d.y - 1;
    static const int CARRY[][3] = {{1942, 2, 2}, {1950, 1, 5}, {1954, 2, 5}, {1958, 3, 5}, {1976, 3, 7}, {1981, 3, 15}, {1998, 2, 20}, {2018, 0, -1}};
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        Value* tp = get(at(S("players"), p), "Tax");
        if (!truthy(tp)) continue;
        Value& t = *tp;
        std::vector<const Value*> months;
        if (const Value* ms = get(t, "Months"))
            for (const auto& e : ms->as_object()) { int y, m; month_from_index(std::stoi(e.first), y, m); if (y == yr) months.push_back(&e.second); }
        if (!has(t, "Years")) put(t, "Years", Value(Object()));
        if (months.empty() || has(at(t, "Years"), std::to_string(yr))) continue;
        double inc = 0.0, est = 0.0;
        for (const Value* v : months) inc = inc + num(*v, "Income");
        for (const Value* v : months) est = est + num(*v, "Tax");
        inc = py_round(inc, 2); est = py_round(est, 2);
        if (!has(t, "NOL")) put(t, "NOL", Value(Array()));
        Array nols; bool any_expired = false; double exp_sum = 0.0;
        for (const Value& x : at(t, "NOL").as_array()) {
            const Value* e = get(x, "Expires");
            if (!e || e->is_null() || e->as_double() >= yr) nols.push_back(x);
            else { any_expired = true; exp_sum = exp_sum + num(x, "Amount"); }
        }
        Value expired = any_expired ? Value(py_round(exp_sum, 2)) : Value(0);
        double used = 0.0, refund = 0.0, taxable;
        Array back_rows;
        Value r = tax_rate_value(config(), yr);
        Object& years = at(t, "Years").as_object();
        if (inc >= 0) {
            std::vector<size_t> order(nols.size());
            for (size_t i = 0; i < order.size(); i++) order[i] = i;
            std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return num(nols[a], "Year") < num(nols[b], "Year"); });
            for (size_t i : order) {
                double amt = num(nols[i], "Amount");
                double u = std::min(amt, inc - used);
                put(nols[i], "Amount", Value(py_round(amt - u, 2)));
                used += u;
            }
            Array keep;
            for (Value& x : nols) if (num(x, "Amount") > 0.005) keep.push_back(std::move(x));
            nols = std::move(keep);
            taxable = py_round(inc - used, 2);
        } else {
            taxable = 0.0;
            double loss = -inc;
            int back = CARRY[0][1], fwd = CARRY[0][2];
            const Value* ts = tax_settings(config());
            const Value* lc = ts ? get(*ts, "LossCarry") : nullptr;
            if (truthy(lc)) {
                for (const Value& x : lc->as_array())
                    if (yr >= x.as_array()[0].as_double()) { back = (int)x.as_array()[1].as_int(); fwd = x.as_array()[2].is_null() ? -1 : (int)x.as_array()[2].as_int(); }
            } else for (const auto& x : CARRY) if (yr >= x[0]) { back = x[1]; fwd = x[2]; }
            for (int y = yr - back; y < yr; y++) {
                Value* rec = years.find(std::to_string(y));
                if (!truthy(rec) || loss <= 0) continue;
                double room = num(*rec, "Taxable") - getd(*rec, "Absorbed", 0.0);
                double a = std::min(loss, room);
                if (a > 0) {
                    put(*rec, "Absorbed", Value(py_round(getd(*rec, "Absorbed", 0.0) + a, 2)));
                    refund += a * num(*rec, "Rate");
                    back_rows.push_back(Value(Array{Value(y), Value(py_round(a, 2)), Value(py_round(a * num(*rec, "Rate"), 2))}));
                    loss -= a;
                }
            }
            if (loss > 0.005) {
                Object x; x["Year"] = Value(yr); x["Amount"] = Value(py_round(loss, 2)); x["Expires"] = fwd >= 0 ? Value(yr + fwd) : Value();
                nols.push_back(Value(std::move(x)));
            }
        }
        double tax = py_round(r.as_double() * taxable, 2);
        refund = py_round(refund, 2);
        double due = py_round(tax - est - refund, 2);
        Value loss_now(0);
        if (!nols.empty()) { double s = 0.0; for (const Value& x : nols) s = s + num(x, "Amount"); loss_now = Value(py_round(s, 2)); }
        put(t, "NOL", Value(nols));
        put(t, "Loss", loss_now);
        Object rec;
        rec["Income"] = Value(inc); rec["LossUsed"] = Value(py_round(used, 2)); rec["Taxable"] = Value(taxable); rec["Rate"] = r; rec["Tax"] = Value(tax);
        rec["Estimates"] = Value(est); rec["CarriedBack"] = Value(back_rows); rec["Refund"] = Value(refund); rec["Due"] = Value(due);
        rec["LossCarried"] = loss_now; rec["Expired"] = expired; rec["Settled"] = Value(month_index(d));
        at(t, "Years").as_object()[std::to_string(yr)] = Value(std::move(rec));
        if (std::fabs(due) >= 0.005) adjust_cash(p, -due, "IncomeTax", fmt("Income tax return for %d: ", yr) + (due > 0 ? "paid" : "refunded"));
        std::string back_text;
        if (!back_rows.empty()) {
            std::vector<std::string> parts;
            for (const Value& b : back_rows) parts.push_back(fmt("to %lld: ", (long long)b.as_array()[0].as_int()) + fmt_money(b.as_array()[2].as_double()) + " refunded");
            back_text = ", loss carried back " + join(parts, "; ");
        }
        log_message(p, player_name(p) + fmt(": income tax return for %d: taxable income ", yr) + fmt_money(taxable) + ", tax " + fmt_money(tax) +
                       fmt(" at %g%%", py_round(100 * r.as_double(), 2)) + ", estimates paid " + fmt_money(est) + back_text + "; " +
                       (due > 0.005 ? "paid " + fmt_money(due) + " more" : due < -0.005 ? fmt_money(-due) + " refunded" : std::string("nothing more due")) + ".");
    }
}

// ---------- auctions.py ----------
std::string Game::open_auction(const std::string& seller, const std::string& code, double original_price) {
    std::string aid = next_id("Auction", "AU");
    Object a;
    double bank = bank_seam_->auction_bid(*this, original_price);      // federation stage F0: the bank seam
    int64_t closes = cur_day() + cfg("Auction", "DurationDays").as_int();
    a["Id"] = Value(aid); a["Airport"] = Value(code); a["Seller"] = Value(seller); a["OriginalPrice"] = Value(original_price);
    a["BankBid"] = Value(bank); a["Opened"] = Value(cur_day());
    a["Closes"] = cfg("Auction", "DurationDays").type() == Value::Int ? Value(closes) : Value((double)cur_day() + cfg("Auction", "DurationDays").as_double());
    a["Bids"] = Value(Array()); a["Passed"] = Value(Array()); a["Status"] = Value("Open");
    S("auctions").as_object()[aid] = Value(std::move(a));
    Date cd = civil_from_days(closes);
    log_message("ALL", "Auction " + aid + ": a landing slot at " + airport_label(code) + " (seller: " + player_name(seller) + "). The bank bids " +
                       fmt_money(bank) + ". Closes " + date_string(cd.y, cd.m, cd.d) + ".");
    return aid;
}
void Game::process_auctions() {
    std::vector<std::string> open;
    for (const auto& e : S("auctions").as_object()) if (str(e.second, "Status") == "Open") open.push_back(e.first);
    for (const std::string& aid : open) {
        const Value& a = at(S("auctions"), aid);
        bool all = true;
        for (const std::string& q : player_ids()) {
            if (!(active_player_q(q) && q != str(a, "Seller") && !rights_held_q(q, str(a, "Airport")))) continue;
            bool responded = false;
            for (const Value& x : at(a, "Passed").as_array()) if (x.as_string() == q) responded = true;
            for (const Value& b : at(a, "Bids").as_array()) if (b.as_array()[0].as_string() == q) responded = true;
            if (!responded) { all = false; break; }
        }
        if ((double)(cur_day() + 1) >= num(a, "Closes") || all) resolve_auction(aid);
    }
}
void Game::resolve_auction(const std::string& aid) {
    Date date = cur_date();
    Array bids = at(at(S("auctions"), aid), "Bids").as_array();
    std::stable_sort(bids.begin(), bids.end(), [](const Value& x, const Value& y) {
        double ax = x.as_array()[1].as_double(), ay = y.as_array()[1].as_double();
        if (ax != ay) return ax > ay;
        return x.as_array()[2].as_double() < y.as_array()[2].as_double();
    });
    const double bank = num(at(S("auctions"), aid), "BankBid");
    const std::string seller = str(at(S("auctions"), aid), "Seller"), code = str(at(S("auctions"), aid), "Airport");
    const Value* winner = nullptr;
    std::vector<std::string> elig = eligible_bidders(aid);
    for (const Value& b : bids) {
        const std::string& who = b.as_array()[0].as_string();
        double amt = b.as_array()[1].as_double();
        if (!winner && amt > bank && std::find(elig.begin(), elig.end(), who) != elig.end() && num(at(S("players"), who), "Cash") >= amt) winner = &b;
    }
    at(at(S("auctions"), aid), "Status") = Value("Closed");
    bool act = active_player_q(seller);
    if (!winner) {
        if (act) adjust_cash(seller, bank, "SlotSale", "Bank bought slot at " + code);
        log_message("ALL", "Auction " + aid + " closed: no bid beat the bank, the slot at " + code + " is free again" +
                           (act ? " and " + player_name(seller) + " receives " + fmt_money(bank) : std::string()) + ".");
        return;
    }
    const std::string who = winner->as_array()[0].as_string();
    const Value amount = winner->as_array()[1];
    adjust_cash(who, -amount.as_double(), "SlotPurchase", "Won auction " + aid + " at " + code);
    if (act) adjust_cash(seller, amount.as_double(), "SlotSale", "Sold slot at " + code + " in " + aid);
    Date eff = date;
    const Value& imm = cfg("Auction", "ImmediateTransfer");
    if (!(imm.type() == Value::Bool && imm.as_bool())) { int y = date.y, m = date.m; add_months(y, m, rights_delay_months(date)); eff = Date{y, m, 1}; }
    grant_rights(who, code, amount, date, eff);
    log_message("ALL", "Auction " + aid + ": " + player_name(who) + " wins the slot at " + airport_label(code) + " for " + fmt_money(amount.as_double()) +
                       "; usable from " + date_string(eff.y, eff.m, eff.d) + ".");
}
void Game::check_bankruptcies() {
    int64_t day = cur_day();
    int64_t grace = grace_months();      // federation stage F0: the bank seam
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        Value& pl = at(S("players"), p);
        if (num(pl, "Cash") >= 0) {
            if (has(pl, "RedDeadline")) {
                pl.as_object().erase("RedDeadline");
                pl.as_object().erase("RedSince");
                log_message(p, player_name(p) + " is back above zero (cash " + fmt_money(num(pl, "Cash")) + "); the bankruptcy warning is over.");
            }
            continue;
        }
        if (grace <= 0) { declare_bankrupt(p); continue; }
        if (!has(pl, "RedDeadline")) {
            Date d = civil_from_days(day);
            int y = d.y, m = d.m;
            add_months(y, m, (int)grace);
            int64_t deadline = days_from_civil(Date{y, m, std::min(d.d, days_in_month(y, m))});
            put(pl, "RedSince", Value(day));
            put(pl, "RedDeadline", Value(deadline));
            Date dd = civil_from_days(deadline);
            log_message("ALL", "WARNING: " + player_name(p) + "'s cash is below zero (" + fmt_money(num(pl, "Cash")) +
                               "). It is bankrupt only if cash stays below zero until the end of " + date_string(dd.y, dd.m, dd.d) + "; if " + player_name(p) +
                               " is back above zero at the end of any day, the warning is over with no penalty. "
                               "Until then it can order no aircraft and buy no landing rights.");
        } else if (day >= inum(pl, "RedDeadline")) declare_bankrupt(p);
    }
}
// what a bankrupt or closed airline loses: aircraft (noted as `how`; with Used aircraft on the bank offers them), orders, routes,
// queued actions, bids in open auctions and landing rights
void Game::leave_game(const std::string& p, const char* how) {
    Value& pl = at(S("players"), p);
    if (!has(pl, "GoneAircraft")) put(pl, "GoneAircraft", Value(Object()));
    Object keep_ac, keep_or, keep_rt, keep_lr;
    for (const auto& e : S("aircraft").as_object()) {
        if (str(e.second, "Owner") == p) {
            Object g; g["Type"] = Value(str(e.second, "Type")); g["How"] = Value(how); g["Date"] = date_value(cur_date());
            at(at(S("players"), p), "GoneAircraft").as_object()[e.first] = Value(std::move(g));
            list_sold(e.second, aircraft_sale_value(e.second), "seized");
        } else keep_ac[e.first] = e.second;
    }
    S("aircraft") = Value(std::move(keep_ac));
    for (const auto& e : S("orders").as_object()) if (str(e.second, "Player") != p) keep_or[e.first] = e.second;
    S("orders") = Value(std::move(keep_or));
    for (const auto& e : S("routes").as_object()) if (str(e.second, "Owner") != p) keep_rt[e.first] = e.second;
    S("routes") = Value(std::move(keep_rt));
    Array keep_q;
    for (const Value& q : S("queue").as_array()) if (str(q, "Player") != p) keep_q.push_back(q);
    S("queue") = Value(std::move(keep_q));
    for (auto& e : S("auctions").as_object())
        if (str(e.second, "Status") == "Open") {
            Array bids;
            for (const Value& b : at(e.second, "Bids").as_array()) if (b.as_array()[0].as_string() != p) bids.push_back(b);
            at(e.second, "Bids") = Value(std::move(bids));
        }
    for (const auto& e : S("rights").as_object()) if (str(e.second, "Player") != p) keep_lr[e.first] = e.second;
    S("rights") = Value(std::move(keep_lr));
}
void Game::declare_bankrupt(const std::string& p) {
    std::vector<std::pair<std::string, double>> rights;
    for (const Value* r : rights_of(p)) rights.emplace_back(str(*r, "Airport"), num(*r, "Price"));
    put(at(S("players"), p), "Bankrupt", Value(true));
    leave_game(p, "seized (bankruptcy)");
    log_message("ALL", player_name(p) + " is BANKRUPT (cash " + fmt_money(num(at(S("players"), p), "Cash")) +
                       "). Its aircraft revert to the bank and its landing slots " + (auctions_on_q() ? "go to auction" : "are free again") + ".");
    free_slots_of_failed(p, rights);
}

// ---------- auctions.py (build 89, to-do 473): closing an airline that has stopped ----------
bool Game::stopped_q(const std::string& p, int mi) const {
    if (!aircraft_of(p).empty() || !orders_of(p).empty() || !queued_actions(p, "BuyAircraft").empty() || !queued_actions(p, "BuyUsed").empty()) return false;
    int n = close_idle_months();
    std::map<int, const Value*> rows;
    for (const Value& h : S("history").as_array()) {
        int m = (int)inum(h, "Month");
        if (mi - 1 - n <= m && m <= mi - 1 && str(h, "Player") == p) rows[m] = &h;
    }
    for (int m = mi - 1 - n; m < mi; m++) if (!rows.count(m)) return false;
    for (int m = mi - n; m < mi; m++) if (truthy(get(*rows[m], "Fleet"))) return false;
    return num(*rows[mi - 1], "NetWorth") <= num(*rows[mi - 1 - n], "NetWorth") + 0.5;
}
void Game::check_stopped_airlines(int mi) {
    if (!close_idle_on_q()) return;
    int n = close_idle_months();
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p) || !stopped_q(p, mi)) continue;
        Value& pl = at(S("players"), p);
        if (str(pl, "Type") == "Computer") close_airline(p, n);
        else {
            const Value* told = get(pl, "StoppedTold");
            if (mi - (told ? told->as_double() : -1e6) >= 12) {
                put(pl, "StoppedTold", Value((int64_t)mi));
                log_message(p, player_name(p) + fmt(" has had no aircraft for %d months and its net worth has not grown: buy an aircraft (Fleet "
                                                    "page: new, or used from the bank) to start flying again.", n));
            }
        }
    }
}
void Game::close_airline(const std::string& p, int n) {
    std::vector<std::pair<std::string, double>> rights;
    for (const Value* r : rights_of(p)) rights.emplace_back(str(*r, "Airport"), num(*r, "Price"));
    double cash = num(at(S("players"), p), "Cash");
    put(at(S("players"), p), "Bankrupt", Value(true));
    put(at(S("players"), p), "Closed", date_value(cur_date()));
    leave_game(p, "closed");
    if (cash > 0) adjust_cash(p, -cash, "PaidOut", "Cash paid out to its owners when the airline closed");
    log_message("ALL", player_name(p) + fmt(" is CLOSED: it has had no aircraft for %d months and its net worth has not grown. Its owners "
                                            "take its cash (", n) + fmt_money(std::max(0.0, cash)) + ") and its landing slots " + (auctions_on_q() ? "go to auction" : "are free again") + ".");
    free_slots_of_failed(p, rights);
}
std::string Game::gone_word(const std::string& p) const {
    const Value* pl = get(S("players"), p);
    if (!pl) return "";
    return truthy(get(*pl, "Closed")) ? "closed" : truthy(get(*pl, "Bankrupt")) ? "bankrupt" : "";
}

// fleetcheck.check_day: at the end of the day every airline over the fleet limit is warned and one aircraft per month, the
// weakest, is sold. The diagnosis zip Python saves at each warning is not written here: its name is noted as Python notes it.
void Game::fleet_check_day() {
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        int64_t lim = max_fleet(p);
        std::set<std::string> leaving;
        for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p))
            if (const Value* pd = get(*a, "Pending")) if (pd->type() == Value::Arr)
                for (const Value& x : pd->as_array()) if (gets(x, "Action") == "SellAircraft") { leaving.insert(str(*a, "Id")); break; }
        int64_t n = (int64_t)const_cast<const Game*>(this)->aircraft_of(p).size() - (int64_t)leaving.size();
        auto st = [&]() -> Value& { return at(at(S("players"), p), "FleetCheck"); };
        bool have = truthy(get(at(S("players"), p), "FleetCheck"));
        if (n <= lim) {
            if (have) {
                int64_t sold = 0; if (const Value* s = get(st(), "Sold")) sold = s->as_int();
                at(S("players"), p).as_object().erase("FleetCheck");
                log_message(p, lim < 1000000000 ? "Fleet check: " + player_name(p) + " is back at the fleet limit of " + std::to_string(lim) + " aircraft (" + std::to_string(sold) +
                               " sold by the fleet check)." : "Fleet check: the game has no fleet limit now (" + std::to_string(sold) + " sold by the fleet check).");
            }
            continue;
        }
        if (!has(at(S("players"), p), "FleetCheck") || at(at(S("players"), p), "FleetCheck").is_null()) {
            Object o; o["High"] = Value(0); o["Since"] = date_value(cur_date()); o["Zips"] = Value(Array()); o["Sold"] = Value(0); o["SoldMonth"] = Value();
            at(S("players"), p).as_object()["FleetCheck"] = Value(std::move(o));
        }
        if (n > inum(st(), "High")) {
            st().as_object()["High"] = Value(n);
            Date d = cur_date();
            std::string name = fmt("FleetCheck_%04d_%02d_%02d_", d.y, d.m, d.d) + p + ".zip";
            Array zips;
            if (const Value* z = get(st(), "Zips")) if (z->type() == Value::Arr) { const Array& za = z->as_array(); for (size_t i = za.size() > 4 ? za.size() - 4 : 0; i < za.size(); i++) zips.push_back(za[i]); }
            zips.push_back(Value(name));
            st().as_object()["Zips"] = Value(std::move(zips));
            noted_zips.push_back(Value(Array{Value(p), Value(name), Value((int64_t)n), Value((int64_t)lim)}));      // for the Python game to write (step 6)
            log_message(p, "Fleet check: " + player_name(p) + " owns " + std::to_string(n) + " aircraft, more than the fleet limit of " + std::to_string(lim) + ". The game goes on. " +
                           "A diagnosis is saved as saves/" + name + ": please send it to Claude, so the cause can be found. " +
                           "One aircraft per month, the weakest, is sold until the fleet is back at the limit.");
        }
        int mi = cur_month_index();
        const Value* sm = get(st(), "SoldMonth");
        if (!(sm && sm->is_number() && sm->as_int() == mi)) {
            // fleetcheck.ranking and sell_weakest
            std::map<std::string, std::pair<double, double>> last = month_aircraft(p, mi - 1, true);
            std::set<std::string> skip = trim_busy(p);
            for (const std::string& x : leaving) skip.insert(x);
            std::vector<std::tuple<bool, double, std::string, double>> rows;
            for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) {
                const std::string id = str(*a, "Id");
                if (skip.count(id)) continue;
                auto it = last.find(id);
                rows.emplace_back(month_index(date_of(at(*a, "Purchased"))) >= mi, it == last.end() ? 0.0 : it->second.second, id, it == last.end() ? 0.0 : it->second.first);
            }
            std::sort(rows.begin(), rows.end());
            if (!rows.empty()) {
                const std::string aid = std::get<2>(rows[0]); double prof = std::get<1>(rows[0]), dep = std::get<3>(rows[0]);
                const std::string typ = str(at(S("aircraft"), aid), "Type");
                double sv = aircraft_sale_value(at(S("aircraft"), aid));
                std::string res = sell_aircraft(p, aid);
                std::string text = "sell " + typ + " " + aid + " (about " + fmt_money(sv) + "; last month " + fmt_money(prof) + (dep != 0.0 ? ", connecting passengers counted" : ", flew nothing") + ")";
                std::string why = "the airline owns " + std::to_string(n) + " aircraft, more than the fleet limit of " + std::to_string(lim) +
                                  ": the fleet check sells the weakest aircraft, one a month, until the fleet is back at the limit";
                bool q = res.rfind("Queued", 0) == 0;
                std::string did = log_decision(p, "Fleet check", "act", Value(aid), text, q ? "queued" : "not done: " + res, why);
                if (q) {
                    log_message(p, "Fleet check: " + player_name(p) + " owns " + std::to_string(n) + " aircraft (limit " + std::to_string(lim) + "): " + text + ".", &did);
                    st().as_object()["SoldMonth"] = Value(mi);
                    const Value* s = get(st(), "Sold");
                    st().as_object()["Sold"] = Value((s ? s->as_int() : 0) + 1);
                }
            }
        }
    }
}

// ---------- the month's turn ----------
double Game::net_worth(const std::string& p) {
    const Value& pl = at(S("players"), p);
    double ac = 0.0, orders = 0.0, rights = 0.0;
    for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) ac = ac + aircraft_sale_value(*a);
    for (const Value* o : orders_of(p)) orders = orders + order_cancel_value(str(*o, "Id"));
    double frac = bank_seam_->rights_share(*this);      // federation stage F0: the bank seam
    for (const Value* r : rights_of(p)) rights = rights + frac * getd(*r, "Price", 0.0);
    return num(pl, "Cash") - tax_owed(p) + ac + orders + rights;
}

void Game::record_history(int mi) {
    Array& hist = S("history").as_array();
    int y, m; month_from_index(mi, y, m);
    Array rows;
    for (const std::string& p : player_ids()) {
        Summary s = month_totals(p, mi);
        Object r;
        r["Month"] = Value(mi); r["Date"] = Value(Array{Value(y), Value(m)}); r["Player"] = Value(p); r["Cash"] = at(at(S("players"), p), "Cash");
        r["NetWorth"] = Value(net_worth(p)); r["Fleet"] = Value((int64_t)const_cast<const Game*>(this)->aircraft_of(p).size());
        r["Routes"] = Value((int64_t)routes_of(p).size()); r["Airports"] = Value((int64_t)held_airports(p).size());
        r["Revenue"] = Value(s.revenue); r["Cost"] = Value(s.cost); r["Profit"] = Value(s.revenue - s.cost); r["LoadFactor"] = Value(s.load_factor);
        rows.push_back(Value(std::move(r)));
    }
    for (Value& r : rows) hist.push_back(std::move(r));
    oa_close_month(mi);
}

void Game::charge_fixed_costs(int mi) {
    double f = cfgd("Aircraft", "MonthlyFixedCostFraction");
    int yr = cur_date().y;
    std::vector<std::string> ids;
    for (const auto& e : S("aircraft").as_object()) ids.push_back(e.first);
    for (const std::string& aid : ids) {
        const Value& a = at(S("aircraft"), aid);
        const std::string owner = str(a, "Owner");
        if (!active_player_q(owner)) continue;
        double cost = py_round(f * aircraft_price(str(a, "Type"), yr), 2);
        add_cash(owner, -cost);
        std::vector<double> v(16, 0.0);
        v[10] = cost;
        add_stat(mi, owner, "FIXED", aid, "-", "-", v);
        depreciate(mi, at(S("aircraft"), aid));
    }
}

static bool history_has(const Value& history, int mi) {
    const Array& h = history.as_array();
    for (size_t i = h.size(); i-- > 0;) if (inum(h[i], "Month") == mi) return true;
    return false;
}

void Game::month_start(bool first) {
    Date date = cur_date();
    int mi = cur_month_index();
    if (!first) {
        if (!history_has(S("history"), mi - 1)) record_history(mi - 1);
        analysis_record(mi - 1);
    }
    if (empty_seats_memory() == 1) { index_.free_seats.clear(); est_epoch_++; }   // to-do 457
    Object& eco = S("economy").as_object();
    eco["Activity"] = *eco.find("ActivityThisMonth");
    eco["ActivityThisMonth"] = Value(Object());
    if (Value* dm = eco.find("Demand")) {                              // prune_demand
        std::vector<std::string> old;
        for (const auto& e : dm->as_object()) if (std::stoi(e.first) <= mi - 13) old.push_back(e.first);
        for (const std::string& k : old) dm->as_object().erase(k);
    }
    if (Value* lfv = eco.find("LastFlown")) {                          // prune_last_flown
        int64_t today = days_from_civil(date);
        int64_t keep = (int64_t)getd(cfg("Demand"), "WaitingDays", 7);
        Object out;
        for (const auto& e : lfv->as_object()) {
            Object row;
            for (const auto& o : e.second.as_object()) if (today - o.second.as_int() < keep) row[o.first] = o.second;
            if (!row.empty()) out[e.first] = Value(std::move(row));
        }
        *lfv = Value(std::move(out));
    }
    if (!first) step_business_cycle();
    market_cache_.clear(); market_fast_.clear();
    // memory (build 82): these keep answers by year and month; an earlier month's are not asked again, and a long game
    // otherwise holds them all (they are worked out again exactly if they are)
    oa_pairs_.clear(); oa_plain_.clear();
    if (cur_date().m == 1) { oa_cost_.clear(); oa_real_cost_.clear(); }
    for (auto& e : S("players").as_object()) put(e.second, "BoughtThisMonth", Value(false));       // new_month_rights
    if (!first) {
        tax_month_end(mi - 1);
        deliver_orders(mi);
        charge_fixed_costs(mi);
        note_idle_cash();
        expire_used(mi);                 // build 89 (to-do 472): used aircraft offered too long are scrapped
        check_stopped_airlines(mi);      // build 89 (to-do 473): an airline that has stopped is closed
    }
    auto_timetables();
    run_scheduled_optimization(mi);
    if ((date.m == 1 || date.m == 7) && !first) auto_layout_studies();
    if (date.m == 1 && !first)
        log_message("ALL", fmt("New year %d: prices of aircraft and landing rights adjusted for inflation (", date.y) +
                           fmt_pct(price_level(date.y) / price_level(date.y - 1) - 1) + ").");
    if (date.m == 1 && !first) {
        if (fuel_history_q()) {                 // build 79 (to-do 458)
            double f0 = fuel_price(date.y - 1), f1 = fuel_price(date.y);
            if (f0 != 0.0 && f1 != 0.0) {
                char b[64];
                if (f1 < 1) snprintf(b, sizeof b, "%.0f cents", 100 * f1); else snprintf(b, sizeof b, "$%.2f", f1);
                log_message("ALL", fmt("New year %d: fuel now costs ", date.y) + b + " per gallon, " + fmt_pct(std::fabs(f1 / f0 - 1)) + " " +
                            (f1 >= f0 ? "more" : "less") + " than last year; flying costs " +
                            (f1 > f0 * 1.005 ? "rise with it" : (f1 < f0 * 0.995 ? "fall with it" : "hold")) + ".");
            }
        }
        if (labor_history_q()) {                // build 80 (to-do 460)
            double l0 = labor_level(date.y - 1), l1 = labor_level(date.y);
            double pc = price_level(date.y) / price_level(date.y - 1) - 1;
            log_message("ALL", fmt("New year %d: airline pay is ", date.y) + fmt_pct(std::fabs(l1 / l0 - 1)) + " " + (l1 >= l0 ? "higher" : "lower") +
                        " than last year, while prices " + (pc >= 0 ? "rose" : "fell") + " " + fmt_pct(std::fabs(pc)) +
                        "; crew and maintenance costs follow it.");
        }
    }
    log_message("ALL", date_string(date.y, date.m) + ": landing rights may be bought (one airport per airline this month).");
}

void Game::end_game() {
    put(S("clock"), "GameOver", Value(true));
    int last = month_index(date_of(cfg("EndDate")));
    if (!history_has(S("history"), last)) record_history(last);
    analysis_record(last);
    std::vector<std::string> ranking;
    for (const std::string& p : player_ids()) { const std::string& t = str(at(S("players"), p), "Type"); if (t == "Human" || t == "Computer") ranking.push_back(p); }
    std::vector<std::pair<double, std::string>> keyed;
    for (const std::string& p : ranking) keyed.emplace_back(-net_worth(p), p);
    std::stable_sort(keyed.begin(), keyed.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    std::vector<std::string> parts;
    for (const auto& e : keyed)
        parts.push_back(player_name(e.second) + " " + fmt_money(net_worth(e.second)) + (truthy(get(at(S("players"), e.second), "Bankrupt")) ? " (" + gone_word(e.second) + ")" : std::string()));
    Date ed = date_of(cfg("EndDate"));
    log_message("ALL", "GAME OVER on " + date_string(ed.y, ed.m, ed.d) + ". Final net worth: " + join(parts, "; ") + ".");
}

// ---------- coverage.py, policyfleet._month_feed, analysis.py ----------
void Game::people_served(const std::string& p, double& people, double& share) const {
    std::set<std::string> flown, served;
    for (const Value* a : aircraft_of(p)) if (!str(*a, "Route").empty()) flown.insert(str(*a, "Route"));
    for (const Value* r : routes_of(p))
        if (flown.count(str(*r, "Id")) && str(*r, "Type") == "Periodic" && !truthy(get(*r, "Reposition")))
            for (const Value& c : at(*r, "Airports").as_array()) served.insert(c.as_string());
    int yr = cur_date().y;
    double t = (double)yr;
    std::set<std::string> base;
    for (const std::string& c : airport_order_) if (airport_open_q(c, yr)) base.insert(c);
    double pop = 0.0, bpop = 0.0, inside = 0.0;
    for (const std::string& c : served) pop = pop + city_population(c, t);
    for (const std::string& c : base) bpop = bpop + city_population(c, t);
    for (const std::string& c : served) if (base.count(c)) inside = inside + city_population(c, t);
    people = pop;
    share = bpop > 0 ? inside / bpop : 0.0;
}

static std::vector<std::string> split_bar(const std::string& k) {
    std::vector<std::string> out; size_t a = 0;
    for (;;) { size_t b = k.find('|', a); if (b == std::string::npos) { out.push_back(k.substr(a)); break; } out.push_back(k.substr(a, b - a)); a = b + 1; }
    return out;
}

OMap<double> Game::month_feed(const std::string& p, int mi) {
    OMap<double> out;
    const Value* dm = get(S("economy"), "Demand");
    const Value* rows = dm ? get(*dm, std::to_string(mi)) : nullptr;
    if (!rows) return out;
    struct Conn { std::string rid, frm, hub, dest; const Array* row; };
    std::vector<Conn> conn;
    std::map<std::pair<std::string, std::string>, V3> turned, flown;
    for (const auto& e : rows->as_object()) {
        std::vector<std::string> s = split_bar(e.first);
        if (s[0] != p) continue;
        const Array& row = e.second.as_array();
        if (s[4].empty()) {
            auto it = turned.emplace(std::make_pair(s[2], s[3]), ZERO3).first;
            for (int c = 0; c < 3; c++) it->second[c] += row[6 + c].as_double();
        } else if (s[4].rfind("C:", 0) == 0) conn.push_back(Conn{s[1], s[2], s[4].substr(2), s[3], &row});
    }
    for (const Conn& x : conn) {
        auto it = flown.emplace(std::make_pair(x.hub, x.dest), ZERO3).first;
        for (int c = 0; c < 3; c++) it->second[c] += (*x.row)[3 + c].as_double();
    }
    for (const Conn& x : conn) {
        double d1 = distance(x.frm, x.hub), d2 = distance(x.hub, x.dest);
        if (d1 + d2 <= 0) continue;
        V3 price = connection_price(p, x.frm, x.dest);
        auto ti = turned.find({x.hub, x.dest});
        V3 cut = ti == turned.end() ? ZERO3 : ti->second;
        V3 f = flown[{x.hub, x.dest}];
        double v = 0.0;
        for (int c = 0; c < 3; c++) {
            double unsold = f[c] > 0 ? 1.0 - std::min(f[c], cut[c]) / f[c] : 0.0;
            v += (*x.row)[3 + c].as_double() * unsold * price[c];
        }
        double cur = out.has(x.rid) ? *out.find(x.rid) : 0.0;
        out[x.rid] = cur + v * d2 / (d1 + d2);
    }
    return out;
}

static std::vector<std::string> words(const std::string& s) {
    std::vector<std::string> out; size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        size_t j = i;
        while (j < n && !isspace((unsigned char)s[j])) j++;
        if (j > i) out.push_back(s.substr(i, j - i));
        i = j;
    }
    return out;
}
static void bump(Object& o, const std::string& k) { const Value* v = o.find(k); o[k] = Value((int64_t)((v ? v->as_int() : 0) + 1)); }

void Game::analysis_record(int mi) {
    Value& rec = S("analysis");
    if (rec.type() != Value::Obj || !has(rec, "On")) {
        Object b; b["On"] = Value(true); b["Since"] = Value(); b["Months"] = Value(Object()); b["Policies"] = Value(Object()); b["Seconds"] = Value(0.0);
        rec = Value(std::move(b));
    }
    if (has(at(rec, "Months"), std::to_string(mi))) return;
    if (!truthy(get(rec, "On"))) return;
    if (at(rec, "Since").is_null()) at(rec, "Since") = Value(mi);
    std::vector<const Value*> ledger;
    { const Array& l = S("ledger").as_array();
      for (size_t i = l.size(); i-- > 0;) { int m = month_index(date_of(at(l[i], "Date"))); if (m < mi) break; if (m == mi) ledger.push_back(&l[i]); }
      std::reverse(ledger.begin(), ledger.end()); }
    Object month;
    const Value* stats = get(S("stats"), std::to_string(mi));
    for (const std::string& p : player_ids()) {
        if (!active_player_q(p)) continue;
        const Value& pl = at(S("players"), p);
        Summary tot = month_totals(p, mi);
        Object out;
        out["Cash"] = Value(py_round_int(num(pl, "Cash"))); out["NetWorth"] = Value(py_round_int(net_worth(p)));
        out["Revenue"] = Value(py_round_int(tot.revenue)); out["Cost"] = Value(py_round_int(tot.cost)); out["Profit"] = Value(py_round_int(tot.profit));
        out["Passengers"] = Value(tot.passengers); out["LoadFactor"] = Value(py_round(tot.load_factor, 4));
        out["Airports"] = Value((int64_t)held_airports(p).size());
        double people, share; people_served(p, people, share);
        out["People"] = Value(py_round_int(people)); out["PeopleShare"] = Value(py_round(share, 4));
        std::vector<const Value*> mine = const_cast<const Game*>(this)->aircraft_of(p);
        Object fleet, orders, ordered, sold, delivered;
        for (const Value* a : mine) bump(fleet, str(*a, "Type"));
        for (const auto& e : S("orders").as_object()) if (str(e.second, "Player") == p) bump(orders, str(e.second, "Type"));
        out["Fleet"] = Value(std::move(fleet)); out["OnOrder"] = Value(std::move(orders));
        Array rights; double rcost = 0.0;
        for (const Value* e : ledger) {
            if (str(*e, "Player") != p) continue;
            std::vector<std::string> w = words(str(*e, "Detail"));
            const std::string& cat = str(*e, "Category");
            if (cat == "AircraftPurchase" && w.size() > 1) bump(ordered, w[1]);
            else if (cat == "AircraftSale" && w.size() > 1) bump(sold, w[1]);
            else if (cat == "LandingRights" || cat == "SlotPurchase") { rights.push_back(Value(w.back())); rcost += -num(*e, "Amount"); }
        }
        for (const Value* a : mine) if (truthy(get(*a, "Purchased")) && month_index(date_of(at(*a, "Purchased"))) == mi) bump(delivered, str(*a, "Type"));
        out["Ordered"] = Value(std::move(ordered)); out["Sold"] = Value(std::move(sold)); out["Delivered"] = Value(std::move(delivered));
        out["Rights"] = Value(std::move(rights)); out["RightsCost"] = Value(py_round_int(rcost));
        // each type's and each route's month, from the stats (fixed costs are the "FIXED" rows: types only)
        struct TypeRow { int64_t dep = 0, pax = 0; double rev = 0.0, cost = 0.0, profit = 0.0; std::set<std::string> flew; };
        struct RouteRow { int64_t dep = 0, pax = 0; double rev = 0.0, cost = 0.0, profit = 0.0; };
        OMap<TypeRow> types; std::map<std::string, RouteRow> routes;
        if (stats)
            for (const auto& e : stats->as_object()) {
                std::vector<std::string> pk = split_bar(e.first);
                if (pk[0] != p || pk[1] == "*") continue;
                Summary sm = vector_summary(&e.second);
                std::string t = "?";
                if (const Value* a = get(S("aircraft"), pk[2])) t = str(*a, "Type");
                else if (const Value* g = get(pl, "GoneAircraft")) if (const Value* x = get(*g, pk[2])) t = str(*x, "Type");
                TypeRow& x = types[t];
                x.dep += sm.departures; x.pax += sm.passengers; x.rev += sm.revenue; x.cost += sm.cost; x.profit += sm.profit;
                if (sm.departures > 0) x.flew.insert(pk[2]);
                if (pk[1] == "FIXED") continue;
                RouteRow& yrow = routes[pk[1]];
                yrow.dep += sm.departures; yrow.pax += sm.passengers; yrow.rev += sm.revenue; yrow.cost += sm.cost; yrow.profit += sm.profit;
            }
        Object tys;
        for (const auto& e : types)
            tys[e.first] = Value(Array{Value((int64_t)e.second.flew.size()), Value(e.second.dep), Value(e.second.pax), Value(py_round_int(e.second.rev)),
                                       Value(py_round_int(e.second.cost)), Value(py_round_int(e.second.profit))});
        out["Types"] = Value(std::move(tys));
        OMap<double> feed = month_feed(p, mi);
        std::map<std::string, Object> on;
        for (const Value* a : mine) if (!str(*a, "Route").empty()) bump(on[str(*a, "Route")], str(*a, "Type"));
        std::set<std::string> rids;
        for (const auto& e : routes) rids.insert(e.first);
        for (const auto& e : on) rids.insert(e.first);
        Object rr;
        for (const std::string& rid : rids) {
            const Value* r = get(S("routes"), rid);
            RouteRow y = routes.count(rid) ? routes[rid] : RouteRow();
            Value name, airports, miles;
            if (r) {
                std::set<std::pair<std::string, std::string>> seen; double tot = 0.0;
                for (const auto& pr : route_leg_pairs(*r)) {
                    std::pair<std::string, std::string> k = pr.first < pr.second ? pr : std::make_pair(pr.second, pr.first);
                    if (seen.insert(k).second) tot += distance(pr.first, pr.second);
                }
                name = at(*r, "Name"); airports = at(*r, "Airports"); miles = Value(py_round_int(tot));
            } else {
                const Value* cl = get(rec, "Closed");
                const Value* c = cl ? get(*cl, rid) : nullptr;
                name = Value((c ? str(*c, "Name") : rid) + " (closed)"); airports = c ? at(*c, "Airports") : Value(Array()); miles = c ? at(*c, "Miles") : Value(0);
            }
            Object o;
            o["Name"] = name; o["Airports"] = airports; o["Miles"] = miles; o["Aircraft"] = Value(on.count(rid) ? on[rid] : Object());
            o["Departures"] = Value(y.dep); o["Passengers"] = Value(y.pax); o["Revenue"] = Value(py_round_int(y.rev)); o["Cost"] = Value(py_round_int(y.cost));
            o["Profit"] = Value(py_round_int(y.profit)); o["Feed"] = Value(py_round_int(feed.has(rid) ? *feed.find(rid) : 0.0));
            rr[rid] = Value(std::move(o));
        }
        out["Routes"] = Value(std::move(rr));
        month[p] = Value(std::move(out));
        // the policy as written is kept when it changed: here every order is off and nothing changes it
        Object& pols = at(rec, "Policies").as_object();
        if (!pols.find(p)) pols[p] = Value(Array());
        Array& lst = pols.find(p)->as_array();
        auto pt = policy_text.find(p);
        if (lst.empty()) {
            if (pt == policy_text.end()) throw NotPorted("the first analysis record of an airline (its policy as text; play's --policy-text)");
            lst.push_back(Value(Array{Value(mi), Value(pt->second)}));
        } else if (pt != policy_text.end() && lst.back().as_array()[1].as_string() != pt->second) {
            lst.push_back(Value(Array{Value(mi), Value(pt->second)}));      // changed on a page since (the switch hands the text over)
        }
    }
    at(rec, "Months").as_object()[std::to_string(mi)] = Value(std::move(month));
    put(rec, "Closed", Value(Object()));
    if (!has(rec, "Seconds")) put(rec, "Seconds", Value(0.0));
}

// ---------- loading a saved game (saveload.load_game) ----------
void Game::refuse_unported() const {
    const Value& c = config();
    if (gets(c, "GameType", "Classic") != "Classic") throw NotPorted("a " + gets(c, "GameType") + " game");
    if (gets(c, "PassengersBy") == "flow") {
        if (truthy(get(c, "FlowSecondChoices"))) throw NotPorted("Flow mode with every second choice (FlowSecondChoices)");
        if (gets(c, "FlowDecisions") == "split") throw NotPorted("Flow mode with decisions as the weekly split");
    }
    if (truthy(get(c, "Debug"))) throw NotPorted("the Debug switch");
    // federation stage F0: the engine has the classic stand-ins only (a game saved without the setting plays classic)
    if (const Value* f = get(c, "Federation")) if (f->type() == Value::Obj) {
        if (gets(*f, "Airports", "classic") != "classic") throw NotPorted("airports other than classic behind the airport seam (" + gets(*f, "Airports") + ")");
        if (gets(*f, "Bank", "classic") != "classic") throw NotPorted("a bank other than classic behind the bank seam (" + gets(*f, "Bank") + ")");
    }
    if (const Value* t = get(S("economy"), "Tracking")) if (t->type() == Value::Obj) throw NotPorted("flight and traveller traces");
    for (const auto& e : S("players").as_object()) {
        const Value& pl = e.second;
        if (truthy(get(pl, "Territory"))) throw NotPorted("an airline with a territory");
    }
    const_cast<Game*>(this)->checked_ = true;
}

void Game::after_state(bool refuse, bool keep_memory) {
    est_epoch_++; if (!keep_memory) { warm_.clear(); flow_last_[0].clear(); flow_last_[1].clear(); }
    // keep_memory: the same game back from Python's pages; what the engine remembers between days stays, as Python's own
    // memory does when a page changes the game (the route index rebuilds itself when routes or aircraft changed)
    if (!keep_memory) {
        invalidate_route_index();
        market_cache_.clear(); market_fast_.clear(); cycle_cache_.clear(); bid_cache_ = {}; net_cache_ = {}; oa_years_.clear(); oa_pairs_.clear(); oa_plain_.clear(); oa_cost_.clear(); oa_real_cost_.clear();
    }
    Value& c = S("config");
    const Value* mp = get(c, "Map");
    if (!mp || mp->type() != Value::Obj) { Object m; m["CircleSize"] = Value(1.0); put(c, "Map", Value(std::move(m))); }
    apply_world();
    apply_catalogue();
    policy_changed();
    if (refuse) refuse_unported();
}

void Game::load_game(const std::string& dir, const std::string& base, bool refuse) {
    load_state(dir, base);
    loaded_base_ = base;
    after_state(refuse);
    Date d = cur_date();
    log_message("ALL", "Game " + base + " loaded (" + date_string(d.y, d.m, d.d) + ").");
}

// step 6: a game handed over in memory by the Python game (the sixteen parts in one object); nothing is logged
// some parts of the same game back from Python (the ones its pages took); what the engine remembers between days stays
void Game::put_parts(Value parts, bool refuse) {
    for (auto& e : parts.as_object()) {
        auto it = parts_.find(std::string(e.first));
        if (it == parts_.end()) throw std::runtime_error("no part " + std::string(e.first));
        it->second = std::move(e.second);
    }
    part_owner_ = nullptr; conn_cfg_have_ = false; hot_have_ = false;
    after_state(refuse, true);
}
void Game::adopt_state(Value parts, bool refuse, bool keep_memory) {
    parts_.clear(); part_owner_ = nullptr; conn_cfg_have_ = false; hot_have_ = false;
    Object& o = parts.as_object();
    for (const char* p : STATE_PARTS) {
        Value* v = o.find(p);
        if (!v) { if (std::string(p) == "orders" || std::string(p) == "analysis") { parts_[p] = Value(Object()); continue; } throw std::runtime_error(std::string("no part ") + p); }
        parts_[p] = std::move(*v);
    }
    after_state(refuse, keep_memory);
}

// ---------- the day's fingerprint (tools/day_digest.py) ----------
namespace {
struct Sha256 {
    uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    static uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
    void block(const unsigned char* p) {
        static const uint32_t K[64] = {
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
            0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
            0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
            0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
        uint32_t w[64];
        for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4 * i] << 24 | (uint32_t)p[4 * i + 1] << 16 | (uint32_t)p[4 * i + 2] << 8 | p[4 * i + 3];
        for (int i = 16; i < 64; i++) {
            uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3), s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (int i = 0; i < 64; i++) {
            uint32_t t1 = hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
            uint32_t t2 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
            hh = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    std::string hex(const std::string& s) {
        size_t n = s.size(), i = 0;
        for (; i + 64 <= n; i += 64) block((const unsigned char*)s.data() + i);
        unsigned char tail[128] = {0};
        size_t r = n - i;
        memcpy(tail, s.data() + i, r);
        tail[r] = 0x80;
        size_t len = r + 9 <= 64 ? 64 : 128;
        uint64_t bits = (uint64_t)n * 8;
        for (int k = 0; k < 8; k++) tail[len - 1 - k] = (unsigned char)(bits >> (8 * k));
        block(tail);
        if (len == 128) block(tail + 64);
        char out[65];
        for (int k = 0; k < 8; k++) snprintf(out + 8 * k, 9, "%08x", h[k]);
        return std::string(out, 64);
    }
};
}  // namespace

std::string Game::part_text(const std::string& part) const {
    const Value& v = parts_.at(part);
    const char* drop = part == "clock" ? "MonthOpenedAt" : part == "analysis" ? "Seconds" : nullptr;
    if (!drop || v.type() != Value::Obj) return dump(v);
    // the object without the wall-clock field, written as dump writes an object
    std::string out = "{";
    bool firstk = true;
    for (const auto& e : v.as_object()) {
        if (e.first == drop) continue;
        if (!firstk) out += ",";
        firstk = false;
        dump_to(Value(e.first), out);
        out += ":";
        dump_to(e.second, out);
    }
    out += "}";
    return out;
}

std::string Game::digest_line() const {
    Date d = cur_date();
    std::string row = fmt("%04d-%02d-%02d cash=", d.y, d.m, d.d);
    bool firstp = true;
    for (const auto& e : S("players").as_object()) {
        if (!firstp) row += "|";
        firstp = false;
        const Value& c = at(e.second, "Cash");
        row += c.type() == Value::Float ? float_repr(c.as_double()) : std::to_string(c.as_int());
    }
    for (const char* part : STATE_PARTS) row += std::string(" ") + part + "=" + Sha256().hex(part_text(part)).substr(0, 16);
    return row;
}

bool Game::auctions_on_q() const {
    const Value* a = get(config(), "Auction");
    const Value* on = a ? get(*a, "On") : nullptr;
    return !(on && on->type() == Value::Bool && !on->as_bool());
}
// the landing slots of a bankrupt or closed airline: to auction, or (auctions off) free again at once
void Game::free_slots_of_failed(const std::string& p, const std::vector<std::pair<std::string, double>>& rights) {
    if (auctions_on_q()) { for (const auto& r : rights) open_auction("BANK", r.first, r.second); return; }
    if (rights.empty()) return;
    std::vector<std::string> codes;
    for (const auto& r : rights) codes.push_back(r.first);
    std::sort(codes.begin(), codes.end());
    log_message("ALL", player_name(p) + "'s landing slots are free again: " + join(codes, ", ") + ".");
}

}  // namespace asim

