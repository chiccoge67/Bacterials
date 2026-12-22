// Prova del TERRENO VARIO, delle FORME e dei CORPI MORBIDI: ogni vantaggio e ogni costo
// misurato su batteri uguali in tutto il resto.
//   prova_corpi [SEME]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

static BacteriumPtr cell(double x, double y, double elong = 0.5, double curl = 0.0, double flagella = 1, double radius = 5) {
    auto g = std::make_shared<Genome>(Genome::founder());
    for (int k = 0; k < N_GENES; k++) g->genes[k] = GENES[k].mean;
    g->traits[T_elong] = elong;
    g->traits[T_curl] = curl;
    g->traits[T_flagella] = flagella;
    auto b = std::make_shared<Bacterium>(x, y, g, 60, radius, 0, 0.0);
    b->species = 1;
    return b;
}

// quanta strada fa in un tick di nuoto, e quanta acqua perde
static std::pair<double, double> swim(World &w, BacteriumPtr b, Ground ground) {
    const double go[N_OUT] = {0, 1, 0, 0}, x = b->x, y = b->y;
    b->ground = ground;
    b->step(w, go);
    return {std::hypot(b->x - x, b->y - y), 1 - b->water};
}

int main(int argc, char **argv) {
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    int bad = 0;
    World w;
    w.bacteria.clear();
    // un punto in mezzo a niente
    double x = 0, y = 0;
    for (bool found = false; !found;) {
        x = uniform(1000, C::WORLD_W - 1000);
        y = uniform(1000, C::WORLD_H - 1000);
        found = w.food_at(x, y) == 0 && !w.in_pond(x, y) && !w.river_at(x, y) && w.terrain.at(x, y) == G_PLAIN && !w.wall_at(x, y);
    }
    auto near = [](double a, double b) { return std::fabs(a - b) < 0.06; };
    const auto rod = swim(w, cell(x, y), G_PLAIN);
    const auto mud = swim(w, cell(x, y), G_MUD), gel = swim(w, cell(x, y), G_GEL);
    bad += check(near(mud.first / rod.first, C::MUD_SPEED), fmt("fango: velocità al %.0f%%", 100 * mud.first / rod.first));
    bad += check(near(mud.second / rod.second, C::MUD_WATER), fmt("fango: acqua persa %.0f%%", 100 * mud.second / rod.second));
    bad += check(near(gel.first / rod.first, C::GEL_SPEED), fmt("gel: velocità al %.0f%%", 100 * gel.first / rod.first));
    const auto screw = swim(w, cell(x, y, 0.5, 1), G_GEL), free = swim(w, cell(x, y, 0.5, 1), G_PLAIN);
    bad += check(screw.first > 2 * gel.first && screw.first < free.first,
                 fmt("nel gel una spirale va al %.0f%%", 100 * screw.first / free.first));
    const auto ball = swim(w, cell(x, y, 0), G_PLAIN), longr = swim(w, cell(x, y, 1), G_PLAIN);
    bad += check(ball.first < rod.first && ball.second < rod.second, "la sfera è più lenta ma perde meno acqua");
    bad += check(longr.second > rod.second, "il bastoncino lungo perde più acqua");
    const auto fast = cell(x, y, 0.5, 0, 5), slow = cell(x, y, 0.5, 0, 0);
    bad += check(fast->metabolism() > slow->metabolism(), "i flagelli costano energia");
    bad += check(swim(w, fast, G_PLAIN).first > swim(w, slow, G_PLAIN).first, "...ma fanno andare più veloce");

    // i cunicoli: ci entra il piccolo e non il grosso, e il carnivoro fuori non vede chi è dentro
    bad += check(w.terrain.any, fmt("il terreno ha %d chiazze", static_cast<int>(w.terrain.patches.size())));
    int cave = -1;
    for (int c = 0; c < w.terrain.kind.size() && cave < 0; c++)
        if (w.terrain.kind.a[c] == G_CAVE) cave = c;
    bad += check(cave >= 0, "ci sono cunicoli");
    const double cx = (cave / w.gh + 0.5) * C::FOOD_CELL, cy = (cave % w.gh + 0.5) * C::FOOD_CELL;
    auto hunter = cell(cx, cy);
    hunter->genome->predator = true;
    bad += check(w.terrain.fits(*cell(cx, cy, 0.5, 0, 1, 5), cx, cy) && !w.terrain.fits(*cell(cx, cy, 0.5, 0, 1, 12), cx, cy) &&
                     !w.terrain.fits(*hunter, cx, cy),
                 "nei cunicoli entra il piccolo, non il grosso né il carnivoro");

    // divisione: prima si strozza, poi diventa due
    World d;
    auto mother = cell(d.homes[0].x, d.homes[0].y);
    d.bacteria = {mother};
    int pinched = 0;
    for (int t = 0; t < 3000 && mother->alive; t++) {
        d.step();
        pinched += mother->pinch > 0;
    }
    bad += check(mother->cause == "divisione" && pinched >= C::DIVIDE_TICKS - 1,
                 fmt("prima di dividersi si strozza per %d tick (fine: %s)", pinched, mother->cause.c_str()));

    // urto: il corpo si ammacca e poi torna alla sua forma
    auto soft = cell(x, y);
    soft->dent(0, 0.3);
    float worst = 0, end = 0;
    for (int t = 0; t < 400; t++) {
        soft->soften();
        for (float s : soft->soft) worst = std::max(worst, std::fabs(s));
    }
    for (float s : soft->soft) end = std::max(end, std::fabs(s));
    bad += check(worst > 0.05 && end < 0.02, fmt("ammaccatura del %.0f%% del raggio, dopo 400 tick %.1f%%", worst * 100, end * 100));
    return bad != 0;
}
