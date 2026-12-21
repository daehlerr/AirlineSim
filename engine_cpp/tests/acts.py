#!/usr/bin/env python3
"""acts.py -- step 4 of the C++ port (to-do 452): a game played with actions by hand on many days.

  python3 tests/acts.py GAME --save DIR --seed N --days D --out DIR/py.txt
      loads the save DIR/bench_* (made by tests/handmade.py setup), plays D days in Python and, before each day (in
      Flow mode before each period), lets every airline make requests drawn at random from what it could do: order,
      cancel, sell and refit aircraft, put them on routes and take them off, make and delete routes, set fares and
      timetables, buy landing rights, sell a slot, bid. Writes the fingerprint of every day to --out and the requests
      with Python's answers to DIR/script.json. The C++ engine then plays the same requests (play --script) and must give
      the same answers and the same fingerprints.
"""
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv.insert(1, "acts")          # handmade.py reads the game folder from argv[2]
sys.path.insert(0, HERE)
import handmade as H                # noqa: E402
from handmade import S, G, U, D, A, POL, SL, WK, arg     # noqa: E402
from airlinesim import auctions as AU                    # noqa: E402


def do(c):
    p = c.get("p")
    k = c["call"]
    if k == "buy_aircraft":
        return A.buy_aircraft(p, c["typ"], c.get("split"), c.get("tag", ""), c.get("trade_in", ""), c.get("route", ""))
    if k == "cancel_order":
        return A.cancel_order(p, c["oid"])
    if k == "sell_aircraft":
        return A.sell_aircraft(p, c["aid"])
    if k == "refit_aircraft":
        return A.refit_aircraft(p, c["aid"], c["split"])
    if k == "assign":
        return POL.assign_by_hand(p, c["aid"], c["rid"])
    if k == "unassign_route":
        return A.unassign_route(p, c["aid"])
    if k == "create_route":
        return A.create_route(p, c["stops"], c["typ"], c.get("name", ""))
    if k == "delete_route":
        return A.delete_route(p, c["rid"])
    if k == "set_route_prices":
        return A.set_route_prices(p, c["rid"], c["prices"], c.get("through"))
    if k == "optimize_route_prices":
        return A.optimize_route_prices(p, c["rid"])
    if k == "optimize_all_now":
        return A.optimize_all_now(p)
    if k == "set_optimization_schedule":
        return A.set_optimization_schedule(p, c["months"])
    if k == "set_route_timetable":
        return A.set_route_timetable(p, c["rid"], c["value"])
    if k == "set_route_spacing":
        return A.set_route_spacing(p, c["rid"], c["on"])
    if k == "set_route_express":
        return A.set_route_express(p, c["rid"], c["on"])
    if k == "rename_route":
        return A.rename_route(p, c["rid"], c["name"])
    if k == "buy_landing_rights":
        return A.buy_landing_rights(p, c["code"], c.get("second", False))
    if k == "sell_landing_slot":
        return A.sell_landing_slot(p, c["code"])
    if k == "place_bid":
        return A.place_bid(p, c["aid"], c["amount"])
    if k == "pass_auction":
        return A.pass_auction(p, c["aid"])
    if k == "set_order_route":
        return A.set_order_route(p, c["oid"], c["rid"])
    if k == "set_default_split":
        return A.set_default_split(p, c["split"])
    if k == "cancel_queued_action":
        return A.cancel_queued_action(c["qid"])
    if k == "accept_suggestion":
        return POL.accept_suggestion(p, c["sid"])
    if k == "dismiss_suggestion":
        return POL.dismiss_suggestion(p, c["sid"])
    if k == "bring_back":
        return POL.bring_back(p, c["did"])
    if k == "order_hand_replacement":
        from airlinesim import policyfleet as POLF
        return POLF.order_hand_replacement(p, c["old"], c["typ"], c.get("split"), c.get("route", ""))
    raise SystemExit("unknown call " + k)


SPLITS = [[15, 85, 0], [10, 80, 10], [0, 100, 0], [20, 70, 10], [30, 60, 10], [12, 81, 7], [50, 50, 0], [15, 80, 0]]


def draw(rng, p):
    """one request airline p might make today, or None"""
    yr = U.current_year()
    acs = A.aircraft_of(p)
    routes = A.routes_of(p)
    orders = A.orders_of(p)
    held = A.held_airports(p)
    usable = A.effective_airports(p)
    kinds = ["buy_aircraft"] * 5 + ["cancel_order"] * 2 + ["sell_aircraft"] + ["refit_aircraft"] * 2 + ["assign"] * 6 + \
            ["unassign_route"] + ["create_route"] * 5 + ["delete_route"] * 2 + ["set_route_prices"] * 3 + ["optimize_route_prices"] * 2 + \
            ["optimize_all_now", "set_optimization_schedule"] + ["set_route_timetable"] * 3 + ["set_route_spacing", "set_route_express", "rename_route"] + \
            ["buy_landing_rights"] * 5 + ["sell_landing_slot"] + ["place_bid"] * 3 + ["pass_auction"] + ["set_order_route"] * 2 + \
            ["set_default_split", "cancel_queued_action"]
    k = rng.choice(kinds)
    c = {"call": k, "p": p}
    if k == "buy_aircraft":
        types = D.available_types(yr) if rng.random() < 0.9 else list(S.data["AircraftTypes"]) + ["Concorde 9"]
        c["typ"] = rng.choice(types)
        if rng.random() < 0.5:
            c["split"] = rng.choice(SPLITS)
        if routes and rng.random() < 0.4:
            c["route"] = rng.choice(routes)["Id"]
    elif k == "cancel_order":
        if not orders:
            return None
        c["oid"] = rng.choice(orders)["Id"]
    elif k in ("sell_aircraft", "unassign_route"):
        if len(acs) < 3:
            return None
        c["aid"] = rng.choice(acs)["Id"]
    elif k == "refit_aircraft":
        if not acs:
            return None
        c["aid"], c["split"] = rng.choice(acs)["Id"], rng.choice(SPLITS)
    elif k == "assign":
        if not acs or not routes:
            return None
        idle = [a for a in acs if not a["Route"]]
        c["aid"] = rng.choice(idle if idle and rng.random() < 0.7 else acs)["Id"]
        c["rid"] = rng.choice(routes)["Id"]
    elif k == "create_route":
        pool = usable if rng.random() < 0.9 else held
        if len(pool) < 2:
            return None
        n = rng.choice([2, 2, 2, 3, 3, 4])
        c["stops"] = rng.sample(pool, min(n, len(pool)))
        c["typ"] = "Periodic" if rng.random() < 0.85 else "Finite"
        if rng.random() < 0.2:
            c["name"] = rng.choice(["Flyer", "Flyer", "Night mail", "Gulf"])
    elif k in ("delete_route", "optimize_route_prices", "set_route_timetable", "set_route_spacing", "set_route_express", "rename_route",
               "set_route_prices"):
        if not routes:
            return None
        r = rng.choice(routes)
        c["rid"] = r["Id"]
        if k == "set_route_timetable":
            c["value"] = rng.choice(["all", "auto", "auto", 3, 7, 10, "14", "x", 0])
        elif k in ("set_route_spacing", "set_route_express"):
            c["on"] = rng.random() < 0.5
        elif k == "rename_route":
            c["name"] = rng.choice(["Flyer", "Night mail", "Gulf", " ", "Coast %d" % rng.randint(1, 5)])
        elif k == "set_route_prices":
            f = rng.choice([0.8, 0.9, 1.0, 1.1, 1.25])
            c["prices"] = [[round(x * f, 2) for x in leg] for leg in r["Prices"]]
            if r.get("ThroughPrices") and rng.random() < 0.5:
                key = rng.choice(sorted(r["ThroughPrices"]))
                c["through"] = {key: [round(x * f, 2) for x in r["ThroughPrices"][key]]}
    elif k == "set_optimization_schedule":
        c["months"] = rng.choice([0, 1, 2, 3])
    elif k == "buy_landing_rights":
        av = A.available_airports(p)
        if not av:
            return None
        av = sorted(av, key=lambda x: (D.landing_rights_price(x), x))
        c["code"] = rng.choice(av[:12] if rng.random() < 0.8 else av)
        if A.second_choice_open_q(p) and rng.random() < 0.6:
            c["second"] = True
    elif k == "sell_landing_slot":
        mine = [x for x in held if x != U.home_base(p)]
        if not mine:
            return None
        c["code"] = rng.choice(mine)
    elif k in ("place_bid", "pass_auction"):
        au = AU.open_auctions()
        if not au:
            return None
        a = rng.choice(au)
        c["aid"] = a["Id"]
        if k == "place_bid":
            c["amount"] = float(round(a["BankBid"] * rng.choice([0.9, 1.05, 1.2, 1.5])))
    elif k == "set_order_route":
        if not orders:
            return None
        c["oid"] = rng.choice(orders)["Id"]
        c["rid"] = rng.choice(routes)["Id"] if routes and rng.random() < 0.8 else ""
    elif k == "set_default_split":
        c["split"] = rng.choice(SPLITS)
    elif k == "cancel_queued_action":
        mine = [q for q in S.queue if q["Player"] == p]
        if not mine:
            return None
        c["qid"] = rng.choice(mine)["Id"]
    return c


def main():
    WK.FORCE = False
    U.LOG_FILE = os.devnull
    d = arg("--save")
    res = SL.load_game("bench", d)
    if not res.startswith("Loaded"):
        raise SystemExit(res)
    days = int(arg("--days", "200"))
    rate = float(arg("--rate", "0.3"))
    answers = float(arg("--answers", "0"))
    rng = random.Random(int(arg("--seed")))
    out = open(arg("--out"), "w")
    from airlinesim.flow import mode as FM
    script = []
    played = 0
    t0 = time.time()
    while played < days and not G.game_over_q():
        for p in U.player_ids():
            if not U.active_player_q(p):
                continue
            if answers > 0:
                # proposals waiting for the airline: OK, Dismiss, or left waiting; now and then one is brought back;
                # and now and then a replacement is ordered by hand (Fleet page, To replace)
                for sg in list(POL.suggestions(p)):
                    x = rng.random()
                    if x < answers:
                        c = {"call": "accept_suggestion" if x < 0.8 * answers else "dismiss_suggestion", "p": p, "sid": sg["Id"], "day": played}
                        c["result"] = do(c)
                        script.append(c)
                gone = POL.dismissed(p)
                if gone and rng.random() < 0.1:
                    c = {"call": "bring_back", "p": p, "did": rng.choice(gone).get("Decision", ""), "day": played}
                    c["result"] = do(c)
                    script.append(c)
                acs = A.aircraft_of(p)
                if acs and rng.random() < 0.01:
                    c = {"call": "order_hand_replacement", "p": p, "old": rng.choice(acs)["Id"], "typ": rng.choice(D.available_types(U.current_year())), "day": played}
                    if rng.random() < 0.4 and A.routes_of(p):
                        c["route"] = rng.choice(A.routes_of(p))["Id"]
                    c["result"] = do(c)
                    script.append(c)
            while rng.random() < rate:
                c = draw(rng, p)
                if c is None:
                    continue
                c["day"] = played
                c["result"] = do(c)
                script.append(c)
        n = min(FM.period_days(list(U.current_date())), days - played) if FM.on_q() else 1
        G.advance_days(n)
        played += n
        out.write(H.digest_line() + "\n")
    out.close()
    with open(os.path.join(d, "script.json"), "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False)
    kinds = {}
    for c in script:
        key = (c["call"], "ok" if not str(c["result"]).startswith("Rejected") else "refused")
        kinds[key] = kinds.get(key, 0) + 1
    print("python: %d days in %.2f s, %d requests (%d refused); aircraft %d, routes %d, orders %d" % (
        played, time.time() - t0, len(script), sum(v for k, v in kinds.items() if k[1] == "refused"), len(S.aircraft), len(S.routes),
        len(S.orders)))
    print("  " + ", ".join("%s %d/%d" % (k, kinds.get((k, "ok"), 0), kinds.get((k, "refused"), 0)) for k in sorted({x[0] for x in kinds})))


if __name__ == "__main__":
    main()
