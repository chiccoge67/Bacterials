#include "canvas.h"

#include <SDL.h>
#include <SDL_ttf.h>
#include <zlib.h>

#include <cstdio>

// --- testi UTF-8 ------------------------------------------------------------------

static bool starts_char(char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }

int text_len(const std::string &s) { return static_cast<int>(std::count_if(s.begin(), s.end(), starts_char)); }

std::string text_cut(const std::string &s, int n) {
    int seen = 0;
    for (size_t i = 0; i < s.size(); i++)
        if (starts_char(s[i]) && seen++ == n) return s.substr(0, i);
    return s;
}

std::string text_pad(const std::string &s, int n) {
    return s + std::string(static_cast<size_t>(std::max(0, n - text_len(s))), ' ');
}

// --- tela e caratteri ----------------------------------------------------------------

Canvas::Canvas(int w_, int h_) : w(w_), h(h_), px(static_cast<size_t>(w_) * h_, 0xFF000000u), area{0, 0, w_, h_} {}

Canvas::~Canvas() {
    for (void *f : fonts)
        if (f) TTF_CloseFont(static_cast<TTF_Font *>(f));
}

bool Canvas::load_fonts(std::string &error) {
    // file e numero del carattere normale e di quello grassetto
    static const struct {
        const char *normal, *bold;
        int bold_index;
    } CHOICES[] = {
        {"/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Menlo.ttc", 1},
        {"C:\\Windows\\Fonts\\consola.ttf", "C:\\Windows\\Fonts\\consolab.ttf", 0},
        {"/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 0},
        {"/usr/share/fonts/TTF/DejaVuSansMono.ttf", "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf", 0},
        {"/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
         "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono-Bold.ttf", 0},
        {"/System/Library/Fonts/Monaco.ttf", "/System/Library/Fonts/Monaco.ttf", 0},
        {"/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", 0},
    };
    for (auto &c : CHOICES) {
        TTF_Font *normal = TTF_OpenFont(c.normal, 14), *small = TTF_OpenFont(c.normal, 11);
        TTF_Font *big = TTF_OpenFontIndex(c.bold, 18, c.bold_index);
        if (!big && (big = TTF_OpenFont(c.normal, 18))) TTF_SetFontStyle(big, TTF_STYLE_BOLD);
        if (!normal || !small || !big) {
            for (TTF_Font *f : {normal, small, big})
                if (f) TTF_CloseFont(f);
            continue;
        }
        fonts[static_cast<int>(FontKind::Normal)] = normal;
        fonts[static_cast<int>(FontKind::Big)] = big;
        fonts[static_cast<int>(FontKind::Small)] = small;
        return true;
    }
    error = "nessun carattere a larghezza fissa trovato (Menlo, Consolas, DejaVu Sans Mono, Liberation Mono)";
    return false;
}

const Canvas::Glyphs &Canvas::render(const std::string &txt, FontKind f) {
    const int k = static_cast<int>(f);
    auto it = cache[k].find(txt);
    if (it != cache[k].end()) return it->second;
    if (cache[k].size() > 2000) cache[k].clear();       // i numeri cambiano di continuo
    Glyphs g;
    TTF_Font *font = static_cast<TTF_Font *>(fonts[k]);
    SDL_Surface *s = font && !txt.empty() ? TTF_RenderUTF8_Blended(font, txt.c_str(), {255, 255, 255, 255}) : nullptr;
    if (s) {
        g.w = s->w;
        g.h = s->h;
        g.a.resize(static_cast<size_t>(g.w) * g.h);
        for (int y = 0; y < g.h; y++) {
            auto *src = reinterpret_cast<const uint32_t *>(static_cast<const uint8_t *>(s->pixels) + y * s->pitch);
            for (int x = 0; x < g.w; x++)
                g.a[static_cast<size_t>(y) * g.w + x] =
                    static_cast<uint8_t>((src[x] & s->format->Amask) >> s->format->Ashift);
        }
        SDL_FreeSurface(s);
    } else {
        g.h = text_height(f);
    }
    return cache[k].emplace(txt, std::move(g)).first->second;
}

int Canvas::text_height(FontKind f) {
    TTF_Font *font = static_cast<TTF_Font *>(fonts[static_cast<int>(f)]);
    return font ? TTF_FontHeight(font) : 0;
}
int Canvas::line_height(FontKind f) const {
    TTF_Font *font = static_cast<TTF_Font *>(fonts[static_cast<int>(f)]);
    return font ? TTF_FontLineSkip(font) : 0;
}
int Canvas::text_width(const std::string &txt, FontKind f) { return render(txt, f).w; }

int Canvas::text(const std::string &txt, double fx, double fy, Color c, FontKind f) {
    const Glyphs &g = render(txt, f);
    const int x = static_cast<int>(fx), y = static_cast<int>(fy);
    if (g.a.empty()) return y + g.h + 2;
    const uint32_t col = pack(c);
    const int x0 = std::max(x, area.x), x1 = std::min(x + g.w, area.right());
    const int y0 = std::max(y, area.y), y1 = std::min(y + g.h, area.bottom());
    for (int j = y0; j < y1; j++) {
        const uint8_t *a = &g.a[static_cast<size_t>(j - y) * g.w];
        uint32_t *out = row(j);
        for (int i = x0; i < x1; i++) {
            const int k = a[i - x];
            if (k == 255) out[i] = col;
            else if (k) out[i] = mix(out[i], col, k + 1);
        }
    }
    return y + g.h + 2;
}

// --- figure ----------------------------------------------------------------------------

void Canvas::set_clip(Rect r) {
    const int x0 = clampi(r.x, 0, w), y0 = clampi(r.y, 0, h);
    area = {x0, y0, clampi(r.right(), x0, w) - x0, clampi(r.bottom(), y0, h) - y0};
}

void Canvas::span(uint32_t c, int x0, int x1, int y) {
    if (y < area.y || y >= area.bottom()) return;
    if (x1 < x0) std::swap(x0, x1);
    x0 = std::max(x0, area.x);
    x1 = std::min(x1, area.right() - 1);
    if (x0 > x1) return;
    if (alpha >= 256 && !additive) std::fill_n(row(y) + x0, x1 - x0 + 1, c);
    else
        for (uint32_t *p = row(y) + x0, *end = row(y) + x1; p <= end; p++) put(*p, c);
}
void Canvas::vspan(uint32_t c, int x, int y0, int y1) {
    if (x < area.x || x >= area.right()) return;
    for (int y = std::max(y0, area.y); y <= std::min(y1, area.bottom() - 1); y++) put(row(y)[x], c);
}

void Canvas::fill(Color c, Rect r) {
    for (int y = std::max(r.y, area.y); y < std::min(r.bottom(), area.bottom()); y++)
        if (r.w > 0) span(pack(c), r.x, r.right() - 1, y);
}

void Canvas::shade(Color c, int alpha, Rect r) {
    const uint32_t over = pack(c);
    const int a = clampi(alpha, 0, 255) + (alpha > 127);
    const int x0 = std::max(r.x, area.x), x1 = std::min(r.right(), area.right());
    for (int y = std::max(r.y, area.y); y < std::min(r.bottom(), area.bottom()); y++) {
        uint32_t *p = row(y);
        for (int x = x0; x < x1; x++) p[x] = mix(p[x], over, a);
    }
}

void Canvas::rect(Color c, Rect r) {
    if (r.w <= 0 || r.h <= 0) return;
    const uint32_t col = pack(c);
    span(col, r.x, r.right() - 1, r.y);
    span(col, r.x, r.right() - 1, r.bottom() - 1);
    vspan(col, r.x, r.y, r.bottom() - 1);
    vspan(col, r.right() - 1, r.y, r.bottom() - 1);
}

void Canvas::round_rect(Color c, Rect r, int radius, bool filled) {
    if (r.w <= 0 || r.h <= 0) return;
    const uint32_t col = pack(c);
    radius = std::min({radius, r.w / 2, r.h / 2});
    // quanto rientra il bordo in ogni riga dell'angolo
    auto inset = [&](int k) {
        const double d = radius - k - 0.5;
        return static_cast<int>(std::lround(radius - std::sqrt(radius * radius - d * d)));
    };
    int before = radius;             // rientro della riga più esterna già disegnata
    for (int k = 0; k < (r.h + 1) / 2; k++) {
        const int in = k < radius ? inset(k) : 0;
        const int left = r.x + in, right = r.right() - 1 - in;
        for (int y : {r.y + k, r.bottom() - 1 - k}) {
            if (filled || k == 0) {
                span(col, left, right, y);
            } else {
                const int thick = std::max(0, before - in - 1);
                span(col, left, left + thick, y);
                span(col, right - thick, right, y);
            }
        }
        before = in;
    }
}

void Canvas::circle(Color c, int x0, int y0, int radius, int width) {
    if (radius < 1 || width < 0) return;
    if (x0 > area.right() + radius || x0 < area.x - radius || y0 > area.bottom() + radius || y0 < area.y - radius)
        return;
    const uint32_t col = pack(c);
    if (width > 1 && width < radius) {
        // anello spesso: per ogni riga il tratto tra i due cerchi
        const double outer = radius, inner = radius - width;
        for (int y = std::max(-radius, area.y - y0); y < std::min(radius, area.bottom() - y0); y++) {
            const double d2 = (y + 0.5) * (y + 0.5);
            const int a = static_cast<int>(std::lround(std::sqrt(std::max(0.0, outer * outer - d2))));
            const int b = d2 < inner * inner ? static_cast<int>(std::lround(std::sqrt(inner * inner - d2))) : 0;
            if (a <= 0) continue;
            span(col, x0 - a, x0 - b - 1, y0 + y);
            span(col, x0 + b, x0 + a - 1, y0 + y);
        }
        return;
    }
    // algoritmo del punto medio; il cerchio è largo esattamente 2 × radius
    int f = 1 - radius, fx = 0, fy = -2 * radius, x = 0, y = radius;
    while (x < y) {
        if (f >= 0) {
            y--;
            fy += 2;
            f += fy;
        }
        x++;
        fx += 2;
        f += fx + 1;
        if (width == 1 && radius > 1) {
            for (int s = 0; s < 4; s++) {
                const bool right = s & 1, down = s & 2;
                dot(col, right ? x0 + x - 1 : x0 - x, down ? y0 + y - 1 : y0 - y);
                dot(col, right ? x0 + y - 1 : x0 - y, down ? y0 + x - 1 : y0 - x);
            }
        } else {
            if (f >= 0) {
                span(col, x0 - x, x0 + x - 1, y0 + y - 1);
                span(col, x0 - x, x0 + x - 1, y0 - y);
            }
            span(col, x0 - y, x0 + y - 1, y0 + x - 1);
            span(col, x0 - y, x0 + y - 1, y0 - x);
        }
    }
}

void Canvas::segment(uint32_t c, int x0, int y0, int x1, int y1, int width) {
    const int dx = std::abs(x1 - x0), dy = std::abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    const bool steep = dx <= dy;                       // spessore in orizzontale
    const int before = (width - 1) / 2, after = width / 2;
    int err = (dx > dy ? dx : -dy) / 2;
    for (;;) {
        if (width == 1) dot(c, x0, y0);
        else if (steep) span(c, x0 - before, x0 + after, y0);
        else vspan(c, x0, y0 - before, y0 + after);
        if (x0 == x1 && y0 == y1) return;
        const int e = err;
        if (e > -dx) {
            err -= dy;
            x0 += sx;
        }
        if (e < dy) {
            err += dx;
            y0 += sy;
        }
    }
}

void Canvas::line(Color c, double x0, double y0, double x1, double y1, int width) {
    if (width < 1) return;
    // si accorcia il tratto fuori dalla tela (Liang-Barsky): una linea può
    // puntare a un posto lontanissimo dalla vista
    const double m = width + 1;
    const double lo_x = area.x - m, hi_x = area.right() + m, lo_y = area.y - m, hi_y = area.bottom() + m;
    const double dx = x1 - x0, dy = y1 - y0;
    double t0 = 0, t1 = 1;
    const double p[4] = {-dx, dx, -dy, dy}, q[4] = {x0 - lo_x, hi_x - x0, y0 - lo_y, hi_y - y0};
    for (int k = 0; k < 4; k++) {
        if (p[k] == 0) {
            if (q[k] < 0) return;
            continue;
        }
        const double t = q[k] / p[k];
        if (p[k] < 0) t0 = std::max(t0, t);
        else t1 = std::min(t1, t);
    }
    if (!(t0 <= t1)) return;
    const double ax = t0 > 0 ? x0 + dx * t0 : x0, ay = t0 > 0 ? y0 + dy * t0 : y0;
    const double bx = t1 < 1 ? x0 + dx * t1 : x1, by = t1 < 1 ? y0 + dy * t1 : y1;
    segment(pack(c), static_cast<int>(ax), static_cast<int>(ay), static_cast<int>(bx), static_cast<int>(by), width);
}

void Canvas::lines(Color c, const std::vector<Point> &pts, int width) {
    for (size_t k = 1; k < pts.size(); k++) line(c, pts[k - 1], pts[k], width);
}

void Canvas::polygon(Color c, const std::vector<Point> &pts, int width) {
    const size_t n = pts.size();
    if (n < 3) return;
    if (width > 0) {
        lines(c, pts, width);
        line(c, pts.back(), pts.front(), width);
        return;
    }
    const uint32_t col = pack(c);
    thread_local std::vector<int> px_, py_, cross;
    px_.clear();
    py_.clear();
    for (const Point &p : pts) {
        px_.push_back(static_cast<int>(p.x));
        py_.push_back(static_cast<int>(p.y));
    }
    const int top = *std::min_element(py_.begin(), py_.end()), low = *std::max_element(py_.begin(), py_.end());
    if (top == low) {
        span(col, *std::min_element(px_.begin(), px_.end()), *std::max_element(px_.begin(), px_.end()), top);
        return;
    }
    for (int y = std::max(top, area.y); y <= std::min(low, area.bottom() - 1); y++) {
        cross.clear();
        for (size_t i = 0; i < n; i++) {
            size_t a = i ? i - 1 : n - 1, b = i;
            if (py_[a] == py_[b]) continue;
            if (py_[a] > py_[b]) std::swap(a, b);
            if ((y >= py_[a] && y < py_[b]) || (y == low && py_[b] == low))
                cross.push_back(static_cast<int>(
                    static_cast<double>(y - py_[a]) * (px_[b] - px_[a]) / (py_[b] - py_[a]) + px_[a]));
        }
        std::sort(cross.begin(), cross.end());
        for (size_t i = 0; i + 1 < cross.size(); i += 2) span(col, cross[i], cross[i + 1], y);
    }
    // lati orizzontali in mezzo alla figura
    for (size_t i = 0; i < n; i++) {
        const size_t a = i ? i - 1 : n - 1;
        if (py_[i] > top && py_[i] < low && py_[a] == py_[i]) span(col, px_[a], px_[i], py_[i]);
    }
}

void Canvas::arc(Color c, Rect box, double from, double to) {
    const int rx = box.w / 2, ry = box.h / 2, x = box.x + rx, y = box.y + ry;
    if (rx < 1 || ry < 1) return;
    if (to < from) to += TAU;
    const int small = std::min(rx, ry);
    const double step = std::max(0.05, small > 2 ? std::asin(2.0 / small) : 1.0);
    auto at = [&](double a) {
        return Point{std::trunc(x + std::cos(a) * rx), std::trunc(y - std::sin(a) * ry)};
    };
    Point last = at(from);
    for (double a = from + step; a < step + to; a += step) {
        const Point next = at(std::min(a, to));
        line(c, last, next);
        last = next;
    }
}

// --- ottica ------------------------------------------------------------------------------

namespace {
// Copia rimpicciolita di 4 volte di un pezzo della tela, tre numeri per pixel
struct Small {
    int w = 0, h = 0;
    std::vector<float> a;
};

// Media mobile larga 2r+1 su n valori distanti `step` l'uno dall'altro
void slide(float *v, int n, int step, int r, std::vector<float> &line) {
    line.resize(static_cast<size_t>(n));
    for (int k = 0; k < n; k++) line[k] = v[k * step];
    float sum = line[0] * static_cast<float>(r + 1);
    for (int k = 1; k <= r; k++) sum += line[std::min(k, n - 1)];
    const float inv = 1.0f / static_cast<float>(2 * r + 1);
    for (int k = 0; k < n; k++) {
        v[k * step] = sum * inv;
        sum += line[std::min(k + r + 1, n - 1)] - line[std::max(k - r, 0)];
    }
}

void blur_small(Small &s, int r) {
    std::vector<float> line;
    for (int pass = 0; pass < 2; pass++) {
        for (int y = 0; y < s.h; y++)
            for (int c = 0; c < 3; c++) slide(&s.a[(static_cast<size_t>(y) * s.w) * 3 + c], s.w, 3, r, line);
        for (int x = 0; x < s.w; x++)
            for (int c = 0; c < 3; c++) slide(&s.a[static_cast<size_t>(x) * 3 + c], s.h, s.w * 3, r, line);
    }
}
}  // namespace

// Rimpicciolisce il rettangolo di F volte, lo sfoca e chiama f(pixel, r, g, b)
// con il valore sfocato (interpolato) di ogni pixel
template <int F, class Fn> static void blurred(Canvas &c, Rect r, int radius, Fn &&f) {
    Small s;
    s.w = (r.w + F - 1) / F;
    s.h = (r.h + F - 1) / F;
    if (s.w < 2 || s.h < 2) return;
    s.a.assign(static_cast<size_t>(s.w) * s.h * 3, 0);
    for (int y = 0; y < s.h; y++)
        for (int x = 0; x < s.w; x++) {
            int n = 0, sum[3] = {0, 0, 0};
            for (int j = y * F; j < std::min(r.h, y * F + F); j++) {
                const uint32_t *p = c.row(r.y + j) + r.x;
                for (int i = x * F; i < std::min(r.w, x * F + F); i++, n++) {
                    sum[0] += p[i] >> 16 & 255;
                    sum[1] += p[i] >> 8 & 255;
                    sum[2] += p[i] & 255;
                }
            }
            for (int k = 0; k < 3; k++) s.a[(static_cast<size_t>(y) * s.w + x) * 3 + k] = static_cast<float>(sum[k]) / n;
        }
    blur_small(s, std::max(1, radius / F));
    std::vector<int> left(r.w);
    std::vector<float> part(r.w);
    for (int x = 0; x < r.w; x++) {
        const double u = clamp((x + 0.5) / F - 0.5, 0, s.w - 1.001);
        left[x] = static_cast<int>(u);
        part[x] = static_cast<float>(u - left[x]);
    }
    std::vector<float> line(static_cast<size_t>(s.w) * 3);
    for (int y = 0; y < r.h; y++) {
        const double v = clamp((y + 0.5) / F - 0.5, 0, s.h - 1.001);
        const int j = static_cast<int>(v);
        const float fy = static_cast<float>(v - j);
        const float *a = &s.a[static_cast<size_t>(j) * s.w * 3], *b = a + static_cast<size_t>(s.w) * 3;
        for (size_t k = 0; k < line.size(); k++) line[k] = a[k] + (b[k] - a[k]) * fy;
        uint32_t *out = c.row(r.y + y) + r.x;
        for (int x = 0; x < r.w; x++) {
            const float *p = &line[static_cast<size_t>(left[x]) * 3], t = part[x];
            f(out[x], p[0] + (p[3] - p[0]) * t, p[1] + (p[4] - p[1]) * t, p[2] + (p[5] - p[2]) * t);
        }
    }
}

void Canvas::soften(Rect r, int radius) {
    if (radius < 1) return;
    auto set = [](uint32_t &p, float a, float b, float c) {
        p = pack({static_cast<int>(a), static_cast<int>(b), static_cast<int>(c)});
    };
    if (radius < 6) blurred<2>(*this, r, radius, set);
    else blurred<4>(*this, r, radius, set);
}

void Canvas::bloom(Rect r, int radius, double strength) {
    const float k = static_cast<float>(strength);
    if (radius < 1 || k <= 0) return;
    blurred<4>(*this, r, radius, [k](uint32_t &p, float a, float b, float c) {
        auto light = [&](int shift, float v) {
            return std::min(255, static_cast<int>(static_cast<float>(p >> shift & 255) + v * k));
        };
        p = pack({light(16, a), light(8, b), light(0, c)});
    });
}

// --- foto (PNG) --------------------------------------------------------------------------

bool Canvas::save_png(const std::string &path) const {
    std::vector<uint8_t> raw;
    raw.reserve((static_cast<size_t>(w) * 3 + 1) * h);
    for (int y = 0; y < h; y++) {
        raw.push_back(0);                               // nessun filtro
        for (int x = 0; x < w; x++) {
            const uint32_t p = px[static_cast<size_t>(y) * w + x];
            raw.push_back(static_cast<uint8_t>(p >> 16));
            raw.push_back(static_cast<uint8_t>(p >> 8));
            raw.push_back(static_cast<uint8_t>(p));
        }
    }
    uLongf size = compressBound(static_cast<uLong>(raw.size()));
    std::vector<uint8_t> packed(size);
    if (compress2(packed.data(), &size, raw.data(), static_cast<uLong>(raw.size()), 6) != Z_OK) return false;
    packed.resize(size);

    std::FILE *f = std::fopen(path.c_str(), "wb");
    if (!f) return false;
    bool ok = true;
    auto put32 = [](std::vector<uint8_t> &v, uint32_t n) {
        for (int s = 24; s >= 0; s -= 8) v.push_back(static_cast<uint8_t>(n >> s));
    };
    auto chunk = [&](const char *type, const std::vector<uint8_t> &data) {
        std::vector<uint8_t> out;
        put32(out, static_cast<uint32_t>(data.size()));
        out.insert(out.end(), type, type + 4);
        out.insert(out.end(), data.begin(), data.end());
        put32(out, static_cast<uint32_t>(crc32(0, out.data() + 4, static_cast<uInt>(out.size() - 4))));
        ok = ok && std::fwrite(out.data(), 1, out.size(), f) == out.size();
    };
    static const uint8_t signature[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n'};
    ok = std::fwrite(signature, 1, 8, f) == 8;
    std::vector<uint8_t> head;
    put32(head, static_cast<uint32_t>(w));
    put32(head, static_cast<uint32_t>(h));
    head.insert(head.end(), {8, 2, 0, 0, 0});           // 8 bit per colore, RGB
    chunk("IHDR", head);
    chunk("IDAT", packed);
    chunk("IEND", {});
    return std::fclose(f) == 0 && ok;
}
