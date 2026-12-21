"""flow/fastsolve.py -- to-do 452 (choice D2): the flow model's solve in C++, an optional library.

flow/solve.py's solve() is the game's heaviest arithmetic in Flow mode. airlinesim/native/flowsolve.cpp is the same
function in C++, with the game's own mathematics (native/xmath.hpp = xmath.py) and every sum in the same order, so it gives
the same numbers to the last digit. tools/build_native.py compiles it (it needs a C++ compiler, g++ or clang++); the game
then uses it by itself. Without the library, or if its check at loading fails, the game runs the Python code as before:
nothing else changes. The environment setting ASIM_NATIVE=0 keeps the Python code even when the library is there.
"""
import ctypes
import os
import sys
from array import array
from ..xmath import xexp, xlog, xpow

I64, DBL = ctypes.c_int64, ctypes.c_double
PI, PD = ctypes.POINTER(I64), ctypes.POINTER(DBL)
VERSION = 1
SPILL = {"none": 0, "all": 1, "others": 2, "rounds": 3, "rounds+others": 4}


class Args(ctypes.Structure):
    _fields_ = [("nP", I64), ("nL", I64), ("nK", I64), ("nM", I64), ("nG", I64), ("nH", I64), ("nCells", I64),
                ("hasOrder", I64), ("spill", I64),
                ("grp_ptr", PI), ("grp_g", PI), ("grp_u", PD), ("L_ptr", PI), ("L_l", PI), ("L_v", PD),
                ("F_ptr", PI), ("F_l", PI), ("F_u", PD),
                ("pool", PI), ("m_of", PI), ("D0", PD), ("W", PD), ("sp", PD), ("C", PD), ("K", PD),
                ("ord_ptr", PI), ("ord_g", PI),
                ("cell_ptr", PI), ("cell_i", PI), ("cell_d", PD), ("cell_w", PD), ("cell_s", PD),
                ("hgrp", PI), ("hrecv_ptr", PI), ("hrecv_h", PI), ("hrecv_f", PD), ("hshare", PD),
                ("tol", DBL), ("theta", DBL), ("open_power", DBL), ("round_factor", DBL), ("maxit", I64),
                ("lnphi", PD), ("lnchi", PD), ("lnpsi", PD), ("Dh", PD),
                ("X", PD), ("Phi", PD), ("Sold", PD), ("E", PD), ("Load", PD), ("Asked", PD), ("Turned", PD),
                ("sweeps", I64)]


def library_path():
    """where the compiled library is looked for: airlinesim/native/, named as the system names its libraries"""
    name = {"win32": "flowsolve.dll", "darwin": "libflowsolve.dylib"}.get(sys.platform, "libflowsolve.so")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "native", name)


_state = {"lib": None, "tried": False, "why": "not looked for yet"}


def _check(lib):
    """the library's own mathematics must give Python's digits: a compiler that reorders or fuses the arithmetic is
    found here, and the library is then left unused"""
    xs = [-745.2, -50.0, -7.25, -1.0, -1e-9, 0.0, 1e-9, 0.3, 1.0, 2.718281828459045, 37.5, 700.1]
    for x in xs:
        if lib.flow_xexp(x) != xexp(x):
            return "its exp(%r) differs from the game's" % x
    for x in [1e-300, 1e-12, 0.1, 0.5, 0.999999, 1.0, 1.000001, 2.0, 10.0, 12345.678, 1e300]:
        if lib.flow_xlog(x) != xlog(x):
            return "its log(%r) differs from the game's" % x
    for x, y in [(0.5, 8.0), (0.999, 8.0), (0.123456789, 1.0), (0.7, 0.3), (1.7, 1.3), (250.0, 0.3), (0.31, 8.0)]:
        if lib.flow_xpow(x, y) != xpow(x, y):
            return "its %r to the power %r differs from the game's" % (x, y)
    return ""


def load():
    """loads and checks the library once; gives it, or None (why() then says why not)"""
    if _state["tried"]:
        return _state["lib"]
    _state["tried"] = True
    if os.environ.get("ASIM_NATIVE") == "0":
        _state["why"] = "switched off (ASIM_NATIVE=0)"
        return None
    path = library_path()
    if not os.path.exists(path):
        _state["why"] = "not built (tools/build_native.py builds it)"
        return None
    try:
        lib = ctypes.CDLL(path)
        lib.flow_solve.argtypes = [ctypes.POINTER(Args)]
        lib.flow_solve.restype = None
        for f in (lib.flow_xexp, lib.flow_xlog):
            f.argtypes, f.restype = [DBL], DBL
        lib.flow_xpow.argtypes, lib.flow_xpow.restype = [DBL, DBL], DBL
        lib.flow_version.argtypes, lib.flow_version.restype = [], I64
        if lib.flow_version() != VERSION:
            _state["why"] = "built from another version of the game (build it again: tools/build_native.py)"
            return None
        bad = _check(lib)
    except (OSError, AttributeError) as e:
        _state["why"] = "could not be loaded (%s)" % e
        return None
    if bad:
        _state["why"] = "failed its check: " + bad
        return None
    _state["lib"], _state["why"] = lib, ""
    return lib


def ready():
    return load() is not None


def why():
    """why the library is not in use ("" when it is)"""
    load()
    return _state["why"]


def reset():
    """look for the library again (tools/build_native.py and the tests)"""
    _state.update({"lib": None, "tried": False, "why": "not looked for yet"})


def _csr(rows, cols):
    ptr = [0]
    out = [[] for _ in range(cols)]
    for r in rows:
        for t in r:
            for c in range(cols):
                out[c].append(t[c])
        ptr.append(len(out[0]))
    return ptr, out


def solve(SV, net, values=False, tol=1e-4, theta=0.5, maxit=5000, start=None, spill="all", open_power=None,
          round_factor=1.0):
    """flow.solve.solve_py's result, worked out by the library (SV is the module flow.solve)"""
    lib = load()
    nP, nL, nK, nM = len(net.P), len(net.C), len(net.K), len(net.mk)
    grp, gleg, order = SV._groups(net, values)
    nG = len(gleg)
    keep = []

    def ints(xs):
        a = array("q", xs)
        keep.append(a)
        return ctypes.cast(a.buffer_info()[0], PI)

    def dbls(xs):
        a = array("d", [float(x) for x in xs])
        keep.append(a)
        return a, ctypes.cast(a.buffer_info()[0], PD)

    def D(xs):
        return dbls(xs)[1]

    if start and len(start.get("lnphi", ())) == nG and len(start["Dhat"]) == nP:
        st = [start["lnphi"], start["lnchi"], start["lnpsi"], start["Dhat"]]
    else:
        st = [[0.0] * nG, [0.0] * nL, [0.0] * nK, net.D0]
    a = Args()
    (lnphi, a.lnphi), (lnchi, a.lnchi), (lnpsi, a.lnpsi), (Dh, a.Dh) = [dbls(x) for x in st]
    a.nP, a.nL, a.nK, a.nM, a.nG = nP, nL, nK, nM, nG
    a.spill = SPILL.get(spill, 0)
    gp, (gg, gu) = _csr(grp, 2)
    a.grp_ptr, a.grp_g, a.grp_u = ints(gp), ints(gg), D(gu)
    lp, (ll, lv) = _csr(net.L, 2)
    a.L_ptr, a.L_l, a.L_v = ints(lp), ints(ll), D(lv)
    fp, (fl, fu) = _csr(net.F, 2)
    a.F_ptr, a.F_l, a.F_u = ints(fp), ints(fl), D(fu)
    a.pool, a.m_of = ints(net.pool), ints(net.m_of)
    a.D0, a.W, a.sp, a.C, a.K = D(net.D0), D(net.W), D(net.sp), D(net.C), D(net.K)
    a.hasOrder = 0 if order is None else 1
    if order is not None:
        op_, (og,) = _csr([[(g,) for g in order[l]] for l in range(nL)], 1)
        a.ord_ptr, a.ord_g = ints(op_), ints(og)
    if spill in ("others", "rounds+others"):
        hgrp, hrecv, hshare = SV._handover(net)
        a.nH = len(hrecv)
        hp, (hh, hf) = _csr(hrecv, 2)
        a.hgrp, a.hrecv_ptr, a.hrecv_h, a.hrecv_f, a.hshare = ints(hgrp), ints(hp), ints(hh), D(hf), D(hshare)
    if spill.startswith("rounds"):
        cells = getattr(net, "cells", None) or []
        a.nCells = len(cells)
        cp, (ci, cd, cw, cs) = _csr(cells, 4)
        a.cell_ptr, a.cell_i, a.cell_d, a.cell_w, a.cell_s = ints(cp), ints(ci), D(cd), D(cw), D(cs)
    a.tol, a.theta, a.maxit, a.round_factor = tol, theta, maxit, round_factor
    a.open_power = float(SV.OPEN_POWER if open_power is None else open_power)
    outs = {}
    for k, n in (("X", nP), ("Phi", nP), ("Sold", nL), ("E", nL), ("Load", nL), ("Asked", nM), ("Turned", nM)):
        outs[k], ptr = dbls([0.0] * n)
        setattr(a, k, ptr)
    lib.flow_solve(ctypes.byref(a))
    r = {k: list(v) for k, v in outs.items()}
    r.update({"Dhat": list(Dh), "lnphi": list(lnphi), "lnchi": list(lnchi), "lnpsi": list(lnpsi), "Sweeps": int(a.sweeps)})
    return r
