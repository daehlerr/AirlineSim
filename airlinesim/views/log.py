"""to-do 239 part 2: the Log page, drawn from its facts (pages/log.py). Build 75g (Richard 15 Nov 2026): the lines shown,
the kind of line and words to look for; and the Game Admin's Actions taken, every airline's decision log"""
from ..pages.log import data_log
from .. import util as U
from ..web import (button, esc, layout, select, table)


def _why(e):
    if e.get("gone"):
        return '<p class="muted" id="why">Decision %s is no longer kept (the last %d of each airline are).</p>' % (esc(e["id"]), e["kept"])
    return ('<div class="card" id="why"><h3>Why? (decision %s, %s, %s)</h3><p><b>%s</b> (%s): %s</p><p>Result: %s</p>%s%s</div>' % (
        esc(e["id"]), esc(U.date_string(e["date"])), esc(e["airline"]["name"]), esc(e["order_title"]), esc(e["mode"]),
        esc(e["action"]), esc(e["result"]), ("<p>Reason: %s</p>" % esc(e["reason"])) if e["reason"] else "",
        ("<p>Runners-up:</p><ul>%s</ul>" % "".join("<li>%s</li>" % esc(r) for r in e["runners_up"])) if e["runners_up"] else ""))


def page_log(q):
    facts, _ = data_log(q)
    out = []
    admin = facts["game_admin"]
    if facts.get("why"):
        out.append(_why(facts["why"]))
    a = facts.get("actions_taken")
    keep = ""
    if a is not None:
        keep = ('<input type="hidden" name="airline" value="%s"><input type="hidden" name="by" value="%s">' % (
            esc(a["airline"]), esc(a["by"])))
    lines_form = ('<form method="get" action="/log" class="row">%sShow the last %s lines, %s, holding %s <button>Show</button> '
                  '<span class="muted">%d matching line%s in the log file</span></form>' % (
                      keep, select("lines", [(x, x) for x in facts["line_choices"]], facts["lines_shown"], 'onchange="this.form.submit()"'),
                      select("kind", [("", "every kind")] + [(k, "%s (%s)" % (k, v)) for k, v in facts["kinds"].items()], facts["kind"],
                             'onchange="this.form.submit()"'),
                      '<input name="find" value="%s" size="18" placeholder="any words" title="only the lines holding these words '
                      '(an airline\'s name, an airport code, a button)">' % esc(facts["find"]),
                      facts["matching"], "" if facts["matching"] == 1 else "s"))
    if a is not None:
        opts = [("all", "every airline")] + [(p, U.player_name(p)) for p in U.player_ids()]
        rows = [{"Id": e["id"], "Date": e["date"], "Airline": e["airline"]["name"], "Kind": e["airline_kind"],
                 "Order": e["order_title"], "Mode": e["mode"], "Subject": e["subject"], "Action": e["action"],
                 "Result": e["result"], "Reason": e["reason"]} for e in a["entries"]]
        out.append('<h2 id="actions">Actions taken (latest first)</h2><p class="muted">Game Admin: what each airline did and why, from its '
                   'decision log. A human airline\'s actions are its button presses that change the game (order <b>By hand</b>); a computer '
                   'airline\'s are its policy\'s actions and proposals, and any <b>Intervention</b> made while acting as it. The last %d of '
                   'each airline are kept and saved with the game. The log file below has every button press and game event.</p>'
                   '<form method="get" action="/log#actions" class="row">'
                   '<input type="hidden" name="lines" value="%s"><input type="hidden" name="kind" value="%s"><input type="hidden" name="find" value="%s">'
                   'Airline %s %s <button>Show</button></form>' % (
                       a["kept_per_airline"], esc(facts["lines_shown"]), esc(facts["kind"]), esc(facts["find"]),
                       select("airline", opts, a["airline"], 'onchange="this.form.submit()"'),
                       select("by", [("", "all actions"), ("hand", "by hand only"), ("policy", "by policy only")], a["by"],
                              'onchange="this.form.submit()"'))
                   + table(rows, filters=True, paged=True)
                   + ('<p class="muted">%d older actions are not listed; choose one airline to see its own.</p>' % a["more"] if a["more"] else ""))
        out.append('<h2 id="file">Log file</h2>')
    elif admin:
        out.append('<p class="muted">Actions taken are listed here once a game is loaded.</p>')
    out.append('<div class="row">Log file: <code>%s</code> %s</div>' % (esc(facts["file"]), button("clear_log", "Clear log", "/log")))
    out.append(lines_form)
    out.append('<p class="muted">Latest entries last. GAME = game events, PANEL/RESULT = your button presses, PROBLEM = errors, '
               'CLOCK = timing, DEBUG = Debug check reports.%s</p>' % (
                   "" if admin else " The Game Admin (Utilities, Game Admin) sees every airline's actions taken here as well."))
    out.append('<pre style="white-space:pre-wrap;font-size:12px">%s</pre>' % esc("\n".join(facts["lines"])))
    return layout("log", "Log", "".join(out))
