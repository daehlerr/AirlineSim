"""to-do 239 part 2: the Messages page, drawn from its facts (pages/messages.py)"""
from ..pages.messages import data_messages
from .. import ways as WY
from .. import util as U
from ..web import (esc, layout, select)
from .common import day


def why_link(did):
    """build 75g: a decision's Why? opens on the Policy page (the airline's own decision), or for the Game Admin on the Log
    page, which finds it in any airline's decision log; none where the way to play shows neither"""
    if WY.admin_on() and WY.page_shown("log"):
        return ' <a href="/log?why=%s#why">Why?</a>' % esc(did)
    if WY.page_shown("policy"):
        return ' <a href="/policy?why=%s#why">Why?</a>' % esc(did)
    return ""


def page_messages(q):
    facts, _ = data_messages(q)
    out = ["<h2>Messages (latest first)</h2>"]
    if facts["game_admin"]:
        opts = [("all", "every airline")] + [(p, U.player_name(p)) for p in U.player_ids()]
        out.append('<form method="get" action="/messages" class="row">Game Admin: the messages of %s <button>Show</button> '
                   '<span class="muted">(the latest 300; Utilities, Log lists every airline\'s actions taken)</span></form>' % select(
                       "airline", opts, facts["airline_shown"], 'onchange="this.form.submit()"'))
    out.append("<table>")
    for m in facts["messages"]:
        who = "" if m["airline"] is None else "<b>%s:</b> " % esc(m["airline"]["name"])
        why = why_link(m["why"]) if m["why"] else ""
        out.append('<tr><td class="muted">%s</td><td>%s%s%s</td></tr>' % (esc(day(m["date"])), who, esc(m["text"]), why))
    out.append("</table>")
    return layout("messages", "Messages", "".join(out))
