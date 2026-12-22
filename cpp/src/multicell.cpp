#include "multicell.h"

#include "world.h"

void Multicell::reset() {
    bonds.clear();
    organisms.clear();
    buds = largest = announced = 0;
}

static double rest_length(const Bacterium &a, const Bacterium &b) { return (a.radius + b.radius) * C::BODY_SCALE; }

void Multicell::step() {
    if (bonds.empty() && organisms.empty()) return;
    pull();
    find_organisms();
    for (const Bond &bond : bonds) share(bond);
    for (Organism &o : organisms) work(o);
}

// I legami tirano come molle; si rompono se una cellula muore o viene strappata via
void Multicell::pull() {
    size_t kept = 0;
    for (const Bond &bond : bonds) {
        Bacterium &a = *bond.a, &b = *bond.b;
        if (C::MULTICELL == 0 || !a.alive || !b.alive || a.spore || b.spore) continue;
        const double dx = b.x - a.x, dy = b.y - a.y, d = std::hypot(dx, dy), rest = rest_length(a, b);
        if (d > rest * C::MULTI_BREAK) continue;
        bonds[kept++] = bond;
        if (d <= rest || d < 1e-6) continue;       // (se si toccano già ci pensano gli urti)
        const double k = C::MULTI_SPRING * (d - rest) / d / 2;
        auto move = [&](Bacterium &c, double mx, double my) {
            if (w.wall_at(c.x + mx, c.y + my)) return;
            c.x = clamp(c.x + mx, 0, C::WORLD_W - 1);
            c.y = clamp(c.y + my, 0, C::WORLD_H - 1);
        };
        move(a, dx * k, dy * k);
        move(b, -dx * k, -dy * k);
    }
    bonds.resize(kept);
}

// Corpi = gruppi di cellule legate tra loro, anche attraverso altre
void Multicell::find_organisms() {
    for (const auto &b : w.bacteria) b->body = 0, b->body_size = 1;
    organisms.clear();
    std::vector<Bacterium *> cells;
    auto slot = [&](Bacterium *b) {
        if (!b->body) {
            cells.push_back(b);
            b->body = static_cast<int>(cells.size());
        }
        return b->body - 1;
    };
    std::vector<int> up;
    auto root = [&](int k) {
        while (up[k] != k) k = up[k] = up[up[k]];
        return k;
    };
    for (const Bond &bond : bonds) {
        const int a = slot(bond.a), b = slot(bond.b);
        while (up.size() < cells.size()) up.push_back(static_cast<int>(up.size()));
        up[std::max(root(a), root(b))] = std::min(root(a), root(b));
    }
    std::vector<int> index(cells.size(), -1);
    for (size_t k = 0; k < cells.size(); k++) {
        const int r = root(static_cast<int>(k));
        if (index[r] < 0) {
            index[r] = static_cast<int>(organisms.size());
            organisms.emplace_back();
        }
        organisms[index[r]].cells.push_back(cells[k]);
    }
    for (Organism &o : organisms) {
        int id = o.cells[0]->id;
        for (const Bacterium *b : o.cells) {
            id = std::min(id, b->id);
            o.x += b->x / o.cells.size();
            o.y += b->y / o.cells.size();
        }
        for (Bacterium *b : o.cells) b->body = id, b->body_size = static_cast<int>(o.cells.size());
        const int size = static_cast<int>(o.cells.size());
        largest = std::max(largest, size);
        if (size >= C::MULTI_NEWS && size >= announced * 1.5) {
            w.natura.note(fmt("%s: un corpo di %d cellule (S%d)", announced ? "corpo più grande" : "vita multicellulare", size,
                              o.cells[0]->species));
            announced = size;
        }
    }
}

// Energia e acqua passano da chi ne ha di più a chi ne ha di meno; il soma nutre il germe
void Multicell::share(const Bond &bond) const {
    Bacterium &a = *bond.a, &b = *bond.b;
    if (a.dormant || b.dormant) return;
    const double ma = a.max_energy(), mb = b.max_energy();
    const double fa = a.energy / ma + (a.soma ? C::MULTI_FEED : 0), fb = b.energy / mb + (b.soma ? C::MULTI_FEED : 0);
    double flow = C::MULTI_SHARE * (fa - fb) * std::min(ma, mb);
    flow = flow > 0 ? std::min({flow, a.energy * 0.2, mb - b.energy}) : -std::min({-flow, b.energy * 0.2, ma - a.energy});
    a.energy -= flow;
    b.energy += flow;
    const double water = C::MULTI_SHARE * (a.water - b.water);
    a.water -= water;
    b.water += water;
}

// Un corpo si muove tutto insieme, e ogni tanto ridistribuisce i mestieri
void Multicell::work(Organism &o) const {
    const double n = static_cast<double>(o.cells.size());
    double vx = 0, vy = 0, hx = 0, hy = 0, soma = 0;
    for (const Bacterium *b : o.cells) {
        vx += b->vx / n;
        vy += b->vy / n;
        hx += std::cos(b->heading) * (b->soma ? 2 : 1);     // la rotta la decide soprattutto chi nuota
        hy += std::sin(b->heading) * (b->soma ? 2 : 1);
        soma += b->trait(T_somatic) / n;
    }
    const double course = std::atan2(hy, hx);
    for (Bacterium *b : o.cells) {
        b->vx += C::MULTI_COHESION * (vx - b->vx);
        b->vy += C::MULTI_COHESION * (vy - b->vy);
        b->heading += C::MULTI_COHESION * wrap_angle(course - b->heading);
    }
    if (w.tick % I(C::MULTI_JOBS_EVERY)) return;
    if (n < C::MULTI_JOBS_MIN) {                   // in pochi ognuno fa tutto
        for (Bacterium *b : o.cells) b->soma = false;
        return;
    }
    std::vector<std::pair<double, Bacterium *>> order;
    for (Bacterium *b : o.cells) order.push_back({std::hypot(b->x - o.x, b->y - o.y), b});
    std::sort(order.begin(), order.end(), [](const auto &p, const auto &q) {
        return p.first != q.first ? p.first < q.first : p.second->id < q.second->id;
    });
    const size_t germ = std::max<size_t>(1, static_cast<size_t>(std::lround(n * (1 - soma))));
    for (size_t k = 0; k < order.size(); k++) order[k].second->soma = k >= germ;
}

void Multicell::apply(Bacterium &b) const {
    if (C::MULTICELL == 0 || b.body_size < C::MULTI_JOBS_MIN) {
        if (b.body_size < 2) b.soma = false;       // rimasta sola torna capace di dividersi
        return;
    }
    if (b.soma) b.bio_speed *= 1.0 + C::MULTI_SWIM;
    else b.bio_grow *= 1.0 + C::MULTI_GERM_GROW;
}

void Multicell::divide(const Bacterium &mother, std::array<BacteriumPtr, 2> &d) {
    if (C::MULTICELL == 0) return;
    for (auto &p : d)
        if (!p->predator() && rnd() < C::MULTI_JUMP)
            p->genome->traits[T_adhesion] = std::max(p->trait(T_adhesion), uniform(0.6, 0.9));
    // le figlie prendono i legami della madre: ognuno passa alla più vicina
    const bool bud = mother.body_size + 1 > mother.trait(T_bodysize);
    for (Bond &bond : bonds) {
        Bacterium *&end = bond.a == &mother ? bond.a : bond.b;
        if (end != &mother) continue;
        const Bacterium *other = bond.a == &mother ? bond.b : bond.a;
        auto far = [&](const BacteriumPtr &p) { return std::hypot(p->x - other->x, p->y - other->y); };
        const int k = !bud && far(d[1]) < far(d[0]);
        if (sticky(*d[k])) end = d[k].get();       // (chi perde l'adesione se ne va)
    }
    if (bud) {
        // GEMMA: la seconda figlia parte da sola e comincia un corpo nuovo
        buds++;
        d[1]->log(w.tick, "si stacca dal corpo: è una gemma");
    } else if (sticky(*d[0]) && sticky(*d[1]) && sticky(mother) && d[0]->alive && d[1]->alive)
        bonds.push_back({d[0].get(), d[1].get()});
    for (auto &p : d)
        if (!(bud && p == d[1])) p->body = mother.body, p->body_size = mother.body_size;
}
