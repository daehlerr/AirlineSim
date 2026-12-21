"""to-do 239 part 2: the way view, moved from web.py (the server keeps the shared pieces)"""
from ..web import (esc, hidden, layout, table, explanation_box)
from .. import util as U


def page_way(q):
    """build 72 (three ways to play): the start page the first time the program opens, and Utilities, Way to play"""
    from ..pages.way import data_way
    facts, _buttons = data_way(q)
    first = facts["first_time"] or facts.get("start_of_run")
    again = ""
    if facts.get("start_of_run") and facts["chosen"]:
        # to-do 258 (Richard 12 Nov 2026): asked at every start of the program
        lab = [w["label"] for w in facts["ways"] if w["chosen"]][0]
        # road-trip test (Richard 19 Nov 2026): after a restart the program opens a new game, not the one in progress,
        # so the page offers the game saved last, in the way chosen last, in one press
        from ..web import LAST_LEFT, game_not_begun_q
        cur = [w["way"] for w in facts["ways"] if w["chosen"]][0]
        if LAST_LEFT.get("name") and game_not_begun_q():
            # round 160 (road trip, 19 Nov 2026): the Game page's Save and load opens only once a way is chosen, so any
            # other save can be chosen here too, newest first
            from .. import saveload as SL
            from ..web import select
            names = sorted(SL.saved_games(), key=lambda g: (-SL._saved_at(None, g), g))
            pick = select("resume", [(g, g) for g in names], LAST_LEFT["name"]) if len(names) > 1 else hidden("resume", LAST_LEFT["name"])
            again = ('<form method="post" action="/action" class="card">%s%s%s<p><b>Go on where you left off?</b> The game '
                     'saved last is <b>%s</b> (the game on %s, saved %s).</p><div class="row">%s<button style="font-size:1.15em" '
                     'autofocus>Go on with it, as %s</button></div><p class="muted">%sOr choose a way below for the new game the '
                     'program opened with (1 January 1946, not started).</p></form>' % (
                         # to-do 520 (Richard 7 Dec 2026): a Classic game goes on in the Combined page
                         hidden("do", "set_way"), hidden("way", cur), hidden("back", "/combined" if cur == "classic" else "/game"),
                         esc(LAST_LEFT["name"]), esc(LAST_LEFT["date"]), esc(LAST_LEFT["saved"]),
                         ("Save " + pick + " ") if len(names) > 1 else pick, esc(lab),
                         "The list has every save, the newest first: choose another to go on with it instead. " if len(names) > 1 else ""))
        else:
            again = ('<p><b>Last time you chose %s.</b> Press it to go on as before, or choose another way. Your game in '
                     'progress opens in the way you choose.</p>' % esc(lab))
    cards = []
    for w in facts["ways"]:
        cards.append('<form method="post" action="/action" class="card">%s%s%s<div class="row"><button style="font-size:1.15em;'
                     'min-width:12em"%s>%s</button>%s</div><p>%s</p></form>' % (
                         hidden("do", "set_way"), hidden("way", w["way"]),
                         hidden("back", "/combined" if w["way"] == "classic" else "/game"),      # to-do 520
                         ' id="waybtn_%s"' % esc(w["way"]), esc(w["label"]),
                         ' <b>&#10004; your way to play now</b>' if w["chosen"] else "", esc(w["line"])))
    shows = [{"": "Pages", "Classic": "Game, Airports, Fleet, Routes, Airlines, Auctions, Reports (statement, all airlines, "
                  "routes, aircraft, routes considered, net worth history), Map, Messages",
              "Enhanced Game": "Classic's pages, every report, the Policy page and the Log",
              "Analytical Tool": "every page: also Tracking, Compare, Settings and Game Admin"},
             {"": "A new game", "Classic": "a start date (1 January 1946 as standard), no territories, income tax as in history, Other Airlines at half strength, "
                  "a new seed from the clock",
              "Enhanced Game": "start date, aircraft at start and starting positions, territories (Regional), a policy at start, Other Airlines "
                  "at full strength, a new seed from the clock with Play this seed again",
              "Analytical Tool": "everything Enhanced has, plus specified seeds, strict cabotage ticked for new airlines, "
                  "fleet limits per territory, the starting positions editor and every switch"},
             {"": "Fares", "Classic": "re-priced automatically every month (Months column), and when a route's aircraft change",
              "Enhanced Game": "the same", "Analytical Tool": "the same"}]
    # build 103 (Richard's manual comments, 1 Dec 2026, item 2): no paragraph above the buttons; the table of what each way
    # shows opens in a box from a [What each way shows] button, first to the right of the buttons
    near = "waybtn_" + facts["ways"][0]["way"] if facts["ways"] else None
    shows_btn = '<div class="row">%s</div>' % explanation_box(
        "wayshows", "What each way shows", '<p class="muted">The rules are the same in all three ways; the way decides which '
        'pages, boxes, and buttons you see and the settings a new game starts with. Change it at any time under '
        '<i>Utilities, Way to play</i>.</p>' + table(shows, ["", "Classic", "Enhanced Game", "Analytical Tool"]),
        label="What each way shows", near=near, width="min(900px,70vw)")
    return layout("way", "Way to play", '<h2 id="way">%s</h2>%s%s%s%s%s' % (
        "Which way do you want to play?" if first else "Way to play", again, shows_btn, "".join(cards),
        new_game_html(facts), seed_html(facts)))


def new_game_html(facts):
    """to-do 247 (Richard 11 Nov 2026): the settings a new game started now takes in each way"""
    ng = {w["label"]: w["new_game"] for w in facts["ways"]}
    cols = [w["label"] for w in facts["ways"]]
    seed = lambda v: ("a new one from the clock" if v == "clock" else
                      ("%s (run.py --seed or TestSeed in data/config.json)" % v) if v.startswith("test") else v)
    rows = [("Start", lambda g: U.date_string(g["start"])),
            ("Starting cash", lambda g: U.fmt_money(g["starting_cash"])),
            ("Starting aircraft", lambda g: "one %s" % g["starting_aircraft"]),
            ("Game type", lambda g: g["game_type"]),
            ("Other Airlines", lambda g: "%s strength" % ("full" if g["other_airlines_strength"] == 1 else
                                                          "half" if g["other_airlines_strength"] == 0.5 else
                                                          "%g" % g["other_airlines_strength"])),
            ("Taxes and depreciation", lambda g: "on" if g["taxes"] else "off"),
            ("Fleet limit", lambda g: "%d aircraft per airline" % g["fleet_limit"] if g["fleet_limit"] else "none"),
            ("Cabin layout studies", lambda g: "on" if g["layout_studies"] else "off"),
            ("Passengers settled", lambda g: "by the flow model" if g["passengers_by"] == "flow" else "day by day"),
            ("Seed", lambda g: seed(g["seed"]))]
    body = [dict([("", name)] + [(c, f(ng[c])) for c in cols]) for name, f in rows]
    return ('<h3 id="settings">A new game started now</h3><p class="muted">The settings each way gives a new game, from '
            'data/config.json and your choices on the Game page. The Analytical Tool\'s Settings page changes any of them.</p>%s'
            % table(body, [""] + cols))


def seed_html(facts):
    """to-do 249 (Richard 11 Nov 2026): the seed for new games in Classic and the Enhanced Game"""
    sd = facts["seed"]
    fixed = sd["mode"] == "fixed"
    return ('<h3 id="seed">Seed for new games</h3><form method="post" action="/action" class="card">%s%s<div class="row">'
            '<label><input type="radio" name="mode" value="clock"%s> a new seed from the clock for every game</label> '
            '<label><input type="radio" name="mode" value="fixed"%s> always this seed:</label> '
            '<input class="num" name="seed" size="8" value="%s"> <button>Save</button></div>'
            '<p class="muted">In Classic and the Enhanced Game. The seed sets the economic cycles and the order of the landing '
            'rights draft, and (since build 74h) the shuffle of a shuffled world, so the same seed plays the same world again. The Analytical Tool has its own seed boxes on the Game '
            'page, and the Enhanced Game\'s Play this seed again replays a game\'s own seed once.</p></form>' % (
                hidden("do", "way_seed"), hidden("back", "here"), "" if fixed else " checked", " checked" if fixed else "",
                esc(str(sd["seed"] or ""))))
