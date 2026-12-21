"""to-do 239 part 2: the Settings page, drawn from its facts (pages/settings.py)"""
from ..pages.settings import data_settings
from ..web import (button, esc, hidden, layout)


def page_settings(q):
    """build 57 (to-dos 48 and 149, Richard): every setting of the game's configuration with its explanation from
    docs/CONFIG.md, for the game in progress and for new games; the Game Admin changes them"""
    from .. import settings as SET
    facts, _ = data_settings(q)
    adm = facts["may_change"]

    def txt(v):
        return v if isinstance(v, str) else SET.show(v)

    def box(name, v, mark=""):
        t = txt(v)
        return '<input name="%s" value="%s" size="%d" form="setform" aria-label="%s"%s>' % (
            esc(name), esc(t), min(60, max(6, len(t) + 2)), esc(name[2:]), ' class="changed"' if mark else "")

    out = ['<h2>Settings</h2>',
           '<p class="muted">Every setting of the game: the game in progress keeps its own copy (saved with it), and new games '
           'start from <code>data/config.json</code> with the changes made here for new games. Settings marked <i>fixed at the '
           'start</i> belong to a game\'s start and change for new games only; a few have their own box on the Game page, which '
           'sets them. Explanations come from the Configuration document (docs/CONFIG.md). A setting that differs from '
           'data/config.json is marked &#10033;.</p>']
    if adm:
        out.append('<form method="post" action="/action" id="setform" class="card">%s<div class="row">'
                   '<button name="do" value="settings_game" title="changes the game in progress (noted in every airline\'s '
                   'messages)">Save changes to this game</button> '
                   '<button name="do" value="settings_next" title="kept for every new game (saves/ui_settings.json); '
                   'data/config.json is not changed">Save changes for new games</button></div></form>' % hidden("back", "/settings"))
        out.append('<div class="row">%s %s</div>' % (
            button("settings_reset_game", "Reset this game to defaults", "/settings",
                   confirm="Give the game in progress data/config.json's value of every setting it may change?"),
            button("settings_reset_next", "Reset new games to defaults", "/settings",
                   confirm="Forget the changes for new games (new games start from data/config.json again)?")))
    else:
        out.append('<div class="alert">Only the Game Admin changes settings: choose <b>Game Admin</b> in the Utilities menu '
                   '(or under Acting as) to change them.</div>')
    eng = facts["engine"]
    out.append('<div class="card"><b>Engine: %s.</b> %s%s <span class="muted">Both engines play the same game; the C++ engine '
               'is faster. The choice is kept between runs and is not part of a save.</span></div>' % (
                   esc(eng["plays"]), esc(eng["words"]),
                   (" " + (button("engine_set", "Play in Python", "/settings", hidden("v", "python")) if eng["wanted"] else
                           button("engine_set", "Play with the C++ engine", "/settings", hidden("v", "cpp")))
                    + (button("engine_set", "Try the C++ engine again", "/settings", hidden("v", "cpp"))
                       if eng["wanted"] and eng["plays"] == "Python" else "")) if adm else ""))
    # to-do 452: the C++ engine's cores, with a timing of one core against all cores on this computer
    if eng["plays"] == "C++":
        co = facts["engine_cores"]
        cmp_ = co.get("compared")
        out.append('<div class="card" id="cores"><b>Engine cores: %s.</b> %s%s <span class="muted">The game is the same on any number of '
                   'cores; only the time differs, and by how much depends on the computer and the size of the game. The '
                   'choice is kept between runs and is not part of a save.</span>%s</div>' % (
                       "all" if co["choice"] == "all" else "one", esc(co["words"]),
                       (" " + ((button("engine_cores", "Use one core", "/settings", hidden("v", "one")) if co["choice"] == "all" else
                                button("engine_cores", "Use all cores", "/settings", hidden("v", "all"))) if not co["fixed"] else "")
                        + (button("engine_compare", "Compare one core with all cores", "/settings",
                                  confirm="Play the next 30 days twice in a copy to time one core against all cores? "
                                          "The game in progress is not touched; a large game takes a while.")
                           if co["can_compare"] else "")) if adm else "",
                       ('<div class="row"><b>Last comparison.</b> %s</div>' % esc(cmp_["words"])) if cmp_ else ""))
    out.append(fuel_section(facts["fuel"], adm))
    out.append(labor_section(facts["labor"], adm))
    out.append(rates_section(facts["rates"], adm))
    out.append('<div class="row">Find a setting <input id="setfind" data-main placeholder="name or words of its explanation" '
               'size="40"> <span id="setcount" class="muted"></span></div>')
    rows = ['<table class="settings" id="settable"><tr><th>Setting</th><th>This game</th><th>New games</th><th>What it does</th></tr>']
    group = None
    for x in facts["settings"]:
        k, top = x["setting"], x["group"]
        if top != group:
            group = top
            gx = facts["groups"].get(top, "")
            rows.append('<tr class="grp"><td colspan="4">%s%s</td></tr>' % (
                esc(top), (' <span class="muted" style="font-weight:normal">%s</span>' % esc(gx)) if gx else ""))
        own, fixed = x["explanation"] or "", x["fixed_at_start"]
        if not x["in_this_game"]:
            g = '<span class="muted">not in this game (saved by an older build)</span>'
        else:
            diff = x["differs_from_config"]
            mark = "&#10033; " if diff else ""
            if fixed or not adm:
                g = '%s<code>%s</code>%s' % (mark, esc(txt(x["this_game"])), ' <span class="muted">fixed at the start</span>' if fixed else "")
            else:
                g = mark + box("g:" + k, x["this_game"], diff)
        if not x["in_config_json"]:
            n = '<span class="muted">not in data/config.json</span>'
        elif x["game_page_box"]:
            n = '<span class="muted">Game page: %s</span>' % esc(x["game_page_box"])
        else:
            v = x["new_games"]
            mark = ("&#10033; " if x["changed_for_new_games"] else "")
            n = mark + (box("n:" + k, v, x["changed_for_new_games"]) if adm else "<code>%s</code>" % esc(txt(v)))
            if x["changed_for_new_games"]:
                n += ' <span class="muted">data/config.json: %s</span>' % esc(txt(x["config_json"]))
        rows.append('<tr data-find="%s"><td><code>%s</code></td><td>%s</td><td>%s</td><td class="expl">%s</td></tr>' % (
            esc((k + " " + own).lower()), esc(k), g, n, esc(own) if own else '<span class="muted">see the group above</span>'))
    rows.append('</table>')
    out.append("".join(rows))
    out.append("""<script>(function(){var f=document.getElementById('setfind'), t=document.getElementById('settable'),
c=document.getElementById('setcount'); if(!f||!t) return;
function run(){ var w=f.value.trim().toLowerCase(), n=0;
  [].forEach.call(t.querySelectorAll('tr[data-find]'),function(r){ var on=!w||r.getAttribute('data-find').indexOf(w)>=0;
    r.style.display=on?'':'none'; if(on) n++; });
  [].forEach.call(t.querySelectorAll('tr.grp'),function(r){ r.style.display=w?'none':''; });
  c.textContent=w?(n+' setting'+(n==1?'':'s')+' found'):''; }
f.addEventListener('input',run);})();</script>""")
    return layout("settings", "Settings", "".join(out))


def fuel_section(fu, adm):
    """build 79 (to-dos 458 and 459, Richard): the historical fuel prices, where they come from, and (Game Admin) the
    links, a check of each and a button that brings the prices up to date from them"""
    if fu["first_year"]:
        now = ""
        if fu["price_now"]:
            now = "; this year %s per gallon" % (("%.0f cents" % (100 * fu["price_now"])) if fu["price_now"] < 1
                                                 else "$%.2f" % fu["price_now"])
        head = "%d to %d%s" % (fu["first_year"], fu["last_year"], now)
    else:
        head = "no table (data/fuel_price.json is missing)"
    head += "" if fu["followed"] else "; not followed (Economy.FuelPrices is cpi)"
    note = ('Fuel, a part of every type\'s hourly cost, follows its price in history year by year (data/fuel_price.json), '
            'and every airline is told each new year what fuel costs. The prices come from three yearly tables of the US '
            'Energy Information Administration. <i>Check links</i> tries each address; <i>Update fuel prices</i> reads all '
            'three and writes a new table (the old one is kept as fuel_price.previous.json); nothing is written unless all '
            'three can be read. When a link stops working, find the table on eia.gov and put its new address here. How It '
            'Works, section 20, says how to do it by hand.')
    back = "/settings#fueldata"
    return data_section(hidden("do", "fuel_link"), button("fuel_check", "Check links", back),
        button("fuel_update", "Update fuel prices", back, confirm="Read the three tables and write a new data/fuel_price.json? "
        "The old one is kept."), "fueldata", "fuel prices", head, note, fu, adm)


def labor_section(la, adm):
    """build 80 (to-do 460, Richard): the airlines' pay by year, where it comes from, and (Game Admin) the links, a
    check of each and a button that brings it up to date"""
    head = ("%d to %d" % (la["first_year"], la["last_year"]) if la["first_year"] else
            "no table (data/labor_cost.json is missing)") + (
        "" if la["followed"] else "; not followed (Economy.LaborCosts is cpi)")
    note = ('Crew and maintenance, the rest of every type\'s hourly cost, follow the airlines\' pay in history: %.0f%% of '
            'it moves with the wages and salaries per full-time employee of US air transportation (data/labor_cost.json), '
            'the rest (parts and materials) with the consumer price index. The pay comes from three yearly series of the '
            'US Bureau of Economic Analysis, read from FRED (Federal Reserve Bank of St. Louis). <i>Check links</i> tries '
            'each address; <i>Update airline pay</i> reads all three and writes a new table (the old one is kept as '
            'labor_cost.previous.json). When a link stops working, find the series on fred.stlouisfed.org and put its '
            'download address here. How It Works, section 20, says how to do it by hand.' % (100 * la["share"]))
    back = "/settings#labordata"
    return data_section(hidden("do", "labor_link"), button("labor_check", "Check links", back), 
        button("labor_update", "Update airline pay", back, confirm="Read the three series and write a new data/labor_cost.json? "
        "The old one is kept."), "labordata", "airline pay", head, note, la, adm)


def rates_section(ra, adm):
    """federation stage F1: the interest rates by year, where they come from, and (Game Admin) the links, a check of
    each and a button that brings them up to date"""
    have = [x for x in ra["series"] if x["first_year"]]
    head = ("%d series, %d to %d" % (len(have), min(x["first_year"] for x in have), max(x["last_year"] for x in have))
            if have else "no table (data/interest_rates.json is missing)")
    now = "; ".join("%s %s" % (x["what"], ("%.2f%%" % x["now"]) if x["now"] is not None else "not calculated")
                    for x in ra["series"] if x["now_words"])
    note = ('Interest rates of the United States by year (data/interest_rates.json), each the average of the figures '
            'published for the year. The federation uses them for one thing only so far: an airline values a deal at the Baa '
            'corporate bond yield of the year (the Deals page). No interest is charged or paid. The five series are read '
            'from FRED (Federal Reserve Bank of St. Louis). <i>Check links</i> tries each address; <i>Update interest '
            'rates</i> reads all five and writes a new table (the old one is kept as interest_rates.previous.json). When a '
            'link stops working, find the series on fred.stlouisfed.org and put its download address here. How It Works, '
            'section 21.5, says how to do it by hand.%s' % ((" This game year: " + esc(now) + ".") if now else ""))
    back = "/settings#ratesdata"
    return data_section(hidden("do", "rates_link"), button("rates_check", "Check links", back),
        button("rates_update", "Update interest rates", back, confirm="Read the five series and write a new "
        "data/interest_rates.json? The old one is kept."), "ratesdata", "interest rates", head, note, ra, adm)


def data_section(link_do, check_button, update_button, anchor, title, head, note, fx, adm):
    """one data set's section: its sources, the last check of each, and for the Game Admin a box for each link (posting
    link_do), Check links and the update button"""
    out = ['<details class="card" id="%s"><summary><b>Historical data: %s</b> <span class="muted">%s</span></summary>' % (
        anchor, esc(title), esc(head)), '<p class="muted">%s</p>' % note,
        '<table><tr><th>Source</th><th>Address</th><th>Last check</th></tr>']
    back = "/settings#" + anchor
    for x in fx["links"]:
        c = x["checked"]
        if not c:
            chk = '<span class="muted">not checked yet</span>'
        elif c.get("ok"):
            chk = "&#10003; works: %d years, %s to %s <span class=\"muted\">(%s)</span>" % (
                c["years"], c["first"], c["last"], esc(c.get("when", "")))
        else:
            chk = "&#10007; does not work: %s <span class=\"muted\">(%s)</span>" % (esc(c.get("why", "")), esc(c.get("when", "")))
        if adm:
            addr = ('<form method="post" action="/action" class="inline">%s%s%s<input name="url" value="%s" size="60" '
                    'aria-label="address of %s"> <button title="keeps this address for the source; empty: the original">'
                    'Save link</button></form>%s' % (
                        link_do, hidden("back", back), hidden("name", x["name"]),
                        esc(x["url"]), esc(x["name"]), "" if x["url"] == x["original"] else
                        ' <span class="muted">(changed; the original: %s)</span>' % esc(x["original"])))
        else:
            addr = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(x["url"]), esc(x["url"]))
        out.append('<tr><td>%s<br><code>%s</code></td><td>%s</td><td>%s</td></tr>' % (esc(x["what"]), esc(x["name"]), addr, chk))
    out.append('</table>')
    if adm:
        out.append('<div class="row">%s %s</div>' % (check_button, update_button))
    else:
        out.append('<div class="muted">The Game Admin checks the links and updates the data.</div>')
    out.append('</details>')
    return "".join(out)
