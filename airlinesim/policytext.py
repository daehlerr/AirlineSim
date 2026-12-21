"""policytext.py -- build 46 (to-do 107): a policy that accounts for every order, and old policies read in today's orders.

A valid policy (Richard, 26 Oct 2026: "I want everything to be well-defined at all times"):
  1. every order appears, with its mode, even when it is off;
  2. each order appears in one place only: outside the if blocks, or inside one block (nothing overrides anything);
  3. an order inside a block appears in every branch of that block, and every block has an else;
  4. a line gives the whole order: its mode and settings; a setting left out takes its default (the text written back
     shows every setting);
  5. nested blocks follow the same rules inside their branch; several Buy also lines count as one order.
check() lists what breaks the rules and gives the text with the fix inserted and marked, for the player to check
(Richard: "offer to insert it with default values which the user can then tweak ... This would help train the user").

convert_old() rewrites the buying orders of builds 39-45 (Cash floor, Fleet mix, Buy mix, Order aircraft rules and the
statements do_not_buy_short_haul / do_not_buy_long_haul) as Reserve, Spend, Mix and Choose, in the same place (outside the
blocks, or in the same branch), and says what each became or that it was dropped.
"""
import re

from . import data as D
from . import policy as POL

OLD_KEYS = ("CashFloor", "FleetMix", "BuyMix", "OrderAircraft")
ADDED = "# added: %s (check the values)"
# what each order does, in a few words, for the line the fix adds
SHORT = {"BuyFirst": "Buy these first buys airports from your list", "Gateways": "Gateways buys the stepping stones of long-haul routes",
         "BuyAlso": "Buy also lists more airports", "ExpandByRange": "Expand by range buys the airport whose best new route pays most",
         "Reserve": "Reserve is the cash always kept back from aircraft purchases",
         "Spend": "Spend orders aircraft on the days listed while cash above the reserve allows",
         "Mix": "Mix is the share of purchases short haul and long haul", "Choose": "Choose picks the type to buy",
         "TrimLosers": "Trim losers moves, then sells, aircraft that keep losing money",
         "Replace": "Replace trades aircraft for a newer type", "RouteIdle": "Route every idle aircraft puts idle aircraft to work",
         "Serve": "Serve keeps an aircraft on a route to each city listed",
         "Rebalance": "Rebalance moves aircraft off crowded routes", "ImproveRoutes": "Improve routes changes a stop when clearly better",
         "Spacing": "Spacing spaces a route's aircraft evenly"}


def _first_word(s):
    w = POL._tokens(s)
    return w[0] if w else ""


def line_key(s, old=False):
    """the order a line of policy text sets (None for names, groups and conditions); "stmt" for an old statement"""
    if re.match(r"(?i)name\s*[=:]", s) or POL._GROUP.match(s):
        return None
    w = POL._norm(_first_word(s))
    if old and w in POL.STATEMENTS:
        return "stmt"
    return POL._order_keys(old=old).get(w)


def has_old(text):
    for line in (text or "").splitlines():
        s = line.split("#", 1)[0].strip()
        if s and line_key(s, old=True) in OLD_KEYS + ("stmt",):
            return True
    return False


def scan(lines):
    """for each line: (kind, scope, block). kind: blank, if, elif, else, end or line. scope: the branch the line is in, as
    a tuple of (block number, branch number) from the outside in (() outside every block); for if, elif, else and end the
    scope the block itself sits in. block: the block number of an if, elif, else or end line"""
    out, stack, nb = [], [], 0
    for line in lines:
        s = line.split("#", 1)[0].strip()
        if not s:
            out.append(("blank", tuple(stack), None))
        elif POL._IF.match(s) and not POL._ELSEIF.match(s):
            nb += 1
            out.append(("if", tuple(stack), nb))
            stack.append((nb, 0))
        elif (POL._ELSEIF.match(s) or POL._ELSE.match(s)) and stack:
            b, k = stack.pop()
            out.append(("elif" if POL._ELSEIF.match(s) else "else", tuple(stack), b))
            stack.append((b, k + 1))
        elif POL._END.match(s) and stack:
            b, _ = stack.pop()
            out.append(("end", tuple(stack), b))
        else:
            out.append(("line", tuple(stack), None))
    return out


def _indent(line):
    return line[:len(line) - len(line.lstrip())]


# ---------- old buying orders (builds 39-45) ----------
def _old_line(s, n):
    """(key, mode, settings) of an old buying-order line, or of a statement ("stmt", "short"/"long")"""
    w = POL._tokens(s)
    k = line_key(s, old=True)
    if k == "stmt":
        return ("stmt", "act", {"No": "long" if "long" in POL._norm(w[0]) else "short"})
    rest = w[1:]
    md = "act"
    if rest and "=" not in rest[0] and rest[0].lower() in POL.MODES:
        md = rest[0].lower()
        rest = rest[1:]
    st = {k2: v for k2, v, _ in POL.OLD_BY_KEY[k]["Settings"]}
    POL._read_settings(k, rest, n, [], st)
    return (k, md, st)


def _num(v):
    return POL._setting_text(float(v))


def _convert_scope(items):
    """today's lines for the old buying lines of one scope, and the notes of what each became"""
    out, notes = [], []
    cf = [x for x in items if x[0] == "CashFloor"]
    fm = [x for x in items if x[0] == "FleetMix"]
    bm = [x for x in items if x[0] == "BuyMix"]
    rules = [x for x in items if x[0] == "OrderAircraft" and x[1] != "off"]
    stm = [x for x in items if x[0] == "stmt"]
    if cf:
        _, md, st = cf[-1]
        out.append("Reserve %s amount=%s months=%s" % (md, _num(st["Amount"]), _num(st["Months"])))
        notes.append("CashFloor became Reserve (it no longer holds back landing rights)")
    mix, mmode = None, None
    if bm and bm[-1][1] != "off":
        mix, mmode = (bm[-1][2]["Short"], bm[-1][2]["Long"]), bm[-1][1]
        notes.append("BuyMix became Mix (wait=on: it saves up for the kind due)")
    elif fm and fm[-1][1] != "off" and (fm[-1][2]["Short"] or fm[-1][2]["Long"]):
        mix, mmode = (fm[-1][2]["Short"], fm[-1][2]["Long"]), fm[-1][1]
        notes.append("FleetMix's shares became Mix: shares of purchases from now on; at the fleet limit the fleet is brought to them "
                     "with no question (over_share and its sell_down are dropped)")
    no_short = any(x[2].get("NoShort") for x in fm if x[1] != "off") or any(x[2]["No"] == "short" for x in stm)
    no_long = any(x[2].get("NoLong") for x in fm if x[1] != "off") or any(x[2]["No"] == "long" for x in stm)
    if rules:
        roles, types, ranked, big = set(), [], False, False
        for _, _, st in rules:
            if st["Type"].lower() in ("best", "biggest_profit"):
                ranked = True
                big = big or st["Type"].lower() == "biggest_profit"
                roles |= {st["Role"]} if st["Role"] in ("short", "long") else {"short", "long"}
            else:
                if st["Type"] not in types:
                    types.append(st["Type"])
                roles.add(D.aircraft_role(st["Type"]) if S_has_type(st["Type"]) else "long")
        if mix is None:
            if roles == {"short"}:
                mix = (100.0, 0.0)
            elif roles == {"long"}:
                mix = (0.0, 100.0)
            else:
                mix = (50.0, 50.0)
                notes.append("Order aircraft rules for both kinds became Mix short=50 long=50: check the shares")
        mmode = mmode or ("act" if any(x[1] == "act" for x in rules) else "suggest")
        days = set()
        every = False
        for _, _, st in rules:
            d = {int(x) for x in re.findall(r"\d+", st["Days"] or "")}
            every = every or not d
            days |= d
        cap = [int(st["MaxOnOrder"]) for _, _, st in rules]
        out.append("Spend %s share=1 days=%s max_on_order=%d per_aircraft=0" % (
            "act" if any(x[1] == "act" for x in rules) else "suggest", "" if every else ",".join(str(x) for x in sorted(days)),
            max(cap) if all(cap) else 0))
        mp = [st["MinProfit"] for _, _, st in rules]
        out.append("Choose %s payback_months=%s types=%s min_profit=%s" % (
            "act" if any(x[1] == "act" for x in rules) else "suggest", "24" if ranked and not big else ("999" if ranked else "60"),
            "all" if ranked else ", ".join(types), "any" if "any" in mp else _num(min(float(x) for x in mp))))
        notes.append("Order aircraft rules became Spend, Mix and Choose (type=best: payback_months=24; biggest_profit: 999; a "
                     "named type: types=)")
        gone = sorted({POL._snake(k) for _, _, st in rules for k, v, _ in POL.OLD_BY_KEY["OrderAircraft"]["Settings"]
                       if k in ("CashFloor", "CashAbove", "UntilCash", "FleetShare", "Count") and st.get(k) != v})
        if gone:
            notes.append("dropped from Order aircraft: %s (one Reserve for all purchases; Mix wait=on saves up for the kind due; "
                         "stages go in if blocks)" % ", ".join(gone))
    if mix is not None or no_short or no_long:
        sh, lo = mix or (50.0, 50.0)
        if no_short and not no_long:
            sh, lo = 0.0, 100.0
        elif no_long and not no_short:
            sh, lo = 100.0, 0.0
        if no_short or no_long:
            notes.append("do not buy short haul / long haul became Mix short=%s long=%s" % (_num(sh), _num(lo)))
        out.append("Mix %s short=%s long=%s wait=on max_traded_per_month=0" % (mmode or "act", _num(sh), _num(lo)))
    return out, notes


def S_has_type(t):
    from .state import S
    return bool(S.data) and t in S.data.get("AircraftTypes", {})


def convert_old(text):
    """(text in today's orders, notes): each scope's old buying lines replaced, where the first of them was, by Reserve,
    Spend, Mix and Choose lines"""
    lines = POL._join_wrapped((text or "").splitlines())
    sc = scan(lines)
    groups, notes = {}, []
    for i, (kind, scope, _) in enumerate(sc):
        if kind != "line":
            continue
        s = lines[i].split("#", 1)[0].strip()
        k = line_key(s, old=True)
        if k in OLD_KEYS or k == "stmt":
            groups.setdefault(scope, []).append((i, _old_line(s, i + 1)))
        elif k == "Replace" and re.search(r"(?i)\balternate\s*=", s):
            notes.append("line %d: Replace's alternate is dropped (Mix decides the kind)" % (i + 1))
    gone = set()
    for scope, items in groups.items():
        new, why = _convert_scope([x for _, x in items])
        ind = _indent(lines[items[0][0]])
        lines[items[0][0]] = "\n".join(ind + x for x in new)
        if not new:
            gone.add(items[0][0])
        for i, _ in items[1:]:
            gone.add(i)
        where = "line %d" % (items[0][0] + 1) if len(items) == 1 else "lines %s" % ", ".join(str(i + 1) for i, _ in items)
        notes += ["%s: %s" % (where, w) for w in why]
    return "\n".join(x for i, x in enumerate(lines) if i not in gone), notes


# ---------- the rules of a valid policy ----------
def _branch_name(kind):
    return {"if": "then branch", "elif": "else if branch", "else": "else branch"}[kind]


def _layout(lines):
    """blocks as {number: {"Scope", "If", "Heads": [(line index, kind)], "End"}} and order lines as [(index, key, scope)]"""
    sc = scan(lines)
    blocks, orders = {}, []
    for i, (kind, scope, b) in enumerate(sc):
        if kind == "if":
            blocks[b] = {"Scope": scope, "If": i, "Heads": [(i, "if")], "End": None}
        elif kind in ("elif", "else"):
            blocks[b]["Heads"].append((i, kind))
        elif kind == "end":
            blocks[b]["End"] = i
        elif kind == "line":
            k = line_key(lines[i].split("#", 1)[0].strip())
            if k:
                orders.append((i, k, scope))
    return blocks, orders


def _in(scope, b, k=None):
    """the scope lies inside block b (branch k when given)"""
    return any(x[0] == b and (k is None or x[1] == k) for x in scope)


def _default_line(key):
    o = POL.ORDER_BY_KEY[key]
    return " ".join([key, "off"] + POL._settings_text(o, POL.default_settings(key)))


def _merged(key, outside, inside):
    """build 41-45's meaning of a line outside the blocks and a branch's line for the same order: the branch's line changes
    the mode and the settings it names"""
    scratch = POL.blank_policy("")
    POL._apply_line(scratch, outside, 0, [])
    POL._apply_line(scratch, inside, 0, [])
    x = scratch["Orders"][key]
    return " ".join([key, x["Mode"]] + POL._settings_text(POL.ORDER_BY_KEY[key], x["Settings"]))


def _one_pass(lines, allow_missing):
    """(problems, insertions [(before index, lines)], replacements {index: text or None}, notes) for one look at the text"""
    blocks, orders = _layout(lines)
    probs, ins, repl, notes = [], [], {}, []
    for b, x in blocks.items():
        if x["End"] is None:
            return ["line %d: if without end if" % (x["If"] + 1)], [], {}, []
    by = {}
    for i, k, scope in orders:
        by.setdefault(k, []).append((i, scope))
    pos_ok = [(i, k) for i, k, scope in orders if not scope]
    first_if = min([x["If"] for x in blocks.values() if not x["Scope"]] or [len(lines)])
    for o in POL.ORDERS:
        k = o["Key"]
        places = by.get(k, [])
        if not places:
            # 1. every order appears: added off, with its defaults, at its usual place outside the blocks
            later = [i for i, kk in pos_ok if POL.ORDERS.index(POL.ORDER_BY_KEY[kk]) > POL.ORDERS.index(o)]
            at = min(later) if later else (max([i for i, _ in pos_ok]) + 1 if pos_ok else first_if)
            ins.append((at, [ADDED % SHORT.get(k, o["Title"]), _default_line(k)]))
            if not allow_missing:
                probs.append("%s (%s) is missing: every order must be listed, even when it is off" % (o["Title"], k))
            else:
                notes.append("%s was added, off (an order the policy did not have)" % o["Title"])
            continue
        outside = [i for i, scope in places if not scope]
        tops = sorted({scope[0][0] for _, scope in places if scope})
        if not o.get("Rules") and len(outside) > 1:
            probs.append("line %d: %s appears twice outside the if blocks (lines %d and %d): keep one" % (
                outside[1] + 1, k, outside[0] + 1, outside[1] + 1))
        if outside and tops:
            # 2. one place only: the line outside goes into every branch of the block, merged with the branch's own line
            b = tops[0]
            probs.append("line %d: %s is set both outside the if blocks (line %d) and inside the if at line %d: put it in one "
                         "place (the fix moves it into the block, with the branch's settings where a branch has its own)" % (
                             blocks[b]["If"] + 1, k, outside[0] + 1, blocks[b]["If"] + 1))
            out_lines = [lines[i].split("#", 1)[0].strip() for i in outside]
            for i in outside:
                repl[i] = None
            heads = blocks[b]["Heads"]
            for hk, (hi, hkind) in enumerate(heads):
                end = heads[hk + 1][0] if hk + 1 < len(heads) else blocks[b]["End"]
                mine = [i for i, scope in places if _in(scope, b, hk)]
                ind = _indent(lines[hi]) + "  "
                if o.get("Rules"):
                    ins.append((hi + 1, [ind + x for x in out_lines]))
                elif mine:
                    for i in mine:
                        repl[i] = _indent(lines[i]) + _merged(k, out_lines[0], lines[i].split("#", 1)[0].strip())
                else:
                    ins.append((end, [ind + out_lines[0]]))
            if not any(hkind == "else" for _, hkind in heads):
                ind = _indent(lines[heads[0][0]])
                ins.append((blocks[b]["End"], [ind + "else", ind + "  " + out_lines[0]]))
            return probs, ins, repl, notes
        if len(tops) > 1:
            probs.append("line %d: %s is set in two if blocks (lines %d and %d): put it in one" % (
                blocks[tops[1]]["If"] + 1, k, blocks[tops[0]]["If"] + 1, blocks[tops[1]]["If"] + 1))
    # 3. in every branch, and an else in every block
    for b, x in sorted(blocks.items()):
        inner = {k: [(i, scope) for i, scope in ps if _in(scope, b)] for k, ps in by.items()}
        inner = {k: v for k, v in inner.items() if v}
        heads = x["Heads"]
        ind = _indent(lines[heads[0][0]])
        for hk, (hi, hkind) in enumerate(heads):
            end = heads[hk + 1][0] if hk + 1 < len(heads) else x["End"]
            for k, ps in inner.items():
                mine = [i for i, scope in ps if _in(scope, b, hk)]
                if not POL.ORDER_BY_KEY[k].get("Rules"):
                    direct = [i for i, scope in ps if scope and scope[-1] == (b, hk)]
                    if len(direct) > 1:
                        probs.append("line %d: %s appears twice in the %s at line %d: keep one" % (
                            direct[1] + 1, k, _branch_name(hkind), hi + 1))
                if mine:
                    continue
                src = [i for i, scope in ps]
                srcb = next(s2 for s2 in (scope for _, scope in ps))
                same = [i for i, scope in ps if scope == srcb]
                probs.append("line %d: %s is in the if block at line %d but not in its %s (line %d): every branch must say what "
                             "the order does (the fix copies the line from another branch)" % (hi + 1, k, x["If"] + 1, _branch_name(hkind), hi + 1))
                ins.append((end, [ADDED % ("copied from line %d" % (src[0] + 1))] + [ind + "  " + lines[i].split("#", 1)[0].strip() for i in same]))
        if not any(hkind == "else" for _, hkind in heads) and inner:
            probs.append("line %d: the if at line %d has no else: add one, so that what its orders do is said for every case "
                         "(the fix adds an else with the then branch's lines)" % (x["If"] + 1, x["If"] + 1))
            first_end = heads[1][0] if len(heads) > 1 else x["End"]
            body = [lines[i] for i in range(heads[0][0] + 1, first_end) if lines[i].split("#", 1)[0].strip()]
            ins.append((x["End"], [ind + "else", ADDED % "the then branch's lines, for every other case"] + body))
    return probs, ins, repl, notes


def _apply(lines, ins, repl):
    out = []
    at = {}
    for i, ls in ins:
        at.setdefault(i, []).extend(ls)
    for i, line in enumerate(lines):
        out += at.get(i, [])
        if i in repl:
            if repl[i] is not None:
                out.append(repl[i])
            continue
        out.append(line)
    out += at.get(len(lines), [])
    return out


def check(text, allow_missing=False):
    """(problems, fixed text, notes): problems with the rules above in the text as written; the text with every fix the
    game can make inserted and marked (several passes, so a fix that needs another is made too); notes: orders added off
    when allow_missing (an old policy)"""
    lines = POL._join_wrapped((text or "").splitlines())
    first, notes = None, []
    for _ in range(8):
        probs, ins, repl, nt = _one_pass(lines, allow_missing)
        if first is None:
            first = probs
            notes = nt
        else:
            # what a later look finds is said too, without line numbers (they are those of the text partly fixed)
            for x in probs:
                x = re.sub(r" \(line \d+\)| at line \d+|^line \d+: ", "", x)
                if x not in first:
                    first.append(x)
        if not ins and not repl:
            break
        lines = _apply(lines, ins, repl)
    return first, "\n".join(lines), notes


def orders_in_blocks(pol):
    """the orders the policy's if blocks set (build 46: they are set nowhere else)"""
    out = set()
    for b in pol.get("Blocks") or []:
        for line in b.splitlines():
            s = line.split("#", 1)[0].strip()
            k = line_key(s) if s else None
            if k:
                out.add(k)
    return out
