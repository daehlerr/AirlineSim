"""to-do 239: checks of the UI interface (airlinesim/api.py and airlinesim/pages/): every page's facts come back as JSON in
the same frame, hold no HTML, and every reference in them names a thing that exists; /api/action presses a button exactly
as the page's form does (a short game played both ways ends with the same cash to the cent); the Game Admin is offered no
button the game would refuse; the action list names every button of the pages."""
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

import airlinesim as G
from airlinesim.state import S
from airlinesim import actions as A, simulation as SIM, web as W, api as API
from airlinesim import pages as PG

TAG = re.compile(r"</?(?:a|b|i|p|br|em|strong|span|div|code|pre|table|tr|td|th|input|select|option|form|button|label|h[1-6]|ul|li|small|svg|script|style|details|summary)[\s>/]")


def _server():
    W.RUN_WAIT = 600
    srv = W.make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d" % srv.server_address[1]


def _get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=300) as r:
            return r.status, json.loads(r.read().decode("utf-8")), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8")), e.headers.get("Content-Type", "")


def _api_post(base, fields):
    req = urllib.request.Request(base + "/api/action", data=json.dumps(fields).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def _form_post(base, fields):
    data = dict(fields, back="/runstate")
    req = urllib.request.Request(base + "/action", data=urllib.parse.urlencode(data).encode("utf-8"))
    with urllib.request.urlopen(req, timeout=600) as r:
        r.read()
    return W.UI.get("status", "")


def _walk(x, refs, tags, where=""):
    if isinstance(x, dict):
        if "ref" in x and "id" in x and isinstance(x["ref"], str):
            refs.add((x["ref"], x["id"], where))
        for k, v in x.items():
            _walk(v, refs, tags, where)
    elif isinstance(x, list):
        for v in x:
            _walk(v, refs, tags, where)
    elif isinstance(x, str) and TAG.search(x):
        tags.append((where, x[:120]))


def _new_game(seed=239):
    G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=seed,
               players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "C2", "Type": "Computer", "OptimizeEvery": 3},
                        {"Name": "C3", "Type": "Computer", "OptimizeEvery": 3}])
    W.UI["player"] = None
    W.UI["admin"] = False
    W.ensure_player()
    SIM.confirm_policy_off()


# a short game by hand: landing rights, an order, a route, the starting aircraft on it, prices, a month
SCRIPT = [{"do": "buy_rights", "code": "CHI"}, {"do": "buy_aircraft", "type": "DC-3", "f": "10", "e": "80", "c": "10"},
          {"do": "advance", "days": "month"}, {"do": "create_route", "type": "Periodic", "name": "Windy", "stop1": "ATL",
                                                "stop2": "CHI"},
          {"do": "advance", "days": "1"}, {"do": "assign_route", "aircraft": "AC0001", "route": "R0001"},
          {"do": "optimize_route", "route": "R0001"}, {"do": "default_split", "f": "15", "e": "75", "c": "10"},
          {"do": "advance", "days": "month"}]


def _play(base, how):
    _new_game()
    said = []
    for f in SCRIPT:
        if how == "api":
            st, a = _api_post(base, f)
            said.append(a.get("status"))
        else:
            said.append(_form_post(base, f))
    return said, {p: round(S.players[p]["Cash"], 2) for p in S.players}, sorted(S.routes), sorted(S.aircraft), \
        S.players["P1"]["DefaultSplit"], list(S.clock["Date"])


def api_checks(check):
    print("To-do 239: the UI interface")
    srv, base = _server()
    try:
        # a game with something in it: the script by form posts
        said_f, cash_f, routes_f, acs_f, split_f, date_f = _play(base, "form")
        st, ix, ctype = _get(base, "/api")
        check("239: GET /api answers JSON with the build, every page, every kind of thing and every action",
              st == 200 and "application/json" in ctype and ix["build"] == G.BUILD and ix["api"] == API.API_VERSION
              and {p["page"] for p in ix["pages"]} == set(PG.PAGE_FILES)
              and {k["kind"] for k in ix["kinds"]} == set(API.KINDS) and set(ix["actions"]) == set(API.ACTIONS))
        # to-do 239 part 2: the pages' HTML is in airlinesim/views/, the button logic stays in web.py
        vdir = os.path.join(os.path.dirname(W.__file__), "views")
        src = "\n".join(open(f, encoding="utf-8").read() for f in [W.__file__] + sorted(
            os.path.join(vdir, n) for n in os.listdir(vdir) if n.endswith(".py")))
        dos = set(re.findall(r'hidden\("do", "([a-z_0-9]+)"\)', src)) | set(re.findall(r'\bbutton\("([a-z_0-9]+)"', src)) \
            | set(re.findall(r'name="do" value="([a-z_0-9]+)"', src)) | set(re.findall(r'do == "([a-z_0-9]+)"', src))
        check("239: the action list names every button of the pages (%d), and no button the game does not have" % len(dos),
              dos == set(API.ACTIONS))
        # every page, with the query words that open more of it
        rid = "R0001"
        from airlinesim import tracking as T
        tr = next(iter(T.state().get("Traces") or {}), "")
        asks = ["game", "airports", "airports?all=1&sort=Growth", "fleet", "routes", "routes?route=%s&compare=1" % rid,
                "routes?try=ATL-CHI", "policy", "airlines", "airlines?p=P2", "auctions"] \
            + ["reports?report=%s&period=All" % r for r, _ in W.REPORT_LIST] \
            + ["map", "map?region=Europe", "map?region=around&center=ATL&radius=1000&who=me", "tracking", "settings",
               "messages", "log", "compare", "sitemap", "aircraft_details?aircraft=AC0001", "route_details?route=%s" % rid,
               "trace?id=%s" % tr, "person?id=x", "travellers", "track_aircraft"]
        refs, tags, bad = set(), [], []
        for a in asks:
            st, ans, _ = _get(base, "/api/page/" + a)
            if st != 200 or set(ans) != {"api", "build", "page", "viewer", "header", "data", "actions"} \
                    or ans["page"] != a.split("?")[0] or not isinstance(ans["data"], dict):
                bad.append((a, st, str(ans)[:200]))
                continue
            _walk(ans, refs, tags, a)
        check("239: every page's facts answer in the frame (api, build, page, viewer, header, data, actions): %d asked%s" % (
            len(asks), "; " + repr(bad[:3]) if bad else ""), not bad)
        check("239: no HTML in any page's facts%s" % ("; " + repr(tags[:3]) if tags else ""), not tags)
        missing = []
        for kind, ident, where in sorted(refs):
            st, ans, _ = _get(base, "/api/%s/%s" % (kind, urllib.parse.quote(ident, safe="")))
            if st != 200 or ans["data"].get("id") != ident:
                missing.append((kind, ident, where, st))
        check("239: every reference in the pages' facts (%d) opens its thing by name%s" % (
            len(refs), "; " + repr(missing[:4]) if missing else ""), refs and not missing)
        st, fl, _ = _get(base, "/api/page/fleet")
        ac = next(x for x in fl["data"]["fleet"] if x["aircraft"]["id"] == "AC0001")
        check("239: numbers stay numbers and dates are ISO text (Fleet: cash, sale value, purchase date)",
              isinstance(fl["header"]["cash"], float) and isinstance(ac["sale_value"], float)
              and re.match(r"^\d{4}-\d\d-\d\d$", ac["bought"]) and ac["route"]["id"] == rid
              and fl["header"]["date"] == "%04d-%02d-%02d" % tuple(date_f))
        st, nf, _ = _get(base, "/api/page/nosuch")
        st2, na, _ = _get(base, "/api/aircraft/AC9999")
        st3, nn, _ = _get(base, "/api/nothing/here")
        check("239: no such page, thing or address: 404 with ok false and a reason (%s %s %s)" % (st, st2, st3),
              st == 404 and st2 == 404 and st3 == 404 and not nf["ok"] and "AC9999" in na["error"] and bool(nn["error"]))
        st, a = _api_post(base, {"do": "nosuch"})
        st2, b = _api_post(base, {"type": "DC-3"})
        check("239: /api/action refuses an action it does not know, or none, with 400", st == 400 and st2 == 400
              and not a["ok"] and not b["ok"])
        # the same short game through the interface
        said_a, cash_a, routes_a, acs_a, split_a, date_a = _play(base, "api")
        check("239: the short game by /api/action ends as by the pages' forms: the same answers, cash to the cent, routes, "
              "aircraft, default split and date (%s%s)" % (cash_a, "" if cash_a == cash_f and said_a == said_f else
                                                            "; by form %s %s; by api %s" % (cash_f, said_f, said_a)),
              said_a == said_f and cash_a == cash_f and routes_a == routes_f and acs_a == acs_f and split_a == split_f
              and date_a == date_f and S.routes[rid]["Owner"] == "P1" and S.aircraft["AC0001"]["Route"] == rid)
        st, ans = _api_post(base, {"do": "buy_aircraft", "type": "NoSuchPlane"})
        check("239: a refused button answers ok false, error true, with the game's own words", st == 200 and not ans["ok"]
              and ans["error"] and ans["status"].startswith("Rejected"))
        # the Game Admin looks only
        _api_post(base, {"do": "act_as", "p": "ADMIN"})
        st, fa, _ = _get(base, "/api/page/fleet")
        st2, pa, _ = _get(base, "/api/page/policy")
        n0 = len(S.queue)
        st3, b = _api_post(base, {"do": "buy_aircraft", "type": "DC-3"})
        check("239: the Game Admin is offered no button that plays an airline (Policy buttons only for a computer "
              "airline); a press is refused as on the page (%s; %s)" % (fa["actions"], pa["actions"]),
              fa["viewer"]["admin"] and not set(fa["actions"]) & set(W.ADMIN_BLOCKED) and b["ok"] is False
              and len(S.queue) == n0 and ("policy_set" in pa["actions"]) == G.util.computer_q(pa["viewer"]["airline"]))
        _api_post(base, {"do": "act_as", "p": "P1"})
        st, me, _ = _get(base, "/api/airline/P1")
        st2, other, _ = _get(base, "/api/airline/P2")
        st3, oac, _ = _get(base, "/api/aircraft/" + next(a for a in sorted(S.aircraft) if S.aircraft[a]["Owner"] == "P2"))
        check("239: your own airline and aircraft in full; another airline's without its cash, its aircraft without their "
              "facts", "cash" in me["data"] and "cash" not in other["data"] and "status" not in oac["data"]
              and oac["data"]["airline"]["id"] == "P2")
        def raw(path):
            try:
                with urllib.request.urlopen(base + path, timeout=60) as r:
                    return r.status, r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                return e.code, ""
        st, body = raw("/clients/minimal.html")
        st2, _ = raw("/clients/..%2Frun.py")
        st3, _ = raw("/clients/../airlinesim/web.py")
        check("239: the clients folder is served at /clients/ (the example screen), and nothing outside it (%s %s %s)" % (
            st, st2, st3), st == 200 and "/api/page/fleet" in body and st2 == 404 and st3 == 404)
        # the clock in the background, as the pages see it
        W.RUN_WAIT = 0
        st, ans = _api_post(base, {"do": "advance", "days": "7"})
        import time
        t0 = time.time()
        while time.time() - t0 < 300:
            st2, s, _ = _get(base, "/api/state")
            if not s["header"]["clock"]["running"]:
                break
            time.sleep(0.2)
        check("239: a clock button through the interface starts the clock; /api/state says when it has stopped",
              st == 200 and ans["ok"] and not s["header"]["clock"]["running"] and s["header"]["date"] > "%04d-%02d-%02d" % tuple(date_a))
        W.RUN_WAIT = 600
    finally:
        srv.shutdown()
        srv.server_close()
    # to-do 239 part 2: every page's HTML is in airlinesim/views/ and is drawn from the page's facts (data_<page>), so a
    # client given the same facts can show everything the game's own page shows
    import ast
    vdir = os.path.join(os.path.dirname(W.__file__), "views")
    pages, bad = {}, []
    for f in sorted(os.listdir(vdir)):
        if f.endswith(".py"):
            src = open(os.path.join(vdir, f), encoding="utf-8").read()
            for n in ast.parse(src).body:
                if isinstance(n, ast.FunctionDef) and n.name.startswith("page_"):
                    pages[n.name[5:]] = ("data_" + n.name[5:]) in ast.get_source_segment(src, n)
    bad = sorted(k for k in PG.PAGE_FILES if not pages.get(k))
    check("239: every page's view is in airlinesim/views/ and draws from the page's facts (%d pages and windows)%s" % (
        len(PG.PAGE_FILES), (": not " + ", ".join(bad)) if bad else ""),
          not bad and all(getattr(W, "page_" + k).__module__.startswith("airlinesim.views.") for k in PG.PAGE_FILES))
