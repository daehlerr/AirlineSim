"""to-do 239 part 2: the Way to play page's facts: the three ways, what each one says, and the way chosen now (None: not
chosen yet, the start page the first time the program opens). Choosing one is the set_way action. To-do 247 (Richard 11
Nov 2026): the settings a new game takes in each way; to-do 249: the seed for new games in Classic and the Enhanced Game
(the way_seed action)."""
from ..api import W
from .. import data as D
BUTTONS = ("set_way", "way_seed")


def new_game_settings(w):
    """to-do 247: what a new game started now would take in way w: the Game page's and data/config.json's settings as that
    way applies them (web.new_game_config)"""
    from .. import ways as WY
    web = W()
    old = WY.chosen()
    WY.set_way(w)
    try:
        c = web.new_game_config()
        # as web.new_game_seeds says (not called: it would use up a Play this seed again)
        ts = web.test_seed()[0]
        if ts:
            seed = "test %d" % ts
        elif not WY.shown("game.seeds"):
            seed = str(web.UI["way_seed"]) if web.UI.get("way_seed") else "clock"
        else:
            seed = "clock" if web.UI.get("seed_mode") == "random" else str(web.UI.get("seed") or
                                                                           D.default_config().get("RandomSeed"))
        shows_start = WY.shown("game.start_date")     # to-do 427: Classic too
        regional = WY.shown("players.territory") and web.UI.get("territory_mode") == "Regional"
    finally:
        WY.set_way(old)
    return {"start": [1946, 1, 1] if not shows_start or not web.UI.get("start_date") else web.UI.get("start_date"),
            "starting_cash": c.get("StartingCash"), "starting_aircraft": c.get("StartingAircraft"),
            "game_type": "Regional" if regional else "Global",
            "other_airlines_strength": (c.get("OtherAirlines") or {}).get("Strength"),
            "taxes": bool((c.get("Taxes") or {}).get("On")),
            "fleet_limit": c.get("MaxFleetSize") or None,
            "layout_studies": bool((c.get("MarketStudy") or {}).get("LayoutStudies")),
            "passengers_by": c.get("PassengersBy", "day"),
            "seed": seed}


def data_way(q):
    from .. import ways as WY
    web = W()
    return {"chosen": WY.chosen(), "first_time": WY.chosen() is None,
            # to-do 258: the program has just started and asks again, the way chosen last marked
            "start_of_run": q.get("start") == "1",
            "ways": [{"way": w, "label": WY.LABEL[w], "line": WY.LINE[w], "chosen": w == WY.chosen(),
                      "new_game": new_game_settings(w)} for w in WY.WAYS],
            "seed": {"mode": "fixed" if web.UI.get("way_seed") else "clock", "seed": web.UI.get("way_seed")}}, BUTTONS
