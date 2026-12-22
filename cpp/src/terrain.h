// TERRENO VARIO: chiazze di fango e di gel, rocce con cunicoli.
//
//   fango     rallenta, ma è umido: si perde meno acqua
//   gel       rallenta molto, ma filtra tossine e batteriocine
//   roccia    è un muro
//   cunicolo  un passaggio nella roccia: ci entra solo chi è piccolo, e da
//             fuori i carnivori non vedono chi c'è dentro
// Chi ha il corpo a spirale si avvita e in fango e gel va quasi come fuori.
#pragma once
#include "util.h"

class World;
struct Bacterium;

enum Ground : unsigned char { G_PLAIN, G_MUD, G_GEL, G_ROCK, G_CAVE, N_GROUNDS };
const char *ground_name(int g);

class Terrain {
public:
    explicit Terrain(World &world) : w(world) {}
    void clear();                                  // terreno tutto uguale
    void generate();                               // chiazze e rocce di una partita nuova
    void wipe(int cell);                           // la gomma: la cella torna normale
    int at(double x, double y) const;
    double speed(const Bacterium &b, int ground) const;    // fattore di velocità
    // il batterio può entrare in questo punto? (i cunicoli sono stretti)
    bool fits(const Bacterium &b, double x, double y) const;

    Mask kind;                                     // un Ground per cella (stessa griglia del cibo)
    bool any = false;
    struct Patch {                                 // per disegnare solo dove serve
        double x, y, r;
        int ground;
    };
    std::vector<Patch> patches;

private:
    World &w;
    bool free_spot(double x, double y, double r, bool rock) const;
    void blob(double x, double y, double r, Ground g);
    void tunnels(double x, double y, double r);
};
