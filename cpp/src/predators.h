// PREDATORI ESTERNI: i protozoi (amebe).
//
// Cellule molto più grandi dei batteri che arrivano dall'esterno e li
// inghiottono (fagocitosi). Si muovono lenti verso dove ci sono più batteri, si
// dividono quando hanno mangiato abbastanza e muoiono di fame o di vecchiaia.
//
// Difese dei batteri: l'allarme, il biofilm (spesso il morso fallisce) e i
// CACCIATORI DI PROTOZOI (gene hunter): puntano i protozoi, li avvelenano a
// contatto e, se inghiottiti, spesso li uccidono da dentro e ne escono
// moltiplicati (come Legionella dentro le amebe).
#pragma once
#include "bacterium.h"

struct Protozoan {
    int id = 0;
    double x = 0, y = 0, vx = 0, vy = 0, heading = 0;
    double energy = 0;
    int age = 0, digest = 0;
    bool alive = true;
    int infected = 0;              // tick da quando un cacciatore è dentro (0 = sano)
    BacteriumPtr guest;            // il cacciatore che lo sta uccidendo da dentro
    int eaten = 0;
    double phase = 0;              // per disegnare gli pseudopodi
    bool hit = false;              // colpito dai cacciatori
    std::optional<Point> goal;     // zona abitata verso cui si dirige
    bool cyst = false;             // CISTI: chiuso in attesa di tempi migliori
    double speed_k = 1.0;          // velocità che evolve (corsa agli armamenti)
    double small_k = 1.0;          // quanto preferisce le prede piccole (evolve)

    Protozoan() = default;
    Protozoan(double x, double y, double energy, double heading);
    double radius() const;
    static int next_id;
};

class Protozoa {
public:
    explicit Protozoa(World &world) : w(world) {}
    void reset();
    void step();

    std::vector<Protozoan> list;
    int arrived = 0, killed_by_hunters = 0, bacteria_eaten = 0;
    double next_arrival = 0;

private:
    World &w;
    void arrive(int n);
    void smell();
    void bite(Protozoan &p, const BacteriumPtr &b, bool hunter);
    void burst(Protozoan &p);
    void die(Protozoan &p, bool by_hunters = false);
    void move(Protozoan &p, const Bacterium *prey, double r);
};
