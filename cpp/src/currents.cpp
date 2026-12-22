#include "currents.h"

#include "world.h"

static const int EVERY = 4;                        // l'acqua si ricalcola ogni 4 tick

void Currents::reset() {
    const int cw = I(C::WORLD_W / C::CURRENT_CELL), ch = I(C::WORLD_H / C::CURRENT_CELL);
    u = v = p = Grid<float>(cw, ch);
    solid = Mask(cw, ch);
    solid_version = -1;
    eddies.clear();
    grains = 0;
    if (C::CURRENTS == 0) return;
    for (int k = 0; k < C::CURRENT_EDDIES; k++) {
        eddies.push_back(new_eddy());
        eddies.back().age = randrange(eddies.back().life);        // non cominciano tutti insieme
    }
}

// Un vortice nasce in una zona fertile, dove c'è qualcosa da trascinare
Currents::Eddy Currents::new_eddy() const {
    const Point c = choice(w.clusters);
    const double a = uniform(0, TAU), d = C::CLUSTER_RADIUS * std::sqrt(rnd());
    Eddy e;
    e.r = uniform(C::EDDY_RADIUS[0], C::EDDY_RADIUS[1]);
    e.x = clamp(c.x + std::cos(a) * d, 0, C::WORLD_W);
    e.y = clamp(c.y + std::sin(a) * d, 0, C::WORLD_H);
    e.spin = uniform(0.5, 1.0) * (randrange(2) ? 1 : -1);
    e.heading = uniform(0, TAU);
    e.age = 0;
    e.life = I(uniform(0.5, 1.5) * C::EDDY_LIFE);
    return e;
}

// Velocità in un punto, sfumata tra le 4 celle più vicine
Point Currents::at(double x, double y) const {
    if (C::CURRENTS == 0) return {0, 0};
    const double a = x / C::CURRENT_CELL - 0.5, b = y / C::CURRENT_CELL - 0.5;
    const int i = clampi(floordiv(a, 1), 0, u.w - 2), j = clampi(floordiv(b, 1), 0, u.h - 2);
    const double fx = clamp(a - i, 0, 1), fy = clamp(b - j, 0, 1);
    const double k00 = (1 - fx) * (1 - fy), k01 = (1 - fx) * fy, k10 = fx * (1 - fy), k11 = fx * fy;
    return {k00 * u(i, j) + k01 * u(i, j + 1) + k10 * u(i + 1, j) + k11 * u(i + 1, j + 1),
            k00 * v(i, j) + k01 * v(i, j + 1) + k10 * v(i + 1, j) + k11 * v(i + 1, j + 1)};
}

void Currents::find_solid() {
    solid_version = w.walls_version;
    const int n = I(C::CURRENT_CELL / C::FOOD_CELL);
    solid.fill(0);
    if (!w.has_walls) return;
    for (int i = 0; i < solid.w; i++)
        for (int j = 0; j < solid.h; j++) {
            int full = 0;
            for (int a = 0; a < n; a++)
                for (int b = 0; b < n; b++) full += w.walls(i * n + a, j * n + b);
            solid(i, j) = 2 * full > n * n;
        }
}

// L'acqua: spinte, viscosità, e poi la pressione che la fa girare in tondo
void Currents::flow() {
    if (solid_version != w.walls_version) find_solid();
    const int cw = u.w, ch = u.h;
    const double cell = C::CURRENT_CELL;
    // VISCOSITÀ e ATTRITO
    const float keep = static_cast<float>(1 - clamp(C::CURRENT_DRAG, 0, 1));
    const float spread = static_cast<float>(clamp(C::CURRENT_VISCOSITY, 0, 0.25));
    Grid<float> next(cw, ch);
    for (Grid<float> *g : {&u, &v}) {
        for (int i = 1; i < cw - 1; i++) {
            const float *up = &(*g)(i - 1, 0), *mid = &(*g)(i, 0), *down = &(*g)(i + 1, 0);
            float *to = &next(i, 0);
            for (int j = 1; j < ch - 1; j++)
                to[j] = keep * (mid[j] + spread * (up[j] + down[j] + mid[j - 1] + mid[j + 1] - 4 * mid[j]));
        }
        std::swap(*g, next);
        next.fill(0);
    }
    // VORTICI: spingono l'acqua in tondo; vagano, crescono e si spengono
    for (Eddy &e : eddies) {
        e.age += EVERY;
        if (e.age > e.life) e = new_eddy();
        e.heading += gauss(0, 0.05);
        e.x = clamp(e.x + std::cos(e.heading) * C::EDDY_WANDER * EVERY, 0, C::WORLD_W);
        e.y = clamp(e.y + std::sin(e.heading) * C::EDDY_WANDER * EVERY, 0, C::WORLD_H);
        const double fade = std::sin(PI * std::min(e.age, e.life) / e.life);
        const double push = C::CURRENT_DRAG * C::CURRENT_SPEED * e.spin * fade * 1.5;
        const int i0 = std::max(1, floordiv(e.x - 2.5 * e.r, cell)), i1 = std::min(cw - 2, floordiv(e.x + 2.5 * e.r, cell));
        const int j0 = std::max(1, floordiv(e.y - 2.5 * e.r, cell)), j1 = std::min(ch - 2, floordiv(e.y + 2.5 * e.r, cell));
        for (int i = i0; i <= i1; i++)
            for (int j = j0; j <= j1; j++) {
                const double dx = ((i + 0.5) * cell - e.x) / e.r, dy = ((j + 0.5) * cell - e.y) / e.r;
                const double k = push * std::exp(0.5 * (1 - dx * dx - dy * dy));       // massima al bordo
                u(i, j) -= static_cast<float>(k * dy);
                v(i, j) += static_cast<float>(k * dx);
            }
    }
    // FIUMI: trascinano l'acqua lungo le rive
    const int n = I(cell / C::FOOD_CELL);
    if (w.has_rivers)
        for (const auto &line : w.river_lines)
            for (size_t k = 0; k + 1 < line.size(); k += std::max(1, n / 2)) {
                const int i = clampi(floordiv(line[k].x, cell), 0, cw - 1), j = clampi(floordiv(line[k].y, cell), 0, ch - 1);
                const Point f = w.flow_at(line[k].x, line[k].y);
                u(i, j) += static_cast<float>(0.2 * (f.x * C::RIVER_FLOW - u(i, j)));
                v(i, j) += static_cast<float>(0.2 * (f.y * C::RIVER_FLOW - v(i, j)));
            }
    // CHI NUOTA rimescola l'acqua, tanto più quanto è grosso
    const double stir = C::CURRENT_STIR * EVERY / (cell * cell);
    auto swim = [&](double x, double y, double vx, double vy, double r) {
        const int i = clampi(floordiv(x, cell), 0, cw - 1), j = clampi(floordiv(y, cell), 0, ch - 1);
        u(i, j) += static_cast<float>(stir * r * r * vx);
        v(i, j) += static_cast<float>(stir * r * r * vy);
    };
    for (const auto &b : w.bacteria) swim(b->x, b->y, b->vx, b->vy, b->radius);
    for (const Protozoan &q : w.protozoa.list) swim(q.x, q.y, q.vx, q.vy, q.radius());

    // INCOMPRIMIBILE: la pressione toglie l'acqua che si accumulerebbe (si riparte dalla
    // pressione di prima, che è quasi giusta)
    Grid<float> div(cw, ch);
    for (int c = 0; c < solid.size(); c++)
        if (solid.a[c]) u.a[c] = v.a[c] = 0;
    for (int i = 1; i < cw - 1; i++)
        for (int j = 1; j < ch - 1; j++) div(i, j) = 0.5f * (u(i + 1, j) - u(i - 1, j) + v(i, j + 1) - v(i, j - 1));
    for (int n_ = 0; n_ < 8; n_++) {
        for (int i = 1; i < cw - 1; i++) {
            const float *up = &p(i - 1, 0), *mid = &p(i, 0), *down = &p(i + 1, 0), *d = &div(i, 0);
            float *to = &next(i, 0);
            for (int j = 1; j < ch - 1; j++) to[j] = 0.25f * (up[j] + down[j] + mid[j - 1] + mid[j + 1] - d[j]);
        }
        std::swap(p, next);
    }
    for (int i = 1; i < cw - 1; i++)
        for (int j = 1; j < ch - 1; j++) {
            if (solid(i, j)) continue;
            u(i, j) -= 0.5f * (p(i + 1, j) - p(i - 1, j));
            v(i, j) -= 0.5f * (p(i, j + 1) - p(i, j - 1));
        }
}

// Sposta un corpo con la corrente, senza farlo entrare nei muri
void Currents::drift(double &x, double &y, double k) const {
    const Point f = at(x, y);
    const double nx = clamp(x + f.x * k, 1, C::WORLD_W - 1), ny = clamp(y + f.y * k, 1, C::WORLD_H - 1);
    if (w.wall_at(nx, ny)) return;
    x = nx;
    y = ny;
}

// TRASCINA chi sta sul campo (nel fiume c'è già la corrente del fiume)
void Currents::drag() {
    const double k = C::CURRENT_CARRY * w.move_scale;
    for (auto &b : w.bacteria) {
        if (!b->alive || b->river_in || b->ground == G_CAVE) continue;
        double hold = b->biofilm ? C::BIOFILM_SPEED : 1.0;         // il biofilm è attaccato al fondo
        if (b->ground == G_MUD) hold *= C::MUD_SPEED;
        if (b->ground == G_GEL) hold *= C::GEL_SPEED;
        drift(b->x, b->y, k * hold);
    }
    for (auto &c : w.corpses) drift(c->x, c->y, k);
    for (Protozoan &q : w.protozoa.list) drift(q.x, q.y, k * 0.5);                 // grossi e pesanti
    for (Bdello &b : w.natura.bdellos) drift(b.x, b.y, k);
}

// SCIA: chi nuota si tira dietro i vicini che lo seguono da vicino, che così vanno più
// lontano con la stessa fatica
void Currents::wakes() {
    if (C::WAKE_PULL <= 0) return;
    for (auto &p : w.bacteria) {
        const Bacterium &a = *p;
        const double speed = std::hypot(a.vx, a.vy);
        if (!a.alive || speed < 0.4) continue;
        const double ux = a.vx / speed, uy = a.vy / speed;
        for (Bacterium *b : a.crowd) {
            if (!b->alive || b->biofilm || b->ground == G_CAVE) continue;
            const double dx = b->x - a.x, dy = b->y - a.y, behind = -(dx * ux + dy * uy);
            if (behind <= 0 || behind > C::WAKE_LENGTH || std::fabs(dx * uy - dy * ux) > a.radius * 2) continue;
            const double k = C::WAKE_PULL * (1 - behind / C::WAKE_LENGTH);
            const double nx = b->x + a.vx * k, ny = b->y + a.vy * k;
            if (nx < 1 || ny < 1 || nx > C::WORLD_W - 1 || ny > C::WORLD_H - 1 || w.wall_at(nx, ny)) continue;
            b->x = nx;
            b->y = ny;
        }
    }
}

// Ogni tanto un granulo di cibo fa un passo nella cella accanto, se c'è posto: così le
// oasi si sfrangiano e le briciole viaggiano, ma il cibo totale non cambia
void Currents::carry_food() {
    const int n = I(C::CURRENT_CELL / C::FOOD_CELL), every = I(C::FOOD_UPDATE_EVERY);
    const float *speed_u = u.a.data(), *speed_v = v.a.data();
    for (int c = 0; c < u.size(); c++) {
        const double ax = std::fabs(speed_u[c]), ay = std::fabs(speed_v[c]);
        if (ax + ay < 0.03) continue;
        const double chance = C::CURRENT_FOOD * (ax + ay) * every / C::FOOD_CELL;
        const int ci = c / u.h * n, cj = c % u.h * n;
        for (int i = ci; i < ci + n; i++)
            for (int j = cj; j < cj + n; j++) {
                const int from = i * w.gh + j;
                const double f = w.food.a[from];
                if (f < 1e-3 || rnd() >= chance) continue;
                const bool along_x = rnd() * (ax + ay) < ax;
                const int di = along_x ? (speed_u[c] > 0 ? 1 : -1) : 0, dj = along_x ? 0 : (speed_v[c] > 0 ? 1 : -1);
                if (i + di < 0 || j + dj < 0 || i + di >= w.gw || j + dj >= w.gh) continue;
                const int to = (i + di) * w.gh + j + dj;
                const double there = w.food.a[to];
                if (w.walls.a[to] || w.river.a[to] || there + f > C::FOOD_MAX) continue;
                if (there >= 1e-3 && w.food_kind.a[to] != w.food_kind.a[from]) continue;
                w.food.a[to] = there + f;
                w.food_kind.a[to] = w.food_kind.a[from];
                w.food.a[from] = 0;
                w.elastic.slide(from, to, di, dj);
                grains++;
            }
    }
}

// Sostanze sciolte: ogni cella passa a quelle a valle una parte di quel che ha
void Currents::carry(Field &f, double ticks) const {
    if (C::CURRENTS == 0) return;
    const int n = I(C::ENV_CELL / C::CURRENT_CELL);
    const double k = C::CURRENT_CHEMISTRY * ticks / C::ENV_CELL;
    Field out = f;
    for (int i = 0; i < f.w; i++)
        for (int j = 0; j < f.h; j++) {
            const double here = f(i, j);
            if (here <= 0) continue;
            const Point s = at((i + 0.5) * n * C::CURRENT_CELL, (j + 0.5) * n * C::CURRENT_CELL);
            const double fx = std::min(0.4, std::fabs(s.x) * k) * here, fy = std::min(0.4, std::fabs(s.y) * k) * here;
            const int i2 = i + (s.x > 0 ? 1 : -1), j2 = j + (s.y > 0 ? 1 : -1);
            if (i2 >= 0 && i2 < f.w) {
                out(i, j) -= fx;
                out(i2, j) += fx;
            }
            if (j2 >= 0 && j2 < f.h) {
                out(i, j) -= fy;
                out(i, j2) += fy;
            }
        }
    f = std::move(out);
}

void Currents::step() {
    if (C::CURRENTS == 0) return;
    if (w.tick % EVERY == 0) flow();
    drag();
    wakes();
    if (C::CURRENT_FOOD > 0 && w.tick % I(C::FOOD_UPDATE_EVERY) == 0) carry_food();
}
