// Piccoli attrezzi usati da tutto il programma.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

#include "rng.h"

inline double clamp(double v, double lo, double hi) { return v < lo ? lo : v > hi ? hi : v; }
inline int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

// Resto sempre positivo (come % in Python)
inline double pymod(double a, double b) {
    double r = std::fmod(a, b);
    return r < 0 ? r + b : r;
}
// Angolo riportato tra -π e π
inline double wrap_angle(double a) { return pymod(a + PI, TAU) - PI; }
inline int floordiv(double v, double cell) { return static_cast<int>(std::floor(v / cell)); }

#if defined(__GNUC__)
__attribute__((format(printf, 1, 2)))
#endif
inline std::string fmt(const char *f, ...) {
    va_list ap, ap2;
    va_start(ap, f);
    va_copy(ap2, ap);
    int n = std::vsnprintf(nullptr, 0, f, ap);
    va_end(ap);
    std::string s(static_cast<size_t>(n), '\0');
    std::vsnprintf(&s[0], static_cast<size_t>(n) + 1, f, ap2);
    va_end(ap2);
    return s;
}

// GRIGLIA: un campo a celle (w colonne × h righe), letto con g(i, j).
template <class T> struct Grid {
    int w = 0, h = 0;
    std::vector<T> a;
    Grid() = default;
    Grid(int w_, int h_, T v = T()) : w(w_), h(h_), a(static_cast<size_t>(w_) * h_, v) {}
    T &operator()(int i, int j) { return a[static_cast<size_t>(i) * h + j]; }
    const T &operator()(int i, int j) const { return a[static_cast<size_t>(i) * h + j]; }
    int size() const { return static_cast<int>(a.size()); }
    void fill(T v) { std::fill(a.begin(), a.end(), v); }
    bool any() const {
        for (const T &v : a)
            if (v) return true;
        return false;
    }
    double sum() const {
        double s = 0;
        for (const T &v : a) s += v;
        return s;
    }
};
using Field = Grid<double>;
using Mask = Grid<unsigned char>;

// Diffusione: ogni cella si mescola con le 4 vicine (bordi chiusi).
Field blur(const Field &g, int steps = 1);

// CONTATORI con un nome, nell'ordine in cui compaiono.
struct Counter {
    std::vector<std::pair<std::string, double>> items;
    double get(const std::string &k) const {
        for (auto &it : items)
            if (it.first == k) return it.second;
        return 0;
    }
    void add(const std::string &k, double n = 1) {
        for (auto &it : items)
            if (it.first == k) {
                it.second += n;
                return;
            }
        items.emplace_back(k, n);
    }
};

// Vicini veloci: gli oggetti divisi in celle quadrate. Mantiene l'ordine di
// inserimento, sia dentro ogni cella sia tra le celle.
template <class T> class Buckets {
public:
    // Campo W×H con un margine: chi è appena fuori resta raggiungibile
    void reset(double W, double H, double cell_) {
        int nw = static_cast<int>(W / cell_) + 1 + 2 * MARGIN, nh = static_cast<int>(H / cell_) + 1 + 2 * MARGIN;
        cell = cell_;
        if (nw != w || nh != h) {
            w = nw;
            h = nh;
            index.assign(static_cast<size_t>(w) * h, -1);
        } else {
            for (int k = 0; k < used; k++) index[cells[k].where] = -1;
        }
        used = 0;
    }
    int key(double v) const { return floordiv(v, cell); }
    void add(double x, double y, const T &item) {
        int gx = clampi(key(x), -MARGIN, w - MARGIN - 1), gy = clampi(key(y), -MARGIN, h - MARGIN - 1);
        int where = (gx + MARGIN) * h + gy + MARGIN;
        int &k = index[where];
        if (k < 0) {
            k = used++;
            if (used > static_cast<int>(cells.size())) cells.emplace_back();
            cells[k].gx = gx;
            cells[k].gy = gy;
            cells[k].where = where;
            cells[k].items.clear();
        }
        cells[k].items.push_back(item);
    }
    const std::vector<T> *at(int gx, int gy) const {
        gx += MARGIN;
        gy += MARGIN;
        if (gx < 0 || gy < 0 || gx >= w || gy >= h) return nullptr;
        int k = index[gx * h + gy];
        return k < 0 ? nullptr : &cells[k].items;
    }
    struct Cell {
        int gx, gy, where;
        std::vector<T> items;
    };
    int count() const { return used; }
    const Cell &get(int k) const { return cells[k]; }

private:
    static constexpr int MARGIN = 8;
    double cell = 1;
    int w = 0, h = 0, used = 0;
    std::vector<int> index;
    std::vector<Cell> cells;
};
