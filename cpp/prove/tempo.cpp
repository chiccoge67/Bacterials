// Prova della MACCHINA DEL TEMPO: tornando indietro senza cambiare niente il futuro è
// identico; cambiando un parametro è diverso; si può passare da un futuro all'altro.
// Scrive anche quanto costa una fotografia e disegna il pannello in CARTELLA/tempo.png.
//   prova_tempo [SEME [TICK [CARTELLA]]]
#include <SDL_ttf.h>

#include <chrono>
#include <cstdlib>

#include "../src/timeline.h"

static int check(bool ok, const std::string &what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what.c_str());
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    C::VIEW_W = 1100, C::VIEW_H = 760;
    rng_seed(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1);
    const int ticks = argc > 2 ? std::atoi(argv[2]) : 900;
    int bad = 0;
    auto w = std::make_unique<World>();
    Timeline time;
    std::string message;
    auto run = [&](int to) {
        while (w->tick < to) {
            w->step();
            time.observe(*w);
        }
    };
    auto print = [&] {                                     // un'impronta del mondo
        double s = 0;
        for (auto &b : w->bacteria) s += b->x * 3 + b->y + b->energy + b->id;
        return std::make_pair(s + w->food.sum(), rng.state);
    };
    run(ticks);
    const auto first = print();
    bad += check(time.moments() > 1, fmt("%d momenti in memoria", time.moments()));
    bad += check(!time.swap(w, message), "senza un altro futuro non si scambia");
    time.choose(-1);
    bad += check(time.rewind(w, message) && w->tick < ticks, fmt("tornato al tick %d", w->tick));
    run(ticks);
    bad += check(print() == first, "senza cambiare niente il futuro è identico");
    const double before = C::FOOD_REGROW_TOTAL, speed = C::CARNIVORE_SPEED_FACTOR;
    time.choose(-1);
    bad += check(time.rewind(w, message), "tornato indietro di nuovo");
    C::FOOD_REGROW_TOTAL = before * 3;
    run(ticks);
    const auto second = print();
    bad += check(second != first, "cambiando un parametro il futuro è diverso");
    bad += check(time.swap(w, message) && print() == first && C::FOOD_REGROW_TOTAL == before, "l'altro futuro è rimasto, con i suoi parametri");
    bad += check(time.swap(w, message) && print() == second && C::FOOD_REGROW_TOTAL == before * 3, "...e si torna a questo");
    C::CARNIVORE_SPEED_FACTOR = speed;

    using Clock = std::chrono::steady_clock;
    auto ms = [](Clock::duration d) { return std::chrono::duration<double, std::milli>(d).count(); };
    const auto a = Clock::now();
    const std::vector<char> raw = pack_world(*w);
    const auto b = Clock::now();
    const std::vector<char> packed = squeeze(raw);
    const auto c = Clock::now();
    std::printf("        una fotografia: %.0f ms (più %.0f in un altro thread), %.1f MB\n", ms(b - a), ms(c - b), packed.size() / 1e6);
    if (argc > 3) {
        std::string error;
        TTF_Init();
        Canvas canvas(I(C::VIEW_W + C::PANEL_W), I(C::VIEW_H));
        if (!canvas.load_fonts(error)) return 1;
        Renderer view(canvas);
        run(ticks + (argc > 4 ? std::atoi(argv[4]) : 0));
        view.center_on(w->homes[0].x, w->homes[0].y);
        view.draw_food(*w);
        view.draw_bacteria(*w, nullptr);
        view.draw_hud(*w);
        time.open = true;
        time.draw(canvas, *w);
        view.draw_minimap(*w);
        view.draw_panel(*w, nullptr, false, 1, 60);
        canvas.save_png(join_path(argv[3], "tempo.png"));
    }
    return bad != 0;
}
