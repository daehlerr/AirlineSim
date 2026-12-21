"""to-do 239: the Airports page's facts: landing rights for sale (the month's draft), your airports, all airports"""
from ..state import S
from .. import util as U
from .. import data as D
from .. import actions as A
from ..api import iso, money, airport_ref, airline_ref, W
from .fleet import queue_facts

BUTTONS = ("buy_rights", "sell_slot", "cancel")



def holders_shown(p, c):
    """the airlines holding landing rights at c, as p may see them: build 104b (to-do 518, Richard 7 Dec 2026), another
    airline by name only where it flies; one that holds rights there but flies none is "another airline" """
    from .. import ways as WY
    from .. import reports as RP
    out, hidden_n = [], 0
    for h in A.holders_of(c):
        if WY.rival_view(p, h) and c not in RP.flown_airports(h):
            hidden_n += 1
        else:
            out.append(airline_ref(h))
    if hidden_n:
        out.append({"id": None, "kind": "airline", "name": "another airline" if hidden_n == 1 else "%d other airlines" % hidden_n})
    return out

def usable_if_bought():
    """to-do 361 (naive-bot W and X, 14 Nov 2026): {date: when rights bought today become usable, after_end: after the
    game's last day, game_end: that day}"""
    from .. import rights as RT
    eff, late = RT.usable_if_bought_today()
    today = list(U.current_date())
    nxt = U.add_months(today, 1) + [1]
    # build 74q (to-do 365, naive bot A2): the wait, the months of play it leaves, and the wait a month later
    return {"date": iso(eff), "after_end": late, "game_end": iso(S.config["EndDate"]),
            "wait_months": D.rights_delay_months(today), "wait_next_month": D.rights_delay_months(nxt),
            "months_of_play": max(0, U.month_index(S.config["EndDate"]) - U.month_index(eff) + 1)}


def draft_turn(p):
    """build 74r (to-do 370): {position, of}: the airline's turn in this month's draft among the active airlines, or None"""
    order = A.draft_order()
    return {"position": order.index(p) + 1, "of": len(order)} if p in order else None


def full_for_q(p, code):
    """to-do 353: the airline could buy rights at code but for the slots: every one is taken"""
    from .. import regional as RG
    return (code != U.home_base(p) and D.airport_open_q(code, U.current_year()) and not A.rights_held_q(p, code)
            and RG.allowed_q(p, code) and A.slots_used(code) >= RG.slots(code))


def data_airports(q):
    from .. import regional as RG
    w = W()
    p = w.ensure_player()
    # build 104 (Richard 4 Dec 2026, manual 2-c): nearest first unless another sort is chosen. Richard 8 Dec 2026: a sort
    # chosen stays chosen (on the Airports and Combined pages alike, over days, other forms on the page and restarts) until
    # another is chosen; it was lost whenever a form without it, such as Try a route, drew the page
    kept = w.UI.setdefault("airport_sorts", {})
    changed = False
    for k, ok in (("sort", dict(w.AIRPORT_SORTS)), ("hsort", dict(w.HELD_SORTS)), ("from", None)):
        v = q.get(k)
        if v and (v in ok if ok else D.airport_exists_q(v)) and kept.get(k) != v:
            kept[k], changed = v, True
    if changed:
        w.save_settings()
    sort = kept.get("sort", "Distance")
    hsort = kept.get("hsort", "Name")
    frm = kept.get("from", "")
    if not D.airport_exists_q(frm):
        frm = U.home_base(p)
    avail = A.available_airports(p)
    own = A.rights_of(p)
    lock = S.locks["Selection"]
    pick = [x["Args"]["Airport"] for x in A.queued_actions(p, "BuyRights") if x["Args"].get("Draft") and not x["Args"].get("Backup")]
    pick = pick or [x["Args"]["Airport"] for x in A.queued_actions(p, "BuyRights") if x["Args"].get("Draft")]
    if not (U.human_q(p) or U.computer_q(p)):
        can = "choose an active airline under Acting as"
    elif pick:
        can = "your pick is bought at your turn in today's draft"
    elif A.bought_rights_this_month_q(p):
        can = "already bought this month"
    elif lock is not None and lock != p:
        can = "waiting: %s is choosing an airport" % U.player_name(lock)
    else:
        can = "may buy"
    mi = lambda c: round(U.distance(frm, c)) if c != frm else 0
    sale = [dict(airport_ref(c), country=D.airport(c)["Country"], shared=RG.shared_q(c), rights_price=money(D.landing_rights_price(c)),
                 growth=D.airport_growth(c), growth_label=D.growth_label(c), miles=mi(c),
                 # to-do 369 (naive bots, 14 Nov 2026): its market, as the Home base list gives it
                 market=round(D.market_size(c, U.year_fraction(U.current_date()))),
                 # build 74r (to-do 370, naive bots F2 and C2): an airport with one slot left may go to an airline before
                 # you in the draft
                 slots_left=RG.slots(c) - A.slots_used(c)) for c in w.sort_airports(avail, sort, frm)]
    # to-do 353 (naive-bot tests, 14 Nov 2026): airports the airline could otherwise buy whose landing-right slots are all
    # taken were left out of the list without a word (by November 1947 every US mainland airport in a bot's game)
    full = [dict(airport_ref(c), holders=holders_shown(p, c), slots=RG.slots(c), miles=mi(c))
            for c in w.sort_airports([c for c in D.airport_codes() if full_for_q(p, c)], sort, frm)]
    recs = {r["Airport"]: r for r in own}
    held = w.sort_airports([U.home_base(p)] + list(recs), hsort, frm, {c: r["Effective"] for c, r in recs.items()},
                           {c: r["Price"] for c, r in recs.items()})
    yours = []
    for c in held:
        r = recs.get(c)
        yours.append(dict(airport_ref(c), home=r is None, paid=money(r["Price"]) if r else 0.0,
                          bought=iso(r["Purchased"]) if r else None, usable_from=iso(r["Effective"]) if r else iso(S.config["StartDate"]),
                          usable=True if r is None else A.rights_effective_q(p, c), growth_label=D.growth_label(c), miles=mi(c)))
    out = {"distances_from": airport_ref(frm), "sort": sort, "sorts": [{"sort": k, "label": v} for k, v in w.AIRPORT_SORTS],
           "held_sort": hsort, "held_sorts": [{"sort": k, "label": v} for k, v in w.HELD_SORTS],
           "rights_delay_months": D.rights_delay_months(U.current_date()),
           # to-do 361: the day rights bought today become usable, and whether that is after the game's last day
           "usable_if_bought": usable_if_bought(),
           "draft_order": A.draft_order_text(), "draft_day": A.draft_day_q(),
           "can_buy": can, "pick": airport_ref(pick[0]) if pick else None,
           # build 74r (to-do 370): your turn in this month's draft, and a second choice beside the pick
           "draft_turn": draft_turn(p), "second_choice": airport_ref(A.second_pick(p)) if A.second_pick(p) and A.first_pick(p) else None,
           "second_choice_open": A.second_choice_open_q(p),
           "for_sale_heading": w.sale_heading(p), "for_sale": sale, "full": full,
           "yours": yours, "queue": queue_facts(p)}
    # build 104 (Richard 4 Dec 2026, manual 2-d): both choice boxes on the page at once, each keeping what was chosen
    firsts = [x for x in A.queued_actions(p, "BuyRights") if not x["Args"].get("Backup")]
    seconds = [x for x in A.queued_actions(p, "BuyRights") if x["Args"].get("Backup")]
    out["first_queued"] = dict(airport_ref(firsts[0]["Args"]["Airport"]), qid=firsts[0]["Id"]) if firsts else None
    out["second_queued"] = dict(airport_ref(seconds[0]["Args"]["Airport"]), qid=seconds[0]["Id"]) if seconds else None
    ym = list(U.current_date())[:2]
    got = [r["Airport"] for r in own if list(r["Purchased"])[:2] == ym]
    out["bought_this_month"] = airport_ref(got[-1]) if got and S.players[p].get("BoughtThisMonth") is True else None
    out["second_choice_day"] = A.draft_day_q() and U.human_q(p)
    if RG.territory_of(p):
        out["regional"] = {"territory": RG.territory_of(p), "regions": sorted(RG.regions_of(p)),
                           "shared_ports": [airport_ref(c) for c in RG.shared_ports()], "shared_slots": RG.slots(RG.shared_ports()[0])}
    if q.get("all") == "1":
        yr = U.current_year()
        out["all"] = [dict(airport_ref(c), country=D.airport(c)["Country"],
                           population_k=D.city_population(c, U.year_fraction(U.current_date())),
                           income=D.city_income(c, U.year_fraction(U.current_date())),
                           market_k=D.market_size(c, U.year_fraction(U.current_date())),
                           growth_label=D.growth_label(c), rights_price=money(D.landing_rights_price(c)),
                           slots_used=A.slots_used(c), holders=holders_shown(p, c), miles=mi(c),
                           open=D.airport_open_q(c, yr), opens=D.airport(c).get("Opens"))
                      for c in w.sort_airports(D.airport_codes(), sort, frm)]
    return out, BUTTONS
