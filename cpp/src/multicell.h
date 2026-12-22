// VITA MULTICELLULARE: cellule che dopo la divisione restano unite e si dividono i compiti.
//
// Una mutazione rende la membrana adesiva (tratto "adhesion" sopra 0.5): le figlie
// restano legate alla madre e tra loro, come nel lievito a fiocco di neve. Il corpo
// che ne nasce si muove insieme, si passa energia e acqua, ed è troppo grosso per
// un carnivoro da solo o per un protozoo. Dentro il corpo nascono due mestieri:
//   SOMA    le cellule esterne: nuotano, mangiano e nutrono le altre; non si dividono
//   GERME   le cellule al centro: crescono in fretta e si dividono per tutti
// Quando il corpo è alla sua misura, la figlia seguente si stacca: è una gemma, da
// cui comincia un corpo nuovo. Misura, adesione e quota di soma si ereditano.
//
// Solo i vegetariani formano corpi.
#pragma once
#include <vector>

#include "bacterium.h"

class Multicell {
public:
    explicit Multicell(World &world) : w(world) {}
    struct Bond {
        Bacterium *a, *b;
    };
    struct Organism {                              // un corpo di almeno 2 cellule
        std::vector<Bacterium *> cells;
        double x = 0, y = 0;                       // centro
    };

    void reset();
    void step();                                   // legami, movimento e scambi
    void apply(Bacterium &b) const;                // effetti del mestiere (crescita, velocità)
    void divide(const Bacterium &mother, std::array<BacteriumPtr, 2> &daughters);
    static bool sticky(const Bacterium &b) { return C::MULTICELL && !b.predator() && b.trait(T_adhesion) >= 0.5; }

    std::vector<Bond> bonds;
    std::vector<Organism> organisms;               // ricalcolati a ogni tick
    int buds = 0, largest = 0, announced = 0;      // gemme staccate, corpo più grande mai visto e annunciato

private:
    World &w;
    void pull();
    void find_organisms();
    void share(const Bond &bond) const;
    void work(Organism &o) const;
};
