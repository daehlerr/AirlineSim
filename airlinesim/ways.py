"""ways.py -- build 72 (three ways to play, step 1; Richard's go 10 Nov 2026): Classic, Enhanced Game and Analytical Tool.

One engine, three ways to see it. The way is a display setting kept between runs (web.UI["way"]): it decides which
pages, boxes and buttons are shown, and the defaults a new game takes (web.new_game_config). The rules, the saves and the
results are the same in all three, so a game started in one way opens in another.

Every page, box and button that not every way shows is tagged here with the lowest way that shows it (PAGE_MIN, BOX_MIN,
ACTION_MIN); anything not listed is in every way. The server refuses a hidden box's action (refusal()), naming the way that
shows it. With no way chosen yet (the tests, the tools) everything is shown, as up to build 71b.
"""

WAYS = ("classic", "enhanced", "analytical")
LABEL = {"classic": "Classic", "enhanced": "Enhanced Game", "analytical": "Analytical Tool"}
LINE = {"classic": "Run an airline by hand, as in the original 1946 game. Best for a first game.",
        "enhanced": "Pick a starting position, a region of the world, and let policies fly the routine for you.",
        "analytical": "Every setting, specified seeds, strict cabotage and the comparison tools, for studying airline structure."}
RANK = {w: i for i, w in enumerate(WAYS)}

# pages: the lowest way that shows them (the rest are in every way)
# build 104 (Richard 4 Dec 2026, manual 6-d): Auctions are not in Classic
PAGE_MIN = {"policy": "enhanced", "log": "enhanced", "auctions": "enhanced",
            "tracking": "analytical", "compare": "analytical", "settings": "analytical",
            "mail": "analytical",          # federation stage F0: the Post Office, in the Analytical Tool first
            "deals": "analytical"}         # federation stage F1: business cases (trades of landing rights)

# boxes and parts of pages
BOX_MIN = {
    # Game page
    "players.policy": "enhanced",       # Players table: Policy at start
    "players.territory": "enhanced",    # Players table: Territory column (Global or Regional)
    "players.strict": "analytical",     # Players table: Strict cabotage
    "game.start_date": "classic",       # Start a new game: start date (to-do 427, Richard 19 Nov 2026: Classic too)
    "game.start": "enhanced",           # Start a new game: aircraft at start, starting position
    "game.positions": "analytical",     # Starting positions editor
    "game.seeds": "analytical",         # specified or from-the-clock seeds, Other Airlines strength
    "game.replay": "enhanced",          # Play this seed again
    "game.types": "enhanced",           # aircraft types for a new game and for this game
    "game.analysis": "analytical",      # the analysis record switch
    "game.weekly": "analytical", "game.taxes": "analytical", "game.connest": "analytical", "game.debug": "analytical",
    "game.fleet_limits": "analytical",  # Fleet limit per territory (Regional)
    # top bar
    "admin": "classic",                 # Game Admin (every way since build 75g, Richard 15 Nov 2026; it was the Analytical Tool's)
    "act_computer": "analytical",       # acting as a computer airline (to-do 152)
    # other pages
    "fleet.used": "enhanced",
    "airports.sell_slot": "enhanced",    # build 104: Airports page, Sell a slot by auction           # build 104 (manual 6-a): Fleet page, Used aircraft from the bank
    "market_study": "enhanced",         # Fleet page link, Routes page study, layout studies
    "connecting": "enhanced",           # to-do 237: Connecting tickets on the Routes page
    "reports.more": "enhanced",         # Reports beyond the statement, routes, fleet and all airlines
    "policy.settings": "enhanced",      # find list: policy orders and built-in policies
    "settings.find": "analytical",      # find list: the settings
    "flow.estimates": "enhanced",       # build 73 (flow model F1): Network effect on Try a route and the Route outlook
    "flow.report": "analytical",        # build 73: Reports, Flow model against last month
}

# actions (form "do" values) refused when the way hides their box; a key ending in * covers every action it begins
ACTION_MIN = {
    "policy_*": "enhanced", "market_study": "enhanced", "layout_studies": "enhanced", "set_conn_prices": "enhanced",
    "territory_mode": "enhanced", "add_types": "enhanced", "setup_types": "enhanced", "replay_seed": "enhanced",
    "taxes": "analytical", "weekly": "analytical", "connest": "analytical", "debug": "analytical", "analysis": "analytical",
    "settings_*": "analytical", "position_*": "analytical", "tracking*": "analytical",
    "fleet_limits": "analytical",
    "mail_*": "analytical",            # federation stage F0: the Mail page's switch
    "deal_*": "analytical",            # federation stage F1: the Deals page's buttons
    "buy_used": "enhanced", "bid": "enhanced", "pass": "enhanced", "sell_slot": "enhanced",     # build 104: used aircraft and auctions
}

# the reports Classic shows (the rest are Enhanced and Analytical)
CLASSIC_REPORTS = ("Statement", "Airlines", "Routes", "Aircraft", "Considered",
                   "History")       # to-do 254 (Richard 11 Nov 2026): net worth history in every way

_STATE = {"way": None}      # the way in force, set by web from UI["way"] (None: not chosen, everything shown)


def set_way(w):
    _STATE["way"] = w if w in WAYS else None


def way():
    """the way in force; analytical when none is chosen (everything is shown)"""
    return _STATE["way"] or "analytical"


def chosen():
    return _STATE["way"]


def label(w=None):
    return LABEL[w or way()]


def at_least(w):
    return RANK[way()] >= RANK[w]


# build 75g (Richard 15 Nov 2026): pages the Game Admin sees in every way, though the way hides them from the airlines' players.
# In Classic that is the Log page, with every airline's actions taken (their decision logs) under the log file's lines.
ADMIN_PAGES = ("log", "settings")     # the Game Admin sees the Settings page (and its Engine card) in every way


def set_admin_check(fn):
    """web gives the test of whether the screen is the Game Admin's (web.admin_q)"""
    _STATE["admin_q"] = fn


def admin_on():
    fn = _STATE.get("admin_q")
    return bool(fn and fn())


def rival_view(viewer, p):
    """build 104b (to-do 518, Richard 7 Dec 2026: "Rivals should see only what an airline actually flies"): True when the
    airline acted as (viewer) looks at another airline p in Classic or the Enhanced Game; the Game Admin and the
    Analytical Tool see everything"""
    return viewer is not None and p != viewer and not admin_on() and not at_least("analytical")


def page_shown(page):
    return at_least(PAGE_MIN.get(page, "classic")) or (page in ADMIN_PAGES and admin_on())


def shown(box):
    return at_least(BOX_MIN.get(box, "classic"))


def action_min(do):
    if do in ACTION_MIN:
        return ACTION_MIN[do]
    for k, w in ACTION_MIN.items():
        if k.endswith("*") and do.startswith(k[:-1]):
            return w
    return "classic"


def shown_in(w):
    """"Enhanced Game and Analytical Tool" for a box whose lowest way is w"""
    return " and ".join("the " + LABEL[x] if x != "classic" else LABEL[x] for x in WAYS if RANK[x] >= RANK[w])


def refusal(do):
    """the refusal of an action whose box the way hides, or "" when the way shows it"""
    w = action_min(do)
    if at_least(w):
        return ""
    if do.startswith("settings_") and admin_on():
        # to-do 549 (Richard 21 Dec 2026: Save changes to this game was refused in Classic): the Game Admin sees the Settings
        # page in every way (ADMIN_PAGES), so its buttons work in every way too
        return ""
    return "Rejected: %s is not part of %s; it is shown in %s (Utilities, Way to play)" % (
        do.replace("_", " "), label(), shown_in(w))


def report_shown(key):
    if key == "FlowModel":
        return shown("flow.report")        # build 73: Analytical Tool only
    if key == "FlowTraces":
        # build 74: traveller tracing, in every way while the game is in Flow mode (and always from the Enhanced Game up)
        from .flow import mode as FM
        return FM.on_q() or at_least("enhanced")
    return at_least("enhanced") or key in CLASSIC_REPORTS


def set_test_seed(n):
    """run.py --seed N: a fixed seed for every new game of this run"""
    _STATE["test_seed"] = max(1, int(n)) if n else None


def test_seed():
    return _STATE.get("test_seed")
