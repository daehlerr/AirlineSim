#!/usr/bin/env python3
"""selfcheck.py -- does this build of the C++ engine's library play as the Python game does? (to-do 452, step 6)

    python3 selfcheck.py [--lib FILE] [--data DIR] [--games DIR]

Plays the kept games (lib/selfcheck) in the library and compares the fingerprint of the whole game after every day (every
period in Flow mode) with the fingerprints Python wrote playing the same games alone. It needs only Python 3 and the
library; nothing is written. Run it after building the library on a new kind of computer (Windows, Mac, another Linux).

Without options it looks where it is: in the game (AirlineSimPy/tools: the library in ../lib, the data in ../data, the
games in ../lib/selfcheck) or in the engine's source (engine/tests: the library in .., the games in ../selfcheck, the
data in ../../AirlineSimPy/data).
"""
import ctypes
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def lib_name():
    return "asim.dll" if sys.platform.startswith("win") else "libasim.dylib" if sys.platform == "darwin" else "libasim.so"


def first(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return paths[0]


def main():
    lib = arg("--lib") or first([os.path.join(UP, "lib", lib_name()), os.path.join(UP, lib_name())])
    data = arg("--data") or first([os.path.join(UP, "data"), os.path.join(os.path.dirname(UP), "AirlineSimPy", "data")])
    games = arg("--games") or first([os.path.join(UP, "lib", "selfcheck"), os.path.join(UP, "selfcheck")])
    print("library: %s\ndata:    %s\ngames:   %s" % (lib, data, games))
    for what, p in (("library", lib), ("data folder", data), ("games folder", games)):
        if not os.path.exists(p):
            print("FAILED: the %s is not there (%s)" % (what, p))
            return 2
    try:
        L = ctypes.CDLL(lib)
    except OSError as e:
        print("FAILED: the library could not be loaded: %s" % e)
        return 2
    L.asim_new.restype = ctypes.c_void_p
    L.asim_new.argtypes = [ctypes.c_char_p]
    L.asim_free.argtypes = [ctypes.c_void_p]
    L.asim_error.restype = ctypes.c_char_p
    L.asim_error.argtypes = [ctypes.c_void_p]
    L.asim_load.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    L.asim_policy_text.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    L.asim_step.argtypes = [ctypes.c_void_p, ctypes.c_int]
    L.asim_digest.restype = ctypes.c_char_p
    L.asim_digest.argtypes = [ctypes.c_void_p]
    # to-do 452: a library with the cores switch plays every game a second time on all the computer's cores
    cores = hasattr(L, "asim_threads_now")
    if cores:
        L.asim_threads.argtypes = [ctypes.c_void_p, ctypes.c_int]
        L.asim_threads_now.restype = ctypes.c_int
        L.asim_threads_now.argtypes = [ctypes.c_void_p]
    bad = 0
    for g, threads in [(g, n) for g in sorted(os.listdir(games)) for n in ((1, 0) if cores else (1,))]:
        d = os.path.join(games, g)
        if not os.path.exists(os.path.join(d, "expected.txt")):
            continue
        want = [x.split() for x in open(os.path.join(d, "expected.txt"), encoding="utf-8") if x.strip()]
        with open(os.path.join(d, "policy_text.json"), encoding="utf-8") as f:
            texts = f.read()
        h = L.asim_new(data.encode("utf-8"))
        used = ""
        if cores:
            L.asim_threads(h, threads)
            used = ", %s" % ("one core" if threads == 1 else "all cores (%d threads)" % L.asim_threads_now(h))

        def err():
            return (L.asim_error(h) or b"").decode("utf-8")
        t0 = time.time()
        why = err()
        if not why and L.asim_load(h, d.encode("utf-8"), b"bench") != 0:
            why = err() or "the game was not read"
        if not why and L.asim_policy_text(h, texts.encode("utf-8")) != 0:
            why = err() or "the policies were not taken"
        n = 0
        if not why:
            for date, mark in want:
                if L.asim_step(h, 100000) <= 0:
                    why = err() or "the engine stopped before %s" % date
                    break
                t = L.asim_digest(h)
                if t is None:
                    why = err() or "no fingerprint"
                    break
                line = t.decode("utf-8").strip()
                if line.split(" ", 1)[0] != date or hashlib.sha256(line.encode("utf-8")).hexdigest()[:16] != mark:
                    why = "the game differs on %s (line %d of %d)" % (line.split(" ", 1)[0], n + 1, len(want))
                    break
                n += 1
        L.asim_free(h)
        if why:
            bad += 1
            print("%s: DIFFERENT%s: %s" % (g, used, why))
        else:
            print("%s: the same on all %d lines (%s to %s), %.1f s%s" % (g, n, want[0][0], want[-1][0], time.time() - t0, used))
    if bad:
        print("RESULT: %d game%s differ. This library should not be used for play." % (bad, "" if bad == 1 else "s"))
        return 1
    print("RESULT: this library plays all the kept games exactly as the Python game does.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
