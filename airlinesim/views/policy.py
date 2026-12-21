"""to-do 239 part 2: the policy view, moved from web.py (the server keeps the shared pieces)"""
import json

from .. import policy as POL
from .. import util as U
from ..web import (UI, button, esc, hidden, layout, select, table)


# ---------- Policy page (build 35) ----------
def _setting_input(key, name, v, tip=""):
    nm = "set_%s_%s" % (key, name)
    # build 59 (item 11): pointing at a setting's name shows its one-line help, with the explanations closed or open
    tt = ' title="%s"' % esc(tip) if tip else ""
    if isinstance(v, bool):
        # build 56 (to-do 157): HoldTax unticked sends 0 (the hidden field after the box), so a form without the box at
        # all leaves it as it is instead of turning it off
        extra = '<input type="hidden" name="%s" value="0">' % nm if (key, name) == ("Reserve", "HoldTax") else ""
        return '<label%s><input type="checkbox" name="%s" value="1"%s>%s %s</label>' % (tt, nm, " checked" if v else "", extra, esc(name))
    if isinstance(v, str):
        # build 39: text settings (airport lists, a month)
        return '<label%s>%s <input name="%s" value="%s" size="%d" spellcheck="false" autocomplete="off"></label>' % (
            tt, esc(name), nm, esc(v), 48 if name in ("List", "Chains") else 10)
    return '<label%s>%s <input class="num" name="%s" value="%s" size="7"></label>' % (tt, esc(name), nm, esc(POL._setting_text(v)))


def _expl_button(key):
    """build 59 (item 11, Richard): an order's [Explanation] button, off by default, remembered in this browser"""
    return ' <button type="button" class="explbtn" data-o="%s" aria-pressed="false">Explanation &#9656;</button>' % esc(key)


def _expl(key, html, tag="div"):
    return '<%s class="expl" data-o="%s">%s</%s>' % (tag, esc(key), html, tag)


EXPL_SCRIPT = """<style>.expl{display:none}.expl.on{display:block}span.expl.on{display:inline}</style>
<script>(function(){var K='airlinesim_expl_'+(document.body.getAttribute('data-page')||location.pathname), open={};
try{open=JSON.parse(localStorage.getItem(K)||'{}')||{};}catch(e){open={};}
function keys(){var o={};document.querySelectorAll('.explbtn').forEach(function(b){o[b.getAttribute('data-o')]=1;});return Object.keys(o);}
function show(k,on){document.querySelectorAll('.expl[data-o="'+k+'"]').forEach(function(e){e.classList.toggle('on',on);});
 document.querySelectorAll('.explbtn[data-o="'+k+'"]').forEach(function(b){b.setAttribute('aria-pressed',on?'true':'false');
 b.innerHTML=on?'Explanation &#9662;':'Explanation &#9656;';});}
function save(){try{localStorage.setItem(K,JSON.stringify(open));}catch(e){}}
function all(){var a=document.getElementById('explall'); if(!a)return; var ks=keys(), n=ks.filter(function(k){return open[k];}).length;
 a.innerHTML=(n===ks.length&&ks.length)?'Close all explanations':'All explanations';}
keys().forEach(function(k){show(k,!!open[k]);});
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.explbtn'); if(b){var k=b.getAttribute('data-o');
 open[k]=!open[k]; if(!open[k])delete open[k]; show(k,!!open[k]); save(); all(); return;}
 var a=e.target.closest&&e.target.closest('#explall'); if(a){var ks=keys(), on=ks.some(function(k){return !open[k];});
 ks.forEach(function(k){if(on)open[k]=1; else delete open[k]; show(k,on);}); save(); all();}});
all();})();</script>"""


AREA_TITLES = {"Rights": "Landing rights (bought at your turn in the draft on the 1st, one airport per month)", "Fleet": "Fleet and cash",
               "Routes": "Routes", "Prices": "Prices"}


def _rules_text(x, key="BuyAlso"):
    """build 39: an order's rules (build 46: only the Buy also lists have them) as lines of text, one a line: mode, then
    setting=value"""
    o = POL.ORDER_BY_KEY[key]
    return "\n".join(" ".join([r["Mode"]] + POL._settings_text(o, r["Settings"])) for r in x.get("Rules") or [])


def airport_lookup(finder):
    """build 44 (to-do 92): the Find an airport panel of the Policy page: type part of a name, code, country or region;
    Insert puts the code (or the name) at the cursor of the box last typed in (finder: the facts' "airport_finder")"""
    home = finder["home"]
    rows = [{"c": a["code"], "n": a["name"], "sh": 1 if a["shared"] else 0, "k": a["country"], "r": a["region"],
             "d": a["miles_from_home"], "s": "%d of %d" % (a["slots_used"], a["slots"]), "h": a["held"] or "",
             "o": "" if a["opens"] is None else "opens %d" % a["opens"]} for a in finder["airports"]]
    return ('<div id="aplookup" class="card" hidden role="dialog" aria-label="Find an airport"><div class="row"><b>Find an airport</b> '
            '<input id="apq" size="28" placeholder="part of a name, code, country or region" autocomplete="off" spellcheck="false"> '
            '<label><input type="radio" name="apwhat" value="code" checked> insert the code</label> '
            '<label><input type="radio" name="apwhat" value="name"> the name</label> '
            '<button type="button" id="apclose" title="close">\u2715 Close</button></div>'
            '<p class="muted" id="apfor">Click in a box of the policy first (a list, Groups of airports or As text); Insert puts the '
            'airport at its cursor, with a comma before it when needed.</p><div id="aprows"></div>'
            # build 57 (to-do 163): the distance column names the home base (Miles from ATL), as the Airports page does
            '<script type="application/json" id="apdata" data-home="%s">%s</script></div>' % (esc(home), json.dumps(rows).replace("</", "<\\/")))


def find_button():
    return '<button type="button" class="findap" title="look up an airport\'s code without leaving the page">\U0001f50d Find an airport</button>'


def _reads_as(label, text, pol, chains=False):
    """build 44 (to-do 91): under a rights list, the airports it names, such as New Orleans (MSY)"""
    r = POL.reads_as(text, pol.get("Groups"), chains)
    return ('<div class="muted readsas">%sReads as: %s</div>' % (esc(label + ": ") if label else "", esc(r))) if r else ""


def page_policy(q):
    from ..pages.policy import data_policy
    facts, _buttons = data_policy(q)
    p, pname = facts["airline"]["id"], facts["airline"]["name"]
    # build 41: the page edits the policy as written; the if branches in force today are shown under Today's branches
    pol = {"Name": facts["name"] or "", "Groups": facts["groups"], "Blocks": facts["if_blocks"]}
    back = "/policy"
    out = []
    e = facts.get("why")
    if e:
        if not e.get("gone"):
            out.append('<div class="card" id="why"><h3>Why? (decision %s, %s)</h3><p><b>%s</b> (%s): %s</p><p>Result: %s</p>%s%s</div>' % (
                esc(e["id"]), esc(U.date_string(e["date"])), esc(e["order_title"]),
                esc(e["mode"]), esc(e["action"]), esc(e["result"]),
                ("<p>Reason: %s</p>" % esc(e["reason"])) if e["reason"] else "",
                ("<p>Runners-up:</p><ul>%s</ul>" % "".join("<li>%s</li>" % esc(r) for r in e["runners_up"])) if e["runners_up"] else ""))
        else:
            out.append('<p class="muted" id="why">Decision %s is no longer in the log (the last %d are kept).</p>' % (esc(e["id"]), e["kept"]))
    out.append('<h2>Policy of %s: %s</h2><p class="muted">Standing orders the game carries out for %s every day, after the day\'s '
               'flights, through the same actions you use. <b>Off</b>: the order does nothing. <b>Suggest</b>: it proposes, under '
               'Waiting for you, and waits for OK. <b>Act</b>: it does it and says why (Why? links on the Messages page and in the log '
               'below). Changes take effect from the end of today. Computer airlines start with the Autopilot policy, as a new player does (build 59; every rule they play by is an order here); the Game Admin may change a computer\'s policy.</p>' % (
                   esc(pname), esc(pol["Name"] or "unnamed"), esc(pname)))
    # build 56 (to-do 157, Richard): turning the tax hold-back off waits for a confirmation
    if facts.get("hold_tax_question"):
        warning = facts["hold_tax_question"]
        out.append('<div class="card warn" id="holdtax"><h3>\u26a0 Turn the tax hold-back off?</h3><p>%s.</p><p>Keep it on unless '
                   'you are testing what it does. Turn it off for %s?</p><div class="row">%s %s</div></div>' % (
                       esc(warning[0].upper() + warning[1:]), esc(pname),
                       button("policy_hold_tax", "Keep it on", back, hidden("answer", "on")),
                       button("policy_hold_tax", "Turn it off", back, hidden("answer", "off"))))
    # waiting for you
    sug = facts["waiting"]
    if sug:
        rows = [{"Date": x["date"], "Order": x["order_title"], "Proposal": x["proposal"],
                 " ": button("policy_ok", "OK", back, hidden("sid", x["sid"]), attrs='data-key="o" title="key O: OK on the first proposal"') + " " + button("policy_dismiss", "Dismiss", back, hidden("sid", x["sid"]))
                 + ' <a href="/policy?why=%s#why">Why?</a>' % esc(x["why"])} for x in sug]
        out.append('<h3 id="waiting">Waiting for you (%d)</h3>' % len(sug) + table(rows, keys=["Date", "Order", "Proposal", " "], raw=(" ",)))
    else:
        out.append('<h3 id="waiting">Waiting for you</h3><p class="muted">Nothing.</p>')
    # the orders
    # build 39: the orders grouped by what they look after; Buy also takes lists, one a line; named groups of airports.
    # Build 46: an order the if blocks set is set there only (it shows here as set in the if blocks)
    areas, area_titles = [], {}
    for o in facts["orders"]:
        if o["area"] not in areas:
            areas.append(o["area"])
            area_titles[o["area"]] = o["area_title"]
    modes = [(m["mode"], m["label"]) for m in facts["modes"]]
    blocks = []
    for area in areas:
        rows = []
        for f in [f for f in facts["orders"] if f["area"] == area]:
            o = {"Key": f["order"], "Title": f["title"], "Help": f["help"],
                 "Settings": [(x["setting"], x["default"], x["help"]) for x in f["settings"]]}
            x = {"Mode": f["mode"], "Rules": f["rules"], "Settings": {s["setting"]: s["value"] for s in f["settings"]}}
            if f["in_if_blocks"]:
                rows.append({"Order": "<b>%s</b>%s%s" % (esc(o["Title"]), _expl_button(o["Key"]), _expl(o["Key"], '<span class="muted">%s</span>' % esc(o["Help"]))),
                             "Mode": '<span class="muted">in the if blocks</span>',
                             "Settings": '<span class="muted">Set in each branch of the if blocks (see If blocks below); change it '
                                         'in the text box under As text.</span>'})
                continue
            if f["rules"] is not None:
                sets = ('<textarea name="rules_%s" rows="%d" cols="70" spellcheck="false" class="lined" data-title="%s">%s</textarea>%s' % (
                    o["Key"], max(3, len(x.get("Rules") or []) + 1), esc(o["Title"]), esc(_rules_text(x, o["Key"])),
                    _expl(o["Key"], '<span class="muted">One list a line, in order: its mode (act or suggest; left out: the mode chosen '
                                    'here), then setting=value. Settings: %s.</span>' % esc("; ".join("%s (%s)" % (POL._snake(k), h) for k, d, h in POL.ORDER_BY_KEY[o["Key"]]["Settings"])))))
                if o["Key"] == "BuyAlso":
                    sets += "".join(_reads_as("List %d" % i, r["Settings"].get("List", ""), pol) for i, r in enumerate(x.get("Rules") or [], 1))
            else:
                # build 59 (item 11): each setting's help is part of the order's explanation (closed: name and value only)
                sets = "<br>".join(_setting_input(o["Key"], k, x["Settings"].get(k, d), h) + _expl(o["Key"], ' <span class="muted">%s</span>' % esc(h), "span")
                                   + (_reads_as("", x["Settings"].get(k, d), pol, k == "Chains") if k in POL.LIST_SETTINGS else "")
                                   for k, d, h in o["Settings"]) or '<span class="muted">none</span>'
            rows.append({"Order": "<b>%s</b>%s%s" % (esc(o["Title"]), _expl_button(o["Key"]), _expl(o["Key"], '<span class="muted">%s</span>' % esc(o["Help"]))),
                         "Mode": select("mode_" + o["Key"], modes, x["Mode"]),
                         "Settings": sets})
        blocks.append('<h4>%s%s</h4>' % (esc(area_titles[area]), " " + find_button() if area == "Rights" else "") + table(rows, keys=["Order", "Mode", "Settings"], raw=("Order", "Mode", "Settings")))
    if pol.get("Blocks"):
        # build 41: if blocks are edited in the text below; here, what they say and which branches hold today
        blocks.append('<h4>If blocks</h4><pre>%s</pre><p>Today\'s branches: <b>%s</b></p><p class="muted">The conditions are '
                      'checked each day; the line in the branch that holds sets its order: its mode and settings (a setting left '
                      'out takes its default). Edit the blocks in the text box under As text.</p>' % (
                          esc("\n\n".join(pol["Blocks"])), esc("; ".join(facts["todays_branches"]) or "chosen at the end of today")))
    groups = "\n".join("%s = %s" % (g, v) for g, v in (pol.get("Groups") or {}).items())
    blocks.append('<h4>Groups of airports %s</h4><div class="row"><textarea name="groups" rows="%d" cols="70" spellcheck="false" class="lined">%s</textarea>'
                  '</div><p class="muted">One group a line, such as WestCoast = (LAX, SFO, SEA). A group\'s name can stand for its '
                  'airports in Buy these first, Gateways and Buy also, and inside another group. Airports can be given by code or by '
                  'name (New Orleans, Azores); a group cannot have an airport\'s name.</p>' % (
                      find_button(), max(2, groups.count("\n") + 2), esc(groups)))
    out.append('<h3>Orders <button type="button" id="explall">All explanations</button></h3><p class="muted">Each order shows its '
               'name, mode and settings; its Explanation button opens what it does and what each setting means (this browser '
               'remembers which you opened). Pointing at a setting\'s name shows its help too.</p>'
               '<form method="post" action="/action" class="keepdraft" data-draft="pol%s_orders">%s%s%s<div class="row">Name '
               '<input name="pname" value="%s" size="24"> <button data-save="1">Use this policy for now</button> <span class="muted">Use '
               '<b>Save policy</b> below to save it to a file.</span></div></form>' % (
                   p, hidden("do", "policy_set"), hidden("back", back), "".join(blocks), esc(pol["Name"])) + EXPL_SCRIPT)
    names = facts["policies"]
    # build 36 (G6): Load preset and Save preset; build 71 (to-do 234, Richard 9 Nov 2026): Load policy and Save policy,
    # "built-in policies", and no policy-versus-preset paragraph: what differs is the action (use, load, save), not the thing
    out.append('<h3 id="load">Load or save a policy</h3><div class="card"><p class="muted">Loading a policy puts it in force for %s at once, '
               'in place of the one it plays now. Saving writes the policy in force to a file, so that any game can load it.</p>'
               '<form method="post" action="/action" class="row cleardrafts">%s%sPolicy %s <button data-key="p" title="key P">Load policy</button></form>'
               '<form method="post" action="/action" class="row">%s%sSave the policy in force to a file named '
               '<input name="preset_name" value="%s" size="20" autocomplete="off"> '
               '<button>Save policy</button></form><p class="muted">Built-in policies: %s. %s Policies you save are text files in the '
               '<code>policies</code> folder inside the game folder; you can edit them there too.</p></div>' % (
                   esc(pname), hidden("do", "policy_load"), hidden("back", back),
                   # build 48 (to-do 104): the preset last loaded or saved, remembered between runs; nothing loads until Load preset
                   select("preset", [(n, n) for n in names], POL.preset_alias(UI.get("preset_last")) if POL.preset_alias(UI.get("preset_last")) in names else pol["Name"]),
                   hidden("do", "policy_save_preset"), hidden("back", back),
                   esc(pol["Name"] if pol["Name"] not in facts["built_in"] else ""), esc(", ".join(facts["built_in"])), computers_play_note()))
    text = facts["text"]
    retry = UI.pop("policy_retry", None)
    retry = retry if retry and retry.get("Player") == p else None
    fix = bool(retry and retry.get("Fix"))
    # build 46 (Richard): what is missing comes back inserted and marked, to check, change and accept with OK
    out.append('<h3>As text</h3><form method="post" action="/action" class="card keepdraft" data-draft="pol%s_text">%s%s<div class="row">'
               '<textarea name="text" rows="%d" cols="90" spellcheck="false" class="lined" data-main%s>%s</textarea></div><div class="row"><button data-key="u" title="key U" data-save="1">%s</button> '
               '%s <span class="muted">One order per line: '
               'the order, its mode (off, suggest or act; left out: act), then setting=value (a setting left out takes its default). '
               'Lines starting with # are notes. Every order is listed, even when it is off, and in one place only: outside the if '
               'blocks, or in every branch of one block, and every block has an else. When something is missing, the game puts it in '
               'for you, marked # added, to check before you press <b>Use this policy for now</b>. Orders can depend on conditions: '
               'if &lt;condition&gt; then ... else if &lt;condition&gt; then ... else ... end if, nested as deep as you like; a condition '
               'compares %s with numbers, joined by and, or, not and parentheses, such as if (profit_12_months &gt;= 600000) then. '
               'Copy it into a document to keep it, or paste one in. Text you type and do not use yet is kept in this browser '
               'until you use it or press Discard.</span></div></form>' % (
                   p, hidden("do", "policy_text"), hidden("back", back), max(len(facts["orders"]) + 3, (retry["Text"] if retry else text).count("\n") + 2),
                   (' data-inforce="%s"' % esc(text) + (' data-fix="1"' if fix else "")) if retry else "", esc(retry["Text"] if retry else text),
                   "Use this policy for now", find_button(), esc(", ".join(facts["variables"]))))
    out.append(airport_lookup(facts["airport_finder"]))
    # build 36 (G1): a proposal dismissed by mistake has a Bring back button on its "dismissed" line
    rows = [{"Id": e["id"], "Date": e["date"], "Order": e["order"], "Mode": e["mode"], "Subject": e["subject"], "Action": e["action"],
             "Result": esc(e["result"]) + ((" " + button("policy_undismiss", "Bring back", back, hidden("did", e["id"])))
                                           if e["may_bring_back"] else ""),
             "Reason": e["reason"], "Runners-up": "; ".join(e["runners_up"])} for e in facts["decision_log"]]
    out.append('<h3 id="log">Decision log (latest first)</h3><p class="muted">Every action or proposal of the policy, with why and what '
               'else it considered. The last %d are kept and saved with the game. A proposal you dismissed can be brought back with '
               '<b>Bring back</b> on its line.</p>' % POL.LOG_KEPT + table(rows, raw=("Result",), filters=True, paged=True))
    return layout("policy", "Policy", "".join(out))


def computers_play_note():
    """to-do 534 (build 106a): which policy the computer airlines play, so a player can play as they do"""
    from .. import policy as POL
    if POL.variety_config().get("On"):
        return ("The computer airlines play %s, each with a few settings varied at random (Choose's payback months, Mix's "
                "shares of short and long haul, the Reserve amount, and Route idle's ferry margin) and a taste of its own "
                "in choosing airports, so no two play alike; load %s to play as they do." % (POL.COMPUTER_PRESET, POL.COMPUTER_PRESET))
    return "The computer airlines play %s; load it to play as they do." % POL.COMPUTER_PRESET
