"""to-do 431 (Richard, 20 Nov 2026): the Dashboard's facts: the panels a player may put on it (every page and report the
way to play shows), the panels it starts with, and how often the panels follow the clock. Which panels are on it, their
sizes and their own settings are kept in the browser, not in the game, so changing them never touches the clock"""

BUTTONS = ()

UPDATE_SECONDS = (1, 2, 5, 10, 30)
OUTLOOK_PANEL = "/routes?only=outlook"
WINDOW_NAME = "asimDashboard"     # to-do 475: the Dashboard's own window, opened again (not a second one) by its name
DEFAULT_UPDATE = 2
# Richard: "close to what I'm looking for": the map, a graph (net worth history) and a table (all airlines)
DEFAULT_PANELS = (("/map", "full", 700), ("/reports?report=History", "half", 480), ("/reports?report=Airlines", "half", 480))


def panel_choices():
    """[{"url", "name"}]: each page of the menu and the Utilities the way to play shows (not the Dashboard itself, nor
    the Site map), then each report"""
    from .. import web as WB, ways as WY
    out = []
    for key, label in list(WB.PAGES) + list(WB.UTILITY_PAGES):
        if key in ("dashboard", "sitemap") or not WY.page_shown(key):
            continue
        out.append({"url": "/" + key, "name": label})
        if key == "routes":
            # to-do 475 (Richard 27 Nov 2026): the Route outlook alone, worked out once a month away from the clock
            out.append({"url": OUTLOOK_PANEL, "name": "Route outlook (worked out once a month; the clock does not wait)",
                        "by": "month"})
        if key == "reports":
            out.extend({"url": "/reports?report=" + k, "name": "Report: " + label2} for k, label2 in WB.REPORT_LIST)
    return out


def settle_words():
    """how often the passengers are settled now: Flow mode by the week or by the month, else each day"""
    from ..state import S
    from ..flow import mode as FM
    if (S.config or {}).get("PassengersBy") == "flow":
        return "now by the %s, in Flow mode" % FM.period_kind()
    return "now each day"


def data_dashboard(q):
    from .. import util as U, simulation as SIM
    choices = panel_choices()
    urls = {c["url"] for c in choices}
    return {"date": U.date_string(SIM.game_date()), "choices": choices,
            "defaults": [{"url": u, "width": w, "height": h} for u, w, h in DEFAULT_PANELS if u in urls or u.split("?")[0] in urls],
            "update_seconds": list(UPDATE_SECONDS), "default_update": DEFAULT_UPDATE,
            "settle_words": settle_words(), "window": WINDOW_NAME,
            # to-do 475: /dashboard?add=<a panel's address> adds that panel once (the Routes page's link to the outlook panel)
            "add": q.get("add") if q.get("add") in urls else None}, BUTTONS
