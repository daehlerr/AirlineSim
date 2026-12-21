"""The Mail page (federation stage F0), drawn from its facts (pages/mail.py)"""
import json

from ..pages.mail import data_mail
from .. import util as U
from ..web import (esc, hidden, layout, select, table)
from .common import day


def _body(b):
    """a message's body, field by field; a field not calculated says so in words"""
    parts = []
    for k, v in b.items():
        if k == "NotCalculated":
            continue
        if v is None:
            text = "not calculated"
        elif k == "Day" and isinstance(v, int):
            text = U.date_string(U.civil_from_days(v))
        elif k == "Month" and isinstance(v, list) and len(v) == 2:
            text = U.date_string(v)
        elif isinstance(v, dict) and len(v) > 6:
            text = "%d entries, such as %s" % (len(v), ", ".join("%s %s" % (a, json.dumps(c)) for a, c in list(v.items())[:3]))
        elif isinstance(v, float):
            text = "{:,.2f}".format(v)
        elif isinstance(v, str):
            text = v
        else:
            text = json.dumps(v)
        parts.append("<b>%s</b> %s" % (esc(k), esc(text)))
    for t in b.get("NotCalculated") or []:
        parts.append('<span class="muted">not calculated: %s</span>' % esc(t))
    return "; ".join(parts)


def page_mail(q):
    facts, _ = data_mail(q)
    out = ['<h2>Mail</h2><p class="muted">The federation\'s Post Office. Every federate (each airline, the world and market, the '
           'airports, and the bank) has one box; a message is addressed to one box or published under a topic. The Post '
           'Office publishes what the game does already, so no result changes with it on or off; and it carries the offers and '
           'answers of deals between airlines (the Deals page), which change a game only when a deal is made.</p>']
    out.append('<form method="post" action="/action" class="card" onchange="this.submit()">%s%s<label><input type="checkbox" name="on" '
               'value="1"%s> Post Office on</label> <span class="muted">each month\'s accounts and notices are published and the books '
               'are checked; each year the calendar, the airports\' fee table, and the bank\'s terms. Switched on in the middle of a '
               'game, it publishes the game\'s whole past from its records.</span></form>' % (
                   hidden("do", "mail_on"), hidden("back", "/mail"), " checked" if facts["on"] else ""))
    s = facts["seams"]
    out.append('<p><b>Behind the airport seam:</b> %s.<br><b>Behind the bank seam:</b> %s.</p>' % (esc(s["airports_words"]), esc(s["bank_words"])))
    if not facts["game_loaded"]:
        out.append('<p class="muted">Boxes and messages are listed here once a game is loaded.</p>')
    else:
        sm = facts["summary"]
        out.append('<p>%d message%s delivered, %d waiting for the day they take effect; books checked for %d month%s, %s.</p>' % (
            sm["messages"], "" if sm["messages"] == 1 else "s", sm["waiting"], sm["months_checked"],
            "" if sm["months_checked"] == 1 else "s",
            "all balanced" if not sm["months_unbalanced"] else "%d not balanced (listed below)" % sm["months_unbalanced"]))
        out.append('<h3 id="boxes">Federates and their boxes</h3>' + table(
            [{"Federate": f["id"], "Name": f["name"], "Kind": f["kind"], "In its box": f["in_box"], "Sent": f["sent"],
              "Subscribed to": ", ".join(f["subscribed_to"])} for f in facts["federates"]]))
        if facts["box"] is None:
            out.append('<p class="muted">You are not acting as an airline, so there is no box of yours to show.</p>')
        else:
            keep = hidden("shown", facts["shown"]) + hidden("kind", facts["kind"])
            if facts["game_admin"]:
                opts = [("log", "the log: every message, in delivery order")] + [(f["id"], "the box of %s (%s)" % (f["id"], f["name"]))
                                                                               for f in facts["federates"]]
                who = "Game Admin: " + select("box", opts, facts["box"], 'onchange="this.form.submit()"')
            else:
                who = "The box of %s" % esc(U.player_name(facts["box"]))
            out.append('<h3 id="messages">Messages (latest first)</h3><form method="get" action="/mail#messages" class="row">%s, %s, the last %s '
                       '<button>Show</button> <span class="muted">%d matching</span></form>' % (
                           who, select("kind", [("", "every kind")] + [(k, k) for k in facts["kinds"]], facts["kind"],
                                       'onchange="this.form.submit()"'),
                           select("shown", [(x, x) for x in facts["shown_choices"]], facts["shown"], 'onchange="this.form.submit()"'),
                           facts["matching"]))
            rows = [{"Id": x["id"], "Sent": day(x["sent"]), "Takes effect": day(x["effective"]), "Sender": x["sender"],
                     "To or topic": x["to"] if x["to"] else "topic " + x["topic"], "Kind": x["kind"], "Body": _body(x["body"])}
                    for x in facts["messages"]]
            out.append(table(rows, raw=("Body",), filters=True, paged=True))
        if "books" in facts:
            accts = [f["id"] for f in facts["federates"]]
            out.append('<h3 id="books">The books (Game Admin; the last 36 months, latest first)</h3><p class="muted">Each month, the change in '
                       'every account. An airline\'s change is what it earned from flying plus its recorded payments; the world, the '
                       'airports, and the bank hold the other side of each. A month balances when every airline\'s cash changed by '
                       'exactly that much (to the dollar), so every dollar that left one account entered another.</p>')
            out.append(table([dict([("Month", U.date_string([int(r["month"][:4]), int(r["month"][5:7])])),
                                    ("Balanced", "yes" if r["balanced"] else "NO")]
                                   + [(a, U.fmt_money(r["change"].get(a, 0.0))) for a in accts]) for r in facts["books"]]))
            if facts["books_problems"]:
                out.append('<div class="card"><b>Not balanced:</b><ul>%s</ul></div>' % "".join(
                    "<li>%s</li>" % esc(t) for t in facts["books_problems"]))
    out.append('<h3 id="topics">Topics</h3>' + table(
        [{"Topic": t["topic"], "Published by": t["published_by"], "Rhythm": t["rhythm"], "Holds": t["holds"],
          "Published": "now" if t["published_now"] else "not yet (a later stage of the federation)"} for t in facts["topics"]]))
    return layout("mail", "Mail", "".join(out))
