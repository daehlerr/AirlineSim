"""to-do 239: the Game page's facts: players, game type, aircraft types, end, new game, saves, switches, this game"""
from ..state import S, ROOT
from .. import BUILD
from .. import util as U
from .. import data as D
from .. import turns as TT
from ..api import ref, iso, money, airport_ref, airline_ref, text_of, W

BUTTONS = ("save_players", "territory_mode", "setup_types", "setup_again", "setup_keep", "add_types", "set_end_year",
           "new_game", "save", "export", "load", "autosave", "stop_on", "beep", "weekly", "taxes", "connest", "used_on", "close_idle", "join_start", "debug",
           "analysis", "export_claude", "position_show", "position_check", "position_save", "position_from_game",
           "position_delete", "take_turns")

LARGEST_TEXT = "Largest market in the player's region"     # to-do 255 (Richard, 12 Nov 2026): Home base choice



def type_card(t):
    """Richard 19 Nov 2026 (hovering a type on the Game page in mid-game showed nothing): a catalogue type's performance and
    its costs at this year's prices, as the Aircraft details window gives them: {"release", "last_sale", "range", "speed",
    "units", "role", "useful_life", "price_now", "hourly_cost", "departure_cost", "ownership_a_month", "year"}. Worked out
    from the catalogue, so a type the game does not offer yet has one too"""
    from .. import simulation as SIM
    c = D.catalogue()[t]
    yr = U.current_year() if SIM.game_loaded_q() else c["Release"]
    ratio = D.cpi_value(max(yr, c["PriceYear"])) / D.cpi_value(c["PriceYear"])
    scale = ratio * (1 + U.cfg("Aircraft", "IndirectCostFactor"))
    price = float(round(c["Price"] * ratio))
    return {"release": c["Release"], "last_sale": c.get("LastSale"), "range": c["Range"], "speed": c["Speed"],
            "units": c["Capacity"], "role": c.get("Role") or "long", "useful_life": c.get("UsefulLife", 30),
            "price_now": price, "hourly_cost": round(D.hourly_cost_of(c, yr), 2),
            "departure_cost": round(c["DepartureCost"] * scale, 2),
            "ownership_a_month": round(U.cfg("Aircraft", "MonthlyFixedCostFraction") * price, 2), "year": yr}

def data_game(q):
    from .. import simulation as SIM
    from .. import regional as RG
    from .. import policy as POL
    from .. import fleetcheck as FC
    from .. import saveload as SL
    from .. import weekly as WK
    from .. import taxes as TX
    from .. import pricing as PR
    from .. import debugcheck as DBG
    from .. import positions as POS
    from .. import actions as A
    w = W()
    p = w.ensure_player()
    UI = w.UI
    lines = []
    for x in U.player_ids():
        dl = S.players[x].get("Dips") or []
        if dl:
            dp = dl[-1]
            pl_x = S.players[x]
            lines.append({"kind": "below_zero", "airline": airline_ref(x), "date": iso(dp["Date"]), "cash": money(dp["Cash"]),
                          "cause": dp["Cause"], "times": len(dl), "still_below": "RedDeadline" in pl_x,
                          "deadline": iso(U.civil_from_days(pl_x["RedDeadline"])) if "RedDeadline" in pl_x else None})
    for x in U.player_ids():
        if S.players[x].get("StrandedSince") and x != p:
            lines.append({"kind": "stranded", "airline": airline_ref(x), "text": text_of(w.stranded_line(x)),
                          "since": iso(U.civil_from_days(S.players[x]["StrandedSince"])), "why": S.players[x].get("StrandedWhy", ""),
                          "fix": SIM.stranded_fix(x)})
        if FC.state(x) and x != p:
            lines.append({"kind": "fleet_check", "airline": airline_ref(x), "text": FC.red_line(x)})
    players = []
    for x in U.player_ids():
        pl = S.players[x]
        players.append({"airline": airline_ref(x), "in_this_game": True, "symbol": w.symbol_of(x), "name": pl["Name"],
                        "type": pl["Type"], "bankrupt": bool(pl.get("Bankrupt")), "months": w.months_of(x),
                        "months_from_end_of_today": w.months_of(x) != pl["OptimizeEvery"],
                        "policy_at_start": pl.get("StartPolicy", ""), "policy_now_note": text_of(w.policy_now_note(x, pl)),
                        "policy_now": _policy_now(x, pl),
                        "territory_choice": w.table_territory(x), "territory_this_game": RG.territory_of(x) or None,
                        "home": airport_ref(U.home_base(x))})
    for x in w.extra_ids():
        r = w.extra_row(x)
        players.append({"airline": {"id": x, "name": r["Name"]}, "in_this_game": False, "name": r["Name"],
                        "type": r["Type"], "months": r["OptimizeEvery"], "policy_at_start": r["StartPolicy"],
                        "territory_choice": r["Territory"], "strict_cabotage": r.get("StrictCabotage", False)})
    out = {"lines": lines,
           "players": players, "player_types": list(w.PLAYER_TYPES),
           "policies_at_start": [""] + list(POL.preset_names()),
           "territory_mode": w.territory_mode(), "territories": list(RG.territories()),
           "game_type_line": text_of(w.game_type_line()),
           "setup_pending": text_of(w.setup_pending_html()) or None,
           "not_started": SIM.game_loaded_q() and w.game_not_begun_q(),
           # build 74x (to-do 381): Take turns, offered when the game has two or more human airlines
           "take_turns": {"shown": SIM.game_loaded_q() and len(TT.humans()) >= 2, "on": bool(TT.setting().get("On")),
                          "length": TT.length(), "lengths": [[k, TT.LENGTH_LABELS[k]] for k in TT.LENGTHS]}}
    cat = D.catalogue()
    order = sorted(cat, key=lambda x: (cat[x]["Release"], x))
    out["aircraft_types"] = [{"type": ref("type", x), "in_game": x in S.data["AircraftTypes"], "release": cat[x]["Release"],
                              "last_sale": cat[x].get("LastSale"), "card": type_card(x)} for x in order]
    out["end"] = {"date": iso(S.config["EndDate"]), "year": S.config["EndDate"][0], "game_over": SIM.game_over_q()}
    out["new_game"] = {"home": ({"ref": "choice", "id": "largest", "name": LARGEST_TEXT} if S.config.get("HomeChoice") == "largest"
                                else airport_ref(S.config["HomeBase"])), "home_largest": LARGEST_TEXT, "end_year": S.config["EndDate"][0],
                       "start": UI.get("start_date") or "%04d-%02d-01" % tuple(D.default_config()["StartDate"][:2]),
                       "start_fleet": str(UI.get("start_fleet") or "auto"), "position": UI.get("start_position", ""),
                       "positions": list(POS.names()), "next_game": text_of(w.start_line()),
                       "seed_mode": UI.get("seed_mode", "specified"), "world_seed_mode": UI.get("world_seed_mode", "specified"),
                       "airports": [airport_ref(c) for c in sorted(D.airport_codes(), key=lambda c: D.airport(c)["Name"])]}
    out["new_game"]["markets"] = home_markets(w, out["new_game"]["start"])
    out["saves"] = {"name": UI.get("savename", "MyGame"), "last_name": UI.get("savename"), "saved_games": list(SL.saved_games()),
                    "autosave": bool(UI.get("autosave", True)), "auto_kept": SL.AUTO_KEPT}
    stops = w.stop_settings(p)
    # to-do 250 (Richard 11 Nov 2026): no boxes for policy events where the way has no policies (Classic)
    out["stops"] = [{"stop": k, "label": SIM.STOP_LABELS[k], "on": bool(stops[k])} for k in w.STOP_DEFAULTS
                    if w.WY.page_shown("policy") or k not in SIM.POLICY_STOPS]
    from .. import advice as ADV
    out["switches"] = {"route_advice": ADV.on(), "beep": bool(UI.get("beep", True)), "weekly": bool(S.config.get("WeeklySplit", True)),
                       "weekly_state": WK.state_text(), "taxes": TX.on_q(), "tax_rate": TX.rate(U.current_year()),
                       "connest": PR.connecting_in_estimates_q(), "change_planes": A.change_planes_q(),
                       "debug": DBG.enabled()}
    from .. import usedmarket as UM
    from .. import auctions as AU
    out["switches"].update({"used": UM.on_q(), "used_months": UM.months(), "close_idle": AU.close_idle_on_q(),
                            "close_idle_months": AU.close_idle_months()})       # build 89 (to-dos 472, 473)
    from .. import airlines as AL
    out["switches"]["join_start"] = AL.join_start()      # to-do 488: an airline switched on during the game
    from ..flow import mode as FM
    out["switches"]["flow"] = {"mode": "flow" if FM.on_q() else "day", "period": FM.period_kind(),
                               "policies": FM.policy_every(), "state": FM.state_text(), "last": FM.last_text(),
                               "second_choices": FM.second_choices_q(), "decisions": FM.decisions_kind(),
                               "decisions_choice": (S.config or {}).get("FlowDecisions") if (S.config or {}).get("FlowDecisions") in FM.DECISIONS else "auto",
                               "round_factor": float(S.config.get("FlowRoundFactor", FM.ROUND_FACTOR))}
    try:
        from .. import analysis as AN
        out["switches"]["analysis"] = bool(AN.on_q())
    except Exception:
        pass
    out["this_game"] = {"game_type": "Regional" if RG.on_q() else "Classic", "home": airport_ref(U.home_base(p)),
                        "start": iso(S.config["StartDate"]), "end": iso(S.config["EndDate"]),
                        # to-do 263 (Richard 13 Nov 2026): None when the save has no seed, never a default 0
                        "seed": int(S.config["RandomSeed"]) if S.config.get("RandomSeed") else None,
                        "seed_from_clock": S.config.get("SeedChoice") == "random", "seed_choice": S.config.get("SeedChoice"),
                        "world_seed": (int(S.config["WorldSeed"]) if S.config.get("WorldSeed") else "none")
                        if D.world_mode() != "off" else None,
                        "world": D.world_label(), "acting_type": S.players[p]["Type"],
                        "aircraft_types": sorted(D.aircraft_type_names(), key=lambda t: (D.aircraft_type(t)["Release"], t)),
                        "acting_as": airline_ref(p), "build": BUILD, "folder": ROOT}
    out["setup"] = setup_facts()
    for row in players:
        if row["in_this_game"]:
            row["strict_cabotage"] = bool(w._remembered_cabotage(row["airline"]["id"]))
    out["claude_question"] = UI.get("claude_question") or ""
    out["claude_exported"] = UI.get("claude_exported") or ""
    return out, BUTTONS


def _policy_now(x, pl):
    """the policy airline x plays in the game in progress when it is not its policy at start (None: the same, or bankrupt)"""
    from .. import policy as POL
    if pl.get("Bankrupt"):
        return None
    now = POL.policy_base(x).get("Name") or ("Off" if POL.all_off_q(x) else "unnamed")
    start = pl.get("StartPolicy") or ("Autopilot" if pl["Type"] == "Computer" else "Off")
    return None if now == start else now


def home_markets(w, start):
    """build 74h (to-do 317, Richard 13 Nov 2026: "I like showing market size beside every home choice in a shuffled world"):
    each airport's market at the next game's start (data.market_size's measure: people in thousands times income^1.5, 1,000 =
    a million people at the 1946 US income) in each world the World box offers, dealt with the world seed the next game
    will take (web.next_world_seed)"""
    try:
        yr = int(str(start)[:4])
    except ValueError:
        yr = D.default_config()["StartDate"][0]
    seed = w.next_world_seed()
    fixed = w.new_game_config().get("WorldFixed", [])
    return {"world": w.UI.get("world", "off"), "world_seed": seed, "year": yr,
            "by_world": {m: {c: round(v) for c, v in D.preview_markets(m, seed, yr, fixed).items()} for m in D.WORLD_MODES}}


def setup_facts():
    """to-do 239 (Richard 11 Nov 2026: the Game page's set-up panels in the interface too): what the boxes for the next new
    game show (start, starting position, seeds and world, aircraft types, territories, fleet limits per territory), the game
    type the Players table gives, a set-up change waiting, and the analysis record's switch. Only reads."""
    from .. import positions as POS
    from .. import regional as RG
    from .. import simulation as SIM
    from .. import analysis as AN
    w = W()
    UI = w.UI
    base = D.default_config()
    # the next new game, as the Start date box, Aircraft at start and the Starting position list give it
    ps = w.remembered_players() or base["Players"]
    gt, ps = w.new_game_players(ps)
    try:
        pl = w.start_plan(ps, gt)
        nxt = {"error": None, "date": iso(pl["Date"]), "aircraft": pl["Aircraft"], "era_type": pl["Era"],
               "cash": money(pl["Cash"]), "standard": bool(pl["Standard"]), "airlines_in_position": bool(pl["Airlines"]),
               "position": UI.get("start_position", "")}
    except ValueError as e:
        nxt = {"error": str(e)}
    # the Starting positions editor
    names = list(POS.names())
    cur = UI.get("position_edit") or (names[0] if names else "")
    text, draft = UI.get("position_draft"), True
    if text is None:
        draft = False
        text = POS.read_text(cur) if cur in names else None
    if text is None:
        text = ("name = Jets arrive 1965\ndate = 1965-01-01\ncash = auto\naircraft = auto\npay = off\n"
                "# Player 1: home ATL; rights BOS, NYC, CHI; fleet 2 Electra, 1 B707; cash 3000000\n")
    # fleet limits per territory (the Analytical Tool, new Regional games), and this game's
    tl = UI.get("terr_limits") if isinstance(UI.get("terr_limits"), dict) else {}
    now = (S.config.get("Regional") or {}).get("TerritoryFleetLimits") if RG.on_q() else None
    if isinstance(now, dict):
        lim = lambda n: None if n >= 10 ** 9 else n
        game_limits = {"kind": "per_territory", "airlines": [{"airline": airline_ref(x), "limit": lim(A_max(x))}
                                                             for x in U.player_ids() if S.players[x]["Type"] != "Inactive"]}
    elif RG.on_q():
        game_limits = {"kind": "one_for_all", "limit": A_max(None)}
    else:
        game_limits = {"kind": "global"}
    # the aircraft types: the catalogue, the ticks kept for new games, and the types every game must have
    cat = D.catalogue()
    order = sorted(cat, key=lambda t: (cat[t]["Release"], t))
    catalogue = [{"type": ref("type", t), "release": cat[t]["Release"], "last_sale": cat[t].get("LastSale"),
                  "speed": cat[t]["Speed"], "range": cat[t]["Range"], "units": cat[t]["Capacity"],
                  "role": cat[t].get("Role") or "long", "useful_life": cat[t].get("UsefulLife", 30),
                  "classic": t in D.CLASSIC_TYPES, "card": type_card(t)} for t in order]
    out = {"next_game": nxt, "era_total": POS.ERA_TOTAL,
           "position_editor": {"names": names, "editing": cur, "text": text, "unsaved_draft": draft,
                               "save_game_as": "Game %04d-%02d" % tuple(U.current_date()[:2])},
           "fleet_limits": {"territories": [{"territory": t, "limit": tl.get(t) or None} for t in RG.territories()],
                            "this_game": game_limits},
           "seeds": {"seed_mode": UI.get("seed_mode", "specified"), "seed": int(UI.get("seed", base["RandomSeed"])),
                     "world": UI.get("world", "off"), "world_seed_mode": UI.get("world_seed_mode", "specified"),
                     "world_seed": int(UI.get("world_seed", base.get("WorldSeed", 1))),
                     "other_airlines_strength": float(UI["oa_strength"]) if UI.get("oa_strength") is not None
                     else float((base.get("OtherAirlines") or {}).get("Strength", 0)),
                     "test_games_seed": base["RandomSeed"], "world_fixed": list(base.get("WorldFixed", []))},
           "aircraft_catalogue": catalogue, "classic_twelve": list(D.CLASSIC_TYPES), "standard_types": list(D.DEFAULT_TYPES),
           "types_for_new_games": sorted(set(UI.get("aircraft_offered") or D.offered_setting(base))),
           "types_always": sorted(D.required_types(base)),
           "territories": [{"territory": t, "hub": RG.hub(t)} for t in RG.territories()],
           "regional": {"shared_ports": list(RG.shared_ports()), "shared_slots": int(RG.settings()["SharedSlots"]),
                        "fleet_limit": int(RG.settings().get("MaxFleetSize") or 0) or None}}
    ts, src = w.test_seed()
    out["seeds"]["test_seed"] = {"seed": ts, "from": src} if ts else None
    # to-do 356 (naive-bot tests, 14 Nov 2026): the Way to play page's fixed seed, which Classic and the Enhanced Game use
    from .. import ways as WY
    out["seeds"]["way_seed"] = int(w.UI["way_seed"]) if w.UI.get("way_seed") and not WY.shown("game.seeds") else None
    # the game type the Players table gives the next new game
    rows = ([{"Name": S.players[x]["Name"], "Type": S.players[x]["Type"], "Territory": w.table_territory(x)} for x in U.player_ids()]
            + [{"Name": r.get("Name"), "Type": r["Type"], "Territory": r["Territory"]} for r in map(w.extra_row, w.extra_ids())])
    ngt, _, _terr = RG.resolve(w.moded(rows))
    regional = w.territory_mode() == "Regional"
    out["next_game_type"] = {"type": "Regional" if regional else ngt.replace("Classic", "Global"),
                             "needs_a_territory": list(w.regional_missing(rows)) if regional else []}
    loaded = SIM.game_loaded_q()
    out["game_in_progress"] = {"type": "Regional" if RG.on_q() else "Global", "loaded": loaded,
                               "started": bool(loaded and SIM.started_q()),
                               "start": iso(S.config.get("StartDate") or S.clock["Date"]) if loaded and SIM.started_q() else None}
    # before the game starts: its own types (or the ticks not yet applied), and a choice kept for the next new game only
    must = set(D.required_types(S.config))
    have = set(UI["aircraft_offered"]) if UI.get("types_unapplied") and UI.get("aircraft_offered") is not None \
        else set(S.data["AircraftTypes"])
    nxt_t = set(UI["aircraft_offered"]) | must if UI.get("aircraft_offered") is not None else None
    waiting = None
    if nxt_t is not None and not UI.get("types_unapplied") and nxt_t != set(S.data["AircraftTypes"]) | must:
        waiting = {"without": sorted(set(S.data["AircraftTypes"]) - nxt_t), "with": sorted(nxt_t - set(S.data["AircraftTypes"]))}
    out["unstarted_types"] = {"ticked": sorted(have | must), "always": sorted(must), "waiting_for_next_game": waiting}
    # a Players table or types change that would undo today's purchases waits for an answer
    n = w.setup_undo_count() if UI.get("setup_pending") and w.game_not_begun_q() else 0
    out["setup_waiting"] = {"purchases_undone": n} if n else None
    # the analysis record's switch
    rec = AN.ensure()
    ms = AN.months()
    out["analysis_record"] = {"on": bool(rec["On"]), "started": SIM.started_q(), "months": len(ms), "first_month": iso(U.month_from_index(ms[0])) if ms else None,
                              "kb": AN.size_bytes() / 1024.0 if ms else 0.0, "seconds": rec.get("Seconds", 0.0)}
    return out


def A_max(p):
    from .. import actions as A
    return A.max_fleet(p) if p is not None else A.max_fleet()
