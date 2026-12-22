// CASO: un solo generatore per tutta la simulazione (splitmix64), così con lo
// stesso seme si ottiene sempre la stessa partita.
//
// Attenzione: prove/confronto.py usa lo stesso generatore dentro la versione
// Python per confrontare le due versioni numero per numero. Se si cambia
// qualcosa qui, va cambiato anche lì.
#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

constexpr double PI = 3.14159265358979323846;
constexpr double TAU = 2 * PI;

struct RngState {
    uint64_t state = 0;
    uint64_t draws = 0;     // numeri estratti finora (per il confronto tra versioni)
};
extern RngState rng;

inline void rng_seed(uint64_t seed) { rng = {seed, 0}; }

// Numero a caso in [0, 1)
inline double rnd(RngState &r = rng) {
    r.draws++;
    uint64_t z = (r.state += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    z ^= z >> 31;
    return static_cast<double>(z >> 11) * (1.0 / 9007199254740992.0);
}
// Il numero che uscirà tra k estrazioni è subito calcolabile: così più core
// possono estrarre in contemporanea i numeri di un'unica sequenza
inline RngState rng_ahead(uint64_t k) { return {rng.state + k * 0x9E3779B97F4A7C15ULL, rng.draws + k}; }
inline double uniform(double a, double b) { return a + (b - a) * rnd(); }
inline double gauss(double mean, double sigma, RngState &r = rng) {
    const double u = rnd(r), v = rnd(r);
    return mean + sigma * std::sqrt(-2.0 * std::log(1.0 - u)) * std::cos(TAU * v);
}
inline int randrange(int n) { return static_cast<int>(rnd() * n); }
template <class T> const T &choice(const std::vector<T> &v) { return v[randrange(static_cast<int>(v.size()))]; }
template <class T> void shuffle(std::vector<T> &v) {
    for (int i = static_cast<int>(v.size()) - 1; i > 0; i--) std::swap(v[i], v[randrange(i + 1)]);
}
// k elementi diversi scelti a caso
template <class T> std::vector<T> sample(std::vector<T> v, int k) {
    for (int i = 0; i < k; i++) std::swap(v[i], v[i + randrange(static_cast<int>(v.size()) - i)]);
    v.resize(k);
    return v;
}
