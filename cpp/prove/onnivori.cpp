// Prova degli ONNIVORI: senza prede vivono di cibo vegetale, in forze (un carnivoro no), una
// stessa quantità rende un decimo di quella di una preda, le prede vengono prima, e
// senza carne non si moltiplicano. Infine controlla che il gruppo arrivi da solo.
//   prova_onnivori [SEME]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

// Un carnivoro (onnivoro o no) da solo in mezzo a un'oasi piena di zuccheri
static BacteriumPtr alone(World &w, bool omnivore) {
    auto g = std::make_shared<Genome>(Genome::founder());
    g->predator = true;
    g->omnivore = omnivore;
    g->genes[G_diet] = 0.1;
    auto b = std::make_shared<Bacterium>(w.homes[0].x, w.homes[0].y, g, 60, 6);
    b->species = 1;
    w.bacteria = {b};
    return b;
}

int main(int argc, char **argv) {
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    C::PROTO_FIRST = C::BDELLO_FIRST = 1e9;        // niente disturbi
    const double group = C::OMNI_FOUNDERS;
    C::OMNI_FOUNDERS = 0;
    int bad = 0;

    // quanto vivono senza nessuna preda
    int life[2] = {}, born = 0;
    double force[2] = {};                          // energia media negli ultimi 1000 tick
    const int T = 6000;
    for (int omni = 0; omni < 2; omni++) {
        World w;
        auto b = alone(w, omni);
        for (; life[omni] < T && b->alive; life[omni]++) {
            w.step();
            if (life[omni] >= T - 1000) force[omni] += b->energy / b->max_energy() / 1000;
        }
        if (omni) born = w.births;
    }
    bad += check(life[1] == T, fmt("senza prede l'onnivoro è vivo dopo %d tick (energia media %.0f%%)", life[1], force[1] * 100));
    bad += check(force[0] < 0.7 * force[1], fmt("un carnivoro normale dopo %d tick è al %.0f%%", life[0], force[0] * 100));
    bad += check(born == 0, "con il solo cibo vegetale non si divide");

    // energia: la stessa quantità, vegetale o presa da una preda
    {
        World w;
        auto b = alone(w, true);
        const double think[N_OUT] = {0, 0, 0, 0};
        b->energy = 0.45 * b->max_energy();        // (sopra la soglia del riposo)
        b->grazing = true;
        const double food = w.food.sum(), energy = b->energy, cost = [&] {
            World calm;
            auto c = alone(calm, true);
            *c->genome = *b->genome;
            c->energy = energy;
            c->step(calm, think);                  // lo stesso tick senza mangiare
            return energy - c->energy;
        }();
        b->step(w, think);
        const double units = (food - w.food.sum()) * (C::FOOD_CELL / 10) * (C::FOOD_CELL / 10);
        const double plant = b->energy - energy + cost;
        auto prey = std::make_shared<Bacterium>(b->x, b->y, nullptr, units * C::FOOD_TO_ENERGY, 0);
        const double meat = b->devour(*prey);
        bad += check(std::fabs(plant / meat - C::OMNI_PLANT_ENERGY) < 1e-3,
                     fmt("la stessa quantità rende %.3f dal vegetale e %.3f da una preda (rapporto %.3f)", plant, meat,
                         plant / meat));
    }

    // affamato, ma con una preda in vista: caccia
    {
        World w;
        auto b = alone(w, true);
        b->energy = 0.1 * b->max_energy();
        auto prey = std::make_shared<Bacterium>(b->x + 60, b->y, nullptr, 60, 4);
        prey->species = 1;
        prey->genome->genes[G_camo] = 0;
        w.bacteria.push_back(prey);
        for (int t = 0; t < 3; t++) w.step();
        bad += check(b->target == prey.get() && !b->grazing, "affamato, ma vede una preda: caccia e non pascola");
        const int kills = b->kills;
        for (int t = 0; t < 600 && prey->alive; t++) w.step();
        std::printf("        (dopo: preda %s, uccisioni %d)\n", prey->alive ? "viva" : prey->cause.c_str(), b->kills - kills);
    }

    // il gruppo arriva da solo, come specie nuova
    C::OMNI_FOUNDERS = group;
    World w;
    while (w.tick < C::OMNI_FIRST + C::FOOD_UPDATE_EVERY) w.step();
    const Species *s = nullptr;
    for (const Species &x : w.tree.list)
        if (x.kind == Species::Omnivore) s = &x;
    bad += check(w.stats().onnivori > 0 && s, fmt("al tick %d ci sono %.0f onnivori, specie S%d", w.tick, w.stats().onnivori,
                                                   s ? s->id : 0));
    return bad != 0;
}
