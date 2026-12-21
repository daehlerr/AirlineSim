"""panelworker.py -- the Dashboard's panels drawn from the monthly save while the clock runs (Richard 29 Nov 2026: "the
dashboard should subscribe to information published by the game engine" ... "Why can't the dashboard (in a separate
thread) read the last month's save while the game proceeds?").

The game saves itself on the 1st of every month (saveload.autosave). While the clock runs, a panel of the Map, the
Reports (except Route studies, whose buttons act on the game) or Compare is drawn by a helper program that runs beside
the game at the lowest priority, on any system (Windows, Linux, macOS): python -m airlinesim.panelworker. The helper
reads the newest monthly save of the game being played (a few seconds once a month, away from the clock) and draws the
panels from it, so a panel never waits for the clock and the clock never waits for a panel. Such a panel shows the game
as of the 1st of the month ("as of" above the panel says so); the Dashboard's top bar keeps the game's own date, and its cash is the monthly save's too, marked as of.

When the helper has no save of this game yet (the first month of a run after a new game or a load), is reading a new
save, or cannot draw a page, the panel is drawn from the game itself, as before. Panels of the other pages, and every
panel while the clock is stopped, are drawn from the game itself, so their buttons act on the game as it is.

Parent side: note_save(folder, base), forget(), wanted_q(name, q), draw(name, q, ui, way). Helper side: main().
"""
import os
import pickle
import subprocess
import sys
import threading

from .outlookworker import _frame_write, _frame_read

PAGES = ("map", "reports", "compare")
NOT_REPORTS = ("Considered",)     # the route studies: their buttons create routes and buy studies
KEEP = 24                         # panels drawn kept (the same panel asked again for the same save is not drawn again)
WAIT = 20.0                       # seconds a panel waits for another panel's drawing before it is drawn from the game

_LOCK = threading.Lock()          # the latest save, the helper's state, the drawings kept
_PIPE = threading.Lock()          # one request at a time to the helper
_W = {"proc": None, "latest": None, "loaded": None, "loading": False, "cache": {}, "order": [], "error": None,
      "drawn": 0, "fallback": 0}
ON = [True]                       # tests turn it off and on


def note_save(folder, base):
    """the game was saved as base in folder (a monthly or start save): the helper reads it next (at once when the helper
    is already running, so the next panel finds it read)"""
    try:
        mt = os.path.getmtime(os.path.join(folder, base + "_clock.json"))
    except OSError:
        return
    with _LOCK:
        _W["latest"] = (os.path.abspath(folder), base, mt)
        running = _W["proc"] is not None and _W["proc"].poll() is None
    if running:
        _load_soon()


def forget():
    """another game (new or loaded): no save of the game played before is shown"""
    with _LOCK:
        _W["latest"] = None
        _W["cache"].clear()
        _W["order"][:] = []


def latest():
    with _LOCK:
        return _W["latest"]


def wanted_q(name, q):
    """True for a panel the helper draws (while the clock runs)"""
    if not ON[0] or name not in PAGES or q.get("embed") != "1":
        return False
    if name == "reports" and q.get("report") in NOT_REPORTS:
        return False
    return True


def _start_helper():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000040 | 0x08000000      # IDLE_PRIORITY_CLASS, CREATE_NO_WINDOW
    else:
        kw["preexec_fn"] = lambda: os.nice(19)
    return subprocess.Popen([sys.executable, "-m", "airlinesim.panelworker"], cwd=root, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **kw)


def _ask(req):
    """one request to the helper (the caller holds _PIPE); its answer, or {"error": ...}"""
    ans = None
    try:
        if _W["proc"] is None or _W["proc"].poll() is not None:
            _W["proc"] = _start_helper()
            _W["loaded"] = None
        _frame_write(_W["proc"].stdin, req)
        ans = _frame_read(_W["proc"].stdout)
    except (OSError, ValueError, pickle.PickleError, EOFError) as e:
        ans = {"error": "the helper program stopped (%s)" % e}
    if ans is None:
        ans = {"error": "the helper program stopped"}
    if ans.get("stopped") or "the helper program stopped" in str(ans.get("error", "")):
        try:
            _W["proc"].kill()
        except Exception:
            pass
        _W["proc"], _W["loaded"] = None, None
    return ans


def _load():
    """the helper reads the latest save (when it has not yet)"""
    with _PIPE:
        lt = latest()
        if lt is None or _W["loaded"] == lt:
            return
        ans = _ask({"op": "load", "folder": lt[0], "base": lt[1]})
        with _LOCK:
            if ans.get("error"):
                _W["error"] = ans["error"]
                _W["loaded"] = None
            else:
                _W["loaded"] = lt
                _W["error"] = None


def _load_soon():
    with _LOCK:
        if _W["loading"]:
            return
        _W["loading"] = True

    def run():
        try:
            _load()
        finally:
            with _LOCK:
                _W["loading"] = False
            # a newer save may have come while this one was read
            with _LOCK:
                again = _W["latest"] is not None and _W["latest"] != _W["loaded"] and _W["proc"] is not None
            if again:
                _load_soon()
    threading.Thread(target=run, name="panelworker-load", daemon=True).start()


def draw(name, q, ui, way):
    """the panel's page drawn by the helper from the latest save, or None (then the game itself draws it). While the
    helper reads a newer save, a panel it drew from the one before is shown again"""
    lt = latest()
    if lt is None:
        return None
    key = (name, tuple(sorted(q.items())), repr(sorted(ui.items())), way)
    with _LOCK:
        got = _W["cache"].get(key)
        loaded = _W["loaded"] == lt
    if got is not None and (got[0] == lt or not loaded):
        if not loaded:
            _load_soon()
        with _LOCK:
            _W["drawn"] += 1
        return got[1]
    if not loaded:
        _load_soon()        # read in the background; meanwhile the game draws the panel
        with _LOCK:
            _W["fallback"] += 1
        return None
    if not _PIPE.acquire(timeout=WAIT):
        with _LOCK:
            _W["fallback"] += 1
        return None
    try:
        if _W["loaded"] != lt:
            return None
        ans = _ask({"op": "draw", "name": name, "q": q, "ui": ui, "way": way})
    finally:
        _PIPE.release()
    if ans.get("error") or not isinstance(ans.get("html"), str):
        with _LOCK:
            _W["error"] = ans.get("error")
            _W["fallback"] += 1
        return None
    with _LOCK:
        if _W["latest"] == lt:
            if key not in _W["cache"]:
                _W["order"].append(key)
            _W["cache"][key] = (lt, ans["html"])
            while len(_W["order"]) > KEEP:
                _W["cache"].pop(_W["order"].pop(0), None)
        _W["drawn"] += 1
    return ans["html"]


def status():
    """for the tests and the log: the latest save, the save the helper holds, how many panels it drew and left"""
    with _LOCK:
        return {"latest": _W["latest"] and _W["latest"][1], "loaded": _W["loaded"] and _W["loaded"][1], "error": _W["error"],
                "drawn": _W["drawn"],
                "fallback": _W["fallback"], "running": _W["proc"] is not None and _W["proc"].poll() is None}


def stop():
    """ends the helper (the tests; the game's end ends it anyway, as its input closes)"""
    with _PIPE:
        p = _W["proc"]
        _W["proc"], _W["loaded"] = None, None
    if p is not None:
        try:
            p.stdin.close()
            p.wait(5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


# ---------- the helper program ----------
def _draw_page(WB, name, q):
    fn = WB.ROUTES[name]
    WB.EMBED.on = True
    try:
        return fn(q)
    finally:
        WB.EMBED.on = False


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr            # nothing else may write where the answers go
    inp = sys.stdin.buffer
    from . import util as U
    U.flush_log = lambda *a, **k: None          # the helper writes nothing of the game's
    U.log_line = lambda *a, **k: None
    from . import cppengine as ENG
    ENG.turn_on(False)
    from . import saveload as SL
    from . import web as WB
    from .state import S, STATE_PARTS
    import gc
    from . import ways as WY
    while True:
        req = _frame_read(inp)
        if req is None:
            return
        try:
            U._log_buffer[:] = []
            if req["op"] == "load":
                # the game read before is let go first, so the helper never holds two games at once (round 241: 2.2 GB
                # at its peak for the 1990 game, holding the last month's game while it read the new save)
                for part in STATE_PARTS:
                    v = getattr(S, part, None)
                    S.set_part(part, type(v)() if isinstance(v, (dict, list)) else None)
                gc.collect()
                said = SL.load_game(req["base"], req["folder"])
                ans = {"error": said} if said.startswith("Rejected") else {"ok": said}
            elif req["op"] == "draw":
                WY.set_way(req.get("way"))
                WB.UI.clear()
                WB.UI.update(req["ui"])
                ans = {"html": _draw_page(WB, req["name"], req["q"])}
            else:
                ans = {"error": "no such request"}
        except Exception as e:
            import traceback
            ans = {"error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()}
        _frame_write(out, ans)


if __name__ == "__main__":
    main()
