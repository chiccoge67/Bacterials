// Disegna le stesse scene di confronto_foto.py, senza finestra, e le salva in PNG.
//   prova_foto SEME TICK CARTELLA [PARAMETRI] [--misto]
#include <SDL_ttf.h>

#include <chrono>
#include <cstdlib>
#include <cstring>

#include "../src/dashboard.h"
#include "scena.h"

int main(int argc, char **argv) {
    if (argc < 4) {
        std::puts("prova_foto SEME TICK CARTELLA [PARAMETRI] [--misto]");
        return 1;
    }
    const std::string folder = argv[3];
    bool mixed = false;
    std::vector<std::string> errors;
    for (int k = 4; k < argc; k++) {
        if (!std::strcmp(argv[k], "--misto")) mixed = true;
        else load_params(argv[k], errors);
    }
    C::VIEW_W = 1200;
    C::VIEW_H = 800;
    rng_seed(std::strtoull(argv[1], nullptr, 10));
    World w;
    if (mixed) mix(w);
    for (int t = std::atoi(argv[2]); t > 0; t--) {
        w.step();
        if (mixed) tools(w);
    }
    TTF_Init();
    Canvas canvas(I(C::VIEW_W + C::PANEL_W), I(C::VIEW_H));
    std::string error;
    if (!canvas.load_fonts(error) || !make_folder(folder) || w.bacteria.empty()) {
        std::fprintf(stderr, "non posso disegnare. %s\n", error.c_str());
        return 1;
    }
    Renderer view(canvas);
    const Bacterium *sel = w.bacteria[w.bacteria.size() / 2].get();
    auto shot = [&](const std::string &name, double zoom, const Bacterium *selected = nullptr) {
        view.zoom = zoom;
        view.center_on(selected ? selected->x : w.homes[0].x, selected ? selected->y : w.homes[0].y);
        const auto start = std::chrono::steady_clock::now();
        view.draw_food(w);
        view.draw_bacteria(w, selected);
        if (view.show_tree) view.draw_tree(w);
        if (view.show_graphs) view.draw_graphs(w);
        if (view.show_brain) view.draw_brain(selected);
        if (view.follow) view.draw_diary(selected);
        if (view.show_help) view.draw_help();
        view.draw_hud(w);
        view.draw_minimap(w);
        view.draw_panel(w, selected, false, 1, 60);
        const std::chrono::duration<double, std::milli> ms = std::chrono::steady_clock::now() - start;
        std::printf("%-14s %5.1f ms\n", name.c_str(), ms.count());
        if (!canvas.save_png(join_path(folder, name + ".png"))) std::puts("   non salvata");
    };
    shot("zoom1", 1.0);
    shot("zoom3", 3.0, sel);
    shot("zoom05", 0.5);
    shot("zoom02", 0.2);
    shot("tutto", C::ZOOM_MIN);
    view.show_senses = true;
    shot("sensi", 1.5, sel);
    view.show_senses = false;
    for (int k = 1; k < static_cast<int>(Overlay::Count); k++) {
        view.overlay = static_cast<Overlay>(k);
        shot(fmt("mappa%02d", k), k % 2 ? 0.1 : 1.0);
    }
    view.overlay = Overlay::None;
    view.show_tree = true;
    shot("albero", 0.1);
    view.show_tree = false;
    view.show_graphs = true;
    shot("grafici", 0.1);
    view.show_graphs = false;
    view.show_brain = view.follow = true;
    shot("cervello", 2.0, sel);
    view.show_brain = view.follow = false;
    view.show_help = true;
    shot("aiuto", 0.1);
    Dashboard dash(view);
    for (int k = 0; k < 6; k++) {
        dash.tab = k;
        const auto start = std::chrono::steady_clock::now();
        dash.draw(w);
        const std::chrono::duration<double, std::milli> ms = std::chrono::steady_clock::now() - start;
        std::printf("scheda%d        %5.1f ms\n", k + 1, ms.count());
        canvas.save_png(join_path(folder, fmt("scheda%d.png", k + 1)));
    }
    return 0;
}
