// SUONI: rumori leggeri sintetizzati al volo (niente file audio).
#pragma once
#include <cstdint>
#include <vector>

#include "world.h"

class Sounds {
public:
    Sounds();
    ~Sounds();
    Sounds(const Sounds &) = delete;
    Sounds &operator=(const Sounds &) = delete;
    bool ok() const { return device != 0; }        // c'è una scheda audio
    bool toggle() { return on = !on; }
    // Suona gli eventi accaduti dall'ultimo fotogramma (al massimo uno per tipo)
    void update(const World &w, uint32_t now_ms);

private:
    static constexpr int N = 4;                    // divisione, cattura, allarme, morte
    std::vector<int16_t> samples[N];
    struct Voice {                                 // un suono che sta suonando
        int sound;
        size_t pos;
    };
    std::vector<Voice> voices;                     // toccate anche dal filo dell'audio (con il blocco SDL)
    uint32_t device = 0;
    bool on = true, has_prev = false;
    int prev[N] = {};
    uint32_t last[N] = {};
    void play(int k);
    static void mix_audio(void *self, unsigned char *out, int bytes);
};
