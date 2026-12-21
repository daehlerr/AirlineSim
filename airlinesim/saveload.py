"""saveload.py -- game state in plain-text JSON files (spec 5-a, 5-b) (SaveLoad.wl).

Since build 21 this is the one save format of both versions: the Wolfram version writes and reads the same
files (a tracked traveller's "Class" counts from 0 in the file, as here), so a game saved by either loads in
the other. Games saved by older Wolfram versions as *.wl load in the Wolfram version, which can save them again
in this format.

save_game("MyGame_XYZ") writes MyGame_XYZ_config.json, MyGame_XYZ_clock.json, ... (one file per state part)
into the saves folder (or a folder you give). load_game("MyGame_XYZ") reads them all back.
export_game_json writes the whole state as a single JSON file, MyGame_XYZ_all.json.
The Wolfram version's extra copy to the Wolfram Cloud's "saves_cloud" folder has no counterpart here.
The Wolfram version stays at build 29 (12 Oct 2026); it loads saves from Python builds up to 29.
"""
import copy
import json
import os
import re
import time

from .state import S, ROOT, STATE_PARTS, OPTIONAL_PARTS
from .util import log_message, date_string, current_date, player_name
from . import data as D
from . import pricing as PR


def saves_directory(d=None):
    return os.path.join(ROOT, "saves") if d is None else d


def save_file_name(d, base, part):
    return os.path.join(saves_directory(d), base + "_" + part + ".json")


def _game_loaded():
    return isinstance(S.clock, dict) and "Date" in S.clock


def name_problem(base):
    """build 44: the refusal of a save name says which characters are not allowed"""
    if not (base or "").strip():
        return "Rejected: give the save a name (letters, digits, - and _)"
    bad = sorted(set(c for c in base if not re.fullmatch(r"[\w-]", c)), key=base.index)
    shown = ", ".join("a space" if c == " " else '"%s"' % c for c in bad)
    return "Rejected: the name has %s; use letters, digits, - and _ only in the name" % shown


MAIL_PART = "mail"       # federation stage F0: <name>_mail.json, the Post Office's part; a save without it has no mail


def _engine_text(part):
    """to-do 489 (Richard's 1967 game played to 1980 with the Dashboard open: the monthly automatic save took 10 to 15
    seconds of a 37-second month, the statistics part alone 100 MB): a part the C++ engine holds and Python does not is
    written as the engine's own JSON text, which reads back as the same values. None when Python holds the part"""
    if S.engine_fetch is None or S.holds(part):
        return None
    from . import cppengine as ENG
    return ENG.part_text(part)


def save_game(base, d=None, auto=False):
    folder = saves_directory(d)
    if not _game_loaded():
        return "Rejected: no game to save"
    if not re.fullmatch(r"[\w-]+", base or ""):
        return name_problem(base)
    if not auto and auto_name_q(base):
        return ("Rejected: names starting with Auto_ are kept for the monthly automatic saves (only the latest %d are kept); "
                "give your save another name, such as My%s" % (AUTO_KEPT, base))
    os.makedirs(folder, exist_ok=True)
    for part in STATE_PARTS:
        text = _engine_text(part)
        with open(save_file_name(d, base, part), "w", encoding="utf-8") as f:
            if text is not None:
                f.write(text)
            else:
                json.dump(S.get_part(part), f, ensure_ascii=False, separators=(",", ":"))
    # federation stage F0: the Post Office's mail is saved beside the game (no file when there is none)
    from . import postoffice as PO
    from . import dealworker as DW
    DW.before_save()          # figures the helper program still owes go into the mail
    mail = PO.to_save()
    if mail is not None:
        with open(save_file_name(d, base, MAIL_PART), "w", encoding="utf-8") as f:
            json.dump(mail, f, ensure_ascii=False, separators=(",", ":"))
    else:
        try:
            os.remove(save_file_name(d, base, MAIL_PART))      # a save of this name made earlier with mail
        except OSError:
            pass
    if not auto:
        log_message("ALL", "Game saved as " + base + "_*.json in " + folder)
    return "Saved %d files: %s" % (len(STATE_PARTS), os.path.join(folder, base + "_*.json"))


# ---------- build 56 (to-do 160, Richard): a save at the start of every month, the latest two kept ----------
AUTO_START_KEPT = 5       # build 67 (to-do 217): the latest saves made as a game starts
AUTO_KEPT = 2


def auto_name_q(base):
    return re.fullmatch(r"(?i)auto_\d{4}_\d{2}", base or "") is not None or (base or "").lower().startswith("auto_")


AFTER_AUTOSAVE = []    # to-do 539: called with the save's name after each automatic save (web: the top bar's cash)


def autosave(d=None, start=False):
    """saves the game as Auto_YYYY_MM (the month that starts today) and deletes the automatic saves before the latest
    AUTO_KEPT; a save the player named is never touched. Gives the name, or None when nothing was saved. Build 67 (to-do
    217, Richard): start=True saves the game just before its first day as Auto_Start_YYYY_MM_DD_HHMMSS, named by the
    wall clock so that quick restarts stay apart, the latest AUTO_START_KEPT kept"""
    if not _game_loaded():
        return None
    y, m = S.clock["Date"][0], S.clock["Date"][1]
    base = time.strftime("Auto_Start_%Y_%m_%d_%H%M%S") if start else "Auto_%04d_%02d" % (y, m)
    res = save_game(base, d, auto=True)
    if res.startswith("Rejected"):
        return None
    from . import panelworker as PW
    PW.note_save(saves_directory(d), base)     # the Dashboard's panels are drawn from it while the clock runs
    # to-do 539 (Richard 9 Dec 2026): and the top bar's cash figures, which follow the monthly saves while the clock runs
    for f in AFTER_AUTOSAVE:
        try:
            f(base)
        except Exception:
            pass
    pat = r"Auto_Start_\d{4}_\d{2}_\d{2}_\d{6}" if start else r"Auto_\d{4}_\d{2}"
    # road-trip test (Richard 19 Nov 2026): the latest by when they were saved, not by the game's date: after a new game
    # (an earlier date) its monthly saves were deleted at once as older than the last game's, so a restart found none
    autos = sorted((g for g in saved_games(d) if re.fullmatch(pat, g) and g != base), key=lambda g: (_saved_at(d, g), g)) + [base]
    for old in autos[:-(AUTO_START_KEPT if start else AUTO_KEPT)]:
        for part in STATE_PARTS + [MAIL_PART]:
            try:
                os.remove(save_file_name(d, old, part))
            except OSError:
                pass
    return base


def _saved_at(d, base):
    """when the save was written (its clock file's time), 0 when it cannot be read"""
    try:
        return os.path.getmtime(save_file_name(d, base, "clock"))
    except OSError:
        return 0.0


def saved_games(d=None):
    folder = saves_directory(d)
    if not os.path.isdir(folder):
        return []
    return sorted(f[:-len("_clock.json")] for f in os.listdir(folder) if f.endswith("_clock.json"))


# build 36 (to-do 47): settings that belong to the game's start and stay as saved when a game is loaded with today's
# data/config.json
START_ONLY = ("StartDate", "EndDate", "HomeBase", "StartingCash", "Players",
              "RandomSeed", "SeedChoice", "WorldShuffle", "WorldSeed", "WorldFixed")     # build 48: the seeds belong to the game


def _flat(c, pre=""):
    out = {}
    for k, v in c.items():
        if isinstance(v, dict):
            out.update(_flat(v, pre + k + "."))
        else:
            out[pre + k] = v
    return out


def keep_start_settings(saved, c):
    """c takes the saved game's own value of every setting that belongs to the game's start (START_ONLY and the
    Settings page's new-game-only settings: the game type, the Regional settings, the aircraft offered, ...), or loses it
    when the save has none (a save from before the setting existed plays on as it was). Build 57a: before, a Regional
    game loaded with today's data/config.json became a Classic game (Richard, 5 Nov 2026: rights outside the territory)."""
    from .settings import NEW_GAME_ONLY_PREFIXES
    paths = set(START_ONLY) | {x.rstrip(".") for x in NEW_GAME_ONLY_PREFIXES}
    for path in sorted(paths):
        ks = path.split(".")
        src, dst = saved, c
        for k in ks[:-1]:
            src = src.get(k) if isinstance(src, dict) else None
            if not isinstance(dst.get(k), dict):
                dst[k] = {}
            dst = dst[k]
        if isinstance(src, dict) and ks[-1] in src:
            dst[ks[-1]] = copy.deepcopy(src[ks[-1]])
        else:
            dst.pop(ks[-1], None)
    # to-do 332: the game's own Route advice switch (a save from before it has none and plays on with advice)
    if "RouteAdvice" in saved:
        c["RouteAdvice"] = copy.deepcopy(saved["RouteAdvice"])
    else:
        c.pop("RouteAdvice", None)
    if saved.get("GameType") == "Regional" and "MaxFleetSize" in saved:
        c["MaxFleetSize"] = saved["MaxFleetSize"]     # a Regional game's own fleet limit (none), set at its start


def config_changes(old, new):
    """["Connections.MaxLegs 3 -> 4", ...]: settings that differ between two configs"""
    a, b = _flat(old), _flat(new)
    return ["%s %s -> %s" % (k, json.dumps(a.get(k)), json.dumps(b.get(k))) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def load_game(base, d=None, current_config=False):
    """current_config (build 36, to-do 47): play the loaded game with today's data/config.json instead of the settings
    saved with it, except START_ONLY ones; the message lists what changed. The game repeats exactly either way, so a
    save loaded both ways shows what a change of setting does."""
    missing = [p for p in STATE_PARTS if p not in OPTIONAL_PARTS and not os.path.exists(save_file_name(d, base, p))]
    if missing:
        return "Rejected: missing file(s) " + ", ".join(base + "_" + p + ".json" for p in missing)
    vals = {}
    try:
        for p in STATE_PARTS:
            fn = save_file_name(d, base, p)
            if os.path.exists(fn):
                with open(fn, encoding="utf-8") as f:
                    vals[p] = json.load(f)
            else:
                vals[p] = {}
    except (OSError, ValueError):
        return "Rejected: a save file could not be read"
    from . import cppengine as ENG
    ENG.fresh()              # to-do 452, step 6: a loaded game starts in Python
    from . import simulation as SIM0
    SIM0.engine_forget()
    D.load_static_data()
    for p, v in vals.items():
        S.set_part(p, v)
    # federation stage F0: the save's own mail (a save without the file has none)
    from . import postoffice as PO
    saved_mail = None
    try:
        with open(save_file_name(d, base, MAIL_PART), encoding="utf-8") as f:
            saved_mail = json.load(f)
    except (OSError, ValueError):
        pass
    PO.adopt(saved_mail)
    PR.invalidate_route_index()
    # nothing remembered from the game played before may be used for this one
    PR._conn_memo["date"] = None
    PR._conn_memo["rows"] = {}
    S.clock["MonthOpenedAt"] = time.time()
    from . import simulation as SIM
    SIM.LAST_MONTH.clear()          # build 61: the last month's wall-clock time belongs to the game played before
    S.locks = {"Selection": None}
    cfg_note = ""
    if current_config:
        saved = S.config
        c = D.default_config()
        keep_start_settings(saved, c)
        S.config = c
        diff = config_changes(saved, c)
        cfg_note = " with the settings of data/config.json: " + ("; ".join(diff) if diff else "none differ from the save's")
    # to-do 436: a game saved before Map.CircleSize existed gets it (1), so the Settings page offers it
    if isinstance(S.config, dict) and not isinstance(S.config.get("Map"), dict):
        S.config["Map"] = {"CircleSize": 1.0}
    from .settings import restore_regional
    fixed = restore_regional()      # build 57a: a Regional game made Classic by an earlier load with today's config
    if fixed:
        log_message("ALL", fixed)
    D.apply_world()     # build 48 (to-do 115): the save's own world, real or shuffled
    from . import seams as SEAMS
    seam_note = SEAMS.select()      # federation stage F0: the stand-ins the save's settings name
    if seam_note:
        log_message("ALL", "Federation: " + seam_note + ".")
    D.apply_catalogue()  # build 55 (to-do 56): the save's own aircraft types (saves before build 55: the classic twelve)
    changed = reseat_to_current_layouts()
    if changed:
        log_message("ALL", "Aircraft saved by an older build now have this build's seating: " + ", ".join(
            "%d %s (%d units)" % (n, t, D.aircraft_type(t)["Capacity"]) for t, n in sorted(changed.items())) + ".")
    from . import policy as POL
    up = POL.upgrade_computers()
    if up:
        log_message("ALL", "Build 47: %s now play%s the built-in Simple policy (called Computer then): the computers' buying, selling, landing "
                           "rights and auction bids are standing orders the Game Admin can read and change, and they play "
                           "exactly as before." % (" and ".join(player_name(p) for p in up), "s" if len(up) == 1 else ""))
    for x in S.players:     # build 106a (to-do 534): the Computer policy is called Simple now; the orders are the same
        pol = S.players[x].get("Policy")
        if isinstance(pol, dict) and pol.get("Name") == "Computer":
            pol["Name"] = "Simple"
    PO.refresh()        # federation stage F0: with the Post Office on, months played since the save's mail are published
    log_message("ALL", "Game " + base + " loaded (" + date_string(current_date()) + ")" + cfg_note + ".")
    return "Loaded " + base + ", " + date_string(current_date()) + cfg_note


def reseat_to_current_layouts():
    """Aircraft saved by an older build keep their split but take their type's current capacity
    (build 30 raised the DC-3 from 21 to 32 units and the DC-4 from 44 to 86). Returns {type: count}."""
    changed = {}
    for a in S.aircraft.values():
        if D.capacity_units(a["Seats"]) != D.aircraft_type(a["Type"])["Capacity"]:
            a["Seats"] = D.seats_from_split(a["Type"], a["Split"])
            changed[a["Type"]] = changed.get(a["Type"], 0) + 1
    return changed


def export_game_json(base, d=None):
    fn = save_file_name(d, base, "all")
    os.makedirs(saves_directory(d), exist_ok=True)
    with open(fn, "w", encoding="utf-8") as f:
        json.dump({p: S.get_part(p) for p in STATE_PARTS}, f, ensure_ascii=False)
    return fn
