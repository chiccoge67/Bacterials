#include "elastic.h"

#include "parallel.h"

#include "world.h"

static const double CRUMB = 1e-3;                  // meno cibo di così: il granulo non c'è più
static const float STILL = 0.1f;                  // sotto questi pixel (e pixel per tick) si ferma

void ElasticFood::reset() {
    shift = Grid<Shift>(w.gw, w.gh, {0, 0});
    where = Grid<int>(w.gw, w.gh, -1);
    moving.clear();
    gliding.clear();
}

void ElasticFood::rebuild() {
    where.fill(-1);
    for (size_t k = 0; k < moving.size(); k++) where.a[moving[k].cell] = static_cast<int>(k);
}

int ElasticFood::cell_under(double x, double y) const {
    const int i = w.cell_i(x), j = w.cell_j(y), here = i * w.gh + j;
    const Shift own = shift.a[here];
    if ((own.x == 0 && own.y == 0) || w.food.a[here] <= CRUMB) return here;
    int best = here;
    double best_d = 1e18;
    for (int a = std::max(i - 1, 0); a <= std::min(i + 1, w.gw - 1); a++)
        for (int b = std::max(j - 1, 0); b <= std::min(j + 1, w.gh - 1); b++) {
            if (w.food(a, b) <= CRUMB) continue;
            const Shift s = shift(a, b);
            const double dx = (a + 0.5) * C::FOOD_CELL + s.x - x, dy = (b + 0.5) * C::FOOD_CELL + s.y - y;
            if (dx * dx + dy * dy < best_d) {
                best_d = dx * dx + dy * dy;
                best = a * w.gh + b;
            }
        }
    return best;
}

int ElasticFood::wake(int cell) {
    int &k = where.a[cell];
    if (k < 0) {
        k = static_cast<int>(moving.size());
        moving.push_back({cell, 0, 0, 0, 0, shift.a[cell].x, shift.a[cell].y});
    }
    return k;
}

// Il granulo è arrivato in un'altra cella: si vede partire da dov'era e scivolare al posto nuovo
void ElasticFood::slide(int from, int to, int di, int dj) {
    const float max = static_cast<float>(clamp(C::FOOD_SHIFT_MAX, 0, C::FOOD_CELL));
    const Shift old = shift.a[from];
    shift.a[from] = {0, 0};
    if (where.a[from] >= 0) {                      // il posto vecchio è vuoto
        Grain &g = moving[where.a[from]];
        g.x = g.y = g.vx = g.vy = g.hx = g.hy = 0;
    }
    if (C::FOOD_PUSH <= 0 || where.a[to] >= 0) return;
    shift.a[to] = {static_cast<float>(clamp(old.x - di * C::FOOD_CELL, -max, max)),
                   static_cast<float>(clamp(old.y - dj * C::FOOD_CELL, -max, max))};
    gliding.push_back(to);
}

// Un corpo di raggio r in movimento spinge via i granuli che tocca
void ElasticFood::push(double x, double y, double r, double vx, double vy) {
    const double speed = std::hypot(vx, vy);
    if (speed < C::REST_SPEED) return;             // chi è fermo mangia, non spinge
    const double ux = vx / speed, uy = vy / speed, half = C::FOOD_CELL / 2, reach = r + half + C::FOOD_SHIFT_MAX;
    const int i0 = w.cell_i(x - reach), i1 = w.cell_i(x + reach), j0 = w.cell_j(y - reach), j1 = w.cell_j(y + reach);
    for (int i = i0; i <= i1; i++)
        for (int j = j0; j <= j1; j++) {
            const double f = w.food(i, j);
            if (f <= CRUMB) continue;
            const Shift s = shift(i, j);
            double dx = (i + 0.5) * C::FOOD_CELL + s.x - x, dy = (j + 0.5) * C::FOOD_CELL + s.y - y;
            const double d2 = dx * dx + dy * dy;
            if (d2 >= (r + half) * (r + half)) continue;
            const double touch = r + half * std::sqrt(std::min(1.0, f / C::FOOD_MAX)), d = std::sqrt(d2);
            if (d >= touch) continue;
            // la spinta è soprattutto di lato, per aprire la strada
            const double ahead = dx * ux + dy * uy, side = ux * dy - uy * dx;
            const double along = ahead * (1 - C::FOOD_PUSH_SIDE);
            const double across = std::fabs(side) > 1e-6 ? side : 1e-6;
            const double n = std::hypot(along, across), k = C::FOOD_PUSH * (touch - d) / n;
            Grain &g = moving[wake(i * w.gh + j)];
            g.vx += static_cast<float>(k * (along * ux - across * uy));
            g.vy += static_cast<float>(k * (along * uy + across * ux));
        }
}

void ElasticFood::step() {
    if (C::FOOD_PUSH > 0) {
        for (const auto &b : w.bacteria)
            if (b->alive) push(b->x, b->y, b->radius, b->vx, b->vy);
        for (const Protozoan &p : w.protozoa.list)
            if (p.alive) push(p.x, p.y, p.radius(), p.vx, p.vy);
    }
    // chi scivola con la corrente arriva piano al posto nuovo, senza urtare nessuno
    for (size_t k = 0; k < gliding.size();) {
        Shift &s = shift.a[gliding[k]];
        s = {s.x * 0.9f, s.y * 0.9f};
        const bool eaten = w.food.a[gliding[k]] <= CRUMB;
        if (eaten || s.x * s.x + s.y * s.y < 0.25f) s = {0, 0};
        if ((s.x == 0 && s.y == 0) || where.a[gliding[k]] >= 0) {
            gliding[k] = gliding.back();
            gliding.pop_back();
        } else k++;
    }
    if (moving.empty()) return;
    // in ordine di cella i granuli vicini sono vicini anche in memoria: è più veloce
    if (w.tick % 16 == 0) {
        std::sort(moving.begin(), moving.end(), [](const Grain &a, const Grain &b) { return a.cell < b.cell; });
        for (size_t k = 0; k < moving.size(); k++) where.a[moving[k].cell] = static_cast<int>(k);
    }

    // l'onda arriva ai vicini: chi è spostato abbastanza sveglia quelli intorno
    const int h = w.gh, last = w.food.size();
    static constexpr float DIAGONAL = 0.70710678f;
    // le 8 celle vicine, con la loro direzione
    auto around = [&](int c, auto &&f) {
        const bool up = c % h != 0, down = c % h != h - 1;
        for (int side = -1; side <= 1; side++) {
            const int n = c + side * h;
            if (n < 0 || n >= last) continue;
            const float x = side ? DIAGONAL * side : 0;
            if (side) f(n, side, 0);
            if (up) f(n - 1, x, side ? -DIAGONAL : -1);
            if (down) f(n + 1, x, side ? DIAGONAL : 1);
        }
    };
    // (oltre questi valori le molle diventerebbero instabili)
    const auto f32 = [](double v, double lo, double hi) { return static_cast<float>(clamp(v, lo, hi)); };
    const float spring = f32(C::FOOD_SPRING, 0.002, 0.5), wave = f32(C::FOOD_WAVE, 0, 0.3);
    const float slip = 1 - f32(C::FOOD_DAMPING, 0.005, 1), max = f32(C::FOOD_SHIFT_MAX, 0, C::FOOD_CELL);
    const float settle = f32(C::FOOD_SETTLE, 0, 1), settle_max = f32(C::FOOD_SETTLE_MAX, 0, C::FOOD_CELL / 2);
    const float felt = f32(C::FOOD_WAVE_MIN, STILL, C::FOOD_CELL);
    if (wave > 0)
        for (size_t k = 0, n = moving.size(); k < n; k++) {
            const Grain g = moving[k];
            if (g.x * g.x + g.y * g.y < felt * felt) continue;
            around(g.cell, [&](int c, float, float) {
                if (where.a[c] < 0 && w.food.a[c] > CRUMB) wake(c);
            });
        }

    // forze: la molla verso il proprio posto, gli urti con i vicini, l'attrito
    const size_t n = moving.size();
    parallel(n, 2048, [&](size_t from, size_t to) {
    for (size_t m = from; m < to; m++) {
        Grain &g = moving[m];
        float fx = -spring * g.x, fy = -spring * g.y;
        around(g.cell, [&](int c, float dx, float dy) {
            const int k = where.a[c];
            const float nx = k < 0 ? 0 : moving[k].x, ny = k < 0 ? 0 : moving[k].y;
            const float closer = (g.x - nx) * dx + (g.y - ny) * dy;       // quanto si sono avvicinati
            if (closer <= 0) return;                                       // si allontanano: nessun urto
            if (k < 0 && w.food.a[c] <= CRUMB) return;                     // cella vuota
            fx -= wave * closer * dx;
            fy -= wave * closer * dy;
        });
        g.vx = (g.vx + fx) * slip;
        g.vy = (g.vy + fy) * slip;
    }
    });

    parallel(n, 2048, [&](size_t from, size_t to) {
    for (size_t m = from; m < to; m++) {
        Grain &g = moving[m];
        g.x += g.vx;
        g.y += g.vy;
        // torna QUASI al suo posto: il posto segue un poco lo spostamento
        const float hx = g.hx, hy = g.hy;
        g.hx += settle * g.x;
        g.hy += settle * g.y;
        const float home2 = g.hx * g.hx + g.hy * g.hy;
        if (home2 > settle_max * settle_max) {
            const float back = settle_max / std::sqrt(home2);
            g.hx *= back;
            g.hy *= back;
        }
        g.x -= g.hx - hx;
        g.y -= g.hy - hy;
        float sx = g.hx + g.x, sy = g.hy + g.y;
        const float d2 = sx * sx + sy * sy;
        if (d2 > max * max) {                      // fine corsa
            const float back = max / std::sqrt(d2);
            sx *= back;
            sy *= back;
            g.x = sx - g.hx;
            g.y = sy - g.hy;
            g.vx *= 0.5f;
            g.vy *= 0.5f;
        }
        shift.a[g.cell] = {sx, sy};
    }
    });

    // chi si è fermato o è stato mangiato esce dall'elenco
    for (size_t k = 0; k < moving.size();) {
        const Grain &g = moving[k];
        const bool eaten = w.food.a[g.cell] <= CRUMB;
        const bool still = g.x * g.x + g.y * g.y < STILL * STILL && g.vx * g.vx + g.vy * g.vy < STILL * STILL;
        if (!eaten && !still) {
            k++;
            continue;
        }
        // mangiato: il posto resta vuoto; fermo: si riaddormenta dov'è arrivato
        shift.a[g.cell] = eaten ? Shift{0, 0} : Shift{g.hx, g.hy};
        where.a[g.cell] = -1;
        if (k + 1 < moving.size()) {
            moving[k] = moving.back();
            where.a[moving[k].cell] = static_cast<int>(k);
        }
        moving.pop_back();
    }
}
