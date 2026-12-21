"""tracking.py -- optional tracers that follow passengers and cargo through the network (Tracking.wl).

The simulation moves groups of passengers, not individuals (docs/HOW_IT_WORKS.md). Two optional tracers ride
along with those groups without changing them, like dye or test particles in groundwater:

Flight traces   every departure of the routes or aircraft you choose writes a manifest: who was already on board, who
                changed planes onto it, who bought a ticket here (local, through or connecting), from where to
                where, how many in each class, at what fare. The groups that boarded carry the trace's tag, so
                their later moves (staying on, landing at a hub, waiting, boarding an onward flight, arriving,
                missing a connection) are added to the same trace.
Travellers      a few sample passengers and cargo packages a day. Each one makes, by a weighted draw, the
                choice the model makes for its group: which airline and flight, or not to fly at all. Its trip
                is told as a short story. Travellers draw their own random numbers, so the game plays out
                exactly the same with or without them.

Both are off unless switched on (set_tracking); when off, settlement only checks a flag. The settings and
records are kept in S.economy["Tracking"] and saved with the game. Old flight traces (more than KeepDays)
and finished travellers beyond MaxTravellers are dropped at the start of each month.
"""
from .state import S
from .util import time_string, date_string, civil_from_days, current_day, player_name, human_q
from . import data as D
from . import demand as DM
from . import actions as A
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

KEEP_DAYS = 62          # flight traces older than this are dropped
MAX_TRAVELLERS = 60     # finished travellers kept (the newest)
MAX_PER_DAY = 20
CLASS_NAMES = ["first", "economy", "cargo"]

FIRST_NAMES = ["Alice", "Arthur", "Betty", "Bernard", "Clara", "Charles", "Dorothy", "Donald", "Edna", "Ernest",
               "Florence", "Frank", "Grace", "George", "Helen", "Harold", "Irene", "Howard", "June", "Jack",
               "Louise", "Leonard", "Margaret", "Marvin", "Nora", "Norman", "Olive", "Oscar", "Pearl", "Ralph",
               "Ruth", "Stanley", "Thelma", "Walter", "Vera", "Wilbur", "Rosa", "Luis", "Mei", "Kenji"]
LAST_NAMES = ["Abbott", "Baker", "Carver", "Dawson", "Ellis", "Fischer", "Garcia", "Hayes", "Ingram", "Jensen",
              "Keller", "Lopez", "Marsh", "Nolan", "Okada", "Parker", "Quinn", "Reyes", "Sato", "Turner",
              "Ulrich", "Vargas", "Walsh", "Young", "Zimmerman", "Novak", "Murphy", "Rossi", "Chen", "Duval"]
PACKAGES = ["a crate of machine parts", "a sack of mail", "a box of fresh flowers", "a case of medicine",
            "a trunk of theatre costumes", "a crate of lobsters", "a carton of magazines", "a spare engine part",
            "a box of watches", "a bale of furs", "a parcel of film reels", "a crate of oranges"]


# ---------- settings ----------
def state():
    t = S.economy.get("Tracking")
    if not isinstance(t, dict):
        t = S.economy["Tracking"] = {"Flights": False, "Aircraft": [], "Routes": [], "Travellers": False, "PerDay": 3,
                                     "Cargo": True, "FlyersOnly": False, "RNG": 20240607, "Next": 0, "Traces": {}, "People": {},
                                     "Shopping": []}
    t.setdefault("Routes", [])      # games saved before route tracking
    return t


def traced_q(aid, rid=None):
    """True when departures of aircraft aid (flying route rid) are traced: the aircraft is ticked, or its route is.
    A ticked route covers the aircraft on it at the time of each departure, so aircraft added later are traced
    and aircraft taken off it are not."""
    t = state()
    if not t["Flights"]:
        return False
    if rid is None:
        rid = S.aircraft[aid]["Route"] if aid in S.aircraft else ""
    return aid in t["Aircraft"] or (rid != "" and rid in t["Routes"])


def active():
    """True when either tracer is on (the only check settlement makes when tracking is off)"""
    t = S.economy.get("Tracking")
    return isinstance(t, dict) and ((t["Flights"] and (len(t["Aircraft"]) > 0 or len(t.get("Routes", [])) > 0)) or t["Travellers"])


def set_tracking(flights=None, aircraft=None, travellers=None, per_day=None, cargo=None, flyers_only=None, routes=None):
    """SetTracking: switch flight traces (for the routes and aircraft listed) and travellers on or off.
    per_day: travellers per day; cargo: include cargo packages; flyers_only: follow only travellers who buy a
    ticket (otherwise also those who look and stay home, which in a realistic market is most of them, and
    who show where the service falls short).
    Changes take effect from the next simulated day."""
    t = state()
    if flights is not None:
        t["Flights"] = bool(flights)
    if aircraft is not None:
        t["Aircraft"] = [a for a in aircraft if a in S.aircraft]
    if routes is not None:
        t["Routes"] = [r for r in routes if r in S.routes]
    if travellers is not None:
        t["Travellers"] = bool(travellers)
    if per_day is not None:
        t["PerDay"] = max(1, min(MAX_PER_DAY, int(per_day)))
    if cargo is not None:
        t["Cargo"] = bool(cargo)
    if flyers_only is not None:
        t["FlyersOnly"] = bool(flyers_only)
    return tracking_settings()


def tracking_settings():
    t = state()
    return {k: t[k] for k in ("Flights", "Aircraft", "Routes", "Travellers", "PerDay", "Cargo", "FlyersOnly")}


def clear_tracking():
    t = state()
    t["Traces"], t["People"], t["Shopping"] = {}, {}, []
    return "Tracking records cleared."


def _rng():
    """Park-Miller generator of its own, so the game's random numbers are not touched"""
    t = state()
    t["RNG"] = (16807 * t["RNG"]) % 2147483647
    return t["RNG"] / 2147483647


def _new_id(prefix):
    t = state()
    t["Next"] += 1
    return "%s%d" % (prefix, t["Next"])


def _pick(weights):
    tot = sum(weights)
    if tot <= 0:
        return None
    u = _rng() * tot
    for i, w in enumerate(weights):
        u -= w
        if u < 0:
            return i
    return len(weights) - 1


def loads_text(v):
    parts = ["%.1f %s" % (v[c], CLASS_NAMES[c] + (" (100 kg)" if c == 2 else "")) for c in range(3) if v[c] > 0.05]
    return ", ".join(parts) if parts else "none"


def _event(tags, t, trace_text, person_text, load=None, label=""):
    if load is not None and sum(load) < 1e-6:
        return
    tr = state()
    for g in tags or []:
        if g in tr["Traces"]:
            txt = (label + ": " if label else "") + trace_text + (" (" + loads_text(load) + ")" if load is not None else "")
            tr["Traces"][g]["Events"].append({"Time": t, "Text": txt})
        elif g in tr["People"]:
            tr["People"][g]["Events"].append({"Time": t, "Text": person_text})


def _person(g):
    return state()["People"].get(g)


def _set_status(tags, status):
    for g in tags or []:
        p = _person(g)
        if p is not None:
            p["Status"] = status


def _who(p):
    return p["Name"]


def _flew(p, rid):
    """remember the routes a traveller flies on (for the summary by trip on the Tracking page)"""
    fl = p.setdefault("Flew", [])
    if rid and rid not in fl:
        fl.append(rid)


# ---------- travellers: created at the start of each day's settlement ----------
def day_start(srt, counts, ym, today):
    t = state()
    if not t["Travellers"]:
        return
    keys = list(counts.keys())
    mine = []
    for d in srt:
        if human_q(d["Owner"]):
            for m in d["Markets"] + d["Conn"]:
                k = (d["From"], m["Dest"])
                if k not in mine:
                    mine.append(k)
    pool = mine or keys
    if not pool:
        return
    ncls = 3 if t["Cargo"] else 2
    for _ in range(t["PerDay"]):
        a = [DM.market_params(k[0], k[1], ym)["A"] for k in pool]
        i = _pick([sum(x[:ncls]) for x in a])
        if i is None:
            return
        o, dd = pool[i]
        c = _pick(a[i][:ncls])
        pid = _new_id("V")
        if c == 2:
            name = PACKAGES[int(_rng() * len(PACKAGES))]
            first = "%s from %s to %s" % (name[0].upper() + name[1:], D.airport_label(o), D.airport_label(dd))
        else:
            name = FIRST_NAMES[int(_rng() * len(FIRST_NAMES))] + " " + LAST_NAMES[int(_rng() * len(LAST_NAMES))]
            first = "%s wants to fly %s from %s to %s." % (name, CLASS_NAMES[c], D.airport_label(o), D.airport_label(dd))
        t["People"][pid] = {"Id": pid, "Name": name, "Kind": "Package" if c == 2 else "Passenger", "Class": c,
                            "Orig": o, "Dest": dd, "Day": today, "Remaining": 1.0, "Status": "Shopping",
                            "Events": [{"Time": float(today), "Text": first + (" needs to go by air." if c == 2 else "")}]}
        t["Shopping"].append(pid)


def day_end(today):
    t = state()
    for pid in t["Shopping"]:
        p = t["People"].get(pid)
        if p is not None and p["Status"] == "Shopping":
            if t["FlyersOnly"]:
                del t["People"][pid]      # "only travellers who buy a ticket": no record of those who did not
                continue
            p["Status"] = "Stayed home"
            p["Why"] = "no flight that day"
            p["Events"].append({"Time": today + 0.99, "Text": "Found no flight today and gave up."})
    t["Shopping"] = []


def _offer_text(d, m):
    if m.get("Conn") is True:
        how = "changing planes at " + m["Hub"]
    elif m["Legs"] > 1:
        how = "staying on board via " + ", ".join(m["Path"][1:-1])
    else:
        how = "nonstop"
    return how


def choose(key, c, es, lst, ld, prices, demand, share, caps_left):
    """travellers shopping in market key (class c) decide in this round with probability share / remaining share;
    those who decide pick offer e with probability ld[e][c] / demand, or stay home. Returns {e: [traveller ids]}."""
    t = state()
    out = {}
    if not t["Shopping"]:
        return out
    for pid in list(t["Shopping"]):
        p = t["People"].get(pid)
        if p is None or p["Orig"] != key[0] or p["Dest"] != key[1] or p["Class"] != c:
            continue
        rem = p["Remaining"]
        if _rng() * rem > share + 1e-12:
            p["Remaining"] = rem - share
            continue
        t["Shopping"].remove(pid)
        seen, offers = set(), []
        for e, (k, m) in enumerate(es):
            s = (lst[k]["Owner"], round(prices[e][c]), _offer_text(lst[k], m))
            if s not in seen:
                seen.add(s)
                offers.append("%s $%d %s" % (player_name(s[0]), s[1], s[2]))
        t0 = min(lst[k]["Time"] for k, _ in es)
        cmp_txt = "Compared %d offer%s: %s." % (len(offers), "" if len(offers) == 1 else "s", "; ".join(offers[:5]))
        stay_home = max(0.0, demand - sum(ld[x][c] for x in range(len(es))))
        # "flyers only": the draw is among those who bought a ticket (unless nobody did)
        e = _pick([ld[x][c] for x in range(len(es))] + [0.0 if t["FlyersOnly"] else stay_home]) \
            if sum(ld[x][c] for x in range(len(es))) > 1e-9 else None
        if e is None or e == len(es):
            if t["FlyersOnly"]:
                del t["People"][pid]      # nobody bought a ticket here: with "flyers only" this traveller is not kept
                continue
            full = caps_left < 1e-6
            why = "every seat was taken" if full else "the fares (and travel time) were not worth it"
            p["Status"] = "Stayed home"
            p["Why"] = "seats full" if full else "fare"
            p["Events"].append({"Time": t0, "Text": cmp_txt + " Did not fly: " + why + "."})
            continue
        k, m = es[e]
        d = lst[k]
        p["Status"] = "Travelling"
        p["Fare"] = prices[e][c]
        _flew(p, d["Route"])
        p["Events"].append({"Time": d["Time"], "Text": cmp_txt + " Chose %s at $%d, %s. Boards %s %s, %s to %s." % (
            player_name(d["Owner"]), round(prices[e][c]), _offer_text(d, m), d["Aircraft"], d["Type"], d["From"], d["To"])})
        out.setdefault(e, []).append(pid)
    return out


# ---------- flight traces ----------
def start_trace(d):
    t = state()
    if not traced_q(d["Aircraft"], d["Route"]):
        return None
    tid = _new_id("T")
    t["Traces"][tid] = {"Id": tid, "Aircraft": d["Aircraft"], "Owner": d["Owner"], "Route": d["Route"],
                        "Type": d["Type"], "From": d["From"], "To": d["To"], "Time": d["Time"],
                        "Arrive": d["Time"] + d["Hours"] / 24.0, "Seats": list(d["Seats"]), "Rows": [], "Events": [],
                        # the stop before From and the stop after To on the route (for the flow diagram), or None
                        "Prev": _prev_stop(d), "Next": d["Ahead"][1] if len(d.get("Ahead", [])) > 1 else None}
    return tid


def _prev_stop(d):
    r = S.routes.get(d["Route"])
    if r is None:
        return None
    stops, k = r["Airports"], d["Leg"]
    if k >= 2:
        return stops[k - 2]
    return stops[-1] if r["Type"] == "Periodic" else None


def add_row(tid, kind, orig, dest, load, fare=None, note=""):
    if tid is None or sum(load) <= 1e-9:
        return
    state()["Traces"][tid]["Rows"].append({"Kind": kind, "Orig": orig, "Dest": dest, "Load": list(load),
                                           "Fare": list(fare) if fare is not None else None, "Note": note})


def finish_trace(tid, loads, revenue, cost):
    if tid is None:
        return
    r = state()["Traces"][tid]
    r["Loads"], r["Revenue"], r["Cost"] = list(loads), revenue, cost


def with_tags(x, extra):
    """x (an onboard or transfer entry) with extra tags added"""
    if not extra:
        return x
    tags = list(x.get("Tags", []))
    for g in extra:
        if g not in tags:
            tags.append(g)
    return dict(x, Tags=tags)


def onboard(d, tid, stay, gone):
    """events for tagged groups already on board when departure d leaves; manifest rows for a traced flight"""
    for x in stay:
        add_row(tid, "Already on board", x.get("Orig", "?"), x["Dest"], x["Load"])
        tags = x.get("Tags")
        if tags:
            lab = "%s-%s group" % (x.get("Orig", "?"), x["Dest"])
            _event(tags, d["Time"], "stays on board %s from %s to %s" % (d["Aircraft"], d["From"], d["To"]),
                   "Stays on board %s at %s and flies on to %s." % (d["Aircraft"], d["From"], d["To"]), x["Load"], lab)
        if x["Dest"] == d["To"] and (tags or tid):
            arrived((tags or []) + ([tid] if tid else []), d, "%s-%s group" % (x.get("Orig", "?"), x["Dest"]), x["Load"])
    for x in gone:
        tags = x.get("Tags")
        if tags and x["Dest"] != d["From"]:
            _event(tags, d["Time"], "had to leave %s at %s: its route changed" % (d["Aircraft"], d["From"]),
                   "Had to leave %s at %s because its route changed." % (d["Aircraft"], d["From"]),
                   x["Load"], "%s-%s group" % (x.get("Orig", "?"), x["Dest"]))
            _set_status(tags, "Stranded")


def arrived(tags, d, label, load):
    arr = d["Time"] + d["Hours"] / 24.0
    _event(tags, arr, "arrived at %s" % d["To"], "Arrived at %s (%s) on %s." % (
        D.airport_label(d["To"]), time_string(arr), d["Aircraft"]), load, label)
    _set_status(tags, "Arrived")


def transfer_board(d, tid, x, take):
    """passengers of transfer group x who board departure d. Returns (tags of the boarding part, tags left at the hub)."""
    add_row(tid, "Changed planes here", x["From"], x["Dest"], take, note="from " + x.get("Aircraft", "?"))
    tags = x.get("Tags", [])
    if not tags:
        if tid and x["Dest"] == d["To"]:
            arrived([tid], d, "%s-%s group" % (x["From"], x["Dest"]), take)
        return [tid] if tid else [], []
    t = state()
    went, left = [], []
    for g in tags:
        if g in t["People"]:
            c = t["People"][g]["Class"]
            (went if x["Load"][c] > 1e-12 and _rng() * x["Load"][c] < take[c] else left).append(g)
        else:
            went.append(g)
            if sum(x["Load"]) - sum(take) > 1e-6:
                left.append(g)
    wait = (d["Time"] - (x["Ready"] - A.connections_cfg()["MinConnectHours"] / 24.0)) * 24.0
    lab = "%s-%s group" % (x["From"], x["Dest"])
    for g in went:
        if g in t["People"]:
            _flew(t["People"][g], d["Route"])
    _event(went, d["Time"], "after %.1f h at %s, boarded %s to %s" % (wait, d["From"], d["Aircraft"], d["To"]),
           "Waited %.1f hours at %s, then boarded %s (%s) to %s." % (wait, d["From"], d["Aircraft"], player_name(d["Owner"]), d["To"]),
           take, lab)
    if x["Dest"] == d["To"]:
        arrived(went + ([tid] if tid else []), d, lab, take)
    if tid:
        went = went + [tid]
    return went, left


def waiting(tags, d, m, load):
    arr = d["Time"] + d["Hours"] / 24.0
    _event(tags, arr, "landed at %s to change planes for %s" % (m["Hub"], m["Dest"]),
           "Landed at %s (%s) and waits for a flight on to %s." % (D.airport_label(m["Hub"]), time_string(arr), m["Dest"]),
           load, "%s-%s group" % (d["From"], m["Dest"]))


def missed(x):
    tags = x.get("Tags")
    if tags:
        _event(tags, x["Expires"], "missed the connection at %s; first flight refunded" % x["Hub"],
               "No seat on a flight from %s to %s in time: missed the connection and got the first fare back." % (x["Hub"], x["Dest"]),
               x["Load"], "%s-%s group" % (x["From"], x["Dest"]))
        _set_status(tags, "Missed connection")


# ---------- month start: keep the records small ----------
def prune():
    t = S.economy.get("Tracking")
    if not isinstance(t, dict):
        return
    cut = current_day() - KEEP_DAYS
    t["Traces"] = {k: v for k, v in t["Traces"].items() if v["Time"] >= cut}
    t["Aircraft"] = [a for a in t["Aircraft"] if a in S.aircraft]
    t["Routes"] = [r for r in t.get("Routes", []) if r in S.routes]
    done = [k for k, v in t["People"].items() if v["Status"] not in ("Shopping", "Travelling")]
    for k in done[:max(0, len(done) - MAX_TRAVELLERS)]:
        del t["People"][k]
    # travellers whose group was lost track of (an aircraft sold with them on board) are closed after a month
    for v in t["People"].values():
        if v["Status"] == "Travelling" and v["Day"] < cut:
            v["Status"] = "Lost track"


# ---------- reports ----------
def flight_traces(aircraft=None):
    """traced departures, newest first: [{"Id", "Aircraft", "From", "To", "Time", ...}]"""
    t = state()
    out = [v for v in t["Traces"].values() if aircraft in (None, "", v["Aircraft"])]
    return sorted(out, key=lambda v: -v["Time"])


# ---------- comparing traced aircraft (Tracking page: comparison table and flow diagram) ----------
def _pax(v):
    return v[0] + v[1]


def _how(w):
    """how a manifest row's passengers travel on: "arrive", "stay" (on this aircraft) or "connect" """
    if w["Dest"] == w.get("_to"):
        return "arrive"
    if w["Kind"] == "Bought here" and w["Note"].startswith("changing planes"):
        return "connect"
    return "stay"


def traced_legs():
    """route legs ["From-To", ...] that have traces, most traced first"""
    cnt = {}
    for v in state()["Traces"].values():
        k = v["From"] + "-" + v["To"]
        cnt[k] = cnt.get(k, 0) + 1
    return sorted(cnt, key=lambda k: -cnt[k])


def _select(leg, aircraft):
    out = [v for v in state()["Traces"].values() if "Loads" in v and (not leg or v["From"] + "-" + v["To"] == leg)]
    if aircraft:
        out = [v for v in out if v["Aircraft"] in aircraft]
    return out


def _days_text(days):
    """departure days in a few words: "every 3 days from 05 Jan" or a short list"""
    first = date_string(civil_from_days(days[0]))[:6]
    gaps = [b - a for a, b in zip(days, days[1:])]
    if not gaps:
        return first
    common = max(set(gaps), key=gaps.count)
    if all(x == common for x in gaps):
        return "every %d days from %s" % (common, first) if common > 1 else "daily from %s" % first
    if gaps.count(common) * 2 > len(gaps):
        return "mostly every %d days from %s" % (common, first)
    return ", ".join(date_string(civil_from_days(x))[:6] for x in days[:6]) + (", ..." if len(days) > 6 else "")


def compare_aircraft(leg=None, aircraft=None):
    """one row per traced aircraft: what its departures carried, on one leg ("DFW-SFO") or on all legs.
    Passenger figures are averages per departure (first + economy); cargo in 100 kg. "Same day as another" counts
    departures on days when another of the compared aircraft also left (they split that day's travellers)."""
    g = {}
    for v in _select(leg, aircraft):
        g.setdefault(v["Aircraft"], []).append(v)
    rows = []
    for aid in sorted(g):
        vs = sorted(g[aid], key=lambda v: v["Time"])
        n = len(vs)
        tot = {"Already on board": 0.0, "Changed planes here": 0.0, "Local": 0.0, "Through": 0.0, "Connecting": 0.0}
        cargo = 0.0
        for v in vs:
            for w in v["Rows"]:
                if w["Kind"] == "Bought here":
                    k = "Connecting" if w["Note"].startswith("changing planes") else \
                        "Through" if w["Note"].startswith("staying on board") else "Local"
                else:
                    k = w["Kind"]
                tot[k] += _pax(w["Load"])
                cargo += w["Load"][2]
        seats = sum(_pax(v["Seats"]) for v in vs)
        days = sorted({int(v["Time"]) for v in vs})
        others = {int(u["Time"]) for b in g if b != aid for u in g[b]}
        rows.append({"Aircraft": aid, "Type": vs[0]["Type"], "Departures": n, "Days it left": _days_text(days),
                     "Same day as another": sum(x in others for x in days),
                     "Already on board": tot["Already on board"] / n, "Changed planes here": tot["Changed planes here"] / n,
                     "Bought here: local": tot["Local"] / n, "Bought here: through": tot["Through"] / n,
                     "Bought here: connecting": tot["Connecting"] / n,
                     "Passengers": sum(tot.values()) / n, "Cargo (100 kg)": cargo / n,
                     "LoadFactor": sum(tot.values()) / seats if seats > 0 else 0.0,
                     "Revenue": sum(v.get("Revenue", 0.0) for v in vs) / n})
    return rows


def leg_flows(leg, aircraft=None):
    """where the passengers on one leg come from and go to, per traced aircraft, totalled over the traced departures:
    {aircraft: {"Departures": n, "In": {(kind, airport): pax}, "Out": {(kind, airport): pax}, "OnBoard": pax}}
    In kinds: "through" (stayed on from the previous stop), "connecting" (changed planes here; airport = where
    they started), "local" (bought a ticket here). Out kinds: "arrive", "stay" (on board to the next stop),
    "connect" (change planes at the end of the leg for airport)."""
    out = {}
    for v in _select(leg, aircraft):
        f = out.setdefault(v["Aircraft"], {"Departures": 0, "In": {}, "Out": {}, "OnBoard": 0.0})
        f["Departures"] += 1
        for w in v["Rows"]:
            pax = _pax(w["Load"])
            if pax <= 1e-9:
                continue
            if w["Kind"] == "Already on board":
                kin = ("through", v.get("Prev") or "?")
            elif w["Kind"] == "Changed planes here":
                kin = ("connecting", w["Orig"])
            else:
                kin = ("local", v["From"])
            f["In"][kin] = f["In"].get(kin, 0.0) + pax
            how = _how(dict(w, _to=v["To"]))
            kout = ("arrive", v["To"]) if how == "arrive" else ("connect", w["Dest"]) if how == "connect" \
                else ("stay", v.get("Next") or w["Dest"])
            f["Out"][kout] = f["Out"].get(kout, 0.0) + pax
            f["OnBoard"] += pax
    return out


def travellers():
    t = state()
    return sorted(t["People"].values(), key=lambda v: -v["Day"])


STATUS_ORDER = ["Shopping", "Travelling", "Arrived", "Stayed home: seats full", "Stayed home: fare",
                "Stayed home: no flight that day", "Stayed home", "Missed connection", "Stranded", "Lost track"]


def status_label(v):
    """a traveller's status, with the reason for staying home ("seats full", "fare", "no flight that day")"""
    return v["Status"] + (": " + v["Why"] if v["Status"] == "Stayed home" and v.get("Why") else "")


def flew_text(v):
    """the routes a traveller flew on, or "-" """
    return " + ".join(v.get("Flew", [])) or "-"


def traveller_summary():
    """the travellers counted by trip (origin-destination and the routes flown) in columns of status and class.
    Returns (rows, columns): rows [{"Trip", "Flew on", <column>: count, ..., "Total"}], columns the count columns in order."""
    cnt, cols = {}, set()
    for v in state()["People"].values():
        key = (v["Orig"] + "-" + v["Dest"], flew_text(v))
        col = (status_label(v), v["Class"])
        cols.add(col)
        row = cnt.setdefault(key, {})
        row[col] = row.get(col, 0) + 1
    rank = lambda s: STATUS_ORDER.index(s) if s in STATUS_ORDER else len(STATUS_ORDER)
    cols = sorted(cols, key=lambda c: (rank(c[0]), c[0], c[1]))
    names = ["%s, %s" % (s, CLASS_NAMES[c]) for s, c in cols]
    rows = []
    for key in sorted(cnt):
        r = {"Trip": key[0], "Flew on": key[1]}
        for c, nm in zip(cols, names):
            r[nm] = cnt[key].get(c, 0)
        r["Total"] = sum(cnt[key].values())
        rows.append(r)
    if rows:
        tot = {"Trip": "TOTAL", "Flew on": ""}
        for nm in names + ["Total"]:
            tot[nm] = sum(r[nm] for r in rows)
        rows.append(tot)
    return rows, names + ["Total"]


def trace_text(tid):
    """a traced departure as plain text: manifest and what happened to its passengers afterwards"""
    r = state()["Traces"].get(tid)
    if r is None:
        return "No such trace."
    lines = ["%s %s, %s: %s %s to %s, departs %s, arrives %s" % (
        r["Aircraft"], r["Type"], player_name(r["Owner"]), r["Route"], r["From"], r["To"],
        time_string(r["Time"]), time_string(r["Arrive"])),
        "Seats: %s" % loads_text(r["Seats"])]
    for w in r["Rows"]:
        lines.append("  %-20s %s-%s  %s%s" % (w["Kind"], w["Orig"], w["Dest"], loads_text(w["Load"]),
                                               ("  " + w["Note"]) if w["Note"] else ""))
    if "Loads" in r:
        lines.append("On board: %s" % loads_text(r["Loads"]))
    lines.append("Afterwards:")
    for e in sorted(r["Events"], key=lambda e: e["Time"]):
        lines.append("  %s  %s" % (time_string(e["Time"]), e["Text"]))
    return "\n".join(lines)


def traveller_story(pid):
    p = state()["People"].get(pid)
    if p is None:
        return "No such traveller."
    return "\n".join([p["Name"] + " (" + p["Status"] + ")"] + ["  %s  %s" % (time_string(e["Time"]), e["Text"]) for e in p["Events"]])
