// AirlineSim (to-do 452, choice D2): flow/solve.py's solve() in C++, an optional library for the Python game.
// The same arithmetic in the same order with the game's own mathematics (xmath.hpp = airlinesim/xmath.py), so the
// result is the same to the last digit; flow/fastsolve.py checks that before it uses the library, and without the
// library the game runs its Python code as before.
// Build: python3 tools/build_native.py   (g++ -O2 -ffp-contract=off -shared -fPIC -o libflowsolve.so flowsolve.cpp)
#include "xmath.hpp"
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdint>
extern "C" {
static const double TINY = 1e-300;
static inline double lnmin1(double num, double den) {
    if (den <= 1e-12) return 0.0;
    double v = asim::xlog(std::max(num, TINY)) - asim::xlog(den);
    return v < 0.0 ? v : 0.0;
}
// CSR lists: grp (per path: group,u), L (per path: leg,v), order (per leg: groups; nOrder<0 => first come first served),
// cells (rows of i,d,w,s), hrecv (per handover group: h,f), F (per path: leg,u)
struct Args {
    int64_t nP, nL, nK, nM, nG, nH, nCells; int64_t hasOrder; int64_t spill; // 0 none,1 all,2 others,3 rounds,4 rounds+others
    const int64_t *grp_ptr, *grp_g; const double *grp_u;
    const int64_t *L_ptr, *L_l; const double *L_v;
    const int64_t *F_ptr, *F_l; const double *F_u;
    const int64_t *pool, *m_of; const double *D0, *W, *sp, *C, *K;
    const int64_t *ord_ptr, *ord_g;
    const int64_t *cell_ptr, *cell_i; const double *cell_d, *cell_w, *cell_s;
    const int64_t *hgrp, *hrecv_ptr, *hrecv_h; const double *hrecv_f, *hshare;
    double tol, theta, open_power, round_factor; int64_t maxit;
    double *lnphi, *lnchi, *lnpsi, *Dh;            // in: start, out: result
    double *X, *Phi, *Sold, *E, *Load, *Asked, *Turned; int64_t sweeps;
};
void flow_solve(Args *a) {
    const int64_t nP = a->nP, nL = a->nL, nK = a->nK, nM = a->nM, nG = a->nG, nH = a->nH;
    double *lnphi = a->lnphi, *lnchi = a->lnchi, *lnpsi = a->lnpsi, *Dh = a->Dh, *X = a->X;
    const double *C = a->C, *K = a->K, *D0 = a->D0, *W = a->W;
    std::vector<double> Rg(nG), Ereq(nL), Q(nK), blocked(nM), wopen(nM), lnPhi(nP, 0.0), Xo(nP), sec(nP), lost(nH), got(nH);
    bool haveXo = false; double last = INFINITY, theta = a->theta; int64_t it = 0;
    for (int64_t p = 0; p < nP; p++) X[p] = 0.0;
    for (it = 1; it <= a->maxit; it++) {
        std::fill(Rg.begin(), Rg.end(), 0.0); std::fill(Ereq.begin(), Ereq.end(), 0.0); std::fill(Q.begin(), Q.end(), 0.0);
        std::fill(blocked.begin(), blocked.end(), 0.0); std::fill(wopen.begin(), wopen.end(), 0.0);
        double big = 1.0;
        for (int64_t p = 0; p < nP; p++) {
            double s = 0.0;
            for (int64_t j = a->grp_ptr[p]; j < a->grp_ptr[p + 1]; j++) s += a->grp_u[j] * lnphi[a->grp_g[j]];
            for (int64_t j = a->L_ptr[p]; j < a->L_ptr[p + 1]; j++) s += a->L_v[j] * lnchi[a->L_l[j]];
            int64_t k = a->pool[p];
            if (k >= 0) s += lnpsi[k];
            lnPhi[p] = s;
            double Phi = asim::xexp(s), d = Dh[p], x = d * Phi;
            X[p] = x;
            if (x > big) big = x;
            for (int64_t j = a->grp_ptr[p]; j < a->grp_ptr[p + 1]; j++) { double u = a->grp_u[j]; Rg[a->grp_g[j]] += u * d * asim::xexp(s - u * lnphi[a->grp_g[j]]); }
            for (int64_t j = a->L_ptr[p]; j < a->L_ptr[p + 1]; j++) { double v = a->L_v[j]; Ereq[a->L_l[j]] += v * d * asim::xexp(s - v * lnchi[a->L_l[j]]); }
            if (k >= 0) Q[k] += x / asim::xexp(lnpsi[k]);
            int64_t m = a->m_of[p];
            blocked[m] += D0[p] * (1.0 - Phi);
            wopen[m] += W[p] * Phi;
        }
        if (haveXo) {
            double ch = 0.0;
            if (nP) { for (int64_t p = 0; p < nP; p++) ch = std::max(ch, std::fabs(X[p] - Xo[p])); ch = ch / big; }
            if (ch < a->tol) break;
            theta = ch > last ? std::max(0.05, theta * 0.7) : std::min(0.5, theta * 1.05);
            last = ch;
        }
        for (int64_t p = 0; p < nP; p++) Xo[p] = X[p];
        haveXo = true;
        for (int64_t l = 0; l < nL; l++) lnchi[l] += theta * (lnmin1(C[l], Ereq[l]) - lnchi[l]);
        if (!a->hasOrder) {
            for (int64_t l = 0; l < nL; l++) lnphi[l] += theta * (lnmin1(std::max(C[l] - Ereq[l], 1e-6 * C[l]), Rg[l]) - lnphi[l]);
        } else {
            for (int64_t l = 0; l < nL; l++) {
                double A = std::max(C[l] - std::min(Ereq[l], C[l]), 0.0), above = 0.0;
                for (int64_t j = a->ord_ptr[l]; j < a->ord_ptr[l + 1]; j++) {
                    int64_t g = a->ord_g[j]; double r = Rg[g];
                    double gt = std::min(std::max(A - above, 1e-9 * C[l]), std::max(r, 1e-12));
                    lnphi[g] = std::min(0.0, asim::xlog(std::max(gt, TINY) / std::max(r, 1e-12)));
                    above += r;
                }
            }
        }
        for (int64_t k = 0; k < nK; k++) lnpsi[k] += theta * (lnmin1(K[k], Q[k]) - lnpsi[k]);
        if (a->spill == 1) {
            for (int64_t p = 0; p < nP; p++) {
                int64_t m = a->m_of[p]; double Phi = asim::xexp(lnPhi[p]);
                double sp2 = blocked[m] * W[p] * Phi / std::max(wopen[m], TINY) * a->sp[p];
                Dh[p] += theta * (D0[p] + sp2 - Dh[p]);
            }
        } else if (a->spill == 2) {
            std::fill(lost.begin(), lost.end(), 0.0); std::fill(got.begin(), got.end(), 0.0);
            for (int64_t p = 0; p < nP; p++) { int64_t g = a->hgrp[p]; if (g >= 0) lost[g] += D0[p] * (1.0 - asim::xexp(lnPhi[p])); }
            for (int64_t g = 0; g < nH; g++) if (lost[g] > 0) for (int64_t j = a->hrecv_ptr[g]; j < a->hrecv_ptr[g + 1]; j++) got[a->hrecv_h[j]] += lost[g] * a->hrecv_f[j];
            for (int64_t p = 0; p < nP; p++) { int64_t g = a->hgrp[p]; Dh[p] += theta * (D0[p] + (g >= 0 ? got[g] * a->hshare[p] : 0.0) - Dh[p]); }
        } else if (a->spill >= 3) {
            double op = a->open_power;
            std::fill(sec.begin(), sec.end(), 0.0);
            for (int64_t r = 0; r < a->nCells; r++) {
                double blk = 0.0, wop = 0.0;
                for (int64_t j = a->cell_ptr[r]; j < a->cell_ptr[r + 1]; j++) { double ph = asim::xexp(lnPhi[a->cell_i[j]]); blk += a->cell_d[j] * (1.0 - ph); wop += a->cell_w[j] * asim::xpow(ph, op); }
                if (blk <= 0.0 || wop <= TINY) continue;
                double f = blk / wop;
                for (int64_t j = a->cell_ptr[r]; j < a->cell_ptr[r + 1]; j++) { int64_t i = a->cell_i[j]; sec[i] += f * a->cell_w[j] * asim::xpow(asim::xexp(lnPhi[i]), op) * a->cell_s[j]; }
            }
            if (a->round_factor != 1.0) for (int64_t p = 0; p < nP; p++) sec[p] = sec[p] * a->round_factor;
            if (a->spill == 4) {
                std::fill(lost.begin(), lost.end(), 0.0); std::fill(got.begin(), got.end(), 0.0);
                for (int64_t p = 0; p < nP; p++) { int64_t g = a->hgrp[p]; if (g >= 0) lost[g] += (D0[p] + sec[p]) * (1.0 - asim::xexp(lnPhi[p])); }
                for (int64_t g = 0; g < nH; g++) if (lost[g] > 0) for (int64_t j = a->hrecv_ptr[g]; j < a->hrecv_ptr[g + 1]; j++) got[a->hrecv_h[j]] += lost[g] * a->hrecv_f[j];
                for (int64_t p = 0; p < nP; p++) { int64_t g = a->hgrp[p]; if (g >= 0) sec[p] += got[g] * a->hshare[p]; }
            }
            for (int64_t p = 0; p < nP; p++) Dh[p] += theta * (D0[p] + sec[p] - Dh[p]);
        } else {
            for (int64_t p = 0; p < nP; p++) Dh[p] = D0[p];
        }
    }
    if (it > a->maxit) it = a->maxit;
    for (int64_t l = 0; l < nL; l++) { a->Sold[l] = 0.0; a->E[l] = 0.0; }
    for (int64_t m = 0; m < nM; m++) { a->Asked[m] = 0.0; a->Turned[m] = 0.0; }
    for (int64_t p = 0; p < nP; p++) {
        for (int64_t j = a->F_ptr[p]; j < a->F_ptr[p + 1]; j++) a->Sold[a->F_l[j]] += a->F_u[j] * X[p];
        for (int64_t j = a->L_ptr[p]; j < a->L_ptr[p + 1]; j++) a->E[a->L_l[j]] += a->L_v[j] * X[p];
        a->Asked[a->m_of[p]] += D0[p];
        a->Turned[a->m_of[p]] += D0[p] - X[p];
    }
    for (int64_t l = 0; l < nL; l++) a->Load[l] = a->Sold[l] + std::min(a->E[l], C[l]);
    for (int64_t m = 0; m < nM; m++) a->Turned[m] = std::max(0.0, a->Turned[m]);
    for (int64_t p = 0; p < nP; p++) a->Phi[p] = asim::xexp(lnPhi[p]);
    a->sweeps = it;
}
// for the check at loading: the own mathematics must give Python's digits
double flow_xexp(double x) { return asim::xexp(x); }
double flow_xlog(double x) { return asim::xlog(x); }
double flow_xpow(double x, double y) { return asim::xpow(x, y); }
int64_t flow_version() { return 1; }
}
