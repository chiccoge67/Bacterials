// TELA: l'immagine su cui si disegna tutto, pixel per pixel.
//
// Le figure (cerchi, linee, poligoni, archi) seguono le stesse regole di
// arrotondamento di pygame, così il disegno è uguale a quello della versione
// Python. La tela non sa niente di finestre: main.cpp la copia sullo schermo.
#pragma once
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "bacterium.h"

struct Color {
    int r = 0, g = 0, b = 0;
};
inline bool operator==(Color a, Color b) { return a.r == b.r && a.g == b.g && a.b == b.b; }

struct Rect {
    int x = 0, y = 0, w = 0, h = 0;
    int right() const { return x + w; }
    int bottom() const { return y + h; }
    bool contains(int px, int py) const { return px >= x && px < x + w && py >= y && py < y + h; }
};

enum class FontKind { Normal, Big, Small };      // 14, 18 grassetto, 11

class Canvas {
public:
    Canvas(int w, int h);
    ~Canvas();
    Canvas(const Canvas &) = delete;
    Canvas &operator=(const Canvas &) = delete;
    // Carica il carattere a larghezza fissa del sistema. false (e il motivo in
    // `error`) se non se ne trova nessuno.
    bool load_fonts(std::string &error);

    int width() const { return w; }
    int height() const { return h; }
    const uint32_t *pixels() const { return px.data(); }             // 0xFFRRGGBB, riga per riga
    static uint32_t pack(Color c) {
        return 0xFF000000u | static_cast<uint32_t>(c.r) << 16 | static_cast<uint32_t>(c.g) << 8 |
               static_cast<uint32_t>(c.b);
    }
    // Riga dell'immagine, per chi scrive i pixel da solo (deve restare dentro clip())
    uint32_t *row(int y) { return &px[static_cast<size_t>(y) * w]; }

    // Inchiostro: da qui in poi tutte le figure (non i testi) si disegnano con questa
    // opacità (256 = piena). Se `light` è vero il colore si SOMMA, come una luce.
    void ink(int opacity, bool light = false) {
        alpha = opacity;
        additive = light;
    }
    void soften(Rect r, int radius);                                 // sfocatura
    // Luce che si allarga: aggiunge all'immagine una copia sfocata di sé stessa
    void bloom(Rect r, int radius, double strength);

    void set_clip(Rect r);
    void clear_clip() { set_clip({0, 0, w, h}); }
    const Rect &clip() const { return area; }

    void fill(Color c, Rect r);
    void shade(Color c, int alpha, Rect r);                          // velo semitrasparente (0..255)
    void rect(Color c, Rect r);                                      // solo il bordo, 1 pixel
    void round_rect(Color c, Rect r, int radius, bool filled = true);
    void circle(Color c, int x, int y, int radius, int width = 0);   // width 0 = pieno
    void line(Color c, double x0, double y0, double x1, double y1, int width = 1);
    void line(Color c, Point a, Point b, int width = 1) { line(c, a.x, a.y, b.x, b.y, width); }
    void lines(Color c, const std::vector<Point> &pts, int width = 1);
    void polygon(Color c, const std::vector<Point> &pts, int width = 0);
    void arc(Color c, Rect box, double from, double to);             // angoli in senso antiorario

    // Testo. text() restituisce la y della riga dopo.
    int text(const std::string &txt, double x, double y, Color c, FontKind f = FontKind::Normal);
    int text_width(const std::string &txt, FontKind f = FontKind::Normal);
    int text_height(FontKind f = FontKind::Normal);
    int line_height(FontKind f = FontKind::Normal) const;

    bool save_png(const std::string &path) const;

private:
    int w, h;
    std::vector<uint32_t> px;
    Rect area;                         // si disegna solo qui dentro
    int alpha = 256;                   // inchiostro (vedi ink)
    bool additive = false;
    struct Glyphs {                    // una scritta già pronta: copertura 0..255
        int w = 0, h = 0;
        std::vector<uint8_t> a;
    };
    void *fonts[3] = {nullptr, nullptr, nullptr};                    // TTF_Font
    std::unordered_map<std::string, Glyphs> cache[3];
    const Glyphs &render(const std::string &txt, FontKind f);

    void dot(uint32_t c, int x, int y) {
        if (area.contains(x, y)) put(px[static_cast<size_t>(y) * w + x], c);
    }
    void put(uint32_t &p, uint32_t c) const;
    void span(uint32_t c, int x0, int x1, int y);
    void vspan(uint32_t c, int x, int y0, int y1);
    void segment(uint32_t c, int x0, int y0, int x1, int y1, int width);
};

// Mescola due pixel: a = quanto conta quello sopra (0..255)
inline uint32_t mix(uint32_t under, uint32_t over, int a) {
    uint32_t rb = under & 0xFF00FF, g = under & 0x00FF00;
    rb += (((over & 0xFF00FF) - rb) * static_cast<uint32_t>(a)) >> 8;
    g += (((over & 0x00FF00) - g) * static_cast<uint32_t>(a)) >> 8;
    return 0xFF000000u | (rb & 0xFF00FF) | (g & 0x00FF00);
}

// Somma la luce c (attenuata da a, 0..256) a un pixel
inline uint32_t add_light(uint32_t p, uint32_t c, int a) {
    const auto ch = [&](int s) {
        const uint32_t v = (p >> s & 255) + ((c >> s & 255) * static_cast<uint32_t>(a) >> 8);
        return (v > 255 ? 255u : v) << s;
    };
    return 0xFF000000u | ch(16) | ch(8) | ch(0);
}
inline void Canvas::put(uint32_t &p, uint32_t c) const {
    p = additive ? add_light(p, c, alpha) : alpha >= 256 ? c : mix(p, c, alpha);
}

// Testi in UTF-8: lunghezza, taglio e riempimento contando i caratteri
int text_len(const std::string &s);
std::string text_cut(const std::string &s, int n);
std::string text_pad(const std::string &s, int n);
