"""SUONI: rumori leggeri sintetizzati al volo (niente file audio)."""
import numpy as np
import pygame

import config as C

RATE = 22050


def _tone(freqs, ms, decay=6.0, noise=0.0):
    """Un suono breve: una o più frequenze che scivolano, con dissolvenza."""
    n = int(RATE * ms / 1000)
    t = np.arange(n) / RATE
    f = np.linspace(freqs[0], freqs[-1], n)
    phase = 2 * np.pi * np.cumsum(f) / RATE
    wave = np.sin(phase) + noise * np.random.uniform(-1, 1, n)
    env = np.exp(-decay * t / (ms / 1000)) * np.minimum(1, t * 400)
    data = (wave * env * 0.5 * 32767).astype(np.int16)
    return np.repeat(data[:, None], 2, axis=1)


class Sounds:
    def __init__(self):
        self.on = True
        self.ok = False
        self.last = {}
        self.prev = None
        try:
            pygame.mixer.pre_init(RATE, -16, 2, 512)
            pygame.mixer.init(RATE, -16, 2, 512)
            mk = pygame.sndarray.make_sound
            self.sounds = {
                "divisione": mk(_tone((880, 1320), 90)),        # "blip" che sale
                "cattura": mk(_tone((160, 70), 160, noise=0.3)),  # tonfo basso
                "allarme": mk(_tone((1500, 1100, 1500), 120)),  # cinguettio
                "morte": mk(_tone((440, 180), 260, decay=4)),   # nota che scende
            }
            for s in self.sounds.values():
                s.set_volume(C.SOUND_VOLUME)
            self.ok = True
        except Exception:
            self.ok = False       # nessuna scheda audio: si gioca in silenzio

    def toggle(self):
        self.on = not self.on
        return self.on

    def update(self, world):
        """Suona gli eventi accaduti dall'ultimo fotogramma (al massimo uno per tipo)."""
        cur = dict(world.sound_events)
        prev, self.prev = self.prev, cur
        if not (self.ok and self.on) or prev is None:
            return
        now = pygame.time.get_ticks()
        for name, n in cur.items():
            if n > prev.get(name, 0) and now - self.last.get(name, -10**9) > C.SOUND_GAP_MS:
                self.sounds[name].play()
                self.last[name] = now
