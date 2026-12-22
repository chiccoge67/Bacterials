#include "timeline.h"

static constexpr Color NOW_COLOR{255, 230, 140}, OTHER_COLOR{120, 170, 235};

void Timeline::clear() {
    now = other = {};
    chosen = -1;
}

std::vector<double> Timeline::read_params() {
    std::vector<double> v;
    for (const Param &p : all_params())
        for (int k = 0; p.value && k < p.count; k++) v.push_back(p.value[k]);
    return v;
}

void Timeline::write_params(const std::vector<double> &values) {
    size_t n = 0;
    for (const Param &p : all_params())
        for (int k = 0; p.value && k < p.count && n < values.size(); k++) p.value[k] = values[n++];
}

// La fotografia si fa subito; la compressione, più lenta, va in un altro thread
Timeline::Moment Timeline::photograph(const World &w) {
    auto raw = std::make_shared<std::vector<char>>(pack_world(w));
    Moment m;
    m.tick = w.tick;
    m.data = std::async(std::launch::async, [raw] { return std::make_shared<const std::vector<char>>(squeeze(*raw)); }).share();
    return m;
}

double Timeline::megabytes() const {
    double sum = 0;
    for (const Moment &m : now.moments)                    // (quelle ancora da comprimere si contano al giro dopo)
        if (m.data.wait_for(std::chrono::seconds(0)) == std::future_status::ready) sum += static_cast<double>(m.data.get()->size()) / 1e6;
    return sum;
}

void Timeline::observe(const World &w) {
    if (C::REWIND_EVERY < 1) return;
    std::deque<Moment> &list = now.moments;
    if (!list.empty() && w.tick < list.back().tick + C::REWIND_EVERY && w.tick >= list.back().tick) return;
    if (!list.empty() && w.tick < list.back().tick) clear();        // (è un'altra partita)
    list.push_back(photograph(w));
    if (chosen >= 0 && list.size() < 3) chosen = -1;
    // troppi: si tolgono quelli di mezzo, più radi quanto più sono lontani nel tempo
    while (list.size() > 3 && megabytes() > C::REWIND_MEMORY) {
        size_t worst = 1;
        double least = 1e18;
        for (size_t k = 1; k + 1 < list.size(); k++) {
            const double gap = static_cast<double>(list[k + 1].tick - list[k - 1].tick) / (w.tick - list[k].tick + C::REWIND_EVERY);
            if (gap < least) {
                least = gap;
                worst = k;
            }
        }
        list.erase(list.begin() + static_cast<long>(worst));
        if (chosen > static_cast<int>(worst)) chosen--;
    }
}

void Timeline::choose(int step) {
    if (moments()) chosen = clampi(index() + step, 0, moments() - 1);
}

bool Timeline::click(int x, int y) {
    if (!open || !box.contains(x, y)) return false;
    if (y >= bar.y - 12 && moments()) {                    // il momento più vicino al click
        const double t = t0 + (t1 - t0) * clamp(static_cast<double>(x - bar.x) / std::max(1, bar.w), 0, 1);
        int best = 0;
        for (int k = 0; k < moments(); k++)
            if (std::fabs(now.moments[k].tick - t) < std::fabs(now.moments[best].tick - t)) best = k;
        chosen = best;
    }
    return true;
}

bool Timeline::restore(std::unique_ptr<World> &w, const Moment &m, std::string &message) {
    std::vector<char> raw;
    if (unsqueeze(*m.data.get(), raw) && unpack_world(w, raw, message)) return true;
    message = "Non riesco a tornare indietro: " + message;
    return false;
}

bool Timeline::rewind(std::unique_ptr<World> &w, std::string &message) {
    const int k = index();
    if (k < 0) {
        message = "Non c'è ancora nessun momento a cui tornare";
        return false;
    }
    const Moment target = now.moments[k];
    Future left;                                           // il futuro che si lascia
    left.used = true;
    left.moments = now.moments;
    if (left.moments.back().tick != w->tick) left.moments.push_back(photograph(*w));
    left.history = w->history_full;
    left.params = read_params();
    const int from = w->tick;
    if (!restore(w, target, message)) return false;
    // un passo indietro piccolo su un futuro appena cominciato non cancella il confronto con
    // quello lungo: si tiene il futuro che è arrivato più lontano
    if (!other.used || from >= other.moments.back().tick) other = std::move(left);
    now.moments.resize(static_cast<size_t>(k) + 1);
    split = std::min(target.tick, other.moments.back().tick);
    chosen = -1;
    message = fmt("Tornato al tick %d (eri al %d). Cambia qualcosa e guarda il confronto; F4 = altro futuro", target.tick, from);
    return true;
}

bool Timeline::swap(std::unique_ptr<World> &w, std::string &message) {
    if (!other.used) {
        message = "Non c'è un altro futuro: prima torna indietro con F3";
        return false;
    }
    Future here;
    here.used = true;
    here.moments = now.moments;
    if (here.moments.empty() || here.moments.back().tick != w->tick) here.moments.push_back(photograph(*w));
    here.history = w->history_full;
    here.params = read_params();
    if (!restore(w, other.moments.back(), message)) return false;
    write_params(other.params);
    now.moments = other.moments;
    other = std::move(here);
    chosen = -1;
    message = fmt("Sei nell'altro futuro, al tick %d (F4 per tornare)", w->tick);
    return true;
}

std::string Timeline::changes() const {
    if (!other.used) return "";
    std::string s;
    size_t n = 0;
    for (const Param &p : all_params())
        for (int k = 0; p.value && k < p.count; k++, n++)
            if (n < other.params.size() && p.value[k] != other.params[n])
                s += fmt("%s%s %.4g (nell'altro %.4g)", s.empty() ? "" : "   ", p.name, p.value[k], other.params[n]);
    return s;
}

void Timeline::draw(Canvas &scr, const World &w) {
    if (!open) return;
    const int W = I(C::VIEW_W) - 340, H = 236;
    box = {20, I(C::VIEW_H) - H - 10, std::max(420, W), H};
    scr.shade({8, 10, 18}, 235, box);
    scr.rect({70, 80, 110}, box);
    const int chars = (box.w - 24) / std::max(1, scr.text_width("m", FontKind::Small));
    const int k = index();
    scr.text(text_cut(fmt("MACCHINA DEL TEMPO  ←/→ scegli · INVIO torna al tick %d · F4 altro futuro · F3 chiude",
                          k < 0 ? 0 : now.moments[k].tick),
                      (box.w - 24) / std::max(1, scr.text_width("m"))),
             box.x + 12, box.y + 8, GOLD);
    const std::string diff = changes();
    scr.text(text_cut(!other.used ? "Quando torni indietro, il futuro che lasci resta qui per il confronto."
                      : diff.empty() ? "I due futuri hanno gli stessi parametri: se non tocchi niente, saranno identici."
                                     : "Cambiato: " + diff,
                      chars),
             box.x + 12, box.y + 30, TEXT, FontKind::Small);

    t0 = moments() ? now.moments.front().tick : 0;
    t1 = std::max(w.tick, t0 + 1);
    if (other.used) t1 = std::max(t1, other.moments.back().tick);
    // tre grafici: giallo = questo futuro, azzurro = l'altro
    static const struct {
        const char *column, *title;
    } PLOTS[] = {{"vegetariani", "vegetariani"}, {"carnivori", "carnivori"}, {"specie_vive", "specie vive"}};
    const int gap = 10, gw = (box.w - 24 - 2 * gap) / 3, gh = 118;
    std::vector<Point> pts;
    for (int g = 0; g < 3; g++) {
        const Rect r{box.x + 12 + g * (gw + gap), box.y + 50, gw, gh};
        scr.fill({16, 18, 28}, r);
        const int col = history_column(PLOTS[g].column);
        double top = 1;
        const HistoryRow *there = nullptr;                 // l'altro futuro allo stesso tick
        for (const HistoryRow &row : w.history_full) top = std::max(top, static_cast<double>(row.values[col]));
        for (const HistoryRow &row : other.history) {
            top = std::max(top, static_cast<double>(row.values[col]));
            if (row.tick <= w.tick) there = &row;
        }
        auto curve = [&](const std::deque<HistoryRow> &rows, Color c, int width) {
            pts.clear();
            for (const HistoryRow &row : rows)
                if (row.tick >= t0)
                    pts.push_back({r.x + static_cast<double>(r.w - 1) * (row.tick - t0) / (t1 - t0),
                                   r.bottom() - 2 - (r.h - 38) * row.values[col] / top});
            if (pts.size() > 1) scr.lines(c, pts, width);
        };
        if (other.used) {
            const int x = r.x + I(static_cast<double>(r.w - 1) * (split - t0) / (t1 - t0));
            scr.line({70, 80, 110}, x, r.y + 32, x, r.bottom());
            curve(other.history, OTHER_COLOR, 1);
        }
        curve(w.history_full, NOW_COLOR, 2);
        scr.text(PLOTS[g].title, r.x + 6, r.y + 2, TEXT, FontKind::Small);
        if (!w.history_full.empty())
            scr.text(fmt("questo %.0f", w.history_full.back().values[col]), r.x + 6, r.y + 16, NOW_COLOR, FontKind::Small);
        if (there) scr.text(other.history.back().tick < w.tick - C::HISTORY_EVERY ? fmt("altro %.0f al tick %d", there->values[col], there->tick)
                                                                                  : fmt("altro %.0f", there->values[col]), r.x + 100, r.y + 16, OTHER_COLOR, FontKind::Small);
    }
    // la barra del tempo, con i momenti a cui si può tornare
    bar = {box.x + 12, box.y + 194, box.w - 24, 6};
    auto at = [&](int tick) { return bar.x + I(static_cast<double>(bar.w) * (tick - t0) / (t1 - t0)); };
    scr.round_rect({40, 46, 66}, bar, 3);
    if (other.used) scr.round_rect({60, 85, 120}, {at(split), bar.y, at(other.moments.back().tick) - at(split), bar.h}, 3);
    scr.round_rect({150, 130, 70}, {bar.x, bar.y, std::max(3, at(w.tick) - bar.x), bar.h}, 3);
    for (int m = 0; m < moments(); m++) scr.circle({215, 220, 230}, at(now.moments[m].tick), bar.y + 3, 3);
    if (k >= 0) scr.circle(GOLD, at(now.moments[k].tick), bar.y + 3, 7);
    scr.text(fmt("tick %d", t0), bar.x, bar.y + 14, DIM, FontKind::Small);
    const std::string end = fmt("tick %d", t1);
    scr.text(end, bar.right() - scr.text_width(end, FontKind::Small), bar.y + 14, DIM, FontKind::Small);
}
