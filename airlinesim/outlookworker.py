"""outlookworker.py -- the Route outlook worked out away from the clock (build 90, to-do 475; Richard 27 Nov 2026: "As
long as the dashboard's route outlook does not interfere with or slow down the main game, please proceed", and "When I
click [Create] for a new route, the game is *working* for about 20 seconds before it comes back").

The game hands a copy of itself (its state parts, pickled in memory: under a tenth of a second for a 1958 game of 21
routes) to a helper program that runs beside it at the lowest priority, on any system (Windows, Linux, macOS): python -m
airlinesim.outlookworker. The helper is started the first time it is needed and ends with the game. It works out one
outlook at a time; a newer request waits (only the newest one is kept) and the one being worked out is never stopped, so at
full speed each outlook is finished, dated, and the next one taken. The pages read the results without waiting.

Parent side: submit(slot, key, p, asof), result(key), latest(slot), busy_q(slot). Helper side: main().
"""
import os
import pickle
import struct
import subprocess
import sys
import threading

_LOCK = threading.Lock()
_WAKE = threading.Condition(_LOCK)
_W = {"proc": None, "thread": None, "pending": {}, "busy": None, "results": {}, "latest": {}, "order": [], "error": None}
KEEP = 16                  # results kept (each is one airline's outlook)


def _frame_write(f, obj):
    _raw_write(f, pickle.dumps(obj, 4))


def _raw_write(f, b):
    f.write(struct.pack("<Q", len(b)))
    f.write(b)
    f.flush()


def _frame_read(f):
    h = f.read(8)
    if len(h) < 8:
        return None
    n = struct.unpack("<Q", h)[0]
    b = f.read(n)
    if len(b) < n:
        return None
    return pickle.loads(b)


def snapshot(p):
    """what the helper needs to work out airline p's outlook as the game is now (called while the page holds the game)"""
    from .state import S, STATE_PARTS
    from . import web as WB
    from . import ways as WY
    parts = {k: S.get_part(k) for k in STATE_PARTS}
    ui = {"player": p, "outlook_type": WB.UI.get("outlook_type") or "yours", "admin": bool(WB.UI.get("admin"))}
    return pickle.dumps({"parts": parts, "ui": ui, "way": WY.chosen(), "p": p}, 4)


def submit(slot, key, p, asof):
    """asks for airline p's outlook as the game is now, under key; slot names who asks ("panel" or "page"), so each has its
    own newest request. Does nothing when that key is done or being worked out"""
    with _LOCK:
        if key in _W["results"] or (_W["busy"] is not None and _W["busy"][1] == key) or (_W["error"] or (None,))[0] == key:
            return
        pend = _W["pending"].get(slot)
        if pend is not None and pend[1] == key:
            return
    data = snapshot(p)
    with _LOCK:
        _W["pending"][slot] = (slot, key, data, list(asof))
        if _W["thread"] is None or not _W["thread"].is_alive():
            _W["thread"] = threading.Thread(target=_loop, name="outlook-helper", daemon=True)
            _W["thread"].start()
        _WAKE.notify_all()


def result(key):
    """(facts, asof) when the outlook for key is done, else None"""
    with _LOCK:
        return _W["results"].get(key)


def latest(slot, p):
    """(key, facts, asof) of the last outlook done for slot and airline p, or None"""
    with _LOCK:
        return _W["latest"].get((slot, p))


def working(slot, key):
    """the date of the game being worked out for slot when it is key or will be (pending), else None"""
    with _LOCK:
        b = _W["busy"]
        if b is not None and b[0] == slot and b[1] == key:
            return b[3]
        pend = _W["pending"].get(slot)
        if pend is not None and pend[1] == key:
            return pend[3]
        return None


def error(key):
    """why the outlook for key could not be worked out, or None"""
    with _LOCK:
        e = _W["error"]
        return e[1] if e is not None and e[0] == key else None


def forget():
    """another game: nothing worked out for the last one is shown (a job under way still ends; its key is the old game's)"""
    with _LOCK:
        _W["pending"].clear()
        _W["results"].clear()
        _W["latest"].clear()
        _W["order"][:] = []
        _W["error"] = None


def _start_helper():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000040 | 0x08000000      # IDLE_PRIORITY_CLASS, CREATE_NO_WINDOW
    else:
        kw["preexec_fn"] = lambda: os.nice(19)
    return subprocess.Popen([sys.executable, "-m", "airlinesim.outlookworker"], cwd=root, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **kw)


def _loop():
    while True:
        with _LOCK:
            while not _W["pending"]:
                _WAKE.wait()
            # the page's request first (someone is looking at it), then the panel's
            slot = "page" if "page" in _W["pending"] else next(iter(_W["pending"]))
            job = _W["pending"].pop(slot)
            _W["busy"] = job
        ans = None
        try:
            if _W["proc"] is None or _W["proc"].poll() is not None:
                _W["proc"] = _start_helper()
            _raw_write(_W["proc"].stdin, job[2])
            ans = _frame_read(_W["proc"].stdout)
        except (OSError, ValueError, pickle.PickleError, EOFError) as e:
            ans = {"error": "the helper program stopped (%s)" % e}
        if ans is None:
            ans = {"error": "the helper program stopped"}
            try:
                _W["proc"].kill()
            except Exception:
                pass
            _W["proc"] = None
        with _LOCK:
            _W["busy"] = None
            slot, key, _data, asof = job
            if ans.get("error"):
                _W["error"] = (key, ans["error"])
                continue
            _W["results"][key] = (ans["facts"], asof)
            _W["order"].append(key)
            while len(_W["order"]) > KEEP:
                _W["results"].pop(_W["order"].pop(0), None)
            _W["latest"][(slot, key_player(key))] = (key, ans["facts"], asof)


def key_player(key):
    return key[2] if isinstance(key, tuple) and len(key) > 2 else None


# ---------- the helper program ----------
def _install(req):
    from .state import S
    from . import data as D
    from . import pricing as PR
    from . import ways as WY
    from . import web as WB
    D.load_static_data()
    for k, v in req["parts"].items():
        S.set_part(k, v)
    PR.invalidate_route_index()
    PR._conn_memo["date"] = None
    PR._conn_memo["rows"] = {}
    S.market_cache = {}
    D.apply_world()
    D.apply_catalogue()
    WY.set_way(req.get("way"))
    WB.UI.update(req["ui"])


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr            # nothing else may write where the answers go
    inp = sys.stdin.buffer
    from . import util as U
    U.flush_log = lambda *a, **k: None          # the helper writes nothing of the game's
    from . import cppengine as ENG
    ENG.turn_on(False)
    from . import actions as A
    from . import web as WB
    from .pages import routes as PRT
    while True:
        b = inp.read(8)
        if len(b) < 8:
            return
        n = struct.unpack("<Q", b)[0]
        data = inp.read(n)
        if len(data) < n:
            return
        try:
            req = pickle.loads(data)
            U._log_buffer[:] = []
            _install(req)
            p = req["p"]
            ans = {"facts": PRT._outlook_work(p, A.routes_of(p), {}, WB)}
        except Exception as e:
            import traceback
            ans = {"error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()}
        _frame_write(out, ans)


if __name__ == "__main__":
    main()
