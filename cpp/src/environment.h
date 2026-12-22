// AMBIENTE REALISTICO: campi chimici a grana grossa e albero delle specie.
//
// Il campo di gioco è diviso in celle di ENV_CELL pixel. In ogni cella il mondo
// tiene alcuni "campi" che cambiano nel tempo:
//   chemo   nutrienti diffusi (CHEMIOTASSI: i batteri risalgono il gradiente)
//   signal  molecole segnale dei vegetariani (QUORUM SENSING -> BIOFILM)
//   toxin   tossine/antibiotici rilasciati dai produttori
//   waste   rifiuti metabolici prodotti mangiando
//   phage   batteriofagi liberi
// più due campi, TEMPERATURA e pH, che creano nicchie diverse.
#pragma once
#include <map>

#include "bacterium.h"

struct CellPos {
    int i, j;
};
// Batteri e cella in cui si trova ognuno, per gli aggiornamenti dei campi
struct Located {
    Bacterium *b;
    int i, j;
};

class Environment {
public:
    explicit Environment(World &world) : w(world) {}
    void reset();
    Field landscape() const;               // campo liscio da 0 a 1, fatto di colline e valli
    CellPos cell(double x, double y) const;
    double chemo_at(double x, double y) const {
        CellPos c = cell(x, y);
        return chemo(c.i, c.j);
    }
    void add_waste(double x, double y, double eaten);
    void update();

    int ew = 0, eh = 0;
    Field chemo, signal, toxin, waste, waste_new, phage, temp_base, temp, ph_base, ph;
    int hgt = 0, infections = 0, transductions = 0, crispr_new = 0;
    std::map<int, std::pair<int, double>> transduce;    // TRASDUZIONE: gene portato dai fagi di ogni cella
    double next_outbreak = 0;

private:
    World &w;
    void affect(Bacterium &b, int i, int j, double bacteriocin, double k);
    void phage_attack(Bacterium &b, int i, int j, double shield);
};

// ALBERO GENEALOGICO: ogni specie ricorda il genoma del suo fondatore e la
// specie madre. Quando una figlia si allontana abbastanza dal fondatore della
// sua specie (o cambia dieta), fonda una specie nuova.
struct Species {
    enum Kind { Vegetarian, Carnivore, Cannibal, Omnivore };
    int id = 0, parent = 0;                // 0 = nessuna madre
    std::array<double, N_GENES> founder{};
    int born = 0;
    int kind = Vegetarian;
    double hue = 0;
    int alive = 0, total = 0, peak = 0;
    int extinct = -1;                      // tick dell'estinzione (-1 = viva)
    int hybrid_with = 0;                   // seconda specie madre, se nata da un incrocio
    int colony = -1;
};

class SpeciesTree {
public:
    std::vector<Species> list;             // la specie con id k sta in list[k - 1]
    Species *find(int id) { return id >= 1 && id <= static_cast<int>(list.size()) ? &list[id - 1] : nullptr; }
    int new_species(Bacterium &b, int parent, int tick);
    double distance(const Bacterium &b, const Species &sp) const;
    bool check(Bacterium &b, int tick);    // per ogni figlia appena nata: true se fonda una specie
    void count(const std::vector<BacteriumPtr> &bacteria, int tick);
    int alive_count() const;
    std::vector<int> lineage() const;      // le specie vive e tutti i loro antenati
};
