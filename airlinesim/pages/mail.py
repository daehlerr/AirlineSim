"""The Mail page's facts (federation stage F0): the Post Office's switch, the federates and their boxes, the topics, the
messages of one box (a player sees their own airline's box; the Game Admin any box, or the whole log in delivery order),
and the books: each month's change in every account and whether it balances."""
from ..state import S
from .. import util as U
from .. import postoffice as PO
from .. import seams as SEAMS
from ..api import iso, W

BUTTONS = ("mail_on",)
SHOWN = ("50", "200", "1000", "all")


def _day(n):
    return iso(U.civil_from_days(n))


def _message(x):
    out = {"id": x["Id"], "sender": x["Sender"], "kind": x["Kind"], "sent": _day(x["Sent"]), "effective": _day(x["Effective"]),
           "to": x.get("To"), "topic": x.get("Topic"), "reply_to": x.get("ReplyTo"), "case": x.get("Case"), "body": x["Body"]}
    return out


def data_mail(q):
    w = W()
    admin = w.admin_q()
    loaded = bool(S.players)
    out = {"game_admin": admin, "game_loaded": loaded, "on": PO.on_q(),
           "topics": [{"topic": t, "published_by": v["By"], "rhythm": v["Rhythm"], "holds": v["Holds"],
                       "from_stage": v["Stage"], "published_now": v["Stage"] == "F0"} for t, v in PO.TOPICS.items()],
           "seams": {"airports": SEAMS.airports().name, "airports_words": SEAMS.airports().words,
                     "bank": SEAMS.bank().name, "bank_words": SEAMS.bank().words}}
    if not loaded:
        return out, BUTTONS
    m = PO.mail()
    out["summary"] = PO.summary()
    feds = PO.federates()
    out["federates"] = [{"id": f, "name": PO.federate_name(f), "kind": PO.federate_kind(f),
                         "in_box": len(m["Boxes"].get(f, [])), "sent": m["Counts"].get(f, 0),
                         "subscribed_to": PO.subscriptions(f)} for f in feds]
    # whose box: a player reads only their own airline's; the Game Admin any box, or the log (every message)
    me = w.ensure_player()
    which = q.get("box", "")
    if admin:
        which = which if which in feds or which == "log" else "log"
    else:
        which = me if me in feds else None
    kind = q.get("kind", "")
    kind = kind if kind in PO.KINDS else ""
    n = q.get("shown", "50")
    n = n if n in SHOWN else "50"
    msgs = [] if which is None else (m["Log"] if which == "log" else PO.box(which))
    if kind:
        msgs = [x for x in msgs if x["Kind"] == kind]
    total = len(msgs)
    if n != "all":
        msgs = msgs[-int(n):]
    out.update({"box": which, "kind": kind, "shown": n, "shown_choices": list(SHOWN), "matching": total,
                "kinds": sorted({x["Kind"] for x in m["Log"]}),
                "messages": [_message(x) for x in reversed(msgs)]})
    if admin:
        out["books"] = [{"month": iso(r["Date"]), "balanced": r["Balanced"], "change": dict(r["Change"]),
                         "unexplained": dict(r["Unexplained"])} for r in reversed(m["Books"][-36:])]
        out["books_problems"] = PO.books_problems()
    return out, BUTTONS
