// COLONIE: più ceppi che vivono nello stesso campo.
//
// Ogni colonia ha un nome, un colore (il gene "hue" dei fondatori), una
// specialità e rapporti con le altre colonie:
//   rivale    (normale) si combattono con le batteriocine e litigano per il cibo
//   alleata   niente batteriocine tra loro, allarmi condivisi, incroci più facili
//   in guerra il rancore ha superato WAR_HOSTILITY: batteriocine potenziate
//
// Le BATTERIOCINE sono veleni di colonia: chi le produce, i compagni e gli
// alleati sono immuni. Ogni colonia ha il suo campo chimico.
// ALLEANZE: quando una colonia diventa troppo forte, le vicine si alleano
// contro di lei. INCROCI: due batteri di colonie diverse che si toccano possono
// scambiarsi il genoma (pilo); alla divisione una figlia nasce ibrida e a volte
// fonda una colonia nuova, che è anche una specie nuova.
#pragma once
#include <map>

#include "environment.h"

enum class Relation { Rival, Ally, War };

struct Colony {
    int id = 0;
    std::string name;
    double hue = 0;
    std::string label;             // specialità attuale (dai geni medi)
    int born = 0;
    int parents[2] = {-1, -1};     // se è ibrida
    int alive = 0, veg = 0, carn = 0, peak = 0, total = 0;
    int extinct = -1;
    double cx = 0, cy = 0;         // centro della colonia
    double energy = 0;
    std::vector<int> history;      // popolazione nel tempo (per la dashboard)
};

class Colonies {
public:
    explicit Colonies(World &world) : w(world) {}
    void reset();
    Colony &found(double hue, const std::string &specialty, int parent_a = -1, int parent_b = -1);
    int alive_count() const;
    const std::string &name(int id) const { return list[id].name; }
    Relation relation(int a, int b) const;
    bool allied(int a, int b) const { return a == b || relation(a, b) == Relation::Ally; }
    int count_relations(Relation r) const;
    void note(std::string text);
    void update();                 // ogni COLONY_EVERY tick
    // rilascio e diffusione delle batteriocine; danno per tick a ogni batterio
    std::vector<double> chemistry(const std::vector<Located> &bac, double k);
    // per la mappa: colonia dominante (batteriocine) in una cella e quanta ce n'è; -1 = nessuna
    std::pair<int, double> territory(int i, int j) const;
    void conjugate(Bacterium &a, Bacterium &b);
    void hybrid(Bacterium &d, const Bacterium::Mate &mate);

    std::vector<Colony> list;      // tutte le colonie mai nate (indice = id)
    std::vector<Field> field;      // batteriocine di ogni colonia
    using Pair = std::pair<int, int>;               // (a, b) con a < b
    std::map<Pair, Relation> rel;
    std::map<Pair, double> hostility;               // rancore accumulato
    std::map<Pair, double> grace;                   // alleate per nascita fino a questo tick
    int threat = -1;               // colonia contro cui c'è un'alleanza
    int hybrids = 0, conjugations = 0, alliances_made = 0, wars = 0, bacteriocin_kills = 0;
    std::vector<std::pair<int, std::string>> log;   // fatti importanti tra colonie

private:
    World &w;
    static Pair key(int a, int b) { return a < b ? Pair{a, b} : Pair{b, a}; }
    void set_relation(int a, int b, Relation r);
    void alliances();
    void dissolve();
};
