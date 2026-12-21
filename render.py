"""Grafica pygame: terreno, batteri, pannello statistiche, grafico."""
import colorsys
import math

import numpy as np
import pygame

import config as C

BG = (12, 14, 22)
PANEL_BG = (22, 24, 34)
TEXT = (215, 220, 230)
DIM = (130, 136, 150)
POP_COLOR = (110, 200, 255)
FOOD_COLOR = (120, 210, 110)
CARN_COLOR = (235, 60, 50)
VEG_COLOR = (110, 200, 255)

# Tinte dei vegetariani: tutto lo spettro TRANNE i rossi/arancio/rosa,
# riservati ai carnivori. Il gene "hue" (0..1) viene mappato in questo intervallo.
VEG_HUE_MIN, VEG_HUE_MAX = 0.16, 0.80


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", 14)
        self.big = pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", 18, bold=True)
        self.show_food = True
        self.show_senses = False
        self._color_cache = {}
        self._food_bg = None
        # "granuli" di cibo: per ogni livello di nutriente una macchia di cella
        n = C.FOOD_CELL
        yy, xx = np.mgrid[:n, :n]
        d = np.sqrt((xx - (n - 1) / 2) ** 2 + (yy - (n - 1) / 2) ** 2)
        self._levels = 12
        self._dots = np.stack([(d <= (n / 2) * np.sqrt(k / (self._levels - 1))).astype(np.float32)
                               for k in range(self._levels)])

    # --- terreno ------------------------------------------------------------
    def draw_food(self, world):
        if not self.show_food:
            self.screen.fill(BG, (0, 0, C.WORLD_W, C.WORLD_H))
            return
        # CIBO: ogni cella mostra un granulo verde, tanto più grande e
        # luminoso quanto più nutriente contiene, su un alone verde scuro.
        f = np.clip(world.food / C.FOOD_MAX, 0, 1)
        gw, gh = f.shape
        n = C.FOOD_CELL
        lvl = (f * (self._levels - 1) + 0.5).astype(np.int32)
        mask = self._dots[lvl].transpose(0, 2, 1, 3).reshape(gw * n, gh * n)
        glow = np.repeat(np.repeat(f, n, 0), n, 1)
        base = np.array(BG, dtype=np.float32)
        halo = np.array((22, 60, 30), dtype=np.float32)
        grain = np.array((95, 215, 90), dtype=np.float32)
        rgb = base + (halo - base) * glow[..., None]
        rgb += (grain - rgb) * (mask * (0.35 + 0.65 * glow))[..., None]
        surf = pygame.surfarray.make_surface(rgb.astype(np.uint8))
        self.screen.blit(surf, (0, 0))

    # --- batteri ------------------------------------------------------------
    def _color(self, hue, energy_frac, carnivore=False):
        key = (round(hue, 2), round(energy_frac, 1), carnivore)
        c = self._color_cache.get(key)
        if c is None:
            v = 0.45 + 0.55 * energy_frac
            if carnivore:
                r, g, b = colorsys.hsv_to_rgb(0.0, 0.85, 0.5 + 0.5 * energy_frac)
            else:
                h = VEG_HUE_MIN + (VEG_HUE_MAX - VEG_HUE_MIN) * hue
                r, g, b = colorsys.hsv_to_rgb(h, 0.65, v)
            c = (int(r * 255), int(g * 255), int(b * 255))
            self._color_cache[key] = c
        return c

    @staticmethod
    def _rod(x, y, heading, radius, stretch=1.5, n=14):
        """Poligono a forma di bastoncello (bacillo) orientato lungo la direzione."""
        ca, sa = math.cos(heading), math.sin(heading)
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            lx, ly = math.cos(t) * radius * stretch, math.sin(t) * radius
            pts.append((x + lx * ca - ly * sa, y + lx * sa + ly * ca))
        return pts

    def draw_bacteria(self, world, selected):
        scr = self.screen
        for (x, y, r, t) in world.corpses:
            a = t / C.CORPSE_TICKS
            col = (int(60 + 40 * a), int(55 + 30 * a), int(50 + 25 * a))
            pygame.draw.circle(scr, col, (int(x), int(y)), max(1, int(r * 0.8)), 1)

        # collegamenti radio tra carnivori (chi ha ricevuto una segnalazione)
        for c in world.carnivores:
            if c.alive and c.informer is not None and c.informer.alive:
                pygame.draw.line(scr, (120, 40, 40), (c.x, c.y), (c.informer.x, c.informer.y), 1)

        for b in world.bacteria:
            ef = max(0.0, min(1.0, b.energy / b.max_energy))
            col = self._color(b.genome["hue"], ef, b.predator)
            pts = self._rod(b.x, b.y, b.heading, b.radius)
            pygame.draw.polygon(scr, col, pts)
            # flagello: lunghezza proporzionale alla spinta
            # flagello: più lungo con la spinta e con lo scatto; fermo = corto
            tail = b.radius * (0.8 if b.resting else
                               1.5 + 2.5 * b.last_thrust * (1 + b.last_sprint))
            wig = math.sin(world.tick * 0.6 + b.id) * 0.5
            tx = b.x - math.cos(b.heading + wig) * tail
            ty = b.y - math.sin(b.heading + wig) * tail
            bx = b.x - math.cos(b.heading) * b.radius * 1.4
            by = b.y - math.sin(b.heading) * b.radius * 1.4
            pygame.draw.line(scr, (col[0] // 2, col[1] // 2, col[2] // 2), (bx, by), (tx, ty), 1)
            # nucleoide
            pygame.draw.circle(scr, (min(255, col[0] + 50), min(255, col[1] + 50),
                                     min(255, col[2] + 50)), (int(b.x), int(b.y)),
                               max(1, int(b.radius * 0.35)))
            if b.last_sprint > 0.6 and not b.resting:   # scia bianca = scatto
                pygame.draw.line(scr, (235, 235, 235), (bx, by), (tx, ty), 2)
            if b.predator:   # bordo chiaro: si riconoscono meglio
                pygame.draw.polygon(scr, (255, 170, 150), pts, 1)
            if self.show_senses:
                pygame.draw.circle(scr, (60, 70, 90), (int(b.x), int(b.y)),
                                   int(b.genome["sense_radius"]), 1)

        if selected is not None and selected.alive:
            pygame.draw.circle(scr, (255, 255, 255), (int(selected.x), int(selected.y)),
                               int(selected.radius * 1.8 + 4), 1)
            pygame.draw.circle(scr, (90, 110, 150), (int(selected.x), int(selected.y)),
                               int(selected.genome["sense_radius"]), 1)

    # --- pannello -----------------------------------------------------------
    def _text(self, txt, x, y, color=TEXT, font=None):
        surf = (font or self.font).render(txt, True, color)
        self.screen.blit(surf, (x, y))
        return y + surf.get_height() + 2

    def draw_panel(self, world, selected, paused, speed, fps, move_scale=1.0):
        x0 = C.WORLD_W
        scr = self.screen
        scr.fill(PANEL_BG, (x0, 0, C.PANEL_W, C.WORLD_H))
        x = x0 + 14
        y = 12
        y = self._text("BACTERIALS", x, y, (255, 230, 140), self.big)
        state = "PAUSA" if paused else f"velocità x{speed}"
        y = self._text(f"tick {world.tick}   {state}   {fps:.0f} fps", x, y, DIM)
        y = self._text(f"movimento batteri x{move_scale:.1f}", x, y, DIM)
        y += 6

        s = world.stats()
        y = self._text(f"Popolazione:   {s['popolazione']}", x, y, TEXT)
        y = self._text(f"  Vegetariani: {s['vegetariani']}", x, y, VEG_COLOR)
        y = self._text(f"  Carnivori:   {s['carnivori']}", x, y, CARN_COLOR)
        y = self._text(f"Cibo totale:   {s['cibo']:.0f}", x, y, FOOD_COLOR)
        y = self._text(f"Nascite:       {s['nascite']}", x, y)
        y = self._text(f"Morti (fame):  {s['morti_fame']}", x, y)
        y = self._text(f"Morti (età):   {s['morti_vecchiaia']}", x, y)
        y = self._text(f"Mangiati:      {s['morti_predati']}", x, y)
        y = self._text(f"Fermi/riposo:  {s['a_riposo']}", x, y)
        if s["popolazione"]:
            y = self._text(f"Generazione max: {s['gen_max']}", x, y)
            y = self._text(f"Energia media:   {s['energia_media']:.1f}", x, y)
            y += 6
            y = self._text("Geni medi:", x, y, DIM)
            y = self._text(f" velocità     {s['max_speed']:.2f}", x, y)
            y = self._text(f" percezione   {s['sense_radius']:.1f}", x, y)
            y = self._text(f" efficienza   {s['efficiency']:.2f}", x, y)
            y = self._text(f" taglia div.  {s['division_size']:.2f}", x, y)
            y = self._text(f" età massima  {s['max_age']:.0f}", x, y)
        y += 8
        y = self._graph(world, x, y, C.PANEL_W - 28, 90)
        y += 8

        if selected is not None:
            b = selected
            g = b.genome
            kind = "CARNIVORO" if b.predator else "vegetariano"
            title = f"#{b.id} {kind}" + ("" if b.alive else f" (morto: {b.cause})")
            y = self._text(title, x, y, (255, 255, 255))
            y = self._text(f" gen {b.generation}  età {b.age}/{b.lifespan:.0f}", x, y)
            y = self._text(f" energia {b.energy:.1f}/{b.max_energy:.0f}", x, y)
            y = self._text(f" raggio {b.radius:.1f}/{g['division_size']:.1f}", x, y)
            y = self._text(f" vel {g['max_speed']:.2f} perc {g['sense_radius']:.0f}"
                           f" eff {g['efficiency']:.2f}", x, y)
            y = self._text(f" AI rot {b.last_turn:+.1f} spinta {b.last_thrust:.1f}"
                           f" scatto {b.last_sprint:.1f}", x, y)
            mode = ("FERMO (recupera)" if b.resting else
                    "SCATTO" if b.last_sprint > 0.6 else "in movimento")
            y = self._text(f" {mode} consumo {b.metabolism():.2f}", x, y)
            if b.predator:
                state = ("vede una preda" if b.target is not None else
                         "segue compagno" if b.shared is not None else "esplora")
                y = self._text(f" prede {b.kills} branco {b.pack} {state}", x, y)
            y += 6

        help_lines = [
            "SPAZIO pausa · N passo · +/- tempo",
            "SU/GIÙ velocità di movimento",
            "Click sx: cibo / seleziona batterio",
            "Click dx: nuovo batterio",
            "F cibo on/off  S sensi  R reset",
        ]
        y = C.WORLD_H - len(help_lines) * 17 - 8
        for line in help_lines:
            y = self._text(line, x, y, DIM)

    def _graph(self, world, x, y, w, h):
        pygame.draw.rect(self.screen, (14, 15, 22), (x, y, w, h))
        pygame.draw.rect(self.screen, (50, 54, 70), (x, y, w, h), 1)
        hist = list(world.history)
        if len(hist) >= 2:
            max_pop = max(1, max(h[0] for h in hist))
            max_food = max(1.0, max(h[1] for h in hist))
            n = C.HISTORY_LEN - 1
            for idx, color, mx in ((1, FOOD_COLOR, max_food), (0, POP_COLOR, max_pop),
                                   (2, CARN_COLOR, max_pop)):
                pts = [(x + 1 + (w - 2) * i / n, y + h - 2 - (h - 4) * v[idx] / mx)
                       for i, v in enumerate(hist)]
                pygame.draw.lines(self.screen, color, False, pts, 1)
        self._text("popolazione / carnivori / cibo", x + 4, y + 2, DIM)
        return y + h
