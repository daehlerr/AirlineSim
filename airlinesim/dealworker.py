"""dealworker.py -- the analysis behind the deals in landing rights, worked out beside the clock (federation stage F1).

Valuing landing rights and projecting the routes of the record of estimates takes time: each is a set of route
projections. Until this module the federate step did that work itself between two days, and the clock waited. Now an
airline takes some days over its analysis (cases.lead: Federation "AnalysisDays", 5), as a firm does: an offer sent on
day D is answered on day D + 5, and a search on day D uses the figures of day D - 5. On the day the analysis begins the
game hands a copy of itself to a helper program that runs beside it at the lowest priority, on any system (Windows,
Linux, macOS): python -m airlinesim.dealworker. The helper plays the federate step of the day the figures are for on
its copy, and sends back every valuation and projection that step asked for. The clock meanwhile plays the days between.
On the day itself the real step takes the figures as they came, so it has nothing long to work out; it waits for the
helper only if the helper has not finished.

So a figure used on day D is the figure of day D - 5, whichever machine plays the game and however long the helper
takes: the game is the same on a fast and on a slow machine, and the same in Python and in the C++ engine. A figure the
helper did not send (the real step took another turn than the helper's copy, which is rare) is worked out by the step
itself, as before. Figures still awaited when a game is saved are waited for and saved with the game's mail, so a game
loaded from a save plays on as the game that was not interrupted.

The copy holds every part of the game, except that of the monthly statistics only the last three months go (the
projections read last month's; all the months of a long game are most of its size).

Federation "Helper" false: no helper; the step values everything itself on the day, and an answer comes the day after
the offer, as before this module. That is another game than with the helper.

Parent side: wanted_q(), submit(day), collect(day), before_save(), forget(), status(). Helper side: main().
"""
import os
import pickle
import struct
import subprocess
import sys
import threading
import time

_LOCK = threading.Lock()
_DONE = threading.Condition(_LOCK)
_W = {"proc": None, "jobs": {}, "count": 0, "failed": False,
      "stats": {"jobs": 0, "helper_seconds": 0.0, "waited_seconds": 0.0, "hand_over_seconds": 0.0, "sent": 0, "used": 0,
                "worked_here": 0, "errors": 0}}
STATS_MONTHS = 3           # months of the statistics that go to the helper
WAIT_SECONDS = 600         # the longest the clock waits for the helper before the step works the figures out itself


def wanted_q():
    """does this game use the helper: Federation "Helper" is not false, and the helper has not failed in this session"""
    from . import cases as CS
    return CS.facts()["Helper"] and not _W["failed"] and os.environ.get("ASIM_DEALS_HELPER") != "0"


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


def snapshot(day):
    """the copy of the game the helper works on: every state part as it is now (of the statistics the last STATS_MONTHS
    months), the mail, and the day whose step the helper is to play"""
    from .state import S, STATE_PARTS
    from . import ways as WY
    from . import postoffice as PO
    from . import cppengine as ENG
    from . import util as U
    from . import cases as CS
    d, sd = PO._today(), U.civil_from_days(CS.facts()["Start"])     # the month's number, without asking the engine for the settings
    mi = 12 * (d[0] - sd[0]) + (d[1] - sd[1]) + 1
    months = [str(m) for m in range(mi - STATS_MONTHS + 1, mi + 1)]
    # a part the C++ engine holds goes as the engine's own text: Python does not take it from the engine (it would hand
    # it back the next morning), and the helper, not the game, turns the text into the part
    parts, texts = {}, {}
    for k in STATE_PARTS:
        if S.holds(k) or S.engine_fetch is None:
            v = S.get_part(k)
            parts[k] = {m: v[m] for m in months if m in v} if k == "stats" else v
        elif k == "stats":
            texts[k] = ENG.part_keys_text(k, months) or ENG.part_text(k)
        else:
            texts[k] = ENG.part_text(k)
    return pickle.dumps({"parts": parts, "texts": texts, "mail": PO.mail(), "way": WY.chosen(), "day": int(day)}, 4)


def submit(day):
    """the day an analysis begins: the game as it is now goes to the helper, which plays the federate step of day `day`
    on its copy. Does nothing when that day's figures of this game are under way, done, or saved with the mail"""
    from . import postoffice as PO
    with _LOCK:
        j = _W["jobs"].get(day)
        if j is not None and j["game"] == _game_key():
            return
    if str(day) in (PO.mail().get("Figures") or {}):
        return
    t = time.time()
    data = snapshot(day)
    with _LOCK:
        _W["count"] += 1
        job = {"id": _W["count"], "day": day, "game": _game_key(), "answer": None, "done": False}
        _W["jobs"][day] = job
        _W["stats"]["jobs"] += 1
        _W["stats"]["hand_over_seconds"] += time.time() - t
    threading.Thread(target=_work, args=(job, data), name="deal-helper", daemon=True).start()


def _game_key():
    from .state import S
    c = S.config if isinstance(S.config, dict) else {}
    return (c.get("RandomSeed"), tuple(c.get("StartDate") or ()), len(S.players or {}))


def _start_helper():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000040 | 0x08000000      # IDLE_PRIORITY_CLASS, CREATE_NO_WINDOW
    else:
        kw["preexec_fn"] = lambda: os.nice(19)
    return subprocess.Popen([sys.executable, "-m", "airlinesim.dealworker"], cwd=root, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **kw)


_PIPE = threading.Lock()   # one job at a time goes through the helper's pipes


def _work(job, data):
    ans = None
    with _PIPE:
        try:
            with _LOCK:
                stale = _W["jobs"].get(job["day"]) is not job
            if stale:
                ans = {"error": "a newer job took its place"}
            else:
                if _W["proc"] is None or _W["proc"].poll() is not None:
                    _W["proc"] = _start_helper()
                _raw_write(_W["proc"].stdin, data)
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
        job["answer"] = ans
        job["done"] = True
        _DONE.notify_all()


def _wait(job):
    """the job's answer, waited for: {"figures": text} or {"error": text}"""
    t = time.time()
    with _LOCK:
        while not job["done"]:
            if time.time() - t > WAIT_SECONDS:
                break
            _DONE.wait(1.0)
        _W["stats"]["waited_seconds"] += time.time() - t
        return job["answer"] if job["done"] else {"error": "no answer within %d seconds" % WAIT_SECONDS}


def collect(day):
    """day `day`: the figures the helper worked out for this day's step, {turn: {key: figure}}; None when no copy was
    handed over for this day of this game, or the helper failed (the step then works everything out itself)"""
    from . import postoffice as PO
    kept = PO.mail().get("Figures")
    text = kept.pop(str(day), None) if kept else None
    if kept:
        for k in [k for k in kept if int(k) < day]:
            del kept[k]
    if kept is not None and not kept:
        PO.mail().pop("Figures", None)
    with _LOCK:
        job = _W["jobs"].pop(day, None)
        for d in [d for d in _W["jobs"] if d < day]:
            del _W["jobs"][d]
    if text is None:
        if job is None or job["game"] != _game_key():
            return None
        ans = _wait(job)
        if ans.get("error"):
            _W["stats"]["errors"] += 1
            _problem(ans["error"])
            return None
        _W["stats"]["helper_seconds"] += ans.get("seconds", 0.0)
        text = ans["figures"]
    figures = decode(text)
    _W["stats"]["sent"] += sum(len(v) for v in figures.values())
    return figures


def before_save():
    """a game is about to be saved: the figures still awaited are waited for and put with the mail (Figures: {day:
    text}), so that the saved game plays on as this one does"""
    from . import postoffice as PO
    with _LOCK:
        jobs = [j for j in _W["jobs"].values() if j["game"] == _game_key()]
    for job in sorted(jobs, key=lambda j: j["day"]):
        ans = _wait(job)
        if ans.get("error"):
            continue
        PO.mail().setdefault("Figures", {})[str(job["day"])] = ans["figures"]


def encode(figures):
    """the figures as text (JSON): what the helper sends and what a save keeps, so that both read the same"""
    import json
    return json.dumps([[t, [[list(k), v] for k, v in d.items()]] for t, d in figures.items()], separators=(",", ":"))


def decode(text):
    import json
    return {t: {tuple(k): v for k, v in rows} for t, rows in json.loads(text)}


def _problem(text):
    """said once per session: the deals go on, their figures worked out by the game itself"""
    from . import util as U
    if not _W["failed"]:
        U.log_line("PROBLEM", "the helper program for the deals in landing rights gave no figures (%s); the game works "
                              "them out itself from here on, which takes longer" % text)
    _W["failed"] = True


def note_step(used, worked_here):
    st = _W["stats"]
    st["used"] += used
    st["worked_here"] += worked_here


def forget():
    """another game: a job of the last game is dropped (the helper finishes it; nobody takes its answer)"""
    with _LOCK:
        _W["jobs"].clear()
        _W["failed"] = False


def status():
    """what the helper has done in this session: jobs, seconds it worked, seconds the clock waited for it, seconds the
    game took to hand its copies over, figures sent, used, and worked out by the game itself"""
    with _LOCK:
        return dict(_W["stats"], failed=_W["failed"])


def stop():
    """ends the helper program (the tests; it also ends with the game)"""
    with _PIPE:
        p = _W["proc"]
        _W["proc"] = None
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
_HELPER = {"config": None}


def _install(req):
    from .state import S
    from . import data as D
    from . import pricing as PR
    from . import ways as WY
    # the world's data are read again only when the game's settings changed (a new world costs the helper its memory of
    # the markets, seconds of work), so the copies of one game follow one another quickly
    import json
    for k, t in (req.get("texts") or {}).items():
        req["parts"][k] = json.loads(t)
    # the copy's date is the day whose step is played: its figures are then those of the day the copy was taken, dated
    # as the real step will ask for them
    from . import util as U
    req["parts"]["clock"] = dict(req["parts"]["clock"], Date=list(U.civil_from_days(req["day"])))
    cfg = req["parts"].get("config")
    same = _HELPER["config"] is not None and _HELPER["config"] == cfg
    if not same:
        D.load_static_data()
    for k, v in req["parts"].items():
        S.set_part(k, v)
    PR.invalidate_route_index()
    PR._conn_memo["date"] = None
    PR._conn_memo["rows"] = {}
    S.market_cache = {}
    if not same:
        D.apply_world()
        D.apply_catalogue()
        import copy
        _HELPER["config"] = copy.deepcopy(cfg)
    WY.set_way(req.get("way"))


def play(req):
    """the helper's work on one copy: the federate step of the day, with every valuation and projection it asks for
    written down by the turn in which it was asked"""
    from .state import S
    from . import cases as CS
    from . import postoffice as PO
    from . import util as U
    from . import valuation as VAL
    _install(req)
    day = req["day"]
    S.mail = req["mail"]
    PO.ON[0] = True
    VAL.OUT[0] = {}
    try:
        with CS.held():
            CS.step(day, helper=True)
        return encode(VAL.OUT[0])
    finally:
        VAL.OUT[0] = None


def _warm():
    """between two copies: Other Airlines' totals for next year are worked out ahead (seconds of work once per game year,
    for which the clock would else wait at the first figures of a new year)"""
    from .state import S
    from . import otherair as OA
    y = S.clock["Date"][0]
    for year in (y, y + 1):
        OA.flow_totals(year, real=True)
        OA.flow_totals(year)


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr            # nothing else may write where the answers go
    inp = sys.stdin.buffer
    from . import util as U
    U.flush_log = lambda *a, **k: None          # the helper writes nothing of the game's
    from . import cppengine as ENG
    ENG.turn_on(False)
    while True:
        b = inp.read(8)
        if len(b) < 8:
            return
        n = struct.unpack("<Q", b)[0]
        data = inp.read(n)
        if len(data) < n:
            return
        t = time.time()
        try:
            req = pickle.loads(data)
            U._log_buffer[:] = []
            ans = {"figures": play(req), "seconds": time.time() - t}
            if os.environ.get("ASIM_DEALS_DELAY"):          # the tests: a slow machine
                time.sleep(float(os.environ["ASIM_DEALS_DELAY"]))
        except Exception as e:
            import traceback
            ans = {"error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()}
        _raw_write(out, pickle.dumps(ans, 4))
        try:
            _warm()
        except Exception:
            pass


if __name__ == "__main__":
    main()
