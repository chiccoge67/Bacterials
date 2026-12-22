// Prova della SIMBIOSI: chi fabbrica nutre i vicini, chi ha perso una via da solo muore di
// carenza, due specie complementari insieme vivono, e la via inutile è quella che si perde.
//   prova_simbiosi [SEME]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

static BacteriumPtr cell(World &w, double x, double y, double vitamins, double aminos) {
    auto b = std::make_shared<Bacterium>(x, y);
    b->genome->predator = false;
    b->genome->traits[T_vitamins] = vitamins;
    b->genome->traits[T_aminos] = aminos;
    w.tree.new_species(*b, 0, 0);
    w.bacteria.push_back(b);
    return b;
}

// solo la simbiosi, senza il resto del mondo: i batteri stanno fermi dove sono
static double live(World &w, int ticks) {
    double damage = 0;
    std::vector<Located> bac;
    for (auto &b : w.bacteria) {
        const CellPos c = w.env.cell(b->x, b->y);
        bac.push_back({b.get(), c.i, c.j});
        b->crowd.clear();
        for (auto &o : w.bacteria)
            if (o != b && std::hypot(o->x - b->x, o->y - b->y) < C::AVOID_RADIUS) b->crowd.push_back(o.get());
    }
    for (int t = 0; t < ticks; t += I(C::ENV_UPDATE_EVERY)) {
        w.symbiosis.update(bac, C::ENV_UPDATE_EVERY);
        for (const Located &l : bac) {
            l.b->bio_yield = l.b->bio_grow = 1;
            const double d = w.symbiosis.apply(*l.b, l.i, l.j, C::ENV_UPDATE_EVERY);
            if (l.b == bac[0].b) damage += d;
        }
    }
    return damage;
}

int main(int argc, char **argv) {
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    int bad = 0;
    World w;
    auto fresh = [&] {
        w.bacteria.clear();
        w.symbiosis.reset();
    };
    fresh();
    auto self = cell(w, 5000, 5000, 0.8, 0.8);
    bad += check(live(w, 2000) == 0 && self->bio_yield == 1, "chi fabbrica tutto vive da solo");
    bad += check(self->synthesis() == 1, "...e consuma come prima");
    fresh();
    auto alone = cell(w, 5000, 5000, 0, 0.8);
    double damage = live(w, 2000);
    bad += check(damage > 10 && alone->bio_yield < 0.5, fmt("chi ha perso le vitamine da solo ha una carenza (scorta %.2f)", alone->nourished));
    bad += check(alone->synthesis() < 0.95, fmt("...ma consuma meno (%.0f%%)", alone->synthesis() * 100));
    fresh();
    auto a = cell(w, 5000, 5000, 0, 0.8), b = cell(w, 5015, 5000, 0.8, 0);
    damage = live(w, 2000);
    bad += check(damage == 0 && a->bio_yield > 1 && b->bio_yield > 1, fmt("due partner insieme vivono e rendono di più (%.2f)", a->bio_yield));
    bad += check(Symbiosis::partners(*a, *b) && !Symbiosis::partners(*a, *a), "sono partner tra loro, non con i propri simili");
    fresh();
    auto mother = cell(w, 5000, 5000, 0.8, 0.8);
    mother->supply[Symbiosis::Vitamins] = 0.9;
    mother->supply[Symbiosis::Aminos] = 0.5;
    C::SYMB_LOSS = 1;
    auto daughter = std::make_shared<Bacterium>(5000, 5000, std::make_shared<Genome>(*mother->genome));
    daughter->species = mother->species;
    w.symbiosis.inherit(*mother, *daughter);
    bad += check(Symbiosis::needs(*daughter) == 1 && daughter->species != mother->species, "si perde la via che arriva già da fuori, e nasce una specie");
    mother->supply[Symbiosis::Vitamins] = 0.1;
    mother->supply[Symbiosis::Aminos] = 0.1;
    auto other = std::make_shared<Bacterium>(5000, 5000, std::make_shared<Genome>(*mother->genome));
    other->species = mother->species;
    w.symbiosis.inherit(*mother, *other);
    bad += check(Symbiosis::needs(*other) == 0, "senza aiuti da fuori non si perde niente");
    return bad != 0;
}
