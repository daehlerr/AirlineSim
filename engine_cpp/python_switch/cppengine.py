"""cppengine.py -- the C++ engine behind the Python game (to-do 452, step 6).

The engine is a library (libasim.so, built from the engine's source by make) loaded with ctypes. While it is on, the
game lives in the engine: simulation.advance_step asks it to play the next day and to say why the clock should stop.
Python takes a part of the game back only when something reads it (state.S fetches it at that moment), and hands back,
before the next day, the parts it took, since a page may have changed them. Pages and rules read the game as before.

On by default; off with the environment variable ASIM_ENGINE=python or cppengine.turn_on(False). The library: ASIM_ENGINE_LIB, or in the lib folder
beside the game's data folder: libasim.so (Linux, WSL), asim.dll (Windows), libasim.dylib (Mac). A game with a rule the engine does not play goes on in Python, and the reason is kept
in WHY (in words).
"""
import ctypes
import json
import os
import threading
import time

from .state import S, STATE_PARTS

# the faster engine is the default (Richard, 24 Nov 2026): the C++ engine plays unless ASIM_ENGINE=python or its library is missing
WANTED = [os.environ.get("ASIM_ENGINE", "cpp").lower() != "python"]
WHY = [""]                 # why the engine is not playing (words), or ""
TIMES = {"out": 0.0, "back": 0.0, "play": 0.0, "outs": 0, "backs": 0, "steps": 0}
_E = {"lib": None, "h": None, "live": False, "tried": False, "over": False, "date": None, "threads": int(os.environ.get("ASIM_THREADS", "1"))}


# one call into the engine at a time: the clock plays in a thread of its own while pages are read (web.py holds its own
# lock over a day and over a page; this one keeps a part from being taken in the middle of a day whatever the caller)
_LOCK = threading.RLock()


class EngineError(Exception):
    pass


class Replay(Exception):
    """the engine failed inside a day of a run: the game is back in Python as it was when the run started, and the run
    is to be played again in Python (simulation.advance_with_stops does)"""


def lib_file():
    import sys
    name = "asim.dll" if sys.platform.startswith("win") else "libasim.dylib" if sys.platform == "darwin" else "libasim.so"
    return os.environ.get("ASIM_ENGINE_LIB") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib", name)


def turn_on(on=True):
    """the switch; turning it off brings the whole game back to Python first"""
    if not on:
        release()
    WANTED[0] = bool(on)
    _E["tried"] = False
    WHY[0] = ""


def on_q():
    return WANTED[0] and not WHY[0]


def fresh():
    """a new or a loaded game: the whole game in Python, and a reason that belonged to the game before is forgotten (a
    missing library stays the reason)"""
    release()
    if _E["lib"] is not None:
        WHY[0] = ""


def status():
    """for the Settings page: {"wanted", "plays" ("C++" or "Python"), "words", "library"}"""
    fn = lib_file()
    if not WANTED[0]:
        by = " (the environment variable ASIM_ENGINE=python)" if os.environ.get("ASIM_ENGINE", "").lower() == "python" else ""
        return {"wanted": False, "plays": "Python", "library": fn,
                "words": "Python plays the days of this game, as chosen%s." % by}
    if WHY[0]:
        return {"wanted": True, "plays": "Python", "library": fn, "words": WHY[0][0].upper() + WHY[0][1:] + "."}
    if _E["lib"] is None and not os.path.exists(fn):
        return {"wanted": True, "plays": "Python", "library": fn,
                "words": "The C++ engine's library is not here (%s), so the game plays in Python." % fn}
    return {"wanted": True, "plays": "C++", "library": fn,
            "words": "The C++ engine plays the days of this game (%s). Pages, reports and estimates asked from a page are "
                     "Python as before. A game with a rule the engine does not play goes on in Python, and this line then "
                     "says why." % fn}


def live_q():
    """the engine holds the game now"""
    return _E["live"]


def _load():
    if _E["lib"] is not None or _E["tried"]:
        return _E["lib"] is not None
    _E["tried"] = True
    fn = lib_file()
    if not os.path.exists(fn):
        WHY[0] = "the C++ engine's library is not here (%s), so the game plays in Python" % fn
        return False
    try:
        L = ctypes.CDLL(fn)
        L.asim_new.restype = ctypes.c_void_p
        L.asim_new.argtypes = [ctypes.c_char_p]
        L.asim_error.restype = ctypes.c_char_p
        L.asim_error.argtypes = [ctypes.c_void_p]
        L.asim_threads.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_adopt.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        L.asim_put.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        L.asim_policy_text.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        L.asim_run_start.argtypes = [ctypes.c_void_p]
        L.asim_step_stops.restype = ctypes.c_char_p
        L.asim_step_stops.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_back_to_start.argtypes = [ctypes.c_void_p]
        L.asim_fail_after.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_flow_last.restype = ctypes.c_char_p
        L.asim_flow_last.argtypes = [ctypes.c_void_p]
        L.asim_part.restype = ctypes.c_char_p
        L.asim_part.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        h = L.asim_new(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data").encode("utf-8"))
        e = L.asim_error(h).decode("utf-8")
        if e:
            raise EngineError(e)
        L.asim_threads(h, _E["threads"])
        if os.environ.get("ASIM_KEPT_ANSWERS"):      # to-do 455: 3 kept answers (the engine's default), 0 the full search, 4 check
            L.asim_kept_answers.argtypes = [ctypes.c_void_p, ctypes.c_int]
            L.asim_kept_answers(h, int(os.environ["ASIM_KEPT_ANSWERS"]))
    except (OSError, AttributeError, EngineError) as e:
        WHY[0] = "the C++ engine's library could not be used (%s), so the game plays in Python" % e
        return False
    _E["lib"], _E["h"] = L, h
    return True


def _err():
    return _E["lib"].asim_error(_E["h"]).decode("utf-8") or "the engine failed"


def _text(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _policy_texts():
    from . import policy as POL
    return {p: POL.policy_to_text(POL.policy_base(p)) for p in S.players}


def fetch(name):
    """state.S asks for a part it does not hold: the engine's, taken back now"""
    with _LOCK:
        L, h = _E["lib"], _E["h"]
        t0 = time.time()
        t = L.asim_part(h, name.encode("utf-8"))
        if t is None:
            raise EngineError(_err())
        v = json.loads(t.decode("utf-8"))
        TIMES["back"] += time.time() - t0
        TIMES["backs"] += 1
        return v


def flow_last():
    """Flow mode's last period as the engine settled it: [last, last of a week or more] (None where there is none), or
    None when the engine does not hold the game"""
    with _LOCK:
        if not _E["live"]:
            return None
        t = _E["lib"].asim_flow_last(_E["h"])
        return json.loads(t.decode("utf-8")) if t else None


def release():
    """the whole game back in Python; the engine holds nothing (before a new game, a load, or playing on in Python)"""
    with _LOCK:
        if not _E["live"]:
            return
        from .flow import mode as FM
        FM.refresh_last()            # the last Flow period's paths, while the engine still holds them
        for p in STATE_PARTS:
            S.get_part(p)            # fetches the parts Python does not hold
        _E["live"] = False
        _E["date"] = None
        S.engine_fetch = None
        _forget_python_memory()


def _forget_python_memory():
    # what a load forgets: Python's own memory of the routes belongs to the game as it was when Python last played it
    from . import pricing as PR
    PR.invalidate_route_index()
    PR._conn_memo["date"] = None
    PR._conn_memo["rows"] = {}
    S.market_cache = {}


def _hand_over():
    """before a day: the engine gets the game (the first time) or the parts Python took since the last day"""
    L, h = _E["lib"], _E["h"]
    held = [p for p in STATE_PARTS if p in S.__dict__]
    if "clock" in held:
        _E["date"], _E["over"] = list(S.__dict__["clock"]["Date"]), bool(S.__dict__["clock"].get("GameOver"))
    if not _E["live"]:
        t0 = time.time()
        if L.asim_adopt(h, _text({p: S.get_part(p) for p in STATE_PARTS}), 1, 0) != 0:
            raise EngineError(_err())
        L.asim_policy_text(h, _text(_policy_texts()))
        _E["live"] = True
        S.engine_fetch = fetch
        TIMES["out"] += time.time() - t0
        TIMES["outs"] += 1
    elif held:
        t0 = time.time()
        if "players" in held:
            L.asim_policy_text(h, _text(_policy_texts()))
        if L.asim_put(h, _text({p: S.__dict__[p] for p in held}), 1) != 0:
            raise EngineError(_err())
        TIMES["out"] += time.time() - t0
        TIMES["outs"] += 1
    for p in held:
        del S.__dict__[p]
    if held:
        _forget_python_memory()


def run_start():
    """a run begins (advance_with_stops): True when the engine plays it"""
    with _LOCK:
        if not on_q() or not _load():
            return False
        try:
            _hand_over()
            if _E["lib"].asim_run_start(_E["h"]) != 0:
                raise EngineError(_err())
        except EngineError as e:
            _give_up(str(e))
            return False
        return True


def _give_up(reason):
    WHY[0] = "the C++ engine does not play this game (%s), so it plays in Python" % reason
    try:
        release()
    except EngineError:
        _E["live"] = False
        S.engine_fetch = None
        raise


def step(limit):
    """the next day (Flow mode: the rest of the period) in the engine: {"days", "date", "over", "why"}, or None when
    the engine does not play this game (it then plays on in Python from the same morning)"""
    with _LOCK:
        if not on_q() or not _load():
            return None
        try:
            _hand_over()
        except EngineError as e:
            _give_up(str(e))
            return None
        t0 = time.time()
        t = _E["lib"].asim_step_stops(_E["h"], int(limit))
        if t is None:
            # stopped inside a day: the engine goes back to the game as it was when the run started, Python takes it and
            # plays the run itself
            e = _err()
            ok = _E["lib"].asim_back_to_start(_E["h"]) == 0
            for p in STATE_PARTS:
                S.__dict__.pop(p, None)
            if not ok:
                _E["live"] = False
                S.engine_fetch = None
                raise EngineError("the C++ engine stopped inside a day (%s) and could not go back. Load the last save; it will play in Python." % e)
            WHY[0] = "the C++ engine does not play this game (%s), so it plays in Python" % e
            release()
            raise Replay(e)
        r = json.loads(t.decode("utf-8"))
        TIMES["play"] += time.time() - t0
        TIMES["steps"] += 1
        _E["over"], _E["date"] = r["over"], r["date"]
        return r


def over_q():
    return _E["over"]


def date():
    return _E["date"]
