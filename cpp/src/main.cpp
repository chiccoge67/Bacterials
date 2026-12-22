// BACTERIALS - simulazione di una colonia di batteri con AI e mutazioni genetiche.
//
//   Avvio:           ./bacterials [--seme 3] [--carica salvataggi/file.bct]
//   Senza grafica:   ./bacterials --veloce 20000 [--seme 3] [--carica ...]
//
// Qui ci sono solo la finestra e i comandi: la simulazione sta in World, il
// disegno in Renderer e Dashboard.
#include <SDL.h>
#include <SDL_ttf.h>

#include <chrono>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <random>

#include "dashboard.h"
#include "sounds.h"
#include "timeline.h"

namespace {

struct Options {
    int fast = 0;                      // tick da correre senza grafica
    bool has_seed = false;
    uint64_t seed = 0;
    std::string load, write_params;
};

void usage() {
    std::puts(
        "BACTERIALS\n\n"
        "  --veloce TICK   corre TICK tick senza grafica, poi salva ed esporta i CSV\n"
        "  --seme N        seme casuale (stessa partita a ogni avvio)\n"
        "  --carica FILE   riprende da un salvataggio\n"
        "  --scrivi FILE   scrive un elenco completo dei parametri con i valori in uso");
}

// 0 = si parte, 1 = opzione sbagliata, -1 = era solo una richiesta di aiuto
int parse_options(int argc, char **argv, Options &o) {
    for (int k = 1; k < argc; k++) {
        std::string name = argv[k], value;
        if (name == "-h" || name == "--help" || name == "--aiuto") {
            usage();
            return -1;
        }
        const size_t eq = name.find('=');
        if (eq != std::string::npos) {
            value = name.substr(eq + 1);
            name.resize(eq);
        } else if (k + 1 < argc) {
            value = argv[++k];
        }
        char *end = nullptr;
        const long long n = std::strtoll(value.c_str(), &end, 10);
        const bool number = !value.empty() && *end == '\0';
        if (name == "--veloce" && number && n > 0) o.fast = static_cast<int>(n);
        else if (name == "--seme" && number) {
            o.has_seed = true;
            o.seed = static_cast<uint64_t>(n);
        } else if (name == "--carica" && !value.empty()) o.load = value;
        else if (name == "--scrivi" && !value.empty()) o.write_params = value;
        else {
            std::fprintf(stderr, "Opzione non valida: %s %s\n\n", name.c_str(), value.c_str());
            usage();
            return 1;
        }
    }
    return 0;
}

// Legge parametri.txt accanto al programma o nella cartella di lavoro.
// Restituisce un messaggio se qualche riga è sbagliata.
std::string read_parameters() {
    std::vector<std::string> errors;
    int n = load_params(join_path(BASE_DIR, "parametri.txt"), errors);
    if (n < 0) n = load_params("parametri.txt", errors);
    for (auto &e : errors) std::fprintf(stderr, "parametri.txt: %s\n", e.c_str());
    if (errors.empty()) return "";
    return "parametri.txt: " + errors[0] + (errors.size() > 1 ? fmt(" (e altri %d)", static_cast<int>(errors.size()) - 1) : "");
}

std::string file_name(const std::string &path) { return std::filesystem::path(path).filename().string(); }

// Tiene il ritmo dei fotogrammi e misura quanti se ne fanno al secondo
class FrameClock {
public:
    void wait(double fps) {
        const double period = 1.0 / fps;
        double now = seconds();
        if (now < next) {
            SDL_Delay(static_cast<uint32_t>((next - now) * 1000));
            now = seconds();
        }
        next = std::max(next + period, now);           // in ritardo: si riparte da adesso
        times.push_back(now);
        while (times.size() > 11) times.pop_front();
    }
    double fps() const {
        if (times.size() < 2 || times.back() <= times.front()) return 0;
        return (times.size() - 1) / (times.back() - times.front());
    }

private:
    static double seconds() {
        return static_cast<double>(SDL_GetPerformanceCounter()) / static_cast<double>(SDL_GetPerformanceFrequency());
    }
    double next = 0;
    std::deque<double> times;
};

// La finestra: copia la tela sullo schermo
class Window {
public:
    ~Window() {
        if (texture) SDL_DestroyTexture(texture);
        if (renderer) SDL_DestroyRenderer(renderer);
        if (window) SDL_DestroyWindow(window);
    }
    bool open(int w, int h) {
        window = SDL_CreateWindow("BACTERIALS", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, w, h, 0);
        if (!window) return false;
        renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_PRESENTVSYNC);
        if (!renderer) renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);
        if (!renderer) return false;
        texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STREAMING, w, h);
        return texture != nullptr;
    }
    void show(const Canvas &c) {
        SDL_UpdateTexture(texture, nullptr, c.pixels(), c.width() * static_cast<int>(sizeof(uint32_t)));
        SDL_RenderClear(renderer);
        SDL_RenderCopy(renderer, texture, nullptr, nullptr);
        SDL_RenderPresent(renderer);
    }

private:
    SDL_Window *window = nullptr;
    SDL_Renderer *renderer = nullptr;
    SDL_Texture *texture = nullptr;
};

class App {
public:
    App(Window &window_, Canvas &canvas_, std::unique_ptr<World> world_)
        : window(window_), canvas(canvas_), world(std::move(world_)), view(canvas), dash(view) {}

    void run() {
        while (running) {
            view.now_ms = SDL_GetTicks();
            step_once = false;
            SDL_GetMouseState(&view.mouse_x, &view.mouse_y);
            SDL_Event e;
            while (SDL_PollEvent(&e)) handle(e);
            if (!dash.open) held_keys();
            held_mouse();
            simulate();
            draw();
            window.show(canvas);
            clock.wait(C::FPS);
        }
    }
    void toast(const std::string &text, double seconds = 3.0) { view.toast(text, seconds); }

private:
    Window &window;
    Canvas &canvas;
    std::unique_ptr<World> world;
    Renderer view;
    Dashboard dash;
    Timeline timeline;
    Sounds sounds;
    FrameClock clock;
    BacteriumPtr selected;
    bool running = true, paused = false, step_once = false;
    bool turbo = false;                // modalità veloce: niente disegno del campo
    int speed = 1;                     // passi di simulazione per fotogramma
    bool stroke = false;               // si sta trascinando un pennello
    size_t load_index = 0;             // premendo L più volte si caricano salvataggi più vecchi

    // --- eventi
    void handle(const SDL_Event &e) {
        switch (e.type) {
            case SDL_QUIT: running = false; break;
            case SDL_KEYDOWN:
                if (e.key.repeat) break;
                if (!dash.open) key(e.key.keysym.sym);
                else if (e.key.keysym.sym == SDLK_SPACE) paused = !paused;     // SPAZIO resta la pausa
                else dash.key(e.key.keysym.sym);
                break;
            case SDL_TEXTINPUT:
                if (!dash.open && std::strcmp(e.text.text, "?") == 0) view.show_help = !view.show_help;
                break;
            case SDL_MOUSEBUTTONDOWN:
                if (!dash.open) click(e.button);
                else if (e.button.button == SDL_BUTTON_LEFT) dash.mouse_down(e.button.x, e.button.y, *world);
                break;
            case SDL_MOUSEBUTTONUP: dash.mouse_up(); break;
            case SDL_MOUSEMOTION:
                if (dash.open) dash.mouse_move(e.motion.x, *world);
                break;
            case SDL_MOUSEWHEEL:
                if (!dash.open) wheel(e.wheel.y);
                break;
            default: break;
        }
    }

    void key(SDL_Keycode k) {
        if (view.show_missions) {                            // con l'elenco aperto i numeri scelgono la missione
            if (k == SDLK_ESCAPE) k = SDLK_F2;
            if (k >= SDLK_1 && k < SDLK_1 + static_cast<int>(MISSIONS.size())) {
                start_mission(k - SDLK_1);
                return;
            }
        }
        if (timeline.open) {                                 // MACCHINA DEL TEMPO
            if (k == SDLK_ESCAPE) k = SDLK_F3;
            if (k == SDLK_LEFT || k == SDLK_RIGHT) {
                timeline.choose(k == SDLK_LEFT ? -1 : 1);
                return;
            }
            if (k == SDLK_RETURN || k == SDLK_KP_ENTER) {
                travel(&Timeline::rewind);
                return;
            }
        }
        switch (k) {
            case SDLK_ESCAPE: running = false; break;
            case SDLK_TAB: dash.open = true; break;
            case SDLK_F1: view.show_help = !view.show_help; break;
            case SDLK_F2: view.show_missions = !view.show_missions; break;
            case SDLK_F3: timeline.open = !timeline.open; break;
            case SDLK_F4: travel(&Timeline::swap); break;
            case SDLK_F12: photo(); break;
            case SDLK_e: view.zoom_at(C::ZOOM_STEP); break;
            case SDLK_q: view.zoom_at(1 / C::ZOOM_STEP); break;
            // tempo e movimento
            case SDLK_SPACE: paused = !paused; break;
            case SDLK_n: step_once = true; break;
            case SDLK_PLUS:
            case SDLK_EQUALS:
            case SDLK_KP_PLUS: speed = std::min(speed + 1, 20); break;
            case SDLK_MINUS:
            case SDLK_KP_MINUS: speed = std::max(speed - 1, 1); break;
            case SDLK_UP: set_move_scale(+0.1); break;       // batteri più veloci
            case SDLK_DOWN: set_move_scale(-0.1); break;     // batteri più lenti
            case SDLK_r:
                world->reset();
                timeline.clear();
                restart_view();
                view.center_on(C::WORLD_W / 2, C::WORLD_H / 2);
                break;
            // vista
            case SDLK_c:
                if (selected) view.center_on(selected->x, selected->y);
                break;
            case SDLK_f: view.show_food = !view.show_food; break;
            case SDLK_s: view.show_senses = !view.show_senses; break;
            case SDLK_t:                                     // mappe dell'ambiente
                view.overlay = static_cast<Overlay>((static_cast<int>(view.overlay) + 1) % static_cast<int>(Overlay::Count));
                break;
            case SDLK_y:                                     // microscopio
                view.lens = static_cast<Lens>((static_cast<int>(view.lens) + 1) % static_cast<int>(Lens::Count));
                break;
            case SDLK_8:                                     // fluorescenza: un altro gene
                view.lens = Lens::Fluorescence;
                view.next_dye();
                break;
            case SDLK_g: view.show_tree = !view.show_tree; break;
            case SDLK_h: view.show_graphs = !view.show_graphs; break;
            case SDLK_b:
                view.show_brain = !view.show_brain;
                if (view.show_brain && !selected) toast("Seleziona un batterio per vedere il suo cervello");
                break;
            case SDLK_i:                                     // segui il selezionato
                view.follow = !view.follow && selected;
                if (!selected) toast("Seleziona prima un batterio");
                break;
            // strumenti
            case SDLK_k: save(); break;
            case SDLK_l: load(); break;
            case SDLK_v:
                if (allowed()) toast(std::string("Evento: ") + event_name(world->start_event()));
                break;
            case SDLK_o:                                     // ALLEVAMENTO: salva un campione
                if (!selected) {
                    toast("Seleziona prima un batterio da salvare come campione");
                } else {
                    const std::string name = save_champion(*selected);
                    toast(name.empty() ? "Non riesco a salvare il campione" : "Campione salvato: " + name);
                }
                break;
            case SDLK_p: arena(); break;
            case SDLK_x:
                world->toggle_regions();
                toast(world->regions ? "Campo diviso in 4 regioni isolate" : "Regioni riunite");
                break;
            case SDLK_m:
                turbo = !turbo;
                toast(turbo ? "Modalità veloce: il campo non viene disegnato" : "Modalità normale");
                break;
            case SDLK_j: {
                std::string names;
                for (auto &p : export_csv(*world)) names += (names.empty() ? "" : ", ") + file_name(p);
                toast(names.empty() ? "Non riesco a scrivere i CSV" : "Esportati: " + names, 5);
                break;
            }
            case SDLK_u:
                if (!sounds.ok()) toast("Audio non disponibile su questo computer");
                else toast(sounds.toggle() ? "Suoni accesi" : "Suoni spenti");
                break;
            default:
                if (k >= SDLK_0 && k <= SDLK_7) {            // pennelli (6-7 allevamento)
                    view.brush = static_cast<Brush>(k - SDLK_0);
                    toast(std::string("Pennello: ") + BRUSH_NAMES[k - SDLK_0]);
                }
        }
    }

    // MACCHINA DEL TEMPO: torna indietro o passa all'altro futuro
    void travel(bool (Timeline::*how)(std::unique_ptr<World> &, std::string &)) {
        std::string message;
        const int id = selected ? selected->id : 0;
        if ((timeline.*how)(world, message)) {
            selected = nullptr;                              // lo stesso batterio, se c'era già
            for (const auto &b : world->bacteria)
                if (b->id == id) selected = b;
            view.follow = view.follow && selected;
            paused = true;
            message += "  ·  in pausa: SPAZIO";
        }
        toast(message, 6);
    }

    void start_mission(int k) {
        world->missions.start(k);
        timeline.clear();
        view.show_missions = false;
        restart_view();
        const Point home = world->homes[0];
        view.center_on(home.x, home.y);
        toast(std::string("Missione: ") + MISSIONS[k].goal, 6);
    }

    // MISSIONI: ogni modifica al campo costa un intervento
    bool allowed() {
        if (world->missions.spend()) return true;
        toast("Interventi finiti: ora tocca ai batteri");
        return false;
    }

    void restart_view() {
        selected = nullptr;
        view.follow = false;
    }

    void set_move_scale(double change) {
        world->move_scale = clamp(std::nearbyint((world->move_scale + change) * 10) / 10, 0.1, 3.0);
    }

    // FOTO: salva la finestra in esportazioni/
    void photo() {
        const std::string folder = join_path(BASE_DIR, C::EXPORT_DIR), name = fmt("foto_tick%d.png", world->tick);
        const bool ok = make_folder(folder) && canvas.save_png(join_path(folder, name));
        toast(ok ? fmt("Foto salvata: %s/%s", C::EXPORT_DIR, name.c_str()) : "Non riesco a salvare la foto");
    }

    void save() {
        const std::string path = save_world(*world);
        toast(path.empty() ? "Non riesco a salvare la colonia" : "Colonia salvata: " + file_name(path));
        load_index = 0;
    }

    void load() {                      // di nuovo = un salvataggio più vecchio
        const std::vector<std::string> saves = list_saves();
        if (saves.empty()) {
            toast("Nessun salvataggio: premi K per salvare");
            return;
        }
        const size_t k = load_index++ % saves.size();
        std::string error;
        if (!load_world(world, saves[k], error)) {
            toast("Non posso caricare " + file_name(saves[k]) + ": " + error, 5);
            return;
        }
        timeline.clear();
        restart_view();
        toast(fmt("Caricato (%d/%d): %s  tick %d", static_cast<int>(k) + 1, static_cast<int>(saves.size()),
                  file_name(saves[k]).c_str(), world->tick));
    }

    void arena() {                     // i campioni gareggiano; di nuovo P = chiude la classifica
        if (!view.arena_result.empty()) {
            view.arena_result.clear();
            return;
        }
        view.arena_result = run_arena(list_champions(), [this](double done) {
            SDL_PumpEvents();
            const int cx = I(C::VIEW_W) / 2, cy = I(C::VIEW_H) / 2;
            canvas.fill(BG, {cx - 180, cy - 24, 360, 48});
            view.big_text(fmt("ARENA IN CORSO... %.0f%%", done * 100), cx, cy);
            window.show(canvas);
        });
        if (view.arena_result.empty()) toast("Nessun campione: seleziona un batterio e premi O");
    }

    // --- mouse
    BacteriumPtr clicked(Point p) const { return world->bacterium_at(p.x, p.y, 12 / view.zoom); }

    void click(const SDL_MouseButtonEvent &e) {
        if (e.x >= C::VIEW_W) return;
        if (view.show_missions) {
            const int k = view.mission_at(e.x, e.y);
            if (k >= 0) start_mission(k);
            else view.show_missions = false;
            return;
        }
        stroke = false;
        if (timeline.click(e.x, e.y)) return;
        if (view.minimap_rect().contains(e.x, e.y)) {
            // click sulla minimappa: centra la vista su quel punto
            const Point p = view.minimap_to_world(e.x, e.y);
            if (e.button == SDL_BUTTON_LEFT) view.center_on(p.x, p.y);
            return;
        }
        const Point p = view.screen_to_world(e.x, e.y);
        if (e.button == SDL_BUTTON_RIGHT) {
            if (allowed()) world->spawn(p.x, p.y);
            return;
        }
        if (e.button != SDL_BUTTON_LEFT) return;
        switch (view.brush) {
            case Brush::Oasis:
                if (allowed()) world->add_oasis(p.x, p.y);
                break;
            case Brush::Water:
                if (allowed()) world->add_pond(p.x, p.y);
                break;
            case Brush::Reward:
            case Brush::Punish:                              // ALLEVAMENTO
                if (BacteriumPtr hit = clicked(p); hit && allowed()) {
                    const bool good = view.brush == Brush::Reward;
                    if (good) world->reward(*hit);
                    else world->punish(*hit);
                    toast(fmt("#%d %s", hit->id, good ? "premiato: farà figli presto" : "punito"));
                    selected = hit;
                }
                break;
            case Brush::None:
                if (BacteriumPtr hit = clicked(p)) selected = hit;
                else if (allowed()) world->add_food(p.x, p.y);
                break;
            case Brush::Toxin:
                if (world->missions.dosing()) {              // EPIDEMIA: un click = una dose
                    if (allowed()) toast(fmt("Antibiotico: %d batteri uccisi", world->missions.dose(p.x, p.y)));
                    break;
                }
                stroke = allowed();
                break;
            default: stroke = allowed();                     // gli altri si trascinano: held_mouse()
        }
    }

    void wheel(int clicks) {           // zoom centrato sul punto sotto il mouse
        const double k = std::pow(C::ZOOM_STEP, clicks);
        if (view.mouse_x < C::VIEW_W && !view.minimap_rect().contains(view.mouse_x, view.mouse_y))
            view.zoom_at(k, view.mouse_x, view.mouse_y);
        else view.zoom_at(k);
    }

    void held_mouse() {
        const uint32_t buttons = SDL_GetMouseState(&view.mouse_x, &view.mouse_y);
        if (dash.open || !(buttons & SDL_BUTTON_LMASK)) return;
        if (view.minimap_rect().contains(view.mouse_x, view.mouse_y)) {
            // trascinando sulla minimappa la vista segue il mouse
            const Point p = view.minimap_to_world(view.mouse_x, view.mouse_y);
            view.center_on(p.x, p.y);
            return;
        }
        if (view.mouse_x >= C::VIEW_W || view.show_missions || !stroke) return;
        // PENNELLI che si trascinano: muro, tossine, gomma
        const Point p = view.screen_to_world(view.mouse_x, view.mouse_y);
        if (view.brush == Brush::Wall) world->paint_walls(p.x, p.y, C::BRUSH_RADIUS);
        else if (view.brush == Brush::Toxin) world->add_toxin(p.x, p.y);
        else if (view.brush == Brush::Eraser) world->erase(p.x, p.y, C::BRUSH_RADIUS);
    }

    // A/D/W/Z tenuti premuti spostano la vista (MAIUSC = più veloce)
    void held_keys() {
        const uint8_t *keys = SDL_GetKeyboardState(nullptr);
        auto held = [&](SDL_Keycode k) { return static_cast<int>(keys[SDL_GetScancodeFromKey(k)]); };
        const double step = C::PAN_SPEED * (SDL_GetModState() & KMOD_SHIFT ? 4 : 1);
        const double dx = (held(SDLK_d) - held(SDLK_a)) * step, dy = (held(SDLK_z) - held(SDLK_w)) * step;
        if (dx == 0 && dy == 0) return;
        view.pan(dx, dy);
        view.follow = false;
    }

    // --- un fotogramma
    void advance() {
        world->step();
        timeline.observe(*world);
    }
    void simulate() {
        if (!paused && turbo) {
            // MODALITÀ VELOCE: quanti più tick possibile in ~1/5 di secondo
            const uint32_t start = SDL_GetTicks();
            while (SDL_GetTicks() - start < 200) advance();
        } else {
            for (int k = paused ? step_once : speed; k > 0; k--) advance();
        }
        // chi viene seguito e si divide: si continua con una delle figlie
        if (selected && !selected->alive && !selected->daughters.empty()) selected = selected->daughters[0];
        if (view.follow && selected && selected->alive) view.center_on(selected->x, selected->y);
    }

    void draw() {
        if (dash.open) {
            dash.draw(*world);
            return;
        }
        const Bacterium *sel = selected.get();
        if (turbo) {
            canvas.fill({6, 7, 12}, {0, 0, I(C::VIEW_W), I(C::VIEW_H)});
            view.draw_graphs(*world);
            view.big_text("MODALITÀ VELOCE (M per tornare)", I(C::VIEW_W) / 2, I(C::VIEW_H) - 150);
        } else {
            view.draw_food(*world);
            view.draw_bacteria(*world, sel);
            if (view.show_tree) view.draw_tree(*world);
            if (view.show_graphs) view.draw_graphs(*world);
            if (view.show_brain) view.draw_brain(sel);
            if (view.follow) view.draw_diary(sel);
            view.draw_arena();
        }
        view.draw_hud(*world, !turbo);
        timeline.draw(canvas, *world);
        view.draw_missions(*world);
        if (view.show_help) view.draw_help();
        view.draw_minimap(*world);
        view.draw_panel(*world, sel, paused, speed, clock.fps());
        sounds.update(*world, view.now_ms);
    }
};

int run_window(const Options &o, const std::string &warning) {
    if (SDL_Init(SDL_INIT_VIDEO) != 0 || TTF_Init() != 0) {
        std::fprintf(stderr, "Non posso aprire la finestra: %s\n", SDL_GetError());
        return 1;
    }
    // FINESTRA: una frazione dello schermo; la vista sul campo è tutto quello che
    // resta a sinistra del pannello
    SDL_DisplayMode screen;
    if (SDL_GetDesktopDisplayMode(0, &screen) == 0 && screen.w > 0 && screen.h > 0) {
        C::VIEW_W = std::max(400, I(screen.w * C::WINDOW_W_FRAC) - I(C::PANEL_W));
        C::VIEW_H = std::max(400, I(screen.h * C::WINDOW_H_FRAC));
    }
    Canvas canvas(I(C::VIEW_W + C::PANEL_W), I(C::VIEW_H));
    std::string error;
    if (!canvas.load_fonts(error)) {
        std::fprintf(stderr, "Errore: %s.\n", error.c_str());
        return 1;
    }
    Window window;
    if (!window.open(canvas.width(), canvas.height())) {
        std::fprintf(stderr, "Non posso aprire la finestra: %s\n", SDL_GetError());
        return 1;
    }
    std::unique_ptr<World> world;
    if (o.load.empty()) world = std::make_unique<World>();
    else if (!load_world(world, o.load, error)) {
        std::fprintf(stderr, "Non posso caricare %s: %s.\n", o.load.c_str(), error.c_str());
        return 1;
    }
    App app(window, canvas, std::move(world));
    if (!warning.empty()) app.toast(warning, 8);
    app.run();
    return 0;
}

}  // namespace

int main(int argc, char **argv) {
    Options o;
    const int bad = parse_options(argc, argv, o);
    if (bad) return bad < 0 ? 0 : 1;
    if (char *base = SDL_GetBasePath()) {
        BASE_DIR = base;
        SDL_free(base);
    }
    const std::string warning = read_parameters();
    if (!o.write_params.empty()) return write_params(o.write_params) ? 0 : 1;
    std::random_device dice;
    rng_seed(o.has_seed ? o.seed : static_cast<uint64_t>(dice()) << 32 | dice());
    if (o.fast) return run_fast(o.fast, o.load);
    const int result = run_window(o, warning);
    TTF_Quit();
    SDL_Quit();
    return result;
}
