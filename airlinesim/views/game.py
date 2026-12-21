"""to-do 239 part 2: the game view, moved from web.py (the server keeps the shared pieces)"""
import json

from .. import data as D
from .. import policy as POL
from .. import regional as RG
from .. import simulation as SIM
from .. import util as U
from .. import ways as WY
from ..web import (UI, button, color_of, esc, explanation_box, game_not_begun_q, hidden, hidden_notes, kv_table, layout, rgb, select, symbol_icon, table, territory_mode)
from .common import airport_text, day, month



def type_tip(cd, name):
    """Richard 19 Nov 2026: the words shown when the pointer rests on an aircraft type on the Game page (type_card)"""
    m = U.fmt_money
    role = {"short": "short haul", "long": "long haul"}.get(cd["role"], cd["role"])
    sale = "on sale %d-%d" % (cd["release"], cd["last_sale"]) if cd["last_sale"] else "on sale from %d" % cd["release"]
    return ("%s: %s, %s. Range %s miles, speed %d mph, %d units (a first-class seat takes 2), useful life %d years. "
            "At %d prices: new %s; a flying hour %s; a departure %s; ownership %s per month." % (
                name, sale, role, format(cd["range"], ","), cd["speed"], cd["units"], cd["useful_life"], cd["year"],
                m(cd["price_now"]), m(cd["hourly_cost"]), m(cd["departure_cost"]), m(cd["ownership_a_month"])))

def policy_now_note(x, pl):
    """build 69 (to-do 225, Richard): beside an airline's Policy at start, the policy it plays in this game when that is
    another one (a preset loaded after play began, or a policy edited on the Policy page)"""
    if pl.get("Bankrupt"):
        return ""
    now = POL.policy_base(x).get("Name") or ("Off" if POL.all_off_q(x) else "unnamed")
    start = pl.get("StartPolicy") or ("Autopilot" if pl["Type"] == "Computer" else "Off")
    if now == start:
        return ""
    return ' <span class="muted" title="the policy this airline plays in the game in progress (Policy page)">this game: %s</span>' % esc(now)


def start_line(f=None):
    """build 57 (to-do 162): what the Start date box and the Starting position list give the next new game (f: the facts'
    "setup"; None: worked out now)"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    pl = f["next_game"]
    if pl["error"]:
        return '<p class="status err">\u2716 Starting position: %s.</p>' % esc(pl["error"])
    yr = int(pl["date"][:4])
    pos = pl["position"]
    return ('<p class="muted">The next new game starts on <b>%s</b>%s: each airline %s one %s%s and <b>%s</b>%s%s.</p>' % (
        day(pl["date"]), (" (starting position %s)" % esc(pos)) if pos else "",
        "starts with", esc(pl["aircraft"]), " (the era's short-range type)" if pl["aircraft"] == pl["era_type"] else "",
        U.fmt_money(pl["cash"]),
        (" (five %ss at %d prices)" % (esc(pl["aircraft"]), yr)) if not pl["standard"] and pos == "" else "",
        "; the airlines listed in the position have their own cash, home base, landing rights and fleet" if pl["airlines_in_position"] else ""))


def positions_html(f=None):
    """build 57 (to-do 162, Richard): the Game page's Starting positions: show, check, save and delete position files,
    and save the game in progress as one"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    pe = f["position_editor"]
    names, cur, text = pe["names"], pe["editing"], pe["text"]
    out = ['<h2 id="positions">Starting positions</h2><p class="muted">A starting position sets up a game the way one sets up a '
           'chess problem: the date, and each airline\'s cash, home base, landing rights and fleet (lines such as '
           '<code>Player 1: home ATL; rights BOS, NYC; fleet 2 Electra; cash 3000000</code>). Anything left out takes the standard '
           'value: <code>cash = auto</code> buys five of the era\'s short-range aircraft, <code>aircraft = auto</code> is that '
           'type, and listed landing rights are given free (usable from the first day) unless <code>pay = on</code>. The Players table '
           'still decides who plays and how. Choose a position for the next game under Start a new game. Files are kept in the '
           'game\'s positions folder (How it works 10.9).</p>',
           '<form method="post" action="/action" class="card">%s%s<div class="row">Position %s <button name="do" value="position_show">Show</button> '
           '<button name="do" value="position_delete" onclick="return confirm(\'Delete this starting position?\')">Delete</button></div>'
           '<textarea name="text" rows="9" cols="96" spellcheck="false">%s</textarea><div class="row">'
           '<button name="do" value="position_check">Check</button> <button name="do" value="position_save">Save</button> '
           '<span class="muted">Save uses the name on the <code>name =</code> line.</span></div></form>' % (
               hidden("back", "here"), "", select("name", [(n, n) for n in names] or [("", "(none saved yet)")], cur),
               esc(text)),
           '<form method="post" action="/action" class="row">%s%sSave the game in progress as a starting position named '
           '<input name="name" size="22" value="%s"> <button>Save as a starting position</button> <span class="muted">(the 1st of '
           'next month; each airline\'s cash, home base, landing rights and aircraft; no routes or orders)</span></form>' % (
               hidden("do", "position_from_game"), hidden("back", "here"),
               esc(pe["save_game_as"]))]
    return "".join(out)


# ---------- pages ----------
def fleet_limits_html(f=None):
    """build 72 (Richard 6 Nov 2026): the Analytical Tool's fleet limit for each territory, for new Regional games"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    fl = f["fleet_limits"]
    g = fl["this_game"]
    if g["kind"] == "per_territory":
        cur = "; ".join("%s: %s" % (x["airline"]["name"], "no limit" if x["limit"] is None else "%d aircraft" % x["limit"])
                        for x in g["airlines"])
        game = "This game: %s." % (cur or "no airlines")
    elif g["kind"] == "one_for_all":
        game = "This game: %d aircraft per airline (it was started with one limit for every airline)." % g["limit"]
    else:
        game = "The game in progress is Global; these limits are for Regional games."
    return ('<h2 id="fleetlimits">Fleet limit per territory</h2><form method="post" action="/action" class="card">%s%s'
            '<div class="row" style="flex-wrap:wrap;gap:0.3em 1.5em">%s</div><div class="row"><button>Keep for new games</button></div>'
            '<p class="muted">For new Regional games in the Analytical Tool. Leave a box empty (or 0) for no limit. An airline\'s '
            'limit is the sum of its territories\' limits, and its aircraft fly anywhere in its territories; an airline with a '
            'territory that has no limit has none. Classic and the Enhanced Game have 100 aircraft per airline. %s</p></form>' % (
                hidden("do", "fleet_limits"), hidden("back", "here"),
                " ".join('<label style="white-space:nowrap">%s <input class="num" name="lim_%d" size="5" value="%s"></label>' % (
                    esc(x["territory"]), k, x["limit"] or "") for k, x in enumerate(fl["territories"])), esc(game)))


def start_date_row(ng):
    """to-do 427 (Richard 19 Nov 2026): Classic's new-game form has the Start date box alone (no aircraft at start or
    starting position); a start after 1946 gives the Enhanced Game's start: five era aircraft's worth of cash"""
    return ('<div class="row">Start date <input name="start" size="10" value="%s" title="the 1st of a month, as 1960-01-01; '
            'the standard start is 1946-01-01"></div>' % esc(ng["start"]))


def start_rows(ng, f):
    """build 57 (to-do 162): the new-game form's start date, aircraft at start and starting position (build 72: from the
    Enhanced Game; Classic starts on 1 January 1946); ng, f: the facts' "new_game" and "setup" """
    return ('<div class="row">Start date <input name="start" size="10" value="%s" title="the 1st of a month, as 1965-01-01; '
            'the standard start is 1946-01-01"> &nbsp; Aircraft at start <input class="num" name="start_fleet" size="4" '
            'value="%s" title="the era aircraft each airline starts with: 1 to 20, or auto (1 in the standard 1946 start, '
            '5 in a later one); cash then buys %d of them less the aircraft given, at least one; a starting position\'s '
            'fleet_size line comes first"> &nbsp; Starting position %s</div>' % (
                esc(ng["start"]), esc(ng["start_fleet"]), f["era_total"],
                select("position", [("", "none: the start date only")] + [(n, n) for n in ng["positions"]], ng["position"])))


# to-do 255 (Richard, 12 Nov 2026): the shuffle stays as it is, with this warning (round 108: two worldwide shuffles of three
# gave New York a poor city's market and no airline ever flew)
SHUFFLE_WARNING = ("<b>Warning:</b> a shuffled world can give the home base a poor city's market, and then no route from it may "
                   "pay. Home base <i>Largest market in the player's region</i> starts each airline where the market is, at the "
                   "largest one its starting aircraft can fly from.")


def map_preview_link():
    """build 74z (to-do 384, Richard 14 Nov 2026): beside the World box, a link to the Map's preview of the world the next
    game would be dealt, with what the form shows now (World box and, when specified, the world seed), saved or not; to-do 550 (Richard 21 Dec
    2026: "I want my choice of world to stick"): the choice is kept for the next game, so the box still shows it back on
    the Game page"""
    return (' <a href="/map?preview=next" title="draw the world this choice deals on the Map, with each airport\'s market, '
            'before you start the game" onclick="var f=this.closest(\'form\'),u=\'/map?preview=next\';if(f){var w=f.querySelector('
            '\'select[name=world]\'),m=f.querySelector(\'input[name=world_seed_mode]:checked\'),s=f.querySelector('
            '\'input[name=world_seed]\');if(w)u+=\'&world=\'+encodeURIComponent(w.value);if(s&&(!m||m.value===\'specified\'))'
            'u+=\'&world_seed=\'+encodeURIComponent(s.value);if(m)u+=\'&world_seed_mode=\'+encodeURIComponent(m.value);u+=\'&keep=1\';}'
            'location.href=u;return false;">See it on the Map</a>')


def reshuffle_button(f):
    """build 75g (Richard 15 Nov 2026): Reshuffle beside Start new game: a new game as Start would make it, with a world
    dealt again from a new world seed of the same kind (within regions or worldwide); shown while the World box chooses a
    shuffle"""
    shown = f["seeds"]["world"] != "off"
    return (' <button name="reshuffle" value="1" id="reshufflebtn" title="start the new game again with the World box\'s kind '
            'of shuffle dealt afresh (a new world seed), so you can look at its markets before you play"%s>Reshuffle</button>'
            '<script>document.addEventListener("DOMContentLoaded",function(){var b=document.getElementById("reshufflebtn"),'
            'f=b&&b.form,w=f&&f.querySelector("select[name=world]");if(w)w.addEventListener("change",function(){'
            'b.style.display=w.value==="off"?"none":"";});});</script>' % ("" if shown else ' style="display:none"'))


def world_line(f):
    """build 75g (to-do 409, Richard 16 Nov 2026: "I thought I told it to use the real world"): the World box is kept
    between runs, so a shuffle chosen for one game carried into the next one unseen. A shuffled choice is said in words
    beside Start new game, and follows the World box as it changes."""
    w = f["seeds"]["world"]
    return ('<p class="warnline" id="worldwarn"%s>&#8644; This new game\'s world: <b id="worldwarnw">%s</b>, as in the World '
            'box below (kept from the last game you started). Choose real world there for the real airports\' markets.</p>'
            '<script>document.addEventListener("DOMContentLoaded",function(){var p=document.getElementById("worldwarn"),'
            'f=p&&p.parentNode,w=f&&f.querySelector("select[name=world]");if(w)w.addEventListener("change",function(){'
            'p.style.display=w.value==="off"?"none":"";document.getElementById("worldwarnw").textContent='
            'w.options[w.selectedIndex].text;});});</script>' % (
                "" if w != "off" else ' style="display:none"', esc(D.WORLD_LABELS.get(w, "real world"))))


def simple_seed_row(f=None):
    """build 72: Classic's and the Enhanced Game's seed line: a new seed from the clock for every game, and the world"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    sd = f["seeds"]
    ts, src = (sd["test_seed"]["seed"], sd["test_seed"]["from"]) if sd["test_seed"] else (None, "")
    return ('<div class="row" title="a shuffled world keeps every airport where it is, but deals out the population and income '
            'that make its demand (and its landing-rights price) at random, so the best airports are not the real ones">World %s%s'
            '</div><p class="muted">%s It is shown under <i>This game</i> below and in the first game message, so a game can be '
            'played again from its first day%s. %s</p>' % (
                select("world", [("off", "real world"), ("region", "shuffled within regions"), ("world", "shuffled worldwide")],
                       sd["world"]), map_preview_link(),
                ("Every new game takes test seed %d (from %s), for the game and the world." % (ts, src)) if ts else
                ("Every new game takes seed %d, for the game and the world (always this seed: set on Utilities, Way to play)." % sd["way_seed"])
                if sd.get("way_seed") else
                "Every new game takes a new seed from the clock, for the game and for a shuffled world, so two games in a row differ. "
                # build 74q (to-do 366, naive bots A2 and B2)
                "Until the game starts (the first press of a clock button), it is set up again each time the Players table "
                "changes, with a new seed each time; the seed is fixed when the game starts.",
                " (Play this seed again, under This game)" if WY.shown("game.replay") else "", SHUFFLE_WARNING))


def seed_choices(f=None):
    """build 48 (to-dos 101, 115): the new game's seed and world, kept between runs"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    sd = f["seeds"]
    sm, wm = sd["seed_mode"], sd["world_seed_mode"]
    radio = lambda name, val, cur, label: '<label><input type="radio" name="%s" value="%s"%s> %s</label>' % (
        name, val, " checked" if cur == val else "", label)
    return ('<div class="row" title="the seed drives the economic ups and downs of each region and the order of the monthly '
            'landing-rights draft; the same seed and the same play give the same game">Seed %s <input class="num" name="seed" '
            'value="%d"> &nbsp; %s</div>'
            '<div class="row" title="a shuffled world keeps every airport where it is, but deals out the population and income '
            'that make its demand (and its landing-rights price) at random, so the best airports are not the real ones">World %s '
            '&nbsp; world seed %s <input class="num" name="world_seed" value="%d"> &nbsp; %s%s</div>'
            '<div class="row" title="Other Airlines stands for every airline not in the game: one more offer on every city pair at '
            'the regulated fare, with seats from the historic traffic, giving way seat for seat to yours. 0: none; 1: as many seats '
            'as history; 0.5: half (Classic\'s). The Settings page changes it for the '
            'game in progress (OtherAirlines.Strength).">Other Airlines strength <input class="num" name="oa_strength" value="%s"> '
            '<span class="muted">0 none, 0.5 half (Classic), 1 history</span></div>'
            '<p class="muted">These seeds are for the next new game; the game in progress shows its own under <i>This game</i>. '
            'Seed %d is the one the test games use. With <i>from the clock</i> each new game gets a seed of its '
            'own, drawn again each time the game is set up before it starts; either way it is shown under <i>This game</i> below and in the first game message. A shuffled world keeps the '
            'fuel stops (%s) and the airports that open later as they are. %s</p>' % (
                radio("seed_mode", "specified", sm, "specified:"), sd["seed"],
                radio("seed_mode", "random", sm, "from the clock"),
                select("world", [("off", "real world"), ("region", "shuffled within regions"), ("world", "shuffled worldwide")],
                       sd["world"]),
                radio("world_seed_mode", "specified", wm, "specified:"), sd["world_seed"],
                radio("world_seed_mode", "random", wm, "from the clock"), map_preview_link(),
                "%g" % sd["other_airlines_strength"],
                sd["test_games_seed"], ", ".join(sd["world_fixed"]), SHUFFLE_WARNING))


def aircraft_choices(f=None, not_started=None):
    """build 55 (to-do 56, Richard): which aircraft types the new game offers, kept between runs. The classic twelve are
    the game as before; the starting types are always offered."""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    if not_started is None:
        not_started = SIM.game_loaded_q() and game_not_begun_q()
    # build 68a (Richard 9 Nov 2026): before the game starts its own box (Aircraft types for this game, above) is the one
    # place to tick types; ticks here were only sent by Start new game, so a set-up from the Players table or the Policy
    # page went back to the kept ticks and his All was lost
    if not_started:
        return ('<p class="row" id="acchoice">Aircraft types: as ticked under <a href="#addtypes">Aircraft types for this '
                'game</a> above (the game has not started, so those ticks are kept for new games too).</p>')
    cat = f["aircraft_catalogue"]
    chosen = set(f["types_for_new_games"])
    must = set(f["types_always"])
    boxes = []
    for a in cat:
        t = a["type"]["id"]
        tip = type_tip(a["card"], t)
        boxes.append('<label title="%s" style="white-space:nowrap"><input type="checkbox" name="ac_%s" value="1"%s%s> %s '
                     '<span class="muted">%s%s</span></label>' % (
                         esc(tip), esc(t), " checked" if (t in chosen or t in must) else "", " disabled" if t in must else "",
                         esc(t), "%d%s" % (a["release"], "-%d" % a["last_sale"] if a["last_sale"] else ""),
                         "" if a["classic"] else " new"))
    return ('<div class="row" id="acchoice">Aircraft types offered: <button type="button" onclick="asAcSet(%s)">Classic twelve</button> '
            '<button type="button" onclick="asAcSet(%s)">Standard (twelve + DC-9-10)</button> '
            '<button type="button" onclick="asAcSet(null)">All %d</button></div><div class="row" style="flex-wrap:wrap;gap:0.3em 1em">%s</div>'
            '<input type="hidden" name="ac_form" value="1">'
            '<p class="muted">Each type can be ordered from January of the first year shown to the end of the second, the '
            'last year new ones were delivered (build 58); aircraft already owned go on flying. <i>new</i>: a type added in build 55 '
            '(Constellation L-049 and L-749, Stratocruiser B377, DC-7 and DC-7C, 727-100 and -200, 737-100 and -200); the classic twelve '
            'are the game as before; a new game also offers the DC-9-10 (build 58a), a short-haul jet on sale 1965-1968, when the '
            'classic twelve have none. %s always offered (the airlines start with them). Saved with the game.</p>'
            '<script>function asAcSet(list){document.querySelectorAll("#ngform input[name^=ac_][type=checkbox]").forEach(function(b){'
            'if(!b.disabled) b.checked = !list || list.indexOf(b.name.slice(3))>=0;});}</script>' % (
                esc(json.dumps(f["classic_twelve"])), esc(json.dumps(f["standard_types"])), len(cat), "".join(boxes), esc(" and ".join(sorted(must)) + (" are" if len(must) > 1 else " is"))))


def territory_cell(x, val, f, mode, strict):
    """build 57 (to-do 164, Richard): the Players table's Territory cell: a tick box for each territory (none ticked:
    Global); the hidden territory_<x> keeps them in the order ticked, the home territory first, marked "home" with its hub"""
    ps = RG.parts(val) or []
    # build 59 (item 16): no boxes under Global; under Regional only on active rows (the page script shows them as the
    # row's type changes)
    hide = mode != "Regional" or val == RG.INACTIVE
    boxes = "".join('<div><label><input type="checkbox" form="pf_all" data-terr="%s" value="%s"%s> %s</label>'
                    '<span class="homeof muted">%s</span></div>' % (
                        x, esc(t), " checked" if t in ps else "", esc(t), esc(" \u2190 home " + hub) if ps and ps[0] == t else "")
                    for t, hub in ((h["territory"], h["hub"]) for h in f["territories"]))
    # build 59 (Richard's answer H): strict cabotage, one box for each territorial row
    cab = "" if not WY.shown("players.strict") else ('<div><label title="routes must touch the airline\'s own territory: at least one stop in it"><input type="checkbox" '
           'name="cabotage_%s" value="1" form="pf_all"%s> Strict cabotage</label><input type="hidden" name="cabotage_%s" value="0" '
           'form="pf_all"></div>' % (x, " checked" if strict else "", x))
    return '<input type="hidden" name="territory_%s" form="pf_all" value="%s"><div class="terrboxes" data-row="%s"%s>%s%s</div>' % (
        x, esc(val), x, ' style="display:none"' if hide else "", boxes, cab)


def setup_types_html(f=None):
    """build 67 (to-do 217): the Game page before the game starts: its aircraft types, ticked as the game has them; a change
    is kept at once (in the background, like the Players table) and sets the unstarted game up again"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    cat = f["aircraft_catalogue"]
    ut = f["unstarted_types"]
    must = set(ut["always"])
    # the types the game has; his own ticks while they could not be applied yet (the game could not be set up again)
    have = set(ut["ticked"])
    boxes = " ".join('<label style="white-space:nowrap" title="%s"><input type="checkbox" name="ac_%s" value="1"%s%s> %s <span class="muted">%d%s</span></label>' % (
        esc(type_tip(a["card"], t)), esc(t), " checked" if t in have or t in must else "", " disabled" if t in must else "", esc(t), a["release"],
        "-%d" % a["last_sale"] if a["last_sale"] else "") for t, a in ((a["type"]["id"], a) for a in cat))
    # build 68 (to-do 221, Richard): the ticks show the game's own types; a choice kept for the next new game only (after
    # Keep the game as it is) is named under them
    wait = ""
    if ut["waiting_for_next_game"]:
        add, drop = ut["waiting_for_next_game"]["with"], ut["waiting_for_next_game"]["without"]
        wait = ('<p class="warnline" id="typeswait">&#9888; Waiting for the next new game: %s. This game keeps the types ticked '
                'above (you chose Keep the game as it is); tick or untick a box to set this game up with your ticks.</p>' % esc(
                    "; ".join(x for x in (("without " + ", ".join(drop)) if drop else "", ("with " + ", ".join(add)) if add else "") if x)))
    return ('<h2 id="addtypes">Aircraft types for this game <span class="muted">(not started yet)</span></h2>'
            '<form method="post" action="/action" class="card" id="gtform">%s%s%s<div class="row" style="flex-wrap:wrap;gap:0.3em 1em">%s</div>%s'
            '<p class="muted">The types this game offers. The game has not started (it starts when you press Next day, Next week, '
            'Next 1st/15th, Next month or Play), so a tick or untick is kept at once and sets the game up again with it; the '
            'ticks change only when you change them, and new games keep them. %s always offered (the airlines start with them).</p>'
            '<noscript><button>Set up with these types</button></noscript></form>'
            '<script>(function(){var f=document.getElementById("gtform");if(!f)return;f.addEventListener("change",function(){'
            'fetch("/action",{method:"POST",body:new URLSearchParams(new FormData(f))}).then(function(r){return r.text();})'
            '.then(function(t){var st=new DOMParser().parseFromString(t,"text/html").querySelector(".status"),'
            'here=document.querySelector("header .status");if(st&&here){here.innerHTML=st.innerHTML;here.className=st.className;}})'
            '.catch(function(){f.submit();});});})();'
            # build 68a (to-do 223, Richard 9 Nov 2026): the Start new game form's Classic twelve / Standard / All buttons here
            # too, until the game starts; one press ticks the boxes and sets the game up again once
            'function gtSet(list){var f=document.getElementById("gtform");f.querySelectorAll("input[name^=ac_][type=checkbox]")'
            '.forEach(function(b){if(!b.disabled) b.checked=!list||list.indexOf(b.name.slice(3))>=0;});'
            'f.dispatchEvent(new Event("change"));}</script>' % (
                hidden("do", "setup_types"), hidden("back", "here"),
                '<div class="row" id="gtsets">Tick: <button type="button" onclick="gtSet(%s)">Classic twelve</button> '
                '<button type="button" onclick="gtSet(%s)">Standard (twelve + DC-9-10)</button> '
                '<button type="button" onclick="gtSet(null)">All %d</button></div>' % (
                    esc(json.dumps(f["classic_twelve"])), esc(json.dumps(f["standard_types"])), len(cat)),
                boxes, wait,
                esc(" and ".join(sorted(must)) + (" are" if len(must) > 1 else " is"))))


def setup_pending_html(f=None):
    """build 67 (to-do 217, Richard): a change waits because setting the unstarted game up again would undo purchases"""
    if not UI.get("setup_pending") or not game_not_begun_q():
        UI.pop("setup_pending", None)
        return ""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    if not f["setup_waiting"]:
        return ""
    n = f["setup_waiting"]["purchases_undone"]
    return ('<div class="card warn" id="setuppending"><b>&#9888; Set up again?</b> You changed the Players table, Global or Regional, '
            'or the aircraft types, but the game was not set up again: you bought, ordered or bid %d time%s today. %s '
            '<span class="muted">Or press a progress button to start the game as it is (the changes then wait for the next new '
            'game).</span></div>' % (
                n, "" if n == 1 else "s",
                button("setup_again", "Set up again and undo your %d purchase%s" % (n, "" if n == 1 else "s"), "/game")
                + " " + button("setup_keep", "Keep the game as it is", "/game")))


def started_text(g):
    """build 67 (to-do 217): not started, or started <date> (g: the facts' "game_in_progress")"""
    if not g["loaded"]:
        return ""
    if not g["started"]:
        return "not started (it starts when you press Next day, Next week, Next 1st/15th, Next month or Play)"
    return "started %s" % day(g["start"])


def game_type_line(f=None, mode=None):
    """build 54b (to-do 141): the game type the Players table gives a new game, kept up to date as the table changes"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    mode = mode or territory_mode()
    gt = f["next_game_type"]["type"]
    # build 59 (item 16): Regional is chosen above the column, whether or not a box is ticked yet
    miss = f["next_game_type"]["needs_a_territory"]
    if miss:
        gt += " (tick a territory for %s)" % ", ".join(esc(m) for m in miss)
    terrs = [x["territory"] for x in f["territories"]]
    # build 57a (Richard 5 Nov 2026): the table is for the next new game; the game in progress is named beside it, so a
    # Regional table over a Classic game in progress (territories ticked after the game started) is plain to see
    now = f["game_in_progress"]["type"]      # build 72: the game type is Global or Regional (Classic is a way to play)
    return ('<p id="gametype"><b>Next new game: <span id="gtname">%s</span></b> &middot; game in progress: <b>%s</b>, %s%s '
            '<span class="muted">(the table is for the next game you start with <i>Start new game</i>. Choose Global or Regional '
            'above the Territory column: Global has no territories; Regional shows a box for each territory '
            'on every active row, and each active airline needs at least one ticked (territories: %s). An airline may tick '
            'several territories: the first ticked is its home territory, whose hub is its home base. The ticks are kept for '
            'the next Regional game.)</span></p>'
            # build 57 (to-do 164, Richard): a tick box for each territory; the hidden territory_Px holds them in the order
            # ticked, the first being the home territory, shown with its hub ("home LON") beside its box; unticking it moves
            # home to the earliest still ticked, and ticking it again adds it at the end
            '<script>(function(){var hubs=%s,MODE=%s;\n'
            'function row(x){return {ty:document.querySelector("select[name=type_"+x+"]"),te:document.querySelector("input[name=territory_"+x+"]"),'
            'boxes:document.querySelectorAll("input[data-terr="+x+"]")};}\n'
            'function list(v){return (v&&v!=="Global"&&v!=="Inactive")?v.split(" + "):[];}\n'
            'function show(x){var r=row(x),l=list(r.te.value);r.boxes.forEach(function(b){b.checked=l.indexOf(b.value)>=0;'
            'var h=b.parentNode.parentNode.querySelector(".homeof");if(h)h.textContent=(l.length&&l[0]===b.value)?" \\u2190 home "+hubs[b.value]:"";});}\n'
            'function sync(e){var el=e.target,m,x;if(!el||el.getAttribute("form")!=="pf_all")return;\n'
            ' if((x=el.getAttribute("data-terr"))){var r=row(x);if(!r.te)return;var l=list(r.te.value),i=l.indexOf(el.value);\n'
            '  if(el.checked&&i<0)l.push(el.value);if(!el.checked&&i>=0)l.splice(i,1);\n'
            '  r.te.value=l.length?l.join(" + "):(r.ty&&r.ty.value==="Inactive"?"Inactive":"Global");\n'
            '  if(l.length&&r.ty&&r.ty.value==="Inactive")r.ty.value=(x==="P1"?"Human":"Computer");show(x);}\n'
            ' else if((m=(el.name||"").match(/^type_(P\\d+)$/))){var r2=row(m[1]);if(!r2.te)return;\n'
            '  if(r2.ty.value==="Inactive")r2.te.value="Inactive";else if(r2.te.value==="Inactive")r2.te.value="Global";show(m[1]);}\n'
            ' else return;\n'
            ' document.querySelectorAll(".terrboxes").forEach(function(d){var t3=document.querySelector("select[name=type_"+d.getAttribute("data-row")+"]");\n'
            '  d.style.display=(MODE==="Regional"&&t3&&t3.value!=="Inactive")?"":"none";});}\n'
            'document.addEventListener("change",sync,true);})();</script>' % (
                gt, now, esc(started_text(f["game_in_progress"])), (" <span id=\"gtdiff\">&#9888; <b>the game in progress is %s</b>: territories ticked here apply only "
                          "to the next new game</span>" % now) if now != gt.split(" ")[0] else "",
                ", ".join(terrs), json.dumps({x["territory"]: x["hub"] for x in f["territories"]}), json.dumps(mode)))


def regional_note(f=None):
    """build 54 (to-do 128): what the Regional game type is, under the new-game form"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    rg = f["regional"]
    return ('<p class="muted"><b>Regional</b> (chosen above the Territory column of the Players table): each airline '
            'has its territory and starts at its hub (%s); it '
            'buys landing rights only inside its territory and at the shared ports (%s), which have %d slots each and where '
            'passengers may change to another airline (interline tickets: the first airline sells the ticket, the fare is '
            'split by miles). The fuel stops are shared ports too. %s Each airline gets a service score beside '
            'its profit (Reports, Airlines). With the weekly split on, interline tickets sell into seat blocks the partner holds each week. '
            '<b>Global</b> (above the Territory column) is the game as before (home base for every airline as chosen '
            'here).</p>' % (
                "; ".join("%s %s" % (x["territory"], x["hub"]) for x in f["territories"]), ", ".join(rg["shared_ports"]), rg["shared_slots"],
                # build 64a (to-do 210)
                ("Fleet limit %d aircraft per airline, orders counted." % rg["fleet_limit"]) if rg["fleet_limit"] else "No fleet limit."))


GAME_FORM_RESET = ('<script>(function(){function fresh(){document.querySelectorAll("input,select,textarea").forEach(function(e){'
                   'if(e.type==="checkbox"||e.type==="radio")e.checked=e.defaultChecked;'
                   'else if(e.tagName==="SELECT")[].forEach.call(e.options,function(o){o.selected=o.defaultSelected;});'
                   'else if(e.type!=="file"&&e.type!=="button"&&e.type!=="submit")e.value=e.defaultValue;});}'
                   'fresh();window.addEventListener("DOMContentLoaded",fresh);window.addEventListener("load",fresh);'
                   'window.addEventListener("pageshow",function(ev){if(ev.persisted)location.reload();});})();</script>')


def home_select(ng, started=False):
    """build 74h (to-do 317): the Home base list, each airport with its market at the start in the world the World box
    gives; changing the World box changes the numbers (each option carries all three)"""
    mk = ng["markets"]
    cur = ng["home"]["id"]
    w = mk["world"] if mk["world"] in mk["by_world"] else "off"
    # to-do 358: once a game has begun, each number says it is the next game's
    word = "next game's market" if started else "market"
    fmt = lambda a, m: "%s, %s %s" % (airport_text(a), word, "{:,}".format(mk["by_world"][m].get(a["id"], 0)))
    opts = ['<option value="largest"%s>%s</option>' % (" selected" if cur == "largest" else "", esc(ng["home_largest"]))]
    for a in ng["airports"]:
        opts.append('<option value="%s"%s %s>%s</option>' % (
            esc(a["id"]), " selected" if a["id"] == cur else "",
            " ".join('data-%s="%s"' % (m, esc(fmt(a, m))) for m in mk["by_world"]), esc(fmt(a, w))))
    return ('<select name="home" id="homesel">%s</select><script>document.addEventListener(\'DOMContentLoaded\',function(){var f=document.getElementById(\'ngform\'),'
            's=document.getElementById(\'homesel\'); if(!f||!s) return; var w=f.querySelector(\'select[name=world]\'); if(!w) return;'
            'w.addEventListener(\'change\',function(){for(var i=0;i<s.options.length;i++){var o=s.options[i],t=o.getAttribute(\'data-\'+w.value);'
            'if(t) o.textContent=t;}});});</script>' % "".join(opts))


def home_markets_note(ng, started=False):
    mk = ng["markets"]
    # to-do 358 (naive-bot W and X, 14 Nov 2026): once a game has begun, two bots read the list as this game's markets
    now = ('<b>These are the next new game\'s markets, not this game\'s.</b> A shuffled world is dealt again for every game, so '
           'the game in progress has other numbers: its Airports page and map show them. ' if started else "")
    return ('<p class="muted">%sMarket beside each airport: its people (thousands) times their income to the power 1.5 (as travel grows with income), 1,000 being a million people '
            'at the 1946 US income, at the start of %d, in the world the World box below gives. The landing-rights price and '
            'the map\'s circles follow it. A shuffled world is dealt with world seed %d, the one the next game takes.</p>' % (
                now, mk["year"], mk["world_seed"]))


def network_box_html():
    """build 75 (network play, run.py --network): the host's box of join codes, one per human airline, with when each
    seat was last seen; an airline's seat is told the setup is the host's"""
    from .. import netplay as NP
    from .. import turns as TT
    if not NP.on_q():
        return ""
    sp = NP.seat_airline()
    if sp:
        return ('<div class="card" id="network"><b>Network game.</b> You play %s. The game\'s setup on this page (players, '
                'types, Take turns, new game, load and save) is the host\'s.</div>' % esc(U.player_name(sp)))
    NP.ensure_codes()
    base = NP.base_url()
    rows = []
    for x in NP.seats_table():
        link = "%s/?join=%s" % (base, x["Code"])
        ago = x["LastSeen"]
        rows.append({"Airline": x["Name"], "Join code": "<b>%s</b>" % esc(x["Code"]),
                     "Link to send": '<input readonly size="34" value="%s" onclick="this.select()" aria-label="join link for %s">' % (
                         esc(link), esc(x["Name"])),
                     "Last seen": ("not yet" if ago is None else "now" if ago < 15 else
                                   "%d min ago" % (ago // 60) if ago < 3600 else "%.1f h ago" % (ago / 3600)) + (
                                       " (%s)" % esc(x["Page"]) if x["Page"] else ""),
                     "": '<form method="post" action="/action" class="inline">%s%s%s<button title="the old code stops working">'
                         'New code</button></form>' % (hidden("do", "net_new_code"), hidden("p", x["Airline"]),
                                                       hidden("back", "here")) + (
                         # build 75a (naive bots): the host ends the turn of an airline that is away
                         ' <form method="post" action="/action" class="inline">%s%s%s<button title="end this airline\'s turn '
                         'for it (it is away); its messages say so">End its turn</button></form>' % (
                             hidden("do", "end_turn"), hidden("for", x["Airline"]), hidden("back", "here"))
                         if TT.on_q() and x["Airline"] in TT.still_to_move() else "")})
    return ('<h2 id="network">Network play</h2><p class="muted">Each human airline joins from a browser of its own with '
            'its code (or the link), and plays only that airline. Computer airlines need no seat. Your own code, the '
            'host\'s, is the one printed when the game started (run.py --network); keep it to yourself. Turn on Take turns '
            'above so the clock moves when every airline has ended its turn.</p>' +
            table(rows, raw=("Join code", "Link to send", "Last seen", "")))


def page_game(q):
    from ..pages.game import data_game
    facts, _buttons = data_game(q)
    tg = facts["this_game"]
    f = facts["setup"]
    pname = tg["acting_as"]["name"]
    # to-do 255 (Richard): "Largest market in the player's region", which the game names only once it starts
    ap_opts = [("largest", facts["new_game"]["home_largest"])] + [(a["id"], airport_text(a)) for a in facts["new_game"]["airports"]]
    home_sel = home_select(facts["new_game"], not facts["not_started"])
    # build 33a: one Players table for the game in progress and the next new game (it used to be two tables, and a choice
    # made in the wrong one was lost); build 37 (to-do 64): no Save changes button, each change is kept as soon as it is made
    # build 55 (to-do 143, Richard): a red line for each airline whose cash has gone below zero in this game, even for part
    # of a day, with the latest time and the payment that did it (the Export to Claude lists the last ten)
    dips = []
    for ln in facts["lines"]:
        if ln["kind"] != "below_zero":
            continue
        # build 62 (to-do 196, Richard): the count is information only, never strikes: say so, and say what the one
        # rule is (bankrupt only if cash stays below zero until the deadline)
        if ln["still_below"]:
            cls, mark, tail = "dipline", "&#10006;", " Still below zero: bankrupt only if cash stays below zero until the end of %s." % (
                day(ln["deadline"]))
        else:
            cls, mark, tail = "dipnote", "&#10004;", " (recovered: no penalty)"
        dips.append('<div class="%s">%s %s: cash went below zero on %s (%s): %s%s.%s</div>' % (
            cls, mark, esc(ln["airline"]["name"]), esc(day(ln["date"])), esc(U.fmt_money(ln["cash"])), esc(ln["cause"]),
            esc(" (%d times in this game; the count has no effect)" % ln["times"]) if ln["times"] > 1 else "", esc(tail)))
    # build 58 (to-do 171): every stranded airline, the computers' too (your own is also at the top of every page)
    dips += ['<div class="dipline">&#10006; %s is stranded since %s: %s. %s</div>' % (
        esc(ln["airline"]["name"]), esc(day(ln["since"])), esc(ln["why"]), esc(ln["fix"])) for ln in facts["lines"] if ln["kind"] == "stranded"]
    # build 61 (Richard): every airline over the fleet limit (your own is also at the top of every page)
    dips += ['<div class="dipline">&#10006; Fleet check: %s.</div>' % esc(ln["text"]) for ln in facts["lines"] if ln["kind"] == "fleet_check"]
    # build 72: what the game uses that the way to play hides, one line each
    dips += ['<div class="dipnote">&#9432; %s</div>' % esc(n) for n in hidden_notes()]
    # build 74w (Richard 14 Nov 2026): the explanation stands to the right of the Players table, not above it
    explain = ('<p class="muted">Change a name, type or months and it is kept at once (when you leave the box '
           'or pick from the list). A change applies to this game (months and type from the end of today) and is remembered for every '
           'new game, also after the program is restarted. Months: how often the airline\'s route prices '
           'are optimized automatically, on the 1st, and also at the end of any day a route\'s aircraft change in number or type '
           '(0 = never: you set every fare; a computer airline should have 1 or more). 1 keeps fares closest to each month\'s '
           'demand and is the usual choice; the computers\' 3 is no edge either way (goal tests found no steady difference). %sUntil the game starts (the first press of Next day, Next week, Next 1st/15th, Next month or Play), %s an '
           'airline added sets the game up again with the table, so you need not press '
           '<i>Start new game</i>; if you have already bought or ordered something, the Game page asks first.</p>' % (
               'Policy at start: the policy every new game gives the airline (built in, or one you saved on the Policy page); it '
               'does not change the policy of an airline in a game already started, but one that has no policy (played by '
               'hand until now) takes it at once when you save the table. Off, the airline plays by hand; a computer airline '
               'left at "by type" plays Autopilot with a few settings varied. ' if WY.shown("players.policy") else "",
               "a change of policy at start, territory or" if WY.shown("players.policy") else
               "a change of territory or" if WY.shown("players.territory") else "a type changed or"))
    out = dips + ['<h2 id="players">Players</h2>'
           '<form id="pf_all" method="post" action="/action" autocomplete="off">%s%s</form>' % (
               hidden("do", "save_players"), hidden("back", "/game"))
           # build 71 (to-do 235, Richard 9 Nov 2026): the browser must not put back ticks and choices from an earlier
           # drawing of this page (Chrome and its kin restore a form's state when a page is reloaded or reached with Back,
           # and the next change then sends them): every box shows what the game has, and a page brought back from the
           # browser's memory is drawn again
           + GAME_FORM_RESET]
    rows = []
    pol_opts = [("", "by type (Off, or Autopilot varied a little for a computer)")] + [(n, n) for n in facts["policies_at_start"][1:]]
    for pl in facts["players"]:
        x = pl["airline"]["id"]
        if pl["in_this_game"]:
            now = pl["policy_now"]
            rows.append({"": '<span style="color:%s">&#9632;</span> %s' % (rgb(color_of(x)), symbol_icon(x)),
                         "Name": '<input name="name_%s" form="pf_all" value="%s">' % (x, esc(pl["name"])),
                         "Type": select("type_" + x, [(t, t) for t in facts["player_types"]], pl["type"], 'form="pf_all"')
                                 + (' <span class="muted">(bankrupt in this game)</span>' if pl["bankrupt"] else ""),
                         "Months": '<input class="num" name="months_%s" form="pf_all" value="%d">' % (x, pl["months"])
                                   + (' <span class="muted">(from the end of today)</span>' if pl["months_from_end_of_today"] else ""),
                         "Policy at start": select("policy_" + x, pol_opts, POL.preset_alias(pl["policy_at_start"]), 'form="pf_all"')
                                            + ((' <span class="muted" title="the policy this airline plays in the game in progress '
                                                '(Policy page)">this game: %s</span>' % esc(now)) if now else ""),
                         # build 54 (to-do 128): the territory in a Regional game; build 54b (to-do 141): Global, a territory
                         # or Inactive, and the territories decide the game type
                         "Territory": territory_cell(x, pl["territory_choice"], f, facts["territory_mode"], pl["strict_cabotage"])
                                      + ((' <span class="muted">(this game: %s, home %s)</span>' % (
                                          esc(pl["territory_this_game"]), esc(pl["home"]["id"]))) if pl["territory_this_game"] else "")})
        else:
            # build 56b (to-do 161, Richard): the rows past the game's airlines (a loaded game with three airlines still
            # shows the fourth), for new games only
            rows.append({"": '<span class="muted">new games</span>',
                         "Name": '<input name="name_%s" form="pf_all" value="%s">' % (x, esc(pl["name"])),
                         "Type": select("type_" + x, [(t, t) for t in facts["player_types"]], pl["type"], 'form="pf_all"')
                                 + ' <span class="muted">(not in this game)</span>',
                         "Months": '<input class="num" name="months_%s" form="pf_all" value="%d">' % (x, pl["months"]),
                         "Policy at start": select("policy_" + x, pol_opts, pl["policy_at_start"], 'form="pf_all"'),
                         "Territory": territory_cell(x, pl["territory_choice"], f, facts["territory_mode"], pl["strict_cabotage"])})
    # build 59 (item 16, Richard): the Territory column's heading is the choice Global or Regional
    tm = facts["territory_mode"]
    radios = ('<form method="post" action="/action" class="inline" onchange="this.submit()">%s%sTerritory: %s</form>' % (
        hidden("do", "territory_mode"), hidden("back", "here"), " ".join(
            '<label><input type="radio" name="mode" value="%s"%s> %s</label>' % (m, " checked" if m == tm else "", m)
            for m in ("Global", "Regional"))))
    # build 72: Policy at start from the Enhanced Game, the Territory column too (Classic has no territories)
    cols = ["", "Name", "Type", "Months"] + (["Policy at start"] if WY.shown("players.policy") else []) + (
        ["Territory"] if WY.shown("players.territory") else [])
    out.append('<div class="playersbox"><div>%s</div>%s</div>' % (
        table(rows, cols, raw=("", "Name", "Type", "Months", "Policy at start", "Territory")).replace(
            "<th>Territory</th>", "<th>%s</th>" % radios, 1),
        # build 103 (Richard's manual comments, 1 Dec 2026, item 7): the long notes behind an [Explanation] button
        '<div>%s</div>' % explanation_box("players_expl", "Players", explain)))
    if WY.shown("players.territory"):
        out.append(game_type_line(f, tm))
    out.append(setup_pending_html(f))
    tt = facts["take_turns"]
    if tt["shown"]:
        # build 74x (to-do 381, Richard 14 Nov 2026): with two or more human airlines, nobody moves the clock for the others
        out.append('<form method="post" action="/action" class="row" id="taketurns">%s%s<label><input type="checkbox" '
                   'name="on" value="1"%s onchange="this.form.submit()"> <b>Take turns</b></label> the clock moves %s '
                   '<span class="muted">when every human airline has pressed End my turn (in the top bar, in place of the '
                   'clock buttons). When the clock stops early, say for a lost pick in the draft, only the airlines it '
                   'stopped for owe a turn.</span></form>' % (
                       hidden("do", "take_turns"), hidden("back", "here"), " checked" if tt["on"] else "",
                       select("length", [(k, v) for k, v in tt["lengths"]], tt["length"], 'onchange="this.form.submit()"')))
    # to-do 488 (Richard 29 Nov 2026): the start of an airline switched on during the game, his choice, as before by default
    js = facts["switches"].get("join_start", "game")
    out.append('<form method="post" action="/action" class="row" id="joinstart" onchange="this.submit()">%s%s'
               '<label>An airline switched on during the game starts with %s</label> %s'
               '</form>' % (hidden("do", "join_start"), hidden("back", "here"), select(
                   "start", [("game", "what it was given when the game started"),
                             ("year", "the starting position of the year it joins")], js),
                   # build 103 (Richard's manual comments, item 11): the notes behind an [Explanation] button
                   explanation_box("join_expl", "An airline switched on during the game", '<p>An airline that was '
               'Inactive from the start and has not played. The year\'s starting position is what a new game started that year '
               'gives: one new aircraft of that year\'s short-range type at its home base and the cash that buys five more; the '
               'aircraft it was given at the start leave the game. Saved with the game; new games keep the last choice.</p>')))
    out.append(network_box_html())
    loaded = SIM.game_loaded_q()
    # build 67 (to-do 217, Richard): before the game starts, its own types ticked, changed only by his ticks
    if not WY.shown("game.types"):
        pass        # build 72: Classic offers the standard types, with no box for them
    elif facts["not_started"]:
        out.append(setup_types_html(f))
    # build 62 (to-do 186, Richard): catalogue types the game in progress does not offer yet can be added to it;
    # build 67 (to-do 217 b): the types it offers are listed first, ticked and greyed
    elif loaded:
        cat = {t["type"]["id"]: {"Release": t["release"], "LastSale": t["last_sale"], "card": t["card"]} for t in facts["aircraft_types"]}
        missing = [t["type"]["id"] for t in facts["aircraft_types"] if not t["in_game"]]
        has = [t["type"]["id"] for t in facts["aircraft_types"] if t["in_game"]]
        out.append('<h2 id="addtypes">Aircraft types for this game</h2><div class="card"><div class="row" style="flex-wrap:wrap;gap:0.3em 1em">'
                   'This game offers: %s <span class="muted">(rest the pointer on a type for its performance and costs)</span></div>' % " ".join(
                       '<label style="white-space:nowrap" title="%s"><input type="checkbox" checked disabled> %s</label>' % (
                           esc(type_tip(cat[x]["card"], x)), esc(x)) for x in has)
                   + ('</div>' if not missing else ''))
        if missing:
            # Richard 19 Nov 2026: the set-up box's All button was gone once the clock had moved; Tick all here
            out.append('<form method="post" action="/action" id="addtypesform">%s%s'
                       '<p class="muted">Those were chosen when the game was set up. Tick catalogue types to add them to the '
                       'game in progress (a type is on sale only in its own years):</p>'
                       '<div class="row">Tick: <button type="button" onclick="document.querySelectorAll(\'#addtypesform '
                       'input[name^=add_]\').forEach(function(b){b.checked=true;})">All</button></div>'
                       '<div class="row" style="flex-wrap:wrap;gap:0.3em 1em">%s</div>'
                       '<div class="row"><button>Add to this game</button></div></form></div>' % (
                           hidden("do", "add_types"), hidden("back", "here"),
                           " ".join('<label style="white-space:nowrap" title="%s"><input type="checkbox" name="add_%s" value="1"> %s '
                                    '<span class="muted">%d%s</span></label>' % (
                                        esc(type_tip(cat[x]["card"], x)), esc(x), esc(x), cat[x]["Release"], "-%d" % cat[x]["LastSale"] if cat[x].get("LastSale") else "")
                                    for x in missing)))
    # build 62 (to-do 199, Richard): the end of the game in progress can be moved; a game that ended can be played on
    if loaded:
        end = facts["end"]
        out.append('<h2 id="end">End of this game</h2><form method="post" action="/action" class="card row">%s%s'
                   '%s 31 Dec <input class="num" name="year" value="%d" size="5"> <button>Set the last year</button> '
                   '<span class="muted">%s</span></form>' % (
                       hidden("do", "set_end_year"), hidden("back", "/game"),   # build 75d: no #end (the page keeps its place)
                       "This game ended on" if end["game_over"] else "This game ends on", end["year"],
                       "Give a later year and press Change to play on from where it stopped." if end["game_over"] else
                       "Any year whose end is still to come; the game in progress goes on as it is. (The last year box under "
                       "Start a new game is for a new game.)"))
    out.append('<h2 id="new">Start a new game</h2>' + (analysis_switch(f) if WY.shown("game.analysis") else ""))
    # build 74t (to-do 376, naive bot J2: two of its three computers were Inactive and it learned so only in July 1946)
    # build 75e (to-do 397, naive bots: the warning stayed after the Players table was saved): it sits in a box the page
    # redraws when a Players change is kept in the background
    idle = [x["name"] for x in facts.get("players", []) if x.get("type") == "Inactive"]
    out.append('<div id="inactivewarn">%s</div>' % (
        '<p class="warnline">&#9888; %s %s Inactive in the Players table above: %s will not play. To play against '
        '%s, set the Type to Computer before you press Start.</p>' % (
            esc(", ".join(idle[:-1]) + " and " + idle[-1] if len(idle) > 1 else idle[0]), "is" if len(idle) == 1 else "are",
            "it" if len(idle) == 1 else "they", "it" if len(idle) == 1 else "them") if idle else ""))
    out.append('<form method="post" action="/action" class="card" id="ngform">%s%s'
               '<div class="row">Home base %s &nbsp; last year <input class="num" name="end" value="%d"> '
               '<button>Start new game with the players above</button>%s</div>%s%s%s'
               '%s%s%s'
               '<p class="muted">The game in progress is replaced; save it first (below) if you want to come back to it. '
               'The new game has the players shown above. A question for Claude that was exported is cleared; one that was not '
               'exported is cleared only if you say so.</p></form>' % (
                   # to-do 520 (Richard 7 Dec 2026): a new Classic game is played from the Combined page
                   hidden("do", "new_game"), hidden("back", "/combined" if WY.chosen() == "classic" else "/game"),
                   home_sel, facts["new_game"]["end_year"], reshuffle_button(f), world_line(f), home_markets_note(facts["new_game"], not facts["not_started"]),
                   start_rows(facts["new_game"], f) if WY.shown("game.start") else (
                       start_date_row(facts["new_game"]) if WY.shown("game.start_date") else ""),
                   start_line(f) if WY.shown("game.start_date") else "",
                   seed_choices(f) if WY.shown("game.seeds") else simple_seed_row(f),
                   (aircraft_choices(f, facts["not_started"]) if WY.shown("game.types") else "") + (regional_note(f) if WY.shown("players.territory") else "")))
    if WY.shown("game.positions"):
        out.append(positions_html(f))
    # to-do 332 (Richard 13 Nov 2026): Route advice, off by default
    adv_on = facts["switches"]["route_advice"]
    out.append('<h2 id="advice">Route advice</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Route advice: the game searches the '
               'routes for you</label> <b>%s</b></div>'
               '<p class="muted">On: the Fleet page suggests the best place for each aircraft without a route and can assign '
               'them all; the Reports page lists Best new routes and Routes considered; the computers try every pair of their '
               'airports. Off (the default): you choose the routes to look at, as in the classic game: the map shows how big '
               'each market is, Try a route gives the traffic and profit of any route you name, market studies (paid) measure '
               'a pair you name, and your own routes show what they carry. The computers play by the same rules: they pick a '
               'few pairs by the market sizes and the distance and try only those. Advice is convenient, and handy for testing '
               'when routes are not what is being tested; working out the routes yourself is much of the fun. It applies to '
               'this game at once and to new games, and is saved with the game.</p></form>' % (
                   hidden("do", "route_advice"), hidden("back", "/game"), " checked" if adv_on else "",
                   "\u2714 on" if adv_on else "\u2716 off"))
    sv = facts["saves"]
    games = sv["saved_games"]
    out.append('<h2>Save and load</h2><div class="card"><form method="post" action="/action" class="row">%s%s'
               'Base name <input name="name" value="%s"> <button name="do" value="save">Save</button> '
               '<button name="do" value="export">Export JSON</button></form>' % (hidden("back", "/game"), "", esc(sv["name"])))
    if games:
        # build 36 (to-do 47): load with today's data/config.json instead of the save's own settings
        out.append('<form method="post" action="/action" class="row">%s%sLoad %s <button>Load</button> '
                   '<label title="the game keeps its home base, dates, starting cash and players; every other setting comes from '
                   'data/config.json, and the message lists what changed"><input type="checkbox" name="current_config" value="1"> '
                   'with the settings in data/config.json instead of the save\'s own</label></form>' % (
            hidden("do", "load"), hidden("back", "/game"), select("name", [(g, g) for g in games], sv["last_name"])))
    else:
        out.append('<p class="muted">No saved games yet (files go to saves/&lt;name&gt;_*.json).</p>')
    # build 56 (to-do 160, Richard): a save at the start of every month, the latest two kept
    out.append('<form method="post" action="/action" class="row" onchange="this.submit()">%s%s<label><input type="checkbox" '
               'name="on" value="1"%s> Save the game automatically at the start of every month</label></form>'
               '<p class="muted">On (the default): on the 1st of every month the clock reaches, the game is saved as '
               'Auto_YEAR_MONTH (Auto_1948_03 is the game as March 1948 begins), and only the latest %d of these are kept: the '
               'older ones are deleted. Games you save under your own name are never touched; names starting with Auto_ are '
               'kept for these saves. Load one like any other save. Kept between runs.</p>' % (
                   hidden("do", "autosave"), hidden("back", "/game"), " checked" if sv["autosave"] else "", sv["auto_kept"]))
    out.append("</div>")
    sw = facts["switches"]
    chk = lambda x: '<input type="checkbox" name="%s" value="1"%s>' % (x["stop"], " checked" if x["on"] else "")
    out.append('<h2 id="stops">Stop the clock</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<p>Next week, Next month and the days button stop at the end of the day on which, for %s:</p>%s'
               '<p class="muted">Kept for each airline and saved with the game; a change is saved as soon as you make it. '
               'The status line says why the clock stopped. Your own bankruptcy always stops it. %s'
               # build 60 (Richard, 6 Nov 2026: why don't the computers stop the clock?)
               '<b>Only airlines played by people stop the clock</b>: a computer airline\'s boxes are kept, but they stop '
               'nothing while it plays as a computer.%s</p></form>' % (
                   hidden("do", "stop_on"), hidden("back", "/game"), esc(pname),
                   (" %s plays as a computer now." % esc(pname)) if tg["acting_type"] != "Human" else "",
                   # to-do 250: the policy sentence only where policies are shown
                   ("While your policy routes idle aircraft (Policy page), the first two boxes do not apply: the third one "
                    "does. " if WY.page_shown("policy") else ""),
                   "".join('<div class="row"><label>%s %s</label></div>' % (chk(x), esc(x["label"])) for x in facts["stops"])))
    # build 44 (to-do 88): one beep for each error the game reports (questions and proposals make no sound)
    # build 74 (flow-model phase F2, Richard 10 Nov 2026): Flow mode, in all three ways
    fl = sw["flow"]

    def radio(name, val, label, cur):
        return '<label><input type="radio" name="%s" value="%s"%s> %s</label> ' % (name, val, " checked" if cur == val else "", label)
    out.append('<h2 id="flow">How passengers are settled</h2><form method="post" action="/action" class="card" '
               'onchange="this.submit()">%s%s'
               '<div class="row">Passengers: %s%s</div>'
               '<div class="row">Flow mode settles them once a: %s%s</div>'
               '<div class="row">%s in Flow mode run: %s%s%s</div>%s'
               '<p class="muted">%s</p>%s'
               '</form>' % (hidden("do", "flow_mode"), hidden("back", "/game"),
                            radio("mode", "day", "day by day (discrete time steps)", fl["mode"]),
                            radio("mode", "flow", "by the flow model (Flow mode)", fl["mode"]),
                            radio("period", "week", "week", fl["period"]), radio("period", "month", "month (a little faster, coarser)", fl["period"]),
                            # build 74h (to-do 323): Classic has no policies of its own; there they are the computer airlines'
                            "Policies" if WY.page_shown("policy") else "The computer airlines' policies",
                            radio("policies", "daily", "daily", fl["policies"]), radio("policies", "weekly", "weekly", fl["policies"]),
                            radio("policies", "monthly", "monthly", fl["policies"]),
                            ('<div class="row">Second choices in Flow mode: %s%s</div>' % (
                                radio("second", "off", "off: a traveller who finds no seat is lost, as day by day", "on" if fl["second_choices"] else "off"),
                                radio("second", "on", "on: tries the next best offer with seats, as the flow model's estimates", "on" if fl["second_choices"] else "off"))
                             + '<div class="row">Decisions in Flow mode: %s%s%s</div>' % (
                                radio("decisions", "auto", "the default (in one process; now %s)" % (
                                    "in one process" if fl["decisions"] == "one" else "as the weekly split"), fl.get("decisions_choice", "auto")),
                                radio("decisions", "one", "in one process (each airline sees the others' moves of the day at once)", fl.get("decisions_choice", "auto")),
                                radio("decisions", "split", "as the weekly split (each airline sees the others as they were before)", fl.get("decisions_choice", "auto")))
                             + '<div class="row">Round factor (fitted, used with decisions as the weekly split): '
                               '<input name="factor" size="5" value="%g" onchange="event.stopPropagation()"> '
                               '<button>Set</button> <span class="muted">the share of the flow model\'s second choices within a '
                               'departure round that are kept, fitted to the game\'s own count; 1 keeps them all, 0 none</span></div>'
                               % fl["round_factor"]
                             if WY.shown("game.weekly") else ""),
                            esc(fl["state"] + (" " + fl["last"] if fl["last"] else "")),
                            # to-do 543 (Richard 13 Dec 2026): the long notes behind an [Explanation] button
                            explanation_box("flow_expl", "How passengers are settled", (
               '<p>Day by day (the default): the clock moves one day at a time and every departure sells its seats as it leaves. '
               'By the flow model (Flow mode): the aircraft still fly day by day by the same rules, so departures, block hours, '
               'costs and positions are the same kind of thing as before; the passengers of a whole week (days 1-7, 8-14, 15-21, '
               '22-28, the 29th to the month\'s end) or month are settled at once by the flow model, from the flights that flew, '
               'with the same demand, fares, weekly split, second choices and seat rules: rather than playing the sales out departure '
               'by departure, it finds where the period\'s passenger flows settle (the resting point of a set of differential '
               'equations). Revenue reaches cash at the end of each '
               'period; flying costs are paid on the day. Each departure\'s load is its leg\'s average for the period. %s '
               'running weekly (the 1st, 8th, 15th, 22nd and 29th) or monthly (the 1st) make the game much faster; Rescue still '
               'checks cash every day. Daily policies keep most of the time a month takes. A month plays about three times '
               'faster in Flow mode with weekly policies. Saved with the game; your last choice is used for new games.</p>'
                            ) % ("Policies" if WY.page_shown("policy") else "The computer airlines' policies"))))
    out.append('<h2 id="beep">Sound</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Beep on errors</label> '
               '<button type="button" onclick="window.asBeep && window.asBeep(true)">Test the beep</button></div>'
               '<p class="muted">When the game rejects something you asked for (a save name it cannot use, an order it refuses, '
               '%s) or runs into a problem, it beeps once and shows the message in a red box marked '
               '\u2716 under the menu.%s Browsers play sound only after you '
               'have clicked on the page; if yours blocks it, the box says so.</p></form>' % (
                   hidden("do", "beep"), hidden("back", "/game"), " checked" if sw["beep"] else "",
                   "a policy text with a mistake" if WY.page_shown("policy") else "a route it cannot make",
                   " Questions and proposals from your policy make no sound." if WY.page_shown("policy") else ""))
    # build 72: the switches below are the Analytical Tool's
    analytical = WY.shown("game.weekly")
    # build 50 (to-do 108): the weekly split by airline; off in new games since the C++ engine (to-do 452)
    if analytical:
        out.append('<h2 id="weekly">Weekly split</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Split the work by airline, a week at a time '
               '(faster on a computer with several processor cores)</label></div>'
               '<p class="muted">On: at the start of each week (days 1-7, 8-14, 15-21, 22-28, and the 29th to the '
               'end of the month) the game works out each airline\'s share of the travellers on every city pair from all the '
               'airlines\' fares and flights. Then each airline plays the week in a process of its own. Travellers turned away by '
               'a full flight go to the other airlines the next week, and a fare cut or new flights win travellers from other '
               'airlines from the next week. Auctions, bankruptcy checks, the Debug checks and the clock\'s stops act at the end of '
               'the week. The result is the same on any computer, but it is a slightly different game: an airline does not see the '
               'other airlines\' moves of the same week. Off (new games): every airline together, one day at a time in one process, '
               'as the C++ engine plays. Games saved before the engine came in keep the split on. %s Saved with the game.</p></form>' % (
                   hidden("do", "weekly"), hidden("back", "/game"), " checked" if sw["weekly"] else "", esc(sw["weekly_state"])))
    # build 53 (to-do 4, Richard): depreciation and income tax, on for new games, off in games saved before build 53
    if analytical:
        out.append('<h2 id="taxes">Taxes and depreciation</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Aircraft depreciate, and income tax is paid each quarter</label></div>'
               '<p class="muted">On (new games): each aircraft loses what was paid for it in equal monthly parts over its useful life '
               '(DC-3 30 years; the other propeller types 20; jets 25), and its sale value follows the same life. Every month the '
               'game works out income tax on the month\'s profit less depreciation, less landing rights and slots bought, less refits, '
               'plus the gain on aircraft sold; a loss is carried forward against later profits. The rate is the US corporate top rate '
               'of the year (%s this year). The tax is owed at once and paid on the 15th of January, April, July and October. Off: no '
               'depreciation or tax, every type\'s life 30 years, as up to build 52 (games saved before build 53 load with it off). '
               'Saved with the game.</p></form>' % (hidden("do", "taxes"), hidden("back", "/game"), " checked" if sw["taxes"] else "",
                                                     esc(U.fmt_pct(sw["tax_rate"]))))
    # build 89 (to-do 472, 473; Richard 27 Nov 2026): used aircraft and closing stopped airlines, on for new games; in every
    # way for the Game Admin, so a game saved before build 89 can turn them on
    if analytical or WY.admin_on():
        out.append('<h2 id="used">Used aircraft and stopped airlines</h2>'
                   '<form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
                   '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Used aircraft: the bank offers the aircraft '
                   'airlines sell</label></div><p class="muted">On (new games): an aircraft an airline sells (by hand, by its policy, '
                   'or seized when it goes bankrupt) is offered on the Fleet page for %d months at the price the bank paid, with its '
                   'age and cabin layout; a policy buys one when it cannot pay for any new type, or has no aircraft. Off: a sold '
                   'aircraft leaves the game (games saved before build 89 load with it off). Saved with the game.</p></form>'
                   '<form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
                   '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Close stopped airlines</label></div>'
                   '<p class="muted">On (new games): on the 1st, a computer airline that has had no aircraft for %d months, has none '
                   'on order, and whose net worth has not grown over those months is closed: its owners take its cash and its '
                   'landing slots go to auction. A player in that state is told once a year instead. Off: such an airline stays '
                   '(games saved before build 89 load with it off). Saved with the game.</p></form>' % (
                       hidden("do", "used_on"), hidden("back", "/game"), " checked" if sw["used"] else "", sw["used_months"],
                       hidden("do", "close_idle"), hidden("back", "/game"), " checked" if sw["close_idle"] else "",
                       sw["close_idle_months"]))
    # build 56 (to-do 55c, Richard): connecting passengers in route estimates, on for new games
    if analytical:
        out.append('<h2 id="connest">Connecting passengers in route estimates</h2><form method="post" action="/action" class="card" '
               'onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Route estimates count passengers changing plane</label></div>'
               '<p class="muted">On (new games): the Route outlook, Try a route, Routes considered and the policy\'s projections '
               'count the passengers a route would carry to or from a change of plane onto the airline\'s other routes, in seats '
               'both flights would otherwise fly empty, at the airline\'s connecting fares. Off: only passengers who stay on board, '
               'as up to build 55 (games saved before build 56 load with it off). %s Saved with the game.</p></form>' % (
                   hidden("do", "connest"), hidden("back", "/game"), " checked" if sw["connest"] else "",
                   "" if sw["change_planes"] else "Changing plane is off in this game's settings, so there is nothing to count."))
    if analytical:
        out.append('<h2 id="debug">Debug</h2><form method="post" action="/action" class="card" onchange="this.submit()">%s%s'
               '<div class="row"><label><input type="checkbox" name="on" value="1"%s> Check the game at the end of every day (with the weekly split on, of every week)</label></div>'
               '<p class="muted">For hunting a problem; leave it off in normal play. The checks: cash reconciles with the month\'s '
               'statement, no aircraft carries more than its seats, no negative loads or prices, whole numbers stay whole, and every '
               'airline, airport, route and aircraft referred to exists. On the first day a check fails, the game is saved as '
               'Debug_YYYY_MM_DD, the details go to the log (DEBUG lines on the Log page) and the clock stops. Saved with the game.</p></form>' % (
                   hidden("do", "debug"), hidden("back", "/game"), " checked" if sw["debug"] else ""))
    if WY.shown("game.fleet_limits"):
        out.append(fleet_limits_html(f))
    ts, src = (f["seeds"]["test_seed"]["seed"], f["seeds"]["test_seed"]["from"]) if f["seeds"]["test_seed"] else (None, "")
    # build 74t (to-do 375, naive bots J2, K2 and two more: before day one this table showed the game set up now, real
    # world and a new seed after each Players edit, while the Start form said shuffled worldwide, and was read as the choice
    # being ignored)
    unstarted = SIM.game_loaded_q() and not SIM.started_q()
    out.append("<h2 id=\"thisgame\">This game%s</h2>" % (" (set up now, not started)" if unstarted else "") + (
        '<p class="muted">This is the game set up now, from the Players table and the aircraft types. The choices in <a '
        'href="#new">Start a new game</a> (home base, world, seeds, start and end) apply only when you press its Start '
        'button, which deals a new game with them.</p>' if unstarted else "") + kv_table({
                                                # build 72: Global, as above the Territory column ("Classic" is a way to play)
                                                "Game type": "Regional" if tg["game_type"] == "Regional" else "Global",
                                                "Way to play": WY.label(),
                                                "Home base": airport_text(tg["home"]), "Start": day(tg["start"]),
                                                "End": day(tg["end"]),
                                                # to-do 263 (Richard 13 Nov 2026): a save without a seed says so, not 0
                                                "Seed": ("%d (%s)" % (tg["seed"], SIM.SEED_CHOICES.get(tg["seed_choice"], "specified"))
                                                         if tg["seed"] is not None else "none: this save does not record one"),
                                                "World seed": ("none: this save does not record one" if tg["world_seed"] == "none" else
                                                               "%d" % tg["world_seed"]) if tg["world_seed"] is not None else "real world",
                                                "World": tg["world"],
                                                "Aircraft types": ("the classic twelve" if set(tg["aircraft_types"]) == set(D.CLASSIC_TYPES) else
                                                                   "the classic twelve and the DC-9-10" if set(tg["aircraft_types"]) == set(D.DEFAULT_TYPES)
                                                                   else ", ".join(tg["aircraft_types"])),
                                                "Acting as": pname,
                                                "Program build": tg["build"], "Program folder": tg["folder"]}))
    if ts:
        out.append('<p class="warnline">&#9888; Test seed %d (from %s): every new game takes it, in every way to play.</p>' % (ts, esc(src)))
    if WY.shown("game.replay") and tg["seed"] is not None:
        # build 72: the same seed, world and starting position, with the Players table as it is now
        out.append('<form method="post" action="/action" class="row">%s%s<button title="starts a new game with this game\'s seed, '
                   'world seed, start and starting position, and the players in the table above; the game in progress is '
                   'replaced (save it first to keep it)" onclick="return confirm(\'Start this game again from its first day? The '
                   'game in progress is replaced.\')">Play this seed again</button> <span class="muted">seed %d%s, from %s</span></form>' % (
                       hidden("do", "replay_seed"), hidden("back", "/game"), tg["seed"],
                       (", world seed %d" % tg["world_seed"]) if isinstance(tg["world_seed"], int) else "",
                       esc(day(tg["start"]))))
    out.append('<p class="muted">Config: data/config.json (docs/CONFIG.md explains every key). Rules: docs/DESIGN.md.</p>')
    # build 34 (to-do 25): Export to Claude; build 37 (to-do 63): no thread link (it only opened a tab), instructions instead
    out.append('<h2 id="claude">Ask Claude about this game</h2>'
               '<form method="post" action="/action" class="card" id="claudeform">%s%s'
               '<div class="row"><textarea name="question" rows="3" cols="80" placeholder="Your question or comments for Claude">%s</textarea></div>'
               '<div class="row"><button title="writes a summary of the game with your question into the exports folder and copies '
               'the question">Export to Claude</button></div>'
               '<p class="muted">Writes a summary of the game with your question into the <code>exports</code> folder inside the game folder, '
               'shows the folder in your file manager and copies your question. Then, in the Claude app or in claude.ai in a browser: '
               'open your project and the thread for your game (or start a new message), drag the file from the exports folder into '
               'the message box, paste the question (Ctrl+V) and send.</p></form>'
               """<script>(function(){var f=document.getElementById('claudeform'); if(!f) return; f.addEventListener('submit',function(){
var q=f.querySelector('textarea[name=question]').value;
try { if (navigator.clipboard) navigator.clipboard.writeText(q); } catch (e) {}});
// build 39 (38.4): keep the question as it is typed, so moving to another page does not lose it
var t=f.querySelector('textarea[name=question]'), timer=null, sent=t.value;
var keep=function(){ if (t.value===sent) return; sent=t.value;
  var b=new URLSearchParams({'do':'keep_question','question':t.value});
  try { fetch('/action',{method:'POST',body:b,keepalive:true}); } catch (e) {} };
t.addEventListener('input',function(){ clearTimeout(timer); timer=setTimeout(keep,500); });
t.addEventListener('change',keep);
window.addEventListener('pagehide',function(){ clearTimeout(timer); if (t.value===sent) return; sent=t.value;
  try { navigator.sendBeacon('/action', new URLSearchParams({'do':'keep_question','question':t.value})); } catch (e) {} });
})();</script>""" % (
                   hidden("do", "export_claude"), hidden("back", "here"), esc(facts["claude_question"])))
    # to-do 276 (13 Nov 2026, naive-bot tests): once the game in progress has begun, Start new game asks first, as selling an
    # aircraft does (a bot lost its game on day 2 with no question)
    # build 37 (to-do 63/64): Start new game takes the Players table as shown, and clears the question for Claude: at once when
    # it was exported (or is empty), otherwise only after asking; a second question lets the user keep the old game
    out.append("""<script>(function(){var g=document.getElementById('ngform'); if(!g) return;
var exported=%s, started=%s;
g.addEventListener('submit',function(e){
  if (started && !g.stopAsked && !confirm("Start a new game? The game in progress is replaced; save it first (Save and load, below) if you want to come back to it.")) { e.preventDefault(); return; }
  g.querySelectorAll('input.ngx').forEach(function(x){ x.remove(); });
  var add=function(n,v){var i=document.createElement('input'); i.type='hidden'; i.className='ngx'; i.name=n; i.value=v; g.appendChild(i);};
  document.querySelectorAll('[form="pf_all"]').forEach(function(x){ if (x.name) add(x.name, x.value); });
  var t=document.querySelector('#claudeform textarea[name=question]'), q=t ? t.value : '';
  var norm=function(x){return (x||'').replace(/\\r\\n/g,'\\n').trim();};
  if (!norm(q) || norm(q)===norm(exported)) { add('question_action','clear'); return; }
  if (confirm("Clear your question for Claude? It hasn't been exported.")) { add('question_action','clear'); return; }
  if (confirm("Start the new game anyway? Your question stays.")) { add('question_action','keep'); add('question', q); return; }
  e.preventDefault();
});})();</script>""" % (json.dumps(facts["claude_exported"]).replace("</", "<\\/"), "false" if facts["not_started"] else "true"))
    out.append(NGFORM_KEEP)
    return layout("game", "Game", "".join(out))


# to-do 357 (naive-bot X, 14 Nov 2026): a switch on the Game page (Route advice, Weekly split, Stop the clock, ...) is a form
# of its own that is sent as soon as it is ticked, and the page comes back fresh (to-do 235), so choices typed into the
# Start a new game form and not yet used (World, Home base, Last year, ...) were lost. The boxes that differ from what the
# page drew are kept in the browser tab (sessionStorage) when a switch is ticked, and put back when the page returns.
NGFORM_KEEP = """<script>(function(){var g=document.getElementById('ngform'); if(!g) return; var K='ngdraft';
function key(e){return e.name+'|'+((e.type==='radio'||e.type==='checkbox')?e.value:'');}
function skip(e){return !e.name||e.type==='hidden'||e.type==='submit'||e.type==='button'||e.type==='file';}
function vals(){var o={}; g.querySelectorAll('input,select,textarea').forEach(function(e){ if(skip(e)) return;
  if(e.type==='checkbox'||e.type==='radio'){ if(e.checked!==e.defaultChecked) o[key(e)]=e.checked; }
  else if(e.tagName==='SELECT'){ var d=[].filter.call(e.options,function(x){return x.defaultSelected;});
    var dv=d.length?d[0].value:(e.options.length?e.options[0].value:''); if(e.value!==dv) o[key(e)]=e.value; }
  else if(e.value!==e.defaultValue) o[key(e)]=e.value; }); return o;}
document.addEventListener('change',function(ev){var f=ev.target&&ev.target.form;
  if(!f||f===g||!/submit/.test(f.getAttribute('onchange')||'')) return;
  try{var v=vals(); if(Object.keys(v).length) sessionStorage.setItem(K,JSON.stringify(v)); else sessionStorage.removeItem(K);}catch(x){}},true);
function restore(){var v; try{v=JSON.parse(sessionStorage.getItem(K)||'null'); sessionStorage.removeItem(K);}catch(x){return;}
  if(!v) return; var n=0;
  g.querySelectorAll('input,select,textarea').forEach(function(e){ if(skip(e)||!(key(e) in v)) return;
    if(e.type==='checkbox'||e.type==='radio') e.checked=v[key(e)]; else e.value=v[key(e)]; n++;
    e.dispatchEvent(new Event('change',{bubbles:true})); });
  if(n){var p=document.createElement('p'); p.className='muted'; p.id='ngkept';
    p.textContent='Your choices for the new game that were not used yet are kept ('+n+(n>1?' boxes':' box')+').';
    g.insertBefore(p,g.firstChild);}}
window.addEventListener('load',function(){setTimeout(restore,0);});})();</script>"""


def analysis_switch(f=None):
    """build 47 (to-do 110): the analysis record's switch, with what it costs in this game so far"""
    if f is None:
        from ..pages.game import setup_facts
        f = setup_facts()
    ar = f["analysis_record"]
    rec = {"On": ar["on"]}
    n = ar["months"]
    if n:
        kb = ar["kb"]
        cost = "%d month%s recorded (from %s): about %s KB of the saved game (%s KB per month) and %.2f s of play (%.3f s per month)" % (
            n, "" if n == 1 else "s", month(ar["first_month"]), "{:,.0f}".format(kb), "{:,.0f}".format(kb / n),
            ar["seconds"], ar["seconds"] / n)
    elif not ar.get("started", True):
        cost = "not started yet: the game has not begun (each month is written down when it ends)"     # to-do 263 (Richard)
    else:
        cost = "nothing recorded yet (each month is written down when it ends)"
    return ('<form method="post" action="/action" class="card row" id="analysis">%s%s<span><b>Analysis record</b> (for the <a href="/compare">'
            'Compare page</a>):</span> %s %s <span class="muted">%s. It changes nothing in play. Your choice is kept for new games too.</span></form>' % (
                hidden("do", "analysis"), hidden("back", "here"), "<b>ON</b>" if rec["On"] else "<b>OFF</b>",
                '<button name="on" value="%d">Turn it %s</button>' % (0 if rec["On"] else 1, "off" if rec["On"] else "on"), esc(cost)))
