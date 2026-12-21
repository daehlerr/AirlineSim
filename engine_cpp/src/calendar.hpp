// AirlineSim C++ engine. calendar.hpp: the game's calendar, as airlinesim/util.py (day numbers = days since 1 Jan 1970)
#pragma once
#include <cstdint>

namespace asim {

struct Date { int y, m, d; };

inline int64_t floordiv(int64_t a, int64_t b) { int64_t q = a / b; return (a % b != 0 && ((a < 0) != (b < 0))) ? q - 1 : q; }
inline int64_t floormod(int64_t a, int64_t b) { return a - floordiv(a, b) * b; }

inline int64_t days_from_civil(Date dt) {
    int64_t y = dt.m <= 2 ? dt.y - 1 : dt.y;
    int64_t era = floordiv(y, 400);
    int64_t yoe = y - era * 400;
    int64_t doy = floordiv(153 * (dt.m + (dt.m > 2 ? -3 : 9)) + 2, 5) + dt.d - 1;
    int64_t doe = yoe * 365 + floordiv(yoe, 4) - floordiv(yoe, 100) + doy;
    return era * 146097 + doe - 719468;
}
inline Date civil_from_days(int64_t z0) {
    int64_t z = z0 + 719468;
    int64_t era = floordiv(z, 146097);
    int64_t doe = z - era * 146097;
    int64_t yoe = floordiv(doe - floordiv(doe, 1460) + floordiv(doe, 36524) - floordiv(doe, 146096), 365);
    int64_t y = yoe + era * 400;
    int64_t doy = doe - (365 * yoe + floordiv(yoe, 4) - floordiv(yoe, 100));
    int64_t mp = floordiv(5 * doy + 2, 153);
    int d = (int)(doy - floordiv(153 * mp + 2, 5) + 1);
    int m = (int)(mp < 10 ? mp + 3 : mp - 9);
    return Date{(int)(m <= 2 ? y + 1 : y), m, d};
}
inline int days_in_month(int y, int m) {
    Date nxt = m == 12 ? Date{y + 1, 1, 1} : Date{y, m + 1, 1};
    return (int)(days_from_civil(nxt) - days_from_civil(Date{y, m, 1}));
}
inline void add_months(int& y, int& m, int k) { int64_t t = m - 1 + (int64_t)k; y += (int)floordiv(t, 12); m = (int)floormod(t, 12) + 1; }
inline double year_fraction(int y, int m) { return (double)(y + (m - 1) / 12.0); }
inline double year_fraction(int y, int m, int d) { return (double)(y + (m - 1) / 12.0 + (d - 1) / 365.0); }

}  // namespace asim
