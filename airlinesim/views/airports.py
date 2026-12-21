"""to-do 239 part 2: the airports view, moved from web.py (the server keeps the shared pieces)"""
import urllib.parse

from .. import data as D
from .. import regional as RG
from .. import util as U
from ..web import (esc, help_icon, hidden, layout, select, shown_if, table)
from .. import ways as WY
from .common import airport_text, day, queue_html


def growth_header():
    gs = D.growth_span()
    return "Growth %d-%d" % (gs[0], gs[1])


AIRPORT_SORTS = [("Name", "city name"), ("Code", "airport code"), ("Growth", "expected growth (fastest first)"),
                 ("Distance", "distance (nearest first)"),
                 # build 57 (to-do 163, Richard): by the price of landing rights there today
                 ("PriceHigh", "rights price (highest first)"), ("PriceLow", "rights price (lowest first)"),
                 # build 75b (Richard 15 Nov 2026): by market, the number the price and the map's circles follow
                 ("Market", "market (largest first)")]


HELD_SORTS = AIRPORT_SORTS[:4] + [("Market", "market (largest first)"), ("PaidHigh", "price paid (highest first)"), ("PaidLow", "price paid (lowest first)"),
                                  ("Usable", "date usable (soonest first)")]


def sort_airports(codes, how, frm, usable=None, paid=None):
    """codes in the order chosen on the Airports page; usable: {code: date usable} for sorting by date usable; paid:
    {code: price paid} for sorting your airports by what they cost (build 57, to-do 163)"""
    name = lambda c: D.airport(c)["Name"]
    if how in ("PriceHigh", "PriceLow"):
        return sorted(codes, key=lambda c: ((-1 if how == "PriceHigh" else 1) * D.landing_rights_price(c), name(c)))
    if how in ("PaidHigh", "PaidLow") and paid is not None:
        return sorted(codes, key=lambda c: ((-1 if how == "PaidHigh" else 1) * float(paid.get(c) or 0), name(c)))
    if how == "Code":
        return sorted(codes)
    if how == "Market":
        t = U.year_fraction(U.current_date())
        return sorted(codes, key=lambda c: (-D.market_size(c, t), name(c)))
    if how == "Growth":
        return sorted(codes, key=lambda c: (-D.airport_growth(c), name(c)))
    if how == "Distance":
        return sorted(codes, key=lambda c: (U.distance(frm, c) if c != frm else 0.0, name(c)))
    if how == "Usable" and usable is not None:
        return sorted(codes, key=lambda c: (usable.get(c) or [0, 0, 0], name(c)))
    return sorted(codes, key=name)


def page_airports(q, path="/airports", parts=None, facts=None):
    """the Airports page; parts (to-do 520, the Combined page): a dict that gets the page's pieces (head, choices, yours,
    queue) instead of a page; path: the page the sort boxes and buttons come back to"""
    from ..pages.airports import data_airports
    if facts is None:
        facts, _buttons = data_airports(q)
    sort, hsort = facts["sort"], facts["held_sort"]
    frm = facts["distances_from"]["id"]
    show_all = "all" in facts
    query = urllib.parse.urlencode([(k, v) for k, v in (("sort", sort), ("hsort", hsort), ("from", frm), ("all", "1" if show_all else "")) if v])
    back = path + "?" + query
    # build 57 (to-do 163, Richard): the distance column is always named by the airport in the Distances from box (never
    # "home": the box says ATL, so the column says ATL too)
    frm_name = frm
    miles_header = "Miles from " + frm_name

    def sort_form(name, opts, val, label):
        """build 57 (to-do 163): a sort box over the list it sorts; the page's other choices ride along"""
        keep = [hidden(k, v) for k, v in (("sort", sort), ("hsort", hsort), ("from", frm), ("all", "1" if show_all else ""))
                if v and k != name]
        return ('<form method="get" action="%s" class="row">%s%s %s</form>' % (path,
            "".join(keep), label, select(name, opts, val, 'onchange="this.form.submit()"')))
    sale = facts["for_sale"]
    held_sorts = [(x["sort"], x["label"]) for x in facts["held_sorts"]]
    ap_opts = [(c, D.airport_label(c)) for c in sorted(D.airport_codes(), key=lambda c: D.airport(c)["Name"])]
    # build 104 (Richard 4 Dec 2026, manual comments 2): a short heading; the explanatory lines are behind [?] buttons
    # (resting the pointer on one shows its text, pressing it opens a box with Close). The page keeps its layout when a
    # choice is made: both choice boxes are always there, each showing what was chosen, and its button turns to Cancel.
    ub = facts["usable_if_bought"]
    dm = facts["rights_delay_months"]
    dt = facts.get("draft_turn")
    lines = ["One airport per airline per month; delay if bought now: %d month%s." % (dm, "" if dm == 1 else "s")]
    if not ub["after_end"]:
        lines.append("Rights bought today: usable from %s (a wait of %d month%s, the same for every airline).%s" % (
            day(ub["date"]), ub["wait_months"], "" if ub["wait_months"] == 1 else "s",
            (" Bought next month, the wait is %d months." % ub["wait_next_month"]) if ub["wait_next_month"] > ub["wait_months"] else ""))
    lines.append("Draft: on the 1st of each month the airlines buy landing rights in a new random order. " + (
        ("A purchase you queue today is made at your turn; an airport marked 1 slot left goes to you only if no airline "
         "before you takes it, so you may also queue a second choice." if dt and dt["position"] > 1 else
         "A purchase you queue today is made at your turn.") if facts["draft_day"] else
        "A purchase you queue now is made at the end of the day."))
    lines.append("Market: the airport's people (thousands) times their income to the power 1.5 (as travel grows with income), "
                 "1,000 being a million people at the 1946 US income; the map's circles and the rights price follow it. A "
                 "route's traffic depends on the markets at both ends and the distance: Try a route gives it for any pair.")
    rg = facts.get("regional")
    if rg:
        # build 54 (to-do 128): a Regional game sells only inside the airline's territory and at the shared ports
        lines.append("Regional game: your territory is %s (%s); the airports for sale are those inside it and the shared "
                     "ports, marked ⇄ (%s; %d slots each, open to every airline, where passengers may change airline)." % (
                         rg["territory"], ", ".join(rg["regions"]), ", ".join(a["id"] for a in rg["shared_ports"]), rg["shared_slots"]))
    out = ['<h2 style="display:flex;align-items:center">Landing rights%s</h2>' % help_icon(
        "rights_help", "Landing rights", "".join("<p>%s</p>" % esc(x) for x in lines), "\n\n".join(lines)),
           # build 57 (to-do 163): the airport distances are measured from, for every list on the page (and the distance
           # sorts); each list has its own sort box above it, and a choice applies at once (no Sort button)
           '<div class="row">' + sort_form("from", ap_opts, frm, "Distances on this page from").replace(
               "</form>", help_icon("from_help", "Distances from", "<p>The <i>Miles from</i> columns and the distance sorts "
                                    "use this airport.</p>", "The Miles from columns and the distance sorts use this airport.")
               + "</form>", 1) + '</div>']
    if ub["after_end"]:
        # to-do 361 (naive-bot W and X, 14 Nov 2026): say so before buying, not after
        out.append('<div class="alert">\u26a0 Landing rights bought now become usable on %s, after this game ends on %s: '
                   'no route could use them. Buying them still costs their price; in net worth they count only at the bank\'s bid.</div>' % (day(ub["date"]), day(ub["game_end"])))

    def label(a):
        # the city name first, so typing its first letter picks it whatever the sort (a list picks by the start of a line);
        # the price right after it, so it shows in a narrow list; the distance without "from NYC" (the Distances on this
        # page from box says it once); market and growth last
        return "%s (%s)  %s%s  %s mi  market %s  growth %s%s" % (
            a["name"], a["id"], U.fmt_money(a["rights_price"]), " ⇄ shared" if a["shared"] else "", "{:,}".format(a["miles"]),
            "{:,}".format(a["market"]), a["growth_label"],
            # build 74r (to-do 370): in words, not colour
            "  1 slot left" if a["slots_left"] == 1 else "")
    can = facts["can_buy"]
    active = not can.startswith("choose an active airline")
    first_q, second_q, got = facts.get("first_queued"), facts.get("second_queued"), facts.get("bought_this_month")
    opts = [(a["id"], label(a)) for a in sale]

    w_lab, w_sel = 'style="display:inline-block;width:10em"', 'style="width:36em;max-width:52vw"'

    def choice_row(name, field, q, open_, shown):
        """one choice row: its name and its list. With a purchase queued, the list shows it (fixed) with Cancel beside it
        (the Cancel form is written after the rows' form, which the button names); closed, the list is greyed and shows
        `shown`. Richard 8 Dec 2026: the rows carry no buttons; one row under them holds the button or the message"""
        if q:
            sel = '<select disabled %s><option selected>%s</option></select>' % (w_sel, esc(airport_text(q)))
            return ('<div class="row card"><span %s>%s</span> %s <button form="cxl_%s">Cancel</button> <span class="muted">'
                    'queued</span></div>' % (w_lab, name, sel, esc(q["qid"]), ))
        if not open_:
            return ('<div class="row card muted"><span %s>%s</span> <select disabled %s><option>%s</option></select></div>'
                    % (w_lab, name, w_sel, esc(shown)))
        sel = select(field, [("", "choose an airport")] + [
            o for o in opts if not (first_q and o[0] == first_q["id"]) and not (second_q and o[0] == second_q["id"])], attrs=w_sel)
        return '<div class="row card"><span %s>%s</span> %s</div>' % (w_lab, name, sel)
    n_head = len(out)
    if not active:
        out.append("<p>Choose an active airline under Acting as.</p>")
    else:
        out.append(sort_form("sort", AIRPORT_SORTS, sort, facts["for_sale_heading"] + ", sorted by"))
        first_open = can == "may buy" and not first_q
        second_open = bool(facts.get("second_choice_open") and not second_q)
        # build 104c (to-do 519): the open lists are one form, so an airport chosen in the First choice list is never lost
        # when the second is sent; Richard 8 Dec 2026: three rows, the two lists and one row with the button or a message
        first_row = choice_row("First choice", "code", first_q, first_open, airport_text(got) if got and not first_q else "choose an airport")
        sec_text = ("Bought only if your first choice is full at your turn in the draft on the 1st of a month, when an "
                    "airline before you takes its last slot. You need not use it. With no first choice, it is bought as one. "
                    "It can be chosen only on the 1st of a month.")
        second_row = choice_row("Second choice" + help_icon("second_help", "Second choice", "<p>%s</p>" % esc(sec_text), sec_text),
                                "code2", second_q, second_open, "choose an airport")
        if first_open and second_open:
            third = ('<button data-key="y" title="buys your first choice and queues your second choice; either list may be left '
                     'at choose an airport (key Y)">Submit choices</button>')
        elif first_open:
            third = '<button data-key="y" title="key Y">Buy</button>'
        elif second_open:
            third = '<button data-key="y" title="key Y">Queue second choice</button>'
        elif got and not first_q:
            third = '<span class="muted">Bought this month: %s</span>' % esc(airport_text(got))
        elif can.startswith("waiting: "):
            third = '<span class="muted">Waiting: %s</span>' % esc(can[len("waiting: "):])
        else:
            third = ""
        if second_q and not first_q and not got:
            third += ' <span class="muted">With no first choice, your second choice is bought at your turn in the draft.</span>'
        # Richard 21 Dec 2026 (Combined page: the choices grew when they were queued and shrank the next day, moving
        # Your airports under them): the button row is always there, a button's height whatever it holds (an unseen
        # button with no width keeps the height when the row holds a message or nothing)
        third = ('<button type="button" disabled aria-hidden="true" tabindex="-1" style="visibility:hidden;width:0;padding-left:0;'
                 'padding-right:0;border-left:0;border-right:0;margin:0;overflow:hidden">&#8203;</button>' + third)
        send = '<div class="row" style="padding:2px 12px 6px"><span %s></span> %s</div>' % (w_lab, third)
        out.append('<form method="post" action="/action" id="rights_choices" style="margin:0">%s%s%s%s%s</form>' % (
            hidden("do", "buy_rights"), hidden("back", back), first_row, second_row, send)
            + "".join('<form method="post" action="/action" id="cxl_%s" hidden>%s%s%s</form>' % (
                esc(x["qid"]), hidden("do", "cancel"), hidden("qid", x["qid"]), hidden("back", back)) for x in (first_q, second_q) if x))
    n_choices = len(out)
    if active:
        rows = [{"Code": a["id"], "Airport": a["name"] + (" ⇄ shared" if a["shared"] else ""), "Country": a["country"],
                 "Rights price": a["rights_price"], "Market": a["market"], "Slots left": a["slots_left"], growth_header(): a["growth_label"],
                 miles_header: a["miles"]} for a in sale]
        # build 104 (Richard 4 Dec 2026, manual 2-e): the table of airports for sale is behind [Show table] at first
        out.append(shown_if("airports_for_sale", "Airports for sale", table(rows, filters=True), button=True))
    full = facts.get("full") or []
    if active and full:
        # to-do 353 (naive-bot tests): say which airports are missing from the list, and why
        # build 74zb (Richard 14 Nov 2026): the list behind a button
        out.append(shown_if("airports_not_for_sale", "%d airport%s where every landing-right slot is taken" % (
            len(full), "" if len(full) == 1 else "s"),
            '<p class="muted">Not for sale: %d airport%s where every landing-right slot is taken (%s). A slot frees up '
            'when its airline sells it.</p>' % (len(full), "" if len(full) == 1 else "s", esc("; ".join(
                "%s (%s): %s" % (a["name"], a["id"], ", ".join(h["name"] for h in a["holders"])) for a in full))),
            labels=("List airports not for sale", "Hide airports not for sale")))
    n_yours = len(out)
    out.append("<h3>Your airports</h3>" + sort_form("hsort", held_sorts, hsort, "Sorted by"))
    rows = []
    for a in facts["yours"]:
        if a["home"]:
            rows.append({"Code": a["id"], "Airport": airport_text(a) + " (home base)", "Paid": "free (home base)", "Bought": "-", "Usable from": "-",
                         "Status": "usable", growth_header(): a["growth_label"], miles_header: a["miles"]})
        else:
            rows.append({"Code": a["id"], "Airport": airport_text(a), "Paid": a["paid"], "Bought": day(a["bought"]),
                         "Usable from": day(a["usable_from"]), "Status": "usable" if a["usable"] else "pending",
                         growth_header(): a["growth_label"], miles_header: a["miles"]})
    if parts is not None:
        # to-do 520: the Combined page's pieces; Your airports in four short columns (the Airports page has them all)
        parts["head"] = "".join(out[:n_head])
        parts["choices"] = "".join(out[n_head:n_choices])
        parts["yours_sort"] = sort_form("hsort", held_sorts, hsort, "Your airports, sorted by")
        parts["yours"] = table([{"Code": a["id"], "Airport": a["name"] + (" (home)" if a["home"] else ""),
                                 # the date it became or becomes usable, so a click on the heading sorts by it
                                 # (the home base: the game's first day); "(p)" marks one still pending (not usable yet)
                                 "Usable from": day(a["usable_from"]) + ("" if a["home"] or a["usable"] else " (p)"),
                                 "Miles": a["miles"]} for a in facts["yours"]])
        parts["queue"] = queue_html(facts["queue"], back)
        return parts
    out.append(table(rows))
    bought = [a for a in facts["yours"] if not a["home"]]
    if bought and WY.shown("airports.sell_slot"):     # build 104: auctions are not in Classic
        out.append('<form method="post" action="/action" class="row">%s%sSell a slot by auction: %s <button>Put up for auction</button></form>' % (
            hidden("do", "sell_slot"), hidden("back", back), select("code", [("", "choose")] + [(a["id"], airport_text(a)) for a in bought])))
    out.append(queue_html(facts["queue"], back))
    out.append('<form method="get" action="/airports" class="row">%s%s%s<label><input type="checkbox" name="all" value="1"%s onchange="this.form.submit()"> '
               'Show all airports (prices, growth, slots, holders), in the order chosen for airports for sale</label></form>' % (
                   hidden("sort", sort), hidden("hsort", hsort), hidden("from", frm), " checked" if show_all else ""))
    if show_all:
        rows = [{"Code": a["id"], "City": a["name"], "Country": a["country"],
                 # to-do 263 (Richard 13 Nov 2026): a fuel stop's few people round to 0 thousand: "under 1", not 0
                 "Population (k)": a["population_k"] if round(a["population_k"]) else "under 1", "Income": "%.2f" % a["income"],
                 "Market (k)": a["market_k"] if round(a["market_k"]) else "under 1",
                 growth_header(): a["growth_label"],
                 "Rights price": a["rights_price"], "Slots used": a["slots_used"],
                 "Holders": ", ".join(h["name"] for h in a["holders"]),
                 miles_header: a["miles"],
                 "Open": "yes" if a["open"] else "from %d" % a["opens"]} for a in facts["all"]]
        out.append(table(rows))
    return layout("airports", "Airports", "".join(out))


def ordinal(n):
    """build 74r: 1st, 2nd, 3rd, 4th ... 11th, 12th, 13th, 21st"""
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def sale_heading(p):
    """build 71a (to-do 238, Richard 9 Nov 2026): in a Regional game the list of airports for sale says what limits it"""
    t = RG.territory_of(p)
    if not t:
        return "Airports for sale"
    # several territories are written as on the rest of the page, home first: North America + Europe
    return "Airports for sale (available to %s in %s, plus the shared ports)" % (U.player_name(p), t)
