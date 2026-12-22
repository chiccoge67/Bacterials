// MISSIONI: partite con un obiettivo, un tempo e un numero limitato di interventi.
//
// Una missione comincia da un mondo nuovo, preparato apposta. Ogni click che cambia
// il campo (cibo, oasi, pozze, muri, tossine, premi, batteri nuovi, eventi) costa un
// intervento. Si vince raggiungendo l'obiettivo; meno interventi, più stelle.
#pragma once
#include <string>
#include <vector>

class World;

struct MissionInfo {
    const char *name, *story, *goal, *hint;
    int ticks;                                     // tempo a disposizione
    int moves;                                     // interventi a disposizione
};
extern const std::vector<MissionInfo> MISSIONS;

class Missions {
public:
    explicit Missions(World &world) : w(world) {}
    enum State { Off, Running, Won, Lost };
    void start(int which);                         // prepara un mondo nuovo
    void clear() { state = Off; }
    void step();
    bool spend();                                  // un intervento: false se sono finiti
    static constexpr double DOSE_RADIUS = 110;     // px
    static constexpr int PATHOGENS = 9;            // epidemia: patogeni all'inizio vicino a ogni casa
    static constexpr int CONTAINED = 150;          // ...e quanti ne possono restare alla fine
    bool dosing() const { return state == Running && id == 1; }
    int dose(double x, double y);                  // epidemia: una dose di antibiotico; quanti ne uccide
    int stars() const;                             // 1-3 se è vinta
    std::string progress() const;                  // a che punto è l'obiettivo
    const MissionInfo &info() const { return MISSIONS[static_cast<size_t>(id)]; }
    int time_left() const;

    int state = Off, id = 0;
    int began = 0, moves = 0;                      // tick di inizio, interventi rimasti
    int subject = -1;                              // la colonia di cui si parla
    int held = 0;                                  // tick di fila in cui l'obiettivo è rispettato
    double base = 0;                               // misura di partenza

private:
    World &w;
    int members(int colony) const;
    void finish(bool won, const std::string &why);
};
