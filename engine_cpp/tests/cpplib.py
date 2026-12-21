"""cpplib.py -- the C++ engine as a library, loaded by Python's own ctypes (to-do 452, step 6).

    eng = Engine(lib_file, data_dir)     # libasim.so (make libasim.so) and the game's data folder
    eng.adopt(state)                     # {part name: value} for the sixteen parts of a game
    eng.policy_text({"P1": "...", ...})  # each airline's policy as text (the analysis record keeps it)
    eng.days(n)                          # play n days; gives the days played
    state = eng.state()                  # the game back, {part name: value}

A rule the engine does not play raises EngineError with the reason; the game in the engine is then no longer good, and
the caller plays on in Python from its own copy.
"""
import ctypes
import json


class EngineError(Exception):
    pass


class Engine:
    def __init__(self, lib_file, data_dir):
        L = self.L = ctypes.CDLL(lib_file)
        L.asim_new.restype = ctypes.c_void_p
        L.asim_new.argtypes = [ctypes.c_char_p]
        L.asim_free.argtypes = [ctypes.c_void_p]
        L.asim_error.restype = ctypes.c_char_p
        L.asim_error.argtypes = [ctypes.c_void_p]
        L.asim_threads.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_adopt.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        L.asim_policy_text.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        for f in (L.asim_step, L.asim_days):
            f.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_part.restype = ctypes.c_char_p
        L.asim_part.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        L.asim_run_start.argtypes = [ctypes.c_void_p]
        L.asim_step_stops.restype = ctypes.c_char_p
        L.asim_step_stops.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_digest.restype = ctypes.c_char_p
        L.asim_digest.argtypes = [ctypes.c_void_p]
        L.asim_state.restype = ctypes.c_char_p
        L.asim_state.argtypes = [ctypes.c_void_p]
        self.h = L.asim_new(data_dir.encode("utf-8"))
        self._check(0)

    def _check(self, r):
        e = self.L.asim_error(self.h).decode("utf-8")
        if e or (r is not None and r < 0):
            raise EngineError(e or "the engine failed")
        return r

    def threads(self, n):
        self.L.asim_threads(self.h, n)

    def adopt(self, state, refuse=True, keep=False):
        self.adopt_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), refuse, keep)

    def adopt_text(self, text, refuse=True, keep=False):
        # keep: the same game as the engine holds, changed by Python; the engine keeps what it remembers between days
        self._check(self.L.asim_adopt(self.h, text.encode("utf-8"), 1 if refuse else 0, 1 if keep else 0))

    def policy_text(self, texts):
        self._check(self.L.asim_policy_text(self.h, json.dumps(texts, ensure_ascii=False).encode("utf-8")))

    def step(self, limit):
        return self._check(self.L.asim_step(self.h, limit))

    def days(self, n):
        return self._check(self.L.asim_days(self.h, n))

    def run_start(self):
        self._check(self.L.asim_run_start(self.h))

    def step_stops(self, limit):
        # one step of a run: {"days": n, "date": [y, m, d], "over": bool, "why": [reasons for the clock to stop]}
        t = self.L.asim_step_stops(self.h, limit)
        if t is None:
            self._check(-1)
        return json.loads(t.decode("utf-8"))

    def digest(self):
        t = self.L.asim_digest(self.h)
        if t is None:
            self._check(-1)
        return t.decode("utf-8")

    def state_text(self):
        t = self.L.asim_state(self.h)
        if t is None:
            self._check(-1)
        return t.decode("utf-8")

    def state(self):
        return json.loads(self.state_text())

    def part(self, name):
        t = self.L.asim_part(self.h, name.encode("utf-8"))
        if t is None:
            self._check(-1)
        return json.loads(t.decode("utf-8"))

    def close(self):
        if self.h:
            self.L.asim_free(self.h)
            self.h = None
