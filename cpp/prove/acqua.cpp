// Prova dell'ACQUA CHE SI MUOVE: il cibo e le sostanze trasportate non aumentano né spariscono,
// l'acqua non si accumula, gira intorno alle rocce, trascina chi è fermo, e la scia tira.
//   prova_acqua [SEME]
#include <cstdlib>

#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    int bad = 0;
    World w;
    w.bacteria.clear();
    const double food = w.food.sum();
    double fastest = 0;
    for (int t = 0; t < 2000; t++) {                       // solo l'acqua, senza il resto del mondo
        w.tick++;
        w.currents.step();
        w.elastic.step();
    }
    const Currents &c = w.currents;
    double div = 0, mean = 0;
    for (int i = 2; i < c.u.w - 2; i++)
        for (int j = 2; j < c.u.h - 2; j++) {
            const double speed = std::hypot(c.u(i, j), c.v(i, j));
            fastest = std::max(fastest, speed);
            mean += speed / c.u.size();
            div += std::fabs(c.u(i + 1, j) - c.u(i - 1, j) + c.v(i, j + 1) - c.v(i, j - 1)) / 2 / c.u.size();
        }
    bad += check(fastest > 0.2 && fastest < 3, fmt("l'acqua si muove: in media %.3f, al massimo %.2f px per tick", mean, fastest));
    bad += check(div < 0.15 * mean, fmt("e non si accumula (divergenza media %.4f)", div));
    bad += check(c.grains > 0 && std::fabs(w.food.sum() - food) < 1e-6 * food, fmt("%d granuli portati via, cibo totale uguale", c.grains));
    Field f(w.env.ew, w.env.eh);
    for (double &v : f.a) v = rnd();
    const double before = f.sum();
    for (int k = 0; k < 50; k++) c.carry(f, C::ENV_UPDATE_EVERY);
    bad += check(std::fabs(f.sum() - before) < 1e-6 * before && *std::min_element(f.a.begin(), f.a.end()) >= 0,
                 "le sostanze sciolte si spostano senza aumentare né sparire");

    // un batterio fermo dove l'acqua corre viene trascinato
    Point best{0, 0};
    double top = 0;
    for (int k = 0; k < 20000; k++) {
        const Point p{uniform(500, C::WORLD_W - 500), uniform(500, C::WORLD_H - 500)};
        const Point s = c.at(p.x, p.y);
        if (std::hypot(s.x, s.y) > top && !w.wall_at(p.x, p.y) && !w.river_at(p.x, p.y)) top = std::hypot(s.x, s.y), best = p;
    }
    auto still = std::make_shared<Bacterium>(best.x, best.y);
    w.bacteria = {still};
    for (int t = 0; t < 40; t++) w.tick++, w.currents.step();
    bad += check(std::hypot(still->x - best.x, still->y - best.y) > 5, fmt("trascinato di %.0f px in 40 tick", std::hypot(still->x - best.x, still->y - best.y)));
    // la scia: chi segue da vicino avanza senza nuotare, chi sta davanti no
    C::CURRENT_CARRY = 0;
    auto leader = std::make_shared<Bacterium>(best.x, best.y), behind = std::make_shared<Bacterium>(best.x - 20, best.y),
         ahead = std::make_shared<Bacterium>(best.x + 20, best.y);
    leader->vx = 1.5;
    leader->crowd = {behind.get(), ahead.get()};
    w.bacteria = {leader, behind, ahead};
    w.currents.step();
    bad += check(behind->x > best.x - 20 && ahead->x == best.x + 20, "la scia tira chi segue e non chi sta davanti");
    return bad != 0;
}
