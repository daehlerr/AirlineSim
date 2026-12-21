#!/usr/bin/env python3
"""build_native.py -- to-do 452 (choice D2): compiles the optional C++ library of the flow model's solve.

    python3 tools/build_native.py            compile, check, and say whether the game will use it
    python3 tools/build_native.py --remove   delete the library (the game runs its Python code again)
    python3 tools/build_native.py --status   only say whether the library is in use

It needs a C++ compiler: g++ or clang++ (Ubuntu: sudo apt install g++). The library is written to airlinesim/native/.
The game works the same with or without it and gives the same numbers to the last digit: flow/fastsolve.py checks the
library each time the game starts and leaves it unused if the check fails. Flow mode's settlement runs faster with it.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
sys.path.insert(0, GAME)
from airlinesim.flow import fastsolve as FS      # noqa: E402


def status():
    FS.reset()
    if FS.ready():
        print("The C++ library of the flow solve is in use: " + FS.library_path())
        return 0
    print("The C++ library of the flow solve is not in use: %s. The game runs its Python code." % FS.why())
    return 1


def main():
    lib = FS.library_path()
    if "--status" in sys.argv:
        return status()
    if "--remove" in sys.argv:
        if os.path.exists(lib):
            os.remove(lib)
        return status() and 0
    cxx = os.environ.get("CXX") or next((c for c in ("g++", "clang++", "c++") if shutil.which(c)), None)
    if not cxx:
        print("No C++ compiler was found (g++ or clang++). On Ubuntu: sudo apt install g++")
        print("Nothing was changed: the game runs its Python code.")
        return 1
    src = os.path.join(GAME, "airlinesim", "native", "flowsolve.cpp")
    # -ffp-contract=off: no fused multiply-add, so the arithmetic is Python's, operation for operation
    cmd = [cxx, "-std=c++17", "-O2", "-ffp-contract=off", "-shared", "-fPIC", "-o", lib + ".new", src]
    print(" ".join(cmd))
    res = subprocess.run(cmd)
    if res.returncode != 0:
        print("The compiler failed. Nothing was changed: the game runs its Python code.")
        return 1
    os.replace(lib + ".new", lib)
    if status() != 0:
        os.remove(lib)
        print("The library was removed again.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
