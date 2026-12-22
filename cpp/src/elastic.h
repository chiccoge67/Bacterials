// CIBO ELASTICO: il cibo si sposta per far passare i batteri, e poi torna.
//
// Ogni granulo di cibo (uno per cella) è legato al suo posto da una molla e ai
// granuli vicini dagli urti. Chi passa lo spinge di lato; la spinta si
// propaga ai vicini come un'onda che si smorza; finito il passaggio il granulo
// rimbalza e torna QUASI al suo posto (il posto si sposta un poco, fino a
// FOOD_SETTLE_MAX pixel). Se intanto viene mangiato, non torna.
//
// Si muovono solo i granuli "svegli" (toccati da poco): gli altri non costano.
#pragma once
#include <vector>

#include "util.h"

class World;

class ElasticFood {
public:
    explicit ElasticFood(World &world) : w(world) {}
    void reset();
    void step();
    void rebuild();                                // ricalcola `where` (dopo un caricamento)

    struct Shift {
        float x, y;
    };
    struct Grain {                                 // un granulo che si sta muovendo
        int cell;
        float x, y;                                // distanza dal suo posto
        float vx, vy;
        float hx, hy;                              // il suo posto, rispetto al centro della cella
    };
    // la cella il cui granulo è più vicino a (x, y): di solito quella che contiene il punto
    int cell_under(double x, double y) const;

    Grid<Shift> shift;                             // spostamento di ogni granulo dal centro della cella
    std::vector<Grain> moving;
    std::vector<int> gliding;                      // granuli che la corrente ha portato in un'altra cella: ci scivolano
    void slide(int from, int to, int di, int dj);  // la corrente ha portato il granulo nella cella accanto

private:
    World &w;
    Grid<int> where;                               // posizione in `moving` (-1 = fermo)

    int wake(int cell);
    void push(double x, double y, double r, double vx, double vy);
};
