// ACQUA CHE SI MUOVE: correnti lente e vortici sul campo.
//
// L'acqua ha una velocità in ogni cella di CURRENT_CELL pixel. La muovono i
// vortici (che vagano, nascono e muoiono), i fiumi e chi nuota. Alla scala dei
// batteri l'acqua è viscosa: la spinta si allarga alle celle vicine e si smorza
// presto. Gira intorno alle rocce e non si accumula da nessuna parte.
//
// Trascina batteri, cadaveri, protozoi, granuli di cibo, tossine, rifiuti e fagi.
// La SCIA è a parte, perché è più piccola di una cella: chi nuota si tira dietro
// i vicini che lo seguono.
#pragma once
#include <vector>

#include "util.h"

class World;
struct Bacterium;
struct Point;

class Currents {
public:
    explicit Currents(World &world) : w(world) {}
    void reset();
    void step();                                   // muove l'acqua e quello che trasporta
    Point at(double x, double y) const;            // pixel per tick
    void carry(Field &f, double ticks) const;      // sostanze sciolte (campi dell'ambiente)

    struct Eddy {
        double x, y, r;
        double spin;                               // velocità al bordo (il segno è il verso)
        double heading;                            // dove si sposta
        int age, life;
    };
    std::vector<Eddy> eddies;
    Grid<float> u, v, p;                           // velocità e pressione
    int grains = 0;                                // granuli di cibo portati via

private:
    World &w;
    Mask solid;                                    // celle piene di roccia o muri
    int solid_version = -1;
    Eddy new_eddy() const;
    void find_solid();
    void flow();
    void drag();
    void wakes();
    void carry_food();
    void drift(double &x, double &y, double k) const;
};
