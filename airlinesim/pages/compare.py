"""to-do 239: the Compare page's facts: the analysis record's months for the airlines chosen, of this game and of another
saved game beside it. The page's tables are sums and bands of these months; a client can make its own."""
from ..state import S
from .. import util as U
from ..api import iso, W

BUTTONS = ("analysis",)


def data_compare(q):
    from .. import analysis as AN
    w = W()
    rec = AN.ensure()
    other = q.get("game", "")
    srcs = {"A": (rec, {x: {"Name": U.player_name(x), "Color": S.players[x].get("Color", 1)} for x in U.player_ids()})}
    note = None
    if other:
        got = AN.load_other(other)
        if isinstance(got, str):
            note, other = got, ""
        else:
            srcs["B"] = got
    ms = sorted({int(m) for sr in srcs.values() for m in sr[0].get("Months", {})})
    out = {"record_on": bool(rec.get("On")), "other_game": other or None, "note": note, "saved_games": list(AN.other_games()),
           "topics": [{"topic": k, "title": t} for k, t in w.COMPARE_TOPICS],
           "months_recorded": [{"month": m, "date": iso(U.month_from_index(m))} for m in ms]}
    if not ms:
        return out, BUTTONS
    keys = []
    for sk, (r, names) in sorted(srcs.items()):
        seen = sorted({p for m in r["Months"].values() for p in m}, key=lambda p: int(p[1:]) if p[1:].isdigit() else 0)
        keys += [(sk, p) for p in seen]
    chosen = [k for k in keys if q.get("s_%s_%s" % k) == "1"] or [k for k in keys if k[0] == "A"]
    try:
        lo = int(q.get("from", ""))
    except ValueError:
        lo = max(ms[0], ms[-1] - 11)
    try:
        hi = int(q.get("to", ""))
    except ValueError:
        hi = ms[-1]
    lo, hi = min(lo, hi), max(lo, hi)
    topic = q.get("topic", "money") if q.get("topic", "money") in dict(w.COMPARE_TOPICS) else "money"
    out.update({"topic": topic, "from": lo, "to": hi,
                "airlines": [{"game": sk, "airline": p, "name": srcs[sk][1].get(p, {}).get("Name", p),
                              "color": srcs[sk][1].get(p, {}).get("Color", 1),
                              "chosen": (sk, p) in chosen, "field": "s_%s_%s" % (sk, p)} for sk, p in keys],
                "months": {"%s_%s" % (sk, p): [{"month": m, "date": iso(U.month_from_index(m)),
                                                 "record": srcs[sk][0]["Months"].get(str(m), {}).get(p)}
                                                for m in ms if lo <= m <= hi and p in srcs[sk][0]["Months"].get(str(m), {})]
                           for sk, p in chosen}})
    if topic == "policies":
        out["policy_texts"] = {"%s_%s" % k: AN.policy_at(srcs[k[0]][0], k[1], hi) for k in chosen}
        # the months at whose end each airline's policy as written changed
        out["policy_changes"] = {"%s_%s" % k: [m for m, _ in srcs[k[0]][0].get("Policies", {}).get(k[1], [])] for k in chosen}
    return out, BUTTONS
