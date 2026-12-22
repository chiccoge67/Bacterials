#include "terrain.h"

#include "world.h"

const char *ground_name(int g) {
    static const char *names[N_GROUNDS] = {"", "nel fango", "nel gel", "", "in un cunicolo"};
    return names[clampi(g, 0, N_GROUNDS - 1)];
}

void Terrain::clear() {
    kind = Mask(w.gw, w.gh);
    patches.clear();
    any = false;
}

int Terrain::at(double x, double y) const { return any ? kind(w.cell_i(x), w.cell_j(y)) : static_cast<int>(G_PLAIN); }

void Terrain::wipe(int cell) { kind.a[cell] = G_PLAIN; }

double Terrain::speed(const Bacterium &b, int ground) const {
    const double k = ground == G_MUD ? C::MUD_SPEED : ground == G_GEL ? C::GEL_SPEED : 1.0;
    return 1.0 - (1.0 - k) * (1.0 - C::SPIRAL_GRIP * b.spiral());
}

bool Terrain::fits(const Bacterium &b, double x, double y) const {
    return at(x, y) != G_CAVE || b.radius * (b.predator() ? C::CAVE_HUNTER_BULK : 1.0) < C::CAVE_MAX_RADIUS;
}

bool Terrain::free_spot(double x, double y, double r, bool rock) const {
    if (x < r || y < r || x > C::WORLD_W - r || y > C::WORLD_H - r) return false;
    for (const Point &h : w.homes)
        if (std::hypot(h.x - x, h.y - y) < r + 350) return false;
    if (rock) {
        for (const Pond &p : w.ponds)
            if (std::hypot(p.x - x, p.y - y) < r + p.r + C::WATER_SHORE) return false;
        for (const Oasis &o : w.oases)             // appena dentro il bordo delle oasi, mai in mezzo
            if (std::hypot(o.x - x, o.y - y) < o.r * 0.7 + r * 0.5) return false;
    }
    for (const Patch &p : patches)
        if (std::hypot(p.x - x, p.y - y) < (p.r + r) * 1.1) return false;
    return true;
}

// Una macchia dal contorno irregolare
void Terrain::blob(double x, double y, double r, Ground g) {
    const double p1 = uniform(0, TAU), p2 = uniform(0, TAU), n = C::FOOD_CELL, reach = r * 1.4;
    for (int i = w.cell_i(x - reach); i <= w.cell_i(x + reach); i++)
        for (int j = w.cell_j(y - reach); j <= w.cell_j(y + reach); j++) {
            const double dx = (i + 0.5) * n - x, dy = (j + 0.5) * n - y, a = std::atan2(dy, dx);
            const double edge = r * (1 + 0.22 * std::sin(3 * a + p1) + 0.12 * std::sin(5 * a + p2));
            if (dx * dx + dy * dy > edge * edge || (w.has_rivers && w.river(i, j))) continue;
            kind(i, j) = g;
        }
    patches.push_back({x, y, reach, g});
}

// CUNICOLI: tre gallerie tortuose dal bordo a una camera in mezzo alla roccia
void Terrain::tunnels(double x, double y, double r) {
    const double n = C::FOOD_CELL;
    auto dig = [&](double px, double py, double wide) {
        for (int i = w.cell_i(px - wide); i <= w.cell_i(px + wide); i++)
            for (int j = w.cell_j(py - wide); j <= w.cell_j(py + wide); j++)
                if (std::hypot((i + 0.5) * n - px, (j + 0.5) * n - py) <= wide && kind(i, j) == G_ROCK) kind(i, j) = G_CAVE;
    };
    dig(x, y, r * 0.3);
    const double from = uniform(0, TAU);
    for (int k = 0; k < 3; k++) {
        const double a = from + k * TAU / 3, bend = uniform(-0.9, 0.9);
        for (double d = 0; d < r * 1.4; d += n / 2) {
            const double b = a + bend * std::sin(d / r * 2.5);
            dig(x + std::cos(b) * d, y + std::sin(b) * d, n * 0.95);
        }
    }
}

void Terrain::generate() {
    clear();
    if (C::TERRAIN == 0) return;
    auto place = [&](const Point &zone, double lo, double hi, Ground g) {
        for (int tries = 0; tries < 60; tries++) {
            const double r = uniform(lo, hi), a = uniform(0, TAU);
            double x = 0, y = 0;
            if (g == G_ROCK) {                     // sul bordo di un'oasi della zona
                const Oasis &o = choice(w.oases);
                if (std::hypot(o.x - zone.x, o.y - zone.y) > C::CLUSTER_RADIUS * 1.2) continue;
                const double d = o.r * uniform(0.75, 1.0) + r * 0.6;
                x = o.x + std::cos(a) * d;
                y = o.y + std::sin(a) * d;
            } else {
                const double d = C::CLUSTER_RADIUS * std::sqrt(rnd());
                x = zone.x + std::cos(a) * d;
                y = zone.y + std::sin(a) * d;
            }
            if (!free_spot(x, y, r, g == G_ROCK)) continue;
            blob(x, y, r, g);
            if (g == G_ROCK) tunnels(x, y, r);
            return;
        }
    };
    for (const Point &zone : w.clusters) {
        for (int k = 0; k < C::TERRAIN_ROCKS; k++) place(zone, C::ROCK_RADIUS[0], C::ROCK_RADIUS[1], G_ROCK);
        // il fango sta volentieri intorno all'acqua
        int wet = I(C::TERRAIN_MUD / 2);
        for (const Pond &p : w.ponds)
            if (wet > 0 && std::hypot(p.x - zone.x, p.y - zone.y) < C::CLUSTER_RADIUS * 1.5 &&
                free_spot(p.x, p.y, p.r + 90, false)) {
                blob(p.x, p.y, p.r + 90, G_MUD);
                wet--;
            }
        for (int k = I(C::TERRAIN_MUD / 2); k < C::TERRAIN_MUD; k++) place(zone, C::MUD_RADIUS[0], C::MUD_RADIUS[1], G_MUD);
        for (int k = 0; k < C::TERRAIN_GEL; k++) place(zone, C::GEL_RADIUS[0], C::GEL_RADIUS[1], G_GEL);
    }
    any = !patches.empty();
    for (int c = 0; c < kind.size(); c++) {
        if (kind.a[c] == G_ROCK) {
            w.walls.a[c] = 1;
            w.food.a[c] = 0;
        } else if (kind.a[c] == G_CAVE) w.food.a[c] = std::max(w.food.a[c], C::CAVE_FOOD);
    }
    w.has_walls = w.walls.any();
}
