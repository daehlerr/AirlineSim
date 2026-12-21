"""positions.py -- build 57 (to-do 162, Richard): your own starting position, the way one sets up a chess problem.

A new game may start on another date than data/config.json's (1 Jan 1946): the airlines then start with the era's
short-range aircraft (the newest short-range type the game offers that came out at least two years before) and with the
cash that buys five of them (buying power: $500,000 bought five DC-3s in 1946). A starting position, a short text file in
the game's positions folder, also sets each airline's cash, home base, landing rights and fleet:

    name = Jets arrive 1965
    date = 1965-01-01           (or 1965-01, or 1965: the 1st of a month)
    cash = auto                 (auto: six era aircraft less the fleet_size, at least one; cpi: $500,000 raised by
                                 the price index; or an amount)
    fleet_size = auto           (build 58: the era aircraft each airline starts with, 1 to 20; auto: 1 in the standard
                                 1946 start, 5 in a later one)
    aircraft = auto             (auto: the era's short-range type; or a type, such as Electra)
    pay = off                   (on: the airlines pay that year's price for the landing rights listed, out of their cash)
    Player 1: home ATL; rights BOS, NYC, CHI; fleet 2 Electra, 1 B707; cash 3000000
    Computer 2: rights LON, PAR

An airline's line starts with its number (P1, Airline 1) or its name in the Players table. Anything left out takes the
standard value, so "date = 1965-01-01" alone is a complete position. The Players table still decides who plays and how
(type, policy at start, territory). Listed landing rights are usable from the first day and, unless pay = on, given free
(each recorded at that year's price, its book value). A fleet listed is the airline's whole fleet: new aircraft at its
home base, paid for, without routes; an airline without one gets one era aircraft, as in 1946.

Positions are checked before a game starts (web, Start new game) so a mistake never replaces the game in progress.

To-do 498 (Richard 30 Nov 2026: "boundary conditions: current quantities and their rates of change"; a position should hold
whatever a saved game might): an airline's line may also hold routes, aircraft on order, landing rights still pending and a
policy, and an airline may have several lines (they add up):

    Player 1: route NYC-LAS with 3 B737-300 built 1985 fares 1869/282/440 945/437/187
    Player 1: route NYC-CHI-LAX finite express with 1 DC-6
    Player 1: order 2 B757 1991-03 for NYC-LAS; order 1 B747 1991-06
    Player 1: pending LAS 1990-09, DEN 1990-10; policy Autopilot

A route's stops are joined by - (a repeating route NYC-LAS flies NYC-LAS-NYC...; finite flies once to its end); its aircraft
(with) are new, or built in the year given, and start at its first stop; its fares (F/E/Cargo for each leg, in order) are
the ones given, or else those Optimize prices sets on the first day. Landing rights at its stops are given with the route
(paid with pay = on) where the airline has none. An order is delivered at the airline's home base on the 1st of the month
given (paid already; with pay = on out of the airline's cash) and joins the route named with for, if any. Pending rights
become usable on the date given. Save as a starting position (from_game) writes all of these from the game in progress.
"""
import os
import re

from .state import S, ROOT
from . import data as D
from .util import distance

STANDARD_YEAR = 1946
ERA_GAP_YEARS = 2          # a type is the era's once it has been out this long
ERA_COUNT = 5              # cash = auto buys this many era aircraft (5 DC-3s = $500,000 in 1946)
# build 58 (to-do 172, Richard): an airline may start with several era aircraft; cash = auto then keeps the standard start's
# whole buying power, ERA_TOTAL era aircraft (1946: one DC-3 + $500,000 = six DC-3s): cash = price x (ERA_TOTAL - N), at
# least one aircraft's price
ERA_TOTAL = 6
MAX_START_FLEET = 20
KEYS = ("name", "date", "cash", "aircraft", "pay", "fleet_size", "settings")
KEPT_SETTINGS_OUT = ("Players", "StartDate", "StartPosition", "Started")


def positions_dir():
    return os.path.join(ROOT, "positions")


def names():
    d = positions_dir()
    return sorted(f[:-4] for f in os.listdir(d) if f.endswith(".txt")) if os.path.isdir(d) else []


def read_text(name):
    try:
        with open(os.path.join(positions_dir(), name + ".txt"), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def save_text(name, text):
    """writes positions/<name>.txt; gives "" or the reason it cannot"""
    nm = (name or "").strip()
    if not re.fullmatch(r"[\w \-]+", nm):
        return "use letters, digits, spaces, - and _ only in a position's name (as name = Jets 1965)"
    os.makedirs(positions_dir(), exist_ok=True)
    with open(os.path.join(positions_dir(), nm + ".txt"), "w", encoding="utf-8") as f:
        f.write(text.rstrip("\n") + "\n")
    return ""


def delete(name):
    try:
        os.remove(os.path.join(positions_dir(), name + ".txt"))
        return True
    except OSError:
        return False


# ---------- the era: aircraft and cash for a start year ----------
def _type_price(typ, yr):
    t = D.catalogue()[typ]
    return float(round(t["Price"] * D.cpi_value(max(yr, t["PriceYear"])) / D.cpi_value(t["PriceYear"])))


def cheapest_on_sale(yr, offered=None):
    """build 59 (item 20, Richard's yes): (price, type) of the cheapest type on sale in yr among those offered, or None"""
    cat = D.catalogue()
    ok = [(_type_price(t, yr), t) for t in (offered or list(cat))
          if t in cat and cat[t]["Release"] <= yr <= (cat[t].get("LastSale") or 9999)]
    return min(ok) if ok else None


def era_type(yr, offered=None):
    """the newest short-range type among those offered that came out at least ERA_GAP_YEARS before yr (DC-3 in 1946)"""
    cat = D.catalogue()
    offered = [t for t in (offered or D.offered_setting(D.default_config())) if t in cat]
    ok = [t for t in offered if str(cat[t].get("Role", "")).lower() == "short" and cat[t]["Release"] <= yr - ERA_GAP_YEARS]
    if not ok:
        return "DC-3"
    best = max(cat[t]["Release"] for t in ok)
    return [t for t in ok if cat[t]["Release"] == best][0]


def era_cash(yr, how="auto", typ=None, offered=None, count=1):
    """starting cash for a start in yr: auto (the price of ERA_TOTAL - count era aircraft, at least one: five with the one
    aircraft of the standard start), cpi ($500,000 raised by the price index)"""
    base = float(D.default_config()["StartingCash"])
    if how == "cpi":
        return float(round(base * D.cpi_value(yr) / D.cpi_value(STANDARD_YEAR), -3))
    return float(round(max(1, ERA_TOTAL - count) * _type_price(typ or era_type(yr, offered), yr), -3))


# ---------- reading a position ----------
def _date(text):
    m = re.fullmatch(r"\s*(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?\s*", text or "")
    if not m:
        raise ValueError("write the date as 1965-01-01, 1965-01 or 1965")
    y, mo, d = int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1)
    if not 1 <= mo <= 12:
        raise ValueError("%s: the month must be 1 to 12" % text.strip())
    if d != 1:
        raise ValueError("a game starts on the 1st of a month: write %04d-%02d-01" % (y, mo))
    return [y, mo, 1]


def _money(text):
    t = (text or "").strip().replace("$", "").replace(",", "").replace("_", "")
    try:
        v = float(t)
    except ValueError:
        raise ValueError("\"%s\" is not an amount (write 3000000 or $3,000,000)" % text.strip())
    if v < 0:
        raise ValueError("an amount cannot be below zero")
    return v


def _airport(text):
    code = D.airport_code_of(text)
    if not code:
        sug = D.airport_suggestions(text)
        raise ValueError("no airport \"%s\"%s" % (text.strip(), (" (did you mean %s?)" % " or ".join(sug)) if sug else ""))
    return code


def _type(text):
    t = text.strip()
    for name in D.catalogue():
        if name.lower() == t.lower():
            return name
    raise ValueError("no aircraft type \"%s\" (types: %s)" % (t, ", ".join(D.catalogue())))


def parse(text):
    """a position's text -> {"Name", "Date", "Cash", "Aircraft", "Pay", "Airlines": [(who, {"Home", "Rights", "Fleet",
    "Cash"}), ...]}; ValueError naming the line and how to fix it"""
    out = {"Name": "", "Date": None, "Cash": "auto", "Aircraft": "auto", "Pay": False, "Count": None, "Airlines": []}
    for n, raw in enumerate((text or "").splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            m = re.fullmatch(r"(\w+)\s*=\s*(.*)", line)
            if m and m.group(1).lower() in KEYS:
                k, v = m.group(1).lower(), m.group(2).strip()
                if k == "name":
                    out["Name"] = v
                elif k == "date":
                    out["Date"] = _date(v)
                elif k == "cash":
                    out["Cash"] = v.lower() if v.lower() in ("auto", "cpi") else _money(v)
                elif k == "aircraft":
                    out["Aircraft"] = "auto" if v.lower() == "auto" else _type(v)
                elif k == "pay":
                    if v.lower() not in ("on", "off"):
                        raise ValueError("pay is on or off")
                    out["Pay"] = v.lower() == "on"
                elif k == "fleet_size":
                    out["Count"] = _count(v)
                elif k == "settings":
                    out["Settings"] = _settings(v)
                continue
            if m:
                raise ValueError("unknown setting \"%s\" (settings: %s; an airline's line is \"Player 1: rights BOS, NYC\")"
                                 % (m.group(1), ", ".join(KEYS)))
            if ":" not in line:
                raise ValueError("cannot read this line: write a setting (date = 1965-01-01) or an airline's line "
                                 "(Player 1: home ATL; rights BOS, NYC)")
            who, rest = line.split(":", 1)
            al = {}
            for item in [x.strip() for x in rest.split(";") if x.strip()]:
                w = item.split(None, 1)
                key, val = w[0].lower(), (w[1] if len(w) > 1 else "")
                if key == "home":
                    al["Home"] = _airport(val)
                elif key == "rights":
                    al["Rights"] = [_airport(x) for x in val.split(",") if x.strip()]
                elif key == "fleet":
                    al["Fleet"] = al.get("Fleet", []) + _fleet(val)
                elif key == "cash":
                    al["Cash"] = _money(val)
                elif key == "route":
                    al.setdefault("Routes", []).append(_route(val))
                elif key == "order":
                    al.setdefault("Orders", []).append(_order(val))
                elif key == "pending":
                    al["Pending"] = al.get("Pending", []) + [_pending(x) for x in val.split(",") if x.strip()]
                elif key == "policy":
                    if not val.strip():
                        raise ValueError("write the policy's name, as policy Autopilot")
                    al["Policy"] = val.strip()
                else:
                    raise ValueError("an airline's line has home, rights, fleet, cash, route, order, pending and policy, "
                                     "separated by ; (not \"%s\")" % w[0])
            _merge(out["Airlines"], who.strip(), al)
        except ValueError as e:
            raise ValueError("line %d: %s" % (n, e))
    return out


def _settings(v):
    """to-do 501: settings = FILE (a game's settings, JSON, in the positions folder: Save as a starting position writes one
    beside the position) or game_page (the Game page's, as without the line) -> the settings, or None"""
    import json
    name = v.strip()
    if name.lower() in ("", "game_page", "game page"):
        return None
    if not re.fullmatch(r"[\w \-.]+", name):
        raise ValueError("settings = the name of a settings file in the positions folder, or game_page (not \"%s\")" % name)
    try:
        with open(os.path.join(positions_dir(), name), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError) as e:
        raise ValueError("cannot read the settings file %s in the positions folder (%s)" % (name, e))
    if not isinstance(st, dict) or "Players" in st and not isinstance(st["Players"], list):
        raise ValueError("%s is not a game's settings file" % name)
    return {k: v for k, v in st.items() if k not in KEPT_SETTINGS_OUT}


def with_settings(c, pos):
    """to-do 501: the new game's settings with the position's own settings file over them (Players table kept)"""
    import copy
    st = (pos or {}).get("Settings")
    if not st:
        return c
    out = dict(c)
    out.update(copy.deepcopy(st))
    return out


def _merge(airlines, who, al):
    """to-do 498: an airline may have several lines; they add up (a later home, cash or policy replaces an earlier one)"""
    for w, have in airlines:
        if w.lower() == who.lower():
            for k, v in al.items():
                have[k] = have.get(k, []) + v if isinstance(v, list) else v
            return
    airlines.append((who, al))


def _fleet(val):
    """ "2 Electra, 1 B707 built 1958" -> [(2, "Electra", None), (1, "B707", 1958)]"""
    fl = []
    for x in [x.strip() for x in val.split(",") if x.strip()]:
        mm = re.fullmatch(r"(\d+)\s+(.+?)(?:\s+built\s+(\d{4}))?", x)
        if not mm:
            raise ValueError("write a fleet as \"2 Electra, 1 B707\" or \"1 B707 built 1958\" (\"%s\")" % x)
        fl.append((int(mm.group(1)), _type(mm.group(2)), int(mm.group(3)) if mm.group(3) else None))
    return fl


def _route(val):
    """to-do 498: "NYC-LAS [finite] [express] [with 3 B737-300 built 1985] [fares 1869/282/440 945/437/187]" """
    mm = re.fullmatch(r"(?P<stops>\S+)(?P<flags>(?:\s+(?:finite|express))*)(?:\s+with\s+(?P<fleet>.+?))?"
                      r"(?:\s+fares\s+(?P<fares>.+))?", val.strip(), re.I)
    if not mm or "-" not in mm.group("stops"):
        raise ValueError("write a route as \"route NYC-LAS with 3 B737-300\" (stops joined by -; then finite or express if "
                         "wanted, with and its aircraft, fares and F/E/Cargo for each leg)")
    stops = [_airport(x) for x in mm.group("stops").split("-")]
    flags = mm.group("flags").lower().split()
    out = {"Stops": stops, "Type": "Finite" if "finite" in flags else "Periodic", "Express": "express" in flags,
           "Fleet": _fleet(mm.group("fleet")) if mm.group("fleet") else [], "Fares": None}
    if mm.group("fares"):
        legs = []
        for leg in mm.group("fares").split():
            v = leg.split("/")
            if len(v) != 3:
                raise ValueError("fares are First/Economy/Cargo for each leg, as 1869/282/440 945/437/187 (not \"%s\")" % leg)
            legs.append([_money(x) for x in v])
        out["Fares"] = legs
    return out


def _order(val):
    """to-do 498: "2 B757 1991-03 [for NYC-LAS]" """
    mm = re.fullmatch(r"(\d+)\s+(.+?)\s+(\d{4}(?:-\d{1,2})?(?:-\d{1,2})?)(?:\s+for\s+(\S+))?", val.strip(), re.I)
    if not mm:
        raise ValueError("write an order as \"order 2 B757 1991-03\" (delivered on the 1st of that month), and for NYC-LAS "
                         "to put the aircraft on that route when delivered")
    d = _date(mm.group(3).split("-")[0] + ("-" + mm.group(3).split("-")[1] if "-" in mm.group(3) else ""))
    return {"Count": int(mm.group(1)), "Type": _type(mm.group(2)), "Date": d,
            "For": [_airport(x) for x in mm.group(4).split("-")] if mm.group(4) else None}


def _pending(x):
    """to-do 498: "LAS 1990-09" -> (code, date usable)"""
    w = x.split()
    if len(w) != 2:
        raise ValueError("write landing rights still pending as \"pending LAS 1990-09\" (the airport, then the date they "
                         "become usable)")
    return (_airport(w[0]), _date(w[1]))


def _count(text):
    """build 58 (to-do 172): the era aircraft each airline starts with (None: auto)"""
    v = str(text).strip()
    if v.lower() == "auto":
        return None
    if not v.isdigit() or not 1 <= int(v) <= MAX_START_FLEET:
        raise ValueError("fleet_size is auto or a whole number from 1 to %d, such as fleet_size = 3 (not \"%s\")" % (MAX_START_FLEET, v))
    return int(v)


def standard(date=None, count=None):
    """a position with only a date (the Game page's Start date box) and (build 58) the Aircraft at start box"""
    return {"Name": "", "Date": list(date) if date else None, "Cash": "auto", "Aircraft": "auto", "Pay": False,
            "Count": count, "Airlines": []}


def standard_q(pos):
    return not pos or (not pos["Airlines"] and (pos["Date"] is None or pos["Date"][:2] == list(D.default_config()["StartDate"][:2]))
                       and pos["Cash"] == "auto" and pos["Aircraft"] == "auto" and pos.get("Count") in (None, 1))


def _who(who, players):
    """the airline (P1, P2, ...) a line names: P1, Airline 1, Player 1 by number, or its name in the Players table"""
    w = who.strip()
    m = re.fullmatch(r"(?:p|airline|player)\s*(\d+)", w, re.I)
    if m and 1 <= int(m.group(1)) <= len(players):
        return "P%s" % m.group(1)
    for k, r in enumerate(players, start=1):
        if str(r.get("Name", "")).strip().lower() == w.lower():
            return "P%d" % k
    if m:
        raise ValueError("there is no airline %s (the Players table has %d)" % (w, len(players)))
    raise ValueError("no airline named \"%s\" in the Players table (names: %s; or write P1, P2, ...)" % (
        w, ", ".join(str(r.get("Name")) for r in players)))


def plan(pos, c, players, territories):
    """what a position does to a new game, checked: {"Date", "Cash", "Aircraft", "Pay", "Era", "Airlines": {P: {...}}};
    c is the new game's config (offered types, slots, Regional settings), players its Players list, territories each
    airline's territory in the new game (None: any). ValueError with every problem, each saying how to fix it."""
    from . import regional as RG
    c = with_settings(c, pos)          # to-do 501: the position's own settings, if it has them
    date = list(pos.get("Date") or c["StartDate"])
    yr = date[0]
    probs = []
    if not (1938 <= yr < int(c["EndDate"][0])):
        probs.append("the date %04d-%02d must be before the game's last year (%d)" % (yr, date[1], c["EndDate"][0]))
    offered = D.offered_setting(c)
    cat = D.catalogue()
    era = era_type(yr, offered)
    typ = era if pos.get("Aircraft", "auto") == "auto" else pos["Aircraft"]
    if typ not in offered:
        probs.append("aircraft = %s: the game does not offer that type (tick it under Aircraft types, or write aircraft = auto)" % typ)
    elif cat[typ]["Release"] > yr:
        probs.append("aircraft = %s: it first flies in %d, after the start (write aircraft = auto: %s)" % (typ, cat[typ]["Release"], era))
    # build 58 (to-do 172, Richard): auto = one aircraft in the standard 1946 start, five of the era's for a later start
    # (Richard 5 Nov: "give each airline its 5 era aircraft as a fleet instead of cash")
    count = pos.get("Count") or (1 if date[:2] == [STANDARD_YEAR, 1] else ERA_TOTAL - 1)
    how = pos.get("Cash", "auto")
    cash = era_cash(yr, how, typ if typ in cat else None, offered, count) if how in ("auto", "cpi") else float(how)
    if how == "auto" and date[:2] == [STANDARD_YEAR, 1] and typ == "DC-3":
        # the standard start keeps data/config.json's cash exactly; build 58 (to-do 172): less one DC-3 for each extra one
        pr = _type_price(typ, yr)
        cash = max(pr, float(c["StartingCash"]) - (count - 1) * pr)
    if how in ("auto", "cpi"):
        # build 59 (item 20, Richard 6 Nov): no airline starts unable to buy any aircraft: at least the price of the cheapest
        # type on sale in the start year (1965: $2,179,931 instead of $1,082,000)
        cheap = cheapest_on_sale(yr, offered)
        if cheap and cash < cheap[0]:
            cash = float(cheap[0])
    st = dict(RG.DEFAULTS)
    st.update(c.get("Regional") or {})
    regional = c.get("GameType") == "Regional"
    shared = list(st["SharedPorts"]) + (list(c.get("WorldFixed", [])) if st.get("FuelStopsShared", True) else []) \
        + list(st.get("SteppingStones") or [])
    n_slots = int((c.get("LandingRights") or {}).get("SlotsPerAirport", 2))
    used = {}
    airlines = {}
    for who, al in pos.get("Airlines", []):
        try:
            p = _who(who, players)
        except ValueError as e:
            probs.append(str(e))
            continue
        k = int(p[1:])
        if players[k - 1].get("Type") == "Inactive":
            probs.append("%s is Inactive in the Players table: make it Human or Computer, or take its line out" % who)
            continue
        t = territories[k - 1] if regional else None
        regs = {r for x in (RG.parts(t) or []) for r in st["Territories"][x]} if t else None

        def may(code):
            return regs is None or code in shared or D.airport(code)["Region"] in regs
        home = al.get("Home")
        if home and not may(home):
            probs.append("%s: home %s is outside its territory (%s) and not a shared port" % (who, home, t))
        for code in al.get("Rights", []):
            if not may(code):
                probs.append("%s: rights at %s are outside its territory (%s) and not a shared port" % (who, code, t))
            if not D.airport_open_q(code, yr):
                probs.append("%s: %s opens only in %d" % (who, code, D.airport(code)["Opens"]))
            used.setdefault(code, []).append(who)
        def type_ok(ft, what, built=None):
            if ft not in offered:
                probs.append("%s: %sthe game does not offer the %s (tick it under Aircraft types)" % (who, what, ft))
            elif cat[ft]["Release"] > yr:
                probs.append("%s: %sthe %s first flies in %d" % (who, what, ft, cat[ft]["Release"]))
            elif built is not None and not (cat[ft]["Release"] <= built <= yr):
                probs.append("%s: %sa %s built in %d: it must be built from %d (its first year) to %d" % (
                    who, what, ft, built, cat[ft]["Release"], yr))
        for x in al.get("Fleet", []):
            type_ok(x[1], "", x[2] if len(x) > 2 else None)
        # to-do 498: routes (their stops' rights come with them), orders, pending rights, policy
        held = set(al.get("Rights", [])) | ({home} if home else set())
        stops_of = []
        for r in al.get("Routes", []):
            nm = "-".join(r["Stops"])
            stops_of.append(r["Stops"])
            if len(r["Stops"]) > 8:
                probs.append("%s: route %s has more than 8 airports" % (who, nm))
            n = len(r["Stops"])
            pairs = ([[r["Stops"][k], r["Stops"][(k + 1) % n]] for k in range(n)] if r["Type"] == "Periodic"
                     else [[r["Stops"][k], r["Stops"][k + 1]] for k in range(n - 1)])
            if any(a == b for a, b in pairs):
                probs.append("%s: route %s has the same airport twice in a row (last to first too, on a repeating route)" % (who, nm))
            for code in r["Stops"]:
                if not may(code):
                    probs.append("%s: route %s stops at %s, outside its territory (%s)" % (who, nm, code, t))
                if not D.airport_open_q(code, yr):
                    probs.append("%s: route %s: %s opens only in %d" % (who, nm, code, D.airport(code)["Opens"]))
                if code not in held:
                    held.add(code)
                    used.setdefault(code, []).append(who)
            for x in r["Fleet"]:
                type_ok(x[1], "route %s: " % nm, x[2])
                if x[1] in cat:
                    far = [a + "-" + b for a, b in pairs if distance(a, b) > cat[x[1]]["Range"]]
                    if far:
                        probs.append("%s: route %s: the %s cannot fly %s (range %d miles)" % (
                            who, nm, x[1], ", ".join(far), cat[x[1]]["Range"]))
            if r["Fares"] is not None and len(r["Fares"]) != len(pairs):
                probs.append("%s: route %s has %d legs but %d fares are given (F/E/Cargo for each leg)" % (
                    who, nm, len(pairs), len(r["Fares"])))
        for o in al.get("Orders", []):
            type_ok(o["Type"], "order: ")
            if o["Date"][:2] <= date[:2]:
                probs.append("%s: an order delivered %04d-%02d must come after the start (%04d-%02d); put it in the fleet "
                             "instead" % (who, o["Date"][0], o["Date"][1], date[0], date[1]))
            if o["For"] and o["For"] not in stops_of:
                probs.append("%s: an order is for route %s, which is not one of its routes in the position" % (
                    who, "-".join(o["For"])))
        for code, when in al.get("Pending", []):
            if when[:2] <= date[:2]:
                probs.append("%s: rights at %s pending until %04d-%02d must become usable after the start; list them under "
                             "rights instead" % (who, code, when[0], when[1]))
            if not may(code):
                probs.append("%s: rights at %s are outside its territory (%s)" % (who, code, t))
            used.setdefault(code, []).append(who)
        if al.get("Policy"):
            from . import policy as POL
            if not POL.preset_text(POL.preset_alias(al["Policy"])):
                probs.append("%s: no policy named %s (policy Autopilot, or the name of a policy file)" % (who, al["Policy"]))
        airlines[p] = dict(al)
    for code, ws in sorted(used.items()):
        cap = max(n_slots, int(st["SharedSlots"])) if regional and code in shared else n_slots
        if len(ws) > cap:
            probs.append("%s has %d landing slots but %d airlines list it (%s): take it off %d of them" % (
                code, cap, len(ws), ", ".join(ws), len(ws) - cap))
        dup = {w for w in ws if ws.count(w) > 1}
        if dup:
            probs.append("%s lists %s twice" % (", ".join(sorted(dup)), code))
    if probs:
        raise ValueError("; ".join(probs))
    return {"Date": date, "Cash": cash, "Aircraft": typ, "Era": era, "Pay": bool(pos.get("Pay")), "Airlines": airlines,
            "Count": count, "Standard": standard_q(pos) and not pos.get("Settings"), "Settings": pos.get("Settings")}


# ---------- to-do 498: putting a position's airline in the new game ----------
def new_aircraft(p, x, start, at):
    """one aircraft of fleet entry x = (count, type, built year or None) at airport at, new or built in that year"""
    from . import actions as A
    aid = A.create_aircraft(p, x[1], S.config["DefaultSplit"], start, at)
    if len(x) > 2 and x[2]:
        S.aircraft[aid]["Purchased"] = [int(x[2]), 1, 1]
    return aid


def apply_airline(p, al, start, pay):
    """to-do 498: airline p's routes (with their aircraft, fares and the rights at their stops), orders, pending rights and
    policy from a checked position; gives the routes whose fares Optimize prices should set once the month has opened"""
    from . import actions as A, policy as POL
    from .util import next_id, month_index, current_day
    from .util import adjust_cash, log_message
    reprice = []

    def rights_at(code, eff):
        if any(r["Player"] == p and r["Airport"] == code for r in S.rights.values()):
            return
        price = D.landing_rights_price(code)
        A.grant_rights(p, code, price, list(start), list(eff))
        if pay:
            adjust_cash(p, -price, "LandingRights", "Starting position: landing rights at " + code)
    home = S.players[p].get("HomeBase") or S.config.get("HomeBase")
    by_stops = {}
    for r in al.get("Routes", []):
        for code in r["Stops"]:
            if code != home:
                rights_at(code, start)
        rid = next_id("Route", "R")
        A.do_create_route(p, {"Route": rid, "Airports": list(r["Stops"]), "Type": r["Type"],
                              "Name": A.unique_route_name(p, "-".join(r["Stops"])), "Spacing": True,
                              **({"Express": True} if r["Express"] else {}),
                              **({"Prices": r["Fares"], "PricesWhy": "the starting position's fares"} if r["Fares"] else {})})
        if rid not in S.routes:
            continue
        by_stops.setdefault(tuple(r["Stops"]), rid)
        for x in r["Fleet"]:
            for _ in range(x[0]):
                aid = new_aircraft(p, x, start, r["Stops"][0])
                A.switch_route(aid, rid, current_day())
        if not r["Fares"]:
            reprice.append(rid)
    for o in al.get("Orders", []):
        for _ in range(o["Count"]):
            oid = next_id("Order", "OR")
            price = D.aircraft_price(o["Type"])
            S.orders[oid] = {"Id": oid, "Player": p, "Type": o["Type"], "Split": list(S.config["DefaultSplit"]),
                             "Price": price, "Ordered": list(start), "Delivery": month_index(o["Date"])}
            if o["For"] and tuple(o["For"]) in by_stops:
                S.orders[oid]["Route"] = by_stops[tuple(o["For"])]
            if pay:
                adjust_cash(p, -price, "AircraftPurchase", "Starting position: ordered %s %s" % (o["Type"], oid))
    for code, when in al.get("Pending", []):
        rights_at(code, when)
    if al.get("Policy"):
        name = POL.preset_alias(al["Policy"])
        S.players[p]["StartPolicy"] = name
        res = POL.start_with_preset(p, name)
        if res:
            log_message(p, "Starting position, policy: " + res + ".")
    return reprice


def describe(pl):
    """one line for the status line and the first message"""
    if not pl or pl.get("Standard"):
        return ""
    n = pl.get("Count") or 1
    return "start %s, each airline %s and %s %s%s" % (
        "%04d-%02d-01" % tuple(pl["Date"][:2]), "${:,.0f}".format(pl["Cash"]), "one" if n == 1 else str(n), pl["Aircraft"],
        "; the position's own rights and fleets" if pl["Airlines"] else "")


def from_game(name, with_settings_file=True):
    """the game in progress as a starting position's text: the 1st of the next month (today if it is the 1st), each
    airline's cash, home base, landing rights and fleet; to-do 498: also its routes (their aircraft, with the year each was
    built, and their fares), aircraft on order (with the route each joins), landing rights still pending, and its policy
    at start; to-do 501: the game's settings, written to NAME_settings.json beside it. Aircraft keep the airline's default
    layout, and statistics, messages and Other Airlines' history start afresh"""
    from .util import current_date, add_months, player_ids, player_name, home_base, month_from_index
    d = list(current_date())
    start = d[:2] + [1] if d[2] == 1 else add_months(d, 1)[:2] + [1]
    lines = ["# made from the game in progress on %04d-%02d-%02d (Game page, Save as a starting position)" % tuple(d),
             "name = %s" % name, "date = %04d-%02d-01" % tuple(start[:2]), "cash = auto", "aircraft = auto", "pay = off"]
    if with_settings_file:
        # to-do 501: the game's settings beside the position, so a game started from it plays by the same rules
        import json
        fn = "%s_settings.json" % name
        os.makedirs(positions_dir(), exist_ok=True)
        with open(os.path.join(positions_dir(), fn), "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in S.config.items() if k not in KEPT_SETTINGS_OUT}, f, indent=1)
        lines.append("settings = %s" % fn)

    def fleet_text(acs):
        n = {}
        for a in acs:
            y = int(a.get("Purchased", start)[0])
            k = (a["Type"], y if y < start[0] else None)
            n[k] = n.get(k, 0) + 1
        return ", ".join("%d %s%s" % (c, t, (" built %d" % y) if y else "") for (t, y), c in sorted(n.items(), key=lambda x: (x[0][0], x[0][1] or 0)))
    for p in player_ids():
        pl = S.players[p]
        if pl.get("Type") == "Inactive" or pl.get("Bankrupt"):
            continue
        who = player_name(p)
        rs = [r for r in S.rights.values() if r["Player"] == p]
        rights = sorted({r["Airport"] for r in rs if list(r["Effective"])[:2] <= start[:2]})
        pending = sorted({(r["Airport"], tuple(r["Effective"][:2])) for r in rs if list(r["Effective"])[:2] > start[:2]})
        on_route = {}
        idle = []
        for a in S.aircraft.values():
            if a["Owner"] == p:
                if a.get("Route") and a["Route"] in S.routes and not S.routes[a["Route"]].get("Reposition"):
                    on_route.setdefault(a["Route"], []).append(a)
                else:
                    idle.append(a)
        items = ["home %s" % home_base(p), "cash %d" % round(pl["Cash"])]
        if rights:
            items.append("rights " + ", ".join(rights))
        if idle:
            items.append("fleet " + fleet_text(idle))
        if pl.get("StartPolicy"):
            items.append("policy %s" % pl["StartPolicy"])
        lines.append("%s: %s" % (who, "; ".join(items)))
        stops = {}
        for rid in sorted(S.routes, key=lambda k: S.routes[k].get("Created") or [0]):
            r = S.routes[rid]
            if r["Owner"] != p or r.get("Reposition"):
                continue
            stops[rid] = "-".join(r["Airports"])
            txt = "route " + stops[rid]
            if r.get("Type") == "Finite":
                txt += " finite"
            if r.get("Express"):
                txt += " express"
            if on_route.get(rid):
                txt += " with " + fleet_text(on_route[rid])
            if r.get("Prices"):
                txt += " fares " + " ".join("/".join("%d" % round(x) for x in leg) for leg in r["Prices"])
            lines.append("%s: %s" % (who, txt))
        orders = {}
        for o in S.orders.values():
            if o["Player"] == p:
                k = (o["Type"], tuple(month_from_index(o["Delivery"])[:2]), stops.get(o.get("Route", "")))
                orders[k] = orders.get(k, 0) + 1
        for (t, ym, rt), c in sorted(orders.items(), key=lambda x: (x[0][1], x[0][0])):
            if list(ym) <= start[:2]:
                ym = tuple(add_months(start, 1)[:2])     # delivered on the first day: the 1st of the next month
            lines.append("%s: order %d %s %04d-%02d%s" % (who, c, t, ym[0], ym[1], (" for " + rt) if rt else ""))
        if pending:
            lines.append("%s: pending %s" % (who, ", ".join("%s %04d-%02d" % (c, ym[0], ym[1]) for c, ym in pending)))
    return "\n".join(lines) + "\n"
