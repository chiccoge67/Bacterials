// MACCHINA DEL TEMPO (tasto F3): si torna a un momento passato, si cambia qualcosa e
// si confrontano i due futuri.
//
// Mentre la simulazione corre si tiene in memoria una fotografia completa del mondo
// ogni REWIND_EVERY tick (compressa, in un altro thread). Tornando indietro il
// futuro che si lascia non si perde: resta come "altro futuro", con i suoi
// parametri, e con F4 si passa dall'uno all'altro. Senza cambiare niente il
// futuro sarebbe identico: anche i numeri a caso ripartono da dov'erano.
#pragma once
#include <chrono>
#include <future>

#include "render.h"

class Timeline {
public:
    void clear();                                          // partita nuova: si ricomincia
    void observe(const World &w);                          // da chiamare dopo ogni passo
    void choose(int step);                                 // sposta il momento scelto (-1, +1)
    bool click(int x, int y);                              // true se il click era sul pannello
    bool rewind(std::unique_ptr<World> &w, std::string &message);       // torna al momento scelto
    bool swap(std::unique_ptr<World> &w, std::string &message);         // passa all'altro futuro
    void draw(Canvas &scr, const World &w);
    bool has_other() const { return other.used; }
    int moments() const { return static_cast<int>(now.moments.size()); }

    bool open = false;

private:
    using Packed = std::shared_ptr<const std::vector<char>>;
    struct Moment {
        int tick = 0;
        std::shared_future<Packed> data;
    };
    struct Future {                                        // un corso degli eventi
        bool used = false;
        std::deque<Moment> moments;                        // dal più vecchio
        std::deque<HistoryRow> history;
        std::vector<double> params;                        // valori di tutti i parametri
    };
    Future now, other;                                     // (di `now` contano solo i momenti)
    int chosen = -1;                                       // momento scelto (-1 = l'ultimo)
    int split = 0;                                         // tick in cui i due futuri si dividono
    Rect box, bar;
    int t0 = 0, t1 = 1;                                    // tick agli estremi della barra

    double megabytes() const;                              // memoria usata dalle fotografie
    static Moment photograph(const World &w);
    static std::vector<double> read_params();
    static void write_params(const std::vector<double> &values);
    static bool restore(std::unique_ptr<World> &w, const Moment &m, std::string &message);
    int index() const { return chosen < 0 ? moments() - 1 : std::min(chosen, moments() - 1); }
    std::string changes() const;                           // parametri diversi tra i due futuri
};
