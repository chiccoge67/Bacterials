#include "dashboard.h"

#include "parallel.h"

#include <SDL_keycode.h>

static const char *const TABS[] = {"Panoramica", "Colonie", "Ecologia", "Evoluzione", "Biologia", "Corpi e mondo",
                                   "Parametri", "Parametri nuovi"};
static constexpr int N_TABS = 8, FIRST_PARAMS = 6;      // le ultime due schede hanno i cursori
static constexpr Color CARD{24, 28, 42}, EDGE{60, 70, 100}, TXT{215, 220, 235}, FAINT{130, 140, 165},
    ACCENT{255, 210, 120}, TRACK{40, 46, 66}, BUTTON{60, 70, 110};
static constexpr int N_SERIES = 8;
static constexpr Color SERIES[N_SERIES] = {{110, 200, 255}, {235, 90, 90},   {150, 230, 120}, {240, 200, 90},
                                           {200, 150, 255}, {255, 150, 200}, {120, 230, 220}, {255, 170, 90}};

// PARAMETRI MODIFICABILI: nome, minimo, massimo, descrizione
static const struct {
    const char *name;
    double lo, hi;
    const char *descr;
    int page = 0;                          // 0 = scheda Parametri, 1 = Parametri nuovi
} LIVE_PARAMS[] = {
    {"FOOD_REGROW_TOTAL", 0.0, 120.0, "cibo che ricresce per tick"},
    {"FOOD_TO_ENERGY", 5.0, 120.0, "energia per unità di cibo"},
    {"FOOD_PUSH", 0.0, 1.0, "spinta sul cibo di chi passa"},
    {"FOOD_SPRING", 0.005, 0.1, "rimbalzo: molla del cibo"},
    {"FOOD_WAVE", 0.0, 0.3, "onda verso il cibo vicino"},
    {"FOOD_DAMPING", 0.01, 0.3, "attrito del cibo che rimbalza"},
    {"BASE_METABOLISM", 0.005, 0.08, "metabolismo di base"},
    {"MOVE_COST", 0.0, 0.2, "costo del movimento"},
    {"WATER_LOSS", 0.0, 0.004, "sete: acqua persa per tick"},
    {"MUTATION_RATE", 0.0, 0.6, "probabilità di mutazione di un gene"},
    {"MUTATION_STRENGTH", 0.0, 0.3, "ampiezza delle mutazioni"},
    {"CARNIVORE_MUTATION_STRESS", 0.0, 0.2, "nascita di carnivori in carestia"},
    {"CARNIVORE_SPEED_FACTOR", 0.3, 1.2, "velocità dei carnivori"},
    {"PREDATION_EFFICIENCY", 0.1, 1.0, "energia presa dalla preda"},
    {"CATCH_REACH", 1.0, 2.0, "balzo dei carnivori"},
    {"OMNI_PLANT_ENERGY", 0.0, 1.0, "onnivori: resa del vegetale"},
    {"OMNI_GRAZE_BELOW", 0.0, 1.0, "onnivori: fame per il vegetale"},
    {"TOXIN_DAMAGE", 0.0, 0.02, "danno delle tossine"},
    {"PHAGE_INFECT", 0.0, 0.05, "contagio dei fagi"},
    {"HGT_RATE", 0.0, 0.02, "scambio di geni a contatto"},
    {"BACTERIOCIN_DAMAGE", 0.0, 0.03, "danno delle batteriocine"},
    {"CONJ_RATE", 0.0, 0.1, "incroci tra colonie"},
    {"HYBRID_COLONY_CHANCE", 0.0, 1.0, "ibridi che fondano colonie"},
    {"RIVER_COST", 0.0, 4.0, "fatica nel fiume (annegamento)"},
    {"RIVER_FLOW", 0.0, 3.0, "corrente dei fiumi"},
    {"PROTO_SPEED", 0.0, 2.0, "velocità dei protozoi"},
    {"PROTO_GAIN", 0.0, 1.0, "energia dei protozoi per batterio"},
    {"PROTO_MAX", 0, 100, "numero massimo di protozoi"},
    {"PROTO_METABOLISM", 0.0, 1.0, "consumo dei protozoi"},
    {"HUNTER_DAMAGE", 0.0, 10.0, "forza dei cacciatori di protozoi"},
    {"LEARN_RATE", 0.0, 0.2, "velocità di apprendimento"},
    {"ENV_STRESS_COST", 0.0, 2.0, "costo di temperatura e pH sbagliati"},
    {"MUD_SPEED", 0.1, 1.0, "fango: velocità", 1},
    {"GEL_SPEED", 0.1, 1.0, "gel: velocità", 1},
    {"GEL_SHIELD", 0.0, 1.0, "gel: tossine che passano", 1},
    {"CAVE_MAX_RADIUS", 4.0, 20.0, "cunicoli: raggio massimo", 1},
    {"SPHERE_SPEED", 0.0, 0.6, "sfere: lentezza", 1},
    {"SPHERE_SAVE", 0.0, 0.8, "sfere: acqua risparmiata", 1},
    {"ROD_EAT", 0.0, 0.8, "bastoncini lunghi: più cibo", 1},
    {"ROD_LOSS", 0.0, 1.0, "bastoncini lunghi: più sete", 1},
    {"SPIRAL_EAT", 0.0, 0.5, "spirali: cibo in meno", 1},
    {"FLAGELLUM_SPEED", 0.0, 0.2, "velocità per ogni flagello", 1},
    {"FLAGELLUM_COST", 0.0, 0.1, "costo di ogni flagello", 1},
    {"SOFT_DENT", 0.0, 1.5, "corpi morbidi: ammaccature", 1},
    {"SOFT_SPRING", 0.01, 0.2, "corpi morbidi: elasticità", 1},
    {"DIVIDE_TICKS", 0, 200, "tick per dividersi in due", 1},
    {"CURRENT_SPEED", 0.0, 1.5, "correnti: velocità dei vortici", 1},
    {"CURRENT_CARRY", 0.0, 1.0, "correnti: trascinano i batteri", 1},
    {"CURRENT_FOOD", 0.0, 3.0, "correnti: trascinano il cibo", 1},
    {"CURRENT_STIR", 0.0, 20.0, "acqua smossa da chi nuota", 1},
    {"WAKE_PULL", 0.0, 1.0, "scia: quanto tira chi segue", 1},
    {"SYMB_LOSS", 0.0, 0.5, "simbiosi: vie che si perdono", 1},
    {"SYMB_SYNERGY", 0.0, 1.0, "simbiosi: resa in più in coppia", 1},
    {"MULTI_JUMP", 0.0, 0.05, "corpi: mutazione adesiva", 1},
    {"MULTI_SHARE", 0.0, 0.2, "corpi: energia che passa", 1},
    {"MULTI_BULK", 0.0, 0.5, "corpi: difesa dai carnivori", 1},
    {"BIG_COLONIES", 0, 10000, "batteri al massimo (0 = 1500)", 1},
    {"BIG_FOOD", 1.0, 20.0, "cibo in più per le colonie enormi", 1},
    {"MICRO_BLUR", 0.0, 3.0, "microscopio: sfocatura", 1},
    {"MICRO_DEPTH", 0.0, 1.0, "microscopio: batteri fuori fuoco", 1},
};

Dashboard::Dashboard(Renderer &renderer) : scr(renderer.scr) {
    for (auto &p : LIVE_PARAMS)
        if (const Param *param = find_param(p.name)) live.push_back({param, p.lo, p.hi, *param->value, p.descr, {}, p.page});
}

// --- comandi ---------------------------------------------------------------------------

void Dashboard::key(int k) {
    if (k == SDLK_TAB || k == SDLK_ESCAPE) open = false;
    else if (k == SDLK_RIGHT || k == SDLK_PAGEDOWN) tab = (tab + 1) % N_TABS;
    else if (k == SDLK_LEFT || k == SDLK_PAGEUP) tab = (tab + N_TABS - 1) % N_TABS;
    else if (k >= SDLK_1 && k < SDLK_1 + N_TABS) tab = k - SDLK_1;
}

void Dashboard::mouse_down(int x, int y, const World &w) {
    for (size_t i = 0; i < tabs.size(); i++)
        if (tabs[i].contains(x, y)) {
            tab = static_cast<int>(i);
            return;
        }
    if (tab < FIRST_PARAMS) return;
    if (reset_button.contains(x, y)) {
        for (Live &l : live)
            if (l.page == tab - FIRST_PARAMS) *l.param->value = l.initial;
        changes.push_back({w.tick, "tutti=valori iniziali", ""});
        return;
    }
    for (size_t i = 0; i < live.size(); i++) {
        if (live[i].page != tab - FIRST_PARAMS) continue;
        const Rect s = live[i].slider;
        if (Rect{s.x, s.y - 5, s.w, s.h + 10}.contains(x, y)) {
            drag = static_cast<int>(i);
            set_from_mouse(x, w);
            return;
        }
    }
}

void Dashboard::set_from_mouse(int x, const World &w) {
    Live &l = live[drag];
    double v = l.lo + (l.hi - l.lo) * clamp(static_cast<double>(x - l.slider.x) / std::max(1, l.slider.w), 0, 1);
    v = l.param->type == Param::INTEGER ? std::nearbyint(v) : std::stod(fmt("%.4g", v));
    if (*l.param->value == v) return;
    *l.param->value = v;
    const Change c{w.tick, fmt("%s=%.4g", l.param->name, v), l.param->name};
    if (!changes.empty() && changes.back().name == c.name) changes.back() = c;
    else changes.push_back(c);
    if (changes.size() > 12) changes.erase(changes.begin());
}

// --- disegno ---------------------------------------------------------------------------------

int Dashboard::put(const std::string &s, double x, double y, Color c, FontKind f) {
    scr.text(s, x, y, c, f);
    return static_cast<int>(y) + scr.line_height(f);
}

Rect Dashboard::card(Rect b, const std::string &title) {
    scr.round_rect(CARD, b, 6);
    scr.round_rect(EDGE, b, 6, false);
    if (!title.empty()) put(title, b.x + 10, b.y + 6, ACCENT);
    return {b.x + 10, b.y + 26, b.w - 20, b.h - 34};
}

// Grafico a linee dallo storico completo
void Dashboard::chart(Rect b, const World &w, const std::vector<Line> &lines) {
    if (b.w < 20 || b.h < 10) return;
    scr.fill({16, 18, 28}, b);
    const auto &rows = w.history_full;
    if (rows.size() < 2) {
        put("(dati in arrivo...)", b.x + 6, b.y + 4, FAINT, FontKind::Small);
        return;
    }
    double top = 1e-9;
    std::vector<int> cols;
    for (const Line &l : lines) {
        cols.push_back(history_column(l.column));
        for (const HistoryRow &row : rows) top = std::max(top, static_cast<double>(row.values[cols.back()]));
    }
    const int digits = top > 5 ? 0 : 2;
    std::vector<Point> pts;
    for (size_t j = 0; j < lines.size(); j++) {
        pts.clear();
        for (size_t i = 0; i < rows.size(); i++)
            pts.push_back({b.x + static_cast<double>(i) * (b.w - 1) / (rows.size() - 1),
                           b.bottom() - 1 - rows[i].values[cols[j]] / top * (b.h - 4)});
        scr.lines(lines[j].color, pts, 2);
        put(fmt("%s %.*f", lines[j].label, digits, rows.back().values[cols[j]]), b.x + 6 + 150 * static_cast<int>(j),
            b.y + 2, lines[j].color, FontKind::Small);
    }
    put(fmt("max %.*f", digits, top), b.right() - 70, b.bottom() - 14, FAINT, FontKind::Small);
}

void Dashboard::bars(Rect b, const std::vector<std::pair<std::string, double>> &items, int hue) {
    if (items.empty()) return;
    double top = 1e-9;
    for (auto &it : items) top = std::max(top, it.second);
    const int bh = std::min(22, std::max(10, b.h / static_cast<int>(items.size()) - 4));
    int y = b.y;
    for (size_t i = 0; i < items.size(); i++, y += bh) {
        put(items[i].first, b.x, y, TXT, FontKind::Small);
        const int len = I((b.w - 220) * items[i].second / top);
        scr.fill(SERIES[(hue + i) % N_SERIES], {b.x + 150, y + 2, std::max(1, len), bh - 4});
        put(fmt("%.*f", top > 5 ? 0 : 2, items[i].second), b.x + 156 + len, y, FAINT, FontKind::Small);
    }
}

void Dashboard::draw(const World &w) {
    const int W = scr.width(), H = scr.height();
    scr.clear_clip();
    scr.fill(BG, {0, 0, W, H});
    put("BACTERIALS · DASHBOARD", 16, 10, ACCENT, FontKind::Big);
    put(fmt("tick %d   (TAB chiude · ←/→ o 1-8 cambiano scheda · la simulazione continua)", w.tick), 330, 14, FAINT);
    tabs.clear();
    int x = 16;
    for (int i = 0; i < N_TABS; i++) {
        const Rect b{x, 40, scr.text_width(TABS[i]) + 24, 26};
        scr.round_rect(i == tab ? BUTTON : CARD, b, 5);
        put(TABS[i], x + 12, 44, i == tab ? WHITE : FAINT);
        tabs.push_back(b);
        x += b.w + 6;
    }
    using Page = void (Dashboard::*)(const World &, const Stats &, Rect);
    static constexpr Page PAGES[N_TABS] = {&Dashboard::overview,  &Dashboard::colonies, &Dashboard::ecology,
                                           &Dashboard::evolution, &Dashboard::biology,  &Dashboard::bodies,
                                           &Dashboard::params,    &Dashboard::params};
    (this->*PAGES[tab])(w, w.stats(), {16, 76, W - 32, H - 92});
}

// --- schede -------------------------------------------------------------------------------------

void Dashboard::overview(const World &w, const Stats &s, Rect a) {
    const std::pair<const char *, std::string> tiles[] = {
        {"Popolazione", fmt("%.0f", s.popolazione)}, {"Vegetariani", fmt("%.0f", s.vegetariani)},
        {"Carnivori", fmt("%.0f", s.carnivori)},     {"Onnivori", fmt("%.0f", s.onnivori)},
        {"Protozoi", fmt("%.0f", s.protozoi)},
        {"Colonie vive", fmt("%.0f", s.colonie_vive)}, {"Specie vive", fmt("%.0f", s.specie_vive)},
        {"QI colonia", s.qi < 0 ? "..." : fmt("%.0f", s.qi)}, {"Generazione max", fmt("%.0f", s.gen_max)}};
    const int n = static_cast<int>(std::size(tiles)), tw = (a.w - (n - 1) * 10) / n;
    int x = a.x;
    for (auto &t : tiles) {
        card({x, a.y, tw, 70});
        put(t.first, x + 10, a.y + 8, FAINT, FontKind::Small);
        put(t.second, x + 10, a.y + 28, WHITE, FontKind::Big);
        x += tw + 10;
    }
    const int h = (a.h - 90) / 2, half = (a.w - 10) / 2;
    chart(card({a.x, a.y + 80, a.w, h}, "Popolazione"), w,
          {{"vegetariani", "vegetariani", SERIES[0]}, {"carnivori", "carnivori", SERIES[1]},
           {"onnivori", "onnivori", SERIES[7]}, {"protozoi", "protozoi", SERIES[4]}});
    chart(card({a.x, a.y + 90 + h, half, h}, "Colonie e specie vive"), w,
          {{"colonie_vive", "colonie", SERIES[5]}, {"specie_vive", "specie", SERIES[3]}});
    chart(card({a.x + half + 10, a.y + 90 + h, half, h}, "Indice di intelligenza"), w, {{"qi", "QI", SERIES[3]}});
}

void Dashboard::colonies(const World &w, const Stats &, Rect a) {
    const Colonies &cols = w.colonies;
    const Rect box = card({a.x, a.y, a.w, a.h * 2 / 3}, "Colonie (vive per prime)");
    const std::pair<const char *, int> heads[] = {{"nome", 22},        {"membri", 290},   {"veg/carn", 370},
                                                  {"picco", 470},      {"specialità", 540}, {"rapporti", 690},
                                                  {"storia", a.w - 260}};
    int y = box.y;
    for (auto &h : heads) put(h.first, box.x + h.second, y, FAINT, FontKind::Small);
    y += 18;
    std::vector<const Colony *> order;
    for (const Colony &c : cols.list) order.push_back(&c);
    std::stable_sort(order.begin(), order.end(), [](auto *p, auto *q) { return p->alive > q->alive; });
    for (const Colony *c : order) {
        if (y > box.bottom() - 18) break;
        const Color color = Renderer::veg_color(c->hue, c->alive ? 1.0 : 0.2), ink = c->alive ? TXT : FAINT;
        scr.fill(color, {box.x, y + 2, 14, 12});
        put(text_cut(c->name, 28) + (c->alive ? "" : " †"), box.x + 22, y, ink);
        put(fmt("%d", c->alive), box.x + 290, y, ink);
        put(fmt("%d/%d", c->veg, c->carn), box.x + 370, y, ink);
        put(fmt("%d", c->peak), box.x + 470, y, ink);
        put(c->label, box.x + 540, y, ink);
        std::string rel;
        for (const Colony &o : cols.list) {
            if (o.id == c->id || !o.alive || !c->alive) continue;
            const Relation k = cols.relation(c->id, o.id);
            if (k == Relation::Rival) continue;
            rel += (rel.empty() ? "" : " ") + std::string(k == Relation::Ally ? "+" : "×") + text_cut(o.name, 6);
        }
        put(rel.empty() ? "-" : text_cut(rel, 40), box.x + 690, y, ink, FontKind::Small);
        const size_t n = std::min<size_t>(120, c->history.size());
        if (n > 1) {
            const int *hist = c->history.data() + c->history.size() - n;
            const double top = std::max(1, *std::max_element(hist, hist + n));
            std::vector<Point> pts;
            for (size_t i = 0; i < n; i++)
                pts.push_back({box.x + a.w - 260 + static_cast<double>(i) * 200 / (n - 1), y + 14 - hist[i] / top * 12});
            scr.lines(color, pts);
        }
        y += 19;
    }
    put("+ = alleata   × = in guerra   (le altre sono rivali)", box.x, box.bottom() - 12, FAINT, FontKind::Small);

    const Rect facts = card({a.x, a.y + a.h * 2 / 3 + 10, a.w, a.h / 3 - 10}, "Fatti tra colonie");
    y = facts.y;
    for (auto it = cols.log.rbegin(); it != cols.log.rend() && y <= facts.bottom() - 14; ++it)
        y = put(fmt("tick %6d  %s", it->first, it->second.c_str()), facts.x, y, TXT, FontKind::Small);
    put(fmt("incroci %d   ibridi %d   alleanze fatte %d   guerre %d   uccisi dalle batteriocine %d", cols.conjugations,
            cols.hybrids, cols.alliances_made, cols.wars, cols.bacteriocin_kills),
        facts.x + 420, facts.y - 20, ACCENT, FontKind::Small);
}

void Dashboard::ecology(const World &w, const Stats &s, Rect a) {
    const int half = (a.w - 10) / 2, x2 = a.x + half + 10, y2 = a.y + a.h / 2 + 5, h = a.h / 2 - 5;
    std::vector<std::pair<std::string, double>> deaths = w.deaths.items;
    std::stable_sort(deaths.begin(), deaths.end(), [](auto &p, auto &q) { return p.second > q.second; });
    if (deaths.size() > 14) deaths.resize(14);
    bars(card({a.x, a.y, half, h}, "Cause di morte"), deaths);

    const Rect food = card({x2, a.y, half, h}, "Cibo");
    int y = food.y;
    for (int k = 0; k < 3; k++) {
        const double *c = C::FOOD_KIND_COLOR + 3 * k;
        scr.fill({I(c[0]), I(c[1]), I(c[2])}, {food.x, y + 3, 12, 12});
        y = put(fmt("  %s oasi %3.0f   energia ×%.1f   gusto medio %.2f", text_pad(C::FOOD_KINDS[k], 9).c_str(),
                    s.oasi_tipo[k], C::FOOD_KIND_ENERGY[k], s.gusto[k]),
                food.x + 6, y, TXT);
    }
    y += 6;
    y = put(fmt("enzimi medi: proteasi %.2f   lipasi %.2f", s.genes[G_protease], s.genes[G_lipase]), food.x, y, TXT);
    y = put(fmt("cibo totale %.0f   oasi seccate %d", s.cibo, w.oases_dried), food.x, y, TXT);
    put(fmt("orti %.0f   muri costruiti %.0f", s.orti, s.muri_costruiti), food.x, y, TXT);

    auto page = [&](Rect box, const std::vector<std::string> &lines, const std::vector<Line> &plot) {
        int yy = box.y;
        for (auto &l : lines) yy = put(l, box.x, yy, TXT);
        chart({box.x, yy + 6, box.w, box.bottom() - yy - 8}, w, plot);
    };
    page(card({a.x, y2, half, h}, "Predatori esterni (protozoi)"),
         {fmt("protozoi vivi %.0f   arrivati dall'esterno %.0f", s.protozoi, s.protozoi_arrivati),
          fmt("batteri mangiati dai protozoi %.0f", s.mangiati_protozoi),
          fmt("protozoi uccisi dai cacciatori %.0f", s.protozoi_uccisi),
          fmt("cacciatori di protozoi %.0f   gene medio %.2f", s.cacciatori, s.genes[G_hunter])},
         {{"protozoi", "protozoi", SERIES[4]}, {"cacciatori", "cacciatori", SERIES[2]}});
    page(card({x2, y2, half, h}, "Fiumi e ambiente"),
         {fmt("fiumi %d   batteri in acqua %.0f", static_cast<int>(w.river_lines.size()), s.in_acqua),
          fmt("annegati %.0f   attraversamenti riusciti %.0f", s.annegati, s.attraversamenti),
          fmt("nuotatori (gene ≥ %g) %.0f   gene medio %.2f", C::SWIM_SAFE, s.nuotatori, s.genes[G_swim]),
          fmt("biofilm %.0f   spore %.0f   letargo %.0f", s.biofilm, s.spore, s.letargo),
          fmt("infetti da fagi %.0f   geni scambiati %.0f", s.infetti, s.geni_scambiati),
          fmt("evento in corso: %s", w.event == Event::None ? "nessuno" : event_name(w.event))},
         {{"nuotatori", "nuotatori", SERIES[0]}, {"annegati", "annegati", SERIES[1]}});
}

void Dashboard::evolution(const World &w, const Stats &s, Rect a) {
    const Rect box = card(a, "Geni: valore medio (barra = posizione nell'intervallo del gene)");
    static constexpr int ROWS = N_GENES - 1 + N_TRAITS;                    // tutti meno il colore, più i tratti
    const int colw = (box.w - 20) / 2, per = (ROWS + 1) / 2, lh = std::min(30, (box.h - 10) / per);
    const size_t n = std::min<size_t>(200, w.history_full.size()), from = w.history_full.size() - n;
    std::vector<Point> pts;
    for (int g = 0, i = 0; g < N_GENES + N_TRAITS; g++) {
        if (g == G_hue) continue;
        const bool trait = g >= N_GENES;
        const int k = g - N_GENES;
        const GeneInfo info = trait ? GeneInfo{TRAITS[k].name, TRAITS[k].lo, TRAITS[k].hi, TRAITS[k].mean, ""} : GENES[g];
        const int x = box.x + i / per * (colw + 20), y = box.y + i % per * lh;
        const Color color = SERIES[i++ % N_SERIES];
        const double v = s.popolazione > 0 ? (trait ? s.traits[k] : s.genes[g]) : info.mean, range = info.hi - info.lo;
        put(info.name, x, y, TXT, FontKind::Small);
        scr.fill(TRACK, {x + 120, y + 3, 200, 9});
        scr.fill(color, {x + 120, y + 3, I(200 * (v - info.lo) / range), 9});
        const int mx = x + 120 + I(200 * (info.mean - info.lo) / range);
        scr.line(WHITE, mx, y + 1, mx, y + 13);
        put(fmt("%.2f", v), x + 326, y, FAINT, FontKind::Small);
        if (n < 2) continue;
        const int col = history_column(std::string(trait ? "tratto_" : "gene_") + info.name);
        pts.clear();
        for (size_t j = 0; j < n; j++)
            pts.push_back({x + 370 + static_cast<double>(j) * (colw - 380) / (n - 1),
                           y + 12 - (w.history_full[from + j].values[col] - info.lo) / range * 11});
        scr.lines(color, pts);
    }
    put("la lineetta bianca è il valore iniziale; a destra la storia del gene", box.x, box.bottom() - 10, FAINT,
        FontKind::Small);
}

void Dashboard::biology(const World &w, const Stats &s, Rect a) {
    static constexpr int SIDE = 360;
    const std::vector<Rule> &all = rules();
    const Rect box = card({a.x, a.y, a.w - SIDE - 10, a.h},
                          fmt("Biologia reale: %d regole prese dai batteri veri", static_cast<int>(all.size())));
    // righe: titolo del gruppo + voci numerate, divise in colonne alte quanto la scheda
    std::vector<std::pair<std::string, Color>> lines;
    std::string group;
    for (size_t k = 0; k < all.size(); k++) {
        if (group != all[k].group) {
            group = all[k].group;
            if (!lines.empty()) lines.push_back({"", FAINT});
            lines.push_back({group, ACCENT});
        }
        lines.push_back({fmt("%3d. %s", static_cast<int>(k) + 1, all[k].title), TXT});
    }
    const int n = static_cast<int>(lines.size()), lh = std::max(1, scr.line_height(FontKind::Small));
    const int per = std::max(1, (box.h - lh) / lh), ncol = std::max(3, (n + per - 1) / per), colw = box.w / ncol;
    const int maxch = std::max(8, colw / std::max(1, scr.text_width("m", FontKind::Small)) - 1);
    for (int k = 0; k < n; k++) {
        const std::string &t = lines[k].first;
        put(text_len(t) <= maxch ? t : text_cut(t, maxch - 1) + "…", box.x + k / per * colw, box.y + k % per * lh,
            lines[k].second, FontKind::Small);
    }

    const Rect now = card({a.right() - SIDE, a.y, SIDE, a.h}, "Adesso nella colonia");
    const Natura &nat = w.natura;
    std::string records;
    for (const Natura::Record &rec : nat.records)
        records += fmt("%s%s %d (#%d)", records.empty() ? "" : "  ", rec.name, rec.value, rec.id);
    int y = now.y;
    for (const std::string &line : {
             fmt("%s  luce %.0f%%", s.stagione, s.luce * 100),
             fmt("Bdellovibrio %.0f  bdelloplasti %.0f", s.bdellovibrio, s.bdelloplasti),
             fmt("profagi %.0f  Gram+ %.0f  capsule %.0f", s.lisogeni, s.gram_pos, s.capsulati),
             fmt("fase stazionaria %.0f  azoto %.2f", s.fase_stazionaria, s.azoto),
             fmt("diversità (Shannon) %.2f", s.diversita),
             fmt("colpi di siringa %.0f  DNA dai morti %.0f", nat.counts.get("colpi di siringa"),
                 nat.counts.get("trasformazioni")),
             fmt("spore nel vento %.0f  cannibalismo SKF %.0f", nat.counts.get("spore nel vento"),
                 nat.counts.get("cannibalismo prima della spora")),
             text_cut(records, 44),
             std::string("rete alimentare (chi ha mangiato chi):"),
             fmt(" carnivori→batteri %.0f  cannibali→carnivori %d", w.deaths.get("predato"), w.cannibalized),
             fmt(" protozoi→batteri %d  cacciatori→protozoi %d", w.protozoa.bacteria_eaten, w.protozoa.killed_by_hunters),
             fmt(" Bdellovibrio→batteri %.0f", nat.counts.get("uccisi dal Bdellovibrio")),
             fmt("ossigeno medio %.2f", s.ossigeno),
             fmt("acetato totale %.0f", s.acetato),
             fmt("respirano %.0f  fermentano %.0f", s.aerobi, s.popolazione - s.aerobi),
             fmt("fotosintetici %.0f", s.fotosintetici),
             fmt("persistenti %.0f", s.persistenti),
             fmt("filamenti (SOS) %.0f", s.filamenti),
             fmt("sciamatori %.0f", s.sciamatori),
             fmt("shock termico %.0f", s.shock_termico),
             fmt("memoria CRISPR %.0f", s.con_crispr),
             fmt("geni portati dai fagi %.0f", s.trasduzioni),
             fmt("figlie non vitali %.0f", s.non_vitali),
             fmt("riserva media %.1f", s.riserva_media),
             fmt("mutatore medio %.2f", s.genes[G_mutator]),
             fmt("pigmento medio %.2f", s.genes[G_pigment]),
             fmt("siderofori medi %.2f", s.genes[G_siderophore]),
             fmt("magnetosomi medi %.2f", s.genes[G_magneto])})
        y = put(line, now.x, y, TXT);
    chart({now.x, y + 8, now.w, now.bottom() - y - 10}, w,
          {{"aerobi", "aerobi", SERIES[0]}, {"fotosintetici", "foto", SERIES[2]}, {"persistenti", "pers", SERIES[4]}});
}

// Le regole nate nella versione C++: forma dei corpi e mondo che li circonda
void Dashboard::bodies(const World &w, const Stats &s, Rect a) {
    const int third = (a.w - 20) / 3, x2 = a.x + third + 10, x3 = x2 + third + 10, h = (a.h - 10) / 2;
    const Rect shapes = card({a.x, a.y, third, h}, "Forma del corpo");
    bars({shapes.x, shapes.y, shapes.w, 100},
         {{"sfere", s.sfere}, {"bastoncini", s.bastoncini}, {"bastoncini lunghi", s.bastoncini_lunghi}, {"spirali", s.spirali}}, 2);
    put(fmt("flagelli medi %.1f   si stanno dividendo %.0f", s.traits[T_flagella], s.in_divisione), shapes.x,
        shapes.y + 104, TXT);
    chart({shapes.x, shapes.y + 126, shapes.w, shapes.h - 128}, w,
          {{"sfere", "sfere", SERIES[2]}, {"bastoncini", "bastonc.", SERIES[3]},
           {"bastoncini_lunghi", "lunghi", SERIES[4]}, {"spirali", "spirali", SERIES[5]}});
    const Rect ground = card({x2, a.y, third, h}, "Terreno");
    bars({ground.x, ground.y, ground.w, 75},
         {{"nel fango", s.nel_fango}, {"nel gel", s.nel_gel}, {"nei cunicoli", s.nei_cunicoli}}, 2);
    chart({ground.x, ground.y + 82, ground.w, ground.h - 84}, w, {{"nei_cunicoli", "nei cunicoli", SERIES[4]}});
    const Rect water = card({x3, a.y, third, h}, "Acqua che si muove");
    int y = put(fmt("trascinati dalla corrente %.0f   vortici %d", s.nella_corrente, static_cast<int>(w.currents.eddies.size())),
                water.x, water.y, TXT);
    y = put(fmt("velocità media dell'acqua %.2f px per tick", s.corrente_media), water.x, y, TXT);
    y = put(fmt("granuli di cibo portati via %.0f", s.granuli_portati), water.x, y, TXT);
    chart({water.x, y + 6, water.w, water.bottom() - y - 8}, w, {{"nella_corrente", "nella corrente", SERIES[0]}});
    const Rect bond = card({a.x, a.y + h + 10, third, h}, "Simbiosi");
    bars({bond.x, bond.y, bond.w, 75}, {{"autonomi", s.autonomi}, {"dipendenti", s.dipendenti}, {"con un partner", s.in_simbiosi}}, 2);
    std::string pairs;
    for (size_t k = w.symbiosis.pairs.size(); k-- > 0 && pairs.size() < 24;)
        pairs += fmt("%sS%d e S%d", pairs.empty() ? "" : ", ", w.symbiosis.pairs[k].first, w.symbiosis.pairs[k].second);
    y = put("inseparabili: " + (pairs.empty() ? std::string("ancora nessuna") : pairs), bond.x, bond.y + 80, TXT);
    y = put(fmt("vie perse %d   morti di carenza %.0f", w.symbiosis.lost, w.deaths.get("carenza")), bond.x, y, TXT);
    chart({bond.x, y + 6, bond.w, bond.bottom() - y - 8}, w,
          {{"dipendenti", "dipendenti", SERIES[3]}, {"in_simbiosi", "con un partner", SERIES[2]}});
    const Rect multi = card({x2, a.y + h + 10, third, h}, "Vita multicellulare");
    y = put(fmt("organismi %.0f   cellule nei corpi %.0f", s.organismi, s.multicellulari), multi.x, multi.y, TXT);
    y = put(fmt("corpo più grande %.0f (mai: %d)", s.corpo_max, w.multicell.largest), multi.x, y, TXT);
    y = put(fmt("soma %.0f   germe %.0f   gemme %.0f", s.soma, std::max(0.0, s.multicellulari - s.soma), s.gemme), multi.x, y, TXT);
    chart({multi.x, y + 6, multi.w, multi.bottom() - y - 8}, w,
          {{"multicellulari", "cellule nei corpi", SERIES[3]}, {"organismi", "organismi", SERIES[2]}});
    const Rect big = card({x3, a.y + h + 10, third, h}, "Colonie enormi");
    y = put(fmt("batteri %.0f su %.0f   core usati %d", s.popolazione, w.max_bacteria(), cores()), big.x, big.y, TXT);
    int crowded = 0;
    for (const Colony &c : w.colonies.list) crowded = std::max(crowded, c.alive);
    y = put(fmt("colonia più numerosa: %d batteri", crowded), big.x, y, TXT);
    chart({big.x, y + 6, big.w, big.bottom() - y - 8}, w, {{"vegetariani", "vegetariani", SERIES[2]}, {"carnivori", "carnivori", SERIES[5]}});
}

void Dashboard::params(const World &, const Stats &, Rect a) {
    const Rect box = card(a, "Parametri in tempo reale: trascina i cursori (valgono subito)");
        std::vector<Live *> shown;
    for (Live &l : live)
        if (l.page == tab - FIRST_PARAMS) shown.push_back(&l);
    const int colw = (box.w - 30) / 2, per = (static_cast<int>(shown.size()) + 1) / 2, lh = std::min(40, (box.h - 60) / per);
    for (int i = 0; i < static_cast<int>(shown.size()); i++) {
        Live &l = *shown[i];
        const int x = box.x + i / per * (colw + 30), y = box.y + i % per * lh;
        const double v = *l.param->value;
        const bool changed = v != l.initial;
        auto place = [&](double value) { return I(l.slider.w * clamp((value - l.lo) / (l.hi - l.lo), 0, 1)); };
        put(l.descr, x, y, changed ? ACCENT : TXT, FontKind::Small);
        put(l.param->name, x, y + 13, FAINT, FontKind::Small);
        const Rect s = l.slider = {x + 250, y + 10, colw - 340, 6};
        scr.round_rect(TRACK, s, 3);
        const int start = s.x + place(l.initial);
        scr.line(FAINT, start, s.y - 4, start, s.bottom() + 4);
        scr.round_rect({90, 140, 220}, {s.x, s.y, place(v), s.h}, 3);
        scr.circle(changed ? ACCENT : Color{230, 235, 245}, s.x + place(v), s.y + s.h / 2, 7);
        put(fmt("%.5g", v), s.right() + 14, y + 4, changed ? ACCENT : TXT);
    }
    reset_button = {box.x, box.bottom() - 22, 230, 22};
    scr.round_rect(BUTTON, reset_button, 5);
    put("Ripristina valori iniziali", box.x + 12, box.bottom() - 19, TXT);
    if (changes.empty()) return;
    std::string txt;
    for (size_t k = changes.size() - std::min<size_t>(4, changes.size()); k < changes.size(); k++)
        txt += fmt("%st%d %s", txt.empty() ? "" : "  ·  ", changes[k].tick, changes[k].text.c_str());
    put(text_cut("ultimi cambi: " + txt, 150), box.x + 250, box.bottom() - 18, FAINT, FontKind::Small);
}
