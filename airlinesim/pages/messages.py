"""to-do 239: the Messages page's facts: the latest 80 messages, newest first. Build 75g (Richard 15 Nov 2026): the Game
Admin sees every airline's messages (a human airline's too), or one airline's (q["airline"]), the latest 300"""
from ..state import S
from .. import util as U
from ..api import iso, airline_ref, W

BUTTONS = ()


def data_messages(q):
    w = W()
    p = w.ensure_player()
    admin = w.admin_q()
    if admin:
        who = q.get("airline", "")
        who = who if who in S.players else "all"
        msgs = [m for m in S.messages if who == "all" or m["Player"] in ("ALL", who)][-300:]
    else:
        who = None
        msgs = [m for m in S.messages if m["Player"] == "ALL" or m["Player"] == p or U.computer_q(m["Player"])][-80:]
    out = {"game_admin": admin, "messages": [{"date": iso(m["Date"]), "airline": None if m["Player"] == "ALL" else airline_ref(m["Player"]),
                                               "text": m["Text"], "why": m.get("Why")} for m in reversed(msgs)]}
    if admin:
        out["airline_shown"] = who
    return out, BUTTONS
