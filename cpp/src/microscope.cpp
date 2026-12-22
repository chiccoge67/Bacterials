// MICROSCOPIO: il campo come lo vedrebbe un biologo all'oculare (tasto Y).
//
//   campo chiaro        fondo luminoso, cellule trasparenti con la membrana scura
//   contrasto di fase   fondo grigio, cellule scure con un alone di luce
//   fluorescenza        buio: brilla solo il gene marcato, tanto più quanto è alto
//
// Una parte dei batteri sta sopra o sotto il piano di fuoco: si disegna prima e
// si sfoca insieme allo sfondo. Cambia solo il disegno, mai la simulazione.
#include "render.h"

namespace {
// Geni che si possono marcare, con il colore del marcatore
struct Dye {
    const char *label;
    int gene;                          // un Gene, oppure -1 = colonia
    Color color;
};
const Dye DYES[] = {
    {"colonie (ogni ceppo il suo colore)", -1, {0, 0, 0}},
    {"velocità", G_max_speed, {60, 255, 90}},
    {"tossine", G_toxin, {255, 40, 200}},
    {"batteriocine", G_bacteriocin, {255, 90, 60}},
    {"resistenza", G_resistance, {255, 190, 40}},
    {"fotosintesi", G_photo, {255, 40, 40}},
    {"respirazione", G_aerobic, {60, 200, 255}},
    {"nuoto", G_swim, {80, 120, 255}},
    {"capsula", G_capsule, {190, 255, 250}},
    {"cacciatori di protozoi", G_hunter, {255, 240, 70}},
};
constexpr int N_DYES = static_cast<int>(std::size(DYES));

// Numero fisso per ogni batterio (0..1): la sua altezza rispetto al piano di fuoco
double depth_of(const Bacterium &b) {
    uint32_t h = static_cast<uint32_t>(b.id) * 2654435761u;
    return ((h ^ (h >> 15)) & 1023) / 1024.0;
}
Color scaled(Color c, double k) {
    auto ch = [k](int v) { return clampi(static_cast<int>(v * k), 0, 255); };
    return {ch(c.r), ch(c.g), ch(c.b)};
}
Color between(Color a, Color b, double k) {
    return {I(a.r + (b.r - a.r) * k), I(a.g + (b.g - a.g) * k), I(a.b + (b.b - a.b) * k)};
}
// Contorno allargato o ristretto intorno al centro
void resized(std::vector<Point> &out, const std::vector<Point> &pts, Point p, double k) {
    out.clear();
    for (const Point &q : pts) out.push_back({p.x + (q.x - p.x) * k, p.y + (q.y - p.y) * k});
}
}  // namespace

const char *Renderer::lens_name() const {
    static thread_local std::string text;
    switch (lens) {
        case Lens::Bright: text = "Microscopio: campo chiaro  (Y cambia)"; break;
        case Lens::Phase: text = "Microscopio: contrasto di fase  (Y cambia)"; break;
        case Lens::Fluorescence: text = std::string("Fluorescenza: ") + DYES[dye].label + "  (8 cambia gene, Y esce)"; break;
        default: text.clear();
    }
    return text.c_str();
}

void Renderer::next_dye() { dye = (dye + 1) % N_DYES; }

// Il terreno visto attraverso le lenti: i colori del gioco diventano quelli della lente
void Renderer::lens_background() {
    const Rect v = view_rect();
    scr.soften(v, I(C::MICRO_BLUR * clamp(4 * zoom, 1, 9)));
    for (int y = v.y; y < v.bottom(); y++) {
        uint32_t *p = scr.row(y);
        for (int x = v.x; x < v.right(); x++) {
            const int r = p[x] >> 16 & 255, g = p[x] >> 8 & 255, b = p[x] & 255;
            Color c;
            if (lens == Lens::Bright)          // luce che attraversa: più materia, più colore
                c = {236 - (g + b) * 26 / 100, 236 - (r + b) * 20 / 100, 224 - (r + g) * 22 / 100};
            else if (lens == Lens::Phase) {
                const int s = 104 + (r + g + b) * 12 / 100;
                c = {s - 6, s + 2, s - 2};
            } else c = {r * 9 / 100, 3 + g * 10 / 100, 9 + b * 13 / 100};
            p[x] = Canvas::pack({clampi(c.r, 0, 255), clampi(c.g, 0, 255), clampi(c.b, 0, 255)});
        }
    }
}

void Renderer::lens_cell(const World &w, const Bacterium &b, bool blurred) {
    const Point p = to_screen(b.x, b.y);
    const double r = b.radius * zoom;
    static thread_local std::vector<Point> pts, other;
    if (b.spore) {
        pts.clear();
        for (int k = 0; k < 14; k++) pts.push_back({p.x + std::cos(k * TAU / 14) * r * 0.7, p.y + std::sin(k * TAU / 14) * r * 0.7});
    } else outline(pts, b, p, r, w.tick * 0.35 * std::min(1.0, std::hypot(b.vx, b.vy)) + b.id);
    const Color body = b.omnivore()    ? Color{255, 140, 30}
                       : b.predator() ? Color{230, 40, 40}
                                      : veg_color(b.gene(G_hue), 1.0);
    const double alive = b.dormant || b.persister || b.spore ? 0.35 : 1.0;

    if (lens == Lens::Fluorescence) {
        const Dye &d = DYES[dye];
        double level = 0.75;
        Color light = body;
        if (d.gene >= 0) {
            const GeneInfo &g = GENES[d.gene];
            level = (b.gene(static_cast<Gene>(d.gene)) - g.lo) / (g.hi - g.lo);
            light = d.color;
        }
        level = (0.05 + 0.95 * level) * alive;
        if (r < 2) {
            scr.ink(256, true);
            scr.fill(scaled(light, level), {I(p.x) - 1, I(p.y) - 1, 2, 2});
            scr.ink(256);
            return;
        }
        scr.ink(256, true);
        scr.polygon(scaled(light, level * 0.55), pts);
        resized(other, pts, p, 0.72);
        scr.polygon(scaled(light, level * 0.35), other);
        scr.polygon(scaled(light, level * 0.4 + 0.05), pts, std::max(1, I(zoom)));
        if (r >= 5 && !blurred) {
            // DNA colorato di blu (DAPI), come nei preparati veri
            const double a = b.heading, apart = r * (0.3 + 0.65 * b.pinched());
            for (int side : {-1, 1})
                scr.circle({40, 60, 190}, I(p.x + std::cos(a) * apart * side), I(p.y + std::sin(a) * apart * side), std::max(2, I(r * 0.33)));
        }
        scr.ink(256);
        return;
    }

    const bool bright = lens == Lens::Bright;
    if (r < 2) {
        scr.fill(bright ? scaled(body, 0.55) : Color{52, 58, 56}, {I(p.x) - 1, I(p.y) - 1, 2, 2});
        return;
    }
    if (bright) {
        const Color ink = scaled(body, 0.62), wall = scaled(body, 0.28);
        if (r >= 3.5 && !blurred) {
            scr.ink(120);
            draw_flagella(w, b, p, r, wall);
        }
        scr.ink(I(110 * alive) + 20);
        scr.polygon(ink, pts);                                         // citoplasma trasparente
        scr.ink(70);
        resized(other, pts, p, 0.75);
        scr.polygon({255, 255, 250}, other);                           // al centro passa più luce
        scr.ink(210);
        scr.polygon(wall, pts, std::max(1, I(zoom * 0.9)));            // membrana
    } else {
        // alone chiaro fuori, corpo scuro dentro
        resized(other, pts, p, 1.0 + 3.0 / (r + 4));
        scr.ink(130);
        scr.polygon({226, 234, 226}, other, std::max(2, I(zoom * 1.8)));
        if (r >= 3.5 && !blurred) {
            scr.ink(90);
            draw_flagella(w, b, p, r, {190, 198, 190});
        }
        scr.ink(I(170 * alive) + 60);
        scr.polygon(between({44, 50, 48}, body, 0.16), pts);
        scr.ink(200);
        scr.polygon({24, 28, 27}, pts, std::max(1, I(zoom * 0.7)));
    }
    if (r >= 5 && !blurred && !b.spore) {
        // dentro la cellula: DNA, granuli di riserva, ribosomi
        const double ca = std::cos(b.heading), sa = std::sin(b.heading), apart = r * (0.28 + 0.67 * b.pinched());
        auto inside = [&](double lx, double ly) { return Point{p.x + (lx * ca - ly * sa) * r, p.y + (lx * sa + ly * ca) * r}; };
        scr.ink(120);
        for (int side : {-1, 1}) {
            const double t = w.tick * 0.02 + b.id;
            const Point q = inside(side * apart / r + 0.06 * std::sin(t), 0.08 * std::cos(t * 1.3));
            scr.circle(bright ? Color{70, 50, 110} : Color{130, 138, 134}, I(q.x), I(q.y), std::max(2, I(r * 0.27)));
        }
        const int fat = clampi(I(b.reserve / 8), 0, 4);
        for (int k = 0; k < fat; k++) {
            const Point q = inside(0.75 * std::cos(k * 2.4 + b.id), 0.42 * std::sin(k * 2.4 + b.id));
            scr.ink(200);
            scr.circle({250, 250, 225}, I(q.x), I(q.y), std::max(1, I(r * 0.12)));
        }
        if (r >= 12) {
            scr.ink(90);
            for (int k = 0; k < 22; k++) {
                const double a = k * 2.399 + b.id, d = std::sqrt((k + 0.5) / 22);
                const Point q = inside(1.05 * d * std::cos(a), 0.6 * d * std::sin(a));
                scr.circle(bright ? Color{60, 40, 40} : Color{150, 156, 150}, I(q.x), I(q.y), std::max(1, I(r * 0.035)));
            }
        }
    }
    scr.ink(256);
}

// Il bordo dell'oculare: la luce cala verso gli angoli
void Renderer::lens_vignette() {
    const Rect v = view_rect();
    const double cx = v.w / 2.0, cy = v.h / 2.0, k = C::MICRO_VIGNETTE;
    if (k <= 0) return;
    for (int y = v.y; y < v.bottom(); y++) {
        uint32_t *p = scr.row(y);
        const double dy = (y - cy) / cy;
        for (int x = v.x; x < v.right(); x++) {
            const double dx = (x - cx) / cx, d = dx * dx * 0.8 + dy * dy * 0.8 - 0.45;
            if (d > 0) p[x] = mix(p[x], 0xFF000000u, I(std::min(1.0, d * d * 1.6 + d * 0.4) * 256 * k));
        }
    }
}

void Renderer::microscope(const World &w, const Bacterium *selected) {
    scr.set_clip(view_rect());
    draw_terrain(w);
    draw_waters(w);
    if (w.has_walls) draw_walls(w);
    lens_background();
    draw_motes(w);
    // prima chi è fuori fuoco, che si sfoca con lo sfondo; poi chi è sul piano di fuoco
    const double out = C::MICRO_BLUR > 0 && zoom >= 0.4 ? C::MICRO_DEPTH : 0.0;
    for (const auto &b : w.bacteria)
        if (visible(b->x, b->y) && b.get() != selected && depth_of(*b) < out) lens_cell(w, *b, true);
    if (out > 0) scr.soften(view_rect(), I(C::MICRO_BLUR * clamp(2.2 * zoom, 2, 6)));
    // protozoi e cadaveri: ombre grandi e trasparenti
    scr.ink(lens == Lens::Fluorescence ? 60 : 120);
    draw_protozoa(w);
    draw_corpses(w);
    draw_bonds(w);
    scr.ink(256);
    for (const Bdello &b : w.natura.bdellos)
        if (visible(b.x, b.y)) {
            const Point s = to_screen(b.x, b.y);
            scr.circle(lens == Lens::Fluorescence ? Color{250, 230, 60} : Color{40, 36, 20}, I(s.x), I(s.y), std::max(1, I(1.4 * zoom)));
        }
    for (const auto &b : w.bacteria)
        if (visible(b->x, b->y) && (b.get() == selected || depth_of(*b) >= out)) lens_cell(w, *b, false);
    if (lens == Lens::Fluorescence) scr.bloom(view_rect(), I(clamp(9 * zoom, 5, 26)), C::MICRO_GLOW);
    lens_vignette();
    if (selected && selected->alive) draw_selection(*selected);
    scr.clear_clip();
}
