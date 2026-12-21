"""to-do 239: the Airlines page's facts: any airline's published information"""
from ..state import S
from .. import util as U
from ..api import airline_ref, airline_facts, route_ref, W

BUTTONS = ()


def data_airlines(q):
    from .. import reports as RP
    w = W()
    p = w.ensure_player()
    who = q.get("p", p)
    if who not in S.players:
        who = p
    shown = [x for x in U.player_ids() if S.players[x]["Type"] != "Inactive" or S.players[x].get("Bankrupt")]
    from .. import ways as WY
    rival = WY.rival_view(p, who)       # to-do 518 (Richard 7 Dec 2026): another airline shows only what it flies
    rows = RP.public_route_info(who, rival=rival)
    for r in rows:
        r["route"] = route_ref(r["Route"]) if r["Route"] in S.routes else None
    return {"airline": airline_ref(who), "choices": [airline_ref(x) for x in shown], "profile": RP.airline_profile(who, rival=rival),
            "facts": airline_facts(who), "routes": rows, "rival": rival}, BUTTONS
