"""reports.py -- business metrics by airline, route and aircraft (spec 4) (Reports.wl).
Every report returns a list of dicts (one per row); web.py turns one into an HTML table.
Periods: "ThisMonth", "LastMonth", "Last3Months", "Last12Months", "All".
"""
import math

from .state import S
from .util import start_cash as start_cash_of
from .util import gone_word
from .util import (current_month_index, current_date, month_index, month_from_index, whole_years_between, date_string,
                   pad_stat, STAT_LENGTH, player_ids, player_name, fmt_money, fmt_pct, fmt_num, INF, current_year, distance)
from . import util as U
from . import data as D
from . import taxes as TX
from . import actions as A
from . import regional as RG
from . import coverage as CV
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up


def parse_stat_key(mi, k):
    s = k.split("|")
    return {"Month": mi, "Player": s[0], "Route": s[1], "Aircraft": s[2], "From": s[3], "To": s[4]}


def period_months(period):
    mi = current_month_index()
    if period == "ThisMonth":
        return mi, mi
    if period == "LastMonth":
        return mi - 1, mi - 1
    if period == "Last12Months":
        return mi - 12, mi - 1
    if period == "Last3Months":
        # build 41: the Fleet mix sell-down judges aircraft by their last three months
        return mi - 3, mi - 1
    return -INF, INF


def stat_rows(period, flt, summary=False):
    """[(parsedKey, vector)] pairs matching a filter on the parsed key; summary rows ("*") only when asked"""
    lo, hi = period_months(period)
    out = []
    for m, rows in S.stats.items():
        mi = int(m)
        if lo <= mi <= hi:
            for k, v in rows.items():
                pk = parse_stat_key(mi, k)
                if (pk["Route"] == "*") == bool(summary) and flt(pk):
                    out.append((pk, v))
    return out


def sum_vectors(rows):
    tot = [0.0] * STAT_LENGTH
    for _, v in rows:
        v = pad_stat(v)
        tot = [a + b for a, b in zip(tot, v)]
    return tot


def vector_summary(v):
    """derived figures from a stats vector"""
    cap_u = 2 * v[1] + v[2] + v[3]
    load_u = 2 * v[4] + v[5] + v[6]
    rev = v[7] + v[8] + v[9]
    return {"Departures": round(v[0]),
            "Passengers": round(v[4] + v[5]), "Cargo100kg": round(v[6]),
            "LoadFactor": load_u / cap_u if cap_u > 0 else 0.0,
            "LF First": v[4] / v[1] if v[1] > 0 else 0.0, "LF Economy": v[5] / v[2] if v[2] > 0 else 0.0,
            "LF Cargo": v[6] / v[3] if v[3] > 0 else 0.0,
            "Revenue": rev + v[19], "Cost": v[10] + v[19], "Profit": rev - v[10],
            "Miles": v[11], "Hours": v[12], "Connecting": round(v[16]), "Depreciation": v[18], "Mail": v[19]}


def month_totals(p, mi):
    return vector_summary(pad_stat(S.stats.get(str(mi), {}).get(p + "|*|*|*|*", [0.0] * STAT_LENGTH)))


def airline_report(period="LastMonth", viewer=None):
    """every airline side by side; viewer (to-do 518): another airline's row shows only what it flies and its net worth"""
    from .simulation import net_worth
    from . import ways as WY
    out = []
    for p in player_ids():
        s = vector_summary(sum_vectors(stat_rows(period, lambda k, p=p: k["Player"] == p, True)))
        pl = S.players[p]
        out.append({"Airline": player_name(p), "Type": pl["Type"] + ((" (%s)" % gone_word(p)) if pl.get("Bankrupt") else ""),
                    "Cash": pl["Cash"], "NetWorth": net_worth(p),
                    "Fleet": len(A.aircraft_of(p)), "OnOrder": len(A.orders_of(p)), "Routes": len(A.routes_of(p)),
                    "Airports": len(A.effective_airports(p)), "Pending": len(A.held_airports(p)) - len(A.effective_airports(p)),
                    "Departures": s["Departures"], "Passengers": s["Passengers"], "LoadFactor": s["LoadFactor"],
                    "Revenue": s["Revenue"], "Cost": s["Cost"], "Profit": s["Profit"]})
        if WY.rival_view(viewer, p):
            out[-1].update({"Cash": "-", "Fleet": len(flying_aircraft(p)), "OnOrder": "-", "Routes": len(flown_routes(p)),
                            "Airports": len(flown_airports(p)), "Pending": "-"})
        # build 62 (to-do 200): people served now (thousands) and their share of the territory or the world
        ps = CV.people_served(p)
        out[-1].update({"PeopleServed": round(ps["People"]), "PeopleShare": ps["Share"]})
        # build 54 (to-do 128): a Regional game shows each airline's territory and service score beside its profit
        sc = RG.score(p)
        if RG.on_q():
            out[-1].update({"Territory": pl.get("Territory", ""),
                            "PassengerShare": sc["PassengerShare"] if sc else 0.0,
                            "AirportShare": sc["AirportShare"] if sc else 0.0,
                            "ServiceScore": sc["Score"] if sc else 0.0})
    return out


def net_worth_report(viewer=None):
    """to-do 360 (naive-bot tests, 14 Nov 2026): each airline's net worth part by part (simulation.net_worth_parts). Four
    bots asked; one thought it was losing because computers with fewer aircraft but ten on order showed more net worth"""
    from .simulation import net_worth_parts
    from . import ways as WY
    out = []
    for p in player_ids():
        x = net_worth_parts(p)
        out.append({"Airline": player_name(p), "Cash": x["Cash"], "Aircraft at sale value": x["Aircraft"],
                    "Orders at refund value": x["Orders"], "Landing rights at bank bid": x["Rights"],
                    "Income tax owed": -x["TaxOwed"],
                    "NetWorth": x["Cash"] + x["Aircraft"] + x["Orders"] + x["Rights"] - x["TaxOwed"]})
        if WY.rival_view(viewer, p):
            # to-do 518: another airline's net worth, the score, but not what it is made of
            out[-1].update({k: "-" for k in ("Cash", "Aircraft at sale value", "Orders at refund value",
                                             "Landing rights at bank bid", "Income tax owed")})
    return out


def leg_name(rid, a, b):
    """A leg flown both ways (New York-Nuuk and Nuuk-New York) is reported as one leg, both directions combined.
    It is named in the direction in which the route first flies it."""
    pairs = A.route_leg_pairs(S.routes[rid]) if rid in S.routes else []
    k = sorted([a, b])
    for pr in pairs:
        if sorted(pr) == k:
            return "-".join(pr)
    return "-".join(k)


def combined_legs(r):
    """one entry per leg of a route, both directions together: ["A-B", [[a, b], [b, a]] or [[a, b]]]"""
    g = {}
    for pr in A.route_leg_pairs(r):
        lst = g.setdefault(tuple(sorted(pr)), [])
        if pr not in lst:
            lst.append(pr)
    return [["-".join(v[0]), v] for v in g.values()]


def route_report(p, period="LastMonth"):
    rows = stat_rows(period, lambda k: k["Player"] == p and k["Route"] != "FIXED")
    g = {}
    for pk, v in rows:
        g.setdefault((pk["Route"], leg_name(pk["Route"], pk["From"], pk["To"])), []).append((pk, v))
    out = []
    for (rid, leg), rs in g.items():
        s = vector_summary(sum_vectors(rs))
        out.append({"Route": rid, "Name": S.routes[rid]["Name"] if rid in S.routes else "(deleted)",
                    "Leg": leg, "Departures": s["Departures"], "Passengers": s["Passengers"],
                    "LF": s["LoadFactor"], "LF First": s["LF First"], "LF Economy": s["LF Economy"], "LF Cargo": s["LF Cargo"],
                    "Changed planes here": s["Connecting"],
                    "Revenue": s["Revenue"], "Cost": s["Cost"], "Profit": s["Profit"]})
    return sorted(out, key=lambda x: (x["Route"], x["Leg"]))


def route_summary_report(p, period="LastMonth"):
    """one line per route, all its legs and both directions together (build 32, to-do 19); route_report has the legs.
    Passengers counts a passenger once on each leg flown."""
    rows = stat_rows(period, lambda k: k["Player"] == p and k["Route"] != "FIXED")
    g = {}
    for pk, v in rows:
        g.setdefault(pk["Route"], []).append((pk, v))
    feed = route_feed(p, period)
    trim = trim_status(p)
    on = {}         # build 60b (Richard 6 Nov 22:38Z): the aircraft flying each route now
    for a in A.aircraft_of(p):
        if a["Route"]:
            on[a["Route"]] = on.get(a["Route"], 0) + 1
    out = []
    for rid, rs in g.items():
        s = vector_summary(sum_vectors(rs))
        r = S.routes.get(rid)
        fd = feed.get(rid, 0.0)
        out.append({"Route": rid, "Name": r["Name"] if r else "(deleted)", "Airports": "-".join(r["Airports"]) if r else "",
                    "Legs": len(combined_legs(r)) if r else len({leg_name(rid, pk["From"], pk["To"]) for pk, _ in rs}),
                    "Aircraft": on.get(rid, 0), "Departures": s["Departures"], "Passengers": s["Passengers"], "LF": s["LoadFactor"],
                    "Changed planes here": s["Connecting"],
                    "Revenue": s["Revenue"], "Cost": s["Cost"], "Profit": s["Profit"],
                    "Connecting revenue": fd, "Profit with connecting": s["Profit"] + fd,
                    "Trim losers": trim.get(rid, "") if r else "deleted"})
    return sorted(out, key=lambda x: x["Route"])


def route_aircraft(p, rid):
    """build 60b (Richard 6 Nov 2026 22:38Z): the aircraft flying route rid now, one row each, with what Trim losers sees of
    them: last month's profit on this route, its share of the route's connecting revenue, and its losing months in a row"""
    from . import policy as POL
    from . import policyfleet as POLF
    from .util import civil_from_days
    planes = sorted([a for a in A.aircraft_of(p) if a["Route"] == rid], key=lambda a: a["Id"])
    if not planes:
        return []
    mi = current_month_index() - 1
    rows = POLF._month_rows(p, mi)
    fd = POLF._month_feed(p, mi).get(rid, 0.0) / len(planes)
    st = POL.settings(p, "TrimLosers")
    feeds = {}
    out = []
    for a in planes:
        dep, prof = rows.get((a["Id"], rid), (0, 0.0))
        k, last = POLF.losing_streak(p, a, st, feeds)
        out.append({"Id": a["Id"], "Type": a["Type"], "Age": whole_years_between(a["Purchased"], current_date()),
                    "On this route since": date_string(civil_from_days(a["RouteSince"])) if a.get("RouteSince") is not None else "-",
                    "Departures last month": dep, "Profit last month": prof if dep else None,
                    "Connecting revenue": fd if dep else None, "Profit with connecting": prof + fd if dep else None,
                    "Losing months": k if last is not None else "-", "SaleValue": D.aircraft_sale_value(a["Id"])})
    return out


def route_feed(p, period="LastMonth"):
    """build 60 (Richard 6 Nov): {route: connecting revenue} over the period, as Trim losers counts it
    (policyfleet._month_feed: the onward flights' share of the fares of the passengers the route brought to a change of
    plane, only for seats the onward flights would otherwise not have sold). The demand table behind it keeps 13 months,
    so "All" counts the last 13 months only"""
    from . import policyfleet as POLF
    lo, hi = period_months(period)
    have = [int(m) for m in S.economy.get("Demand", {})]
    out = {}
    for m in have:
        if lo <= m <= hi:
            for rid, v in POLF._month_feed(p, m).items():
                out[rid] = out.get(rid, 0.0) + v
    return out


def trim_status(p):
    """build 60 (Richard 6 Nov): {route: why Trim losers keeps its aircraft there, or will move them}, as it judges them on
    the 1st: each aircraft's losing months in a row on the route, its share of the route's connecting revenue counted"""
    from . import policy as POL
    from . import policyfleet as POLF
    md = POL.mode(p, "TrimLosers")
    out = {}
    if md == "off":
        return {r["Id"]: "off" for r in A.routes_of(p)}
    st = POL.settings(p, "TrimLosers")
    by_route = {}
    for a in A.aircraft_of(p):
        if a["Route"]:
            by_route.setdefault(a["Route"], []).append(a)
    feeds = {}
    busy = POLF.trim_busy(p)
    move_after, sell_after = int(st["MoveAfter"]), int(st["SellAfter"])
    for r in A.routes_of(p):
        rid = r["Id"]
        planes = by_route.get(rid, [])
        if not planes:
            out[rid] = "no aircraft: deleted on the 1st"
            continue
        if r.get("Type") != "Periodic" or rid in S.players[p].get("PolicyFerries", []):
            out[rid] = "not judged (not a regular route)"
            continue
        if st.get("Judge") == "aircraft":
            out[rid] = "judges whole aircraft, not routes"
            continue
        kept = [POL.kept_in_place(p, a) for a in planes]
        if all(kept):
            out[rid] = "kept: Keep last" if r.get("KeepLast") else "kept: last aircraft for a Serve city"
            continue
        moved = POLF._trimmed(p)
        worst = None
        waiting = False
        for a in planes:
            if a["Id"] in busy:
                waiting = True
                continue
            if not POL._settled(a) or POL.kept_in_place(p, a):
                continue
            k, last = POLF.losing_streak(p, a, st, feeds)
            if last is None:
                continue
            m = moved.get(a["Id"])
            sell = bool(sell_after) and (not move_after or bool(m and m["Route"] != rid))
            lim = sell_after if sell else move_after
            if worst is None or k > worst[0]:
                worst = (k, "sold" if sell else "moved", lim)
        if worst is None and waiting:
            out[rid] = "kept: Replace or another order is dealing with it"
        elif worst is None:
            out[rid] = "kept: too new to judge (settle_months=%d)" % int(st["SettleMonths"])
        elif worst[0] == 0:
            out[rid] = "kept: paid last month"
        elif not worst[2]:
            out[rid] = "losing %d month%s in a row; never moved (move_after=0)" % (worst[0], "s" if worst[0] != 1 else "")
        elif worst[0] < worst[2]:
            out[rid] = "losing %d month%s in a row; %s at %d" % (worst[0], "s" if worst[0] != 1 else "",
                                                                 "moves" if worst[1] == "moved" else "sold", worst[2])
        else:
            out[rid] = "losing %d month%s in a row: due to be %s" % (worst[0], "s" if worst[0] != 1 else "", worst[1])
    return out


DEMAND_FIGURES = ["Wanted", "Flew", "No seat", "From full flights", "Other airline", "Stayed home"]
CLASS_NAMES = ["First", "Economy", "Cargo"]


def trip_kind(kind):
    if kind == "":
        return "nonstop"
    if kind == "T":
        return "through (stays on board)"
    return "connecting at " + kind[2:]


def demand_report(p, period="LastMonth"):
    """Demand by trip (batch 2, request 7a): for each route, trip sold on it (where the travellers board and where
    they get off) and class, over the period: travellers whose first choice it was (Wanted), carried (Flew),
    turned away because no seat was left for them (No seat: aircraft full, onward flight full, or seats kept for
    passengers paying more per leg), carried after finding another flight full (From full flights), and the
    market's travellers who chose another airline or stayed home because of the fare and travel time, shared
    among the airline's offers. Passengers are people, cargo is in 100 kg. Kept for the last 13 months."""
    lo, hi = period_months(period)
    tot = {}
    for m, rows in S.economy.get("Demand", {}).items():
        if lo <= int(m) <= hi:
            for k, v in rows.items():
                s = k.split("|")
                if s[0] == p:
                    key = tuple(s[1:])
                    acc = tot.setdefault(key, [0.0] * 18)
                    for i in range(18):
                        acc[i] += v[i]
    out = []
    for (rid, frm, dest, kind), v in sorted(tot.items()):
        for c in range(3):
            f = [v[3 * i + c] for i in range(6)]
            if f[0] + f[1] + f[4] < 0.05:
                continue
            row = {"Route": rid, "Trip": frm + "-" + dest, "Kind": trip_kind(kind), "Class": CLASS_NAMES[c]}
            for name, x in zip(DEMAND_FIGURES, f):
                row[name] = x
            row["No seat %"] = fmt_pct(f[2] / f[0]) if f[0] > 0.005 else "-"
            out.append(row)
    return out


def gone_aircraft_info(p, aid):
    """build 34: {"Type", "Status"} of an aircraft the airline no longer has: from the record kept when it was sold or
    seized (players[p]["GoneAircraft"]), else from the ledger (games saved before build 34)"""
    rec = S.players.get(p, {}).get("GoneAircraft", {}).get(aid)
    if rec:
        return {"Type": rec["Type"], "Status": "%s %s" % (rec["How"], date_string(rec["Date"]))}
    for x in reversed(S.ledger):
        if x["Player"] == p and x["Category"] == "AircraftSale" and x["Detail"].endswith(" " + aid):
            return {"Type": x["Detail"].split(" ")[1], "Status": "sold " + date_string(x["Date"])}
    return {"Type": "-", "Status": "seized (bankruptcy)" if S.players.get(p, {}).get("Bankrupt") else "gone"}


def aircraft_report(p, period="LastMonth", include_gone=False):
    """one row per aircraft; with include_gone (build 34) also the aircraft sold or seized that flew in the period"""
    out = []
    if include_gone:
        have = {a["Id"] for a in A.aircraft_of(p)}
        gone = sorted({k["Aircraft"] for k, _ in stat_rows(period, lambda k: k["Player"] == p)} - have - {"*", "-"})
        for aid in gone:
            s = vector_summary(sum_vectors(stat_rows(period, lambda k, aid=aid: k["Player"] == p and k["Aircraft"] == aid)))
            g = gone_aircraft_info(p, aid)
            out.append({"Aircraft": aid, "Type": g["Type"], "Seats F/E/C": "-", "Age": "-", "Status": g["Status"], "Where": "-",
                        "Route": "-", "Departures": s["Departures"], "Hours": s["Hours"], "LoadFactor": s["LoadFactor"],
                        "Revenue": s["Revenue"], "Cost": s["Cost"], "Profit": s["Profit"], "SaleValue": None})
    for a in sorted(A.aircraft_of(p), key=lambda a: a["Id"]):
        s = vector_summary(sum_vectors(stat_rows(period, lambda k, aid=a["Id"]: k["Player"] == p and k["Aircraft"] == aid)))
        out.append({"Aircraft": a["Id"], "Type": a["Type"], "Seats F/E/C": "/".join(str(x) for x in a["Seats"]),
                    "Age": whole_years_between(a["Purchased"], current_date()), "Status": a["Status"],
                    "Where": a["From"] + ">" + a["To"] if a["Status"] == "Flying" else a["Location"],
                    "Route": a["Route"], "Departures": s["Departures"], "Hours": s["Hours"], "LoadFactor": s["LoadFactor"],
                    "Revenue": s["Revenue"], "Cost": s["Cost"], "Profit": s["Profit"], "SaleValue": D.aircraft_sale_value(a["Id"])})
    return sorted(out, key=lambda r: r["Aircraft"])


def history_report(p):
    return [h for h in S.history if h["Player"] == p]


def ledger_report(p, n=50):
    return list(reversed([x for x in S.ledger if x["Player"] == p]))[:n]


# =====================================================================
#  Monthly statement by aircraft (for a completed month)
#  Two tables with one line per aircraft (activity; revenue and expenses) plus airline totals,
#  followed by the airline's cash movements for the month.
# =====================================================================

def load_factor_of(v):
    cap = 2 * v[1] + v[2] + v[3]
    return (2 * v[4] + v[5] + v[6]) / cap if cap > 0 else 0.0


def completed_months():
    """most recent first"""
    return list(range(current_month_index() - 1, 0, -1))


CASH_CATEGORY_LABELS = {"LandingRights": "Landing rights bought", "AircraftPurchase": "Aircraft ordered",
                        "AircraftSale": "Aircraft sold", "Refit": "Cabin refits", "SlotSale": "Landing slots sold",
                        "SlotPurchase": "Landing slots bought at auction", "OrderCancelled": "Aircraft orders cancelled (refunds)",
                        "IncomeTax": "Income tax paid (the quarter's)", "MarketStudy": "Market studies",
                        "FareAdvance": "Fares paid as flown, not yet settled",
                        "UsedPurchase": "Used aircraft bought", "PaidOut": "Cash paid out when the airline closed",
                        "StartingPosition": "Starting position of the year it joined"}


def statement_line(aid, rs):
    ac = S.aircraft.get(aid)
    fl = sum_vectors([x for x in rs if x[0]["Route"] != "FIXED"])
    fxv = sum_vectors([x for x in rs if x[0]["Route"] == "FIXED"])
    fx = fxv[10]
    routes = {}      # route -> flights this month, in the order flown
    for x in rs:
        if x[0]["Route"] != "FIXED":
            routes[x[0]["Route"]] = routes.get(x[0]["Route"], 0.0) + x[1][0]

    def label(r):
        n = round(routes[r])
        return "%s (%d flight%s)" % (S.routes[r]["Name"] if r in S.routes else r + " (deleted)", n, "" if n == 1 else "s")
    rev = fl[7] + fl[8] + fl[9]
    return {"Aircraft": aid, "Type": ac["Type"] if ac else gone_aircraft_info(ac_owner_of(aid, rs), aid)["Type"] + " (gone)",
            "Route(s)": "-" if not routes else ", ".join(label(r) for r in routes),
            "Flights": round(fl[0]), "Hours": fl[12], "Miles": fl[11],
            "First": round(fl[4]), "Economy": round(fl[5]), "Cargo100kg": round(fl[6]), "LoadFactor": load_factor_of(fl),
            "Revenue": rev, "Mail pay": fl[19], "Flying cost": fl[13], "Departure fees": fl[14], "Handling": fl[15],
            "Ownership": fx, "Expenses": fl[10] + fl[19] + fx, "Profit": rev - fl[10] - fx,
            "Depreciation": fxv[18] if len(fxv) > 18 else 0.0}


def ac_owner_of(aid, rs):
    return rs[0][0]["Player"] if rs else ""


def last_active_month(p):
    """the last completed month in which airline p flew (build 34: a bankrupt airline's statement opens there)"""
    last = current_month_index() - 1
    for m in sorted((int(k) for k in S.stats.keys()), reverse=True):
        if m <= last and any(k.startswith(p + "|") for k in S.stats[str(m)]):
            if any(pad_stat(v)[0] > 0 for k, v in S.stats[str(m)].items() if k.startswith(p + "|")):
                return m
    return last


def monthly_statement(p, mi=None):
    if mi is None and S.players.get(p, {}).get("Bankrupt"):
        mi = last_active_month(p)
    m = current_month_index() - 1 if mi is None else mi
    if m < 1 or p not in S.players:
        return {"Airline": player_name(p), "Month": None, "Error": "No month has been completed yet."}
    rows = [(parse_stat_key(m, k), pad_stat(v)) for k, v in S.stats.get(str(m), {}).items()]
    rows = [x for x in rows if x[0]["Player"] == p and x[0]["Route"] != "*"]
    by_ac = {}
    for x in rows:
        by_ac.setdefault(x[0]["Aircraft"], []).append(x)
    # aircraft that flew or were owned that month, plus aircraft owned now that did not fly
    ids = sorted(set(by_ac.keys()) | {a["Id"] for a in A.aircraft_of(p) if month_index(a["Purchased"]) <= m})
    lines = [statement_line(i, by_ac.get(i, [])) for i in ids]
    total = statement_line("TOTAL", rows)
    total.update({"Aircraft": "TOTAL", "Type": "", "Route(s)": "%d aircraft" % len(lines)})
    items = {}
    for x in S.ledger:
        if x["Player"] == p and month_index(x["Date"]) == m:
            lab = CASH_CATEGORY_LABELS.get(x["Category"], x["Category"])
            items[lab] = items.get(lab, 0.0) + x["Amount"]
    # build 75u: Flow mode's monthly settling pays fares as the departures fly and takes them back when the month is
    # settled, so a whole month's advances come to nothing and are not shown
    lab = CASH_CATEGORY_LABELS["FareAdvance"]
    if lab in items and abs(items[lab]) < 0.005:
        del items[lab]
    hist = [h for h in S.history if h["Player"] == p]

    def cash_at(month):
        for h in hist:
            if h["Month"] == month:
                return h["Cash"]
        return None
    start_cash = start_cash_of(p) if m == 1 else cash_at(m - 1)
    end_cash = cash_at(m)
    # to-do 342 (naive-bot tests, 13 Nov 2026): the next month's ownership charge comes off on its 1st, after the month's
    # end cash; it was nowhere on the statement, so the top bar's cash looked a charge short of the statement's
    nxt = None
    if m + 1 == current_month_index() and end_cash is not None:
        own = sum(pad_stat(v)[10] for k, v in S.stats.get(str(m + 1), {}).items()
                  if k.startswith(p + "|FIXED|"))
        if own:
            nxt = {"Month": date_string(month_from_index(m + 1)), "Ownership": round(own, 2), "CashAfter": round(end_cash - own, 2)}
    return {"Airline": player_name(p), "Month": date_string(month_from_index(m)), "MonthIndex": m,
            "Aircraft": lines, "Totals": total, "OperatingProfit": total["Profit"], "CashItems": items,
            "CashStart": start_cash, "CashEnd": end_cash, "Tax": TX.month_line(p, m), "TaxOwed": TX.owed(p),
            "TaxReturn": TX.return_line(p, m), "NextOwnership": nxt}


# =====================================================================
#  Public information about any airline: what a traveller or competitor could find out
#  (routes, fares, the number and types of aircraft on each route, fleet, airports).
# =====================================================================

def pending_routes(p):
    """routes queued for creation at the end of today"""
    return [{"Id": q["Args"]["Route"], "Owner": p, "Name": q["Args"]["Name"], "Type": q["Args"]["Type"],
             "Airports": q["Args"]["Airports"], "Pending": True, "Qid": q["Id"]} for q in A.queued_actions(p, "CreateRoute")]


def type_counts(acs):
    if not acs:
        return "none"
    c = {}
    for a in acs:
        c[a["Type"]] = c.get(a["Type"], 0) + 1
    return ", ".join("%d %s" % (c[t], t) for t in sorted(c))


def route_flights(p, rid, mi):
    pre = p + "|" + rid + "|"
    return round(sum(pad_stat(v)[0] for k, v in S.stats.get(str(mi), {}).items() if k.startswith(pre)))


def flown_routes(p):
    """build 104b (to-do 518): the routes of p with at least one aircraft on them, what a rival sees"""
    on = {a["Route"] for a in S.aircraft.values() if a["Owner"] == p and a["Route"]}
    return [r for r in A.routes_of(p) if r["Id"] in on]


def flying_aircraft(p):
    """build 104b (to-do 518): the aircraft of p on a route, the fleet a rival sees"""
    return [a for a in A.aircraft_of(p) if a["Route"]]


def flown_airports(p):
    return sorted({c for r in flown_routes(p) for c in r["Airports"]})


def public_route_info(p, rival=False):
    """an airline's routes as the Airlines page shows them; rival (to-do 518): only the routes it flies"""
    mi = current_month_index() - 1
    out = []
    for r in sorted(flown_routes(p) if rival else A.routes_of(p), key=lambda r: r["Id"]):
        acs = [a for a in S.aircraft.values() if a["Route"] == r["Id"]]
        pairs = A.route_leg_pairs(r)
        fares = []
        for name, ds in combined_legs(r):
            fares.append(name + " " + " / ".join(fmt_money(r["Prices"][pairs.index(d) if d in pairs else 0][1]) for d in ds))
        for t in A.route_through_markets(r):
            fares.append(t[0] + "-" + t[1] + " through " + fmt_money(A.through_price(r, t[0], t[1])[1]))
        if not acs:
            status = "no aircraft"
        elif any(a["Status"] in ("Ground", "Flying") for a in acs):
            status = "in service"
        else:
            status = "aircraft not flying"
        out.append({"Route": r["Id"], "Name": r["Name"],
                    "Airports": "-".join(r["Airports"]) + (" (repeat)" if r["Type"] == "Periodic" else " (once)"),
                    "Aircraft": len(acs), "Types": type_counts(acs), "Status": status,
                    "Flights last month": route_flights(p, r["Id"], mi) if mi >= 1 else 0,
                    "Economy fares": "; ".join(fares)})
    for r in ([] if rival else pending_routes(p)):
        out.append({"Route": r["Id"], "Name": r["Name"],
                    "Airports": "-".join(r["Airports"]) + (" (repeat)" if r["Type"] == "Periodic" else " (once)"),
                    "Aircraft": 0, "Types": "-", "Status": "starts at the end of today", "Flights last month": 0,
                    "Economy fares": "-"})
    return out


def airline_profile(p, rival=False):
    """the Airlines page's profile of p; rival (to-do 518, Richard 7 Dec 2026): only what p flies: its aircraft on routes,
    the routes they fly and those routes' airports (no idle aircraft, orders, unused or waiting rights, or routes still
    to start)"""
    if rival:
        acs = flying_aircraft(p)
        out = {"Airline": player_name(p),
               "Run by": S.players[p]["Type"] + ((" (%s)" % gone_word(p)) if S.players[p].get("Bankrupt") else ""),
               "Fleet flying": type_counts(acs) + "  (%d aircraft)" % len(acs),
               "Airports it flies to": " ".join(flown_airports(p)) or "none",
               "Routes flown": str(len(flown_routes(p)))}
        ps = CV.people_served(p)
        out["People served"] = "%s people at %d airports with a scheduled departure: %.1f%% of the %s's %s" % (
            CV.people_text(ps["People"]), ps["Airports"], 100.0 * ps["Share"], ps["Of"], CV.people_text(ps["Base"]))
        return out
    acs = A.aircraft_of(p)
    held = A.held_airports(p)
    eff = A.effective_airports(p)
    pend = sorted(set(held) - set(eff))
    used = {c for r in A.routes_of(p) for c in r["Airports"]}
    orders = sorted(A.orders_of(p), key=lambda o: o["Delivery"])
    pr = pending_routes(p)
    out = {"Airline": player_name(p),
            "Run by": S.players[p]["Type"] + ((" (%s)" % gone_word(p)) if S.players[p].get("Bankrupt") else ""),
            "Fleet": type_counts(acs) + "  (%d aircraft)" % len(acs),
            "Aircraft without a route": str(sum(1 for a in acs if a["Route"] == "")),
            "On order": "none" if not orders else ", ".join(o["Type"] + " due " + date_string(month_from_index(o["Delivery"])) for o in orders),
            # build 53 (to-do 126, Richard): in use = on one of the airline's routes now (a route starting at the end of
            # today not yet; a route with no aircraft yes); usable = rights in effect, on no route
            "Airports in use": " ".join(sorted(used)) or "none",
            "Airports not in use but usable": " ".join(sorted(set(eff) - used)) or "none",
            "Airports not yet usable": "none" if not pend else ", ".join(c + " from " + date_string(A.rights_record(p, c)["Effective"]) for c in pend),
            "Routes": str(len(A.routes_of(p))) + ("" if not pr else " (+%d starting at the end of today)" % len(pr))}
    ps = CV.people_served(p)
    out["People served"] = "%s people at %d airports with a scheduled departure: %.1f%% of the %s's %s" % (
        CV.people_text(ps["People"]), ps["Airports"], 100.0 * ps["Share"], ps["Of"], CV.people_text(ps["Base"]))
    if RG.territory_of(p):
        # build 54 (to-do 128): the Regional game's territory, home base and service score
        sc = RG.score(p)
        out["Territory"] = "%s (home base %s)" % (RG.territory_of(p), D.airport_label(S.players[p].get("HomeBase") or S.config["HomeBase"]))
        out["Service score"] = "no finished month yet" if not sc else (
            "%.2f = %.2f%% of %s would-be travellers x %.1f%% (%d of %d) of airports served / $%.2fM a year (last %d months)" % (
                sc["Score"], 100.0 * sc["PassengerShare"], fmt_num(sc["WouldBe"]), 100.0 * sc["AirportShare"], sc["Served"], sc["Airports"],
                sc["AnnualCost"] / 1e6, sc["Months"]))
    return out


# ---------- build 54 (to-do 84, Richard): Try a route ----------
def try_route(p, text, max_aircraft=30):
    """a possible route, written as airport codes or names separated by - or commas (ATL-NYC, or Atlanta, New York,
    Boston), flown as the game flies a repeating route (the stops in order, then back to the first: a line out and back
    is written out, ATL-CHI-DEN-CHI), valued with the estimate the policy uses for a new
    route (pricing.project_new_stops: today's demand, other airlines' aircraft on the same pairs, fares set from demand;
    build 56, to-do 55c: passengers connecting to the airline's other routes counted when the game's switch is on). For
    each type on sale that can fly every leg: aircraft are added one at a time while one more adds profit. Returns
    {"Stops", "Rows", "Best", "Problems", "Notes"}"""
    import re
    from . import pricing as PR
    from . import ai as AI
    # build 62 (to-do 195, Richard): a route number of the airline's own (R0108a, any case) tries that route: each type
    # valued as replacing the aircraft on it now (pricing.project_route with a type, which leaves the route's own flights
    # out of the competition), with the route as it flies now as the first row
    rid = next((k for k in S.routes if k.lower() == text.strip().lower() and S.routes[k]["Owner"] == p), None)
    if rid is not None and S.routes[rid]["Type"] == "Periodic":
        return _try_own_route(p, rid, max_aircraft)
    if rid is None and re.fullmatch(r"\s*[Rr]\d+[a-z]?\s*", text):
        return {"Stops": [], "Rows": [], "Best": None, "Notes": [],
                "Problems": ["%s is not one of your routes (Your routes on the Routes page lists them)" % text.strip()]}
    # build 59 (items 17, 23): a typed dash (– or —) reads as a hyphen
    parts = [x.strip() for x in re.split(r"\s*[-\u2013\u2014,;/]\s*|\s{2,}", text.strip()) if x.strip()]
    if len(parts) == 1 and " " in parts[0]:
        parts = parts[0].split()
    stops, probs = [], []
    for x in parts:
        c = D.airport_code_of(x)
        if c is None:
            sug = D.airport_suggestions(x)
            probs.append("%s is not an airport%s" % (x, (": did you mean " + " or ".join(sug) + "?") if sug else ""))
        elif stops and stops[-1] == c:
            continue
        else:
            stops.append(c)
    if len(stops) > 1 and stops[0] == stops[-1]:
        stops = stops[:-1]
    if not probs and len(stops) == 1 and len(parts) > 1:
        probs.append("%s is named twice: give two different airports" % stops[0])     # build 59 (item 17)
    elif not probs and len(stops) < 2:
        probs.append("give at least two airports, such as ATL-NYC")
    yr = current_year()
    if not probs:
        shut = [c for c in stops if not D.airport_open_q(c, yr)]
        if shut:
            probs.append("not open in %d: %s" % (yr, ", ".join(shut)))
    if probs:
        return {"Stops": stops, "Rows": [], "Best": None, "Problems": probs, "Notes": []}
    r = {"Airports": stops, "Type": "Periodic"}
    legs = A.route_leg_pairs(r)
    longest = max(distance(a, b) for a, b in legs)
    pairs = AI.ai_pair_counts()
    rows = []
    for t in sorted(D.available_types(yr), key=lambda t: (D.aircraft_type(t)["Release"], t)):
        if D.aircraft_type(t)["Range"] < longest:
            continue
        best, prev, n = None, 0.0, 0
        while n < max_aircraft:
            n += 1
            pr = PR.project_new_stops(p, stops, t, n, pairs)
            if best is not None and pr["Profit"] <= prev:
                break
            best, prev = (n, pr), pr["Profit"]
        if best is None:
            continue
        k, pr = best
        one = PR.project_new_stops(p, stops, t, 1, pairs)
        rows.append({"Type": t, "Aircraft": k, "Profit per month": round(pr["Profit"]), "Revenue per month": round(pr["Revenue"]),
                     "Passengers per month": round(pr["Passengers"]), "Connecting a month": round(pr.get("Connecting", 0.0)),
                     "With 1 aircraft": round(one["Profit"]), "Price each": D.aircraft_price(t),
                     "Fare": fare_used(pr), "Fare with 1": fare_used(one)})
    rows.sort(key=lambda x: -x["Profit per month"])
    notes = []
    held = set(A.held_airports(p))
    usable = set(A.effective_airports(p))
    miss = [c for c in dict.fromkeys(stops) if c not in held]
    later = [c for c in dict.fromkeys(stops) if c in held and c not in usable]
    if miss:
        # build 74h (to-do 316, Richard 13 Nov 2026: "I like informing the user when a suggested route requires an airport that
        # cannot be available"): an airport where no rights can be had now is named as such, not only as not held
        cant = {c: rights_unavailable_why(p, c) for c in miss}
        free = [c for c in miss if not cant[c]]
        if free:
            notes.append("you hold no landing rights at %s" % ", ".join(D.name_and_code(c) for c in free))
        for c in miss:
            if cant[c]:
                notes.append("you cannot get landing rights at %s now: %s, so this route cannot be flown unless that "
                             "changes" % (D.name_and_code(c), cant[c]))
    if later:
        notes.append("your rights at %s are not usable yet" % ", ".join(D.name_and_code(c) for c in later))
    if not rows:
        notes.append(too_long_note(legs, yr, stops))
    effects = []
    if rows:
        # build 74h (to-do 318, Richard 13 Nov 2026): what the best row would take from (or bring to) the airline's own routes
        b = rows[0]
        effects = [{"Route": rid, "Passengers": round(dp), "Profit": round(dv)}
                   for rid, dp, dv in PR.effect_on_own_routes(p, stops, b["Type"], b["Aircraft"]) if abs(dv) >= 500 or abs(dp) >= 5]
        notes.extend(own_route_effect_notes(effects, b))
        notes.append(arrival_note(p, legs, b["Type"]))
    lg = max(legs, key=lambda ab: distance(*ab))
    return {"Stops": stops, "Rows": rows, "Best": rows[0] if rows else None, "Problems": [], "Notes": notes,
            "Longest": longest, "LongestLeg": "%s-%s" % tuple(lg), "OwnRoutes": effects}


def rivals_on_pairs(p, legs):
    """to-do 363: {airline name: aircraft} of the other airlines in the game whose routes fly any of these legs today"""
    pairs = {frozenset(ab) for ab in legs}
    out = {}
    for r in S.routes.values():
        if r["Owner"] == p or not pairs & {frozenset(ab) for ab in A.route_leg_pairs(r)}:
            continue
        n = sum(1 for a in S.aircraft.values() if a["Route"] == r["Id"])
        if n:
            nm = U.player_name(r["Owner"])
            out[nm] = out.get(nm, 0) + n
    return out


def arrival_note(p, legs, typ):
    """to-do 363 (naive bots, 14 Nov 2026): when aircraft of the best type ordered today would arrive, how many aircraft
    the other airlines in the game fly on the route's pairs today, and that the estimate is today's. Y tried LAX-DFW in April
    at $360K per month for 3 DC-4s; a computer opened LAX-DFW with four aircraft on 1 October, the day Y's DC-4s arrived"""
    mi = D.delivery_month(typ)
    riv = rivals_on_pairs(p, legs)
    who = "; ".join("%s: %d" % (k, v) for k, v in sorted(riv.items()))
    return ("a %s ordered today would arrive about 1 %s (%d month%s from now); the estimate is today's. Other airlines in the "
            "game fly %s on this route's pairs today%s. Computer airlines often open busy pairs, so by then the estimate may be "
            "lower" % (typ, date_string(month_from_index(mi)), mi - current_month_index(), "" if mi - current_month_index() == 1 else "s",
                       ("%d aircraft" % sum(riv.values())) if riv else "no aircraft", (" (%s)" % who) if riv else ""))


def own_route_effect_notes(effects, b):
    """build 74h (to-do 318): the notes saying what the best row of Try a route would take from the airline's own routes"""
    if not effects:
        return []
    fm = U.fmt_money
    with_ = "with %d %s%s" % (b["Aircraft"], b["Type"], "" if b["Aircraft"] == 1 else "s")
    out = []
    for e in effects:
        lbl = U.route_tag(e["Route"])
        if e["Profit"] < 0:
            out.append("%s, it would take about %s passengers per month from your route %s, which would earn about %s per month "
                       "less" % (with_, "{:,}".format(max(0, -e["Passengers"])), lbl, fm(-e["Profit"])))
        else:
            out.append("%s, it would bring about %s more passengers per month to your route %s (travellers changing plane), "
                       "which would earn about %s per month more" % (with_, "{:,}".format(max(0, e["Passengers"])), lbl, fm(e["Profit"])))
    tot = sum(e["Profit"] for e in effects)
    net = b["Profit per month"] + tot
    out.append(("so your airline as a whole would lose about %s per month by it, though its own row shows %s: it would cost your "
                "other routes more than it earns" % (fm(-net), fm(b["Profit per month"])) if net < 0 <= b["Profit per month"] else
                "so your airline as a whole would %s about %s per month by it, not the %s of its own row" % (
                    "gain" if net >= 0 else "lose", fm(abs(net)), fm(b["Profit per month"])))
               if tot < 0 else
               "so your airline as a whole would gain about %s per month from it, more than the %s of its own row" % (
                   fm(net), fm(b["Profit per month"])))
    return out


def rights_unavailable_why(p, code):
    """build 74h (to-do 316): why airline p cannot get landing rights at airport code now (every slot taken, outside its
    territory, its home base needs none), or None when it can buy them (rights.purchasable_q) or already holds them"""
    if A.rights_held_q(p, code) or code == U.home_base(p):
        return None
    if not RG.allowed_q(p, code):
        return "it is outside your territory"
    used, n = A.slots_used(code), RG.slots(code)
    if used >= n:
        who = [U.player_name(x) for x in A.holders_of(code)]
        return "all %d landing-right slots there are taken%s (one frees only when an airline sells its rights or leaves the game)" % (
            n, (" (by %s)" % ", ".join(who)) if who else "")
    return None


def fare_used(pr):
    """to-do 428 (Richard 19 Nov 2026): the economy fare of the first leg an estimate used, and how it was chosen:
    {"Fare": dollars or None, "Factor": the multiple of the reference fare, or None, "How": "reference" (a multiple of
    the reference fare), "seats" (set from its seats) or "now" (the route's fares now)}"""
    f = pr.get("Fares")
    if not f:
        return {"Fare": None, "Factor": None, "How": "now"}
    return {"Fare": f[0][1], "Factor": pr.get("FareFactor"), "How": "seats" if pr.get("FareFactor") is None else "reference"}


def _own_best(rid, n, t):
    """to-do 428: route rid with n aircraft of type t at its fares now or at the best fares an estimate finds
    (pricing.project_route_priced), whichever it values higher"""
    from . import pricing as PR
    a, b = PR.project_route(rid, n, t), PR.project_route_priced(rid, n, t)
    return b if b["Profit"] > a["Profit"] else a


def _try_own_route(p, rid, max_aircraft=30):
    """build 62 (to-do 195): Try a route for one of the airline's own routes (try_route)"""
    from . import pricing as PR
    r = S.routes[rid]
    stops = list(r["Airports"])
    legs = A.route_leg_pairs(r)
    longest = max(distance(a, b) for a, b in legs)
    yr = current_year()
    acs = [a for a in A.aircraft_of(p) if a["Route"] == rid]
    now = PR.project_route(rid)
    types_now = sorted({a["Type"] for a in acs})
    rows = []
    if acs:
        rows.append({"Type": "now: " + ", ".join(types_now), "Aircraft": len(acs), "Profit per month": round(now["Profit"]),
                     "Revenue per month": round(now["Revenue"]), "Passengers per month": round(now.get("Passengers", 0.0)),
                     "Connecting a month": round(now.get("Connecting", 0.0)), "With 1 aircraft": "",
                     "Price each": "", "_now": True})
    tried = []
    for t in sorted(D.available_types(yr), key=lambda t: (D.aircraft_type(t)["Release"], t)):
        if D.aircraft_type(t)["Range"] < longest:
            continue
        best, prev, n = None, 0.0, 0
        while n < max_aircraft:
            n += 1
            pr = _own_best(rid, n, t)
            if best is not None and pr["Profit"] <= prev:
                break
            best, prev = (n, pr), pr["Profit"]
        if best is None:
            continue
        k, pr = best
        one = _own_best(rid, 1, t)
        tried.append({"Type": t, "Aircraft": k, "Profit per month": round(pr["Profit"]), "Revenue per month": round(pr["Revenue"]),
                      "Passengers per month": round(pr.get("Passengers", 0.0)), "Connecting a month": round(pr.get("Connecting", 0.0)),
                      "With 1 aircraft": round(one["Profit"]), "Price each": D.aircraft_price(t),
                      "Fare": fare_used(pr), "Fare with 1": fare_used(one)})
    tried.sort(key=lambda x: -x["Profit per month"])
    notes = ["%s as you fly it now: each type is valued as if it replaced the aircraft on it (the route's own flights are "
             "not counted as competition), at its fares now or at the best fares the estimate finds, whichever pays more" % rid]
    if not tried:
        notes.append(too_long_note(legs, yr, stops))
    lg = max(legs, key=lambda ab: distance(*ab))
    return {"Stops": stops, "Rows": rows + tried, "Best": tried[0] if tried else None, "Problems": [], "Notes": notes,
            "Longest": longest, "LongestLeg": "%s-%s" % tuple(lg), "Route": rid}


def too_long_note(legs, yr, stops=None):
    """build 55 (to-do 146, Richard): which leg (or legs) no type on sale can fly, with its length and the longest range on
    sale, so the route can be fixed (often the leg back to the first airport, which a route always flies)"""
    types = D.available_types(yr)
    reach = max([D.aircraft_type(t)["Range"] for t in types] or [0])
    best = max(types, key=lambda t: D.aircraft_type(t)["Range"]) if types else None
    far = [(a, b, distance(a, b)) for a, b in legs if distance(a, b) > reach]
    far.sort(key=lambda x: -x[2])
    words = ", ".join("%s-%s (%s miles)" % (a, b, "{:,.0f}".format(d)) for a, b, d in far)
    back = any(b == legs[0][0] for a, b, d in far) and len(legs) > 1
    return ("no type on sale in %d can fly %s %s: the longest range on sale is %s miles (%s)%s" % (
        yr, "the leg" if len(far) == 1 else "the legs", words, "{:,.0f}".format(reach), best or "none",
        "; a route flies back to its first airport, so add the stops on the way back too (for example %s)" % "-".join(
            list(stops) + list(stops[-2:0:-1])) if back and stops and len(stops) > 2 else ""))


def study_types(p):
    """build 75k (to-do 414): the types Best new routes and a route study may be limited to. To-do 438 (Richard 22 Nov 2026:
    "Make route studies available for all types"): every type of the game, in the catalogue's order; one airline p can
    neither order now nor owns has a warning (study_type_warning)"""
    return D.aircraft_type_names()


def study_type_warning(p, t):
    """to-do 438 (Richard 22 Nov 2026: "If a type specified is no longer on sale AND the user has no aircraft of that type,
    then warn the user and ask for confirmation. However, if the user owns aircraft of that type, then provide the study
    whether or not the type is still on sale"): None when airline p owns a type t or it is on sale this year, else the
    warning, in words"""
    if t in {a["Type"] for a in A.aircraft_of(p)} or D.aircraft_available_q(t, current_year()):
        return None
    ty = D.aircraft_type(t)
    if ty["Release"] > current_year():
        why = "is not on sale until %d" % ty["Release"]
    else:
        why = "is no longer on sale (it was last on sale in %d)" % D.last_sale_year(t)
    return ("The %s %s, and you have none, so a route study for it ranks routes for an aircraft you cannot order now."
            % (t, why))


def types_in_time(p):
    """build 74t (to-do 378): the types on sale an order placed today would deliver by the game's last month, and the types
    airline p owns (they can fly at once), in the catalogue's order"""
    end = U.month_index(S.config["EndDate"])
    owned = {a["Type"] for a in A.aircraft_of(p)}
    return [t for t in D.available_types(current_year()) if t in owned or A.estimated_delivery_month(t) <= end]


# ---------- build 56 (to-do 83, Richard): Routes considered ----------
def pair_usable_from(p, a, b):
    """build 74z (to-do 385): the day a route between a and b becomes possible for airline p: None when both ends' landing
    rights are usable now, else the later of the two days they become usable"""
    days = []
    for c in (a, b):
        if not A.rights_effective_q(p, c):
            r = A.rights_record(p, c)
            days.append(list(r["Effective"]) if r else None)
    if not days:
        return None
    return max(days, key=lambda d: U.days_from_civil(d) if d else 10 ** 9)


def best_new_routes(p, top=20, max_aircraft=12, pending=True, only_type=None):
    """the routes the policy would look at today, worked out when asked: every city pair between two airports where airline
    p has usable landing rights and flies no leg yet, ranked by the quick estimate (ai.ai_route_profit, one aircraft of the
    best type on sale, the computers' and Expand by range's estimate; build 74z, to-do 385: with pending, the default,
    also the airports whose rights are bought and not usable yet, each such row with the day it becomes possible,
    "UsableFrom"); the best `top` are then valued with the full
    estimate the policy uses for a new route (pricing.project_new_stops, connecting passengers counted when the game's
    switch is on), for each type on sale that can fly the pair, aircraft added one at a time while one more adds profit.
    Build 75k (to-do 414, Richard 17 Nov 2026: "I need to move several DC-3s, but most of my routes are for DC-4s"): with
    only_type, the pairs are ranked and valued for that type alone.
    Returns [{"Pair", "Miles", "Quick", "QuickType", "Type", "Aircraft", "Profit", "One", "Connecting", "Others"}, ...],
    best profit first"""
    from . import pricing as PR
    from . import ai as AI
    yr = current_year()
    queued = queued_pairs(p)
    counts = AI.ai_pair_counts()
    # build 74t (to-do 378, naive bot K2: in its last months the route study ranked DC-6s that would arrive after the game
    # ended): only types an order placed today would bring before the game's last month is over, and the types it owns
    types = [only_type] if only_type else types_in_time(p)
    cands = quick_candidates(p, pending=pending, only_type=only_type)
    out = []
    for q, a, b, qt in cands[:top]:
        d = distance(a, b)
        per = []
        for t in types:
            if D.aircraft_type(t)["Range"] < d:
                continue
            best, prev, n = None, 0.0, 0
            while n < max_aircraft:
                n += 1
                pr = PR.project_new_stops(p, [a, b], t, n, counts)
                if best is not None and pr["Profit"] <= prev:
                    break
                best, prev = (n, pr), pr["Profit"]
            one = PR.project_new_stops(p, [a, b], t, 1, counts)
            per.append((best[1]["Profit"], t, best[0], one["Profit"], best[1].get("Connecting", 0.0)))
        per.sort(key=lambda x: -x[0])
        if not per:
            continue
        v, t, k, one, conn = per[0]
        out.append({"Pair": "%s-%s" % (a, b), "Miles": d, "Quick": q, "QuickType": qt, "Type": t, "Aircraft": k, "Profit": v,
                    "One": one, "Connecting": conn, "A": a, "B": b, "Queued": queued.get((a, b)),
                    "UsableFrom": pair_usable_from(p, a, b),
                    "Others": ["%d %s: %s" % (x[2], x[1], fmt_money(x[0])) for x in per[1:]]})
    out.sort(key=lambda x: -x["Profit"])
    return out


_IDLE_CACHE = {}


def idle_route_suggestion(p, typ, top=8, planned=None, aircraft=None):
    """to-do 307 (Richard 13 Nov 2026, from the naive-bot tests: "List idle aircraft at the top of the aircraft list in the
    Fleet page ... suggesting the most profitable route for each aircraft ... has to handle the situation where there is NO
    profitable route"): the best place today for one more aircraft of type typ of airline p: one of its repeating routes
    that the type can fly (empty, or flown by that type only: the projected profit the aircraft adds) or a new two-airport
    route between airports where it has usable landing rights (the top `top` pairs of Best new routes' quick estimate that
    the type can fly, valued with the full estimate for one aircraft). Returns {"Kind": "route" | "new" | None, "Route",
    "Pair", "Profit" (the projected monthly profit it adds, ownership counted), "Ownership" (what the aircraft costs per month
    idle or not), "Tried" (how many options were valued)}, Kind None when the type can fly none.
    planned (build 74g, naive-bot bot K): {route id or "A-B" pair: [types]} of aircraft already advised to go there (or
    queued to join), so that several idle aircraft are not all sent to the same place as if each were the only one: the
    profit an aircraft adds is then the step from the planned number to one more.
    aircraft (to-do 333, Richard 13 Nov 2026: a DC-6 at New York was advised a new route Osaka-Rangoon it could not reach,
    so the route made was not in its list): the aircraft itself, and only the routes and pairs it can join from where it
    stands (where it is, or by repositioning flights through airports with usable landing rights, as its list of routes
    offers) are considered"""
    from . import pricing as PR
    from . import ai as AI
    from . import policy as POL
    from . import routeplan as RPL
    own = A.routes_of(p)
    planned = planned or {}
    key = (p, typ, tuple(current_date()), tuple(sorted((a["Id"], a["Route"], a["Type"]) for a in A.aircraft_of(p))),
           tuple(sorted(r["Id"] for r in own)), tuple(sorted(A.effective_airports(p))),
           tuple(sorted((k, tuple(v)) for k, v in planned.items())),
           (aircraft["Id"], A.aircraft_at(aircraft)) if aircraft else None)
    hit = _IDLE_CACHE.get(key)
    if hit is not None:
        return hit
    rng = D.aircraft_type(typ)["Range"]
    counts = AI.ai_pair_counts()
    best = {"Kind": None, "Route": None, "Pair": None, "Profit": None, "Tried": 0,
            "Ownership": U.cfg("Aircraft", "MonthlyFixedCostFraction") * D.aircraft_price(typ)}

    tree = RPL.Tree(p, typ, A.aircraft_at(aircraft)) if aircraft else None

    def reaches(stops):
        if aircraft is None:
            return True
        fx = POL.hand_ferry(p, aircraft, stops, tree)
        return fx is None or bool(fx)

    def consider(kind, rid, pair, v):
        best["Tried"] += 1
        if best["Profit"] is None or v > best["Profit"]:
            best.update({"Kind": kind, "Route": rid, "Pair": pair, "Profit": v})
    for r in own:
        if r.get("Type") != "Periodic" or any(distance(*pr) > rng for pr in A.route_leg_pairs(r)):
            continue
        on = [a["Type"] for a in S.aircraft.values() if a["Route"] == r["Id"]]
        k = len(planned.get(r["Id"], []))
        if any(t != typ for t in on + planned.get(r["Id"], [])) or not reaches(list(r["Airports"])):
            continue
        if not on:
            consider("route", r["Id"], None, _new_stops_step(p, list(r["Airports"]), typ, k, counts))
        else:
            n = len(on) + k
            consider("route", r["Id"], None, PR.project_route(r["Id"], n + 1)["Profit"] - PR.project_route(r["Id"], n)["Profit"])
    n = 0
    for _q, a, b, _t in quick_candidates(p):
        if n >= top:
            break
        if distance(a, b) > rng:
            continue
        pair = "%s-%s" % (a, b)
        if any(t != typ for t in planned.get(pair, [])) or not reaches([a, b]):
            continue
        n += 1
        consider("new", None, pair, _new_stops_step(p, [a, b], typ, len(planned.get(pair, [])), counts))
    if len(_IDLE_CACHE) > 200:
        _IDLE_CACHE.clear()
    _IDLE_CACHE[key] = best
    return best


def idle_plan(p, idle):
    """build 74g/74h (to-dos 319, 328): the advice for each of airline p's aircraft without a route (idle, a list of
    aircraft in the order shown), each counting the aircraft queued to join a route today and those advised before it.
    Returns [(aircraft, suggestion)], the suggestion as idle_route_suggestion gives it"""
    planned = {}
    # build 74h: an aircraft queued to join a two-airport route made at the end of today counts for that pair of airports,
    # which is how the advice names a new route
    pend = {r["Id"]: "-".join(sorted(r["Airports"])) for r in pending_routes(p) if len(r["Airports"]) == 2}
    for q in A.queued_actions(p, "AssignRoute"):
        ac = S.aircraft.get(q["Args"].get("Aircraft"))
        if ac and ac["Route"] != q["Args"].get("Route"):
            planned.setdefault(pend.get(q["Args"]["Route"], q["Args"]["Route"]), []).append(ac["Type"])
    out = []
    for a in idle:
        b = idle_route_suggestion(p, a["Type"], planned=planned, aircraft=a)
        if b["Kind"] in ("route", "new") and b["Profit"] is not None and b["Profit"] > 0:
            planned.setdefault(b["Route"] or b["Pair"], []).append(a["Type"])
        out.append((a, b))
    return out


def _new_stops_step(p, stops, typ, k, counts):
    """the projected monthly profit one more aircraft of type typ adds to a route between stops that k such aircraft
    are already planned for (k = 0: the profit of the first)"""
    from . import pricing as PR
    v = PR.project_new_stops(p, stops, typ, k + 1, counts)["Profit"]
    return v - PR.project_new_stops(p, stops, typ, k, counts)["Profit"] if k else v


def quick_candidates(p, pending=False, only_type=None):
    """the pairs Best new routes ranks: [(quick estimate, a, b, best type), ...] best first, for every pair of airports where
    airline p has usable landing rights and flies no leg yet, with a type on sale that can fly it (ai.ai_route_profit).
    Build 74z (to-do 385, Richard 14 Nov 2026): pending=True also takes the airports whose rights are bought but not
    usable yet (pair_usable_from gives the day such a pair becomes possible). Build 75k (to-do 414): with only_type, that
    type alone"""
    from . import ai as AI
    aps = sorted(A.held_airports(p) if pending else A.effective_airports(p))
    if pending and U.home_base(p) not in aps:
        aps = sorted(aps + [U.home_base(p)])
    flown = {tuple(sorted(pr)) for r in A.routes_of(p) for pr in A.route_leg_pairs(r)}
    counts = AI.ai_pair_counts()
    types = [only_type] if only_type else [t for t in D.available_types(current_year())]
    split = S.players[p]["DefaultSplit"]
    seats = {t: D.seats_from_split(t, split) for t in types}
    cands = []
    for i, a in enumerate(aps):
        for b in aps[i + 1:]:
            if (a, b) in flown:
                continue
            d = distance(a, b)
            best = None
            for t in types:
                if D.aircraft_type(t)["Range"] < d:
                    continue
                v = AI.ai_route_profit(a, b, t, seats[t], counts.get(AI.pair_key(a, b), 0))
                if best is None or v > best[0]:
                    best = (v, t)
            if best is not None:
                cands.append((best[0], a, b, best[1]))
    cands.sort(key=lambda x: (-x[0], x[1], x[2]))
    return cands


def tried_against_best(p, stops, best_rows, top=20):
    """to-do 272 (Richard 13 Nov 2026): a route tried in Try a route, set against the Best new routes table: whether its
    pair is in the table, and if not why (no usable landing rights at a stop, a pair already flown, or below the top
    `top` of the quick estimate, with its place there). Returns {"in_table", "why"} ("why" is "" when in the table)"""
    if len(stops) != 2:
        return {"in_table": False, "why": "the table holds only routes between two airports; this one has %d stops" % len(stops)}
    a, b = sorted(stops)
    if any(x["A"] == a and x["B"] == b for x in best_rows):
        return {"in_table": True, "why": ""}
    usable = set(A.effective_airports(p))
    miss = [c for c in (a, b) if c not in usable]
    if miss:
        return {"in_table": False, "why": "the table takes only airports where you have usable landing rights, and you have none "
                                          "at %s" % " or ".join(miss)}
    flown = {tuple(sorted(pr)) for r in A.routes_of(p) for pr in A.route_leg_pairs(r)}
    if (a, b) in flown:
        return {"in_table": False, "why": "you already fly %s-%s, and the table takes only pairs you do not fly" % (a, b)}
    cands = quick_candidates(p)
    k = next((i for i, c in enumerate(cands) if (c[1], c[2]) == (a, b)), None)
    if k is None:
        return {"in_table": False, "why": "no aircraft type on sale can fly %s-%s" % (a, b)}
    return {"in_table": False, "why": "it ranks %s of %d pairs on the quick estimate (%s per month with one %s), and only the top %d "
                                      "get the full estimate" % (ordinal(k + 1), len(cands), fmt_money(cands[k][0]), cands[k][3], top)}


def ordinal(n):
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def queued_pairs(p):
    """to-do 270: {(a, b) sorted: route id} for the two-airport routes airline p has asked for today (made at the end of
    the day)"""
    out = {}
    for x in S.queue:
        if x["Player"] == p and x["Action"] == "CreateRoute" and len(x["Args"].get("Airports", [])) == 2:
            out[tuple(sorted(x["Args"]["Airports"]))] = x["Args"]["Route"]
    return out


def flown_pairs(p):
    """build 75g (Richard 15 Nov 2026): {(a, b) sorted: route} for every pair of airports airline p flies a leg of now"""
    out = {}
    for r in A.routes_of(p):
        for pr in A.route_leg_pairs(r):
            out.setdefault(tuple(sorted(pr)), r)
    return out


def drop_flown_rows(p, rows):
    """build 75g (Richard 15 Nov 2026: "I often find that an identical or equivalent route (e.g., MUC-LON) already exists ...
    a pre-existing route should not be on a list of new routes at all"): the rows of a Best new routes table (a route study
    bought earlier keeps its rows) without the pairs the airline flies now, in either direction, each row's Queued (a route
    asked for today) read again. Returns (rows kept, [(pair, route name, route id) left out])"""
    flown, queued = flown_pairs(p), queued_pairs(p)
    kept, gone = [], []
    for x in rows:
        k = tuple(sorted((x["A"], x["B"])))
        if k in flown:
            gone.append((x["Pair"], flown[k]["Name"], flown[k]["Id"]))
            continue
        kept.append(dict(x, Queued=queued.get(k)))
    return kept, gone


def create_best_route(p, a, b, typ, n):
    """to-do 270 (Richard 13 Nov 2026): the Create button of a Best new routes row: queues the repeating route a-b (made
    at the end of the day, as any route) with the fares its estimate set for n aircraft of type typ (pricing.demand_fares,
    as Try a route). No aircraft is bought or assigned"""
    try:
        n = max(1, int(n))
    except (TypeError, ValueError):
        n = 1
    # to-do 438 (Richard 22 Nov 2026): a type the airline owns makes its route whether or not it is still on sale
    if typ not in D.aircraft_type_names():
        return A.reject("no aircraft type %s in this game" % typ)
    warn = study_type_warning(p, typ)
    if warn:
        return A.reject(warn[0].lower() + warn[1:].replace("so a route study for it ranks routes for an aircraft you "
                                                            "cannot order now.", "so no route is made for it"))
    # build 75g (Richard 15 Nov 2026): no second route for a pair already flown or asked for today, in either direction
    k = tuple(sorted((a, b)))
    r = flown_pairs(p).get(k)
    if r is not None:
        return A.reject("you fly %s-%s already, on route %s; no second route is made" % (a, b, U.route_tag(r["Id"])))
    if k in queued_pairs(p):
        return A.reject("route %s for %s-%s is already waiting to be made at the end of today" % (U.route_tag(queued_pairs(p)[k]), a, b))
    res, why = _queue_pair_route(p, a, b, typ, n, "Routes considered")
    if isinstance(res, str):
        return res
    later = ("it is re-priced when they join" if int(S.players[p].get("OptimizeEvery") or 0) > 0 else
             "its fares stay as set, since your prices are not optimized (Months 0)")
    return ("Queued: create route %s at the end of today, at %s. You can assign aircraft to it now (Fleet page); %s."
            % (U.route_tag(res[0]), why, later))


def _queue_pair_route(p, a, b, typ, n, where):
    """queues the repeating route a-b with the fares its estimate sets for n aircraft of type typ; returns ([route id] or a
    "Rejected: ..." string, the words saying where the fares come from)"""
    from . import pricing as PR
    from . import ai as AI
    r = {"Id": "_new", "Owner": p, "Name": "_new", "Type": "Periodic", "Airports": [a, b], "ThroughPrices": {}, "Spacing": True}
    try:
        prices = PR.estimate_fares(r, typ, n, AI.ai_pair_counts())[0]     # to-do 428: the fares the estimate found best
    except Exception:
        prices = None
    why = "the fares of its estimate for %d %s%s (%s)" % (n, typ, "" if n == 1 else "s", where)
    # build 75g (Richard 15 Nov 2026): named by its stops (LON-MUC), not by its number
    return A.queue_create_route(p, [a, b], "Periodic", A.unique_route_name(p, "%s-%s" % (a, b)), prices=prices, why=why), why


def assign_all_idle(p):
    """build 74h (to-do 328, Richard 13 Nov 2026: "I like ... assign-all-idle-aircraft ... do NOT automatically assign
    aircraft to routes that will simply lose money. If no profitable route can be found for an aircraft, inform the player
    and let the player deal with it"): the Fleet page's Assign all idle aircraft button. Each aircraft without a route goes
    where the Fleet page advises (idle_plan, in the order shown): onto one of the airline's routes, or onto a new two-airport
    route queued for it (one route per pair, shared by the aircraft advised there, with the fares of its estimate for all of
    them). An aircraft whose best place would not earn a profit, ownership counted, is left where it is and named in the
    answer. Returns the answer"""
    from . import policy as POL
    from . import web as W
    from . import advice as ADV
    if not ADV.shown():
        return ("Rejected: Assign all idle aircraft is part of Route advice, which is off (Game page): put each aircraft on "
                "a route you choose.")
    idle = sorted(W.no_route_aircraft(p), key=lambda a: a["Id"])
    if not idle:
        return "No aircraft without a route."
    plan = idle_plan(p, idle)
    pairs = {}
    for a, b in plan:
        if b["Kind"] == "new" and b["Profit"] is not None and b["Profit"] > 0:
            pairs.setdefault(b["Pair"], []).append(a["Type"])
    made, done, left = {}, [], []
    for r in pending_routes(p):
        if len(r["Airports"]) == 2 and r["Type"] == "Periodic":
            made.setdefault("-".join(sorted(r["Airports"])), r["Id"])
    for a, b in plan:
        if b["Kind"] not in ("route", "new") or b["Profit"] is None or b["Profit"] <= 0:
            left.append((a, b))
            continue
        rid = b["Route"]
        if b["Kind"] == "new":
            rid = made.get(b["Pair"])
            if rid is None:
                x, y = b["Pair"].split("-")
                res, _why = _queue_pair_route(p, x, y, a["Type"], len(pairs[b["Pair"]]), "Assign all idle aircraft")
                if isinstance(res, str):
                    left.append((a, dict(b, Why=res)))
                    continue
                rid = made[b["Pair"]] = res[0]
                done.append("new route %s queued" % U.route_tag(rid))
        res = POL.assign_by_hand(p, a["Id"], rid)
        if isinstance(res, str) and res.startswith("Rejected"):
            left.append((a, dict(b, Why=res)))
            continue
        done.append("%s to %s (about %s per month more profit)" % (a["Id"], rid, U.fmt_money(b["Profit"])))
    out = []
    if done:
        out.append("Queued: " + "; ".join(done) + ".")
    if left:
        def why(a, b):
            if b.get("Why"):
                return "%s: %s" % (a["Id"], b["Why"])
            if b["Kind"] is None:
                return "%s (%s): no route or pair of your airports within its range" % (a["Id"], a["Type"])
            return "%s (%s): its best place, %s, would lose about %s per month" % (
                a["Id"], a["Type"], b["Route"] or b["Pair"], U.fmt_money(-b["Profit"]))
        out.append("Left without a route, since no route would earn a profit with %s now: %s. Their notes on this page say "
                   "what you can do (wait for landing rights, fly at a loss smaller than standing idle, or sell)." % (
                       "it" if len(left) == 1 else "them", "; ".join(why(a, b) for a, b in left)))
    return " ".join(out)


def considered_this_month(p):
    """the decisions of this month in airline p's decision log that weighed routes or places (they keep their runners-up),
    newest first"""
    m = list(current_date())[:2]
    log = S.players.get(p, {}).get("DecisionLog", [])
    return [e for e in reversed(log) if e.get("RunnersUp") and list(e.get("Date", [0, 0]))[:2] == m]
