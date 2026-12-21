// BIOLOGIA REALE: tante piccole regole prese da quello che fanno davvero i
// batteri. L'elenco numerato è in migliorie.def (lo mostra la dashboard).
//
//   - i CAMPI a grana grossa (ossigeno, acetato, ferro, siderofori, segnali di
//     morte) e il tempo (giorno/notte, stagioni) si aggiornano ogni
//     ENV_UPDATE_EVERY tick in Biology::update;
//   - per ogni batterio, sempre ogni ENV_UPDATE_EVERY tick, Biology::cell
//     calcola i FATTORI (bio_metab, bio_speed, ...) che il batterio usa a ogni
//     tick: così il costo per tick resta piccolo.
#pragma once
#include "environment.h"

struct Rule {
    const char *group, *title, *descr;
};
const std::vector<Rule> &rules();          // le migliorie, ordinate per gruppo

class Biology {
public:
    explicit Biology(World &world) : w(world) {}
    void reset();
    void update(const std::vector<Located> &bac, double k);
    double cell(Bacterium &b, int i, int j, double k);     // restituisce il danno
    void on_death(const Bacterium &b);
    const char *season_name() const;

    Field oxygen, acetate, iron, siderophore, necromone;
    Field exo[2];                          // esoenzimi nella cella (proteasi, lipasi)
    double light = 1.0;
    double season = 0.0;                   // -1 inverno ... +1 estate
    bool frozen = false, dawn = false, noon = false;
    Mask river_cells;                      // i fiumi passano in queste celle grandi
    Counter counts;

private:
    World &w;
};
