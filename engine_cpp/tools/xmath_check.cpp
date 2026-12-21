// reads records (function code: int64, x: double, y: double) from stdin, writes each result as a double to stdout
#include "../src/xmath.hpp"
#include <cstdio>
int main() {
    struct { int64_t f; double x, y; } r;
    while (fread(&r, sizeof r, 1, stdin) == 1) {
        double v;
        switch (r.f) {
            case 0: v = asim::xexp(r.x); break; case 1: v = asim::xlog(r.x); break; case 2: v = asim::xpow(r.x, r.y); break;
            case 3: v = asim::xsin(r.x); break; case 4: v = asim::xcos(r.x); break; case 5: v = asim::xasin(r.x); break;
            case 6: v = asim::xerf(r.x); break; default: v = asim::xerfc(r.x);
        }
        fwrite(&v, 8, 1, stdout);
    }
}
