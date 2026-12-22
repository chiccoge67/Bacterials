// Prova del CIBO ELASTICO: un batterio attraversa un'oasi piena in linea retta.
// Controlla che il cibo si sposti, che l'urto arrivi ai vicini, che i granuli
// rimbalzino e tornino quasi al loro posto, e che il cibo totale non cambi.
//   prova_cibo [CARTELLA [PARAMETRI]]     con una cartella ("-" = nessuna) salva i fotogrammi
#include <SDL_ttf.h>

#include "../src/render.h"
#include "../src/tools.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    std::vector<std::string> errors;
    if (argc > 2) load_params(argv[2], errors);
    C::VIEW_W = 640;
    C::VIEW_H = 480;
    rng_seed(4);
    World w;
    const double cell = C::FOOD_CELL, x0 = w.homes[0].x, y0 = (w.cell_j(w.homes[0].y) + 0.5) * cell + 3;
    BacteriumPtr b = w.bacteria[0];
    w.bacteria = {b};
    b->radius = 7;
    b->x = x0 - 150;
    b->y = y0;
    b->heading = b->vy = 0;
    b->vx = 2.5;
    const double before = w.food.sum();
    auto cell_at = [&](double y) { return w.cell_i(x0) * w.gh + w.cell_j(y); };
    // un granulo sulla strada, uno a 2 celle e uno a 4 celle (che nessuno tocca)
    const int track[3] = {cell_at(y0), cell_at(y0 + 2 * cell), cell_at(y0 + 4 * cell)};
    double top[3] = {}, low = 0, high = 0;

    TTF_Init();
    Canvas canvas(I(C::VIEW_W + C::PANEL_W), I(C::VIEW_H));
    std::string error;
    const bool film = argc > 1 && std::string(argv[1]) != "-" && canvas.load_fonts(error) && make_folder(argv[1]);
    Renderer view(canvas);
    view.zoom = 2;
    view.center_on(x0, y0);
    size_t most = 0;
    int calm = -1;
    for (int t = 0; t < 1500 && calm < 0; t++) {
        if (t < 120) b->x += b->vx;
        else b->vx = 0;
        w.elastic.step();
        most = std::max(most, w.elastic.moving.size());
        for (int k = 0; k < 3; k++) {
            const auto s = w.elastic.shift.a[track[k]];
            top[k] = std::max(top[k], std::hypot(double(s.x), double(s.y)));
        }
        low = std::min(low, double(w.elastic.shift.a[track[0]].y));
        high = std::max(high, double(w.elastic.shift.a[track[0]].y));
        if (film && t < 200 && t % 2 == 0) {
            view.draw_food(w);
            view.draw_bacteria(w, nullptr);
            canvas.save_png(join_path(argv[1], fmt("cibo%03d.png", t / 2)));
        }
        if (t > 120 && w.elastic.moving.empty()) calm = t;
    }
    double left = 0;
    int moved = 0;
    for (const auto &s : w.elastic.shift.a) {
        left = std::max(left, std::hypot(double(s.x), double(s.y)));
        moved += s.x != 0 || s.y != 0;
    }
    int bad = 0;
    bad += check(top[0] > 5, fmt("il cibo sulla strada si sposta (%.1f pixel)", top[0]));
    bad += check(top[1] > 1 && top[2] > 0.2 && top[2] < top[1],
                 fmt("l'urto si propaga e si smorza (%.1f pixel a 2 celle, %.1f a 4)", top[1], top[2]));
    bad += check(std::min(-low, high) > 1, fmt("il granulo rimbalza dall'altra parte (da %.1f a %.1f)", low, high));
    bad += check(calm > 0, fmt("tutto si ferma (%d tick dopo il passaggio, al massimo %zu granuli in moto)", calm - 120, most));
    bad += check(moved > 0 && left > 0 && left <= C::FOOD_SETTLE_MAX + 1e-3,
                 fmt("torna quasi al suo posto (resta spostato al massimo di %.1f pixel)", left));
    bad += check(w.food.sum() == before, "il cibo totale non cambia");
    // un granulo mangiato mentre si sposta non rimbalza più
    b->x = x0 - 20;
    b->vx = 2.5;
    for (int t = 0; t < 8; t++, b->x += b->vx) w.elastic.step();
    const bool away = w.elastic.shift.a[track[0]].y != 0;
    w.food.a[track[0]] = 0;
    w.elastic.step();
    bad += check(away && w.elastic.shift.a[track[0]].x == 0 && w.elastic.shift.a[track[0]].y == 0,
                 "un granulo mangiato non torna");
    return bad != 0;
}
