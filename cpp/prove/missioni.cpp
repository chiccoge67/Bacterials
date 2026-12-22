// Prova delle MISSIONI: ognuna parte e finisce in tempo. Scrive come va a finire senza
// interventi e con un giocatore molto semplice, per regolare la difficoltà.
//   prova_missioni [SEME [MISSIONE]]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    C::THREADS = 1;                                // (così si possono lanciare più semi insieme)
    const uint64_t seed = argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1;
    int bad = 0;
    World w;
    // un giocatore molto semplice: un intervento ogni tanto, dove sembra servire
    auto play = [&](int k) {
        Missions &m = w.missions;
        std::vector<Bacterium *> good, others;
        for (auto &b : w.bacteria) {
            const bool chosen = k == 2 ? b->gene(G_swim) > 0.45 && !b->predator() : k == 3 ? b->predator() : k == 4 ? b->shape() == Bacterium::Spiral : b->colony == m.subject;
            (chosen ? good : others).push_back(b.get());
        }
        if (k == 1) {                              // antibiotico dove ci sono più patogeni
            Bacterium *best = nullptr;
            int most = 0;
            for (Bacterium *a : good) {
                int n = 0;
                for (Bacterium *b : good) n += std::hypot(a->x - b->x, a->y - b->y) < Missions::DOSE_RADIUS;
                if (n > most) best = a, most = n;
            }
            if (best && m.spend()) m.dose(best->x, best->y);
        } else if (k == 5) {
            const Bacterium &b = *choice(w.bacteria);
            if (m.spend()) w.add_oasis(b.x, b.y);
        } else if (!good.empty() && m.spend()) w.reward(*choice(good));
    };
    for (size_t k = 0; k < MISSIONS.size(); k++) {
        if (argc > 2 && std::atoi(argv[2]) != static_cast<int>(k) + 1) continue;
        rng_seed(seed);
        w.missions.start(static_cast<int>(k));
        const std::string from = w.missions.progress();
        // (l'epidemia va presa subito)
        const int every = I(MISSIONS[k].ticks * (k == 1 ? 0.15 : 0.5) / MISSIONS[k].moves);
        for (int bot = 0; bot < 2; bot++) {
            if (bot) {
                rng_seed(seed);
                w.missions.start(static_cast<int>(k));
            }
            while (w.missions.state == Missions::Running) {
                w.step();
                if (bot && w.tick % every == 0 && !w.bacteria.empty()) play(static_cast<int>(k));
            }
            bad += check(w.tick <= MISSIONS[k].ticks + 5,
                     fmt("%zu. %s, %s: %s al tick %d (%s -> %s)", k + 1, MISSIONS[k].name, bot ? "giocando" : "senza interventi",
                         w.missions.state == Missions::Won ? "vinta" : "persa", w.tick, from.c_str(), w.missions.progress().c_str()));
        }
    }
    // epidemia: tolto il ceppo patogeno la missione è vinta
    w.missions.start(1);
    for (auto &b : w.bacteria)
        if (b->colony == w.missions.subject) b->die("prova");
    for (int t = 0; t < 6; t++) w.step();
    bad += check(w.missions.state == Missions::Won && w.missions.stars() == 3, "senza patogeni la missione è vinta, con 3 stelle");
    // gli interventi finiscono
    w.missions.start(5);
    int n = 0;
    while (w.missions.spend()) n++;
    bad += check(n == MISSIONS[5].moves, fmt("gli interventi sono %d", n));
    w.reset();
    bad += check(w.missions.state == Missions::Off && w.missions.spend(), "ricominciando la missione finisce");
    return bad != 0;
}
