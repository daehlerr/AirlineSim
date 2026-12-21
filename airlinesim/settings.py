"""settings.py -- the Settings page's settings (build 57, to-dos 48 and 149, Richard): every value of the game's
configuration (data/config.json, kept in each game), with the explanation docs/CONFIG.md gives it, changed for the game
in progress and/or for new games by the Game Admin, and Reset to defaults.

The game in progress keeps its own copy of the configuration (S.config); this module is the one that changes it while
the game is played (state.WRITERS). New games start from data/config.json with the Settings page's changes for new games
on top (the web page keeps those changes in saves/ui_settings.json); data/config.json itself is never written.
"""
import copy
import json
import os
import re

from . import data as D
from .state import S

# settings that belong to a game's start: changed for new games only. Some of them have their own box on the Game page
# (the Players table, the start date, the seeds, the aircraft tick boxes), and that box sets them, not this page.
GAME_PAGE = {"StartDate": "Start date box", "EndDate": "Last year box", "HomeBase": "Home base box",
             "Players": "Players table", "RandomSeed": "Seed box", "SeedChoice": "Seed box", "WorldShuffle": "Shuffled world box",
             "WorldSeed": "Shuffled world box", "Aircraft.Offered": "Aircraft types tick boxes",
             "GameType": "Territory column of the Players table",
             "OtherAirlines.Strength": "Other Airlines strength box (new games; this page changes the game in progress)"}
NEW_GAME_ONLY_PREFIXES = ("StartDate", "EndDate", "HomeBase", "StartingCash", "StartingAircraft", "Players", "RandomSeed",
                          "SeedChoice", "WorldShuffle", "WorldSeed", "WorldFixed", "GameType", "StartPosition",
                          "Aircraft.Offered", "Regional.")
DOC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "CONFIG.md")
_doc_cache = {}


def flat(c, pre=""):
    """{"A": {"B": 1}} -> {"A.B": 1}: a setting for each value, a list being one value"""
    out = {}
    for k, v in (c or {}).items():
        if isinstance(v, dict):
            out.update(flat(v, pre + k + "."))
        else:
            out[pre + k] = v
    return out


def explanations():
    """{key: (explanation, its group's explanation)} from the table of docs/CONFIG.md (read once)"""
    if _doc_cache:
        return _doc_cache
    rows = {}
    try:
        with open(DOC, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        text = ""
    for line in text.splitlines():
        m = re.match(r"\|\s*`([^`]+)`\s*\|(.*)\|(.*)\|\s*$", line)
        if m:
            rows[m.group(1)] = (m.group(2).strip(), m.group(3).strip())
    _doc_cache.update(rows)
    return _doc_cache


def explain(key):
    """the key's own explanation and its group's (the nearest group row above it), "" when CONFIG.md has none"""
    rows = explanations()
    own = rows.get(key, ("", ""))[1]
    group = ""
    parts = key.split(".")
    for k in range(len(parts) - 1, 0, -1):
        g = ".".join(parts[:k])
        if g in rows and rows[g][0] != "(group)" and not own:
            own = rows[g][1]          # a part of a documented value (one territory of Regional.Territories)
        if g in rows and rows[g][0] == "(group)":
            group = rows[g][1]
            break
    return own, group


def documented_q(key):
    rows = explanations()
    parts = key.split(".")
    return key in rows or any(".".join(parts[:k]) in rows for k in range(len(parts) - 1, 0, -1))


def new_game_only_q(key):
    return any(key == p or key.startswith(p if p.endswith(".") else p + ".") for p in NEW_GAME_ONLY_PREFIXES)


def show(v):
    return json.dumps(v)


def parse_value(text, like, key):
    """the text typed for a setting -> its value, of the same kind as `like` (the value it had); ValueError says how to
    write it"""
    t = (text or "").strip()
    if isinstance(like, bool):
        if t.lower() in ("true", "on", "yes", "1"):
            return True
        if t.lower() in ("false", "off", "no", "0"):
            return False
        raise ValueError("%s is true or false, not %s" % (key, t or "empty"))
    if isinstance(like, (int, float)):
        try:
            v = float(t.replace(",", "").replace("$", ""))
        except ValueError:
            raise ValueError("%s is a number (as %s), not \"%s\"" % (key, show(like), t))
        return int(v) if isinstance(like, int) and v == int(v) else v
    if isinstance(like, str):
        if len(t) >= 2 and t[0] == t[-1] == '"':
            try:
                return json.loads(t)
            except ValueError:
                pass
        if key in WORDS and t not in WORDS[key]:
            raise ValueError("%s is one of %s, not \"%s\"" % (key, ", ".join(WORDS[key]), t))
        return t
    try:
        v = json.loads(t)
    except ValueError as e:
        raise ValueError("%s is written as JSON, as %s (%s)" % (key, show(like)[:60], e))
    if like is not None and type(v) is not type(like):
        raise ValueError("%s is %s, as %s" % (key, "a list in brackets [ ]" if isinstance(like, list) else
                                              "of the kind of " + show(like)[:40], show(like)[:60]))
    return v


# settings that take one of a few words (to-do 457)
WORDS = {"Pricing.EmptySeatsMemory": ("month", "day", "routes"),
         "Federation.Airports": ("classic",), "Federation.Bank": ("classic",)}     # federation stage F0: the stand-ins this build has


def _set(c, key, v):
    d = c
    ks = key.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = v


def next_config(overrides):
    """data/config.json with the Settings page's changes for new games"""
    c = D.default_config()
    for k, v in (overrides or {}).items():
        _set(c, k, copy.deepcopy(v))
    return c


def change_game(values):
    """values {key: text} typed for the game in progress -> (changes ["key old -> new"], problems [...]); only keys whose
    value differs are changed, never a new-game-only one"""
    cur = flat(S.config)
    done, probs = [], []
    for key, text in values.items():
        if key not in cur or new_game_only_q(key):
            continue
        try:
            v = parse_value(text, cur[key], key)
        except ValueError as e:
            probs.append(str(e))
            continue
        if v != cur[key]:
            done.append((key, cur[key], v))
    if probs:
        return [], probs
    for key, old, v in done:
        _set(S.config, key, v)
    if done:
        _refresh()
    return ["%s %s -> %s" % (k, show(o), show(v)) for k, o, v in done], []


def reset_game():
    """the game in progress takes data/config.json's value of every setting it may change (not those of its start)"""
    cur, base = flat(S.config), flat(D.default_config())
    done = [(k, cur[k], base[k]) for k in sorted(cur) if k in base and not new_game_only_q(k) and cur[k] != base[k]]
    for k, o, v in done:
        _set(S.config, k, copy.deepcopy(v))
    if done:
        _refresh()
    return ["%s %s -> %s" % (k, show(o), show(v)) for k, o, v in done]


def change_next(overrides, values):
    """values {key: text} typed for new games -> (new overrides, changes, problems); a value equal to data/config.json's
    removes the change"""
    base = flat(D.default_config())
    now = dict(overrides or {})
    done, probs = [], []
    for key, text in values.items():
        if key not in base or key in GAME_PAGE:
            continue
        cur = now.get(key, base[key])
        try:
            v = parse_value(text, base[key], key)
        except ValueError as e:
            probs.append(str(e))
            continue
        if v == cur:
            continue
        done.append("%s %s -> %s" % (key, show(cur), show(v)))
        if v == base[key]:
            now.pop(key, None)
        else:
            now[key] = v
    if probs:
        return overrides, [], probs
    return now, done, []


def add_types_to_game(types):
    """build 62 (to-do 186, Richard): aircraft types of the catalogue added to the game in progress (a game offers only the
    types chosen when it began, kept in its config as Aircraft.Offered; a long game may want types that came into the
    catalogue later, such as the later 737s). Types already offered are left as they are. Gives the status text."""
    cat = D.catalogue()
    bad = [x for x in types if x not in cat]
    if bad:
        return "Rejected: not in the catalogue (data/aircraft.json): " + ", ".join(bad)
    now = D.offered_setting()
    new = [x for x in types if x not in now and x not in S.data["AircraftTypes"]]
    if not new:
        return "Nothing added: choose one or more types this game does not offer yet."
    ac = dict(S.config.get("Aircraft") or {})
    ac["Offered"] = [x for x in cat if x in set(now) | set(new)]       # catalogue order
    S.config["Aircraft"] = ac
    D.apply_catalogue()
    _refresh()
    from .util import log_message, current_year
    yr = current_year()
    words = ["%s (%s)" % (x, "on sale now" if D.aircraft_available_q(x, yr) else
                          ("on sale from %d" % cat[x]["Release"]) if cat[x]["Release"] > yr else "no longer built")
             for x in new]
    log_message("ALL", "Aircraft types added to this game: %s." % ", ".join(words))
    return "Added to this game: %s." % ", ".join(words)


def _refresh():
    """settings read into memory: what the game remembered from them is worked out again"""
    from . import pricing as PR
    PR.invalidate_route_index()
    PR._conn_memo["date"] = None
    PR._conn_memo["rows"] = {}
    from . import seams as SEAMS
    from . import postoffice as PO
    SEAMS.select()          # federation stage F0: the stand-ins and the Post Office's switch follow the settings
    PO.refresh()


def restore_regional():
    """build 57a: a game whose airlines have territories is a Regional game (the Players table's Territory column decides,
    build 54b). A game saved after it was loaded with today's data/config.json had become Classic by mistake (the airlines
    kept their territories, the rules did not); it becomes Regional again. Gives a note for the log, or ""."""
    from . import regional as RG
    if S.config.get("GameType") == "Regional":
        return ""
    terr = [p for p, pl in S.players.items() if pl.get("Type") != "Inactive" and RG.territory_q(pl.get("Territory"))]
    if not terr:
        return ""
    S.config["GameType"] = "Regional"
    S.config.setdefault("Regional", {})
    S.config["MaxFleetSize"] = int(S.config["Regional"].get("MaxFleetSize", RG.DEFAULTS["MaxFleetSize"]))
    _refresh()
    return ("This game's airlines have territories, so it is a Regional game again: loading it with the settings of "
            "data/config.json had made it a Classic game by mistake (fixed in build 57a). Landing rights bought outside "
            "a territory meanwhile are kept.")
