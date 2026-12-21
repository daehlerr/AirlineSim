// AirlineSim C++ engine (to-do 452). xmath.hpp: the game's own mathematics, line for line as airlinesim/xmath.py.
// Only + - * /, square root and powers of two are used, which IEEE arithmetic defines exactly, so these give the same
// result as the Python functions on every machine. Compile with -ffp-contract=off and never with -ffast-math.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>

namespace asim {

inline double xexp(double x) {
    static const double LN2HI = 6.93147180369123816490e-01, LN2LO = 1.90821492927058770002e-10, INVLN2 = 1.44269504088896338700e+00,
        P1 = 1.66666666666666019037e-01, P2 = -2.77777777770155933842e-03, P3 = 6.61375632143793436117e-05,
        P4 = -1.65339022054652515390e-06, P5 = 4.13813679705723846039e-08;
    if (x != x) return x;
    if (x > 709.782712893384) return std::numeric_limits<double>::infinity();
    if (x < -745.1332191019411) return 0.0;
    double ax = x < 0.0 ? -x : x, hi, lo;
    int k;
    if (ax > 0.34657359027997264) {
        if (ax < 1.0397207708399179) k = x < 0.0 ? -1 : 1;
        else k = (int)(INVLN2 * x + (x < 0.0 ? -0.5 : 0.5));
        hi = x - k * LN2HI;
        lo = k * LN2LO;
        x = hi - lo;
    } else if (ax > 3.725290298461914e-09) {
        k = 0; hi = x; lo = 0.0;
    } else {
        return 1.0 + x;
    }
    double xx = x * x;
    double c = x - xx * (P1 + xx * (P2 + xx * (P3 + xx * (P4 + xx * P5))));
    double y = 1.0 + (x * c / (2.0 - c) - lo + hi);
    return k == 0 ? y : std::ldexp(y, k);
}

inline double xlog(double x) {
    static const double LN2HI = 6.93147180369123816490e-01, LN2LO = 1.90821492927058770002e-10,
        LG1 = 6.666666666666735130e-01, LG2 = 3.999999999940941908e-01, LG3 = 2.857142874366239149e-01, LG4 = 2.222219843214978396e-01,
        LG5 = 1.818357216161805012e-01, LG6 = 1.531383769920937332e-01, LG7 = 1.479819860511658591e-01;
    if (x != x || x == std::numeric_limits<double>::infinity()) return x;
    if (x <= 0.0) throw std::domain_error("math domain error");
    int k;
    double m = std::frexp(x, &k);
    if (m < 0.7071067811865476) { m = m + m; k -= 1; }
    double f = m - 1.0;
    if (f == 0.0) return k * LN2HI + k * LN2LO;
    double hfsq = 0.5 * f * f;
    double s = f / (2.0 + f);
    double z = s * s;
    double w = z * z;
    double t1 = w * (LG2 + w * (LG4 + w * LG6));
    double t2 = z * (LG1 + w * (LG3 + w * (LG5 + w * LG7)));
    double r = t2 + t1;
    return s * (hfsq + r) + k * LN2LO - hfsq + f + k * LN2HI;
}

inline double xpow(double x, double y) {
    if (y == 0.0) return 1.0;
    if (x != x || y != y) return x + y;
    if (-64.0 <= y && y <= 64.0 && y == (double)(int)y) {
        int n = (int)y;
        bool neg = n < 0;
        if (neg) n = -n;
        double r = 1.0, b = x;
        while (n) {
            if (n & 1) r = r * b;
            n >>= 1;
            if (n) b = b * b;
        }
        return neg ? 1.0 / r : r;
    }
    if (x > 0.0) return y == 0.5 ? std::sqrt(x) : xexp(y * xlog(x));
    if (x == 0.0) {
        if (y > 0.0) return 0.0;
        throw std::domain_error("0.0 cannot be raised to a negative power");
    }
    if (y == std::trunc(y)) {
        double r = xexp(y * xlog(-x));
        return std::fmod(y, 2.0) != 0.0 ? -r : r;
    }
    throw std::domain_error("math domain error");
}

namespace xdetail {
inline double ksin(double x, double y) {
    static const double S1 = -1.66666666666666324348e-01, S2 = 8.33333333332248946124e-03, S3 = -1.98412698298579493134e-04,
        S4 = 2.75573137070700676789e-06, S5 = -2.50507602534068634195e-08, S6 = 1.58969099521155010221e-10;
    double z = x * x, w = z * z;
    double r = S2 + z * (S3 + z * S4) + z * w * (S5 + z * S6);
    double v = z * x;
    return x - ((z * (0.5 * y - v * r) - y) - v * S1);
}
inline double kcos(double x, double y) {
    static const double C1 = 4.16666666666666019037e-02, C2 = -1.38888888888741095749e-03, C3 = 2.48015872894767294178e-05,
        C4 = -2.75573143513906633035e-07, C5 = 2.08757232129817482790e-09, C6 = -1.13596475577881948265e-11;
    double z = x * x, w = z * z;
    double r = z * (C1 + z * (C2 + z * C3)) + w * w * (C4 + z * (C5 + z * C6));
    double hz = 0.5 * z;
    w = 1.0 - hz;
    return w + (((1.0 - w) - hz) + (z * r - x * y));
}
inline int reduce(double x, double& y0, double& y1) {
    static const double INVPIO2 = 6.36619772367581382433e-01, PIO2_1 = 1.57079632673412561417e+00, PIO2_1T = 6.07710050650619224932e-11,
        PIO4 = 0.7853981633974483;
    if (-PIO4 <= x && x <= PIO4) { y0 = x; y1 = 0.0; return 0; }
    if (!(-1e5 <= x && x <= 1e5)) throw std::domain_error("xsin, xcos: |x| over 100000");
    double t = x * INVPIO2;
    int n = (int)(t + (t >= 0.0 ? 0.5 : -0.5));
    double r = x - n * PIO2_1;
    double w = n * PIO2_1T;
    y0 = r - w;
    y1 = (r - y0) - w;
    return n & 3;
}
inline double asin_r(double z) {
    static const double PS0 = 1.66666666666666657415e-01, PS1 = -3.25565818622400915405e-01, PS2 = 2.01212532134862925881e-01,
        PS3 = -4.00555345006794114027e-02, PS4 = 7.91534994289814532176e-04, PS5 = 3.47933107596021167570e-05,
        QS1 = -2.40339491173441421878e+00, QS2 = 2.02094576023350569471e+00, QS3 = -6.88283971605453293030e-01, QS4 = 7.70381505559019352791e-02;
    double p = z * (PS0 + z * (PS1 + z * (PS2 + z * (PS3 + z * (PS4 + z * PS5)))));
    double q = 1.0 + z * (QS1 + z * (QS2 + z * (QS3 + z * QS4)));
    return p / q;
}
}  // namespace xdetail

inline double xsin(double x) {
    double y0, y1;
    switch (xdetail::reduce(x, y0, y1)) {
        case 0: return xdetail::ksin(y0, y1);
        case 1: return xdetail::kcos(y0, y1);
        case 2: return -xdetail::ksin(y0, y1);
        default: return -xdetail::kcos(y0, y1);
    }
}
inline double xcos(double x) {
    double y0, y1;
    switch (xdetail::reduce(x, y0, y1)) {
        case 0: return xdetail::kcos(y0, y1);
        case 1: return -xdetail::ksin(y0, y1);
        case 2: return -xdetail::kcos(y0, y1);
        default: return xdetail::ksin(y0, y1);
    }
}
inline double xasin(double x) {
    static const double PIO2_HI = 1.57079632679489655800e+00, PIO2_LO = 6.12323399573676603587e-17;
    if (x != x) return x;
    double ax = x < 0.0 ? -x : x;
    if (ax >= 1.0) {
        if (ax == 1.0) return x * PIO2_HI + x * PIO2_LO;
        throw std::domain_error("math domain error");
    }
    if (ax < 0.5) {
        if (ax < 1.4901161193847656e-08) return x;
        return x + x * xdetail::asin_r(x * x);
    }
    double z = (1.0 - ax) * 0.5;
    double s = std::sqrt(z);
    double r = xdetail::asin_r(z);
    double v;
    if (ax >= 0.975) {
        v = PIO2_HI - (2.0 * (s + s * r) - PIO2_LO);
    } else {
        uint64_t bits; std::memcpy(&bits, &s, 8); bits &= 0xFFFFFFFF00000000ULL;
        double f; std::memcpy(&f, &bits, 8);
        double c = (z - f * f) / (s + f);
        v = 0.5 * PIO2_HI - (2.0 * s * r - (PIO2_LO - 2.0 * c) - (0.5 * PIO2_HI - 2.0 * f));
    }
    return x < 0.0 ? -v : v;
}

// sum, adding plainly, left to right (Python: xmath.psum)
template <class It> inline double psum(It first, It last, double start = 0.0) {
    for (; first != last; ++first) start = start + *first;
    return start;
}

}  // namespace asim
