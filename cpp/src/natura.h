// NATURA: secondo blocco di regole prese dai batteri veri.
//
//   - Bdellovibrio: piccoli batteri predatori che entrano nella preda, la
//     mangiano da dentro e ne escono in tanti (solo prede Gram-negative);
//   - fagi temperati (lisogenia), parete di Gram, capsula, siringa T6SS;
//   - azoto del terreno e azotofissatori; legge del minimo;
//   - umidità, evaporazione, sale e osmoprotettori, sorgente calda, zolfo;
//   - acclimatazione, shock da freddo, fase stazionaria (RpoS);
//   - corpi fruttiferi, vento sulle spore, trasformazione dal DNA dei morti;
//   - record e indice di diversità per osservare.
#pragma once
#include <set>

#include "environment.h"

struct Bdello {        // un Bdellovibrio libero
    double x, y, heading;
    double life;
};

class Natura {
public:
    explicit Natura(World &world) : w(world) {}
    void reset();
    void update(const std::vector<Located> &bac, double k);
    double cell(Bacterium &b, int i, int j, double k);
    void syringe(Bacterium &a, Bacterium &b);      // T6SS: a colpisce b
    void step();                                   // i Bdellovibrio, ogni tick
    void observe();                                // record e diversità
    void note(std::string text);
    void first_crossing(int colony);
    double species_share(int species) const {      // frazione della popolazione di una specie
        return species < static_cast<int>(sp_frac.size()) ? sp_frac[species] : 0.0;
    }

    Field nitrogen, moisture, moist_now, wet, salt, salt_base, sulfur;
    Field quench_max;                              // spegnitori di quorum per cella...
    Grid<int> quench_col;                          // ...e colonia che spegne di più
    std::vector<Bdello> bdellos;
    double bdello_next = 0;
    Counter counts;
    std::vector<std::pair<int, std::string>> news; // notizie in diretta
    struct Record {
        const char *name = nullptr;        // uno di RECORD_NAMES
        int value = 0, id = 0, tick = 0;
    };
    static const char *const RECORD_NAMES[3];
    std::vector<Record> records;
    double wind_dir = 0;
    int wind_season = 0;
    std::set<int> crossed_cols;
    std::vector<double> sp_frac;
    double shannon = 0;

private:
    World &w;
    std::vector<double> quench_sum;                // appoggio: colonie × celle
    void spread_moisture();
};
