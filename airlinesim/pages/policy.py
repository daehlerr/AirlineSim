"""to-do 239: the Policy page's facts: the policy in force (orders by area, each with its mode and settings), the
if blocks, airport groups, the policy as text, the proposals waiting, the decision log, and one decision's Why?"""
from ..state import S
from .. import util as U
from ..api import iso, airline_ref, W

BUTTONS = ("policy_set", "policy_text", "policy_load", "policy_save_preset", "policy_ok", "policy_dismiss",
           "policy_undismiss", "policy_hold_tax")


def _plain(v):
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


def data_policy(q):
    from .. import policy as POL
    from .. import policytext as PT
    w = W()
    p = w.ensure_player()
    pol = POL.policy_base(p)
    inside = PT.orders_in_blocks(pol)
    orders = []
    for o in POL.ORDERS:
        x = pol["Orders"][o["Key"]]
        orders.append({"order": o["Key"], "title": o["Title"], "area": o["Area"],
                       "area_title": w.AREA_TITLES.get(o["Area"], o["Area"]), "help": o["Help"],
                       "in_if_blocks": o["Key"] in inside, "mode": x["Mode"],
                       "settings": [{"setting": k, "value": x["Settings"].get(k, d), "default": d, "help": h}
                                    for k, d, h in o["Settings"]] if not o.get("Rules") else [],
                       "rules": x.get("Rules") if o.get("Rules") else None})
    out = {"airline": airline_ref(p), "name": pol["Name"] or None, "modes": [{"mode": m, "label": POL.MODE_LABELS[m]} for m in POL.MODES],
           "orders": orders, "if_blocks": list(pol.get("Blocks") or []),
           "todays_branches": (S.players[p].get("PolicyBranches") or {}).get("Path") or [],
           "groups": dict(pol.get("Groups") or {}), "text": POL.policy_to_text(pol),
           "variables": [k for k, _ in POL.VARIABLES],
           "policies": list(POL.preset_names()), "built_in": list(POL.PRESETS),
           "waiting": [{"sid": x["Id"], "date": x["Date"], "order": x["Order"],
                        "order_title": POL.ORDER_BY_KEY[x["Order"]]["Title"], "proposal": x["Text"], "why": x.get("Why")}
                       for x in POL.suggestions(p)]}
    out["airport_finder"] = airport_finder(p)
    pend = w.UI.get("hold_tax_pending")
    if pend and pend.get("Player") == p:
        out["hold_tax_question"] = POL.HOLD_TAX_WARNING
    back_ok = {x.get("Decision") for x in POL.dismissed(p)}
    out["decision_log"] = [{"id": e["Id"], "date": e["Date"], "order": e["Order"], "mode": e["Mode"], "subject": e["Subject"],
                            "action": e["Action"], "result": e["Result"], "reason": e["Reason"],
                            "runners_up": list(e["RunnersUp"]), "may_bring_back": e["Id"] in back_ok}
                           for e in list(reversed(POL.decision_log(p)))[:300]]
    why = q.get("why", "")
    if why:
        e = [x for x in POL.decision_log(p) if x["Id"] == why]
        out["why"] = ({"id": e[0]["Id"], "date": e[0]["Date"], "order": e[0]["Order"],
                       "order_title": POL.ORDER_BY_KEY.get(e[0]["Order"], {}).get("Title", e[0]["Order"]),
                       "mode": e[0]["Mode"], "action": e[0]["Action"], "result": e[0]["Result"], "reason": e[0]["Reason"],
                       "runners_up": list(e[0]["RunnersUp"])} if e else
                      {"id": why, "gone": True, "kept": POL.LOG_KEPT})
    return out, BUTTONS


def airport_finder(p):
    """the Find an airport box: every airport by name, with its country, region, miles from home, slots, whether the
    airline holds it and when it opens"""
    import re
    from .. import data as D
    from .. import actions as A
    from .. import regional as RG
    home, yr = U.home_base(p), U.current_year()
    rows = []
    for c in sorted(D.airport_codes(), key=lambda c: D.airport(c)["Name"]):
        a = D.airport(c)
        rows.append({"code": c, "name": a["Name"], "shared": bool(RG.shared_q(c)), "country": a["Country"],
                     "region": re.sub(r"(?<=[a-z])(?=[A-Z])", " ", a["Region"]), "miles_from_home": int(round(U.distance(home, c))),
                     "slots_used": A.slots_used(c), "slots": RG.slots(c),
                     "held": ("home base" if c == home else "yes" if A.rights_effective_q(p, c) else "pending"
                              if A.rights_held_q(p, c) else None),
                     "opens": None if D.airport_open_q(c, yr) else a["Opens"]})
    return {"home": home, "airports": rows}
