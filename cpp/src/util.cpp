#include "util.h"

RngState rng;

Field blur(const Field &src, int steps) {
    Field g = src, out(src.w, src.h);
    const int w = g.w, h = g.h;
    for (int s = 0; s < steps; s++) {
        for (int i = 0; i < w; i++) {
            const double *c = &g.a[static_cast<size_t>(i) * h];
            const double *up = i > 0 ? c - h : c, *dn = i < w - 1 ? c + h : c;
            double *o = &out.a[static_cast<size_t>(i) * h];
            o[0] = (2 * c[0] + up[0] + dn[0] + c[0] + c[1]) / 6.0;
            for (int j = 1; j < h - 1; j++) o[j] = (2 * c[j] + up[j] + dn[j] + c[j - 1] + c[j + 1]) / 6.0;
            o[h - 1] = (2 * c[h - 1] + up[h - 1] + dn[h - 1] + c[h - 2] + c[h - 1]) / 6.0;
        }
        std::swap(g, out);
    }
    return g;
}
