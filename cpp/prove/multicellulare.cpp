// Prova della VITA MULTICELLULARE: le figlie restano unite, il corpo si divide i compiti,
// si nutre, resiste ai carnivori, si muove insieme e fa gemme.
//   prova_multicellulare [SEME]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    int bad = 0;
    C::MULTI_JUMP = 0;
    World w;
    const Point home = w.homes[0];
    w.bacteria.clear();
    auto first = std::make_shared<Bacterium>(home.x, home.y);
    first->genome->predator = false;
    first->genome->traits[T_adhesion] = 0.9;
    first->genome->traits[T_bodysize] = 8;
    w.bacteria.push_back(first);
    // il corpo cresce: ogni volta si divide la cellula del germe più vecchia
    auto grow = [&] {
        for (size_t k = 0; k < w.bacteria.size(); k++) {
            BacteriumPtr b = w.bacteria[k];
            if (b->soma) continue;
            auto d = b->divide(false, false);
            for (auto &p : d) {
                p->alive = true;
                p->genome->predator = false;
                p->genome->traits = first->genome->traits;
            }
            w.multicell.divide(*b, d);
            w.bacteria.erase(w.bacteria.begin() + static_cast<long>(k));
            w.bacteria.insert(w.bacteria.end(), d.begin(), d.end());
            return;
        }
    };
    auto settle = [&](int ticks) {
        for (int t = 0; t < ticks; t++) {
            w.tick++;
            w.multicell.step();
        }
    };
    for (int k = 0; k < 7; k++) grow(), settle(40);
    bad += check(w.multicell.organisms.size() == 1 && w.bacteria[0]->body_size == 8, fmt("da una cellula nasce un corpo di %d", w.bacteria[0]->body_size));
    int soma = 0;
    for (auto &b : w.bacteria) soma += b->soma;
    bad += check(soma > 0 && soma < 8, fmt("compiti divisi: %d soma, %d germe", soma, 8 - soma));
    bool sterile = true;
    for (auto &b : w.bacteria) sterile &= !b->soma || !b->can_divide();
    bad += check(sterile, "il soma non si divide");

    // energia: una cellula affamata viene nutrita, e niente va perso
    double before = 0, after = 0;
    for (auto &b : w.bacteria) before += b->energy = 30;
    w.bacteria[0]->energy = 2;
    before -= 28;
    settle(100);
    for (auto &b : w.bacteria) after += b->energy;
    bad += check(w.bacteria[0]->energy > 8, fmt("la cellula affamata è nutrita (%.0f)", w.bacteria[0]->energy));
    bad += check(std::fabs(before - after) < 1e-6, "l'energia totale del corpo non cambia");

    Bacterium hunter(home.x, home.y);
    hunter.genome->predator = true;
    hunter.radius = w.bacteria[0]->radius;
    hunter.digest = 0;
    Bacterium alone = *w.bacteria[0];
    alone.body = 0, alone.body_size = 1;
    bad += check(hunter.can_eat(alone) && !hunter.can_eat(*w.bacteria[0]), "un carnivoro prende la cellula sola, non il corpo");

    // movimento: le rotte si allineano
    for (auto &b : w.bacteria) b->heading = uniform(-1, 1);
    settle(60);
    double spread = 0;
    for (auto &b : w.bacteria) spread = std::max(spread, std::fabs(wrap_angle(b->heading - w.bacteria[0]->heading)));
    bad += check(spread < 0.1, "le cellule vanno tutte dalla stessa parte");

    grow();
    settle(20);
    bad += check(w.multicell.buds == 1 && w.multicell.organisms.size() == 1 && w.multicell.organisms[0].cells.size() == 8,
                 "a misura raggiunta la figlia si stacca: è una gemma");
    w.multicell.organisms[0].cells[0]->die("prova");
    settle(5);
    bad += check(w.multicell.organisms.empty() || w.multicell.organisms[0].cells.size() < 8, "una cellula morta lascia il corpo");
    C::MULTICELL = 0;
    settle(2);
    bad += check(w.multicell.bonds.empty() && w.multicell.organisms.empty() && w.bacteria[0]->body_size == 1, "spenta la regola, tutti separati");
    return bad != 0;
}
