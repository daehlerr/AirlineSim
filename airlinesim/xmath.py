"""The game's own mathematics (to-do 452 step 0, after to-do 240's util.xexp and util.psum).

A game must play to the same cent on every machine, in every Python and in the C++ engine. IEEE arithmetic gives every
machine the same + - * / and square root, but exp, log, powers, sine, cosine and arcsine come from each system's own
library and may differ in the last digit, and Python's sum() adds decimal numbers with a correction from CPython 3.12 on
and plainly in PyPy and older Pythons. So the rules of the game use only the functions below, which are written with
+ - * /, square root and powers of two alone (the methods of the fdlibm / musl C libraries), and the C++ engine carries
the same functions line for line (engine/xmath.hpp).

  xexp(x)      e to the power x
  xlog(x)      natural logarithm (x > 0)
  xpow(x, y)   x to the power y: a whole y up to 64 by repeated multiplication, y = 0.5 the square root, otherwise
               xexp(y * xlog(x))
  xsin, xcos   sine and cosine (|x| up to 100000 radians)
  xasin(x)     arcsine
  xerf, xerfc  the error function and 1 minus it
  xgauss(rng)  a normal number (mean 0, deviation 1) from two of rng's random() numbers
  psum(items)  sum, adding plainly, left to right

Each is within a unit or two in the last place of the exact value, except xpow with a y that is not whole (about
14 digits; the same on every machine, which is what matters). The pages (maps, charts) may use the math module.
"""
import math
import struct

_LN2HI = 6.93147180369123816490e-01
_LN2LO = 1.90821492927058770002e-10
_INVLN2 = 1.44269504088896338700e+00
_P1 = 1.66666666666666019037e-01
_P2 = -2.77777777770155933842e-03
_P3 = 6.61375632143793436117e-05
_P4 = -1.65339022054652515390e-06
_P5 = 4.13813679705723846039e-08
_ldexp = math.ldexp
_frexp = math.frexp
_sqrt = math.sqrt
_INF = float("inf")


def xexp(x):
    """e to the power x, the game's own (see above)"""
    x = float(x)
    if x != x:
        return x
    if x > 709.782712893384:
        return _INF
    if x < -745.1332191019411:
        return 0.0
    ax = -x if x < 0.0 else x
    if ax > 0.34657359027997264:          # |x| > ln 2 / 2: x = k ln 2 + r
        if ax < 1.0397207708399179:       # |x| < 3 ln 2 / 2
            k = -1 if x < 0.0 else 1
        else:
            k = int(_INVLN2 * x + (-0.5 if x < 0.0 else 0.5))
        hi = x - k * _LN2HI
        lo = k * _LN2LO
        x = hi - lo
    elif ax > 3.725290298461914e-09:      # 2 ** -28
        k = 0
        hi = x
        lo = 0.0
    else:
        return 1.0 + x
    xx = x * x
    c = x - xx * (_P1 + xx * (_P2 + xx * (_P3 + xx * (_P4 + xx * _P5))))
    y = 1.0 + (x * c / (2.0 - c) - lo + hi)
    return y if k == 0 else _ldexp(y, k)


_LG1 = 6.666666666666735130e-01
_LG2 = 3.999999999940941908e-01
_LG3 = 2.857142874366239149e-01
_LG4 = 2.222219843214978396e-01
_LG5 = 1.818357216161805012e-01
_LG6 = 1.531383769920937332e-01
_LG7 = 1.479819860511658591e-01
_SQRT_HALF = 0.7071067811865476


def xlog(x):
    """natural logarithm, the game's own; x <= 0 is an error, as in math.log"""
    x = float(x)
    if x != x or x == _INF:
        return x
    if x <= 0.0:
        raise ValueError("math domain error")
    m, k = _frexp(x)                      # x = m * 2**k, 0.5 <= m < 1
    if m < _SQRT_HALF:
        m = m + m
        k -= 1
    f = m - 1.0
    if f == 0.0:
        return k * _LN2HI + k * _LN2LO
    hfsq = 0.5 * f * f
    s = f / (2.0 + f)
    z = s * s
    w = z * z
    t1 = w * (_LG2 + w * (_LG4 + w * _LG6))
    t2 = z * (_LG1 + w * (_LG3 + w * (_LG5 + w * _LG7)))
    r = t2 + t1
    return s * (hfsq + r) + k * _LN2LO - hfsq + f + k * _LN2HI


def xpow(x, y):
    """x to the power y, the game's own: for a whole y from -64 to 64 by repeated multiplication (squaring, lowest bit
    first), otherwise e to the power y ln x. A negative x with a y that is not whole is an error"""
    x = float(x)
    y = float(y)
    if y == 0.0:
        return 1.0
    if x != x or y != y:
        return x + y
    if -64.0 <= y <= 64.0 and y == int(y):
        n = int(y)
        neg = n < 0
        if neg:
            n = -n
        r = 1.0
        b = x
        while n:
            if n & 1:
                r = r * b
            n >>= 1
            if n:
                b = b * b
        return 1.0 / r if neg else r
    if x > 0.0:
        return _sqrt(x) if y == 0.5 else xexp(y * xlog(x))
    if x == 0.0:
        if y > 0.0:
            return 0.0
        raise ZeroDivisionError("0.0 cannot be raised to a negative power")
    if y == int(y):                       # a negative x to a whole power beyond 64
        r = xexp(y * xlog(-x))
        return -r if int(y) & 1 else r
    raise ValueError("math domain error")


_S1 = -1.66666666666666324348e-01
_S2 = 8.33333333332248946124e-03
_S3 = -1.98412698298579493134e-04
_S4 = 2.75573137070700676789e-06
_S5 = -2.50507602534068634195e-08
_S6 = 1.58969099521155010221e-10
_C1 = 4.16666666666666019037e-02
_C2 = -1.38888888888741095749e-03
_C3 = 2.48015872894767294178e-05
_C4 = -2.75573143513906633035e-07
_C5 = 2.08757232129817482790e-09
_C6 = -1.13596475577881948265e-11
_INVPIO2 = 6.36619772367581382433e-01
_PIO2_1 = 1.57079632673412561417e+00      # the first 33 bits of pi/2
_PIO2_1T = 6.07710050650619224932e-11     # pi/2 - _PIO2_1
_PIO4 = 0.7853981633974483


def _ksin(x, y):
    z = x * x
    w = z * z
    r = _S2 + z * (_S3 + z * _S4) + z * w * (_S5 + z * _S6)
    v = z * x
    return x - ((z * (0.5 * y - v * r) - y) - v * _S1)


def _kcos(x, y):
    z = x * x
    w = z * z
    r = z * (_C1 + z * (_C2 + z * _C3)) + w * w * (_C4 + z * (_C5 + z * _C6))
    hz = 0.5 * z
    w = 1.0 - hz
    return w + (((1.0 - w) - hz) + (z * r - x * y))


def _reduce(x):
    """x = n pi/2 + (y0 + y1) with |y0| <= pi/4; returns (n mod 4, y0, y1)"""
    if -_PIO4 <= x <= _PIO4:
        return 0, x, 0.0
    if not -1e5 <= x <= 1e5:
        raise ValueError("xsin, xcos: |x| over 100000")
    t = x * _INVPIO2
    n = int(t + (0.5 if t >= 0.0 else -0.5))
    r = x - n * _PIO2_1
    w = n * _PIO2_1T
    y0 = r - w
    return n & 3, y0, (r - y0) - w


def xsin(x):
    """sine, the game's own"""
    n, y0, y1 = _reduce(float(x))
    if n == 0:
        return _ksin(y0, y1)
    if n == 1:
        return _kcos(y0, y1)
    if n == 2:
        return -_ksin(y0, y1)
    return -_kcos(y0, y1)


def xcos(x):
    """cosine, the game's own"""
    n, y0, y1 = _reduce(float(x))
    if n == 0:
        return _kcos(y0, y1)
    if n == 1:
        return -_ksin(y0, y1)
    if n == 2:
        return -_kcos(y0, y1)
    return _ksin(y0, y1)


_PIO2_HI = 1.57079632679489655800e+00
_PIO2_LO = 6.12323399573676603587e-17
_PS0 = 1.66666666666666657415e-01
_PS1 = -3.25565818622400915405e-01
_PS2 = 2.01212532134862925881e-01
_PS3 = -4.00555345006794114027e-02
_PS4 = 7.91534994289814532176e-04
_PS5 = 3.47933107596021167570e-05
_QS1 = -2.40339491173441421878e+00
_QS2 = 2.02094576023350569471e+00
_QS3 = -6.88283971605453293030e-01
_QS4 = 7.70381505559019352791e-02
_pack = struct.Struct("<d").pack
_unpack_q = struct.Struct("<Q").unpack
_pack_q = struct.Struct("<Q").pack
_unpack = struct.Struct("<d").unpack


def _asin_r(z):
    p = z * (_PS0 + z * (_PS1 + z * (_PS2 + z * (_PS3 + z * (_PS4 + z * _PS5)))))
    q = 1.0 + z * (_QS1 + z * (_QS2 + z * (_QS3 + z * _QS4)))
    return p / q


def xasin(x):
    """arcsine, the game's own; |x| > 1 is an error, as in math.asin"""
    x = float(x)
    if x != x:
        return x
    ax = -x if x < 0.0 else x
    if ax >= 1.0:
        if ax == 1.0:
            return x * _PIO2_HI + x * _PIO2_LO
        raise ValueError("math domain error")
    if ax < 0.5:
        if ax < 1.4901161193847656e-08:   # 2 ** -26
            return x
        return x + x * _asin_r(x * x)
    z = (1.0 - ax) * 0.5
    s = _sqrt(z)
    r = _asin_r(z)
    if ax >= 0.975:
        v = _PIO2_HI - (2.0 * (s + s * r) - _PIO2_LO)
    else:
        f = _unpack(_pack_q(_unpack_q(_pack(s))[0] & 0xFFFFFFFF00000000))[0]   # s with its low 32 bits cleared
        c = (z - f * f) / (s + f)
        v = 0.5 * _PIO2_HI - (2.0 * s * r - (_PIO2_LO - 2.0 * c) - (0.5 * _PIO2_HI - 2.0 * f))
    return -v if x < 0.0 else v


# to-do 467: the error function, for the share of people above an income (data.flyer_share). The method of fdlibm's
# s_erf.c, with xexp for its exponentials, so the same on every machine and in the C++ engine
_ERX = 8.45062911510467529297e-01
_EFX = 1.28379167095512586316e-01
_PP = (1.28379167095512558561e-01, -3.25042107247001499370e-01, -2.84817495755985104766e-02,
       -5.77027029648944159157e-03, -2.37630166566501626084e-05)
_QQ = (1.0, 3.97917223959155352819e-01, 6.50222499887672944485e-02, 5.08130628187576562776e-03,
       1.32494738004321644526e-04, -3.96022827877536812320e-06)
_PA = (-2.36211856075265944077e-03, 4.14856118683748331666e-01, -3.72207876035701323847e-01,
       3.18346619901161753674e-01, -1.10894694282396677476e-01, 3.54783043256182359371e-02,
       -2.16637559486879084300e-03)
_QA = (1.0, 1.06420880400844228286e-01, 5.40397917702171048937e-01, 7.18286544141962662868e-02,
       1.26171219808761642112e-01, 1.36370839120290507362e-02, 1.19844998467991074170e-02)
_RA = (-9.86494403484714822705e-03, -6.93858572707181764372e-01, -1.05586262253232909814e+01,
       -6.23753324503260060396e+01, -1.62396669462573470355e+02, -1.84605092906711035994e+02,
       -8.12874355063065934246e+01, -9.81432934416914548592e+00)
_SA = (1.0, 1.96512716674392571292e+01, 1.37657754143519042600e+02, 4.34565877475229228821e+02,
       6.45387271733267880336e+02, 4.29008140027567833386e+02, 1.08635005541779435134e+02,
       6.57024977031928170135e+00, -6.04244152148580987438e-02)
_RB = (-9.86494292470009928597e-03, -7.99283237680523006574e-01, -1.77579549177547519889e+01,
       -1.60636384855821916062e+02, -6.37566443368389627722e+02, -1.02509513161107724954e+03,
       -4.83519191608651397019e+02)
_SB = (1.0, 3.03380607434824582924e+01, 3.25792512996573918826e+02, 1.53672958608443695994e+03,
       3.19985821950859553908e+03, 2.55305040643316442583e+03, 4.74528541206955367215e+02,
       -2.24409524465858183362e+01)


def _poly(c, z):
    """c[0] + c[1] z + c[2] z^2 + ..., from the highest power down"""
    r = c[-1]
    for k in range(len(c) - 2, -1, -1):
        r = c[k] + z * r
    return r


def _erfc_tail(ax):
    """erfc(ax) for 1.25 <= ax < 28"""
    s = 1.0 / (ax * ax)
    if ax < 2.857142857142857:            # 1 / 0.35
        q = _poly(_RA, s) / _poly(_SA, s)
    else:
        q = _poly(_RB, s) / _poly(_SB, s)
    z = _unpack(_pack_q(_unpack_q(_pack(ax))[0] & 0xFFFFFFFF00000000))[0]     # ax with its low 32 bits cleared
    return xexp(-z * z - 0.5625) * xexp((z - ax) * (z + ax) + q) / ax


def xerf(x):
    """the error function, the game's own (see above)"""
    x = float(x)
    if x != x:
        return x
    ax = -x if x < 0.0 else x
    if ax < 0.84375:
        if ax < 3.725290298461914e-09:    # 2 ** -28
            return x + _EFX * x
        z = x * x
        return x + x * (_poly(_PP, z) / _poly(_QQ, z))
    if ax < 1.25:
        s = ax - 1.0
        v = _ERX + _poly(_PA, s) / _poly(_QA, s)
    elif ax >= 6.0:
        v = 1.0
    else:
        v = 1.0 - _erfc_tail(ax)
    return -v if x < 0.0 else v


def xerfc(x):
    """1 - xerf(x), kept exact where xerf(x) is near 1; the game's own"""
    x = float(x)
    if x != x:
        return x
    ax = -x if x < 0.0 else x
    if ax < 0.84375:
        if ax < 1.3877787807814457e-17:   # 2 ** -56
            return 1.0 - x
        z = x * x
        y = _poly(_PP, z) / _poly(_QQ, z)
        if x < 0.25:
            return 1.0 - (x + x * y)
        return 0.5 - (x * y + (x - 0.5))
    if ax < 1.25:
        s = ax - 1.0
        q = _poly(_PA, s) / _poly(_QA, s)
        return (1.0 - _ERX) - q if x >= 0.0 else 1.0 + (_ERX + q)
    if ax < 28.0:
        if x < 0.0 and ax >= 6.0:
            return 2.0
        r = _erfc_tail(ax)
        return r if x > 0.0 else 2.0 - r
    return 0.0 if x > 0.0 else 2.0


_TWO_PI = 6.283185307179586


def xgauss(rng):
    """a normal number, mean 0 and deviation 1, from two random() numbers of rng (Box and Muller), the game's own:
    random.gauss uses the system's log, cosine and sine"""
    u1 = rng.random()
    u2 = rng.random()
    return _sqrt(-2.0 * xlog(1.0 - u1)) * xcos(_TWO_PI * u2)


if sum([1e16, 1.0, -1e16]) == 0.0:
    psum = sum                            # this Python's sum() already adds plainly (PyPy, CPython before 3.12)
else:
    def psum(items, start=0):
        """sum(items, start), adding plainly left to right (CPython 3.12+ adds decimal numbers with a correction)"""
        t = start
        for x in items:
            t = t + x
        return t
