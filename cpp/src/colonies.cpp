#include "colonies.h"

#include "world.h"

void Colonies::reset() {
    list.clear();
    field.clear();
    rel.clear();
    hostility.clear();
    grace.clear();
    log.clear();
    threat = -1;
    hybrids = conjugations = alliances_made = wars = bacteriocin_kills = 0;
}

Colony &Colonies::found(double hue, const std::string &specialty, int pa, int pb) {
    Colony c;
    c.id = static_cast<int>(list.size());
    const int names = static_cast<int>(C::COLONY_NAMES.size());
    c.name = C::COLONY_NAMES[c.id % names];
    if (c.id >= names) c.name += " " + std::to_string(c.id / names + 1);
    if (pa >= 0) c.name += " (" + list[pa].name.substr(0, 3) + "×" + list[pb].name.substr(0, 3) + ")";
    c.hue = hue;
    c.label = specialty;
    c.born = w.tick;
    c.parents[0] = pa;
    c.parents[1] = pb;
    list.push_back(c);
    field.emplace_back(I(C::WORLD_W / C::ENV_CELL), I(C::WORLD_H / C::ENV_CELL));
    return list.back();
}

int Colonies::alive_count() const {
    int n = 0;
    for (const Colony &c : list) n += c.alive > 0;
    return n;
}

int Colonies::count_relations(Relation r) const {
    int n = 0;
    for (auto &it : rel) n += it.second == r;
    return n;
}

Relation Colonies::relation(int a, int b) const {
    if (a == b) return Relation::Ally;
    const Pair k = key(a, b);
    auto g = grace.find(k);
    if (g != grace.end() && g->second >= w.tick) return Relation::Ally;
    auto r = rel.find(k);
    return r == rel.end() ? Relation::Rival : r->second;
}

void Colonies::set_relation(int a, int b, Relation r) {
    const Pair k = key(a, b);
    auto it = rel.find(k);
    const Relation old = it == rel.end() ? Relation::Rival : it->second;
    if (old == r) return;
    rel[k] = r;
    const std::string &n1 = name(a), &n2 = name(b);
    if (r == Relation::Ally) {
        alliances_made++;
        note(n1 + " e " + n2 + " si alleano");
    } else if (r == Relation::War) {
        wars++;
        note(n1 + " e " + n2 + " entrano in guerra");
    } else if (old == Relation::Ally) note("finisce l'alleanza tra " + n1 + " e " + n2);
    else note(n1 + " e " + n2 + " fanno la pace");
}

void Colonies::note(std::string text) {
    log.emplace_back(w.tick, std::move(text));
    if (log.size() > 200) log.erase(log.begin());
}

// Conti, centri, specialità, alleanze, guerre
void Colonies::update() {
    const size_t ns = SPECIALTIES.size();
    struct Sums {
        double x = 0, y = 0;
        std::vector<double> genes;
    };
    std::vector<Sums> sums(list.size());
    std::vector<double> means(ns, 0.0);
    int n = 0;
    for (Colony &c : list) {
        c.alive = c.veg = c.carn = 0;
        c.energy = 0;
        sums[c.id].genes.assign(ns, 0.0);
    }
    for (auto &b : w.bacteria) {
        Colony &c = list[b->colony];
        Sums &s = sums[b->colony];
        c.alive++;
        s.x += b->x;
        s.y += b->y;
        c.energy += b->energy;
        if (b->predator()) {
            c.carn++;
            continue;
        }
        c.veg++;
        n++;
        for (size_t k = 0; k < ns; k++) {
            double v = b->gene(SPECIALTIES[k].gene);
            s.genes[k] += v;
            means[k] += v;
        }
    }
    for (double &m : means) m /= std::max(1, n);
    for (Colony &c : list) {
        const Sums &s = sums[c.id];
        c.history.push_back(c.alive);
        if (c.history.size() > 300) c.history.erase(c.history.begin());
        if (c.alive) {
            c.cx = s.x / c.alive;
            c.cy = s.y / c.alive;
            c.peak = std::max(c.peak, c.alive);
            c.extinct = -1;
            if (!c.veg) continue;
            // SPECIALITÀ ATTUALE: il gene in cui la colonia supera di più la media
            double best = 0;
            for (size_t k = 0; k < ns; k++) {
                const GeneInfo &g = GENES[SPECIALTIES[k].gene];
                double v = (s.genes[k] / c.veg - means[k]) / (g.hi - g.lo);
                if (v > best) {
                    best = v;
                    c.label = SPECIALTIES[k].name;
                }
            }
        } else if (c.extinct < 0 && c.total > 0) {
            c.extinct = w.tick;
            note("la colonia " + c.name + " si è estinta");
        }
    }
    // RANCORE: si dimentica piano; in guerra sopra la soglia
    for (auto &it : hostility) {
        const Pair &p = it.first;
        double h = it.second *= C::HOSTILITY_DECAY;
        auto r = rel.find(p);
        Relation now = r == rel.end() ? Relation::Rival : r->second;
        if (now == Relation::Rival && h > C::WAR_HOSTILITY) set_relation(p.first, p.second, Relation::War);
        else if (now == Relation::War && h < C::WAR_HOSTILITY * 0.3) set_relation(p.first, p.second, Relation::Rival);
    }
    alliances();
}

void Colonies::alliances() {
    std::vector<const Colony *> alive;
    for (const Colony &c : list)
        if (c.alive >= C::COLONY_MIN_ALIVE) alive.push_back(&c);
    if (alive.size() < 3) {
        dissolve();
        return;
    }
    std::stable_sort(alive.begin(), alive.end(), [](const Colony *a, const Colony *b) { return a->alive > b->alive; });
    const Colony &top = *alive[0], &second = *alive[1];
    if (threat >= 0) {
        int others = 0;
        for (const Colony *c : alive)
            if (c->id != threat) others = std::max(others, c->alive);
        if (list[threat].alive < C::ALLIANCE_END * others || threat != top.id) dissolve();
    }
    if (threat >= 0 || top.alive <= C::ALLIANCE_THREAT * second.alive) return;
    // le colonie vicine alla più forte si alleano contro di lei
    std::vector<const Colony *> near;
    for (size_t k = 1; k < alive.size(); k++)
        if (std::hypot(alive[k]->cx - top.cx, alive[k]->cy - top.cy) < C::ALLIANCE_RANGE) near.push_back(alive[k]);
    if (near.size() < 2) return;
    threat = top.id;
    note(fmt("%s è troppo forte: %d colonie si alleano contro di lei", top.name.c_str(), static_cast<int>(near.size())));
    for (size_t k = 0; k < near.size(); k++) {
        for (size_t m = k + 1; m < near.size(); m++) set_relation(near[k]->id, near[m]->id, Relation::Ally);
        set_relation(near[k]->id, top.id, Relation::War);
    }
}

void Colonies::dissolve() {
    if (threat < 0) return;
    const int t = threat;
    threat = -1;
    const auto before = rel;
    for (auto &it : before) {
        const Pair &p = it.first;
        if (it.second == Relation::Ally) set_relation(p.first, p.second, Relation::Rival);
        else if (it.second == Relation::War && (p.first == t || p.second == t)) {
            hostility[p] = C::WAR_HOSTILITY * 0.5;
            set_relation(p.first, p.second, Relation::Rival);
        }
    }
}

std::vector<double> Colonies::chemistry(const std::vector<Located> &bac, double k) {
    const int nc = static_cast<int>(list.size());
    std::vector<double> dmg(bac.size(), 0.0);
    for (Field &f : field)
        for (double &v : f.a) v *= C::BACTERIOCIN_DECAY;
    if (nc < 2 || bac.empty()) return dmg;
    // in guerra se ne produce di più
    std::vector<bool> at_war(nc, false);
    for (auto &it : rel)
        if (it.second == Relation::War) at_war[it.first.first] = at_war[it.first.second] = true;
    for (const Located &l : bac) {
        const Bacterium &b = *l.b;
        if (b.predator() || b.dormant || b.spore) continue;
        double prod = b.gene(G_bacteriocin) * b.radius * b.radius * (1.0 + (b.rpos ? C::RPOS_BACT : 0.0));    // fase stazionaria
        field[b.colony](l.i, l.j) += prod * (at_war[b.colony] ? C::WAR_BOOST : 1.0) * C::BACTERIOCIN_EMIT / 100.0 * k;
    }
    std::vector<bool> live(nc);
    for (int c = 0; c < nc; c++) {
        if (field[c].any()) field[c] = blur(field[c]);
        live[c] = list[c].alive > 0 || *std::max_element(field[c].a.begin(), field[c].a.end()) > 0.01;
    }
    // quanto ogni colonia patisce il veleno di ogni altra (0 = immune)
    std::vector<double> harm(static_cast<size_t>(nc) * nc, 0.0);
    for (int a = 0; a < nc; a++)
        for (int b = 0; b < nc; b++)
            if (live[a] && live[b] && !allied(a, b))
                harm[a * nc + b] = relation(a, b) == Relation::War ? C::WAR_BOOST : 1.0;
    std::vector<int> hit;
    for (size_t n = 0; n < bac.size(); n++) {
        const Located &l = bac[n];
        const double *h = &harm[static_cast<size_t>(l.b->colony) * nc];
        double sum = 0;
        for (int c = 0; c < nc; c++)
            if (h[c] != 0) sum += field[c](l.i, l.j) * h[c];
        dmg[n] = sum * C::BACTERIOCIN_DAMAGE;
        if (dmg[n] > 0.02) hit.push_back(static_cast<int>(n));
    }
    // il rancore cresce verso chi ti avvelena (la colonia più velenosa nella cella)
    const size_t every = std::max<size_t>(1, hit.size() / 50);
    for (size_t n = 0; n < hit.size(); n += every) {
        const Located &l = bac[hit[n]];
        const int a = l.b->colony;
        int src = 0;
        double top = -1;
        for (int c = 0; c < nc; c++) {
            double v = c == a ? 0.0 : field[c](l.i, l.j);
            if (v > top) {
                top = v;
                src = c;
            }
        }
        if (src != a) hostility[key(a, src)] += dmg[hit[n]] * 10;
    }
    return dmg;
}

// a riceve da b una copia del genoma (plasmide coniugativo)
void Colonies::conjugate(Bacterium &a, Bacterium &b) {
    a.mate = Bacterium::Mate{b.genome, b.colony, b.species};
    conjugations++;
    a.log(w.tick, fmt("si incrocia con #%d della colonia %s", b.id, name(b.colony).c_str()));
}

// La figlia d nasce ibrida: geni mescolati con quelli del compagno
void Colonies::hybrid(Bacterium &d, const Bacterium::Mate &mate) {
    const Genome &mg = *mate.genome;
    auto &genes = d.genome->genes;
    const double h1 = genes[G_hue], h2 = mg[G_hue];
    for (int g = 0; g < N_GENES; g++)
        if (rnd() >= 0.5) genes[g] = mg.genes[g];
    for (int t = 0; t < N_TRAITS; t++)
        if (*TRAITS[t].on && rnd() >= 0.5) d.genome->traits[t] = mg.traits[t];
    genes[G_hue] = std::fabs(h1 - h2) < 0.5 ? (h1 + h2) / 2 : pymod((h1 + h2) / 2 + 0.5, 1.0);
    d.genome->brain.blend(mg.brain);
    d.hybrid = true;
    // INCOMPATIBILITÀ: genitori molto diversi -> ibrido meno efficiente
    double diff = 0;
    for (int g = 0; g < N_GENES; g++) diff += std::fabs(genes[g] - mg.genes[g]) / (GENES[g].hi - GENES[g].lo);
    d.hybrid_far = diff / N_GENES > C::HYBRID_FAR_DIFF;
    hybrids++;
    const int old = d.colony, other = mate.colony;
    if (alive_count() < C::COLONIES_MAX && rnd() < C::HYBRID_COLONY_CHANCE && old != other) {
        std::string spec = list[rnd() < 0.5 ? old : other].label;
        Colony &col = found(genes[G_hue], spec, old, other);
        d.colony = col.id;
        col.total++;
        for (int p : {old, other}) grace[key(p, col.id)] = w.tick + C::HYBRID_GRACE;
        const int old_sp = d.species;
        w.tree.new_species(d, old_sp, w.tick);             // specie nuova, figlia di entrambe
        w.tree.find(d.species)->hybrid_with = mate.species;
        d.log(w.tick, fmt("è un IBRIDO: fonda la colonia %s e la specie S%d", col.name.c_str(), d.species));
        note("un ibrido di " + name(old) + " e " + name(other) + " fonda la colonia " + col.name);
    } else d.log(w.tick, "è un ibrido di " + name(old) + " e " + name(other));
}

std::pair<int, double> Colonies::territory(int i, int j) const {
    int top = -1;
    double value = 0.5;                    // sotto questa quantità non è di nessuno
    for (size_t c = 0; c < field.size() && c < list.size(); c++)
        if (field[c].size() && field[c](i, j) > value) {
            value = field[c](i, j);
            top = static_cast<int>(c);
        }
    return {top, value};
}
