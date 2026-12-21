#include "sounds.h"

#include <SDL.h>

static constexpr int RATE = 22050, CHANNELS = 2, MAX_VOICES = 8;

// Un suono breve: una frequenza che scivola da `from` a `to`, con dissolvenza
static std::vector<int16_t> tone(double from, double to, int ms, double decay = 6.0, double noise = 0.0) {
    const int n = RATE * ms / 1000;
    std::vector<int16_t> out;
    double phase = 0;
    uint32_t dice = 12345;                         // rumore: non deve toccare il caso della simulazione
    for (int i = 0; i < n; i++) {
        const double t = static_cast<double>(i) / RATE;
        phase += TAU * (from + (to - from) * i / (n - 1)) / RATE;
        dice = dice * 1664525u + 1013904223u;
        const double hiss = dice / 2147483648.0 - 1.0;
        const double envelope = std::exp(-decay * t / (ms / 1000.0)) * std::min(1.0, t * 400);
        const double wave = (std::sin(phase) + noise * hiss) * envelope * 0.5 * C::SOUND_VOLUME;
        out.push_back(static_cast<int16_t>(clamp(wave * 32767, -32767, 32767)));
    }
    return out;
}

Sounds::Sounds() {
    samples[0] = tone(880, 1320, 90);              // divisione: "blip" che sale
    samples[1] = tone(160, 70, 160, 6, 0.3);       // cattura: tonfo basso
    samples[2] = tone(1500, 1500, 120);            // allarme: cinguettio
    samples[3] = tone(440, 180, 260, 4);           // morte: nota che scende
    if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) return;     // si gioca in silenzio
    SDL_AudioSpec want{};
    want.freq = RATE;
    want.format = AUDIO_S16SYS;
    want.channels = CHANNELS;
    want.samples = 512;
    want.callback = mix_audio;
    want.userdata = this;
    device = SDL_OpenAudioDevice(nullptr, 0, &want, nullptr, 0);
    if (device) SDL_PauseAudioDevice(device, 0);
}

Sounds::~Sounds() {
    if (device) SDL_CloseAudioDevice(device);
}

void Sounds::mix_audio(void *self, unsigned char *bytes_out, int bytes) {
    Sounds &s = *static_cast<Sounds *>(self);
    int16_t *out = reinterpret_cast<int16_t *>(bytes_out);
    const size_t frames = static_cast<size_t>(bytes) / (sizeof(int16_t) * CHANNELS);
    for (size_t i = 0; i < frames; i++) {
        int sum = 0;
        for (Voice &v : s.voices)
            if (v.pos < s.samples[v.sound].size()) sum += s.samples[v.sound][v.pos++];
        for (int c = 0; c < CHANNELS; c++) *out++ = static_cast<int16_t>(clampi(sum, -32767, 32767));
    }
    s.voices.erase(std::remove_if(s.voices.begin(), s.voices.end(),
                                  [&](const Voice &v) { return v.pos >= s.samples[v.sound].size(); }),
                   s.voices.end());
}

void Sounds::play(int k) {
    SDL_LockAudioDevice(device);
    if (voices.size() < MAX_VOICES) voices.push_back({k, 0});
    SDL_UnlockAudioDevice(device);
}

void Sounds::update(const World &w, uint32_t now_ms) {
    const int now[N] = {w.sound_events.divisions, w.sound_events.catches, w.sound_events.alarms,
                        w.sound_events.deaths};
    for (int k = 0; k < N; k++) {
        if (ok() && on && has_prev && now[k] > prev[k] && now_ms - last[k] > C::SOUND_GAP_MS) {
            play(k);
            last[k] = now_ms;
        }
        prev[k] = now[k];
    }
    has_prev = true;
}
