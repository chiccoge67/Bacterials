#include "environment.h"

#include <set>

#include "world.h"

void Environment::reset() {
    ew = I(C::WORLD_W / C::ENV_CELL);
    eh = I(C::WORLD_H / C::ENV_CELL);
    chemo = signal = toxin = waste = waste_new = phage = Field(ew, eh);
    temp_base = temp = landscape();
    ph_base = ph = landscape();
    hgt = infections = transductions = crispr_new = 0;
    transduce.clear();
    next_outbreak = C::PHAGE_OUTBREAK_EVERY;
}

Field Environment::landscape() const {
    Field g(ew, eh);
    for (int n = 0; n < C::ENV_BLOBS; n++) {
        double cx = uniform(0, ew), cy = uniform(0, eh), s = uniform(8, 25);
        double sign = randrange(2) ? 1 : -1;
        for (int i = 0; i < ew; i++)
            for (int j = 0; j < eh; j++)
                g(i, j) += sign * std::exp(-((i - cx) * (i - cx) + (j - cy) * (j - cy)) / (2 * s * s));
    }
    double lo = *std::min_element(g.a.begin(), g.a.end());
    for (double &v : g.a) v -= lo;
    double hi = *std::max_element(g.a.begin(), g.a.end());
    if (hi > 0)
        for (double &v : g.a) v /= hi;
    return g;
}

CellPos Environment::cell(double x, double y) const {
    return {clampi(floordiv(x, C::ENV_CELL), 0, ew - 1), clampi(floordiv(y, C::ENV_CELL), 0, eh - 1)};
}

void Environment::add_waste(double x, double y, double eaten) {
    CellPos c = cell(x, y);
    waste_new(c.i, c.j) += eaten * C::WASTE_PER_FOOD;
}

void Environment::update() {
    const double k = C::ENV_UPDATE_EVERY;
    const int n = I(C::ENV_CELL / C::FOOD_CELL);
    // 1) CHEMIOTASSI: il nutriente medio di ogni cella si diffonde intorno
    Field mean(ew, eh);
    for (int i = 0; i < ew * n; i++) {
        const double *food = &w.food(i, 0);
        double *to = &mean(i / n, 0);
        for (int j = 0; j < eh; j++, food += n) {
            double s = to[j];
            for (int m = 0; m < n; m++) s += food[m];
            to[j] = s;
        }
    }
    for (double &v : mean.a) v /= n * n;
    chemo = blur(mean, I(C::CHEMO_DIFFUSION));

    std::vector<Located> bac;
    bac.reserve(w.bacteria.size());
    for (auto &b : w.bacteria) {
        CellPos c = cell(b->x, b->y);
        bac.push_back({b.get(), c.i, c.j});
    }
    // 2) QUORUM SENSING: ogni vegetariano rilascia segnale, che si diffonde
    // 6) TOSSINE: rilasciate dai produttori, si degradano e si diffondono
    Field sig(ew, eh), tox = toxin;
    for (double &v : tox.a) v *= C::TOXIN_DECAY;
    for (const Located &l : bac) {
        const Bacterium &b = *l.b;
        if (!b.predator() && !b.spore) sig(l.i, l.j) += 1.0;
        if (!b.spore && !b.dormant)
            tox(l.i, l.j) += b.gene(G_toxin) * (b.radius * b.radius) * C::TOXIN_EMIT / 100.0 * k;
    }
    signal = blur(sig);
    toxin = blur(tox);

    // 8) RIFIUTI: si accumulano dove si mangia, si smaltiscono lentamente, e
    // acidificano: il pH effettivo scende
    for (int c = 0; c < waste.size(); c++) waste.a[c] = waste.a[c] * C::WASTE_DECAY + waste_new.a[c];
    waste = blur(waste);
    waste_new.fill(0);
    for (int c = 0; c < ph.size(); c++) ph.a[c] = clamp(ph_base.a[c] - C::WASTE_ACID * waste.a[c], 0.0, 1.0);

    // 9) FAGI: si degradano; ogni tanto un'epidemia nella zona più affollata
    for (double &v : phage.a) v *= C::PHAGE_DECAY;
    phage = blur(phage);
    if (w.tick >= next_outbreak && bac.size() > 50) {
        next_outbreak = w.tick + C::PHAGE_OUTBREAK_EVERY;
        Grid<int> dens(ew, eh);
        for (const Located &l : bac) dens(l.i, l.j)++;
        phage.a[std::max_element(dens.a.begin(), dens.a.end()) - dens.a.begin()] += C::PHAGE_SEED;
    }

    // LA CORRENTE porta con sé quello che è sciolto nell'acqua
    for (Field *f : {&toxin, &waste, &phage}) w.currents.carry(*f, k);

    w.symbiosis.update(bac, k);    // SIMBIOSI: vitamine e amminoacidi
    w.bio.update(bac, k);          // BIOLOGIA REALE: ossigeno, acetato, ferro, luce, stagioni
    w.natura.update(bac, k);
    // COLONIE: batteriocine di ogni colonia (danno per tick a ogni batterio)
    std::vector<double> bacteriocin = w.colonies.chemistry(bac, k);
    for (size_t n_ = 0; n_ < bac.size(); n_++) affect(*bac[n_].b, bac[n_].i, bac[n_].j, bacteriocin[n_], k);
}

// Effetti dell'ambiente su un singolo batterio
void Environment::affect(Bacterium &b, int i, int j, double bacteriocin, double k) {
    if (b.spore) {
        // 4) SPORA: germina quando torna il cibo, muore se resta troppo a lungo
        b.spore_age += k * (b.fruit ? C::FRUIT_AGE : 1.0);
        if (chemo(i, j) > C::SPORE_WAKE_FOOD * b.germ_k) {      // (germinazione scaglionata)
            b.wake_up();
            b.log(w.tick, "la spora germina: è tornato il cibo");
        } else if (b.spore_age > C::SPORE_LIFE) b.die("spora");
        return;
    }
    // 7) TEMPERATURA e pH: lo scarto dal preferito costa energia
    double dt = temp(i, j) - b.gene(G_temp_opt) - b.temp_shift;       // (ACCLIMATAZIONE)
    double dp = ph(i, j) - b.gene(G_ph_opt);
    b.env_stress = C::ENV_STRESS_COST * (dt * dt + dp * dp);
    // 2-3) QUORUM e BIOFILM (solo vegetariani)
    b.quorum = !b.predator() && signal(i, j) > C::QUORUM_THRESHOLD;
    if (b.quorum && w.natura.quench_max(i, j) > C::QUENCH_MIN && w.natura.quench_col(i, j) != b.colony)
        b.quorum = false;                  // SPEGNITORI: il segnale è stato distrutto
    // il biofilm si forma solo dove c'è nutrimento; quando il cibo finisce si
    // dissolve e i batteri si disperdono (come in natura)
    bool slow = b.vx * b.vx + b.vy * b.vy < 0.25;
    if (b.quorum && slow && chemo(i, j) > C::BIOFILM_FOOD && !b.is_sentinel())
        b.settle = std::min(b.settle + k, 2 * C::BIOFILM_TICKS);
    else b.settle = std::max(b.settle - 2 * k, 0.0);
    bool was = b.biofilm;
    b.biofilm = b.settle >= C::BIOFILM_TICKS;
    if (b.biofilm != was) b.log(w.tick, b.biofilm ? "entra nel biofilm" : "lascia il biofilm");
    // (più vicini nel biofilm = matrice più fitta = più protezione)
    double shield = b.biofilm ? C::BIOFILM_SHIELD * (1.0 - std::min(C::BIOFILM_CROWD_MAX,
                                                                    C::BIOFILM_CROWD_SHIELD * b.neighbors))
                              : 1.0;
    // in letargo il batterio è una "cellula persistente": tossine, rifiuti e
    // fagi non lo colpiscono finché non si risveglia
    if (b.dormant) return;
    w.social(b);                           // imitazione e falsi allarmi
    double dmg_bio = w.bio.cell(b, i, j, k);                 // ossigeno, UV, fotosintesi, Q10...
    if (b.alive) dmg_bio += w.natura.cell(b, i, j, k);       // azoto, sale, umidità, profagi...
    if (!b.alive) return;
    const double dmg_need = w.symbiosis.apply(b, i, j, k);   // SIMBIOSI: nutrienti che mancano
    w.multicell.apply(b);                                    // CORPO: soma e germe
    // 6) TOSSINE: chi le produce è immune alle sue; gli altri resistono col gene
    double hurt = std::max(0.0, 1.0 - b.gene(G_resistance) - b.gene(G_toxin));
    if (b.persister) hurt = 0.0;                             // le persistenti non sentono tossine
    else if (b.heat_shock) hurt *= C::HEAT_SHOCK_PROTECT;    // le proteine dello shock termico proteggono
    hurt *= b.exposed();                                     // FORMA: chi ha poca superficie ne assorbe meno
    if (b.ground == G_GEL) {                                 // TERRENO: il gel fa da filtro
        hurt *= C::GEL_SHIELD;
        bacteriocin *= C::GEL_SHIELD;
    }
    double dmg_tox = toxin(i, j) * C::TOXIN_DAMAGE * hurt * shield * k;
    // 8) RIFIUTI
    double dmg_waste = waste(i, j) * C::WASTE_DAMAGE * k;
    // BATTERIOCINE delle colonie rivali (i carnivori non ne sono colpiti)
    double dmg_bact = b.predator() || b.persister ? 0.0
                                                  : bacteriocin * (1.0 - 0.5 * b.gene(G_resistance)) *
                                                        (1.0 - C::GRAM_BACT * b.gene(G_gram)) * shield * k;
    double dmg = dmg_tox + dmg_waste + dmg_bact + dmg_bio;
    if (b.rpos) dmg *= C::RPOS_PROTECT;                      // FASE STAZIONARIA: più robusto
    // FILAMENTAZIONE (risposta SOS): con un forte danno smette di dividersi
    if (dmg_tox + dmg_bact + dmg_bio > C::FILAMENT_DAMAGE * k && !b.filament) {
        b.filament = b.stressed = C::FILAMENT_TICKS;
        b.log(w.tick, "danneggiato: si allunga in un filamento (risposta SOS)");
    }
    if (dmg_need > 0 && (b.energy -= dmg_need) <= 0) {
        b.die("carenza");
        return;
    }
    if (dmg > 0) {
        b.energy -= dmg;
        if (b.energy <= 0) {
            if (dmg_bact >= std::max(dmg_tox, dmg_waste)) {
                b.die("batteriocine");
                w.colonies.bacteriocin_kills++;
            } else b.die(dmg_tox >= dmg_waste ? "tossine" : "rifiuti");
            return;
        }
    }
    phage_attack(b, i, j, shield);
}

// 9) FAGI: infezione, poi esplosione dopo PHAGE_LATENCY tick
void Environment::phage_attack(Bacterium &b, int i, int j, double shield) {
    const int here = i * eh + j;
    if (b.infected) {
        b.infected -= C::ENV_UPDATE_EVERY;
        if (b.infected <= 0) {
            b.infected = 0;
            b.die("fago");
            phage(i, j) += C::PHAGE_BURST;
            w.add_food(b.x, b.y, C::LYSIS_FOOD, 1);          // LA LISI NUTRE
            // TRASDUZIONE: i fagi nuovi portano con sé un gene dell'ospite
            Gene g = choice(HGT_GENES);
            transduce[here] = {g, b.gene(g)};
        }
        return;
    }
    if (phage(i, j) <= 0.5 || b.prophage) return;            // (IMMUNITÀ DA SUPERINFEZIONE)
    double p = C::PHAGE_INFECT * phage(i, j) * (1.0 - b.gene(G_phage_res)) * shield *
               (1.0 - C::CAPSULE_PHAGE * b.gene(G_capsule)) *
               (1.0 + C::KILL_WINNER * w.natura.species_share(b.species))        // UCCIDI IL VINCITORE
               * (1.0 - C::OMV_DECOY * (1.0 - b.gene(G_gram)) * std::min(1.0, b.neighbors / 5.0));    // VESCICOLE ESCA
    if (b.crispr) p *= C::CRISPR_PROTECT;                    // MEMORIA CRISPR
    if (rnd() >= p) return;
    phage(i, j) = std::max(0.0, phage(i, j) - 1);
    if (rnd() < 0.5 * b.gene(G_phage_res)) {
        // CRISPR: taglia il DNA del fago e se ne ricorda per sempre
        if (!b.crispr) {
            b.crispr = true;
            crispr_new++;
            b.log(w.tick, "sconfigge un fago e se lo ricorda (CRISPR)");
        }
        return;
    }
    if (rnd() < C::LYSOGENY) {
        // LISOGENIA: il fago si nasconde nel DNA come profago
        b.prophage = true;
        b.log(w.tick, "un fago entra nel suo DNA: ora porta un profago");
        w.natura.counts.add("lisogeni nuovi");
        return;
    }
    if (rnd() < C::ABI_CHANCE * b.gene(G_phage_res)) {
        // SUICIDIO ALTRUISTA: muore prima che il fago si moltiplichi
        b.log(w.tick, "infettato, si uccide per non far moltiplicare il fago");
        b.die("suicidio altruista");
        w.natura.counts.add("suicidi altruisti");
        return;
    }
    b.infected = C::PHAGE_LATENCY;
    b.log(w.tick, "viene infettato da un fago");
    infections++;
    auto t = transduce.find(here);
    if (t != transduce.end() && rnd() < C::TRANSDUCTION) {
        b.genome->genes[t->second.first] = t->second.second;
        transductions++;
    }
}

// --- Albero delle specie -----------------------------------------------------------

static std::array<double, N_GENES> normalized(const Genome &g) {
    std::array<double, N_GENES> v{};
    for (int k = 0; k < N_GENES; k++) v[k] = (g.genes[k] - GENES[k].lo) / (GENES[k].hi - GENES[k].lo);
    return v;
}
static int species_kind(const Bacterium &b) {
    return b.omnivore() ? Species::Omnivore : !b.predator() ? Species::Vegetarian : b.cannibal() ? Species::Cannibal : Species::Carnivore;
}

int SpeciesTree::new_species(Bacterium &b, int parent, int tick) {
    Species s;
    s.id = static_cast<int>(list.size()) + 1;
    s.parent = parent;
    s.founder = normalized(*b.genome);
    s.born = tick;
    s.kind = species_kind(b);
    s.hue = b.gene(G_hue);
    list.push_back(s);
    return b.species = s.id;
}

double SpeciesTree::distance(const Bacterium &b, const Species &sp) const {
    auto v = normalized(*b.genome);
    double s = 0;
    for (Gene g : SPECIES_GENES) s += (v[g] - sp.founder[g]) * (v[g] - sp.founder[g]);
    return std::sqrt(s / SPECIES_GENES.size());
}

bool SpeciesTree::check(Bacterium &b, int tick) {
    const int old = b.species, kind = species_kind(b);
    Species *sp = find(old);
    if (sp && sp->kind != kind) {
        // cambio di dieta: si unisce a una specie dello stesso tipo già nata
        // dalla stessa specie madre, se le somiglia; altrimenti ne fonda una
        bool found = false;
        for (const Species &o : list)
            if (o.kind == kind && o.parent == old && o.alive > 0 && distance(b, o) <= C::SPECIES_DISTANCE) {
                b.species = o.id;
                found = true;
                break;
            }
        if (!found) new_species(b, old, tick);
    } else if (!sp || distance(b, *sp) > C::SPECIES_DISTANCE) new_species(b, sp ? old : 0, tick);
    Species *now = find(b.species);
    now->total++;
    return b.species != old && now->total == 1;
}

void SpeciesTree::count(const std::vector<BacteriumPtr> &bacteria, int tick) {
    for (Species &s : list) s.alive = 0;
    for (auto &b : bacteria)
        if (Species *s = find(b->species)) s->alive++;
    for (Species &s : list) {
        s.peak = std::max(s.peak, s.alive);
        if (s.alive > 0) s.extinct = -1;
        else if (s.extinct < 0 && s.total > 0) s.extinct = tick;
    }
}

int SpeciesTree::alive_count() const {
    int n = 0;
    for (const Species &s : list) n += s.alive > 0;
    return n;
}

std::vector<int> SpeciesTree::lineage() const {
    std::set<int> keep;
    for (const Species &s : list)
        if (s.alive > 0)
            for (int id = s.id; id && !keep.count(id); id = list[id - 1].parent) keep.insert(id);
    return {keep.begin(), keep.end()};
}
