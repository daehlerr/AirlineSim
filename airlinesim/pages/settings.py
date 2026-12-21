"""to-do 239: the Settings page's facts: every setting, this game's value, the value for new games, its explanation"""
from ..state import S
from .. import data as D
from ..api import W

BUTTONS = ("settings_game", "settings_next", "settings_reset_game", "settings_reset_next", "fuel_check", "fuel_update",
           "fuel_link", "labor_check", "labor_update", "labor_link", "rates_check", "rates_update", "rates_link", "engine_set", "engine_cores", "engine_compare")


def data_settings(q):
    from .. import settings as SET
    w = W()
    cur, base = SET.flat(S.config), SET.flat(D.default_config())
    nxt = w.UI.get("config_next") or {}
    keys = list(base) + [k for k in cur if k not in base]
    rows = []
    for k in keys:
        own, _grp = SET.explain(k)
        rows.append({"setting": k, "group": k.split(".")[0], "this_game": cur.get(k), "in_this_game": k in cur,
                     "differs_from_config": k in cur and k in base and cur[k] != base[k],
                     "new_games": nxt.get(k, base.get(k)), "changed_for_new_games": k in nxt,
                     "config_json": base.get(k), "in_config_json": k in base, "fixed_at_start": SET.new_game_only_q(k),
                     "game_page_box": SET.GAME_PAGE.get(k), "explanation": own or None})
    groups = {}
    for k in keys:
        top = k.split(".")[0]
        gx = SET.explanations().get(top, ("", ""))
        if gx[0] == "(group)" and gx[1]:
            groups[top] = gx[1]
    from .. import cppengine as ENG
    # to-do 452, step 6: which engine plays the days (C++ or Python), in words, with the reason when it is Python
    return {"may_change": w.admin_q(), "settings": rows, "groups": groups, "fuel": fuel_facts(), "labor": labor_facts(), "rates": rates_facts(),
            "engine": ENG.status(), "engine_cores": ENG.cores_status()}, BUTTONS


def fuel_facts():
    """build 79 (to-dos 458 and 459): the historical fuel prices, their sources and the last check of each link"""
    from .. import datafeeds as DF
    src = DF.sources()["FuelPrices"]
    tbl = S.data.get("Fuel") or {}
    return {"followed": D.fuel_history_q(), "first_year": min(tbl) if tbl else None, "last_year": max(tbl) if tbl else None,
            "price_now": D.fuel_price(D.current_year()) if tbl and (S.clock or {}).get("Date") else None,
            "links": [{"name": k, "what": DF.LINK_WORDS[k], "url": v, "original": DF.DEFAULT_LINKS[k],
                       "checked": src["Checked"].get(k)} for k, v in src["Links"].items()]}


def rates_facts():
    """federation stage F1: the interest rates by year, their sources and the last check of each link"""
    from .. import datafeeds as DF
    from .. import rates as RT
    src = DF.sources()["InterestRates"]
    t = RT.tables()
    yr = D.current_year() if (S.clock or {}).get("Date") else None
    return {"series": [{"name": k, "what": RT.WORDS[k], "first_year": min(t[k]) if t[k] else None,
                        "last_year": max(t[k]) if t[k] else None,
                        "now": RT.rate(k, yr)[0] if yr is not None else None,
                        "now_words": RT.rate(k, yr)[1] if yr is not None else ""} for k in RT.KINDS],
            "valuing": RT.VALUING,
            "links": [{"name": k, "what": DF.RATE_WORDS[k], "url": v, "original": DF.RATE_LINKS[k],
                       "checked": src["Checked"].get(k)} for k, v in src["Links"].items()]}


def labor_facts():
    """build 80 (to-do 460): the airlines' pay by year, its sources and the last check of each link"""
    from .. import datafeeds as DF
    src = DF.sources()["LaborCost"]
    tbl = S.data.get("Labor") or {}
    return {"followed": D.labor_history_q(), "first_year": min(tbl) if tbl else None, "last_year": max(tbl) if tbl else None,
            "share": float((S.config.get("Economy") or {}).get("LaborShare", 0.7)),
            "links": [{"name": k, "what": DF.LABOR_WORDS[k], "url": v, "original": DF.LABOR_LINKS[k],
                       "checked": src["Checked"].get(k)} for k, v in src["Links"].items()]}
