"""to-do 239: the Log page's facts: the log file and its latest lines. Build 75g (Richard 15 Nov 2026): the lines shown
(80, 500, 2000 or all), only one kind of line, only lines holding some words; and for the Game Admin, every airline's
actions taken (its decision log: a human airline's actions by hand, a computer's policy actions and interventions), with
one decision's Why?"""
from ..state import S
from .. import util as U

BUTTONS = ("clear_log",)

KINDS = {"GAME": "game events", "PANEL": "button presses", "RESULT": "their answers", "PROBLEM": "errors",
         "CLOCK": "timing", "DEBUG": "Debug check reports"}
LINES = ("80", "500", "2000", "all")


def _lines(q):
    n = q.get("lines", "80")
    n = n if n in LINES else "80"
    kind = q.get("kind", "")
    kind = kind if kind in KINDS else ""
    words = (q.get("find") or "").strip()
    lines = U.show_log(10 ** 9)
    if kind:
        lines = [x for x in lines if (" | %s | " % kind) in x]
    if words:
        lines = [x for x in lines if words.lower() in x.lower()]
    total = len(lines)
    if n != "all":
        lines = lines[-int(n):]
    return {"lines_shown": n, "kind": kind, "find": words, "matching": total, "lines": lines}


def _entry(p, e):
    from .. import policy as POL
    return {"id": e["Id"], "date": e["Date"], "airline": {"id": p, "name": U.player_name(p)},
            "airline_kind": "computer" if U.computer_q(p) else "human", "order": e["Order"],
            "order_title": POL.ORDER_BY_KEY.get(e["Order"], {}).get("Title", e["Order"]), "mode": e["Mode"],
            "subject": e["Subject"], "action": e["Action"], "result": e["Result"], "reason": e["Reason"],
            "runners_up": list(e.get("RunnersUp") or [])}


def actions_taken(q):
    """every airline's decision log (or one airline's: q["airline"]), latest first; the Game Admin's view"""
    from .. import policy as POL
    who = q.get("airline", "")
    ids = [p for p in U.player_ids() if who in ("", "all") or p == who]
    hand = q.get("by", "")      # "hand": only actions by hand (By hand and interventions); "policy": only the policies'
    rows = []
    for p in ids:
        for e in POL.decision_log(p):
            byhand = e["Order"] in ("By hand", "Intervention")
            if (hand == "hand" and not byhand) or (hand == "policy" and byhand):
                continue
            rows.append(_entry(p, e))
    rows.sort(key=lambda x: (tuple(x["date"]), int(x["id"][1:]) if x["id"][1:].isdigit() else 0), reverse=True)
    return {"airline": who if who in S.players else "all", "by": hand if hand in ("hand", "policy") else "",
            "kept_per_airline": POL.LOG_KEPT, "entries": rows[:3000], "more": max(0, len(rows) - 3000)}


def find_decision(did):
    from .. import policy as POL
    for p in U.player_ids():
        for e in POL.decision_log(p):
            if e["Id"] == did:
                return _entry(p, e)
    return {"id": did, "gone": True, "kept": POL.LOG_KEPT}


def data_log(q):
    from ..api import W
    w = W()
    out = {"file": U.log_file(), "kinds": dict(KINDS), "line_choices": list(LINES)}
    out.update(_lines(q))
    out["game_admin"] = w.admin_q()
    if out["game_admin"] and S.players:
        out["actions_taken"] = actions_taken(q)
        if q.get("why"):
            out["why"] = find_decision(q["why"])
    return out, BUTTONS
