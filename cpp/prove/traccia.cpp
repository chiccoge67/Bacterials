// Fa correre il motore C++ senza grafica e scrive un riassunto di ogni tick.
// confronto.py fa lo stesso con la versione Python e confronta le due tracce.
//   prova_traccia SEME TICK [PARAMETRI] [--dettagli TICK] [--misto]
// Con --misto si parte da batteri con geni, energia ed età a caso (anche
// carnivori e cannibali) e si usano tutti gli strumenti e gli eventi: così in
// pochi tick si prova quasi tutto il codice.
#include <cinttypes>
#include <cstdlib>
#include <cstring>

#include "scena.h"

int main(int argc, char **argv) {
    uint64_t seed = argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1;
    int ticks = argc > 2 ? std::atoi(argv[2]) : 100, detail = -1;
    bool mixed = false;
    for (int k = 3; k < argc; k++) {
        if (!std::strcmp(argv[k], "--dettagli") && k + 1 < argc) detail = std::atoi(argv[++k]);
        else if (!std::strcmp(argv[k], "--misto")) mixed = true;
        else {
            std::vector<std::string> errors;
            if (load_params(argv[k], errors) < 0 || !errors.empty()) {
                std::fprintf(stderr, "parametri non validi: %s\n", errors.empty() ? argv[k] : errors[0].c_str());
                return 1;
            }
        }
    }
    rng_seed(seed);
    World w;
    if (mixed) mix(w);
    auto line = [&] {
        double x = 0, y = 0, e = 0, q = 0, r = 0;
        for (auto &b : w.bacteria) {
            x += b->x;
            y += b->y;
            e += b->energy;
            q += b->water;
            r += b->radius;
        }
        double dead = 0;
        for (auto &d : w.deaths.items) dead += d.second;
        std::printf("%d %" PRIu64 " %zu %.10g %.10g %.10g %.10g %.10g %.10g %d %.0f %zu %zu %zu\n", w.tick, rng.draws,
                    w.bacteria.size(), x, y, e, q, r, w.food.sum(), w.births, dead, w.corpses.size(),
                    w.protozoa.list.size(), w.natura.bdellos.size());
        if (w.tick == detail)
            for (auto &b : w.bacteria)
                std::printf("# %d %d %.12g %.12g %.12g %.12g %.12g %.12g %.12g %.12g\n", b->id, b->species, b->x, b->y,
                            b->heading, b->energy, b->water, b->radius, b->alarm, b->fear);
    };
    line();
    for (int t = 0; t < ticks && !w.bacteria.empty(); t++) {
        w.step();
        if (mixed) tools(w);
        line();
    }
    if (!w.history_full.empty())       // l'ultima riga dello storico, per confrontare le statistiche
        for (size_t c = 0; c < history_columns().size(); c++)
            std::printf("@%s %.7g\n", history_columns()[c].c_str(), w.history_full.back().values[c]);
}
