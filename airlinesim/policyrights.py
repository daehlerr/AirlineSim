"""policyrights.py -- the policy's landing-rights orders and its reserve (build 39, policy phase 3: to-do 54 and the
design's orders Buy these first, Gateways, Expand by range; build 46: Reserve in place of Cash floor).

The rights orders choose the airline's pick at its turn in the monthly draft (ai.landing_rights_draft), one airport a
month, in this order: Buy these first, then Gateways, then the Buy also lists (build 44), then Expand by range. The
first order that buys (or proposes) an airport ends the month's turn. Nothing is chosen when the player has already queued a purchase for the draft.

  Buy these first  the player's list of entries, tried in order every month. An entry (NYC, WAS) buys the first of its
                   airports the airline does not hold that has a free slot, and is then done (an entry whose airports
                   are all held is done too). An entry ((A, B, C)) buys every one of them, one per month, before the next
                   entry. An entry that can buy nothing this month passes the month on to the next entry and is tried
                   first again next month; with Alert, (NYC, WAS, Alert), it stops the clock and asks the player instead
                   (the month's purchase is then left to the player), only the first time it is stuck (build 43: an
                   entry's Alert is used up until its own text changes; AlertAlways asks every month it is stuck).
                   AskWhenDone asks once when the list can buy nothing more (build 43: done entries, or entries whose
                   airports are all full).
  Buy also         (build 44, to-do 94) more lists, one a line, each like Buy these first with its own progress, tried
                   after Gateways in the order written: a later list buys only when those before it can buy nothing.
  Gateways         chains of stepping stones bought in chain order from a given month, whether or not an aircraft can
                   reach them yet. A full airport is reported once and passed over.
  Expand by range  the airport within the airline's reach (its longest range, aircraft on order counted) whose best new
                   route promises the most profit per month, less a twelfth of its price. Build 47 (to-do 109): a pair is
                   valued only with types an aircraft of which can get there from the home base through the airline's
                   airports; an airport no aircraft of the airline can get to is passed over (the log names them).
  Reserve          (build 46, to-do 107) guards the aircraft purchases the policy makes: cash less what is committed
                   today, less the price, must stay at or above Amount plus Months times last month's operating costs.
                   Landing rights are not held back by it: they are bought whenever cash covers their price.

Suggest mode proposes the airport in Waiting for you; OK buys it (if it is still free) as an ordinary purchase.
"""
import re

from .state import S
from .util import cfg, current_month_index, current_date, current_year, distance, computer_q, fmt_money, date_string, home_base
from . import data as D
from . import advice as ADV
from . import actions as A
from . import policy as POL
from . import taxes as TX
from . import regional as RG
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


# ---------- the reserve ----------
def cash_floor(p):
    """build 46 (to-do 107): the Reserve, dollars the policy keeps back from aircraft purchases: 0 when Reserve is off.
    Build 47 (to-do 105): plus CashShare of cash; with Largest the largest of the parts, not their sum; with PriceLevel the
    amount grows with prices (the computers' reserve: amount=5000 price_level=on months=0.15 cash_share=0.2 largest=on)"""
    if POL.mode(p, "Reserve") == "off":
        return 0.0
    from . import reports as RP
    st = POL.settings(p, "Reserve")
    cost = RP.month_totals(p, current_month_index() - 1)["Cost"]
    amount = float(st["Amount"]) * (D.price_level(current_year()) if st.get("PriceLevel") else 1.0)
    if st.get("Largest"):
        return max(amount, float(st.get("CashShare", 0.0)) * S.players[p]["Cash"], float(st["Months"]) * cost)
    out = amount + float(st["Months"]) * max(0.0, cost)
    if st.get("CashShare"):
        out += float(st["CashShare"]) * S.players[p]["Cash"]
    return out


def spendable(p):
    """cash the policy may spend on aircraft today: cash less what today's queued purchases cost, less the reserve, less
    (build 53) the income tax owed for the quarter, less (build 55, to-do 143) the tax on this month's income so far"""
    return S.players[p]["Cash"] - A.committed_cash(p) - cash_floor(p) - tax_held(p)


def free_cash(p):
    """build 46: cash the policy may spend on landing rights today: the Reserve does not hold them back (build 53: the
    income tax owed does)"""
    return S.players[p]["Cash"] - A.committed_cash(p) - tax_held(p)


def tax_held(p):
    """income tax the policy keeps back: the tax owed, and (build 55, to-do 143) the tax building up this month unless
    (build 56, to-do 157) the Reserve's hold_tax is off"""
    held = TX.owed(p)
    if POL.settings(p, "Reserve").get("HoldTax", True):
        held += TX.accrued(p)
    return held


# ---------- the draft turn ----------
def rights_on(p):
    return any(POL.mode(p, k) != "off" for k in POL.RIGHTS_ORDERS)


def draft_turn(p):
    """the airline's turn in today's draft: the rights orders in order until one buys, proposes or asks. Build 43 (86b):
    when every rights order that is on finds nothing, the clock stops and asks once, until the airline's airports change.
    Build 48 (to-do 117, Richard): it stops only the first time in the game, and then sends a message each month that
    leaves the clock running; Expand by range's ask_when_none=never sends the message even the first time, and (build
    52, to-do 124) ask_when_none=always stops the clock and asks every month it happens"""
    pl = S.players[p]
    if A.bought_rights_this_month_q(p) or "RedDeadline" in pl:
        return
    # to-do 497 (replaces build 74q's stop): the game's last day does not stop a policy buying rights
    asks = pl.get("PolicyAsk", 0)
    for key, fn in (("BuyFirst", buy_first), ("Gateways", gateways), ("BuyAlso", buy_also), ("ExpandByRange", expand_by_range)):
        if POL.mode(p, key) != "off" and fn(p):
            return                                # bought, proposed, waiting for cash, or asked
    if pl.get("PolicyAsk", 0) > asks:             # Buy these first asked already (its list can buy nothing more):
        pl["PolicyNoBuyStopped"] = True           # that was the stop, so later months only send the message
        return
    on = [POL.ORDER_BY_KEY[k]["Title"] for k in POL.RIGHTS_ORDERS if POL.mode(p, k) != "off"]
    if not on or computer_q(p) or pl.get("PolicyNoBuyMonth") == current_month_index():
        return
    pl["PolicyNoBuyMonth"] = current_month_index()
    wait = pl.get("PolicyExpandWaits") or [None, []]
    if wait[0] == current_month_index() and POL.mode(p, "ExpandByRange") != "off":
        # build 75g (Richard 16 Nov 2026: his airline on Coverage held 10 airports to the computers' 20, and the message said
        # Expand by range found nothing to buy): rank=coverage was waiting for aircraft to serve the airports it held
        # already. Say so, with what serves them; the clock does not stop for it
        what = ("Expand by range (rank=coverage) is waiting, not out of airports: %d airports you hold have no aircraft serving "
                "them yet (%s), and it buys again when no more than %d wait" % (
                    len(wait[1]), ", ".join(wait[1][:8]) + (", ..." if len(wait[1]) > 8 else ""), COVERAGE_MAX_WAITING))
        text = what + ". Put aircraft on routes to them (Serve does this with idle aircraft), or buy aircraft that reach them."
        did = POL.log_decision(p, "Policy", "act", "draft", "tell", "told", what)
        POL.tell(p, text, did)
        return
    what = "none of your landing-rights orders (%s) found an airport to buy this month" % ", ".join(on)
    hint = ("add airports to your lists, or widen Expand by range" if POL.mode(p, "ExpandByRange") != "off"
            else "add airports to your lists, or turn on Expand by range")
    nothing = pl.get("PolicyExpandNone") or [None, ""]
    if nothing[0] == current_month_index() and POL.mode(p, "ExpandByRange") != "off":
        # build 59 (item 21): Expand by range found airports, but every route to them loses
        what += " (%s)" % (nothing[1][0].lower() + nothing[1][1:])
        hint = "add airports to your lists"
    text = what[0].upper() + what[1:] + ": " + hint + ", or buy one yourself."
    when = POL.settings(p, "ExpandByRange").get("AskWhenNone", "once")
    if when == "always":
        pl["PolicyNoBuyStopped"] = True
        did = POL.log_decision(p, "Policy", "act", "draft", "stop and ask", "asked", what)
        POL.ask(p, text + " The clock stops for this every month it happens (ask_when_none=always).", did)
    # a game saved by build 47 or earlier that asked already ("PolicyNoBuyAsked") counts as stopped once
    elif when != "never" and not pl.get("PolicyNoBuyStopped") and "PolicyNoBuyAsked" not in pl:
        pl["PolicyNoBuyStopped"] = True           # the clock stops for this only once in a game
        did = POL.log_decision(p, "Policy", "act", "draft", "stop and ask", "asked", what)
        POL.ask(p, text + " The clock stops for this only this once; from now on it is a message each month that "
                "leaves the clock running.", did)
    else:
        did = POL.log_decision(p, "Policy", "act", "draft", "tell", "told", what)
        POL.tell(p, text, did)


def _state(p, also=None):
    """progress of Buy these first, or (build 44) of Buy also list number also (1, 2, ...)"""
    if also:
        return S.players[p].setdefault("PolicyBuyAlso", {}).setdefault(str(also), {"Done": {}, "Asked": False})
    return S.players[p].setdefault("PolicyBuyFirst", {"Done": {}, "Asked": False})


def _full_q(p, code):
    return not A.rights_held_q(p, code) and A.slots_used(code) >= RG.slots(code)


def _why_not(p, code):
    if A.rights_held_q(p, code):
        return "held"
    if not D.airport_open_q(code, current_year()):
        return "not open yet"
    if _full_q(p, code):
        return "full"
    return "not for sale"


def _buy(p, key, code, reason, subject, plan=None, md=None):
    """buys (act) or proposes (suggest) landing rights at code for order key (md: the mode of a Buy also list). Gives True
    when the month's turn is used: bought, proposed, or waiting for cash (the order waits for cash rather than
    buying something cheaper)"""
    md = md or POL.mode(p, key)
    price = D.landing_rights_price(code)
    text = "buy landing rights at %s for %s" % (D.airport_label(code), fmt_money(price))
    # to-do 497: a policy buys rights without regard to the game's last day (the game can be carried on from its
    # last save); the Airports page still warns a player who buys by hand
    if free_cash(p) < price:
        mk = "PolicyCashWait"
        if S.players[p].get(mk) != current_month_index():
            S.players[p][mk] = current_month_index()
            why = "not enough cash (%s needed)" % fmt_money(price)
            did = POL.log_decision(p, key, md, subject, text, "waiting: " + why, reason)
            POL.tell(p, "Policy: landing rights at %s wait: %s." % (code, why), did)
        return True
    if md == "suggest":
        did = POL.log_decision(p, key, md, subject, text, "proposed", reason)
        POL._suggest(p, "Rights|" + code, key, text[0].upper() + text[1:],
                     dict(plan or {}, Airport=code, Month=current_month_index()), did)
        return True
    res = A.buy_landing_rights(p, code)
    if res.startswith("Queued"):
        did = POL.log_decision(p, key, md, subject, text, "queued", reason)
        POL.tell(p, "Policy: %s (%s)." % (text, reason), did)
        return True
    POL.log_decision(p, key, md, subject, text, "not done: " + res, reason)
    return False


# ---------- Buy these first ----------
def _entry_keys(entries):
    """build 40: an entry's done state is kept under its text (and which copy of that text it is), not its place in the
    list, so deleting or adding an entry does not make the entries after it forget what they bought (build 39 used
    "place:text")"""
    seen, out = {}, []
    for e in entries:
        seen[e["Text"]] = seen.get(e["Text"], 0) + 1
        out.append(e["Text"] if seen[e["Text"]] == 1 else "%s#%d" % (e["Text"], seen[e["Text"]]))
    return out


def _old_key(k):
    m = re.match(r"^\d+:(.*)$", k)
    return m.group(1) if m else k


def buy_first(p):
    return _buy_list(p, "BuyFirst", POL.mode(p, "BuyFirst"), POL.settings(p, "BuyFirst"), _state(p), "Buy these first")


def buy_also(p):
    """build 44 (to-do 94): the Buy also lists in the order written, until one buys, proposes or asks"""
    for i, r in enumerate(POL.policy_of(p)["Orders"]["BuyAlso"].get("Rules") or [], start=1):
        if r["Mode"] != "off" and _buy_list(p, "BuyAlso", r["Mode"], r["Settings"], _state(p, i), "Buy also list %d" % i, i):
            return True
    return False


def _buy_list(p, key, md, st, state, label, also=None):
    """one list of entries (Buy these first, or a Buy also list): True when the month's turn is used"""
    pol = POL.policy_of(p)
    entries = POL.list_entries(st.get("List", ""), pol.get("Groups"))
    sub = "" if not also else "list %d " % also
    ekeys = _entry_keys(entries)
    keys = set(ekeys)
    done = {_old_key(k): c for k, c in state["Done"].items()}
    # an entry's purchase that did not go through (cash, a slot taken) is tried again
    state["Done"] = {k: c for k, c in done.items() if k in keys and (c == "" or A.rights_held_q(p, c))}
    # build 43 (78.2): entries whose Alert once has been used, kept by the entry's text like Done
    alerted = state["Alerted"] = [k for k in state.get("Alerted", []) if k in keys]
    left, stuck = 0, []
    for i, e in enumerate(entries, start=1):
        k = ekeys[i - 1]
        if k in state["Done"]:
            continue
        unheld = [c for c in e["Airports"] if not A.rights_held_q(p, c)]
        if not unheld:
            state["Done"][k] = ""
            continue
        free = [c for c in unheld if A.purchasable_q(p, c)]
        if free:
            code = free[0]
            reason = "entry %d of %s, %s: %s" % (
                i, label, e["Text"], "every airport of it, in order" if e["All"] else "its first airport you do not hold that is free")
            skipped = [c + " " + _why_not(p, c) for c in e["Airports"][:e["Airports"].index(code)] if c != code]
            if skipped:
                reason += " (" + ", ".join(skipped) + ")"
            if _buy(p, key, code, reason, sub + "entry %d" % i, {"Entry": k, "All": e["All"], "Also": also}, md):
                if md == "act" and A.queued_actions(p, "BuyRights") and not e["All"]:
                    state["Done"][k] = code
                return True
            continue
        left += 1
        why = ", ".join(c + " " + _why_not(p, c) for c in unheld)
        if all(_full_q(p, c) for c in unheld):
            stuck.append(why)
        if e["Alert"] and not computer_q(p) and (e["Alert"] == "always" or k not in alerted or
                                                 state.get("LastAlert") == "Alert|%d|%s" % (current_month_index(), k)):
            ak = "Alert|%d|%s" % (current_month_index(), k)
            if state.get("LastAlert") != ak:
                state["LastAlert"] = ak
                if k not in alerted:
                    alerted.append(k)
                text = "entry %d of %s, %s, can buy nothing this month (%s)" % (i, label, e["Text"], why)
                did = POL.log_decision(p, key, md, sub + "entry %d" % i, "stop and ask", "asked", text)
                POL.ask(p, text[0].upper() + text[1:] + ": choose this month's landing rights yourself.", did)
            return True
        lk = "Pass|%d|%s" % (current_month_index(), k)
        if state.get("LastPass") != lk:
            state["LastPass"] = lk
            POL.log_decision(p, key, md, sub + "entry %d" % i, "pass the month on",
                             "nothing bought for this entry", "%s: %s; tried first again next month" % (e["Text"], why))
    # build 43 (86a): the list can buy nothing more when every entry is done or stuck on airports that are all full
    if entries and left == len(stuck):
        # build 43: asked once per list: a changed list (an entry added or edited) may ask again
        sig = "|".join(ekeys)
        if state.get("Asked") is True:
            state["Asked"] = sig
        if st.get("AskWhenDone") and state.get("Asked") != sig and not computer_q(p):
            state["Asked"] = sig
            what = ("every entry of %s is done" % label) if not stuck else \
                "%s can buy nothing more: every entry is done or full (%s)" % (label, "; ".join(stuck))
            did = POL.log_decision(p, key, md, sub + "list", "stop and ask", "asked", what)
            POL.ask(p, what[0].upper() + what[1:] + ": extend the list or let the next rights order take over.", did)
            # build 43: the question does not cost the month: the next rights order may still buy today (until build
            # 42 nothing more was bought that month, which delayed gateway chains)
            return False
    else:
        state["Asked"] = False
    return False


def done_entry_note(p, city):
    """build 59 (item 7): when a Buy these first or Buy also entry naming city among other airports in single parentheses
    is already done (it bought another of them), the text that says so and how to write it; else "" """
    pol = POL.policy_of(p)
    lists = [("Buy these first", POL.settings(p, "BuyFirst"), _state(p))]
    for i, r in enumerate(pol["Orders"]["BuyAlso"].get("Rules") or [], start=1):
        lists.append(("Buy also list %d" % i, r["Settings"], _state(p, i)))
    for label, st, state in lists:
        entries = POL.list_entries(st.get("List", ""), pol.get("Groups"))
        for e, k in zip(entries, _entry_keys(entries)):
            got = state.get("Done", {}).get(k)
            if city in e["Airports"] and not e["All"] and len(e["Airports"]) > 1 and got is not None and got != city:
                done = (" (it bought %s)" % got) if got else ""
                return ". The entry %s of %s is already done%s: %s" % (
                    "(" + ", ".join(e["Airports"]) + ")", label, done, POL.single_entry_warning(e, [city]))
    return ""


# ---------- Gateways ----------
def gateways(p):
    st = POL.settings(p, "Gateways")
    fr = st.get("From", "")
    if fr:
        y, m = (int(x) for x in fr.split("-"))
        if (current_date()[0], current_date()[1]) < (y, m):
            return False
    chains = POL.list_entries(st.get("Chains", ""), POL.policy_of(p).get("Groups"))
    told = S.players[p].setdefault("PolicyGatewaysFull", [])
    for i, ch in enumerate(chains, start=1):
        for code in ch["Airports"]:
            if A.rights_held_q(p, code):
                continue
            if A.purchasable_q(p, code):
                reason = "chain %d of Gateways, %s: its next stepping stone you do not hold" % (i, ch["Text"])
                return _buy(p, "Gateways", code, reason, "chain %d" % i)
            if _full_q(p, code) and code not in told:
                told.append(code)
                did = POL.log_decision(p, "Gateways", POL.mode(p, "Gateways"), "chain %d" % i, "pass over " + code, "full",
                                       "both slots at %s are taken; the chain goes on without it" % code)
                POL.tell(p, "Policy: Gateways passes over %s: both its slots are taken." % code, did)
    return False


# ---------- Expand by range ----------
def reach(p):
    """the airline's longest range: aircraft it owns or has on order"""
    types = {a["Type"] for a in A.aircraft_of(p)} | {o["Type"] for o in A.orders_of(p)}
    return max([D.aircraft_type(t)["Range"] for t in types] + [0])


def affordable_types(p, sp):
    """build 47 (to-do 105, the computers' ai_types): the types the airline owns, then the types on sale costing at most sp"""
    out = []
    for t in [a["Type"] for a in A.aircraft_of(p)] + [t for t in D.available_types(current_year()) if D.aircraft_price(t) <= sp]:
        if t not in out:
            out.append(t)
    return out


def affordable_reach(p):
    """the longest range of the types the airline owns or could buy with the cash above the Reserve"""
    return max([D.aircraft_type(t)["Range"] for t in affordable_types(p, spendable(p))] + [0])


COVERAGE_LOSS_MONTHS = 24     # build 62 (to-do 200): rank=coverage counts about two years of the best route's loss
COVERAGE_PAYS = 1e12          # build 62: rank=coverage scores an airport whose route pays back its rights above every other
COVERAGE_MAX_WAITING = 2      # build 62: rank=coverage buys only while at most this many airports held wait to be served


def expand_by_range(p):
    pick = expand_pick(p)
    return pick is not None and _buy(p, "ExpandByRange", pick[0], pick[1], pick[0])


def expand_pick(p):
    """(airport, reason) Expand by range would buy now, or None: the airport whose best new route promises most a month, less a twelfth of its price. Build 47 (to-do 105): with
    estimate=quick the computers' quick estimate (ai.ai_route_profit) values a pair; with reach=affordable the types are
    those owned plus those the cash above the Reserve could still buy after paying for the rights, so the reach is
    worked out for each airport; from_home=off counts a type wherever its range covers the pair; within_reserve=on buys
    only what the cash above the Reserve covers; max_airports (plus per_aircraft for each aircraft owned) caps the airports
    held. The Computer preset sets all of these, which is how the computers chose until build 46"""
    from . import ai as AI
    from . import pricing as PR
    from . import policyfleet as POLF
    st = POL.settings(p, "ExpandByRange")
    own = A.held_airports(p)
    if st.get("MaxAirports"):
        lim = st["MaxAirports"] + st.get("PerAircraft", 0.0) * len(A.aircraft_of(p))
        # to-do 418 (Richard 18 Nov 2026, goal-test rounds 149-150): only usable airports (rights in force, with or without
        # routes or aircraft) count; ones bought and still waiting do not. Until 418 they did, and a Computer airline whose
        # new rights were a year off stopped buying both airports and aircraft for nine months
        usable = A.effective_airports(p)
        if len(usable) >= lim:
            POLF._once(p, "airports", "ExpandByRange", POL.mode(p, "ExpandByRange"), "airports",
                       "%d usable airports, the most allowed (max_airports=%d per_aircraft=%g with %d aircraft; %d more "
                       "bought and still waiting do not count)" % (
                           len(usable), st["MaxAirports"], st.get("PerAircraft", 0.0), len(A.aircraft_of(p)),
                           len(own) - len(usable)))
            return None
    quick = st.get("Estimate") == "quick"
    # to-do 332 (round 118 fix, build 74m): with Route advice off the airline does not value every pair: it picks the
    # Shortlist pairs (a new airport, one of its own) that the rule of thumb puts first and values only those, with the
    # estimate it would use with advice on (Try a route's for estimate=projected). Until 74m it valued every pair by the
    # rule of thumb itself, which runs low on short routes between big cities (SYD-MEL 0.58 of the game's figure), and
    # Asia and Pacific bought no airport in five years
    tryable = None
    affordable = st.get("Reach") == "affordable"
    if st.get("Rank") == "coverage":
        # build 62 (to-do 200): buy no more while airports whose rights can be used already wait to be served: people are
        # served only once an aircraft flies there. Rights not yet usable (the rights delay) do not count: in the trial of
        # 8 Nov they held the purchases back for months
        from . import coverage as CV
        usable = set(A.effective_airports(p))
        waiting = sorted(c for c in set(own) - CV.served_airports(p) if c in usable)
        # build 66 (to-do 213, Richard): an airport no aircraft the airline owns or could buy with the cash above the
        # Reserve can fly to from another airport it holds does not wait to be served: it waits for a longer range (an
        # aircraft on order counts once delivered). In his 1949 game five such airports held back the Asia-Pacific
        # airline's buying while its two DC-3s stood idle and its Viscount was 13 months away
        rng = max([D.aircraft_type(t)["Range"] for t in affordable_types(p, spendable(p))] + [0])
        out_of_reach = [c for c in waiting if not any(o != c and distance(c, o) <= rng for o in own)]
        waiting = [c for c in waiting if c not in out_of_reach]
        if len(waiting) > COVERAGE_MAX_WAITING:
            # build 75g (Richard 16 Nov 2026): the month's message says Expand by range waits, not that it found nothing
            S.players[p]["PolicyExpandWaits"] = [current_month_index(), waiting]
            POLF._once(p, "coverage", "ExpandByRange", POL.mode(p, "ExpandByRange"), "airports",
                       "rank=coverage waits: %d airports whose rights you can use are not served yet (%s); it buys again when no more than "
                       "%d wait%s" % (len(waiting), ", ".join(waiting[:8]) + (", ..." if len(waiting) > 8 else ""), COVERAGE_MAX_WAITING,
                                      ("; not counted, out of reach of every type you own or could buy (%d miles): %s" % (
                                          rng, ", ".join(out_of_reach[:8]) + (", ..." if len(out_of_reach) > 8 else "")))
                                      if out_of_reach else ""))
            return None
    # build 52 (to-do 123, Richard): reach=any looks at every free airport, however far; with rank=population or market
    # it buys the largest one still open, with rank=profit the best one that one of the fleet's types can fly to one of
    # the airline's airports. Regions, MaxPrice, the Reserve and the airport cap still apply
    anywhere = st.get("Reach") == "any"
    from . import methods as MT
    rank = MT.chosen("airport_rank", st.get("Rank", "profit"))
    pays = rank in MT.PAYS_FIRST      # build 75z: ranks that buy only where the best new route pays (profit, hub_profit)
    from_home = st.get("FromHome", True) and not anywhere
    spend = spendable(p) if st.get("WithinReserve") else free_cash(p)
    if not affordable:
        types = sorted({a["Type"] for a in A.aircraft_of(p)} | {o["Type"] for o in A.orders_of(p)})
        rng = reach(p)
        if (not types or rng <= 0) and not (anywhere and not pays):
            return None
    counts = AI.ai_pair_counts()
    # build 47 (to-do 109): a type counts for a pair only when an aircraft of it can get there from the home base
    # through the airline's airports (the reach test new aircraft have had since build 46); until build 46 any type
    # whose range covered the pair's distance did, so a DC-3 valued London-Zurich for an airline based in Atlanta
    legs = {}

    def legs_of(t):
        if t not in legs:
            legs[t] = POLF.reach_legs(own, D.aircraft_type(t)["Range"], home_base(p))
        return legs[t]

    # build 48 (to-do 116): Regions limits where it looks; Rank orders the candidates (to-do 114: PreferUsable first
    # puts those within reach of an airport whose rights are usable now)
    regs = st.get("Regions", "any")
    if regs == "home":
        regs = {D.airport(home_base(p))["Region"]}
    elif regs != "any":
        regs = {x.strip() for x in regs.split(",") if x.strip()}
    usable = [o for o in own if A.rights_effective_q(p, o)] if st.get("PreferUsable", True) and not anywhere else None
    seats = {}
    scored, unreachable = [], []
    over_reserve = 0
    owned_types = sorted({a["Type"] for a in A.aircraft_of(p)})
    # build 74t (to-do 376): only the home base held. Build 74u (goal round 120): only after the game's first month, i.e. an
    # airline made active mid-game; at the start the first pick stays free (Regional North America bought DTT for its
    # DC-3 instead of LAX for a DC-4, ran short of cash and sold every aircraft by 1949)
    first_only = current_month_index() > 1 and not [o for o in own if o != home_base(p)]
    if not ADV.on():
        rmax = rng if not affordable else max([D.aircraft_type(t)["Range"] for t in affordable_types(p, spend)] + [0])
        tryable = {AI.pair_key(c, o) for c, o in ADV.shortlist(
            [(c, o) for c in A.available_airports(p) if regs == "any" or D.airport(c)["Region"] in regs
             for o in own if o != c and distance(c, o) <= rmax])}
    for c in A.available_airports(p):
        if regs != "any" and D.airport(c)["Region"] not in regs:
            continue
        price = D.landing_rights_price(c)
        if st["MaxPrice"] and price > st["MaxPrice"]:
            continue
        if st.get("WithinReserve") and price > spend:
            over_reserve += 1
            continue
        if affordable:
            types = affordable_types(p, spend - price)
            if first_only and owned_types:
                # build 74t (to-do 376, naive bot J2: a computer made active on 1 Jul 1946 bought Cairo first, out of its
                # DC-3's range from Frankfurt, and the DC-3 stood idle for 7 months): the first airport of an airline
                # made active after the first month is one the airline's own aircraft can fly to
                types = [t for t in types if t in owned_types]
            rng = max([D.aircraft_type(t)["Range"] for t in types] + [0])
        lo, hi = float(st["MinShare"]) * rng, float(st["MaxShare"]) * rng
        near = min((distance(c, o) for o in own), default=1e12)
        if not anywhere and not lo - 1e-9 <= near <= hi + 1e-9:
            continue
        best = None
        for t in types:
            r = D.aircraft_type(t)["Range"]
            if from_home:
                if not POLF.reaches_q(legs_of(t), r, c):
                    continue
                others = legs_of(t)
            else:
                others = own
            for o in others:
                if o != c and distance(c, o) <= r:
                    if tryable is not None and AI.pair_key(c, o) not in tryable:
                        continue
                    if quick:
                        if t not in seats:
                            seats[t] = D.seats_from_split(t, S.players[p]["DefaultSplit"])
                        v = AI.ai_route_profit(c, o, t, seats[t], counts.get(AI.pair_key(c, o), 0))
                    else:
                        v = PR.project_new_route(p, c, o, t, 1, counts.get(PR.pair_key(c, o), 0))["Profit"]
                    if best is None or v > best[0]:
                        best = (v, o, t)
        if best is not None or (anywhere and not pays):
            # to-do 433 (Richard 21 Nov 2026): the score is a swappable method (methods.py, slot airport_rank); rank= names it
            sc = MT.call("airport_rank", p, c, best, price, {"t": float(current_year()), "reach": rng}, name=rank)
            near_usable = usable is None or any(distance(c, o) <= rng + 1e-9 for o in usable)
            scored.append((sc, c, best, price, near_usable))
        elif from_home and any(distance(c, o) <= D.aircraft_type(t)["Range"] for o in own for t in types):
            unreachable.append(c)
    # rank=profit buys only where the best new route pays; population and market buy the largest reachable
    losing = [x for x in scored if pays and x[0] <= 0 and x[2] is not None]
    scored = sorted([x for x in scored if not pays or x[0] > 0], key=lambda x: (not x[4], -x[0] * POL.taste(p, x[1])))   # to-do 351: each computer's taste
    if int(st.get("GasStops", 0) or 0) > 0:
        # Richard 19 Nov 2026: gas stops by default in Coverage, but "it would not pay to buy a gas stop before a
        # reachable large market like Los Angeles": a stop waits while an airport within reach has a best new route
        # that pays back its rights within COVERAGE_LOSS_MONTHS months
        if not any(x[2] is not None and x[2][0] * COVERAGE_LOSS_MONTHS >= x[3] for x in scored):
            got = _gas_stop(p, st, own)
            if got:
                return got
    if not scored and losing:
        _expand_found_nothing(p, st, losing, affordable, quick, spend, own, counts)
    note = ""
    if anywhere and (st.get("Far", "any") != "any" or st.get("Bridge")):
        scored, note = _far_and_bridges(p, st, own, scored)
    if not scored and pays and not anywhere:
        # to-do 320 (13 Nov 2026, naive-bot J): no new route to an airport the airline holds pays; look at pairs of two
        # new airports
        got = _pair_of_new_airports(p, st, own, affordable, None if affordable else types, spend, counts, quick, regs, from_home,
                                    legs_of)
        if got:
            return got
    if not scored:
        if over_reserve:
            # build 56 (to-do 156, Richard): say so when within_reserve=on left no airport (until build 55 the decision log
            # said nothing, and a computer airline could go many months without buying, unseen)
            pl = S.players[p]
            POLF._once(p, "reserve", "ExpandByRange", POL.mode(p, "ExpandByRange"), "airports",
                       "no airport within the Reserve (within_reserve=on): %s left to spend above the Reserve (cash %s, less "
                       "the Reserve %s, purchases queued today %s and income tax kept back %s); %d airport%s cost more" % (
                           fmt_money(spend), fmt_money(pl["Cash"]), fmt_money(cash_floor(p)), fmt_money(A.committed_cash(p)),
                           fmt_money(tax_held(p)), over_reserve, "" if over_reserve == 1 else "s"))
        return None
    sc, code, best, price, near_usable = scored[0]
    v, o, t = best or (None, None, None)
    shown = (lambda x: fmt_money(x)) if pays else (lambda x: (
        "%s thousand people, the rights paid back within %d months" % (format(int(round(x - COVERAGE_PAYS)), ","), COVERAGE_LOSS_MONTHS))
        if x >= COVERAGE_PAYS else "%s thousand people per $1 million" % format(round(x, 1), ",")) if rank == "coverage" else (
        (lambda x: "%s thousand people" % format(int(round(x)), ",")) if rank == "population" else (
            (lambda x: "hub value %.2f of the best-connected airport's 1.00" % x) if rank == "hub" else
            (lambda x: "market %s" % format(int(round(x)), ","))))
    if rank == "profit":
        reason = "best new route %s-%s with a %s: about %s per month%s, less a twelfth of the price (%s): %s" % (
            code, o, t, fmt_money(v), " (quick estimate)" if quick else "", fmt_money(price / 12.0), fmt_money(sc))
    elif rank == "hub_profit":
        reason = ("best new route %s-%s with a %s: about %s per month%s, less a twelfth of the price (%s), times %.2f for "
                  "how well connected %s is (rank=hub_profit): %s" % (
                      code, o, t, fmt_money(v), " (quick estimate)" if quick else "", fmt_money(price / 12.0),
                      sc / (v - price / 12.0) if v - price / 12.0 else 1.0, code, fmt_money(sc)))
    elif rank == "coverage":
        reason = "the airport %s that serves most new people for the money (%s; rights %s%s; %srank=coverage)" % (
            "still open anywhere" if anywhere else "it can reach", shown(sc), fmt_money(price),
            (", plus %d months of its best route's loss of %s per month" % (COVERAGE_LOSS_MONTHS, fmt_money(-v))) if best and v < 0 else "",
            "reach=any, " if anywhere else "")
        reason += (", best new route %s-%s with a %s: about %s per month%s" % (code, o, t, fmt_money(v), " (quick estimate)" if quick else "")
                   if best else ", no route to it yet within your aircraft's range")
    else:
        reason = "the %s airport %s (%s; %srank=%s)" % (
            {"population": "largest", "hub": "best-connected"}.get(rank, "biggest market"), "still open anywhere" if anywhere else "it can reach",
            shown(sc), "reach=any, " if anywhere else "", rank)
        reason += (", best new route %s-%s with a %s: about %s per month%s" % (code, o, t, fmt_money(v), " (quick estimate)" if quick else "")
                   if best else ", no route to it yet within your aircraft's range")
    if note.startswith("bridge"):
        # the bridge is not the largest airport open anywhere: say what it is
        reason = note + " (%s)" % shown(sc) + ((", best new route %s-%s with a %s: about %s per month" % (code, o, t, fmt_money(v)))
                                              if best else "")
    elif note:
        reason = note + "; " + reason
    if regs != "any":
        reason += "; regions: " + ", ".join(sorted(regs))
    if usable is not None and not near_usable:
        reason += "; no candidate is within reach of an airport whose rights you can use now"
    elif usable is not None and any(not x[4] for x in scored):
        reason += "; airports near only rights not yet usable come after those near usable ones"
    runners = ["%s (%s)" % (x[1], shown(x[0])) for x in scored[1:4]]
    if runners:
        reason += "; next: " + ", ".join(runners)
    if unreachable:
        reason += "; passed over, in range of one of your airports but out of reach of your aircraft from %s: %s" % (
            home_base(p), ", ".join(sorted(unreachable)[:6]) + (" and %d more" % (len(unreachable) - 6) if len(unreachable) > 6 else ""))
    return code, reason


def _gas_stop(p, st, own):
    """(airport, reason) or None. Richard 19 Nov 2026: his Coverage airline, home New York, held airports across the
    Atlantic that only a Stratocruiser could reach, and never bought Gander or another stop on the way; and for longer
    terms he buys stops so that Viscounts can serve Europe. With gas_stops=N Expand by range first buys a gas stop: an
    airport it does not hold that, with at most N-1 more after it, lets a type reach from the home base an airport the
    airline holds in another region than the home base's (a remote market; within the home region the ordinary choice
    fills the gaps) that this type cannot reach now, where that type would serve it better than every type that reaches it
    already. The types are those owned, on order and (reach=affordable) those the cash above the Reserve could buy.
    Better is the quick estimate (the computers', ai.ai_route_profit) of the best route from that airport to another
    held airport or a stop on the way, per dollar of the aircraft's price (as Choose weighs a type by its payback). The
    type that serves best this way picks the stop: the one that opens the most people (the held airports' populations),
    then the one needing fewer stops, then the cheaper stop. Worked out once a month (again when the airports held
    change)"""
    from . import ai as AI
    from . import policyfleet as POLF
    from . import routeplan as RPL
    pl = S.players[p]
    mi = current_month_index()
    n_max = int(st.get("GasStops", 0) or 0)
    memo = pl.get("PolicyGasStop")
    if memo and memo[0] == mi and memo[1] == len(own):
        got = memo[2]
        return (got[0], got[1]) if got and got[0] in A.available_airports(p) else None
    home = home_base(p)
    home_region = D.airport(home)["Region"]     # a remote market: held airports in another region than the home base's
    types = {a["Type"] for a in A.aircraft_of(p)} | {o["Type"] for o in A.orders_of(p)}
    if st.get("Reach") == "affordable":
        types |= set(affordable_types(p, spendable(p)))
    types = sorted(types)
    spend = spendable(p) if st.get("WithinReserve") else free_cash(p)
    stones = [c for c in A.available_airports(p) if (not st["MaxPrice"] or D.landing_rights_price(c) <= st["MaxPrice"])
              and D.landing_rights_price(c) <= spend]
    own = list(own)
    owned = set(own)
    yr = float(current_year())
    counts = AI.ai_pair_counts()
    split = S.players[p]["DefaultSplit"]

    def paths(r):
        """{held airport out of reach: the stops it needs, in order} for range r, at most n_max stops"""
        cost = {home: (0, 0)}
        prev = {home: None}
        todo = [home]
        nodes = own + stones
        while todo:
            todo.sort(key=lambda x: cost[x])
            x = todo.pop(0)
            cx = cost[x]
            if cx[1] >= RPL.MAX_AIRPORTS - 1:
                continue
            for y in nodes:
                if y == x or distance(x, y) > r:
                    continue
                cy = (cx[0] + (0 if y in owned else 1), cx[1] + 1)
                if cy[0] > n_max:
                    continue
                if y not in cost or cy < cost[y]:
                    cost[y] = cy
                    prev[y] = x
                    if y not in todo:
                        todo.append(y)
        now = POLF.reach_legs(own, r, home)
        out = {}
        for f in own:
            if f in now or f not in cost or D.airport(f)["Region"] == home_region:
                continue
            path, x = [], f
            while x is not None:
                path.append(x)
                x = prev[x]
            path.reverse()
            need = [c for c in path if c not in owned]
            if need:
                # the line flown: from the home base, through the airports on the way, to f
                out[f] = (need, path)
        return out

    def value(t, f, line=None):
        """the quick estimate of type t's best route from f to another held airport within range, or along line (from the
        home base through the airports on the way to f), a month per dollar of t's price"""
        r = D.aircraft_type(t)["Range"]
        seats = D.seats_from_split(t, split)
        vs = [AI.ai_route_profit(f, x, t, seats, counts.get(AI.pair_key(f, x), 0)) for x in own if x != f and distance(f, x) <= r]
        if line:
            vs.append(AI.ai_route_profit(line[0], f, t, seats, counts.get(AI.pair_key(line[0], f), 0), via=line[1:-1]))
        return max(vs) / D.aircraft_price(t) if vs else None

    by_range = {}
    for t in types:
        by_range.setdefault(D.aircraft_type(t)["Range"], []).append(t)
    need_of = {r: paths(r) for r in by_range}
    reach_now = {r: POLF.reach_legs(own, r, home) for r in by_range}
    best = None     # (key, stone, type, targets, stops)
    for t in types:
        r = D.aircraft_type(t)["Range"]
        opened = {}
        for f, (need, line) in need_of[r].items():
            v = value(t, f, line)
            if v is None or v <= 0:
                continue
            # only where t would serve f better than every type that reaches it now
            now = [value(u, f) for u in types if f in reach_now[D.aircraft_type(u)["Range"]]]
            now = [x for x in now if x is not None]
            if now and max(now) >= v:
                continue
            opened.setdefault(need[0], []).append((f, len(need), v))
        if not opened:
            continue
        tv = max(v for fs in opened.values() for _, _, v in fs)
        for g, fs in opened.items():
            people = sum(D.city_population(f, yr) for f, _, _ in fs)
            stops = min(k for _, k, _ in fs)
            key = (-tv, -people, stops, D.landing_rights_price(g))
            if best is None or key < best[0]:
                best = (key, g, t, sorted(f for f, _, _ in fs), stops)
    got = None
    if best:
        _, g, t, fs, stops = best
        got = (g, "gas stop (gas_stops=%d): %s lets a %s (range %s miles) reach %s from %s%s; of your types it would serve %s "
                  "best for its price (the computers' quick estimate)" % (
            n_max, g, t, "{:,}".format(D.aircraft_type(t)["Range"]), ", ".join(fs[:8]) + (" and %d more" % (len(fs) - 8) if len(fs) > 8 else ""),
            home, "" if stops == 1 else ", the first of %d stops it needs" % stops, "it" if len(fs) == 1 else "them"))
    pl["PolicyGasStop"] = [mi, len(own), got]
    return got


PAIR_TOP = 5     # to-do 320: the best pairs by the quick estimate valued with the full one


def _pair_of_new_airports(p, st, own, affordable, types, spend, counts, quick, regs, from_home, legs_of):
    """to-do 320 (13 Nov 2026, naive-bot bot J, a worldwide shuffle): Expand by range values only routes between a new
    airport and one the airline holds, so an airline whose every such route loses never bought again: Computer 3, holding
    only New York, flew nothing from 1946 to 1949 while Bermuda-Houston with a DC-4 would have made about $128,000 per month.
    When no route to its airports pays, it looks at routes between two airports it does not hold: the first one an aircraft
    can reach from the home base, the second within the type's range of it. The best pair whose profit, less a twelfth of
    both rights prices, is above zero: it buys the first airport now; the next month the second scores as an ordinary
    candidate (a paying route to an airport it holds). The quick estimate ranks the pairs and the best PAIR_TOP are valued
    with the full one. Worked out once a month; returns (airport, reason) or None"""
    from . import ai as AI
    from . import pricing as PR
    from . import policyfleet as POLF
    pl = S.players[p]
    mi = current_month_index()
    memo = pl.get("PolicyPairPick")
    if memo and memo[0] == mi:
        got = memo[1]
        return (got[0], got[1]) if got and got[0] in A.available_airports(p) else None
    cands = []
    for c in A.available_airports(p):
        if regs != "any" and D.airport(c)["Region"] not in regs:
            continue
        price = D.landing_rights_price(c)
        if (st["MaxPrice"] and price > st["MaxPrice"]) or price > spend:
            continue
        cands.append((c, price))
    all_types = affordable_types(p, spend) if affordable else types
    if not all_types:
        pl["PolicyPairPick"] = [mi, None]
        return None
    firsts = [(c, pc) for c, pc in cands if not from_home or any(
        POLF.reaches_q(legs_of(t), D.aircraft_type(t)["Range"], c) for t in all_types)]
    seats = {}
    found = []
    for c, pc in firsts:
        for d, pd in cands:
            if d == c or pc + pd > spend:
                continue
            ts = affordable_types(p, spend - pc - pd) if affordable else types
            for t in ts:
                r = D.aircraft_type(t)["Range"]
                if distance(c, d) > r or (from_home and not POLF.reaches_q(legs_of(t), r, c)):
                    continue
                if t not in seats:
                    seats[t] = D.seats_from_split(t, pl["DefaultSplit"])
                v = AI.ai_route_profit(c, d, t, seats[t], counts.get(AI.pair_key(c, d), 0))
                found.append((v - (pc + pd) / 12.0, v, c, d, t, pc + pd))
    found.sort(key=lambda x: (-x[0], x[2], x[3], x[4]))
    best = None
    for sc, v, c, d, t, both in found[:PAIR_TOP]:
        if not quick:
            v = PR.project_new_route(p, c, d, t, 1, counts.get(PR.pair_key(c, d), 0))["Profit"]
            sc = v - both / 12.0
        if sc > 0 and (best is None or sc > best[0]):
            best = (sc, v, c, d, t, both)
    got = None
    if best:
        sc, v, c, d, t, both = best
        got = (c, "no new route to an airport you hold pays, so a pair of new airports (to-do 320): best new route %s-%s "
                  "with a %s: about %s per month%s, less a twelfth of both rights prices (%s): %s; %s now, %s next" % (
                      c, d, t, fmt_money(v), " (quick estimate)" if quick else "", fmt_money(both / 12.0), fmt_money(sc), c, d))
    pl["PolicyPairPick"] = [mi, list(got) if got else None]
    return got


def _expand_found_nothing(p, st, losing, affordable, quick, spend, own, counts):
    """build 59 (item 21, round 6, Richard's yes): Expand by range found airports but every new route to them loses: say so,
    name the best, and suggest reach=affordable only when it is not in use and a type the cash above the Reserve could buy
    would pay; else say no such type pays. Logged once a month; the draft's message uses it"""
    from . import ai as AI
    from . import pricing as PR
    from . import policyfleet as POLF
    pl = S.players[p]
    if pl.get("PolicyExpandNone", [None])[0] == current_month_index():
        return
    sc, code, best, price, _ = max(losing, key=lambda x: x[0])
    v, o, t = best
    msg = ("Expand by range found %d airport%s within reach, but every new route to them loses money: the best is %s-%s with "
           "a %s, about %s per month%s, less a twelfth of the price (%s)" % (
               len(losing), "" if len(losing) == 1 else "s", code, o, t, fmt_money(v), " (quick estimate)" if quick else "",
               fmt_money(price / 12.0)))
    tip = None
    if not affordable:
        have = {a["Type"] for a in A.aircraft_of(p)} | {x["Type"] for x in A.orders_of(p)}
        found = None
        for x in sorted(losing, key=lambda x: -x[0])[:8]:
            c, pr = x[1], x[3]
            for t2 in affordable_types(p, spend - pr):
                if t2 in have:
                    continue
                r = D.aircraft_type(t2)["Range"]
                for o2 in own:
                    if o2 == c or distance(c, o2) > r:
                        continue
                    if quick:
                        g = AI.ai_route_profit(c, o2, t2, D.seats_from_split(t2, pl["DefaultSplit"]), counts.get(AI.pair_key(c, o2), 0))
                    else:
                        g = PR.project_new_route(p, c, o2, t2, 1, counts.get(PR.pair_key(c, o2), 0))["Profit"]
                    if g - pr / 12.0 > 0 and (found is None or g > found[0]):
                        found = (g, c, o2, t2)
        if found:
            tip = ("reach=affordable would also look at the types the cash above the Reserve could buy: a %s would pay on %s-%s "
                   "(about %s per month)" % (found[3], found[1], found[2], fmt_money(found[0])))
    if tip is None:
        tip = "no type on sale that the cash above the Reserve could buy pays from your airports"
    msg += "; " + tip
    pl["PolicyExpandNone"] = [current_month_index(), msg]
    POLF._once(p, "nopay", "ExpandByRange", POL.mode(p, "ExpandByRange"), "airports", msg)


def _far_and_bridges(p, st, own, scored):
    """build 54 (to-do 135, Richard): with reach=any, far=N holds at most N airports that none of the airline's types
    (owned or on order; none yet: the types on sale) can reach from the home base, and bridge=on buys first, while one
    such airport is held, the airport that brings it within reach (the largest of those), else the one that gets
    closest to it. Returns (scored reordered or cut, a note for the reason)"""
    from . import policyfleet as POLF
    types = sorted({a["Type"] for a in A.aircraft_of(p)} | {o["Type"] for o in A.orders_of(p)}) or \
        list(D.available_types(current_year()))
    ranges = sorted({D.aircraft_type(t)["Range"] for t in types})
    own = list(own)

    def reach(aps):
        out = set()
        for r in ranges:
            out |= POLF.reachable(aps, r, home_base(p))
        return out

    now = reach(own)
    far = sorted(c for c in own if c not in now)
    yr = float(current_year())
    is_far = {x[1]: x[1] not in reach(own + [x[1]]) for x in scored}
    note = ""
    if st.get("Bridge") and far:
        links = [x for x in scored if not is_far[x[1]] and any(f in reach(own + [x[1]]) for f in far)]
        if links:
            links.sort(key=lambda x: -D.city_population(x[1], yr))
            got = [f for f in far if f in reach(own + [links[0][1]])]
            note = "bridge: %s brings %s within reach of your aircraft" % (links[0][1], ", ".join(got))
            return links + [x for x in scored if x not in links], note
        dist = lambda c: min(distance(c, f) for f in far)
        gap = min((distance(a, f) for a in now for f in far), default=1e12)
        steps = sorted([x for x in scored if not is_far[x[1]] and dist(x[1]) < gap],
                       key=lambda x: (dist(x[1]), -D.city_population(x[1], yr)))
        if steps:
            note = "bridge: %s, %s miles from %s (now %s miles away), is the step that gets closest to it" % (
                steps[0][1], "{:,.0f}".format(dist(steps[0][1])), ", ".join(far), "{:,.0f}".format(gap))
            return steps + [x for x in scored if x not in steps], note
    cap = st.get("Far", "any")
    if cap != "any" and len(far) >= int(cap):
        kept = [x for x in scored if not is_far[x[1]]]
        if len(kept) < len(scored):
            note = "far=%d: %s out of reach already, so only airports your aircraft can reach" % (
                int(cap), ", ".join(far) if far else "none held")
        return kept, note
    return scored, note


# ---------- build 47 (to-do 105): Auctions ----------
def auctions(p):
    """bids for the bank's auctions of landing rights the airline may bid in and has not answered: the rights price times
    InReach at an airport within reach (the longest range of the types owned or affordable with the cash above the
    Reserve) of one it holds, times OutOfReach elsewhere, at most the cash above the Reserve, rounded to the dollar; it
    passes when that is not above the bank's bid. Until build 46 this was the computers' code (ai.ai_auction)"""
    from . import auctions as AU
    md = POL.mode(p, "Auctions")
    if md == "off":
        return
    st = POL.settings(p, "Auctions")
    if not POL.turn_due(p, "Auctions", int(st["Every"])):
        return
    for auc in [x for x in AU.open_auctions() if p in AU.eligible_bidders(x["Id"]) and not AU.responded_q(x["Id"], p)]:
        code = auc["Airport"]
        own = A.held_airports(p)
        rng = affordable_reach(p)
        inside = any(distance(code, o) <= rng for o in own)
        value = D.landing_rights_price(code) * (float(st["InReach"]) if inside else float(st["OutOfReach"]))
        bid = round(min(value, spendable(p)))
        why = "%s is %s your reach (%s miles): up to %g of its rights price %s, at most the cash above the Reserve (%s); the bank bids %s" % (
            code, "within" if inside else "out of", "{:,.0f}".format(rng), float(st["InReach"]) if inside else float(st["OutOfReach"]),
            fmt_money(D.landing_rights_price(code)), fmt_money(spendable(p)), fmt_money(auc["BankBid"]))
        text = ("bid %s for the landing rights at %s" % (fmt_money(bid), code)) if bid > auc["BankBid"] else \
            "pass in the auction of the landing rights at %s" % code
        if md == "suggest":
            key = "Auction|" + auc["Id"]
            if [x for x in POL.suggestions(p) if x["Key"] == key] or POL._skipped_q(p, key):
                continue
            did = POL.log_decision(p, "Auctions", md, code, text, "proposed", why)
            POL._suggest(p, key, "Auctions", text[0].upper() + text[1:],
                         {"Auction": auc["Id"], "Bid": bid if bid > auc["BankBid"] else None}, did)
            continue
        res = A.place_bid(p, auc["Id"], bid) if bid > auc["BankBid"] else A.pass_auction(p, auc["Id"])
        did = POL.log_decision(p, "Auctions", md, code, text, res, why)
        POL.tell(p, "Policy: " + text + ".", did)


def accept_bid(p, s):
    from . import auctions as AU
    plan = s["Plan"]
    if plan["Auction"] not in [x["Id"] for x in AU.open_auctions()]:
        return A.reject("the auction is over")
    return A.place_bid(p, plan["Auction"], plan["Bid"]) if plan.get("Bid") else A.pass_auction(p, plan["Auction"])


# ---------- OK on a proposal ----------
def accept(p, s):
    plan = s["Plan"]
    code = plan["Airport"]
    if plan.get("Month") != current_month_index():
        return A.reject("the proposal is out of date: it was for the draft of " + date_string(_month(plan.get("Month"))))
    res = A.buy_landing_rights(p, code)
    if res.startswith("Queued") and plan.get("Entry") and not plan.get("All"):
        _state(p, plan.get("Also"))["Done"][plan["Entry"]] = code
    return res


def _month(k):
    from .util import month_from_index
    return month_from_index(k)[:2] if k is not None else list(current_date())[:2]
