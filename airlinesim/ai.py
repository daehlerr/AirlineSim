"""ai.py -- what is left of the computer players' code (AI.wl), and the quick estimate every order may use.

Build 47 (to-do 105): the computers' decisions are standing orders, the Computer preset (policy.py): Expand by range
(estimate=quick reach=affordable ..., the airport they buy in the draft), Reserve (the cash they keep back), Spend and
Choose (estimate=quick: the aircraft they buy, every 7 days), Trim losers (judge=aircraft: the monthly review that moves
and sells losing aircraft), Auctions (their bids) and, since build 35, Route every idle aircraft and Re-price. Until
build 46 these were functions here (ai_choose_airport, ai_decide, ai_review, ai_maybe_buy, ai_auction), which nobody
could read or change in the game; the orders do exactly the same, so the computers' cash is the same to the cent.

What stays here:
  landing_rights_draft  the monthly draft on the 1st (the rule is in actions.py, "the monthly draft"); each airline's
                        pick comes from its rights orders (policyrights.draft_turn). The Wolfram version's Run clock waits
                        SelectionDelaySeconds of real time on the 1st so that humans can make their picks (spec 3-f);
                        this port has no running clock, so SelectionDelaySeconds is kept in the config but not used.
  ai_route_profit       the quick estimate of one aircraft's monthly profit on a pair (estimate=quick, and the first
                        sort of pairs in the projections), with pair_key, ai_pair_counts and ai_pair_value.
"""
import math

from .state import S
from .util import cfg, current_date, current_year, current_ym, distance, player_name, log_message, date_string
from . import data as D
from . import demand as DM
from . import advice as ADV
from . import actions as A
from .xmath import xexp, xlog, psum as sum    # to-do 452: the game's own mathematics and adding up


def ai_pair_value(a, b):
    """monthly revenue potential of a city pair, both directions, at reference fares"""
    ym = current_ym()
    m1 = ADV.ranking_market(a, b, ym)      # to-do 332: with Route advice off, the rule of thumb's market
    m2 = ADV.ranking_market(b, a, ym)
    return (sum(x * y for x, y in zip(m1["A"], m1["Pref"])) + sum(x * y for x, y in zip(m2["A"], m2["Pref"]))) / math.e


# ---------- landing rights: the monthly draft (the rule is in actions.py, "the monthly draft") ----------
def landing_rights_draft():
    """At the start of the first day of each month (and of the game) the active airlines take turns buying landing
    rights, in this month's random order (actions.draft_order). A purchase queued before the day began is placed in
    the queue at its airline's turn, or dropped with a message when an airline earlier in the draft has taken the
    last slot; a computer airline with nothing queued chooses at its turn. A selection still open is closed. When
    any airline made a pick, tells every airline the order and the picks."""
    from .simulation import game_loaded_q, game_over_q
    if not game_loaded_q() or game_over_q() or not A.draft_day_q():
        return
    order = A.draft_order()
    A.clear_selection()
    A.expire_rights_lost()      # build 74r: last month's alert about rights not bought clears itself
    waiting = A.take_queued("BuyRights")
    taken = {}          # airport -> the airlines that drafted it today
    lines = []
    news = False        # an airline made a pick
    for p in order:
        full = []
        mine = [x for x in waiting if x["Player"] == p]
        # build 74r (to-do 370): a second choice (Backup) is tried only when no pick of the airline could be bought
        backups = [x for x in mine if x["Args"].get("Backup")]
        bought = False
        for q in [x for x in mine if not x["Args"].get("Backup")] + backups:
            code = q["Args"]["Airport"]
            second = bool(q["Args"].get("Backup"))
            if second and bought:
                log_message(p, "Second choice %s not needed: your pick was bought in this month's draft." % code)
            elif A.purchasable_q(p, code):
                A.requeue(q, drop_args=("Draft", "Backup"))
                bought = True
                if second and full:
                    log_message(p, "Landing rights: %s was full at your turn, so your second choice, %s, is bought." % (
                        ", ".join(full), code))
            else:
                full.append(code)
                by = [player_name(x) for x in taken.get(code, [])]
                # to-do 277 (naive-bot check of 74d): also kept for the alert on every page, as do_buy_rights does
                A.note_rights_lost(p, code, "%s earlier in this month's draft. %s" % (
                    ("the last slot went to " if len(by) == 1 else "the last slots went to ") + " and ".join(by) if by
                    else "no slot was left",
                    "Your second choice is tried next" if backups and not second
                    else "You may buy landing rights at another airport this month"))
        if not A.queued_actions(p, "BuyRights"):
            # build 39: an airline whose policy has rights orders picks by them; a computer without picks as before
            from . import policyrights as POLR
            # build 47 (to-do 105): computers too (the Computer preset's Expand by range; until build 46 ai_buy_rights)
            if POLR.rights_on(p):
                POLR.draft_turn(p)
        got = [q["Args"]["Airport"] for q in A.queued_actions(p, "BuyRights")]
        for c in got:
            taken.setdefault(c, []).append(p)
        news = news or bool(got or full)
        lines.append("%d. %s: %s" % (len(lines) + 1, player_name(p), (", ".join(got) if got else "no purchase")
                                     + ("" if not full else " (" + ", ".join(full) + " was full)")))
    if len(order) > 1 and news:
        log_message("ALL", "Landing-rights draft for %s: %s." % (date_string(list(current_date())[:2]), "; ".join(lines)))


# ---------- profit estimate used by every AI decision ----------
def ai_route_profit(a, b, typ, seats, others, via=()):
    """Expected monthly profit of ONE aircraft of `typ` (cabin `seats`) flying a <-> b back and forth,
    when `others` aircraft already serve the pair (the market is shared equally among them).
    Uses the exponential demand curve: the best price is Pref + handling cost, or higher if that
    would overfill the aircraft. Richard 19 Nov 2026 (gas stops): via, the stops on the way, each leg within range;
    only the a-b market is counted, and each stop adds its leg's time and a departure"""
    yr = current_year()
    ym = current_ym()
    pts = [a] + list(via) + [b]
    legs = [distance(x, y) for x, y in zip(pts, pts[1:])]
    if a == b or max(legs) > D.aircraft_type(typ)["Range"]:
        return -1e12
    vc = D.variable_costs(yr)
    blk = sum(D.block_hours(typ, d) for d in legs)
    cycles = 30.4 * D.legs_per_day(blk) / 2.0
    cap_f = D.fare_cap_factor(yr)
    rev = 0.0
    k = DM.caught_fraction(cycles)      # build 59: the travellers its departures carry (they wait for the next one)
    for frm, to in ((a, b), (b, a)):
        mp = ADV.ranking_market(frm, to, ym)     # to-do 332: with Route advice off, the rule of thumb's market
        for c in range(3):
            dem = k * mp["A"][c] / (1.0 + others)
            pref = mp["Pref"][c]
            cap = cycles * seats[c]
            if cap > 0 and dem > 0:
                pr = min(max(pref + vc[c], pref * xlog(dem / cap)), cap_f * pref)
                load = min(cap, dem * xexp(-pr / pref))
                rev += (pr - vc[c]) * load
    return (rev + 2.0 * cycles * D.mail_pay(sum(legs), yr)        # to-do 469: air mail pay
            - 2.0 * cycles * (blk * D.hourly_cost(typ, yr) + len(legs) * D.departure_cost(typ, yr))
            - cfg("Aircraft", "MonthlyFixedCostFraction") * D.aircraft_price(typ))


def pair_key(a, b):
    return "-".join(sorted([a, b]))


def ai_pair_counts():
    """number of aircraft (all airlines) working each city pair"""
    c = {}
    for ac in S.aircraft.values():
        if ac["Route"] != "" and ac["Route"] in S.routes:
            seen = set()
            for pr in A.route_leg_pairs(S.routes[ac["Route"]]):
                sk = tuple(sorted(pr))
                if sk in seen:
                    continue
                seen.add(sk)
                k = pair_key(*pr)
                c[k] = c.get(k, 0) + 1
    return c
