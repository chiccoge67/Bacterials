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
        self._mini_food = None
        self._food_surf = None
        self._food_key = None
        self._mini_tick = 0
        self.cam_x = self.cam_y = 0.0
        self.center_on(C.WORLD_W / 2, C.WORLD_H / 2)
        # "granuli" di cibo: per ogni livello di nutriente una macchia di cella
        n = C.FOOD_CELL
        yy, xx = np.mgrid[:n, :n]
        d = np.sqrt((xx - (n - 1) / 2) ** 2 + (yy - (n - 1) / 2) ** 2)
        self._levels = 12
        self._dots = np.stack([(d <= (n / 2) * np.sqrt(k / (self._levels - 1))).astype(np.float32)
                               for k in range(self._levels)])

    # --- vista (camera) -----------------------------------------------------
    def center_on(self, x, y):
        self.cam_x = x - C.VIEW_W / 2
        self.cam_y = y - C.VIEW_H / 2
        self._clamp()

    def pan(self, dx, dy):
        self.cam_x += dx
        self.cam_y += dy
        self._clamp()

    def _clamp(self):
        self.cam_x = max(0.0, min(self.cam_x, C.WORLD_W - C.VIEW_W))
        self.cam_y = max(0.0, min(self.cam_y, C.WORLD_H - C.VIEW_H))

    def screen_to_world(self, sx, sy):
        return sx + self.cam_x, sy + self.cam_y

    # --- minimappa ------------------------------------------------------------
    @property
    def minimap_rect(self):
        return pygame.Rect(C.VIEW_W - C.MINIMAP_W - 10, C.VIEW_H - C.MINIMAP_H - 10,
                           C.MINIMAP_W, C.MINIMAP_H)

    def minimap_to_world(self, sx, sy):
        r = self.minimap_rect
        return ((sx - r.x) / r.w * C.WORLD_W, (sy - r.y) / r.h * C.WORLD_H)

    def draw_minimap(self, world):
        r = self.minimap_rect
        # sfondo: il cibo di tutto il campo, ricalcolato ogni tanto
        if self._mini_food is None or world.tick - self._mini_tick >= 30 or world.tick < self._mini_tick:
            gw, gh = world.food.shape
            xs = (np.arange(r.w) * gw // r.w)
            ys = (np.arange(r.h) * gh // r.h)
            f = np.clip(world.food[np.ix_(xs, ys)] / C.FOOD_MAX, 0, 1)[..., None]
            base = np.array((10, 12, 18), dtype=np.float32)
            rich = np.array((25, 75, 32), dtype=np.float32)
            self._mini_food = pygame.surfarray.make_surface((base + (rich - base) * f).astype(np.uint8))
            self._mini_tick = world.tick
        scr = self.screen
        scr.blit(self._mini_food, r.topleft)
        sx, sy = r.w / C.WORLD_W, r.h / C.WORLD_H
        for b in world.bacteria:
            col = CARN_COLOR if b.predator else VEG_COLOR
            scr.fill(col, (r.x + int(b.x * sx), r.y + int(b.y * sy), 2, 2))
        # la vista attuale
        vr = pygame.Rect(r.x + int(self.cam_x * sx), r.y + int(self.cam_y * sy),
                         max(2, int(C.VIEW_W * sx)), max(2, int(C.VIEW_H * sy)))
        pygame.draw.rect(scr, (255, 255, 255), vr, 1)
        pygame.draw.rect(scr, (90, 96, 120), r, 1)

    # --- terreno ------------------------------------------------------------
    def draw_food(self, world):
        view = (0, 0, C.VIEW_W, C.VIEW_H)
        if not self.show_food:
            self.screen.fill(BG, view)
            return
        # CIBO: ogni cella mostra un granulo verde, tanto più grande e
        # luminoso quanto più nutriente contiene, su un alone verde scuro.
        # Si disegnano solo le celle visibili nella vista.
        n = C.FOOD_CELL
        i0, j0 = int(self.cam_x // n), int(self.cam_y // n)
        i1 = min(world.gw, int((self.cam_x + C.VIEW_W) // n) + 1)
        j1 = min(world.gh, int((self.cam_y + C.VIEW_H) // n) + 1)
        key = (i0, j0, world.tick // C.FOOD_UPDATE_EVERY, id(world.food))
        if key == self._food_key and not world.food_dirty:
            self.screen.set_clip(view)
            self.screen.blit(self._food_surf, (i0 * n - self.cam_x, j0 * n - self.cam_y))
            self.screen.set_clip(None)
            return
        f = np.clip(world.food[i0:i1, j0:j1] / C.FOOD_MAX, 0, 1)
        gw, gh = f.shape
        lvl = (f * (self._levels - 1) + 0.5).astype(np.int32)
        mask = self._dots[lvl].transpose(0, 2, 1, 3).reshape(gw * n, gh * n)
        glow = np.repeat(np.repeat(f, n, 0), n, 1)
        base = np.array(BG, dtype=np.float32)
        halo = np.array((22, 60, 30), dtype=np.float32)
        grain = np.array((95, 215, 90), dtype=np.float32)
        rgb = base + (halo - base) * glow[..., None]
        rgb += (grain - rgb) * (mask * (0.35 + 0.65 * glow))[..., None]
        surf = pygame.surfarray.make_surface(rgb.astype(np.uint8))
        self._food_surf, self._food_key = surf, key
        world.food_dirty = False
        self.screen.set_clip(view)
        self.screen.blit(surf, (i0 * n - self.cam_x, j0 * n - self.cam_y))
        self.screen.set_clip(None)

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
        scr.set_clip((0, 0, C.VIEW_W, C.VIEW_H))
        cx, cy = self.cam_x, self.cam_y
        m = 120  # margine: disegna anche ciò che sta appena fuori dalla vista
        x0, y0, x1, y1 = cx - m, cy - m, cx + C.VIEW_W + m, cy + C.VIEW_H + m

        def visible(x, y):
            return x0 < x < x1 and y0 < y < y1

        for (x, y, r, t) in world.corpses:
            if not visible(x, y):
                continue
            a = t / C.CORPSE_TICKS
            col = (int(60 + 40 * a), int(55 + 30 * a), int(50 + 25 * a))
            pygame.draw.circle(scr, col, (int(x - cx), int(y - cy)), max(1, int(r * 0.8)), 1)

        # collegamenti radio tra carnivori (chi ha ricevuto una segnalazione)
        for c in world.carnivores:
            if (c.alive and c.informer is not None and c.informer.alive
                    and (visible(c.x, c.y) or visible(c.informer.x, c.informer.y))):
                pygame.draw.line(scr, (120, 40, 40), (c.x - cx, c.y - cy),
                                 (c.informer.x - cx, c.informer.y - cy), 1)

        for b in world.bacteria:
            if not visible(b.x, b.y):
                continue
            px, py = b.x - cx, b.y - cy
            ef = max(0.0, min(1.0, b.energy / b.max_energy))
            col = self._color(b.genome["hue"], ef, b.predator)
            pts = self._rod(px, py, b.heading, b.radius)
            pygame.draw.polygon(scr, col, pts)
            # flagello: più lungo con la spinta e con lo scatto; fermo = corto
            tail = b.radius * (0.8 if b.resting else
                               1.5 + 2.5 * b.last_thrust * (1 + b.last_sprint))
            wig = math.sin(world.tick * 0.6 + b.id) * 0.5
            tx = px - math.cos(b.heading + wig) * tail
            ty = py - math.sin(b.heading + wig) * tail
            bx = px - math.cos(b.heading) * b.radius * 1.4
            by = py - math.sin(b.heading) * b.radius * 1.4
            pygame.draw.line(scr, (col[0] // 2, col[1] // 2, col[2] // 2), (bx, by), (tx, ty), 1)
            # nucleoide
            pygame.draw.circle(scr, (min(255, col[0] + 50), min(255, col[1] + 50),
                                     min(255, col[2] + 50)), (int(px), int(py)),
                               max(1, int(b.radius * 0.35)))
            if b.last_sprint > 0.6 and not b.resting:   # scia bianca = scatto
                pygame.draw.line(scr, (235, 235, 235), (bx, by), (tx, ty), 2)
            if b.predator:   # bordo chiaro: si riconoscono meglio
                pygame.draw.polygon(scr, (255, 170, 150), pts, 1)
            if self.show_senses:
                pygame.draw.circle(scr, (60, 70, 90), (int(px), int(py)),
                                   int(b.genome["sense_radius"]), 1)

        if selected is not None and selected.alive and visible(selected.x, selected.y):
            p = (int(selected.x - cx), int(selected.y - cy))
            pygame.draw.circle(scr, (255, 255, 255), p, int(selected.radius * 1.8 + 4), 1)
            pygame.draw.circle(scr, (90, 110, 150), p, int(selected.genome["sense_radius"]), 1)
        scr.set_clip(None)

    # --- pannello -----------------------------------------------------------
    def _text(self, txt, x, y, color=TEXT, font=None):
        surf = (font or self.font).render(txt, True, color)
        self.screen.blit(surf, (x, y))
        return y + surf.get_height() + 2

    def draw_panel(self, world, selected, paused, speed, fps, move_scale=1.0):
        x0 = C.VIEW_W
        scr = self.screen
        scr.fill(PANEL_BG, (x0, 0, C.PANEL_W, C.VIEW_H))
        x = x0 + 14
        y = 12
        y = self._text("BACTERIALS", x, y, (255, 230, 140), self.big)
        state = "PAUSA" if paused else f"velocità x{speed}"
        y = self._text(f"tick {world.tick}   {state}   {fps:.0f} fps", x, y, DIM)
        y = self._text(f"movimento batteri x{move_scale:.1f}", x, y, DIM)
        y = self._text(f"vista x {self.cam_x:.0f}-{self.cam_x + C.VIEW_W:.0f}"
                       f"  y {self.cam_y:.0f}-{self.cam_y + C.VIEW_H:.0f}", x, y, DIM)
        y += 6

        s = world.stats()
        y = self._text(f"Popolazione:   {s['popolazione']}", x, y, TEXT)
        y = self._text(f"  Vegetariani: {s['vegetariani']}", x, y, VEG_COLOR)
        y = self._text(f"  Carnivori:   {s['carnivori']}", x, y, CARN_COLOR)
        y = self._text(f"Cibo totale:   {s['cibo']:.0f}", x, y, FOOD_COLOR)
        y = self._text(f"Nascite:       {s['nascite']}", x, y)
        y = self._text(f"Morti fame/età: {s['morti_fame']}/{s['morti_vecchiaia']}", x, y)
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
        y = self._graph(world, x, y, C.PANEL_W - 28, 64)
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
            "SU/GIÙ velocità · A D W Z vista",
            "Click sx: cibo / seleziona",
            "Click dx: nuovo batterio · C centra",
            "Minimappa: click per spostarti",
            "F cibo · S sensi · R reset",
        ]
        y = C.VIEW_H - len(help_lines) * 17 - 8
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
