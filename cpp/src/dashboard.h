// DASHBOARD (tasto TAB): una finestra a schede sopra la simulazione, che
// intanto continua a girare.
//
//   Panoramica  numeri principali e grafici della popolazione
//   Colonie     tabella delle colonie, rapporti (alleate / in guerra) e fatti
//   Ecologia    cibo per tipo, cause di morte, protozoi, fiumi
//   Evoluzione  valore medio di ogni gene, con la sua storia
//   Biologia    le regole prese dai batteri veri e cosa succede adesso
//   Corpi e mondo  forme, terreno e le altre regole nate in C++
//   Parametri   (due schede) cursori per cambiare le regole MENTRE la simulazione gira
//
// I parametri cambiati valgono subito ma non vengono salvati in parametri.txt:
// al prossimo avvio si riparte da lì.
#pragma once
#include "render.h"

class Dashboard {
public:
    explicit Dashboard(Renderer &renderer);
    void key(int sdl_key);
    void mouse_down(int x, int y, const World &w);
    void mouse_up() { drag = -1; }
    void mouse_move(int x, const World &w) {
        if (drag >= 0) set_from_mouse(x, w);
    }
    void draw(const World &w);

    bool open = false;
    int tab = 0;

private:
    Canvas &scr;
    struct Live {                          // un parametro modificabile dal vivo
        const Param *param;
        double lo, hi, initial;
        const char *descr;
        Rect slider;
        int page;
    };
    std::vector<Live> live;
    struct Change {
        int tick;
        std::string text, name;
    };
    std::vector<Change> changes;
    std::vector<Rect> tabs;
    Rect reset_button;
    int drag = -1;                         // parametro trascinato

    void set_from_mouse(int x, const World &w);
    int put(const std::string &s, double x, double y, Color c, FontKind f = FontKind::Normal);
    Rect card(Rect box, const std::string &title = "");
    struct Line {
        const char *column, *label;
        Color color;
    };
    void chart(Rect box, const World &w, const std::vector<Line> &lines);
    void bars(Rect box, const std::vector<std::pair<std::string, double>> &items, int hue = 0);
    void overview(const World &w, const Stats &s, Rect a);
    void colonies(const World &w, const Stats &s, Rect a);
    void ecology(const World &w, const Stats &s, Rect a);
    void evolution(const World &w, const Stats &s, Rect a);
    void biology(const World &w, const Stats &s, Rect a);
    void bodies(const World &w, const Stats &s, Rect a);
    void params(const World &w, const Stats &s, Rect a);
};
