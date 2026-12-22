// GRAFICA: terreno, batteri, minimappa, mappe dell'ambiente, finestre e pannello.
#pragma once
#include "canvas.h"
#include "tools.h"

// --- colori usati in più punti
constexpr Color BG{12, 14, 22}, TEXT{215, 220, 230}, DIM{130, 136, 150}, WHITE{255, 255, 255},
    GOLD{255, 230, 140}, VEG_COLOR{110, 200, 255}, CARN_COLOR{235, 60, 50};

enum class Overlay {            // MAPPE DELL'AMBIENTE (tasto T)
    None, Temperature, Ph, Toxins, Waste, Phages, Quorum, Chemo, Colonies, Oxygen, Acetate, Iron, Death,
    Nitrogen, Moisture, Salt, Vitamins, Aminos, Count
};
enum class Brush { None, Oasis, Wall, Water, Toxin, Eraser, Reward, Punish };
extern const char *const BRUSH_NAMES[8];

// MICROSCOPIO (tasto Y): come si guarda il campo
enum class Lens { Off, Bright, Phase, Fluorescence, Count };

class Renderer {
public:
    explicit Renderer(Canvas &canvas);

    // --- vista (camera) e zoom
    // cam_x, cam_y = angolo in alto a sinistra della vista, in coordinate del
    // campo; zoom = pixel dello schermo per pixel del campo (1 = dimensione reale).
    double view_w() const { return C::VIEW_W / zoom; }     // larghezza della vista nel campo
    double view_h() const { return C::VIEW_H / zoom; }
    void center_on(double x, double y);
    void pan(double dx, double dy);                        // in pixel DELLO SCHERMO
    void zoom_at(double factor, double sx, double sy);     // tiene fermo il punto (sx, sy)
    void zoom_at(double factor) { zoom_at(factor, C::VIEW_W / 2, C::VIEW_H / 2); }
    Point screen_to_world(double sx, double sy) const { return {cam_x + sx / zoom, cam_y + sy / zoom}; }
    Rect minimap_rect() const;
    Point minimap_to_world(int sx, int sy) const;

    // --- disegno, nell'ordine in cui main.cpp lo chiama
    void draw_food(const World &w);
    void draw_bacteria(const World &w, const Bacterium *selected);
    void draw_tree(const World &w);                        // albero delle specie (G)
    void draw_graphs(const World &w);                      // grafici storici (H)
    void draw_brain(const Bacterium *b);                   // cervello del selezionato (B)
    void draw_diary(const Bacterium *b);                   // diario del batterio seguito (I)
    void draw_arena();                                     // classifica dell'arena (P)
    void draw_missions(const World &w);                    // elenco delle missioni (F2)
    int mission_at(int x, int y) const;                    // quale riga dell'elenco c'è sotto il mouse (-1 = nessuna)
    void draw_help();                                      // elenco dei comandi (F1)
    void draw_hud(const World &w, bool dark_nights = true);
    void draw_minimap(const World &w);
    void draw_panel(const World &w, const Bacterium *selected, bool paused, int speed, double fps);

    void toast(const std::string &text, double seconds = 3.0);    // messaggio temporaneo
    void big_text(const std::string &txt, int cx, int cy);
    // colore di un batterio secondo la tinta e l'energia (0..1)
    static Color veg_color(double hue, double energy_frac);

    Canvas &scr;
    double cam_x = 0, cam_y = 0, zoom = 1.0;
    bool show_food = true, show_senses = false, show_tree = false, show_graphs = false, show_help = false,
         show_brain = false, show_missions = false;
    bool follow = false;                                   // la telecamera segue il selezionato
    Overlay overlay = Overlay::None;
    Lens lens = Lens::Off;
    int dye = 0;                                           // FLUORESCENZA: gene marcato (vedi DYES)
    const char *lens_name() const;
    void next_dye();
    Brush brush = Brush::None;
    std::vector<ArenaResult> arena_result;                 // classifica dell'ultima arena
    // aggiornati da main.cpp a ogni fotogramma
    int mouse_x = 0, mouse_y = 0;
    uint32_t now_ms = 0;

private:
    std::string toast_text;
    uint32_t toast_until = 0;
    std::vector<uint32_t> mini;                            // sfondo della minimappa
    int mini_tick = -1;

    struct Mote {                                          // un granello di polvere (solo disegno)
        double x, y;
        int age, life;
    };
    std::vector<Mote> motes;
    uint32_t mote_seed = 1;
    int mote_tick = 0;

    void clamp_view();
    Point to_screen(double x, double y) const { return {(x - cam_x) * zoom, (y - cam_y) * zoom}; }
    Rect view_rect() const { return {0, 0, I(C::VIEW_W), I(C::VIEW_H)}; }
    struct Cells {                                         // celle visibili di una griglia
        int i0, j0, i1, j1;
        std::vector<int> x, y;                             // bordi delle celle sullo schermo
    };
    Cells visible_cells(double cell, int gw, int gh, int margin = 0) const;
    void food_grains(const World &w, const Cells &c);      // zoom vicino
    void food_far(const World &w, const Cells &c);         // zoom lontano
    void draw_waters(const World &w);
    void draw_walls(const World &w);
    void draw_terrain(const World &w);                     // fango, gel, rocce
    void draw_motes(const World &w);                       // polvere nella corrente, scie
    // microscope.cpp
    void microscope(const World &w, const Bacterium *selected);
    void lens_cell(const World &w, const Bacterium &b, bool blurred);
    void lens_background();
    void lens_vignette();
    void draw_overlay(const World &w);
    void draw_protozoa(const World &w);
    void draw_corpses(const World &w);
    void draw_links(const World &w);
    void draw_bonds(const World &w);
    void draw_bacterium(const World &w, const Bacterium &b);
    static void outline(std::vector<Point> &pts, const Bacterium &b, Point p, double r, double wave);
    void draw_flagella(const World &w, const Bacterium &b, Point p, double r, Color c);
    void draw_eyes(const World &w, const Bacterium &b, Point p, double r);
    void draw_crossed_eyes(double heading, Point p, double r);
    void draw_selection(const Bacterium &b);
    int panel_bacterium(const World &w, const Bacterium &b, int x, int y);
    int population_graph(const World &w, int x, int y, int gw, int gh);
    void window(Rect box, int alpha);                      // fondo scuro con un bordo
    bool visible(double x, double y, double extra = 0) const;
};
