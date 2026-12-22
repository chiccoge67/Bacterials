#include "render.h"

#include <unordered_map>

static constexpr Color PANEL_BG{22, 24, 34}, POP_COLOR{110, 200, 255}, FOOD_COLOR{120, 210, 110},
    SCAV_COLOR{150, 30, 50}, OMNI_COLOR{255, 140, 30}, OMNI_BORDER{120, 255, 110}, CANN_BORDER{255, 215, 60}, CORPSE_COLOR{150, 140, 125}, POND_COLOR{22, 48, 100},
    POND_EDGE{70, 125, 200}, RIVER_COLOR{28, 62, 120}, RIVER_FLOW_COLOR{70, 120, 190}, PROTO_COLOR{120, 95, 150},
    PROTO_INFECTED{95, 120, 110}, PROTO_EDGE{190, 160, 230}, PROTO_NUCLEUS{70, 45, 100},
    PROTO_VACUOLE{170, 150, 90}, BIOFILM_COLOR{38, 66, 44}, WALL_COLOR{120, 120, 130}, FARM_COLOR{90, 120, 40},
    SPORE_COLOR{165, 130, 75}, INFECT_COLOR{200, 90, 240}, BDELLO_COLOR{250, 230, 60}, CAPSULE_COLOR{170, 200, 230},
    WINDOW_BG{8, 10, 16}, WINDOW_EDGE{90, 96, 120}, GRAPH_BG{14, 15, 22}, GRAPH_EDGE{50, 54, 70},
    HYBRID_COLOR{255, 180, 220}, MIND_COLOR{200, 170, 255}, TAG_COLOR{150, 200, 140};
// OCCHI: colore dei raggi per tipo visto (cibo, acqua, compagno, muro, nemico)
static constexpr Color EYE_COLORS[N_EYE_KINDS] = {
    {110, 220, 110}, {90, 160, 255}, {200, 200, 200}, {150, 150, 160}, {255, 70, 60}};

// Tinte dei vegetariani: tutto lo spettro TRANNE i rossi/arancio/rosa, riservati
// ai carnivori. Il gene "hue" (0..1) viene riportato in questo intervallo.
static constexpr double VEG_HUE_MIN = 0.16, VEG_HUE_MAX = 0.80;
static constexpr int FOOD_LEVELS = 12;       // livelli di grandezza dei granuli di cibo

const char *const BRUSH_NAMES[8] = {"nessuno", "oasi", "muro", "acqua", "tossine", "gomma", "premia", "punisci"};
static const char *const OVERLAY_NAMES[static_cast<int>(Overlay::Count)] = {
    "nessuna", "temperatura", "pH", "tossine", "rifiuti", "fagi", "quorum", "nutrienti diffusi",
    "colonie (batteriocine)", "ossigeno", "acetato", "ferro", "segnali di morte", "azoto", "umidità", "sale",
    "vitamine (simbiosi)", "amminoacidi (simbiosi)"};

// --- colori ------------------------------------------------------------------------

static Color hsv(double h, double s, double v) {
    const int i = static_cast<int>(h * 6);
    const double f = h * 6 - i, p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f));
    double r = v, g = t, b = p;
    switch (i % 6) {
        case 1: r = q, g = v, b = p; break;
        case 2: r = p, g = v, b = t; break;
        case 3: r = p, g = q, b = v; break;
        case 4: r = t, g = p, b = v; break;
        case 5: r = v, g = p, b = q; break;
        default: break;
    }
    return {static_cast<int>(r * 255), static_cast<int>(g * 255), static_cast<int>(b * 255)};
}

Color Renderer::veg_color(double hue, double energy_frac) {
    hue = std::nearbyint(hue * 100) / 100;
    return hsv(VEG_HUE_MIN + (VEG_HUE_MAX - VEG_HUE_MIN) * hue, 0.65, 0.45 + 0.55 * energy_frac);
}

static Color body_color(const Bacterium &b) {
    const double ef = std::nearbyint(clamp(b.energy / b.max_energy(), 0.0, 1.0) * 10) / 10;
    if (b.omnivore()) return hsv(0.08, 0.88, 0.55 + 0.45 * ef);      // onnivoro: arancione
    if (b.scavenger()) return hsv(0.97, 0.75, 0.35 + 0.3 * ef);      // saprofago: rosso scuro (bordeaux)
    if (b.predator()) return hsv(0.0, 0.85, 0.5 + 0.5 * ef);         // predatore: rosso vivo
    return Renderer::veg_color(b.gene(G_hue), ef);
}

static Color half(Color c) { return {c.r / 2, c.g / 2, c.b / 2}; }
static Color food_kind_color(int kind) {
    const double *c = C::FOOD_KIND_COLOR + 3 * kind;
    return {I(c[0]), I(c[1]), I(c[2])};
}
static Color blend(Color from, Color to, double k) {
    return {static_cast<int>(from.r + (to.r - from.r) * k), static_cast<int>(from.g + (to.g - from.g) * k),
            static_cast<int>(from.b + (to.b - from.b) * k)};
}

// --- vista (camera), zoom e minimappa ---------------------------------------------------

Renderer::Renderer(Canvas &canvas) : scr(canvas) { center_on(C::WORLD_W / 2, C::WORLD_H / 2); }

void Renderer::center_on(double x, double y) {
    cam_x = x - view_w() / 2;
    cam_y = y - view_h() / 2;
    clamp_view();
}

void Renderer::pan(double dx, double dy) {
    cam_x += dx / zoom;
    cam_y += dy / zoom;
    clamp_view();
}

void Renderer::zoom_at(double factor, double sx, double sy) {
    const Point p = screen_to_world(sx, sy);
    zoom = clamp(zoom * factor, C::ZOOM_MIN, C::ZOOM_MAX);
    cam_x = p.x - sx / zoom;
    cam_y = p.y - sy / zoom;
    clamp_view();
}

void Renderer::clamp_view() {
    auto fit = [](double v, double size, double world) {
        return size >= world ? (world - size) / 2 : clamp(v, 0.0, world - size);
    };
    cam_x = fit(cam_x, view_w(), C::WORLD_W);
    cam_y = fit(cam_y, view_h(), C::WORLD_H);
}

bool Renderer::visible(double x, double y, double extra) const {
    const double m = 120 / zoom + extra;    // margine: disegna anche ciò che sta appena fuori dalla vista
    return x > cam_x - m && x < cam_x + view_w() + m && y > cam_y - m && y < cam_y + view_h() + m;
}

Rect Renderer::minimap_rect() const {
    return {I(C::VIEW_W - C::MINIMAP_W - 10), I(C::VIEW_H - C::MINIMAP_H - 10), I(C::MINIMAP_W), I(C::MINIMAP_H)};
}

Point Renderer::minimap_to_world(int sx, int sy) const {
    const Rect r = minimap_rect();
    return {static_cast<double>(sx - r.x) / r.w * C::WORLD_W, static_cast<double>(sy - r.y) / r.h * C::WORLD_H};
}

void Renderer::draw_minimap(const World &w) {
    const Rect r = minimap_rect();
    // sfondo: il cibo di tutto il campo, ricalcolato ogni tanto
    if (mini.empty() || w.tick - mini_tick >= 30 || w.tick < mini_tick) {
        mini.resize(static_cast<size_t>(r.w) * r.h);
        for (int x = 0; x < r.w; x++)
            for (int y = 0; y < r.h; y++) {
                const int i = x * w.gw / r.w, j = y * w.gh / r.h;
                const Color k = food_kind_color(w.food_kind(i, j));
                const double f = clamp(w.food(i, j) / C::FOOD_MAX, 0, 1);
                auto channel = [&](int from, int to) { return static_cast<int>(from + (to * 0.4 - from) * f); };
                const int ground = w.terrain.kind(i, j);
                const Color c = w.has_rivers && w.river(i, j) ? RIVER_COLOR
                                : ground == G_ROCK || ground == G_CAVE ? Color{100, 96, 92}
                                : ground == G_MUD ? Color{66, 48, 30}
                                : ground == G_GEL ? Color{30, 78, 84}
                                    : Color{channel(10, k.r), channel(12, k.g), channel(18, k.b)};
                mini[static_cast<size_t>(y) * r.w + x] = Canvas::pack(c);
            }
        mini_tick = w.tick;
    }
    for (int y = 0; y < r.h; y++) std::copy_n(&mini[static_cast<size_t>(y) * r.w], r.w, scr.row(r.y + y) + r.x);

    const double sx = r.w / C::WORLD_W, sy = r.h / C::WORLD_H;
    auto at = [&](double v, double scale) { return static_cast<int>(v * scale); };
    for (const Pond &p : w.ponds)
        scr.circle(POND_COLOR, r.x + at(p.x, sx), r.y + at(p.y, sy), std::max(1, at(p.r, sx)));
    const auto &cols = w.colonies.list;
    std::vector<Color> tints;
    for (const Colony &c : cols) tints.push_back(veg_color(c.hue, 1.0));
    for (const auto &b : w.bacteria) {
        // (vegetariani: il colore della loro colonia)
        const Color c = b->cannibal()    ? CANN_BORDER
                        : b->omnivore()  ? OMNI_COLOR
                        : b->scavenger() ? SCAV_COLOR
                        : b->predator()  ? CARN_COLOR
                        : b->colony >= 0 && b->colony < static_cast<int>(tints.size()) ? tints[b->colony]
                                                                                      : VEG_COLOR;
        scr.fill(c, {r.x + at(b->x, sx), r.y + at(b->y, sy), 2, 2});
    }
    for (const Protozoan &p : w.protozoa.list)
        scr.fill(PROTO_EDGE, {r.x + at(p.x, sx) - 1, r.y + at(p.y, sy) - 1, 4, 4});
    if (w.has_walls)
        for (int x = 0; x < r.w; x++)
            for (int y = 0; y < r.h; y++)
                if (const int i = x * w.gw / r.w, j = y * w.gh / r.h; w.walls(i, j) && w.terrain.kind(i, j) != G_ROCK) scr.fill(WALL_COLOR, {r.x + x, r.y + y, 1, 1});
    // la vista attuale
    scr.rect(WHITE, {r.x + at(cam_x, sx), r.y + at(cam_y, sy), std::max(2, at(view_w(), sx)),
                     std::max(2, at(view_h(), sy))});
    scr.rect(WINDOW_EDGE, r);
}

// --- terreno --------------------------------------------------------------------------

Renderer::Cells Renderer::visible_cells(double cell, int gw, int gh, int margin) const {
    Cells c;
    c.i0 = std::max(0, floordiv(cam_x, cell) - margin);
    c.j0 = std::max(0, floordiv(cam_y, cell) - margin);
    c.i1 = std::min(gw, floordiv(cam_x + view_w(), cell) + 1 + margin);
    c.j1 = std::min(gh, floordiv(cam_y + view_h(), cell) + 1 + margin);
    for (int i = c.i0; i <= c.i1; i++) c.x.push_back(static_cast<int>(std::lround((i * cell - cam_x) * zoom)));
    for (int j = c.j0; j <= c.j1; j++) c.y.push_back(static_cast<int>(std::lround((j * cell - cam_y) * zoom)));
    return c;
}

// CIBO: ogni cella mostra un granulo con il colore e la forma del suo tipo, tanto più grande e
// luminoso quanto più nutriente contiene, su un alone scuro. Si disegnano solo
// le celle visibili, alla scala dello zoom.
void Renderer::draw_food(const World &w) {
    const Rect view = view_rect();
    scr.fill(BG, view);
    if (!show_food) return;
    const Cells c = visible_cells(C::FOOD_CELL, w.gw, w.gh);
    if (c.i1 <= c.i0 || c.j1 <= c.j0) return;
    scr.set_clip(view);
    if (std::lround(C::FOOD_CELL * zoom) >= 4) food_grains(w, visible_cells(C::FOOD_CELL, w.gw, w.gh, 1));
    else food_far(w, c);
    scr.clear_clip();
}

// FORME DEI CIBI: il punto (x, y), dal centro del granulo, è dentro la forma?
static bool in_grain(int shape, double x, double y, double rad) {
    if (rad <= 0 || shape < 1 || shape > 3) return std::hypot(x, y) <= rad;      // tondo
    const double u = std::fabs(x) / rad, v = std::fabs(y) / rad;
    switch (shape) {
        case 1:                                                                  // quadrifoglio: 4 foglie e il centro
            return std::hypot(u - 0.49, v - 0.49) <= 0.45 || std::hypot(u, v) <= 0.32;
        case 2: return u * u + v * v / (0.62 * 0.62) <= 0.92;                    // ovale
        default: return v <= 0.82 && 0.866 * u + 0.5 * v <= 0.82;                // esagono
    }
}

void Renderer::food_grains(const World &w, const Cells &c) {
    const int m = static_cast<int>(std::lround(C::FOOD_CELL * zoom));
    // strisce orizzontali (inizio, larghezza) di ogni riga del granulo, per ogni
    // tipo di cibo e livello di grandezza
    struct Span {
        int y, x, w;
    };
    std::vector<Span> spans[3][FOOD_LEVELS];
    const double mid = (m - 1) / 2.0;
    for (int kind = 0; kind < 3; kind++)
        for (int k = 0; k < FOOD_LEVELS; k++) {
            const double rad = m / 2.0 * std::sqrt(static_cast<double>(k) / (FOOD_LEVELS - 1));
            for (int y = 0; y < m; y++)
                for (int x = 0, start = -1; x <= m; x++) {
                    const bool in = x < m && in_grain(I(C::FOOD_SHAPE[kind]), x - mid, y - mid, rad);
                    if (in && start < 0) start = x;
                    if (!in && start >= 0) {
                        spans[kind][k].push_back({y, start, x - start});
                        start = -1;
                    }
                }
        }
    struct Grain {
        Color color;
        int x, y, rows;
        const std::vector<Span> *shape;
    };
    std::vector<Grain> grains;
    for (int i = c.i0; i < c.i1; i++)
        for (int j = c.j0; j < c.j1; j++) {
            const Rect cell{c.x[i - c.i0], c.y[j - c.j0], c.x[i - c.i0 + 1] - c.x[i - c.i0],
                            c.y[j - c.j0 + 1] - c.y[j - c.j0]};
            if (w.has_rivers && w.river(i, j)) {
                scr.fill(RIVER_COLOR, cell);
                continue;
            }
            const double f = clamp(w.food(i, j) / C::FOOD_MAX, 0, 1);
            const Color g = food_kind_color(w.food_kind(i, j));
            double halo[3], grain[3];
            const int base[3] = {BG.r, BG.g, BG.b}, full[3] = {g.r, g.g, g.b};
            for (int k = 0; k < 3; k++) {
                halo[k] = base[k] + (full[k] * 0.27 - base[k]) * 0.9 * f;
                grain[k] = halo[k] + (full[k] - halo[k]) * (0.35 + 0.65 * f);
            }
            if (f > 0) scr.fill({I(halo[0]), I(halo[1]), I(halo[2])}, cell);
            // CIBO ELASTICO: il granulo può essere fuori posto, anche sopra le celle vicine
            const ElasticFood::Shift s = w.elastic.shift(i, j);
            const int dx = static_cast<int>(std::lround(s.x * zoom)), dy = static_cast<int>(std::lround(s.y * zoom));
            grains.push_back({{I(grain[0]), I(grain[1]), I(grain[2])}, cell.x + dx, cell.y + dy,
                              dx || dy ? m : std::min(m, cell.h),
                              &spans[static_cast<int>(w.food_kind(i, j))][static_cast<int>(f * (FOOD_LEVELS - 1) + 0.5)]});
        }
    // i granuli dopo tutti gli aloni, se no l'alone della cella dopo li coprirebbe
    for (const Grain &g : grains)
        for (const Span &p : *g.shape)
            if (p.y < g.rows) scr.fill(g.color, {g.x + p.x, g.y + p.y, p.w, 1});
}

void Renderer::food_far(const World &w, const Cells &c) {
    // un colore per cella; la tabella evita di ricalcolarlo per ogni pixel
    static constexpr int SHADES = 256;
    uint32_t table[3][SHADES];
    for (int k = 0; k < 3; k++) {
        const Color g = food_kind_color(k);
        for (int s = 0; s < SHADES; s++) {
            const double f = static_cast<double>(s) / (SHADES - 1);
            table[k][s] = Canvas::pack({static_cast<int>(BG.r + (g.r * 0.75 - BG.r) * f),
                                        static_cast<int>(BG.g + (g.g * 0.75 - BG.g) * f),
                                        static_cast<int>(BG.b + (g.b * 0.75 - BG.b) * f)});
        }
    }
    const uint32_t river = Canvas::pack(RIVER_COLOR);
    const Rect view = scr.clip();
    const int x0 = std::max(c.x.front(), view.x), x1 = std::min(c.x.back(), view.right());
    const int y0 = std::max(c.y.front(), view.y), y1 = std::min(c.y.back(), view.bottom());
    std::vector<int> col(std::max(0, x1 - x0)), line(std::max(0, y1 - y0));
    for (int x = x0; x < x1; x++)
        col[x - x0] = clampi(floordiv(cam_x + (x + 0.5) / zoom, C::FOOD_CELL), c.i0, c.i1 - 1);
    for (int y = y0; y < y1; y++)
        line[y - y0] = clampi(floordiv(cam_y + (y + 0.5) / zoom, C::FOOD_CELL), c.j0, c.j1 - 1);
    const double scale = (SHADES - 1) / C::FOOD_MAX;
    // a strisce verticali: i campi sono in memoria per colonne
    static constexpr int STRIPE = 16;
    for (int xs = x0; xs < x1; xs += STRIPE)
        for (int y = y0; y < y1; y++) {
            uint32_t *out = scr.row(y);
            const int j = line[y - y0];
            for (int x = xs; x < std::min(xs + STRIPE, x1); x++) {
                const int i = col[x - x0];
                out[x] = w.has_rivers && w.river(i, j)
                             ? river
                             : table[static_cast<int>(w.food_kind(i, j))]
                                    [static_cast<int>(clamp(w.food(i, j) * scale, 0, SHADES - 1))];
            }
        }
}

// --- mappe dell'ambiente ------------------------------------------------------------------

void Renderer::draw_overlay(const World &w) {
    const Environment &env = w.env;
    static constexpr Color BLACK{0, 0, 0};
    // campo da mostrare, valore che vale 1, colori agli estremi, luce sommata o velo
    struct Style {
        const Field *f;
        double full;
        Color low, high;
        bool add;
    } s{nullptr, 1, BLACK, BLACK, true};
    switch (overlay) {
        case Overlay::Temperature: s = {&env.temp, 1, {40, 90, 255}, {255, 60, 30}, false}; break;
        case Overlay::Ph: s = {&env.ph, 1, {255, 200, 0}, {150, 60, 255}, false}; break;
        case Overlay::Toxins: s = {&env.toxin, 5, BLACK, {255, 0, 180}, true}; break;
        case Overlay::Waste: s = {&env.waste, 60, BLACK, {170, 110, 30}, true}; break;
        case Overlay::Phages: s = {&env.phage, 20, BLACK, {200, 90, 255}, true}; break;
        case Overlay::Quorum: s = {&env.signal, 2 * C::QUORUM_THRESHOLD, BLACK, {0, 200, 220}, true}; break;
        case Overlay::Chemo: s = {&env.chemo, C::FOOD_MAX, BLACK, {60, 255, 90}, true}; break;
        case Overlay::Oxygen: s = {&w.bio.oxygen, 1, {40, 0, 30}, {90, 200, 255}, false}; break;
        case Overlay::Acetate: s = {&w.bio.acetate, 3, BLACK, {255, 170, 60}, true}; break;
        case Overlay::Iron: s = {&w.bio.iron, 1, {20, 20, 20}, {200, 90, 50}, false}; break;
        case Overlay::Death: s = {&w.bio.necromone, 3, BLACK, {255, 60, 60}, true}; break;
        case Overlay::Nitrogen: s = {&w.natura.nitrogen, 1, {30, 20, 0}, {120, 230, 255}, false}; break;
        case Overlay::Moisture:
            s = {w.natura.moist_now.size() ? &w.natura.moist_now : &w.natura.moisture, 1, {90, 60, 20},
                 {40, 120, 255}, false};
            break;
        case Overlay::Salt: s = {&w.natura.salt, 1, BLACK, {240, 240, 255}, true}; break;
        case Overlay::Vitamins: s = {&w.symbiosis.pool[Symbiosis::Vitamins], 2, BLACK, {90, 220, 255}, true}; break;
        case Overlay::Aminos: s = {&w.symbiosis.pool[Symbiosis::Aminos], 2, BLACK, {255, 190, 90}, true}; break;
        default: break;
    }
    const Cells c = visible_cells(C::ENV_CELL, env.ew, env.eh);
    const int nx = c.i1 - c.i0, ny = c.j1 - c.j0;
    if (nx <= 0 || ny <= 0) return;
    // colori delle celle visibili
    std::vector<float> grid(static_cast<size_t>(nx) * ny * 3);
    for (int j = 0; j < ny; j++)
        for (int i = 0; i < nx; i++) {
            Color col = BLACK;
            if (s.f) {
                if (s.f->size()) col = blend(s.low, s.high, clamp((*s.f)(c.i0 + i, c.j0 + j) / s.full, 0, 1));
            } else {
                // colonie: quella dominante (batteriocine) in ogni cella
                const auto [id, value] = w.colonies.territory(c.i0 + i, c.j0 + j);
                if (id >= 0) col = blend(BLACK, veg_color(w.colonies.list[id].hue, 1.0), clamp(value / 15, 0, 1) * 0.8);
            }
            float *g = &grid[(static_cast<size_t>(j) * nx + i) * 3];
            g[0] = static_cast<float>(col.r);
            g[1] = static_cast<float>(col.g);
            g[2] = static_cast<float>(col.b);
        }
    // ingrandimento morbido: ogni pixel sfuma tra le 4 celle più vicine
    const Rect view = view_rect();
    const int x0 = std::max(c.x.front(), view.x), x1 = std::min(c.x.back(), view.right());
    const int y0 = std::max(c.y.front(), view.y), y1 = std::min(c.y.back(), view.bottom());
    const double cell = C::ENV_CELL * zoom;
    static constexpr int VEIL = 95;                     // opacità del velo (0..255)
    std::vector<float> line(static_cast<size_t>(nx) * 3);
    for (int y = y0; y < y1; y++) {
        const double v = clamp((y + 0.5 - c.y.front()) / cell - 0.5, 0, ny - 1);
        const int j = std::min(static_cast<int>(v), ny - 1), j2 = std::min(j + 1, ny - 1);
        const float fy = static_cast<float>(v - j);
        for (int k = 0; k < nx * 3; k++) {
            const float a = grid[static_cast<size_t>(j) * nx * 3 + k], b = grid[static_cast<size_t>(j2) * nx * 3 + k];
            line[k] = a + (b - a) * fy;
        }
        uint32_t *out = scr.row(y);
        for (int x = x0; x < x1; x++) {
            const double u = clamp((x + 0.5 - c.x.front()) / cell - 0.5, 0, nx - 1);
            const int i = std::min(static_cast<int>(u), nx - 1), i2 = std::min(i + 1, nx - 1);
            const float fx = static_cast<float>(u - i);
            const float *p = &line[i * 3], *q = &line[i2 * 3];
            const Color col{static_cast<int>(p[0] + (q[0] - p[0]) * fx), static_cast<int>(p[1] + (q[1] - p[1]) * fx),
                            static_cast<int>(p[2] + (q[2] - p[2]) * fx)};
            if (s.add) {
                const uint32_t o = out[x];
                out[x] = Canvas::pack({std::min(255, static_cast<int>(o >> 16 & 255) + col.r),
                                       std::min(255, static_cast<int>(o >> 8 & 255) + col.g),
                                       std::min(255, static_cast<int>(o & 255) + col.b)});
            } else {
                out[x] = mix(out[x], Canvas::pack(col), VEIL);
            }
        }
    }
    scr.text(fmt("Mappa: %s  (T per cambiare)", OVERLAY_NAMES[static_cast<int>(overlay)]), 10, 8, WHITE);
}

// --- campo: acqua, muri, protozoi, cadaveri --------------------------------------------------

void Renderer::draw_waters(const World &w) {
    // POZZE D'ACQUA: dischi azzurri con un bordo più chiaro
    for (const Pond &p : w.ponds) {
        if (!visible(p.x, p.y, p.r)) continue;
        const Point s = to_screen(p.x, p.y);
        const int r = std::max(1, I(p.r * zoom));
        scr.circle(POND_COLOR, I(s.x), I(s.y), r);
        if (r > 4) scr.circle(POND_EDGE, I(s.x), I(s.y), r, std::max(1, I(3 * zoom)));
    }
    // FIUMI: trattini chiari che scorrono con la corrente
    if (!w.has_rivers || zoom <= 0.08) return;
    static constexpr int STEP = 10;                     // un trattino ogni 10 punti (200 px)
    for (const auto &line : w.river_lines)
        for (int k = w.tick / 4 % STEP; k < static_cast<int>(line.size()) - 2; k += STEP) {
            const Point a = line[k], b = line[k + 2];
            if (visible(a.x, a.y))
                scr.line(RIVER_FLOW_COLOR, to_screen(a.x, a.y), to_screen(b.x, b.y), std::max(1, I(2 * zoom)));
        }
}

// CORRENTI: granelli di polvere trascinati dall'acqua (i numeri a caso sono del disegno, non
// della simulazione) e, da vicino, la scia di chi nuota veloce
void Renderer::draw_motes(const World &w) {
    if (C::CURRENTS == 0 || C::CURRENT_MOTES <= 0) return;
    auto random = [&] {
        mote_seed = mote_seed * 1664525u + 1013904223u;
        return (mote_seed >> 8) / 16777216.0;
    };
    const int passed = clampi(w.tick - mote_tick, 0, 40);
    mote_tick = w.tick;
    motes.resize(static_cast<size_t>(C::CURRENT_MOTES), Mote{0, 0, 1, 0});
    const bool bright = lens == Lens::Bright;
    for (Mote &m : motes) {
        if (m.age > m.life || !visible(m.x, m.y, 20)) {    // ne nasce uno nuovo nella vista
            m = {cam_x + random() * view_w(), cam_y + random() * view_h(), 0, I(150 + random() * 350)};
        }
        const Point f = w.currents.at(m.x, m.y);
        m.x += f.x * passed;
        m.y += f.y * passed;
        m.age += std::max(passed, 0);
        const double speed = std::hypot(f.x, f.y);
        if (speed < 0.02) continue;                        // acqua ferma: niente da mostrare
        // la strada degli ultimi tick, più lunga dove l'acqua corre
        const double back = clamp(60 / std::max(0.15, zoom), 40, 300);
        const double fade = std::min({1.0, m.age / 40.0, (m.life - m.age) / 40.0});
        scr.ink(clampi(I(230 * fade * std::min(1.0, 0.3 + speed * 2.5)), 0, 256));
        scr.line(bright ? Color{70, 90, 120} : Color{95, 150, 205}, to_screen(m.x - f.x * back, m.y - f.y * back), to_screen(m.x, m.y));
    }
    if (zoom >= 0.8 && C::WAKE_PULL > 0) {
        scr.ink(70);
        for (const auto &b : w.bacteria) {
            const double speed = std::hypot(b->vx, b->vy);
            if (speed < 0.9 || !visible(b->x, b->y) || b->river_in) continue;
            const double ux = b->vx / speed, uy = b->vy / speed, r = b->radius, len = C::WAKE_LENGTH * std::min(1.0, speed / 2);
            for (int side : {-1, 1})
                scr.line(bright ? Color{70, 90, 120} : Color{130, 180, 225},
                         to_screen(b->x - ux * r - uy * r * 0.8 * side, b->y - uy * r + ux * r * 0.8 * side),
                         to_screen(b->x - ux * len - uy * r * 1.9 * side, b->y - uy * len + ux * r * 1.9 * side));
        }
    }
    scr.ink(256);
}

void Renderer::draw_walls(const World &w) {
    const Cells c = visible_cells(C::FOOD_CELL, w.gw, w.gh);
    for (int i = c.i0; i < c.i1; i++)
        for (int j = c.j0; j < c.j1; j++)
            if (w.walls(i, j) && w.terrain.kind(i, j) != G_ROCK) {     // (le rocce le disegna draw_terrain)
                const int x = c.x[i - c.i0], y = c.y[j - c.j0];
                scr.fill(WALL_COLOR, {x, y, std::max(1, c.x[i - c.i0 + 1] - x), std::max(1, c.y[j - c.j0 + 1] - y)});
            }
}

// TERRENO VARIO: solo dove ci sono chiazze. Ogni pixel sfuma tra le 4 celle più
// vicine, così i bordi sono tondi invece che a scalini.
void Renderer::draw_terrain(const World &w) {
    const Terrain &t = w.terrain;
    if (!t.any) return;
    static const uint32_t PAINT[N_GROUNDS] = {0, Canvas::pack({92, 66, 40}), Canvas::pack({70, 170, 175}),
                                              Canvas::pack({104, 100, 98}), Canvas::pack({26, 24, 26})};
    static constexpr int OPACITY[N_GROUNDS] = {0, 150, 70, 256, 210};
    const Rect view = scr.clip();
    const double n = C::FOOD_CELL;
    auto noise = [](int i, int j) {                // rilievo: un numero fisso per ogni cella (-1..1)
        uint32_t h = static_cast<uint32_t>(i) * 374761393u + static_cast<uint32_t>(j) * 668265263u;
        h = (h ^ (h >> 13)) * 1274126177u;
        return static_cast<double>(h >> 16 & 255) / 127.5 - 1.0;
    };
    for (const Terrain::Patch &p : t.patches) {
        if (!visible(p.x, p.y, p.r)) continue;
        const Point a = to_screen(p.x - p.r, p.y - p.r), b = to_screen(p.x + p.r, p.y + p.r);
        const int x0 = std::max(view.x, I(a.x)), x1 = std::min(view.right(), I(b.x) + 1);
        const int y0 = std::max(view.y, I(a.y)), y1 = std::min(view.bottom(), I(b.y) + 1);
        for (int y = y0; y < y1; y++) {
            uint32_t *out = scr.row(y);
            const double v = (cam_y + (y + 0.5) / zoom) / n - 0.5;
            const int j = clampi(floordiv(v, 1), 0, w.gh - 2);
            const double fy = clamp(v - j, 0, 1);
            for (int x = x0; x < x1; x++) {
                const double u = (cam_x + (x + 0.5) / zoom) / n - 0.5;
                const int i = clampi(floordiv(u, 1), 0, w.gw - 2);
                const unsigned char *c = &t.kind(i, j), *d = c + w.gh;
                if (!(c[0] | c[1] | d[0] | d[1])) continue;
                const double fx = clamp(u - i, 0, 1);
                const double k[4] = {(1 - fx) * (1 - fy), (1 - fx) * fy, fx * (1 - fy), fx * fy};
                double sum[N_GROUNDS] = {};
                sum[c[0]] += k[0], sum[c[1]] += k[1], sum[d[0]] += k[2], sum[d[1]] += k[3];
                // (il cunicolo è scavato: conta insieme alla roccia per il bordo esterno)
                int g = G_PLAIN;
                if (sum[G_ROCK] + sum[G_CAVE] > 0.5) g = sum[G_CAVE] > sum[G_ROCK] ? G_CAVE : G_ROCK;
                else if (sum[G_MUD] > 0.5) g = G_MUD;
                else if (sum[G_GEL] > 0.5) g = G_GEL;
                if (g == G_PLAIN) continue;
                const double bump = noise(i, j) * k[0] + noise(i, j + 1) * k[1] + noise(i + 1, j) * k[2] +
                                    noise(i + 1, j + 1) * k[3];
                uint32_t paint = PAINT[g];
                if (g == G_ROCK) {
                    // più chiara verso la luce (in alto a sinistra), scura sull'orlo
                    const double edge = sum[G_ROCK] < 0.75 ? -0.35 : 0.0;
                    const int s = I(104 * (1 + 0.30 * bump + edge));
                    paint = Canvas::pack({s, I(s * 0.96), I(s * 0.93)});
                }
                const int soft = g == G_ROCK ? 256 : I(OPACITY[g] * (1 + 0.35 * bump) * (g == G_CAVE ? 1 : std::min(1.0, (sum[g] - 0.5) * 4)));
                out[x] = mix(out[x], paint, clampi(soft, 0, 256));
            }
        }
    }
}

void Renderer::draw_protozoa(const World &w) {
    // PROTOZOI: amebe con pseudopodi che si muovono, nucleo e vacuoli
    const double t = w.tick;
    for (const Protozoan &p : w.protozoa.list) {
        const double pr = p.radius();
        if (!visible(p.x, p.y, pr)) continue;
        const Point s = to_screen(p.x, p.y);
        const double r = pr * zoom;
        if (r < 3) {
            scr.circle(PROTO_COLOR, I(s.x), I(s.y), 3);
            continue;
        }
        if (p.cyst) {                                   // CISTI: un guscio rotondo e spesso
            scr.circle(PROTO_INFECTED, I(s.x), I(s.y), I(r * 0.7));
            scr.circle(PROTO_EDGE, I(s.x), I(s.y), I(r * 0.7), std::max(2, I(4 * zoom)));
            continue;
        }
        static constexpr int SIDES = 18;
        std::vector<Point> pts;
        for (int k = 0; k < SIDES; k++) {
            const double th = k * TAU / SIDES;
            const double wave = 1 + 0.16 * std::sin(3 * th + p.phase + t * 0.06) +
                                0.09 * std::sin(5 * th - t * 0.04 + p.phase);
            pts.push_back({s.x + std::cos(th) * r * wave, s.y + std::sin(th) * r * wave});
        }
        scr.polygon(p.infected ? PROTO_INFECTED : PROTO_COLOR, pts);
        scr.polygon(PROTO_EDGE, pts, std::max(1, I(2 * zoom)));
        scr.circle(PROTO_NUCLEUS, I(s.x + r * 0.2), I(s.y - r * 0.15), std::max(2, I(r * 0.28)));
        for (int k = 0; k < std::min(4, p.eaten); k++) {
            const double a = p.phase * 3 + k * 1.7;
            scr.circle(PROTO_VACUOLE, I(s.x + std::cos(a) * r * 0.5), I(s.y + std::sin(a) * r * 0.5),
                       std::max(1, I(r * 0.12)));
        }
        if (p.infected && r > 6)
            for (int k = 0; k < 5; k++) {
                const double a = k * 1.3 + t * 0.02;
                scr.circle({120, 255, 140}, I(s.x + std::cos(a) * r * 0.4), I(s.y + std::sin(a) * r * 0.4),
                           std::max(1, I(r * 0.07)));
            }
    }
}

// Poligono a forma di bastoncello (bacillo) orientato lungo la direzione
static void rod(std::vector<Point> &pts, Point p, double heading, double radius, double stretch = 1.5) {
    static constexpr int SIDES = 14;
    const double ca = std::cos(heading), sa = std::sin(heading);
    pts.clear();
    for (int k = 0; k < SIDES; k++) {
        const double t = TAU * k / SIDES, lx = std::cos(t) * radius * stretch, ly = std::sin(t) * radius;
        pts.push_back({p.x + lx * ca - ly * sa, p.y + lx * sa + ly * ca});
    }
}

// CONTORNO di un batterio: la forma ereditata (sfera, bastoncino, spirale), le
// ammaccature della membrana e la strozzatura di chi si sta dividendo
void Renderer::outline(std::vector<Point> &pts, const Bacterium &b, Point p, double r, double wave) {
    const double pinch = b.pinched(), curl = b.spiral();
    if (!C::SHAPES && !b.wobbling && pinch == 0) {
        rod(pts, p, b.heading, r, b.filament ? 3.0 : 1.5);
        return;
    }
    const double e = C::SHAPES ? b.trait(T_elong) : 0.5;
    double length = e < 0.5 ? 1.22 + 0.56 * e : 1.5 + 1.3 * (e - 0.5);     // 1.22 (sfera) .. 1.5 .. 2.15
    double width = 1.5 / length;                                          // la superficie resta la stessa
    if (curl > 0) {
        length += (2.3 - length) * curl;
        width += (0.55 - width) * curl;
    }
    if (b.filament) length *= 2;
    const int sides = curl > 0 ? 36 : 24;
    const double ca = std::cos(b.heading), sa = std::sin(b.heading), corner = 0.5 + 0.5 * std::min(1.0, 2 * std::fabs(1 - e));
    pts.clear();
    for (int k = 0; k < sides; k++) {
        const double t = TAU * k / sides, ct = std::cos(t), st = std::sin(t);
        // angoli più pieni per i bastoncini lunghi (una capsula più che un'ellisse)
        const double cx = std::copysign(std::pow(std::fabs(ct), corner), ct), sy = std::copysign(std::pow(std::fabs(st), corner), st);
        double lx = cx * length, ly = sy * width;
        const double at = static_cast<double>(k) * Bacterium::SOFT_N / sides;
        const int n = static_cast<int>(at);
        const double f = at - n, dent = b.soft[n] * (1 - f) + b.soft[(n + 1) % Bacterium::SOFT_N] * f;
        lx *= 1 + dent;
        ly *= 1 + dent;
        if (pinch > 0) {
            // si allunga e si strozza nel mezzo, fino a due lobi
            const double mid = lx / (0.42 * length);
            ly *= 1 - 0.92 * pinch * std::exp(-mid * mid);
            lx *= 1 + 0.4 * pinch;
        }
        if (curl > 0) ly += 0.42 * curl * std::sin(lx * 2.9 + wave);       // il corpo si avvita
        pts.push_back({p.x + (lx * ca - ly * sa) * r, p.y + (lx * sa + ly * ca) * r});
    }
}

// FLAGELLI: uno in coda; gli altri si aprono a ventaglio
void Renderer::draw_flagella(const World &w, const Bacterium &b, Point p, double r, Color c) {
    const int n = b.flagella();
    const double z = zoom, tail = std::max(1.0, C::TAIL_LENGTH * z) * (C::SHAPES ? 1.8 : 1.0);
    for (int k = 0; k < n; k++) {
        const double fan = n > 1 ? (static_cast<double>(k) / (n - 1) - 0.5) * 1.3 : 0.0;
        const double wig = std::sin(w.tick * 0.6 + b.id + k * 1.7) * 0.6;
        const double ax = b.heading + fan, bx = p.x - std::cos(ax) * r * (1.5 - 0.35 * std::fabs(fan)),
                     by = p.y - std::sin(ax) * r * (1.5 - 0.35 * std::fabs(fan));
        const double mx = bx - std::cos(ax + wig) * tail, my = by - std::sin(ax + wig) * tail;
        scr.line(c, bx, by, mx, my, std::max(1, I(z)));
        if (C::SHAPES && z > 1.2)                  // da vicino la frusta è curva
            scr.line(c, mx, my, mx - std::cos(ax - wig * 0.8) * tail, my - std::sin(ax - wig * 0.8) * tail, std::max(1, I(z * 0.7)));
    }
}

// Posizione di uno dei due occhi, sul davanti (side = -1 o +1)
static Point eye_position(double heading, Point p, double r, int side) {
    const double ch = std::cos(heading), sh = std::sin(heading);
    return {p.x + ch * r * 0.75 - sh * side * r * 0.42, p.y + sh * r * 0.75 + ch * side * r * 0.42};
}

void Renderer::draw_crossed_eyes(double heading, Point p, double r) {
    static constexpr Color INK{30, 30, 30};
    const double e = std::max(1.5, r * 0.25);
    for (int side : {-1, 1}) {
        const Point q = eye_position(heading, p, r, side);
        scr.line(INK, q.x - e, q.y - e, q.x + e, q.y + e);
        scr.line(INK, q.x - e, q.y + e, q.x + e, q.y - e);
    }
}

void Renderer::draw_corpses(const World &w) {
    // CADAVERI: grigi, rimpiccioliscono man mano che vengono mangiati e
    // sbiadiscono man mano che si decompongono
    std::vector<Point> pts;
    for (const auto &c : w.corpses) {
        if (!visible(c->x, c->y)) continue;
        const Point p = to_screen(c->x, c->y);
        const double left = std::max(0.0, c->energy / c->energy0), k = 0.5 + 0.5 * c->ticks / C::CORPSE_TICKS;
        const Color col{I(95 * k + 20), I(88 * k + 18), I(80 * k + 18)};
        const double r = c->radius * (0.4 + 0.6 * std::sqrt(left)) * zoom;
        if (r < 2.0) {
            scr.fill(col, {I(p.x), I(p.y), 2, 2});
            continue;
        }
        rod(pts, p, c->heading, r);
        scr.polygon(col, pts);
        scr.polygon({60, 55, 50}, pts, 1);
        if (r >= 3.5) draw_crossed_eyes(c->heading, p, r);
    }
}

// CORPI: le cellule dello stesso organismo sono saldate
void Renderer::draw_bonds(const World &w) {
    for (const Multicell::Bond &bond : w.multicell.bonds) {
        const Bacterium &a = *bond.a, &b = *bond.b;
        if (!a.alive || !b.alive || (!visible(a.x, a.y) && !visible(b.x, b.y))) continue;
        const Point p = to_screen(a.x, a.y), q = to_screen(b.x, b.y);
        const double d = std::hypot(q.x - p.x, q.y - p.y), side = std::min(a.radius, b.radius) * zoom * 0.6;
        if (side < 1 || d < 1) continue;
        const double nx = -(q.y - p.y) / d * side, ny = (q.x - p.x) / d * side;
        scr.polygon(half(body_color(a)), {{p.x + nx, p.y + ny}, {q.x + nx, q.y + ny}, {q.x - nx, q.y - ny}, {p.x - nx, p.y - ny}});
    }
}

void Renderer::draw_links(const World &w) {
    // passaggi dell'allarme tra vegetariani (linee gialle tenui)
    if (zoom >= 0.3)
        for (const auto &v : w.bacteria) {
            const Bacterium *f = v->alarm_from;
            if (f && !v->predator() && f->alive && (visible(v->x, v->y) || visible(f->x, f->y)))
                scr.line({120, 110, 40}, to_screen(v->x, v->y), to_screen(f->x, f->y));
        }
    draw_bonds(w);
    // SIMBIOSI: un ponte tra due partner che si nutrono a vicenda, con i nutrienti in viaggio
    if (C::SYMBIOSIS && zoom >= 0.5)
        for (const auto &a : w.bacteria) {
            if (!Symbiosis::needs(*a) || !visible(a->x, a->y)) continue;
            for (const Bacterium *o : a->crowd) {
                if (!o->alive || o->id < a->id || !Symbiosis::partners(*a, *o)) continue;
                const Point p = to_screen(a->x, a->y), q = to_screen(o->x, o->y);
                scr.line({70, 130, 120}, p, q);
                const double t = std::fmod(w.tick * 0.03 + a->id * 0.37, 1.0);
                const bool vitamins = Symbiosis::needs(*a) == 1;           // (vanno verso chi non le fabbrica)
                const double tv = vitamins ? 1 - t : t;
                const int size = std::max(1, I(1.5 * zoom));
                scr.circle({90, 220, 255}, I(p.x + (q.x - p.x) * tv), I(p.y + (q.y - p.y) * tv), size);
                scr.circle({255, 190, 90}, I(q.x + (p.x - q.x) * tv), I(q.y + (p.y - q.y) * tv), size);
            }
        }
    // collegamenti radio tra carnivori (chi ha ricevuto una segnalazione)
    for (const auto &c : w.bacteria) {
        const Bacterium *f = c->informer;
        if (c->predator() && f && f->alive && (visible(c->x, c->y) || visible(f->x, f->y)))
            scr.line({120, 40, 40}, to_screen(c->x, c->y), to_screen(f->x, f->y));
    }
}

// --- batteri ------------------------------------------------------------------------------

// Due occhi sul davanti. Le pupille guardano dove il batterio sta per andare: la
// direzione attuale più la rotazione decisa dal cervello. Ogni tanto sbattono
// le palpebre.
void Renderer::draw_eyes(const World &w, const Bacterium &b, Point p, double r) {
    const double ch = std::cos(b.heading), sh = std::sin(b.heading);
    double look = b.heading + b.last_turn * 1.2;                     // dove gira (esagerato per vederlo)
    if (!b.predator() && b.alarm > 0.3) look = std::atan2(b.alarm_y - b.y, b.alarm_x - b.x);   // guarda il pericolo
    if (b.target && b.predator() && b.target->available())
        look = std::atan2(b.target->y - b.y, b.target->x - b.x);     // fissa la preda
    const double er = std::max(1.5, r * 0.36), pr = std::max(1.0, er * 0.5);     // occhio e pupilla
    const bool blink = (w.tick + b.id * 37) % 240 < 6 || b.dormant;  // in letargo dorme
    for (int side : {-1, 1}) {
        const Point e = eye_position(b.heading, p, r, side);
        if (blink) {
            scr.line({20, 20, 20}, e.x - sh * er, e.y + ch * er, e.x + sh * er, e.y - ch * er);
            continue;
        }
        scr.circle({250, 250, 250}, I(e.x), I(e.y), I(std::nearbyint(er)));
        scr.circle({15, 15, 25}, I(e.x + std::cos(look) * (er - pr)), I(e.y + std::sin(look) * (er - pr)),
                   I(std::nearbyint(pr)));
    }
}

static Color role_color(Role r) {        // SPECIALIZZAZIONE nel biofilm
    return r == Role::Forager ? Color{120, 230, 110} : r == Role::Breeder ? Color{255, 140, 200} : Color{255, 160, 50};
}

void Renderer::draw_bacterium(const World &w, const Bacterium &b) {
    const Point p = to_screen(b.x, b.y);
    const int px = I(p.x), py = I(p.y);
    const double r = b.radius * zoom, z = zoom;
    if (b.spore) {
        // SPORA: un granello rotondo e duro, senza occhi né coda
        const int rs = std::max(1, I(std::nearbyint(r * 0.7)));
        scr.circle(SPORE_COLOR, px, py, rs);
        if (rs > 2) scr.circle({225, 200, 140}, px, py, rs, 1);
        return;
    }
    Color col = body_color(b);
    if (b.feign) col = CORPSE_COLOR;                    // FINTA MORTE: sembra un cadavere
    else if (b.lurking) col = half(col);                // APPOSTATO: nell'ombra
    if (b.infected) col = {col.r / 2 + 90, col.g / 2, col.b / 2 + 110};    // infettato: violaceo
    const double camo = b.gene(G_camo);
    if (camo > 0.2) {                                   // MIMETISMO: più scuro, si confonde con il fondo
        const double k = 1.0 - 0.6 * camo;
        col = {I(col.r * k), I(col.g * k), I(col.b * k)};
    }
    if (r < 2.0) {
        // molto lontano: un punto (i carnivori un po' più grandi)
        const int size = b.predator() ? 3 : 2;
        scr.fill(col, {px - 1, py - 1, size, size});
        return;
    }
    if (b.bdello) {
        // BDELLOPLASTO: la preda gonfia e rotonda con il Bdellovibrio dentro
        scr.circle({col.r / 2 + 60, col.g / 2 + 60, col.b / 2}, px, py, I(r * 1.3));
        scr.circle(BDELLO_COLOR, px, py, std::max(1, I(r * 0.4)));
        return;
    }
    // CAPSULA: un alone viscido attorno alla cellula
    if (b.gene(G_capsule) >= 0.5 && r >= 3) scr.circle(CAPSULE_COLOR, px, py, I(r * 1.9), 1);
    // FILAMENTO (risposta SOS): la cellula si allunga; PERSISTENTE: più scura
    static thread_local std::vector<Point> pts;
    outline(pts, b, p, r, w.tick * 0.35 * std::min(1.0, std::hypot(b.vx, b.vy)) + b.id);
    if (b.persister) col = half(col);
    scr.polygon(col, pts);
    if (b.swarmer && r >= 3) scr.polygon({230, 255, 230}, pts, 1);         // SCIAMATORE: flagelli in più
    if (b.cannibal()) scr.polygon(CANN_BORDER, pts, std::max(1, I(z)));    // cannibale: bordo giallo
    else if (b.omnivore()) scr.polygon(OMNI_BORDER, pts, std::max(1, I(z * 1.5)));   // onnivoro: bordo verde
    else if (b.predator()) scr.polygon({255, 170, 150}, pts, 1);           // bordo chiaro: si riconoscono meglio
    if (b.is_sentinel()) scr.polygon({240, 240, 240}, pts, 1);             // VEDETTA: bordo bianco
    const double ch = std::cos(b.heading), sh = std::sin(b.heading);
    if (b.role != Role::None && r >= 2.5)                                  // SPECIALIZZAZIONE: un puntino sul dorso
        scr.circle(role_color(b.role), I(p.x - ch * r * 0.8), I(p.y - sh * r * 0.8), std::max(1, I(r * 0.25)));
    if (b.body_size >= C::MULTI_JOBS_MIN && r >= 2.5 && !b.soma)           // GERME: un nocciolo dorato
        scr.circle(GOLD, px, py, std::max(2, I(r * 0.5)), std::max(1, I(r * 0.15)));
    if (b.infected) scr.polygon(INFECT_COLOR, pts, std::max(1, I(z)));     // infettato da un fago: bordo viola
    if (r < 3.5) return;                                                   // lontano: niente dettagli

    // flagello (coda): ondeggia; se scatta diventa bianco
    const bool sprinting = b.last_sprint > 0.6 && !b.resting;
    draw_flagella(w, b, p, r, sprinting ? Color{235, 235, 235} : half(col));
    // nucleoide (due, uno per lobo, quando si sta dividendo)
    const Color dna{std::min(255, col.r + 50), std::min(255, col.g + 50), std::min(255, col.b + 50)};
    const double apart = b.pinched() * r * 0.95;
    if (apart < 1) scr.circle(dna, px, py, std::max(1, I(r * 0.3)));
    else
        for (int side : {-1, 1})
            scr.circle(dna, I(p.x + ch * apart * side), I(p.y + sh * apart * side), std::max(1, I(r * 0.28)));
    if (b.feign) {                                      // finta morte: occhi a X come un cadavere
        draw_crossed_eyes(b.heading, p, r);
        return;
    }
    draw_eyes(w, b, p, r);
    if (b.voice != 0 && z >= 0.8) {
        // LINGUAGGIO: archetti davanti; azzurri voce +, viola voce -
        const Color c = b.voice > 0 ? Color{120, 220, 255} : Color{230, 120, 255};
        const double a = -b.heading - 0.5;
        for (int k = 0; k < (std::abs(b.voice) > 0.6 ? 2 : 1); k++) {
            const int rr = I(r * 2.2) + k * I(r * 0.6);
            scr.arc(c, {px - rr, py - rr, 2 * rr, 2 * rr}, a, a + 1.0);
        }
    }
    if (!b.predator() && b.alarm >= C::ALARM_MIN) {     // in allarme: alone giallo che pulsa
        const double pulse = 0.5 + 0.5 * std::sin(w.tick * 0.5 + b.id);
        scr.circle({255, 230, 90}, px, py, I(r * (1.9 + 0.3 * pulse)), 1);
    }
    if (show_senses) scr.circle({60, 70, 90}, px, py, I(b.gene(G_sense_radius) * z), 1);
}

void Renderer::draw_selection(const Bacterium &b) {
    // OCCHI del selezionato: 8 raggi colorati secondo quello che vedono
    const double view = b.eye_r2 > 0 ? std::sqrt(b.eye_r2) : C::VEG_VIEW;
    const Point p = to_screen(b.x, b.y);
    for (int k = 0; k < C::EYE_RAYS; k++) {
        const double a = b.heading + k * TAU / C::EYE_RAYS;
        const int kind = b.eye_kind[k];
        double end = view;
        Color col{60, 64, 80};
        if (kind != EYE_NONE) {
            end = view * (1.0 - std::abs(b.eyes[k] / eye_code(kind)) + 1.0 / 3);
            col = EYE_COLORS[kind];
        }
        // ATTENZIONE: il raggio su cui è concentrato è più spesso
        scr.line(col, p, to_screen(b.x + std::cos(a) * end, b.y + std::sin(a) * end), k == b.focus ? 3 : 1);
    }
    // MAPPA MENTALE: dove ricorda cibo (verde) e acqua (blu); per un aggiratore, il
    // punto dove vuole tagliare la strada (rosso); il PIANO DI VIAGGIO (giallo)
    // e la TRAPPOLA (arancio)
    auto mark = [&](bool on, double x, double y, Color col) {
        if (!on) return;
        const Point q = to_screen(x, y);
        scr.line(col, p, q);
        scr.circle(col, I(clamp(q.x, -1e6, 1e6)), I(clamp(q.y, -1e6, 1e6)), 6, 1);
    };
    if (b.food_mem) mark(true, b.food_mem->x, b.food_mem->y, {90, 230, 90});
    if (b.water_mem) mark(true, b.water_mem->x, b.water_mem->y, {90, 160, 255});
    if (b.aim) mark(true, b.aim->x, b.aim->y, {255, 90, 90});
    if (b.plan) mark(true, b.plan->x, b.plan->y, {255, 230, 120});
    if (b.trap) mark(b.is_trapper(), b.trap->x, b.trap->y, {255, 150, 60});
    if (visible(b.x, b.y)) {
        scr.circle(WHITE, I(p.x), I(p.y), I(b.radius * 1.8 * zoom + 4), 1);
        scr.circle({90, 110, 150}, I(p.x), I(p.y), std::max(2, I(b.gene(G_sense_radius) * zoom)), 1);
    }
}

// Disegno "contestuale": da vicino forma, flagello e nucleoide; da lontano solo
// un punto colorato
void Renderer::draw_bacteria(const World &w, const Bacterium *selected) {
    if (lens != Lens::Off) {
        microscope(w, selected);
        return;
    }
    scr.set_clip(view_rect());
    draw_terrain(w);
    draw_waters(w);
    draw_motes(w);
    if (overlay != Overlay::None) draw_overlay(w);
    if (w.has_walls) draw_walls(w);
    // ORTI: quadratini verde oliva con un bordo
    if (zoom >= 0.15)
        for (const auto &farm : w.farms) {
            const double n = C::FOOD_CELL, x = farm.first / w.gh * n, y = farm.first % w.gh * n;
            if (!visible(x, y)) continue;
            const Point s = to_screen(x, y);
            const int side = std::max(2, I(n * zoom));
            scr.rect(FARM_COLOR, {I(s.x), I(s.y), side, side});
        }
    draw_protozoa(w);
    // BDELLOVIBRIO: piccolissimi, gialli, con una coda (flagello)
    for (const Bdello &b : w.natura.bdellos) {
        if (!visible(b.x, b.y)) continue;
        const Point s = to_screen(b.x, b.y);
        scr.circle(BDELLO_COLOR, I(s.x), I(s.y), std::max(1, I(1.6 * zoom)));
        if (zoom >= 0.8)
            scr.line(BDELLO_COLOR, I(s.x), I(s.y), s.x - std::cos(b.heading) * 5 * zoom,
                     s.y - std::sin(b.heading) * 5 * zoom);
    }
    // BIOFILM: la matrice gelatinosa sotto i batteri che l'hanno formata
    for (const auto &b : w.bacteria)
        if (b->biofilm && visible(b->x, b->y)) {
            const Point s = to_screen(b->x, b->y);
            scr.circle(BIOFILM_COLOR, I(s.x), I(s.y), std::max(2, I(b->radius * 2.6 * zoom)));
        }
    draw_corpses(w);
    draw_links(w);
    for (const auto &b : w.bacteria)
        if (visible(b->x, b->y)) draw_bacterium(w, *b);
    if (w.missions.state == Missions::Running && w.missions.subject >= 0)
        for (const auto &b : w.bacteria)           // MISSIONE: i batteri di cui si parla sono cerchiati
            if (b->colony == w.missions.subject && visible(b->x, b->y)) {
                const Point s = to_screen(b->x, b->y);
                scr.circle(w.missions.dosing() ? Color{255, 80, 220} : GOLD, I(s.x), I(s.y), std::max(4, I(b->radius * 2.2 * zoom)), 1);
            }
    if (selected && selected->alive) draw_selection(*selected);
    scr.clear_clip();
}

// --- finestre sopra il campo ------------------------------------------------------------------

void Renderer::window(Rect box, int alpha) {
    scr.shade(WINDOW_BG, alpha, box);
    scr.rect(WINDOW_EDGE, box);
}

// Albero delle specie vive e dei loro antenati: ogni riga è una specie, dalla
// nascita (sinistra) a oggi o all'estinzione; le linee verticali legano ogni
// specie alla specie madre.
void Renderer::draw_tree(const World &w) {
    const SpeciesTree &tree = w.tree;
    const std::vector<int> nodes = tree.lineage();
    if (nodes.empty()) return;
    auto species = [&](int id) -> const Species & { return tree.list[id - 1]; };
    const Rect box{30, 30, I(C::VIEW_W) - 60, I(C::VIEW_H) - 220};
    window(box, 225);
    scr.text(fmt("ALBERO DELLE SPECIE  ·  vive %d  ·  nate %d  ·  G per chiudere", tree.alive_count(),
                 static_cast<int>(tree.list.size())),
             box.x + 10, box.y + 6, GOLD);
    // ordine delle righe: visita in profondità dalle radici
    const std::set<int> ids(nodes.begin(), nodes.end());
    std::map<int, std::vector<int>> children;
    std::vector<int> stack, order;
    for (int id : nodes) {
        if (ids.count(species(id).parent)) children[species(id).parent].push_back(id);
        else stack.push_back(id);
    }
    std::reverse(stack.begin(), stack.end());
    while (!stack.empty()) {
        const int id = stack.back();
        stack.pop_back();
        order.push_back(id);
        const auto &c = children[id];
        stack.insert(stack.end(), c.rbegin(), c.rend());
    }
    const int x0 = box.x + 20, x1 = box.right() - 110, y0 = box.y + 30, y1 = box.bottom() - 12;
    const double row = static_cast<double>(y1 - y0) / std::max<size_t>(1, order.size());
    const int now = std::max(1, w.tick);
    auto X = [&](double t) { return x0 + (x1 - x0) * t / now; };
    std::map<int, double> ypos;
    for (size_t k = 0; k < order.size(); k++) ypos[order[k]] = y0 + row * (k + 0.5);
    for (int id : order) {
        const Species &sp = species(id);
        const double y = ypos[id], born = X(sp.born), end = X(sp.extinct >= 0 ? sp.extinct : now);
        const Color col = sp.kind == Species::Vegetarian ? veg_color(sp.hue, 1.0)
                          : sp.kind == Species::Cannibal ? CANN_BORDER
                          : sp.kind == Species::Omnivore ? OMNI_COLOR
                                                         : CARN_COLOR;
        scr.line(col, born, y, end, y, sp.alive ? 3 : 1);
        if (ypos.count(sp.parent)) scr.line({110, 115, 135}, born, ypos[sp.parent], born, y);
        if (sp.hybrid_with) {
            // IBRIDO: × all'inizio e una linea tratteggiata verso l'altra specie madre
            scr.line(HYBRID_COLOR, born - 4, y - 4, born + 4, y + 4, 2);
            scr.line(HYBRID_COLOR, born - 4, y + 4, born + 4, y - 4, 2);
            auto other = ypos.find(sp.hybrid_with);
            if (other != ypos.end())
                for (double k = std::min(y, other->second); k < std::max(y, other->second); k += 6)
                    scr.line(HYBRID_COLOR, born, k, born, k + 3);
        }
        if (sp.alive && row >= 9) scr.text(fmt("S%d %d", id, sp.alive), end + 6, y - 8, col);
    }
}

// La rete neurale del selezionato: i nodi si accendono (giallo = positivo, blu =
// negativo) e le connessioni mostrano i pesi (verde +, rosso −)
void Renderer::draw_brain(const Bacterium *b) {
    if (!b || !b->has_last) return;
    const Rect box{20, 30, 600, I(C::VIEW_H) - 90};
    window(box, 230);
    const Brain &br = b->genome->brain;
    scr.text(fmt("CERVELLO di #%d: %d neuroni, %d connessioni  ·  B per chiudere", b->id, br.neurons(), br.size),
             box.x + 10, box.y + 6, GOLD);
    const int xs[3] = {box.x + 150, box.x + 330, box.x + 470};
    auto place = [&](double k, int n) { return box.y + 40 + (box.h - 60) * (k + 0.5) / std::max(1, n); };
    double y_hid[N_HID] = {};
    for (int i = 0, k = 0; i < N_HID; i++)
        if (br.active[i]) y_hid[i] = place(k++, br.neurons());
    auto node = [](double v) {
        v = clamp(v, -1, 1);
        const double up = std::max(v, 0.0), down = std::max(-v, 0.0);
        return Color{I(60 + 195 * up), I(60 + 170 * up), I(60 + 195 * down)};
    };
    auto wire = [&](double weight, int xa, double ya, int xb, double yb) {
        if (weight == 0) return;
        const double k = std::min(1.0, std::abs(weight) / 3);
        const Color c = weight > 0 ? Color{I(40 + 200 * k), I(80 + 120 * k), 60} : Color{I(80 + 170 * k), 50, 50};
        scr.line(c, xa, ya, xb, yb, 1 + I(std::min(2.0, std::abs(weight))));
    };
    for (int i = 0; i < N_HID; i++) {
        if (!br.active[i]) continue;
        for (int j = 0; j < N_IN; j++) wire(br.e1[i][j], xs[0], place(j, N_IN), xs[1], y_hid[i]);
        for (int k = 0; k < N_OUT; k++) wire(br.e2[k][i], xs[1], y_hid[i], xs[2], place(k, N_OUT));
    }
    for (int j = 0; j < N_IN; j++) {
        const double y = place(j, N_IN);
        scr.circle(node(b->last_x[j]), xs[0], I(y), 5);
        scr.text(INPUT_NAMES[j], box.x + 10, y - 8, DIM, FontKind::Small);
    }
    for (int i = 0; i < N_HID; i++)
        if (br.active[i]) scr.circle(node(b->last_h[i]), xs[1], I(y_hid[i]), 9);
    const double outs[N_OUT] = {b->last_turn, b->last_thrust, b->last_sprint * 2 - 1, b->voice};
    for (int k = 0; k < N_OUT; k++) {
        const double y = place(k, N_OUT);
        scr.circle(node(outs[k]), xs[2], I(y), 10);
        scr.text(OUTPUT_NAMES[k], xs[2] + 16, y - 8, TEXT);
    }
}

namespace {
enum class PlotScale { Shared, Gene, Each };       // stessa scala, intervallo del gene, massimo di ognuna
struct PlotSeries {
    std::string label;
    int column;                                    // colonna dello storico; meno di 0 = regione -1-k
    Color color;
    int gene = -1;
    float value(const HistoryRow &r) const {
        if (column >= 0) return r.values[column];
        return r.has_regions ? static_cast<float>(r.regions[-1 - column]) : 0.0f;
    }
};
PlotSeries series(const char *name, Color c) { return {name, history_column(name), c}; }
PlotSeries gene_series(Gene g, Color c) {
    return {GENES[g].name, history_column(std::string("gene_") + GENES[g].name), c, g};
}
struct Plot {
    const char *title;
    std::vector<PlotSeries> series;
    PlotScale scale;
};
}  // namespace

void Renderer::draw_graphs(const World &w) {
    const Rect box{20, 20, I(C::VIEW_W) - 40, I(C::VIEW_H) - 200};
    window(box, 235);
    const auto &rows = w.history_full;
    scr.text(fmt("GRAFICI STORICI (ultimi %d punti, uno ogni %d tick)  ·  H per chiudere", static_cast<int>(rows.size()),
                 I(C::HISTORY_EVERY)),
             box.x + 10, box.y + 6, GOLD);
    if (rows.size() < 2) return;
    const int gw = (box.w - 40) / 2, gh = (box.h - 70) / 2;
    const Rect cells[4] = {{box.x + 10, box.y + 30, gw, gh},
                           {box.x + 30 + gw, box.y + 30, gw, gh},
                           {box.x + 10, box.y + 50 + gh, gw, gh},
                           {box.x + 30 + gw, box.y + 50 + gh, gw, gh}};
    Plot second{"Specie vive, vedette, aggiratori",
                {series("specie_vive", GOLD), series("vedette", {240, 240, 240}), series("aggiratori", {255, 120, 90})},
                PlotScale::Shared};
    if (rows.back().has_regions)
        second = {"Regioni isolate",
                  {{REGION_NAMES[0], -1, VEG_COLOR}, {REGION_NAMES[1], -2, GOLD}, {REGION_NAMES[2], -3, {150, 220, 120}},
                   {REGION_NAMES[3], -4, {220, 150, 255}}},
                  PlotScale::Shared};
    const Plot plots[4] = {
        {"Popolazione",
         {series("vegetariani", VEG_COLOR), series("carnivori", CARN_COLOR), series("cannibali", CANN_BORDER),
          series("onnivori", OMNI_COLOR),
          series("letargo", POND_EDGE)},
         PlotScale::Shared},
        second,
        {"Geni medi (scala 0-1)",
         {gene_series(G_max_speed, {110, 200, 255}), gene_series(G_toxin, {255, 0, 180}),
          gene_series(G_resistance, {255, 160, 80}), gene_series(G_curiosity, {150, 255, 150}),
          gene_series(G_sentinel, {240, 240, 240}), gene_series(G_camo, {140, 140, 160})},
         PlotScale::Gene},
        {"Cibo, cervello medio e indice di intelligenza",
         {series("cibo", FOOD_COLOR), series("neuroni_medi", MIND_COLOR), series("qi", {255, 200, 120})},
         PlotScale::Each}};
    std::vector<Point> pts;
    for (int c = 0; c < 4; c++) {
        const Rect r = cells[c];
        const Plot &plot = plots[c];
        scr.fill(GRAPH_BG, r);
        scr.rect(GRAPH_EDGE, r);
        scr.text(plot.title, r.x + 6, r.y + 4, TEXT);
        auto top_of = [&](const PlotSeries &s) {
            float top = 0;
            for (const HistoryRow &row : rows) top = std::max(top, s.value(row));
            return static_cast<double>(top);
        };
        double shared = 1.0;
        if (plot.scale == PlotScale::Shared)
            for (const PlotSeries &s : plot.series) shared = std::max(shared, top_of(s));
        for (const PlotSeries &s : plot.series) {
            double lo = 0, hi = shared;
            if (plot.scale == PlotScale::Gene) lo = GENES[s.gene].lo, hi = GENES[s.gene].hi;
            if (plot.scale == PlotScale::Each) hi = std::max(1e-9, top_of(s));
            pts.clear();
            for (size_t i = 0; i < rows.size(); i++)
                pts.push_back({r.x + 2 + (gw - 4) * static_cast<double>(i) / (rows.size() - 1),
                               r.y + gh - 3 - (gh - 30) * (s.value(rows[i]) - lo) / (hi - lo)});
            scr.lines(s.color, pts);
        }
        int ly = r.y + 22;
        scr.fill(GRAPH_BG, {r.x + gw - 176, ly - 2, 172, 16 * static_cast<int>(plot.series.size()) + 4});
        for (const PlotSeries &s : plot.series) {
            const double v = s.value(rows.back());
            const std::string label = plot.scale == PlotScale::Gene
                                          ? fmt("%s %.2f", s.label.c_str(),
                                                (v - GENES[s.gene].lo) / (GENES[s.gene].hi - GENES[s.gene].lo))
                                          : fmt("%s %.0f", s.label.c_str(), v);
            scr.text(label, r.x + gw - 170, ly, s.color);
            ly += 16;
        }
        if (plot.scale == PlotScale::Shared) scr.text(fmt("max %.0f", shared), r.x + 6, r.y + gh - 20, DIM);
    }
    // eventi accaduti, sul grafico della popolazione
    const int t0 = rows.front().tick, t1 = rows.back().tick;
    for (const auto &e : w.event_log) {
        if (e.first < t0 || e.first > t1) continue;
        const Rect r = cells[0];
        const double x = r.x + 2 + (gw - 4) * static_cast<double>(e.first - t0) / std::max(1, t1 - t0);
        scr.line({255, 200, 90}, x, r.y + 20, x, r.y + gh);
        scr.text(text_cut(event_name(e.second), 6), x + 2, r.y + 20, {255, 200, 90});
    }
}

void Renderer::draw_diary(const Bacterium *b) {
    if (!b) return;
    static constexpr size_t SHOWN = 14;
    const size_t n = std::min(SHOWN, b->diary.size());
    const Rect box{I(C::VIEW_W) - 430, 50, 410, 40 + 17 * std::max(1, static_cast<int>(n))};
    window(box, 220);
    const std::string state = b->alive ? "vivo" : "morto (" + b->cause + ")";
    scr.text(fmt("DIARIO di #%d (%s)", b->id, state.c_str()), box.x + 10, box.y + 6, GOLD);
    int y = box.y + 26;
    for (size_t k = b->diary.size() - n; k < b->diary.size(); k++)
        y = scr.text(text_cut(fmt("%6d  %s", b->diary[k].first, b->diary[k].second.c_str()), 52), box.x + 10, y, TEXT);
}

void Renderer::draw_arena() {
    if (arena_result.empty()) return;
    static constexpr int SHOWN = 20;
    const int n = std::min(SHOWN, static_cast<int>(arena_result.size()));
    const Rect box{80, 60, I(C::VIEW_W) - 160, 70 + 24 * n};
    window(box, 240);
    scr.text(fmt("ARENA: %d copie per campione, %d tick  ·  P per chiudere", I(C::ARENA_COPIES), I(C::ARENA_TICKS)),
             box.x + 14, box.y + 10, GOLD);
    scr.text("campione                              vivi  energia  prede  punti", box.x + 14, box.y + 36, DIM);
    for (int k = 0; k < n; k++) {
        const ArenaResult &r = arena_result[k];
        scr.text(fmt("%2d. %s %5d %8.0f %6d %6.0f", k + 1, text_pad(text_cut(r.name, 32), 32).c_str(), r.alive, r.energy,
                     r.kills, r.points),
                 box.x + 14, box.y + 60 + 24 * k, k == 0 ? GOLD : TEXT);
    }
}

// MISSIONI: l'elenco, con quella in corso in evidenza
static Rect missions_box() { return {60, 50, I(C::VIEW_W) - 120, 54 + 84 * static_cast<int>(MISSIONS.size())}; }

int Renderer::mission_at(int x, int y) const {
    const Rect box = missions_box();
    if (!box.contains(x, y) || y < box.y + 44) return -1;
    const int k = (y - box.y - 44) / 84;
    return k < static_cast<int>(MISSIONS.size()) ? k : -1;
}

void Renderer::draw_missions(const World &w) {
    if (!show_missions) return;
    const Rect box = missions_box();
    window(box, 240);
    scr.text("MISSIONI  ·  1-6 o click per cominciare (la partita di adesso finisce: K la salva)  ·  F2 chiude", box.x + 14, box.y + 12, GOLD);
    const int hover = mission_at(mouse_x, mouse_y), chars = (box.w - 60) / std::max(1, scr.text_width("m", FontKind::Small));
    for (int k = 0; k < static_cast<int>(MISSIONS.size()); k++) {
        const MissionInfo &m = MISSIONS[k];
        const int y = box.y + 44 + 84 * k;
        if (k == hover) scr.shade({90, 110, 170}, 60, {box.x + 6, y - 4, box.w - 12, 80});
        const bool now = w.missions.state == Missions::Running && w.missions.id == k;
        scr.text(fmt("%d  %s%s", k + 1, m.name, now ? "  (in corso)" : ""), box.x + 14, y, now ? GOLD : WHITE);
        scr.text(text_cut(m.story, chars), box.x + 34, y + 19, DIM, FontKind::Small);
        scr.text(text_cut(fmt("Obiettivo: %s   (%d tick, %d interventi)", m.goal, m.ticks, m.moves), chars), box.x + 34, y + 35, TEXT, FontKind::Small);
        scr.text(text_cut(std::string("Consiglio: ") + m.hint, chars), box.x + 34, y + 51, DIM, FontKind::Small);
    }
}

void Renderer::draw_help() {
    static const char *const HELP[][2] = {
        {"TAB", "DASHBOARD: grafici, colonie, parametri live"},
        {"F12", "foto della finestra in esportazioni/"},
        {"SPAZIO", "pausa / riprendi"},
        {"N", "un tick alla volta (in pausa)"},
        {"+ / -", "velocità del tempo"},
        {"SU / GIÙ", "velocità di movimento dei batteri"},
        {"A D W Z", "sposta la vista (MAIUSC = veloce)"},
        {"Rotellina, E / Q", "zoom"},
        {"Click sinistro", "seleziona un batterio o aggiunge cibo"},
        {"Click destro", "nuovo batterio"},
        {"Minimappa", "click per centrare la vista"},
        {"C", "centra sul selezionato"},
        {"F / S", "mostra cibo / raggi dei sensi"},
        {"T", "mappe dell'ambiente"},
        {"Y", "microscopio: campo chiaro, contrasto di fase, fluorescenza"},
        {"8", "fluorescenza: cambia il gene che si illumina"},
        {"F2", "missioni"},
        {"F3 / F4", "macchina del tempo / passa all'altro futuro"},
        {"G", "albero delle specie"},
        {"K", "salva la colonia"},
        {"L", "carica (premi ancora: salvataggi più vecchi)"},
        {"H", "finestra dei grafici storici"},
        {"B", "cervello del batterio selezionato"},
        {"V", "evento ambientale a caso"},
        {"1-5 / 0", "pennelli: oasi, muro, acqua, tossine, gomma / nessuno"},
        {"6 / 7", "allevamento: click su un batterio per premiarlo / punirlo"},
        {"O", "salva il selezionato come campione"},
        {"P", "arena: i campioni gareggiano"},
        {"X", "divide il campo in 4 regioni isolate"},
        {"M", "modalità veloce senza disegno"},
        {"J", "esporta i dati in CSV"},
        {"I", "segui il selezionato e leggi il suo diario"},
        {"U", "suoni accesi / spenti"},
        {"R", "ricomincia"},
        {"ESC", "esci"},
    };
    const Rect box{60, 30, I(C::VIEW_W) - 120, I(C::VIEW_H) - 60};
    window(box, 240);
    scr.text("COMANDI  ·  F1 o ? per chiudere", box.x + 14, box.y + 10, GOLD);
    const int n = static_cast<int>(std::size(HELP)), rows = (n + 1) / 2;
    for (int k = 0; k < n; k++) {
        const int x = box.x + 14 + box.w / 2 * (k / rows), y = box.y + 40 + 22 * (k % rows);
        scr.text(HELP[k][0], x, y, GOLD);
        scr.text(HELP[k][1], x + 140, y, TEXT);
    }
}

// --- messaggi, eventi, pennello ------------------------------------------------------------------

void Renderer::toast(const std::string &text, double seconds) {
    toast_text = text;
    toast_until = now_ms + static_cast<uint32_t>(seconds * 1000);
}

void Renderer::big_text(const std::string &txt, int cx, int cy) {
    scr.text(txt, cx - scr.text_width(txt, FontKind::Big) / 2, cy - scr.text_height(FontKind::Big) / 2, GOLD,
             FontKind::Big);
}

void Renderer::draw_hud(const World &w, bool dark_nights) {
    const int vw = I(C::VIEW_W), vh = I(C::VIEW_H);
    // con il microscopio lo sfondo può essere chiaro: le scritte hanno sotto una striscia scura
    auto backed = [&](const std::string &s, int x, int y, Color c) {
        if (lens != Lens::Off) scr.shade({0, 0, 0}, 150, {x - 4, y - 1, scr.text_width(s) + 8, 18});
        scr.text(s, x, y, c);
    };
    auto text_right = [&](const std::string &s, int y, Color c) { backed(s, vw - scr.text_width(s) - 12, y, c); };
    // NOTTE: la vista si scurisce; orologio e stagione in alto a destra
    const int dark = I(255 * C::NIGHT_DARK * (1.0 - w.bio.light));
    if (dark > 3 && dark_nights) scr.shade({0, 0, 20}, dark, view_rect());
    const int day_len = I(C::DAY_LENGTH);
    text_right(fmt("giorno %d  %02d:00  %s", w.tick / day_len + 1, w.tick % day_len * 24 / day_len, w.bio.season_name()),
               8, w.bio.light > 0 ? GOLD : Color{150, 170, 230});
    // NOTIZIE IN DIRETTA: gli ultimi fatti importanti, sotto l'orologio
    std::vector<std::pair<int, std::string>> news;
    for (const auto *list : {&w.colonies.log, &w.natura.news})
        for (const auto &e : *list)
            if (w.tick - e.first < C::NEWS_TICKS) news.push_back(e);
    std::stable_sort(news.begin(), news.end(), [](const auto &a, const auto &b) { return a.first < b.first; });
    int y = 30;
    for (int k = static_cast<int>(news.size()) - 1, shown = 0; k >= 0 && shown < I(C::NEWS_KEEP); k--, shown++, y += 18) {
        const int c = I(230 - 120 * (w.tick - news[k].first) / C::NEWS_TICKS);
        text_right(news[k].second, y, {c, c, I(c * 0.85)});
    }
    if (const Missions &m = w.missions; m.state != Missions::Off) {
        // MISSIONE: obiettivo, tempo e interventi rimasti, in alto al centro
        const std::string title = fmt("%s: %s", m.info().name, m.info().goal);
        std::string line = m.progress() + fmt("   ·   tempo %d   ·   interventi %d", m.time_left(), m.moves);
        Color c = TEXT;
        if (m.state == Missions::Won) {
            line = "MISSIONE RIUSCITA  ";
            for (int k = 0; k < 3; k++) line += k < m.stars() ? "★" : "☆";
            line += "   (F2: un'altra)";
            c = {130, 235, 130};
        } else if (m.state == Missions::Lost) {
            line = "MISSIONE FALLITA   (F2: riprova)";
            c = {255, 120, 110};
        }
        const int tw = std::max(scr.text_width(title), scr.text_width(line)) + 24;
        const Rect box{(vw - tw) / 2, 52, tw, 46};
        scr.shade({14, 16, 26}, 215, box);
        scr.rect({110, 116, 140}, box);
        scr.text(title, box.x + 12, box.y + 5, GOLD);
        scr.text(line, box.x + 12, box.y + 24, c);
    }
    if (w.event != Event::None) {
        std::string name = event_name(w.event);
        for (size_t i = 0; i < name.size(); i++) {            // maiuscole, anche per "à"
            if (name[i] >= 'a' && name[i] <= 'z') name[i] = static_cast<char>(name[i] - 'a' + 'A');
            else if (static_cast<unsigned char>(name[i]) >= 0xA0 && i > 0 && static_cast<unsigned char>(name[i - 1]) == 0xC3)
                name[i] = static_cast<char>(name[i] - 0x20);
        }
        const std::string txt = fmt("EVENTO: %s  (%.0f tick)", name.c_str(), w.event_ticks);
        scr.text(txt, (vw - scr.text_width(txt, FontKind::Big)) / 2, vh - 80, {255, 200, 90}, FontKind::Big);
    }
    if (now_ms < toast_until) {
        const int tw = scr.text_width(toast_text) + 20, th = scr.text_height() + 10;
        const Rect box{(vw - tw) / 2, vh - 40 - th / 2, tw, th};
        scr.fill({20, 22, 32}, box);
        scr.rect({110, 116, 140}, box);
        scr.text(toast_text, box.x + 10, box.y + 5, WHITE);
    }
    y = vh - 26;
    if (brush != Brush::None) {
        if (mouse_x < vw) {
            const double rad = brush == Brush::Oasis   ? C::BRUSH_OASIS_RADIUS
                               : brush == Brush::Water ? C::BRUSH_POND_RADIUS
                               : brush == Brush::Toxin && w.missions.dosing() ? Missions::DOSE_RADIUS
                                                       : C::BRUSH_RADIUS;
            scr.set_clip(view_rect());
            scr.circle(WHITE, mouse_x, mouse_y, std::max(3, I(rad * zoom)), 1);
            scr.clear_clip();
        }
        scr.text(fmt("Pennello: %s  (0 = nessuno)", BRUSH_NAMES[static_cast<int>(brush)]), 10, y, GOLD);
    }
    if (w.regions) {
        const auto c = w.region_counts();
        scr.text(fmt("Regioni  NO %d  NE %d  SO %d  SE %d", c[0], c[1], c[2], c[3]), 10, y - 18, {200, 200, 210});
    }
    if (lens != Lens::Off) backed(lens_name(), 10, follow ? 48 : 30, {200, 220, 255});
    if (follow) scr.text("Segui il batterio (I per smettere)", 10, 30, GOLD);
}

// --- pannello ----------------------------------------------------------------------------------

void Renderer::draw_panel(const World &w, const Bacterium *selected, bool paused, int speed, double fps) {
    const int x0 = I(C::VIEW_W), x = x0 + 14;
    scr.fill(PANEL_BG, {x0, 0, I(C::PANEL_W), I(C::VIEW_H)});
    int y = 12;
    auto put = [&](const std::string &s, Color c = TEXT) { y = scr.text(s, x, y, c); };
    y = scr.text("BACTERIALS", x, y, GOLD, FontKind::Big);
    put(fmt("tick %d   %s   %.0f fps", w.tick, paused ? "PAUSA" : fmt("velocità x%d", speed).c_str(), fps), DIM);
    put(fmt("movimento batteri x%.1f   zoom x%.2f", w.move_scale, zoom), DIM);
    y += 6;

    const Stats s = w.stats();
    put(fmt("Popolazione %.0f   cibo %.0f", s.popolazione, s.cibo));
    put(fmt("  Vegetariani: %.0f  (allarme %.0f)", s.vegetariani, s.in_allarme), VEG_COLOR);
    put(fmt("  Carnivori:   %.0f", s.carnivori), CARN_COLOR);
    put(fmt("    pred %.0f · sapr %.0f · cann %.0f", s.predatori, s.saprofagi, s.cannibali), CARN_COLOR);
    put(fmt("  Onnivori:    %.0f  (al pascolo %.0f)", s.onnivori, s.al_pascolo), OMNI_COLOR);
    put(fmt("Nascite %.0f  gen max %.0f  E media %.0f", s.nascite, s.gen_max, s.energia_media));
    put(fmt("Oasi Z%.0f P%.0f G%.0f  gusto %.1f/%.1f/%.1f", s.oasi_tipo[0], s.oasi_tipo[1], s.oasi_tipo[2], s.gusto[0],
            s.gusto[1], s.gusto[2]),
        {240, 200, 120});
    put(fmt("Acqua: assetati %.0f  letargo %.0f", s.assetati, s.letargo), POND_EDGE);
    put(fmt("Biofilm %.0f  quorum %.0f  spore %.0f", s.biofilm, s.quorum, s.spore), TAG_COLOR);
    put(fmt("Fagi: infetti %.0f  geni scambiati %.0f", s.infetti, s.geni_scambiati), INFECT_COLOR);
    put(fmt("Colonie %.0f/%.0f ibridi %.0f all %.0f guerre %.0f", s.colonie_vive, s.colonie_totali, s.ibridi, s.alleanze,
            s.guerre),
        HYBRID_COLOR);
    put(fmt("Protozoi %.0f (arrivati %.0f) uccisi %.0f", s.protozoi, s.protozoi_arrivati, s.protozoi_uccisi), PROTO_EDGE);
    put(fmt("  batteri mangiati %.0f cacciatori %.0f", s.mangiati_protozoi, s.cacciatori), PROTO_EDGE);
    put(fmt("Bdellovibrio %.0f dentro %.0f  profagi %.0f", s.bdellovibrio, s.bdelloplasti, s.lisogeni), BDELLO_COLOR);
    put(fmt("Fiumi: acqua %.0f anneg %.0f passati %.0f", s.in_acqua, s.annegati, s.attraversamenti), POND_EDGE);
    put(fmt("Specie vive %.0f (nate %.0f)  G albero", s.specie_vive, s.specie_totali), GOLD);
    put(fmt("Mente: espl %.0f ved %.0f aggir %.0f", s.esploratori, s.vedette, s.aggiratori), MIND_COLOR);
    put(fmt("  cervello %.1fn %.0fc  bugie %.0f", s.neuroni_medi, s.connessioni_medie, s.falsi_allarmi), MIND_COLOR);
    put(fmt("  falchi %.0f lotte %.0f agguati %.0f", s.falchi, s.lotte, s.catture_agguato), MIND_COLOR);
    put(fmt("QI colonia %s  scambi %.0f orti %.0f", s.qi < 0 ? "..." : fmt("%.0f", s.qi).c_str(), s.scambi, s.orti),
        {255, 200, 120});
    put(fmt("Morti fame %.0f  età %.0f", s.morti_fame, s.morti_vecchiaia));
    put(fmt("      pred %.0f  sete %.0f", s.morti_predati, s.morti_sete));
    put(fmt("      tossine %.0f rifiuti %.0f fagi %.0f", s.morti_tossine, s.morti_rifiuti, s.morti_fagi));
    put(fmt("Cadaveri:      %.0f (mangiati %.0f)", s.cadaveri, s.cadaveri_mangiati), CORPSE_COLOR);
    y = population_graph(w, x, y + 8, I(C::PANEL_W) - 28, 36) + 8;
    if (selected) y = panel_bacterium(w, *selected, x, y) + 6;

    static const char *const HELP[] = {"TAB dashboard · F1 o ? comandi", "SPAZIO pausa · +/- tempo · R reset",
                                       "K salva · L carica · H grafici"};
    static constexpr int LINES = 3, LH = 17;
    const int top = I(C::VIEW_H) - LINES * LH - 8;
    const int skip = y > top ? std::min(LINES, (y - top + LH - 1) / LH) : 0;    // poco spazio: meno righe d'aiuto
    y = top + skip * LH;
    for (int k = skip; k < LINES; k++) put(HELP[k], DIM);
}

int Renderer::panel_bacterium(const World &w, const Bacterium &b, int x, int y) {
    const Genome &g = *b.genome;
    auto put = [&](const std::string &s, Color c = TEXT) { y = scr.text(s, x, y, c); };
    std::string title = "vegetariano";
    if (b.omnivore()) title = "ONNIVORO";
    else if (b.predator()) title = std::string(b.scavenger() ? "SAPROFAGO" : "PREDATORE") + (b.cannibal() ? " CANNIBALE" : "");
    put(fmt("#%d %s%s", b.id, title.c_str(), b.alive ? "" : (" (morto: " + b.cause + ")").c_str()), WHITE);
    if (b.colony >= 0 && b.colony < static_cast<int>(w.colonies.list.size())) {
        const Colony &c = w.colonies.list[b.colony];
        put(fmt(" colonia %s (%s)%s", text_cut(c.name, 14).c_str(), c.label.c_str(), b.hybrid ? " IBRIDO" : ""),
            veg_color(c.hue, 1.0));
    }
    put(fmt(" gen %d  età %d/%.0f", b.generation, b.age, b.lifespan()));
    put(fmt(" energia %.1f/%.0f  acqua %.0f%%", b.energy, b.max_energy(), b.water * 100));
    put(fmt(" raggio %.1f/%.1f", b.radius, g[G_division_size]));
    if (C::SHAPES) put(fmt(" %s, %d flagelli", b.shape_name(), b.flagella()));
    if (C::SYMBIOSIS && !b.predator()) put(fmt(" %s%s", Symbiosis::kind_name(b), b.nourished < C::SYMB_CRITICAL ? " (carente)" : ""));
    if (b.body_size > 1) put(fmt(" corpo di %d cellule%s", b.body_size, b.body_size < C::MULTI_JOBS_MIN ? "" : b.soma ? ", soma" : ", germe"), GOLD);
    put(fmt(" vel %.2f perc %.0f eff %.2f", g[G_max_speed], g[G_sense_radius], g[G_efficiency]));
    put(fmt(" enzimi %.2f/%.2f gusto %.1f/%.1f/%.1f", g[G_protease], g[G_lipase], b.pref[0], b.pref[1], b.pref[2]),
        {240, 200, 120});
    put(fmt(" S%d tox %.2f res %.2f T %.1f pH %.1f", b.species, g[G_toxin], g[G_resistance], g[G_temp_opt],
            g[G_ph_opt]));
    put(fmt(" cervello %dn %dc cur %.2f camo %.2f", g.brain.neurons(), g.brain.size, g[G_curiosity], g[G_camo]));

    // etichette: solo quelle vere, e si va a capo se la riga è troppo lunga
    static constexpr int MAX_LINE = 33;
    std::string line;
    auto tag = [&](bool on, const std::string &t) {
        if (!on) return;
        const std::string next = line.empty() ? t : line + " · " + t;
        if (text_len(next) > MAX_LINE && !line.empty()) {
            put(" " + line, TAG_COLOR);
            line = t;
        } else {
            line = next;
        }
    };
    tag(b.pinch > 0, "si sta dividendo");
    tag(b.ground != G_PLAIN && b.ground != G_ROCK, ground_name(b.ground));
    tag(b.biofilm, "biofilm");
    tag(b.quorum, "quorum");
    tag(b.infected, fmt("infetto %.0f", b.infected));
    tag(b.is_sentinel(), "vedetta");
    tag(b.predator(), b.is_flanker() ? "aggiratore" : "inseguitore");
    tag(!b.predator(), b.is_hawk() ? "falco" : "colomba");
    tag(b.predator() && (b.lurking || b.is_trapper()), b.lurking ? "appostato" : "tende trappole");
    tag(b.explore, "esplora");
    tag(b.food_mem.has_value(), "ricorda cibo");
    tag(b.liar, "bugiardo");
    tag(b.feign, "finge di essere morto");
    tag(b.plan.has_value(), "ha un piano");
    tag(b.yield_t, "cede il posto");
    tag(b.role != Role::None, role_name(b.role));
    tag(b.playing, "gioca");
    tag(!b.allies.empty(), fmt("%d alleati", static_cast<int>(b.allies.size())));
    tag(b.favored, fmt("allevato %+d", b.favored));
    tag(!b.predator() && g[G_hunter] >= C::HUNTER_MIN, "caccia protozoi");
    tag(b.swim_power() >= C::SWIM_SAFE, "nuotatore");
    tag(b.crossed, fmt("fiumi passati %d", b.crossed));
    tag(b.river_in.has_value(), "in acqua");
    tag(b.persister, "persistente");
    tag(b.filament, "filamento SOS");
    tag(b.swarmer, "sciamatore");
    tag(b.heat_shock, "shock termico");
    tag(b.crispr, "CRISPR");
    tag(b.hybrid_far, "ibrido lontano");
    tag(true, g[G_aerobic] > 0.5 ? "respira" : "fermenta");
    tag(g[G_photo] > 0.5, "fotosintetico");
    tag(b.reserve > 1, fmt("riserva %.0f", b.reserve));
    tag(true, g[G_gram] >= C::GRAM_POSITIVE ? "Gram+" : "Gram-");
    tag(g[G_capsule] >= 0.5, "capsula");
    tag(g[G_t6ss] >= 0.5, "siringa T6SS");
    tag(g[G_nfix] >= 0.5, "fissa azoto");
    tag(b.prophage, "profago");
    tag(b.rpos, "fase stazionaria");
    tag(b.bdello, "bdelloplasto");
    if (!line.empty()) put(" " + line, TAG_COLOR);

    put(fmt(" AI rot %+.1f spinta %.1f voce %+.1f", b.last_turn, b.last_thrust, b.voice));
    put(fmt(" scatto %.1f  sorpresa %.2f", b.last_sprint, b.surprise));
    put(fmt(" occhi %.1f udito %.1f olfatto %.1f", g[G_eyesight], g[G_hearing], g[G_smell]), {170, 200, 230});
    put(fmt(" fame %.1f paura %.1f sazio %.1f", b.hunger, b.fear, b.satiety), {255, 200, 150});
    const std::string mode = b.spore                         ? "SPORA"
                             : b.dormant                     ? fmt("LETARGO %d/%d", b.dormant, I(C::DORMANCY_TICKS))
                             : b.drinking && b.water < 0.99  ? "BEVE"
                             : b.resting                     ? "FERMO (recupera)"
                             : b.last_sprint > 0.6           ? "SCATTO"
                                                             : "in movimento";
    put(" " + mode + (b.dormant ? "" : fmt(" consumo %.2f", b.metabolism())));
    if (b.predator()) {
        put(fmt(" dieta %.2f prede %d branco %d", g[G_diet], b.kills, b.pack));
        // (i bersagli di un morto non esistono più)
        const Body *t = b.alive ? b.target : nullptr;
        put(!b.alive                 ? " "
            : t && t->corpse         ? " mangia un cadavere"
            : t && t->is_predator()  ? " punta un carnivoro"
            : t                      ? " vede una preda"
            : b.shared               ? " segue compagno"
            : b.grazing              ? " senza prede: mangia vegetale"
                                     : " esplora");
    }
    return y;
}

int Renderer::population_graph(const World &w, int x, int y, int gw, int gh) {
    scr.fill(GRAPH_BG, {x, y, gw, gh});
    scr.rect(GRAPH_EDGE, {x, y, gw, gh});
    if (w.history.size() >= 2) {
        double max_pop = 1, max_food = 1;
        for (const auto &h : w.history) {
            max_pop = std::max(max_pop, h.population);
            max_food = std::max(max_food, h.food);
        }
        const double n = C::HISTORY_LEN - 1;
        auto draw = [&](double World::HistoryPoint::*field, double top, Color c) {
            std::vector<Point> pts;
            for (size_t i = 0; i < w.history.size(); i++)
                pts.push_back({x + 1 + (gw - 2) * i / n, y + gh - 2 - (gh - 4) * w.history[i].*field / top});
            scr.lines(c, pts);
        };
        draw(&World::HistoryPoint::food, max_food, FOOD_COLOR);
        draw(&World::HistoryPoint::population, max_pop, POP_COLOR);
        draw(&World::HistoryPoint::predators, max_pop, CARN_COLOR);
    }
    scr.text("popolazione / carnivori / cibo", x + 4, y + 2, DIM);
    return y + gh;
}
