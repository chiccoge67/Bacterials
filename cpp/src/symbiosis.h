// SIMBIOSI: due specie che si scambiano nutrienti e finiscono per dipendere l'una dall'altra.
//
// Ogni vegetariano ha bisogno di VITAMINE e di AMMINOACIDI. Fabbricarli costa
// energia, e una parte esce dalla cellula: finisce nell'acqua e ai vicini che la
// toccano. Chi ne riceve abbastanza da fuori può perdere la via che li fabbrica:
// risparmia energia, ma da quel momento dipende dagli altri ("ipotesi della regina
// nera"). Quando una specie ha perso le vitamine e un'altra gli amminoacidi, le due
// vivono solo insieme.
//
// Carnivori e onnivori trovano tutto nelle prede.
#pragma once
#include <map>
#include <vector>

#include "bacterium.h"

struct Located;

class Symbiosis {
public:
    explicit Symbiosis(World &world) : w(world) {}
    enum Nutrient { Vitamins, Aminos, N };
    static const char *const NAMES[N];
    static constexpr Trait PATHWAY[N] = {T_vitamins, T_aminos};

    void reset();
    void update(const std::vector<Located> &bac, double k);    // rilascio, assorbimento, scambi a contatto
    double apply(Bacterium &b, int i, int j, double k);        // effetti sul batterio; restituisce il danno
    void inherit(const Bacterium &mother, Bacterium &daughter);    // perdita di una via, specie dipendenti
    static bool makes(const Bacterium &b, int n);              // fabbrica da sé il nutriente n
    static int needs(const Bacterium &b);                      // vie perse: 1 = vitamine, 2 = amminoacidi
    static bool partners(const Bacterium &a, const Bacterium &b);  // ognuno dà all'altro quello che gli manca
    static const char *kind_name(const Bacterium &b);

    Field pool[N];                                 // nutrienti sciolti nell'acqua
    int lost = 0;                                  // vie perse finora
    double trades = 0;                             // scambi a contatto tra partner
    std::map<std::pair<int, int>, double> bonds;   // scambi recenti tra due specie dipendenti
    std::vector<std::pair<int, int>> pairs;        // specie diventate inseparabili (già annunciate)

private:
    World &w;
    void announce();
};
