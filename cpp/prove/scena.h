// Partita "mista" per le prove: batteri con geni, energia ed età a caso e tutti gli
// strumenti usati in pochi tick. confronto.py fa esattamente le stesse cose.
#pragma once
#include "../src/world.h"

inline void mix(World &w) {
    for (auto &b : w.bacteria) {
        for (int g = 0; g < N_GENES; g++)
            if (g != G_hue) b->genome->genes[g] = uniform(GENES[g].lo, GENES[g].hi);
        b->genome->predator = rnd() < 0.2;
        b->genome->cannibal = b->genome->predator && rnd() < 0.3;
        b->age = I(rnd() * 3000);
        b->radius = uniform(4, 9);
        b->energy = rnd() * b->max_energy();
        b->water = rnd();
    }
}

inline void tools(World &w) {
    const double x = w.homes[0].x, y = w.homes[0].y;
    const int t = w.tick;
    if (t == 20) w.paint_walls(x + 300, y, 60);
    if (t == 30) w.add_oasis(x + 500, y + 500);
    if (t == 35) w.add_pond(x - 300, y);
    if (t == 40) w.add_toxin(x, y);
    if (t == 45) w.add_food(x, y);
    if (t == 50) w.toggle_regions();
    if (t == 90) w.toggle_regions();
    if (t == 100) w.erase(x - 300, y, 200);
    if (t % 25 == 0) w.start_event(static_cast<Event>(t / 25 % 8 + 1));
    if (t % 10 == 0) w.spawn(x, y + t);
    if (t % 12 == 0)
        if (auto b = w.bacterium_at(x, y, 500)) t % 24 ? w.reward(*b) : w.punish(*b);
}
