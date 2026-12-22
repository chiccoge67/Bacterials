#include "predators.h"

#include "world.h"

int Protozoan::next_id = 0;

Protozoan::Protozoan(double x_, double y_, double energy_, double heading_)
    : id(++next_id), x(x_), y(y_), heading(heading_), energy(energy_), phase(uniform(0, 6.3)) {}

double Protozoan::radius() const {
    double half = C::PROTO_ENERGY * 0.5;
    double f = clamp((energy - half) / (C::PROTO_DIVIDE - half), 0.0, 1.0);
    return C::PROTO_RADIUS[0] + (C::PROTO_RADIUS[1] - C::PROTO_RADIUS[0]) * f;
}

static bool is_hunter(const Bacterium &b) { return !b.predator() && b.gene(G_hunter) >= C::HUNTER_MIN; }

void Protozoa::reset() {
    list.clear();
    arrived = killed_by_hunters = bacteria_eaten = 0;
    next_arrival = C::PROTO_FIRST;
}

// Arrivano dall'esterno, vicino alle zone abitate: ognuno a una colonia diversa
void Protozoa::arrive(int n) {
    std::vector<std::vector<const Bacterium *>> by_col;
    std::vector<int> where(w.colonies.list.size(), -1), cols;
    for (auto &b : w.bacteria) {
        int &k = where[b->colony];
        if (k < 0) {
            k = static_cast<int>(by_col.size());
            by_col.emplace_back();
            cols.push_back(k);
        }
        by_col[k].push_back(b.get());
    }
    shuffle(cols);
    for (int k = 0; k < n; k++) {
        Point t{C::WORLD_W / 2, C::WORLD_H / 2};
        if (!cols.empty()) {
            const Bacterium *b = choice(by_col[cols[k % cols.size()]]);
            t = {b->x, b->y};
        }
        // parte a PROTO_ARRIVE_DIST px dal bersaglio, in una direzione a caso
        double a = uniform(0, TAU);
        double x = clamp(t.x + std::cos(a) * C::PROTO_ARRIVE_DIST, 50, C::WORLD_W - 50);
        double y = clamp(t.y + std::sin(a) * C::PROTO_ARRIVE_DIST, 50, C::WORLD_H - 50);
        list.emplace_back(x, y, C::PROTO_ENERGY, std::atan2(t.y - y, t.x - x));
        list.back().goal = t;
        arrived++;
    }
    w.colonies.note(fmt("arrivano %d protozoi dall'esterno", n));
}

// CACCIATORI: fiutano i protozoi da lontano e partono verso il più vicino
void Protozoa::smell() {
    for (auto &b : w.bacteria) {
        if (list.empty() || b->dormant || b->hunt_t || !is_hunter(*b) ||
            b->energy <= C::HUNTER_SMELL_ENERGY * b->max_energy())
            continue;
        const Protozoan *near = nullptr;
        double best = 0;
        for (const Protozoan &p : list) {
            double d2 = (b->x - p.x) * (b->x - p.x) + (b->y - p.y) * (b->y - p.y);
            if (!near || d2 < best) {
                near = &p;
                best = d2;
            }
        }
        if (best < C::HUNTER_SMELL * C::HUNTER_SMELL) {
            b->hunt_x = near->x;
            b->hunt_y = near->y;
            b->hunt_t = I(C::HUNTER_SMELL_EVERY) + 1;
        }
    }
}

void Protozoa::step() {
    if (w.tick % I(C::HUNTER_SMELL_EVERY) == 0) smell();
    if (w.tick >= next_arrival && !w.arena) {
        if (w.tick == C::PROTO_FIRST || next_arrival == C::PROTO_FIRST) arrive(I(C::PROTO_START));
        else if (list.size() < C::PROTO_MIN) arrive(I(C::PROTO_ARRIVE_N));
        next_arrival = w.tick + C::PROTO_ARRIVE;
    }
    if (list.empty()) return;
    static thread_local Buckets<BacteriumPtr> grid;
    grid.reset(C::WORLD_W, C::WORLD_H, C::PROTO_VIEW);
    for (auto &b : w.bacteria)
        if (b->alive) grid.add(b->x, b->y, b);
    const double view2 = C::PROTO_VIEW * C::PROTO_VIEW, hunter2 = C::HUNTER_VIEW * C::HUNTER_VIEW;
    std::vector<Protozoan> born;
    for (Protozoan &p : list) {
        p.age++;
        if (p.digest) p.digest--;
        const int gx = grid.key(p.x), gy = grid.key(p.y);
        const double r = p.radius();
        const Bacterium *best = nullptr;
        double best_d = view2;
        for (int cx = -1; cx <= 1; cx++)
            for (int cy = -1; cy <= 1; cy++) {
                auto *cell = grid.at(gx + cx, gy + cy);
                if (!cell) continue;
                for (const BacteriumPtr &ptr : *cell) {
                    Bacterium &b = *ptr;
                    if (!b.alive || b.ground == G_CAVE) continue;      // nei cunicoli non arrivano
                    const double dx = b.x - p.x, dy = b.y - p.y, d2 = dx * dx + dy * dy;
                    const bool hunter = is_hunter(b);
                    if (hunter && d2 < hunter2 && !b.dormant) {
                        // il cacciatore punta il protozoo
                        b.heading = std::atan2(-dy, -dx);
                        b.hunt_x = p.x;
                        b.hunt_y = p.y;
                        b.hunt_t = I(C::HUNTER_CHASE_TICKS);
                    } else if (d2 < view2 && !b.predator() && !b.dormant && b.alarm < C::PROTO_ALARM) {
                        // gli altri danno l'allarme e scappano
                        b.alarm = C::PROTO_ALARM;
                        b.alarm_hops = 0;
                        b.alarm_x = p.x;
                        b.alarm_y = p.y;
                        b.alarm_origin = b.id;
                    }
                    const double reach = r + b.radius;
                    if (d2 < reach * reach) {
                        if (hunter) {
                            // CACCIATORE a contatto: avvelena e mangia
                            double dmg = C::HUNTER_DAMAGE * b.gene(G_hunter);
                            p.energy -= dmg;
                            p.hit = true;
                            b.energy = std::min(b.max_energy(), b.energy + dmg * C::HUNTER_GAIN);
                        }
                        if (p.digest == 0 && b.body_size < C::MULTI_ENGULF) bite(p, ptr, hunter);
                    } else if (!(hunter && p.infected)) {
                        // PASCOLO SELETTIVO: preferisce le prede piccole ed evita le velenose
                        double score = d2 * std::pow(b.radius / C::GRAZE_SMALL, p.small_k) *
                                       (1.0 + C::PROTO_TOXIC * b.gene(G_toxin));
                        if (score < best_d && b.body_size < C::MULTI_ENGULF) {
                            best = &b;
                            best_d = score;
                        }
                    }
                }
            }
        // CISTI: affamato (o al freddo) si chiude e aspetta; si riapre se sente prede
        CellPos t = w.env.cell(p.x, p.y);
        const bool cold = w.env.temp(t.i, t.j) < C::PROTO_COLD_CYST;
        if (p.cyst) {
            p.energy -= C::PROTO_METABOLISM * C::CYST_METAB;
            if (best && !cold) p.cyst = false;
            else if (p.energy <= 0) die(p);
            continue;
        }
        if ((p.energy < C::CYST_ENERGY && !best && p.age > 200) || cold) {
            p.cyst = true;
            continue;
        }
        move(p, best, r);
        p.energy -= C::PROTO_METABOLISM * p.speed_k * p.speed_k;       // correre costa
        if (p.infected && ++p.infected >= C::HUNTER_INFECT_TICKS) {
            burst(p);
            continue;
        }
        if (p.energy <= 0 || p.age > C::PROTO_LIFE) {
            die(p);
            continue;
        }
        if (p.energy >= C::PROTO_DIVIDE && list.size() + born.size() < C::PROTO_MAX) {
            p.energy /= 2;
            Protozoan q(p.x + 10, p.y + 10, p.energy, p.heading + PI);
            // le figlie mutano velocità e gusti
            q.speed_k = clamp(p.speed_k + gauss(0, C::PROTO_MUT), 0.6, 1.6);
            q.small_k = clamp(p.small_k + gauss(0, C::PROTO_MUT * 2), 0.0, 2.0);
            born.push_back(q);
        }
    }
    list.erase(std::remove_if(list.begin(), list.end(), [](const Protozoan &p) { return !p.alive; }), list.end());
    list.insert(list.end(), born.begin(), born.end());
}

// Movimento: verso la preda più vicina, altrimenti verso una zona abitata
void Protozoa::move(Protozoan &p, const Bacterium *prey, double r) {
    if (prey) p.heading += clamp(wrap_angle(std::atan2(prey->y - p.y, prey->x - p.x) - p.heading), -0.15, 0.15);
    else {
        // CHEMIOTASSI a distanza: sente l'odore dei batteri (cambia meta ogni tanto)
        if ((!p.goal || p.age % I(C::PROTO_GOAL_EVERY) == 0) && !w.bacteria.empty()) {
            const Bacterium &b = *choice(w.bacteria);
            p.goal = Point{b.x, b.y};
        }
        if (p.goal) {
            double diff = wrap_angle(std::atan2(p.goal->y - p.y, p.goal->x - p.x) - p.heading);
            p.heading += clamp(diff, -0.08, 0.08) + gauss(0, 0.1);
        } else p.heading += gauss(0, 0.2);
    }
    double sp = C::PROTO_SPEED * p.speed_k * w.move_scale * (p.infected ? 0.5 : 1.0) *
                (p.digest ? C::PROTO_SATED_SLOW : 1.0);                // sazio rallenta
    const int ground = w.terrain.at(p.x, p.y);
    if (ground == G_MUD || ground == G_GEL) sp *= ground == G_MUD ? C::MUD_SPEED : C::GEL_SPEED;
    p.vx = p.vx * 0.8 + std::cos(p.heading) * sp * 0.2;
    p.vy = p.vy * 0.8 + std::sin(p.heading) * sp * 0.2;
    p.x = clamp(p.x + p.vx, r, C::WORLD_W - r);
    p.y = clamp(p.y + p.vy, r, C::WORLD_H - r);
    if (w.wall_at(p.x, p.y) || w.terrain.at(p.x, p.y) == G_CAVE) {
        p.x -= p.vx;
        p.y -= p.vy;
        p.heading += PI;
    }
    if (w.river_at(p.x, p.y)) {            // la corrente trascina anche loro
        Point f = w.flow_at(p.x, p.y);
        p.x = clamp(p.x + f.x * C::RIVER_FLOW, r, C::WORLD_W - r);
        p.y = clamp(p.y + f.y * C::RIVER_FLOW, r, C::WORLD_H - r);
    }
}

// Il protozoo prova a inghiottire il batterio
void Protozoa::bite(Protozoan &p, const BacteriumPtr &ptr, bool hunter) {
    Bacterium &b = *ptr;
    if (b.biofilm && rnd() < C::PROTO_BIOFILM_SHIELD) return;          // il biofilm resiste
    if (b.spore && rnd() < 0.5) return;                                // la spora è dura
    if (rnd() < C::CAPSULE_GRAZE * b.gene(G_capsule)) return;          // la capsula fa scivolare il morso
    if (b.long_rod() > 0 && rnd() < C::ROD_GRAZE * b.long_rod()) return;
    if (b.filament && rnd() < C::FILAMENT_GRAZE) return;               // troppo lungo da inghiottire
    if (b.neighbors >= C::MICROCOLONY && rnd() < C::MICROCOLONY_GRAZE) return;    // microcolonia compatta
    p.digest = I(C::PROTO_DIGEST);
    if (hunter && !p.infected && rnd() < C::HUNTER_SURVIVE * b.gene(G_hunter)) {
        // inghiottito ma vivo: infetta il protozoo e lo ucciderà da dentro
        p.infected = 1;
        p.guest = ptr;
        b.die("ospite");
        b.log(w.tick, fmt("viene inghiottito dal protozoo P%d ma sopravvive e lo infetta", p.id));
        return;
    }
    p.energy += (std::max(b.energy, 0.0) + C::PREY_BIOMASS * b.radius * b.radius) * C::PROTO_GAIN;
    p.eaten++;
    CellPos c = w.env.cell(p.x, p.y);                                  // i protozoi concimano (azoto)
    double &n = w.natura.nitrogen(c.i, c.j);
    n = std::min(1.0, n + C::PROTO_N);
    bacteria_eaten++;
    w.add_food(p.x, p.y, C::EGESTION, 1);                              // ANELLO MICROBICO
    b.die("protozoo");
}

// Il protozoo infettato muore: dal suo corpo escono nuovi cacciatori
void Protozoa::burst(Protozoan &p) {
    if (p.guest && w.bacteria.size() < w.max_bacteria()) {
        const Bacterium &g = *p.guest;
        for (int k = 0; k < C::HUNTER_BURST; k++) {
            double a = uniform(0, TAU);
            auto d = std::make_shared<Bacterium>(p.x + std::cos(a) * p.radius() * 0.5, p.y + std::sin(a) * p.radius() * 0.5,
                                                 std::make_shared<Genome>(g.genome->mutated()), C::START_ENERGY,
                                                 C::MIN_RADIUS, g.generation + 1);
            d->colony = g.colony;
            d->species = g.species;
            d->taste = g.taste;
            d->pref = g.pref;
            d->log(w.tick, fmt("esce dal protozoo P%d ucciso da dentro", p.id));
            w.bacteria.push_back(d);
            w.births++;
        }
    }
    killed_by_hunters++;
    die(p, true);
}

void Protozoa::die(Protozoan &p, bool by_hunters) {
    p.alive = false;
    w.add_food(p.x, p.y, C::PROTO_NUTRIENT, 4);
    if (!by_hunters && p.hit && p.energy <= 0) killed_by_hunters++;    // avvelenato dai cacciatori a contatto
}
