"""findx.py -- build 67 (to-do 215, Richard 9 Nov 2026): find things in the program.

"How can the user find things in this complicated and large interface?" Two answers, both built from one index:
  a) the Find box on every page's top bar (key /): type a word, pick a match, and the page opens at that spot, which is
     marked for a few seconds;
  b) the Site map page (Utilities menu): every page with its sections and buttons on one page (Ctrl+F works there).

The index is made by drawing every page and reading its headings, buttons, Explanation boxes and folding sections,
plus the policy orders (Policy page), the reports and the settings, each with one line saying what it is. So it follows
the program as builds add things, with nothing kept by hand. It is drawn again at most once a game day (and when the
build changes); it changes nothing in the game.
Build 68 (to-do 220, Richard): also the presets, the buttons of the aircraft and route windows, column headings that
explain themselves, a few answers (keys, help, loans, undo) and the words new players use for things (SYNONYMS).
To-do 216 (later): the same search through the section headings of How it works and the guide."""

import copy
import html
import re
from html.parser import HTMLParser

from .state import S

# the pages, in menu order, with their names; the Site map's order
PAGES = [("game", "Game"), ("airports", "Airports"), ("routes", "Routes"), ("fleet", "Fleet"), ("policy", "Policy"),
         ("airlines", "Airlines"), ("auctions", "Auctions"), ("reports", "Reports"), ("map", "Map"),
         ("tracking", "Tracking"), ("settings", "Settings"), ("messages", "Messages"), ("log", "Log"),
         ("compare", "Compare"), ("mail", "Mail"), ("deals", "Deals")]

TOP_BAR = [("Next day", "plays one day (key D)"), ("Next week", "plays seven days (key W)"),
           ("Next 1st/15th", "plays to the next 1st or 15th of a month (key H)"),
           ("Next month", "plays to the 1st of the next month (key M)"), ("days", "plays the number of days in the box"),
           ("Acting as", "which airline you play; the computers can be acted as too"),
           ("Start a new game", "the Game page's form for a new game"), ("Text A- A+", "smaller or larger text"),
           ("Utilities", "the menu with Settings, Messages, Log, Compare, Site map, Export to Claude and Game Admin"),
           ("Find", "this box: finds a page, section, button, policy order, report or setting (key /)")]

SKIP_BUTTONS = {"Close", "Explanation", "Show table", "Hide table", "Show", "OK", "Skip", "Go", "Apply", "Next", "Back",
                "Next day", "Next week", "Next 1st/15th", "Next month", "days", "A−", "A+", "Draw map", "Refresh"}

_CACHE = {"key": None, "items": None}


class _Reader(HTMLParser):
    """reads one page: headings (h2, h3, h4), buttons, Explanation box titles and folding sections, with the text of the
    paragraph after a heading as its description"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.stack, self.cur, self.want_desc = [], [], None, None
        self.heading = ""
        self.depth_main = 0
        self.in_main = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.in_main = True
        if not self.in_main:
            return
        if tag in ("h2", "h3", "h4", "button", "summary") or (tag == "b" and self.stack and self.stack[-1][0] == "xbar"):
            self.cur = {"tag": tag, "text": "", "id": a.get("id", ""), "title": a.get("title", "")}
        if tag == "div" and "xbar" in (a.get("class") or ""):
            self.stack.append(("xbar", a))
        elif tag == "div":
            self.stack.append(("div", a))
        if tag == "p" and self.want_desc is not None:
            self.cur = {"tag": "p", "text": ""}

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        if tag == "div" and self.stack:
            self.stack.pop()
        c = self.cur
        if not c or c["tag"] != tag:
            return
        self.cur = None
        text = re.sub(r"\s+", " ", c["text"]).strip(" ▸▾▶:")
        if not text:
            return
        if tag == "p":
            if self.want_desc is not None:
                self.want_desc["Desc"] = _first_sentence(text)
                self.want_desc = None
            return
        if tag in ("h2", "h3", "h4"):
            self.heading = text
            it = {"Text": text, "Kind": "section", "Anchor": c["id"], "Desc": ""}
            self.items.append(it)
            self.want_desc = it
        elif tag == "b":
            self.items.append({"Text": text, "Kind": "explanation", "Anchor": "", "Desc": "an Explanation box" + (
                " under " + self.heading if self.heading else "")})
        elif tag == "summary":
            self.items.append({"Text": text, "Kind": "section", "Anchor": "", "Desc": "a folding section" + (
                " under " + self.heading if self.heading else "")})
        else:
            if text in SKIP_BUTTONS or len(text) > 60 or re.fullmatch(r"[\W\d]+", text):
                return
            self.items.append({"Text": text, "Kind": "button", "Anchor": "", "Desc": _first_sentence(c["title"]) or (
                "a button under " + self.heading if self.heading else "a button")})

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"] += data


def _first_sentence(t, most=150):
    t = re.sub(r"\s+", " ", t or "").strip()
    m = re.match(r"(.{12,}?[.;])(\s|$)", t)
    t = m.group(1) if m else t
    return t if len(t) <= most else t[:most - 1].rsplit(" ", 1)[0] + "…"


def page_items(key, name, page_html):
    """the index entries of one drawn page"""
    r = _Reader()
    try:
        r.feed(page_html)
    except Exception:          # a page the reader cannot follow is still listed by its name
        pass
    out = [{"Text": name + " page", "Kind": "page", "Page": name, "Url": "/" + key, "Desc": _PAGE_WORDS.get(key, "")}]
    seen = set()
    for it in r.items:
        k = (it["Kind"], it["Text"].lower())
        if k in seen:
            continue
        seen.add(k)
        it["Page"] = name
        it["Url"] = "/%s#%s" % (key, it["Anchor"]) if it["Anchor"] and it["Kind"] == "section" else \
            "/%s#find=%s" % (key, _q(it["Text"]))
        it.pop("Anchor", None)
        out.append(it)
    return out


def _q(text):
    from urllib.parse import quote
    return quote(text, safe="")


_PAGE_WORDS = {"game": "the players, the game type, aircraft types, the end of the game, a new game, saving and loading",
               "airports": "landing rights: buy, sell, the airports for sale, yours",
               "fleet": "your aircraft, ordering aircraft, cabin layouts (first / economy / cargo), selling",
               "routes": "your routes and fares, new routes, Try a route, the Route outlook, market studies",
               "policy": "the policy: the orders that play your airline for you",
               "airlines": "every airline's published routes, fares, fleet and airports",
               "auctions": "landing rights auctions", "reports": "profit, routes, passengers, net worth and more",
               "map": "the map of routes, airports and sizes", "tracking": "trips and flights traced day by day",
               "settings": "the game's settings, for this game and new ones", "messages": "the airline's messages",
               "log": "the program's log", "compare": "the analysis record: airlines compared month by month",
               "mail": "the federation's Post Office: boxes, messages, topics, and the books",
               "deals": "business cases: offers to buy and sell landing rights between airlines, and their valuation"}


def other_items():
    """policy orders, reports and settings, each with a line on what it does"""
    from . import policy as POL
    from . import ways as WY
    out = []
    for o in (POL.ORDERS if WY.page_shown("policy") else []):
        out.append({"Text": o["Title"], "Kind": "policy order", "Page": "Policy", "Url": "/policy#find=" + _q(o["Title"]),
                    "Desc": _first_sentence(o.get("Help", "")),
                    # build 68 (to-do 220): the order's whole help is searched too (shown: its first sentence)
                    "Words": re.sub(r"\s+", " ", o.get("Help", ""))[:600]})
    from . import web as W
    for key, label in W.REPORT_LIST:
        if not WY.report_shown(key):
            continue
        from .views.reports import report_tip
        tip = report_tip(key)
        out.append({"Text": label + " report", "Kind": "report", "Page": "Reports", "Url": "/reports?report=" + key,
                    "Desc": _first_sentence(tip[:1].upper() + tip[1:]) if tip else ""})
    for label, what in TOP_BAR:
        if label == "Find" and not WY.page_shown("policy"):
            what = what.replace(" policy order,", "")      # build 74h (to-do 323)
        if label == "Utilities":
            # build 72: the menu holds the way's own pages
            what = "the menu with %s, Site map, Export to Claude%s and Way to play" % (
                ", ".join(n for k, n in W.UTILITY_PAGES if k != "sitemap" and WY.page_shown(k)),
                ", Game Admin" if WY.shown("admin") else "")
        out.append({"Text": label, "Kind": "top bar", "Page": "every page", "Url": "", "Desc": what})
    out.append({"Text": "Way to play", "Kind": "page", "Page": "Utilities", "Url": "/way",
                "Desc": "Classic, Enhanced Game or Analytical Tool: which pages, boxes and buttons are shown (now %s)" % WY.label()})
    from . import settings as SET
    for k in (sorted(SET.flat(S.config if isinstance(S.config, dict) else {})) if WY.page_shown("settings") else []):
        own, _ = SET.explain(k)
        if own:
            out.append({"Text": k, "Kind": "setting", "Page": "Settings", "Url": "/settings#find=" + _q(k),
                        "Desc": _first_sentence(re.sub(r"[`*]", "", own))})
    out.append({"Text": "Site map", "Kind": "page", "Page": "Utilities", "Url": "/sitemap",
                "Desc": "every page with its sections and buttons on one page"})
    # build 68 (to-do 220, Richard): the built-in policies (pick one and press Load policy on the Policy page);
    # build 71 (to-do 234): called policies, not presets
    for name in (POL.PRESET_SPECS if WY.page_shown("policy") else []):
        out.append({"Text": name + " policy", "Kind": "preset", "Page": "Policy", "Url": "/policy#find=" + _q("Load policy"),
                    "Desc": "a built-in policy: " + _first_sentence(POL.PRESET_SPECS[name][0]) +
                            " (Policy page: pick it, press Load policy)"})
    out += [dict(it, Page="every page") for it in ANSWERS]
    # column headings that explain themselves (their tooltip), wherever their tables are
    for k, tip in W.HEADER_TIPS.items():
        out.append({"Text": k, "Kind": "column", "Page": "tables", "Url": "/sitemap#find=" + _q(k),
                    "Desc": "a column of the reports and pages' tables: " + _first_sentence(tip)})
    return out


# build 68 (to-do 220, Richard 9 Nov 2026): words a new player types that name nothing on a page; each gets one line
ANSWERS = [
    {"Text": "Keys (keyboard shortcuts)", "Kind": "help", "Url": "#showkeys",
     "Desc": "every key in one list: press ? on any page, or the ? all keys link on the top bar"},
    {"Text": "Help", "Kind": "help", "Url": "#showkeys",
     "Desc": "the Explanation buttons on each page say what a part does; How it works and the guide are PDFs in the docs "
             "folder; this Find box and the Site map find a page, button or setting; key ? lists the keys"},
    {"Text": "Loans", "Kind": "help", "Url": "/reports",
     "Desc": "there are no loans or interest in this game: cash comes from profits and from selling aircraft or landing rights"},
    {"Text": "Undo", "Kind": "help", "Url": "/game#find=" + _q("Save and load"),
     "Desc": "there is no undo: load a save (Game page; Automatic monthly saves keeps the 1st of each month); before day one "
             "a change sets the game up again"},
    {"Text": "Delete a route", "Kind": "help", "Url": "/routes#find=" + _q("Delete a route with no aircraft"),
     "Desc": "Routes page: a route with no aircraft can be deleted (Delete a route with no aircraft); first take its "
             "aircraft off it (each aircraft's window: Take off route)"},
    {"Text": "Speed of the clock", "Kind": "help", "Url": "/game#find=" + _q("Stop the clock"),
     "Desc": "the clock runs as fast as it can: Next day (D), Next week (W), Next month (M) or a number of days; Stop (S)"},
]

# words a new player uses for what the program calls something else (the Find box tries both)
SYNONYMS = {
    "plane": ["aircraft"], "planes": ["aircraft"], "airplane": ["aircraft"], "airplanes": ["aircraft"],
    "aeroplane": ["aircraft"], "jet": ["aircraft"], "jets": ["aircraft"],
    "buy": ["order", "bid"], "purchase": ["order", "buy"],
    "ticket": ["fare", "price"], "tickets": ["fare", "price"], "fare": ["price"], "price": ["fare"],
    "delete": ["drop", "sell", "cancel", "remove"], "remove": ["drop", "sell", "cancel"], "close": ["drop"],
    "help": ["explanation", "keys"], "shortcut": ["keys"], "shortcuts": ["keys"], "keyboard": ["keys"],
    "undo": ["set up again", "cancel"], "speed": ["clock"], "faster": ["clock"], "fast": ["clock"],
    "competitor": ["airlines", "other airlines"], "competitors": ["airlines", "other airlines"], "rival": ["airlines"],
    "rivals": ["airlines"], "loan": ["loans"], "borrow": ["loans"], "debt": ["loans"],
    "old": ["replace", "age", "life", "newer"], "aging": ["replace", "age"], "money": ["cash"],
    "city": ["airport"], "cities": ["airport", "serve"], "income": ["revenue", "profit"], "earnings": ["profit", "revenue"],
    "seat": ["cabin", "layout"], "seats": ["cabin", "layout"], "upgrade": ["refit", "replace"],
}


WINDOWS = [("Aircraft window", "/fleet#find=" + _q("Your aircraft"),
            "in each aircraft's own window: on the Fleet page, click the aircraft's number"),
           ("A chosen route", "/routes#find=" + _q("Your routes"),
            "on the Routes page, once a route is chosen under Your routes (Route ... Choose)")]


def window_items(name, url, where, page_html):
    """build 68 (to-do 220, Richard): the buttons of an aircraft's or a route's own window"""
    r = _Reader()
    r.in_main = True
    try:
        r.feed(page_html)
    except Exception:
        pass
    out, seen = [], set()
    for it in r.items:
        if it["Kind"] != "button":
            continue
        words = it["Text"].split()
        cut = next((i for i, w in enumerate(words) if re.search(r"[\d$]", w)), len(words))
        it["Text"] = " ".join(words[:cut]).strip(" ,:") or it["Text"]
        if it["Text"].lower() in seen:
            continue
        seen.add(it["Text"].lower())
        out.append({"Text": it["Text"], "Kind": "button", "Page": name, "Url": url,
                    "Desc": (it["Desc"] + "; " if it["Desc"] and not it["Desc"].startswith("a button") else "") + where})
    return out


def build_index(render, windows=None):
    """render(key) gives a page's html; windows() the html of one aircraft's and one route's window (or None when the
    airline has none yet); drawn again at most once a game day and whenever the build changes"""
    from . import BUILD
    from . import ways as WY
    key = (BUILD, S.clock.get("Day") if isinstance(S.clock, dict) else None, len(S.players or {}), WY.way(), WY.admin_on())
    if _CACHE["key"] == key and _CACHE["items"] is not None:
        return _CACHE["items"]
    items = []
    for k, name in PAGES:
        if not WY.page_shown(k):
            continue        # build 72: only the way to play's own pages
        try:
            items += page_items(k, name, render(k))
        except Exception as e:      # a page that cannot be drawn now (no game yet, say) is listed by name only
            items.append({"Text": name + " page", "Kind": "page", "Page": name, "Url": "/" + k,
                          "Desc": _PAGE_WORDS.get(k, "") + " (%s)" % type(e).__name__})
    items += other_items()
    if windows:
        try:
            have = {it["Text"].lower() for it in items}
            for (name, url, where), h in zip(WINDOWS, windows()):
                if h:
                    # only what the plain pages do not already list (a chosen route's own buttons)
                    items += [it for it in window_items(name, url, where, h) if it["Text"].lower() not in have
                              and it["Text"] != "Game Admin"]
        except Exception:      # no window to read today: the next day's index tries again
            pass
    _CACHE.update(key=key, items=items)
    return items


def sitemap_html(items, esc=html.escape):
    """the Site map page's body: every page, its sections, then its buttons; then the policy orders and the top bar"""
    out = ['<p class="muted">Every page of the program with its sections (headings, folding sections, Explanation boxes) '
           'and its buttons. Click one to open the page at that spot. The Find box on the top bar (key /) searches the same '
           'list; here your browser\'s own find (Ctrl+F, or Cmd+F on a Mac) works too.</p>']
    by = {}
    for it in items:
        by.setdefault(it["Page"], []).append(it)
    for name in [n for _, n in PAGES]:
        rows = by.get(name, [])
        page = next((r for r in rows if r["Kind"] == "page"), None)
        secs = [r for r in rows if r["Kind"] in ("section", "explanation")]
        btns = [r for r in rows if r["Kind"] == "button"]
        orders = [r for r in rows if r["Kind"] == "policy order"]
        sets = [r for r in rows if r["Kind"] == "setting"]
        reps = [r for r in rows if r["Kind"] == "report"]
        pres = [r for r in rows if r["Kind"] == "preset"]
        if not rows:
            continue        # build 74h (to-do 323): a page the way to play does not show (Classic's Policy) has no heading
        out.append('<h2 id="sm_%s"><a href="%s">%s</a></h2>%s' % (
            esc(name.lower()), esc(page["Url"] if page else "#"), esc(name),
            '<p class="muted">%s</p>' % esc(page["Desc"]) if page and page["Desc"] else ""))
        if secs:
            out.append("<ul>%s</ul>" % "".join('<li><a href="%s">%s</a>%s</li>' % (
                esc(r["Url"]), esc(r["Text"]), (' <span class="muted">%s</span>' % esc(r["Desc"])) if r["Desc"] else "")
                for r in secs))
        if btns:
            out.append('<p><b>Buttons:</b> %s</p>' % ", ".join('<a href="%s" title="%s">%s</a>' % (
                esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in btns))
        if reps:
            out.append('<p><b>Reports:</b> %s</p>' % ", ".join('<a href="%s" title="%s">%s</a>' % (
                esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in reps))
        if pres:
            out.append('<p><b>Built-in policies:</b> %s</p>' % ", ".join('<a href="%s" title="%s">%s</a>' % (
                esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in pres))
        if orders:
            out.append('<p><b>Policy orders:</b> %s</p>' % ", ".join('<a href="%s" title="%s">%s</a>' % (
                esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in orders))
        if sets:
            out.append('<p><b>Settings:</b> %s</p>' % ", ".join('<a href="%s" title="%s">%s</a>' % (
                esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in sets))
    for wname, wurl, wwhere in WINDOWS:
        btns = by.get(wname, [])
        if btns:
            out.append('<h2 id="sm_%s">%s</h2><p class="muted">%s</p><p><b>Buttons:</b> %s</p>' % (
                esc(re.sub(r"\W+", "_", wname.lower())), esc(wname), esc(wwhere[0].upper() + wwhere[1:]), ", ".join(
                    '<a href="%s" title="%s">%s</a>' % (esc(r["Url"]), esc(r["Desc"]), esc(r["Text"])) for r in btns)))
    cols = by.get("tables", [])
    if cols:
        out.append('<h2 id="sm_columns">Column headings explained</h2><ul>%s</ul>' % "".join(
            '<li><b>%s</b> <span class="muted">%s</span></li>' % (esc(r["Text"]), esc(r["Desc"].split(": ", 1)[-1])) for r in cols))
    top = by.get("every page", [])
    if top:
        out.append('<h2 id="sm_top">The top bar of every page, and help</h2><ul>%s</ul>' % "".join(
            '<li>%s <span class="muted">%s</span></li>' % (
                ('<a href="%s">%s</a>' % (esc(r["Url"]), esc(r["Text"]))) if r.get("Url") else esc(r["Text"]), esc(r["Desc"]))
            for r in top))
    return "".join(out)


def snapshot_ui(ui):
    """drawing the pages for the index must leave the player's choices and status line as they were"""
    return copy.deepcopy(ui)
