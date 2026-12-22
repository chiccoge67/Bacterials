#include "world.h"

#include "parallel.h"

#include <limits>

static const double HASH_CELL = 50;    // lato delle celle per la ricerca dei vicini

// una cella contiene questa quantità di "unità 10×10" di nutriente
static double food_area() { return (C::FOOD_CELL / 10.0) * (C::FOOD_CELL / 10.0); }

const char *event_name(Event e) {
    static const char *names[] = {"", "siccità", "glaciazione", "inondazione", "pioggia di antibiotici",
                                  "pioggia", "ondata di calore", "fioritura", "metalli pesanti"};
    return names[static_cast<int>(e)];
}

// --- NASCITA DEL MONDO -----------------------------------------------------------

World::World() {
    gw = I(C::WORLD_W / C::FOOD_CELL);
    gh = I(C::WORLD_H / C::FOOD_CELL);
    sw = I(C::WORLD_W / C::SCENT_CELL);
    sh = I(C::WORLD_H / C::SCENT_CELL);
    smell_w = I(C::WORLD_W / C::FOOD_SMELL_CELL);
    smell_h = I(C::WORLD_H / C::FOOD_SMELL_CELL);
    reset();
}

void World::reset() {
    // Il campo è deserto, tranne le oasi
    tick = 0;
    food = Field(gw, gh);
    food_kind = Grid<signed char>(gw, gh);
    elastic.reset();
    oases.clear();
    oases_dried = 0;
    // ZONE di oasi: la prima al centro, dove nasce la colonia
    clusters = {{C::WORLD_W / 2, C::WORLD_H / 2}};
    const double m = C::CLUSTER_RADIUS * 0.8;
    for (int n = 0; n < 2000 && clusters.size() < C::OASIS_CLUSTERS; n++) {
        double x = uniform(m, C::WORLD_W - m), y = uniform(m, C::WORLD_H - m);
        bool far = true;
        for (const Point &c : clusters) far &= std::hypot(x - c.x, y - c.y) > 1.6 * C::CLUSTER_RADIUS;
        if (far) clusters.push_back({x, y});
    }
    // la prima oasi è al centro della prima zona (di zuccheri: i fondatori non
    // hanno ancora gli enzimi)
    new_oasis(C::WORLD_W / 2, C::WORLD_H / 2, C::OASIS_RADIUS[1], 1.0, 0);
    // COLONIE: COLONY_PER_CLUSTER colonie per zona, ognuna con la sua oasi di
    // zuccheri, intorno al centro (dove c'è un'oasi contesa): così le colonie
    // della stessa zona si incontrano
    homes.clear();
    const int P = I(C::COLONY_PER_CLUSTER);
    double a0 = 0;
    for (int k = 0; k < C::COLONIES_START; k++) {
        const Point c = clusters[(k / P) % clusters.size()];
        if (k % P == 0) a0 = uniform(0, TAU);
        double ang = a0 + C::COLONY_HOME_ANGLES[k % P] * PI / 180;
        double x = clamp(c.x + std::cos(ang) * C::COLONY_HOME_DIST, 600, C::WORLD_W - 600);
        double y = clamp(c.y + std::sin(ang) * C::COLONY_HOME_DIST, 600, C::WORLD_H - 600);
        new_oasis(x, y, C::OASIS_RADIUS[1], 1.0, 0);
        homes.push_back({x, y});
    }
    const size_t home_oases = oases.size();
    for (size_t k = 0; oases.size() < C::OASIS_COUNT; k++) {
        double fill = uniform(C::OASIS_START_FILL[0], C::OASIS_START_FILL[1]);
        double r = uniform(C::OASIS_RADIUS[0], C::OASIS_RADIUS[1]);
        new_oasis_in(clusters[k % clusters.size()], r, fill);
    }
    // POZZE D'ACQUA, al bordo di alcune oasi di ogni zona
    ponds.clear();
    for (const Point &c : clusters) {
        std::vector<int> near, homes_here;
        for (size_t k = 0; k < oases.size(); k++)
            if (std::hypot(oases[k].x - c.x, oases[k].y - c.y) < C::CLUSTER_RADIUS * 1.2) {
                near.push_back(static_cast<int>(k));
                if (k < home_oases) homes_here.push_back(static_cast<int>(k));
            }
        for (int n = 0; n < C::PONDS_PER_CLUSTER; n++) {
            // le prime pozze sono accanto alle oasi dove nascono le colonie
            const Oasis &o = oases[n < static_cast<int>(homes_here.size()) ? homes_here[n] : choice(near)];
            double pr = uniform(C::POND_RADIUS[0], C::POND_RADIUS[1]);
            double a = uniform(0, TAU), d = o.r + pr * 0.4;
            ponds.push_back({clamp(o.x + std::cos(a) * d, pr, C::WORLD_W - pr),
                             clamp(o.y + std::sin(a) * d, pr, C::WORLD_H - pr), pr});
        }
    }
    update_food_smell();
    food_dirty = true;

    bacteria.clear();
    corpses.clear();
    carnivores.clear();
    graveyard.clear();
    colonies.reset();
    protozoa.reset();
    // le specialità più rare (cacciatrici di protozoi, nuotatrici) ci sono sempre
    std::vector<int> always, specs;
    int swimmer = -1;
    for (size_t k = 0; k < SPECIALTIES.size(); k++) {
        if (SPECIALTIES[k].gene == G_swim) swimmer = static_cast<int>(k);
        if (!SPECIALTIES[k].always) specs.push_back(static_cast<int>(k));
    }
    for (Gene g : {G_hunter, G_swim, G_bacteriocin})
        for (size_t k = 0; k < SPECIALTIES.size(); k++)
            if (SPECIALTIES[k].always && SPECIALTIES[k].gene == g) always.push_back(static_cast<int>(k));
    shuffle(specs);
    specs.insert(specs.begin(), always.begin(), always.end());
    specs.resize(std::min(specs.size(), std::max<size_t>(homes.size(), 1)));
    shuffle(specs);
    auto sw_pos = std::find(specs.begin(), specs.end(), swimmer);
    if (sw_pos != specs.end()) {           // la colonia nuotatrice nasce sulla riva del primo fiume
        specs.erase(sw_pos);
        specs.insert(specs.begin(), swimmer);
    }
    const int ncol = static_cast<int>(homes.size());
    const int per = I(ncol > 1 ? C::COLONY_FOUNDERS : C::START_BACTERIA);
    for (int k = 0; k < ncol; k++) {
        const double hue = (k + 0.5) / ncol + uniform(-0.05, 0.05);
        const Specialty &spec = SPECIALTIES[specs[k % specs.size()]];
        Colony &col = colonies.found(pymod(hue, 1.0), spec.name);
        for (int n = 0; n < per; n++) {
            double a = uniform(0, TAU), d = uniform(0, 120);
            auto b = std::make_shared<Bacterium>(homes[k].x + std::cos(a) * d, homes[k].y + std::sin(a) * d);
            auto &g = b->genome->genes;
            g[G_hue] = pymod(hue + gauss(0, 0.01), 1.0);
            const GeneInfo &gi = GENES[spec.gene];
            g[spec.gene] = std::min(gi.hi, g[spec.gene] + C::SPECIALTY_BOOST * (gi.hi - gi.lo));
            b->colony = col.id;
            bacteria.push_back(b);
        }
        col.total = per;
    }
    // STRUMENTI: muri, eventi, storico
    walls = Mask(gw, gh);
    make_rivers();
    has_walls = regions = walls_dirty = false;
    walls_version++;
    terrain.generate();
    found_shapes();
    ponds_base = ponds;
    event = Event::None;
    event_ticks = 0;
    event_start = 0;
    regrow_mult = water_mult = regrow_season = 1.0;
    history.clear();
    history_full.clear();
    event_log.clear();
    sound_events = {};
    // AMBIENTE (campi chimici, temperatura, pH) e ALBERO DELLE SPECIE
    env.reset();
    bio.reset();
    tree.list.clear();
    for (const Colony &col : colonies.list) {      // una specie per colonia fondatrice
        int sid = 0, members = 0;
        for (auto &b : bacteria)
            if (b->colony == col.id) {
                if (!sid) sid = tree.new_species(*b, 0, 0);
                b->species = sid;
                members++;
            }
        if (Species *s = tree.find(sid)) {
            s->total = members;
            s->colony = col.id;
        }
    }
    deaths = {};
    for (const char *k : {"fame", "vecchiaia", "predato", "sete"}) deaths.add(k, 0);
    births = corpses_eaten = cannibalized = fights = yields = unmasked = feigns = traps = walls_built = farms_sown =
        trades = river_crossings = teachings = false_alarms = imitations = predators_born = 0;
    omni_next = I(C::OMNI_FIRST);
    kin_shared = 0;
    oasis_info.clear();
    arena = false;
    built.clear();
    farms.clear();
    iq = -1;
    iq_food = 0;
    has_iq_base = has_iq_mark = false;
    prey_scent = danger_scent = cannibal_scent = Field(sw, sh);
    natura.reset();
    currents.reset();
    symbiosis.reset();
    multicell.reset();
    missions.clear();
}

// FORMA: ogni colonia fondatrice nasce con la sua forma del corpo; poi evolve
void World::found_shapes() {
    if (C::SHAPES == 0) return;
    static constexpr double START[5][3] = {{0.5, 0.1, 1}, {0.08, 0.05, 1}, {0.5, 0.9, 1}, {0.92, 0.1, 1}, {0.55, 0.1, 4}};
    for (auto &b : bacteria) {
        const double *s = START[b->colony % 5];
        auto &t = b->genome->traits;
        t[T_elong] = clamp(s[0] + gauss(0, 0.04), 0, 1);
        t[T_curl] = clamp(s[1] + gauss(0, 0.04), 0, 1);
        t[T_flagella] = clamp(s[2] + gauss(0, 0.3), 0, 6);
    }
}

// --- CIBO -------------------------------------------------------------------------

// Cibo "percepito" da b: quantità × quanto b gradisce quel tipo
double World::taste_at(const Bacterium &b, double x, double y) const {
    const int c = elastic.cell_under(x, y);
    const double f = food.a[c];
    return f != 0 ? f * b.pref[food_kind.a[c]] : 0.0;
}

double World::eat(double x, double y, double amount) {
    double &f = food.a[elastic.cell_under(x, y)];
    double taken = std::min(amount, f * food_area());
    f -= taken / food_area();
    return taken;
}

void World::add_food(double x, double y, double amount, double radius) {
    const int ci = cell_i(x), cj = cell_j(y), r = I(radius);
    for (int i = std::max(ci - r, 0); i < std::min(ci + r + 1, gw); i++)
        for (int j = std::max(cj - r, 0); j < std::min(cj + r + 1, gh); j++) {
            double d = std::sqrt((i - ci) * (i - ci) + (j - cj) * (j - cj));
            double add = d <= r ? amount * clamp(1 - d / (r + 1), 0, 1) : 0.0;
            food(i, j) = clamp(food(i, j) + add, 0, C::FOOD_MAX);
        }
    food_dirty = true;
}

// --- ODORI: prede e predatori --------------------------------------------------------

void World::update_scents() {
    Field prey(sw, sh), danger(sw, sh), cann(sw, sh);
    for (auto &b : bacteria) {
        const int i = clampi(floordiv(b->x, C::SCENT_CELL), 0, sw - 1);
        const int j = clampi(floordiv(b->y, C::SCENT_CELL), 0, sh - 1);
        const double a = b->radius * b->radius;
        (b->predator() ? danger : prey)(i, j) += a;
        if (b->cannibal()) cann(i, j) += a;
    }
    // l'odore si spande nelle celle vicine (il campo dell'odore è "a ciambella");
    // le righe dove non c'è nessuno vengono saltate
    auto spread = [&](Field &g, Field &out) {
        std::vector<char> full(sw), wide(sw);
        for (int i = 0; i < sw; i++) full[i] = std::any_of(&g(i, 0), &g(i, 0) + sh, [](double v) { return v != 0; });
        Field t(sw, sh);
        for (int n = 0; n < 2; n++) {
            for (int i = 0; i < sw; i++) {
                const int above = i ? i - 1 : sw - 1, below = i < sw - 1 ? i + 1 : 0;
                double *to = &t(i, 0);
                wide[i] = full[above] || full[i] || full[below];
                if (!wide[i]) {
                    std::fill(to, to + sh, 0.0);
                    continue;
                }
                const double *up = &g(above, 0), *mid = &g(i, 0), *down = &g(below, 0);
                to[0] = (2 * mid[0] + up[0] + down[0] + mid[sh - 1] + mid[1]) / 6.0;
                for (int j = 1; j < sh - 1; j++) to[j] = (2 * mid[j] + up[j] + down[j] + mid[j - 1] + mid[j + 1]) / 6.0;
                to[sh - 1] = (2 * mid[sh - 1] + up[sh - 1] + down[sh - 1] + mid[sh - 2] + mid[0]) / 6.0;
            }
            std::swap(g, t);
            std::swap(full, wide);
        }
        for (double &v : g.a) v = std::min(v / 8.0, 1.0);
        out = std::move(g);
    };
    spread(prey, prey_scent);
    spread(danger, danger_scent);
    spread(cann, cannibal_scent);
}

// --- OASI ------------------------------------------------------------------------------

void World::update_fill(Oasis &o) const {
    double s = 0;
    for (int i = o.i0; i < o.i1; i++)
        for (int j = o.j0; j < o.j1; j++) s += std::min(food(i, j), o.profile(i - o.i0, j - o.j0));
    o.fill = s / o.capacity;
}

// Aggiunge `units` di cibo (unità 10×10), dove c'è più spazio libero
void World::grow(Oasis &o, double units) {
    double total = 0;
    for (int i = o.i0; i < o.i1; i++)
        for (int j = o.j0; j < o.j1; j++) total += std::max(o.profile(i - o.i0, j - o.j0) - food(i, j), 0.0);
    if (total <= 0) return;
    const double add = std::min(1.0, units / food_area() / total);
    for (int i = o.i0; i < o.i1; i++)
        for (int j = o.j0; j < o.j1; j++) food(i, j) += std::max(o.profile(i - o.i0, j - o.j0) - food(i, j), 0.0) * add;
}

void World::new_oasis(double x, double y, double r, double fill, int kind) {
    Oasis o;
    o.x = x;
    o.y = y;
    o.r = r;
    if (kind < 0) {                        // tipo a caso, secondo FOOD_KIND_SHARE
        double total = 0, sum = 0;
        for (double s : C::FOOD_KIND_SHARE) total += s;
        const double u = rnd() * total;
        kind = 0;
        while (kind < 2 && u >= (sum += C::FOOD_KIND_SHARE[kind])) kind++;
    }
    o.kind = kind;
    const double n = C::FOOD_CELL;
    o.i0 = std::max(floordiv(x - r, n), 0);
    o.j0 = std::max(floordiv(y - r, n), 0);
    o.i1 = std::min(floordiv(x + r, n) + 1, gw);
    o.j1 = std::min(floordiv(y + r, n) + 1, gh);
    o.profile = Field(std::max(o.i1 - o.i0, 0), std::max(o.j1 - o.j0, 0));
    for (int i = o.i0; i < o.i1; i++)
        for (int j = o.j0; j < o.j1; j++) {
            double dx = (i + 0.5) * n - x, dy = (j + 0.5) * n - y;
            double d = std::sqrt(dx * dx + dy * dy) / r;
            double p = std::sqrt(clamp(1 - d * d, 0, 1)) * C::FOOD_MAX;
            o.profile(i - o.i0, j - o.j0) = p;
            o.capacity += p;
            if (p > 0) food_kind(i, j) = static_cast<signed char>(kind);
            if (fill > 0) food(i, j) = std::max(food(i, j), p * fill);
        }
    o.mature = fill >= C::OASIS_MATURE;
    update_fill(o);
    oases.push_back(std::move(o));
}

// Crea un'oasi di raggio r dentro una ZONA. Con `near` (un'oasi seccata) nasce ad
// almeno OASIS_JUMP[0] pixel da quel punto: un'area diversa della stessa zona.
void World::new_oasis_in(Point cluster, double r, double fill, const Point *near) {
    double x = cluster.x, y = cluster.y;
    for (int tries = 0; tries < 400; tries++) {
        double a = uniform(0, TAU), d = C::CLUSTER_RADIUS * std::sqrt(rnd());
        x = clamp(cluster.x + std::cos(a) * d, r, C::WORLD_W - r);
        y = clamp(cluster.y + std::sin(a) * d, r, C::WORLD_H - r);
        if (near && std::hypot(x - near->x, y - near->y) < C::OASIS_JUMP[0] && tries < 300) continue;
        const double spacing = tries < 300 ? C::OASIS_SPACING : 0.3;
        bool free = true;
        for (const Oasis &o : oases) free = free && std::hypot(x - o.x, y - o.y) > spacing * (r + o.r);
        if (free) break;
    }
    new_oasis(x, y, r, fill);
}

// Il cibo ricresce in UN'ALTRA oasi: quella con meno batteri (a parità, la più
// vuota). Le oasi mature svuotate si seccano e rinascono altrove.
void World::regrow() {
    for (Oasis &o : oases) o.bacteria = o.carn = 0;
    for (auto &b : bacteria)
        for (Oasis &o : oases) {
            double dx = b->x - o.x, dy = b->y - o.y;
            if (dx * dx + dy * dy < o.r * o.r) {
                o.bacteria++;
                o.carn += b->predator();
            }
        }
    std::vector<Point> dried;
    for (Oasis &o : oases) {
        update_fill(o);
        if (o.fill >= C::OASIS_MATURE) o.mature = true;
    }
    // oasi esaurite: si seccano (diventano deserto) e ne nasce una lontano
    for (const Oasis &o : oases)
        if (o.mature && o.fill < C::OASIS_DEPLETED) dried.push_back({o.x, o.y});
    for (const Point &p : dried) {
        oases.erase(std::find_if(oases.begin(), oases.end(), [&](const Oasis &o) { return o.x == p.x && o.y == p.y; }));
        oases_dried++;
        double r = uniform(C::OASIS_RADIUS[0], C::OASIS_RADIUS[1]);
        const Point *zone = &clusters[0];
        for (const Point &c : clusters)
            if (std::hypot(c.x - p.x, c.y - p.y) < std::hypot(zone->x - p.x, zone->y - p.y)) zone = &c;
        new_oasis_in(*zone, r, 0.0, &p);
    }
    // PIANIFICARE IL VIAGGIO: riassunto delle oasi per chi deve scegliere
    oasis_info.clear();
    for (const Oasis &o : oases) {
        double pd2 = 1e18;
        nearest_pond_index(o.x, o.y, &pd2);
        oasis_info.push_back({o.x, o.y, o.fill * o.capacity, double(o.carn), double(o.bacteria - o.carn), o.kind,
                              std::sqrt(pd2) < C::PLAN_POND_NEAR});
    }
    // ricrescita: tutta nell'oasi meno frequentata e più vuota
    Oasis *target = &oases[0];
    for (Oasis &o : oases)
        if (o.bacteria < target->bacteria || (o.bacteria == target->bacteria && o.fill < target->fill)) target = &o;
    const double units = C::FOOD_REGROW_TOTAL * C::FOOD_UPDATE_EVERY * regrow_mult * regrow_season;
    grow(*target, units);
    if (huge() && C::BIG_FOOD > 1) {
        // COLONIE ENORMI: il cibo in più ricresce dove si vive, in proporzione agli abitanti
        double living = 0;
        for (const Oasis &o : oases) living += o.bacteria;
        if (living > 0)
            for (Oasis &o : oases)
                if (o.bacteria) grow(o, units * (C::BIG_FOOD - 1) * o.bacteria / living);
    }
    if (has_walls)
        for (int c = 0; c < food.size(); c++)
            if (walls.a[c]) food.a[c] = 0.0;       // sui muri non cresce niente
    food_dirty = true;
    if (tick % I(C::FOOD_UPDATE_EVERY * 4) == 0) update_food_smell();
}

// Profumo delle oasi: per ogni zona del campo, la direzione in cui c'è più cibo
// (somma delle oasi pesate per cibo / distanza²). Serve a chi è nel deserto.
void World::update_food_smell() {
    smell_dx = smell_dy = Field(smell_w, smell_h);
    for (int i = 0; i < smell_w; i++)
        for (int j = 0; j < smell_h; j++) {
            const double cx = (i + 0.5) * C::FOOD_SMELL_CELL, cy = (j + 0.5) * C::FOOD_SMELL_CELL;
            double gx = 0, gy = 0;
            for (const Oasis &o : oases) {
                double dx = o.x - cx, dy = o.y - cy, d = std::sqrt(dx * dx + dy * dy) + 1e-6;
                double far = std::max(d, C::FOOD_SMELL_RANGE), k = o.fill * o.capacity / (far * far);
                gx += k * dx / d;
                gy += k * dy / d;
            }
            double norm = std::sqrt(gx * gx + gy * gy) + 1e-9;
            smell_dx(i, j) = gx / norm;
            smell_dy(i, j) = gy / norm;
        }
}

Point World::smell_dir(double x, double y) const {
    const int i = clampi(floordiv(x, C::FOOD_SMELL_CELL), 0, smell_w - 1);
    const int j = clampi(floordiv(y, C::FOOD_SMELL_CELL), 0, smell_h - 1);
    return {smell_dx(i, j), smell_dy(i, j)};
}

// --- ACQUA E FIUMI --------------------------------------------------------------------

bool World::in_pond(double x, double y) const {
    for (const Pond &p : ponds) {
        double dx = p.x - x, dy = p.y - y, r = p.r + C::WATER_SHORE;       // si beve anche dalla riva
        if (dx * dx + dy * dy < r * r) return true;
    }
    return false;
}

// Pozza più vicina (-1 se non ce ne sono); in d2 la distanza al quadrato
int World::nearest_pond_index(double x, double y, double *d2) const {
    int best = -1;
    double best_d = std::numeric_limits<double>::infinity();
    for (size_t k = 0; k < ponds.size(); k++) {
        double dx = ponds[k].x - x, dy = ponds[k].y - y, d = dx * dx + dy * dy;
        if (d < best_d) {
            best_d = d;
            best = static_cast<int>(k);
        }
    }
    if (d2) *d2 = best_d;
    return best;
}

Point World::nearest_pond(double x, double y) const {
    const int k = nearest_pond_index(x, y);
    return k < 0 ? Point{-1e9, -1e9} : Point{ponds[k].x, ponds[k].y};
}

Point World::water_dir(double x, double y) const {
    const Point p = nearest_pond(x, y);
    const double dx = p.x - x, dy = p.y - y, n = std::hypot(dx, dy) + 1e-9;
    return {dx / n, dy / n};
}

void World::scale_ponds(double factor) {
    ponds = ponds_base;
    for (Pond &p : ponds) p.r *= factor;
}

// Ogni fiume attraversa tutto il campo passando a metà strada tra le case di due
// colonie vicine (perpendicolare alla linea che le unisce), con anse
void World::make_rivers() {
    river = Mask(gw, gh);
    flow = Grid<Point>(gw, gh);
    river_lines.clear();
    river_cells.clear();
    std::vector<std::pair<Point, Point>> pairs;
    for (size_t k = 0; k + 1 < homes.size() && pairs.size() < C::RIVERS; k += I(C::COLONY_PER_CLUSTER))
        pairs.emplace_back(homes[k], homes[k + 1]);
    while (pairs.size() < C::RIVERS) {             // fiumi in più: a caso
        Point a, b;
        a.x = uniform(0, C::WORLD_W);
        a.y = uniform(0, C::WORLD_H);
        b.x = a.x + uniform(-1, 1);
        b.y = a.y + uniform(-1, 1);
        pairs.emplace_back(a, b);
    }
    const double n = C::FOOD_CELL, half = C::RIVER_WIDTH / 2;
    for (auto &pr : pairs) {
        const Point a = pr.first, b = pr.second;
        const double mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
        double d = std::hypot(b.x - a.x, b.y - a.y);
        if (d == 0) d = 1.0;
        const double nx = (b.x - a.x) / d, ny = (b.y - a.y) / d;           // verso le due case
        const double ux = -ny, uy = nx;                                    // direzione del fiume
        const double L = std::hypot(C::WORLD_W, C::WORLD_H);
        const double ph1 = uniform(0, 6.3), ph2 = uniform(0, 6.3);
        const double lam1 = uniform(2500, 4000), lam2 = uniform(700, 1200);
        // le anse si annullano vicino al centro: il fiume resta tra le due case
        std::vector<Point> line;
        for (double t = -L; t <= L; t += n) {
            double fade = std::min(1.0, std::fabs(t) / 3000.0);
            double m = fade * C::RIVER_MEANDER * (0.75 * std::sin(t / lam1 + ph1) + 0.25 * std::sin(t / lam2 + ph2));
            double x = mx + ux * t + nx * m, y = my + uy * t + ny * m;
            if (-half <= x && x <= C::WORLD_W + half && -half <= y && y <= C::WORLD_H + half) line.push_back({x, y});
        }
        if (line.size() < 2) continue;
        const int r = floordiv(half, n) + 1, last = static_cast<int>(line.size()) - 1;
        for (int k = 0; k <= last; k++) {
            const Point p = line[k], p2 = line[std::min(k + 1, last)], p1 = line[std::max(k - 1, 0)];
            const double fx = p2.x - p1.x, fy = p2.y - p1.y;
            double fl = std::hypot(fx, fy);
            if (fl == 0) fl = 1.0;
            const int ci = static_cast<int>(p.x / n), cj = static_cast<int>(p.y / n);
            for (int i = std::max(0, ci - r); i < std::min(gw, ci + r + 1); i++)
                for (int j = std::max(0, cj - r); j < std::min(gh, cj + r + 1); j++) {
                    double dx = (i + 0.5) * n - p.x, dy = (j + 0.5) * n - p.y;
                    if (dx * dx + dy * dy > half * half) continue;
                    river(i, j) = 1;
                    flow(i, j) = {fx / fl, fy / fl};
                }
        }
        river_lines.push_back(std::move(line));
    }
    for (int c = 0; c < river.size(); c++)
        if (river.a[c]) {
            river_cells.push_back(c);
            food.a[c] = 0.0;
        }
    has_rivers = !river_cells.empty();
}

// --- INTERAZIONI TRA BATTERI ------------------------------------------------------------

void World::neighbors_and_push() {
    const double cv2 = C::CARN_VIEW * C::CARN_VIEW;
    near_grid.reset(C::WORLD_W, C::WORLD_H, HASH_CELL);
    for (auto &p : bacteria) {
        Bacterium &b = *p;
        near_grid.add(b.x, b.y, &b);
        b.neighbors = 0;
        b.target = nullptr;
        b.target_d2 = b.alt_d2 = cv2;
        b.alt = nullptr;                           // carnivoro più vicino (per i cannibali)
        // carnivoro visto (per i vegetariani): le vedette vedono più lontano
        const double view = b.is_sentinel() ? C::SENTINEL_VIEW : C::VEG_VIEW;
        b.threat = nullptr;
        b.threat_d2 = view * view;
        // MIMETISMO: un carnivoro vede questo batterio solo più da vicino
        const double vis = C::CARN_VIEW * (1.0 - C::CAMO_MAX * b.gene(G_camo));
        b.vis2 = vis * vis;
        b.alarm_from = nullptr;
        b.pack = 0;
        b.bumped = false;
        b.ground = static_cast<unsigned char>(terrain.at(b.x, b.y));
        b.crowd.clear();
        b.seen.clear();
        // EVOLUZIONE DEI SENSI: portata degli occhi e dell'udito dai geni
        const double eye_k = b.gene(G_eyesight) >= C::SENSE_MIN ? 0.5 + b.gene(G_eyesight) : 0.0;
        const double eye_r = (b.predator() ? C::CARN_VIEW : view) * eye_k;
        b.eye_r2 = eye_r * eye_r;
        const double hear_r = b.gene(G_hearing) >= C::SENSE_MIN ? C::VOICE_RADIUS * (0.5 + b.gene(G_hearing)) : 0.0;
        b.hear_r2 = hear_r * hear_r;
        b.heard_sum = b.heard_side_sum = 0.0;
        b.heard_n = 0;
    }
    corpse_grid.reset(C::WORLD_W, C::WORLD_H, HASH_CELL);
    for (auto &c : corpses)
        if (c->available()) corpse_grid.add(c->x, c->y, c.get());

    // VISTA DEI CARNIVORI: guardano più lontano (CARN_VIEW), quindi più celle
    const int reach = I(std::ceil(C::CARN_VIEW / HASH_CELL));
    for (auto &p : bacteria) {
        Bacterium &a = *p;
        if (!a.predator()) continue;
        const int gx = near_grid.key(a.x), gy = near_grid.key(a.y);
        for (int cx = -reach; cx <= reach; cx++)
            for (int cy = -reach; cy <= reach; cy++) {
                auto *cell = near_grid.at(gx + cx, gy + cy);
                if (!cell) continue;
                for (Bacterium *bp : *cell) {
                    Bacterium &b = *bp;
                    if (&b == &a) continue;
                    const double dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
                    if (!b.predator()) {
                        if (b.ground == G_CAVE && a.ground != G_CAVE) continue;    // nascosta in un cunicolo
                        if (d2 >= b.vis2 || a.fooled_by(b)) continue;
                        if (d2 < a.target_d2) {    // preda più vicina
                            a.target = &b;
                            a.target_d2 = d2;
                        }
                        if (d2 < a.eye_r2) a.seen.push_back({dx, dy, d2, EYE_FOOD});     // (se non è cieco)
                    } else {
                        if (a.cannibal() && d2 < a.alt_d2) {
                            a.alt = &b;
                            a.alt_d2 = d2;
                        }
                        if (d2 < a.eye_r2)
                            a.seen.push_back({dx, dy, d2,
                                              a.cannibal() && !a.is_kin(b)    ? EYE_FOOD
                                              : b.cannibal() && !a.cannibal() ? EYE_ENEMY
                                                                              : EYE_MATE});
                    }
                }
            }
    }
    std::vector<Bacterium *> near;
    for (int c = 0; c < near_grid.count(); c++) {
        const auto &cell = near_grid.get(c);
        near.clear();
        for (int dx = -1; dx <= 1; dx++)
            for (int dy = -1; dy <= 1; dy++)
                if (auto *v = near_grid.at(cell.gx + dx, cell.gy + dy)) near.insert(near.end(), v->begin(), v->end());
        for (Bacterium *ap : cell.items) {
            Bacterium &a = *ap;
            for (Bacterium *bp : near) {
                if (bp == ap) continue;
                Bacterium &b = *bp;
                const double dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
                if (d2 < 30 * 30) a.neighbors++;
                if (d2 < C::AVOID_RADIUS * C::AVOID_RADIUS) a.crowd.push_back(&b);
                if (d2 < a.hear_r2 && b.voice != 0 && a.predator() == b.predator()) {
                    // LINGUAGGIO: sente la voce del vicino e da che parte arriva
                    const double d = std::sqrt(d2) + 1e-6;
                    a.heard_sum += b.voice;
                    a.heard_n++;
                    a.heard_side_sum += std::fabs(b.voice) * (std::cos(a.heading) * dy - std::sin(a.heading) * dx) / d;
                }
                if (!a.predator()) {
                    const bool hidden = b.lurking && d2 > a.eye_r2 * (C::TRAP_HIDE * C::TRAP_HIDE);
                    if (b.predator() && d2 < a.threat_d2 && !hidden) {     // un vegetariano vede un carnivoro
                        a.threat = &b;
                        a.threat_d2 = d2;
                    }
                    if (d2 < a.eye_r2 && !hidden) a.seen.push_back({dx, dy, d2, b.predator() ? EYE_ENEMY : EYE_MATE});
                } else if (b.predator() && a.omnivore() == b.omnivore() && d2 < C::PACK_RADIUS * C::PACK_RADIUS) a.pack++;
                // raggio d'ingombro: la forma a bastoncello è lunga 1.5 raggi
                const double min_d = (a.radius + b.radius) * C::BODY_SCALE;
                const double lunge = min_d * C::CATCH_REACH;       // BALZO del carnivoro sulla preda
                if (d2 < lunge * lunge && a.can_eat(b) && (b.ground != G_CAVE || a.ground == G_CAVE)) {
                    if (b.biofilm && rnd() < biofilm_shield(b))
                        a.digest = floordiv(C::CARNIVORE_DIGEST, 4);       // la matrice del biofilm lo respinge
                    else {
                        if (a.lurking) traps++;
                        meal(a, a.devour(b));      // PREDAZIONE
                        a.log(tick, fmt("cattura e mangia #%d", b.id));
                        learn_trap(a);
                        b.log(tick, fmt("viene mangiato da #%d", a.id));
                        sound_events.catches++;
                        continue;
                    }
                }
                if (d2 < min_d * min_d && b.alive) meet(a, b, dx, dy, d2, min_d);
            }
        }
    }
    // dopo gli urti ognuno sceglie la direzione PIÙ LIBERA (traffico che defluisce)
    for (auto &a : bacteria) {
        if (a->bumped) a->heading = free_direction(*a);
        a->heard = a->heard_n ? a->heard_sum / a->heard_n : 0.0;
        a->heard_side = a->heard_n ? clamp(a->heard_side_sum, -1.0, 1.0) : 0.0;
    }
}

// Due batteri che si toccano (visto da a; per b succede quando tocca a lui)
void World::meet(Bacterium &a, Bacterium &b, double dx, double dy, double d2, double min_d) {
    const bool both_veg = !a.predator() && !b.predator();
    if (a.id < b.id && both_veg && !a.feign && !b.feign) contest(a, b);    // FALCHI E COLOMBE
    // SPECIALIZZAZIONE: il raccoglitore nutre il riproduttore
    if (a.role == Role::Forager && b.role == Role::Breeder && a.energy > 0.5 * a.max_energy()) {
        a.energy -= C::FORAGER_GIVE;
        b.energy = std::min(b.max_energy(), b.energy + C::FORAGER_GIVE);
    }
    // COOPERAZIONE TRA PARENTI: chi sta bene dona energia al parente sfinito
    if (both_veg && a.energy > C::SHARE_GIVER * a.max_energy() && b.energy < C::SHARE_TAKER * b.max_energy() &&
        !b.spore && a.is_kin(b)) {
        a.energy -= C::SHARE_AMOUNT;
        b.energy += C::SHARE_AMOUNT;
        kin_shared += C::SHARE_AMOUNT;
        if (b.energy - C::SHARE_AMOUNT < 1) {
            a.log(tick, fmt("dona energia al parente #%d", b.id));
            b.log(tick, fmt("riceve energia dal parente #%d", a.id));
        }
    }
    // TRASFERIMENTO GENICO ORIZZONTALE: a contatto, a volte a riceve da b una
    // copia di un gene (come un plasmide)
    if (a.predator() == b.predator() && !a.spore && !b.spore &&
        rnd() < C::HGT_RATE * (a.colony == b.colony ? 1.0 : C::HGT_FOREIGN)) {
        const Gene g = choice(HGT_GENES);
        a.genome->genes[g] = b.gene(g);
        a.hgt++;
        env.hgt++;
    }
    if (a.colony != b.colony && both_veg && !b.spore) {
        // SIRINGA MOLECOLARE (T6SS) contro le colonie nemiche
        if (a.gene(G_t6ss) > 0.05 && !colonies.allied(a.colony, b.colony)) natura.syringe(a, b);
        // INCROCI TRA COLONIE (coniugazione con il pilo)
        if (!a.mate && !a.spore &&
            rnd() < C::CONJ_RATE * a.gene(G_pilus) * b.gene(G_pilus) *
                        (1.0 - C::CAPSULE_PILUS * std::max(a.gene(G_capsule), b.gene(G_capsule))) *
                        (colonies.allied(a.colony, b.colony) ? C::CONJ_ALLY : 1.0))
            colonies.conjugate(a, b);
    }
    // URTO: niente sovrapposizioni. Ognuno si sposta di metà della
    // sovrapposizione (l'altro fa lo stesso dal suo lato)
    double d = 1.0, push = min_d * 0.5;
    if (d2 < 1e-6) {
        const double ang = uniform(0, TAU);
        dx = std::cos(ang);
        dy = std::sin(ang);
    } else {
        d = std::sqrt(d2);
        push = (min_d - d) / d * C::PUSH_STRENGTH * 0.5;
        if (C::SOFT_BODIES) {                      // CORPI MORBIDI: si ammaccano invece di spingere e basta
            a.dent(std::atan2(dy, dx), (min_d - d) / min_d);
            push *= 1.0 - C::SOFT_SQUEEZE;
        }
    }
    a.x -= dx * push;
    a.y -= dy * push;
    // toglie la parte di velocità diretta contro l'altro
    const double ux = dx / d, uy = dy / d, vn = a.vx * ux + a.vy * uy;
    if (vn > 0) {
        a.vx -= vn * ux;
        a.vy -= vn * uy;
    }
    a.bumped = !(a.body && a.body == b.body) || a.bumped;      // (le cellule dello stesso corpo non si scansano)
}

static bool has_ally(const Bacterium &a, int id) {
    return std::find(a.allies.begin(), a.allies.end(), id) != a.allies.end();
}

// FALCHI E COLOMBE: due vegetariani si contendono lo stesso cibo. Falco contro
// colomba: la colomba cede. Due falchi: lottano (costa energia a entrambi) e il
// più debole se ne va. Due colombe: si dividono il cibo. I parenti e gli
// alleati non litigano.
void World::contest(Bacterium &a, Bacterium &b) {
    const int t = tick;
    if (a.yield_t || b.yield_t || t - a.contest_t < C::CONTEST_EVERY || t - b.contest_t < C::CONTEST_EVERY ||
        a.dormant || b.dormant || a.spore || b.spore || food_at(a.x, a.y) < C::CONTEST_FOOD || a.is_kin(b) ||
        has_ally(a, b.id) || (a.colony != b.colony && colonies.allied(a.colony, b.colony)))
        return;
    a.contest_t = b.contest_t = t;
    bool ha = a.is_hawk(), hb = b.is_hawk();
    if (a.colony != b.colony) {
        // COLONIE RIVALI: anche le colombe difendono il cibo dagli stranieri
        ha = ha || rnd() < 0.5;
        hb = hb || rnd() < 0.5;
    }
    if (!ha && !hb) return;
    Bacterium *winner = ha ? &a : &b, *loser = ha ? &b : &a;
    if (ha && hb) {
        a.energy -= C::FIGHT_COST;
        b.energy -= C::FIGHT_COST;
        fights++;
        const double sa = a.energy * a.radius * uniform(0.7, 1.3);
        const double sb = b.energy * b.radius * uniform(0.7, 1.3);
        if (sa < sb) std::swap(winner, loser);
        loser->log(t, fmt("lotta per il cibo con il falco #%d e perde", winner->id));
        winner->log(t, fmt("lotta per il cibo con #%d e vince", loser->id));
    } else loser->log(t, fmt("cede il cibo al falco #%d", winner->id));
    loser->yield_t = I(C::YIELD_TICKS);
    loser->heading = std::atan2(loser->y - winner->y, loser->x - winner->x);
    yields++;
}

// TRAPPOLE: una cattura vicino a una pozza insegna il posto. Il carnivoro (se ha
// il gene dell'agguato) ci tornerà ad aspettare.
void World::learn_trap(Bacterium &a) {
    double d2;
    const int k = nearest_pond_index(a.x, a.y, &d2);
    if (k < 0) return;
    const Pond &p = ponds[k];
    const double d = std::sqrt(d2);
    if (d >= p.r + C::TRAP_POND_DIST) return;
    const double edge = p.r + C::WATER_SHORE * 0.5;
    const bool first = !a.trap;
    a.trap = Bacterium::Trap{p.x + (a.x - p.x) / (d + 1e-6) * edge, p.y + (a.y - p.y) / (d + 1e-6) * edge, tick};
    if (first && a.is_trapper()) a.log(tick, "impara che vicino a quella pozza si caccia bene");
}

// Protezione del biofilm: cresce con i difensori vicini
double World::biofilm_shield(const Bacterium &b) const {
    int n = b.role == Role::Defender;
    for (const Bacterium *o : b.crowd) n += o->role == Role::Defender;
    return std::min(C::DEFENDER_MAX, C::BIOFILM_PROTECTION + C::DEFENDER_SHIELD * n);
}

// Prova AVOID_DIRECTIONS direzioni e sceglie quella con meno ingombro: ogni
// vicino "pesa" di più se è vicino e se sta proprio in quella direzione; anche i
// bordi del campo contano. A parità preferisce la direzione attuale.
double World::free_direction(const Bacterium &a) const {
    struct Obstacle {
        double x, y, w;
    };
    static thread_local std::vector<Obstacle> obstacles;
    obstacles.clear();
    for (const Bacterium *b : a.crowd) {
        double dx = b->x - a.x, dy = b->y - a.y, d = std::sqrt(dx * dx + dy * dy) + 1e-6;
        double gap = std::max(d - (a.radius + b->radius) * C::BODY_SCALE, 0.0);
        obstacles.push_back({dx / d, dy / d, 1.0 / (1.0 + gap)});
    }
    const double m = C::AVOID_RADIUS;
    if (a.x < m) obstacles.push_back({-1, 0, 1.0 / (1.0 + a.x)});
    if (a.x > C::WORLD_W - m) obstacles.push_back({1, 0, 1.0 / (1.0 + C::WORLD_W - a.x)});
    if (a.y < m) obstacles.push_back({0, -1, 1.0 / (1.0 + a.y)});
    if (a.y > C::WORLD_H - m) obstacles.push_back({0, 1, 1.0 / (1.0 + C::WORLD_H - a.y)});
    double best = a.heading, best_cost = std::numeric_limits<double>::infinity();
    for (int k = 0; k < C::AVOID_DIRECTIONS; k++) {
        const double ang = a.heading + TAU * k / C::AVOID_DIRECTIONS, cx = std::cos(ang), cy = std::sin(ang);
        double cost = 0;
        for (const Obstacle &o : obstacles) {
            double c = cx * o.x + cy * o.y;        // quanto l'ostacolo è "davanti"
            if (c > 0) cost += o.w * c * c;
        }
        cost += C::AVOID_KEEP_HEADING * (1 - std::cos(ang - a.heading)) / 2;
        cost += rnd() * 1e-3;                      // rompe le parità
        if (cost < best_cost) {
            best = ang;
            best_cost = cost;
        }
    }
    return best;
}

// OCCHI VERI: per ogni batterio 8 raggi intorno al corpo. Ogni raggio guarda in 3
// punti (vicino, medio, lontano) cibo, acqua e muri, e riceve i batteri visti in
// quella direzione. Vince la cosa più vicina.
void World::eyes() {
    static const double FRAC[3] = {1.0 / 3, 2.0 / 3, 1.0};
    const double step = TAU / C::EYE_RAYS;
    parallel(bacteria.size(), 128, [&](size_t from, size_t to) {
    for (size_t who = from; who < to; who++) {
        Bacterium &b = *bacteria[who];
        double close[C::EYE_RAYS][N_EYE_KINDS] = {};
        const double view = std::sqrt(b.eye_r2);
        const bool swim = b.swim_power() >= C::SWIM_SAFE, veg = !b.hunting();
        // acqua: si controlla solo la pozza più vicina
        double pd2;
        const int k = nearest_pond_index(b.x, b.y, &pd2);
        const Pond *pond = k >= 0 && std::sqrt(pd2) < ponds[k].r + view + C::WATER_SHORE ? &ponds[k] : nullptr;
        for (int ray = 0; ray < C::EYE_RAYS; ray++) {
            const double ang = b.heading + ray * step, cx = std::cos(ang), cy = std::sin(ang);
            for (int f = 0; f < 3; f++) {
                const double px = b.x + cx * view * FRAC[f], py = b.y + cy * view * FRAC[f];
                const double near = 1.0 - FRAC[f] + 1.0 / 3;               // 1, .67, .33
                auto spot = [&](int kind) { close[ray][kind] = std::max(close[ray][kind], near); };
                const int i = cell_i(px), j = cell_j(py);
                if (px < 0 || px >= C::WORLD_W || py < 0 || py >= C::WORLD_H || (has_walls && walls(i, j)))
                    spot(EYE_WALL);                // muri e bordo del campo
                // FIUMI: chi non sa nuotare li vede come un muro, i nuotatori come acqua
                if (has_rivers && river(i, j)) spot(swim ? EYE_WATER : EYE_WALL);
                if (veg && food(i, j) > C::EYE_FOOD_MIN) spot(EYE_FOOD);   // (il cibo dei carnivori sono le prede)
                if (pond && (px - pond->x) * (px - pond->x) + (py - pond->y) * (py - pond->y) < pond->r * pond->r)
                    spot(EYE_WATER);
            }
        }
        // batteri visti (raccolti negli urti e nella vista dei carnivori)
        if (view > 0)
            for (const Bacterium::Seen &s : b.seen) {
                const double rel = std::atan2(s.dy, s.dx) - b.heading;
                const int ray = static_cast<int>(pymod(std::nearbyint(rel / step), C::EYE_RAYS));
                const double c = 1.0 - std::sqrt(s.d2) / view * (2.0 / 3);         // 1 vicino ... 0.33 al limite
                close[ray][s.kind] = std::max(close[ray][s.kind], c);
            }
        // vince la cosa più vicina; a parità il nemico (il codice più forte)
        for (int ray = 0; ray < C::EYE_RAYS; ray++) {
            int kind = 0;
            double top = -1;
            for (int n = 0; n < N_EYE_KINDS; n++) {
                const double c = close[ray][n], score = c > 0 ? c + 0.01 * std::fabs(eye_code(n)) : 0.0;
                if (score > top) {
                    top = score;
                    kind = n;
                }
            }
            const double c = close[ray][kind];
            b.eyes[ray] = c * eye_code(kind);
            b.eye_kind[ray] = c > 0 ? kind : static_cast<int>(EYE_NONE);
        }
    }
    });
}

// PIANIFICARE IL VIAGGIO: sceglie l'oasi verso cui viaggiare. Punteggio = cibo /
// (distanza + PLAN_DIST0), ridotto da carnivori e affollamento; se l'energia o
// l'acqua non bastano per arrivarci, l'oasi vale molto meno. Un carnivoro invece
// cerca le oasi con più vegetariani e meno concorrenti.
std::optional<Point> World::plan_trip(const Bacterium &b) const {
    if (oasis_info.empty()) return std::nullopt;
    const bool pred = b.predator(), hunts = b.hunting();     // (l'onnivoro senza prede cerca il cibo)
    // quanto costa il viaggio, per tick
    const double v = std::max(0.05, b.gene(G_max_speed) * move_scale * C::PLAN_SPEED *
                                        (pred ? C::CARNIVORE_SPEED_FACTOR : 1.0));
    const double km = pred ? C::CARNIVORE_METABOLISM : 1.0;
    const double cost = b.metabolism() - km * C::MOVE_COST * (b.vx * b.vx + b.vy * b.vy) * b.radius +
                        km * C::MOVE_COST * v * v * b.radius;
    const bool swims = !has_rivers || b.swim_power() >= C::SWIM_SAFE;
    const OasisInfo *best = nullptr;
    double best_score = 0;
    for (const OasisInfo &o : oasis_info) {
        const double d = std::hypot(o.x - b.x, o.y - b.y);
        double score;
        if (hunts) score = o.veg / (d + C::PLAN_DIST0) / (1.0 + o.carn * C::PLAN_DANGER);
        else       // RICERCA DEL CIBO MIGLIORE: l'oasi vale quanto il suo cibo rende a lui
            score = o.food * b.pref[o.kind] / (d + C::PLAN_DIST0) / (1.0 + o.carn * C::PLAN_DANGER) /
                    (1.0 + o.veg / C::PLAN_CROWD);
        const double ticks = d / v;
        if (ticks * cost * C::PLAN_MARGIN > b.energy) score *= 0.1;
        // acqua: se non basta per il viaggio, valgono solo le oasi con una pozza vicina
        if (b.water - ticks * C::WATER_LOSS * water_mult < C::WATER_URGENT && !o.pond) score *= 0.2;
        if (score <= best_score) continue;         // (i fiumi possono solo abbassarlo)
        if (!swims)        // FIUMI: chi non sa nuotare evita le oasi oltre il fiume
            for (int k = 1; k <= 9; k++) {
                const double f = 0.1 * k;
                if (!river(cell_i(b.x + (o.x - b.x) * f), cell_j(b.y + (o.y - b.y) * f))) continue;
                score *= C::RIVER_PLAN_PENALTY;
                break;
            }
        if (score > best_score) {
            best_score = score;
            best = &o;
        }
    }
    if (!best) return std::nullopt;
    return Point{best->x, best->y};
}

// --- INTELLIGENZA DEI CARNIVORI -------------------------------------------------------------

// Ogni carnivoro sceglie il bersaglio secondo la sua dieta: i predatori
// preferiscono le prede vive, i saprofagi i cadaveri. Chi tocca un cadavere ne
// mangia un pezzo. I cannibali puntano un altro carnivoro solo se non vedono
// prede vegetariane.
void World::carnivores_and_corpses() {
    const int reach = I(std::ceil(C::CARN_VIEW / HASH_CELL));
    for (auto &p : bacteria) {
        Bacterium &a = *p;
        if (!a.predator() || !a.alive) continue;
        if (a.cannibal() && !a.target && a.alt && a.alt->alive) {
            a.target = a.alt;
            a.target_d2 = a.alt_d2;
        }
        const int gx = corpse_grid.key(a.x), gy = corpse_grid.key(a.y);
        Corpse *best = nullptr;
        double best_d2 = C::CARN_VIEW * C::CARN_VIEW;
        for (int dx = -reach; dx <= reach; dx++)
            for (int dy = -reach; dy <= reach; dy++) {
                auto *cell = corpse_grid.at(gx + dx, gy + dy);
                if (!cell) continue;
                for (Corpse *c : *cell) {
                    if (!c->available()) continue;
                    const double d2 = (c->x - a.x) * (c->x - a.x) + (c->y - a.y) * (c->y - a.y);
                    const double touch = (a.radius + c->radius) * C::BODY_SCALE;
                    if (d2 < touch * touch) a.scavenge(*c);
                    if (d2 < best_d2) {
                        best = c;
                        best_d2 = d2;
                    }
                }
            }
        // il saprofago va al cadavere, il predatore alla preda; se c'è solo uno
        // dei due, va a quello
        if (best && (!a.target || a.scavenger())) {
            a.target = best;
            a.target_d2 = best_d2;
        }
    }
}

// RICHIAMO DEI CARNIVORI. Chi vede una preda la segnala ai compagni entro
// COMM_RADIUS; chi riceve il richiamo lo ripete ai suoi vicini (fino a CALL_HOPS
// passaggi), così tutto il branco converge sulla preda.
void World::carnivore_radio() {
    carnivores.clear();
    for (auto &b : bacteria)
        if (b->predator()) carnivores.push_back(b.get());
    struct Message {
        Bacterium *from;
        Body *target;
        int hops;
    };
    const double r2 = C::COMM_RADIUS * C::COMM_RADIUS;
    static thread_local Buckets<Message> grid;
    grid.reset(C::WORLD_W, C::WORLD_H, C::COMM_RADIUS);
    for (Bacterium *b : carnivores) {
        if (b->target) grid.add(b->x, b->y, {b, b->target, 0});
        else if (b->shared && b->shared->available() && b->hops < C::CALL_HOPS)
            grid.add(b->x, b->y, {b, b->shared, b->hops + 1});
    }
    for (Bacterium *c : carnivores) {
        c->shared = nullptr;
        c->informer = nullptr;
        c->hops = 0;
        if (c->target) continue;
        std::pair<bool, double> best{false, -std::numeric_limits<double>::infinity()};
        const int gx = grid.key(c->x), gy = grid.key(c->y);
        for (int dx = -1; dx <= 1; dx++)
            for (int dy = -1; dy <= 1; dy++) {
                auto *cell = grid.at(gx + dx, gy + dy);
                if (!cell) continue;
                for (const Message &m : *cell) {
                    if (m.from == c || !m.target->available()) continue;
                    if (m.from->omnivore() != c->omnivore()) continue;         // ogni specie ha il suo branco
                    if (m.target->is_predator() && !c->cannibal()) continue;   // non insegue altri carnivori
                    const double sx = m.from->x - c->x, sy = m.from->y - c->y, d2 = sx * sx + sy * sy;
                    if (d2 > r2) continue;
                    // i cannibali preferiscono una preda vegetariana; a parità vince
                    // il messaggio più diretto e il compagno più vicino
                    const bool veg = !m.target->is_predator() && !m.target->corpse;
                    const std::pair<bool, double> score{veg && c->cannibal(), -(d2 + m.hops * r2)};
                    if (score > best) {
                        best = score;
                        c->shared = m.target;
                        c->informer = m.from;
                        c->hops = m.hops;
                    }
                }
            }
    }
}

// Il cacciatore tiene una parte del pasto e divide il resto con i compagni in
// contatto radio (cooperazione)
void World::meal(Bacterium &hunter, double gain) {
    const double r2 = C::COMM_RADIUS * C::COMM_RADIUS;
    static thread_local std::vector<Bacterium *> mates;
    mates.clear();
    for (Bacterium *c : carnivores) {
        const double dx = c->x - hunter.x, dy = c->y - hunter.y;
        if (c != &hunter && c->alive && c->omnivore() == hunter.omnivore() && dx * dx + dy * dy < r2) mates.push_back(c);
    }
    const double share = mates.empty() ? 0.0 : gain * C::PACK_SHARE;
    hunter.feed(gain - share);
    for (Bacterium *m : mates) m->feed(share / mates.size());
}

// --- ALLARME DEI VEGETARIANI ----------------------------------------------------------------

// FIDUCIA: l'allarme ricevuto era vero? Lo si scopre se nel frattempo si vede o si
// sente davvero un carnivoro
void World::check_trust(Bacterium &v) {
    auto &chk = v.alarm_check;
    if (!chk.confirmed && (v.threat || danger_at(v.x, v.y) > 0.15)) chk.confirmed = true;
    if (tick < chk.deadline) return;
    chk.on = false;
    double old = 1.0;
    auto it = std::find_if(v.trust.begin(), v.trust.end(), [&](auto &t) { return t.first == chk.origin; });
    if (it != v.trust.end()) {
        old = it->second;
        v.trust.erase(it);
    }
    const double now = chk.confirmed ? std::min(1.0, old + C::TRUST_UP) : std::max(0.0, old - C::TRUST_DOWN);
    v.trust.emplace_back(chk.origin, now);
    if (v.trust.size() > C::TRUST_MEMORY) v.trust.erase(v.trust.begin());
    if (old >= C::TRUST_IGNORE && now < C::TRUST_IGNORE) {
        unmasked++;
        v.log(tick, fmt("non si fida più degli allarmi di #%d", chk.origin));
    }
}

// Chi vede un carnivoro (entro VEG_VIEW) dà l'allarme; i compagni entro
// ALARM_RADIUS lo ricevono un po' più debole e lo ripetono al tick dopo, fino a
// ALARM_HOPS passaggi: l'allarme si propaga a ondate. Ogni allarmato sa da che
// parte sta il pericolo.
void World::vegetarian_alarm() {
    const double r2 = C::ALARM_RADIUS * C::ALARM_RADIUS;
    const double max_relay = C::ALARM_RELAY + C::KIN_ALARM_BONUS + C::ALLY_ALARM_BONUS;
    // (posizioni in una tabella compatta: qui si confrontano moltissime coppie)
    struct Caller {
        double x, y;
        Bacterium *b;
    };
    static thread_local Buckets<Caller> grid;
    grid.reset(C::WORLD_W, C::WORLD_H, C::ALARM_RADIUS);
    for (auto &p : bacteria) {
        Bacterium &v = *p;
        if (v.predator()) continue;
        if (v.alarm_check.on) check_trust(v);
        if (v.threat) {
            if (v.alarm < 0.5) {
                v.log(tick, fmt("vede il carnivoro #%d e dà l'allarme", v.threat->id));
                sound_events.alarms++;
            }
            // MODELLO DEGLI ALTRI: il pericolo è dove il carnivoro STA ANDANDO
            const double k = v.gene(G_foresight) * C::FORESIGHT_TICKS * 0.5;
            v.alarm = 1.0;
            v.alarm_hops = 0;
            v.alarm_x = v.threat->x + v.threat->vx * k;
            v.alarm_y = v.threat->y + v.threat->vy * k;
            v.alarm_origin = v.id;
        } else if (v.liar) {
            // FALSO ALLARME: "c'è un carnivoro qui dietro!" (non è vero)
            v.alarm = C::DECEIT_TRUST;
            v.alarm_hops = 0;
            v.alarm_origin = v.id;
        } else v.alarm *= C::ALARM_FADE;           // l'allarme si spegne piano piano
        if (v.alarm >= C::ALARM_MIN && v.alarm_hops < C::ALARM_HOPS + 1) grid.add(v.x, v.y, {v.x, v.y, &v});
    }
    if (!grid.count()) return;
    for (auto &p : bacteria) {
        Bacterium &v = *p;
        if (v.predator() || v.threat) continue;
        const int gx = grid.key(v.x), gy = grid.key(v.y);
        for (int dx = -1; dx <= 1; dx++)
            for (int dy = -1; dy <= 1; dy++) {
                auto *cell = grid.at(gx + dx, gy + dy);
                if (!cell) continue;
                for (const Caller &c : *cell) {
                    // (prima i controlli veloci: distanza e forza massima)
                    if ((c.x - v.x) * (c.x - v.x) + (c.y - v.y) * (c.y - v.y) >= r2) continue;
                    Bacterium &s = *c.b;
                    if (&s == &v || s.alarm_hops >= C::ALARM_HOPS + 1 || std::min(1.0, s.alarm * max_relay) <= v.alarm)
                        continue;
                    const bool kin = s.is_kin(v);
                    if (s.liar && kin) continue;   // i parenti non si lasciano ingannare
                    const bool ally =
                        has_ally(v, s.id) || (s.colony != v.colony && colonies.allied(s.colony, v.colony));
                    const double bonus = (kin ? C::KIN_ALARM_BONUS : 0.0) + (ally ? C::ALLY_ALARM_BONUS : 0.0);
                    double heard = std::min(1.0, s.alarm * (C::ALARM_RELAY + bonus));
                    // FIDUCIA: chi ha già dato falsi allarmi viene creduto meno
                    double trust = 1.0;
                    for (auto &t : v.trust)
                        if (t.first == s.alarm_origin) trust = t.second;
                    if (trust < C::TRUST_IGNORE) continue;
                    heard *= trust;
                    if (heard < v.hunger * C::HUNGER_BRAVE) continue;      // FAME: ignora gli allarmi deboli
                    if (heard <= v.alarm) continue;
                    v.alarm = heard;
                    v.alarm_x = s.alarm_x;
                    v.alarm_y = s.alarm_y;
                    v.alarm_hops = s.alarm_hops + 1;
                    v.alarm_from = &s;
                    v.alarm_origin = s.alarm_origin;
                    if (!v.alarm_check.on && s.alarm_origin)
                        v.alarm_check = {true, s.alarm_origin, tick + I(C::TRUST_CHECK), false};
                }
            }
    }
}

// --- STRUMENTI: muri, regioni, pennelli, eventi -----------------------------------------------

// Un batterio finito dentro un muro viene spostato nel punto libero più vicino
void World::unstick(Bacterium &b) const {
    for (double d = C::FOOD_CELL; d < 20 * C::FOOD_CELL; d += C::FOOD_CELL)
        for (int k = 0; k < 8; k++) {
            const double a = k * PI / 4, x = b.x + std::cos(a) * d, y = b.y + std::sin(a) * d;
            if (0 < x && x < C::WORLD_W && 0 < y && y < C::WORLD_H && !wall_at(x, y)) {
                b.x = x;
                b.y = y;
                return;
            }
        }
}

void World::paint_walls(double x, double y, double radius, bool on) {
    const int ci = cell_i(x), cj = cell_j(y), n = std::max(1, floordiv(radius, C::FOOD_CELL));
    for (int i = std::max(ci - n, 0); i < std::min(ci + n + 1, gw); i++)
        for (int j = std::max(cj - n, 0); j < std::min(cj + n + 1, gh); j++) {
            if ((i - ci) * (i - ci) + (j - cj) * (j - cj) > n * n) continue;
            walls(i, j) = on;
            if (on) food(i, j) = 0.0;
            else terrain.wipe(i * gh + j);
        }
    if (on) food_dirty = true;
    has_walls = walls.any();
    walls_version++;
}

// ESPERIMENTI SEPARATI: due muri a croce dividono il campo in 4 regioni
void World::toggle_regions() {
    regions = !regions;
    const int w = I(C::REGION_WALL), i0 = gw / 2 - w / 2, j0 = gh / 2 - w / 2;
    for (int i = 0; i < gw; i++)
        for (int j = 0; j < gh; j++)
            if ((i >= i0 && i < i0 + w) || (j >= j0 && j < j0 + w)) {
                walls(i, j) = regions || terrain.kind(i, j) == G_ROCK;
                if (regions) food(i, j) = 0.0;
            }
    has_walls = walls.any();
    walls_version++;
    food_dirty = true;
    if (regions)
        for (auto &b : bacteria)
            if (wall_at(b->x, b->y)) unstick(*b);
}

const char *const REGION_NAMES[4] = {"reg_NO", "reg_NE", "reg_SO", "reg_SE"};

std::array<int, 4> World::region_counts() const {
    std::array<int, 4> out{};
    for (auto &b : bacteria) out[(b->y < C::WORLD_H / 2 ? 0 : 2) + (b->x < C::WORLD_W / 2 ? 0 : 1)]++;
    return out;
}

void World::add_oasis(double x, double y) {
    new_oasis(x, y, C::BRUSH_OASIS_RADIUS, 1.0);
    food_dirty = true;
    update_food_smell();
}

void World::add_pond(double x, double y) {
    ponds.push_back({x, y, C::BRUSH_POND_RADIUS});
    ponds_base.push_back({x, y, C::BRUSH_POND_RADIUS});
}

// Gomma: toglie muri, tossine, rifiuti e pozze nel raggio
void World::erase(double x, double y, double radius) {
    paint_walls(x, y, radius, false);
    const CellPos c = env.cell(x, y);
    env.toxin(c.i, c.j) = env.waste(c.i, c.j) = 0.0;
    std::vector<Pond> keep;
    for (const Pond &p : ponds_base)
        if (std::hypot(p.x - x, p.y - y) > radius + p.r * 0.5) keep.push_back(p);
    if (keep.size() != ponds_base.size()) ponds = ponds_base = keep;
}

void World::add_toxin(double x, double y) {
    const CellPos c = env.cell(x, y);
    env.toxin(c.i, c.j) += C::BRUSH_TOXIN;
}

Event World::start_event(Event e) {
    static const std::vector<Event> ALL = {Event::Drought, Event::IceAge,   Event::Flood, Event::Antibiotics,
                                           Event::Rain,    Event::Heatwave, Event::Bloom, Event::Metals};
    end_event();
    event = e == Event::None ? choice(ALL) : e;
    event_ticks = C::EVENT_TICKS;
    event_start = tick;
    auto some_oases = [&](int n) {                 // n oasi diverse a caso
        std::vector<int> all(oases.size());
        for (size_t k = 0; k < all.size(); k++) all[k] = static_cast<int>(k);
        return sample(all, n);
    };
    const int count = static_cast<int>(oases.size());
    switch (event) {
        case Event::Drought:
            regrow_mult = C::DROUGHT_REGROW;
            water_mult = C::DROUGHT_WATER;
            break;
        case Event::IceAge:
            for (int c = 0; c < env.temp.size(); c++) env.temp.a[c] = clamp(env.temp_base.a[c] - C::ICE_AGE_COLD, 0, 1);
            break;
        case Event::Flood:
            scale_ponds(C::FLOOD_PONDS);
            for (int k : some_oases(std::max(1, count / 3))) {
                const Oasis &o = oases[k];
                for (int i = o.i0; i < o.i1; i++)
                    for (int j = o.j0; j < o.j1; j++) food(i, j) *= C::FLOOD_WASH;
            }
            food_dirty = true;
            break;
        case Event::Rain:                          // tutti bevono, le pozze si allargano, le oasi fioriscono
            for (auto &b : bacteria) b->water = 1.0;
            scale_ponds(C::RAIN_PONDS);
            event_ticks = C::RAIN_TICKS;
            for (Oasis &o : oases) grow(o, C::RAIN_PULSE);
            food_dirty = true;
            break;
        case Event::Heatwave:                      // (la temperatura la alza biology.cpp)
            event_ticks = C::HEATWAVE_TICKS;
            break;
        case Event::Bloom:                         // alcune oasi si riempiono di colpo
            for (int k : some_oases(std::min(count, I(C::BLOOM_OASES)))) grow(oases[k], 1e9);
            food_dirty = true;
            event_ticks = 200;
            break;
        case Event::Metals: {                      // una zona fertile si riempie di metalli tossici
            const Point p = choice(clusters);
            const CellPos c = env.cell(p.x, p.y);
            const int r = I(C::METAL_RADIUS);
            for (int i = std::max(0, c.i - r); i < std::min(c.i + r, env.ew); i++)
                for (int j = std::max(0, c.j - r); j < std::min(c.j + r, env.eh); j++) env.toxin(i, j) += C::METAL_TOXIN;
            event_ticks = 300;
            break;
        }
        default:
            for (double &v : env.toxin.a) v += C::ANTIBIOTIC_RAIN;
            event_ticks = 300;
    }
    event_log.emplace_back(tick, event);
    return event;
}

void World::end_event() {
    if (event == Event::None) return;
    regrow_mult = water_mult = 1.0;
    env.temp = env.temp_base;
    ponds = ponds_base;
    event = Event::None;
}

void World::events() {
    if (event != Event::None) {
        if (--event_ticks <= 0) end_event();
    } else if (!arena && rnd() < C::EVENT_CHANCE) start_event();
}

// --- COMPORTAMENTI SOCIALI (ogni ENV_UPDATE_EVERY tick) -----------------------------------------

void World::social(Bacterium &b) {
    // IMITAZIONE: un giovane copia un po' il cervello del vicino più in forma
    if (b.age < C::IMITATE_AGE && !b.crowd.empty() && rnd() < C::IMITATE_CHANCE) {
        const Bacterium *best = nullptr;
        double best_f = b.energy / b.max_energy() + 0.1;
        for (const Bacterium *o : b.crowd)
            if (o->predator() == b.predator() && o->alive && !o->dormant && o->energy / o->max_energy() > best_f) {
                best = o;
                best_f = o->energy / o->max_energy();
            }
        if (best) {
            b.genome->brain.imitate(best->genome->brain, C::IMITATE_RATE);
            imitations++;
            if (b.age < 2 * C::ENV_UPDATE_EVERY + 1 || rnd() < 0.1)
                b.log(tick, fmt("imita il vicino #%d, più in forma", best->id));
        }
    }
    // INGANNO: sul cibo e con tanti vicini, un bugiardo lancia un falso allarme
    if (!b.predator() && !b.liar && b.neighbors >= 2 && b.food_prev > C::DECEIT_FOOD &&
        rnd() < C::DECEIT_RATE * b.gene(G_deceit)) {
        b.liar = I(3 * C::ENV_UPDATE_EVERY);
        b.log(tick, "lancia un falso allarme per restare solo sul cibo");
        const double a = uniform(0, TAU);
        b.alarm_x = b.x + std::cos(a) * 25;
        b.alarm_y = b.y + std::sin(a) * 25;
        false_alarms++;
    }
    social_more(b);
}

// Le altre idee "sociali": gioco, cultura, specializzazione, scambio, costruzione
void World::social_more(Bacterium &b) {
    // GIOCO: un giovane vicino a un adulto parente si allena al sicuro
    b.playing = false;
    if (b.age < C::PLAY_AGE)
        for (const Bacterium *o : b.crowd)
            if (o->age > C::PLAY_AGE && o->alive && o->is_kin(b) &&
                (o->x - b.x) * (o->x - b.x) + (o->y - b.y) * (o->y - b.y) < C::PLAY_RADIUS * C::PLAY_RADIUS) {
                b.playing = true;
                break;
            }
    // CULTURA: un adulto insegna a un giovane vicino quello che ha imparato
    if (b.age > C::TEACH_AGE && !b.crowd.empty() && b.energy > 0.5 * b.max_energy() && rnd() < C::TEACH_CHANCE) {
        std::vector<Bacterium *> young;
        for (Bacterium *o : b.crowd)
            if (o->age < C::IMITATE_AGE && o->predator() == b.predator() && o->alive && !o->dormant) young.push_back(o);
        if (!young.empty()) {
            Bacterium *o = choice(young);
            o->genome->brain.learn_from(b.genome->brain, C::TEACH_RATE);
            teachings++;
            if (rnd() < 0.2) o->log(tick, fmt("impara da #%d", b.id));
        }
    }
    if (b.predator()) return;
    // SPECIALIZZAZIONE nel biofilm: ruolo scelto dal bisogno e dalla casta
    if (b.biofilm) {
        const double c = b.gene(G_caste), ef = b.energy / b.max_energy(), danger = std::max(b.fear, b.alarm);
        const double forager = (1.0 - c) * (0.5 + b.hunger), breeder = (1.0 - std::fabs(c - 0.5) * 2) * (0.5 + ef),
                     defender = c * (0.3 + 2 * danger);
        Role role = Role::Forager;
        if (breeder > forager) role = Role::Breeder;
        if (defender > std::max(forager, breeder)) role = Role::Defender;
        if (role != b.role) b.log(tick, fmt("nel biofilm fa il %s", role_name(role)));
        b.role = role;
    } else b.role = Role::None;
    // TRADIZIONE e SCAMBIO: chi sa dove c'è cibo lo racconta ai parenti gratis;
    // agli altri lo vende (e diventano alleati)
    if (!b.food_mem && b.hunger > C::TRADE_HUNGER && b.energy > 2 * C::TRADE_PRICE)
        for (Bacterium *o : b.crowd) {
            if (o->predator() || !o->food_mem || !o->alive || o->dormant) continue;
            if (o->is_kin(b)) {
                if (rnd() < C::PLACE_SHARE * C::ENV_UPDATE_EVERY) {
                    b.food_mem = o->food_mem;
                    b.log(tick, fmt("il parente #%d gli racconta dove c'è cibo", o->id));
                }
                break;
            }
            b.energy -= C::TRADE_PRICE;
            o->energy = std::min(o->max_energy(), o->energy + C::TRADE_PRICE);
            b.food_mem = o->food_mem;
            auto befriend = [](Bacterium &x, int id) {
                if (has_ally(x, id)) return;
                x.allies.push_back(id);
                if (x.allies.size() > C::ALLY_MAX) x.allies.erase(x.allies.begin());
            };
            befriend(b, o->id);
            befriend(*o, b.id);
            trades++;
            b.log(tick, fmt("compra da #%d la posizione del cibo: alleati", o->id));
            break;
        }
    if (b.gene(G_builder) > 0.5 && rnd() < C::BUILD_CHANCE) build_or_farm(b);
}

// COSTRUZIONE (solo chi ha il gene del costruttore)
void World::build_or_farm(Bacterium &b) {
    if (b.threat && b.energy > 3 * C::BUILD_COST) {
        // muro di matrice tra sé e il carnivoro
        const double dx = b.threat->x - b.x, dy = b.threat->y - b.y, d = std::hypot(dx, dy) + 1e-6;
        if (build_wall(b.x + dx / d * C::BUILD_DIST, b.y + dy / d * C::BUILD_DIST)) {
            b.energy -= C::BUILD_COST;
            b.log(tick, "costruisce un muro contro il carnivoro");
        }
    } else if (b.energy > C::FARM_ENERGY * b.max_energy() && farms.size() < C::FARM_LIMIT &&
               food_at(b.x, b.y) < C::FARM_FOOD && env.chemo_at(b.x, b.y) > C::FARM_NEAR) {
        const int c = cell_i(b.x) * gh + cell_j(b.y);
        if (farms.count(c) || walls.a[c]) return;
        farms[c] = tick + I(C::FARM_TICKS);
        farms_sown++;
        b.energy -= C::FARM_COST;
        b.log(tick, "semina un orto");
    }
}

// Un pezzo di muro di matrice che dura BUILD_WALL_TICKS
bool World::build_wall(double x, double y) {
    if (x < 0 || x >= C::WORLD_W || y < 0 || y >= C::WORLD_H) return false;
    const int c = cell_i(x) * gh + cell_j(y);
    if (walls.a[c] || in_pond(x, y)) return false;
    walls.a[c] = 1;
    has_walls = walls_dirty = true;
    built[c] = tick + I(C::BUILD_WALL_TICKS);
    walls_built++;
    return true;
}

// Muri costruiti che si sgretolano e orti che crescono
void World::constructions() {
    for (auto it = built.begin(); it != built.end();)
        if (it->second <= tick) {
            walls.a[it->first] = 0;
            walls_dirty = true;
            it = built.erase(it);
        } else ++it;
    if (walls_dirty) {
        has_walls = walls.any();
        walls_version++;
        walls_dirty = false;
    }
    for (auto it = farms.begin(); it != farms.end();)
        if (it->second <= tick) it = farms.erase(it);
        else {
            double &f = food.a[it->first];
            if (f < C::FARM_MAX) f = std::min(C::FARM_MAX, f + C::FARM_GROW * C::FOOD_UPDATE_EVERY);
            food_dirty = true;
            ++it;
        }
}

// INDICE DI INTELLIGENZA: quattro misure del comportamento, confrontate con la
// prima misura (= 100):
//   cibo        energia ricavata dal cibo per vegetariano per tick
//   fuga        carnivori avvistati per ogni vegetariano mangiato
//   caccia      prede per carnivoro per 1000 tick
//   previsione  1 − sorpresa media
void World::measure_iq() {
    int veg = 0;
    double surprise = 0;
    for (auto &b : bacteria) {
        veg += !b->predator();
        surprise += b->surprise;
    }
    const int n = static_cast<int>(bacteria.size()), carn = n - veg;
    const IqMark now{iq_food, deaths.get("predato"), double(sound_events.alarms), tick}, last = iq_mark;
    const bool first = !has_iq_mark;
    iq_mark = now;
    has_iq_mark = true;
    iq_food = 0;
    if (first || !veg) return;
    const double dt = std::max(1, now.tick - last.tick), eaten = now.eaten - last.eaten;
    const std::array<double, 4> parts = {now.food / dt / veg, (now.alarms - last.alarms + 1) / (eaten + 1),
                                         eaten / dt / std::max(1, carn) * 1000,
                                         std::max(0.0, 1.0 - C::SURPRISE_SCALE * surprise / n)};
    if (!has_iq_base) {
        if (carn && eaten > 0) {                   // serve una base con un po' di caccia
            iq_base = parts;
            has_iq_base = true;
        }
        return;
    }
    double sum = 0;
    for (int k = 0; k < 4; k++) sum += iq_parts[k] = iq_base[k] > 1e-9 ? std::min(3.0, parts[k] / iq_base[k]) : 1.0;
    iq = 100.0 * sum / 4;
}

// ONNIVORI: un piccolo gruppo di una specie nuova arriva da fuori, sul bordo
// dell'oasi con più prede. Se si estinguono, più tardi ne arriva un altro.
void World::omnivores_arrive() {
    if (arena || C::OMNI_FOUNDERS < 1) return;
    for (auto &b : bacteria)
        if (b->omnivore()) {
            omni_next = tick + I(C::OMNI_RETURN);
            return;
        }
    if (tick < omni_next) return;
    const OasisInfo *best = nullptr;
    for (const OasisInfo &o : oasis_info)
        if (o.veg > 0 && (!best || o.veg > best->veg)) best = &o;
    if (!best) return;
    // sul bordo, dalla parte da cui non c'è un fiume in mezzo
    double cx = best->x, cy = best->y;
    const double from = uniform(0, TAU);
    for (int k = 0; k < 16; k++) {
        const double a = from + k * TAU / 16;
        bool dry = true;
        for (double d = 0; d <= C::OMNI_ARRIVE_DIST + 120; d += C::FOOD_CELL)
            dry = dry && !river_at(best->x + std::cos(a) * d, best->y + std::sin(a) * d);
        if (!dry) continue;
        cx += std::cos(a) * C::OMNI_ARRIVE_DIST;
        cy += std::sin(a) * C::OMNI_ARRIVE_DIST;
        break;
    }
    const Colony &col = colonies.found(rnd(), "onnivora");
    const int id = col.id;
    int species = 0;
    for (int n = 0; n < C::OMNI_FOUNDERS; n++) {
        const double a = uniform(0, TAU), d = uniform(0, 120);
        const double x = clamp(cx + std::cos(a) * d, 10, C::WORLD_W - 10);
        const double y = clamp(cy + std::sin(a) * d, 10, C::WORLD_H - 10);
        auto g = std::make_shared<Genome>(Genome::founder());
        g->predator = g->omnivore = true;
        g->genes[G_diet] = uniform(0, 0.2);        // soprattutto cacciatori
        g->genes[G_hue] = pymod(colonies.list[id].hue + gauss(0, 0.01), 1.0);
        auto b = std::make_shared<Bacterium>(x, y, g, C::START_ENERGY, C::MIN_RADIUS * 1.5);
        b->colony = id;
        if (species) b->species = species;
        else species = tree.new_species(*b, 0, tick);
        b->log(tick, "arriva da fuori: è un onnivoro");
        bacteria.push_back(b);
    }
    Species *s = tree.find(species);
    s->total = I(C::OMNI_FOUNDERS);
    s->colony = id;
    colonies.list[id].total = I(C::OMNI_FOUNDERS);
    colonies.note(fmt("arrivano %d onnivori: la colonia %s", I(C::OMNI_FOUNDERS), colonies.name(id).c_str()));
}

// --- UN PASSO DI SIMULAZIONE ---------------------------------------------------------------------

void World::step() {
    tick++;
    if (tick % 4 == 1) update_scents();            // gli odori cambiano lentamente
    if (tick % I(C::ENV_UPDATE_EVERY) == 1 || tick == 1) {
        env.update();                              // campi chimici ed effetti sui batteri
        tree.count(bacteria, tick);
    }
    think_and_act();
    neighbors_and_push();
    multicell.step();                              // CORPI: cellule legate
    if (tick % I(C::EYES_EVERY) == 0) eyes();
    if (C::SOFT_BODIES)
        parallel(bacteria.size(), 256, [&](size_t from, size_t to) {
            for (size_t k = from; k < to; k++) bacteria[k]->soften();      // CORPI MORBIDI
        });
    carnivores_and_corpses();
    carnivore_radio();
    protozoa.step();                               // PREDATORI ESTERNI
    natura.step();                                 // BDELLOVIBRIO
    currents.step();                               // ACQUA: correnti, vortici, scie
    elastic.step();                                // CIBO ELASTICO
    vegetarian_alarm();
    graveyard.emplace_back();
    if (graveyard.size() > 4) graveyard.pop_front();
    births_and_deaths();
    if (tick % I(C::FOOD_UPDATE_EVERY) == 0) {
        regrow();
        for (int c : river_cells) food.a[c] = 0.0; // nel fiume il cibo è portato via
        constructions();
    }
    if (tick % I(C::IQ_EVERY) == 0) measure_iq();
    if (tick % I(C::COLONY_EVERY) == 0) {
        colonies.update();
        natura.observe();
    }
    if (tick % I(C::FOOD_UPDATE_EVERY) == 0) omnivores_arrive();
    age_corpses();
    events();
    missions.step();
    if (tick % I(C::HISTORY_EVERY) == 0) record_history();
}

// Quello che il pensiero lascia nel batterio: memoria, traccia per imparare, previsioni
void World::absorb(Bacterium &b, const Pass &p) {
    const Thought &t = p.thought;
    Brain &br = b.genome->brain;
    for (int m = 0; m < 2; m++) b.mem[m] = t.hidden[MEM_NEURONS[m]];   // MEMORIA a breve termine
    std::copy(std::begin(t.cells), std::end(t.cells), b.cells);
    b.focus = t.focus;
    std::copy(std::begin(p.x), std::end(p.x), b.last_x);               // per disegnare il cervello
    std::copy(std::begin(t.hidden), std::end(t.hidden), b.last_h);
    b.has_last = true;
    if (!b.has_trace) b.trace = {};
    b.has_trace = true;
    for (int o = 0; o < N_OUT; o++)            // traccia: variazione × neurone
        for (int h = 0; h < N_HID; h++) b.trace[o][h] += p.noise[o] * t.hidden[h];
    // PREVEDERE IL FUTURO: confronta i sensi di adesso con quelli previsti al
    // tick prima; l'errore è la sorpresa e insegna a prevedere
    if (b.has_pred) {
        double surprise = 0;
        for (int i = 0; i < N_PRED; i++) {
            const double err = p.x[PREDICT[i]] - b.pred[i];
            surprise += std::fabs(err) / N_PRED;
            for (int h = 0; h < N_HID; h++) br.w3[i][h] += C::PREDICT_RATE * err * b.h_prev[h];
        }
        b.surprise += C::SURPRISE_SMOOTH * (surprise - b.surprise);
    }
    for (int i = 0; i < N_PRED; i++) {
        b.pred[i] = 0;
        for (int h = 0; h < N_HID; h++) b.pred[i] += br.w3[i][h] * t.hidden[h];
    }
    std::copy(std::begin(t.hidden), std::end(t.hidden), b.h_prev);
    b.has_pred = true;
}

// 1) tutti percepiscono, 2) tutti i cervelli pensano, 3) tutti agiscono
void World::think_and_act() {
    const size_t n = bacteria.size();
    if (passes.size() < n) passes.resize(n + n / 2);
    const size_t grain = arena ? n + 1 : 64;       // (nell'arena i compagni di squadra hanno lo stesso cervello)
    parallel(n, grain, [&](size_t from, size_t to) {
        for (size_t k = from; k < to; k++) bacteria[k]->sense(*this, passes[k].x);
    });
    // APPRENDIMENTO: ognuno prova piccole variazioni sulle uscite (chi GIOCA di più)
    parallel(n, grain, [&](size_t from, size_t to) {
        RngState dice = rng_ahead(from * N_OUT * 2);           // (ogni variazione usa due numeri a caso)
        for (size_t k = from; k < to; k++) {
            for (double &v : passes[k].noise) v = gauss(0.0, C::LEARN_NOISE, dice);
            if (bacteria[k]->playing)
                for (double &v : passes[k].noise) v *= C::PLAY_NOISE;
            think(bacteria[k]->genome->brain, passes[k].x, passes[k].noise, passes[k].thought);
            absorb(*bacteria[k], passes[k]);
        }
    });
    rng = rng_ahead(n * N_OUT * 2);
    const bool learn_now = tick % I(C::LEARN_EVERY) == 0;
    for (size_t k = 0; k < n; k++) {
        Bacterium &b = *bacteria[k];
        b.step(*this, passes[k].thought.out);
        if (!learn_now) continue;
        if (!b.dormant && b.alive) {
            // ricompensa = energia guadagnata rispetto al solito, più un premio per
            // la sorpresa (CURIOSITÀ INTRINSECA)
            const double r = (b.energy - b.learn_energy) / C::LEARN_EVERY + C::SURPRISE_REWARD * b.surprise;
            const double adv = r - b.learn_base;
            b.genome->brain.learn(b.trace, adv);
            b.remember(adv, b.trace);              // SONNO: tiene i momenti importanti
            b.learn_base += 0.1 * (r - b.learn_base);
        }
        b.has_trace = false;
        b.learn_energy = b.energy;
    }
}

void World::births_and_deaths() {
    std::vector<BacteriumPtr> survivors;
    survivors.reserve(bacteria.size() + 64);
    size_t population = bacteria.size();
    for (BacteriumPtr &p : bacteria) {
        Bacterium &b = *p;
        if (!b.alive) {
            on_death(b);
            population--;
            graveyard.back().push_back(p);
            continue;
        }
        // (una parte dei posti resta ai carnivori)
        if (!b.can_divide() || population >= max_bacteria() * (b.predator() ? 1.0 : C::VEG_POP_CAP)) {
            b.pinch = std::max(0.0, b.pinch - 1);  // ci ripensa: la strozzatura si riapre
            survivors.push_back(p);
            continue;
        }
        if (C::SOFT_BODIES && ++b.pinch < C::DIVIDE_TICKS) {       // si sta strozzando in due
            survivors.push_back(p);
            continue;
        }
        const bool starving = food_at(b.x, b.y) < C::STARVATION_FOOD;
        const bool hard = b.predator() && prey_at(b.x, b.y) < C::CANNIBAL_PREY_SCARCE;
        auto daughters = b.divide(starving, hard);
        b.daughters.assign(daughters.begin(), daughters.end());
        if (C::SOFT_BODIES)                        // appena staccate, la membrana si richiude e vibra
            for (auto &d : daughters) d->dent(d->heading + PI, 0.3);
        if (b.mate) colonies.hybrid(*daughters[0], *b.mate);       // INCROCIO: una figlia nasce ibrida
        if (b.neighbors >= C::DISPERSAL_CROWD && !b.crowd.empty()) {
            // DISPERSIONE: nate in mezzo alla folla, partono dalla parte opposta
            double mx = 0, my = 0;
            for (const Bacterium *o : b.crowd) {
                mx += o->x;
                my += o->y;
            }
            const double away = std::atan2(b.y - my / b.crowd.size(), b.x - mx / b.crowd.size());
            for (auto &d : daughters) d->heading = away + uniform(-0.6, 0.6);
        }
        b.log(tick, fmt("si divide: figlie #%d e #%d", daughters[0]->id, daughters[1]->id));
        sound_events.divisions++;
        multicell.divide(b, daughters);
        for (auto &d : daughters) symbiosis.inherit(b, *d);
        for (auto &d : daughters) {
            d->log(tick, fmt("nasce da #%d (generazione %d)", b.id, d->generation));
            if (tree.check(*d, tick)) d->log(tick, fmt("fonda una specie nuova: S%d", d->species));
            predators_born += d->predator() && !b.predator();
            survivors.push_back(d);
        }
        births += 2;
        population++;
        graveyard.back().push_back(p);
    }
    bacteria = std::move(survivors);
}

void World::on_death(Bacterium &b) {
    deaths.add(b.cause);
    bio.on_death(b);                               // SEGNALI DI MORTE
    b.log(tick, "muore: " + b.cause);
    sound_events.deaths++;
    if (b.cause == "predato" && b.predator()) cannibalized++;
    // mangiato: niente cadavere, l'energia è andata al predatore
    if (b.cause != "predato" && b.cause != "protozoo" && b.cause != "ospite")
        corpses.push_back(std::make_shared<Corpse>(b));
}

void World::age_corpses() {
    std::vector<std::shared_ptr<Corpse>> keep;
    keep.reserve(corpses.size());
    for (auto &c : corpses) {
        c->ticks--;
        if (c->energy > 0.5 && c->ticks > 0) {
            keep.push_back(c);
            continue;
        }
        if (c->energy <= 0.5) corpses_eaten++;     // mangiato tutto dai saprofagi
        else decompose(*c);                        // scaduto: torna nutriente
        graveyard.back().push_back(c);
    }
    corpses = std::move(keep);
}

// Riciclo: quel che resta del corpo torna nutriente nelle celle intorno, con
// azoto e ferro
void World::decompose(const Corpse &c) {
    const CellPos e = env.cell(c.x, c.y);
    natura.nitrogen(e.i, e.j) = std::min(1.0, natura.nitrogen(e.i, e.j) + C::CORPSE_N);
    bio.iron(e.i, e.j) = std::min(1.0, bio.iron(e.i, e.j) + C::CORPSE_IRON);
    const int ci = cell_i(c.x), cj = cell_j(c.y);
    const int i0 = std::max(ci - 1, 0), i1 = std::min(ci + 2, gw), j0 = std::max(cj - 1, 0), j1 = std::min(cj + 2, gh);
    const double nutrient = C::DEATH_RECYCLE * c.radius * c.radius / 20.0 * (c.energy / c.energy0);
    const double add = nutrient / ((i1 - i0) * (j1 - j0)) / food_area();
    for (int i = i0; i < i1; i++)
        for (int j = j0; j < j1; j++) food(i, j) = clamp(food(i, j) + add, 0, C::FOOD_MAX);
}

// --- UTILITÀ -------------------------------------------------------------------------------------

void World::spawn(double x, double y) {
    if (bacteria.size() >= max_bacteria()) return;
    auto b = std::make_shared<Bacterium>(x, y);
    tree.check(*b, tick);                          // un ceppo nuovo è una specie nuova
    bacteria.push_back(b);
}

BacteriumPtr World::bacterium_at(double x, double y, double tolerance) const {
    BacteriumPtr best;
    double best_d = tolerance * tolerance;
    for (auto &b : bacteria) {
        const double d = (b->x - x) * (b->x - x) + (b->y - y) * (b->y - y);
        if (d < std::max(best_d, b->radius * b->radius)) {
            best = b;
            best_d = d;
        }
    }
    return best;
}

// ALLEVAMENTO (selezione artificiale con il mouse). Premio: tanta energia e taglia
// da divisione, così fa figli presto.
void World::reward(Bacterium &b) {
    b.energy = std::min(b.max_energy(), b.energy + C::BREED_REWARD * b.max_energy());
    b.radius = std::max(b.radius, b.gene(G_division_size));
    b.cooldown = 0;
    b.favored++;
    b.log(tick, "premiato dall'allevatore");
}
void World::punish(Bacterium &b) {
    b.energy *= 1.0 - C::BREED_PUNISH;
    b.favored--;
    b.log(tick, "punito dall'allevatore");
}

// --- STATISTICHE -----------------------------------------------------------------------------------

Stats World::stats() const {
    Stats s;
    const double n = bacteria.size(), one = std::max(1.0, n);
    s.popolazione = n;
    s.tick = tick;
    s.nascite = births;
    s.morti_fame = deaths.get("fame");
    s.morti_vecchiaia = deaths.get("vecchiaia");
    s.morti_predati = deaths.get("predato");
    s.morti_sete = deaths.get("sete");
    s.morti_tossine = deaths.get("tossine");
    s.morti_rifiuti = deaths.get("rifiuti");
    s.morti_fagi = deaths.get("fago");
    s.morti_batteriocine = deaths.get("batteriocine");
    s.annegati = deaths.get("annegato");
    s.non_vitali = deaths.get("non vitale");
    for (auto &p : bacteria) {
        const Bacterium &b = *p;
        const bool pred = b.predator();
        s.vegetariani += !pred;
        s.onnivori += b.omnivore();                // (contati a parte: non sono tra i carnivori)
        s.al_pascolo += b.grazing;
        s.carnivori += pred && !b.omnivore();
        s.predatori += pred && !b.scavenger() && !b.omnivore();
        s.saprofagi += b.scavenger() && !b.omnivore();
        s.cannibali += b.cannibal();
        s.in_allarme += !pred && b.alarm >= C::ALARM_MIN;
        s.assetati += b.water < C::WATER_SEEK;
        s.letargo += b.dormant && !b.spore;
        s.a_riposo += b.resting;
        s.biofilm += b.biofilm;
        s.quorum += b.quorum;
        s.spore += b.spore;
        s.infetti += b.infected != 0;
        s.esploratori += b.explore != 0;
        s.vedette += b.is_sentinel();
        s.aggiratori += b.is_flanker();
        s.falchi += b.is_hawk();
        s.finti_morti += b.feign != 0;
        s.appostati += b.lurking;
        s.trappole += b.is_trapper();
        s.con_piano += b.plan.has_value();
        s.parlanti += b.voice != 0;
        s.giocano += b.playing;
        s.difensori += b.role == Role::Defender;
        s.raccoglitori += b.role == Role::Forager;
        s.riproduttori += b.role == Role::Breeder;
        s.con_mappa += b.food_mem.has_value();
        s.persistenti += b.persister != 0;
        s.filamenti += b.filament != 0;
        s.sciamatori += b.swarmer;
        s.fotosintetici += b.gene(G_photo) > 0.5;
        s.aerobi += b.gene(G_aerobic) > 0.5;
        s.con_crispr += b.crispr;
        s.shock_termico += b.heat_shock;
        s.cacciatori += !pred && b.gene(G_hunter) >= C::HUNTER_MIN;
        s.nuotatori += b.swim_power() >= C::SWIM_SAFE;
        s.in_acqua += b.river_in.has_value();
        s.bdelloplasti += b.bdello != 0;
        s.lisogeni += b.prophage;
        s.gram_pos += b.gene(G_gram) >= C::GRAM_POSITIVE;
        s.capsulati += b.gene(G_capsule) >= 0.5;
        s.fase_stazionaria += b.rpos;
        s.sorpresa_media += b.surprise / one;
        s.cultura += b.genome->brain.culture() / one;
        s.neuroni_medi += b.genome->brain.neurons() / one;
        s.connessioni_medie += b.genome->brain.size / one;
        s.riserva_media += b.reserve / one;
        s.energia_media += b.energy / one;
        s.gen_max = std::max(s.gen_max, double(b.generation));
        for (int g = 0; g < N_GENES; g++) s.genes[g] += b.genome->genes[g];
        for (int t = 0; t < N_TRAITS; t++) s.traits[t] += b.genome->traits[t] / one;
        const Bacterium::Shape shape = b.shape();
        s.sfere += shape == Bacterium::Sphere;
        s.spirali += shape == Bacterium::Spiral;
        s.bastoncini += shape == Bacterium::Rod;
        s.bastoncini_lunghi += shape == Bacterium::LongRod;
        s.nel_fango += b.ground == G_MUD;
        s.nel_gel += b.ground == G_GEL;
        s.nei_cunicoli += b.ground == G_CAVE;
        s.in_divisione += b.pinch > 0;
        const Point water = currents.at(b.x, b.y);
        const double water_speed = std::hypot(water.x, water.y);
        if (C::SYMBIOSIS && !pred) {
            const int need = Symbiosis::needs(b);
            (need ? s.dipendenti : s.autonomi)++;
            s.carenti += b.nourished < C::SYMB_CRITICAL;
            for (const Bacterium *o : b.crowd)
                if (o->alive && Symbiosis::partners(b, *o)) {
                    s.in_simbiosi++;
                    break;
                }
        }
        s.multicellulari += b.body_size >= 3;
        s.soma += b.soma;
        s.nella_corrente += water_speed > 0.1;
        s.corrente_media += water_speed / one;
        if (!pred)
            for (int k = 0; k < 3; k++) s.gusto[k] += b.pref[k];
    }
    for (double &g : s.genes) g /= one;
    for (double &g : s.gusto) g /= std::max(1.0, s.vegetariani);
    s.granuli_portati = currents.grains;
    s.gemme = multicell.buds;
    for (const Multicell::Organism &o : multicell.organisms) {
        s.organismi += o.cells.size() >= 3;
        s.corpo_max = std::max(s.corpo_max, static_cast<double>(o.cells.size()));
    }
    s.geni_scambiati = env.hgt;
    s.falsi_allarmi = false_alarms;
    s.imitazioni = imitations;
    s.dono_parenti = kin_shared;
    s.lotte = fights;
    s.cessioni = yields;
    s.smascherati = unmasked;
    s.catture_agguato = traps;
    s.qi = iq;
    s.scambi = trades;
    s.lezioni = teachings;
    s.muri_costruiti = built.size();
    s.orti = farms.size();
    s.specie_vive = tree.alive_count();
    s.specie_totali = tree.list.size();
    s.carnivori_mangiati = cannibalized;
    s.cadaveri = corpses.size();
    s.cadaveri_mangiati = corpses_eaten;
    s.carnivori_nati = predators_born;
    s.cibo = food.sum() * food_area();
    s.colonie_vive = colonies.alive_count();
    s.colonie_totali = colonies.list.size();
    s.ibridi = colonies.hybrids;
    s.incroci = colonies.conjugations;
    s.alleanze = colonies.count_relations(Relation::Ally);
    s.guerre = colonies.count_relations(Relation::War);
    s.ossigeno = bio.oxygen.sum() / bio.oxygen.size();
    s.acetato = bio.acetate.sum();
    s.luce = bio.light;
    s.stagione = bio.season_name();
    s.trasduzioni = env.transductions;
    s.protozoi = protozoa.list.size();
    s.protozoi_arrivati = protozoa.arrived;
    s.mangiati_protozoi = protozoa.bacteria_eaten;
    s.protozoi_uccisi = protozoa.killed_by_hunters;
    s.attraversamenti = river_crossings;
    s.bdellovibrio = natura.bdellos.size();
    s.diversita = natura.shannon;
    s.azoto = natura.nitrogen.sum() / natura.nitrogen.size();
    for (const Oasis &o : oases) s.oasi_tipo[o.kind]++;
    return s;
}

// Colonne dello storico, oltre al QI e ai geni
static const struct {
    const char *name;
    double Stats::*field;
} HISTORY_STATS[] = {
#define COL(x) {#x, &Stats::x}
    COL(vegetariani),    COL(carnivori),   COL(cannibali),         COL(specie_vive), COL(cibo),
    COL(letargo),        COL(spore),       COL(biofilm),           COL(infetti),     COL(vedette),
    COL(aggiratori),     COL(neuroni_medi), COL(colonie_vive),     COL(protozoi),    COL(cacciatori),
    COL(nuotatori),      COL(annegati),    COL(ibridi),            COL(attraversamenti), COL(mangiati_protozoi),
    COL(persistenti),    COL(filamenti),   COL(sciamatori),        COL(fotosintetici), COL(aerobi),
    COL(con_crispr),     COL(ossigeno),    COL(luce),              COL(bdellovibrio), COL(lisogeni),
    COL(diversita),      COL(gram_pos),    COL(capsulati),         COL(fase_stazionaria), COL(onnivori),
    COL(sfere),          COL(bastoncini),  COL(bastoncini_lunghi), COL(spirali),     COL(nei_cunicoli),
    COL(nella_corrente), COL(dipendenti),  COL(in_simbiosi),
    COL(multicellulari), COL(organismi),   COL(corpo_max),
#undef COL
};

const std::vector<std::string> &history_columns() {
    static const std::vector<std::string> names = [] {
        std::vector<std::string> v;
        for (auto &c : HISTORY_STATS) v.push_back(c.name);
        v.push_back("qi");
        for (int g = 0; g < N_GENES; g++)
            if (g != G_hue) v.push_back(std::string("gene_") + GENES[g].name);
        for (const TraitInfo &t : TRAITS) v.push_back(std::string("tratto_") + t.name);
        return v;
    }();
    return names;
}

int history_column(const std::string &name) {
    const auto &v = history_columns();
    auto it = std::find(v.begin(), v.end(), name);
    return it == v.end() ? -1 : static_cast<int>(it - v.begin());
}

void World::record_history() {
    const Stats s = stats();
    HistoryRow row;
    row.tick = tick;
    for (auto &c : HISTORY_STATS) row.values.push_back(static_cast<float>(s.*(c.field)));
    row.values.push_back(static_cast<float>(iq < 0 ? 100.0 : iq));
    for (int g = 0; g < N_GENES; g++)
        if (g != G_hue) row.values.push_back(static_cast<float>(s.genes[g]));
    for (double t : s.traits) row.values.push_back(static_cast<float>(t));
    if (regions) {
        row.has_regions = true;
        row.regions = region_counts();
    }
    history_full.push_back(std::move(row));
    while (history_full.size() > C::HISTORY_FULL_LEN) history_full.pop_front();
    history.push_back({s.popolazione, s.cibo, s.carnivori});
    while (history.size() > C::HISTORY_LEN) history.pop_front();
}
