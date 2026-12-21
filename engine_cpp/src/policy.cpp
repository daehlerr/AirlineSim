// AirlineSim C++ engine (to-do 452), step 4. policy.cpp: the airlines' standing orders (airlinesim/policy.py): the policy
// in force (settings, if blocks), the decision log, proposals, and the daily run after the day's flights and before the
// day's queued actions. The orders themselves are in policy_routes.cpp, policy_fleet.cpp and policy_rights.cpp.
// A played game keeps each policy as a complete record (players[p]["Policy"]); the text a player types is read by the
// Python pages, so only the lines of if branches are read here.
#include "policy.hpp"
#include <deque>
#include <regex>

namespace asim {
using namespace pol;

const char* const NO_PAIR = "no pair of its airports";

const Value& policy_tables() {
    static const Value T = parse(
#include "policy_tables.inc"
    );
    return T;
}
const Value& order_def(const std::string& key) {
    static std::map<std::string, const Value*> M;
    if (M.empty()) for (const Value& o : at(policy_tables(), "Orders").as_array()) M[str(o, "Key")] = &o;
    auto it = M.find(key);
    if (it == M.end()) throw std::runtime_error("KeyError: order " + key);
    return *it->second;
}
std::string pol_norm(const std::string& s) {
    std::string out;
    for (char c : s) if (!isspace((unsigned char)c) && c != '_' && c != '-') out += (char)tolower((unsigned char)c);
    return out;
}
static const std::vector<std::string>& order_list() {
    static std::vector<std::string> L;
    if (L.empty()) for (const Value& o : at(policy_tables(), "Orders").as_array()) L.push_back(str(o, "Key"));
    return L;
}
static const std::map<std::string, std::string>& order_keys() {
    static std::map<std::string, std::string> K;
    if (K.empty()) {
        for (const Value& o : at(policy_tables(), "Orders").as_array()) K[pol_norm(str(o, "Key"))] = str(o, "Key");
        for (const Value& o : at(policy_tables(), "Orders").as_array()) K[pol_norm(str(o, "Title"))] = str(o, "Key");
    }
    return K;
}
static bool has_rules(const std::string& key) { return truthy(get(order_def(key), "Rules")); }
static bool mode_q(const Value* v) {
    return v && v->type() == Value::Str && (v->as_string() == "off" || v->as_string() == "suggest" || v->as_string() == "act");
}
static Value default_settings(const std::string& key) {
    Object o;
    for (const Value& s : at(order_def(key), "Settings").as_array()) o[s.as_array()[0].as_string()] = s.as_array()[1];
    return Value(std::move(o));
}
static Value blank_policy(const std::string& name) {
    Object orders;
    for (const std::string& k : order_list()) {
        Object o; o["Mode"] = Value("off"); o["Settings"] = default_settings(k);
        orders[k] = Value(std::move(o));
    }
    for (const std::string& k : order_list()) if (has_rules(k)) put(*orders.find(k), "Rules", Value(Array()));
    Object polv; polv["Name"] = Value(name); polv["Orders"] = Value(std::move(orders)); polv["Groups"] = Value(Object());
    return Value(std::move(polv));
}
static std::string rules_mode(const Value& rules) {
    bool act = false, sug = false;
    for (const Value& r : rules.as_array()) { const std::string& m = str(r, "Mode"); if (m == "act") act = true; else if (m == "suggest") sug = true; }
    return act ? "act" : sug ? "suggest" : "off";
}
static std::string py_text(const Value& v) {
    switch (v.type()) {
        case Value::Str: return v.as_string();
        case Value::Null: return "None";
        case Value::Bool: return v.as_bool() ? "True" : "False";
        case Value::Int: return std::to_string(v.as_int());
        case Value::Float: return float_repr(v.as_double());
        default: return dump(v);
    }
}
static std::string renamed(const std::string& key, const std::string& s) {
    if (const Value* r = get(at(policy_tables(), "Renamed"), key)) if (const Value* x = get(*r, s)) return x->as_string();
    return s;
}
// policy._complete: the policy with every order present and every setting filled in
static Value complete(const Value& polv) {
    const Value* orders = get(polv, "Orders");
    if (orders && orders->type() == Value::Obj)
        for (const Value& k : at(policy_tables(), "OldKeys").as_array())
            if (has(*orders, k.as_string())) throw NotPorted("a policy saved by builds 39 to 45 (order " + k.as_string() + ")");
    Value out = blank_policy(gets(polv, "Name"));
    if (const Value* g = get(polv, "Groups")) if (g->type() == Value::Obj) put(out, "Groups", *g);
    if (const Value* b = get(polv, "Blocks")) if (truthy(*b)) {
        Array bs; for (const Value& x : b->as_array()) bs.push_back(Value(py_text(x)));
        put(out, "Blocks", Value(std::move(bs)));
    }
    if (const Value* t = get(polv, "Text")) if (truthy(*t)) put(out, "Text", Value(py_text(*t)));
    if (orders && orders->type() == Value::Obj) for (const auto& e : orders->as_object()) {
        const std::string& k = e.first; const Value& x = e.second;
        Value* o = get(at(out, "Orders"), k);
        if (!o || x.type() != Value::Obj) continue;
        if (mode_q(get(x, "Mode"))) put(*o, "Mode", at(x, "Mode"));
        Value& st = at(*o, "Settings");
        if (const Value* xs = get(x, "Settings")) if (xs->type() == Value::Obj)
            for (const auto& s : xs->as_object()) { std::string n = renamed(k, s.first); if (has(st, n)) put(st, n, s.second); }
        if (has_rules(k)) {
            Array rules;
            if (const Value* rs = get(x, "Rules")) if (rs->type() == Value::Arr) for (const Value& r : rs->as_array()) {
                Value rst = default_settings(k);
                if (const Value* xs = get(r, "Settings")) if (xs->type() == Value::Obj)
                    for (const auto& s : xs->as_object()) if (has(rst, s.first)) put(rst, s.first, s.second);
                Object rule; rule["Mode"] = mode_q(get(r, "Mode")) ? at(r, "Mode") : Value("act"); rule["Settings"] = std::move(rst);
                rules.push_back(Value(std::move(rule)));
            }
            put(*o, "Rules", Value(std::move(rules)));
            put(*o, "Mode", Value(rules_mode(at(*o, "Rules"))));
        }
    }
    return out;
}

// ---------- a policy line (policy._tokens, _value, _read_settings, _apply_line) ----------
static bool next_word_sets(const std::string& s, size_t j) {
    int depth = 0;
    for (; j < s.size(); j++) {
        char ch = s[j];
        if (ch == '(') depth++;
        else if (ch == ')') depth = std::max(0, depth - 1);
        else if (isspace((unsigned char)ch) && depth == 0) return false;
        else if (ch == '=' && depth == 0) return true;
    }
    return false;
}
static std::vector<std::string> tokens(const std::string& s) {
    std::vector<std::string> out; std::string cur; int depth = 0; size_t i = 0, n = s.size();
    while (i < n) {
        char ch = s[i];
        if (ch == '(') depth++;
        else if (ch == ')') depth = std::max(0, depth - 1);
        if (isspace((unsigned char)ch) && depth == 0) {
            size_t j = i;
            while (j < n && isspace((unsigned char)s[j])) j++;
            if ((!cur.empty() && cur.back() == ',') || (j < n && s[j] == ',')) { i = j; continue; }
            if (!cur.empty() && ((j < n && s[j] == '=' && cur.find('=') == std::string::npos) ||
                                 (cur.back() == '=' && j < n && !next_word_sets(s, j)))) { i = j; continue; }
            if (!cur.empty()) out.push_back(cur);
            cur.clear();
            i = j;
            continue;
        }
        cur += ch;
        i++;
    }
    if (!cur.empty()) out.push_back(cur);
    return out;
}
static std::vector<std::string> ws_split(const std::string& s) {
    std::vector<std::string> out; std::string cur;
    for (char c : s) { if (isspace((unsigned char)c)) { if (!cur.empty()) out.push_back(cur); cur.clear(); } else cur += c; }
    if (!cur.empty()) out.push_back(cur);
    return out;
}
static std::string ws_join(const std::string& s) { return join(ws_split(s), " "); }
// re.split(r"[,\s]+", v.strip().strip("()")), the parts that are not empty
static std::vector<std::string> comma_words(const std::string& v) {
    std::string t = strip(v);
    size_t a = 0, b = t.size();
    while (a < b && (t[a] == '(' || t[a] == ')')) a++;
    while (b > a && (t[b - 1] == '(' || t[b - 1] == ')')) b--;
    std::vector<std::string> out; std::string cur;
    for (size_t i = a; i < b; i++) {
        char c = t[i];
        if (c == ',' || isspace((unsigned char)c)) { if (!cur.empty()) out.push_back(cur); cur.clear(); } else cur += c;
    }
    if (!cur.empty()) out.push_back(cur);
    return out;
}
std::vector<std::string> split_top(const std::string& text) {
    std::vector<std::string> parts; std::string cur; int depth = 0;
    for (char ch : text) {
        if (ch == '(') depth++;
        else if (ch == ')') depth--;
        if (ch == ',' && depth == 0) { parts.push_back(strip(cur)); cur.clear(); }
        else cur += ch;
    }
    if (!strip(cur).empty()) parts.push_back(strip(cur));
    return parts;
}
struct ValueError { std::string what; };
static double py_float(const std::string& t0) {
    std::string t = strip(t0);
    if (t.empty()) throw ValueError{"give a number"};
    for (char c : t) if (!(isdigit((unsigned char)c) || c == '.' || c == '+' || c == '-' || c == 'e' || c == 'E')) throw ValueError{"give a number"};
    char* end = nullptr;
    double v = strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) throw ValueError{"give a number"};
    return v;
}
// policy._value: a setting's value read as its default is (text, on/off, whole number, number)
static Value setting_value(const std::string& text, const Value& dflt) {
    if (dflt.type() == Value::Str) return Value(ws_join(text));
    std::string t;
    for (char c : strip(text)) if (c != ',' && c != '$') t += c;
    if (dflt.type() == Value::Bool) {
        std::string l = lower(t);
        if (l == "on" || l == "yes" || l == "true" || l == "1") return Value(true);
        if (l == "off" || l == "no" || l == "false" || l == "0") return Value(false);
        throw ValueError{"use on or off"};
    }
    if (dflt.type() == Value::Int) {
        double v = py_float(t);
        if (v != std::trunc(v)) throw ValueError{"use a whole number"};
        return Value((int64_t)v);
    }
    return Value(py_float(t));
}

void Game::policy_read_settings(const std::string& key, const std::vector<std::string>& words, Value& into) const {
    const Value& def = order_def(key);
    std::map<std::string, std::pair<std::string, Value>> names;
    for (const Value& s : at(def, "Settings").as_array()) names[pol_norm(s.as_array()[0].as_string())] = {s.as_array()[0].as_string(), s.as_array()[1]};
    if (const Value* r = get(at(policy_tables(), "Renamed"), key))
        for (const auto& e : r->as_object()) names[pol_norm(e.first)] = names[pol_norm(e.second.as_string())];
    std::set<std::string> obsolete;
    if (const Value* o = get(at(policy_tables(), "Obsolete"), key)) for (const Value& x : o->as_array()) obsolete.insert(pol_norm(x.as_string()));
    static const char* LISTS[] = {"List", "Chains", "Cities"};
    bool has_last = false; std::string last;
    for (const std::string& w : words) {
        size_t eq = w.find('=');
        if (eq == std::string::npos && has_last) { put(into, last, Value(at(into, last).as_string() + " " + w)); continue; }
        has_last = false;
        if (eq == std::string::npos) continue;
        std::string k = w.substr(0, eq), v = w.substr(eq + 1);
        if (obsolete.count(pol_norm(k))) continue;
        auto it = names.find(pol_norm(k));
        if (it == names.end()) continue;
        const std::string& name = it->second.first; const Value& dflt = it->second.second;
        try {
            if (key == "ExpandByRange" && name == "Far") {
                if (pol_norm(v) == "any") put(into, name, Value("any"));
                else put(into, name, setting_value(v, Value(0)));
                continue;
            }
            if (key == "Serve" && name == "MaxLoss") {
                if (pol_norm(v) == "any") put(into, name, Value("any"));
                else put(into, name, Value(setting_value(v, Value(0.0)).as_double()));
                continue;
            }
            if (key == "Replace" && name == "MaxAge") {
                if (pol_norm(v) == "life") { put(into, name, Value("life")); continue; }
                Value n = setting_value(v, Value(0));
                if (n.as_int() >= 0) put(into, name, n);
                continue;
            }
            if (key == "Choose" && name == "MinProfit" && lower(strip(v)) == "any") { put(into, name, Value("any")); continue; }
            if (key == "ExpandByRange" && name == "Regions") {
                std::vector<std::string> vs = comma_words(v), low;
                for (const std::string& x : vs) low.push_back(lower(x));
                if (vs.empty() || (low.size() == 1 && low[0] == "any")) put(into, name, Value("any"));
                else if (low.size() == 1 && low[0] == "home") put(into, name, Value("home"));
                else {
                    std::map<std::string, std::string> canon;
                    for (const std::string& r : regions()) canon[pol_norm(r)] = r;
                    std::vector<std::string> out;
                    for (const std::string& x : vs) { auto c = canon.find(pol_norm(x)); out.push_back(c == canon.end() ? x : c->second); }
                    put(into, name, Value(join(out, ", ")));
                }
                continue;
            }
            if (key == "Choose" && name == "Types") {
                std::vector<std::string> vs = comma_words(v);
                put(into, name, Value(vs.empty() || (vs.size() == 1 && lower(vs[0]) == "all") ? std::string("all") : join(vs, ", ")));
                continue;
            }
            if (const Value* ch = get(at(policy_tables(), "Choices"), key + "|" + name)) {
                for (const Value& c : ch->as_array()) if (pol_norm(c.as_string()) == pol_norm(v)) { put(into, name, c); break; }
                continue;
            }
            put(into, name, setting_value(v, dflt));
            for (const char* l : LISTS) if (name == l) { has_last = true; last = name; }
        } catch (const ValueError&) {}
    }
    for (const char* l : LISTS) {
        const Value* x = get(into, l);
        if (x && x->type() == Value::Str && !x->as_string().empty()) put(into, l, Value(join(split_top(x->as_string()), ", ")));
    }
}

// one order line of an if branch applied to the policy: the order's mode (act when the line names none) and its settings
void Game::policy_apply_line(Value& polv, const std::string& s) const {
    std::vector<std::string> words = tokens(s);
    if (words.empty()) return;
    auto it = order_keys().find(pol_norm(words[0]));
    if (it == order_keys().end()) return;
    const std::string& key = it->second;
    Value& o = at(at(polv, "Orders"), key);
    std::vector<std::string> rest(words.begin() + 1, words.end());
    bool has_md = false; std::string md;
    if (!rest.empty() && rest[0].find('=') == std::string::npos) {
        md = lower(rest[0]);
        has_md = md == "off" || md == "suggest" || md == "act";
        rest.erase(rest.begin());
    }
    if (has_rules(key)) {
        Object rule; rule["Mode"] = Value(has_md ? md : std::string("act")); rule["Settings"] = default_settings(key);
        policy_read_settings(key, rest, *rule.find("Settings"));
        if (!rest.empty() || (has_md && md != "off")) at(o, "Rules").as_array().push_back(Value(std::move(rule)));
        put(o, "Mode", Value(rules_mode(at(o, "Rules"))));
        return;
    }
    put(o, "Mode", Value(has_md ? md : std::string("act")));
    policy_read_settings(key, rest, at(o, "Settings"));
}

// ---------- if blocks (policy._split_blocks, parse_condition, eval_condition, _choose) ----------
namespace {
struct BNode;
struct BItem { bool is_tree = false; int64_t n = 0; std::string s; std::shared_ptr<BNode> tree; };
struct BBranch { bool has_cond = false; std::string cond; std::vector<BItem> body; };
struct BNode { std::vector<BBranch> branches; };

std::vector<std::string> split_lines(const std::string& text) {
    std::vector<std::string> out; std::string cur; bool any = false;
    for (size_t i = 0; i < text.size(); i++) {
        char c = text[i];
        if (c == '\n' || c == '\r') {
            out.push_back(cur); cur.clear(); any = false;
            if (c == '\r' && i + 1 < text.size() && text[i + 1] == '\n') i++;
        } else { cur += c; any = true; }
    }
    if (any) out.push_back(cur);
    return out;
}
std::vector<std::shared_ptr<BNode>> split_blocks(const std::vector<std::string>& lines) {
    static const std::regex IF("^if\\b(.*?)(?:\\bthen)?\\s*$", std::regex::icase);
    static const std::regex ELSEIF("^(?:else\\s*if|elseif|elif)\\b(.*?)(?:\\bthen)?\\s*$", std::regex::icase);
    static const std::regex ELSE("^else\\s*$", std::regex::icase);
    static const std::regex END("^end\\s*(?:if)?\\s*$|^endif\\s*$", std::regex::icase);
    std::vector<std::shared_ptr<BNode>> blocks, stack;
    int64_t n = 0;
    for (const std::string& line : lines) {
        n++;
        std::string s = strip(line.substr(0, line.find('#')));
        if (s.empty()) continue;
        std::smatch m, m2;
        bool is_if = std::regex_match(s, m, IF), is_elseif = std::regex_match(s, m2, ELSEIF);
        if (is_if && !is_elseif) {
            auto tree = std::make_shared<BNode>();
            BBranch b; b.has_cond = true; b.cond = strip(m[1].str());
            tree->branches.push_back(b);
            if (!stack.empty()) { BItem it; it.is_tree = true; it.tree = tree; stack.back()->branches.back().body.push_back(it); }
            stack.push_back(tree);
            continue;
        }
        if (is_elseif || std::regex_match(s, ELSE)) {
            if (stack.empty()) continue;
            BBranch b; b.has_cond = is_elseif; if (is_elseif) b.cond = strip(m2[1].str());
            stack.back()->branches.push_back(b);
            continue;
        }
        if (std::regex_match(s, END)) {
            if (stack.empty()) continue;
            auto tree = stack.back(); stack.pop_back();
            if (stack.empty()) blocks.push_back(tree);
            continue;
        }
        if (!stack.empty()) { BItem it; it.n = n; it.s = s; stack.back()->branches.back().body.push_back(it); }
    }
    return blocks;
}

// a condition's tree: kind 'o' or, 'a' and, 'n' not, 'c' comparison; a value is a number, a date (day number), a name
// or a quoted text
struct CVal { char kind = 0; double x = 0; std::string s; bool operator==(const CVal& o) const { return kind == o.kind && x == o.x && s == o.s; } };
struct CTree { char kind = 0; std::string op; std::shared_ptr<CTree> a, b; CVal l, r; };
typedef std::shared_ptr<CTree> CPtr;
struct CTok { char kind; double x; std::string s; };      // 'd' date, 'n' num, 'o' op, 'p' par, 'w' word, 'v' var, 's' str, 'e' end
struct CondError { std::string what; };
struct TakeError {};

struct CondParser {
    const Game& g; std::string text; std::vector<CTok> toks; size_t i = 0;
    CondParser(const Game& game, const std::string& t) : g(game), text(t) {}
    static bool dig(char c) { return c >= '0' && c <= '9'; }
    void tokenize() {
        std::string t = strip(text);
        size_t pos = 0, n = t.size();
        std::map<std::string, std::string> vars;
        for (const Value& v : at(policy_tables(), "Variables").as_array()) vars[pol_norm(v.as_string())] = v.as_string();
        while (pos < n) {
            size_t q = pos;
            while (q < n && isspace((unsigned char)t[q])) q++;
            if (q >= n) throw CondError{"cannot read the condition \"" + text + "\""};
            // a month or a day: 1948-01, 1948-01-15
            if (q + 5 < n + 0 && q + 4 < n && dig(t[q]) && dig(t[q + 1]) && dig(t[q + 2]) && dig(t[q + 3]) && t[q + 4] == '-' && q + 5 < n && dig(t[q + 5])) {
                size_t e = q + 6;
                if (e < n && dig(t[e])) e++;
                int y = atoi(t.substr(q, 4).c_str()), mo = atoi(t.substr(q + 5, e - q - 5).c_str()), d = 1;
                if (e + 1 < n && t[e] == '-' && dig(t[e + 1])) {
                    size_t f = e + 2;
                    if (f < n && dig(t[f])) f++;
                    d = atoi(t.substr(e + 1, f - e - 1).c_str());
                    e = f;
                }
                if (mo < 1 || mo > 12) throw CondError{"not a month"};
                toks.push_back(CTok{'d', (double)days_from_civil(Date{y, mo, d}), ""});
                pos = e; continue;
            }
            if (dig(t[q]) || (t[q] == '$' && q + 1 < n && dig(t[q + 1]))) {
                size_t e = q + (t[q] == '$' ? 2 : 1);
                while (e < n && (dig(t[e]) || t[e] == ',' || t[e] == '_')) e++;
                if (e + 1 < n && t[e] == '.' && dig(t[e + 1])) { e += 2; while (e < n && dig(t[e])) e++; }
                std::string num;
                for (size_t k = q; k < e; k++) if (t[k] != '$' && t[k] != ',' && t[k] != '_') num += t[k];
                toks.push_back(CTok{'n', strtod(num.c_str(), nullptr), ""});
                pos = e; continue;
            }
            static const char* OPS[] = {">=", "<=", "==", "!=", "<>", "=", "<", ">"};
            bool found = false;
            for (const char* op : OPS) if (t.compare(q, strlen(op), op) == 0) {
                std::string o = op;
                if (o == "=") o = "=="; else if (o == "<>") o = "!=";
                toks.push_back(CTok{'o', 0, o}); pos = q + strlen(op); found = true; break;
            }
            if (found) continue;
            if (t[q] == '(' || t[q] == ')') { toks.push_back(CTok{'p', 0, std::string(1, t[q])}); pos = q + 1; continue; }
            if (isalpha((unsigned char)t[q]) || t[q] == '_') {
                size_t e = q + 1;
                while (e < n && (isalnum((unsigned char)t[e]) || t[e] == '_')) e++;
                std::string w = t.substr(q, e - q), l = lower(w);
                if (l == "and" || l == "or" || l == "not") toks.push_back(CTok{'w', 0, l});
                else {
                    auto it = vars.find(pol_norm(w));
                    if (it == vars.end()) throw CondError{"unknown name \"" + w + "\" in a condition"};
                    toks.push_back(CTok{'v', 0, it->second});
                }
                pos = e; continue;
            }
            if (t[q] == '"' || t[q] == '\'') {
                size_t e = t.find(t[q], q + 1);
                if (e == std::string::npos) throw CondError{"cannot read the condition \"" + text + "\""};
                toks.push_back(CTok{'s', 0, t.substr(q + 1, e - q - 1)});
                pos = e + 1; continue;
            }
            throw CondError{"cannot read the condition \"" + text + "\""};
        }
    }
    bool peek_is(char kind, const char* s) const { return i < toks.size() && toks[i].kind == kind && toks[i].s == s; }
    CTok take() { if (i >= toks.size()) { i++; throw TakeError{}; } return toks[i++]; }
    CPtr expr() {
        CPtr a = conj();
        while (peek_is('w', "or")) { i++; auto t = std::make_shared<CTree>(); t->kind = 'o'; t->a = a; t->b = conj(); a = t; }
        return a;
    }
    CPtr conj() {
        CPtr a = neg();
        while (peek_is('w', "and")) { i++; auto t = std::make_shared<CTree>(); t->kind = 'a'; t->a = a; t->b = neg(); a = t; }
        return a;
    }
    CPtr neg() {
        if (peek_is('w', "not")) { i++; auto t = std::make_shared<CTree>(); t->kind = 'n'; t->a = neg(); return t; }
        if (peek_is('p', "(")) {
            size_t save = i;
            i++;
            try {
                CPtr a = expr();
                CTok k = take();
                if (!(k.kind == 'p' && k.s == ")")) throw CondError{""};
                if (!(i < toks.size() && toks[i].kind == 'o')) return a;
            } catch (const CondError&) {} catch (const TakeError&) {}
            i = save;
        }
        return comparison();
    }
    CVal value() {
        if (i < toks.size()) {
            CTok k = toks[i++];
            if (k.kind == 'n' || k.kind == 'd' || k.kind == 'v' || k.kind == 's') return CVal{k.kind, k.x, k.s};
        }
        throw CondError{"expected a number, a date or a name in \"" + text + "\""};
    }
    std::string territory_match(const std::string& word) const {
        auto key = [](const std::string& s) { std::string k; for (char c : s) { char l = (char)tolower((unsigned char)c); if ((l >= 'a' && l <= 'z') || (l >= '0' && l <= '9')) k += l; } return k; };
        std::vector<std::string> names = g.territory_names(), part;
        std::string k = key(word);
        for (const std::string& n : names) if (key(n) == k) return n;
        for (const std::string& n : names) if (k.size() >= 4 && key(n).compare(0, k.size(), k) == 0) part.push_back(n);
        if (part.size() == 1) return part[0];
        throw CondError{"\"" + word + "\" is not a territory"};
    }
    CPtr comparison() {
        CVal a = value();
        if (!(i < toks.size() && toks[i].kind == 'o')) { if (i < toks.size()) i++; throw CondError{"expected a comparison in \"" + text + "\""}; }
        std::string op = toks[i++].s;
        CVal b = value();
        auto dated = [](const CVal& x) { return x.kind == 'd' || (x.kind == 'v' && x.s == "date"); };
        int nd = (int)dated(a) + (int)dated(b);
        if (nd && nd != 2) throw CondError{"compare date only with a month or a day, as date >= 1948-01"};
        auto texty = [](const CVal& x) { return x.kind == 's' || (x.kind == 'v' && x.s == "territory"); };
        int nt = (int)texty(a) + (int)texty(b);
        if (nt) {
            bool any_s = (texty(a) && a.kind == 's') || (texty(b) && b.kind == 's'), any_v = (texty(a) && a.kind == 'v') || (texty(b) && b.kind == 'v');
            if (nt != 2 || !any_s || !any_v) throw CondError{"compare territory only with a territory's name in quotes"};
            if (op != "==" && op != "!=") throw CondError{"territory can only be tested with = or !="};
            if (a.kind == 's') a.s = territory_match(a.s);
            if (b.kind == 's') b.s = territory_match(b.s);
        }
        auto t = std::make_shared<CTree>(); t->kind = 'c'; t->op = op; t->l = a; t->r = b;
        return t;
    }
    CPtr parse_all() {
        tokenize();
        if (toks.empty()) throw CondError{"an if needs a condition"};
        CPtr tree;
        try { tree = expr(); } catch (const TakeError&) { throw CondError{"cannot read the condition \"" + text + "\""}; }
        if (i != toks.size()) throw CondError{"cannot read the condition \"" + text + "\""};
        return tree;
    }
};

struct CondVals { std::map<std::string, double> num; std::string territory; };

bool eval_cond(const CTree& t, const CondVals& vals) {
    if (t.kind == 'o') return eval_cond(*t.a, vals) || eval_cond(*t.b, vals);
    if (t.kind == 'a') return eval_cond(*t.a, vals) && eval_cond(*t.b, vals);
    if (t.kind == 'n') return !eval_cond(*t.a, vals);
    auto is_text = [](const CVal& v) { return v.kind == 's' || (v.kind == 'v' && v.s == "territory"); };
    if (is_text(t.l) || is_text(t.r)) {
        auto text_of = [&](const CVal& v) { return v.kind == 's' ? v.s : vals.territory; };
        std::string x = text_of(t.l), y = text_of(t.r);
        bool same;
        if (!x.empty() && !y.empty()) {
            auto parts = [](const std::string& s) {
                std::set<std::string> out; size_t a = 0;
                while (true) { size_t b = s.find('+', a); out.insert(strip(s.substr(a, b == std::string::npos ? b : b - a))); if (b == std::string::npos) break; a = b + 1; }
                return out;
            };
            std::set<std::string> px = parts(x), py = parts(y);
            same = false;
            for (const std::string& k : px) if (py.count(k)) same = true;
        } else same = x == y;
        return same == (t.op == "==");
    }
    auto number = [&](const CVal& v) { return v.kind == 'v' ? vals.num.at(v.s) : v.x; };
    double x = number(t.l), y = number(t.r);
    if (t.op == ">=") return x >= y;
    if (t.op == "<=") return x <= y;
    if (t.op == ">") return x > y;
    if (t.op == "<") return x < y;
    if (t.op == "==") return std::fabs(x - y) < 1e-9;
    return std::fabs(x - y) >= 1e-9;
}
void names_in(const CTree& t, std::vector<std::string>& out) {
    if (t.kind == 'o' || t.kind == 'a') { names_in(*t.a, out); names_in(*t.b, out); }
    else if (t.kind == 'n') names_in(*t.a, out);
    else {
        std::vector<std::string> add;
        for (const CVal* v : {&t.l, &t.r}) if (v->kind == 'v' && !in(out, v->s)) add.push_back(v->s);
        out.insert(out.end(), add.begin(), add.end());
    }
}
CPtr cond_of(const Game& g, const std::string& text) {
    try { return CondParser(g, text).parse_all(); }
    catch (const CondError& e) { throw std::runtime_error("ValueError: " + e.what); }
}
typedef std::vector<std::pair<int64_t, std::string>> Lines;
void choose_in(const Game& g, const BNode& tree, const CondVals& vals, Lines& lines, std::vector<std::string>& path, std::vector<std::string>& used) {
    const std::string& first = tree.branches[0].cond;
    for (size_t k = 0; k < tree.branches.size(); k++) {
        const BBranch& b = tree.branches[k];
        CPtr c = b.has_cond ? cond_of(g, b.cond) : nullptr;
        if (!b.has_cond || eval_cond(*c, vals)) {
            if (b.has_cond) names_in(*c, used);
            path.push_back(k == 0 ? "if " + b.cond : b.has_cond ? "else if " + b.cond + " (of if " + first + ")" : "else (of if " + first + ")");
            for (const BItem& item : b.body) {
                if (item.is_tree) choose_in(g, *item.tree, vals, lines, path, used);
                else lines.push_back({item.n, item.s});
            }
            return;
        }
        names_in(*c, used);
    }
    path.push_back("no branch of if " + first);
}
void chosen_lines(const Game& g, const Value& polv, const CondVals& vals, Lines& lines, std::vector<std::string>& path, std::vector<std::string>& used) {
    const Value* bl = get(polv, "Blocks");
    if (!bl || bl->type() != Value::Arr) return;
    for (const Value& text : bl->as_array())
        for (const auto& b : split_blocks(split_lines(text.as_string()))) choose_in(g, *b, vals, lines, path, used);
}
}  // namespace

std::vector<std::string> Game::territory_names() const {
    std::vector<std::string> out;
    const Value* t = nullptr;
    if (const Value* r = get(config(), "Regional")) if (r->type() == Value::Obj) t = get(*r, "Territories");
    if (!t) t = &at(at(policy_tables(), "Regional"), "Territories");
    for (const auto& e : t->as_object()) out.push_back(e.first);
    return out;
}
std::string Game::aircraft_role(const std::string& t) const {
    const Value& ty = aircraft_type(t);
    std::string r = lower(gets(ty, "Role"));
    if (r == "short" || r == "long") return r;
    return num(ty, "Range") > 2400 ? "long" : "short";
}
void Game::role_counts(const std::string& p, int64_t& shortn, int64_t& longn) const {
    std::set<std::string> gone = trade_ins(p);
    shortn = longn = 0;
    auto count = [&](const std::string& t) { if (aircraft_role(t) == "short") shortn++; else longn++; };
    for (const Value* a : aircraft_of(p)) if (!gone.count(str(*a, "Id"))) count(str(*a, "Type"));
    for (const Value* o : orders_of(p)) count(str(*o, "Type"));
    for (const Value* q : queued_actions(p, "BuyAircraft")) count(str(at(*q, "Args"), "Type"));
}
static CondVals condition_values(Game& g, const std::string& p) {
    int mi = g.cur_month_index();
    std::vector<double> prof;
    for (int k = 1; k <= 3; k++) if (mi - k >= 1) prof.push_back(g.month_totals(p, mi - k).profit);
    int64_t sh, lg;
    g.role_counts(p, sh, lg);
    double tot = (double)std::max<int64_t>(1, sh + lg);
    CondVals v;
    double sum = 0.0;
    for (double x : prof) sum += x;
    v.num["profit_12_months"] = prof.empty() ? 0.0 : 12.0 * sum / (double)prof.size();
    v.num["profit_last_month"] = prof.empty() ? 0.0 : prof[0];
    v.num["cash"] = num(at(g.part("players"), p), "Cash");
    v.num["net_worth"] = g.net_worth(p);
    v.num["fleet_size"] = (double)g.aircraft_of(p).size();
    v.num["fleet_with_orders"] = (double)(sh + lg);
    v.num["short_haul_share"] = 100.0 * (double)sh / tot;
    v.num["long_haul_share"] = 100.0 * (double)lg / tot;
    v.num["year"] = (double)g.cur_date().y;
    v.num["date"] = (double)g.cur_day();
    v.num["regional"] = 0.0;                 // (the engine refuses Regional games for now)
    v.territory = "";
    return v;
}
static std::string value_text(const std::string& k, const CondVals& vals) {
    if (k == "territory") return vals.territory.empty() ? "none (a Classic game)" : "\"" + vals.territory + "\"";
    double v = vals.num.at(k);
    if (k == "date") { Date d = civil_from_days((int64_t)v); return date_string(d.y, d.m, d.d); }
    if (k == "profit_12_months" || k == "profit_last_month" || k == "cash" || k == "net_worth") return fmt_money(v);
    if (k.size() > 6 && k.compare(k.size() - 6, 6, "_share") == 0) return fmt("%.0f%%", v);
    return std::to_string((int64_t)v);
}

// ---------- the policy in force ----------
void Game::policy_changed() { pol_epoch_++; }
Value Game::policy_base(const std::string& p) const {
    const Value& pl = at(S("players"), p);
    const Value* polv = get(pl, "Policy");
    if (polv && polv->type() == Value::Obj) return complete(*polv);
    if (computer_q(p)) throw NotPorted("a computer airline without a policy (a game saved before build 59)");
    return blank_policy("Off");
}
static Value effective(const Game& g, const Value& base, const Lines& lines) {
    Value polv = base;                       // (a copy: Name, Groups, Blocks, Orders with their settings and rules)
    polv.as_object().erase("Text");
    for (const auto& l : lines) g.policy_apply_line(polv, l.second);
    return polv;
}
const Value& Game::policy_of(const std::string& p) const {
    if (pol_cache_epoch_ != pol_epoch_) { pol_cache_.clear(); pol_live_.clear(); pol_cache_epoch_ = pol_epoch_; }
    auto it = pol_cache_.find(p);
    if (it != pol_cache_.end()) return it->second;
    Value base = policy_base(p);
    if (!truthy(get(base, "Blocks"))) return pol_cache_[p] = std::move(base);
    const Value* br = get(at(S("players"), p), "PolicyBranches");
    Lines lines;
    if (br && br->type() == Value::Obj) {
        for (const Value& x : at(*br, "Lines").as_array()) lines.push_back({x.as_array()[0].as_int(), x.as_array()[1].as_string()});
        return pol_cache_[p] = lines.empty() ? std::move(base) : effective(*this, base, lines);
    }
    // no branches chosen yet (before the airline's first policy day): the branches that hold at this moment
    std::vector<std::string> path, used;
    chosen_lines(*this, base, condition_values(*const_cast<Game*>(this), p), lines, path, used);
    pol_live_.push_back(lines.empty() ? std::move(base) : effective(*this, base, lines));
    return pol_live_.back();
}
std::string Game::policy_mode(const std::string& p, const std::string& key) const { return str(at(at(policy_of(p), "Orders"), key), "Mode"); }
const Value& Game::policy_settings(const std::string& p, const std::string& key) const { return at(at(at(policy_of(p), "Orders"), key), "Settings"); }
const Value& Game::policy_order(const std::string& p, const std::string& key) const { return at(at(policy_of(p), "Orders"), key); }
bool Game::rights_orders_on(const std::string& p) const {
    for (const char* k : {"BuyFirst", "Gateways", "BuyAlso", "ExpandByRange"}) if (policy_mode(p, k) != "off") return true;
    return false;
}
// policy.choose_branches: at the start of the policy's day, which branch of each if block holds
void Game::choose_branches(const std::string& p) {
    Value polv = policy_base(p);
    Value& pl = at(S("players"), p);
    if (!truthy(get(polv, "Blocks"))) {
        if (pl.as_object().erase("PolicyBranches")) policy_changed();
        return;
    }
    CondVals vals = condition_values(*this, p);
    Lines lines; std::vector<std::string> path, used;
    chosen_lines(*this, polv, vals, lines, path, used);
    Array la; for (const auto& l : lines) la.push_back(Value(Array{Value(l.first), Value(l.second)}));
    Object nw; nw["Lines"] = Value(std::move(la)); nw["Path"] = list_value(path);
    bool changed = true;
    if (const Value* old = get(pl, "PolicyBranches")) if (truthy(*old)) {
        const Value* op = get(*old, "Path");
        changed = !(op && *op == list_value(path));
    }
    put(pl, "PolicyBranches", Value(std::move(nw)));
    policy_changed();
    if (changed) {
        std::vector<std::string> why;
        for (const std::string& k : used) why.push_back(k + " = " + value_text(k, vals));
        std::string did = log_decision(p, "Policy", "act", Value("if"), "follow " + join(path, "; "), "in force", join(why, ", "));
        tell(p, "Policy: now follows " + join(path, "; ") + ".", did);
    }
}

// ---------- airport lists (policy.expand, list_entries; data.airport_code_of) ----------
static std::string norm_name(const std::string& s) {
    std::string t = s;
    for (char& c : t) if (c == '.' || c == '_') c = ' ';
    return lower(ws_join(t));
}
static std::string upper(std::string s) { for (char& c : s) c = (char)toupper((unsigned char)c); return s; }
bool Game::airport_exists_q(const std::string& code) const { return airports_.count(code) > 0; }
std::string Game::airport_code_of(const std::string& text) const {
    std::string t = strip(text);
    if (airport_exists_q(upper(t))) return upper(t);
    if (name_index_.empty()) for (const std::string& code : airport_order_) {
        const std::string& name = airports_.at(code).name;
        std::vector<std::string> keys{name};
        size_t par = name.find('(');
        if (par != std::string::npos && name.back() == ')') { keys.push_back(name.substr(0, par)); keys.push_back(name.substr(par + 1, name.size() - par - 2)); }
        for (const std::string& k : keys) name_index_.emplace(norm_name(k), code);
    }
    auto it = name_index_.find(norm_name(t));
    return it == name_index_.end() ? std::string() : it->second;
}
std::string Game::name_and_code(const std::string& code) const {
    if (!airport_exists_q(code)) return code;
    std::string name = airports_.at(code).name;
    size_t par = name.find('(');
    if (par != std::string::npos && name.back() == ')') name = strip(name.substr(0, par)) + ", " + name.substr(par + 1, name.size() - par - 2);
    return name + " (" + code + ")";
}
static std::string strip_parens(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && (s[a] == '(' || s[a] == ')')) a++;
    while (b > a && (s[b - 1] == '(' || s[b - 1] == ')')) b--;
    return s.substr(a, b - a);
}
static void expand_into(const Game& g, const std::vector<std::string>& names, const Value& groups, std::vector<std::string>& seen, std::vector<std::string>& out) {
    std::map<std::string, std::pair<std::string, std::string>> gl;
    if (groups.type() == Value::Obj) for (const auto& e : groups.as_object()) gl[lower(e.first)] = {e.first, py_text(e.second)};
    for (const std::string& nm0 : names) {
        std::string nm = strip(strip_parens(strip(nm0)));
        if (nm.empty()) continue;
        if (g.airport_exists_q(upper(nm))) { if (!in(out, upper(nm))) out.push_back(upper(nm)); continue; }
        auto it = gl.find(lower(nm));
        if (it != gl.end()) {
            const std::string& gname = it->second.first;
            if (in(seen, lower(gname))) continue;
            std::string gt = strip(it->second.second);
            if (!gt.empty() && gt[0] == '(') gt = gt.size() >= 2 ? gt.substr(1, gt.size() - 2) : std::string();
            else gt = it->second.second;
            std::vector<std::string> sub;
            seen.push_back(lower(gname));
            expand_into(g, split_top(gt), groups, seen, sub);
            seen.pop_back();
            for (const std::string& c : sub) if (!in(out, c)) out.push_back(c);
            continue;
        }
        std::string c = g.airport_code_of(nm);
        if (!c.empty() && !in(out, c)) out.push_back(c);
    }
}
std::vector<std::string> Game::expand_names(const std::vector<std::string>& names, const Value& groups) const {
    std::vector<std::string> seen, out;
    expand_into(*this, names, groups, seen, out);
    return out;
}
std::vector<ListEntry> Game::list_entries(const std::string& text, const Value& groups) const {
    std::vector<ListEntry> out;
    for (const std::string& part : split_top(text)) {
        bool allq = starts_with(part, "((") && part.size() >= 2 && part.compare(part.size() - 2, 2, "))") == 0;
        std::string inner = allq ? (part.size() >= 4 ? part.substr(2, part.size() - 4) : std::string())
                          : (!part.empty() && part[0] == '(' && part.back() == ')') ? (part.size() >= 2 ? part.substr(1, part.size() - 2) : std::string()) : part;
        std::vector<std::string> names, keep;
        for (const std::string& x : split_top(inner)) names.push_back(strip(x));
        std::string alert;
        for (const std::string& x : names) {
            std::string l = lower(x);
            if (l == "alert" || l == "alertonce") alert = "once";
            else if (l == "alertalways") alert = "always";
            else keep.push_back(x);
        }
        std::vector<std::string> aps = expand_names(keep, groups);
        if (!aps.empty()) { ListEntry e; e.text = ws_join(part); e.airports = aps; e.all = allq; e.alert = alert; out.push_back(e); }
    }
    return out;
}

// ---------- the decision log, messages with a Why?, proposals ----------
std::string Game::log_decision(const std::string& p, const std::string& order, const std::string& md, const Value& subject0,
                               const std::string& action, const std::string& result, const std::string& reason,
                               const std::vector<std::string>& runners) {
    std::string did = "D" + std::to_string(next_number("Decision"));
    Value subject = subject0.type() == Value::Str ? Value(with_route_airports(subject0.as_string())) : subject0;
    Value& log = sub_array(at(S("players"), p), "DecisionLog");
    Object e;
    e["Id"] = Value(did); e["Day"] = Value(cur_day()); e["Date"] = date_value(cur_date()); e["Order"] = Value(order); e["Mode"] = Value(md);
    e["Subject"] = std::move(subject); e["Action"] = Value(with_route_airports(action)); e["Result"] = Value(result);
    e["Reason"] = Value(with_route_airports(reason));
    Array ru; for (const std::string& x : runners) ru.push_back(Value(with_route_airports(x)));
    e["RunnersUp"] = Value(std::move(ru));
    Array& a = log.as_array();
    a.push_back(Value(std::move(e)));
    if ((int)a.size() > LOG_KEPT) a.erase(a.begin(), a.end() - LOG_KEPT);
    return did;
}
void Game::tell(const std::string& p, const std::string& text, const std::string& why) {
    if (computer_q(p)) return;
    log_message(p, text, &why);
}
Array& Game::suggestions(const std::string& p) { return sub_array(at(S("players"), p), "PolicySuggestions").as_array(); }
bool Game::suggested_q(const std::string& p, const std::string& key) {
    for (const Value& s : suggestions(p)) if (str(s, "Key") == key) return true;
    return false;
}
void Game::suggest(const std::string& p, const std::string& key, const std::string& order, const std::string& text, Value plan, const std::string& why) {
    Array lst;
    for (const Value& s : suggestions(p)) if (str(s, "Key") != key) lst.push_back(s);
    Object s;
    s["Id"] = Value("S" + std::to_string(next_number("Suggestion"))); s["Key"] = Value(key); s["Order"] = Value(order); s["Day"] = Value(cur_day());
    s["Date"] = date_value(cur_date()); s["Text"] = Value(text); s["Plan"] = std::move(plan); s["Why"] = Value(why);
    lst.push_back(Value(std::move(s)));
    Value& pl = at(S("players"), p);
    put(pl, "PolicySuggestions", Value(std::move(lst)));
    const Value* n = get(pl, "PolicySuggested");
    put(pl, "PolicySuggested", Value((n ? n->as_int() : 0) + 1));
}
void Game::drop_suggestion(const std::string& p, const std::string& key) {
    Array keep;
    for (const Value& s : suggestions(p)) if (str(s, "Key") != key) keep.push_back(s);
    put(at(S("players"), p), "PolicySuggestions", Value(std::move(keep)));
}
bool Game::skipped_q(const std::string& p, const std::string& key) const {
    const Value* sk = get(at(S("players"), p), "PolicySkip");
    const Value* until = sk ? get(*sk, key) : nullptr;
    return until && !until->is_null() && until->as_double() >= (double)cur_day();
}
std::set<std::string> Game::queued_aircraft(const std::string& p) const {
    std::set<std::string> out;
    for (const Value& q : S("queue").as_array()) if (str(q, "Player") == p) if (const Value* a = get(at(q, "Args"), "Aircraft")) if (a->type() == Value::Str) out.insert(a->as_string());
    return out;
}
std::vector<std::string> Game::idle_aircraft(const std::string& p) const {
    std::set<std::string> busy = queued_aircraft(p);
    std::vector<std::string> out;
    for (const Value* a : aircraft_of(p)) {
        const std::string& st = str(*a, "Status");
        if ((st == "Idle" || st == "Blocked") && !truthy(get(*a, "Pending")) && !busy.count(str(*a, "Id")) && !truthy(get(*a, "NextRoute")) && !truthy(get(*a, "StopAt")))
            out.push_back(str(*a, "Id"));
    }
    return out;
}
double Game::ferry_cost(const std::string& typ, const std::string& a, const std::string& b) const {
    int yr = cur_date().y;
    return block_hours(typ, distance(a, b)) * hourly_cost(typ, yr) + departure_cost(typ, yr);
}
bool Game::turn_due(const std::string& p, const std::string& key, int64_t every) {
    if (every <= 0) return true;
    Value& turns = sub_object(at(S("players"), p), "PolicyTurns");
    const Value* l = get(turns, key);
    int64_t last = l ? l->as_int() : -1000000000, d = cur_day();
    if (d >= last && last >= d - every + 1) return false;
    put(turns, key, Value(d));
    return true;
}

static std::string types_text(const std::vector<std::string>& ts) {
    std::set<std::string> uniq(ts.begin(), ts.end());
    std::vector<std::string> out;
    for (const std::string& t : uniq) {
        long k = std::count(ts.begin(), ts.end(), t);
        out.push_back((k > 1 ? std::to_string(k) + " " : std::string()) + t);
    }
    return out.empty() ? "none" : join(out, ", ");
}

// policy.reprice_on_change: the daily note on each route of its aircraft and rivals; an airline whose fares are searched
// on a schedule (Months above 0) has a route re-priced at the end of a day its aircraft or its rivals change
void Game::reprice_on_change(const std::string& p) {
    const Object& aircraft = S("aircraft").as_object();
    bool on = false;
    { const Value* oe = get(at(S("players"), p), "OptimizeEvery"); on = oe && oe->is_number() && oe->as_int() > 0; }
    std::map<std::string, std::vector<std::string>> fl;
    for (const auto& e : aircraft) {
        const Value& a = e.second;
        if (str(a, "Owner") == p && !str(a, "Route").empty() && str(a, "Status") != "Blocked") fl[str(a, "Route")].push_back(str(a, "Type"));
    }
    typedef std::pair<std::string, std::string> PK;
    std::map<PK, std::set<std::string>> rivals;
    for (const auto& e : aircraft) {
        const Value& a = e.second;
        const std::string& rid = str(a, "Route");
        if (str(a, "Owner") == p || rid.empty() || str(a, "Status") == "Blocked") continue;
        const Value* r = get(S("routes"), rid);
        if (!r) continue;
        for (const auto& pr : route_leg_pairs(*r)) rivals[pr.first < pr.second ? pr : std::make_pair(pr.second, pr.first)].insert(str(a, "Owner"));
    }
    std::vector<std::string> rids;
    for (const auto& e : S("routes").as_object()) if (str(e.second, "Owner") == p) rids.push_back(e.first);
    for (const std::string& rid : rids) {
        if (listed(at(S("players"), p), "PolicyFerries", rid) || listed(at(S("players"), p), "PolicyRetire", rid)) continue;
        Value& r = at(S("routes"), rid);
        std::vector<std::string> types = fl[rid];
        std::sort(types.begin(), types.end());
        int64_t n = (int64_t)types.size();
        const Value* wasv = get(r, "PolicyAircraft");
        bool had_was = wasv && !wasv->is_null();
        Value was = had_was ? *wasv : Value();
        const Value* wastv = get(r, "PolicyTypes");
        bool had_wast = wastv && !wastv->is_null();
        std::vector<std::string> wast = had_wast ? strings_of(*wastv) : std::vector<std::string>();
        std::set<std::string> riv;
        for (const auto& pr : route_leg_pairs(r)) {
            auto it = rivals.find(pr.first < pr.second ? pr : std::make_pair(pr.second, pr.first));
            if (it != rivals.end()) riv.insert(it->second.begin(), it->second.end());
        }
        const Value* wasrv = get(r, "PolicyRivals");
        bool had_wasr = wasrv && !wasrv->is_null();
        std::vector<std::string> wasr = had_wasr ? strings_of(*wasrv) : std::vector<std::string>();
        Array ta; for (const std::string& t : types) ta.push_back(Value(t));
        Array ra; for (const std::string& x : riv) ra.push_back(Value(x));
        put(r, "PolicyAircraft", Value(n));
        put(r, "PolicyTypes", Value(std::move(ta)));
        put(r, "PolicyRivals", Value(std::move(ra)));
        if (!on || !had_was || n == 0) continue;
        std::vector<std::string> new_riv;
        if (had_wasr) for (const std::string& x : riv) if (std::find(wasr.begin(), wasr.end(), x) == wasr.end()) new_riv.push_back(x);
        std::string why;
        if (!(was == Value(n))) why = "its aircraft went from " + std::to_string(was.as_int()) + " to " + std::to_string(n);
        else if (had_wast && wast != types) why = "its aircraft changed type (" + types_text(wast) + " to " + types_text(types) + ")";
        else if (!new_riv.empty()) {
            std::vector<std::string> names;
            for (const std::string& x : new_riv) names.push_back(player_name(x));
            why = join(names, " and ") + " began flying one of its city pairs";
        }
        else continue;
        bool queued = !queued_actions(p, "OptimizeAll").empty();
        for (const Value* q : queued_actions(p, "OptimizeRoute")) if (opt_s(at(*q, "Args"), "Route") == rid) queued = true;
        if (!queued) {
            optimize_route_prices(p, rid);
            const Value& r2 = at(S("routes"), rid);
            log_message(p, "Route " + rid + " (" + join(strings_of(at(r2, "Airports")), "-") + ") re-priced at the end of today: " + why +
                           " (Months " + std::to_string(at(at(S("players"), p), "OptimizeEvery").as_int()) + ", Players table).");
        }
    }
    // a proposal of the Reprice order (games saved before build 72) for a route no longer owned is out of date
    std::vector<std::string> gone;
    for (const Value& s : suggestions(p)) if (opt_s(s, "Order") == "Reprice" && !route_owned_q(p, str(at(s, "Plan"), "Route"))) gone.push_back(str(s, "Key"));
    for (const std::string& k : gone) drop_suggestion(p, k);
}

// policy._flying: {route: aircraft on it}
std::map<std::string, int64_t> Game::flying(const std::string& p, bool blocked) const {
    std::map<std::string, int64_t> out;
    for (const Value* a : aircraft_of(p)) if (!str(*a, "Route").empty() && (blocked || str(*a, "Status") != "Blocked")) out[str(*a, "Route")]++;
    return out;
}

void Game::policy_spacing(const std::string& p) {
    std::string md = policy_mode(p, "Spacing");
    const Value* kv = get(policy_settings(p, "Spacing"), "MinAircraft");
    int64_t k = kv ? kv->as_int() : 2;
    std::map<std::string, int64_t> fl = flying(p, false);
    std::vector<std::string> rids;
    for (const Value* r : routes_of(p)) rids.push_back(str(*r, "Id"));
    for (const std::string& rid : rids) {
        Value& r = at(S("routes"), rid);
        std::string key = "Spacing|" + rid;
        int64_t n = fl.count(rid) ? fl[rid] : 0;
        if (md == "off" || truthy(get(r, "Spacing")) || truthy(get(r, "PolicySpacingDone")) || n < std::max<int64_t>(2, k) ||
            listed(at(S("players"), p), "PolicyFerries", rid)) {
            if (truthy(get(r, "Spacing"))) drop_suggestion(p, key);
            continue;
        }
        std::string text = "space the " + std::to_string(n) + " aircraft of route " + rid + " (" + dash(strings_of(at(r, "Airports"))) + ") evenly";
        std::string why = std::to_string(k) + " or more aircraft on the route";
        if (md == "suggest") {
            if (!suggested_q(p, key)) {
                std::string did = log_decision(p, "Spacing", md, Value(rid), text, "proposed", why);
                Object plan; plan["Route"] = Value(rid);
                suggest(p, key, "Spacing", upper_first(text), Value(std::move(plan)), did);
            }
            continue;
        }
        set_route_spacing(p, rid, true);
        put(at(S("routes"), rid), "PolicySpacingDone", Value(true));
        std::string did = log_decision(p, "Spacing", md, Value(rid), text, "done", why);
        tell(p, "Policy: " + text + ".", did);
    }
    std::vector<std::string> gone;
    for (const Value& s : suggestions(p)) if (opt_s(s, "Order") == "Spacing" && !route_owned_q(p, str(at(s, "Plan"), "Route"))) gone.push_back(str(s, "Key"));
    for (const std::string& kk : gone) drop_suggestion(p, kk);
}

// policy.daily_tick: after the day's flights, before the day's queued actions
void Game::daily_tick() {
    policy_ordering = true;
    try {
        for (const std::string& p : player_ids()) {
            if (!active_player_q(p)) continue;
            choose_branches(p);
            rescue(p);
            tidy_ferries(p);
            tidy_retired(p);
            // proposals for aircraft no longer idle, and landing rights proposed for an earlier month's draft, are out of date
            {
                std::vector<std::string> idle = idle_aircraft(p);
                int mi = cur_month_index();
                std::vector<std::string> gone;
                for (const Value& s : suggestions(p)) {
                    std::string order = opt_s(s, "Order");
                    const std::string& key = str(s, "Key");
                    if (order == "RouteIdle") { size_t bar = key.find('|'); if (!in(idle, key.substr(bar + 1))) gone.push_back(key); }
                    else if (order == "BuyFirst" || order == "Gateways" || order == "BuyAlso" || order == "ExpandByRange") {
                        const Value* m = get(at(s, "Plan"), "Month");
                        if (!(m && m->is_number() && m->as_int() == mi)) gone.push_back(key);
                    }
                }
                for (const std::string& k : gone) drop_suggestion(p, k);
            }
            replacements(p);
            right_size_tick(p);
            mix_deliveries(p);
            close_deliveries(p);
            tidy_hand_downs(p);           // to-do 486
            policy_route_study(p);        // to-do 484: before the orders that place aircraft, which try the pairs it finds
            profit_guard(p);
            DayPtr day;
            serve(p, day);
            route_idle(p, day);
            rebalance(p, day);
            improve_routes(p, day);
            trim_losers(p, false);
            mix_tick(p);
            spend(p, day, false);
            replace_order(p, day);
            reprice_on_change(p);
            note_order_rivals(p);
            policy_spacing(p);
        }
    } catch (...) { policy_ordering = false; throw; }
    policy_ordering = false;
}

// policy.turn_tick: after every airline's daily orders, each airline in turn: Trim losers, Spend and Auctions
void Game::turn_tick() {
    policy_ordering = true;
    try {
        for (const std::string& p : player_ids()) {
            if (!active_player_q(p)) continue;
            trim_losers(p, true);
            DayPtr day;
            spend(p, day, true);
            auctions_order(p);
        }
    } catch (...) { policy_ordering = false; throw; }
    policy_ordering = false;
}

// ===================================================================== to-do 484: route studies bought by a policy
// reports.best_new_routes(p) as market.route_study calls it (top 20, 12 aircraft at most, pending rights counted, every type)
Value Game::best_new_routes(const std::string& p) {
    const int top = 20, max_aircraft = 12;
    int yr = cur_date().y;
    // reports.queued_pairs
    std::map<std::pair<std::string, std::string>, std::string> queued;
    for (const Value& x : S("queue").as_array()) {
        if (str(x, "Player") != p || str(x, "Action") != "CreateRoute") continue;
        const Value* aps = get(at(x, "Args"), "Airports");
        if (!aps || aps->type() != Value::Arr || aps->as_array().size() != 2) continue;
        std::string a = aps->as_array()[0].as_string(), b = aps->as_array()[1].as_string();
        if (b < a) std::swap(a, b);
        queued[{a, b}] = str(at(x, "Args"), "Route");
    }
    std::map<std::string, int> counts = ai_pair_counts();
    // reports.types_in_time
    int end = month_index(date_of(cfg("EndDate")));
    std::set<std::string> owned;
    for (const Value* a : const_cast<const Game*>(this)->aircraft_of(p)) owned.insert(str(*a, "Type"));
    std::vector<std::string> on_sale = available_types(yr), types;
    for (const std::string& t : on_sale) if (owned.count(t) || estimated_delivery_month(t) <= end) types.push_back(t);
    // reports.quick_candidates(p, pending=True)
    std::vector<std::string> aps = held_airports(p);
    std::sort(aps.begin(), aps.end());
    if (!in(aps, home_base(p))) { aps.push_back(home_base(p)); std::sort(aps.begin(), aps.end()); }
    std::set<std::pair<std::string, std::string>> flown;
    for (const Value* r : routes_of(p))
        for (const auto& pr : route_leg_pairs(*r)) flown.insert(pr.first < pr.second ? pr : std::make_pair(pr.second, pr.first));
    const Value split = at(at(S("players"), p), "DefaultSplit");
    std::map<std::string, V3> seats;
    for (const std::string& t : on_sale) seats[t] = seats_from_split(t, split);
    struct Cand { double q; std::string a, b, t; };
    std::vector<Cand> cands;
    for (size_t i = 0; i < aps.size(); i++) for (size_t j = i + 1; j < aps.size(); j++) {
        const std::string& a = aps[i]; const std::string& b = aps[j];
        if (flown.count({a, b})) continue;
        double d = distance(a, b);
        bool have = false; double bv = 0.0; std::string bt;
        for (const std::string& t : on_sale) {
            if (num(aircraft_type(t), "Range") < d) continue;
            auto it = counts.find(a < b ? a + "-" + b : b + "-" + a);
            double v = ai_route_profit(a, b, t, seats[t], it == counts.end() ? 0.0 : (double)it->second, {});
            if (!have || v > bv) { have = true; bv = v; bt = t; }
        }
        if (have) cands.push_back(Cand{bv, a, b, bt});
    }
    std::stable_sort(cands.begin(), cands.end(), [](const Cand& x, const Cand& y) {
        if (x.q != y.q) return x.q > y.q;
        if (x.a != y.a) return x.a < y.a;
        return x.b < y.b;
    });
    if ((int)cands.size() > top) cands.resize(top);
    struct Per { double profit; std::string t; int n; double one, conn; };
    std::vector<std::pair<double, Value>> out;
    for (const Cand& c : cands) {
        double d = distance(c.a, c.b);
        std::vector<Per> per;
        for (const std::string& t : types) {
            if (num(aircraft_type(t), "Range") < d) continue;
            bool have = false; int bn = 0; Projection bp; double prev = 0.0; int n = 0;
            while (n < max_aircraft) {
                n++;
                Projection pr = project_new_stops(p, {c.a, c.b}, t, n, counts);
                if (have && pr.profit <= prev) break;
                have = true; bn = n; bp = pr; prev = pr.profit;
            }
            Projection one = project_new_stops(p, {c.a, c.b}, t, 1, counts);
            per.push_back(Per{bp.profit, t, bn, one.profit, bp.connecting});
        }
        std::stable_sort(per.begin(), per.end(), [](const Per& x, const Per& y) { return x.profit > y.profit; });
        if (per.empty()) continue;
        const Per& b = per[0];
        Object r;
        r["Pair"] = Value(c.a + "-" + c.b); r["Miles"] = Value(d); r["Quick"] = Value(c.q); r["QuickType"] = Value(c.t);
        r["Type"] = Value(b.t); r["Aircraft"] = Value((int64_t)b.n); r["Profit"] = Value(b.profit); r["One"] = Value(b.one);
        r["Connecting"] = Value(b.conn); r["A"] = Value(c.a); r["B"] = Value(c.b);
        auto q = queued.find({c.a, c.b});
        r["Queued"] = q == queued.end() ? Value() : Value(q->second);
        // reports.pair_usable_from: the later of the days the two ends' rights become usable (none when both are usable now)
        {
            bool any = false, best_none = false; int64_t best_day = 0; Value best;
            for (const std::string* code : {&c.a, &c.b}) {
                if (rights_effective_q(p, *code)) continue;
                const Value* rr = rights_record(p, *code);
                Value dv = rr ? at(*rr, "Effective") : Value();
                int64_t k = rr && truthy(dv) ? days_from_civil(date_of(dv)) : (int64_t)1000000000;
                if (!any || k > best_day) { any = true; best_day = k; best = dv; best_none = !rr; }
            }
            (void)best_none;
            r["UsableFrom"] = any ? best : Value();
        }
        Array others;
        for (size_t i = 1; i < per.size(); i++) others.push_back(Value(std::to_string(per[i].n) + " " + per[i].t + ": " + fmt_money(per[i].profit)));
        r["Others"] = Value(std::move(others));
        out.emplace_back(b.profit, Value(std::move(r)));
    }
    std::stable_sort(out.begin(), out.end(), [](const std::pair<double, Value>& x, const std::pair<double, Value>& y) { return x.first > y.first; });
    Array rows;
    for (auto& e : out) rows.push_back(std::move(e.second));
    return Value(std::move(rows));
}
// market.route_study(p): a route study of every type, bought at a detailed study's price and kept with its date
std::string Game::buy_route_study(const std::string& p) {
    if (!active_player_q(p)) return "Rejected: " + player_name(p) + " does not play";
    Date today = cur_date();
    double dc = 5000;
    if (const Value* ms = get(config(), "MarketStudy")) if (ms->type() == Value::Obj) if (const Value* v = get(*ms, "DetailedCost")) dc = v->as_double();
    double price = (double)py_round_int(dc * price_level(today.y));
    std::vector<Value> olds = route_studies(p);
    for (const Value& x : olds) {
        Date d = date_of(at(x, "Date"));
        const Value* ty = get(x, "Type");
        if (d.y == today.y && d.m == today.m && d.d == today.d && (!ty || ty->is_null()))
            return "Already bought: " + player_name(p) + "'s route study of today (" + date_string(today.y, today.m, today.d) +
                   ") is on Reports, Routes considered; nothing was charged again.";
    }
    double cash = num(at(S("players"), p), "Cash");
    if (cash < price) return "Rejected: a route study costs " + fmt_money(price) + " and " + player_name(p) + " has " + fmt_money(cash) + ".";
    advice_paid++;
    Value rows;
    try { rows = best_new_routes(p); } catch (...) { advice_paid--; throw; }
    advice_paid--;
    adjust_cash(p, -price, "MarketStudy", "Route study: best new routes between your airports");
    size_t nrows = rows.as_array().size();
    Object rec;
    rec["Date"] = date_value(today); rec["Cost"] = Value(price); rec["Rows"] = std::move(rows); rec["Type"] = Value();
    int64_t no = 0;
    for (const Value& x : olds) { const Value* v = get(x, "No"); no = std::max(no, v ? v->as_int() : (int64_t)0); }
    rec["No"] = Value(no + 1);
    Value recv(std::move(rec));
    Array all;
    for (const Value& x : olds) all.push_back(x);
    all.push_back(recv);
    Value& pl = at(S("players"), p);
    put(pl, "RouteStudies", Value(std::move(all)));
    put(pl, "RouteStudy", recv);
    return "Route study bought for " + fmt_money(price) + ": " + std::to_string(nrows) + " new route" + (nrows == 1 ? "" : "s") +
           " between your airports ranked (Reports, Routes considered).";
}
// policy.route_study: the Buy route studies order
void Game::policy_route_study(const std::string& p) {
    std::string md = policy_mode(p, "RouteStudy");
    Date today = cur_date();
    if (md == "off" || advice_on() || today.d != 1) return;
    const Value& st = policy_settings(p, "RouteStudy");
    const std::string key = "RouteStudy|" + p;
    drop_suggestion(p, key);
    std::vector<Value> studies = route_studies(p);
    int age = 0;
    if (!studies.empty()) {
        Date last = date_of(at(studies[0], "Date"));
        for (const Value& x : studies) {
            Date d = date_of(at(x, "Date"));
            if (d.y != last.y ? d.y > last.y : d.m != last.m ? d.m > last.m : d.d > last.d) last = d;
        }
        age = (today.y - last.y) * 12 + (today.m - last.m);
        if (age < std::max<int64_t>(1, (int64_t)num(st, "EveryMonths"))) return;
    }
    if ((int64_t)held_airports(p).size() < std::max<int64_t>(2, (int64_t)num(st, "MinAirports"))) return;
    double dc = 5000;
    if (const Value* ms = get(config(), "MarketStudy")) if (ms->type() == Value::Obj) if (const Value* v = get(*ms, "DetailedCost")) dc = v->as_double();
    double price = (double)py_round_int(dc * price_level(today.y));
    double spare = num(at(S("players"), p), "Cash") - cash_floor(p);
    if (price > num(st, "MaxShare") * spare) return;
    std::string why = (!studies.empty() ? player_name(p) + "'s latest route study is " + std::to_string(age) + " months old" : player_name(p) + " has no route study") +
                      "; it costs " + fmt_money(price) + " of " + fmt_money(std::max(0.0, spare)) + " above the reserve";
    std::string text = "buy a route study for " + fmt_money(price);
    if (md == "suggest") {
        if (!skipped_q(p, key)) {
            std::string did = log_decision(p, "RouteStudy", md, Value(p), text, "proposed", why);
            std::string cap = text; cap[0] = (char)toupper((unsigned char)cap[0]);
            suggest(p, key, "RouteStudy", cap, Value(Object()), did);
        }
        return;
    }
    std::string res = buy_route_study(p);
    std::string did = log_decision(p, "RouteStudy", md, Value(p), text, res, why);
    if (res.rfind("Rejected", 0) != 0) tell(p, "Policy: " + res, did);
}

}  // namespace asim
