#include "symbiosis.h"

#include "world.h"

const char *const Symbiosis::NAMES[N] = {"vitamine", "amminoacidi"};
constexpr Trait Symbiosis::PATHWAY[N];

void Symbiosis::reset() {
    for (Field &f : pool) f = Field(w.env.ew, w.env.eh);
    lost = 0;
    trades = 0;
    bonds.clear();
    pairs.clear();
}

bool Symbiosis::makes(const Bacterium &b, int n) { return b.trait(PATHWAY[n]) >= 0.5; }

int Symbiosis::needs(const Bacterium &b) {
    if (C::SYMBIOSIS == 0 || b.predator()) return 0;
    return (makes(b, Vitamins) ? 0 : 1) | (makes(b, Aminos) ? 0 : 2);
}

bool Symbiosis::partners(const Bacterium &a, const Bacterium &b) {
    const int na = needs(a), nb = needs(b);
    return (na == 1 && nb == 2) || (na == 2 && nb == 1);
}

const char *Symbiosis::kind_name(const Bacterium &b) {
    static const char *const KIND[4] = {"autonomo", "senza vitamine", "senza amminoacidi", "senza vitamine né amminoacidi"};
    return KIND[needs(b)];
}

void Symbiosis::update(const std::vector<Located> &bac, double k) {
    if (C::SYMBIOSIS == 0) return;
    // 1) chi fabbrica ne perde una parte nell'acqua intorno
    for (Field &f : pool)
        for (double &v : f.a) v *= C::SYMB_DECAY;
    for (const Located &l : bac) {
        const Bacterium &b = *l.b;
        if (b.predator() || b.spore || b.dormant) continue;
        for (int n = 0; n < N; n++)
            if (makes(b, n)) pool[n](l.i, l.j) += C::SYMB_LEAK * b.trait(PATHWAY[n]) * k;
    }
    for (Field &f : pool) {
        f = blur(f);
        w.currents.carry(f, k);
    }
    // 2) quanto ne arriva da fuori: dall'acqua e dai vicini
    const double keep = std::pow(1.0 - C::SYMB_STORE, k);
    for (const Located &l : bac) {
        Bacterium &b = *l.b;
        if (b.predator() || b.spore || b.dormant) continue;
        const int need = needs(b);
        for (int n = 0; n < N; n++) {
            const double water = pool[n](l.i, l.j);
            double got = C::SYMB_UPTAKE * water / (1.0 + water);
            for (const Bacterium *o : b.crowd)
                if (o->alive && !o->predator() && !o->spore && !o->dormant && makes(*o, n))
                    got += C::SYMB_CONTACT * (partners(b, *o) ? C::SYMB_PARTNER : 1.0);
            b.supply[n] = b.supply[n] * keep + std::min(1.0, got) * (1.0 - keep);
        }
        if (need == 1 || need == 2)
            for (const Bacterium *o : b.crowd)
                if (o->alive && o->species != b.species && partners(b, *o)) {
                    trades += 0.5;                 // (ogni coppia si conta dai due lati)
                    bonds[std::minmax(b.species, o->species)] += 0.5;
                }
    }
    if (w.tick % 100 == 1) announce();
}

// Due specie sono inseparabili quando hanno perso vie diverse e si nutrono a vicenda
void Symbiosis::announce() {
    for (auto it = bonds.begin(); it != bonds.end();) {
        const auto pair = it->first;
        const Species *a = w.tree.find(pair.first), *b = w.tree.find(pair.second);
        if (it->second >= C::SYMB_BOND && a && b && a->alive >= C::SYMB_MEMBERS && b->alive >= C::SYMB_MEMBERS &&
            std::find(pairs.begin(), pairs.end(), pair) == pairs.end()) {
            pairs.push_back(pair);
            w.natura.note(fmt("simbiosi: S%d e S%d non vivono più separate", pair.first, pair.second));
        }
        it->second *= 0.7;
        it = it->second < 0.5 ? bonds.erase(it) : std::next(it);
    }
}

double Symbiosis::apply(Bacterium &b, int i, int j, double k) {
    const int need = needs(b);
    b.nourished = 1.0;
    if (C::SYMBIOSIS == 0 || b.predator()) return 0.0;
    for (int n = 0; n < N; n++)
        if (need >> n & 1) b.nourished = std::min(b.nourished, b.supply[n]);
    if (!need) return 0.0;
    // senza un nutriente si cresce piano e il cibo rende meno
    const double fed = std::min(1.0, b.nourished / C::SYMB_ENOUGH);
    b.bio_grow *= C::SYMB_STARVED + (1.0 - C::SYMB_STARVED) * fed;
    b.bio_yield *= C::SYMB_STARVED + (1.0 - C::SYMB_STARVED) * fed;
    const Bacterium *mate = nullptr;               // il partner più vicino
    double best = 1e18;
    for (const Bacterium *o : b.crowd) {
        const double d = (o->x - b.x) * (o->x - b.x) + (o->y - b.y) * (o->y - b.y);
        if (o->alive && partners(b, *o) && d < best) mate = o, best = d;
    }
    if (mate) b.bio_yield *= 1.0 + C::SYMB_SYNERGY;    // ognuno fa solo la sua parte: in due si rende di più
    if (fed < 1.0 || mate) {
        // resta con il partner; se non ce l'ha risale il nutriente che gli manca nell'acqua
        double bx = 0, by = 0;
        if (mate) bx = mate->x - b.x, by = mate->y - b.y;
        else {
            const bool vitamins = need == 1 || (need == 3 && b.supply[Vitamins] < b.supply[Aminos]);
            const Field &f = pool[vitamins ? Vitamins : Aminos];
            bx = f(std::min(i + 1, f.w - 1), j) - f(std::max(i - 1, 0), j);
            by = f(i, std::min(j + 1, f.h - 1)) - f(i, std::max(j - 1, 0));
        }
        if (bx != 0 || by != 0) {
            b.has_bias = true;
            b.bias_x = bx;
            b.bias_y = by;
        }
    }
    return fed < C::SYMB_CRITICAL ? C::SYMB_DAMAGE * (1.0 - fed / C::SYMB_CRITICAL) * k : 0.0;
}

// USALO O PERDILO: la via più inutile (quella che arriva già da fuori) è quella che si perde
void Symbiosis::inherit(const Bacterium &mother, Bacterium &d) {
    if (C::SYMBIOSIS == 0) return;
    for (int n = 0; n < N; n++) d.supply[n] = mother.supply[n];
    if (d.predator()) return;
    if (rnd() < C::SYMB_LOSS) {
        const int n = mother.supply[Vitamins] > mother.supply[Aminos] ? Vitamins : Aminos;
        // chi ha già perso l'altra via di solito non sopravvive alla perdita della seconda
        if (!needs(d) && mother.supply[n] > C::SYMB_ENOUGH) {
            d.genome->traits[PATHWAY[n]] = 0.0;
            lost++;
            d.log(w.tick, fmt("nasce senza fabbricare %s: dipende dagli altri", NAMES[n]));
        }
    }
    if (mother.predator() || needs(d) == needs(mother) || d.species != mother.species) return;
    // chi cambia dipendenza fonda una specie, o si unisce a una sorella uguale
    const int need = needs(d);
    for (const auto &b : w.bacteria)
        if (b->alive && b->species != mother.species && !b->predator() && needs(*b) == need &&
            w.tree.find(b->species)->parent == mother.species) {
            d.species = b->species;
            return;
        }
    w.tree.new_species(d, mother.species, w.tick);
}
