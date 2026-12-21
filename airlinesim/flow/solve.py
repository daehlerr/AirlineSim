"""flow/solve.py -- build 73 (flow-model phase F1): one class's month of flow, travellers' second choices included, with the
game's exact seat law (a minimum). Standard library only.

The plain damped fixed point of the prototype report (section 5.2, prototype 2 section 11, step 2 section 12), which the
to-do 241 report showed comes to rest where the general ODE  tau ds/dt = V(s) - s  does: each sweep moves every acceptance a
step theta toward what the network makes of the current loads. The step shrinks when the loads start to swing and grows
back while they settle.

  phi    a leg's acceptance for new sales: min(1, max(C - Ereq, 0) / R)   (first come, first served, until 1978)
         from SeatValuesFromYear: per leg and market, markets in order of reference fare, highest first; each gets what
         the markets above it leave (exact in one pass, section 12.3)
  chi    a leg's acceptance for priority riders (through passengers staying on board, passengers changing planes):
         min(1, C / Ereq); those who find it full are lost
  psi    an onward seat pool's acceptance (connecting tickets): min(1, K / Q)
  Dhat   each path's requests: first choices D0 plus second choices of travellers whose first choice was full
"""
import math
import sys
from ..xmath import xexp, xlog, xpow, psum as sum    # to-do 452: the game's own mathematics and adding up

TINY = 1e-300


def _lnmin1(num, den):
    if den <= 1e-12:
        return 0.0
    v = xlog(max(num, TINY)) - xlog(den)
    return v if v < 0.0 else 0.0


def _groups(net, values):
    """the seat-law groups: one per leg (first come, first served) or one per (leg, market) (seat values). Returns
    (grp: per path a list of (group, u), gleg: per group its leg, order: per leg its groups highest fare first)"""
    if not values:
        return [[(l, u) for l, u in f] for f in net.F], list(range(len(net.C))), None
    rank = {m: r for r, m in enumerate(sorted(range(len(net.mk)), key=lambda m: -net.mk[m]["PrefE"]))}
    gid, gleg = {}, []
    grp = []
    for p, f in enumerate(net.F):
        row = []
        for l, u in f:
            key = (l, rank[net.m_of[p]])
            if key not in gid:
                gid[key] = len(gleg)
                gleg.append(l)
            row.append((gid[key], u))
        grp.append(row)
    order = [[] for _ in net.C]
    for (l, r), g in sorted(gid.items()):
        order[l].append(g)
    return grp, gleg, order


def _handover(net):
    """build 74, second choices as the weekly split hands them on (weekly.share_table): the first choices an airline turns
    away in a market go to the market's other airlines in proportion to their weights (Other Airlines neither gives nor
    takes), and within an airline to its offers in proportion to their first choices. Returns (per path its owner group or
    -1, per group its market and owner, per group the receivers [(group, weight share)], per path its share of its group)"""
    gid, gm = {}, []
    grp = []
    for p, P in enumerate(net.P):
        if P["Kind"] == "OA":
            grp.append(-1)
            continue
        k = (P["m"], P["Owner"])
        if k not in gid:
            gid[k] = len(gm)
            gm.append(k)
        grp.append(gid[k])
    d0 = [0.0] * len(gm)
    for p, g in enumerate(grp):
        if g >= 0:
            d0[g] += net.D0[p]
    share = [net.D0[p] / d0[g] if g >= 0 and d0[g] > 0 else 0.0 for p, g in enumerate(grp)]
    recv = []
    for g, (m, o) in enumerate(gm):
        w = net.mk[m].get("OwnerW") or {}
        rest = sum(v for q, v in w.items() if q != o)
        recv.append([(gid[(m, q)], v / rest) for q, v in sorted(w.items()) if q != o and (m, q) in gid and rest > 0])
    return grp, recv, share


# build 75: how sharply a full offer drops out of the second choices (see solve, "rounds"): in one process 8 (the round
# holds every airline's offers and Other Airlines', and a cheap full Other Airlines' offer must not keep the second choices);
# under the weekly split 1 (each airline's own offers; a sharper drop gave 2% more revenue than the game in the same month
# of January 1949 and +15% net worth by 1950, against -0.4% and +3% with 1)
OPEN_POWER = 8
OPEN_POWER_SPLIT = 1


def solve(net, values=False, tol=1e-4, theta=0.5, maxit=5000, start=None, spill="all", open_power=None, round_factor=1.0):
    """to-do 452 (choice D2): the solve by the C++ library when it has been built and has passed its check
    (flow/fastsolve.py), by the Python code below otherwise; the numbers are the same to the last digit either way"""
    from . import fastsolve as FS
    if FS.ready():
        return FS.solve(sys.modules[__name__], net, values, tol, theta, maxit, start, spill, open_power, round_factor)
    return solve_py(net, values, tol, theta, maxit, start, spill, open_power, round_factor)


def solve_py(net, values=False, tol=1e-4, theta=0.5, maxit=5000, start=None, spill="all", open_power=None, round_factor=1.0):
    """spill: "all" second choices among every offer of the market with seats (the estimates); "others" (Flow mode under
    the weekly split, as the game) an airline's turned-away first choices are handed to the market's other airlines;
    "none" travellers who find no seat are lost"""
    """the month's flow of one class. start: an earlier result on the same network (a what-if starts from the month's
    solution and needs only a few sweeps). Returns per path X (travellers), Phi (acceptance), Dhat (requests); per leg
    Sold (new sales), E (priority riders carried), Load; per market Turned (requests not carried); Sweeps"""
    nP, nL, nK, nM = len(net.P), len(net.C), len(net.K), len(net.mk)
    C, K = net.C, net.K
    grp, gleg, order = _groups(net, values)
    nG = len(gleg)
    L, pool, m_of, D0, W, sp = net.L, net.pool, net.m_of, net.D0, net.W, net.sp
    if start and len(start.get("lnphi", ())) == nG and len(start["Dhat"]) == nP:
        lnphi, lnchi, lnpsi = list(start["lnphi"]), list(start["lnchi"]), list(start["lnpsi"])
        Dh = list(start["Dhat"])
    else:
        lnphi, lnchi, lnpsi, Dh = [0.0] * nG, [0.0] * nL, [0.0] * nK, list(D0)
    exp, log = xexp, xlog
    if spill in ("others", "rounds+others"):
        hgrp, hrecv, hshare = _handover(net)
        nH = len(hrecv)
    if spill.startswith("rounds"):
        cells = getattr(net, "cells", None) or []
    Xo, last, it = None, float("inf"), 0
    lnPhi, X = [0.0] * nP, [0.0] * nP
    for it in range(1, maxit + 1):
        Rg, Ereq, Q = [0.0] * nG, [0.0] * nL, [0.0] * nK
        blocked, wopen = [0.0] * nM, [0.0] * nM
        big = 1.0
        for p in range(nP):
            s = 0.0
            for g, u in grp[p]:
                s += u * lnphi[g]
            for l, v in L[p]:
                s += v * lnchi[l]
            k = pool[p]
            if k >= 0:
                s += lnpsi[k]
            lnPhi[p] = s
            Phi = exp(s)
            d = Dh[p]
            x = d * Phi
            X[p] = x
            if x > big:
                big = x
            for g, u in grp[p]:
                Rg[g] += u * d * exp(s - u * lnphi[g])
            for l, v in L[p]:
                Ereq[l] += v * d * exp(s - v * lnchi[l])
            if k >= 0:
                Q[k] += x / exp(lnpsi[k])
            m = m_of[p]
            blocked[m] += D0[p] * (1.0 - Phi)
            wopen[m] += W[p] * Phi
        if Xo is not None:
            ch = max(abs(a - b) for a, b in zip(X, Xo)) / big if nP else 0.0
            if ch < tol:
                break
            theta = max(0.05, theta * 0.7) if ch > last else min(0.5, theta * 1.05)
            last = ch
        Xo = list(X)
        for l in range(nL):
            lnchi[l] += theta * (_lnmin1(C[l], Ereq[l]) - lnchi[l])
        if order is None:
            for l in range(nL):
                lnphi[l] += theta * (_lnmin1(max(C[l] - Ereq[l], 1e-6 * C[l]), Rg[l]) - lnphi[l])
        else:
            for l in range(nL):
                A = max(C[l] - min(Ereq[l], C[l]), 0.0)
                above = 0.0
                for g in order[l]:
                    r = Rg[g]
                    got = min(max(A - above, 1e-9 * C[l]), max(r, 1e-12))
                    lnphi[g] = min(0.0, log(max(got, TINY) / max(r, 1e-12)))
                    above += r
        for k in range(nK):
            lnpsi[k] += theta * (_lnmin1(K[k], Q[k]) - lnpsi[k])
        if spill == "all":
            for p in range(nP):
                m = m_of[p]
                Phi = exp(lnPhi[p])
                sp2 = blocked[m] * W[p] * Phi / max(wopen[m], TINY) * sp[p]
                Dh[p] += theta * (D0[p] + sp2 - Dh[p])
        elif spill == "others":
            lost = [0.0] * nH
            for p in range(nP):
                g = hgrp[p]
                if g >= 0:
                    lost[g] += D0[p] * (1.0 - exp(lnPhi[p]))
            got = [0.0] * nH
            for g in range(nH):
                if lost[g] > 0:
                    for h, f in hrecv[g]:
                        got[h] += lost[g] * f
            for p in range(nP):
                g = hgrp[p]
                Dh[p] += theta * (D0[p] + (got[g] * hshare[p] if g >= 0 else 0.0) - Dh[p])
        elif spill.startswith("rounds"):
            # build 75, as the game: travellers whose offer is full try the other offers of the same departure round
            # (demand.share_travellers), and under the weekly split those still without a seat go to the pair's other
            # airlines (weekly.share_table)
            # An offer that is full takes no part in the second choices (the game shares the excess among the open
            # offers only): its weight counts by its acceptance to the power op (OPEN_POWER), 1 when it has room, near 0 when
            # it turns many away (until build 75's fix, by its acceptance: a cheap full offer such as Other Airlines'
            # then kept most of the second choices, which were lost)
            op = OPEN_POWER if open_power is None else open_power
            sec = [0.0] * nP
            for row in cells:
                blk, wop = 0.0, 0.0
                for i, d, w, s_ in row:
                    ph = exp(lnPhi[i])
                    blk += d * (1.0 - ph)
                    wop += w * xpow(ph, op)
                if blk <= 0.0 or wop <= TINY:
                    continue
                f = blk / wop
                for i, d, w, s_ in row:
                    sec[i] += f * w * xpow(exp(lnPhi[i]), op) * s_
            # build 75 (Richard's choice, 12 Nov 2026): a fitted factor (flow.mode.round_factor) when the airlines decide
            # as under the weekly split: the game's in-round second choices are fewer than these (its rounds see each
            # departure full or not, the model the period's average)
            if round_factor != 1.0:
                sec = [x * round_factor for x in sec]
            if spill == "rounds+others":
                lost = [0.0] * nH
                for p in range(nP):
                    g = hgrp[p]
                    if g >= 0:
                        lost[g] += (D0[p] + sec[p]) * (1.0 - exp(lnPhi[p]))
                got = [0.0] * nH
                for g in range(nH):
                    if lost[g] > 0:
                        for h, f in hrecv[g]:
                            got[h] += lost[g] * f
                for p in range(nP):
                    g = hgrp[p]
                    if g >= 0:
                        sec[p] += got[g] * hshare[p]
            for p in range(nP):
                Dh[p] += theta * (D0[p] + sec[p] - Dh[p])
        else:
            for p in range(nP):
                Dh[p] = D0[p]
    sold, E = [0.0] * nL, [0.0] * nL
    turned = [0.0] * nM
    asked = [0.0] * nM
    for p in range(nP):
        for l, u in net.F[p]:
            sold[l] += u * X[p]
        for l, v in L[p]:
            E[l] += v * X[p]
        asked[m_of[p]] += D0[p]
        turned[m_of[p]] += D0[p] - X[p]
    load = [s + min(e, c) for s, e, c in zip(sold, E, C)]
    return {"X": X, "Phi": [exp(v) for v in lnPhi], "Dhat": Dh, "lnphi": lnphi, "lnchi": lnchi, "lnpsi": lnpsi,
            "Sold": sold, "E": E, "Load": load, "Asked": asked, "Turned": [max(0.0, t) for t in turned], "Sweeps": it}
